# Chờ healthcheck bằng điều kiện phù hợp trong depends_on

## Mục tiêu học tập

Sau khi hoàn thành bài này, bạn có thể:

- Phân biệt **container đã được khởi động** với **dịch vụ thực sự sẵn sàng** để tránh lỗi race condition giữa API, database, cache và tác vụ khởi tạo.
- Chọn đúng ba điều kiện của Docker Compose `depends_on`: `service_started`, `service_healthy` và `service_completed_successfully`.
- Tạo `healthcheck` phản ánh **readiness tối thiểu**, có timeout, ít gây tải và không làm thay đổi dữ liệu nghiệp vụ.
- Giải thích `interval`, `timeout`, `retries`, `start_period`, exit code, trạng thái `starting`/`healthy`/`unhealthy` và cách Compose dùng chúng.
- Dùng `docker compose config`, `ps`, `logs`, `docker inspect` và `docker compose up --wait` để kiểm tra thứ tự khởi động bằng bằng chứng.
- Hiểu giới hạn của `depends_on`: **điều phối giai đoạn khởi động**, không bảo đảm dependency luôn hoạt động và không thay thế retry/backoff của ứng dụng.
- Phân biệt `depends_on.<service>.restart: true` với `restart: unless-stopped` hoặc `restart: on-failure`.
- Thực hành với hai service Python: dependency khởi động chậm và client chỉ được khởi động sau khi dependency `healthy`; kiểm chứng cấu hình sai và tình huống dependency hỏng sau startup.
- Áp dụng pattern phù hợp cho PostgreSQL, Redis, các job migration một lần và quy trình triển khai an toàn.

## 1. Bài toán: container chạy trước khi dependency sẵn sàng

Giả sử một ứng dụng gồm:

- `api` nhận HTTP request và cần đọc dữ liệu từ PostgreSQL.
- `db` là PostgreSQL, cần thời gian khởi tạo data directory, mở listener và hoàn thành một số bước initialization.
- `cache` là Redis, có thể khởi động nhanh hơn database.

Docker Compose có thể tạo và khởi động `db` trước `api`. Nhưng thời điểm process Postgres **đã được start** không đồng nghĩa Postgres **đã sẵn sàng nhận kết nối hoặc đáp ứng truy vấn**.

~~~mermaid
sequenceDiagram
    participant Compose
    participant DB as db container
    participant API as api container
    Compose->>DB: Start
    DB-->>Compose: Process running
    Compose->>API: Start (depends_on dạng ngắn)
    API->>DB: Kết nối DB ngay
    DB--xAPI: Connection refused / đang khởi tạo
    Note over DB: Một lúc sau DB mới ready
~~~

Thông điệp lỗi có thể là:

~~~text
Connection refused: db:5432
Database is starting up
OperationalError: connection could not be established
~~~

Thay `localhost` bằng hostname service `db` là cần thiết để kết nối qua Compose network, nhưng **chưa đủ** để giải quyết race condition: endpoint đúng vẫn có thể chưa sẵn sàng.

**Giải pháp tại thời điểm khởi động:** định nghĩa `healthcheck` phù hợp trên `db` và đặt điều kiện `service_healthy` cho `api`. **Giải pháp khi hệ thống đang chạy:** ứng dụng vẫn cần timeout, retry/backoff, phục hồi kết nối và xử lý dependency outage.

## 2. Docker Compose thực sự chịu trách nhiệm gì?

Compose mô tả và quản lý **một project nhiều service**, với image, container, network, volume, biến môi trường và quan hệ phụ thuộc. `depends_on` giúp Compose quyết định thứ tự các service được tạo/khởi động và thứ tự dừng/xóa phù hợp.

Tuy nhiên Compose **không thể tự biết** một ứng dụng đã sẵn sàng trả request chỉ vì container process đã được tạo. Docker Engine chỉ quan sát trạng thái process/container nếu không có healthcheck.

| Tầng | Nguồn bằng chứng | Điều có thể kết luận |
| --- | --- | --- |
| Container được tạo | `docker compose ps -a` | Docker đã tạo đối tượng container. |
| Container đang chạy | `State.Running=true` | Process chính đang chạy. |
| Healthcheck trả thành công | `State.Health.Status=healthy` | Điều kiện mà probe **được lập trình để kiểm tra** đang đạt. |
| Dịch vụ ready cho workload | API/DB readiness contract và kiểm thử thích hợp | Có thể tiếp nhận loại công việc được định nghĩa. |
| Hoạt động production thực tế | Metrics, logs, truy vấn, synthetic monitoring và SLO | Đường phục vụ người dùng đang hoạt động theo yêu cầu. |

**Không đồng nhất “healthy” với “toàn bộ hệ thống chắc chắn đúng”.** Một probe chỉ đọc trạng thái local không chứng minh reverse proxy, TLS, quyền truy cập, schema và mọi nghiệp vụ đều hoạt động.

## 3. Ba giá trị `depends_on.condition` cần nhớ

Compose hỗ trợ `depends_on` dạng dài với các điều kiện:

| Điều kiện | Compose đợi điều gì? | Tình huống phù hợp |
| --- | --- | --- |
| `service_started` | Dependency đã được khởi động. | Dependency không cần readiness gating, hoặc client tự retry từ đầu. |
| `service_healthy` | Dependency báo `healthy` theo Docker healthcheck. | API phụ thuộc DB/cache/service cần sẵn sàng tối thiểu ở startup. |
| `service_completed_successfully` | Dependency là tác vụ chạy một lần và kết thúc thành công (exit code 0). | Migration/schema/bootstrap job phải hoàn tất trước khi API bắt đầu. |

### Không chọn dựa trên tên service

Một service mang tên `db` không tự động cần `service_healthy` trong mọi kiến trúc. Nếu client có cơ chế retry mạnh và không cần chặn khởi động, `service_started` có thể đủ. Ngược lại, một service tên `worker` có thể bắt buộc đợi event broker ready.

Quy tắc chọn:

1. **Chỉ cần thứ tự start?** → `service_started`.
2. **Cần một dependency dài hạn sẵn sàng ngay khi start?** → `service_healthy`.
3. **Cần một job thực hiện xong trước khi start?** → `service_completed_successfully`.

Không dùng `service_completed_successfully` cho database/server chạy liên tục: một server bình thường không nên kết thúc bằng exit 0 để “báo ready”.

## 4. `depends_on` dạng ngắn: chỉ giải quyết thứ tự, không đợi readiness

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db

  db:
    image: postgres:17-alpine
~~~

Ở đây Compose đảm bảo `db` được start trước `api`. Nó **không đảm bảo** Postgres đang chấp nhận kết nối khi `api` bắt đầu.

Tương đương về điều kiện khởi động:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_started
~~~

**Đừng dựa vào thứ tự dòng trong YAML**: việc khai báo `api` trước hay sau `db` không phải hợp đồng readiness. Quan hệ phụ thuộc là thông tin Compose dùng để quyết định thứ tự.

### Điều gì xảy ra nếu DB mất 20 giây để ready?

- `db` có thể ở trạng thái `Up` sau vài trăm mili giây.
- `api` được khởi động, thử truy vấn đầu tiên và thất bại.
- Nếu `api` tự thoát khi connect thất bại và không có retry/restart policy, container có thể nằm ở trạng thái `Exited`.
- Nếu có retry, API có thể tự phục hồi sau khi DB sẵn sàng.

Sự cố kiểu này phụ thuộc tốc độ máy, ổ đĩa, dữ liệu database và timing, nên có thể **không tái hiện trên laptop nhanh** nhưng thường lộ ra ở CI hoặc production dưới tải.

## 5. `service_healthy`: đợi tín hiệu readiness đã được định nghĩa

Cấu hình chủ đạo của bài:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: lab-only-change-me
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s
~~~

Đây là cấu hình **minh họa**, chưa phải hệ thống production. `example/api:1.0` chỉ là placeholder; mật khẩu chỉ dùng trong lab. Trong vận hành thật, dùng Docker secrets/secret manager và chính sách backup, network, health, migration phù hợp.

Trong mô hình trên:

1. Compose tạo và khởi động `db`.
2. Docker Engine thực thi healthcheck **bên trong container DB**.
3. Chỉ khi `db` chuyển sang `healthy`, Compose mới cho `api` tiếp tục bước tạo/khởi động theo quan hệ phụ thuộc.
4. Nếu probe liên tục thất bại, dependency **không thỏa điều kiện**; Compose có thể báo lỗi vì container `unhealthy`. Không được mặc định cho rằng `api` đã được chạy.

~~~mermaid
sequenceDiagram
    participant Compose
    participant DB as db
    participant Health as DB healthcheck
    participant API as api
    Compose->>DB: Start
    loop Trong quá trình startup
      Health->>DB: pg_isready / readiness probe
      DB-->>Health: Chưa ready hoặc ready
    end
    Health-->>Compose: healthy
    Compose->>API: Create & start
    API->>DB: Kết nối ở thời điểm DB ready
    DB-->>API: Chấp nhận kết nối
~~~

**Lưu ý:** `pg_isready` chủ yếu cho biết Postgres đang chấp nhận kết nối. Nó **không xác minh đầy đủ** rằng API có đúng credentials, schema đã migrate, dữ liệu có sẵn hoặc truy vấn nghiệp vụ thành công. Nếu API phụ thuộc vào schema cụ thể, hãy có **migration job** và/hoặc readiness contract phù hợp.

## 6. Vì sao phải khai báo healthcheck ngay trên dependency?

`depends_on.condition: service_healthy` chỉ có giá trị khi dependency có một **healthcheck hiệu lực**. Nếu image/container không định nghĩa HEALTHCHECK và Compose không có `healthcheck` tương ứng, không có tín hiệu `healthy` mà Compose có thể dùng để thỏa điều kiện.

Ví dụ **không đủ**:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: example/cache-without-healthcheck:1.0
~~~

Không được nghĩ rằng Compose tự kiểm tra TCP port hoặc tự gọi URL `/health` chỉ vì tên điều kiện là `service_healthy`.

### Healthcheck có thể đến từ hai nơi

1. **Dockerfile `HEALTHCHECK`** trong image; runtime sẽ kế thừa khi container được tạo, trừ khi có override hoặc disable phù hợp.
2. **`services.<service>.healthcheck`** trong Compose; Compose đưa cấu hình healthcheck tới container theo cấu hình project.

Khi muốn thay đổi đường probe/tần suất cho một môi trường, có thể override qua Compose. Khi dùng nhiều file `-f`, phải kiểm tra kết quả **sau merge** bằng `docker compose config`.

## 7. Healthcheck nào nên dùng cho `service_healthy`?

Điều kiện `service_healthy` phụ thuộc chất lượng của **probe**, chứ không chỉ cú pháp Compose.

**Nên kiểm tra:** dependency đã đáp ứng mức sẵn sàng tối thiểu cần cho consumer.

**Không nên:** gọi một workflow E2E nặng mỗi 3 giây, tạo bản ghi thử, chạy migration, drain queue, gửi email hoặc thực hiện giao dịch thanh toán.

| Mục tiêu | Ví dụ probe phù hợp | Điểm giới hạn |
| --- | --- | --- |
| HTTP service đã init | `GET /health/ready` trả 200 với timeout hữu hạn. | Không mặc định đảm bảo mọi request nghiệp vụ thành công. |
| PostgreSQL chấp nhận kết nối | `pg_isready` với host/DB/user phù hợp. | Không xác minh schema, authorization hay transaction phức tạp. |
| Redis sẵn sàng trả lệnh | `redis-cli ping` trả `PONG` khi xác thực được. | Không chứng minh cache data đúng hay mọi persistence setting. |
| Worker có heartbeat | Đọc trạng thái local được cập nhật bởi worker. | Phải xét heartbeat freshness, tránh báo healthy mãi từ dữ liệu cũ. |
| Một job migration đã xong | **Không dùng healthcheck**; dùng `service_completed_successfully`. | Job phải có exit code đáng tin cậy và chạy an toàn. |

### Liveness và readiness có thể khác nhau

Nếu process HTTP vẫn hoạt động nhưng chưa load cấu hình xong:

~~~text
GET /health/live  -> 200
GET /health/ready -> 503
~~~

Với `service_healthy` dùng cho dependency startup, nhiều trường hợp nên chọn **readiness** thay vì chỉ liveness. Nếu chọn `/health/live`, Compose có thể khởi động consumer quá sớm.

**Không nhầm với orchestrator khác:** Docker Compose không cung cấp một bộ liveness/readiness/startup probes độc lập giống Kubernetes. Docker healthcheck cho một container là một tín hiệu health; cần chọn **hợp đồng** phù hợp.

## 8. `healthcheck.test`: CMD, CMD-SHELL và exit code

Ví dụ trong Compose:

~~~yaml
services:
  api:
    image: example/ready-api:1.0
    healthcheck:
      test: ["CMD", "/app/health-probe"]
      interval: 10s
      timeout: 2s
      retries: 3
      start_period: 20s
~~~

Hai dạng thông dụng:

| Cú pháp | Cách thực thi | Lưu ý |
| --- | --- | --- |
| `test: ["CMD", "program", "arg"]` | Exec form, không dựa vào cú pháp shell. | Program phải có trong image và có thể chạy. |
| `test: ["CMD-SHELL", "command \|\| exit 1"]` | Chạy thông qua shell mặc định của container. | Image phải có shell; chú ý quote, biến môi trường, exit code. |
| `test: "command"` | String thường được dùng như shell form. | Dễ nhầm interpolation và escaping; nên dùng rõ ràng khi cần. |

**Exit code:**

- `0`: healthcheck thành công.
- `1`: healthcheck thất bại.
- `2`: mã reserved theo Docker HEALTHCHECK; không dùng làm tín hiệu tùy ý.

Nếu gọi HTTP từ probe, cần chuyển đúng HTTP status/timeout sang exit code. Ví dụ `curl -fsS` có hành vi fail với HTTP 4xx/5xx; chỉ `curl` không có các cờ phù hợp có thể in trang lỗi nhưng vẫn trả exit code không như mong đợi.

### Không được giả định image tối giản có `curl`

Các image `scratch`/distroless hoặc image build riêng có thể không chứa `/bin/sh`, `wget` hay `curl`. Khi đó, healthcheck dạng:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -f http://localhost:8080/ready || exit 1"]
~~~

có thể liên tục thất bại với `command not found`, **dù server vẫn chạy tốt**.

Đóng gói một probe binary/script nhỏ phù hợp với image, hoặc dùng công cụ đã có sẵn. Đừng cài package trong **mỗi lần** healthcheck.

## 9. Ý nghĩa các tham số thời gian

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/health_probe.py"]
  interval: 5s
  timeout: 2s
  retries: 3
  start_period: 15s
~~~

| Trường | Điều chỉnh | Sai lầm phổ biến |
| --- | --- | --- |
| `interval` | Tần suất kiểm tra theo cơ chế lịch của Docker. | Quá dày gây tải khi số replica lớn. |
| `timeout` | Giới hạn thời gian một lần check. | Quá ngắn gây false unhealthy; quá dài làm phát hiện lỗi chậm. |
| `retries` | Số lần thất bại liên tiếp để đánh dấu unhealthy. | Quá ít làm trạng thái chập chờn khi có latency spike. |
| `start_period` | Grace cho các kết quả thất bại ở giai đoạn startup. | Tưởng là thời gian Docker **không chạy probe**. |
| `start_interval` | Khoảng kiểm tra riêng lúc startup, khi Compose/Engine hỗ trợ. | Cấu hình trên phiên bản chưa hỗ trợ hoặc tần suất quá lớn. |

### `start_period` không có nghĩa “ngủ rồi mới kiểm tra”

Trong start period, Docker **vẫn có thể thực thi probe**. Những lần thất bại trong grace chưa tính theo cơ chế retry dẫn đến unhealthy; **nếu đã thành công một lần**, các thất bại tiếp theo có thể được tính vào chuỗi failure.

Vì thế:

- Đặt grace đủ dài cho hoạt động khởi tạo thường lệ.
- Thiết kế readiness thực sự trả fail khi chưa sẵn sàng.
- Không dùng start period quá dài để che lỗi kết nối/config không thể phục hồi.
- Khi nhiều service cần start, đo bằng logs và thời điểm health chuyển trạng thái, không chỉ công thức interval × retries.

### Phối hợp timeout trong script

Nếu Docker `timeout: 2s`, script gọi HTTP nên đặt timeout nội bộ thấp hơn, ví dụ `1s`. Nếu script không có timeout, tiến trình probe có thể bị kill bởi deadline bên ngoài mà không dọn resource hoặc in nguyên nhân ngắn gọn.

Không retry vô hạn trong probe; Docker đã có interval/retries ở lớp giám sát.

## 10. Vì sao healthcheck cần nhẹ và không làm thay đổi dữ liệu?

Một probe chạy mỗi 5 giây trên 100 replica tương đương khoảng **20 lần probe/giây** trong trung bình. Nếu mỗi probe tạo ba query database hoặc call upstream, hệ thống có thể chịu hàng chục request dependency mỗi giây **không đến từ người dùng**.

~~~text
Số probe/giây ≈ số replica / interval giây
Số request dependency/giây ≈ replica × số call mỗi probe / interval giây
~~~

### Không nên

~~~text
Healthcheck:
  - tạo connection database mới
  - SELECT COUNT(*) FROM huge_table
  - ghi health_checked_at vào bảng production
  - lấy một message queue rồi ack
  - gọi payment gateway
~~~

### Nên

~~~text
Healthcheck:
  - đọc trạng thái initialization của chính process
  - gọi HTTP /ready nhẹ, timeout ngắn
  - chỉ kiểm tra một dependency thiết yếu theo cách bounded nếu bắt buộc
  - trả exit 0 hoặc 1, không in secret
~~~

Một healthcheck đọc `SELECT 1` có thể rẻ hơn query lớn, nhưng nếu **mỗi lần check đều mở kết nối DB mới** trên rất nhiều replica thì vẫn có chi phí. Không bắt buộc probe readiness phải gọi mọi dependency khi ứng dụng đã có health/connection state đáng tin cậy với giới hạn độ cũ.

## 11. Cấu hình PostgreSQL: `pg_isready` và giới hạn của nó

Ví dụ tối thiểu cho môi trường học tập:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD: lab-not-production
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

**Cú pháp `$${POSTGRES_USER}` có chủ đích:** Trong Compose file, viết `$$` để escape một dấu `$`, giúp shell **bên trong container** đọc biến môi trường `POSTGRES_USER`/`POSTGRES_DB`. Nếu viết `${POSTGRES_USER}`, Compose có thể nội suy từ môi trường host trước khi tạo container.

`pg_isready` cho biết server PostgreSQL có khả năng chấp nhận kết nối ở mức probe, **không xác minh đầy đủ** mật khẩu, quyền truy cập schema, migration hay điều kiện nghiệp vụ.

### Khi schema chưa được tạo

Giả sử database healthy nhưng bảng `orders` chưa tồn tại. API có thể start và lỗi ngay ở query đầu tiên. Cần thêm **migration job đã được kiểm chứng**, không ép healthcheck chạy schema migration định kỳ.

### Cảnh báo secrets

Mật khẩu trong YAML trên chỉ nhằm minh họa; không commit credential thật vào Git. Sử dụng secret manager, `POSTGRES_PASSWORD_FILE` với Docker secrets khi phù hợp, hạn chế log và phân quyền dữ liệu ở môi trường thật.

## 12. Redis: `redis-cli ping` và dịch vụ readiness

Ví dụ service cache trong môi trường lab không bật xác thực:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  worker:
    image: example/worker:1.0
    depends_on:
      cache:
        condition: service_healthy
~~~

Mục tiêu của `redis-cli ping` là xác minh Redis trả lời lệnh phù hợp (thường là `PONG`). Redis có thể chưa có dữ liệu cache hoặc đang cấu hình persistence/replication khác; healthcheck này không chứng minh toàn bộ workload sẽ đạt SLO.

**Nếu Redis cần xác thực hoặc TLS**, phải thiết kế healthcheck tương ứng để không nhúng mật khẩu vào dòng lệnh/Compose file công khai. Không nới quyền Redis hoặc tắt authentication chỉ để `ping` thành công.

### Khi cache không phải dependency thiết yếu

Nếu API có thể chạy degraded khi cache lỗi, điều kiện cứng `service_healthy` có thể không phù hợp: một cache không healthy tại thời điểm startup sẽ chặn API dù API vẫn có thể xử lý request bằng database. Hãy xác định **dependency bắt buộc** và **dependency tùy chọn** theo yêu cầu phục vụ thật.

## 13. `service_completed_successfully`: job phải hoàn tất mới start ứng dụng

Một số dependency không phải server chạy mãi mà là **job một lần**, ví dụ migration hoặc seed data có kiểm soát.

~~~yaml
services:
  db:
    image: postgres:17-alpine
    # Cấu hình credentials, volume và healthcheck trong dự án thật.
    healthcheck:
      test: ["CMD", "pg_isready"]
      interval: 5s
      timeout: 3s
      retries: 5

  migrate:
    image: example/migration-runner:1.0
    command: ["./migrate", "up"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

Các image `example/...` là **placeholder** và ví dụ chưa chứa cấu hình database hoàn chỉnh. Mục đích là cho thấy dependency chain:

~~~mermaid
flowchart LR
    DB["db: service_healthy"] --> MIG["migrate: chạy một lần<br/>exit code 0"]
    MIG --> API["api: bắt đầu"]
~~~

Nếu migration trả **exit code khác 0**, điều kiện `service_completed_successfully` không được thỏa. API không nên mặc nhiên được coi có schema hoàn chỉnh.

**Bảo mật/nhất quán:**

- Migration phải có khả năng kiểm soát chạy lặp, rollback/backup và lock theo DB/framework.
- Không chạy migration bên trong `healthcheck`: nó được chạy liên tục, có thể đồng thời trên nhiều replica và tạo side effect.
- Một job tạo bảng thành công cũng không bảo đảm API kết nối lại được mãi; client cần xử lý lỗi sau startup.
- Với stack thực tế, phải cấu hình version, credentials và migration image được phép trước khi chạy.

## 14. `restart: true` trong `depends_on` khác restart policy

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:17-alpine
    healthcheck:
      test: ["CMD", "pg_isready"]
      interval: 5s
~~~

Trong **`depends_on.db.restart: true`**, Compose có thể restart service `api` sau khi `db` được restart hoặc cập nhật bởi một **thao tác Compose rõ ràng**, ví dụ `docker compose restart db`. Cơ chế này **không** được áp dụng cho mọi lần database crash rồi được Docker runtime tự restart.

Phân biệt:

| Trường | Phạm vi | Ví dụ hiệu lực |
| --- | --- | --- |
| `api.depends_on.db.restart: true` | Quan hệ dependency khi Compose thực hiện thao tác cập nhật/restart dependency. | Có thể restart API khi người vận hành `docker compose restart db`. |
| `api.restart: unless-stopped` | Docker Engine/container restart policy khi process/container dừng theo quy tắc runtime. | Restart API sau khi process chính chết nếu điều kiện policy thỏa. |
| `db.restart: on-failure` | Runtime policy của chính DB. | Restart DB khi container exit nonzero theo chính sách. |
| `depends_on.db.condition: service_healthy` | Điều kiện startup chờ DB healthy. | Chặn start API cho tới khi DB đạt probe. |

**Điều `restart: true` không có nghĩa:** “mỗi khi `db` thành `unhealthy`, Compose sẽ liên tục restart `api`”. Compose không phải một controller tự động giám sát/reconcile trạng thái dependency theo cách ấy.

### Lưu ý phiên bản

`depends_on.<dependency>.restart` dạng dài được tài liệu Compose ghi nhận từ Docker Compose **2.17.0**; `required` từ **2.20.0**. Kiểm tra `docker compose version` trên hệ thống thực và tài liệu phiên bản đang dùng.

## 15. `required: false` có phải một cách bỏ qua healthcheck?

Compose hỗ trợ lựa chọn `required: false` trong long-form `depends_on` ở các phiên bản hỗ trợ:

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      analytics:
        condition: service_started
        required: false

  analytics:
    image: example/analytics:1.0
    profiles: ["analytics"]
~~~

Với dependency được đánh dấu không bắt buộc, Compose có thể chỉ cảnh báo khi dependency chưa được khởi động/sẵn có, thay vì coi đó là lỗi chặn. Đây là chính sách **dependency optional**, không phải lời khuyên dùng healthcheck kém chính xác.

Khi optional service có thể vắng mặt, ứng dụng **phải được lập trình để hoạt động degraded**. Nếu code vẫn crash khi `analytics` không có, `required: false` chỉ chuyển lỗi từ Compose sang runtime.

**Không lạm dụng:** Đừng đổi DB bắt buộc thành optional chỉ để một lệnh `docker compose up` xanh. Sửa hợp đồng dependency hoặc healthcheck trước.

## 16. Lab: tái hiện ứng dụng khởi động sau healthcheck

Lab sử dụng **hai service Python** không cần database thật:

- `gate`: HTTP server listen ngay nhưng trả `503 Not Ready` trong khoảng 12 giây đầu; sau đó trả `200 Ready`.
- `api`: chương trình khách truy vấn `http://gate:8080/ready` **một lần khi khởi động**, báo thành công nếu gate ready; nếu không ready sẽ exit nonzero.

`depends_on: condition: service_healthy` giúp API chỉ được start khi gate chuyển sang healthy. Cách này **cô lập đúng khái niệm startup readiness**, không pha trộn lỗi credential/schema của database.

**Điều kiện lab:** Docker Engine Linux containers trên máy học tập được cấp quyền; có thể pull `python:3.12-alpine`; đủ quyền build image; không dùng Docker context production. Lab **không publish host port**, không tạo dữ liệu cần giữ và không cần secrets.

### Cấu trúc file trong thư mục tự tạo

~~~text
compose009-lab/
├── compose.yaml
├── Dockerfile
├── ready_server.py
├── health_probe.py
├── api_client.py
└── .dockerignore
~~~

Bạn sẽ tạo các file này trong một thư mục thử nghiệm độc lập, **không phải chỉnh sửa thư mục source của Docker Engine**. Dùng editor hoặc công cụ tạo file tương ứng hệ điều hành.

## 17. File `ready_server.py`: listener chạy trước readiness

~~~python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


STARTED = time.monotonic()
READY_AFTER = float(os.environ.get("READY_AFTER_SECONDS", "12"))
FORCE_NOT_READY = os.environ.get("FORCE_NOT_READY", "0") == "1"


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, message):
        body = (message + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlsplit(self.path).path
        if route == "/live":
            return self.reply(200, "alive")
        if route == "/ready":
            warmed_up = time.monotonic() - STARTED >= READY_AFTER
            if warmed_up and not FORCE_NOT_READY:
                return self.reply(200, "ready")
            return self.reply(503, "not-ready")
        return self.reply(404, "not-found")

    def log_message(self, fmt, *args):
        # Giảm log của probe định kỳ trong lab.
        if urlsplit(self.path).path in ("/live", "/ready"):
            return
        super().log_message(fmt, *args)


print(f"gate-listening 0.0.0.0:8080; ready-after={READY_AFTER}s", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
~~~

**Giải thích:**

- Server mở TCP listener trên `0.0.0.0:8080` gần như ngay sau khi process khởi động.
- `/live` trả 200, chỉ phản ánh một phần khả năng HTTP server phản hồi.
- `/ready` trả 503 cho tới khi đủ thời gian warmup rồi trả 200.
- Không có thao tác database/queue/file ghi; readiness là **phép đọc trạng thái khởi tạo cục bộ**.
- `FORCE_NOT_READY=1` mô phỏng dependency không thể ready, dùng ở lab lỗi.

**Không phải code production:** Readiness theo thời gian chỉ để mô phỏng. Ứng dụng thật phải dựa trên quá trình initialization thực và điều kiện có ý nghĩa với consumer.

## 18. File `health_probe.py`: đúng exit code và timeout

~~~python
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


URL = "http://127.0.0.1:8080/ready"

try:
    with urlopen(URL, timeout=1.0) as response:
        ok = response.status == 200 and response.read(16) == b"ready\n"
except (HTTPError, URLError, TimeoutError, OSError) as exc:
    print(f"probe-failed: {type(exc).__name__}", flush=True)
    sys.exit(1)

sys.exit(0 if ok else 1)
~~~

Điều quan trọng:

- Probe chạy trong **network namespace của gate**, vì vậy `127.0.0.1` chỉ về chính gate.
- Mỗi probe có timeout nội bộ 1 giây, nhỏ hơn `timeout: 2s` của Docker.
- HTTP 503 bị `urlopen` ném thành `HTTPError`, sau đó trả **exit 1**.
- HTTP 200 với body dự kiến trả **exit 0**.
- Script không tạo/mutate dữ liệu nghiệp vụ và không retry vô hạn.

Một endpoint `/live` trả 200 ngay từ đầu **không phù hợp** nếu mục tiêu của Compose là đợi gate hoàn tất warmup. Do đó bài lab cố tình chọn `/ready`.

## 19. File `api_client.py`: giả lập consumer kết nối lúc startup

~~~python
import os
import sys
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


URL = os.environ.get("DEPENDENCY_URL", "http://gate:8080/ready")


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


print(f"{stamp()} api-starting; calling {URL}", flush=True)
try:
    with urlopen(URL, timeout=2.0) as response:
        if response.status != 200 or response.read(16) != b"ready\n":
            raise RuntimeError("dependency not ready")
except (HTTPError, URLError, TimeoutError, OSError, RuntimeError) as exc:
    print(f"{stamp()} api-failed: {type(exc).__name__}", flush=True)
    sys.exit(1)

print(f"{stamp()} api-connected-to-ready-dependency", flush=True)

# Giữ process còn sống để người học quan sát sau startup.
while True:
    time.sleep(60)
~~~

**Cố ý fail-fast trong lab:** Client chỉ thử một lần để thấy rõ hậu quả nếu Compose cho start quá sớm. **Đừng sao chép cách bỏ retry này vào API production**; ứng dụng thật nên có retry/backoff, giới hạn thời gian và cơ chế reconnect khi dependency gặp lỗi sau startup.

Trong code, `URL` dùng hostname `gate` nhờ DNS nội bộ Compose, không dùng `localhost` của `api`.

## 20. Dockerfile và `compose.yaml` cho bài lab

Nội dung `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app
COPY ready_server.py health_probe.py api_client.py ./
USER 10001:10001
EXPOSE 8080/tcp
CMD ["python", "-u", "ready_server.py"]
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
~~~

Nội dung `compose.yaml`:

~~~yaml
services:
  gate:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose009-lab:1.0
    command: ["python", "-u", "ready_server.py"]
    environment:
      READY_AFTER_SECONDS: "12"
    healthcheck:
      test: ["CMD", "python", "/app/health_probe.py"]
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 18s
    networks:
      - internal

  api:
    image: compose009-lab:1.0
    command: ["python", "-u", "api_client.py"]
    environment:
      DEPENDENCY_URL: "http://gate:8080/ready"
    depends_on:
      gate:
        condition: service_healthy
    networks:
      - internal

networks:
  internal:
~~~

### Tại sao không có `ports`?

Hai service dùng chung Compose network `internal`. `api` gọi `gate:8080` qua DNS nội bộ; không cần publish cổng 8080 ra máy host.

Chúng dùng **cùng image** nhưng chạy command khác nhau. `gate` build image, `api` dùng lại image có cùng tag. Lệnh `docker compose up --build` chuẩn bị image cho project trước khi tạo service tương ứng.

### Vì sao `api` không có healthcheck?

Bài lab tập trung vào dependency readiness, nên chỉ `gate` có probe. API demo giữ process bằng sleep và không nhận HTTP traffic thật. Trong ứng dụng API production, bạn cũng cần một healthcheck riêng phù hợp với **chính API**, không chỉ dựa vào trạng thái của DB/gate.

## 21. Lab: quan sát Compose chờ đến khi `gate` healthy

### Bước 1 — Preflight

Trong thư mục `compose009-lab` do bạn tạo:

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker compose version
docker ps -a --filter label=com.docker.compose.project=compose009lab
docker image ls compose009-lab
~~~

Nếu trên daemon lab đã có project `compose009lab` hoặc image `compose009-lab:1.0` của công việc khác, hãy chọn tên project/tag khác trong **toàn bộ** ví dụ. Đừng xóa tài nguyên cũ của người khác.

### Bước 2 — Kiểm tra cấu hình

~~~bash
docker compose -p compose009lab config
~~~

Đối chiếu:

- `gate.healthcheck.test` là script `health_probe.py`.
- `api.depends_on.gate.condition` bằng `service_healthy`.
- Cả hai service thuộc network `internal`.
- Không có `ports` nào bị publish ra ngoài host.

`docker compose config` xác minh cấu hình sau nội suy/merge, **không chứng minh healthcheck chạy được** trong image. Điều đó phải được kiểm tra ở runtime.

### Bước 3 — Build và start

~~~bash
docker compose -p compose009lab up -d --build
~~~

Vì `gate` cần khoảng 12 giây để ready, Compose sẽ đợi healthcheck chuyển `healthy` trước khi hoàn tất start `api`. Kết quả thực tế phụ thuộc lịch probe, CPU và thời gian startup. Không có cam kết API bắt đầu đúng giây thứ 12.

### Bước 4 — Kiểm tra bằng logs/ps

~~~bash
docker compose -p compose009lab ps -a
docker compose -p compose009lab logs --timestamps --tail=50 gate api
~~~

Ví dụ log của `gate`:

~~~text
gate-listening 0.0.0.0:8080; ready-after=12.0s
~~~

Ví dụ log của `api` sau khi gate healthy:

~~~text
2026-11-30T12:00:00+00:00 api-starting; calling http://gate:8080/ready
2026-11-30T12:00:00+00:00 api-connected-to-ready-dependency
~~~

Timestamp **chỉ là ví dụ**. Bạn có thể dùng `docker compose logs --timestamps` để so sánh thời điểm thực, và health history để xem các lần check thất bại trước khi chuyển healthy.

## 22. Lab: xác minh health status bằng Docker inspect

Với Bash/Zsh:

~~~bash
gate_id=$(docker compose -p compose009lab ps -q gate)

docker inspect --format '{{json .State.Health}}' "$gate_id"
docker inspect --format '{{.State.Health.Status}}' "$gate_id"
docker inspect --format '{{json .Config.Healthcheck}}' "$gate_id"
~~~

Trên PowerShell:

~~~powershell
$gateId = docker compose -p compose009lab ps -q gate
docker inspect --format '{{json .State.Health}}' $gateId
docker inspect --format '{{.State.Health.Status}}' $gateId
~~~

Trong `.State.Health`, thường có:

- `Status`: `starting`, `healthy` hoặc `unhealthy`.
- `FailingStreak`: chuỗi thất bại liên tiếp theo logic Docker.
- `Log`: vài kết quả probe gần đây với thời gian/exit code/output giới hạn.

Đọc đúng container ID vì Compose đặt tên container dựa trên project/service và có thể thay đổi qua recreate.

### Kiểm tra lệnh probe ngay bên trong gate

~~~bash
docker compose -p compose009lab exec gate python /app/health_probe.py
~~~

Sau khi gate ready, lệnh dự kiến trả exit code 0, không cần in body ra terminal. Nếu còn startup, lệnh có thể exit 1. Với shell Bash bạn có thể kiểm tra exit status của lệnh vừa chạy bằng `echo $?`, còn với PowerShell dùng `$LASTEXITCODE`.

**Không dùng `docker compose exec api python /app/health_probe.py` để thay thế:** script đang gọi `127.0.0.1:8080` của nơi nó chạy. Container `api` không chạy server tại loopback đó.

## 23. Lab so sánh: dùng `service_started` có thể tạo startup race

Khi muốn quan sát lỗi do thiếu health gating, hãy dùng **một bản sao thư mục lab hoặc sao lưu Compose file trước khi sửa**; không sửa project đang phục vụ người dùng.

Trong `compose.yaml`, đổi duy nhất quan hệ:

~~~yaml
  api:
    # Các trường image/command/environment/network giữ nguyên.
    depends_on:
      gate:
        condition: service_started
~~~

Đoạn trên chỉ minh họa **phần cần thay**, không phải một Compose file hoàn chỉnh.

### Chạy lại từ đầu trong lab

~~~bash
docker compose -p compose009lab down
docker compose -p compose009lab up -d --build
docker compose -p compose009lab ps -a
docker compose -p compose009lab logs --timestamps --tail=50 gate api
~~~

Vì `gate` đã listen nhưng còn phải warmup ~12 giây, `api` có thể gọi `/ready` khi gate trả 503 và kết thúc:

~~~text
api-starting; calling http://gate:8080/ready
api-failed: HTTPError
~~~

**Đây là race condition, không phải một bài test luôn cho cùng kết quả.** Trên máy cực chậm hoặc do timing khác, gate có thể ready trước lúc client thử. Cần xem logs thực, không kết luận chỉ từ một lần.

Sau thử nghiệm, **khôi phục `condition: service_healthy`** trước khi tiếp tục các bước bên dưới.

### Vì sao không chỉ thêm `sleep 15` vào API?

Một lệnh `sleep` cố định chỉ đoán thời gian startup. Database có thể cần 5 giây ở laptop và 90 giây ở cold storage/CI. `service_healthy` đợi một **tín hiệu readiness cụ thể** thay vì một thời gian đoán, nhưng vẫn cần timeout và xử lý lỗi dependency trong ứng dụng.

## 24. Lab mô phỏng dependency không bao giờ healthy

Trở lại `compose.yaml` với `condition: service_healthy`. Để thử trạng thái lỗi mà không sửa code, tạo file bổ sung `compose.fail.yaml` trong thư mục lab:

~~~yaml
services:
  gate:
    environment:
      FORCE_NOT_READY: "1"
~~~

Đảm bảo project đang dừng hoàn toàn (chỉ dành cho lab, không có volume dữ liệu):

~~~bash
docker compose -p compose009lab down
~~~

Sau đó chạy với hai Compose file:

~~~bash
docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  config

docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  up -d --build
~~~

Sau khi các lần healthcheck thất bại đủ theo cấu hình, `gate` có thể bị đánh dấu `unhealthy`; `api` **không đạt điều kiện khởi động**, và lệnh `up` có thể kết thúc bằng lỗi thay vì báo thành công.

Quan sát:

~~~bash
docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  ps -a

docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  logs --tail=50 gate api
~~~

**Không được chờ vô hạn hoặc coi lệnh `up` thất bại là “hệ thống vẫn deploy thành công”.** Trong CI, xử lý exit code và giới hạn thời gian chờ. Lỗi health phải được phân tích, không bỏ điều kiện `service_healthy` cho qua.

Thu hồi:

~~~bash
docker compose -p compose009lab \
  -f compose.yaml -f compose.fail.yaml \
  down
~~~

Sau đó chỉ dùng `compose.yaml` bình thường, không trộn override lỗi vào production.

## 25. `depends_on` không phải cơ chế tự giám sát liên tục

Đây là giới hạn quan trọng nhất sau khi hiểu điều kiện startup:

**`service_healthy` giải quyết quan hệ lúc Compose khởi động/tạo service phụ thuộc; nó không bảo đảm dependency vẫn healthy suốt vòng đời, và không tự dừng/restart consumer nếu dependency trở nên unhealthy về sau.**

Ví dụ khi cả `gate` và `api` trong lab bình thường đã chạy:

~~~bash
docker compose -p compose009lab ps
docker compose -p compose009lab stop gate
docker compose -p compose009lab ps -a
~~~

Theo cấu hình lab không có `depends_on.gate.restart: true`, `api` có thể vẫn **Up** sau khi `gate` bị dừng bằng lệnh Compose. Vì `api_client.py` chỉ kiểm tra dependency khi start, nó cũng không tự phát hiện lỗi runtime sau đó.

Đây **không phải** bằng chứng rằng Compose sai: `depends_on` không hứa hẹn giám sát dependency liên tục. Với API thật, mỗi cuộc gọi tới DB/cache cần có handling tương ứng.

Khởi động lại gate:

~~~bash
docker compose -p compose009lab start gate
~~~

Sau start, gate có thể cần warmup và chuyển `starting → healthy` một lần nữa. Không mặc định API nhận lại kết nối cũ như chưa từng có gián đoạn.

### Điều ứng dụng production cần thêm

- Connection timeout và request deadline.
- Retry **có giới hạn** với exponential backoff/jitter cho lỗi có thể retry.
- Connection pool có khả năng reconnect.
- Circuit breaker/backpressure khi dependency lỗi lâu.
- Idempotency cho thao tác có thể bị gửi lại, đặc biệt với ghi dữ liệu/đơn hàng.
- Readiness/metrics để giảm traffic khi chính ứng dụng không thể phục vụ.

Không retry vô hạn hoặc retry các thao tác không idempotent mà không kiểm soát.

## 26. `docker compose up --wait` có thay thế `service_healthy` không?

Docker Compose hỗ trợ:

~~~bash
docker compose -p compose009lab up -d --build --wait --wait-timeout 120
~~~

Với CLI hỗ trợ các option này, `--wait` giúp caller đợi các service trong project ở trạng thái running hoặc healthy theo tình huống, và `--wait-timeout` giới hạn thời gian đợi. Tính năng này hữu ích cho CI/script **đợi project khởi động**.

Nhưng cần phân biệt:

| Cơ chế | Người hưởng lợi chính | Điều nó làm |
| --- | --- | --- |
| `depends_on: service_healthy` | Service consumer trong graph Compose. | Buộc dependency healthy **trước khi consumer được tạo/khởi động**. |
| `docker compose up --wait` | Người gọi CLI/CI job. | Đợi các service đạt trạng thái running/healthy theo semantics của lệnh. |
| `docker compose wait` | Người gọi CLI đợi container dừng. | **Đợi container stop**, không phải lệnh readiness gating. |
| Application retry/backoff | Runtime process. | Xử lý dependency chưa sẵn sàng hoặc bị gián đoạn sau startup. |

`up --wait` là công cụ tốt để hoàn thiện workflow, **không tự sửa quan hệ khởi động sai giữa hai service** nếu chỉ dùng `depends_on` dạng ngắn.

### Trong CI, cần quan sát failure

Không chỉ chạy `up -d` rồi tuyên bố thành công. Một pipeline có thể:

1. `docker compose config` để xác minh schema/interpolation.
2. `docker compose up -d --build --wait --wait-timeout 120` theo phiên bản hỗ trợ.
3. Kiểm tra `docker compose ps -a` và logs nếu lệnh fail.
4. Chạy integration/smoke test từ **network/client phù hợp**.
5. `docker compose down` để dọn đúng project lab.

Đây vẫn chưa thay thế monitoring runtime hoặc Content QA của hệ thống thực.

## 27. Thay cấu hình healthcheck phải recreate container khi cần

Giả sử bạn sửa:

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/health_probe.py"]
  interval: 10s
  timeout: 3s
  retries: 5
~~~

Với Compose, cập nhật cấu hình thường được áp dụng khi Compose **recreate container** theo thay đổi được phát hiện. Không giả định `docker compose restart gate` tự đọc lại mọi thay đổi trong `compose.yaml`, vì restart container hiện hữu **không thay đổi HostConfig đã tạo trước đó**.

Các bước kiểm tra:

~~~bash
docker compose -p compose009lab config
docker compose -p compose009lab up -d --build
docker compose -p compose009lab ps -a
~~~

Sau đó inspect container mới:

~~~bash
docker inspect --format '{{json .Config.Healthcheck}}' \
  "$(docker compose -p compose009lab ps -q gate)"
~~~

Với PowerShell, lấy ID trước rồi dùng `docker inspect` như mục 22.

**Không dùng `down -v`** để “đảm bảo lấy cấu hình mới” ở stack có database volume: thao tác đó có thể xóa dữ liệu. Recreate container và xóa volume là **hai việc khác nhau**.

## 28. Tình huống thực tế: ba dependency với điều kiện khác nhau

Một hệ thống có API dùng database, Redis và migration job:

~~~mermaid
flowchart LR
    DB["db healthy"] --> MIG["migration job exit 0"]
    MIG --> API["api start"]
    CACHE["cache started/healthy tùy nhu cầu"] --> API
~~~

Gợi ý cấu hình:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    # Có healthcheck DB đúng cấu hình thật.

  migrate:
    image: example/migrator:1.0
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    # Có healthcheck nếu API bắt buộc đợi cache ready.

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
      cache:
        condition: service_started
~~~

Đây là **sơ đồ cấu hình tham khảo**, chưa chạy nguyên xi: DB chưa có credentials/healthcheck và `example/...` không phải image thật. Nhưng nó minh họa cách chọn **điều kiện theo vai trò**:

- `db` phải healthy để migration kết nối được.
- `migrate` phải chạy thành công mới cho API dùng schema.
- `cache` có thể chỉ cần started nếu API đã có fallback/retry; nếu cache bắt buộc cho mọi request thì cần `service_healthy` và probe đúng.

Không biến mọi dependency thành `service_healthy` như một quy tắc máy móc. Hãy xét dependency quan trọng, hành vi degrade và khả năng retry của client.

## 29. Cách chọn healthcheck cho database không tạo tải không cần thiết

Các lệnh kiểm tra database thường mang lại tín hiệu ở các mức khác nhau:

| Probe | Ưu điểm | Giới hạn và chi phí |
| --- | --- | --- |
| TCP connect tới `db:5432` | Rẻ, xác nhận socket có listener. | Không chứng minh DB chấp nhận phiên hợp lệ hoặc schema ready. |
| `pg_isready` | Công cụ chính thức của PostgreSQL để hỏi trạng thái nhận kết nối. | Chưa kiểm tra đầy đủ credentials/schema/migration. |
| `SELECT 1` bằng user ứng dụng | Kiểm tra được đường đăng nhập/truy vấn cơ bản. | Có chi phí mở connection/auth/query; cần bảo vệ secrets và tần suất. |
| Query nghiệp vụ đọc bảng lớn | Kiểm tra một phần dữ liệu thật. | Đắt, dễ false negative, không phù hợp probe dày. |
| Tạo rồi xóa record | Có thể chứng minh một thao tác ghi. | Có side effects, log/ID/locks; không nên chạy trong HEALTHCHECK. |

Nếu cần đảm bảo schema đã migrate, thường sử dụng **migration job hoàn tất** hoặc một dấu hiệu readiness riêng do app/migration cập nhật **ngoài probe**, thay vì chạy migration mỗi vài giây.

### Đừng khiến healthcheck phụ thuộc toàn bộ Internet

Một database container không nhất thiết cần gọi authentication service, message broker, mail server và payment gateway trước khi được coi ready. Với startup dependency, chỉ kiểm tra **những điều thật sự cần cho consumer kế tiếp**.

## 30. Những hiểu lầm phổ biến về `depends_on`

| Hiểu lầm | Thực tế |
| --- | --- |
| “Có `depends_on: [db]` thì DB chắc chắn ready.” | Dạng ngắn đợi DB **started**, không đợi readiness. |
| “Compose tự biết database đã migrate xong.” | Cần health contract hoặc job hoàn tất, không tự suy luận từ image tên `db`. |
| “`service_healthy` hoạt động khi không có healthcheck.” | Cần một healthcheck hiệu lực để có trạng thái `healthy`. |
| “`start_period` là thời gian không chạy probe.” | Probe có thể chạy; các thất bại trong grace được xử lý đặc biệt. |
| “`healthy` nghĩa là toàn bộ nghiệp vụ chắc chắn đúng.” | Nó chỉ khẳng định điều kiện do probe định nghĩa. |
| “Dependency unhealthy thì Compose tự restart consumer.” | Không có cơ chế giám sát/restart liên tục như vậy mặc định. |
| “`depends_on.db.restart: true` giống `api.restart: always`.” | Một cái thuộc thao tác Compose trên dependency, một cái là restart policy container. |
| “Dùng `sleep 30` sẽ luôn giải quyết startup race.” | Startup time biến động; readiness probe có ý nghĩa hơn. |
| “`up --wait` thay thế dependency graph.” | Đợi trạng thái project ở CLI không tự sửa thứ tự service. |
| “Lỗi khởi động thì cứ bỏ `service_healthy`.” | Cần phân biệt probe sai, dependency thật sự lỗi và ứng dụng cần retry. |
| “`service_completed_successfully` dùng cho server Postgres lâu dài.” | Dành cho tác vụ một lần kết thúc exit code 0. |
| “Đổi Compose file rồi `restart` là áp dụng mọi thay đổi.” | Thay đổi config thường yêu cầu recreate container. |

## 31. Xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách xác minh và xử lý |
| --- | --- | --- |
| API lỗi `Connection refused` ngay khi startup | `depends_on` dạng ngắn, dependency mới started. | Dùng `service_healthy` nếu cần, kiểm tra listener/health hoặc thêm retry. |
| Compose báo dependency unhealthy, API không start | Probe fail hoặc service thật sự chưa ready. | `docker compose ps`, `docker inspect .State.Health.Log`, logs service. |
| `service_healthy` không đợi được | Dependency không có healthcheck hiệu lực. | Inspect `.Config.Healthcheck`, Compose merge và image. |
| DB `Up` nhưng health `starting` | Probe chưa thành công hoặc còn giai đoạn startup. | Đọc `start_period`, interval, logs và thời gian init thực. |
| Healthcheck sai vì `curl: not found` | Runtime image thiếu binary. | Dùng tool/probe thật sự có trong image. |
| `pg_isready` healthy nhưng API báo thiếu bảng | DB listener sẵn sàng, migration chưa hoàn tất. | Bổ sung migration job và `service_completed_successfully`. |
| `redis-cli ping` fail nhưng Redis đã chạy | Redis đang auth/TLS, sai host/port hoặc không có CLI phù hợp. | Kiểm tra auth/health script, không bỏ bảo mật để probe pass. |
| Compose cho API start nhưng dependency hỏng sau đó | `depends_on` chỉ quản lý giai đoạn start. | Thêm retry/reconnect, metrics, readiness và controller phù hợp. |
| `depends_on.restart: true` không restart API khi DB bị runtime tự restart | Tùy chọn chỉ áp dụng cho explicit Compose operations. | Dùng application recovery, không mong restart cascade tự động. |
| Compose config hợp lệ nhưng probe fail | `config` chỉ parse YAML, không thực thi container health script. | `docker compose up` và inspect output/probe. |
| Probe HTTP trả 503 nhưng script exit 0 | Script không chuyển đúng HTTP status thành exit code. | Dùng HTTP client check status rõ ràng, exit 1 khi fail. |
| Probe chỉ gọi `localhost` nhưng client service vẫn không vào được | Loopback là namespace của dependency, khác đường đi inter-service. | Kiểm tra listener bind, DNS tên service và container port. |
| API `Exited (1)` sau khi đổi sang `service_started` | Client fail-fast trước readiness. | Xem logs, khôi phục `service_healthy` và thêm retry runtime. |
| Container `unhealthy` nhưng không tự restart | Health status không điều khiển Docker Engine restart policy. | Xác định orchestrator/monitor xử lý remediation. |
| `up --wait` timeout | Service chưa running/healthy hoặc probe fail. | Xem `ps -a`, health history, tăng wait timeout có căn cứ. |
| Healthcheck tốn nhiều DB CPU | Probe quá nặng, nhiều replica, interval quá dày. | Giảm fan-out, dùng trạng thái local/cheap query và đo tải. |
| Sau đổi `healthcheck`, inspect vẫn thấy lệnh cũ | Container chưa được recreate hoặc dùng sai Compose files/project. | `docker compose config`, `up -d`, inspect đúng container ID. |
| Profile tùy chọn gây lỗi dependency | Optional service chưa được enable/available. | Kiểm tra `profiles`, `required`, fallback và Compose version. |
| App kết nối đúng `db` nhưng sau recreate mất kết nối cũ | Container IP/session/socket thay đổi, connection pool stale. | Re-resolve DNS, reconnect và retry có giới hạn. |

### Trình tự debug thực dụng

1. **Xác định đúng project/Engine:** `docker context show`, `docker compose -p PROJECT ps -a`.
2. **Xem cấu hình thực:** `docker compose config` sau mọi file `-f` và profile.
3. **Đọc điều kiện của consumer:** `service_started`, `service_healthy` hay `service_completed_successfully`?
4. **Kiểm tra dependency:** container running? có healthcheck? status/error log là gì?
5. **Chạy thử probe trong đúng container:** tool có sẵn? đúng `localhost`/port? exit code đúng?
6. **Đối chiếu readiness với nhu cầu consumer:** DB listener, auth, schema hay migration job?
7. **Kiểm tra lỗi sau startup:** retry/backoff/reconnect và monitoring runtime.
8. **Sửa đúng tầng rồi recreate và kiểm thử lại.** Đừng bỏ health gate hoặc xóa volume để “qua lỗi”.

## 32. Case study: PostgreSQL healthy nhưng API vẫn lỗi

Một ứng dụng có `db` và `api`. Người vận hành thêm:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

DB dùng `pg_isready` và báo healthy. Nhưng API vẫn có lỗi:

~~~text
relation "orders" does not exist
~~~

**Điều đã được chứng minh:** PostgreSQL có thể nhận kết nối ở mức healthcheck.

**Điều chưa được chứng minh:** migration tạo bảng `orders` đã hoàn tất.

Một cấu hình/luồng phù hợp là:

~~~text
db starts
  -> db is healthy
  -> migration job runs and exits 0
  -> api starts
  -> api executes normal queries with retry/reconnect
~~~

Điều kiện cho migration là `db: service_healthy`; điều kiện cho API là `migrate: service_completed_successfully`. Đừng đặt lệnh `CREATE TABLE` hoặc ORM migration vào Docker HEALTHCHECK, vì probe được chạy **lặp đi lặp lại** và có thể chạy song song trên nhiều replica.

## 33. Case study: Redis chập chờn làm toàn bộ service mất khả năng phục vụ

Một API có Redis làm cache, nhưng vẫn có thể đọc trực tiếp database khi cache lỗi. Nhóm cấu hình:

~~~yaml
depends_on:
  cache:
    condition: service_healthy
~~~

Khi Redis bị lỗi trong đợt deploy, Compose chặn API khởi động mặc dù API có thể phục vụ ở chế độ degraded.

**Vấn đề không nằm ở cú pháp:** Dependency được xem là **bắt buộc khi startup**, nhưng yêu cầu nghiệp vụ lại cho phép degrade.

**Các lựa chọn thiết kế:**

- Nếu cache **thực sự thiết yếu** để API hoạt động, giữ `service_healthy` và sửa/giám sát cache.
- Nếu cache **không thiết yếu**, cân nhắc `service_started` hoặc dependency optional trong phiên bản Compose hỗ trợ, đồng thời API phải có fallback/retry/circuit breaker.
- Nếu API chỉ cần cache pre-warm một lần, đưa warmup sang job riêng; không bắt healthcheck chạy pre-warm liên tục.

Quan trọng là **khớp policy dependency với khả năng ứng dụng**, không áp dụng cùng một điều kiện cho mọi service.

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `depends_on: [db]` không bảo đảm database đã sẵn sàng?

*Gợi ý:* Dạng ngắn tương đương `service_started`: Compose đợi process/container được start, không đợi health.

**Câu 2.** Muốn API chỉ bắt đầu sau khi Redis trả healthcheck thành công, dùng điều kiện gì?

*Gợi ý:* `service_healthy`, và Redis cần healthcheck hiệu lực.

**Câu 3.** Vì sao `service_healthy` không tự xác minh schema Postgres đã migrate?

*Gợi ý:* Nó chỉ phản ánh probe đã định nghĩa; `pg_isready` không kiểm tra toàn bộ schema.

**Câu 4.** Migration job kết thúc bằng exit code 0 rồi mới cho API start. Điều kiện nào đúng?

*Gợi ý:* `service_completed_successfully`.

**Câu 5.** Có nên chạy lệnh migrate trong `healthcheck.test` không?

*Gợi ý:* Không. Probe được chạy định kỳ; migration thay đổi dữ liệu và cần quản lý riêng.

**Câu 6.** `start_period: 30s` có nghĩa Docker hoàn toàn không chạy healthcheck trong 30 giây đầu?

*Gợi ý:* Không. Probe vẫn có thể chạy; startup grace chỉ thay đổi cách tính thất bại.

**Câu 7.** Vì sao cần timeout cả ở Docker HEALTHCHECK và HTTP client trong script?

*Gợi ý:* Giới hạn thời gian, dọn tài nguyên và trả exit code rõ ràng khi service không phản hồi.

**Câu 8.** DB healthy lúc API start, nhưng một giờ sau DB restart. `depends_on` có tự sửa mọi connection cũ không?

*Gợi ý:* Không. API phải retry/reconnect và xử lý failure runtime.

**Câu 9.** `depends_on.db.restart: true` có đồng nghĩa API sẽ restart mỗi lần health status của DB là unhealthy?

*Gợi ý:* Không. Nó áp dụng cho một số thao tác restart/update dependency **do Compose thực hiện rõ ràng**.

**Câu 10.** `docker compose up --wait` và `depends_on.service_healthy` có cùng vai trò không?

*Gợi ý:* Không. Một cái phục vụ CLI/CI đợi project; cái kia tạo quan hệ gating giữa service.

**Câu 11.** Trong lab, gate đã mở TCP port nhưng vẫn trả 503 từ `/ready`. API có nên start ngay nếu dùng `service_healthy`?

*Gợi ý:* Không. Gate chưa thỏa healthcheck readiness.

**Câu 12.** Tại sao không nên check bằng một request tạo đơn hàng thử rồi xóa?

*Gợi ý:* Có thể tạo transaction log, event, lock và các side effect không xóa sạch.

**Câu 13.** Nếu cache là dependency có thể thiếu và API có fallback, nên cân nhắc gì?

*Gợi ý:* Không bắt buộc gate API vào cache healthy; chọn điều kiện phù hợp và hỗ trợ degraded mode.

**Câu 14.** Sau khi sửa `healthcheck` trong Compose, dùng `docker compose restart` có chắc áp dụng mới không?

*Gợi ý:* Không. Container thường cần recreate để nhận cấu hình mới.

## 35. Checklist cho Compose startup readiness

- [ ] Đã xác định dependency nào bắt buộc, dependency nào tùy chọn.
- [ ] Không nhầm `service_started` với readiness hay hoàn tất initialization.
- [ ] `service_healthy` chỉ dùng khi dependency có healthcheck hiệu lực.
- [ ] Probe phản ánh **khả năng phục vụ thực tế cần cho consumer**, không chỉ process/port còn sống.
- [ ] Probe có timeout, tần suất phù hợp, exit code chính xác và công cụ tồn tại trong image.
- [ ] `start_period` đủ cho khởi động chậm; không dùng để che lỗi cấu hình vô hạn.
- [ ] Healthcheck không ghi dữ liệu nghiệp vụ, chạy migration hoặc tạo tải không giới hạn.
- [ ] Nếu cần schema/bootstrap xong, có job riêng và `service_completed_successfully`.
- [ ] Hiểu `depends_on.restart: true` khác restart policy container và không thay thế runtime recovery.
- [ ] Có retry/backoff, reconnect, timeout và idempotency phù hợp trong ứng dụng.
- [ ] Không phụ thuộc vào IP container hoặc host port khi container-to-container cùng Compose network.
- [ ] Đã kiểm tra `docker compose config`, `ps`, `logs` và `docker inspect .State.Health`.
- [ ] CI dùng `up --wait`/giới hạn thời gian khi phù hợp và kiểm thử từ client thực.
- [ ] Đã thử startup chậm, healthcheck fail, dependency restart và trường hợp partial outage.
- [ ] Khi thay cấu hình, đã recreate đúng container mà **không xóa volume dữ liệu**.
- [ ] Không lưu credentials thật trong Compose healthcheck/logs và không vô hiệu hóa TLS/authorization để probe pass.
- [ ] Đã xác minh phiên bản Docker Compose hỗ trợ cú pháp `restart`/`required` nếu dùng.

## 36. Tổng kết

**Docker Compose `depends_on` giải quyết quan hệ giữa các service khi khởi động; điều kiện được chọn quyết định mức Compose phải chờ.** `service_started` chỉ đợi process/container được start, `service_healthy` đợi healthcheck đạt thành công và `service_completed_successfully` dành cho tác vụ một lần phải hoàn tất với exit code 0.

Để dùng `service_healthy` đúng, cần **định nghĩa readiness**, có healthcheck nhẹ và bounded, cấu hình interval/timeout/retries/startup grace hợp lý, rồi kiểm tra bằng logs và `docker inspect`. Docker/Compose không tự hiểu trạng thái ứng dụng nếu probe không đại diện cho nhu cầu consumer.

Sau khi các service đã chạy, **phụ thuộc có thể hỏng bất cứ lúc nào**. Vì vậy startup gating là một lớp bổ sung cho **retry/backoff, reconnect, monitoring và graceful degradation**, không thay thế những cơ chế đó. Khi migration cần hoàn tất, hãy dùng một job rõ ràng thay vì biến healthcheck thành thao tác ghi. Cách thiết kế này giúp Dockerfile, Docker Engine và Compose phối hợp ổn định hơn trong phát triển, CI và triển khai nhiều service.

## Tài liệu tham khảo chính thức

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, thứ tự, ba điều kiện và `restart: true`.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `depends_on`, `healthcheck`, `restart` và các giới hạn cú pháp.
- [Docker Docs — Compose specification](https://docs.docker.com/reference/compose-file/): định nghĩa cấu trúc Compose và version support.
- [Docker Docs — Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): trạng thái, exit code, interval, timeout, retries, start period.
- [Docker Docs — Compose quickstart](https://docs.docker.com/compose/gettingstarted/): ví dụ Redis healthcheck và startup dependency.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait`, `--wait-timeout`, recreate và lifecycle.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart không tự áp dụng thay đổi cấu hình.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): kiểm tra cấu hình đã nội suy/merge.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): DNS tên service, container port và kết nối nội bộ.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `State.Health`, `Config.Healthcheck` và runtime metadata.
