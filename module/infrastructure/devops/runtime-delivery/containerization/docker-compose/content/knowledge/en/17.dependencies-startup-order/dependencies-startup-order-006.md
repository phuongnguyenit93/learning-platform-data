# Phân biệt `depends_on.restart` với restart policy của container

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Đọc chính xác hai trường cùng tên `restart` nhưng nằm **ở hai cấp YAML khác nhau**: `services.<service>.restart` và `services.<service>.depends_on.<dependency>.restart`.
- Giải thích ai thực hiện việc restart: **Docker Engine/container runtime** hay **Docker Compose CLI**, và sự kiện nào kích hoạt từng cơ chế.
- Dự đoán hành vi khi một tiến trình container bị lỗi, Docker daemon khởi động lại, hoặc người vận hành chạy `docker compose restart`, `up -d` với cấu hình/image thay đổi.
- Kết hợp `depends_on.condition: service_healthy`, `depends_on.restart: true` và service-level `restart: unless-stopped` mà không nhầm lẫn vai trò của chúng.
- Thực hành trên hai service giả lập, đo thời điểm khởi động của container phụ thuộc trước/sau **restart do Compose chủ động** và **restart tự động do Engine**.
- Hiểu giới hạn của thứ tự khởi động: healthcheck không liên tục “giữ hộ” kết nối và `depends_on` không thay thế cơ chế retry/reconnect của ứng dụng.
- Chẩn đoán lỗi restart loop, service bị `unhealthy`, kết nối database mất sau khi restart và khác biệt giữa restart container với recreate container.

Bài thuộc chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**. Module tập trung sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo; quản lý phụ thuộc, secrets, dữ liệu bền vững và sự cố vận hành. Để stack hoạt động ổn định, cần tách bạch **phục hồi từng container** và **phối hợp lifecycle giữa các service**.

## 1. Hai chữ `restart`, hai tầng điều khiển

Xét một mô hình API phụ thuộc PostgreSQL:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Đây là **ví dụ cấu trúc**, chưa phải một stack chạy được: `example/api:1.0` là image minh họa, PostgreSQL còn cần cấu hình khởi tạo và secret phù hợp. Mục tiêu là thấy có **ba** trường liên quan tới vòng đời:

1. `services.api.restart: unless-stopped` — **restart policy của container API**, do Docker Engine áp dụng khi container API dừng theo những điều kiện nhất định.
2. `services.db.restart: unless-stopped` — **restart policy của container DB**, do Docker Engine áp dụng cho chính DB.
3. `services.api.depends_on.db.restart: true` — **quy tắc phối hợp do Compose xử lý**: khi DB được cập nhật hoặc restart bởi **một thao tác Compose tường minh** phù hợp, Compose cũng restart service API phụ thuộc để ứng dụng thiết lập lại kết nối.

Ba trường này **không thay thế nhau**. Nếu chỉ cấu hình mục 3, bạn chưa hề yêu cầu Docker Engine tự khởi động lại DB sau khi tiến trình DB bị lỗi. Nếu chỉ cấu hình mục 2, bạn chưa hề yêu cầu Compose restart API sau một thao tác bảo trì DB.

### 1.1. Sơ đồ trách nhiệm

```text
                 Người vận hành / CI
                       |
                 docker compose
                       |
          +------------+-------------+
          |                          |
  Restart/update db               Điều phối api
  bằng lệnh Compose          depends_on.db.restart: true
          |                          |
          v                          v
   Container db                  Container api
          ^                          ^
          |                          |
  Docker Engine theo          Docker Engine theo
  db.restart policy           api.restart policy
          |                          |
  db tự exit/crash            api tự exit/crash
```

- **Engine policy** chủ yếu phản ứng với **trạng thái kết thúc của chính container**.
- **`depends_on.restart`** chủ yếu phản ứng với **thao tác quản lý dependency do Compose chủ động thực hiện**.
- `depends_on` còn ảnh hưởng tới **thứ tự tạo/khởi động** service; đó là một trách nhiệm khác với hai cơ chế restart.

### 1.2. Bảng đối chiếu nhanh

| Câu hỏi | `services.api.restart` | `services.api.depends_on.db.restart` |
| --- | --- | --- |
| Kiểu dữ liệu | Policy như `"no"`, `always`, `on-failure`, `unless-stopped`. | Boolean `true` hoặc `false`. |
| Đặt ở đâu? | Trực tiếp bên trong cấu hình **service `api`**. | Bên trong cấu hình quan hệ phụ thuộc **`api → db`**. |
| Ai xử lý? | Container runtime / Docker Engine. | Docker Compose điều phối service. |
| Kích hoạt chính | Container **api** kết thúc theo điều kiện policy. | Dependency **db** được Compose update/restart do một thao tác Compose tường minh. |
| Container nào được restart? | Chính **api**. | Service phụ thuộc **api**, sau thay đổi ở **db**. |
| Có phản ứng khi DB tự crash và Engine tự restart DB? | Không, trừ khi bản thân **api** cũng exit. | **Không** — restart tự động do runtime nằm ngoài phạm vi quy tắc này. |
| Có chờ DB healthy suốt đời của API? | Không. | Không; cần healthcheck/reconnect ở các tầng khác. |
| Có đổi image/config khi chỉ `docker compose restart`? | Không. | Không; restart các container không phải recreate để nhận cấu hình mới. |

**Cách đọc ngắn nhất:** `restart` ở cấp service mô tả **“container này tự được phục hồi thế nào?”**; `restart: true` ở dưới `depends_on.<tên-dependency>` mô tả **“Compose có restart service phụ thuộc khi chính Compose thay đổi dependency hay không?”**.

## 2. Restart policy của container: `services.<service>.restart`

Tại cấp service, Docker Compose hỗ trợ các policy thường dùng:

```yaml
services:
  worker:
    image: example/worker:1.0
    restart: on-failure:3
```

`example/worker:1.0` là image giả định. Cú pháp `on-failure:3` đặt tối đa số lần thử khởi động lại theo Docker Engine khi tiến trình exit với mã lỗi.

| Restart policy | Ý nghĩa chính | Trường hợp điển hình |
| --- | --- | --- |
| `restart: "no"` | Không tự restart container sau khi nó dừng; mặc định khi không khai báo policy. | Job một lần, bài thử nghiệm cần quan sát exit code. |
| `restart: always` | Engine cố duy trì container đang chạy; nếu dừng thủ công, hành vi khi daemon restart khác `unless-stopped`. | Service cần được bật lại khi daemon khởi động, theo chính sách vận hành. |
| `restart: on-failure` | Tự restart khi tiến trình container kết thúc với **exit code khác 0**. | Worker/job có thể thất bại và cần thử lại. |
| `restart: "on-failure:3"` | Như `on-failure` nhưng giới hạn số lần thử. | Tránh retry vô hạn một tác vụ thất bại lặp lại. |
| `restart: unless-stopped` | Tự restart nếu container dừng ngoài ý muốn, **trừ khi người vận hành chủ động dừng**. | Service dev/test hoặc dịch vụ nền dài hạn. |

Một số chi tiết dễ sai:

- `restart` ở đây **không phải** tính năng “nếu service khác restart thì mình cũng restart”.
- `on-failure` dựa trên **exit code của tiến trình chính**. Một kết quả healthcheck `unhealthy` **không tự làm** Docker Engine restart container chỉ vì policy này tồn tại.
- Với `always`, một container đã được dừng thủ công thường không được restart ngay bởi policy, nhưng có thể được khởi động lại khi Docker daemon restart; với `unless-stopped`, ý định dừng thủ công được giữ qua daemon restart.
- Với `on-failure`, chỉ khởi động lại daemon không phải lý do tự restart một container đã ngừng trước đó.
- Docker Engine có các điều kiện áp dụng và backoff: theo tài liệu, restart policy chỉ được theo dõi sau khi container đã khởi động thành công trong khoảng tối thiểu, thường là **10 giây**. Một container lỗi ngay lúc bắt đầu không nhất thiết bị restart đúng như suy luận đơn giản.
- Policy có thể được điều chỉnh bởi quyền và giới hạn của môi trường container/runtime; cần kiểm tra Docker Engine thực tế.

### 2.1. Chú ý YAML: `"no"` nên được quote

Nên viết:

```yaml
services:
  task:
    image: alpine:3.20
    command: ["sh", "-c", "echo completed"]
    restart: "no"
```

Trong một số parser YAML, chuỗi `no` không quote có thể bị hiểu như giá trị boolean theo cách xử lý YAML 1.1. Dùng `"no"` để biểu thị đúng **tên policy**. Những giá trị `always`, `on-failure` và `unless-stopped` là chuỗi, không phải boolean.

### 2.2. Một policy thuộc về một container

Giả sử có hai service:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped

  db:
    image: postgres:16-alpine
    restart: on-failure
```

Nếu tiến trình DB bị lỗi và tự restart, **API không bị Engine restart chỉ vì DB restart**. Nó tiếp tục chạy nếu tiến trình API vẫn sống. Nếu API **tự exit** do không thể kết nối database, policy `api.restart: unless-stopped` có thể restart **API** khi bản thân API đã exit. Đây là hệ quả gián tiếp từ lỗi của API, **không phải** sự lan truyền theo đồ thị `depends_on`.

Nguồn: [Docker Compose services — restart](https://docs.docker.com/reference/compose-file/services/#restart) và [Docker Engine — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/).

## 3. `depends_on.restart: true`: phối hợp qua Compose

Docker Compose có cú pháp dài cho `depends_on`:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

Đọc khối của `api` thành câu:

> “API phụ thuộc DB. Khi khởi động, hãy chờ DB healthy. Nếu DB được **cập nhật hoặc restart bởi một thao tác Compose tường minh**, cũng restart API để ứng dụng có cơ hội tạo lại kết nối.”

**Cụ thể, đây là tùy chọn nằm trên cạnh phụ thuộc `api → db`.** Nó không phải restart policy của `db` và cũng không phải lựa chọn thay thế `api.restart`.

Theo Compose Specification, tính năng `depends_on.restart` được giới thiệu từ Docker Compose **2.17.0**. Với CLI cũ hơn, hãy kiểm tra khả năng hỗ trợ qua `docker compose version` và `docker compose config --quiet`, không giả định mọi máy đều hiểu cú pháp.

### 3.1. Điều gì kích hoạt restart phụ thuộc?

Những trường hợp điển hình:

- Người vận hành chạy `docker compose restart db`, Compose xử lý việc restart DB và có thể restart API phụ thuộc được khai báo `restart: true`.
- Người vận hành dùng một thao tác Compose làm **cập nhật/tái tạo** service DB theo cấu hình hoặc image mới; Compose có thể restart API để thiết lập lại kết nối theo quan hệ phụ thuộc.
- Một tác vụ Compose khác chủ động tác động lên service dependency và hỗ trợ việc áp dụng quan hệ restart.

Điều **không** kích hoạt riêng `depends_on.restart: true`:

- Tiến trình DB tự exit và **Docker Engine** tự restart DB vì `db.restart: on-failure` hay `unless-stopped`.
- Healthcheck DB chuyển từ `healthy` sang `unhealthy` nhưng tiến trình vẫn chạy.
- Mạng chập chờn, connection reset, deadlock trong DB hoặc truy vấn thất bại trong lúc DB vẫn sống.
- Một tiến trình ngoài Compose thực hiện hành động mà Compose CLI không điều phối theo quan hệ phụ thuộc.

**Nói cách khác:** `depends_on.restart` không phải một controller luôn chạy nền để giám sát dependency. Compose thực thi quy tắc trong phạm vi thao tác Compose; Engine restart độc lập sau crash không khiến Compose tự hoạt động ngầm.

### 3.2. Direction: DB được restart → API được restart, không phải ngược lại

```text
api --depends_on--> db

api.depends_on.db.restart: true

Thao tác Compose lên db  ------> Có thể restart api
Thao tác Compose lên api -------> Không vì thế restart db
```

Nếu API bị restart do chính API exit, không có quy tắc “restart DB cho đồng bộ”. Nếu DB phụ thuộc một service khác, đó là một cạnh riêng cần định nghĩa và đánh giá theo vòng đời của nó.

### 3.3. Tùy chọn `--no-deps` khi restart

Lệnh:

```bash
docker compose restart db
```

có thể restart các dependent được cấu hình quan hệ restart tương ứng.

Nếu bạn **cố ý không muốn** thao tác restart DB kéo theo dependent, Compose CLI có tùy chọn:

```bash
docker compose restart --no-deps db
```

Đây là công cụ vận hành cần dùng có chủ đích. Nó có thể khiến API vẫn giữ kết nối cũ hoặc phải tự reconnect; không dùng bừa chỉ để rút ngắn thời gian bảo trì.

### 3.4. `depends_on.restart` không giống `required` hoặc `condition`

Cú pháp dài còn có:

```yaml
depends_on:
  db:
    condition: service_healthy
    restart: true
    required: true
```

- `condition` quyết định **điều kiện dependency cần thỏa trước khi service phụ thuộc khởi động**.
- `restart` quyết định **phản ứng với thay đổi/restart dependency do Compose quản lý**.
- `required` quyết định dependency có bắt buộc hay không; mặc định là `true`. `required: false` hỗ trợ cảnh báo thay vì coi dependency không sẵn sàng là lỗi bắt buộc trong các trường hợp được hỗ trợ. Tính năng này có từ Docker Compose **2.20.0**.

Không suy luận rằng `required: false` hoặc `restart: true` làm dependency biến thành “optional một cách an toàn” cho mọi ứng dụng; code phải biết xử lý khi dependency vắng mặt.

Nguồn: [Compose Specification — depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on) và [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/).

## 4. `depends_on.condition` xử lý khởi động ban đầu, không phải mọi sự cố về sau

Compose hỗ trợ các điều kiện thường dùng:

| `condition` | Compose chờ gì lúc khởi động dependent? | Phù hợp khi |
| --- | --- | --- |
| `service_started` | Dependency container đã được start. | Service sẵn sàng rất nhanh hoặc ứng dụng tự retry. |
| `service_healthy` | Dependency báo `healthy` theo `healthcheck`. | DB/cache cần thời gian khởi tạo trước khi dependent bắt đầu. |
| `service_completed_successfully` | Dependency chạy đến kết thúc với exit code thành công. | Migration/init job cần hoàn thành trước khi API chạy. |

Ví dụ với DB:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
```

**Giới hạn:**

1. `service_started` **không** có nghĩa DB đã chấp nhận query.
2. `service_healthy` có nghĩa **healthcheck được định nghĩa đã thành công**, không chắc toàn bộ nghiệp vụ đã sẵn sàng; ví dụ `pg_isready` không kiểm tra migration, quyền SQL, dữ liệu tham chiếu hay đường kết nối từ API.
3. `depends_on` bảo đảm thứ tự theo điều kiện khi Compose khởi động/điều phối service, **không liên tục quản lý kết nối** sau khi API đã chạy.
4. Một container bị `unhealthy` nhưng PID 1 vẫn sống **không tự restart** chỉ nhờ `restart: unless-stopped`.
5. API cần cơ chế **retry kết nối với backoff, timeout, connection pool revalidation và reconnect** nếu DB mất kết nối trong lúc hệ thống chạy.

### 4.1. `restart` không làm healthcheck “khỏi cần”

Nếu chỉ có:

```yaml
depends_on:
  - db
```

Compose biết thứ tự start nhưng không nhất thiết chờ DB thực sự sẵn sàng. Thêm `restart: true` không thay chức năng `service_healthy`.

Ngược lại, thêm `condition: service_healthy` cũng không tự cấp policy restart sau khi một container tự crash.

**Thiết kế hợp lý** có thể cần cả ba: startup gating bằng healthcheck, phối hợp restart khi Compose chủ động cập nhật dependency và runtime restart policy cho từng container. Còn khả năng reconnect khi DB mất kết nối vẫn phải thuộc trách nhiệm của ứng dụng.

## 5. Bảng tình huống: cái gì thực sự restart?

Giả sử:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true

  db:
    image: example/db:1.0
    restart: on-failure
```

Hai image ở đây là placeholder; bảng dựa trên logic lifecycle, không cần chạy image thật.

| Sự kiện | DB | API | Cơ chế quyết định |
| --- | --- | --- | --- |
| `docker compose up -d` lần đầu | Được tạo/start trước API. | Start sau khi DB đáp ứng `condition`. | `depends_on` startup order/condition. |
| DB exit với mã lỗi, Engine policy khởi động lại DB | Có thể restart. | **Không tự restart theo `depends_on.restart`**. | `db.restart`, không có cascade Compose. |
| API exit bất thường | Không vì API exit. | Có thể tự restart do `api.restart`. | Runtime policy **của API**. |
| DB còn sống nhưng healthcheck `unhealthy` | Không tự restart chỉ bởi healthcheck. | Không tự restart chỉ bởi healthcheck DB. | Health status không phải restart event. |
| `docker compose restart db` | Restart do Compose. | Có thể restart vì `depends_on.db.restart: true`. | Compose-controlled dependency restart. |
| `docker compose restart --no-deps db` | Restart DB. | Không restart vì cạnh dependency bị bỏ qua trong thao tác này. | Cờ vận hành `--no-deps`. |
| `docker compose restart api` | Không bắt buộc restart. | Restart API. | Restart service được chỉ định; chiều phụ thuộc không đảo ngược. |
| `docker compose up -d` sau khi cập nhật image/config DB | Có thể recreate DB. | Có thể restart/recreate tùy mức thay đổi và quan hệ dependency. | Compose update/recreate, cần đọc log/IDs thực tế. |
| `docker compose restart api` sau khi sửa `environment` của API trong YAML | Không liên quan. | Restart container nhưng **không nhận giá trị environment mới**. | Restart khác recreate. |
| `docker compose down` | Bị dừng/xóa theo project. | Bị dừng/xóa theo project. | Dọn lifecycle của Compose, không phải Engine tự restart lại container đã xóa. |

**Không đọc bảng thành lời hứa rằng mỗi lệnh luôn tạo một container mới.** Restart thường giữ container ID, còn recreate tạo container khác. Điều này quan trọng khi kiểm tra bằng `docker inspect` và log.

## 6. Ví dụ thực tế: API + PostgreSQL với cấu hình an toàn

Dưới đây là mô hình Compose sát hơn với stack phát triển/kiểm thử tích hợp:

```yaml
name: api-db-example

services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    environment:
      DATABASE_HOST: db
      DATABASE_PORT: "5432"
      DATABASE_NAME: appdb
    depends_on:
      db:
        condition: service_healthy
        restart: true
    networks:
      - backend

  db:
    image: postgres:16-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    secrets:
      - db_password
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U app -d appdb
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s
    networks:
      - backend

networks:
  backend:

volumes:
  db_data:

secrets:
  db_password:
    file: ./secrets/db-password.txt
```

Ví dụ có hai điều kiện thực thi **chưa được cung cấp trong bài**: image `example/api:1.0` phải tồn tại và thực sự kết nối DB, còn file `./secrets/db-password.txt` phải được cấp an toàn ngoài Git. Không chạy nguyên file trên môi trường production.

### 6.1. Vai trò của từng lớp

- **Network:** API gọi DB qua tên service `db` và cổng **nội bộ** `5432`, không cần publish cổng database ra host.
- **Secret:** PostgreSQL nhận đường dẫn `/run/secrets/db_password`, không nhúng mật khẩu thật trong Compose YAML.
- **Volume:** `db_data` giữ dữ liệu PostgreSQL 16 qua việc tái tạo container, miễn là đường dẫn/version/volume đúng.
- **Healthcheck:** giúp Compose chờ DB `healthy` khi cần khởi động API.
- **`depends_on.db.restart: true`:** khi Compose chủ động bảo trì/cập nhật DB theo thao tác phù hợp, Compose restart API để ứng dụng có cơ hội kết nối lại.
- **`restart: unless-stopped` của API và DB:** Engine xử lý trường hợp một trong hai tiến trình kết thúc ngoài ý muốn; **không** lan restart tự động sang service còn lại.

### 6.2. Lựa chọn policy theo ứng dụng

Không phải mọi service đều nên `restart: unless-stopped`:

- API/web server chạy dài hạn có thể dùng `unless-stopped` hoặc `on-failure` tùy kỳ vọng vận hành.
- Worker xử lý queue cần đánh giá **idempotency**, ack/retry semantics và tác động khi restart trong lúc đang xử lý job.
- Migration/job một lần thường cần kết thúc thành công, không nên bị ép restart vô hạn chỉ vì policy `always`.
- Database cần volume, backup và shutdown đúng cách; restart policy **không phải** kế hoạch khôi phục dữ liệu.

Một policy quá mạnh có thể tạo vòng lặp container restart liên tục, che giấu lỗi config/secret và làm đầy log. Chọn policy sau khi hiểu đặc điểm tiến trình.

## 7. Bài thực hành: chứng minh hai cơ chế restart khác nhau

Lab dùng **hai container Alpine** để tránh phụ thuộc database thật và secrets. `upstream` giả lập dependency có thể “tự crash” bằng cách phát hiện một file marker; `consumer` giả lập API và chỉ in một dòng mỗi khi tiến trình chính bắt đầu.

Mục tiêu quan sát:

1. Khi **Compose chủ động restart upstream**, consumer cũng được restart do `depends_on.restart: true`.
2. Khi **upstream tự exit mã lỗi** và **Docker Engine** tự restart nó theo policy `on-failure`, consumer **không bị restart chỉ vì cạnh phụ thuộc**.
3. Nếu cần policy tự phục hồi cho bản thân consumer, phải đặt `services.consumer.restart`.

### 7.1. Tạo một file Compose riêng cho lab

Tạo thư mục `restart-semantics-lab` và tệp `compose.yaml`:

```yaml
name: restart-semantics-lab

services:
  upstream:
    image: alpine:3.20
    restart: "on-failure:3"
    command:
      - /bin/sh
      - -c
      - |
        echo upstream-boot
        touch /tmp/ready
        while :; do
          if [ -f /tmp/fail-once ]; then
            rm -f /tmp/fail-once
            echo upstream-exit-42
            exit 42
          fi
          sleep 1
        done
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/ready"]
      interval: 2s
      timeout: 2s
      retries: 5

  consumer:
    image: alpine:3.20
    restart: unless-stopped
    command:
      - /bin/sh
      - -c
      - |
        echo consumer-boot
        exec sleep 3600
    depends_on:
      upstream:
        condition: service_healthy
        restart: true
```

**Phân tích YAML:**

- `upstream.restart: "on-failure:3"` là **container policy** cho tiến trình `upstream`, chỉ áp dụng khi tiến trình kết thúc với exit code lỗi và theo giới hạn retry của Engine.
- `consumer.restart: unless-stopped` là **container policy riêng** của `consumer`, không liên quan đến việc upstream exit nếu consumer vẫn chạy.
- `consumer.depends_on.upstream.restart: true` yêu cầu Compose restart `consumer` sau một thao tác Compose tường minh restart/update `upstream`.
- `condition: service_healthy` chờ healthcheck của upstream thành công **khi Compose tạo/start consumer**.
- File `/tmp/ready` là tín hiệu sức khỏe giả lập, không kiểm tra ứng dụng mạng thực.
- File `/tmp/fail-once` được dùng để cố ý cho tiến trình upstream exit `42`, sau đó bị xóa trước khi exit để tránh crash lặp.
- `consumer` in `consumer-boot` mỗi lần khởi động tiến trình chính rồi ngủ đủ lâu để quan sát.

**Giới hạn lab:** đây là ví dụ mô phỏng. Trong production, cần healthcheck thực sự kiểm tra readiness, không chỉ sự tồn tại của file.

### 7.2. Kiểm tra cấu hình trước runtime

Trong thư mục lab:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config
```

Tìm trong output:

- `upstream.restart` là `on-failure:3`.
- `consumer.restart` là `unless-stopped`.
- Bên trong `consumer.depends_on.upstream` có `condition: service_healthy` và `restart: true`.

Nếu CLI quá cũ, hãy cập nhật Compose theo chính sách máy trước khi làm lab. `depends_on.restart` được hỗ trợ từ Compose **2.17.0**.

### 7.3. Start hai service và quan sát log ban đầu

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 upstream consumer
```

Kỳ vọng:

- `upstream` khởi động trước.
- Sau khi `upstream` healthy, `consumer` được start.
- Log `consumer` chứa **một dòng `consumer-boot`** cho lần start đầu.
- Log `upstream` chứa `upstream-boot`.

Không nên suy luận thứ tự từ **độ chính xác timestamp log** nếu hai thao tác diễn ra gần nhau; `condition: service_healthy` mới là quy tắc được khai báo.

### 7.4. Lưu thời điểm container consumer bắt đầu

Có thể xem metadata `StartedAt` của container để biết nó có thực sự restart.

Trên Bash Linux/macOS/WSL:

```bash
docker inspect --format '{{.State.StartedAt}}' \
  "$(docker compose ps -q consumer)"
```

Trên PowerShell có thể dùng:

```powershell
$consumerId = docker compose ps -q consumer
docker inspect --format '{{.State.StartedAt}}' $consumerId
```

Ghi lại thời điểm ban đầu **bằng ghi chú**, không cần tạo file mới trong repo. Có thể xem cả `docker compose logs --tail=30 consumer`. Docker Engine sẽ giữ container ID nếu chỉ restart **cùng container**; `StartedAt` mới là dấu hiệu hữu ích cho việc restart.

### 7.5. Tình huống A — Compose chủ động restart dependency

Chạy:

```bash
docker compose restart upstream
docker compose ps
docker compose logs --tail=30 upstream consumer
```

Theo quan hệ `consumer.depends_on.upstream.restart: true`, Compose xử lý restart `upstream` và cũng restart `consumer` để nó khởi động lại sau thao tác trên dependency.

**Kỳ vọng quan sát:**

- `upstream` có thêm lần `upstream-boot`.
- `consumer` có thêm lần `consumer-boot`.
- `StartedAt` của `consumer` thay đổi so với giá trị đã ghi trước đó.
- Container ID của consumer có thể giữ nguyên vì đây là **restart**, không bắt buộc recreate.

Hãy gọi lại lệnh xem `StartedAt`:

```bash
docker inspect --format '{{.State.StartedAt}}' \
  "$(docker compose ps -q consumer)"
```

Đây là bằng chứng riêng cho **Compose-controlled restart cascade**. Trong cấu hình này, consumer được restart **không phải vì tiến trình của nó lỗi**, mà vì Compose chủ động restart dependency.

### 7.6. Tình huống B — Upstream tự exit, Docker Engine tự restart

Trước khi giả lập lỗi, để upstream hoạt động ổn định trong trạng thái running sau một lần khởi động thành công; trên Docker Engine, restart policy có điều kiện giám sát container đã chạy thành công, thường sau tối thiểu khoảng **10 giây**. Không nên tạo crash ngay khoảnh khắc container vừa start rồi kết luận chính sách không hoạt động.

Ghi lại `StartedAt` hiện tại của `consumer` như ở bước trên.

Sau đó **từ chính upstream container**, tạo marker yêu cầu tiến trình chính exit:

```bash
docker compose exec -T upstream sh -c 'touch /tmp/fail-once'
```

Vòng lặp của upstream phát hiện file, xóa nó, in `upstream-exit-42` rồi kết thúc với exit code `42`. Docker Engine thấy lỗi và có thể restart **chính upstream** theo `restart: "on-failure:3"`.

Quan sát:

```bash
docker compose ps
docker compose logs --tail=40 upstream consumer
```

Kỳ vọng khi Engine đã xử lý tự phục hồi:

- `upstream` có thêm `upstream-boot` sau `upstream-exit-42`.
- `consumer` **không tự có thêm `consumer-boot` chỉ vì upstream được Engine restart**.
- `StartedAt` của `consumer` vẫn như trước tình huống B, miễn là bản thân consumer không lỗi và không có lệnh Compose khác tác động tới nó.

Có thể kiểm tra số lần restart của upstream từ Docker Engine:

```bash
docker inspect --format '{{.RestartCount}}' \
  "$(docker compose ps -q upstream)"
```

Nếu kiểm tra quá nhanh, bạn có thể thấy upstream đang tạm ở trạng thái exited/restarting; đọc lại `docker compose ps`/`logs` sau khi Engine hoàn thành thao tác. **Không chạy `docker compose up -d` giữa bước tạo lỗi và bước ghi nhận kết quả** vì một thao tác Compose chủ động có thể làm thay đổi quan sát.

**Kết luận của lab:** `upstream.restart` phục hồi upstream, còn `consumer.depends_on.upstream.restart` không tự cascade khi upstream được Engine restart.

### 7.7. Tình huống C — Dùng `--no-deps` khi restart dependency

Thử:

```bash
docker compose restart --no-deps upstream
docker compose logs --tail=30 upstream consumer
```

Kỳ vọng upstream restart, nhưng consumer không được restart theo quan hệ phụ thuộc bởi lệnh đã yêu cầu **không tác động đến dependents**.

Dùng tùy chọn này khi đã hiểu tác động của việc giữ consumer đang chạy trong lúc dependency bị restart. Với API/database thật, consumer phải có cơ chế reconnect, nếu không các kết nối cũ có thể không còn dùng được.

### 7.8. Tình huống D — Consumer tự lỗi sẽ do policy riêng quyết định

Mẫu `consumer.restart: unless-stopped` áp dụng **cho chính consumer** nếu tiến trình của nó kết thúc ngoài ý muốn. Để kiểm tra một cách có kiểm soát, thay `consumer.command` trong **lab riêng** thành một script có lệnh exit có chủ đích và quan sát `RestartCount`. Không cần làm điều đó để chứng minh `depends_on.restart`.

Không thử bằng cách kill container/ngắt daemon của những stack có dữ liệu thật. Trong lab hiện tại, hai container không chứa database hay secrets.

### 7.9. Dọn lab

```bash
docker compose down
```

Lab không khai báo named volume, vì vậy không cần `down -v`. `down` xóa các container của project; restart policy của Engine **không tạo lại container đã bị Compose xóa**. Nếu thực hành trên project khác có volume dữ liệu bền vững, tránh `down -v` khi không muốn mất dữ liệu.

## 8. Đọc trạng thái nào để kết luận đúng?

Không phải lúc nào tên container đổi hoặc không đổi cũng giúp xác định sự kiện.

| Tín hiệu | Giải thích | Giới hạn |
| --- | --- | --- |
| `docker compose ps` | Trạng thái service/container, healthcheck nếu có. | Ảnh chụp thời điểm hiện tại, có thể bỏ lỡ restart rất nhanh. |
| `docker compose logs --timestamps` | Dòng log boot, thời gian, lỗi của ứng dụng. | Phụ thuộc chương trình có in log chính xác hay không. |
| `docker compose ps -q api` | ID của container đang được Compose quản lý. | Container **restart** có thể giữ ID; **recreate** thay ID. |
| `docker inspect --format '{{.State.StartedAt}}' <id>` | Thời điểm container được start lần gần nhất. | Cần chọn đúng container ID và Docker context. |
| `docker inspect --format '{{.RestartCount}}' <id>` | Bộ đếm restart của container theo Docker Engine. | Có thể không phản ánh cùng cách đối với mọi thao tác Compose recreate; reset khi container mới được tạo. |
| `docker inspect --format '{{json .HostConfig.RestartPolicy}}' <id>` | Policy restart mà Engine nhận cho container. | Không thể hiện `depends_on.restart` vì quan hệ đó do Compose xử lý. |
| `docker compose config` | Cấu hình Compose hiệu lực, bao gồm policy và quan hệ depends_on. | Không chứng minh runtime đã thực thi một lần restart. |

**Kết hợp hai lớp bằng chứng:** dùng `docker compose config` để biết **đã khai báo gì**, sau đó dùng logs/`StartedAt`/`RestartCount` để biết **đã xảy ra gì**. Tránh kết luận chỉ từ câu “container vẫn Up”.

### 8.1. Kiểm tra policy thực tế trên Engine

Với Bash:

```bash
docker inspect --format '{{json .HostConfig.RestartPolicy}}' \
  "$(docker compose ps -q upstream)"
```

Trong lab, bạn kỳ vọng thấy restart policy tên `on-failure` và giới hạn retry tương ứng. Đây là cấu hình **Engine nhận**, khác với quan hệ `consumer.depends_on.upstream.restart: true` vốn nằm ở mô hình Compose.

Có thể kiểm tra quan hệ phụ thuộc bằng:

```bash
docker compose config
```

Tuy nhiên, trên project có mật khẩu/biến nhạy cảm, **không in full config ra CI log công khai**. Dùng `docker compose config --quiet` khi chỉ cần validation, hoặc kiểm tra một cách có kiểm soát.

## 9. Restart không phải recreate, và cả hai không tự giải quyết lỗi kết nối

### 9.1. Lệnh `restart` không áp dụng thay đổi YAML mới

Giả sử bạn sửa:

```yaml
services:
  api:
    environment:
      FEATURE_FLAG: "enabled"
```

rồi chạy:

```bash
docker compose restart api
```

Theo tài liệu Compose CLI, lệnh `restart` **không tạo lại container với cấu hình mới**, nên `FEATURE_FLAG` vừa thêm không tự có hiệu lực. Cần dùng thao tác `up` thích hợp để Compose so sánh và recreate container khi cấu hình hoặc image thay đổi:

```bash
docker compose up -d api
```

Tương tự, đổi file Compose để thêm `depends_on.restart: true` rồi chỉ gọi `restart` không có nghĩa một container đã chạy được “cập nhật” các thuộc tính runtime mới giống như recreate; cần xác minh mô hình và trạng thái bằng workflow `config` → `up` tương ứng.

### 9.2. Restart chỉ tạo cơ hội kết nối lại, không bảo đảm thành công

Khi DB restart:

- Các TCP connection cũ có thể bị cắt.
- API có thể giữ kết nối trong pool không còn hợp lệ.
- Một API được Compose restart có thể khởi động khi DB chưa sẵn sàng xử lý mọi request nghiệp vụ.
- Một API không được Compose restart vì đây là sự cố runtime vẫn phải tự reconnect.

Do đó code API nên có timeout, retry có backoff, xử lý lỗi giao dịch/connection pool và cơ chế health/readiness riêng. Không dùng restart policy như cách duy nhất để “chữa” kết nối database.

### 9.3. Bảo toàn volume không đồng nghĩa bảo toàn kết nối

`docker compose restart db` thường giữ container ID và named volume, nhưng socket client đang kết nối có thể bị ngắt. `docker compose up -d --force-recreate db` có thể tạo container ID mới mà vẫn dùng named volume cũ.

Nếu ứng dụng lưu dữ liệu trong database, phải kết hợp đúng named volume, backup, chính sách migration, thứ tự khởi động và cơ chế reconnect; `restart` ở bất kỳ cấp nào **không thay thế** những bảo đảm về dữ liệu.

## 10. Khi nào nên bật `depends_on.restart: true`?

Có thể cân nhắc trong các trường hợp:

- Một API không thể tự thiết lập lại connection pool đáng tin cậy và cần **restart có điều phối** sau khi người vận hành chủ động restart database trong môi trường dev/test.
- Một service đọc cấu hình từ dependency lúc startup và cần nạp lại sau khi Compose **cập nhật dependency**.
- Một stack tích hợp cần một quy tắc lifecycle rõ ràng khi CI thay thế mock server hoặc service nền do Compose quản lý.

Không nên bật một cách máy móc khi:

- Dependency thay đổi thường xuyên nhưng consumer hỗ trợ reconnect/hot reload tốt và restart không cần thiết.
- Consumer đang xử lý tác vụ dài, job có side effect, transaction quan trọng hoặc kết nối người dùng kéo dài; restart không cần thiết có thể gây gián đoạn.
- Sự cố chính là runtime crash và kỳ vọng hệ thống tự cascade khi DB tự restart; `depends_on.restart` **không** giải quyết kỳ vọng đó.
- Một healthcheck chỉ đo trạng thái cơ bản, còn yêu cầu nghiệp vụ cần retry và readiness sâu hơn.

Một mô hình nhiều service nên có **các cạnh dependency tối thiểu, đúng chiều**, không tạo chuỗi restart lan rộng nếu không có nhu cầu thực.

### 10.1. Bảng lựa chọn vận hành

| Mục tiêu | Cơ chế nên xem xét |
| --- | --- |
| Container API tự phục hồi khi chính nó exit bất thường | `services.api.restart: unless-stopped` hoặc policy phù hợp. |
| DB tự phục hồi sau khi tiến trình DB exit lỗi | `services.db.restart` phù hợp với đặc tính database. |
| API chờ DB sẵn sàng lúc start | `depends_on.db.condition: service_healthy` + DB `healthcheck`. |
| Compose restart/update DB thì API cũng restart | `depends_on.db.restart: true`. |
| DB tự restart bởi Engine nhưng API vẫn kết nối lại | **Retry/reconnect của ứng dụng**; Engine policy của API chỉ có tác dụng nếu API tự exit. |
| Muốn restart DB mà không động API | `docker compose restart --no-deps db`, dùng có chủ đích. |
| Muốn nhận thay đổi biến environment/image/volumes | `docker compose up -d` để Compose cập nhật/recreate khi cần, không chỉ `restart`. |
| Healthcheck `unhealthy` cần khắc phục | Chẩn đoán app/healthcheck; không mặc định policy restart chỉ vì health status. |

## 11. Lỗi thường gặp và chẩn đoán

| Hiện tượng | Nguyên nhân phổ biến | Hướng xử lý |
| --- | --- | --- |
| DB tự restart nhưng API không restart | DB do Engine policy restart, không có thao tác Compose tường minh. | Đây là giới hạn dự kiến của `depends_on.restart`; implement reconnect cho API. |
| `docker compose restart db` không restart API | Thiếu `depends_on.db.restart: true`, Compose CLI cũ, cấu hình khác hoặc chạy `--no-deps`. | Kiểm tra `docker compose version`, `config`, bộ `-f`/`-p`, dùng lệnh đúng. |
| API restart liên tục sau khi DB lỗi | API tự exit và `api.restart: always/unless-stopped` làm nó tự restart. | Xem logs API, sửa kết nối/retry/credential, tránh restart loop mù. |
| DB báo `unhealthy` nhưng Engine không restart DB | Runtime policy dựa trên tiến trình exit, không dựa trực tiếp vào health status. | Chẩn đoán healthcheck/app; bổ sung monitoring/repair có kiểm soát nếu cần. |
| API khởi động trước khi DB chấp nhận SQL | Chỉ dùng short `depends_on`/`service_started`, healthcheck yếu hoặc migration chưa xong. | Dùng `service_healthy` với probe hợp lý, migration và retry ở ứng dụng. |
| Đổi `environment` rồi `docker compose restart api` vẫn là giá trị cũ | Restart giữ container config đã tạo. | Dùng `docker compose up -d api` và xác minh recreate. |
| `restart: true` ở cấp service làm YAML lỗi | Cấp service yêu cầu restart policy chuỗi, không phải boolean. | Đặt `restart: unless-stopped` ở service; boolean `true` chỉ ở `depends_on.<dependency>.restart`. |
| `restart: unless-stopped` nằm dưới `depends_on.db` bị từ chối | Trường phụ thuộc nhận boolean, không nhận policy string. | Di chuyển policy lên đúng service hoặc dùng `restart: true` ở cạnh dependency. |
| Restart cascade không như dự đoán trong CI | CI dùng project/file/Compose version khác; dùng `--no-deps` hoặc thay đổi topology. | Log version, `docker context show`, `config --quiet` và output runtime. |
| Container `api` có ID cũ nhưng log boot thêm lần mới | API được restart **cùng container**, không phải recreate. | Kiểm tra `StartedAt` và logs; không dựa riêng vào ID. |
| Container có ID mới sau `up` | Compose đã recreate do image/config thay đổi. | So sánh `config` và image; xác minh mounts/volumes sau recreate. |
| `on-failure` không hoạt động ngay lần đầu | Container chưa đạt điều kiện được Engine giám sát, hoặc exit code bằng 0. | Kiểm tra exit code, thời gian sống và policy từ `docker inspect`. |
| `always` và `unless-stopped` khác khi daemon restart | Có lịch sử container dừng thủ công. | Đối chiếu hành vi policy và trạng thái trước daemon restart. |
| `restart` cứu được DB nhưng dữ liệu trống | Volume sai target/project/context hoặc dữ liệu chưa được ghi bền vững. | Kiểm tra named volumes, mount path, backup và trạng thái ứng dụng. |

Một câu hỏi chẩn đoán rất hữu ích là: **“Ai đã thực hiện restart lần này?”** Nếu câu trả lời là *Docker Engine vì process exit*, đừng mong quan hệ `depends_on.restart` tự lan truyền. Nếu câu trả lời là *Compose CLI do người vận hành chạy lệnh*, hãy đối chiếu quan hệ dependency và cờ `--no-deps`.

## 12. Quy trình kiểm tra trong CI và bảo trì stack

Với stack nhiều service, có thể áp dụng các bước sau:

1. **Chọn đúng project:** xác định `-f`, `-p`, `--env-file` và Docker context đang dùng.
2. **Kiểm tra cú pháp:** `docker compose config --quiet`.
3. **Xác định quan hệ:** service nào phụ thuộc service nào, cạnh nào có `restart: true` và điều kiện readiness nào.
4. **Kiểm tra policy riêng:** service nào dùng `"no"`, `on-failure`, `always` hay `unless-stopped`; chúng có phù hợp vai trò hay không.
5. **Chuẩn bị dữ liệu/secret:** mount volume đúng data dir, cấp secrets ngoài YAML, kiểm tra healthcheck.
6. **Khởi chạy:** `docker compose up -d`, sau đó `ps`/logs và integration test.
7. **Bảo trì có mục đích:** nếu cần restart dependency và dependent, dùng thao tác Compose phù hợp; nếu không muốn lan restart, cân nhắc `--no-deps`.
8. **Kiểm thử failure thật:** trong môi trường cô lập, cho tiến trình dependency exit và xác minh ứng dụng **tự reconnect** mà không dựa vào `depends_on.restart`.
9. **Dọn có kiểm soát:** `down` đúng project; không dùng `down -v` khi dữ liệu cần được giữ.

Ví dụ lệnh với file CI giả định:

```bash
docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_test \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.ci.yaml \
  --env-file ./env/ci.env \
  -p integration_test \
  up -d
```

Lưu ý `compose.ci.yaml` và `env/ci.env` phải tồn tại trong dự án thật. Dùng cùng bộ tham số ở `ps`, `logs` và `down`. Không dùng bài lab giả lập crash trên production hoặc trên container chứa dữ liệu cần giữ.

## 13. Bài tập tự đánh giá

### Câu 1 — Xác định đúng cấp restart

Cấu hình:

```yaml
services:
  api:
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
  db:
    restart: on-failure
    image: postgres:16-alpine
```

**Hỏi:** Ba trường `restart` khác nhau thế nào?

**Đáp án:** `api.restart: unless-stopped` là Engine policy riêng cho API; `db.restart: on-failure` là Engine policy riêng cho DB; `api.depends_on.db.restart: true` là quy tắc Compose restart API khi Compose chủ động update/restart DB.

### Câu 2 — DB tự crash rồi được Engine restart

DB exit mã `42`, policy `on-failure` của nó khiến Docker Engine restart DB. API vẫn chạy bình thường.

**Hỏi:** `depends_on.db.restart: true` có ép API restart không?

**Đáp án:** Không. Đây là restart tự động do runtime, không phải thao tác Compose tường minh. API phải reconnect nếu kết nối cũ mất.

### Câu 3 — Người vận hành restart DB bằng Compose

Người vận hành chạy `docker compose restart db` và API có `depends_on.db.restart: true`.

**Hỏi:** Điều gì được kỳ vọng?

**Đáp án:** Compose restart DB và cũng restart API phụ thuộc theo quy tắc này, trừ khi thao tác có tùy chọn/điều kiện loại trừ như `--no-deps`. Kiểm tra bằng `StartedAt`/logs chứ không chỉ container ID.

### Câu 4 — Healthcheck thất bại

DB chuyển sang `unhealthy` nhưng tiến trình DB không exit. DB có `restart: unless-stopped`.

**Hỏi:** Docker Engine có nhất thiết restart DB không?

**Đáp án:** Không. Restart policy gắn với trạng thái dừng/kết thúc tiến trình container, không tự động kích hoạt chỉ vì healthcheck `unhealthy`.

### Câu 5 — Thay image nhưng chỉ restart

Bạn đổi `image` hoặc `environment` trong YAML rồi chạy `docker compose restart api`.

**Hỏi:** Có chắc container dùng image/cấu hình mới không?

**Đáp án:** Không. `restart` restart container cũ. Dùng `docker compose up -d api` để Compose so sánh và recreate khi cần, sau đó xác minh image/config thực tế.

### Câu 6 — Phân biệt `depends_on` và retry

API phụ thuộc PostgreSQL, dùng `condition: service_healthy` và `restart: true`. Mạng mất kết nối 20 giây sau khi stack đã chạy.

**Hỏi:** Có thể chỉ dựa vào hai trường này để phục hồi không?

**Đáp án:** Không. Ứng dụng cần timeout/retry/backoff/reconnect. `depends_on.condition` là gating lúc startup và `depends_on.restart` không giám sát mất kết nối trong runtime.

### Câu 7 — Chọn policy cho worker xử lý job

Worker xử lý tác vụ có side effect, có thể đang ghi kết quả dở thì bị restart. Nhóm muốn đặt `restart: always` và `depends_on.db.restart: true` cho tất cả service.

**Hỏi:** Có rủi ro gì?

**Đáp án:** Restart có thể làm job thực hiện lại, tạo side effect trùng hoặc bị ngắt giữa chừng. Cần cơ chế ack/idempotency/transaction, graceful shutdown và xác định thực sự có cần cascade restart không; không áp policy mạnh cho mọi service.

### Checklist hoàn thành

- Tôi có thể chỉ ra **service-level `restart`** và **`depends_on.<dependency>.restart`** trong cùng một file.
- Tôi biết Docker Engine restart **một container** theo policy, còn Compose restart **dependent service** sau thao tác Compose trên dependency.
- Tôi không kỳ vọng `depends_on.restart: true` tự lan truyền khi dependency bị runtime restart do crash.
- Tôi biết `service_healthy` không phải giám sát và phục hồi liên tục sau startup.
- Tôi biết `docker compose restart` không áp dụng thay đổi YAML/image mới như thao tác recreate.
- Tôi dùng `docker compose config`, `ps`, logs, `StartedAt` và `RestartCount` để chứng minh hành vi.
- Tôi có thể thiết kế cơ chế retry/reconnect ở ứng dụng, chọn policy đúng vai trò service và bảo vệ volume/secret khi bảo trì.

## Tài liệu tham khảo

- [Docker Docs — Compose Specification: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on) — cú pháp dài, `restart`, `condition` và `required`.
- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/) — ví dụ `depends_on.restart: true`, `service_healthy` và thao tác Compose chủ động.
- [Docker Docs — Compose services: restart](https://docs.docker.com/reference/compose-file/services/#restart) — các restart policy của container.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/) — hành vi Engine policy, container exit và daemon restart.
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/) — restart service, tùy chọn `--no-deps` và giới hạn với thay đổi cấu hình.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — create/start/recreate container theo cấu hình và image.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/) — xác minh mô hình Compose trước khi chạy.
- [Docker Docs — Compose Deploy Specification: restart_policy](https://docs.docker.com/reference/compose-file/deploy/#restart_policy) — policy trong deploy, cần phân biệt với service-level `restart` và dependency restart.
