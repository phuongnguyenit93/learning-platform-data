# Thứ tự phụ thuộc và giới hạn của depends_on

## 1. Bài toán: container khởi động không có nghĩa ứng dụng sẵn sàng

Một hệ thống Docker Compose có thể gồm **API → Redis**, **API → PostgreSQL** hoặc **web → API → database**. Nếu khởi động mọi container cùng lúc, API có thể gọi database trước khi database hoàn tất recovery, chạy migration hoặc mở cổng mạng. Lần đầu triển khai có thể thất bại, còn lần thứ hai lại hoạt động. Lỗi dạng này thường là **race condition lúc khởi động**, không nhất thiết do Docker network hỏng.

Trong Docker Compose, thuộc tính **`depends_on`** cho phép khai báo quan hệ phụ thuộc giữa các service. Nó giúp Compose quyết định thứ tự tạo/khởi động, có thể **chờ healthcheck hoặc một tác vụ khởi tạo hoàn tất thành công** theo cú pháp cấu hình. Tuy nhiên, `depends_on` **không phải** cơ chế bảo đảm rằng các dịch vụ phụ thuộc luôn khỏe trong toàn bộ vòng đời hệ thống.

Bài thuộc chương **Docker Compose** của module **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER**. Chủ đề nối kiến thức về Docker Engine, image, container, mạng, volume, Dockerfile, BuildKit, Compose, giới hạn tài nguyên, bảo mật chuỗi cung ứng và chẩn đoán lỗi triển khai.

Sau khi học, bạn có thể:

- Phân biệt **container created**, **running**, **healthy**, **application ready** và **job completed successfully**.
- Viết `depends_on` dạng ngắn và dài với các điều kiện `service_started`, `service_healthy` và `service_completed_successfully`.
- Dùng `healthcheck` để biểu thị mức sẵn sàng cần thiết và hiểu giới hạn của phép đo đó.
- Giải thích quan hệ thứ tự **khởi động và dừng**, đồ thị phụ thuộc, và tác động của `restart: true` hoặc `required: false` ở dạng dài.
- Tránh giả định Compose tự restart API khi database bị hỏng, hoặc tự chạy migration ở mọi lần khởi động.
- Thiết kế timeout, retry/backoff, reconnect, idempotent initialization và graceful shutdown bên trong ứng dụng.
- Thực hành một stack gồm Redis, job khởi tạo chạy một lần và Python API phụ thuộc vào cả hai.
- Quan sát trạng thái bằng `docker compose ps`, `logs`, `docker inspect`, thử HTTP và tìm nguyên nhân khi service bị chặn khởi động.

## 2. Hiểu đúng tầng trách nhiệm của Compose

### 2.1 Compose điều phối việc tạo và khởi động trên Docker Engine

Docker Engine chịu trách nhiệm tạo/chạy container, cấp network và gắn volume. Compose đọc `compose.yaml` rồi sắp xếp các thao tác dựa trên mô hình `services`, `networks`, `volumes` và quan hệ phụ thuộc đã khai báo.

```mermaid
flowchart TD
    FILE["compose.yaml"] --> CLI["docker compose up"]
    CLI --> GRAPH["Phân tích quan hệ depends_on"]
    GRAPH --> CACHE["Khởi động cache / database"]
    CACHE --> COND{"Điều kiện phụ thuộc đạt?"}
    COND -->|"Có"| API["Khởi động API"]
    COND -->|"Chưa hoặc thất bại"| HOLD["Chờ, báo lỗi hoặc dừng theo ngữ nghĩa điều kiện"]
    API --> RUNTIME["Ứng dụng tiếp tục tự xử lý lỗi runtime"]
    RUNTIME -.->|"Dependency mất kết nối về sau"| RETRY["Timeout, retry, reconnect, backpressure"]
```

Đồ thị được dùng khi Compose thực hiện các thao tác thích hợp. **Không có vòng lặp Compose bắt buộc liên tục tái đánh giá `depends_on` theo từng giây để dừng/khởi động lại tất cả service.** Đây là khác biệt quan trọng giữa **điều kiện khởi động** và **quản lý sức khỏe liên tục**.

### 2.2 Năm trạng thái dễ bị đánh đồng

| Trạng thái | Ý nghĩa | Điều chưa được chứng minh |
| --- | --- | --- |
| **Created** | Docker đã tạo object container, image/mount/network config liên quan | Process ứng dụng đã chạy |
| **Running** | Process chính container đang chạy | Database đã accept queries hoặc API đã xử lý được request |
| **Healthy** | Healthcheck đã báo thành công theo cơ chế Engine | Mọi phụ thuộc, giao dịch và tính đúng nghiệp vụ đều ổn |
| **Ready** | Ứng dụng đạt điều kiện cho phép nhận công việc theo định nghĩa cụ thể | Ứng dụng sẽ luôn ready từ nay về sau |
| **Completed successfully** | Job/process đã kết thúc với exit code thành công | Kết quả ngoài container đã được áp dụng đúng và còn hiệu lực mãi |

Một container PostgreSQL có thể `running` nhưng còn khởi tạo dữ liệu. Một server HTTP có thể trả 200 ở `/health` nhưng `/ready` cần trả 503 khi Redis hoặc database không truy cập được. Một job migration có thể kết thúc exit code 0 nhưng chưa tạo đủ dữ liệu nếu bản thân script bỏ qua lỗi.

**Điều kiện nào phù hợp phải xuất phát từ hợp đồng của ứng dụng**, không chỉ từ mong muốn “dịch vụ xanh trên dashboard”.

### 2.3 Phân biệt startup dependency và runtime dependency

Với API cần PostgreSQL để phục vụ request:

- **Startup dependency:** khi tạo API lần đầu, đợi PostgreSQL đã khởi động hoặc sẵn sàng tới một mức nhất định.
- **Runtime dependency:** sau khi API đã chạy, PostgreSQL vẫn có thể mất kết nối, restart, failover hoặc thay đổi địa chỉ.
- **Shutdown dependency:** khi dừng cả stack, API thường nên ngừng nhận request trước khi database bị dừng.

`depends_on` giúp **thể hiện thứ tự** và một số điều kiện của quá trình Compose start/stop. Nhưng ứng dụng vẫn cần cơ chế kết nối lại, timeout và xử lý lỗi runtime.

## 3. Cú pháp ngắn: depends_on dạng danh sách

### 3.1 Ví dụ cơ bản

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      - db
      - cache

  db:
    image: postgres:17

  cache:
    image: redis:7.4-alpine
```

Đây là ví dụ về **cú pháp và quan hệ**, chưa phải stack chạy được vì PostgreSQL cần cấu hình khởi tạo/credentials thích hợp, còn image `example-api:dev` chỉ là placeholder.

Trong thao tác Compose thông thường, `api` phụ thuộc hai service `db` và `cache`:

1. Compose sắp xếp để **tạo và khởi động các dependency trước service phụ thuộc**.
2. Trong quá trình dừng/gỡ theo dependency graph, service phụ thuộc thường được **dừng/gỡ trước dependency**.
3. `depends_on` dạng ngắn **không có điều kiện đợi healthcheck sẵn sàng** như `service_healthy`.
4. Khi dependency mới `running`, API có thể vẫn lỗi vì database chưa ready.

### 3.2 Minh họa thứ tự

```mermaid
flowchart LR
    DB["db: started"] --> API["api: started"]
    CACHE["cache: started"] --> API
    API -.->|"Khi dừng cả project"| REV["api dừng trước db/cache"]
```

Đồ thị **không yêu cầu db phải khởi động trước cache** hoặc ngược lại nếu hai service không phụ thuộc lẫn nhau. Builder/Compose có thể thực hiện các công việc độc lập song song. Đừng suy ra thứ tự tuyệt đối chỉ dựa trên vị trí các block trong YAML.

### 3.3 Cú pháp ngắn tương ứng điều kiện nào?

Cú pháp ngắn về ý định tương tự việc dùng điều kiện **`service_started`** trong dạng dài. Cần tránh nói rằng nó “đợi database sẵn sàng nhận truy vấn”, vì container process running chỉ là điều kiện rất yếu.

Ví dụ dạng dài tương đương mục đích khởi động:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      db:
        condition: service_started
  db:
    image: postgres:17
```

Khi muốn mạnh hơn mức process started, phải thêm **healthcheck đúng nghĩa** và dùng điều kiện `service_healthy`.

## 4. Cú pháp dài: ba điều kiện phụ thuộc

Trong Compose hiện đại, `depends_on` dạng ánh xạ cho phép mô tả điều kiện khác nhau cho từng dependency:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      cache:
        condition: service_healthy
      init_data:
        condition: service_completed_successfully

  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  init_data:
    image: busybox:1.36
    command: ["sh", "-c", "echo initialized"]
    restart: "no"
```

Ở đây, Compose cần cache được đánh dấu healthy và job `init_data` hoàn tất thành công trước khi khởi động API trong ngữ cảnh khởi động/áp dụng mô hình có hỗ trợ các điều kiện này.

### 4.1 Bảng so sánh điều kiện

| Điều kiện | Compose chờ điều gì? | Khi nào nên dùng? | Giới hạn |
| --- | --- | --- | --- |
| `service_started` | Dependency đã được **khởi động** theo trạng thái Compose xét đến | Service chỉ cần tồn tại trước, app có retry tốt hoặc không có healthcheck đáng tin | Không chứng minh readiness |
| `service_healthy` | Dependency có **healthcheck và đã healthy** | API cần cache/database sẵn sàng ở mức kiểm tra được | Tùy chất lượng healthcheck; không theo dõi liên tục để tự restart downstream |
| `service_completed_successfully` | Job dependency **kết thúc thành công** | Init data, generate config, migration one-shot | Không phù hợp daemon chạy mãi; exit 0 không tự chứng minh side effect đúng |

Các điều kiện được đánh giá theo **hoạt động Compose và khả năng triển khai**. Khi service đã chạy từ trước hoặc khi người dùng bypass dependencies bằng tùy chọn riêng, đừng mặc định toàn bộ gate sẽ được chạy lại như ở một project mới.

### 4.2 Khi nào dùng `service_started`?

Dùng khi dependency không có kiểm tra readiness hoặc ứng dụng phụ thuộc có khả năng xử lý kết nối lỗi một cách an toàn. Ví dụ một metrics collector có thể khởi động trước server mà nó sẽ theo dõi: nó tự thử lại, không phải bắt buộc đợi server khỏe mới được chạy.

Tuy nhiên, nếu API thoát ngay khi DB chưa sẵn sàng và không có retry, chỉ dùng `service_started` sẽ tạo race condition khó đoán.

### 4.3 Khi nào dùng `service_healthy`?

Dùng khi dependency có **healthcheck** kiểm tra đúng điều kiện cần trước lúc consumer bắt đầu. Ví dụ Redis đáp ứng `PING`, PostgreSQL nhận kết nối hoặc message broker đã sẵn sàng một số tài nguyên cần thiết.

Điều kiện này đòi hỏi service có healthcheck hoạt động. Nếu healthcheck bị cấu hình sai, command không tồn tại trong image hoặc test quá nghiêm ngặt, dependent service có thể không được khởi động theo mong muốn.

### 4.4 Khi nào dùng `service_completed_successfully`?

Dùng cho service dạng **tác vụ một lần**, cần chạy và kết thúc trước khi consumer được khởi động:

```yaml
services:
  setup:
    image: busybox:1.36
    command: ["sh", "-c", "echo setup-ok"]
    restart: "no"

  api:
    image: example-api:dev
    depends_on:
      setup:
        condition: service_completed_successfully
```

`setup` chạy rồi kết thúc exit code 0 thì dependency condition đạt. Nếu `setup` trả exit code khác 0, một lần khởi động mới có thể bị chặn hoặc báo lỗi phụ thuộc. Không dùng điều kiện này để đợi server PostgreSQL chạy mãi: **database daemon không được kỳ vọng exit code 0 rồi mới có thể phục vụ API**.

### 4.5 Không kết hợp sai yêu cầu

Một service có thể có nhiều dependencies với điều kiện khác nhau:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      database:
        condition: service_healthy
      migration:
        condition: service_completed_successfully
      metrics:
        condition: service_started
```

Với đồ thị phức tạp, cần xác định rõ **migration phụ thuộc database**. Nếu không, Compose có thể khởi động migration trước khi DB ready dù API cuối cùng vẫn đang đợi cả hai. Phụ thuộc phải được đặt ở **service thực sự cần chờ**, không chỉ ở service đích cuối cùng.

## 5. Healthcheck: điều kiện tốt chỉ khi phép đo tốt

### 5.1 Healthcheck được thực hiện như thế nào?

Docker Engine hỗ trợ lệnh healthcheck theo image hoặc cấu hình container. Một healthcheck thường có:

- **`test`:** lệnh hoặc biểu thức trả exit code 0 khi đạt.
- **`interval`:** khoảng thời gian giữa các lần kiểm tra theo cơ chế Engine.
- **`timeout`:** giới hạn thời gian cho một lần kiểm tra.
- **`retries`:** số lần thất bại liên tiếp trước khi bị đánh dấu unhealthy theo quy tắc Engine.
- **`start_period`:** khoảng cho phép ứng dụng warm-up mà lỗi kiểm tra ban đầu không bị đánh giá giống giai đoạn hoạt động ổn định.

Ví dụ Redis:

```yaml
services:
  cache:
    image: redis:7.4-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
```

Container Redis phải thật sự có công cụ `redis-cli`. Nếu chỉ dùng lệnh `curl` trong một image distroless không có curl, healthcheck sẽ lỗi dù ứng dụng có thể vẫn phục vụ tốt.

### 5.2 Healthcheck tiến trình và readiness có khác nhau?

Một số ứng dụng có hai kiểu endpoint:

| Endpoint | Mục đích | Nội dung nên kiểm tra |
| --- | --- | --- |
| `/health` hoặc `/live` | Process và event loop còn có thể trả lời không | Kiểm tra nhẹ, không gây tải hoặc phụ thuộc quá nhiều external systems |
| `/ready` | Có nên gửi traffic/công việc tới instance này không | Những điều kiện thiết yếu: DB/cache/config/migration nếu thực sự bắt buộc |
| `/startup` (nếu thiết kế có) | Ứng dụng đã khởi tạo xong chưa | Migrations/cache warm-up hoặc khởi tạo cần trước phục vụ |

Docker Engine chỉ có **một health status** chính cho một container theo cơ chế healthcheck thông thường; tên endpoint và cách đo là do ứng dụng quyết định. Không giả định Docker tự phân biệt Kubernetes liveness/readiness/startup probes thành ba cơ chế điều phối riêng.

### 5.3 Cẩn trọng với `pg_isready` và TCP port

`pg_isready` có thể kiểm tra PostgreSQL có chấp nhận kết nối hay không, nhưng **không chứng minh** mọi schema/migration, credentials của ứng dụng hoặc transaction nghiệp vụ đã sẵn sàng. Tương tự, mở được TCP 5432 chỉ chứng minh có listener/đường mạng, chưa chắc một truy vấn SQL cần thiết thành công.

Nếu API cần bảng `orders` mới được tạo, nên có **migration job được kiểm soát** hoặc app-level readiness query phù hợp. Không biến healthcheck thành lệnh chạy migration có tác dụng thay đổi dữ liệu ở mỗi lần kiểm tra định kỳ.

### 5.4 Healthcheck không được quá nặng

Một healthcheck chạy mỗi vài giây nên:

- Có timeout ngắn và giới hạn số kết nối/tác vụ.
- Không chạy query quét bảng lớn hoặc tạo object.
- Không gửi email, charge payment hay gọi hệ thống bên ngoài làm thay đổi trạng thái.
- Trả lỗi rõ khi dependency cần thiết không thể đáp ứng.
- Không in password/token hay dữ liệu nhạy cảm trong log.
- Được kiểm thử ở startup, peak load, dependency restart và khi cạn CPU/memory/PIDs.

Nếu healthcheck tự tạo quá nhiều process hoặc connections, nó còn có thể **góp phần làm service quá tải**. Đừng coi trạng thái healthy là bằng chứng đầy đủ về tính đúng nghiệp vụ.

## 6. Đồ thị phụ thuộc và thứ tự khởi động/dừng

### 6.1 Compose xử lý một đồ thị có hướng

Giả sử:

- `cache` được khởi động và kiểm tra healthy.
- `setup` cần cache healthy để ghi trạng thái ban đầu.
- `api` cần cache healthy và setup completed successfully.
- `web` cần API healthy để cho người dùng truy cập.

```mermaid
flowchart LR
    CACHE["cache healthy"] --> SETUP["setup chạy một lần, exit 0"]
    CACHE --> API["api healthy"]
    SETUP --> API
    API --> WEB["web started"]
```

Một thứ tự hợp lệ có thể là `cache → setup → api → web`. Tuy nhiên, không nên dựa vào vị trí khai báo service trong tệp hoặc tưởng mọi cặp service đều được xếp tuần tự tuyệt đối. Điều kiện và quan hệ trong **đồ thị** mới quan trọng.

### 6.2 Dừng theo hướng ngược

Khi dừng toàn bộ stack theo quan hệ phụ thuộc, Compose thường **dừng service phụ thuộc trước dependencies**. Động cơ là cho consumer có cơ hội dừng xử lý request hoặc flush công việc trước khi nguồn dữ liệu bị dừng.

Ví dụ API phụ thuộc database: khi dừng toàn project, API nên có cơ hội ngừng nhận traffic trước khi DB bị gỡ. Nhưng điều này **không tự tạo graceful shutdown trong ứng dụng**.

Ứng dụng còn phải xử lý `SIGTERM`, ngừng nhận request mới, chờ work in-flight có thời hạn, đóng kết nối và thoát. Có thể cấu hình `stop_grace_period` cho service trong Compose nếu cần:

```yaml
services:
  api:
    image: example-api:dev
    stop_grace_period: 30s
    depends_on:
      db:
        condition: service_healthy
```

Thời gian 30 giây là ví dụ, không phải SLA đúng cho mọi workload. Nếu API không xử lý tín hiệu dừng, một grace period dài cũng không khiến nó shutdown sạch.

### 6.3 Không tạo vòng phụ thuộc

Một chu trình như `api → worker → db → api` khiến không thể có thứ tự phụ thuộc hợp lý. Hãy thiết kế đồ thị không vòng cho startup dependencies và tách các hành vi đồng khởi động thành **retry logic/runtime discovery** khi thích hợp.

Ví dụ sai về ý tưởng:

```yaml
services:
  api:
    image: example-api:dev
    depends_on: [worker]
  worker:
    image: example-worker:dev
    depends_on: [api]
```

Ở đây cả hai đều đợi nhau theo quan hệ cấu hình. Cần tách trách nhiệm: có thể cho cả API và worker phụ thuộc một database/cache chung nhưng **không buộc API và worker cùng chờ nhau** nếu chúng chỉ giao tiếp lúc runtime.

## 7. `restart: true` trong depends_on không phải restart policy

### 7.1 Hai `restart` có tên giống nhưng nghĩa khác

So sánh:

```yaml
services:
  api:
    image: example-api:dev
    restart: unless-stopped
    depends_on:
      cache:
        condition: service_healthy
        restart: true

  cache:
    image: redis:7.4-alpine
```

- **`api.restart: unless-stopped`** là chính sách Docker Engine restart **container API** theo vòng đời process.
- **`api.depends_on.cache.restart: true`** là tùy chọn quan hệ của Compose: khi dependency cache được Compose **cập nhật/khởi động lại bằng một thao tác Compose tường minh** thuộc phạm vi hỗ trợ, Compose có thể restart dependent API để kết nối lại.
- `restart: true` nằm trong `depends_on` **không** yêu cầu Engine tự restart API mỗi khi cache chết và được restart tự động bởi runtime.

Tính năng `depends_on.<service>.restart: true` có ở các phiên bản Docker Compose mới hơn (mốc giới thiệu trong Docker Compose 2.17.0). Nếu Compose cũ không nhận cấu hình, cần nâng phiên bản theo quy trình hạ tầng hoặc chọn giải pháp lifecycle khác.

### 7.2 Tình huống nào không được tự động bảo đảm?

| Sự kiện | Có thể kỳ vọng điều gì? | Không nên suy luận |
| --- | --- | --- |
| `docker compose up` tạo project mới | Dependency graph và conditions được áp dụng theo cấu hình | Sau đó mọi sự cố dependency đều tự dẫn đến restart API |
| `docker compose restart cache` | Thao tác Compose tường minh có thể kích hoạt dependent restart khi dùng tùy chọn hỗ trợ | Bất kỳ container runtime restart nào cũng có cùng hiệu ứng |
| Redis process crash và Engine tự restart | Cache có thể chạy lại theo chính sách của chính nó | API chắc chắn tự restart nhờ `depends_on.restart` |
| Cache chuyển `unhealthy` nhưng process vẫn chạy | Health status được cập nhật, API có thể phát hiện lỗi qua request | Compose chắc chắn dừng/recreate API ngay |
| Mất kết nối mạng tạm thời | Ứng dụng cần retry/reconnect | YAML tự duy trì TCP connection |

Tùy phiên bản Compose/loại thao tác, chi tiết áp dụng dependent restart có thể khác. **Không lấy một lần thử `docker compose restart` làm cam kết restart-on-health-change.**

### 7.3 Nên ưu tiên resilience trong ứng dụng

Nếu API cần Redis, hãy thiết kế client:

- Kết nối lại khi socket bị đóng.
- Giới hạn connect/read timeout.
- Dùng retry có backoff và jitter; tránh retry vô hạn tốc độ cao.
- Có circuit breaker hoặc degraded mode nếu nghiệp vụ cho phép.
- Không làm mất dữ liệu/ghi trùng khi request được retry.
- Báo readiness 503 khi dependency bắt buộc mất kết nối, rồi hồi phục khi kết nối lại.

Bổ sung `restart: true` có thể hữu ích khi chủ động cập nhật dependency nhưng **không thay được các cơ chế này**.

## 8. `required: false` và dependency không bắt buộc

Trong phiên bản Compose hỗ trợ (Docker Compose 2.20.0 trở lên), dạng dài có thể thêm `required: false`:

```yaml
services:
  api:
    image: example-api:dev
    depends_on:
      metrics:
        condition: service_started
        required: false

  metrics:
    image: example-metrics:dev
    profiles:
      - observability
```

Ý định: service `metrics` là dependency **không bắt buộc**, Compose có thể cảnh báo thay vì xem sự vắng mặt/không sẵn có của nó là lỗi chặn toàn bộ consumer. Điều này hữu ích khi observability/debugging là tùy chọn và API vẫn hoạt động được khi metrics chưa chạy.

**Không được hiểu `required: false` là “đảm bảo API không bao giờ cần metrics”.** Ứng dụng cũng phải xử lý tình huống thành phần đó không tồn tại. Nếu API thực sự không thể phục vụ request khi thiếu DB, phải giữ dependency đó là bắt buộc theo chính sách.

### 8.1 Kết hợp với profiles cần thận trọng

Một service gắn `profiles:` có thể bị loại khỏi tập cấu hình đang bật. Compose còn áp quy tắc validity khi tham chiếu giữa những service có profiles khác nhau. `required: false` có thể hữu ích cho dependency tùy chọn trong những tổ hợp cấu hình được hỗ trợ, nhưng không thay việc **kiểm tra mô hình Compose hợp lệ** theo profiles và phiên bản đang dùng.

Luôn chạy:

```bash
docker compose config
docker compose --profile observability config
```

Hai lệnh cho thấy cấu hình ở hai tập profile khác nhau; việc service có được tạo/chạy còn phụ thuộc thao tác thực tế. Không coi YAML mẫu này là lời bảo đảm mọi phiên bản Compose cũ đều nhận `required` hoặc mọi tổ hợp profiles đều hợp lệ.

## 9. Những giới hạn mà depends_on không giải quyết

### 9.1 Không theo dõi sẵn sàng xuyên suốt runtime

Hãy xét:

1. Redis healthy lúc 10:00.
2. API được Compose khởi động lúc 10:01.
3. Redis mất mạng lúc 10:05.
4. API vẫn running, nhưng những request cần Redis bắt đầu thất bại.

`depends_on: condition: service_healthy` không tự chuyển sang cơ chế “chờ lại để restart API” ở bước 3. Một ứng dụng không biết reconnect sẽ tiếp tục lỗi; ứng dụng có reconnect/backoff có thể hồi phục khi Redis quay lại.

### 9.2 Không tự tạo network isolation hoặc publish port

`depends_on` không tạo ra quyền truy cập giữa hai service nếu chúng **không chia sẻ network** hoặc không có route hợp lệ. Service A có thể đợi B healthy nhưng vẫn không phân giải tên B do A không nằm trên network của B.

Tương tự, `depends_on` không publish cổng database cho host. Kết nối nội bộ thường dùng DNS tên service trên user-defined Docker network, không cần `ports:` cho DB.

### 9.3 Không bảo đảm dữ liệu đã đúng phiên bản

Database healthy có thể chưa có schema do migration của bản phát hành mới yêu cầu. Một job migration exit 0 cũng không tự chứng minh migration an toàn khi chạy lại, xử lý rollback hoặc không bị hai job khác thực hiện song song.

Cần có:

- Migration tool quản lý schema version.
- Một cơ chế **idempotency và/hoặc migration lock**.
- Quy trình backup/rollback dữ liệu và ứng dụng tương thích schema.
- Test integration về data invariants sau migration.
- Release gate ở CI/CD khi thay đổi quan trọng.

### 9.4 Không tự tạo high availability

Nếu database host mất ổ đĩa, Compose và `depends_on` không tạo backup hay failover. Một project trên một Docker Engine vẫn chịu rủi ro single host. Cần chiến lược storage bền vững, backup/restore, HA hoặc hệ điều phối tương ứng.

### 9.5 Không thay resource limits và observability

Một database có healthcheck tốt nhưng bị cạn CPU, memory, PIDs hoặc file descriptors vẫn có thể chậm hoặc thất bại sau thời điểm API start. Cấu hình resource limits, timeout, metrics và alerting là các lớp khác cần quản lý riêng.

### 9.6 Không loại bỏ mọi race condition

Ví dụ API vừa được khởi động sau khi Redis healthy, nhưng ngay thời điểm kết nối lần đầu Redis có thể restart. Đây là race cố hữu của môi trường phân tán. Không thể loại bỏ bằng một barrier startup duy nhất.

**Thiết kế đúng = chờ điều kiện có ý nghĩa lúc khởi động + khả năng phục hồi khi điều kiện thay đổi.**

## 10. Thực hành: cache healthy + job hoàn tất + API mới khởi động

Đây là bài lab chính, có cấu trúc thực sự chạy được khi môi trường đáp ứng. **Không sử dụng dữ liệu production.**

### 10.1 Mục tiêu lab

Tạo một project với ba service:

- **`cache`:** Redis, phải đáp ứng healthcheck `PING`.
- **`setup`:** job một lần, sau khi cache healthy sẽ ghi file marker vào named volume rồi thoát exit 0.
- **`api`:** Python HTTP API, chỉ được Compose khởi động khi cache healthy **và** setup completed successfully. Khi chạy, API kiểm tra lại cả Redis và marker để trả readiness.

```mermaid
flowchart LR
    CACHE["cache: Redis healthy"] --> SETUP["setup: write marker + exit 0"]
    CACHE --> API["api: Python HTTP :8080"]
    SETUP --> API
    API --> HOST["Host loopback :18088"]
    VOL["Named volume lab_state"] --> SETUP
    VOL --> API
```

**Điều kiện:** Docker Engine Linux containers và Compose CLI plugin hoạt động, CLI dùng **Engine local** hoặc có thiết lập phù hợp, có thể kéo `redis:7.4-alpine`, `busybox:1.36` và `python:3.13-alpine`, có quyền tạo container/network/volume và cổng 18088 còn trống. Các lệnh hướng tới POSIX shell. Nếu Docker context là Engine từ xa, địa chỉ published port thuộc **host daemon** chứ không tự thuộc localhost laptop.

### 10.2 Tạo thư mục lab

```text
depends-lab-008/
├── compose.yaml
├── Dockerfile
├── app.py
└── .dockerignore
```

Trước khi chạy, xác minh chưa có project tên `depends-lab-008` hoặc container/network/volume thuộc người khác trùng tên trên cùng Docker Engine. Không ghi đè cấu hình hay dọn tài nguyên không do lab tạo.

### 10.3 Viết Python API bằng standard library

Tạo `app.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket


MARKER_FILE = Path("/state/prepared.txt")


def cache_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=1.5) as conn:
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            response = conn.recv(64)
        return response.startswith(b"+PONG")
    except OSError:
        return False


def setup_ready():
    try:
        return MARKER_FILE.read_text(encoding="utf-8").strip() == "ready"
    except (OSError, UnicodeError):
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            code, body = 200, b"alive\n"
        elif self.path in ("/", "/ready"):
            ok = cache_ready() and setup_ready()
            code = 200 if ok else 503
            body = b"ready\n" if ok else b"not ready\n"
        else:
            code, body = 404, b"not found\n"

        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Giải thích:

- API lắng nghe `0.0.0.0:8080` trong container, vì host publish sẽ chuyển lưu lượng tới container port 8080.
- `GET /health` chỉ xác minh HTTP server đang phản hồi.
- `GET /ready` đòi Redis `PING` thành công và marker `ready` trong volume.
- Lúc Redis mất kết nối, `/ready` trả 503 **ngay cả khi API process vẫn chạy**.
- Mã sử dụng Redis wire protocol ở mức tối thiểu để tránh cài package ngoài cho lab. Sản phẩm thật cần Redis client, authentication, TLS, pooling và retry phù hợp.
- `ThreadingHTTPServer` là HTTP server mẫu cho giáo dục, không phải production server và không có rate limiting hoặc thread pool giới hạn.

### 10.4 Dockerfile cho API

Tạo `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

WORKDIR /app
COPY --chown=65532:65532 app.py ./app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 65532:65532
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

Image API chỉ chứa Python và source app. Nó không chứa Redis server hoặc script setup. API chạy non-root và chỉ **đọc** file marker thông qua named volume ở runtime.

### 10.5 File Compose với đủ ba điều kiện

Tạo `compose.yaml`:

```yaml
name: depends-lab-008

services:
  cache:
    image: redis:7.4-alpine
    # Chỉ dành cho lab: Redis không có mật khẩu và không lưu bền vững.
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    networks:
      - backend

  setup:
    image: busybox:1.36
    depends_on:
      cache:
        condition: service_healthy
    command:
      - sh
      - -ec
      - |
        printf 'ready\n' > /state/prepared.tmp
        mv /state/prepared.tmp /state/prepared.txt
    volumes:
      - lab_state:/state
    restart: "no"
    networks:
      - backend

  api:
    build:
      context: .
      dockerfile: Dockerfile
    depends_on:
      cache:
        condition: service_healthy
      setup:
        condition: service_completed_successfully
    volumes:
      - type: volume
        source: lab_state
        target: /state
        read_only: true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s
    ports:
      - "127.0.0.1:18088:8080"
    networks:
      - backend

networks:
  backend: {}

volumes:
  lab_state: {}
```

Cơ chế:

1. Compose khởi động **`cache`**.
2. Khi Redis healthcheck trả thành công, điều kiện `service_healthy` của `setup` đạt.
3. `setup` ghi marker vào volume rồi **exit 0**, đáp ứng `service_completed_successfully`.
4. `api` phụ thuộc vào **cả Redis healthy và setup completed successfully**, sau đó được khởi động.
5. Healthcheck của API kiểm tra `/ready`; nó phụ thuộc vào **trạng thái Redis và marker ở runtime**, khác với gate startup.
6. Chỉ API được publish qua loopback host, Redis không có published port.
7. `lab_state` là named volume tồn tại độc lập với process setup; container API mount volume **read-only**.

**Lưu ý về dữ liệu:** marker trong named volume chỉ là ví dụ về side effect của one-shot job. Một job migration thật không nên chỉ dựa trên file marker: cần versioning, transaction/migration lock, kiểm tra thành công và cơ chế idempotency. Volume có thể tồn tại sau khi job đã được tạo lại hoặc dữ liệu app đã đổi.

### 10.6 File .dockerignore

```dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
backups/
```

Không đưa file không cần và credentials vào build context. Đừng coi `.dockerignore` là biện pháp bảo vệ duy nhất: không lưu secrets trong source hoặc đưa vào Dockerfile `ARG`/`ENV` nhạy cảm.

### 10.7 Kiểm tra cấu hình

Trong thư mục lab:

```bash
docker context show
docker version
docker compose version
docker compose config
docker compose config --services
```

Kỳ vọng thấy ba service `cache`, `setup` và `api`. `docker compose config` kiểm tra nhiều lỗi YAML và các tham chiếu cấu hình, nhưng **không chứng minh ứng dụng đã khỏe hoặc Docker Engine đủ tài nguyên**. Nếu CLI quá cũ, nó có thể không hỗ trợ `service_completed_successfully` hoặc cú pháp khác; kiểm tra phiên bản Compose thực tế.

### 10.8 Build và khởi động

```bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=100
```

Kết quả **dự kiến** trong môi trường đáp ứng:

- `cache` chạy và đạt healthy.
- `setup` chạy một lần rồi **Exited (0)**.
- `api` chỉ được khởi động sau khi hai conditions được đáp ứng.
- `api` chạy và đạt healthy nếu kết nối Redis/marker hoạt động.

Chế độ `-d` làm CLI không cần bám theo stdout của các containers; không nên suy ra lệnh trả về thành công là bằng chứng tất cả request nghiệp vụ hoạt động. Nếu condition fail, Compose có thể báo lỗi và các service phụ thuộc chưa được khởi động; hãy xem log/health.

### 10.9 Thử HTTP từ host local

```bash
curl -i http://127.0.0.1:18088/health
curl -i http://127.0.0.1:18088/ready
```

Khi đủ điều kiện, hai endpoint trả **HTTP 200**. Body dự kiến là `alive` và `ready`. Nếu API chưa chạy hoặc host port đang bị chiếm, lệnh sẽ báo lỗi kết nối; không coi đó là lỗi `depends_on` nếu chưa kiểm tra container.

Kiểm tra Redis từ container cache:

```bash
docker compose exec cache redis-cli ping
```

Kỳ vọng `PONG`. Có thể kiểm tra marker từ API:

```bash
docker compose exec api python -c "from pathlib import Path; print(Path('/state/prepared.txt').read_text())"
```

Output dự kiến `ready`. Không có lệnh trên được thực thi tự động trong bài học.

### 10.10 Kiểm tra giới hạn runtime một cách an toàn

Trên **lab của chính bạn**:

```bash
docker compose stop cache
docker compose ps -a
curl -i http://127.0.0.1:18088/health
curl -i http://127.0.0.1:18088/ready
```

Sau khi cache dừng:

- API **không mặc nhiên bị dừng** chỉ vì nó có `depends_on: condition: service_healthy`.
- `/health` có thể tiếp tục trả 200 nếu API process còn chạy.
- `/ready` sẽ trả **503** vì không kết nối Redis.
- Healthcheck của API có thể chuyển trạng thái `unhealthy` sau số lần kiểm tra thất bại đã cấu hình.

Đây chính là sự khác nhau giữa **startup gate** và **runtime resilience**. Nếu ứng dụng thật không có retry/reconnect, nó có thể mất chức năng cho đến khi được restart hoặc sửa code.

Khôi phục:

```bash
docker compose start cache
docker compose ps -a
curl -i http://127.0.0.1:18088/ready
```

Sau khi Redis sẵn sàng trở lại, API mẫu có thể hồi phục request mới vì mỗi lần gọi nó tạo kết nối TCP mới. Không mặc định mọi client thư viện trong sản phẩm thật đều tự reconnect tốt.

### 10.11 Dọn lab, hiểu tác động tới volume

```bash
docker compose down
```

Lệnh thường gỡ container và project network; **named volume `lab_state` vẫn còn** theo hành vi mặc định. Nếu thực sự muốn xóa volume chứa marker và đã xác nhận project lab riêng, có thể dùng:

```bash
# Chỉ chạy trong project lab và sau khi xác nhận không có dữ liệu cần giữ.
docker compose down --volumes
```

**Không chạy `--volumes` trên dự án có database/production data.** Khi volume còn marker từ lần cũ, lần `setup` chạy lại phải được thiết kế idempotent và ghi kết quả đúng; bài lab đơn giản dùng thao tác ghi thay thế có kiểm soát để minh họa.

## 11. Kiểm thử đường lỗi khởi tạo và hiểu exit code

### 11.1 Job trả mã khác 0 sẽ không đáp ứng điều kiện thành công

Trong một **bản lab sao chép riêng**, thay `setup.command` bằng chương trình cố ý lỗi:

```yaml
services:
  setup:
    image: busybox:1.36
    command: ["sh", "-c", "echo setup failed; exit 7"]
    restart: "no"
```

Khi Compose cần tạo/chạy lại job này như một dependency của `api`, `service_completed_successfully` **không đạt**. API không nên được xem là đã khởi động hợp lệ theo mô hình mới. Kết quả cụ thể phụ thuộc trạng thái container đã có và phiên bản Compose.

Muốn kiểm tra hành vi gate chính xác, dùng project lab mới hoặc bảo đảm job và consumer được **tạo lại đúng cách**; đừng kết luận chỉ vì một job `setup` cũ đã Exited (0) đang tồn tại. Không đổi cấu hình production để cố ý làm migration thất bại.

### 11.2 Điều gì xảy ra với dữ liệu còn lại?

Nếu job thất bại sau khi ghi một phần file/database, container `Exited (7)` không làm hệ thống tự rollback những thay đổi trên volume hay dịch vụ bên ngoài. Đây là rủi ro cực quan trọng cho migration:

- Mỗi lần chạy cần transaction/rollback hoặc idempotent semantics khi có thể.
- Dùng migration lock nếu nhiều instance/CI job có thể chạy đồng thời.
- Theo dõi schema version và kiểm tra post-condition.
- Không chạy lại tác vụ phá hủy dữ liệu chỉ để biến trạng thái thành “thành công”.
- Backup và restore plan phải tồn tại trước khi thực hiện migration có rủi ro.

`service_completed_successfully` chỉ kiểm tra **kết quả tiến trình** theo cách Compose hỗ trợ; nó không xác nhận atomicity hay correctness của các side effects.

### 11.3 Job hoàn tất rồi còn cần khởi động lại không?

Một job migration theo thiết kế chạy một lần cho mỗi release/target schema, không nên tự chạy mãi chỉ vì API restart. Khi dùng Compose, cần xem kỹ:

- Container `setup` đã Exited (0) có được tái sử dụng không?
- Dùng `up`, `up --force-recreate`, đổi cấu hình/image hoặc xóa project có tạo lại job không?
- Việc tạo lại job có an toàn hay không?
- Có phải job đang lấy credential và data đúng môi trường không?

Không dựa vào `depends_on` để quyết định “migration chỉ từng chạy đúng một lần trong lịch sử”; đó là bài toán **quản lý migration/release**.

## 12. Trạng thái runtime: healthcheck không tự phục hồi dependency

### 12.1 Câu chuyện trong một timeline

```mermaid
sequenceDiagram
    participant C as Compose
    participant DB as Dependency
    participant API as API
    C->>DB: Tạo và start DB
    loop Trong lúc startup
        C->>DB: Kiểm tra health status
        DB-->>C: healthy
    end
    C->>API: Start API
    API->>DB: Connect và gửi request
    DB-->>API: OK
    Note over DB: DB crash/restart về sau
    API->>DB: Request mới
    DB-->>API: Connection failed
    Note over API: API cần timeout/retry/backoff
    DB-->>API: Sẵn sàng trở lại
    API->>DB: Kết nối lại
    DB-->>API: OK
```

Điểm quyết định nằm sau khi API đã được start. Compose **không phải bộ điều khiển kết nối TCP** hay một application retry library. Nếu API giữ socket cũ, cần logic reconnect; nếu job đang ghi dữ liệu, cần idempotency khi retry; nếu DB bị mất dữ liệu, cần backup/restore.

### 12.2 Các cơ chế có vai trò khác nhau

| Cơ chế | Giải quyết | Không giải quyết |
| --- | --- | --- |
| `depends_on` + `service_started` | Thứ tự khởi động cơ bản | Sẵn sàng nghiệp vụ |
| `depends_on` + `service_healthy` | Gate startup theo health status | Tự restart consumer mỗi khi upstream unhealthy |
| `depends_on` + `service_completed_successfully` | Gate theo job kết thúc exit 0 | Atomic migration và post-condition |
| `depends_on.restart: true` | Restart consumer khi Compose thao tác rõ với dependency theo hỗ trợ | Runtime crash/restart tự động hoặc mọi health transition |
| Service-level `restart: unless-stopped` | Restart container theo Engine khi process dừng trong điều kiện chính sách | Sửa logic không kết nối lại nếu process vẫn chạy |
| App timeout/retry/reconnect | Chịu lỗi kết nối và transient dependency outage | Khôi phục dữ liệu đã hỏng hoặc giảm chi phí vô hạn nếu retry sai |
| Queue/backpressure | Giới hạn tải khi dependency không sẵn sàng | Tự động sửa database/schema |
| Monitoring/alerting | Phát hiện và hỗ trợ phản ứng sự cố | Thực thi remediation khi không có workflow được thiết kế |

### 12.3 Healthcheck và readiness phải được phân tích độc lập

Nếu `api` có healthcheck `/ready` và Redis dừng, API sẽ được báo unhealthy sau khi đủ số lần thất bại. Nhưng lệnh `docker compose ps` có thể vẫn cho thấy container **running (unhealthy)**. Không tự hiểu unhealthy là “container bị Docker kill và restart ngay”.

Trong hệ thống cần tự phục hồi phức tạp, cần app logic, giám sát/remediation hoặc orchestrator có health/readiness semantics phù hợp. Compose standalone không thay mô hình health/reconcile nhiều node.

## 13. Tránh race condition bằng ứng dụng có khả năng chịu lỗi

### 13.1 Retry có giới hạn thay vì sleep tùy ý

Một giải pháp thường thấy là:

```yaml
services:
  api:
    command: ["sh", "-c", "sleep 20 && exec /app/server"]
```

Đây chỉ là **mẫu anti-pattern**. Nó có thể tình cờ hoạt động trên laptop nhưng không đủ trong CI hoặc máy production tải khác nhau:

- Nếu DB sẵn sàng sau 2 giây, app đợi thừa 18 giây.
- Nếu DB cần 40 giây, app vẫn khởi động quá sớm.
- Sau khi app đã chạy, DB vẫn có thể mất kết nối.

Thay vào đó, dùng `service_healthy` cho startup gate **và** retry/backoff tại client.

### 13.2 Retry/backoff đúng nghĩa

Một chiến lược:

1. Thử kết nối có **connect timeout**.
2. Nếu lỗi tạm thời, chờ với exponential backoff và jitter.
3. Giới hạn số lần/tổng thời gian để không tạo vòng lặp vô hạn gây quá tải.
4. Log nguyên nhân và metric, không in secrets.
5. Với request nghiệp vụ, quyết định trả 503/degraded mode hay chờ queue.
6. Khi kết nối hồi phục, sử dụng connection pool/transaction semantics đúng.

Pseudo-code:

```text
for attempt in bounded_attempts:
    try:
        connect_with_timeout()
        check_required_state()
        return READY
    except TransientFailure:
        sleep(backoff_with_jitter(attempt))
return NOT_READY_WITH_ERROR
```

Cần phân biệt lỗi tạm thời như connection refused lúc database start với lỗi **không thể tự hồi phục** như sai password, hostname không tồn tại hay schema không tương thích. Retry vô hạn cho lỗi cấu hình làm sự cố kéo dài và khiến logs vô dụng.

### 13.3 Backpressure khi dependency chưa ready

Nếu API có thể nhận traffic nhưng database tạm mất:

- Trả HTTP `503` kèm thông tin retry phù hợp cho request không xử lý được.
- Hạn chế số request đang chờ để tránh memory/thread explosion.
- Không liên tục spawn subprocess/threads để thử kết nối.
- Áp dụng circuit breaker cho downstream thường xuyên lỗi.
- Với message consumer, có cơ chế tạm dừng, ack/nack và retry idempotent.

`depends_on` xử lý **một ranh giới vòng đời**, trong khi backpressure là phản ứng **ngay trong lưu lượng runtime**.

## 14. Docker Compose CLI: xem và chứng minh thứ tự phụ thuộc

### 14.1 Kiểm tra trước khi up

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

`docker compose config` giúp phát hiện YAML lỗi, điều kiện không được nhận diện, thiếu service name hoặc các cấu hình sau interpolation. Nó **không truy vấn readiness runtime** khi chỉ xem config.

Chú ý: cấu hình được in có thể chứa giá trị từ environment interpolation; không đưa vào log công khai nếu có secrets.

### 14.2 Quan sát trạng thái từng service

```bash
docker compose ps -a
docker compose logs --tail=100 cache
docker compose logs --tail=100 setup
docker compose logs --tail=100 api
```

Từ `ps -a`, phân biệt:

- `cache`: Up / healthy hoặc trạng thái khác.
- `setup`: Exited (0) hoặc Exited (nonzero).
- `api`: Up / healthy, unhealthy hoặc chưa được tạo.

Một service chưa được tạo có thể do upstream chưa đạt condition, do lệnh up chọn tập service khác, profile, lỗi image pull/build hoặc YAML không hợp lệ.

### 14.3 Xem healthcheck từ Docker Engine

Ví dụ với service `cache` có một container:

```bash
docker compose ps -q cache
docker inspect --format '{{json .State.Health}}' "$(docker compose ps -q cache)"
```

Cú pháp `$(...)` dành cho POSIX shell. Trong PowerShell phải dùng cú pháp và quoting phù hợp. Nếu `docker compose ps -q cache` chưa trả ID, không chạy inspect với chuỗi rỗng; kiểm tra `ps -a` và logs trước.

Health state gồm status và lịch sử các lần check tùy Engine. Có thể thấy `starting`, `healthy`, `unhealthy`. Thông tin này giúp phân biệt Redis chưa chạy, probe báo lỗi hay Compose chờ health không đạt.

### 14.4 Hiểu `up --wait` và `wait` không giống nhau

Một số phiên bản Compose hiện đại có:

```bash
docker compose up --wait --wait-timeout 60
```

`up --wait` yêu cầu đợi các service đạt trạng thái running/healthy theo cách Compose hỗ trợ, hữu ích cho CI khi cần đợi stack trước khi test. Nhưng không thay các **assertion nghiệp vụ** và cần kiểm tra tương thích với **one-shot services** trong phiên bản đang dùng.

Đừng nhầm với:

```bash
docker compose wait
```

`docker compose wait` là lệnh đợi các container dừng theo phạm vi/phiên bản hỗ trợ, **không phải lệnh đợi HTTP readiness của ứng dụng**. Khi xây script CI, phải đọc `docker compose help` của bản đang dùng và kiểm tra trạng thái HTTP/data thực sự.

### 14.5 Bypass dependency bằng `--no-deps`

Có các lệnh như:

```bash
docker compose up --no-deps -d api
```

`--no-deps` yêu cầu không khởi động dependencies theo graph trong phạm vi lệnh hỗ trợ. Điều này hữu ích cho một số tình huống bảo trì hoặc debug nhưng **cố ý bỏ qua cơ chế đảm bảo phụ thuộc lúc startup**.

Nếu API thất bại vì Redis chưa chạy sau lệnh trên, không kết luận `depends_on` vô hiệu; chính lệnh đã bypass quan hệ. Không đưa `--no-deps` vào script deploy production chỉ để “khởi động nhanh hơn” khi chưa hiểu tác động.

## 15. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| API vừa start đã báo `connection refused` | `depends_on` dạng ngắn chỉ đợi process start, DB chưa ready | Thêm healthcheck/`service_healthy` và retry/backoff |
| DB healthy nhưng API vẫn không truy cập được | Network khác nhau, sai hostname/credentials/schema | Kiểm tra network service, DNS, application logs và query thật |
| API không được tạo khi up | `service_healthy` không đạt hoặc one-shot job failed | `docker compose ps -a`, logs dependency và health status |
| `service_healthy` báo lỗi điều kiện | Dependency không có healthcheck hoặc cấu hình probe sai | Định nghĩa healthcheck nhẹ, lệnh tồn tại trong image |
| Redis báo unhealthy dù trả `PONG` trong shell | Healthcheck dùng sai tool/host/auth hoặc timeout quá thấp | Xem Docker Health log, kiểm tra exec probe và tải hệ thống |
| Job migration Exited (0) nhưng API vẫn lỗi | Migration thiếu post-condition, dữ liệu/schema sai hoặc stale marker | Kiểm tra DB schema/version, migration log và dữ liệu thực |
| Job Exited (1) nhưng người vận hành muốn ép API chạy | Migration thất bại thực sự, nhưng được bỏ qua thủ công | Sửa nguyên nhân, không dùng `--no-deps` để vượt gate |
| Database mất kết nối sau startup, API không restart | `depends_on` không theo dõi runtime theo cách đó | App retry/reconnect, alerting và recovery plan |
| Cache tự restart do Engine nhưng API không restart | `depends_on.restart: true` không áp cho auto-restart runtime | Phân biệt hai loại restart; xây resilience trong API |
| Chỉnh YAML và chạy `docker compose restart` nhưng không nhận config | Restart không tạo lại cấu hình/image mới | `docker compose up -d` / rollout đúng |
| Không nhận `service_completed_successfully` | Compose plugin quá cũ hoặc sai cú pháp | Kiểm tra Compose version/spec và cập nhật theo quy trình |
| Không nhận `required: false` | Phiên bản Compose chưa hỗ trợ | Kiểm tra phiên bản; dùng cấu hình tương thích |
| Dùng profiles gây service dependency không tồn tại | Tập service được bật không thỏa graph/optional condition | `docker compose --profile ... config` và kiểm tra required |
| Cache được start nhưng API không kết nối được bằng `localhost` | Loopback là của API, không phải cache | Dùng tên service `cache` trên network chung |
| API vẫn running khi healthcheck thất bại | Healthy khác running; Compose không tự kill process unhealthy | Quan sát metrics, sửa lỗi và thiết kế remediation |
| Healthcheck mất thời gian, khởi động chậm | Interval/retries/start period quá bảo thủ hoặc dependency chậm thật | Đo startup, tối ưu probe và capacity; không giảm timeout mù |
| Healthcheck pass nhưng nghiệp vụ lỗi | Probe quá nông hoặc điều kiện sẵn sàng thay đổi sau probe | Phân biệt liveness/readiness và integration checks |
| Two migrations chạy đồng thời | Nhiều project/CI jobs hoặc release chưa có khóa | Migration lock, idempotent steps và điều phối CI |
| `setup` không chạy lại dù đã đổi dữ liệu | Container one-shot cũ còn, Compose không bắt buộc recreate mọi lần | Kiểm tra trạng thái/image/config và chiến lược migration version |
| `setup` chạy lại và làm hỏng dữ liệu | Job không idempotent hoặc không giao dịch | Sửa script, kiểm tra schema version, test restore/rollback |
| `docker compose up --wait` không phù hợp job one-shot | Khác biệt trạng thái/phiên bản CLI và phạm vi chờ | Kiểm tra CLI help, gate test riêng, xem job Exited(0) |
| Healthcheck dùng `curl` nhưng image không có curl | Runtime image tối giản | Dùng binary/endpoint sẵn có hoặc tool phù hợp |
| `docker exec` lỗi khi quá tải | Cạn PIDs/memory hoặc container không running | Quan sát host-side `docker top`/inspect, xem resource limits |
| Tắt cache ở lab mà `/health` vẫn 200 | Liveness không kiểm tra cache theo thiết kế | Thử `/ready`; không đánh đồng hai endpoint |
| Compose cleanup xóa dữ liệu | Dùng `down --volumes` hoặc cùng project name với hệ thống khác | Tách project, backup và kiểm tra đúng Engine trước cleanup |

### 15.1 Một quy trình chẩn đoán ngắn

1. Chạy `docker context show` để xác nhận Engine/host đích.
2. Chạy `docker compose config` để xem graph và điều kiện sau YAML interpolation.
3. Chạy `docker compose ps -a` để phân biệt **chưa tạo**, **running**, **unhealthy**, **Exited(0)**, **Exited(nonzero)**.
4. Đọc logs service dependency trước: Redis/DB/job setup đã làm xong công việc chưa?
5. Nếu có healthcheck, inspect `State.Health` để tìm lỗi probe.
6. Kiểm tra network, DNS và credentials từ service consumer.
7. Dùng HTTP readiness/integration query để xác minh điều kiện nghiệp vụ.
8. Thử dependency restart có kiểm soát trong lab và quan sát API reconnect.
9. Nếu sửa code/config, dùng quy trình build/recreate phù hợp và nghiệm thu lại.

## 16. Thiết kế production: readiness là một hợp đồng vận hành

### 16.1 Định nghĩa rõ những điều kiện bắt buộc

Ví dụ hệ thống thanh toán có API, DB, message broker và metrics collector:

- API chỉ nên **ready để nhận giao dịch** khi DB có schema phù hợp và một số dependency bắt buộc có thể đáp ứng.
- Message broker có thể có thời gian tạm gián đoạn được queue/retry theo thiết kế, nhưng cần quy tắc rõ.
- Metrics collector có thể là dependency **không bắt buộc** với request phục vụ người dùng, dù vận hành cần cảnh báo nếu nó mất.
- Migration là thao tác deployment được kiểm soát, không phải probe chạy mỗi vài giây.

Bản Compose phải phản ánh phân loại này bằng `depends_on` thích hợp, trong khi application code và CI/CD đảm bảo phần tiếp tục chịu lỗi khi hệ thống vận hành.

### 16.2 Kết hợp triển khai image, dữ liệu và backup

Một cổng startup chính xác không bù được việc image không đúng phiên bản:

- Build image bằng Dockerfile/BuildKit từ commit và lockfile đáng tin.
- Kiểm thử và scan image, ghi digest và provenance/SBOM theo chính sách.
- Kiểm soát image version/digest trong Compose production.
- Bảo đảm schema migrations tương thích cả phiên bản trước/sau khi rollback.
- Lưu backup/restore runbook cho database, không dựa vào named volume như backup.
- Đo RPO/RTO và những tác vụ khôi phục có thể thực hiện khi dependency không còn.

**Không chạy migration nguy hiểm chỉ vì `service_completed_successfully` cho phép chờ nó.** Migration còn cần ownership, dữ liệu thử, phê duyệt và cơ chế rollback.

### 16.3 Theo dõi health chuyển trạng thái

Không chỉ xem có container healthy khi `up` xong. Nên theo dõi:

- Tỷ lệ request lỗi/timeout tới dependency.
- Thời gian khởi động và thời gian chuyển từ starting → healthy.
- Số lần healthcheck thất bại, số lần API chuyển unhealthy.
- Số lần retry/reconnect, queue depth và circuit breaker state.
- Lỗi migration, schema mismatches, dữ liệu bị ghi trùng.
- CPU, memory, PIDs, disk pressure và network/host faults.
- Release digest, log correlation và thời điểm thay đổi.

`depends_on` chỉ là một phần nhỏ của chuỗi điều khiển vận hành. Chỉ số runtime mới phát hiện sự cố sau thời điểm start.

## 17. Checklist trước khi dùng depends_on

### Thiết kế dependency graph

- [ ] Đã xác định service nào **thực sự bắt buộc** và service nào tùy chọn.
- [ ] Mỗi quan hệ có điều kiện phù hợp: started, healthy hoặc completed successfully.
- [ ] Không có vòng phụ thuộc; job setup/migration phụ thuộc DB theo đúng hướng.
- [ ] Không dựa vào thứ tự block YAML để xác định thứ tự khởi động.
- [ ] Có healthcheck nhẹ, tồn tại trong runtime image và có timeout hợp lý.
- [ ] Không coi healthcheck là phép đo đầy đủ của business readiness.
- [ ] Migration/job one-shot có versioning, idempotency, lock, audit và exit code đúng.
- [ ] Đã hiểu `restart: true` trong depends_on khác `restart` của service.
- [ ] Nếu dùng `required: false`, đã kiểm tra phiên bản Compose và profile hợp lệ.
- [ ] Ứng dụng vẫn có reconnect/retry/backoff/timeout sau startup.

### Khi chạy/triển khai

- [ ] Đã kiểm tra Docker context và Compose version.
- [ ] `docker compose config` cho ra đồ thị và conditions mong muốn.
- [ ] Dependency có network/service-name đúng, credentials được bảo vệ.
- [ ] `docker compose ps -a` cho thấy healthy và Exited(0) ở đúng những service dự kiến.
- [ ] Đã kiểm tra logs và `State.Health`, không chỉ nhìn container running.
- [ ] Đã thử API readiness/integration check từ đúng network/host.
- [ ] Đã thử dependency mất kết nối **trong môi trường lab**, quan sát consumer phục hồi.
- [ ] Không dùng `--no-deps` để bypass gate trong deploy.
- [ ] Đã xác minh image/digest và dữ liệu/volume trước migration.
- [ ] Có rollback, backup và giới hạn tài nguyên phù hợp.

### Khi vận hành sự cố

- [ ] Đã phân biệt startup race với runtime outage.
- [ ] Đã xác định nguyên nhân: healthcheck sai, dependency unhealthy hay network/auth/schema lỗi.
- [ ] Không restart vô hạn hoặc xóa volume để “thử lại”.
- [ ] Không thay readiness probe bằng `sleep 30` cố định nếu không có lý do.
- [ ] Đã thu logs, health history, cgroup metrics và timeline dependency changes.
- [ ] Phương án sửa bao gồm application resilience, không chỉ chỉnh YAML.
- [ ] Đã nghiệm thu service sau thay đổi và ghi lại quy trình để tái sử dụng.

## 18. Câu hỏi tự kiểm tra

1. **`depends_on` giải quyết điều gì?** Thứ tự phụ thuộc và một số điều kiện lúc Compose tạo/khởi động/dừng các service.
2. **Cú pháp ngắn `depends_on: [db]` có đợi DB sẵn sàng nhận query không?** Không. Nó không đợi healthcheck như `service_healthy`.
3. **`service_started` nghĩa là gì?** Dependency đã được start theo trạng thái Compose xét đến, không đồng nghĩa app ready.
4. **`service_healthy` cần điều kiện nào?** Dependency có healthcheck phù hợp và đạt healthy khi Compose chờ.
5. **`service_completed_successfully` dùng cho loại service nào?** Job chạy một lần như setup/migration, cần exit 0.
6. **Có nên dùng `service_completed_successfully` để đợi PostgreSQL daemon chạy liên tục không?** Không. Server không được kỳ vọng kết thúc trước consumer.
7. **`depends_on` có bảo đảm service phụ thuộc luôn khỏe suốt runtime không?** Không. Chỉ gate startup không thay resilience.
8. **Nếu Redis mất kết nối sau khi API đã chạy, chuyện gì xảy ra?** API cần xử lý lỗi, retry/reconnect hoặc trả 503; Compose không tự cứu logic ứng dụng.
9. **`depends_on.cache.restart: true` có tự restart API khi Redis tự crash rồi Engine restart không?** Không. Nó chủ yếu áp dụng cho thao tác Compose tường minh được hỗ trợ.
10. **Service-level `restart: unless-stopped` khác gì?** Đây là chính sách Engine restart process/container theo vòng đời.
11. **`required: false` có nghĩa gì?** Dependency được xem là không bắt buộc theo cách Compose hỗ trợ, có thể cảnh báo khi vắng/không sẵn; cần xác minh phiên bản.
12. **Vì sao phải dùng healthcheck đúng loại?** Vì probe chỉ đánh giá điều được viết; TCP open chưa chứng minh schema đúng.
13. **`/health` và `/ready` có nhất thiết giống nhau không?** Không. Liveness và readiness phục vụ những câu hỏi khác nhau.
14. **Một healthcheck có thể gây tải quá lớn không?** Có, nếu chạy tác vụ nặng hoặc quá dày.
15. **Điều gì sai khi dùng `sleep 30` trước khi chạy app?** Thời gian sẵn sàng biến đổi, không giải quyết runtime failure.
16. **Vì sao cần migration lock/idempotency dù đã dùng `depends_on`?** Nhiều job/project vẫn có thể chạy hoặc job được tạo lại, và exit 0 không tự chứng minh an toàn dữ liệu.
17. **Compose có tự kiểm tra post-condition của migration không?** Không. Phải làm trong job/test/CI.
18. **Nếu có hai dependencies độc lập, có cần khởi động tuần tự đúng thứ tự trong YAML không?** Không. Quan hệ trong graph quyết định constraints, những việc độc lập có thể song song.
19. **Khi dừng toàn project, service phụ thuộc thường dừng trước hay sau dependency?** Thường dừng trước để nguồn phục vụ còn sẵn trong lúc consumer shutdown.
20. **`docker compose up --wait` có giống `docker compose wait` không?** Không; một lệnh phục vụ chờ trạng thái startup, lệnh kia chờ containers dừng theo ngữ nghĩa CLI.
21. **`docker compose up --no-deps -d api` có dùng graph dependency để start DB không?** Không, nó cố ý bypass dependencies.
22. **Vì sao `docker compose restart` không đảm bảo cấu hình mới?** Restart container hiện có không tự build/recreate với toàn bộ YAML mới.
23. **Một container `running (unhealthy)` có thể xảy ra không?** Có. Process sống nhưng healthcheck đã thất bại.
24. **Vì sao Redis healthy nhưng API vẫn 503?** API còn phụ thuộc marker/schema/network/credentials hoặc các điều kiện khác.
25. **Sự kiện `pids.max` đạt trần có liên quan readiness không?** Có thể. Healthcheck/ứng dụng không tạo được tasks mới, dù vấn đề gốc là tài nguyên.
26. **`depends_on` có thay thế việc backup database không?** Không. Volume/data protection là lớp riêng.
27. **Compose standalone có tạo high availability nhiều node nhờ depends_on không?** Không.
28. **Cần kiểm tra gì khi API không start?** Cấu hình graph, phiên bản Compose, health status, exit code job, logs, network và quyền runtime.
29. **Tại sao API phải có retry/backoff dù health gate đã pass?** Vì dependency có thể thay đổi trạng thái ngay sau lần kiểm tra.
30. **Bằng chứng nghiệm thu mạnh hơn trạng thái healthy là gì?** Thử HTTP/data/integration thật, trong đúng môi trường, có logs và số đo phù hợp.

**Ghi nhớ:** `depends_on` là **cơ chế mô tả quan hệ và điều kiện điều phối lúc Compose thực hiện thao tác trên services**. Dạng ngắn kiểm soát thứ tự khởi động cơ bản; dạng dài cho phép chờ `service_started`, `service_healthy` hoặc `service_completed_successfully`. Nhưng **khởi động đúng thứ tự không đồng nghĩa hệ thống luôn sẵn sàng**: dịch vụ có thể lỗi sau startup, healthcheck có thể không đủ sâu và migration có thể sai dù exit 0. Muốn vận hành bền vững, hãy kết hợp **dependency graph đúng, healthchecks có ý nghĩa, app retry/reconnect/backpressure, migration idempotent, giám sát và kế hoạch khôi phục**.

