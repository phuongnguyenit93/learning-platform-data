# Đợi ứng dụng sẵn sàng trước khi chuyển lưu lượng

Một bản phát hành được triển khai bằng Docker. Container mới đã xuất hiện trong `docker ps` với trạng thái `Up`, nhưng ứng dụng vẫn đang nạp cấu hình, khởi tạo connection pool, kiểm tra database và làm nóng cache. Nếu reverse proxy chuyển request ngay lúc đó, người dùng có thể nhận HTTP 502/503, timeout hoặc kết quả sai. Một lần triển khai khác còn nguy hiểm hơn: container mới trả `200 OK` từ `/live` nhưng endpoint nghiệp vụ chưa thể phục vụ vì migrations hoặc dependency bắt buộc chưa sẵn sàng.

Vấn đề không chỉ là **khởi động được container**, mà là **chứng minh phiên bản mới đủ sẵn sàng nhận lưu lượng, kiểm soát thời điểm chuyển route, theo dõi sau chuyển đổi và có đường quay lui**. Docker `HEALTHCHECK` có thể cung cấp tín hiệu hữu ích, nhưng không phải mọi chế độ triển khai Docker đều có một load balancer tự động loại container chưa sẵn sàng. `docker compose up -d` thành công cũng không đồng nghĩa dịch vụ đã đáp ứng tiêu chí nghiệp vụ.

Bài thuộc chương **Triển khai và phục hồi** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, vận dụng kiến thức Docker Engine, image/container, mạng, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng để thiết kế quá trình **đợi ứng dụng sẵn sàng trước khi chuyển lưu lượng**.

Mục tiêu học tập:

1. Phân biệt **process running, startup, liveness, readiness** và các loại health checks.
2. Hiểu **Docker health state**, `start_period`, `interval`, `timeout`, `retries` và giới hạn của `depends_on: condition: service_healthy`.
3. Tạo **readiness gate chủ động** trước khi cập nhật reverse proxy, DNS, load balancer hoặc deployment routing.
4. Áp dụng blue–green, rolling và canary theo đúng điều kiện hạ tầng; không khẳng định zero downtime khi chưa đo.
5. Xử lý kết nối đang tồn tại, SIGTERM, drain, database migrations và rollback an toàn.
6. Thực hành lab hai phiên bản ứng dụng với gateway chuyển backend sau khi cả Docker health lẫn HTTP readiness đạt.
7. Xây dựng runbook, tiêu chí dừng rollout và bằng chứng xác nhận phục hồi.

## 1. Vì sao `running` không có nghĩa `ready`?

Docker quản lý vòng đời của tiến trình container; ứng dụng lại có vòng đời **sẵn sàng phục vụ** riêng.

```text
Image đã build xong
   ↓
Container được tạo (created)
   ↓
PID 1 được khởi chạy (running)
   ↓
Ứng dụng khởi tạo cấu hình, listeners, cache, dependencies
   ↓
Ứng dụng sẵn sàng nhận nghiệp vụ (ready)
   ↓
Có thể đưa vào tập upstream của load balancer
   ↓
Giám sát liên tục; có thể rút khỏi upstream nếu mất readiness
```

Container có thể `running` trong khi:

- HTTP server đã mở socket nhưng database connection pool chưa có kết nối.
- JVM đang warm-up, worker threads chưa được tạo đủ.
- Ứng dụng cần đọc secret runtime hoặc cấu hình volume trước khi phục vụ.
- Service discovery/DNS chưa nhìn thấy dependency.
- Một migration bắt buộc chưa chạy hoặc schema không tương thích.
- Model ML hoặc index tìm kiếm chưa nạp vào bộ nhớ.
- App chỉ phục vụ `/live` nhưng các route nghiệp vụ trả 503.

**Quy tắc:** sự kiện `container start` là mốc tiến trình, không phải mốc chấp nhận traffic của người dùng.

## 2. Bốn khái niệm phải tách riêng

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Process/running | PID chính còn chạy? | `docker inspect .State.Running` |
| Startup progress | Ứng dụng đã hoàn tất các bước khởi tạo? | Init data, migrations có điều kiện, cache warm-up |
| Liveness | Tiến trình còn khả năng tiến triển hay đã deadlock không hồi phục? | `GET /live` |
| Readiness | Instance hiện có khả năng phục vụ traffic theo contract? | `GET /ready` |
| End-to-end service health | Người dùng đi qua ingress có thực sự hoàn thành giao dịch? | Synthetic transaction từ ngoài load balancer |

Một lần thử:

```text
/live  → 200 OK
/ready → 503 Service Unavailable
```

**không phải mâu thuẫn**. Nó có thể là trạng thái đúng trong thời gian khởi động: app còn sống nhưng chưa đủ điều kiện nhận request.

### Docker `HEALTHCHECK` không có ba loại probe độc lập

Docker Engine cung cấp một health state chính cho container khi cấu hình `HEALTHCHECK`: `starting`, `healthy`, `unhealthy`. Nó không có sẵn ba bộ probe riêng theo semantics của hệ điều phối có startup/liveness/readiness độc lập. Ta **có thể thiết kế HEALTHCHECK theo `/ready`**, nhưng phải hiểu đó vẫn là **một tín hiệu Docker health**, không tự động là thao tác routing của mọi load balancer.

## 3. Sơ đồ trách nhiệm giữa ứng dụng, Docker và bộ định tuyến

```mermaid
flowchart TD
    APP["Application process"] --> LIVE["/live: process có thể tiến triển"]
    APP --> READY["/ready: có thể phục vụ request"]
    READY --> HC["Docker HEALTHCHECK"]
    HC --> STATE["starting / healthy / unhealthy"]
    READY --> GATE["Deployment readiness gate"]
    GATE --> POLICY{"Đạt threshold + dependencies + version?"}
    POLICY -->|Không| HOLD["Giữ route cũ; chờ/điều tra"]
    POLICY -->|Có| SWITCH["Thay upstream / traffic weights"]
    SWITCH --> SYN["Synthetic tests qua ingress thật"]
    SYN --> MON["Theo dõi và rollback nếu cần"]
```

Các lớp này liên quan nhưng **không thay nhau**:

- Ứng dụng phải xác định đúng khả năng phục vụ.
- Docker có thể đo một health endpoint trong container.
- Automation quyết định lúc nào đủ điều kiện deploy/cutover.
- Router/LB quyết định request thật đi đến đâu.
- Monitoring xác minh kết quả từ phía client.

Nếu không có thành phần thực hiện `SWITCH`, việc Docker báo `healthy` **không tự di chuyển** lưu lượng trên một reverse proxy do bạn cấu hình thủ công.

## 4. Thiết kế `/live` và `/ready` có ý nghĩa

Một contract phổ biến:

```text
GET /live  → 200 khi tiến trình có thể tiến triển
GET /ready → 200 khi instance có thể phục vụ workload
GET /ready → 503 khi instance chưa thể phục vụ
```

### `/live` nên nhẹ và ổn định

Không nên fail liveness chỉ vì một database ngoài hệ thống chập chờn vài giây nếu kill/restart ứng dụng không giải quyết được sự cố. Một liveness check quá phụ thuộc external services có thể tạo **restart storm**.

Một liveness check có thể xác nhận:

- HTTP event loop hoặc worker xử lý được một request.
- Tiến trình không mắc deadlock đã biết.
- Thành phần nội tại tối thiểu còn hoạt động.

### `/ready` phải phản ánh đường phục vụ thực tế

Readiness có thể cần:

- Các tài nguyên bắt buộc đã khởi tạo.
- Database connection pool có kết nối hoạt động nếu mọi request đều cần DB.
- Service đã nạp dữ liệu/model/index cần thiết.
- API tương thích với schema và dependencies hiện tại.
- Instance không ở trạng thái drain/shutdown.
- Các thành phần xử lý traffic tối thiểu đáp ứng ngưỡng.

Không cần gọi **mọi external dependency** trong mỗi lần probe. Việc probe quá nhiều dịch vụ có thể làm cả hệ thống liên tục bị đánh dấu unready khi dependency phụ không cần cho request hiện tại.

### Status code và timeout

- Thông thường `200` (hoặc `2xx` theo policy) nghĩa là ready.
- `503` là cách thường dùng để báo chưa sẵn sàng.
- Bounded timeout tránh để một probe treo vô thời hạn.
- Trả lỗi có chủ ý, không phát tán credentials, SQL errors hoặc stack traces.

**Contract phải được test**: endpoint trả `200` khi ứng dụng sẵn sàng thật, và trả lỗi khi một dependency tối quan trọng bị ngắt.

## 5. Readiness là trạng thái có thể thay đổi trong suốt vòng đời

Một instance đã sẵn sàng lúc 10:00 có thể **mất readiness** lúc 10:05 vì:

- Connection pool đến database bị cắt.
- Worker queue nội bộ đạt ngưỡng quá tải.
- Application chuyển sang drain để dừng.
- Secret runtime/certificate cần reload nhưng chưa thành công.
- Hệ thống storage/volume cần thiết mất khả năng ghi.
- Phiên bản backend vừa phát hiện schema incompatibility.

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Ready: startup + dependencies thành công
    Starting --> Failed: startup thất bại
    Ready --> NotReady: dependency lỗi / quá tải / drain
    NotReady --> Ready: phục hồi
    Ready --> Draining: chuẩn bị dừng
    NotReady --> Draining: chuẩn bị dừng
    Draining --> Stopped: hoàn tất hoặc hết grace
```

Một readiness gate chỉ chạy **một lần** trước cutover không giải quyết khả năng backend mất sẵn sàng sau đó. Production còn cần LB health checks, service monitoring và rollback/traffic withdrawal policy được thực thi liên tục.

## 6. Docker `HEALTHCHECK` cung cấp tín hiệu nào?

Trong Dockerfile có thể khai báo:

```dockerfile
HEALTHCHECK \
  --interval=5s \
  --timeout=2s \
  --start-period=20s \
  --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
```

Đoạn này giả định image có Python và endpoint HTTP hoạt động ở port 8080. Với distroless/scratch image, có thể không có shell hoặc Python; cần một binary health probe hoặc một cơ chế phù hợp, **không thêm tooling tùy tiện làm tăng attack surface của image production**.

Khi cấu hình, Docker theo dõi health state:

```text
starting → healthy → unhealthy → healthy
```

Tín hiệu từ healthcheck thường:

- `0`: probe thành công.
- `1`: probe thất bại.
- `2`: reserved theo Docker healthcheck conventions; không dùng như status riêng để tự xây trạng thái mới.

Nếu healthcheck thất bại đủ nhiều lần liên tiếp, state có thể chuyển sang `unhealthy`. **Docker Engine không mặc định kill/restart container chỉ vì nó `unhealthy`**, và cũng không mặc định cấu hình LB rút container đó khỏi upstream.

## 7. Hiểu chính xác timing của healthcheck

| Thuộc tính | Ý nghĩa | Sai lầm thường gặp |
| --- | --- | --- |
| `interval` | Khoảng giữa những lần kiểm tra theo lịch Docker | Giả định probe chạy chính xác từng giây |
| `timeout` | Giới hạn thời gian một lần probe | Để HTTP client treo lâu hơn probe timeout |
| `retries` | Số lần thất bại liên tiếp trước khi unhealthy | Coi là tổng số lần thử khởi động |
| `start_period` | Thời gian grace trong giai đoạn khởi động | Coi là thời gian Docker không chạy probe |
| `start_interval` | Tần suất probe trong startup trên Engine hỗ trợ | Giả định có trên mọi Docker Engine/Compose version |

`start_period` **không trì hoãn tất cả các lần probe**. Trong giai đoạn ấy, failures được xử lý theo quy tắc grace; nếu healthcheck **thành công sớm**, Docker có thể xem startup đã thành công và những thất bại tiếp theo sẽ được tính theo quy tắc bình thường.

### Ví dụ timing

```text
T+0s   Container start; health = starting
T+3s   /ready trả 503
T+6s   /ready trả 503
T+9s   Cache warm-up hoàn tất; /ready trả 200
T+9s   Docker chuyển health sang healthy
T+11s  /ready trả 503 (dependency lỗi)
T+...  Nếu failures đủ liên tiếp, chuyển unhealthy
```

Điểm cần nhớ: nếu startup có nhiều pha và một probe đạt sớm nhưng chưa phản ánh mọi dependency, việc thiết kế `/ready` **quá dễ dãi** có thể dẫn đến healthy sớm.

**Không dùng các thông số `start_period`/`retries` để che ứng dụng thực sự chưa đúng readiness contract.**

## 8. `docker inspect` và `docker events` giúp kiểm chứng

Lệnh read-only:

```bash
docker ps
docker inspect CONTAINER_NAME --format \
  'status={{.State.Status}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}'
```

Health log:

```bash
docker inspect CONTAINER_NAME --format \
  '{{json .State.Health.Log}}'
```

Theo dõi events:

```bash
docker events \
  --filter container=CONTAINER_NAME
```

Không nên in `docker inspect` không lọc của production vào một CI log công khai: `.Config.Env`, mounts và labels có thể chứa thông tin nội bộ hoặc secret.

### Chỉ trạng thái `healthy` đã đủ cho cutover chưa?

Chưa. Phải đánh giá thêm:

- Có đang inspect **đúng container/version** không?
- Healthcheck có dùng `/ready` hay chỉ `test -f /tmp/started`?
- Request từ ingress có tới được backend không?
- HTTP gateway path và TLS/auth có hoạt động không?
- Data migration và dependency contracts có tương thích không?
- Error rate/latency dưới tải thực có trong ngưỡng cho phép không?

Một container `healthy` có thể vẫn khiến reverse proxy trả 502 nếu proxy cấu hình sai host/port hoặc mạng bị chặn.

## 9. Compose `depends_on: service_healthy` giúp đến đâu?

Ví dụ:

```yaml
services:
  database:
    image: postgres:17
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy
```

Đây là **mẫu minh họa**, chưa có secrets/volumes/postgres config hoàn chỉnh để chạy production.

Ở Docker Compose hỗ trợ long-form `depends_on`, `condition: service_healthy` có thể yêu cầu Compose đợi dependency đạt Docker health trước khi tạo/khởi động service phụ thuộc theo semantics của phiên bản.

**Giới hạn quan trọng:**

1. Nó chủ yếu giải quyết **thứ tự khởi động dependency**.
2. Nó không tự khiến ứng dụng tiếp tục chịu được DB bị mất sau startup.
3. Nó không tự thực hiện traffic switch của một LB bên ngoài.
4. Nó không bảo đảm service `api` sẵn sàng sau khi `database` healthy.
5. Nó không thay healthcheck/readiness riêng của `api`.
6. Nó không phải một orchestrator đa host tự động rolling upgrade.
7. Trường `depends_on` không có semantics giống nhau trên mọi công cụ dùng Compose file, ví dụ Swarm `docker stack deploy`.

Đừng lạm dụng `sleep 30` hoặc `depends_on` như bằng chứng readiness nghiệp vụ.

## 10. Vì sao `docker compose up -d` chưa phải “deployment complete”?

`docker compose up -d` trả kết quả khi Compose đã xử lý những thao tác tạo/khởi động theo mục tiêu của lệnh. Nó **không tự chứng minh**:

- Ứng dụng đã có HTTP listener đáp ứng request.
- Migrations/database compatibility đạt.
- External LB đã đưa service vào upstream.
- WebSocket/gRPC/backend traffic hoạt động.
- User transaction qua ingress hoàn tất.
- Monitoring đã quan sát đủ thời gian để phát hiện hồi quy.

Với phiên bản Docker Compose hỗ trợ, có `docker compose up --wait` và timeout để chờ services đạt trạng thái running/healthy theo semantics công cụ. Đây là một **tín hiệu khởi động** hữu ích, nhưng vẫn không thay **end-to-end readiness gate và traffic cutover logic**.

### Cẩn thận với tên lệnh

`docker wait` chờ container **dừng**, không chờ container **healthy**. Tương tự, lệnh `docker compose wait` trên các bản hỗ trợ có semantics chờ container dừng, không phải một gate readiness tương đương `up --wait`.

**Không dùng `docker wait CONTAINER` làm cách đợi ứng dụng sẵn sàng**: lệnh có thể block đến lúc ứng dụng kết thúc.

## 11. Ba điểm cần được kiểm soát trước khi chuyển route

Một flow triển khai có thể yêu cầu đủ ba tầng:

| Tầng | Bằng chứng |
| --- | --- |
| Container | Trạng thái running, image ID/digest đúng, không restart loop |
| Instance | `/ready` trả HTTP 200 ổn định, `/version` xác nhận đúng bản |
| Đường mạng | Request từ vị trí ingress tới candidate hoạt động, port/TLS/DNS đúng |

Sau khi đủ, automation mới được phép thực hiện:

```text
Set LB upstream candidate
hoặc
Switch reverse proxy routing
hoặc
Change traffic weights
hoặc
Promote deployment slot
```

**Cổng đã publish không có nghĩa người dùng đã được chuyển**, nếu một reverse proxy vẫn route tới backend cũ. Ngược lại, thay proxy upstream khi candidate chưa ready có thể gây lỗi ngay cả khi ứng dụng sẽ sẵn sàng vài giây sau đó.

## 12. Blue–green deployment: tách “chuẩn bị” khỏi “chuyển traffic”

Blue–green dùng hai môi trường có thể chạy đồng thời:

```mermaid
flowchart LR
    USER["Client"] --> GATEWAY["Gateway / Load balancer"]
    GATEWAY -->|"Trước cutover"| BLUE["Blue - đang phục vụ"]
    GATEWAY -. "Sau readiness gate" .-> GREEN["Green - phiên bản mới"]
    GREEN --> DEP["Dependencies/database tương thích"]
    BLUE --> DEP
    CHECK["Readiness gate + tests"] --> GREEN
    CHECK --> DECISION{"Đạt policy?"}
    DECISION -->|"Có"| GATEWAY
    DECISION -->|"Không"| KEEP["Giữ blue đang phục vụ"]
```

Trình tự:

1. **Blue** tiếp tục phục vụ request.
2. Deploy **green** nhưng **chưa chuyển** external traffic sang nó.
3. Green khởi động, hoàn tất startup, được Docker healthcheck kiểm tra.
4. Deployment gate gọi `/ready` và endpoint nghiệp vụ từ tuyến có quyền tiếp cận candidate.
5. Chạy smoke test, compatibility check, xác nhận đúng image/version.
6. Thực hiện chuyển route/weight có kiểm soát.
7. Theo dõi user-facing success/error/latency.
8. Giữ blue đủ lâu để có thể rollback khi cần.
9. Chỉ xóa blue sau thời gian quan sát và xác minh rollback/data policy.

**Blue–green không tự là zero downtime**. Khả năng không gián đoạn phụ thuộc router, số replicas, tình trạng kết nối đang sống, data model và thực tế traffic.

## 13. Rolling deployment: readiness phải tham gia vào từng bước

Với nhiều replicas, rolling update thay một nhóm instance mỗi lần:

```text
T0: A-old, B-old, C-old  (3 replicas đang phục vụ)
T1: A-new khởi động, chưa ready
T2: A-new ready; traffic được chuyển theo policy
T3: A-old drain, dừng
T4: B-new tiếp tục ...
```

Cần đặt **max unavailable**, **surge/overlap capacity**, **batch size** và **health gate** theo công cụ điều phối thực sự dùng. Docker Compose standalone không có cùng API/semantics rolling như một orchestrator chuyên dụng; có thể cần gateway/LB ngoài hoặc blue–green ở cấp Compose project.

### Những lỗi phổ biến

- Dừng old trước khi new ready, làm giảm capacity.
- Router đánh dấu backend ready chỉ vì TCP port đã mở.
- Healthcheck chưa phản ánh dependency bắt buộc.
- Thay nhiều replicas cùng lúc, làm DB connection pool tăng đột biến.
- Không chờ in-flight requests kết thúc.
- Rollback ứng dụng nhưng DB schema đã bị thay không tương thích.

**Điều kiện bắt buộc:** phải có chỗ trống tài nguyên để old và new **cùng tồn tại** trong giai đoạn overlap. Nếu host không đủ CPU/RAM/ports, cần chọn chiến lược khác hoặc chấp nhận maintenance window.

## 14. Canary deployment: chuyển một phần traffic, không phải chỉ khởi động một container

Canary đưa **một tỷ lệ traffic** vào phiên bản mới, ví dụ 5% ban đầu, rồi tăng theo policy nếu metrics đạt.

```text
Clients
  ↓
Traffic router/LB
  ├── Majority → stable release
  └── Small share → canary release
```

Canary có ý nghĩa khi:

- Traffic router hỗ trợ weights hoặc routing theo cohort.
- Metrics được tách theo version để so canary/stable.
- Đã có readiness gate cho canary trước khi nhận request.
- Có mức traffic đủ để đánh giá nhưng giới hạn blast radius.
- Có threshold và rollback trigger được phê duyệt.

**Docker `HEALTHCHECK` không tự tạo traffic percentage canary.** Công cụ router/ingress phải thật sự hỗ trợ và được cấu hình.

### Những chỉ số cần theo dõi

- HTTP success rate, 5xx, timeouts.
- p95/p99 latency, queue time.
- CPU/memory/OOM/restarts.
- DB errors/connection pool exhaustion.
- Job retry/duplicate processing.
- Business transaction correctness.
- Auth/token/session migration failures.
- Telemetry của gateway/LB chứ không chỉ của container.

## 15. Readiness gate: test một lần hay đợi ổn định?

Một ứng dụng có thể trả `/ready=200` tại một thời điểm rồi 503 ngay sau đó. Có hai tầng bảo vệ khác nhau:

1. **Startup gate:** kiểm tra candidate đạt readiness trước cutover.
2. **Continuous health policy:** LB/automation rút hoặc giảm traffic nếu candidate không còn phục vụ tốt.

Với release quan trọng, có thể yêu cầu `N` lần thành công liên tiếp hoặc khoảng thời gian ổn định, ví dụ:

```text
Ready 200 → đợi 3 giây → Ready 200 → đợi 3 giây → Ready 200
→ Có thể tiến tới smoke test và cutover
```

Các con số là ví dụ, không phải chuẩn áp dụng mọi ứng dụng. Quá nhiều lần probe có thể làm tăng tải cho DB hoặc làm chậm rollout vô ích. Policy nên dựa trên SLO, startup distribution và mức rủi ro.

### Phải có timeout tổng

Không chờ mãi:

```text
Candidate không ready sau deadline
  → DỪNG chuyển route
  → Giữ phiên bản cũ
  → Thu logs/metrics
  → Điều tra hoặc rollback phần candidate
```

Một pipeline không có deadline có thể treo vô thời hạn và giữ tài nguyên overlap gây áp lực host.

## 16. “Ready” không đồng nghĩa “đúng phiên bản”

Một HTTP 200 có thể đến từ:

- Backend cũ do DNS/proxy cache.
- Port bị một service khác chiếm.
- Container mới nhưng image tag vẫn trỏ digest cũ.
- Một replica mới trong khi gateway vẫn gọi replica cũ.
- Endpoint `/ready` của proxy thay vì backend thật.

Do đó readiness gate nên xác minh **identity/version**:

```text
Image digest được phê duyệt
Git commit/release ID
Instance version/build ID
Target host/port/network
Gateway upstream cấu hình đích
```

Có thể dùng `GET /version` trả một release ID **không nhạy cảm**, hoặc so label/metadata đã được kiểm soát.

**Không tiết lộ private Git URLs, signing secrets, credentials hoặc full environment** chỉ để dựng một endpoint `/version` phục vụ health gates.

## 17. Dependency readiness: chọn cái gì là bắt buộc?

Một cách phân loại:

| Dependency | Vai trò | Ảnh hưởng `/ready` |
| --- | --- | --- |
| Database primary bắt buộc cho mọi request | Critical | Có thể fail readiness nếu không thể sử dụng |
| Cache có fallback sang DB | Optional cho correctness, critical cho performance tùy tải | Quyết định theo SLO/load |
| Metrics collector bị tạm mất | Không trực tiếp phục vụ request | Thường không nên làm app unready chỉ vì metrics |
| Message queue cho worker chỉ làm queue jobs | Critical với worker | Worker readiness cần kiểm tra consumer/connection |
| Search index bắt buộc cho search API | Critical với endpoint search | Readiness theo capability/service |
| External analytics/tracking | Không critical | Không nên kéo toàn service khỏi traffic khi analytics lỗi |

**Không chạy migrations hoặc ghi dữ liệu trong từng readiness probe.** Probes nên nhẹ, giới hạn timeout và có thể chạy nhiều lần an toàn.

### Tránh readiness cascading failure

Nếu tất cả replicas đều gọi database bằng một truy vấn nặng mỗi giây, chính hệ thống healthchecks có thể tạo thêm tải khi DB đã suy yếu. Nên dùng cached dependency state/connection status, rate limiting và thiết kế failure policy phù hợp.

## 18. Cutover và kết nối đang tồn tại

Khi gateway đổi backend, không có nghĩa mọi kết nối cũ biến mất ngay.

Các loại giao tiếp cần cân nhắc:

- HTTP keep-alive.
- WebSocket.
- gRPC streaming.
- Long-polling.
- Server-Sent Events.
- Database transaction qua API.
- File upload dài.
- Background job/in-flight queue message.

Một route switch thường áp dụng cho **request hoặc connection mới** tùy gateway. Kết nối đang tồn tại có thể vẫn tới blue. Nếu xóa blue ngay, người dùng có thể bị reset giữa giao dịch.

### Graceful drain

Trình tự tốt cho một instance rút khỏi traffic:

1. Đánh dấu **not ready** hoặc drain trong routing plane.
2. Chờ LB ngừng chọn instance cho request mới.
3. Cho các requests/jobs đang xử lý hoàn tất trong grace budget.
4. Gửi tín hiệu dừng có kiểm soát, thường `SIGTERM`.
5. Ứng dụng ngừng accept và hoàn tất in-flight work khi khả thi.
6. Chỉ dùng `SIGKILL` sau timeout hợp lý theo runtime policy.
7. Kiểm tra dữ liệu/queue acknowledgments và restart/cleanup.

`docker stop` thường gửi stop signal rồi chờ một khoảng timeout trước khi kết thúc cưỡng bức, với defaults và flags phụ thuộc OS/Engine. Compose có `stop_grace_period` để cấu hình chờ trước khi force kill. **Cấu hình timeout không tự làm ứng dụng xử lý SIGTERM đúng**; PID 1 và code phải hỗ trợ.

## 19. Dockerfile và PID 1 ảnh hưởng shutdown

Đối với ứng dụng thực:

```dockerfile
CMD ["node", "server.js"]
```

Exec form giúp chương trình ứng dụng là process chính, dễ nhận tín hiệu hơn so với một shell wrapper phức tạp không forward signals.

Trong shell form:

```dockerfile
CMD node server.js
```

có thể có shell process làm PID 1 theo semantics của image/Engine. Nếu shell không chuyển signals, graceful shutdown có thể không diễn ra như mong muốn.

Ứng dụng cần:

- Xử lý SIGTERM.
- Thay readiness sang false trước khi dừng hoặc trước khi drain bắt đầu.
- Đặt timeout cho in-flight requests.
- Dừng nhận new jobs và xử lý ACK/retry đúng cách.
- Flush logs/state có giới hạn và bảo đảm transactional semantics.

**Không dùng `STOPSIGNAL SIGKILL` để “dừng nhanh” một API stateful**; nó không cho ứng dụng cleanup.

## 20. Database migrations và rollback: ranh giới khó nhất

Hai phiên bản có thể chạy cùng lúc:

```text
Blue API v1 ─┐
             ├── Database schema hiện tại
Green API v2 ┘
```

Nếu green tự chạy destructive migration loại bỏ một cột mà blue còn cần **trước cutover**, rollback về blue sẽ thất bại. Khi đó readiness của green có thể `200` nhưng chiến lược phục hồi đã bị phá vỡ.

### Expand–migrate–contract

Một quy trình thường có:

1. **Expand:** thêm schema/field mới theo cách phiên bản cũ vẫn đọc/ghi được.
2. Deploy code hỗ trợ cả cấu trúc cũ/mới.
3. Backfill/migrate data có kiểm soát, đo độ hoàn tất.
4. Deploy green; test tương thích với schema thực.
5. Chuyển traffic khi cả runtime lẫn schema gate đạt.
6. Giữ rollback window, theo dõi.
7. **Contract:** chỉ xóa schema cũ sau khi chắc chắn không còn client/rollback path cần nó.

Không phải hệ thống nào cũng có thể thay schema tương thích hoàn toàn. Nếu không thể, phải chọn maintenance/downtime plan và backup/restore được kiểm chứng.

### Rollback image khác rollback data

Quay route từ green về blue **không tự hoàn tác database writes** đã xảy ra trong thời gian green phục vụ. Cần làm rõ schema compatibility, event formats, queue messages và dữ liệu do phiên bản mới ghi ra có được phiên bản cũ hiểu không.

## 21. Công thức cổng kiểm soát cutover

Một decision gate có thể biểu diễn khái niệm:

\[
\operatorname{CutoverAllowed} =
  \operatorname{CorrectArtifact}
  \land \operatorname{Running}
  \land \operatorname{Healthy}
  \land \operatorname{ReadyEndpoint}
  \land \operatorname{DependencyCompatible}
  \land \operatorname{IngressReachable}
  \land \operatorname{Approval}
\]

Đây là công thức logic mô tả policy, **không phải Docker feature tự thực thi**.

Trong thực tế một số thành phần có thể tách gate:

| Gate | Ai thực thi? |
| --- | --- |
| Source/build image digest | CI/CD release pipeline |
| Docker health state | Docker Engine/Compose |
| HTTP readiness từ đúng network | Deployment script/monitoring |
| DB schema compatibility | App release tests/operator |
| Router route/weight switch | LB/ingress/automation |
| User-facing availability | Synthetic monitoring và SLO alerts |
| Rollback decision | Automated policy hoặc người vận hành |

Nếu automation chỉ nhìn `docker ps` rồi switch, nó mới kiểm **một phần nhỏ** của công thức.

## 22. Thiết kế lab: blue–green với gateway có thể đổi route

Bài lab dùng **Docker Compose trên một Docker Engine thử nghiệm riêng**, không yêu cầu registry account hoặc external reverse proxy. Ứng dụng và gateway được viết bằng **Python standard library** để tập trung vào readiness/cutover.

```mermaid
flowchart LR
    H["Host curl :18100"] --> GW["Gateway :8080"]
    GW -->|"routing/active.txt = blue"| B["blue :8080"]
    GW -. "sau cutover" .-> G["green :8080"]
    HB["Host curl :18101"] --> B
    HG["Host curl :18102"] --> G
    B --> N["Compose bridge network"]
    G --> N
```

Các backend đều expose cổng ra **loopback của Docker host** để thử trực tiếp:

| Service | Host port | Nội bộ | Mục đích |
| --- | --- | --- | --- |
| `blue` | `127.0.0.1:18101` | `blue:8080` | Ứng dụng hiện tại |
| `green` | `127.0.0.1:18102` | `green:8080` | Candidate mới |
| `gateway` | `127.0.0.1:18100` | `gateway:8080` | Entry point giả lập |
| `routing/active.txt` | Không phải port | Volume bind read-only vào gateway | Tên backend đang nhận request |

**Đây là proxy giáo dục chỉ xử lý GET với file route, không phải reverse proxy production.** Nó không có TLS, WebSocket, gRPC, circuit breaking, real LB health ejection hoặc cơ chế phân phối đa node. Dùng Nginx/HAProxy/Envoy hoặc LB được quản trị khi triển khai thật.

### Điều kiện và giới hạn an toàn

- Chỉ chạy trên Docker Engine/VM thử nghiệm được quyền quản lý; **không trên host có production workloads**.
- Không có dịch vụ khác dùng ports `18100`, `18101`, `18102`.
- Có Docker Compose plugin và khả năng pull `python:3.12-alpine`.
- File system của host hỗ trợ cập nhật file route bằng đổi tên nguyên tử trong cùng thư mục.
- Lệnh tạo file dùng POSIX shell. PowerShell/Windows cần thao tác file tương ứng.
- Không dùng passwords, production DB hoặc real customer data.
- Không mount Docker socket vào gateway hoặc app.
- Network `bridge` chỉ để lab local; Compose standalone **không tự là multi-host/HA**.
- Loopback publish giúp giảm phạm vi truy cập, nhưng phải kiểm tra Engine/version và host firewall; các bản Engine cũ có thể có khác biệt về khả năng truy cập port bind loopback từ mạng bên cạnh. Dùng VM cô lập để có biên an toàn chắc chắn.

## 23. Cấu trúc project của lab

Tạo một thư mục mới:

```text
ready-cutover-lab/
├── compose.yaml
├── Dockerfile.app
├── Dockerfile.gateway
├── app.py
├── gateway.py
├── .dockerignore
└── routing/
    └── active.txt
```

Trong thư mục `ready-cutover-lab` trên shell POSIX:

```bash
mkdir -p routing
printf 'blue\n' > routing/active.txt
```

File route chứa **đúng một từ** `blue` hoặc `green`, không phải địa chỉ URL tùy ý. Gateway sẽ dùng một allowlist cố định để tránh tùy biến upstream tùy tiện.

`.dockerignore`:

```dockerignore
.git
.env
.env.*
*.pem
*.key
routing/
__pycache__/
*.pyc
```

**Không copy file route vào image:** file sẽ được bind mount dưới dạng directory read-only, cho phép thay version được route mà không rebuild gateway.

## 24. Viết backend: `app.py` có startup delay và readiness thật

File `app.py`:

```python
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COLOR = os.environ.get("APP_COLOR", "unknown")
START_DELAY = float(os.environ.get("START_DELAY_SECONDS", "0"))
STARTED = time.monotonic()


def ready():
    return time.monotonic() - STARTED >= START_DELAY


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            self.respond(200, "live\n")
        elif path == "/ready":
            if ready():
                self.respond(200, "ready\n")
            else:
                self.respond(503, "starting\n")
        elif path in ("/", "/version"):
            if not ready():
                self.respond(503, "starting\n")
            elif path == "/version":
                self.respond(200, COLOR + "\n")
            else:
                self.respond(200, "backend=" + COLOR + "\n")
        else:
            self.respond(404, "not found\n")


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"starting {COLOR}; delay={START_DELAY}s", flush=True)
    server.serve_forever()
```

### Tại sao ví dụ này có ý nghĩa?

- Process HTTP **lắng nghe ngay** khi server được tạo.
- `/live` trả `200` dù ứng dụng còn khởi động.
- `/ready` trả `503` cho đến khi elapsed time vượt `START_DELAY`.
- `/version` cũng trả `503` khi chưa sẵn sàng, ngăn khẳng định version đã usable quá sớm.
- Sau startup, `/ready=200`, `/version` trả đúng `blue` hoặc `green`.
- Dùng `time.monotonic()` để đo khoảng thời gian, không dùng system clock dễ bị điều chỉnh.

**Giới hạn:** delay là mô phỏng; ứng dụng thật phải đo *điều kiện sẵn sàng* (DB, credentials, cache, model) thay vì coi ngủ đủ số giây là sẵn sàng. Backend lab chưa có graceful SIGTERM drain hoàn chỉnh và không xử lý POST hoặc transactions.

## 25. Viết gateway: `gateway.py` chỉ chọn backend được cho phép

File `gateway.py`:

```python
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROUTE_FILE = Path("/routing/active.txt")
BACKENDS = {"blue": "blue", "green": "green"}


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, body, backend="none"):
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Selected-Backend", backend)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/", "/version"):
            self.respond(404, b"not found\n")
            return

        try:
            backend = ROUTE_FILE.read_text(encoding="utf-8").strip()
        except OSError:
            self.respond(503, b"route unavailable\n")
            return

        if backend not in BACKENDS:
            self.respond(503, b"invalid backend\n")
            return

        url = f"http://{BACKENDS[backend]}:8080{path}"

        try:
            with urlopen(url, timeout=2) as response:
                code = response.status
                body = response.read(4096)
        except HTTPError as exc:
            code = exc.code
            body = exc.read(4096)
        except (URLError, TimeoutError, OSError):
            self.respond(502, b"upstream unavailable\n", backend)
            return

        self.respond(code, body, backend)


if __name__ == "__main__":
    print("gateway listening on 8080", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

### Cơ chế route

- Mỗi GET đọc **tên backend từ file**.
- Chỉ chấp nhận `blue` hoặc `green`; file sai trả 503.
- DNS `blue`/`green` của Compose bridge network giải quyết IP của service.
- Gateway có timeout tới upstream và trả 502 nếu không kết nối được.
- Nếu upstream trả 503 do chưa ready, gateway truyền mã 503.
- `X-Selected-Backend` giúp xác minh route trong lab, không phải security boundary.

**Đây không phải proxy general-purpose:** nó không forward request bodies/headers, không bảo toàn cookies/auth, không hỗ trợ HTTPS, không xử lý long-lived connections hoặc cân bằng tải. Production phải dùng proxy được thiết kế và kiểm thử chuyên dụng.

## 26. Dockerfiles: đóng gói không dùng root

File `Dockerfile.app`:

```dockerfile
FROM python:3.12-alpine
WORKDIR /srv
COPY app.py ./app.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

File `Dockerfile.gateway`:

```dockerfile
FROM python:3.12-alpine
WORKDIR /srv
COPY gateway.py ./gateway.py
USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "gateway.py"]
```

Hai images chỉ cần Python standard library. Ứng dụng nghe port 8080 không phải privileged port. Gateway cần **quyền đọc directory** `/routing`, host tạo mặc định với permissions đủ đọc cho UID `10001`; nếu umask quá chặt, điều chỉnh quyền tối thiểu trên **thư mục lab**, không chạy privileged container.

Đối với production, nên dùng base digest được phê duyệt, quét image, pin dependencies và kiểm tra multi-platform. Các Dockerfiles trên được giữ đơn giản để kiểm thử readiness chứ không phải security-hardening benchmark hoàn chỉnh.

## 27. Compose file: ba services, một bridge network và healthcheck

File `compose.yaml`:

```yaml
name: ready-cutover-lab

services:
  blue:
    image: ready-cutover-app:lab
    build:
      context: .
      dockerfile: Dockerfile.app
    environment:
      APP_COLOR: blue
      START_DELAY_SECONDS: "0"
    ports:
      - "127.0.0.1:18101:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 10s
    networks:
      - cutover

  green:
    image: ready-cutover-app:lab
    environment:
      APP_COLOR: green
      START_DELAY_SECONDS: "25"
    ports:
      - "127.0.0.1:18102:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).close()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 35s
    networks:
      - cutover

  gateway:
    build:
      context: .
      dockerfile: Dockerfile.gateway
    ports:
      - "127.0.0.1:18100:8080"
    volumes:
      - type: bind
        source: ./routing
        target: /routing
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      blue:
        condition: service_healthy
    networks:
      - cutover

networks:
  cutover:
    driver: bridge
```

### Giải thích

1. `blue` được build từ source và tag `ready-cutover-app:lab`.
2. `green` dùng **cùng image binary** nhưng có config khác, mô phỏng một release candidate cần khởi tạo lâu. Trong triển khai thật blue/green thường dùng **hai image digests/version khác nhau**.
3. Cả hai backend có healthcheck gọi `/ready` ngay trong container.
4. Green có `start_period` dài hơn thời gian startup mô phỏng để tránh bị gắn unhealthy quá sớm.
5. Gateway chỉ phụ thuộc health của blue **lúc Compose bắt đầu gateway**, không tự đợi green mỗi lần thay route.
6. Gateway đọc directory `./routing` được mount read-only, không đọc một bind mount gắn trực tiếp từng file.
7. `create_host_path: false` giúp fail nếu thiếu directory thay vì ngầm tạo đường dẫn trong môi trường Compose hỗ trợ.
8. Tất cả ports chỉ publish trên host loopback; không cấu hình service Internet-facing.

**Cần dùng Docker Compose plugin hỗ trợ `name`, long-form `depends_on`, healthcheck và bind long syntax.** Nếu một field không được hỗ trợ, kiểm tra `docker compose version` và `docker compose config` trên môi trường lab; không áp dụng một cấu hình chưa parse hợp lệ vào production.

## 28. Lab bước 1: xác minh context, build và khởi động blue

Trong thư mục `ready-cutover-lab`:

```bash
docker context show
docker compose version
docker compose config
```

`docker compose config` có thể in thông tin nội suy từ môi trường; lab không có secrets, nhưng trên production **không đăng toàn bộ output công khai**.

Build blue và gateway:

```bash
docker compose build blue gateway
```

Khởi động blue và gateway, **chưa khởi động green**:

```bash
docker compose up -d blue gateway
```

Gateway dùng `depends_on: service_healthy`, nên theo Compose version hỗ trợ, nó đợi blue đạt health state cần thiết để bắt đầu. Đây là **startup dependency gate**, không phải một cơ chế triển khai tự động blue–green.

Kiểm tra:

```bash
docker compose ps
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18101/ready
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/version
```

Kỳ vọng:

```text
ready
blue
```

Nếu gateway chưa lên, kiểm tra `docker compose ps -a`, logs và health status; không dùng `docker compose down -v` để “sửa” sự cố.

## 29. Lab bước 2: khởi động candidate nhưng chưa chuyển traffic

Chỉ tạo và chạy green:

```bash
docker compose up -d --no-deps green
```

Lệnh này **không sửa file route**, vì vậy gateway vẫn đọc `blue` từ `routing/active.txt`.

Ngay sau khi chạy, thử:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18102/ready
```

Trong khoảng delay khởi động, output có thể là:

```text
HTTP/1.0 503 Service Unavailable
...
starting
```

Nếu người vận hành chờ hơn 25 giây trước khi chạy lệnh, ứng dụng green có thể đã sẵn sàng và trả 200. Đây không phải lỗi bài lab: **readiness có thể thay đổi theo thời gian**.

### So sánh liveness và readiness

```bash
curl --include --max-time 3 http://127.0.0.1:18102/live
curl --include --max-time 3 http://127.0.0.1:18102/ready
```

Trong giai đoạn startup, `/live` có thể 200 trong khi `/ready` 503.

### Quan sát Docker health state

```bash
docker compose ps -a
```

```bash
docker inspect \
  "$(docker compose ps -q green)" \
  --format \
  'running={{.State.Running}} health={{.State.Health.Status}}'
```

Cấu hình green dùng `start_period: 35s` để minh họa startup grace; thành công sớm vẫn có thể chuyển health sang `healthy` trước khi hết 35 giây.

**Không chuyển route sang green chỉ vì container báo `running` hoặc endpoint `/live` trả 200.**

## 30. Lab bước 3: tạo một readiness gate có deadline

Trong môi trường POSIX shell, dùng vòng lặp bounded sau để đợi:

- Green container được Docker đánh dấu `healthy`.
- Green trực tiếp trả `/ready=200` qua host loopback.
- Green trả `/version=green`, xác nhận candidate đúng.
- Hạn chót 60 lượt kiểm tra, mỗi lượt đợi khoảng một giây ngoài thời gian probes.

```bash
candidate_id="$(docker compose ps -q green)"

if [ -z "$candidate_id" ]; then
  echo "BLOCK: green container not found" >&2
  exit 1
fi

ready=0
attempt=1

while [ "$attempt" -le 60 ]; do
  health="$(
    docker inspect --format \
      '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
      "$candidate_id" 2>/dev/null || true
  )"

  version="$(
    curl --silent --show-error --fail --max-time 2 \
      http://127.0.0.1:18102/version 2>/dev/null || true
  )"

  if [ "$health" = "healthy" ] &&
     curl --silent --fail --max-time 2 \
       http://127.0.0.1:18102/ready >/dev/null &&
     [ "$version" = "green" ]; then
    ready=1
    break
  fi

  sleep 1
  attempt=$((attempt + 1))
done

if [ "$ready" -ne 1 ]; then
  echo "BLOCK: green not ready before deadline; keep blue" >&2
  exit 1
fi

echo "PASS: green healthy, ready, expected version"
```

**Chú ý:** đây là đoạn shell dùng để chạy như một đơn vị trong POSIX shell, không phải lệnh gõ từng dòng vào PowerShell. `exit 1` có thể đóng shell đang chạy; trong CI nó là kết quả gate thất bại có chủ đích.

### Một số tình huống cần giữ nguyên blue

- Green chưa healthy khi hết deadline.
- `/ready` trả 503, timeout hoặc kết nối lỗi.
- `/version` trả `blue` hoặc một release ID khác kỳ vọng.
- `docker inspect` không truy cập được đúng container/daemon.
- Green restart loop khiến trạng thái thay đổi liên tục.
- Dependency/migration gate của release chưa đạt.

**Fail closed:** khi gate không đạt, không đổi `routing/active.txt`.

## 31. Lab bước 4: thực hiện chuyển route nguyên tử

Chỉ sau khi readiness gate PASS, từ thư mục project trên host POSIX:

```bash
printf 'green\n' > routing/active.next
mv routing/active.next routing/active.txt
```

Gateway mount **cả thư mục** `routing`, mỗi request sẽ mở lại `active.txt`. Với filesystem hỗ trợ rename trong cùng directory, `mv` có thể thay route file **nguyên tử** ở mức file namespace: request mới thường nhìn thấy nội dung file cũ hoặc file mới, không thấy một file chỉ có nửa chuỗi.

**Vì sao không bind mount trực tiếp `active.txt`?** Một bind mount trỏ tới **một file inode** có thể tiếp tục tham chiếu inode cũ khi host thay file bằng rename; gateway có thể không thấy thay đổi. Mount directory rồi mở lại path giúp cập nhật được quan sát.

### Kiểm tra ngay sau switch

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18100/version
```

Kỳ vọng:

```text
HTTP/1.0 200 OK
X-Selected-Backend: green
...
green
```

Một kiểm tra khác:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/
```

Kỳ vọng:

```text
backend=green
```

Nếu route file là `green` nhưng gateway vẫn trả `blue`, kiểm tra xem mount là **directory**, file đã được rename đúng path và request có đi vào đúng gateway port/context.

## 32. Lab bước 5: xác minh qua gateway, không chỉ backend

Một readiness gate trước cutover chỉ chứng minh candidate có thể phục vụ trên **đường kiểm tra candidate**. Sau cutover phải chứng minh **đường của người dùng** cũng đúng.

Thử nhiều lần:

```bash
for attempt in 1 2 3 4 5; do
  observed="$(
    curl --silent --show-error --fail --max-time 3 \
      http://127.0.0.1:18100/version
  )" || exit 1

  if [ "$observed" != "green" ]; then
    echo "FAIL: gateway returned unexpected version" >&2
    exit 1
  fi
done

echo "PASS: gateway routed five checks to green"
```

Đây mới là **smoke test cực nhỏ**. Nó không đo được p99 latency, session persistence, POST transactions, load, request loss giữa các lần probe hay WebSocket behavior.

### Những bằng chứng nên ghi

- Commit/image digest được triển khai.
- Docker health của green và thời điểm sẵn sàng.
- Kết quả `/ready`, `/version` trước switch.
- Timestamp route switch.
- Kết quả kiểm tra qua gateway sau switch.
- Request success/errors và latency theo version.
- Quyết định tiếp tục hay rollback.

**Một lần `curl` 200 không đủ tuyên bố zero downtime.** Cần synthetic monitoring/traffic metrics liên tục và xác định độ phân giải probe phù hợp SLO.

## 33. Lab bước 6: rollback route khi ứng dụng mới lỗi

Giả sử green mất sẵn sàng sau cutover. Trước khi dừng bất kỳ service nào, chứng minh rollback route có thể thực hiện mà không rebuild image:

```bash
printf 'blue\n' > routing/active.next
mv routing/active.next routing/active.txt
```

Kiểm tra:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/version
```

Kỳ vọng:

```text
blue
```

Blue vẫn đang chạy trong giai đoạn thử nghiệm nên gateway có thể quay về blue tức thì ở cấp **request mới**. Các request đang xử lý trên green có thể chưa hoàn tất, và nếu từng ghi state khác schema thì rollback route **không tự làm dữ liệu tương thích**.

### Negative test tùy chọn: simulate green outage

**Chỉ trên VM lab, sau khi đã hiểu hậu quả và giữ đường rollback:**

```bash
printf 'green\n' > routing/active.next
mv routing/active.next routing/active.txt

docker compose stop green
```

Giờ gateway có thể trả `502` khi không tìm được upstream green:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18100/version
```

Rollback:

```bash
printf 'blue\n' > routing/active.next
mv routing/active.next routing/active.txt
```

Xác nhận:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18100/version
```

Kỳ vọng `blue`.

**Không dùng negative test trên production.** Mục đích là chứng minh cutover sai/late failure có thể gây lỗi và phải có rollback; không phải chứng minh toàn bộ chiến lược zero-downtime.

## 34. Lab bước 7: quan sát và dọn đúng project

Thu thập:

```bash
docker compose ps -a
docker compose logs --tail 100 blue
docker compose logs --tail 100 green
docker compose logs --tail 100 gateway
```

Nếu green bị dừng trong negative test, trạng thái đó là **có chủ ý**, không phải Docker tự phát hiện lỗi từ ứng dụng rồi loại nó khỏi router. Gateway của lab chỉ làm đúng điều file route nói; nó **không** tự health-eject upstream.

Dọn khi đã chắc chắn project là lab và không chứa state cần giữ:

```bash
docker compose down
```

Lệnh này dừng/xóa containers và network thuộc project theo semantics Compose; các file source và directory `routing/` trên host vẫn còn. Không cần `down -v` vì bài không tạo named volume và không muốn phát triển thói quen xóa volumes để kết thúc deployment.

**Không chạy `docker system prune` để dọn một bài lab** trên Engine dùng chung. Không xóa một proxy production hoặc route file của dịch vụ khác.

## 35. Đọc kết quả lab mà không suy diễn quá mức

| Hiện tượng | Kết luận được phép |
| --- | --- |
| Green `running`, `/live=200`, `/ready=503` | Process tồn tại nhưng chưa ready |
| Green health `starting` | Docker đang ở giai đoạn health startup |
| Green health `healthy`, `/ready=200` | Probe cấu hình đang thành công |
| Gateway vẫn trả blue trước cutover | Route chưa được chuyển |
| Sau rename, gateway `/version=green` | Request mới đang tới green qua gateway |
| Dừng green khi route vẫn chọn green → 502 | Proxy lab không tự loại unhealthy backend |
| Đổi route về blue → request mới trả blue | Rollback routing cơ bản hoạt động |
| Blue và green cùng chạy | Overlap capacity có, nhưng không chứng minh HA đa host |
| Five probes thành công | Các probes ấy thành công, **không chứng minh không có downtime** |

### Giới hạn quan trọng của lab

- Blue/green dùng **cùng image** với environment khác, không mô phỏng mọi khác biệt version/dependency.
- Startup delay mô phỏng một readiness condition, không có DB thật.
- Gateway không tự loại backend unhealthy hoặc điều khiển tỷ trọng traffic.
- Không có connection draining/graceful shutdown đầy đủ.
- Dùng một Docker host nên mất host đồng nghĩa mất tất cả services.
- Không xử lý WebSockets, gRPC, TLS, auth, cookies và POST.
- Rename route file là bài học về **atomic config update**, không thay config reload/health management của LB production.

## 36. Thay gateway lab bằng reverse proxy/LB production cần gì?

Trong thực tế có thể dùng Nginx, HAProxy, Envoy, cloud load balancer hoặc service mesh. Một deployment automation cần:

1. **Đăng ký backend mới** ở trạng thái chưa nhận traffic hoặc trọng số 0, nếu LB hỗ trợ.
2. Chạy readiness checks từ **network của LB** tới backend.
3. Xác minh app version/digest và TLS/server name/host headers.
4. Áp dụng route/weight thay đổi bằng API hoặc config reload có kiểm soát.
5. Kiểm tra router chấp nhận cấu hình mới và upstream đã healthy.
6. Theo dõi metrics/real traffic.
7. Khi fail, rollback weights/route; chỉ drain/stop version mới khi an toàn.
8. Giữ backend cũ qua rollback window.
9. Ghi audit log, owner và timestamp của quyết định.

### Những khác biệt cần lưu ý

- Một số LB chỉ health check TCP connect; cần HTTP readiness nếu TCP chưa đủ.
- Một số LB tiếp tục gửi requests theo keep-alive connections; route switch không phải instant cut mọi connection.
- DNS cutover chịu tác động cache/TTL và không mang nghĩa atomic toàn bộ Internet.
- Ingress routing mesh Docker Swarm có semantics riêng, không giống một ứng dụng HTTP proxy.
- Một backend có thể healthy trong container nhưng không reachable từ LB vì firewall/TLS/DNS.
- LB có thể health-check `/ready` liên tục, nhưng cần cấu hình explicitly, không dựa vào Docker health state được tự hiểu.

**Quan sát ở chính network path nhận traffic thực** thay vì chỉ `curl localhost` trên Docker host.

## 37. Swarm update: những giới hạn của `start-first`

Docker Swarm cho phép policy rolling update với các cờ như:

```bash
docker service update \
  --update-order start-first \
  --update-parallelism 1 \
  --update-delay 10s \
  --update-monitor 30s \
  --update-failure-action rollback \
  SERVICE_NAME
```

Lệnh này là **mẫu cờ cho một service thật**, có thể kích hoạt update/reconciliation; **không chạy trên production chỉ để thử**. Khi đặt các flags này, cần biết Engine/Swarm đang dùng, image/version, port mode, resources và trạng thái services.

### Điều gì có thể làm được?

- `start-first`: cố gắng khởi động task mới trước khi dừng task cũ theo update policy.
- `parallelism`: giới hạn số tasks được cập nhật trong một batch.
- `delay`: khoảng giữa các lần cập nhật theo semantics Swarm.
- `monitor`: khoảng theo dõi failure theo policy của Swarm update.
- `failure-action rollback`: khởi tạo rollback theo điều kiện failure Swarm nhận diện.

### Điều gì không được hứa hẹn?

- `start-first` **không tự bảo đảm HTTP readiness gate mạnh như một hệ điều phối có readiness probes được tích hợp vào traffic routing**.
- Nếu node không có đủ CPU/RAM, việc giữ old/new đồng thời có thể thất bại.
- Host-mode fixed ports có thể xung đột khi old/new cùng nằm trên một node.
- Task `Running` không đồng nghĩa DB migration hoặc toàn bộ API nghiệp vụ ready.
- Rollback task image không tự rollback dữ liệu ghi vào database.
- Cần test Swarm routing mesh/external LB behavior với healthcheck thực.

Đối với service quan trọng, vẫn cần **application-level readiness, synthetic traffic, monitoring và một cách giảm/thu hồi traffic khi cần**.

## 38. Docker Compose standalone không có native zero-downtime routing

Compose rất hữu ích để tổ chức ứng dụng nhiều containers, nhưng:

```bash
docker compose up -d --build
```

có thể build và recreate services khi image/config thay đổi. Nếu cổng host cố định đã được blue chiếm, bạn không thể đơn giản chạy green trên **cùng cổng** mà không có một layer điều phối traffic khác.

Các hướng khả thi:

- Hai backend dùng **ports khác nhau**, đứng sau một gateway/LB.
- Hai Compose projects với names/network names riêng, tham gia một network external được cấu hình đúng.
- Dùng reverse proxy service discovery trên Docker network có access controls phù hợp.
- Dùng một orchestrator/hạ tầng LB khác để có replicas và rolling release.
- Với single-host và không đủ overlap capacity, chấp nhận maintenance window có kế hoạch.

**`depends_on` không tự cung cấp blue–green routing**; nó chỉ là một phần startup orchestration.

## 39. Khi nào không nên chuyển traffic dù healthcheck báo healthy?

| Tình huống | Vì sao phải giữ route cũ |
| --- | --- |
| Green trả `/ready=200`, nhưng `/version` không đúng | Có thể deploy sai image/config |
| DB schema không tương thích với blue hoặc green | Rollback/data correctness không bảo đảm |
| Smoke test nghiệp vụ thất bại | Health endpoint quá nông |
| Gateway không kết nối được tới candidate | Routing/network/TLS không đạt |
| Green restart nhiều lần dù hiện healthy | Trạng thái không ổn định |
| Memory/CPU gần giới hạn ngay trong warm-up | Nguy cơ OOM/throttle khi nhận tải |
| Migrations chưa hoàn tất | Truy vấn có thể lỗi hoặc trả dữ liệu sai |
| Volume mount dữ liệu sai | `/ready` không kiểm tra tài nguyên cần thiết |
| Readiness endpoint tiết lộ secrets | Phải sửa exposure trước phát hành |
| Monitoring và rollback route chưa sẵn sàng | Không kiểm soát blast radius |
| Blue không thể coexist cùng green | Capacity/port conflict |
| Release chưa qua security/provenance gates | `healthy` không là phê duyệt chuỗi cung ứng |

**Sẵn sàng để nhận HTTP không đồng nghĩa sẵn sàng để được phát hành theo chính sách.** Cả release gates và runtime gates đều quan trọng.

## 40. Troubleshooting: candidate không đạt readiness

| Triệu chứng | Giả thuyết | Hành động kiểm chứng |
| --- | --- | --- |
| Container `Exited` | PID 1 crash, config/secret lỗi | `docker compose ps -a`, logs, exit code |
| Container `running`, health `starting` quá lâu | Startup chậm hoặc `/ready` luôn 503 | App logs, startup steps, probe trực tiếp |
| `unhealthy` trước warm-up xong | `start_period`/probe contract sai | Timing, startup distribution |
| `/live=200`, `/ready=503` | Dependency chưa sẵn sàng | Database/queue/cache critical state |
| `/ready=200` nhưng gateway 502 | Docker DNS/network/port mismatch | Curl từ proxy network, route và logs |
| Health `healthy` nhưng version sai | Nhầm image/container/port | Digest, environment, `/version` |
| HTTP 200 ban đầu rồi 503 | Readiness flapping | Time series, dependency pressure |
| Green healthy nhưng không nhận traffic | Router chưa được switch, policy vẫn 0% | LB config/upstream/weights |
| Switch xong vẫn trả blue | Cache, wrong gateway, file mount inode | Route config, gateway headers/version |
| 502 sau switch | Candidate đã stop hoặc proxy timeout | Endpoint health, gateway logs |
| Canary chỉ fail với payload lớn | MTU, timeouts, memory, DB locks | End-to-end tracing và load test |
| Rollback blue nhưng data lỗi | Schema/event incompatibility | Migration strategy, DB transaction tests |
| Old bị stop trước new ready | Deployment order sai | Runbook/automation, batch strategy |
| Healthcheck tool không có | Image quá tối giản, shell/curl thiếu | Probe binary/runtime support |
| `docker wait` treo | Sai semantics: đợi container dừng | Dùng readiness polling |
| Compose wait thành công nhưng LB fail | Chỉ kiểm Docker health | Synthetic ingress probe |

### Trình tự điều tra tối thiểu

```text
Đúng Docker context và container/release?
  ↓
Running và health state?
  ↓
/ready từ container rồi từ ingress network?
  ↓
Version/digest và dependencies?
  ↓
Gateway config/route/weight thực tế?
  ↓
Traffic metrics, logs và dữ liệu?
  ↓
Giữ route cũ hoặc rollback trước khi tiếp tục
```

Không đổi nhiều biến cùng lúc như image, schema, proxy và network khi chưa xác định tác nhân gây lỗi.

## 41. Runbook khi cutover thất bại

### Tình huống

Green đã được chuyển vào upstream nhưng error rate tăng vượt tiêu chí.

**Ưu tiên:**

1. Kích hoạt alert/incident và xác minh đúng release/timestamp.
2. **Giảm hoặc rút traffic green** theo LB/route policy đã được kiểm thử.
3. Đảm bảo blue vẫn healthy và có đủ capacity; **không rollback về blue nếu nó cũng không an toàn**.
4. Nếu có thể, giữ green tách khỏi traffic để điều tra; tránh xóa container/logs ngay.
5. Kiểm tra state compatibility, DB writes, in-flight jobs và migrations trước khi triển khai lại.
6. Xác minh user-facing requests qua ingress quay về acceptable SLO.
7. Ghi lại image digest, route/weight changes, metrics, traces và nguyên nhân.
8. Sau khi đã ổn định mới chọn rollback image, hotfix hoặc rollout lại.

### Stop conditions và rollback signals

Nên có ngưỡng được định nghĩa từ trước:

```text
HTTP 5xx rate > error budget
p99 latency vượt ngưỡng trong cửa sổ theo dõi
Database transaction failure tăng
Queue lag/duplicate messages tăng bất thường
OOMKilled hoặc restart loop xuất hiện
Candidate /ready không ổn định
Security policy/identity gate thất bại
```

Đây là ví dụ loại tín hiệu; giá trị ngưỡng phải do SLO và mức chịu lỗi của hệ thống quyết định. Không mặc định mọi error spike đều do release mới nếu hạ tầng đang xảy ra sự cố độc lập.

## 42. Monitoring trước, trong và sau chuyển traffic

| Giai đoạn | Tín hiệu |
| --- | --- |
| Trước deploy | Baseline stable image/version, error rate, latency, capacity |
| Startup candidate | Running, Docker health, readiness history, startup latency |
| Gate candidate | Endpoint contract, correct digest/version, dependency checks |
| Thời điểm switch | Timestamp, LB configuration revision, target weight |
| 0–N phút sau switch | HTTP 5xx, p95/p99 latency, CPU/memory, restarts |
| Trong rollback window | DB errors, queue lag, downstream latency, business KPIs |
| Khi rút old | Active connections, drain completion, outstanding jobs |
| Sau release | Sustained SLO, logs, alert integrity, clean up ownership |

### Một probe nên trả lời đúng câu hỏi

- Probe `/ready` từ chính container: **app tự thấy sẵn sàng**?
- Probe từ proxy network tới candidate: **router có đường tới app**?
- Probe qua published ingress: **client giả lập đi đường đúng**?
- Synthetic transaction: **nghiệp vụ thực vẫn hoàn thành**?
- Metrics per-version: **green có tốt bằng blue dưới traffic thật**?

**Không đặt tất cả probes bên trong chính container vừa được triển khai.** Nếu network ingress hoặc LB lỗi, nó có thể không nhìn thấy sự cố.

## 43. Cân nhắc an toàn và bảo mật

Những sai lầm triển khai có thể thành sự cố bảo mật:

- Đưa `/ready` ra Internet với thông tin stack traces, credentials hoặc internal topology.
- Cho gateway access vào Docker socket để tự chọn containers mà không có mô hình quyền nghiêm ngặt.
- Dùng `curl -k` trong mọi readiness gate, bỏ qua TLS verification.
- Ghi raw secrets vào logs/health outputs.
- Sử dụng `--privileged` để healthcheck truy cập host.
- Đổi DNS/load balancer bằng script không có audit/rollback.
- Chuyển traffic tới một artifact chưa qua image scanning, signature/provenance policy.
- Xóa old version trước khi xác minh data compatibility.
- Bật toàn bộ network/public ports để “debug green không ready”.
- Để canary/green dùng production write credentials quá rộng trước khi có phê duyệt.

### Thực hành tốt

- Restrict health endpoints theo internal network và auth thích hợp với LB.
- Dùng TLS/mTLS khi cần, kiểm tra chứng chỉ từ đúng route.
- Readiness không ghi dữ liệu hay thực hiện migrations.
- CI secrets phải cấp tạm, không đóng gói vào image.
- Không tiết lộ secret trong `docker inspect`, CI logs hoặc status pages.
- Quyền thay route/weight chỉ cấp cho deployment automation/operator được phép.
- Ghi immutable release digest và quyết định phê duyệt.
- Kiểm tra container memory/CPU và overlap capacity để tránh OOM ngay khi traffic chuyển.

## 44. Checklist nghiệm thu trước khi chuyển lưu lượng

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Image candidate là đúng artifact? | Digest + commit + release ID |
| Build/security gates đã đạt? | Tests, secrets/CVE scanning, approvals |
| Container mới có chạy ổn định? | Running, restart count, logs |
| Có readiness riêng, không nhầm `/live`? | HTTP readiness contract |
| Healthcheck dùng tooling tồn tại trong image? | Dockerfile/Compose validation |
| Startup grace/timeout hợp lý? | Startup profile và logs |
| Readiness từ đúng network path đạt? | Probe từ proxy/LB side |
| Dependency bắt buộc sẵn sàng? | DB/queue/cache contract checks |
| Schema tương thích với blue? | Migration/rollback rehearsal |
| Phiên bản trả về đúng? | `/version` hoặc release metadata |
| Đủ capacity giữ old và new? | CPU/RAM/port/network budgets |
| Gateway có switch mechanism được kiểm thử? | Route/weight API hoặc config |
| Có timeout tổng cho gate? | Pipeline deadline/fail closed |
| Có yêu cầu stable successes nếu phù hợp? | Readiness sampling policy |
| Có kế hoạch drain kết nối? | SIGTERM, grace, LB drain settings |
| Có rollback route nhanh? | Runbook/tài nguyên blue giữ lại |
| Có lưu ý state/DB writes sau switch? | Expand–contract và recovery plan |
| Đã phân biệt `up -d` và readiness? | Deployment automation steps |
| Có theo dõi user-facing metrics? | External probes, 5xx, latency |
| Có stop criteria rõ? | SLO/error budget threshold |
| Có canary/rolling policy đúng công cụ? | Router/Swarm/Compose semantics |
| Có auth/TLS cho probes phù hợp? | Restrict endpoint, cert verification |
| Có owner, timestamp, audit? | Change ticket và release record |
| Có kiểm chứng post-cutover qua ingress? | Synthetic transaction, version |
| Có observation window trước khi xóa old? | Monitoring/rollback budget |
| Nếu rollback, dữ liệu vẫn tương thích? | DB/event compatibility tests |

**Điều kiện chấp thuận cutover:** candidate đúng digest, đạt startup/readiness và dependency contracts, có đường mạng từ ingress, có capacity, có rollback và đã có phê duyệt. **Điều kiện hoàn thành release:** monitoring sau chuyển đổi cho thấy traffic và dữ liệu hoạt động đúng, không chỉ Docker báo `healthy`.

## 45. Câu hỏi tự kiểm tra

1. Vì sao `docker ps` báo `Up` chưa đủ chứng minh có thể đưa traffic vào instance?
2. Khác biệt giữa liveness và readiness là gì?
3. Vì sao `/live=200` và `/ready=503` có thể đồng thời đúng?
4. Docker `HEALTHCHECK` có bao nhiêu health states chính và giới hạn gì?
5. Docker Engine có tự restart một container `unhealthy` theo mặc định không?
6. `start_period` có nghĩa hoàn toàn không chạy healthcheck trong giai đoạn đó không?
7. Điều gì xảy ra nếu healthcheck thành công sớm trong `start_period` rồi thất bại?
8. Tại sao `timeout` của HTTP client nên nhỏ hơn healthcheck timeout?
9. Vì sao `depends_on: condition: service_healthy` không phải LB traffic switch?
10. `docker compose up -d` thành công có chứng minh HTTP service ready không?
11. Vì sao `docker wait` không phải readiness gate?
12. Nếu Compose hỗ trợ `up --wait`, nó vẫn thiếu loại kiểm chứng nào?
13. Một readiness endpoint nên kiểm tra dependency bắt buộc ra sao?
14. Vì sao không nên thực hiện migration bên trong `/ready`?
15. Vì sao healthcheck quá phụ thuộc external DB có thể làm hệ thống không ổn định?
16. Blue–green giữ blue hoạt động cho đến khi nào?
17. Đâu là điểm quyết định chuyển route trong blue–green?
18. Rolling update cần overlap capacity để làm gì?
19. Vì sao giữ old/new cùng lúc có thể bị xung đột port trên single host?
20. Canary deployment cần bộ phận nào để kiểm soát traffic weights?
21. Vì sao cần metrics per-version khi triển khai canary?
22. Readiness gate chỉ chạy một lần có giải quyết mất readiness sau cutover không?
23. Vì sao việc candidate trả 200 chưa đủ nếu route thực vẫn trỏ blue?
24. Cần làm gì để chứng minh đúng image digest và version đang được gọi?
25. Vì sao healthcheck nội bộ không thay external synthetic probe?
26. Trong lab, vì sao blue và green dùng cổng host khác nhau?
27. Lab mô phỏng readiness bằng cách nào và giới hạn của mô phỏng đó là gì?
28. Vì sao gateway của lab chỉ chấp nhận `blue` hoặc `green` thay URL tùy ý?
29. Vì sao gateway mount directory `routing/`, không chỉ bind mount riêng `active.txt`?
30. Vì sao dùng rename trong cùng directory khi đổi file route?
31. Vì sao green phải đạt cả Docker health và HTTP `/ready` trước cutover?
32. Vì sao phải kiểm tra `/version` ngoài `/ready`?
33. Đoạn polling gate cần timeout tổng để làm gì?
34. Khi green chưa ready sau deadline, route nên giữ ở đâu?
35. Sau switch, vì sao phải probe qua gateway?
36. Khi gateway trả HTTP 502, điều đó chứng minh điều gì về router và upstream?
37. Rollback route từ green sang blue có tự rollback database writes không?
38. Vì sao không nên xóa blue ngay sau cutover?
39. Giao tiếp WebSocket/gRPC dài có rủi ro gì trong quá trình drain?
40. `stop_grace_period` có tự làm ứng dụng xử lý SIGTERM đúng không?
41. PID 1 và Dockerfile exec form có liên quan gì tới shutdown?
42. Chiến lược expand–migrate–contract bảo vệ rollback ra sao?
43. Docker Swarm `start-first` có tự bảo đảm HTTP readiness gate tuyệt đối không?
44. Vì sao Swarm update `monitor` không đồng nghĩa kiểm tra mọi giao dịch nghiệp vụ?
45. Compose standalone có native multi-host zero-downtime routing không?
46. Những nguyên nhân nào khiến Docker health healthy nhưng LB vẫn 502?
47. Tại sao phải đo CPU/RAM khi blue và green cùng tồn tại?
48. Trong trường hợp nào release phải bị chặn dù `/ready=200`?
49. Vì sao health endpoint không nên trả secret/stack trace công khai?
50. Những bằng chứng nào phải được lưu để điều tra một cutover thất bại?

**Ghi nhớ:** **Container `running` không đồng nghĩa ứng dụng `ready`**. Thiết kế `/live` và `/ready` theo hợp đồng rõ ràng; dùng Docker `HEALTHCHECK` để quan sát trạng thái nhưng **không coi `healthy` hay Compose `depends_on` là thao tác chuyển lưu lượng tự động**. Giữ phiên bản cũ phục vụ, khởi động phiên bản mới ở đường riêng, chờ **đúng artifact + healthy + HTTP readiness + dependency/network checks**, rồi mới thay route/weight. Sau cutover, **kiểm chứng qua ingress thật và theo dõi SLO**, giữ rollback window, drain kết nối và bảo vệ dữ liệu bằng migration tương thích. Đừng hứa zero downtime chỉ từ một lần `curl 200`; **khả năng phục hồi được chứng minh bằng metrics, tests và rollback đã diễn tập**.
