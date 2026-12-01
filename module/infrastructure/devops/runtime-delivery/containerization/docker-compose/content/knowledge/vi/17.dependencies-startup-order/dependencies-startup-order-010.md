# Nhận diện giới hạn của depends_on trong bảo đảm hệ thống luôn sẵn sàng

Khi một ứng dụng Docker Compose gồm `api`, `db` và `worker` thỉnh thoảng gặp lỗi kết nối sau khi đã khởi động thành công, phản ứng thường gặp là thêm `depends_on` hoặc chuyển sang `condition: service_healthy`. Điều đó có thể **giảm lỗi chạy trước khi dependency sẵn sàng ở giai đoạn startup**, nhưng không bảo đảm database, broker hoặc API sẽ luôn khả dụng trong suốt vòng đời hệ thống.

Giả sử `api` đã start sau khi `db` healthy. Mười phút sau, `db` khởi động lại, hết tài nguyên, mất network hoặc bắt đầu từ chối kết nối. Docker Compose **không tự biến quan hệ `depends_on` thành một cơ chế giám sát liên tục, tự động dừng toàn bộ client, phục hồi dependency và nối lại tất cả kết nối**. Bảo đảm về *thứ tự/điều kiện khởi động* khác với bảo đảm về *độ sẵn sàng liên tục*.

Bài thuộc chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là nhận ra chính xác những gì `depends_on` làm và không làm; sử dụng healthcheck đúng phạm vi; kiểm chứng hành vi khi dependency chuyển `unhealthy`, dừng hoặc bị recreate; rồi bổ sung retry, reconnect, timeout, kiểm thử sự cố và quy trình vận hành phù hợp cho stack phát triển/kiểm thử tích hợp nhiều service, network, volume, biến môi trường và secrets.

## 1. Phân biệt startup ordering với continuous availability

Khi khởi động một Compose project, có hai câu hỏi hoàn toàn khác nhau:

1. **Khi nào được khởi động service phụ thuộc?** Ví dụ, chỉ tạo/chạy `api` khi `db` đã healthy.
2. **Chuyện gì xảy ra nếu dependency hỏng sau đó?** Ví dụ, `db` mất kết nối trong 20 giây, quay lại với IP mới hoặc healthcheck bắt đầu thất bại.

`depends_on` chủ yếu giải quyết **câu hỏi thứ nhất** trong những thao tác do Compose điều phối. Đối với câu hỏi thứ hai, ứng dụng và hệ thống vận hành cần cơ chế khác.

```text
TRONG GIAI ĐOẠN STARTUP                     KHI HỆ THỐNG ĐÃ CHẠY

 db: created                              db healthy ───► db unhealthy
        │                                       │              │
 db: started                                    │              │
        │                                       │          api vẫn có thể
 db: healthy ── depends_on gate ──► api start   │          đang chạy
                                                        │
                                                app retry / reconnect
                                                alert / recovery / failover
```

| Cơ chế | Đảm nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| `depends_on: [db]` | Ràng buộc startup/shutdown theo quan hệ; dạng ngắn tương ứng điều kiện `service_started` | DB đã sẵn sàng nhận truy vấn, chưa kể sự cố về sau. |
| `depends_on.db.condition: service_healthy` | Đợi `db` có healthcheck và đạt trạng thái healthy trước khi start dependent trong thao tác được điều phối | Tự giám sát liên tục để restart `api` mỗi lần `db` unhealthy. |
| `depends_on.migration.condition: service_completed_successfully` | Chờ job hoàn thành thành công trước khi khởi động service phía sau | Job sẽ được chạy lại mỗi lần cơ sở dữ liệu hỏng hoặc schema thay đổi. |
| `healthcheck` | Cung cấp tín hiệu trạng thái health của container dựa trên một phép thử được định nghĩa | Tự sửa ứng dụng, đảm bảo mọi API/transaction hoạt động hoặc tự động restart container unhealthy theo mặc định. |
| `restart: unless-stopped` ở cấp service | Yêu cầu Docker Engine restart container theo policy khi tiến trình/container dừng trong các tình huống áp dụng | Sửa lỗi mạng khi tiến trình vẫn chạy hoặc luôn tái khởi động các client bị ảnh hưởng. |
| Retry/reconnect trong ứng dụng | Cho phép phục hồi khi dependency mất kết nối tạm thời | Loại bỏ mọi lỗi, bảo đảm vô hạn request đều thành công. |
| Giám sát/alerting, backup, failover | Phát hiện và xử lý sự cố lâu dài ngoài một lần startup | Được Compose cung cấp tự động chỉ nhờ `depends_on`. |

**Kết luận trọng tâm:** `depends_on` là *cơ chế điều phối điều kiện ban đầu*, không phải một SLA, load balancer, circuit breaker hay bộ điều phối tự phục hồi liên tục.

## 2. Ba điều kiện `depends_on` và giới hạn của từng điều kiện

### 2.1. `service_started`: đã start không có nghĩa sẵn sàng

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_started

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
```

Đây là dạng dài của ràng buộc khởi động cơ bản. `db` được start trước `api`, nhưng lần khởi động đầu của PostgreSQL có thể vẫn đang khởi tạo cluster và chưa lắng nghe cổng kết nối. Một ứng dụng thử DB ngay một lần rồi thoát có thể fail, **dù thứ tự Compose hoàn toàn đúng**.

Dạng ngắn:

```yaml
depends_on:
  - db
```

cũng không tự đợi database healthy. Chọn dạng ngắn khi dependent chỉ cần container kia đã được start, hoặc khi ứng dụng đủ khả năng chờ/retry mà không yêu cầu điều kiện health ban đầu.

### 2.2. `service_healthy`: chờ một tín hiệu, không phải bảo đảm vĩnh viễn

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
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
```

Compose đợi `db` được Docker đánh giá healthy **khi thực hiện thao tác khởi tạo service phụ thuộc**. Điều này cải thiện khả năng startup so với chỉ `service_started`. Nhưng vẫn có giới hạn:

- `pg_isready` chủ yếu kiểm tra PostgreSQL có chấp nhận kết nối hay chưa; nó không bảo đảm tài khoản `api` có quyền, mật khẩu đúng, schema đã migrate hay mọi truy vấn đều thành công.
- DB có thể healthy đúng lúc Compose kiểm tra, rồi lỗi ngay khi API thực hiện request đầu tiên: đây là **race condition / time-of-check versus time-of-use**.
- Nếu DB chuyển sang unhealthy sau khi API start, Compose không tự động áp dụng lại quy tắc `depends_on` như một vòng giám sát liên tục.
- Một dependency có thể healthy tại localhost trong container nhưng bị caller chặn bởi network, sai hostname/port, TLS hoặc secrets; healthcheck local chưa chứng minh **đường kết nối từ API tới DB** hoạt động.

Không dùng `condition: service_healthy` cho service không khai báo healthcheck phù hợp rồi trông chờ Compose tự đoán readiness. Kiểm tra kết quả thực tế qua `docker compose ps` và logs của dependency.

### 2.3. `service_completed_successfully`: chờ one-shot job, không giữ dịch vụ luôn khỏe

Một job migration chạy xong rồi exit `0` có thể là điều kiện để `api` start:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      migrate:
        condition: service_completed_successfully

  migrate:
    image: alpine:3.20
    command: ["sh", "-ec", "echo 'migration placeholder'; exit 0"]
    restart: "no"
```

Compose đợi job `migrate` hoàn thành thành công trong lần điều phối liên quan. Khi schema bị thay đổi bởi thao tác khác sau đó, `depends_on` **không tự biến job này thành một bộ giám sát schema liên tục**. Cần quản lý version và chạy migration theo pipeline có kiểm soát.

`service_completed_successfully` không phù hợp để chờ một server chạy vô hạn; một process server bình thường không bao giờ exit `0` trong lúc nó đang cung cấp dịch vụ. Hãy phân biệt **job hữu hạn** với **service sống lâu**.

## 3. Trạng thái container, healthcheck và hành vi ứng dụng khác nhau

Một container có thể `running` mà ứng dụng chưa ready hoặc không xử lý được một loại request cụ thể. Ngược lại, một phép thử healthcheck quá nghiêm có thể đánh dấu `unhealthy` trong lúc một phần dịch vụ vẫn trả lời được.

| Trạng thái/quan sát | Kết luận hợp lệ | Điều chưa thể kết luận |
| --- | --- | --- |
| Container `running` | PID 1 chưa thoát, container đang chạy | HTTP, DB, queue hoặc mọi dependency đã sẵn sàng. |
| Healthcheck `starting` | Docker chưa kết luận healthy/unhealthy theo cấu hình probe | Chắc chắn sẽ khỏe sau một khoảng cố định. |
| Healthcheck `healthy` | Những lần probe gần đây đáp ứng điều kiện của healthcheck | Toàn bộ thao tác nghiệp vụ, quyền và network caller đều đúng. |
| Healthcheck `unhealthy` | Probe liên tiếp thất bại theo ngưỡng cấu hình | Tiến trình chính chắc chắn đã chết hay mọi endpoint đều không truy cập được. |
| `docker compose up -d` trả mã `0` | Lệnh triển khai đã hoàn tất theo ngữ nghĩa CLI và tùy chọn đang dùng | Hệ thống sẽ luôn phục vụ request sau đó. |
| Smoke test API thành công một lần | Đường đi được thử đã hoạt động ở thời điểm đó | Không có downtime trong tương lai. |

### Healthcheck phải đo đúng thứ cần biết

Ví dụ, database có thể vượt probe `pg_isready` nhưng bảng nghiệp vụ chưa được tạo. Một API có thể trả `200` tại `/health` dù connection pool DB đang cạn. Cũng có hệ thống chủ động coi API **degraded nhưng còn phục vụ được** là healthy ở một mức, trong khi endpoint readiness nghiêm ngặt hơn.

Thiết kế healthcheck cần trả lời cụ thể:

1. **Mục tiêu**: kiểm tra process sống (liveness), sẵn sàng nhận request (readiness) hay một luồng nghiệp vụ quan trọng?
2. **Phạm vi**: probe kiểm tra localhost hay thực sự kiểm tra từ network caller?
3. **Tần suất và timeout**: `interval`, `timeout`, `retries`, `start_period` có phù hợp thời gian khởi động và độ trễ bình thường không?
4. **Mức tác động**: probe có phải request an toàn, nhẹ và không gây ghi dữ liệu? Một healthcheck nặng có thể làm hệ thống tệ hơn khi quá tải.
5. **Tính độc lập**: probe của API có bắt DB/worker phải healthy mọi lúc và vô tình tạo vòng chờ readiness không?

Healthcheck chỉ cung cấp tín hiệu để con người/công cụ điều phối sử dụng. **Docker Engine không mặc định restart container chỉ vì nó có trạng thái `unhealthy`.** Container có thể tiếp tục chạy, xử lý một số request hoặc liên tục trả lỗi cho tới khi có cơ chế phục hồi khác.

## 4. Đừng nhầm ba kiểu “restart”

Từ `restart` xuất hiện ở nhiều nơi nhưng có ngữ nghĩa khác:

### 4.1. `services.api.restart`: chính sách restart do Engine áp dụng

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    restart: unless-stopped
```

`restart: unless-stopped` là policy dành cho container: khi tiến trình thoát và thỏa điều kiện policy, Docker Engine có thể khởi động lại container. Nhưng nếu API vẫn chạy trong một vòng lặp và mọi request DB đều lỗi, policy không tự sửa connection pool hay ép restart chỉ vì DB unhealthy.

### 4.2. `depends_on.db.restart: true`: phụ thuộc được cập nhật do Compose điều phối

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 3600"]
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 8
```

Ở Compose V2 hỗ trợ tính năng, `depends_on.db.restart: true` có thể khiến Compose restart `api` sau một thao tác **cập nhật/restart dependency có chủ đích do Compose điều phối**. Đây không phải chính sách restart của Docker Engine và **không áp dụng cho các lần Docker Engine tự restart DB do crash**.

Ngay cả khi API được restart nhờ thao tác Compose tường minh, điều đó cũng **không chứng minh** API đã khôi phục mọi request hoặc dữ liệu. Cần probe, logs và smoke test thực tế. Khả năng hỗ trợ và chi tiết hành vi nên được xác minh theo phiên bản `docker compose version` đang sử dụng.

### 4.3. `docker compose restart api`: restart chính container API

`docker compose restart api` dừng rồi khởi động lại container hiện tại. Nó không tự đọc lại mọi thay đổi `environment`, mounts, networks hoặc image trong YAML để thay config container. Nếu sửa cấu hình Compose và cần áp dụng, dùng `docker compose up -d api` để Compose xác định có recreate hay không; `--force-recreate` nếu cần tạo mới một cách tường minh.

| Tình huống | Kỳ vọng từ `depends_on` | Cần làm thêm |
| --- | --- | --- |
| Lần đầu `up`, DB chưa healthy | API có `condition: service_healthy` được chờ trong thao tác Compose | Healthcheck DB phải thực sự kiểm tra readiness. |
| DB mất mạng sau khi API đã chạy | Không có cơ chế tái thực thi toàn bộ điều kiện dependency liên tục | Retry/reconnect, timeout, alert và phục hồi DB. |
| DB `unhealthy` nhưng process còn chạy | Không tự restart API hay DB theo mặc định chỉ vì health status | Điều tra probe, logs, saturation và tác động nghiệp vụ. |
| Engine tự restart DB do crash | `depends_on.restart: true` không tự bảo đảm restart API | Client chịu lỗi ngắn hạn và kết nối lại. |
| Người vận hành thay image/config DB qua Compose | Có thể có restart dependent theo `depends_on.restart: true` nếu hỗ trợ và áp dụng | Xác minh hành vi với phiên bản CLI, kiểm tra API sau triển khai. |
| API environment thay đổi trên host | `depends_on` không đưa biến mới vào container cũ | Recreate API sau khi xem `config`. |

## 5. Phòng lab: backend unhealthy không đồng nghĩa client bị dừng

Lab này minh họa rõ hai sự kiện **sau startup**:

- Tệp dấu hiệu readiness bị xóa khiến `backend` chuyển sang `unhealthy`, **trong khi HTTP server vẫn trả `200`**. Client vẫn có thể hoạt động.
- Container backend bị dừng thật khiến client gặp lỗi kết nối. Khi backend khởi động lại, client có retry nên tự phục hồi, **không cần `depends_on` liên tục kiểm tra để restart client**.

Bài lab chỉ dùng image `python:3.12-alpine`, Python standard library, hai service Compose và default network. Không publish port, không yêu cầu Dockerfile, registry riêng, secret hay volume. Có thể cần pull image lần đầu; cần Docker Engine/Desktop và Docker Compose V2 hỗ trợ `depends_on.condition: service_healthy`.

### Bước 1 — Tạo tệp `compose.yaml`

Trong thư mục thực hành riêng, tạo đúng một tệp `compose.yaml`:

```yaml
services:
  backend:
    image: python:3.12-alpine
    command:
      - sh
      - -ec
      - |
        echo "backend warming up"
        sleep 3
        : > /tmp/ready.flag
        exec python -u -m http.server 8000 --bind 0.0.0.0
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import os, urllib.request; assert os.path.isfile('/tmp/ready.flag'); urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).close()"
      interval: 3s
      timeout: 3s
      retries: 3
      start_period: 5s

  client:
    image: python:3.12-alpine
    depends_on:
      backend:
        condition: service_healthy
    command:
      - python
      - -u
      - -c
      - |
        from datetime import datetime, timezone
        import time
        import urllib.request

        while True:
            now = datetime.now(timezone.utc).isoformat()
            try:
                with urllib.request.urlopen("http://backend:8000/", timeout=2) as response:
                    print(f"{now} OK HTTP {response.status}", flush=True)
            except Exception as exc:
                print(f"{now} ERROR {type(exc).__name__}: {exc}", flush=True)
            time.sleep(2)
```

Ý nghĩa:

1. `backend` đợi vài giây rồi tạo `/tmp/ready.flag` và khởi động Python HTTP server trên `0.0.0.0:8000`.
2. Healthcheck backend kiểm tra **cả tệp dấu hiệu** và **một request HTTP từ localhost trong backend**. Xóa dấu hiệu sẽ làm healthcheck fail ngay cả khi HTTP vẫn trả lời.
3. `client` đợi backend healthy ở lần `up` ban đầu, sau đó gọi `http://backend:8000/` theo tên service và **cổng nội bộ**.
4. `client` có vòng lặp với timeout và xử lý lỗi. Nó **không exit khi một request lỗi**; ở lần thử tiếp theo, kết nối được mở lại.
5. Không dùng `depends_on.backend.restart: true` trong lab để quan sát rõ rằng thao tác dừng/start backend không tự thay container client.
6. Không khai báo `ports` vì hai container trao đổi trên default network, không phải từ host. Không khai báo named volume vì `/tmp/ready.flag` là dữ liệu thử nghiệm tạm.

Lệnh `python -u` khiến log được flush liên tục để dễ quan sát. Trong dự án thật, log cần gắn request ID/correlation ID và giới hạn thông tin nhạy cảm; lab không có secrets.

### Bước 2 — Kiểm tra cấu hình và dựng stack

```bash
docker context show
docker compose version
docker compose -p depends-runtime-lab -f compose.yaml config --quiet
docker compose -p depends-runtime-lab -f compose.yaml config
docker compose -p depends-runtime-lab -f compose.yaml up -d
docker compose -p depends-runtime-lab -f compose.yaml ps -a
```

Kỳ vọng lúc đầu backend khởi động sau bước `sleep` và đạt healthy; Compose đợi điều kiện trước khi start client. Dùng:

```bash
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=25 backend client
docker compose -p depends-runtime-lab -f compose.yaml ps -q client
```

Ghi lại **container ID của client**. Log client sẽ xuất hiện những dòng giống:

```text
2026-...+00:00 OK HTTP 200
2026-...+00:00 OK HTTP 200
```

Timestamp chỉ minh họa, không phải kết quả chính xác về thời điểm. Nếu client chưa chạy, kiểm tra trạng thái/healthcheck của backend và logs; không sửa `depends_on` thành dạng ngắn chỉ để vượt một healthcheck đang lỗi.

### Bước 3 — Ép healthcheck thất bại nhưng giữ HTTP còn chạy

Khi backend đã healthy, **xóa chỉ tệp marker trong container lab**:

```bash
docker compose -p depends-runtime-lab -f compose.yaml exec -T backend \
  sh -c 'rm -f /tmp/ready.flag'
```

Sau đủ các chu kỳ probe để trạng thái được cập nhật, xem:

```bash
docker compose -p depends-runtime-lab -f compose.yaml ps
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=15 client

docker compose -p depends-runtime-lab -f compose.yaml exec -T client \
  python -c "import urllib.request; print(urllib.request.urlopen('http://backend:8000/', timeout=2).status)"
```

Kết quả chủ đạo:

- `backend` có thể chuyển sang `unhealthy` **theo định nghĩa healthcheck** vì `/tmp/ready.flag` đã mất.
- `client` vẫn `running` và tiếp tục nhận `HTTP 200` từ backend, vì Python server không bị dừng. Container ID của client không đổi.
- `depends_on.condition: service_healthy` **không tự đóng băng client đang chạy** khi healthcheck backend đổi trạng thái.

Đây là ví dụ cố ý tạo sự khác biệt giữa **health signal** và **khả năng phục vụ request cụ thể**. Trong sản phẩm thật, healthcheck phải mô tả mức readiness phù hợp với hợp đồng dịch vụ; không dùng marker vô nghĩa làm healthcheck production.

Khôi phục dấu hiệu cho lần thử tiếp:

```bash
docker compose -p depends-runtime-lab -f compose.yaml exec -T backend \
  sh -c 'touch /tmp/ready.flag'

docker compose -p depends-runtime-lab -f compose.yaml ps
```

Sau các lần probe thành công, backend sẽ trở lại healthy. Compose không cần recreate client chỉ vì trạng thái health có thay đổi.

### Bước 4 — Dừng backend thật: client phải tự đối mặt lỗi mạng

```bash
docker compose -p depends-runtime-lab -f compose.yaml stop backend
docker compose -p depends-runtime-lab -f compose.yaml ps -a
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=25 client
docker compose -p depends-runtime-lab -f compose.yaml ps -q client
```

Khi backend bị stop, các lần gọi mới từ client thường tạo dòng `ERROR` — loại lỗi cụ thể có thể là DNS lookup failure, connection refused hoặc timeout tùy thời điểm và môi trường. **Đừng yêu cầu một thông báo lỗi duy nhất**: điều quan trọng là request tới backend không thành công, trong khi container client **vẫn running** và ID giữ nguyên.

Ở bước này, `depends_on` không restart backend, không tự chọn một backend mới và không khởi động lại client. Vòng lặp Python của client mới là thứ **giữ tiến trình chạy và thử lại** thay vì thoát ở lỗi đầu tiên.

### Bước 5 — Khởi động lại backend, quan sát client phục hồi

```bash
docker compose -p depends-runtime-lab -f compose.yaml start backend
docker compose -p depends-runtime-lab -f compose.yaml ps -a
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=35 client
docker compose -p depends-runtime-lab -f compose.yaml ps -q client
```

Khi backend hoạt động lại và HTTP server lắng nghe, những lần thử mới của client sẽ chuyển từ `ERROR` trở lại `OK HTTP 200`. Lệnh `start backend` **không tạo container backend mới** theo nghĩa recreate; nó khởi động container đã tồn tại. Client cũng không cần bị restart để hồi phục do mã thử nghiệm chủ động mở request mới và xử lý lỗi.

So sánh ID client đã ghi trước/sau dừng và khởi động lại backend. Nếu ID thay đổi, hãy xem có thao tác khác (ví dụ `up --force-recreate` hoặc policy của runtime) đã tác động ngoài quy trình lab hay không.

### Bước 6 — Dọn môi trường

```bash
docker compose -p depends-runtime-lab -f compose.yaml down
```

Lab không dùng named volume nên không có dữ liệu cần giữ trong Docker volume. Trong stack thật, không dùng `down --volumes` hoặc xóa database chỉ để chữa lỗi readiness; cần sao lưu và xác nhận tác động trước các lệnh xóa dữ liệu.

## 6. Khi nào startup dependency vẫn cần thiết?

Không nên hiểu giới hạn của `depends_on` là “bỏ hết `depends_on`”. Nó có giá trị rõ ràng khi ta cần **trật tự khởi động có điều kiện**:

| Tình huống | Cấu hình phù hợp | Vì sao vẫn cần cơ chế khác? |
| --- | --- | --- |
| API cần DB chấp nhận kết nối lần đầu | `condition: service_healthy` với healthcheck DB đúng | Sau startup, DB vẫn có thể mất mạng; cần retry/reconnect. |
| Worker cần broker đã ready | `condition: service_healthy`, nếu broker có healthcheck hợp lý | Queue có thể mất leader hoặc kết nối bị cắt sau đó. |
| API chỉ dùng schema sau migration | `service_completed_successfully` cho job migration | Migration cần versioning/idempotency, và schema có thể bị thay đổi độc lập. |
| Web frontend có thể phục vụ asset ngay cả khi API chậm | Có thể không cần chặn web vào API; thiết kế degraded UI | Browser cần xử lý lỗi API, timeout/retry phù hợp. |
| Sidecar chỉ cần service chính đã start | `service_started` nếu đúng yêu cầu | Sidecar phải chịu được service chính restart. |
| Công cụ debug tùy chọn | Cân nhắc profiles/`required: false` nếu CLI hỗ trợ | Phụ thuộc không bắt buộc không phải một bảo đảm availability. |

Lỗi phổ biến là lạm dụng `depends_on` để khai báo **tất cả quan hệ gọi nhau**. Hai service có thể cần liên lạc hai chiều ở runtime nhưng không cần chờ nhau healthy trước khi start. Ép chúng chờ lẫn nhau có thể tạo vòng phụ thuộc hoặc vòng chờ readiness.

### Tránh healthcheck phụ thuộc chéo tạo deadlock

```text
api healthcheck chỉ pass khi gọi được worker
worker chỉ được start khi api healthy
               │
               ▼
       Cả hai chờ nhau, không service nào tiến lên
```

Giải pháp thường là giữ healthcheck đo khả năng cốt lõi của **chính service**, cho service start với mức chức năng phù hợp, rồi retry đối tác còn thiếu. Nếu một dependency thực sự bắt buộc để phục vụ request, tách rõ startup gate cho dependency đó và giữ ứng dụng có khả năng hồi phục sau khi gate đã qua.

## 7. Thiết kế client chịu lỗi dependency sau startup

Trong sản phẩm thật, một client kết nối DB/API/broker phải có kế hoạch rõ ràng cho mất kết nối tạm thời; lab ở trên chỉ minh họa mức tối thiểu.

### 7.1. Timeout tường minh, retry có giới hạn

Một request có thể treo quá lâu nếu không đặt timeout; ngược lại, retry vô hạn có thể khiến API giữ request tới khi caller bỏ cuộc. Chọn **connect timeout**, **read/operation timeout** và tổng ngân sách retry theo yêu cầu của nghiệp vụ.

```text
Request tới dependency
  ├─ Thành công → trả kết quả
  └─ Lỗi
      ├─ Không được retry (auth sai, validation sai, xung đột logic...) → báo lỗi
      └─ Có thể hồi phục (timeout, mất kết nối tạm, 503...)
          ├─ Còn ngân sách thời gian/lần thử → đợi backoff + jitter → retry
          └─ Hết ngân sách → trả lỗi có kiểm soát, ghi metric/log
```

Không retry mù mọi lệnh **ghi dữ liệu không idempotent**: ví dụ thanh toán hoặc tạo đơn hàng có thể đã thành công ở server nhưng response bị timeout. Retry cần idempotency key, transaction hoặc cơ chế chống xử lý trùng tùy nghiệp vụ.

### 7.2. Reconnect, DNS và pool kết nối

Khi một container `db` hoặc `api` được recreate, IP Docker có thể thay đổi. Ứng dụng nên kết nối qua **tên service** trên network chung, ví dụ `db:5432`, không hard-code IP container. Nhưng tên DNS đúng cũng chưa đủ nếu connection pool giữ các socket đã chết. Cần cơ chế:

- Kiểm tra và loại bỏ connection không còn hợp lệ khỏi pool.
- Mở kết nối mới sau lỗi và phân giải lại tên theo chính sách runtime/DNS phù hợp.
- Giới hạn số request đồng thời, tránh tất cả replica reconnect cùng lúc khi dependency phục hồi.
- Phân biệt lỗi tạm thời với lỗi cấu hình sai như password, certificate hoặc schema không tương thích.

Không lấy việc `nslookup db` thành công trong một container làm bằng chứng connection pool của tiến trình đang chạy đã có thể sử dụng DB.

### 7.3. Backoff, jitter, circuit breaker và degraded mode

Backoff tăng dần và một lượng jitter nhỏ giúp hạn chế hiện tượng hàng trăm client cùng thử lại theo nhịp. Circuit breaker có thể tạm dừng các request tới dependency đang lỗi dồn dập để hệ thống phục hồi. Degraded mode cho phép một số chức năng tiếp tục hoạt động khi dependency không thiết yếu bị hỏng.

Những cơ chế này phải được thiết kế theo nghiệp vụ:

- API đọc dữ liệu có thể trả một bản cache còn giá trị trong giới hạn đã chấp nhận.
- Worker có thể tạm dừng lấy job mới, retry hoặc đưa job không xử lý được vào dead-letter queue.
- Đối với giao dịch không được phép mất, cần cơ chế xác nhận, deduplication và lưu trạng thái trước khi thử lại.
- Không dùng circuit breaker để lặng lẽ nuốt lỗi mà không có metric/alert.

Compose không tự cung cấp các chính sách này chỉ từ một cạnh `depends_on`.

### 7.4. Readiness của caller cần độc lập với hành vi restart của Docker

Ứng dụng có thể trả `503 Service Unavailable` trên endpoint nghiệp vụ hoặc readiness probe khi dependency thiết yếu mất, trong khi vẫn giữ process sống để retry. Trong Docker Compose local, điều này có thể làm container được gắn nhãn unhealthy nhưng **không tự chuyển traffic như một orchestrator có load balancing/readiness routing**. Một reverse proxy hoặc hệ thống điều phối thực tế phải được cấu hình để biết trạng thái upstream và loại bỏ endpoint không phục vụ được, nếu đó là yêu cầu kiến trúc.

## 8. Đánh giá tính sẵn sàng ở nhiều lớp, không chỉ healthcheck

Một hệ thống nhiều container cần phân biệt:

```text
Docker process          Container running?
  │
  ▼
Container probe         Docker healthcheck healthy?
  │
  ▼
Service listener        Port/API trả lời?
  │
  ▼
Dependency handshake    DB/broker/auth có kết nối hợp lệ?
  │
  ▼
Nghiệp vụ               Request thật có thành công?
  │
  ▼
Vận hành lâu dài        Tỷ lệ lỗi, latency, mất dữ liệu, recovery?
```

Nếu chỉ nhìn `docker compose ps`, bạn có thể bỏ qua một API đang trả lỗi 500 liên tục dù container running. Nếu chỉ gọi health endpoint trả 200, bạn có thể bỏ qua migration schema hoặc kết nối database thiếu quyền.

Một bộ quan sát tối thiểu cho stack dev/integration:

1. **Container state:** `docker compose ps -a` và exit code khi service dừng.
2. **Healthcheck:** trạng thái `starting/healthy/unhealthy`, history của probe và log tương ứng.
3. **Ứng dụng:** structured logs, request errors, kết nối database và queue.
4. **Smoke test qua network thật:** từ container caller gọi đúng tên service và cổng container, thay vì chỉ thử localhost bên backend.
5. **Recovery test:** dừng/restart dependency, đo xem caller có hồi phục mà không cần reset toàn bộ stack hay không.
6. **Dữ liệu:** kiểm tra transaction, idempotency và named volume/backup nếu sự cố có thể ảnh hưởng trạng thái bền vững.

Đối với hệ thống production, uptime/SLO cần được đo theo request thực tế và người dùng cuối, cùng với cảnh báo và quy trình on-call. Một file Compose không thể biến các thuộc tính vận hành này thành cam kết chỉ bằng khai báo startup dependencies.

## 9. Quy trình kiểm tra sau sự cố và các trường hợp dễ hiểu sai

| Triệu chứng | Điều thường bị hiểu sai | Kiểm tra/hành động thích hợp |
| --- | --- | --- |
| API start sau DB healthy nhưng sau đó lỗi kết nối | “`depends_on` phải giữ DB luôn khỏe” | Kiểm tra DB logs, mạng, pool; thêm retry/reconnect trong ứng dụng. |
| DB unhealthy, API vẫn running | “Compose hỏng vì không stop API” | Đây không phải hành vi mặc định của `depends_on`; đánh giá health và hành vi API thực tế. |
| DB healthcheck healthy nhưng API không đăng nhập được | “Healthy nghĩa là mọi credential đúng” | Healthcheck DB có thể chỉ test listener; thử handshake bằng account/quyền của API. |
| Engine tự restart DB, API không restart | “`depends_on.restart: true` là cascade restart tự động” | Trường này không bao gồm Engine-triggered restarts; cần reconnect. |
| API có `restart: always` nhưng vẫn trả 500 | “Restart policy phải sửa được mọi lỗi” | Process còn sống nên policy không phát huy; chẩn đoán app và dependency. |
| Sau `docker compose restart`, env vẫn cũ | “Restart sẽ đọc lại YAML/`.env`” | Recreate bằng `up -d` khi thay runtime config. |
| `healthcheck` luôn fail dù endpoint nghiệp vụ trả 200 | Probe sai path, quyền, timeout hoặc tiêu chí quá chặt | Thử chính command của probe và logs, sửa tiêu chí readiness. |
| `docker compose up -d` thành công nhưng test API fail | Startup xong chưa chứng minh end-to-end correctness | Chạy smoke test và kiểm tra logs/probes. |
| Client dùng IP backend cũ sau recreate | DNS/service discovery và socket cache không được xử lý | Dùng service name, loại bỏ connection cũ, reconnect với timeout. |
| Client tăng retry liên tục khiến backend quá tải | Không có backoff/jitter, quá nhiều replica reconnect cùng lúc | Giới hạn retry, concurrency, circuit breaker và observability. |
| Chặn startup API theo worker healthy và worker chờ API | Vòng phụ thuộc / vòng readiness | Phá cạnh không cần thiết, đưa dependency vào runtime retry hoặc tách bootstrap. |
| Migration job exit 0 nhưng schema đổi sai về sau | “`service_completed_successfully` đảm bảo schema mãi đúng” | Quản lý migration version, quyền, backup và test schema trên mỗi release. |

### Lệnh chẩn đoán dành cho lab

```bash
# Cấu hình mong muốn (không chứng minh runtime luôn ready)
docker compose -p depends-runtime-lab -f compose.yaml config --quiet
docker compose -p depends-runtime-lab -f compose.yaml config

# Tình trạng containers và log sau sự cố
docker compose -p depends-runtime-lab -f compose.yaml ps -a
docker compose -p depends-runtime-lab -f compose.yaml logs --tail=50 backend client

# ID container backend (thay CONTAINER_ID bằng giá trị thực)
docker compose -p depends-runtime-lab -f compose.yaml ps -q backend
docker inspect CONTAINER_ID --format '{{json .State.Health}}'
```

`docker inspect ... .State.Health` cung cấp tình trạng probe của container có healthcheck và lịch sử gần đây, **không thay một phép thử nghiệp vụ end-to-end**. Nếu probe/log chứa URL nội bộ, token hoặc mật khẩu, không đưa nguyên output vào CI artifact/ticket công khai.

Lệnh `docker compose up -d --wait` (khi bản Compose hỗ trợ) có thể chờ các service được chọn đạt trạng thái running/healthy trong một giới hạn do CLI hỗ trợ. Nhưng `--wait` cũng là **một bước đồng bộ tại thời điểm triển khai**, không phải subscription giám sát hoặc bảo đảm availability liên tục. Sau khi lệnh kết thúc, vẫn cần giám sát và phục hồi.

## 10. Kế hoạch kiểm thử availability cho môi trường phát triển và CI

Kiểm thử mỗi service start thành công chưa đủ cho một stack tích hợp. Một quy trình có chủ đích nên gồm hai pha:

### Pha A — Startup correctness

1. Dùng đúng Compose project name, Docker context và tập `-f`/profiles.
2. Chạy `docker compose ... config --quiet` để bắt lỗi YAML/nội suy.
3. Khởi động các service với điều kiện `depends_on` đúng: `service_started`, `service_healthy` hoặc `service_completed_successfully` theo nhu cầu.
4. Xem `ps -a`, healthcheck, logs và kết quả one-shot jobs.
5. Chạy smoke test qua network thật; xác nhận API/DB/broker đáp ứng thao tác cần thiết.

### Pha B — Recovery correctness

1. Ghi nhận container ID của caller và trạng thái baseline.
2. Tạo một sự cố có kiểm soát trên **đúng project thử nghiệm**: stop/restart backend, làm healthcheck fail hoặc tạm làm backend không sẵn sàng.
3. Xác nhận caller **không chỉ phụ thuộc vào thứ tự startup**: log lỗi có giới hạn, tiếp tục sống hoặc fail theo đúng chính sách, không tạo retry storm.
4. Khôi phục backend, đo việc caller reconnect và request thực tế thành công trở lại.
5. Xác nhận không mất hoặc xử lý trùng dữ liệu, nhất là queue và transaction.
6. Dọn resource trong đúng project, giữ dữ liệu/volume khi cần điều tra; không prune toàn daemon.

### Tài liệu hóa kỳ vọng thay vì đoán

| Điều kiện | Kỳ vọng thử nghiệm | Minh chứng |
| --- | --- | --- |
| DB chưa ready lúc `up` | API chỉ start sau health gate nếu đã khai báo | Timeline status/log và healthcheck. |
| DB unhealthy sau `up` | API không tự biến mất chỉ vì một health status | Container ID và `ps`. |
| Backend thật sự bị stop | Client báo lỗi trong khoảng sự cố, không treo vô hạn | Timeout và log request lỗi. |
| Backend quay lại | Client kết nối lại trong ngân sách phục hồi mong muốn | HTTP/DB smoke test, metric latency/retry. |
| Backend được recreate, IP thay đổi | Client dùng tên service và làm mới connection | Quan sát request thành công sau recreate. |
| Job migration thất bại | Không cho API chạy với trạng thái schema không xác nhận | Exit code migration, kiểm tra pipeline/dependency. |
| Cấu hình env thay đổi | Container được recreate để nhận config mới khi cần | `config`, ID container, biến runtime không nhạy cảm. |

Giá trị thời gian phục hồi, số lần retry và timeout nên được đặt theo yêu cầu thực tế và kiểm thử tải, không mặc định một con số phù hợp mọi hệ thống. Docker Compose phục vụ tốt dev và kiểm thử tích hợp nhưng **không thay thế mọi tính năng tự phục hồi/high availability của một nền tảng orchestration chuyên dụng**.

## 11. Checklist và câu hỏi tự kiểm tra

- [ ] Biết `depends_on` chỉ áp dụng các ràng buộc khởi động/shutdown trong thao tác Compose, không bảo đảm liên tục mọi dependency healthy.
- [ ] Phân biệt `service_started`, `service_healthy` và `service_completed_successfully` theo điều kiện startup thực sự cần.
- [ ] Hiểu `running`, `healthy` và thành công của một request nghiệp vụ là ba bằng chứng khác nhau.
- [ ] Không giả định container unhealthy sẽ được Docker restart tự động.
- [ ] Phân biệt `services.<name>.restart`, `depends_on.<dependency>.restart` và lệnh `docker compose restart`.
- [ ] Thiết kế healthcheck có ý nghĩa và không tạo vòng chờ readiness giữa các service.
- [ ] Có timeout, retry có giới hạn và backoff/jitter, tránh retry không an toàn của thao tác ghi dữ liệu.
- [ ] Biết ứng dụng cần reconnect, làm mới DNS/connection pool khi backend bị recreate.
- [ ] Kiểm thử cả sự cố **sau startup**, không chỉ kiểm tra `docker compose up -d` trả về thành công.
- [ ] Biết kiểm tra container state, probe, logs và smoke test từ container gọi tới backend.
- [ ] Không xóa named volume, mở public port hoặc thay secrets tùy tiện để sửa lỗi liên kết phụ thuộc.

**Câu hỏi 1:** `api` được start sau khi `db` healthy, nhưng sau đó DB bị dừng. Compose có tự động dừng API không? **Không theo mặc định**. Quan hệ `depends_on` không phải bộ giám sát availability liên tục; API phải chịu lỗi kết nối hoặc có chính sách fail phù hợp.

**Câu hỏi 2:** Backend chuyển `unhealthy` nhưng vẫn trả HTTP `200` cho client. Điều này có mâu thuẫn không? **Không nhất thiết**. Probe có thể kiểm tra một tiêu chí khác với request cụ thể; cần xem định nghĩa healthcheck và ý nghĩa của readiness.

**Câu hỏi 3:** Cấu hình `depends_on.db.restart: true` có bảo đảm API restart khi DB container bị Docker Engine tự restart vì crash không? **Không**. Nó liên quan các cập nhật/restart được Compose điều phối theo khả năng của CLI, không bao gồm mọi sự cố runtime.

**Câu hỏi 4:** Vì sao một API có restart policy `always` vẫn có thể trả lỗi 500 liên tục khi DB không kết nối được? **Vì process API có thể vẫn đang chạy**, nên Docker không có lý do áp dụng restart policy; cần xử lý dependency ở lớp ứng dụng và giám sát.

**Câu hỏi 5:** Có nên tự động retry một request tạo đơn hàng sau timeout mà không có idempotency key không? **Không nên retry mù**. Server có thể đã tạo đơn thành công trước khi response bị mất, khiến retry tạo dữ liệu trùng.

**Câu hỏi 6:** Sau khi `docker compose up -d --wait` kết thúc thành công, có thể kết luận cả stack sẽ luôn sẵn sàng không? **Không**. Đó chỉ là kiểm tra trạng thái ở thời điểm triển khai; cần smoke test, metrics, cảnh báo và thử phục hồi từ lỗi thực tế.

**Kết luận:** `depends_on` giúp Compose **đợi đúng điều kiện để bắt đầu**, không làm các dependency trở nên bất tử và không thay ứng dụng quản lý kết nối trong suốt vòng đời. Để stack nhiều container vận hành đáng tin cậy, hãy kết hợp một đồ thị khởi động không có chu trình, healthcheck đúng vai trò, timeout/retry/reconnect an toàn, kiểm thử gián đoạn sau startup và quy trình quan sát/khôi phục. Đây mới là cách đánh giá tính sẵn sàng thực tế thay vì suy luận từ một lần `up` thành công.
