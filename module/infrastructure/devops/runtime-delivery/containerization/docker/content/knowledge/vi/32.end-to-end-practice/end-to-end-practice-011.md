# Thực hành healthcheck, phụ thuộc và dừng mềm

## Mục tiêu học tập

Sau bài thực hành này, bạn có thể:

- Giải thích và trực tiếp quan sát ba trạng thái sức khỏe `starting`, `healthy`, `unhealthy` của Docker container, phân biệt với trạng thái tiến trình `created`/`running`/`exited`.
- Viết một HTTP healthcheck **nhẹ, không ghi dữ liệu, có timeout**, sử dụng Python standard library thay vì giả định image đã cài `curl` hay `wget`.
- Thiết kế các endpoint `/health/live` và `/health/ready`, xác định khi nào readiness cần xem xét dependency và khi nào **không nên** gọi tất cả dependencies ở mỗi probe.
- Dùng `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period` trong Compose; giải thích chính xác **start period không làm lệnh kiểm tra ngừng chạy**.
- Dùng `depends_on: condition: service_healthy` để đợi một dịch vụ phụ thuộc khỏe **khi khởi động bằng Compose**, đồng thời nhận ra giới hạn: đây **không phải** giám sát phụ thuộc liên tục hay cơ chế tự restart dây chuyền.
- Đối chiếu `restart` policy, health status và process exit; tránh nhầm “unhealthy” với “Docker tự restart container”.
- Viết `ENTRYPOINT`/`CMD` dạng exec phù hợp để ứng dụng nhận `SIGTERM`, cho request đang chạy hoàn tất và đóng server trước timeout.
- Sử dụng `stop_grace_period` và các lệnh `docker stop`, `docker compose stop`, `docker compose down` có kiểm soát.
- Tạo một lab Docker Compose hai dịch vụ `backend` và `api`, trong đó backend có **delayed readiness**, api chờ backend healthy, và request `/work?seconds=6` giúp quan sát graceful drain.
- Mô phỏng dependency dừng rồi phục hồi; xem `docker inspect .State.Health`, `docker compose ps`, `docker compose logs` và HTTP status để nhận diện hành vi thật.
- Đề xuất kiểm tra production có bounded startup, readiness/traffic SLO, log/metrics, retry/backoff, cancellation, capacity và shutdown budgets.
- Dọn đúng tài nguyên lab, không dùng các lệnh prune/xóa volumes không liên quan; phân biệt kết quả **kỳ vọng** với kết quả thực nghiệm chưa chạy.

## 1. Tình huống triển khai: process đã chạy nhưng ứng dụng chưa sẵn sàng

Một hệ thống có hai dịch vụ:

~~~text
backend: khởi động, làm nóng dữ liệu trong 10 giây
api:     cần backend sẵn sàng để xử lý yêu cầu khách hàng
~~~

Nếu chỉ nhìn container `running`:

~~~text
T0: Docker khởi động backend process.
T1: Backend đang warm up, chưa trả dữ liệu.
T2: Docker khởi động api process.
T3: Api gọi backend, gặp 503/timeout.
T4: Backend hoàn tất warm up.
~~~

Ứng dụng có thể “chạy” nhưng vẫn trả lỗi vì phụ thuộc chưa sẵn sàng. Khởi động theo **thứ tự container** không đồng nghĩa khởi động theo **điều kiện sẵn sàng**.

### Hai kỹ thuật trong bài

1. **Healthcheck** cung cấp tín hiệu Docker có thể quan sát về sức khỏe container.
2. **Compose depends_on condition: service_healthy** dùng tín hiệu của dependency để chặn việc bắt đầu service phụ thuộc trong một số thao tác Compose.

### Kỹ thuật thứ ba

Khi deploy phiên bản mới hoặc stop một container, ứng dụng cần **dừng mềm**: ngừng nhận công việc mới và cho công việc đang chạy hoàn tất trong một thời hạn hữu hạn. Healthcheck, dependency gating và graceful shutdown là **ba cơ chế bổ sung**, không thay thế nhau.

## 2. Sơ đồ hệ thống thực hành

~~~mermaid
flowchart TD
    CLIENT["curl trên host lab<br/>127.0.0.1:18011"] --> API["api<br/>:8080 trong Compose network"]
    API -->|"HTTP /health/ready hoặc /data"| BACKEND["backend<br/>:8080 nội bộ"]
    PH1["Compose healthcheck backend<br/>python /app/probe.py"] --> BACKEND
    PH2["Compose healthcheck api<br/>python /app/probe.py"] --> API
    DC["Compose depends_on<br/>service_healthy"] -.->|"gate lúc start"| API
    DC -.-> BACKEND
    STOP["docker compose stop api<br/>SIGTERM"] --> API
    API -->|"đợi in-flight /work"| DRAIN["graceful drain + exit"]
~~~

Lab chỉ publish **api** lên **host loopback**. Backend không mở cổng ra host, chỉ được các services trong Compose network truy cập qua hostname `backend`.

**Không sử dụng database thật, queue, secrets, host volumes hay Docker socket.** Backend đóng vai trò dịch vụ nội bộ có delayed readiness để quan sát orchestration; nó **không giả làm một cơ chế HA/database production**.

## 3. Health của container khác lifecycle của process

~~~text
Container lifecycle:
  created -> running -> exited / restarting / dead ...

Health status (khi có HEALTHCHECK):
  starting -> healthy -> unhealthy -> healthy ...
~~~

Hai hệ trạng thái trả lời những câu hỏi khác nhau:

| Trường kiểm tra | Ví dụ | Câu hỏi trả lời |
| --- | --- | --- |
| `.State.Status` | `running` | Process chính/container vẫn đang chạy không? |
| `.State.Health.Status` | `starting` | Docker chưa xác nhận healthy hoặc chưa qua kiểm tra. |
| `.State.Health.Status` | `healthy` | Health probe gần đây đáp ứng ngưỡng kiểm tra. |
| `.State.Health.Status` | `unhealthy` | Docker ghi nhận đủ các lần check thất bại theo policy. |
| `.State.ExitCode` | `0`/`1`/`137` | Process chính đã thoát với mã gì? |

Container có thể **`running` + `unhealthy`**. Đây là lý do không được dùng một cột `docker ps` duy nhất để kết luận container luôn phục vụ request tốt.

### Khi chưa có healthcheck

Image/container không có `HEALTHCHECK` hoặc Compose `healthcheck` có thể **không có `.State.Health`**. Đừng suy rằng thiếu trường Health là “healthy”; đó là **không có phép kiểm**.

## 4. Một healthcheck thực sự là gì?

Docker Engine chạy một lệnh được cấu hình trong container theo chu kỳ và dùng **exit status** để diễn giải:

- Exit code `0`: kiểm tra thành công.
- Exit code `1`: kiểm tra thất bại.
- Exit code `2`: reserved theo Dockerfile reference; không dùng để tự biểu diễn trạng thái riêng.

Ví dụ dùng Python đã có sẵn trong image:

~~~dockerfile
HEALTHCHECK --interval=5s --timeout=2s --retries=3 \
  CMD ["python", "/app/probe.py"]
~~~

Trong Compose, healthcheck có thể khai báo tại service:

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/probe.py"]
  interval: 5s
  timeout: 2s
  retries: 3
  start_period: 15s
~~~

**Điều cần chú ý:** Lệnh healthcheck không phải `CMD` của ứng dụng. Nó là **process kiểm tra riêng** mà Engine chạy định kỳ; một image chỉ có healthcheck mà không có application process phù hợp vẫn không hoạt động.

## 5. Liveness, readiness và startup: ba câu hỏi khác nhau

| Loại tín hiệu | Câu hỏi | Endpoint minh họa |
| --- | --- | --- |
| **Liveness** | Tiến trình có còn hoạt động đủ để tiếp tục không? | `GET /health/live` |
| **Readiness** | Instance này đã có thể nhận request nghiệp vụ chưa? | `GET /health/ready` |
| **Startup progress** | Instance còn trong giai đoạn khởi tạo hợp lệ không? | Dùng startup timeout, grace period và log; không nhất thiết endpoint riêng. |

Ví dụ:

~~~text
Backend process running = true
Backend /health/live     = 200
Backend /health/ready    = 503 trong 10 giây đầu
Backend /health/ready    = 200 sau khi warm up
~~~

Trong Docker Compose/Engine, bạn chọn **một command healthcheck** để xác định trạng thái Health. Nó không cung cấp tự động hai loại probe riêng biệt giống toàn bộ cơ chế orchestration ở một số nền tảng khác.

### Điều gì cần kiểm tra khi chọn probe?

- Nếu chọn **`/live`**, healthcheck có thể thành công ngay cả khi app chưa đọc được dependency.
- Nếu chọn **`/ready`**, dependency outage có thể khiến nhiều services cùng `unhealthy` dù process vẫn sống, gây alarm/cascade nếu chính sách restart ngoài Docker dùng health làm liveness.
- Do đó hãy **chọn theo mục đích orchestration**, phân biệt liveness/restart với readiness/routing bên ngoài.

Lab cố ý dùng `/health/ready` làm Compose healthcheck để thấy startup gating và phản ứng trước backend outage. **Đây là lựa chọn minh họa, không phải chính sách bắt buộc cho mọi production workload.**

## 6. Healthcheck cần an toàn, nhanh và không làm thay đổi dữ liệu

Một healthcheck tốt thường:

- Chạy trong container, dùng `127.0.0.1` để gọi app process nội bộ.
- Đọc một trạng thái nhỏ, có bounded timeout và output ngắn.
- Không ghi business data; không tạo order, payment, account hoặc job để thử.
- Không chạy migration/cài dependencies/`docker build`.
- Không query database toàn bảng hoặc fan-out sang nhiều downstream services trên mỗi probe.
- Không retry vô hạn và không in token/credential ra stdout/stderr.
- Có failure mode rõ khi network/socket/app không phản hồi.

**Lỗi nguy hiểm:**

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -f http://127.0.0.1:8080/health || true"]
~~~

`|| true` biến nhiều lỗi thành exit code 0, khiến health status **healthy giả**. Đừng thêm chỉ để “không bị unhealthy”.

Một lỗi khác:

~~~yaml
test: ["CMD", "curl", "-f", "http://127.0.0.1:8080/health"]
~~~

nếu image tối giản không có binary `curl`. Lab sử dụng **Python standard library** đã nằm trong base image, không phải cài công cụ kiểm tra vào mỗi lần healthcheck.

## 7. Ý nghĩa của `interval`, `timeout`, `retries` và `start_period`

| Thuộc tính | Tác dụng | Lưu ý |
| --- | --- | --- |
| `interval` | Khoảng giữa các lần kiểm tra theo lịch Engine. | Interval quá ngắn gây tải; phụ thuộc thời gian chạy probe. |
| `timeout` | Giới hạn thời gian của **mỗi lần** health command. | Nên lớn hơn timeout HTTP client nội bộ một chút. |
| `retries` | Số failure liên tiếp để chuyển `unhealthy`. | Không phải retry của từng HTTP request. |
| `start_period` | Giai đoạn grace cho một container đang khởi động. | Checks **vẫn chạy**; failures được bỏ qua trong grace theo semantics, trừ khi đã healthy sớm. |
| `start_interval` | Khoảng kiểm tra riêng trong startup grace trên các Engine hỗ trợ. | Không giả định Engine/Compose plugin cũ đều hỗ trợ; lab không cần. |

### Ví dụ cấu hình

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/probe.py"]
  interval: 4s
  timeout: 2s
  retries: 3
  start_period: 15s
~~~

Với backend cần khoảng 10 giây warm up, trong giai đoạn đầu bạn có thể thấy:

~~~text
Container: running
Health:    starting
GET /health/live  -> 200
GET /health/ready -> 503

Sau khi khởi tạo xong:
Container: running
Health:    healthy
GET /health/ready -> 200
~~~

Đây là **chuỗi trạng thái kỳ vọng**; thời gian chính xác phụ thuộc scheduler, timeouts và thời điểm probe.

### Cạm bẫy `start_period`

`start_period: 15s` **không bảo Docker ngủ 15 giây trước khi kiểm tra**. Một check thành công trong grace sẽ chuyển healthy và **các thất bại tiếp theo có thể bị tính**, dù chưa hết start period. Không dùng grace để che một ứng dụng thỉnh thoảng ready rồi lại fail.

## 8. Ước lượng thời gian phát hiện mất sức khỏe

Nếu `interval=4s` và `retries=3`, một instance sẵn healthy có thể cần nhiều lần probe lỗi liên tiếp trước khi chuyển `unhealthy`. Thời gian phát hiện phụ thuộc thời điểm failure, probe duration, timeout và lịch Engine, **không nhất thiết chính xác 12 giây**.

Trong production cần cân bằng:

- **Lỗi thật được phát hiện đủ nhanh** để đáp ứng SLO.
- **Glitch ngắn** không kích hoạt cascade quá nhạy.
- **Tải healthchecks** trên backend không quá lớn.
- Startup grace đủ dài cho cold start đã được đo, không che failure lâu dài.

Nếu có `R` replicas, mỗi replica probe `D` downstream calls mỗi `I` giây, tải phụ thêm xấp xỉ:

\[
\text{dependency probes / second} \approx \frac{R \times D}{I}
\]

Ví dụ 100 replicas, mỗi probe gọi 2 downstream services, interval 5s tạo trung bình khoảng **40 downstream checks/s** (chưa kể clustering/jitter/bursts). **Đừng triển khai fan-out healthcheck nặng** lên hàng trăm replicas mà không tính tải.

## 9. `depends_on` short form không tương đương readiness

Compose short syntax:

~~~yaml
services:
  api:
    depends_on:
      - backend
~~~

Điều này thể hiện quan hệ phụ thuộc về thứ tự **start/stop**. Compose khởi động dependency trước dependent, nhưng **không nhất thiết chờ backend báo healthy** chỉ nhờ short form.

Nếu backend process bắt đầu nhưng còn warm up, api có thể start trong khi backend chưa sẵn sàng.

### Long syntax cần healthcheck

~~~yaml
services:
  api:
    depends_on:
      backend:
        condition: service_healthy
~~~

Compose đợi `backend` đạt health status healthy trước khi bắt đầu `api` trong quá trình Compose quản lý dependency startup.

**Giới hạn quan trọng:** Service name trong `depends_on` là **tên Compose service**, không phải arbitrary hostname. Backend cần có healthcheck hoạt động phù hợp thì `service_healthy` mới có căn cứ.

## 10. `depends_on` không phải dependency monitor liên tục

Sau khi cả hai services đã chạy:

~~~text
T0: backend = healthy  -> Compose bắt đầu api
T1: api = healthy
T2: backend stop/crash -> backend unavailable
T3: api vẫn có thể running, /health/live 200
T4: api /health/ready 503, Docker có thể báo unhealthy
~~~

Compose **không tự dừng và tái khởi động api** chỉ vì backend chuyển unhealthy sau startup. Cơ chế `depends_on` không phải một background control loop theo dõi backend mãi mãi.

### Phân biệt `depends_on.restart: true`

Một số Compose versions cho phép:

~~~yaml
depends_on:
  backend:
    condition: service_healthy
    restart: true
~~~

`restart: true` **trong quan hệ depends_on** chỉ liên quan đến một số **thao tác Compose chủ động cập nhật/restart dependency**; nó **không đồng nghĩa** tự động restart api mỗi khi backend process chết và được Engine restart.

Lab **không bật tùy chọn này** để người học tự quan sát API tồn tại khi backend outage.

## 11. `restart` policy khác healthcheck

Ví dụ ở cấp service:

~~~yaml
restart: "no"
~~~

Hoặc:

~~~yaml
restart: unless-stopped
~~~

Đây là chính sách restart container **theo lifecycle/exit events** do Docker Engine hỗ trợ. Nó **không tự nói rằng container `unhealthy` sẽ restart**.

| Tình huống | Có thể xảy ra với Engine/Compose |
| --- | --- |
| Process exit mã 1 và policy `on-failure` | Có thể được Engine restart theo policy. |
| Process exit và policy `unless-stopped` | Engine có thể restart theo semantics/điều kiện của policy. |
| Process vẫn chạy, healthcheck báo `unhealthy` | Container **không tự restart chỉ vì healthcheck fail** trên standalone Docker Engine. |
| Backend stop sau khi api đã start | Compose `depends_on` không tự tái tạo api liên tục. |
| Orchestrator bên ngoài có watchdog dựa trên health | Có thể có hành vi khác nếu bạn **cấu hình rõ**; cần kiểm tra hệ thống thật. |

Lab đặt `restart: "no"` để giữ hành vi dễ dự đoán. Trong production, lựa chọn restart policy cần đi kèm **liveness design, alerting, backoff và khả năng phục hồi dependency**; đừng bật restart loop chỉ để che lỗi readiness.

## 12. Khởi động lại backend không bảo API tự động gọi lại một request lỗi

Khi backend đang unavailable, `GET /data` từ api có thể trả `503 Service Unavailable`. Sau khi backend khôi phục, request **mới** có thể thành công, nhưng request đã thất bại trước đó **không tự được Docker replay**.

Đối với ứng dụng thực:

- Client có thể retry một số yêu cầu **idempotent** với bounded exponential backoff/jitter.
- Các thao tác ghi/payment/job cần idempotency keys và business-specific retry policy.
- Worker nên có timeout/circuit breaker và queue semantics phù hợp.
- Không làm healthcheck tự retry vô hạn hoặc thực hiện ghi nghiệp vụ.

Lab dùng một thao tác GET không ghi dữ liệu để thử outage/recovery; không mô phỏng transaction processing.

## 13. Dockerfile `STOPSIGNAL` và PID 1

Docker thường gửi `SIGTERM` tới process chính khi stop Linux container, sau đó đợi một khoảng thời gian hữu hạn trước khi force-kill nếu cần.

~~~dockerfile
STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/service.py"]
~~~

**Exec form** chọn process Python làm PID 1 của container; Python handler có thể nhận `SIGTERM`.

Phản ví dụ:

~~~dockerfile
CMD python -u /app/service.py
~~~

Shell-form CMD thường qua `/bin/sh -c`, khiến shell có thể là PID 1 và không forward signals đúng mong đợi. Khi ứng dụng cần dừng mềm, nên dùng exec form hoặc wrapper shell với `exec "$@"` có hiểu biết.

### Cơ chế không tự đủ

Đổi sang exec form **không biến một ứng dụng bất kỳ thành graceful**. Process phải:

1. Nhận tín hiệu.
2. Không tiếp nhận công việc mới.
3. Chờ công việc đang xử lý theo budget.
4. Flush/commit/ack đúng semantics.
5. Đóng listener/resources rồi thoát.

Lab sẽ tạo những bước này một cách quan sát được.

## 14. `stop_grace_period` và ngân sách dừng

Compose:

~~~yaml
stop_grace_period: 15s
stop_signal: SIGTERM
~~~

Theo cấu hình đó, Compose/Docker có thể cho app **khoảng 15 giây để dừng** trước khi force stop. Với một request xử lý 6 giây, budget 15 giây **có khoảng đệm**, giả sử quá trình drain/cleanup không bị kẹt.

### Bốn loại thời gian

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Healthcheck client timeout | 0,8 giây | Giới hạn HTTP call của probe. |
| Engine healthcheck timeout | 2 giây | Giới hạn process healthcheck. |
| Application request deadline | Tối đa 8 giây trong lab | Hạn chế công việc đang chạy. |
| Stop grace period | 15 giây | Cho phép cleanup và hoàn tất request trước force-kill. |

**Không chọn grace period nhỏ hơn những tác vụ hợp lệ cần hoàn tất** rồi mong không mất request. Nhưng cũng không đặt vô hạn: production cần deadline, cancellation và recovery cho công việc quá lâu.

## 15. Dừng mềm không chỉ là `sleep` trước khi exit

Một pattern xấu:

~~~python
def on_sigterm(signum, frame):
    time.sleep(10)
    raise SystemExit(0)
~~~

Chỉ ngủ 10 giây **không chứng minh** công việc đang chạy đã hoàn tất, cũng không ngăn request mới đi vào. Nếu signal handler thực hiện blocking I/O/sleep phức tạp có thể tạo deadlock hoặc làm deadline khó kiểm soát.

### Pattern lab sử dụng

- Signal handler chỉ **đặt một sự kiện dừng**.
- Request handler từ chối công việc mới sau khi draining bắt đầu.
- Công việc `/work` đang xử lý được phép hoàn tất trong giới hạn 8 giây.
- Main thread gọi `HTTPServer.shutdown()` từ **thread khác với server loop**, đóng listener rồi đợi worker threads.
- In các log rõ: `signal_received`, `drain_start`, `work_done`, `shutdown_complete`.

**Lưu ý Python:** `BaseServer.shutdown()` phải được gọi khi `serve_forever()` đang chạy **ở thread khác** để tránh deadlock. Code lab bên dưới chủ động tách server thread và main thread vì lý do này.

## 16. Khi nào healthcheck nên kiểm tra phụ thuộc?

Xem hai dịch vụ:

~~~text
api /health/live  -> kiểm tra api process có phản hồi
api /health/ready -> kiểm tra api không draining và backend sẵn sàng
~~~

Thiết kế này hợp lý để **minh họa** readiness, nhưng không nên sao chép nguyên xi cho hệ thống có hàng trăm services:

- Nếu api probe đi qua 5 dependencies, một outage nhỏ có thể khiến nhiều APIs cùng unhealthy.
- Nếu policy restart unhealthy do hệ thống bên ngoài kích hoạt, có thể xảy ra restart cascade.
- Nếu backend health phải thực hiện một DB query nặng, hàng trăm replicas tạo thêm tải đúng lúc DB gặp sự cố.

### Phân biệt thiết kế

| Loại dependency | Đưa vào readiness? | Cân nhắc |
| --- | --- | --- |
| Dependency bắt buộc cho mọi request | Có thể cần tín hiệu readiness. | Cache trạng thái/bounded probe, tránh N+1 checks. |
| Dịch vụ tùy chọn | Thường không nên fail toàn API. | Degraded mode/feature-level health. |
| Database có query nặng | Không query toàn bảng mỗi 5s. | Probe nhẹ, metrics/connection state. |
| Service bên ngoài không kiểm soát | Có thể quan sát riêng. | Không tạo global unhealthy cascade. |

Lab chỉ có một backend giả với endpoint nhẹ, timeout 0,8 giây và không ghi dữ liệu.

## 17. Dừng backend trước API: tại sao thứ tự quan trọng?

Nếu API vẫn nhận traffic trong khi backend đã dừng, request có thể fail 503. Một hệ thống có dependency chain thường muốn **dừng dependent services trước dependencies**.

Compose biết quan hệ `depends_on`, và trong các hoạt động lifecycle do Compose thực hiện có thể dừng theo thứ tự phụ thuộc phù hợp, nhưng:

- Một `docker stop BACKEND_CONTAINER` trực tiếp **không tự dừng API**.
- Backend có thể crash/network partition bất ngờ.
- Infrastructure shutdown/hard kill có thể phá trình tự.
- Không có bảo đảm mọi client session hoặc DB transaction tự hoàn tất.

Vì vậy app phải **chịu lỗi dependency ở runtime** ngay cả khi startup gating đã đúng.

## 18. Các bằng chứng cần thu khi thực hành

| Hiện tượng | Lệnh/bằng chứng |
| --- | --- |
| Backend process running nhưng đang khởi động | `docker compose ps` và `/health/live`/`/health/ready`. |
| Backend trở thành healthy | `docker inspect .State.Health` và backend logs. |
| API chờ backend | `depends_on.service_healthy`, timestamps trong logs và service create/start. |
| Cả hai đã healthy | `docker compose ps`, `docker inspect`, `GET /data`. |
| Backend outage | `docker compose stop backend`, HTTP 503 từ API, Health API có thể unhealthy. |
| Process API vẫn sống | `docker inspect .State.Status=running`, `GET /health/live=200`. |
| Dependency phục hồi | `docker compose start backend`, API readiness từ 503 về 200. |
| Dừng mềm | `docker compose stop api`, logs có signal/drain/work done/shutdown. |
| Cleanup đúng project | `docker compose down`, service containers/network bị dọn, image có thể còn. |

**Không dùng các output kỳ vọng trong bài làm bằng chứng lab đã chạy.** Khi tự thực hành, ghi lại kết quả thật từ Engine/version của bạn.

## 19. Điều kiện an toàn và preflight

Lab chỉ chạy trên **Docker Engine/Desktop mà học viên có quyền quản lý**, không chạy trên Docker context production/shared hoặc daemon của đồng nghiệp.

### Yêu cầu

- Docker Engine và Docker Compose plugin hỗ trợ `depends_on.condition: service_healthy`.
- Linux container mode và quyền kéo `python:3.12-alpine` hoặc base image này đã được cache.
- Một host port **18011** còn trống trên địa chỉ loopback `127.0.0.1`; nếu bị chiếm, đổi sang port khác trong toàn bài.
- Tên Compose project `hc011demo`, image `hc011demo:lab` chưa thuộc công việc khác.
- Thư mục lab riêng, không có dữ liệu sản xuất, credentials hoặc file bí mật.
- Có khoảng trống disk cho Python Alpine image và container logs nhỏ.
- Dùng Bash/Zsh/WSL cho các lệnh nhiều dòng; với Windows PowerShell, chạy từng Docker CLI command một dòng hoặc chỉnh cú pháp nối dòng.

### Lệnh chỉ đọc

~~~bash
docker context show
docker version
docker compose version
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker image ls hc011demo
docker ps -a --filter name=hc011demo
~~~

Nếu Engine không đúng, tên project/image đã bị người khác dùng hoặc port host có xung đột, **không xóa tài nguyên để lấy tên**. Hãy dùng một VM/Engine test khác hoặc thay prefix/port một cách nhất quán.

### Quy ước

Các output sau lệnh như `starting`, `healthy`, `503` và `shutdown_complete` là **kỳ vọng có căn cứ từ code/cấu hình**, không phải kết quả bài học đã được chạy trên máy người dùng.

## 20. Cấu trúc project

Tạo thư mục riêng, ví dụ `hc011-lab/`:

~~~text
hc011-lab/
├── Dockerfile
├── compose.yaml
├── service.py
├── probe.py
└── .dockerignore
~~~

Người học tạo các file trên trong thư mục thực hành của mình. Quá trình biên soạn nội dung bài học **không tạo thêm files ngoài Markdown/YAML được giao**.

### Tại sao chỉ một image?

Hai Compose services `backend` và `api` dùng **cùng image Python** nhưng cấu hình `ROLE` khác nhau. Điều này giảm số Dockerfiles và cho thấy sự khác nhau giữa:

- **Image:** packaged filesystem và process defaults.
- **Service:** runtime environment, dependency policy, healthcheck, host port.
- **Container:** process thực thi theo service.

Trên production, backend và API có thể là hai images/services độc lập; lab không yêu cầu sao chép cấu trúc đó.

## 21. Viết `service.py` — import, cấu hình và trạng thái dùng chung

Nội dung `service.py` dưới đây là **một file đầy đủ**; các phần quan trọng sẽ được phân tích ở mục sau.

~~~python
import json
import math
import os
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import urlopen


ROLE = os.environ.get("ROLE", "api")
PORT = int(os.environ.get("PORT", "8080"))
BACKEND_URL = os.environ.get("BACKEND_URL", "http://backend:8080").rstrip("/")
STARTUP_DELAY = float(os.environ.get("STARTUP_DELAY_SECONDS", "0"))

if ROLE not in {"api", "backend"}:
    raise SystemExit("ROLE must be api or backend")
if not (0 <= STARTUP_DELAY <= 120):
    raise SystemExit("STARTUP_DELAY_SECONDS must be between 0 and 120")
if PORT != 8080:
    raise SystemExit("This lab uses PORT=8080")

started_at = time.monotonic()
stop_requested = threading.Event()
active_lock = threading.Lock()
active_requests = 0


def backend_local_ready():
    return (
        not stop_requested.is_set()
        and time.monotonic() - started_at >= STARTUP_DELAY
    )


def dependency_ok(path):
    try:
        with urlopen(f"{BACKEND_URL}{path}", timeout=0.8) as response:
            response.read(256)
            return response.status == 200
    except (URLError, TimeoutError, OSError, ValueError):
        return False


def is_ready():
    if stop_requested.is_set():
        return False
    if ROLE == "backend":
        return backend_local_ready()
    return dependency_ok("/health/ready")


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, payload):
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            print("client_disconnected", flush=True)

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        if not path.startswith("/health/"):
            print(
                f"http role={ROLE} path={path} result={fmt % args}",
                flush=True,
            )

    def do_GET(self):
        global active_requests
        parsed = urlsplit(self.path)

        if parsed.path == "/health/live":
            self.reply(200, {"role": ROLE, "live": True})
            return

        if parsed.path == "/health/ready":
            ok = is_ready()
            self.reply(
                200 if ok else 503,
                {"role": ROLE, "ready": ok},
            )
            return

        if parsed.path == "/data":
            if ROLE == "backend":
                if not backend_local_ready():
                    self.reply(503, {"error": "backend_not_ready"})
                else:
                    self.reply(200, {"source": "backend", "value": "demo"})
                return

            if stop_requested.is_set() or not dependency_ok("/data"):
                self.reply(503, {"error": "backend_unavailable"})
            else:
                self.reply(200, {"source": "api", "value": "demo"})
            return

        if parsed.path == "/work" and ROLE == "api":
            values = parse_qs(parsed.query).get("seconds", ["3"])
            try:
                seconds = float(values[0])
            except (ValueError, IndexError):
                self.reply(400, {"error": "invalid_seconds"})
                return

            if not math.isfinite(seconds) or not (0 <= seconds <= 8):
                self.reply(400, {"error": "seconds_must_be_0_to_8"})
                return

            with active_lock:
                if stop_requested.is_set():
                    self.reply(503, {"error": "draining"})
                    return
                active_requests += 1

            try:
                print(f"work_started seconds={seconds}", flush=True)
                time.sleep(seconds)
                print("work_done", flush=True)
                self.reply(200, {"work": "completed", "seconds": seconds})
            finally:
                with active_lock:
                    active_requests -= 1
            return

        self.reply(404, {"error": "not_found"})


def on_signal(signum, _frame):
    print(f"signal_received name={signal.Signals(signum).name}", flush=True)
    stop_requested.set()


signal.signal(signal.SIGTERM, on_signal)
signal.signal(signal.SIGINT, on_signal)

server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
server.daemon_threads = False
server.block_on_close = True
server_thread = threading.Thread(target=server.serve_forever)
server_thread.start()

print(f"service_started role={ROLE} port={PORT} pid={os.getpid()}", flush=True)
try:
    while not stop_requested.wait(0.2):
        pass
finally:
    with active_lock:
        in_flight = active_requests
    print(f"drain_start in_flight={in_flight}", flush=True)
    server.shutdown()
    server.server_close()
    server_thread.join()
    print("shutdown_complete", flush=True)
~~~

### Tính chất an toàn của chương trình

- Chỉ xử lý các GET routes nhỏ, **không ghi database hay filesystem**.
- `/work` bị giới hạn tối đa **8 giây**, không tạo tác vụ vô hạn.
- `dependency_ok` sử dụng HTTP timeout 0,8 giây, chỉ đọc tối đa 256 bytes.
- `/health/ready` đọc trạng thái và dependency nhỏ; không chạy migration, không viết dữ liệu.
- `log_message` tránh ghi access log cho mỗi health probe.
- Server thread được tách khỏi main thread để `server.shutdown()` không deadlock.
- `daemon_threads=False` và `block_on_close=True` cho phép main chờ handler threads hoàn tất khi shutdown.
- Process handler không dùng database hoặc distributed locks; đây là một lab về lifecycle, không phải thiết kế web server production.

**Không dùng trực tiếp `http.server` làm public production HTTP server**: nó không cung cấp đầy đủ các tính năng TLS/security/hardening, admission control và connection management của production ASGI/WSGI/server stacks.

## 22. Đọc cấu trúc `service.py` theo các giai đoạn

### Startup

~~~text
Start process
  -> đọc ROLE, PORT và STARTUP_DELAY
  -> tạo HTTP server port 8080
  -> chạy serve_forever trong server thread
  -> main chờ stop_requested
~~~

Nếu `ROLE=backend`, `/health/ready` trả 503 cho đến khi qua thời gian warm up. Nếu `ROLE=api`, readiness phụ thuộc vào request HTTP nhỏ tới `http://backend:8080/health/ready` qua Compose network.

### Phục vụ request

~~~text
GET /health/live  -> 200 nếu process còn phản hồi
GET /health/ready -> 200 hoặc 503 theo readiness
GET /data         -> backend data hoặc 503 khi phụ thuộc lỗi
GET /work         -> api chỉ làm một công việc giả 0-8 giây
~~~

`/work` **không gọi backend** để lab tập trung quan sát in-flight work khi dừng API. Ứng dụng thật có thể có request đang chờ DB, transaction hoặc queue; nó cần cancellation/commit/rollback semantics riêng.

### Shutdown

~~~text
SIGTERM -> signal handler sets stop_requested
           |
           v
main: drain_start
      server.shutdown()
      server.server_close() waits for existing worker threads
      server_thread.join()
      shutdown_complete
      process exits
~~~

### Vì sao signal handler không gọi `server.shutdown()` trực tiếp?

Một handler phải thật ngắn; nó chỉ set event. Main thread sẽ làm cleanup sau khi event được đặt. Theo Python standard library, `BaseServer.shutdown()` đòi hỏi `serve_forever()` đang chạy ở thread khác; mẫu này đáp ứng điều kiện đó.

## 23. Viết `probe.py` — health command tối giản

Tạo `probe.py`:

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


def main():
    try:
        with urlopen(
            "http://127.0.0.1:8080/health/ready",
            timeout=0.8,
        ) as response:
            response.read(256)
            return 0 if response.status == 200 else 1
    except (URLError, TimeoutError, OSError, ValueError):
        return 1


if __name__ == "__main__":
    sys.exit(main())
~~~

### Mỗi phần có mục đích gì?

- `127.0.0.1:8080` là **loopback bên trong container được kiểm tra**, không phải Docker host.
- Path `/health/ready` là một HTTP GET không làm thay đổi business state.
- HTTP client timeout **0,8 giây**, nhỏ hơn Docker healthcheck timeout **2 giây**.
- Exit `0` nghĩa là probe thành công, `1` nghĩa là failed.
- Không print response body, credentials hoặc logs vô hạn.

### Vì sao không kiểm tra toàn bộ hệ thống?

Trong lab, api readiness gọi backend và backend readiness chỉ kiểm tra thời gian warm up. Mỗi API replica có một dependency call ngắn mỗi lần probe. Production cần thiết kế **tải, circuit breaking, read-only checks và alert riêng**; không sao chép health dependency fan-out nếu backend không chịu nổi.

## 24. Viết `Dockerfile` dùng chung cho hai services

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY service.py probe.py /app/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8080
STOPSIGNAL SIGTERM

CMD ["python", "-u", "/app/service.py"]
~~~

### Giải thích

- Base image có Python standard library và `/bin/sh` nhưng lab không cần shell để start app.
- `COPY` chỉ đưa hai scripts vào image; không copy toàn bộ thư mục.
- `PYTHONDONTWRITEBYTECODE=1` tránh tạo `__pycache__` không cần thiết.
- Numeric UID 10001 không cần quyền root để bind port 8080.
- `EXPOSE` là **metadata**, không tự publish 8080 ra host.
- `STOPSIGNAL SIGTERM` ghi stop signal mong đợi.
- `CMD` là **exec form**: Python process là main/PID 1 của container.

### Không có HEALTHCHECK trong Dockerfile?

Lab khai báo healthcheck **ở Compose service** để trực quan hóa chính sách và dễ thay đổi interval/start period mà không rebuild image. Có thể cấu hình `HEALTHCHECK` trong Dockerfile khi muốn image tự mang probe, nhưng Compose healthcheck có thể **override** cấu hình image.

**Một image có thể tái sử dụng cho cả backend và api** vì `ROLE` là biến runtime, không phải `ARG` hoặc source code được build riêng.

## 25. Viết `.dockerignore`

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
__pycache__/
*.pyc
*.db
*.db-*
secrets/
output/
~~~

Chỉ đưa vào image `service.py` và `probe.py`. Không nhúng API token, private key hoặc host database trong build context. Nếu cần build secrets trong bài khác, dùng BuildKit secret mounts thay vì `ARG` hoặc `ENV` chứa secrets.

**Lưu ý:** Ignore file không phải giải pháp bảo mật đầy đủ nếu Dockerfile có thể đọc secret từ vị trí khác hoặc CI builder có quyền mạnh; cần xem nguồn image, build inputs và permissions.

## 26. Viết `compose.yaml`: healthcheck, phụ thuộc và shutdown

~~~yaml
name: hc011demo

services:
  backend:
    build:
      context: .
    image: hc011demo:lab
    environment:
      ROLE: backend
      PORT: "8080"
      STARTUP_DELAY_SECONDS: "10"
    healthcheck:
      test: ["CMD", "python", "/app/probe.py"]
      interval: 4s
      timeout: 2s
      retries: 3
      start_period: 15s
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    read_only: true

  api:
    image: hc011demo:lab
    environment:
      ROLE: api
      PORT: "8080"
      BACKEND_URL: "http://backend:8080"
      STARTUP_DELAY_SECONDS: "0"
    depends_on:
      backend:
        condition: service_healthy
    ports:
      - "127.0.0.1:18011:8080"
    healthcheck:
      test: ["CMD", "python", "/app/probe.py"]
      interval: 4s
      timeout: 2s
      retries: 3
      start_period: 15s
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    read_only: true
~~~

### Điểm quan trọng về image

`backend` có `build` và `image: hc011demo:lab`, còn `api` chỉ tham chiếu **cùng local image**. Vì thế phải **build backend image trước** bằng `docker compose build backend`; không giả định Compose tự build image cho api nếu nó chỉ có `image`.

### Điểm quan trọng về network

Compose tạo network project mặc định. Trong network này, hostname `backend` được giải quyết tới backend service, nhưng **không dùng `localhost` trong api để gọi backend**: `127.0.0.1` của api là **chính container api**, không phải container backend.

Healthcheck chạy bên trong container và dùng `127.0.0.1` là đúng cho việc kiểm tra **process của container đó**. Đây là hai network contexts khác nhau nhưng không mâu thuẫn.

### Điểm quan trọng về mounts

Lab **không dùng volume hay bind mount** và đặt root filesystem `read_only: true`. Tất cả dữ liệu đều giả và có thể tạo lại. Việc này giảm nguy cơ xóa nhầm user data khi cleanup.

### Điểm quan trọng về health

Healthcheck của cả backend và api chọn `/health/ready`. Khi backend dừng, api có thể chuyển `unhealthy` sau một số lần probe, dù app process vẫn running. Điều này **cố ý để quan sát**, không phải chỉ dẫn cấu hình liveness cho mọi production app.

## 27. Đọc cấu hình Compose trước khi thay đổi môi trường

Tại thư mục `hc011-lab`:

~~~bash
docker context show
docker compose config
docker compose config --services
~~~

Xác minh:

- Compose project name là `hc011demo`.
- Có đúng hai services `backend` và `api`.
- `api.depends_on.backend.condition` là `service_healthy`.
- API chỉ publish host loopback `127.0.0.1:18011`.
- Không có `volumes`/bind mounts/secrets/privileged mode.
- `stop_grace_period` đã đặt 15 giây.
- `restart: "no"` được giữ nguyên; không có policy restart phụ thuộc vào health.

Nếu cấu hình hiệu lực không giống dự kiến do override files, profiles hoặc environment, **dừng trước khi `up`**. Không sửa Compose production file để thực hiện lab này.

## 28. Build image một lần

~~~bash
docker compose build backend
docker image ls hc011demo
docker image inspect \
  --format 'Cmd={{json .Config.Cmd}} User={{.Config.User}} StopSignal={{.Config.StopSignal}}' \
  hc011demo:lab
~~~

### Kỳ vọng

- Image tag `hc011demo:lab` tồn tại local trên **Engine lab**.
- `CMD` là `["python","-u","/app/service.py"]`.
- `User` là `10001:10001`.
- `StopSignal` là `SIGTERM`.

**Không dùng `docker image prune -a` để giải phóng dung lượng nếu build lỗi.** Xem error của Dockerfile/context/network trước; chỉ cleanup đúng tài nguyên test mà bạn sở hữu.

### Vì sao build trước khi `up`?

Vì api dùng `image: hc011demo:lab` mà không có `build`, explicit build ngăn tình huống Compose tìm/pull một image cùng tên từ registry ngoài dự kiến. Production nên dùng **fully-qualified repository và pinned digest**; lab dùng local tag có chủ đích để đơn giản.

## 29. Start backend riêng và quan sát delayed readiness

~~~bash
docker compose up -d backend
docker compose ps
docker compose logs --tail 20 backend
~~~

Ngay sau start, Docker có thể báo:

~~~text
backend   Up ... (health: starting)
~~~

Đây là output minh họa; format tùy Compose version. Backend đã có HTTP listener nhưng readiness vẫn 503 khi chưa qua 10 giây.

### Kiểm tra trực tiếp từ bên trong backend container

~~~bash
docker compose exec -T backend \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/health/live", timeout=1).status)'
~~~

Kỳ vọng `200`. Để kiểm `/health/ready`, có thể chạy:

~~~bash
docker compose exec -T backend python /app/probe.py
~~~

Exit code `1` khi chưa ready, `0` sau khi ready; **không phải lỗi lab** nếu probe ban đầu trả 1.

### Đọc health status từ Engine

~~~bash
cid=$(docker compose ps -q backend)
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' "$cid"
docker inspect --format '{{json .State.Health.Log}}' "$cid"
~~~

Lệnh trên dành cho Bash/Zsh/WSL. Trên PowerShell có thể gán:

~~~powershell
$cid = docker compose ps -q backend
docker inspect --format '{{.State.Status}} {{.State.Health.Status}}' $cid
docker inspect --format '{{json .State.Health.Log}}' $cid
~~~

### Sau khi backend warm up

Backend chuyển `healthy` khi probe thành công. Đừng cố đo chính xác 10 giây từ `docker compose up` đến healthy: Docker Engine health schedule và container startup có độ trễ riêng.

## 30. Khởi động API theo dependency health

Khi backend vẫn còn `starting`, chạy:

~~~bash
docker compose up -d api
docker compose ps
docker compose logs --tail 20 api backend
~~~

Compose sẽ dùng `depends_on.condition: service_healthy` để **chờ backend healthy trước khi tạo/bắt đầu API**, trong phạm vi thao tác Compose đó.

### Nếu backend đã healthy trước khi bạn chạy

API có thể bắt đầu ngay; đó **không phải** bằng chứng `depends_on` bị bỏ qua. Muốn thấy giai đoạn chờ một cách dễ lặp lại, chỉ trên Engine lab, có thể recreate backend sau khi đã dừng đúng services hoặc tăng `STARTUP_DELAY_SECONDS` thành một giá trị bounded, rồi lặp thao tác.

**Không tăng delay vô hạn** và không làm điều đó trên production.

### Bằng chứng nên ghi

- Compose model có long-form `depends_on`.
- Backend health chuyển từ starting sang healthy.
- Log `service_started role=backend` xuất hiện trước `service_started role=api`.
- API bắt đầu sau dependency ready trong một lần cold start đã được quan sát.

**Lưu ý:** Logs timestamps giúp diễn giải thứ tự, nhưng không thay việc kiểm trạng thái Health của Docker Engine và request thực.

## 31. Kiểm tra các endpoint API từ host

Lab publish:

~~~text
Host loopback: 127.0.0.1:18011
API container: 8080
Backend container: 8080 (không publish)
~~~

Trên Bash/Zsh có `curl`:

~~~bash
curl --fail-with-body --max-time 3 \
  http://127.0.0.1:18011/health/live

curl --fail-with-body --max-time 3 \
  http://127.0.0.1:18011/health/ready

curl --fail-with-body --max-time 3 \
  http://127.0.0.1:18011/data
~~~

Với Windows PowerShell có thể dùng `curl.exe` hoặc `Invoke-WebRequest` tùy môi trường; tránh nhầm alias `curl` của Windows PowerShell 5.1.

### Response kỳ vọng

~~~json
{"role": "api", "live": true}
~~~

~~~json
{"role": "api", "ready": true}
~~~

~~~json
{"source": "api", "value": "demo"}
~~~

API `/data` gọi backend `/data` với timeout 0,8 giây và trả trạng thái mô phỏng, **không tạo hoặc sửa dữ liệu thật**.

### Nếu `curl --fail-with-body` không được hỗ trợ

`--fail-with-body` cần phiên bản curl tương thích; có thể dùng:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18011/data
~~~

`-i` in HTTP status headers; cần tự nhìn mã `200`/`503`. Một số image/host không có curl, nên không coi việc thiếu curl host là lỗi của backend healthcheck — lệnh probe chính vẫn dùng Python bên trong container.

## 32. Quan sát `State.Health` và process state cùng lúc

Khi cả hai services đang chạy:

~~~bash
docker compose ps -a

api_id=$(docker compose ps -q api)
backend_id=$(docker compose ps -q backend)

docker inspect \
  --format 'API process={{.State.Status}} health={{.State.Health.Status}}' \
  "$api_id"

docker inspect \
  --format 'BACKEND process={{.State.Status}} health={{.State.Health.Status}}' \
  "$backend_id"
~~~

Thực hành trên PowerShell:

~~~powershell
$apiId = docker compose ps -q api
$backendId = docker compose ps -q backend
docker inspect --format 'API process={{.State.Status}} health={{.State.Health.Status}}' $apiId
docker inspect --format 'BACKEND process={{.State.Status}} health={{.State.Health.Status}}' $backendId
~~~

### Đọc health logs mà không suy đoán lỗi

~~~bash
docker inspect --format '{{json .State.Health.Log}}' "$api_id"
docker inspect --format '{{json .State.Health.Log}}' "$backend_id"
~~~

`Health.Log` thường chứa số lượng bản ghi kiểm tra gần đây có `Start`, `End`, `ExitCode`, `Output`. Output có thể rỗng vì `probe.py` **không in ra log**, đây là thiết kế có chủ ý để tránh log spam/secrets.

### Kiểm tra nguồn cấu hình

~~~bash
docker inspect --format '{{json .Config.Healthcheck}}' "$api_id"
docker inspect --format '{{json .HostConfig.RestartPolicy}}' "$api_id"
docker inspect --format '{{.Config.StopSignal}}' "$api_id"
~~~

Đối chiếu với Compose model. **Không nhầm `.Config.Healthcheck` (policy) với `.State.Health` (kết quả thực thi)**.

## 33. Mô phỏng backend outage sau khi hệ thống đã healthy

Chỉ trên **project lab**, dừng backend có chủ đích:

~~~bash
docker compose stop backend
docker compose ps -a
~~~

API vẫn có thể chạy:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18011/health/live
curl -i --max-time 3 http://127.0.0.1:18011/health/ready
curl -i --max-time 3 http://127.0.0.1:18011/data
~~~

### Kết quả kỳ vọng

| API endpoint | Trạng thái mong đợi | Vì sao |
| --- | --- | --- |
| `/health/live` | HTTP 200 | API process và HTTP server vẫn còn chạy. |
| `/health/ready` | HTTP 503 | Backend không có sẵn cho request readiness. |
| `/data` | HTTP 503 | Backend `/data` không phản hồi. |

**Điều cần nhận xét:** API process **còn Running** ngay cả khi readiness fail. Trên standalone Engine/Compose, backend outage **không tự khiến API container bị stop/recreated** chỉ vì `depends_on` ban đầu.

### Chờ healthcheck phản ánh đúng trạng thái

Sau vài chu kỳ healthcheck:

~~~bash
docker compose ps -a
api_id=$(docker compose ps -q api)
docker inspect --format \
  'process={{.State.Status}} health={{.State.Health.Status}}' \
  "$api_id"
~~~

Health của api có thể chuyển `unhealthy` sau số failures cần thiết; thời điểm không chính xác bằng một hằng số vì health scheduling.

**Không dùng `docker kill` hoặc xóa backend container để mô phỏng outage**. `docker compose stop backend` là đủ cho lab, dễ phục hồi và không xóa data.

## 34. Phục hồi backend và quan sát API tự healthy trở lại

~~~bash
docker compose start backend
docker compose ps -a
docker compose logs --tail 20 backend
~~~

Khi backend process **mới** start lại, bộ đếm `STARTUP_DELAY_SECONDS=10` bắt đầu từ thời điểm khởi động process mới; trong thời gian đó readiness có thể vẫn 503.

Theo dõi API:

~~~bash
curl -i --max-time 3 http://127.0.0.1:18011/health/ready
curl -i --max-time 3 http://127.0.0.1:18011/data

api_id=$(docker compose ps -q api)
docker inspect --format '{{.State.Health.Status}}' "$api_id"
~~~

Sau khi backend healthy và đủ healthcheck cycles, API readiness và API health có thể trở lại 200/`healthy` **mà không cần recreate API container**.

### Những gì bài test chứng minh

- `depends_on.service_healthy` là **startup gating**, không phải cơ chế shutdown cascade.
- API có thể chịu dependency unavailable bằng HTTP 503 có kiểm soát thay vì crash loop.
- Khi dependency phục hồi, **request mới** có thể thành công mà không bắt buộc restart API.
- Không có business operation nào bị ghi/thao tác lặp lại vì lab chỉ dùng GET.

### Giới hạn

Ứng dụng production có thể giữ connection pool hỏng, circuit breaker, stale DNS hoặc transactions dở dang; nó cần reconnect/backoff logic thật. **Không suy mọi ứng dụng tự phục hồi chỉ vì Python demo tự gọi lại urllib mỗi request**.

## 35. Thực hành dừng mềm khi không có request đang xử lý

Khi backend đã phục hồi và API healthy, dừng API:

~~~bash
docker compose stop api
docker compose ps -a
docker compose logs --tail 30 api
~~~

Kỳ vọng logs có các sự kiện:

~~~text
service_started role=api port=8080 pid=1
signal_received name=SIGTERM
drain_start in_flight=0
shutdown_complete
~~~

Docker gửi SIGTERM tới process chính, Python signal handler set event, main thread shutdown HTTP server rồi thoát.

### Kiểm tra exit status

~~~bash
api_id=$(docker compose ps -aq api)
docker inspect \
  --format 'Status={{.State.Status}} Exit={{.State.ExitCode}}' \
  "$api_id"
~~~

Lưu ý sử dụng `-a` trong `docker compose ps -aq api` để lấy cả container đã stop. Với implementation trong lab, exit code thường `0` khi cleanup bình thường.

### Restart API

~~~bash
docker compose start api
docker compose ps -a
~~~

Chỉ start API sau khi backend đã healthy; nếu backend vừa mới restarts và đang warming, API readiness có thể tạm thời 503. **Không giả định mọi `docker compose start` đều áp cùng gating như một lần `docker compose up` tạo service mới**.

## 36. Thực hành dừng mềm khi có một request `/work` đang chạy

Phép thử này cần **hai terminal** cùng trỏ tới Docker Engine lab. API phải đang chạy, backend đã phục hồi, và host port `18011` hoạt động.

### Terminal A — gửi một request kéo dài 6 giây

~~~bash
curl -i --max-time 12 \
  'http://127.0.0.1:18011/work?seconds=6'
~~~

Nếu bạn muốn dễ quan sát log hơn:

~~~bash
docker compose logs --follow api
~~~

Lệnh `logs --follow` chạy ở một terminal khác hoặc dừng sau khi đã thấy các dòng cần thiết; không để nhiều tiến trình theo dõi log chạy mãi.

### Terminal B — xác nhận request đã bắt đầu

~~~bash
docker compose logs --tail 20 api
~~~

Chỉ khi thấy:

~~~text
work_started seconds=6.0
~~~

thì dừng API trong lúc request còn đang thực hiện:

~~~bash
docker compose stop api
~~~

**Timing quan trọng:** Nếu chờ quá 6 giây thì request đã hoàn tất trước khi stop; phép thử **không còn chứng minh graceful drain với in-flight work**. Lặp lại đúng lab nếu cần.

### Terminal A và logs cần cho thấy gì?

Kỳ vọng Terminal A nhận HTTP 200 với:

~~~json
{"work": "completed", "seconds": 6.0}
~~~

Kỳ vọng logs API:

~~~text
work_started seconds=6.0
signal_received name=SIGTERM
drain_start in_flight=1
work_done
shutdown_complete
~~~

**Output này là minh họa cho stop trong lúc request đang chạy.** Thứ tự giữa các access-log lines và signal event lines có thể khác đôi chút do threads, nhưng nếu `work_done` xuất hiện trước `shutdown_complete` thì request thread đã được cho hoàn tất.

### Vì sao container không bị kill ngay?

`stop_grace_period: 15s` cho phép process dừng trong một khoảng thời gian; chương trình đợi worker thread tối đa 8 giây (lab bound) rồi mới exit. Nếu deadline hết, runtime có thể force kill và client thấy request fail.

**Không cố tình giảm grace period xuống 1 giây trên production** để xem ứng dụng có chịu được không. Trên lab disposable, bạn có thể thử biến thể, nhưng cần hiểu đây là phép thử gián đoạn có chủ đích.

## 37. Dừng mềm theo cấp container so với cấp Compose service

Nếu cần kiểm một container cụ thể:

~~~bash
# Đọc ID của API đang chạy, không dùng tên đoán.
api_id=$(docker compose ps -q api)
docker inspect --format '{{.Config.StopSignal}}' "$api_id"
docker inspect --format '{{json .Config.Cmd}}' "$api_id"
~~~

Với container đã xác minh đúng:

~~~bash
docker stop --timeout 15 "$api_id"
~~~

Lệnh này **stop container cụ thể**. Nó không phải thao tác orchestration của Compose để sắp xếp dependency lifecycle.

### So sánh

| Lệnh | Phạm vi |
| --- | --- |
| `docker stop CONTAINER` | Một container ID/name cụ thể. |
| `docker compose stop api` | Service API trong project hiện tại, stop containers theo Compose. |
| `docker compose down` | Dừng và remove containers/network do project quản lý; không mặc định xóa named volumes nếu không có `-v`. |
| `docker kill CONTAINER` | Gửi signal cưỡng bức theo lệnh; không phải graceful stop mặc định. |

Trong bài thực hành này **ưu tiên `docker compose stop api`**. Chỉ dùng `docker stop` để hiểu ranh giới container-level sau khi xác minh ID.

## 38. Phép thử đối chứng: application chưa có SIGTERM handler

Nếu app không xử lý SIGTERM hoặc wrapper shell giữ PID 1 mà không chuyển tín hiệu, kết quả có thể:

~~~text
docker stop API
  -> SIGTERM tới shell PID 1
  -> child app tiếp tục xử lý hoặc bị orphaned
  -> hết grace
  -> SIGKILL / exit code khác kỳ vọng
~~~

Đây là **một tình huống lý thuyết để so sánh**, không yêu cầu bạn sửa lab thành app treo rồi force-kill.

### Những nguyên nhân thực tế

- Dockerfile dùng `CMD python app.py` thay vì exec-form.
- EntryPoint script thiếu `exec "$@"`.
- App bắt tín hiệu nhưng không stop listener hoặc không flush task.
- App đang kẹt ở transaction/lock/network request dài hơn grace.
- Có process con không được shutdown/reaped đúng.
- Có orchestrator external gửi SIGTERM cùng lúc với lifecycle khác.

**Không kết luận cứ exit code `137` là lỗi shell form**; nó còn có thể liên quan OOM kill, admin kill hoặc runtime timeout. Phải xem `docker inspect .State.OOMKilled`, logs và sự kiện thật.

## 39. Cách đọc logs để không lẫn healthcheck với request nghiệp vụ

~~~bash
docker compose logs --tail 50 api backend
docker compose ps -a
~~~

Khi probes mỗi 4 giây, nếu log mỗi lần `/health/ready` có thể gây nhiễu. Code lab cố ý **không log health requests**, nhưng `docker inspect .State.Health.Log` vẫn lưu status gần đây.

### Phân loại signals

| Log hoặc metric | Diễn giải |
| --- | --- |
| `service_started role=backend` | Process backend đã listen; chưa chắc ready. |
| `service_started role=api` | Process API đã khởi động. |
| `State.Health.Status=healthy` | Healthcheck của container đạt. |
| `work_started` | Một request công việc đã bắt đầu. |
| `signal_received name=SIGTERM` | Process chính đã nhận tín hiệu. |
| `drain_start in_flight=1` | Main bắt đầu shutdown khi một request còn chạy. |
| `work_done` | Request handler hoàn tất phần công việc mô phỏng. |
| `shutdown_complete` | HTTP server/worker threads đóng trước khi process exit. |

Không in access tokens, request bodies nhạy cảm hoặc raw auth headers khi triển khai logging tương tự ở production.

## 40. Phân biệt `docker compose up --wait` với `depends_on`

Trên Compose plugin có hỗ trợ `--wait`:

~~~bash
# Tùy chọn khi muốn CLI chờ services đạt trạng thái running/healthy:
docker compose up -d --wait
~~~

`--wait` là một **tùy chọn của thao tác Compose CLI** để đợi services đạt trạng thái running/healthy phù hợp, không phải một watchdog tiếp tục chạy sau khi lệnh thoát.

| Cơ chế | Nó chờ cái gì? | Phạm vi |
| --- | --- | --- |
| `depends_on: service_started`/short form | Dependency đã start. | Quan hệ giữa services lúc Compose startup. |
| `depends_on: service_healthy` | Dependency có health status healthy. | Gating trước dependent start. |
| `docker compose up --wait` | Những services liên quan đạt running/healthy trong thời hạn/conditions CLI. | Bản thân thao tác CLI. |
| Healthcheck của Docker Engine | Probe theo chu kỳ, ghi Health status. | Trạng thái container. |
| External monitoring | SLO, latency, business correctness và dependency health. | Sau deploy và liên tục. |

**Dù CLI báo thành công, chưa chứng minh giao dịch thật của người dùng đã ổn định.** Release gate nên kiểm cả HTTP traffic, dữ liệu, metrics và stop/restart behavior.

## 41. `start_period` khác restart policy và stop grace period

Ba thuộc tính có “period” hoặc “restart” thường bị nhầm:

~~~yaml
healthcheck:
  start_period: 15s
  interval: 4s
restart: "no"
stop_grace_period: 15s
~~~

**Diễn giải:**

- `healthcheck.start_period`: grace cho thất bại health checks khi **container đang khởi động**.
- `restart`: policy của Engine khi container **exit**.
- `stop_grace_period`: khoảng thời gian cho process dừng khi **stop**.

Chúng điều khiển **ba giai đoạn khác nhau**. Tăng `start_period` không khiến Docker cho phép request `/work` hoàn tất khi stop; tăng `stop_grace_period` không làm backend ready nhanh hơn; `restart: always` không tự sửa dependency unavailable.

## 42. Nhiều replicas và tránh thundering herd

Nếu chạy nhiều API instances, mỗi probe `/health/ready` đều có thể gọi backend. Khi 100 API containers được deploy cùng lúc:

~~~text
100 API probes -> cùng một backend
                -> request bursts / timeouts
                -> nhiều API báo unhealthy
                -> external watchdog có thể restart thêm
~~~

Trong lab chỉ có **một API và một backend**. Ở production nên:

- Đo probe cost trên mỗi replica và tổng tải.
- Dùng cached/local readiness state khi phù hợp, có bounded re-evaluation.
- Không fan-out health probes tới mọi downstream hoặc chạy DB heavy queries.
- Tách liveness khỏi critical dependency readiness khi policy restart có thể gây cascade.
- Dùng jitter/backoff cho retries của các client/app, không dồn retries đồng bộ.
- Thiết kế external LB readiness routing và SLO monitoring độc lập.

**Tùy biến probe có thể thay đổi behavior của toàn cluster**, không chỉ một endpoint nhỏ. Cần rollout thử trên staging và xác minh failure modes.

## 43. Cleanup lab theo phạm vi rõ ràng

### Bước 1 — kiểm tra đúng project

~~~bash
docker context show
docker compose config --services
docker compose ps -a
docker image ls hc011demo
~~~

Kiểm tra chỉ có `backend` và `api` đúng project lab và image `hc011demo:lab` do chính mình tạo.

### Bước 2 — dừng và xóa containers/network của project

~~~bash
docker compose down
docker compose ps -a
~~~

`docker compose down` thông thường dừng/remove service containers và network do Compose quản lý. Lab không tạo volumes, không dùng bind mount. **Không thêm `-v`** vì không cần xóa dữ liệu nào.

### Bước 3 — image local

Nếu chắc chắn `hc011demo:lab` chỉ do bạn tạo cho bài và không có container nào đang dùng:

~~~bash
docker image inspect hc011demo:lab
docker image rm hc011demo:lab
~~~

Nếu xóa bị từ chối vì image còn được tham chiếu, hãy kiểm tra containers/services đang dùng; **không ép `docker image rm -f`**, không dùng `docker image prune -a` hoặc `docker system prune --volumes`.

### Bước 4 — các files lab trên host

Các file `Dockerfile`, `service.py`, `probe.py`, `compose.yaml` và `.dockerignore` chỉ nằm trong **thư mục người học tạo**; không được xóa host folders khác. Nếu còn muốn giữ evidence, lưu kết quả lệnh và các logs đã ẩn thông tin nhạy cảm vào vị trí theo policy.

### Bước 5 — trạng thái cuối

~~~bash
docker compose ps -a
docker image ls hc011demo
~~~

**Không tự xóa base image `python:3.12-alpine`**, vì các project khác có thể dùng chung.

## 44. Case study: database process chạy nhưng ứng dụng kết nối thất bại

### Bối cảnh

Một Compose project có service `db` chạy PostgreSQL và service `api` chạy ứng dụng. File Compose cũ:

~~~yaml
services:
  api:
    depends_on:
      - db
~~~

Database process container đã `running`, nhưng database còn replay recovery, chạy init scripts hoặc chưa accept connections. API start ngay, connection attempt fail và process exit.

### Phân tích

`depends_on` dạng short syntax chỉ mô tả **thứ tự start** chứ không cung cấp readiness gate cho DB. Hơn nữa, một DB container có thể báo `running` trước khi service thật ready.

### Phương án

1. DB có healthcheck **đúng engine** và không gây tải, ví dụ `pg_isready` theo ngữ cảnh PostgreSQL.
2. API dùng `depends_on: {db: {condition: service_healthy}}` nếu startup do Compose quản lý.
3. API vẫn cần bounded reconnect/backoff khi DB mất kết nối **sau startup**.
4. Không dùng healthcheck để thử bằng cách insert/delete business rows.
5. Giám sát thực tế về query errors và latency, không chỉ health state.

**Đừng gắn một câu lệnh `pg_isready` vào image không có công cụ đó** hoặc coi kết nối TCP mở là bằng chứng schema/migrations đã sẵn sàng.

## 45. Case study: healthcheck luôn healthy vì che lỗi

### Bối cảnh

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "curl -fsS http://127.0.0.1:8080/ready || true"]
~~~

API trả 503 nhưng Docker health vẫn có thể `healthy` vì shell command kết thúc 0 sau `|| true`.

### Cách sửa

- Probe cần thoát nonzero khi điều kiện không đạt.
- Dùng `curl -f`/`wget` chỉ nếu binary có thật trong image, và đặt HTTP timeout rõ.
- Với Python stdlib, dùng một script probe nhỏ như `probe.py` của lab.
- Kiểm tra bằng cách chủ động làm dependency unavailable trong **staging/lab**.
- Xem `.State.Health.Log[].ExitCode` và thực tế HTTP response; đừng chỉ đọc `docker ps`.

**Không chỉnh healthcheck chỉ để dashboard xanh**. Điều cần sửa là định nghĩa health chính xác và hệ thống phía sau, không phải che exit code.

## 46. Case study: Docker không restart container đang unhealthy

### Bối cảnh

Operator đặt:

~~~yaml
healthcheck:
  test: ["CMD", "python", "/app/probe.py"]
restart: unless-stopped
~~~

Container vẫn chạy, probe luôn fail, health là `unhealthy` trong thời gian dài. Operator tưởng `restart: unless-stopped` sẽ tự tạo container mới khi health fail.

### Nguyên nhân

Restart policy của standalone Docker Engine xử lý **container exit** theo semantics policy. **Unhealthy không phải exit**. Nếu main process vẫn chạy, Engine **không mặc định** restart container chỉ vì health status unhealthy.

### Hướng khắc phục

- Sửa/readiness cause: dependency, ports, process state, credentials, config.
- Thiết kế app có self-recovery khi dependency tạm mất.
- Thiết kế monitoring/alert hoặc orchestrator recovery policy **rõ ràng** nếu thực sự muốn thay task theo health.
- Tránh external watchdog restart liên tục tất cả services cùng lúc khi một dependency tập trung gặp sự cố.

**Điều kiện nhận biết:** `.State.Status=running` và `.State.Health.Status=unhealthy` có thể đồng thời đúng.

## 47. Case study: mọi replica trở thành unhealthy khi Redis gặp sự cố

### Bối cảnh

Một API có 200 replicas. Mỗi healthcheck gọi Redis 3 lần và kiểm tra thêm database 2 lần. Redis chậm khiến toàn bộ probes timeout; một external restart controller bắt đầu restart nhiều API containers.

### Hệ quả

- Redis vốn đang chậm lại nhận thêm hàng trăm requests/s từ probes.
- Nhiều API instances đồng loạt `unhealthy` dù vẫn có thể phục vụ chức năng không cần Redis.
- Restart liên tiếp phá connection caches và tăng áp lực khởi động.
- Khách hàng chịu downtime lớn hơn chính outage ban đầu.

### Thiết kế lại

1. Tách liveness (process health) khỏi readiness cho các chức năng phụ thuộc.
2. Phân loại **critical vs optional dependencies** theo business route.
3. Cache health state hoặc dùng probe tối thiểu, bounded timeouts và metrics riêng.
4. Không bật automatic restart do readiness fail nếu có nguy cơ cascading failure.
5. Tính tải probe theo replicas × calls / interval và kiểm tra peak bursts.
6. Dùng circuit breaker/degraded mode và bounded retry/backoff cho request thật.

**Bài học:** Healthcheck cũng tạo tải, cần có budget và failure-domain design.

## 48. Case study: rolling update cắt request vì process không dừng mềm

### Bối cảnh

Service chạy công việc HTTP có thể kéo dài 20 giây. Deploy cấu hình:

~~~dockerfile
CMD sh -c "python app.py"
~~~

và:

~~~yaml
stop_grace_period: 5s
~~~

Khi container cũ bị stop, app chưa hoàn tất request, có thể không nhận được SIGTERM đúng cách hoặc bị force-kill sau 5 giây.

### Chẩn đoán

~~~bash
docker inspect --format '{{json .Config.Cmd}}' CONTAINER_NAME
docker inspect --format '{{json .Config.Entrypoint}}' CONTAINER_NAME
docker top CONTAINER_NAME
docker logs --tail 100 CONTAINER_NAME
~~~

Đây là các lệnh **đọc** khi container còn tồn tại và được phép truy cập. Kiểm tra thêm `.State.OOMKilled`, stop timestamps và application timeouts.

### Khắc phục

- Dùng exec form để main app nhận tín hiệu phù hợp.
- Implement drain: dừng nhận việc mới, hoàn tất/ghi checkpoint việc cũ và thoát trong budget.
- Sizing `stop_grace_period` theo request deadline và shutdown overhead đã đo.
- Với long-running jobs, dùng idempotency/cancellation/requeue semantics thay vì chờ vô hạn.
- Thử nghiệm từ client side để xác minh request đang chạy hoàn tất, không chỉ đọc log `SIGTERM`.

**Stop grace period không tự gia hạn một request vô hạn**. Nếu công việc không thể dừng trong ngân sách, ứng dụng cần protocol checkpoint/retry, không chỉ tăng timeout.

## 49. Bảng troubleshooting theo triệu chứng

| Triệu chứng | Giả thuyết ưu tiên | Kiểm tra/hướng giải quyết |
| --- | --- | --- |
| `api` start trước backend ready | Dùng short `depends_on` hoặc backend thiếu healthcheck. | `docker compose config`, thêm `service_healthy` phù hợp. |
| `up -d api` cứ chờ | Backend mãi unhealthy/starting, probe lỗi. | `docker compose ps`, `logs`, `inspect .State.Health`. |
| Backend healthy quá sớm | Probe chỉ kiểm port/process, không kiểm warm up. | So `/health/live` và `/health/ready`. |
| Health luôn healthy dù HTTP 503 | Probe shell có `|| true` hoặc không kiểm exit/status. | Chạy probe thủ công, xem `ExitCode`. |
| Health luôn unhealthy | Thiếu binary, sai URL/port/path, quá timeout. | `.Config.Healthcheck` và `.State.Health.Log`. |
| Health mất thời gian lâu mới unhealthy | Interval/retries/start period/timeout. | Inspect policy, tính detection window. |
| Health ban đầu báo `starting` | Startup grace/first checks chưa success. | Quan sát readiness thực, không vội restart. |
| Health chuyển unhealthy nhưng container vẫn Up | Main process vẫn sống; restart policy không trigger bởi unhealthy. | `.State.Status` vs `.State.Health.Status`. |
| API healthy khi backend down | API probe chỉ kiểm liveness, không dependency. | Đánh giá readiness design và SLO, không chỉ health. |
| API `/live` 200, `/ready` 503 | Dependency chưa sẵn hoặc app draining. | Backend health, network, logs. |
| API không truy cập `backend` | Compose service DNS sai, backend network khác. | Đúng service name, network, endpoint. |
| API gọi backend bằng `localhost` thất bại | `localhost` của API container không phải backend. | Dùng `http://backend:8080` qua Compose network. |
| Host không truy cập backend:8080 | Backend không publish host port. | Đây là chủ đích của lab; dùng internal network. |
| Host port `18011` bị chiếm | Port conflict hoặc Docker context khác. | Chọn loopback port lab khác, kiểm `docker compose config`. |
| `curl` host không tồn tại | Tool host thiếu. | Dùng `curl.exe`/PowerShell hoặc Python client phù hợp. |
| Python probe không chạy | Source không COPY, path sai, permission. | Build logs, `docker exec` đọc file, image config. |
| API process exits ngay | Config ROLE/PORT invalid hoặc app exception. | `docker compose logs api`, `docker compose ps -a`. |
| Backend restarted nhưng API không restart | Depends_on không phải continuous restart mechanism. | Xem runtime policy và app reconnect behavior. |
| API vẫn 503 ngay sau backend start | Backend lại cần warm up 10s. | Đợi backend healthy, xem API readiness. |
| API vẫn 503 sau khi backend healthy | API DNS/network/config, timeout hoặc backend /data lỗi. | `BACKEND_URL`, container logs, internal probes. |
| `stop` không in `signal_received` | PID 1 là shell, tín hiệu khác hoặc process chết sớm. | Inspect image CMD/ENTRYPOINT, `docker top`. |
| `shutdown_complete` nhưng client lỗi | Handler đã lỗi/disconnected, timeout của client quá thấp. | Xem client HTTP result và server logs. |
| `docker stop` dẫn tới exit 137 | Force-kill timeout, OOM hoặc kill khác. | `.State.OOMKilled`, logs, stop timing, host events. |
| Graceful drain không thấy in_flight=1 | Request đã hoàn tất trước stop hoặc chưa bắt đầu. | Xem `work_started` rồi stop khi vẫn còn chạy. |
| Dừng API làm backend bị dừng | Bạn đã chạy `down`/`stop` toàn project thay vì `stop api`. | Đối chiếu command và Compose service states. |
| Có 2 instance cùng xử lý job | Rolling overlap, app không có idempotency. | Leader election/ACK/checkpoint và rollout policy. |
| Compose health policy khác file mong đợi | Có override/merge/env interpolation. | `docker compose config` với đúng project/`-f`. |
| `docker compose up --wait` không thoát | Service không đạt running/healthy hoặc CLI incompatibility. | Compose version, health logs và readiness. |
| Xóa lab ảnh hưởng project khác | Project/image name trùng, dùng prune/force rm. | Verify ownership, cleanup đúng tên/Engine. |

### Quy trình đọc evidence

1. **Đúng Engine/project?** `docker context show` và `docker compose config`.
2. **Process sống?** `docker compose ps -a` và `.State.Status`.
3. **Health policy?** `.Config.Healthcheck`.
4. **Health thực?** `.State.Health.Status` và `Health.Log[].ExitCode`.
5. **Network/dependency?** `backend` DNS, backend readiness, api readiness, TCP/HTTP timeout.
6. **Stop behavior?** PID 1, SIGTERM log, active requests, grace period, exit code.
7. **Ảnh hưởng nghiệp vụ?** Synthetic requests, error rates, latency và data integrity.
8. **Quyết định?** Fix app/health policy, tăng capacity, redesign readiness hoặc rollout/rollback theo runbook.

## 50. Quy trình CI/staging xác minh trước khi production rollout

Một pipeline không nên chỉ gọi `docker compose up -d` rồi báo deploy thành công.

~~~text
Build pinned image artifact
   |
   v
Validate Dockerfile ENTRYPOINT/CMD + permissions
   |
   v
Deploy staging Compose stack
   |
   v
Dependency health startup gate
   |
   v
App readiness + synthetic HTTP requests
   |
   v
Simulate dependency outage and recovery
   |
   v
Simulate SIGTERM with in-flight request
   |
   v
Verify logs, SLO and no data loss
   |
   v
Approve progressive production rollout
~~~

### Bộ tiêu chí PASS đề xuất

| Kiểm tra | Tiêu chí |
| --- | --- |
| Build/start | Image build thành công, process chạy non-root nếu phù hợp. |
| Healthcheck | Probe exit 0 khi ready, exit 1 khi thật sự unavailable. |
| Startup gating | Dependent không bắt đầu trước healthy dependency trong Compose flow. |
| Readiness | `/health/ready` phản ánh đúng trạng thái startup/outage. |
| Liveness | `/health/live` không bị đánh đồng với dependency readiness. |
| Runtime outage | API báo 503 có kiểm soát, không rơi vào crash/restart cascade. |
| Recovery | Backend ready trở lại, API xử lý request mới thành công. |
| Graceful stop | SIGTERM tới main process, request in-flight hoàn tất nếu trong budget. |
| Bounded behavior | Health client timeout, request deadline, stop grace rõ ràng. |
| Observability | Có status/exit/logs/metrics đủ tìm nguyên nhân. |
| Cleanup | Không xóa volumes/images ngoài project lab. |

**Không dùng kết quả của một HTTP GET đơn lẻ để chứng minh tất cả business transactions đã an toàn.** Production cần test API thực, error budgets, load và data consistency phù hợp.

## 51. Bài tập mở rộng có kiểm soát

### Bài tập 1 — tăng startup delay

Trong `compose.yaml` của **lab riêng**, đổi:

~~~yaml
STARTUP_DELAY_SECONDS: "18"
~~~

và quan sát `backend` bắt đầu với `starting` rồi có thể trải qua những failure checks tùy timing/policy. Giải thích vì sao `start_period: 15s` **không làm backend tự healthy sau 15 giây**.

Không thay biến thành một giá trị quá lớn, vì code giới hạn tối đa 120 giây; không chạy thử quá nhiều lần nếu dùng Engine chia sẻ.

### Bài tập 2 — đổi healthcheck sang liveness

Trong service `api`, nếu đổi probe path từ `/health/ready` sang `/health/live` bằng một script hoặc service-specific command, hãy dự đoán:

- Health API khi backend dừng sẽ thế nào?
- HTTP `/data` của API vẫn có thể fail không?
- Vì sao cần readiness routing/metrics riêng?

**Không thay lab chính trước khi hoàn thành phép thử outage ở mục 33–34.**

### Bài tập 3 — so sánh `service_started` và `service_healthy`

Chỉ trên project test, đổi:

~~~yaml
depends_on:
  backend:
    condition: service_started
~~~

Sau khi recreate đúng lab services, đối chiếu timestamps của backend starting, api service_started và backend healthy.

**Chú ý:** `service_started` chỉ phản ánh start order, không bảo đảm ready. Tránh sao chép cấu hình này vào production nếu dependency startup cần healthy.

### Bài tập 4 — đổi stop budget

Giữ `/work?seconds=6`; xem vì sao `stop_grace_period: 15s` tạo khoảng đệm. Chỉ trên lab disposable, có thể hạ timeout xuống **3 giây**, lặp request và quan sát khả năng bị force-kill.

Đây là **negative test có chủ đích**; client request có thể fail, không nên thực hiện trong service có dữ liệu/traffic thật.

### Bài tập 5 — kiểm soát số lượng probes

Tính:

\[
\frac{40\text{ replicas} \times 1\text{ dependency check}}{10\text{ seconds}}
=4\text{ checks/s}
\]

Sau đó giả sử readiness probe phải gọi 5 dependencies; tính lại tải và đề xuất cách giảm fan-out/cascade. Không cần chạy 40 containers để làm bài này.

## 52. Câu hỏi tự kiểm tra

**Câu 1.** Container `running` có luôn `healthy` không?

*Gợi ý:* Không; process state và Health status là hai trường khác nhau.

**Câu 2.** Healthcheck trả exit 0 nghĩa là gì?

*Gợi ý:* Probe đạt tiêu chí mà script đã định nghĩa, không tự chứng minh toàn bộ nghiệp vụ đúng.

**Câu 3.** `start_period` có làm Docker không chạy check trong thời gian grace không?

*Gợi ý:* Không. Checks vẫn được thực hiện; failure counting có grace semantics.

**Câu 4.** Nếu probe thành công sớm trong start period, failures sau có thể được tính không?

*Gợi ý:* Có.

**Câu 5.** Vì sao timeout HTTP client nên nhỏ hơn timeout của Docker healthcheck?

*Gợi ý:* Probe có cơ hội tự kết thúc rõ ràng trước khi Engine kill process.

**Câu 6.** Dùng `|| true` ở cuối health command có nguy cơ gì?

*Gợi ý:* Che exit code thất bại, tạo trạng thái healthy giả.

**Câu 7.** `/health/live` khác `/health/ready` như thế nào?

*Gợi ý:* Process liveness khác readiness phục vụ request.

**Câu 8.** `depends_on: [backend]` có đợi backend healthy không?

*Gợi ý:* Không; short form chủ yếu điều phối start order.

**Câu 9.** Cú pháp nào của Compose đợi dependency healthy trước dependent startup?

*Gợi ý:* Long syntax `depends_on.backend.condition: service_healthy`.

**Câu 10.** Khi backend chuyển unhealthy sau startup, Compose có tự restart API không?

*Gợi ý:* Không chỉ do `depends_on`.

**Câu 11.** `restart: unless-stopped` có tự restart container chỉ vì Health unhealthy không?

*Gợi ý:* Không trên standalone Engine; restart policy liên quan process lifecycle/exit.

**Câu 12.** Khi API ở trạng thái running mà `/data` trả 503 vì backend dừng, có nhất thiết là lỗi Docker network không?

*Gợi ý:* Không; dependency có thể thật sự unavailable.

**Câu 13.** Trong container API, `127.0.0.1` có trỏ tới backend container không?

*Gợi ý:* Không, đó là loopback của chính API container.

**Câu 14.** Vì sao `probe.py` gọi `127.0.0.1` lại đúng?

*Gợi ý:* Probe muốn kiểm tra HTTP process trong **chính container đang được healthcheck**.

**Câu 15.** `stop_grace_period` điều chỉnh gì?

*Gợi ý:* Thời gian runtime chờ process shutdown trước force stop, không phải health startup grace.

**Câu 16.** Vì sao exec-form `CMD ["python", ...]` thường tốt cho signals?

*Gợi ý:* Main app có thể trực tiếp là PID 1, không bị shell wrapper nuốt signal.

**Câu 17.** Python `server.shutdown()` nên được gọi từ cùng thread với `serve_forever()` không?

*Gợi ý:* Không, theo Python server API nó cần thread khác để tránh deadlock.

**Câu 18.** Trong lab, tại sao `server.daemon_threads=False` quan trọng?

*Gợi ý:* HTTP request threads không bị bỏ qua khi server đóng; main có thể chờ in-flight.

**Câu 19.** Làm sao chứng minh stop mềm đã đợi request 6 giây?

*Gợi ý:* Client nhận HTTP 200, log `work_done` trước `shutdown_complete` và process exit 0.

**Câu 20.** Nếu request đã hoàn tất trước khi gửi SIGTERM, phép thử có chứng minh in-flight drain không?

*Gợi ý:* Không; cần thấy `work_started` rồi stop trước `work_done`.

**Câu 21.** API có thể khỏe lại mà không recreate sau khi backend phục hồi không?

*Gợi ý:* Có với ứng dụng có reconnect/probe phù hợp như lab.

**Câu 22.** Docker Compose `up --wait` có phải monitor liên tục không?

*Gợi ý:* Không, nó là một tùy chọn chờ của thao tác CLI.

**Câu 23.** Một healthcheck kiểm tra 4 dependencies trên 100 replicas mỗi 5 giây tạo trung bình bao nhiêu dependency calls/s?

*Gợi ý:* Khoảng 80 calls/s, chưa tính burst/retry.

**Câu 24.** Vì sao không nên chạy healthcheck ghi một đơn hàng thử trong production?

*Gợi ý:* Side effects, tải, duplicate data và cleanup/retry khó kiểm soát.

**Câu 25.** Lệnh Docker nào cho biết `.State.Health.Log` và `.State.Status`?

*Gợi ý:* `docker inspect` trên đúng container ID.

**Câu 26.** `docker compose down` có đồng nghĩa xóa image và tất cả volumes mặc định?

*Gợi ý:* Không; tùy options/resources, đừng tự thêm `-v` hoặc prune.

## 53. Checklist thực hành và triển khai an toàn

- [ ] Đã xác định Docker context/Engine lab được phép.
- [ ] Project `hc011demo` và image tag `hc011demo:lab` không trùng tài nguyên người khác.
- [ ] File `service.py`, `probe.py`, `Dockerfile`, `compose.yaml` và `.dockerignore` được tạo đúng thư mục lab.
- [ ] Image build thành công trước khi service `api` tham chiếu image local.
- [ ] Process chạy bằng UID không đặc quyền và root filesystem read-only trong lab.
- [ ] Không publish backend port, không có host volumes/secrets/Docker socket mounts.
- [ ] API host port chỉ bind `127.0.0.1`.
- [ ] Healthcheck command có binary thực tồn tại trong image.
- [ ] Probe là read-only, không ghi dữ liệu nghiệp vụ hoặc chạy migration.
- [ ] Probe có bounded HTTP timeout nhỏ hơn Docker health timeout.
- [ ] Probe trả exit code 0/1 theo HTTP/readiness thực; không dùng `|| true`.
- [ ] Đã phân biệt `running` và `starting`/`healthy`/`unhealthy`.
- [ ] `start_period` được hiểu đúng là failure grace, không phải delay probes.
- [ ] `interval`, `timeout`, `retries` có lý do theo startup/SLO.
- [ ] Backend delayed readiness được quan sát bằng HTTP và Docker Health.
- [ ] Compose long-form `depends_on.service_healthy` đã được kiểm tra qua `docker compose config`.
- [ ] API khởi động sau backend healthy khi Compose gate được áp dụng.
- [ ] Hiểu dependency gating không xử lý runtime outages liên tục.
- [ ] Khi backend dừng, API `/live` vẫn có thể 200 còn `/ready`/`/data` là 503.
- [ ] Đã quan sát API còn `running` nhưng có thể `unhealthy`.
- [ ] Không nhầm `restart` policy với restart khi healthy/unhealthy.
- [ ] Backend phục hồi, API xử lý request mới thành công.
- [ ] Có bounded retry/backoff/circuit breaker design cho production dependencies.
- [ ] Biết `localhost` khác nhau theo network namespace/container.
- [ ] Exec-form CMD/ENTRYPOINT giúp main app nhận stop signal.
- [ ] App có handler SIGTERM ngắn, đặt drain flag và cleanup ngoài handler.
- [ ] Đã phân biệt `stop_grace_period` với `start_period`.
- [ ] Có stop budget đủ cho request/job deadline và cleanup.
- [ ] Test stop in-flight thực sự chồng lên một request chưa hoàn tất.
- [ ] Log `work_done` xuất hiện trước `shutdown_complete` khi graceful drain đạt.
- [ ] Có client-side confirmation, không chỉ dựa vào logs.
- [ ] Không mặc định healthcheck success = business SLO success.
- [ ] Có external monitoring/error budget và phương án alerting phù hợp.
- [ ] Đã đánh giá probe load/fan-out khi tăng số replicas.
- [ ] Không thiết kế external watchdog gây restart cascade.
- [ ] Không dùng healthcheck gửi data writes, emails hoặc payments.
- [ ] Không dùng `docker kill`/`down -v`/`prune` tùy tiện khi thử nghiệm.
- [ ] Chỉ dọn đúng containers/network và image lab do chính mình tạo.
- [ ] Có ghi kết quả lab thực tế hoặc đánh dấu rõ các output chỉ là dự kiến.
- [ ] Khi đưa vào CI, có test dependency outage, recovery và graceful SIGTERM.
- [ ] Khi đưa vào production, xét thêm load balancer drain, DB/queue semantics, worker idempotency và rollout rollback.

## 54. Tổng kết

**Healthcheck, điều phối phụ thuộc và dừng mềm giải quyết ba thời điểm khác nhau trong vòng đời ứng dụng Docker.** Healthcheck cho biết một phép kiểm bên trong container có thành công không; `depends_on.condition: service_healthy` giúp Compose **đợi dependency ready lúc khởi động**; còn `SIGTERM` cùng `stop_grace_period` và ứng dụng graceful shutdown giúp container **dừng khi không làm mất công việc đang xử lý trong ngân sách cho phép**.

Một container có thể `running` và `unhealthy`. Một backend outage sau startup không tự làm Compose restart tất cả dependents. Một app có healthcheck 200 cũng có thể vẫn trả lỗi nghiệp vụ. Vì thế việc thiết kế health cần tách **liveness, readiness, startup**, đo tải probes và dùng quan sát traffic/SLO bên ngoài.

Lab với hai services Python giúp kiểm chứng cụ thể: backend delayed readiness 10 giây; api chỉ bắt đầu sau `service_healthy`; backend outage khiến api `/ready`/`/data` trả 503 trong khi process còn chạy; backend phục hồi cho phép API healthy trở lại; và in-flight request được xử lý xong khi app nhận SIGTERM nhờ exec-form CMD, drain flag, `ThreadingHTTPServer` đóng có kiểm soát cùng grace period 15 giây.

**Quy trình cần nhớ:** **build image → kiểm Compose model → start backend → theo dõi Health → start API theo điều kiện → thử traffic → mô phỏng dependency outage/recovery → dừng API với request đang chạy → kiểm logs/exit code → cleanup đúng scope**.

## Tài liệu tham khảo chính thức

- [Docker Docs — Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck): exit codes, `start_period`, `interval`, `timeout`, `retries` và trạng thái healthy/unhealthy.
- [Docker Docs — Compose Specification services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck): `healthcheck.test`, `interval`, `timeout`, `retries`, `start_period` và overrides.
- [Docker Docs — Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_started`, `service_healthy` và giới hạn start order.
- [Docker Docs — Compose Specification services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on): short/long syntax, `restart` trong quan hệ dependency.
- [Docker Docs — Compose Specification services: stop_grace_period](https://docs.docker.com/reference/compose-file/services/#stop_grace_period): grace period khi stop container.
- [Docker Docs — Compose Specification services: stop_signal](https://docs.docker.com/reference/compose-file/services/#stop_signal): stop signal do Compose xác định.
- [Docker Docs — Docker container restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/): restart theo process lifecycle và policy.
- [Docker Docs — Docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, timeout và force stop sau grace.
- [Docker Docs — Docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `State`, `Health`, `HostConfig.RestartPolicy` và metadata.
- [Docker Docs — Docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): quan sát stdout/stderr của ứng dụng.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--wait` và tạo/chạy services.
- [Docker Docs — Docker Compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/): stop services mà không remove containers.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): stop/remove project resources và tùy chọn volumes.
- [Docker Docs — Container networking](https://docs.docker.com/engine/network/): loopback, bridge networks, DNS service discovery.
- [Docker Docs — Dockerfile ENTRYPOINT/CMD](https://docs.docker.com/reference/dockerfile/#entrypoint): exec/shell form, PID 1 và signal forwarding.
- [Docker Build Check — JSONArgsRecommended](https://docs.docker.com/reference/build-checks/json-args-recommended/): rủi ro shell-form process signals.
- [Python — http.server documentation](https://docs.python.org/3/library/http.server.html): `BaseHTTPRequestHandler` và `ThreadingHTTPServer`; cảnh báo không dùng trực tiếp public production.
- [Python — socketserver documentation](https://docs.python.org/3/library/socketserver.html): `BaseServer.shutdown()`, `serve_forever()`, `ThreadingMixIn.daemon_threads` và `block_on_close`.
- [Python — signal documentation](https://docs.python.org/3/library/signal.html): xử lý `SIGTERM`, handlers và main thread.
