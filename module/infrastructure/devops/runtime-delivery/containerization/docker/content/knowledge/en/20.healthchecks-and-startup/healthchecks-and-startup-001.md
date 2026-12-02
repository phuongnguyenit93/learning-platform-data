# Trạng thái container `running` khác với dịch vụ đã sẵn sàng

## Mục tiêu và bối cảnh

Trong chương **Sức khỏe và khởi động** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, người học cần phân biệt một container đã được Docker Engine khởi chạy với một **dịch vụ đã có khả năng xử lý yêu cầu thành công**. Sự khác biệt tưởng nhỏ này lại thường là nguyên nhân của sự cố triển khai: container `Up` nhưng API trả HTTP 503, database chưa áp dụng xong migration, ứng dụng đã mở socket nhưng chưa nạp cache, hoặc reverse proxy gửi traffic quá sớm.

Dockerfile, BuildKit, Compose và cơ chế vận hành Docker cung cấp những công cụ để diễn đạt và quan sát sự khác biệt. **`HEALTHCHECK`** tạo tín hiệu sức khỏe cho container; Compose có thể dùng điều kiện `service_healthy` để chờ một dependency trong giai đoạn khởi động. Tuy vậy, Docker healthcheck không phải hệ thống đảm bảo mọi giao dịch đều thành công, cũng không tự thay thế cơ chế retry, load balancing, orchestration hay giám sát.

Sau bài này, bạn có thể:

1. Phân biệt các trạng thái **created, running, exited, restarting** của container với **starting, healthy, unhealthy** của healthcheck.
2. Giải thích vì sao `docker run -d`, `docker ps`, một cổng đã được publish và tiến trình PID 1 đang sống **không đủ bằng chứng** cho readiness.
3. Xác định đúng mục đích của **startup check, liveness check và readiness check**; nhận biết Docker Engine cung cấp một health status, không phải ba loại probe tách biệt như một số orchestrator.
4. Định nghĩa `HEALTHCHECK` trong Dockerfile bằng `CMD`/`CMD-SHELL`, chọn `interval`, `timeout`, `retries`, `start_period` và tùy chọn `start_interval` theo phiên bản phù hợp.
5. Xem `.State.Health.Status`, `.State.Health.FailingStreak`, `.State.Health.Log`, Docker events và logs ứng dụng để giải thích trạng thái thực tế.
6. Tạo và chạy một HTTP server minh họa **`/live` trả 200 nhưng `/ready` trả 503 trong thời gian warm-up**, rồi kiểm chứng hành vi `running` và `unhealthy/healthy`.
7. Dùng Compose `healthcheck`, `depends_on.condition: service_healthy` và `docker compose up --wait` một cách đúng kỳ vọng.
8. Giải thích tại sao restart policy không đồng nghĩa tự restart khi `unhealthy`, và cách triển khai ứng dụng chịu được phụ thuộc tạm thời chưa sẵn sàng.
9. Thiết kế probe ít đặc quyền, timeout hữu hạn, không làm lộ secret hoặc gây quá tải tài nguyên.
10. Chẩn đoán lỗi khởi động theo lớp: process, listener, readiness logic, dependency, DNS/network, volume/permission và resource pressure.

> **Thông điệp chính:** `running` nghĩa là Docker thấy tiến trình chính của container còn hoạt động. `ready` nghĩa là ứng dụng đáp ứng tiêu chí sẵn sàng **đã được bạn định nghĩa và kiểm chứng**. Không có suy luận tự động từ trạng thái này sang trạng thái kia.

## 1. Docker quản lý process, không tự hiểu nghiệp vụ của ứng dụng

Docker Engine khởi tạo container từ image và theo dõi tiến trình chính được cấu hình qua `ENTRYPOINT`/`CMD`. Khi tiến trình đó tồn tại, container thường ở trạng thái `running`; khi nó kết thúc, container chuyển sang `exited` hoặc có thể vào vòng `restarting` tùy restart policy. Docker Engine **không thể biết** chỉ từ PID 1 rằng ứng dụng đã kết nối database, tải đủ model ML, hoàn thành migration hay chấp nhận HTTP request.

Ví dụ một ứng dụng Java:

```text
00:00  docker run -d ...                 Docker báo container ID
00:01  JVM bắt đầu chạy                  Container: running
00:02  HTTP server mở socket :8080      Có thể nhận TCP connection
00:04  Đang warm up JIT, cache           Một số request chưa thành công
00:08  Kết nối database/migration xong   Bắt đầu đạt readiness
00:09  Load balancer có thể đưa traffic   Nếu hệ thống routing dùng readiness
```

Các mốc chỉ minh họa. Thời điểm startup phụ thuộc máy, image, tài nguyên, dữ liệu, network, storage và dependency. Mục tiêu không phải đặt sẵn `sleep 9` rồi cho rằng hệ thống luôn sẵn sàng, mà là **định nghĩa một tín hiệu kiểm chứng**.

### 1.1. Các trạng thái cần tách

| Khái niệm | Nguồn trạng thái | Điều nó cho biết | Điều **chưa** chứng minh |
| --- | --- | --- | --- |
| `created` | Docker container lifecycle | Container đã được tạo | Process đã khởi chạy |
| `running` | Docker `.State.Running` / `Status` | Tiến trình container còn hoạt động | Service đã nhận yêu cầu thành công |
| `exited` | Docker `.State.Status` | Tiến trình chính đã kết thúc | Vì sao ứng dụng chết, dữ liệu có an toàn |
| `restarting` | Docker lifecycle/restart policy | Docker đang thử khởi chạy lại | Service sẽ sẵn sàng sau lần restart |
| `starting` | `.State.Health.Status` | Healthcheck đang trong giai đoạn chưa kết luận khỏe | Ứng dụng chắc chắn lỗi |
| `healthy` | `.State.Health.Status` | Probe gần đây đã đạt tiêu chí kiểm tra | Mọi request, endpoint và dependency đều tốt |
| `unhealthy` | `.State.Health.Status` | Đã có đủ lần probe thất bại theo cấu hình | Process chính đã thoát, container đã bị restart |
| Không có health status | Image/container không cấu hình probe | Docker không đánh giá healthcheck | Service khỏe hoặc không khỏe |

`running` và health status **cùng tồn tại**. Có thể gặp `running + starting`, `running + healthy`, `running + unhealthy`. Một container không có healthcheck thường chỉ hiện `Up ...`, không hiện `healthy`; đừng suy ra “không có probe nên mặc định khỏe”.

### 1.2. Quan sát qua Docker CLI

```bash
docker ps
docker ps -a

# Đọc trạng thái vòng đời và tình trạng chạy:
docker inspect <container-name> \
  --format 'Status={{.State.Status}} Running={{.State.Running}} ExitCode={{.State.ExitCode}}'

# Khi container có healthcheck:
docker inspect <container-name> \
  --format '{{if .State.Health}}Health={{.State.Health.Status}}{{else}}Health=not-configured{{end}}'
```

`<container-name>` là placeholder; thay bằng tên/ID thật. Nếu `docker ps` in `Up 25 seconds (unhealthy)`, nghĩa là **container vẫn up** nhưng health probe đang thất bại. Nếu không thấy `(...healthy)` trong cột `STATUS`, có thể image chưa định nghĩa healthcheck, chứ không phải lỗi format.

Một số phiên bản CLI hỗ trợ trường `HealthStatus` trong `docker ps --format`. Tuy nhiên `.State.Health` qua `docker inspect` là cách kiểm tra chi tiết, kể cả dữ liệu log probe nếu được ghi nhận.

## 2. Startup, liveness và readiness trả lời ba câu hỏi khác nhau

Nhiều nền tảng orchestration phân biệt **startup probe**, **liveness probe** và **readiness probe**. Trong Docker Engine thông thường, `HEALTHCHECK` là **một loại probe tổng quát** tạo một health status, nên phải chọn mục tiêu kiểm tra phù hợp với cách hệ thống tiêu thụ kết quả.

| Loại kiểm tra | Câu hỏi nghiệp vụ | Ví dụ | Hành động nếu thất bại (tùy orchestrator/chính sách) |
| --- | --- | --- | --- |
| Startup | Đã hoàn thành giai đoạn khởi động lâu chưa? | Migration/schema/load model/ready flag | Tạm không tính lỗi liveness trong khoảng startup |
| Liveness | Process còn có thể tiến triển, không mắc kẹt? | Event loop phản hồi, worker không deadlock | Có thể restart một instance thật sự không hồi phục |
| Readiness | Có nên **gửi traffic mới** đến instance này? | HTTP `/ready` kiểm tra thành phần thiết yếu | Loại khỏi danh sách nhận traffic đến khi phục hồi |

**Dockerfile `HEALTHCHECK` không tự định nghĩa riêng ba probes trên.** Bạn có thể dùng `/ready` làm health command khi Compose cần chờ dependency. Với Kubernetes hoặc một orchestrator khác, có thể khai báo liveness/readiness/startup probes riêng theo mô hình của nền tảng đó. Đừng đánh đồng Docker healthcheck với các probe của Kubernetes.

### 2.1. `live` không đồng nghĩa `ready`

Giả sử HTTP server đã lắng nghe cổng 8080:

```text
GET /live  → HTTP 200  { "alive": true }
GET /ready → HTTP 503  { "ready": false, "reason": "warming-up" }
```

Server **đang sống** và có khả năng trả HTTP, nhưng nó vẫn từ chối thông báo sẵn sàng. Một API sống nhưng không thể kết nối database quan trọng cũng có thể không ready. Trái lại, một dependency phụ không cần thiết cho mọi request không nhất thiết phải làm toàn bộ service fail readiness: tiêu chí phải gắn với mức độ phục vụ người dùng thực tế.

### 2.2. Vì sao chỉ kiểm tra TCP port chưa đủ?

```text
TCP connect :8080  → thành công
GET /ready         → HTTP 503
POST /payments     → thất bại nếu DB chưa sẵn sàng
```

Port mở chỉ chứng minh kernel/ứng dụng nhận kết nối tại endpoint đó; nó không bảo đảm trạng thái ứng dụng hoặc transaction. Chọn HTTP readiness endpoint hoặc phép kiểm có ý nghĩa hơn cho workload, nhưng tránh làm các request đọc/ghi nặng chỉ để phục vụ mỗi healthcheck.

### 2.3. Vì sao không nên gắn `/live` với mọi dependency?

Nếu `/live` trả lỗi chỉ vì database tạm mất kết nối, một orchestrator có chính sách restart dựa trên liveness có thể restart liên tục **mọi API instances**, làm tăng áp lực lên DB và kéo dài outage. Liveness nên phản ánh **khả năng process tự phục hồi**; readiness có thể đánh dấu “không nhận traffic” khi dependency bắt buộc chưa sẵn sàng. Trong Docker Engine đơn lẻ, người vận hành vẫn cần thiết kế rõ healthcheck sẽ được consumer nào dùng.

### 2.4. Sơ đồ trạng thái trong giai đoạn khởi động

```mermaid
flowchart LR
    C["Container created"] --> R["Process started<br/>State: running"]
    R --> S["Health: starting"]
    S -->|"Probe đạt"| H["Health: healthy"]
    S -->|"Đủ lỗi liên tiếp<br/>ngoài grace period"| U["Health: unhealthy"]
    H -->|"Đủ lỗi liên tiếp"| U
    U -->|"Probe thành công"| H
    R -->|"PID 1 thoát"| E["State: exited/restarting<br/>theo restart policy"]
```

Điều cần nhớ: một probe thành công có thể chuyển health status sang `healthy`; sau một số lần thất bại liên tiếp, có thể chuyển `unhealthy`; **state của container vẫn là `running` trong suốt các lần chuyển health này** nếu PID 1 chưa thoát.

## 3. Dockerfile `HEALTHCHECK`: khai báo phép thử có ý nghĩa

Dockerfile có chỉ thị `HEALTHCHECK` để Docker Engine thực hiện một lệnh thăm dò trong container theo chu kỳ. Lệnh đó kết thúc với exit code:

- **`0`**: phép kiểm thành công.
- **`1`**: phép kiểm thất bại.
- **`2`**: giá trị dành riêng, không nên sử dụng làm exit status chủ động trong healthcheck.

Ví dụ:

```dockerfile
FROM alpine:3.22
RUN apk add --no-cache curl
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 \
  CMD curl --fail --silent --show-error --max-time 2 \
      http://127.0.0.1:8080/ready || exit 1
```

Đây **chỉ là phần minh họa** về healthcheck, chưa có ứng dụng thực sự chạy ở port 8080; cần Dockerfile hoàn chỉnh ở bài lab sau. `curl --fail` trả lỗi cho HTTP 4xx/5xx (không có nghĩa phản ánh mọi loại lỗi HTTP hoặc quá tải). Dùng `--max-time` và `--timeout` giúp một probe bị treo không chiếm tài nguyên vô hạn.

### 3.1. Các tham số và giá trị mặc định

| Tùy chọn | Ý nghĩa | Mặc định theo Dockerfile reference |
| --- | --- | --- |
| `--interval=30s` | Khoảng giữa các lần kiểm tra theo chu kỳ bình thường | `30s` |
| `--timeout=30s` | Thời gian tối đa cho **một lần** chạy probe | `30s` |
| `--retries=3` | Số lần thất bại liên tiếp cần để đánh dấu unhealthy | `3` |
| `--start-period=0s` | Giai đoạn khởi động được bỏ qua các lần thất bại khi tính streak | `0s` |
| `--start-interval=5s` | Chu kỳ chạy probe **trong start period** | `5s` |

Theo Dockerfile reference hiện hành, `--start-interval` yêu cầu **Docker Engine 25.0+**; Compose cũng yêu cầu phiên bản hỗ trợ field tương ứng. Hãy kiểm tra `docker version` và `docker compose version` trước khi dùng trong một pipeline cần chạy trên Engine cũ.

Docker tiến hành probe sau chu kỳ thích hợp kể từ lúc container khởi động/và giữa những lần probe đã hoàn tất; thời điểm không phải đồng hồ thời gian thực tuyệt đối. Với probes chạy gần timeout, tổng thời gian tới trạng thái `unhealthy` có thể dài hơn phép nhân đơn giản `interval × retries`.

### 3.2. `start_period` không phải “đợi xong rồi mới probe”

`start_period` cho phép ứng dụng khởi động mà **các lần probe thất bại chưa bị tính vào ngưỡng `retries`** trong khoảng grace period. Docker vẫn có thể thực hiện probe trong thời gian đó, theo `start_interval` hoặc hành vi của phiên bản hỗ trợ.

Một điểm dễ bỏ sót: **nếu healthcheck thành công ngay trong `start_period`, Docker xem container đã khởi động thành công**; những lần fail tiếp theo có thể được tính vào streak bình thường dù chưa hết toàn bộ grace period. Vì thế đừng viết probe “trả 200 sớm cho có” rồi mong Docker tiếp tục bỏ qua các lần fail phía sau.

```text
Start period 20 giây (ví dụ):

t=0      container running; health: starting
t=5      probe fail → chưa tính (trong grace period)
t=10     probe fail → chưa tính
t=15     probe success → health: healthy, kết thúc giai đoạn bảo vệ logic
t=18...  probe fail → bắt đầu được tính theo quy tắc
```

Các mốc chỉ minh họa trình tự, không cam kết chính xác thời điểm thăm dò của Engine. Muốn đủ thời gian startup, hãy đo thời gian thực tế p95/p99 rồi chọn grace period có biên an toàn, đồng thời không che giấu lỗi vô thời hạn.

### 3.3. `CMD` và `CMD-SHELL`: shell có thực sự tồn tại?

Hai dạng phổ biến:

```dockerfile
# Exec form: gọi executable trực tiếp, không dùng shell expansion.
HEALTHCHECK --interval=30s --timeout=3s \
  CMD ["curl", "--fail", "--silent", "--max-time", "2", "http://127.0.0.1:8080/ready"]

# Shell form: có thể dùng ||, pipes, env expansion nếu shell tồn tại.
HEALTHCHECK --interval=30s --timeout=3s \
  CMD curl --fail --silent http://127.0.0.1:8080/ready || exit 1
```

Với Dockerfile `HEALTHCHECK CMD` dạng shell sẽ chạy qua shell mặc định trong image tương ứng. Với image tối giản như `scratch`/distroless, có thể **không có `/bin/sh`, `curl`, `wget`**, nên một probe kiểu `CMD-SHELL` có thể thất bại dù ứng dụng vẫn chạy tốt. Có thể dùng binary HTTP client nhỏ do image cung cấp, executable check riêng hoặc exec-form probe từ chính runtime/tool phù hợp; đừng cài thêm shell và công cụ lớn chỉ để thăm dò mà không đánh giá image security.

### 3.4. Một image chỉ có một HEALTHCHECK hiệu lực

Dockerfile có thể có nhiều chỉ thị `HEALTHCHECK` trong các stage hay từ base image, nhưng **ở một final image/stage chỉ healthcheck cuối cùng có hiệu lực**. `HEALTHCHECK NONE` vô hiệu hóa healthcheck được kế thừa, nếu có lý do được phê duyệt.

```dockerfile
FROM example/base-with-healthcheck:1.0
HEALTHCHECK NONE
```

Ví dụ là cú pháp minh họa; đừng tắt một probe hữu ích trên production chỉ để tránh cột `unhealthy` trong `docker ps`. Cần sửa đúng phép kiểm hoặc vấn đề mà nó phản ánh.

### 3.5. Những gì healthcheck không tự làm

`HEALTHCHECK` **không tự**:

- Publish cổng ra host.
- Bảo đảm ứng dụng nhận request từ mạng ngoài.
- Tắt/mở đường routing của load balancer trong Docker Engine độc lập.
- Khởi động lại container khi trạng thái chuyển `unhealthy`.
- Sửa dependency/database hoặc thực hiện migration.
- Đảm bảo tất cả endpoint/API/transaction đều thành công.

Nó là **tín hiệu quan sát**; muốn có hành động theo tín hiệu cần thành phần tiêu thụ/điều phối có quy tắc rõ ràng. Hành vi của Docker Compose, Swarm, Kubernetes và external monitoring có thể khác nhau; không suy diễn một cơ chế thành cơ chế khác.

## 4. Docker restart policy không tự chữa `unhealthy`

Docker có các restart policies như `no` (mặc định), `on-failure`, `always`, `unless-stopped`. Chúng chủ yếu liên quan tới **vòng đời tiến trình container**: tiến trình thoát hoặc daemon/container restart theo những quy tắc được cấu hình. Healthcheck là cơ chế kiểm tra **trong khi container chạy**.

| Tình huống | Docker container state | Docker health | Tác động của restart policy trên Docker Engine đơn lẻ |
| --- | --- | --- | --- |
| PID 1 còn chạy; probe trả lỗi đủ `retries` | `running` | `unhealthy` | **Không tự restart** chỉ vì unhealthy |
| PID 1 thoát exit code 1 | `exited`/`restarting` | Không còn health của một tiến trình đang chạy | `on-failure`, `always`, `unless-stopped` có thể restart theo điều kiện |
| PID 1 thoát exit code 0 | `exited`/`restarting` | Không còn ready | `on-failure` thông thường không restart; `always`/`unless-stopped` có thể |
| Container bị operator stop thủ công | `exited` | Không chạy health probes | Chính sách restart có quy tắc riêng cho thao tác stop thủ công |
| HTTP endpoint trả 503, PID 1 vẫn sống | `running` | Có thể `unhealthy` | Không khôi phục app nếu không có hệ thống tiêu thụ health status |

Ví dụ:

```bash
docker run -d --name my-api --restart unless-stopped \
  --health-cmd 'exit 1' \
  --health-interval 5s --health-retries 2 \
  example/my-api:1.0
```

`example/my-api:1.0` là placeholder; đây **không** phải bài lab chạy ngay. Nếu tiến trình chính tiếp tục chạy, healthcheck `exit 1` có thể đánh dấu `unhealthy`, nhưng **restart policy không restart vì healthcheck fail**. Phải dừng probe demo/khắc phục ứng dụng thay vì trông chờ Docker tự lặp.

### 4.1. Tránh vòng restart gây hại

Thỉnh thoảng operator muốn “unhealthy thì kill/restart container”. Giải pháp này có thể hữu ích khi lỗi không thể tự hồi phục, nhưng nguy hiểm nếu áp dụng máy móc: DB đang chậm, DNS gián đoạn hoặc một dịch vụ upstream tạm lỗi có thể khiến mọi application containers bị restart cùng lúc, gây **restart storm**.

Với workload có phụ thuộc ngoài, nên ưu tiên:

- Retry có **exponential backoff + jitter** đối với những lỗi transient được phép retry.
- Giới hạn timeouts, connection pool và số kết nối.
- Phân biệt liveness với readiness để không restart các process vẫn có khả năng hồi phục.
- Giữ trạng thái/transaction data ở storage phù hợp, không mất dữ liệu khi instance restart.
- Nếu dùng orchestrator có chính sách health-based replacement, cấu hình nó có kiểm soát và đo hiệu quả thực tế.

### 4.2. Restart không sửa được sai image/config

Ví dụ ứng dụng bind nhầm `127.0.0.1`, thiếu CA certificate, không được quyền đọc mounted secret hoặc có biến môi trường database URL sai. Restart nhiều lần thường chỉ lặp lại lỗi. Kiểm tra `docker logs`, `docker inspect`, app listener và health logs; sửa cấu hình trong image/Compose rồi recreate theo quy trình versioned.

## 5. Kiểm tra health status bằng `docker inspect`, `docker ps`, `events`

### 5.1. Đọc status và failing streak

```bash
docker ps
docker ps --format 'table {{.Names}}\t{{.State}}\t{{.Status}}'

docker inspect <container> \
  --format 'Process={{.State.Status}} Running={{.State.Running}}'

docker inspect <container> \
  --format '{{if .State.Health}}Health={{.State.Health.Status}} FailingStreak={{.State.Health.FailingStreak}}{{else}}Health=not-configured{{end}}'
```

`FailingStreak` là số lần probe thất bại liên tiếp được Docker theo dõi để quyết định chuyển `unhealthy`; không được hiểu là tổng số lỗi kể từ khi container tạo. Các lần lỗi trong `start_period` có quy tắc tính riêng, và lần thành công có thể đưa health trở lại `healthy`.

### 5.2. Đọc probe history

```bash
docker inspect <container> \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{else}}no healthcheck{{end}}'

# Đọc cấu hình healthcheck đang áp dụng:
docker inspect <container> \
  --format '{{json .Config.Healthcheck}}'
```

`Health.Log` thường gồm `Start`, `End`, `ExitCode`, `Output` cho một số lần probe gần đây; **không phải lịch sử audit đầy đủ vô hạn**. Dockerfile reference mô tả output của probe bị giới hạn độ dài (hiện thường lưu phần đầu tối đa khoảng 4 KB). Không đưa API tokens, connection strings, private headers hoặc full response bodies vào stdout/stderr của health commands, vì thông tin đó có thể được lưu trong Docker inspect và thu thập bởi observability systems.

### 5.3. Health events

Docker phát sinh sự kiện kiểu `health_status` khi health status thay đổi. Có thể theo dõi:

```bash
# Chạy trong terminal riêng, dừng bằng Ctrl+C.
docker events --filter type=container --filter container=<container>
```

Khi container có transitions, sự kiện có thể xuất hiện theo dạng `health_status: healthy` hoặc `health_status: unhealthy`. Không xem stream events là hệ thống lưu lịch sử dài hạn; nếu cần điều tra production, gửi events/metrics/logs tới hệ thống quan sát phù hợp có kiểm soát retention.

### 5.4. `docker logs` và health logs là hai nguồn khác nhau

```bash
# stdout/stderr của tiến trình container:
docker logs --tail 100 <container>

# stdout/stderr của health commands gần đây:
docker inspect <container> \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

Nếu ứng dụng trả 503 ở `/ready`, một số web frameworks có thể log request đó, nhưng **không bảo đảm** mọi health probe sẽ xuất hiện trong `docker logs`. Docker giữ health probe output ở `.State.Health.Log` độc lập với stdout/stderr của process chính. Nếu probe thất bại vì thiếu executable hoặc timeout, nguồn lỗi có thể nằm ở health log mà ứng dụng không biết.

### 5.5. Kiểm tra Healthcheck của image trước khi chạy

```bash
docker image inspect <image:tag> \
  --format '{{json .Config.Healthcheck}}'
```

Điều này giúp biết image có kế thừa healthcheck từ base image hay không. Khi chạy bằng CLI hoặc Compose, runtime settings có thể **ghi đè** healthcheck của image, nên sau khi tạo container hãy inspect **container** trước khi kết luận cấu hình nào đang thực sự áp dụng.

## 6. Bài thực hành: một dịch vụ `running` nhưng chưa `ready`

Bài lab xây **một web server thuần Python standard library**, không cần database, curl trong image hoặc external package. Server mở HTTP socket ngay, luôn trả HTTP 200 cho `/live`, nhưng trả HTTP 503 cho `/ready` trong một khoảng warm-up có cấu hình. Dockerfile dùng `HEALTHCHECK` gọi `/ready`, nhờ vậy có thể quan sát trực tiếp sự khác biệt giữa `running` và `healthy`.

**Điều kiện:** Docker Engine chạy Linux containers; Docker CLI, Buildx/BuildKit phù hợp; có thể pull `python:3.13-alpine`; shell trên host dùng Bash cho ví dụ; cổng host `18081` còn trống. Không dùng daemon production; tên `hc01-app`, `local/hc01-ready:1.0` và thư mục thực hành phải thuộc quyền của bạn.

### 6.1. Kiểm tra môi trường

```bash
docker context show
docker version
docker buildx version
docker ps -a --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
```

Nếu tên `hc01-app`/host port `18081` đã được sử dụng, **không** xóa tiến trình/container của người khác để giải phóng chúng. Dùng tên/port lab khác và cập nhật các lệnh phía dưới nhất quán.

### 6.2. Tạo file `app.py` trong thư mục lab

Tạo thư mục riêng `hc01-lab/` và đặt file `app.py` như sau:

```python
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

STARTED_AT = time.monotonic()
STARTUP_DELAY_SECONDS = float(os.getenv("STARTUP_DELAY_SECONDS", "18"))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        elapsed = time.monotonic() - STARTED_AT
        ready = elapsed >= STARTUP_DELAY_SECONDS

        if self.path == "/live":
            status = 200
            payload = {"alive": True, "uptime_seconds": round(elapsed, 1)}
        elif self.path == "/ready":
            status = 200 if ready else 503
            payload = {
                "ready": ready,
                "uptime_seconds": round(elapsed, 1),
                "reason": "ready" if ready else "warming-up",
            }
        elif self.path == "/":
            status = 200
            payload = {"service": "hc01-demo", "ready": ready}
        else:
            status = 404
            payload = {"error": "not-found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    # Non-privileged container port; listener reachable via container interface.
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(f"Listening on :8080; startup delay={STARTUP_DELAY_SECONDS}s", flush=True)
    server.serve_forever()
```

Ở đây “warm-up” được giả lập bằng `time.monotonic()`; chương trình không ngủ trước khi mở socket. Điều đó giúp biểu diễn chính xác tình huống **listener đã tồn tại và HTTP `/live` trả 200, nhưng readiness chưa đạt**. Trong ứng dụng thật, readiness sẽ kiểm tra trạng thái khởi tạo nghiệp vụ thay vì chỉ đếm giây.

### 6.3. Tạo Dockerfile

Trong cùng thư mục `hc01-lab/`, tạo file `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
WORKDIR /app
COPY app.py /app/app.py

# Không cần chạy root: dùng cổng > 1024 và Python standard library.
USER 10001:10001
EXPOSE 8080/tcp

# Probe HTTP ngay bên trong container, không cần curl trong image.
HEALTHCHECK --interval=3s --timeout=2s --start-period=5s --retries=2 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).read()"]

CMD ["python", "-u", "/app/app.py"]
```

Giải thích lựa chọn:

- `python:3.13-alpine` chứa Python để chạy server và health command; không cần cài `curl` chỉ để làm probe.
- `USER 10001:10001` chạy process không đặc quyền; source có mode đọc thông thường nên Python có thể mở. Không dùng tên account chưa chắc tồn tại.
- `EXPOSE` chỉ mô tả container port, còn host port được publish khi chạy.
- Probe dùng `urllib.request.urlopen`; khi HTTP `/ready` trả **503**, Python phát sinh `HTTPError`, quá trình `python -c` thoát non-zero. Khi trả 200, câu lệnh kết thúc thành công.
- `--timeout=2s` ở Docker và `timeout=1` ở HTTP client giới hạn probe bị treo.
- `--start-period=5s` ngắn hơn warm-up 18 giây để người học **có cơ hội thấy `unhealthy` dù container vẫn chạy**, trước khi probe chuyển sang `healthy`. Thời điểm chuyển trạng thái không được bảo đảm chính xác vì có lịch thực thi probes.

Không đưa biến `STARTUP_DELAY_SECONDS` vào `HEALTHCHECK`; cùng một image có thể khởi chạy với các thời gian warm-up khác nhau bằng environment variable runtime.

### 6.4. Build image một lần

Từ thư mục cha của `hc01-lab/`:

```bash
docker build -t local/hc01-ready:1.0 ./hc01-lab
docker image inspect local/hc01-ready:1.0 \
  --format '{{json .Config.Healthcheck}}'
```

Docker CLI cần kết nối đúng Engine và builder có thể xuất image vào Docker image store. Với `docker-container` Buildx driver, nếu dùng `docker buildx build` thay `docker build`, có thể cần `--load` cho build đơn nền tảng:

```bash
docker buildx build --load -t local/hc01-ready:1.0 ./hc01-lab
```

Không cần chạy **cả hai** cách build, chọn một theo môi trường. Kiểm tra `docker image inspect` trước khi tới bước tiếp theo; một build chỉ nằm trong BuildKit cache chưa chắc có image trong local image store.

### 6.5. Chạy container và publish loopback port

```bash
docker run -d --name hc01-app \
  --publish 127.0.0.1:18081:8080 \
  --env STARTUP_DELAY_SECONDS=18 \
  local/hc01-ready:1.0

docker ps --filter name=hc01-app
docker port hc01-app
```

Chúng ta **không** publish `0.0.0.0:18081` vì lab chỉ cần host-local HTTP test. Bảo mật thực tế của loopback còn phụ thuộc Docker Engine/host networking; không dùng bài lab làm dịch vụ production.

### 6.6. So sánh hai endpoint ngay sau khi start

Thực hiện sớm sau lệnh `docker run` để có cơ hội quan sát warm-up:

```bash
# Cả hai request đều tới đúng host endpoint.
curl -i --max-time 3 http://127.0.0.1:18081/live
curl -i --max-time 3 http://127.0.0.1:18081/ready

docker ps --filter name=hc01-app
docker inspect hc01-app \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}} Streak={{.State.Health.FailingStreak}}'
```

Kỳ vọng `/live` trả HTTP 200 và `/ready` **ban đầu trả 503**, trong khi container vẫn `running`. Trạng thái `.State.Health.Status` có thể là `starting` hoặc `unhealthy` tùy thời điểm chạy lệnh. Nếu người học gõ lệnh chậm hơn warm-up, `/ready` đã trả 200/`healthy`; có thể recreate container demo để quan sát lại mà không đổi Dockerfile.

### 6.7. Đọc health logs và kiểm tra khi đã warm-up

```bash
docker inspect hc01-app \
  --format '{{json .State.Health.Log}}'

docker logs --tail 50 hc01-app

# Chạy sau khi đủ thời gian warm-up hoặc quan sát tới khi ready.
curl -i --max-time 3 http://127.0.0.1:18081/ready
docker inspect hc01-app \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}}'
```

Sau khi thời gian thực tế vượt `STARTUP_DELAY_SECONDS=18`, `/ready` trả HTTP 200; probe tiếp theo thành công và health status trở về `healthy` ngay cả khi trước đó đã là `unhealthy`. **Chú ý:** HTTP 200 từ `curl` ngay lúc đó không đảm bảo Docker health status đã kịp cập nhật; cần đợi tới chu kỳ healthcheck kế tiếp.

### 6.8. Ghi nhận trạng thái theo thời gian

Nếu dùng Bash, có thể quan sát nhiều lần:

```bash
for i in 1 2 3 4 5 6; do
  docker inspect hc01-app \
    --format 'Process={{.State.Status}} Health={{.State.Health.Status}} Streak={{.State.Health.FailingStreak}}'
  sleep 3
done
```

Thời điểm quan sát tùy hiệu năng host; kết quả có thể bỏ qua một trạng thái ngắn, ví dụ không kịp thấy `unhealthy` nếu các lần check đã phục hồi. Quan trọng là nhận biết **`Process=running` không bắt buộc trùng với `Health=healthy`**. Khi cần biểu đồ dài hạn, nên dùng monitoring thay vì loop shell sản xuất.

### 6.9. Kiểm tra một probe giả lỗi khi ứng dụng vẫn sẵn sàng

Để thấy health command độc lập với app, tạo một **container lab thứ hai** từ cùng image, không publish host port để tránh xung đột:

```bash
docker run -d --name hc01-badcheck \
  --restart unless-stopped \
  --env STARTUP_DELAY_SECONDS=0 \
  --health-cmd 'exit 1' \
  --health-interval 3s \
  --health-retries 2 \
  --health-start-period 0s \
  local/hc01-ready:1.0

docker inspect hc01-badcheck \
  --format '{{json .Config.Healthcheck}}'
```

Ở đây Docker CLI **override** probe trong image bằng một command cố tình trả lỗi. Sau những lần thất bại theo lịch, Docker có thể hiển thị:

```text
State.Status = running
State.Health.Status = unhealthy
```

Nhưng server Python vẫn chạy; nếu muốn kiểm tra app, dùng:

```bash
# /ready có thể trả 200 vì STARTUP_DELAY_SECONDS=0,
# nhưng health command 'exit 1' vẫn khiến health=unhealthy.
docker exec hc01-badcheck python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).status)"

docker inspect hc01-badcheck \
  --format 'Process={{.State.Status}} Health={{.State.Health.Status}} RestartCount={{.RestartCount}}'
```

Kết quả mong đợi: HTTP 200 từ `/ready` nhưng `Health=unhealthy` khi `exit 1` đã fail đủ lần; `RestartCount` không tự tăng **chỉ** vì healthcheck lỗi. Đây là ví dụ **false negative**: probe viết sai có thể báo lỗi dù dịch vụ đang phục vụ.

Nếu chưa đủ thời gian để health chuyển, hãy kiểm tra `.State.Health.Log` và chờ một vài chu kỳ. Trước khi kết thúc lab, xóa đúng container của chính mình:

```bash
docker rm -f hc01-badcheck
```

### 6.10. Dọn lab chính

Sau khi đã thu thập trạng thái và logs:

```bash
docker ps -a --filter name=hc01

# Chỉ khi xác nhận đúng container lab do bạn tạo:
docker rm -f hc01-app

# Chỉ khi không còn container/Compose service dùng image này:
docker image rm local/hc01-ready:1.0
```

**Nếu muốn làm tiếp bài Compose ở mục 7, giữ lại image `local/hc01-ready:1.0` tới sau khi hoàn tất Compose.** Không xóa các container/image cùng tên đã có từ trước. Không dùng `docker system prune`/`docker volume prune` chỉ để dọn bài.

## 7. Compose: dependency `running` khác với dependency `healthy`

Một lỗi rất thường gặp khi chạy nhiều service:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - database
  database:
    image: example/db:1.0
```

Ví dụ topology, không phải stack deploy được nguyên văn. `depends_on` dạng danh sách (short syntax) yêu cầu Compose **khởi động dependency theo thứ tự**, nhưng **không chờ database sẵn sàng xử lý query** chỉ từ việc container chuyển sang running. Database có thể cần thời gian initialize data directory, replay WAL, migrate schema hoặc chờ leader election.

### 7.1. Dùng `condition: service_healthy`

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy

  database:
    image: example/db:1.0
    healthcheck:
      test: ["CMD-SHELL", "db-health-command --ready || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 20s
```

`db-health-command` là **placeholder**, phải thay bằng lệnh kiểm tra phù hợp với database và **đã có trong image database**. Theo Docker Docs, Compose đợi dependency có điều kiện `service_healthy` báo healthy trước khi tạo/khởi động dependent service. Điều này giải quyết **startup ordering**, không biến một database bất ổn thành sẵn sàng mãi mãi.

Nếu dependency chuyển `unhealthy` **sau khi API đã khởi chạy**, Docker Compose không mặc nhiên tạm dừng API, tháo network hoặc tự restart mọi dependent services chỉ vì trạng thái health thay đổi. API vẫn cần retry, handle connection losses và có readiness riêng.

### 7.2. Các điều kiện khác của `depends_on`

| Điều kiện | Khi nào dependency được xem đủ điều kiện? | Phù hợp với |
| --- | --- | --- |
| `service_started` | Dependency đã được start theo semantics Compose | Service ít ràng buộc readiness, hoặc tự retry |
| `service_healthy` | Dependency healthcheck báo `healthy` | API phụ thuộc database/cache cần chờ sẵn sàng ban đầu |
| `service_completed_successfully` | Một dependency kiểu one-shot đã hoàn thành thành công | Migration/init job bắt buộc chạy xong |

Không nhầm một **migration job kết thúc 0** với một dịch vụ chạy mãi và báo `healthy`: chúng có semantics khác nhau. Với `service_completed_successfully`, dependency có thể đã **exited thành công** và đó chính là điều kiện mong muốn.

### 7.3. Bài Compose runnable dùng lại image lab

Khi image `local/hc01-ready:1.0` còn tồn tại, tạo file `compose.yaml` trong **thư mục thực hành riêng** (không đặt vào production Compose project):

```yaml
services:
  dependency:
    image: local/hc01-ready:1.0
    environment:
      STARTUP_DELAY_SECONDS: "12"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=1).read()"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 15s

  consumer:
    image: local/hc01-ready:1.0
    environment:
      STARTUP_DELAY_SECONDS: "0"
    depends_on:
      dependency:
        condition: service_healthy
    ports:
      - "127.0.0.1:18082:8080"
```

Hai service ở đây là **mock HTTP servers**, không phải một consumer thực sự gọi database. `dependency` có warm-up, còn `consumer` dùng image tương tự để minh họa **được Compose start sau khi dependency healthy**; bài không chứng minh logic truy vấn dữ liệu thật.

Chạy khi port 18082 chưa bị chiếm:

```bash
docker compose config
docker compose up -d --wait --wait-timeout 90
docker compose ps
docker compose logs --timestamps dependency consumer

curl --max-time 3 -i http://127.0.0.1:18082/ready
```

`docker compose up --wait` (trên Compose versions có hỗ trợ) đợi các services ở trạng thái **running hoặc healthy**, với các service có healthcheck được đánh giá theo health status. Nó **không thay thế một phép kiểm end-to-end** toàn bộ nghiệp vụ. `--wait-timeout 90` là giới hạn đợi cho lệnh demo; trong thực tế chọn theo startup budget và CI timeout phù hợp.

Nhờ `depends_on: condition: service_healthy`, Compose đợi `dependency` đạt điều kiện trước khi khởi động `consumer`. Khi quan sát logs/timestamps, độ trễ khởi động phụ thuộc scheduler; không kỳ vọng đúng 12 giây tuyệt đối.

Nếu chạy `docker compose up -d` **không có** `--wait`, quá trình Compose vẫn phải thỏa dependency condition khi khởi tạo services theo file, nhưng việc lệnh trả về không thay thế quan sát readiness của toàn project. Sử dụng `--wait` và một phép thử ứng dụng rõ ràng khi pipeline cần một cổng hoàn thành startup.

### 7.4. Dọn đúng project Compose demo

```bash
# Chạy trong chính thư mục chứa file compose.yaml lab:
docker compose ps
docker compose down

# Chỉ sau khi đã dừng các container lab khác:
docker image rm local/hc01-ready:1.0
```

Không dùng `docker compose down -v` một cách mặc định nếu project thật có volumes dữ liệu. Ở ví dụ này không khai báo volume, nhưng thói quen dọn đúng scope vẫn quan trọng. Nếu Compose project dùng tên do hệ thống cấp hoặc bạn đang ở sai thư mục, `down` có thể tác động stack khác; xác minh `docker compose config` và `ps` trước.

### 7.5. `depends_on.restart: true` không phải auto-restart khi unhealthy

Trong Compose long syntax, một số phiên bản có tùy chọn:

```yaml
depends_on:
  database:
    condition: service_healthy
    restart: true
```

`restart: true` ở **bên trong `depends_on`** liên quan việc dependent service được khởi động lại sau một thao tác cập nhật/restart dependency **do Compose quản lý rõ ràng**. Nó **không** có nghĩa rằng nếu database nhận `Health=unhealthy` thì Docker tự restart API. Cũng không nhầm với `services.<service>.restart: unless-stopped`, là container restart policy khi tiến trình thoát.

## 8. Thiết kế readiness endpoint phản ánh khả năng phục vụ

Một endpoint health lý tưởng trả lời câu hỏi **“instance này có nên nhận thêm request không?”** mà không tự làm hệ thống quá tải. Với API, tiêu chí có thể gồm server đã warm-up, route handler đã đăng ký, kết nối tối thiểu tới dependency bắt buộc đã được thiết lập hoặc các tác vụ init có trạng thái hoàn thành.

### 8.1. Ma trận điều kiện

| Điều kiện | `/live` thường nên thế nào? | `/ready` thường nên thế nào? | Vì sao? |
| --- | --- | --- | --- |
| Process chạy, đang load cache thiết yếu | 200 nếu event loop phục vụ được | 503 | Không nhận traffic trước khi sẵn sàng |
| DB bắt buộc chưa reachable | Có thể 200 nếu API vẫn có thể retry | 503 nếu mọi request cần DB | Tránh gửi request sẽ thất bại hàng loạt |
| Hệ thống email phụ trợ tạm lỗi | Có thể 200 | Tùy endpoint nghiệp vụ, có thể vẫn 200 | Không khóa toàn bộ API nếu email không bắt buộc |
| Process event loop deadlock hoàn toàn | Có thể timeout | Có thể timeout | Nếu không tiến triển, cần điều tra/restart có kiểm soát |
| App đã phục vụ tốt nhưng probe script bị lỗi | App vẫn có thể tốt | Healthcheck sai trả non-zero | **False negative** do phép thử |
| TCP port mở nhưng migration chưa xong | Có thể 200 | 503 | **False positive** nếu chỉ dùng TCP connect |

Không có bộ quy tắc universal cho tất cả ứng dụng. Ví dụ một API cung cấp endpoint public không phụ thuộc DB có thể vẫn phục vụ phần lớn traffic khi DB xuống; readiness nên phản ánh yêu cầu về **SLA và đường xử lý thực sự**. Với database, `pg_isready` chứng minh server đang chấp nhận kết nối ở mức giao thức, nhưng không chứng minh schema đúng hoặc mọi truy vấn nghiệp vụ sẽ thành công.

### 8.2. Phân biệt kiểm tra “nội bộ” và “từ bên ngoài”

Docker healthcheck chạy **bên trong container**:

```text
Healthcheck: http://127.0.0.1:8080/ready
           ↳ chỉ kiểm chứng local listener + app readiness logic
```

Một client từ ngoài mạng có thể đi qua nhiều lớp:

```text
Client → DNS → load balancer → firewall → host published port
       → Docker network → application listener → response
```

**Healthcheck local trả 200 không chứng minh được đường ingress toàn hệ thống.** Vì thế deployment verification nên có synthetic request từ đúng mạng của consumer hoặc qua proxy/LB được sử dụng thật. Ngược lại, một hệ thống ingress còn tốt nhưng local readiness fail cần kiểm tra app/probe, không tự quy lỗi cho network.

### 8.3. Không để healthcheck làm hỏng hệ thống

Một probe chạy mỗi 1 giây và thực hiện một truy vấn nặng trên cơ sở dữ liệu có thể tạo gánh tải lớn khi có hàng trăm container. Nếu có 200 replicas, chu kỳ 1 giây và mỗi probe gọi DB, tổng tải có thể lên tới khoảng 200 phép kiểm DB/giây trước khi tính retry, fan-out hay lỗi.

Thiết kế tốt thường:

- Kiểm tra **rẻ**, deterministic và có timeout ngắn hơn chu kỳ.
- Tránh ghi dữ liệu nghiệp vụ, chạy migration hoặc thao tác có side effects.
- Tránh gọi endpoint healthcheck lại phát sinh nhiều downstream calls không cần thiết.
- Cân nhắc cache một readiness summary nội bộ đã được app cập nhật, thay vì query trực tiếp mọi dependency mỗi lần.
- Đặt interval/start-period phù hợp với thời gian startup và chi phí probe.
- Đo số lần false positive/false negative khi rollout mới.

### 8.4. Chỉ dùng trạng thái nào thực sự có người tiêu thụ

Nếu một container chạy đơn độc và không có hệ thống nào dùng `.State.Health.Status`, một healthcheck vẫn có ích cho **quan sát và cảnh báo**. Nhưng nếu mục tiêu là “không đưa request đến instance chưa ready”, phải có router/load balancer/orchestrator sử dụng tín hiệu readiness hoặc một cơ chế routing tương đương.

Ví dụ cấu hình một reverse proxy tĩnh tới hostname vẫn có thể chuyển tiếp traffic tới backend `unhealthy` nếu proxy không hề biết/không dùng health status của Docker. Đừng viết tài liệu vận hành rằng **“đã có `HEALTHCHECK`, load balancer tự bỏ instance lỗi”** khi chưa xác minh tích hợp cụ thể.

## 9. Startup chậm và vòng phụ thuộc: vì sao `sleep` không đủ?

### 9.1. Câu lệnh đợi cố định có hai cách thất bại

Ví dụ:

```bash
sleep 10
exec /app/server
```

Nếu DB mất 20 giây để sẵn sàng, API vẫn khởi động quá sớm sau 10 giây. Nếu DB chỉ mất 1 giây, `sleep 10` lãng phí 9 giây ở mỗi lần deploy. Mốc startup thay đổi theo CPU, disk IO, cache, network, ảnh hưởng tài nguyên và tình trạng load thực tế.

Một cách phù hợp hơn là **thử điều kiện thật** với deadline rõ ràng, ví dụ khi một app cần chờ TCP/HTTP readiness của dependency:

```sh
# Pseudocode shell: minh họa logic; lệnh check-ready cần tồn tại thực.
deadline_seconds=60
while ! check-ready dependency:8080; do
  # Kiểm tra timeout/deadline để không chờ mãi.
  # Có thể dùng bounded exponential backoff và jitter.
  sleep 2
done
exec /app/server
```

Đây **không phải script chạy nguyên văn**, vì `check-ready` là placeholder và chưa thực thi deadline. Trong ứng dụng thật, ưu tiên retry của thư viện DB/HTTP client hoặc công cụ wait được kiểm toán, có retry budget và failure modes rõ ràng. Nếu dependency có thể mất sau startup, **reconnect/retry lúc runtime** cũng cần được thiết kế.

### 9.2. Một rào chắn startup không đảm bảo ổn định vĩnh viễn

Ngay sau khi Compose thấy database `healthy` và khởi động API, database vẫn có thể restart, failover hoặc bị network partition. Vì thế:

- `depends_on: service_healthy` giúp loại bớt race condition **ban đầu**.
- API cần xử lý mất kết nối khi chạy, quản lý pool/retry/timeouts, không crash vô hạn chỉ vì một lỗi transient.
- Healthcheck có thể chuyển từ `healthy` sang `unhealthy` khi phụ thuộc tạm lỗi.
- Hệ thống điều phối/monitoring cần quy tắc loại traffic hoặc thay instance nếu phù hợp.

### 9.3. Migration hoặc init job là một loại dependency khác

Nếu ứng dụng cần chạy database migration **một lần**, cấu hình một job kết thúc exit code 0 và dùng `service_completed_successfully` phù hợp hơn việc biến migration thành process chạy mãi rồi báo healthy.

```yaml
services:
  migration:
    image: example/migrator:1.0
    command: ["./migrate"]

  api:
    image: example/api:1.0
    depends_on:
      migration:
        condition: service_completed_successfully
```

Các image/lệnh chỉ minh họa. Trên production, migration còn cần tính idempotency, transaction/rollback, kiểm soát concurrency và schema compatibility khi rolling deploy. Compose startup ordering không đảm bảo migration của nhiều project/host không chạy đồng thời.

### 9.4. Không dùng healthcheck để xử lý graceful shutdown

Khởi động sẵn sàng và dừng an toàn là hai vấn đề khác nhau. Khi deploy phiên bản mới, một instance cũ có thể cần **ngừng nhận request mới, hoàn thành request đang xử lý rồi mới exit**. Docker cung cấp stop signal và thời gian chờ; orchestrator/load balancer có thể có drain logic riêng.

Một healthcheck đạt 200 không chứng minh SIGTERM được xử lý đúng. Trong chương Docker lifecycle, cần kiểm tra `ENTRYPOINT` exec form, PID 1, `stop_grace_period`/`--stop-timeout` và ứng dụng xử lý signal. Không nhầm readiness lúc startup với quá trình termination/draining.

## 10. Hiệu năng và bảo mật của healthcheck

### 10.1. Mỗi lần probe là một workload thật

Docker thực thi health command theo chu kỳ trong container. Nếu lệnh cần khởi tạo một JVM, import nhiều modules Python hoặc thực hiện nhiều network calls, bản thân probe có thể tiêu tốn CPU/RAM đáng kể, đặc biệt khi đặt `interval` quá ngắn. Cần đo ảnh hưởng của healthcheck trong cùng môi trường có resource limits.

| Thiết lập | Nguy cơ | Cách chọn có căn cứ |
| --- | --- | --- |
| Interval quá ngắn | Quá nhiều probes, tốn tài nguyên | Chọn theo phát hiện lỗi mục tiêu và budget |
| Timeout quá ngắn | False negative khi host quá tải | Đo latency p95/p99 của endpoint |
| Timeout quá dài | Một probe treo lâu, phát hiện chậm | Dùng client timeout và Docker timeout |
| Retries quá ít | Chuyển unhealthy khi mạng rung ngắn | Chọn theo tần suất lỗi transient và SLO |
| Retries quá nhiều | Phát hiện lỗi muộn | Đo MTTR / phát hiện thực tế |
| Start period quá ngắn | Báo unhealthy trong warm-up bình thường | Đo thời gian startup thực tế |
| Start period quá dài | Che lỗi khởi động kéo dài | Đặt budget có giới hạn và monitor startup |
| Probe nặng | Làm tình trạng ứng dụng xấu hơn | Dùng endpoint nhẹ và cache readiness summary |

**Một phép tính minh họa:** Với `interval=10s` và `retries=3`, thường cần khoảng ba lần probe lỗi liên tiếp ngoài giai đoạn startup để chuyển unhealthy. Nhưng không thể lấy `30s` làm giới hạn phát hiện chính xác: lần probe đầu, thời gian chạy, start interval, grace period, scheduler và lần thành công trước đó đều ảnh hưởng timeline.

### 10.2. Không truyền secret vào lệnh kiểm tra

Tránh:

```dockerfile
# ANTI-PATTERN, chỉ để phân tích — không dùng token thật.
HEALTHCHECK CMD curl -H "Authorization: Bearer my-secret-token" \
  http://127.0.0.1:8080/ready
```

Giá trị secret trong Dockerfile/image metadata, command line của process hoặc health logs có thể lộ. Cũng không in nội dung của secret/config, HTTP headers chứa token hoặc connection strings ra stdout/stderr. Nếu readiness cần xác minh dependency private, thiết kế endpoint nội bộ chỉ trả **trạng thái tổng hợp tối thiểu**, còn xác thực dependency được quản lý trong ứng dụng/secret store theo quyền hạn cụ thể.

Không mở một **debug endpoint** có khả năng tiết lộ database URL/password để biến nó thành healthcheck. Một endpoint `/ready` lý tưởng trả 200/503 kèm dữ liệu không nhạy cảm, không đưa chi tiết hạ tầng nội bộ ra cổng public trừ khi cần và có cơ chế bảo vệ.

### 10.3. Health endpoint nên được cô lập hợp lý

Một healthcheck trong container gọi `127.0.0.1` giúp tránh phải publish thêm cổng ra host. Nếu readiness được load balancer bên ngoài gọi, cần một con đường ingress được phê duyệt hoặc proxy nội bộ với policy phù hợp. Không suy diễn một HTTP endpoint public trở thành an toàn chỉ vì tên nó là `/health`.

Nếu container chạy `USER` non-root, health command cũng phải có executable, permission, CA certificates và các quyền cần thiết theo user đó. **Không chạy healthcheck bằng root** hoặc mount Docker socket chỉ để thực hiện một phép kiểm HTTP đơn giản.

### 10.4. Probe trả về trạng thái nên ổn định và idempotent

- Không thực hiện write transaction quan trọng trong probe.
- Tránh tự động đổi schema/migrate dữ liệu khi healthcheck chạy.
- Dùng `GET` hoặc cơ chế truy vấn nhẹ không làm thay đổi trạng thái, theo mục tiêu kiểm tra.
- Định nghĩa mức lỗi ứng dụng muốn báo: dependency timeout, không có kết nối mới, heap quá tải, queue tắc nghẽn hay startup chưa hoàn tất.
- Kiểm tra failure modes khi nhận SIGTERM, khi process bị OOMKilled hoặc khi dependency phục hồi.

Đối với các dịch vụ có dữ liệu nhạy cảm, cần đánh giá trade-off giữa khả năng kiểm tra nghiệp vụ đủ sâu và nguy cơ làm lộ thông tin/áp lực tải.

## 11. Bảng xử lý lỗi: container `Up` nhưng dịch vụ chưa usable

Một health status bất thường có thể là **sự cố ứng dụng thật**, **sự cố dependency**, **sai lệnh probe**, **khác biệt môi trường** hoặc **timeout do tài nguyên**. Hãy đọc logs và thử yêu cầu từ đúng namespace trước khi tăng quyền hoặc restart hàng loạt.

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra phù hợp |
| --- | --- | --- |
| Container `Up`, chưa có `healthy`/`unhealthy` | Image không có HEALTHCHECK | `docker inspect ... .Config.Healthcheck`, xác định consumer có cần health không |
| `starting` rất lâu | Startup chậm; start_period lớn; probe chưa đạt; scheduler bị nghẽn | `.State.Health.Log`, app startup logs, metrics |
| `unhealthy` nhưng `/ready` trả 200 khi gọi sau đó | Health status cập nhật theo chu kỳ; probe khác đường/giao thức; probe lỗi | Xem từng `ExitCode`/`Output`/timestamp |
| `/live` trả 200, `/ready` trả 503 | App sống nhưng chưa sẵn sàng hoặc dependency thiết yếu chưa đạt | Startup logs, trạng thái init, DB/network |
| `exec: "curl": executable file not found` | Image tối giản không có curl | Đổi probe sang executable có sẵn; dùng exec form phù hợp |
| `sh: not found` hoặc exit code 127 | CMD-SHELL yêu cầu shell nhưng image không có | Dùng exec form; kiểm tra base image |
| Probe trả exit 0 nhưng API thực tế lỗi | Probe quá nông, chỉ kiểm tra port/liveness | Định nghĩa readiness criterion có ý nghĩa |
| Probe liên tục 503 dù app khỏe | Endpoint health bị bảo vệ sai hoặc app logic probe lỗi | Thử endpoint từ container và xem app logs, auth policy |
| Health chuyển `healthy`/`unhealthy` liên tục | Phụ thuộc flapping, timeout quá ngắn, load quá cao | Metrics/latency, logs, điều chỉnh có căn cứ |
| `docker run` thành công nhưng `curl localhost` thất bại | Cổng chưa publish, sai host port, listener bind loopback container, firewall | `docker port`, `.NetworkSettings.Ports`, app listener |
| Compose short `depends_on` nhưng API lỗi DB lúc start | Chỉ chờ container DB start, chưa ready | `service_healthy` + probe DB + retry trong API |
| `depends_on: service_healthy` chờ mãi hoặc timeout | Dependency không bao giờ healthy; probe thiếu tool; migration treo | `docker compose ps`, `inspect Health.Log`, logs dependency |
| DB khỏe ban đầu, API mất DB khi chạy | Dependency fail sau startup; không có runtime reconnect | Connection pool, retry/backoff và readiness runtime |
| `--restart always` nhưng unhealthy vẫn không restart | Restart policy phản ứng với process exit, không health fail | `.State.Status`, `RestartCount`, health logs |
| Container liên tục `Restarting` | PID 1 crash/exit, OOM hoặc config không hợp lệ | `.State.ExitCode`, `.State.OOMKilled`, `docker logs` |
| Healthcheck chạy nhưng ứng dụng không có quyền đọc secret | UID/GID/ACL, mount ro/rw, user namespaces khác | `docker inspect .Mounts`, runtime user và file permissions |
| Chỉ production `unhealthy`, dev khỏe | CPU/memory pressure, network, dependency latency, volume IO | `docker stats`, host metrics, timeout logs |
| `docker events` không thấy health update | Chưa có transition mới, filter/time window khác, no healthcheck | `inspect`, kiểm tra từ lúc theo dõi; đừng xem event stream là lịch sử vô hạn |

### 11.1. Các lệnh kiểm tra tối thiểu

```bash
# 1. Xác nhận đúng Docker daemon.
docker context show
docker version

# 2. Kiểm tra container lifecycle và health.
docker ps -a
docker inspect <container> \
  --format 'Status={{.State.Status}} ExitCode={{.State.ExitCode}} OOM={{.State.OOMKilled}} RestartCount={{.RestartCount}}'
docker inspect <container> \
  --format '{{if .State.Health}}{{json .State.Health}}{{else}}healthcheck-not-configured{{end}}'

# 3. Xem lệnh probe thực tế và logs ứng dụng.
docker inspect <container> --format '{{json .Config.Healthcheck}}'
docker logs --tail 100 <container>

# 4. Kiểm tra port và network khi API không reachable.
docker port <container>
docker inspect <container> --format '{{json .NetworkSettings.Networks}}'
```

`<container>` là placeholder; thay bằng container ID/tên thật. Output `inspect` có thể chứa environment variables, mount locations hoặc health output nhạy cảm. Chỉ công bố những trường cần thiết đã được **loại bỏ secrets**.

### 11.2. Khi cần kiểm tra từ trong namespace

Một `HEALTHCHECK` tới `127.0.0.1` được thực hiện bên trong container. Để tái hiện, dùng lệnh có sẵn trong image và đúng credentials:

```bash
# Chỉ khi image có Python và HTTP endpoint như hc01-lab:
docker exec hc01-app python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/live', timeout=2).status)"
```

Nếu chỉ có image distroless hoặc `scratch` không có shell/Python, sử dụng image debug/stage kiểm thử có công cụ theo chính sách; không sửa trực tiếp production container hoặc bật privileged mode để cài phần mềm quan sát. Nếu ứng dụng chạy trên Unix socket hoặc không có HTTP API, xây probe phù hợp với loại giao thức đó.

### 11.3. Khi `State.Status=running` nhưng HTTP request timeout

Một vài giả thuyết:

- Event loop/process deadlock hoặc thread pool bị chiếm hết.
- Startup chưa hoàn tất, route handler chưa sẵn sàng.
- Listener chỉ bind `127.0.0.1` trong container, không nhận request qua bridge.
- API chờ DB/DNS hoặc secret mount, không có timeout.
- Host firewall, port publishing, Compose network chưa đúng.
- CPU quota/OOM/memory pressure hoặc filesystem/network I/O gây timeout.

Phân biệt:

1. HTTP từ **trong container** tới `/live`, `/ready`.
2. HTTP từ **container client cùng network** tới container service name và container port.
3. HTTP từ **host** tới published host port.
4. HTTP từ **client bên ngoài** nếu có ingress cần kiểm chứng.

Nếu trong container đã lỗi, ưu tiên app/process/probe. Nếu trong container tốt nhưng same-network fail, kiểm tra bind address/network; nếu same-network tốt nhưng host fail, kiểm tra port publishing/firewall. **Một `healthy` trong Docker inspect không thay thế các phép thử ngoài container.**

### 11.4. Một sơ đồ điều tra

```mermaid
flowchart TD
    A["Ứng dụng chưa phục vụ được request"] --> B["docker inspect: State.Status, Health"]
    B --> C{"Tiến trình chính<br/>còn chạy?"}
    C -- "Không" --> D["ExitCode/OOM/logs/restart policy"]
    C -- "Có" --> E{"Có Healthcheck?"}
    E -- "Không" --> F["Thiết kế probe phù hợp<br/>với ứng dụng/consumer"]
    E -- "Có" --> G["Health.Log: exit code, timeout, output"]
    G --> H{"Probe thực thi<br/>được không?"}
    H -- "Không" --> I["Sửa binary/shell/quyền<br/>hoặc timeout"]
    H -- "Có" --> J{"Probe đạt tiêu chí<br/>ready thực tế?"}
    J -- "Không" --> K["App init, DB, migrations,<br/>network, resource pressure"]
    J -- "Có" --> L["Thử request từ host/peer<br/>và kiểm tra routing/port"]
    D --> M["Sửa nguyên nhân, build/recreate,<br/>đo lại startup/readiness"]
    F --> M
    I --> M
    K --> M
    L --> M
```

Các bước cuối đều cần **kiểm thử lại**; không đánh dấu “đã sửa” chỉ vì một restart tạm thời đưa container về `starting`.

## 12. Checklist triển khai: từ image đến traffic thật

| Bước | Bằng chứng mong muốn | Lưu ý |
| --- | --- | --- |
| Kiểm tra image | `docker image inspect` có probe hợp lệ nếu cần | Không yêu cầu curl/shell khi image không có |
| Build/run | `docker version`, image/tag/digest đúng | Build thành công chưa có nghĩa ready |
| Process state | `.State.Status=running` | Chỉ chứng minh tiến trình còn chạy |
| Probe command | `.Config.Healthcheck` khớp ứng dụng | Kiểm tra shell/exec-form và đường dẫn |
| Startup window | `start_period`, `start_interval`, retries phù hợp | Không che lỗi mãi bằng grace period |
| Health status | `.State.Health.Status=healthy` khi đủ điều kiện | Ghi timestamp, failing streak, probe logs |
| Internal readiness | HTTP/TCP request trong container/peer network thành công | Phân biệt live và ready |
| Dependency ordering | Compose `depends_on: service_healthy` nếu cần | Còn phải handle runtime failures |
| External ingress | Synthetic request từ client/proxy đúng network | Local health không chứng minh published port |
| Restart policy | `unless-stopped`/`on-failure` theo chiến lược process | Không auto restart khi chỉ unhealthy |
| Monitoring | Alert/SLO theo health changes và business metrics | Healthcheck không thay thế metrics |
| Resource protection | CPU/memory/timeouts/backoff phù hợp | Probe quá nặng có thể làm hại app |
| Security | Không in secret trong health output, không publish debug endpoint | Kiểm tra UID/GID, credentials |
| Rollback | Biết quay lại image/config/probe trước | Giảm nguy cơ rollout xấu |

### 12.1. Đặt ngân sách thời gian khởi động

Trong CI/CD, nên ghi:

- Startup budget: ứng dụng được phép warm-up bao lâu trong điều kiện bình thường?
- Readiness threshold: khi nào có thể nhận traffic đầu tiên?
- Grace period/retries phù hợp với startup distribution và ngưỡng phát hiện lỗi.
- Thời hạn pipeline chờ `docker compose up --wait` hoặc health condition.
- Khi chờ quá hạn: dừng release, giữ logs/bằng chứng và rollback hoặc điều tra; không lặp vô hạn.

Đừng đặt `start_period=10m` chỉ để mọi deployment “đỡ unhealthy” nếu phần lớn service phải sẵn sàng trong vài giây. Một lỗi cấu hình cần được phát hiện sớm chứ không được che bằng cửa sổ chờ quá lớn.

### 12.2. Dữ liệu startup trong logs và metrics

Một vài metrics có ích: thời gian từ `container start` tới lần `/ready` thành công đầu tiên, số transitions `healthy↔unhealthy`, probe latency, tỷ lệ HTTP 503/5xx, dependency error rate và container restarts/OOM. Khi có nhiều replicas, đo p50/p95/p99 readiness để chọn ngưỡng thực tế.

Không dùng riêng `docker ps` được chụp **một thời điểm** để kết luận nguyên nhân outage kéo dài. Một container có thể healthy lúc chụp nhưng đã unhealthy nhiều lần trước đó; events/monitoring và application logs giúp khôi phục diễn biến.

## 13. Bài tập vận dụng và câu hỏi kiểm tra

### Bài tập A — Dự đoán state và health

Một container có Python process PID 1 đang hoạt động, nhưng healthcheck luôn thoát code `1` và đã fail 4 lần trong khi `retries=3` và đã hết `start_period`.

Hãy trả lời:

1. `.State.Status` có nhất thiết là `exited` không?
2. `.State.Health.Status` nhiều khả năng là gì?
3. `docker ps` có thể trình bày trạng thái đó thế nào?
4. `--restart=always` có tự restart container chỉ vì healthcheck fail không?
5. Lệnh inspect nào cho biết lịch sử các lần probe gần đây?

**Gợi ý:** Có thể `running + unhealthy`; restart policy chủ yếu phản ứng với vòng đời PID 1, không tự giám sát và restart vì unhealthy. `docker inspect ... .State.Health.Log` là nguồn kiểm chứng lệnh probe và output.

### Bài tập B — Phân biệt liveness và readiness

Một API lúc 8:00 đã mở TCP socket, `/live` trả HTTP 200, nhưng schema database đang migrate nên `/ready` trả HTTP 503. Đến 8:01 migration xong thì `/ready` chuyển 200.

Hãy giải thích:

- Thời điểm nào container có thể đã là `running`?
- Khi nào load balancer nên bắt đầu gửi traffic mới nếu nó tiêu thụ readiness?
- Vì sao một TCP-only probe có thể đưa traffic vào quá sớm?
- Nếu API process vẫn có thể tiến triển, tại sao restart liên tục lúc DB migration là một lựa chọn nguy hiểm?

### Bài tập C — Viết HEALTHCHECK có thời gian chờ

Một ứng dụng ở port 8080 có endpoint `/ready`; image có sẵn `curl`. Hãy viết `HEALTHCHECK` với `interval=10s`, `timeout=3s`, `retries=3`, `start_period=30s`. Tại sao nên thêm timeout ngay trong client HTTP? Khi nào lệnh exit 0/1? Với một image `scratch` không có shell/curl, cần đổi thiết kế thế nào?

Một cấu hình tham khảo:

```dockerfile
HEALTHCHECK --interval=10s --timeout=3s --retries=3 --start-period=30s \
  CMD curl --fail --silent --show-error --max-time 2 \
      http://127.0.0.1:8080/ready || exit 1
```

Đây là phép kiểm nội bộ; nó không cần host published port và không đảm bảo client bên ngoài tới được ứng dụng. Với `scratch`, phải dùng executable check có sẵn trong image, exec-form phù hợp hoặc giải pháp kiểm tra do nền tảng điều phối hỗ trợ.

### Bài tập D — Compose startup race

Xem Compose:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      - db
  db:
    image: example/database:1.0
```

Giả sử database cần 25 giây để phục hồi data directory và tạo listener. Hãy viết lại thành `depends_on` dạng long syntax với `service_healthy`, khai báo healthcheck DB phù hợp và giải thích vì sao **API vẫn cần retry khi database bị mất sau startup**.

Nếu migration chỉ nên chạy một lần rồi thoát thành công, điều kiện `service_completed_successfully` có thể phù hợp với service nào? Nêu rủi ro khi migration chạy đồng thời trên nhiều hosts.

### Bài tập E — Probe lỗi giả

Container có `/ready` trả HTTP 200 nhưng healthcheck:

```dockerfile
HEALTHCHECK CMD curl -f http://127.0.0.1:8080/ready || exit 1
```

và image runtime **không có `curl`**. Docker báo `unhealthy`. Hãy nêu:

- Bước đầu cần kiểm tra trường nào trong `.State.Health.Log`?
- Sự khác biệt giữa lỗi `curl not found` và HTTP 503 của ứng dụng?
- Tại sao không nên đơn giản xóa `HEALTHCHECK` để tuyên bố dịch vụ khỏe?
- Một cách sửa giữ image nhỏ mà vẫn có probe đáng tin là gì?

### Bài tập F — Bộ tiêu chí startup kéo dài

Một service bình thường warm-up từ 20 tới 35 giây, đôi khi 50 giây khi cold start. Đề xuất cách đo và chọn `start_period`, `start_interval`, `interval`, `timeout`, `retries` và timeout của pipeline. Giải thích trade-off giữa **báo unhealthy quá sớm** và **che lỗi startup thật quá lâu**. Có phải thay `start_period=60s` là đủ để đảm bảo service sẽ ready trước 60 giây không?

### Bài tập G — Mất database sau khi đã start

Compose dùng `depends_on: db: {condition: service_healthy}`. Sau 10 phút, database tạm ngắt kết nối, nhưng container API vẫn ở trạng thái `running`. Hãy phân tích:

1. Compose có tự stop API không?
2. API cần cơ chế retry/backoff/timeout nào?
3. Healthcheck API nên phản ánh những chức năng nào mất khả năng phục vụ?
4. Khi nào container thực sự cần restart? Ai là thành phần có quyền quyết định?
5. Cần những phép thử end-to-end nào để xác minh hệ thống phục hồi?

### Bài tập H — Bảo mật và false positive

Một nhóm định dùng healthcheck gọi `/admin/debug?token=SECRET`, in toàn bộ response vào stdout và gọi mỗi giây một lần. Hãy chỉ ra ba nhóm rủi ro: **lộ secret**, **quá tải downstream**, **probe bị đánh giá sai**. Viết lại một chiến lược dùng local `/ready`, response ngắn, không in token, interval/timeout có căn cứ và xác thực ứng dụng tách biệt.

### Tiêu chí hoàn thành

| Năng lực | Bằng chứng đạt |
| --- | --- |
| Tách process và readiness | Giải thích được container `running` nhưng `/ready` trả 503 |
| Đọc health state | Dùng `.State.Health.Status`, `FailingStreak`, `Log` |
| Định nghĩa HEALTHCHECK | Viết `CMD`/`CMD-SHELL`, biết tool nào phải có trong image |
| Hiểu timing | Giải thích `start_period`, `start_interval`, `retries`, `timeout` |
| Nhận diện probe giả lỗi | Không nhầm `curl not found` với ứng dụng lỗi |
| Hiểu restart policy | Biết `unhealthy` không tự kích hoạt restart trong Docker Engine đơn lẻ |
| Hiểu Compose | Chọn `service_healthy` và giải thích giới hạn startup-only |
| Biết kiểm tra thực tế | Đối chiếu HTTP `/live`/`/ready`, health logs, app logs |
| Bảo mật | Không lộ secret, không chạy probe quá nặng hoặc thêm quyền root không cần thiết |
| Ứng phó sự cố | Kiểm tra listener, dependency, DNS/network, resource và ingress theo từng lớp |

## 14. Kết luận

Docker Engine dùng trạng thái `running` để thể hiện tiến trình chính của container còn tồn tại. **Dịch vụ sẵn sàng** là một yêu cầu riêng: application có thể đã mở port nhưng chưa nạp đủ dữ liệu hoặc chưa kết nối dependency thiết yếu. `HEALTHCHECK` cung cấp **một tín hiệu sức khỏe** do ứng dụng/nhóm vận hành thiết kế, với các trạng thái `starting`, `healthy`, `unhealthy`.

Muốn hệ thống khởi động đáng tin cậy, hãy thiết kế một readiness check nhẹ, timeout hữu hạn, không lộ secret; đo thời gian warm-up để chọn `start_period`, `retries`, `interval`; kiểm tra bằng `.State.Health` và request thật. Trong Compose, điều kiện `depends_on: service_healthy` giúp chờ **dependency lúc startup**, nhưng không thay thế retry/reconnect khi phụ thuộc lỗi về sau. `unhealthy` **không tự khiến Docker Engine restart container**, còn restart policy liên quan đến vòng đời PID 1.

Một bản deploy hoàn tất không nên được kết luận từ riêng dòng `Up` trong `docker ps`. Cần xác minh theo chuỗi **container running → health ready → dependency ready → request từ đúng consumer thành công**, kết hợp network/firewall/Compose và các tiêu chí bảo mật, khả dụng phù hợp môi trường.

## Tài liệu tham khảo

- [Docker Docs — Dockerfile reference: HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): exit codes, interval/timeout/retries, start period, start interval và health status.
- [Docker Docs — Docker container run](https://docs.docker.com/reference/cli/docker/container/run/): healthcheck overrides, `--restart`, container options.
- [Docker Docs — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): trạng thái `STATUS`, `HealthStatus` và cách liệt kê container.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): `.State.Status`, `.State.Health` và thông tin runtime.
- [Docker Docs — docker events](https://docs.docker.com/reference/cli/docker/system/events/): sự kiện `health_status` khi trạng thái thay đổi.
- [Docker Docs — Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies và điều kiện container process exit.
- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy` và `service_completed_successfully`.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): `healthcheck`, `depends_on`, `restart`, `ports`.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait`, `--wait-timeout` và lifecycle project.
- [Docker Docs — Build best practices](https://docs.docker.com/build/building/best-practices/): cấu trúc image và giảm dependencies không cần thiết.
- [Docker Docs — Container networking](https://docs.docker.com/engine/network/): mạng, listener, DNS và published ports khi kiểm chứng readiness từ bên ngoài.
