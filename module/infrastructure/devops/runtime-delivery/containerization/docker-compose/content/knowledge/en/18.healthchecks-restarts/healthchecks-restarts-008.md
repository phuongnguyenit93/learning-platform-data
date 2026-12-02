# Chọn restart policy theo yêu cầu và hiểu tác động khi dừng thủ công

> **Chương:** Sức khỏe và khởi động lại  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck. Thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một API đang chạy bất ngờ bị lỗi và tiến trình chính thoát. Docker có thể tự khởi động lại container, nhưng việc có nên làm vậy không phụ thuộc vào **loại workload** và **lý do tiến trình kết thúc**. Một worker nền cần tiếp tục xử lý job có thể hưởng lợi từ tự khởi động lại; một job migration đã hoàn tất thành công thì **không nên** chạy lại vô hạn; còn container được người vận hành cố ý dừng để bảo trì cần được tôn trọng.

Trong Docker Compose, trường `services.<service>.restart` cấu hình chính sách tự khởi động lại container của **Docker Engine**. Các giá trị phổ biến là `"no"`, `on-failure`, `always` và `unless-stopped`. Chúng phản ứng khác nhau với **exit code**, **dừng thủ công**, **daemon khởi động lại** và **container bị xóa**. Quan trọng hơn: một container chuyển trạng thái healthcheck sang **`unhealthy` không đồng nghĩa tiến trình chính đã thoát**, nên restart policy thông thường **không tự restart container chỉ vì healthcheck thất bại**.

Bài này trình bày ma trận quyết định, cách quan sát trạng thái thực tế bằng Compose và Docker CLI, cùng một bài lab Alpine có thể tái tạo. Mọi ví dụ dùng dữ liệu giả, không dùng mật khẩu hay tài nguyên production.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả rõ ý nghĩa của `restart: "no"`, `on-failure[:max-retries]`, `always` và `unless-stopped`.
2. Phân biệt tiến trình chính **thoát mã 0**, **thoát khác 0**, bị Docker **stop thủ công**, hoặc container bị **remove/down**.
3. Giải thích vì sao `always` và `unless-stopped` có hành vi khác nhau sau khi người vận hành dừng container rồi Docker daemon khởi động lại.
4. Phân biệt **restart policy**, **healthcheck**, **`depends_on`**, **`deploy.restart_policy`** và **`depends_on.<service>.restart`**.
5. Thiết kế policy phù hợp cho API, worker, database, migration job, test runner và tác vụ batch.
6. Kiểm chứng chính sách thực tế bằng `docker compose ps -a`, `docker inspect`, `docker compose logs` và `docker compose config`.
7. Xử lý restart loop một cách an toàn, tránh lạm dụng restart để che lỗi ứng dụng, cấu hình, secret hoặc storage.

**Điều kiện:** Docker Engine hoặc Docker Desktop cùng Docker Compose V2 hoạt động:

```bash
docker compose version
docker version
```

Các ví dụ sử dụng Linux container `alpine:3.20` và chạy trên một Docker Engine/Compose project. Nếu không có image trong cache, lần đầu thực hành có thể cần tải image từ registry.

## 2. Restart policy kiểm soát đối tượng nào?

### 2.1. Docker theo dõi tiến trình chính của container

Container chạy một **tiến trình chính (PID 1 theo PID namespace của nó)**. Khi tiến trình chính kết thúc, container đi tới trạng thái `exited` và Docker có một **exit code**. Chính sách restart của Docker Engine có thể quyết định liệu container đó có được khởi động lại hay không.

```text
Docker Compose tạo container
              |
              v
      Process chính chạy
              |
       +------+------+
       |             |
    Tiếp tục       Kết thúc
     chạy          |
       |        Exit code
       |         /     \
       |        0      != 0
       |         \     /
       |          v   v
       |    Docker Engine xét
       |      restart policy
       |          |
       |     +----+----+
       |     |         |
       |  Restart   Giữ trạng thái
       |  container    exited
       |
       +--> Healthcheck có thể chuyển healthy/unhealthy
            NHƯNG không phải sự kiện tiến trình chính kết thúc
```

Docker Engine quản lý chính sách restart của **container hiện có**. Compose khai báo policy cho service, rồi cấu hình nó khi tạo/cập nhật container. Điều này không đồng nghĩa Compose có một bộ điều phối giám sát sức khỏe và tự thay thế container hỏng như một nền tảng orchestration đầy đủ.

### 2.2. Exit code không phải nguyên nhân lỗi đầy đủ

| Tín hiệu | Có thể kết luận | Không được suy quá mức |
|---|---|---|
| `exited (0)` | Tiến trình chính kết thúc với mã 0 | Chưa chứng minh job đã tạo kết quả đúng; script có thể nuốt lỗi |
| `exited (1)`, `exited (42)`... | Tiến trình chính kết thúc khác 0 | Không tự biết lỗi do database, secret hay ứng dụng; cần logs |
| `exited (137)` | Tiến trình bị SIGKILL trong bối cảnh Linux thường gặp | Không tự kết luận luôn là OOM; có thể bị `kill -9` hoặc hết thời gian dừng |
| `unhealthy` | Healthcheck đã thất bại theo cấu hình | Tiến trình chính có thể vẫn chạy; restart policy không mặc nhiên kích hoạt |
| `restarting` | Docker đang thực hiện vòng tự khởi động lại | Không đồng nghĩa ứng dụng phục hồi thành công |
| `exited` sau `docker compose stop` | Đã có thao tác dừng có chủ đích | Không xem đây là crash cần Engine lập tức restart |

Để xác định nguyên nhân chính xác, cần kết hợp logs, trạng thái container, mã thoát và thông tin tài nguyên/cấu hình. Restart policy chỉ phản ứng với một phần của bức tranh.

## 3. Bốn chính sách restart trong Compose

### 3.1. `restart: "no"` — không tự khởi động lại

```yaml
services:
  task:
    image: alpine:3.20
    command: ["sh", "-c", "echo finished; exit 0"]
    restart: "no"
```

Container không được Docker Engine tự khởi động lại theo chính sách này, dù process kết thúc mã 0 hay khác 0. Đây cũng là **giá trị mặc định** nếu bạn không khai báo policy khác.

Sử dụng cho:

- Job migration, seed dữ liệu, bootstrap có exit code rõ ràng.
- Test runner hoặc công cụ kiểm tra cấu hình chỉ cần chạy một lượt.
- Tác vụ thủ công mà lỗi cần được báo cho CI/người vận hành thay vì tự lặp vô hạn.

**Đặt `"no"` trong dấu nháy** để tránh một số YAML parser theo quy tắc cũ hiểu `no` là boolean thay vì chuỗi.

### 3.2. `restart: on-failure` — chỉ khi thoát khác 0

```yaml
services:
  batch:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 12; exit 42"]
    restart: on-failure
```

Docker chỉ tự restart khi tiến trình chính kết thúc với **exit code khác 0**, theo điều kiện và cơ chế của Docker Engine. Nếu job kết thúc `0`, container không bị tự chạy lại.

Có thể giới hạn số lần thử lại:

```yaml
services:
  batch:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 12; exit 42"]
    restart: "on-failure:2"
```

`on-failure:2` cho phép tối đa **hai lần restart tự động** sau những lần chạy thất bại, theo bộ đếm và quy tắc restart manager của Docker Engine. Đừng hiểu số `2` là “hai lần chạy tổng cộng”; thông thường có **lần chạy ban đầu** và các lần restart tương ứng. Nếu công việc có tác động phụ (gửi email, thanh toán, cập nhật schema), mỗi lần thử lại vẫn có thể **thực thi lại toàn bộ command**.

Chọn `on-failure` khi cần retry do lỗi thoáng qua **và công việc có tính idempotent hoặc có cơ chế chống trùng tác động**. Không dùng nó như lời giải mặc định cho migration có nguy cơ ghi dữ liệu một phần.

### 3.3. `restart: always` — tiếp tục chạy cả khi thoát 0

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 30; exit 0"]
    restart: always
```

Khi container được Docker theo dõi và tiến trình chính dừng, policy `always` sẽ tìm cách khởi động lại **kể cả khi exit code là 0**. Điều này phù hợp với một service được kỳ vọng **chạy liên tục**: một process thoát sớm, dù báo mã 0, vẫn có thể được coi là bất thường về mặt vận hành.

Nhưng `always` **không có nghĩa Docker sẽ chống lại lệnh stop thủ công ngay tức thì**. Docker nhận biết việc dừng có chủ đích và tạm bỏ qua restart policy. Trên Docker Engine, container `always` đã bị người vận hành dừng thủ công có thể được khởi động lại khi **Docker daemon khởi động lại**, hoặc khi người vận hành start container.

Vì vậy hãy cân nhắc `always` nếu muốn container phục hồi sau một lần daemon restart, **kể cả khi trước đó nó được stop thủ công**. Đây cũng chính là rủi ro trong bảo trì: một service đã cố ý dừng có thể chạy lại sau reboot/daemon restart.

### 3.4. `restart: unless-stopped` — tương tự always, nhưng tôn trọng stop thủ công

```yaml
services:
  worker:
    image: alpine:3.20
    command: ["sh", "-c", "sleep 30; exit 0"]
    restart: unless-stopped
```

Với container đang chạy bình thường, `unless-stopped` sẽ restart khi tiến trình chính kết thúc, tương tự `always`. Khác biệt chính xuất hiện khi bạn **cố ý stop** container:

- Docker không tự restart ngay sau `docker compose stop worker`.
- Sau khi daemon khởi động lại, container đã được **stop thủ công** theo `unless-stopped` vẫn được giữ dừng, thay vì tự chạy lại như `always`.
- Một lệnh start tường minh của người vận hành/Compose có thể đưa container chạy trở lại.

Đối với service cần chạy liên tục nhưng phải **giữ trạng thái bảo trì/dừng có chủ đích** qua việc restart daemon, `unless-stopped` thường là lựa chọn phù hợp.

### 3.5. Cú pháp nằm ở đâu?

```yaml
services:
  api:
    image: example/api:release
    restart: unless-stopped

  migration:
    image: example/api:release
    command: ["run-migrations"]
    restart: "no"
```

Đây là **đoạn minh họa**, không phải file Compose lab có thể chạy vì các image `example/...` không được cung cấp. Trường `restart` đặt **cùng cấp** với `image`, `command`, `environment` và `healthcheck` bên dưới mỗi service.

Không đặt `restart` ở cấp root của `compose.yaml` rồi kỳ vọng nó tự áp dụng cho tất cả service.

## 4. Ma trận chọn policy theo sự kiện

Giả định container đang được Docker Engine quản lý với policy tương ứng, và chưa bị remove:

| Sự kiện | `"no"` | `on-failure` | `always` | `unless-stopped` |
|---|---|---|---|---|
| Tiến trình chính **exit 0** | Không restart | Không restart | Tự restart | Tự restart |
| Tiến trình chính **exit khác 0** | Không restart | Tự restart (theo giới hạn nếu có) | Tự restart | Tự restart |
| Người vận hành **`docker compose stop`** | Giữ dừng | Giữ dừng | Giữ dừng ở thời điểm stop | Giữ dừng ở thời điểm stop |
| Docker daemon khởi động lại sau một lần **manual stop** | Giữ dừng | Không tự restart chỉ vì daemon start | Có thể tự chạy lại | **Vẫn giữ dừng** |
| Docker daemon khởi động lại khi service trước đó đang chạy | Không được bảo đảm tự start | Không dùng để phục hồi daemon restart | Có cơ chế tự khởi động lại | Có cơ chế tự khởi động lại |
| Healthcheck báo **unhealthy**, process còn chạy | Không restart | Không restart | **Không restart do healthcheck** | **Không restart do healthcheck** |
| `docker compose down` xóa container | Container bị xóa | Container bị xóa | Container bị xóa | Container bị xóa |

**Giới hạn của bảng:**

1. Các hàng về daemon restart mô tả Docker Engine với cơ chế restart policy thông thường. Hành vi thực tế còn phụ thuộc service/daemon, container đã từng được start thành công hay chưa, nền tảng và các sự cố hệ thống.
2. Chính sách restart chỉ có tác dụng **sau khi Docker giám sát container chạy thành công**. Tài liệu Docker nêu mốc container chạy được khoảng **10 giây** để được coi là khởi động thành công. Không xây thiết kế dựa vào một restart loop tức thì của process lỗi cấu hình ngay từ microsecond đầu.
3. Docker có thể dùng **độ trễ tăng dần (backoff)** giữa các lần thử. Không xem mỗi lần restart là xảy ra tức thời hoặc với khoảng cách cố định.
4. `on-failure` **không** phải cơ chế tự khởi chạy container chỉ vì Docker daemon vừa restart.
5. `docker compose up -d` là **lệnh chủ động** khởi động/tạo service. Nó có thể làm một service đang stopped chạy lại, dù policy của service không tự làm điều đó. Đừng nhầm thao tác người vận hành này với quyết định restart tự động của Engine.

## 5. Manual stop là một tín hiệu vận hành, không phải crash

### 5.1. `docker compose stop` hoạt động thế nào?

```bash
docker compose stop api
docker compose ps -a
```

Với Compose service `api` đã tồn tại, `stop` yêu cầu Docker dừng container **mà không xóa container**. Docker thường gửi stop signal (thường SIGTERM trên Linux, có thể được image/service tùy chỉnh) rồi đợi grace period trước khi buộc dừng nếu cần.

Khi người vận hành chủ động stop, restart policy được **bỏ qua tại thời điểm đó**. Nếu không, policy `always` sẽ lập tức chống lại ý định bảo trì và tạo vòng “stop rồi tự start”, điều Docker tránh theo thiết kế.

Phân biệt một số lệnh:

| Lệnh | Tác động chính |
|---|---|
| `docker compose stop SERVICE` | Dừng **container hiện có**, không remove |
| `docker compose start SERVICE` | Start lại container đã dừng, **không** tạo lại từ cấu hình mới |
| `docker compose restart SERVICE` | Dừng rồi start lại service container theo lệnh; **không** tự áp cấu hình YAML/env mới |
| `docker compose up -d SERVICE` | Đưa service về trạng thái chạy; có thể tạo/recreate nếu cấu hình hoặc image thay đổi |
| `docker compose down` | Dừng và **xóa container/network** của project; restart policy của container bị xóa không còn đối tượng để tác động |
| `docker compose pause` | Tạm dừng process trong container; không phải sự kiện process exit |
| `docker compose kill` | Gửi tín hiệu trực tiếp; không thay thế quy trình dừng graceful thông thường |

Chú ý: mã thoát do một lần stop/kill có thể khác 0 trong một số bối cảnh. Nhưng một lệnh **manual stop** không nên được hiểu như một app crash chỉ vì exit code khác 0; restart manager có logic nhận biết thao tác dừng có chủ đích.

### 5.2. Khác biệt thực tế giữa always và unless-stopped khi bảo trì

Ví dụ bạn tạm ngừng một worker để bảo trì database:

```bash
docker compose stop worker
```

- Với `restart: always`: worker **không bật lại ngay** sau lệnh stop. Nhưng nếu Docker daemon sau đó restart, container có thể **được bật lại**, bất chấp ý định duy trì trạng thái dừng ban đầu.
- Với `restart: unless-stopped`: worker được giữ ở trạng thái dừng thủ công **kể cả sau daemon restart**.
- Với `restart: on-failure`: daemon restart không phải một lần job fail cần retry; đừng dùng policy này nếu mục tiêu là tự hồi phục service sau reboot.

Nếu yêu cầu bảo trì bắt buộc worker phải tiếp tục dừng đến khi có quyết định rõ ràng, dùng `unless-stopped` hoặc cơ chế kiểm soát deploy/feature flag rõ ràng; không chỉ dựa vào việc “đã chạy stop một lần” với `always`.

### 5.3. `down` khác stop: không có container để restart

```bash
docker compose down
```

`down` xóa container của Compose project. Docker daemon không thể áp một restart policy của **container đã bị xóa** sau đó. Bạn phải tạo/start service trở lại bằng `docker compose up` hoặc quy trình triển khai tương đương.

`down` mặc định không xóa named volume, nhưng có thể làm mất dữ liệu trong **writable layer** của container. **Không** thêm `-v` vào `down` trên stack có PostgreSQL hoặc dữ liệu quan trọng nếu không có chủ đích xóa volume.

## 6. Healthcheck không phải restart trigger

### 6.1. Hai trục trạng thái khác nhau

Container có ít nhất hai loại tín hiệu cần phân biệt:

- **Process/container state:** `created`, `running`, `restarting`, `exited` và các trạng thái liên quan.
- **Health status** (nếu có `healthcheck`): `starting`, `healthy`, `unhealthy`.

Một container có thể cùng lúc **`running` + `unhealthy`**. Trường `restart: always` hay `unless-stopped` không có nhiệm vụ mặc định tự giết/restart container chỉ vì `unhealthy`.

```yaml
services:
  probe:
    image: alpine:3.20
    command: ["sleep", "3600"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 3s
      timeout: 2s
      retries: 2
```

Trong ví dụ, process `sleep` vẫn chạy, nhưng healthcheck luôn trả mã 1. Container sẽ bị đánh dấu `unhealthy` sau các lần thử theo chính sách healthcheck, **không tự restart chỉ vì lý do đó**. Đây là hành vi khác với process `sleep` thoát mã 1.

### 6.2. Vì sao không nên ép restart theo mọi healthcheck failure?

Một probe có thể thất bại vì:

- Database hoặc mạng bên ngoài tạm mất kết nối.
- Hệ thống đang quá tải, phản hồi chậm hơn `timeout`.
- Lệnh healthcheck sai đường dẫn hoặc image không có `curl`/`wget`.
- Lỗi quyền đọc file hoặc sai cấu hình probe.

Restart ngay có thể khiến sự cố tệ hơn: cắt các request đang xử lý, tăng tải lên dependency hoặc lặp lại job chưa an toàn. Healthcheck cần đo đúng **readiness/liveness mục tiêu**, và quyết định tự phục hồi phải do cơ chế có hợp đồng rõ ràng thực hiện. Với một hệ thống giám sát/điều phối bên ngoài, có thể có quy tắc khác; **Compose local không tự tạo controller như vậy**.

### 6.3. `depends_on.condition: service_healthy` khác restart

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy
```

Điều kiện này giúp Compose chờ `db` healthy **trước khi start `api`** trong luồng phụ thuộc tương ứng. Nó **không** yêu cầu Docker Engine restart `db` nếu healthcheck fail về sau, cũng **không tự bảo đảm** `api` sẽ tự restart khi `db` trở lại healthy.

Ứng dụng vẫn cần xử lý mất kết nối ở runtime: retry có giới hạn, timeout, reconnect, circuit breaker và healthcheck phục vụ mục tiêu giám sát.

## 7. Phân biệt các từ `restart` xuất hiện ở nhiều nơi

### 7.1. `services.<name>.restart`: chính sách của container

```yaml
services:
  api:
    image: example/api:demo
    restart: unless-stopped
```

Đây là chủ đề chính của bài: quyết định Docker Engine tự restart container khi process dừng như thế nào.

### 7.2. `depends_on.<dependency>.restart`: hành vi khi Compose cập nhật dependency

```yaml
services:
  api:
    image: example/api:demo
    depends_on:
      db:
        condition: service_healthy
        restart: true
```

`depends_on.db.restart: true` là thuộc tính khác: Compose có thể restart service **phụ thuộc** `api` sau một số thao tác **Compose chủ động cập nhật/restart `db`**. Nó không phải “mỗi khi `db` tự restart vì crash, Compose chắc chắn restart `api`”.

### 7.3. `deploy.restart_policy`: bối cảnh triển khai khác

Compose Deploy Specification có cấu trúc như:

```yaml
services:
  api:
    image: example/api:demo
    deploy:
      restart_policy:
        condition: on-failure
        delay: 5s
        max_attempts: 3
```

Đây là chính sách trong **mô hình triển khai**, có thể áp dụng khác nhau giữa runtime và công cụ orchestration. Không coi `deploy.restart_policy` là bản sao cú pháp hoàn toàn tương đương với `restart: "on-failure:3"` trên mọi phiên bản Docker Compose local/Swarm/triển khai khác. Chọn đúng cơ chế cho runtime đích và kiểm tra kết quả thực tế.

### 7.4. `docker compose restart`: một lệnh điều khiển, không phải policy

```bash
docker compose restart api
```

Lệnh này do người vận hành gọi **ngay lúc đó**. Nó không tự quyết định tương lai container nên restart khi exit 0/1, và không tự áp những thay đổi `environment`/`env_file` hoặc cấu hình Compose mới. Khi thay policy/biến môi trường, hãy xem xét `docker compose up -d` để Compose áp lại cấu hình và recreate khi cần, thay vì cho rằng `restart` đã nạp YAML mới.

## 8. Ma trận chọn restart policy cho từng workload

| Loại service | Gợi ý ban đầu | Vì sao | Điều kiện bổ sung |
|---|---|---|---|
| API HTTP chạy liên tục | `unless-stopped` hoặc `always` | Cần tiếp tục phục vụ khi process vô tình thoát | Readiness, graceful shutdown, retry DB, giám sát |
| Worker queue liên tục | `unless-stopped` | Chạy nền nhưng cần tôn trọng dừng bảo trì | Job idempotent/ack đúng, chống xử lý trùng, backpressure |
| Database trong Compose dev/test | `unless-stopped` (khi thích hợp) | Hữu ích khi tiến trình dừng bất ngờ | **Named volume**, healthcheck, backup; tránh nhầm restart với phục hồi dữ liệu |
| Migration/bootstrap one-shot | **`"no"`** | Thành công phải để lại exit 0, thất bại cần quan sát | `service_completed_successfully` cho dependent, migration version/lock |
| Batch có thể retry an toàn | `"on-failure:3"` hoặc retry orchestration được thiết kế | Hạn chế số lần thử khi process lỗi | Idempotency, timeout, alert và cơ chế dừng |
| Integration test runner một lần | **`"no"`** | Cần giữ exit code để CI nhận biết pass/fail | CI kiểm tra exit code/artefact, cleanup |
| Export/backup job thủ công | **`"no"`** trừ khi có retry được thiết kế | Không tự chạy lại một job có tác động lớn | Kiểm tra tính nhất quán, khóa, lịch và retention |
| Sidecar phục vụ lâu dài | `unless-stopped` tùy vòng đời owner | Hỗ trợ app chạy liên tục | Owner dependency, mạng/volume phù hợp, restart phối hợp |
| Agent giám sát host | `always` trong trường hợp cần hồi phục sau daemon restart dù đã dừng | Theo yêu cầu vận hành cụ thể | Hiểu rõ rủi ro tự chạy lại sau stop thủ công |

**Không có một policy “tốt nhất” cho mọi service.** Câu hỏi chính là “Nếu process kết thúc, việc chạy lại command có an toàn và có đúng kỳ vọng không?”. Một process chạy 24/7 khác bản chất với một job khởi tạo hữu hạn.

### 8.1. Ví dụ stack có nhiều policy

```yaml
services:
  db:
    image: postgres:16-alpine
    restart: unless-stopped
    volumes:
      - db_data:/var/lib/postgresql/data
    # Cần môi trường khởi tạo, secret và healthcheck riêng.

  init:
    image: example/app:demo
    command: ["run-migrations"]
    restart: "no"
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/app:demo
    restart: unless-stopped
    depends_on:
      init:
        condition: service_completed_successfully

volumes:
  db_data: {}
```

Đây là **minh họa kiến trúc**, không phải file chạy được do image `example/app:demo` và cấu hình DB chưa đầy đủ. Ý chính: job init hữu hạn không được restart vô hạn; API cần khả năng tự hồi phục; DB cần storage bền vững và readiness riêng.

## 9. Bài lab: quan sát exit code, manual stop và unhealthy

Bài lab chạy **chỉ với Alpine**, không cần PostgreSQL, secrets, volume hay truy cập dịch vụ mạng. Các command được chọn để bạn quan sát sự khác nhau giữa policy, thay vì dùng một ứng dụng thật có thể làm mất dữ liệu.

### 9.1. Cấu trúc dự án

Tạo thư mục `compose-restart-policy-lab` và file `compose.yaml` bên trong:

```text
compose-restart-policy-lab/
  compose.yaml
```

### 9.2. File `compose.yaml` hoàn chỉnh

```yaml
name: compose-restart-policy-lab

services:
  no_restart:
    image: alpine:3.20
    command: ["sh", "-c", "echo NO_RESTART_RUN; sleep 12; exit 42"]
    restart: "no"

  limited_retry:
    image: alpine:3.20
    command: ["sh", "-c", "echo LIMITED_RETRY_RUN; sleep 12; exit 42"]
    restart: "on-failure:2"

  success:
    image: alpine:3.20
    command: ["sh", "-c", "echo SUCCESS_RUN; sleep 12; exit 0"]
    restart: on-failure

  always_loop:
    image: alpine:3.20
    command: ["sh", "-c", "echo ALWAYS_RUN; sleep 12; exit 0"]
    restart: always

  unless_loop:
    image: alpine:3.20
    command: ["sh", "-c", "echo UNLESS_RUN; sleep 12; exit 0"]
    restart: unless-stopped

  unhealthy_probe:
    image: alpine:3.20
    command: ["sleep", "3600"]
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 3s
      timeout: 2s
      retries: 2
      start_period: 0s
```

**Vì sao dùng `sleep 12`?** Docker có quy tắc về việc container phải được coi là đã khởi động thành công trước khi restart policy có tác dụng. Dùng thời gian chạy đủ dài giảm khả năng bài thử bị sai do một tiến trình chết gần như ngay lập tức. **Đây không phải đề xuất đặt sleep 12 giây trong ứng dụng production.**

**Kỳ vọng theo từng service:**

| Service | Exit của process | Policy | Điều cần quan sát |
|---|---|---|---|
| `no_restart` | `42` | `"no"` | Chạy một lượt rồi `exited (42)` |
| `limited_retry` | `42` | `"on-failure:2"` | Có restart theo số lần giới hạn rồi dừng |
| `success` | `0` | `on-failure` | Kết thúc thành công, **không** restart |
| `always_loop` | `0` sau mỗi 12 giây | `always` | Vẫn restart dù exit 0 |
| `unless_loop` | `0` sau mỗi 12 giây | `unless-stopped` | Vẫn restart dù exit 0, cho đến khi stop thủ công |
| `unhealthy_probe` | Process `sleep` còn chạy | `unless-stopped` | Healthcheck thành `unhealthy` nhưng **không** tự restart |

**Giới hạn lab:** `always_loop` và `unless_loop` sẽ lặp lại liên tục cho tới khi bạn chủ động stop/down. Chỉ chạy trong project riêng và **dọn dẹp ngay khi quan sát xong**; không bỏ những vòng lặp này chạy trên máy dùng chung.

### 9.3. Kiểm tra model và khởi động

Trong thư mục lab:

```bash
docker compose config --quiet
docker compose config
docker compose up -d
docker compose ps -a
```

`config --quiet` giúp phát hiện lỗi YAML/cú pháp; `config` cho bạn xem chính sách cuối cùng sau khi Compose chuẩn hóa. Sau khi bắt đầu, các process tồn tại đủ lâu để Docker quan sát chính sách restart.

Chạy lại:

```bash
docker compose ps -a
docker compose logs --no-color --tail=50
```

Đừng kỳ vọng mọi service có trạng thái cố định ngay lập tức: kết quả phụ thuộc **thời điểm** chạy lệnh. `limited_retry` còn có thể đang ở lần thử tiếp theo; `always_loop` có thể ở trạng thái `running` hoặc `restarting`; `unhealthy_probe` ban đầu là `starting` trước khi chuyển `unhealthy`.

### 9.4. Quan sát limited retry và exit code

```bash
docker compose ps -a no_restart limited_retry success
docker compose logs --no-color limited_retry
```

Sau khi các lượt chạy của `limited_retry` kết thúc, số lần restart tự động dự kiến bị giới hạn theo `on-failure:2`. Output logs có thể có nhiều dòng `LIMITED_RETRY_RUN` (một cho mỗi lần command được thực thi).

Để inspect thông tin Engine thực tế, lấy container ID:

```bash
docker compose ps -a -q limited_retry
```

Thay `CONTAINER_ID` bằng ID vừa thấy:

```bash
docker inspect --format 'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}}' CONTAINER_ID
```

Kỳ vọng `policy=on-failure`, `max=2`, bộ đếm restart tăng theo số lần đã restart tự động và container có trạng thái cuối phù hợp sau khi hết lượt. **Số lần có thể khác ở thời điểm quan sát**, nên phải xem cả logs và thời gian.

### 9.5. Chứng minh exit 0 và restart policy khác nhau

```bash
docker compose logs --no-color success always_loop unless_loop
docker compose ps -a success always_loop unless_loop
```

Trong ví dụ:

- `success` có một dòng `SUCCESS_RUN` và dừng với mã 0 vì `on-failure` không restart một lần chạy thành công.
- `always_loop` và `unless_loop` có thể có **nhiều lần** ghi `ALWAYS_RUN` hoặc `UNLESS_RUN` dù command thoát 0, vì hai policy dành cho service chạy liên tục.

Nếu quan sát quá sớm, số dòng mới chỉ là một; hãy kiểm tra lại theo các mốc chạy thực tế thay vì kết luận policy không hoạt động.

### 9.6. Dừng thủ công hai service đang tự restart

```bash
docker compose stop always_loop unless_loop
docker compose ps -a always_loop unless_loop
```

Kỳ vọng cả hai **giữ trạng thái dừng** sau lệnh manual stop, không bật lại ngay lập tức. Điều này chứng minh chính sách `always` **không chống lại một lệnh stop thủ công** tại thời điểm đó.

**Không restart Docker daemon trên máy đang dùng chung chỉ để làm lab.** Sự khác biệt sâu hơn — `always` có thể tự chạy lại sau daemon restart, còn `unless-stopped` tiếp tục tôn trọng trạng thái manual stop — cần được xác minh ở môi trường thử nghiệm riêng nếu muốn kiểm tra thực nghiệm.

Bạn có thể chủ động chạy lại cả hai:

```bash
docker compose start always_loop unless_loop
docker compose ps -a always_loop unless_loop
```

Chúng sẽ quay lại vòng chạy theo policy. Dừng lần nữa trước khi kết thúc bài:

```bash
docker compose stop always_loop unless_loop
```

### 9.7. Chứng minh unhealthy không tự restart container

```bash
docker compose ps -a unhealthy_probe
docker compose logs --no-color unhealthy_probe
docker compose ps -a -q unhealthy_probe
```

Lấy container ID và kiểm tra riêng health status:

```bash
docker inspect --format 'state={{.State.Status}} health={{.State.Health.Status}} restarts={{.RestartCount}}' CONTAINER_ID
```

Chỉ thay `CONTAINER_ID` bằng ID của `unhealthy_probe`, vì container không khai báo healthcheck có thể không có trường `.State.Health` như trong format này.

Kỳ vọng sau các lần thử healthcheck: `state=running`, `health=unhealthy`, `restarts=0`. Container vẫn chạy `sleep 3600`; Engine **không** restart chỉ vì lệnh `exit 1` của healthcheck.

Nếu vẫn thấy `health=starting`, healthcheck chưa đủ số lần fail để chuyển trạng thái. Nếu process `sleep` đã kết thúc sau thời gian dài hơn dự kiến, trạng thái có thể khác; hãy khởi động lại bài lab riêng nếu cần.

### 9.8. Dọn môi trường

```bash
docker compose down
```

Sau `down`, các container của project bị xóa, nên không còn đối tượng để restart theo policy. Bài lab không khai báo volume dữ liệu; image Alpine có thể vẫn ở cache. Không dùng `docker system prune` trên daemon dùng chung chỉ để dọn lab này.

## 10. Phân tích một số tình huống vận hành thực tế

### 10.1. Worker đang xử lý queue rồi crash

Nếu worker có `restart: unless-stopped`, container được tự khởi động lại khi process chính thoát. Nhưng điều đó **không** chứng minh job vừa xử lý sẽ đúng một lần. Nếu worker đã ghi DB nhưng chưa ack message trước khi crash, message có thể được gửi lại.

Hệ thống cần thêm:

- Idempotency key hoặc transaction boundary.
- Cơ chế ack/retry và dead-letter queue phù hợp.
- Giới hạn số lần thực thi của cùng một công việc ở tầng queue.
- Shutdown handler để dừng nhận job mới và hoàn tất/rollback công việc đang chạy.

Restart policy chỉ làm process quay lại; **bảo toàn nghiệp vụ là trách nhiệm tầng ứng dụng**.

### 10.2. API không kết nối được database sau khi daemon khởi động

`restart: always` có thể làm API process được khởi động lại nếu nó thoát. Tuy nhiên, nếu API giữ process chạy nhưng lặp lại lỗi kết nối, Docker vẫn thấy container `running`, không restart chỉ vì healthcheck báo `unhealthy`.

Nên có:

- Healthcheck database thật sự phản ánh readiness phù hợp.
- `depends_on: condition: service_healthy` để hỗ trợ thứ tự khởi động ban đầu.
- Timeout/retry/backoff ở connection pool của API để chịu được mất kết nối về sau.
- Monitoring/alerting cho khoảng thời gian `unhealthy` kéo dài.

Không xem `depends_on` hay restart policy là giải pháp tự động bảo đảm mọi kết nối luôn thành công.

### 10.3. Job migration thoát mã 0 nhưng bị restart vô hạn

Nếu bạn đặt `restart: always` cho một job migration hữu hạn, sau khi migration thành công và exit 0, Docker sẽ cố chạy lại nó. Điều này có thể khiến migration lặp lại, tạo dữ liệu trùng hoặc gây tranh chấp lock.

Giải pháp thường là `restart: "no"` và sử dụng `depends_on.init.condition: service_completed_successfully` để chặn ứng dụng cho đến khi job **kết thúc thành công**. Với batch có retry, dùng `on-failure:n` chỉ khi job an toàn khi chạy lại.

### 10.4. Dừng service để bảo trì nhưng nó chạy lại sau reboot

Nếu service dùng `always`, việc `docker compose stop` chỉ giữ nó dừng ngay lúc đó; một lần daemon restart có thể khiến nó chạy lại. Với yêu cầu “dừng cho đến khi có quyết định start rõ ràng”, `unless-stopped` thuận tiện hơn.

Khi bảo trì production, vẫn nên có runbook và thông báo trạng thái, không chỉ dựa vào một policy Docker Engine. Ví dụ, một hệ thống triển khai tự động hoặc người vận hành gọi `docker compose up -d` có thể chủ động khởi chạy lại service.

### 10.5. Container OOM liên tục

Một container có thể bị kernel OOM killer dừng và trả mã thoát khác 0, rồi bị restart. Nhưng restart không giải quyết nguyên nhân thiếu RAM/leak, thậm chí tạo restart storm:

- Kiểm tra `OOMKilled` trong metadata container và áp lực bộ nhớ của daemon.
- Xem cấu hình memory limits, heap, batch size, caching và tài nguyên host.
- Không mặc định tăng memory vô hạn; có thể cần điều chỉnh code hoặc tải.
- Thiết kế alert khi restart count tăng nhanh thay vì coi container “running” là đã khỏe.

Ví dụ inspect một container có thật:

```bash
docker inspect --format 'oom={{.State.OOMKilled}} exit={{.State.ExitCode}} restarts={{.RestartCount}}' CONTAINER_ID
```

Không kết luận OOM chỉ từ exit code 137; trường `OOMKilled` và kernel/daemon logs giúp xác nhận.

## 11. Chẩn đoán restart loop và policy không có hiệu lực

### 11.1. Quy trình quan sát

```bash
docker compose config --quiet
docker compose config
docker compose ps -a
docker compose logs --no-color --tail=100
```

Sau đó lấy container ID bằng `docker compose ps -a -q SERVICE`, rồi kiểm tra:

```bash
docker inspect --format 'policy={{.HostConfig.RestartPolicy.Name}} max={{.HostConfig.RestartPolicy.MaximumRetryCount}} restarts={{.RestartCount}} state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' CONTAINER_ID
```

Khi cần kiểm tra lệnh và env của service, **không in toàn bộ `docker inspect` hoặc `docker compose config --environment` trên kênh công khai**: environment/config có thể chứa secret. Chỉ trích xuất các trường trạng thái cần thiết hoặc redact dữ liệu theo chính sách.

### 11.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng kiểm tra/sửa |
|---|---|---|
| Container chết mã 0 rồi không chạy lại | `restart: "no"` hoặc `on-failure` | Kiểm tra loại workload; dùng `always`/`unless-stopped` nếu phải chạy liên tục |
| Container thoát mã 1 nhưng không retry | Policy `"no"`, đã chạm giới hạn `on-failure:n` hoặc container chưa được Engine giám sát thành công | Xem policy thực tế, RestartCount, thời gian chạy và logs |
| Bị restart liên tục dù exit 0 | `always`/`unless-stopped` áp cho command hữu hạn | Đổi sang `"no"`; bảo đảm job có exit code đúng |
| `docker compose stop` không bị tự bật lại ngay | Đây là hành vi đúng của manual stop | Dùng `start`/`up` khi muốn khởi động có chủ đích |
| Service đã stop chạy lại sau daemon reboot | `always` có thể áp dụng lại policy sau daemon start | Xem yêu cầu bảo trì; cân nhắc `unless-stopped` |
| `unless-stopped` vẫn không lên sau reboot | Container trước đó đã bị manual stop | Start tường minh khi đã hoàn tất bảo trì |
| Container `running (unhealthy)` nhưng không restart | Healthcheck failure không phải process exit | Sửa probe/app hoặc thiết kế cơ chế giám sát/phục hồi phù hợp |
| Sửa `restart` trong YAML nhưng Engine vẫn dùng policy cũ | Container chưa được cập nhật/recreate | Dùng `docker compose up -d` phù hợp rồi inspect lại |
| `docker compose restart` không nhận biến env mới | `restart` không tự recreate container từ mô hình mới | Áp cấu hình bằng `up -d` và xác minh sau khi cập nhật |
| `on-failure` không phục hồi sau daemon restart | Policy không dùng cho sự kiện daemon restart | Dùng `always`/`unless-stopped` nếu muốn tự chạy lại theo daemon lifecycle |
| Healthcheck `unhealthy` sau lần start | Probe sai binary/URL hoặc dependency chưa sẵn sàng | Kiểm tra command healthcheck, timeout, startup time và backend |
| Restart count tăng nhưng hệ thống vẫn lỗi | Restart che lỗi root cause | Xem logs, memory, filesystem, network, secret, DB và cảnh báo |
| `docker compose down` xong container không tự chạy lại | Container đã bị xóa | Dùng `docker compose up` để tạo lại sau khi quyết định deploy |
| Dừng graceless gây mất job | Stop grace period ngắn hoặc app không xử lý SIGTERM | Thiết kế shutdown signal, `stop_grace_period` phù hợp và idempotency |

### 11.3. Tại sao không chữa mọi lỗi bằng restart?

Một ứng dụng lỗi do mật khẩu DB sai vẫn có thể restart hàng trăm lần mà không thành công. Một database lỗi do volume đầy cũng vậy. Khác với tự hồi phục sau một lỗi process thoáng qua, **restart loop** có thể:

- Làm mất khả năng quan sát lỗi ban đầu vì logs bị quay vòng.
- Gây tăng CPU/I/O, spam kết nối DB, tăng tải dependency.
- Tạo tác động lặp ở job không idempotent.
- Che trạng thái service không phục vụ request dù container liên tục xuất hiện `running` trong vài giây.

Đặt cảnh báo cho **RestartCount tăng bất thường**, thời gian không healthy, tỉ lệ lỗi và latency; gắn cảnh báo với runbook giải quyết nguyên nhân, không chỉ restart lại thêm một lần.

## 12. Graceful shutdown và thứ tự phụ thuộc

### 12.1. Dừng đúng cách giảm rủi ro khi restart

Khi Compose yêu cầu stop, Docker gửi stop signal và chờ một khoảng thời gian trước khi buộc dừng. Trên Linux, ứng dụng nên:

1. Bắt tín hiệu dừng hợp lệ (thường SIGTERM).
2. Ngừng nhận request/job mới.
3. Hoàn tất hoặc trả lại công việc đang xử lý, đóng kết nối và flush dữ liệu.
4. Thoát rõ ràng trong thời hạn cho phép.

Có thể khai báo:

```yaml
services:
  worker:
    image: example/worker:demo
    restart: unless-stopped
    stop_grace_period: 30s
```

Ví dụ là cấu hình minh họa, cần một image/app thực tế biết xử lý tín hiệu. `stop_grace_period` không làm một tiến trình không có shutdown handler tự trở nên an toàn; nếu hết hạn, Engine có thể buộc dừng.

### 12.2. Phụ thuộc không phải bảo đảm restart lan truyền

Nếu `api` phụ thuộc `db`:

```yaml
services:
  api:
    image: example/api:demo
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
```

Việc `db` tự restart bởi policy của chính nó **không tự động** kích hoạt một lượt xử lý lại `depends_on` và toàn bộ graph như khi Compose khởi động ban đầu. API cần tự chịu được việc DB mất kết nối và quay trở lại.

### 12.3. Restart và volume

Restart cùng container thường giữ writable layer và named volume; recreate/down có vòng đời khác. Nếu API lưu file upload trong writable layer, restart có thể làm bạn tưởng dữ liệu đã bền vững, nhưng recreate có thể làm mất file. Database cần mount dữ liệu đúng đường dẫn và có backup nhất quán; restart policy **không thay thế** persistence hoặc disaster recovery.

## 13. Checklist chọn restart policy

- [ ] Tôi xác định service là **long-running** hay **job hữu hạn**.
- [ ] Tôi biết exit code 0 và exit khác 0 có nên dẫn tới chạy lại command không.
- [ ] Tôi chọn `"no"` cho init/migration/test runner khi cần giữ kết quả cuối cùng.
- [ ] Tôi chỉ dùng `on-failure:n` nếu tác vụ được phép retry an toàn và số lần thử có giới hạn phù hợp.
- [ ] Tôi cân nhắc `always` khi muốn container có thể tự chạy lại sau daemon restart **kể cả sau manual stop**.
- [ ] Tôi cân nhắc `unless-stopped` khi muốn stop thủ công được tôn trọng **qua daemon restart**.
- [ ] Tôi phân biệt `docker compose stop`, `restart`, `up`, `down` và daemon restart.
- [ ] Tôi hiểu `unhealthy` **không** tự kích hoạt `restart` của Docker Engine.
- [ ] Tôi không nhầm `services.<name>.restart` với `depends_on.<dependency>.restart` hoặc `deploy.restart_policy`.
- [ ] Healthcheck thực sự phản ánh readiness/liveness mục tiêu và có thời gian chờ phù hợp.
- [ ] Ứng dụng có timeout, reconnect/retry có giới hạn và xử lý graceful shutdown.
- [ ] Worker/job có idempotency hoặc cơ chế tránh xử lý trùng khi process bị restart.
- [ ] Tôi kiểm tra phiên bản Compose/Engine và policy hiệu dụng sau khi áp dụng cấu hình.
- [ ] Tôi theo dõi restart count, exit code, OOM, logs và health status.
- [ ] Tôi không dùng restart loop để che lỗi cấu hình, secret, network hoặc dữ liệu.
- [ ] Tôi hiểu restart policy không thay thế backup, volume, HA hay bộ điều phối đa host.

**Câu hỏi tự kiểm tra**

1. Vì sao `restart: on-failure` không tự chạy lại một job kết thúc `exit 0`, trong khi `restart: always` lại có thể?
2. `on-failure:2` có ý nghĩa gì đối với số lần restart tự động khi process exit khác 0?
3. Khi người vận hành chạy `docker compose stop` trên service `always`, tại sao Docker không bật lại container ngay?
4. Nếu Docker daemon restart sau khi service được stop thủ công, khác biệt nào giữa `always` và `unless-stopped`?
5. Vì sao một container `running` nhưng `unhealthy` không nhất thiết được restart bởi Engine?
6. `depends_on.condition: service_healthy` giúp giải quyết phần nào của startup, và điều gì nó không đảm bảo về sau?
7. Vì sao `docker compose restart` không phải cách đáng tin để áp `environment` hoặc `restart` policy mới trong YAML?
8. Vì sao không nên dùng `restart: always` cho migration được yêu cầu chạy xong một lần?
9. Khi thấy exit code `137`, bạn cần kiểm tra thêm điều gì trước khi quy trách nhiệm cho OOM?
10. `docker compose down` có tác động gì tới container và tại sao restart policy không còn tự chạy lại nó?
11. Lý do nào khiến `on-failure` không thích hợp để tự khởi động lại một service sau Docker daemon reboot?
12. Nếu một worker crash giữa lúc xử lý message, restart policy có tự bảo đảm message không bị xử lý trùng không?

## Tài liệu tham khảo chính thức

- [Compose file reference — services: restart](https://docs.docker.com/reference/compose-file/services/#restart)
- [Docker Engine — Start containers automatically: restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker Compose CLI — stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Compose CLI — start](https://docs.docker.com/reference/cli/docker/compose/start/)
- [Docker Compose CLI — restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose CLI — ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Compose file reference — services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Compose file reference — services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Compose Deploy Specification — restart_policy](https://docs.docker.com/reference/compose-file/deploy/#restart_policy)
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/)

**Ghi nhớ:** **`restart` phản ứng chủ yếu với vòng đời của tiến trình/container, không phải với trạng thái `unhealthy`.** `"no"` giữ kết quả job; `on-failure` thử lại khi exit khác 0; `always` khôi phục service chạy liên tục nhưng có thể chạy lại sau daemon restart dù trước đó đã stop thủ công; `unless-stopped` giữ quyết định dừng có chủ đích qua daemon restart. Hãy chọn policy theo bản chất workload, xác minh bằng trạng thái Docker thực tế và kết hợp healthcheck, graceful shutdown, idempotency và quan sát lỗi thay vì chỉ dựa vào việc container tự bật lại.
