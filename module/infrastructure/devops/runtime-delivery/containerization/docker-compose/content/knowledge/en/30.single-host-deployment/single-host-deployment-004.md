# Quản lý khởi động lại sau sự cố tiến trình hoặc máy chủ

## Mục tiêu và bối cảnh

Trong chương **Triển khai trên một host** của module **DEVOPS_DOCKER_COMPOSE**, Docker Compose giúp đóng gói ứng dụng nhiều container gồm API, worker, database, cache, network, named volume, biến môi trường, secrets và healthcheck trên cùng một Docker Engine.

Khi ứng dụng được triển khai dài hạn, câu hỏi quan trọng không còn chỉ là “`docker compose up -d` có chạy thành công?” mà là:

- Nếu **tiến trình API crash** vào ban đêm, container có được khởi động lại không?
- Nếu một container bị người vận hành **dừng thủ công**, Docker có tự khởi động nó trái ý muốn không?
- Nếu **Docker daemon hoặc máy chủ reboot**, ai đưa các service trở lại?
- Nếu Redis/PostgreSQL phục hồi chậm hơn API, `depends_on` có đủ bảo đảm ứng dụng sẵn sàng không?
- Restart có giữ dữ liệu trong named volume và những request đang xử lý không?
- Nếu nguyên nhân crash là cấu hình sai hoặc thiếu secret, restart liên tục có thực sự giúp ích?
- Làm sao phân biệt **automatic restart** với `docker compose restart`, **recreate** và **healthcheck**?
- Khi host hỏng vật lý, một Compose project trên một host có còn là giải pháp sẵn sàng cao không?

**Mục tiêu bài học:** Thiết kế và kiểm chứng chính sách restart hợp lý cho từng service, bảo toàn dữ liệu qua sự cố tiến trình và reboot có kiểm soát, đồng thời biết giới hạn của việc triển khai **trên một host duy nhất**.

Sau bài học, bạn có thể:

1. Giải thích vòng đời container, tiến trình PID 1 và tác động của exit code, signal và health state.
2. Chọn đúng `restart: "no"`, `on-failure`, `always`, `unless-stopped` cho web, cache, database và job một lần.
3. Phân biệt **restart policy của Docker Engine** với lệnh Compose `restart` và `depends_on.restart: true`.
4. Hiểu khác biệt giữa **process crash**, **manual stop**, **Docker daemon restart** và **host reboot**.
5. Bảo đảm Docker daemon có cơ chế khởi động cùng host trên nền tảng mục tiêu; biết khi nào dùng service manager như systemd.
6. Thiết kế startup không giả định database/cache luôn sẵn sàng ngay sau reboot.
7. Dựng lab Python HTTP API + Redis AOF với named volume, healthcheck, restart policy và một worker lỗi có chủ đích.
8. Kiểm chứng rằng **crash của API có thể tự hồi phục**, nhưng **unhealthy** không nhất thiết kích hoạt restart.
9. Theo dõi `docker compose ps`, `logs`, `events`, `docker inspect`, `RestartCount` và `OOMKilled`.
10. Chuẩn bị runbook sau reboot và xử lý restart loop, cổng host xung đột, volume/secret không sẵn sàng.

**Nguyên tắc trung tâm:** `restart:` quản lý vòng đời **container đã tồn tại trong Docker Engine**, không tự khôi phục một host bị mất dữ liệu, không tự thực hiện backup, không đảm bảo dependency đã ready và không thể thay thế kiến trúc HA nhiều host.

## 1. Phân biệt bốn loại sự cố

Một stack chạy trên một host có ít nhất bốn tình huống khác nhau.

| Tình huống | Điều đã xảy ra | Ai có thể xử lý? | Điều vẫn cần kiểm tra |
| --- | --- | --- | --- |
| Process API exit code 23 | PID 1 kết thúc; container có thể `exited` | Docker Engine với restart policy thích hợp | Vì sao process lỗi, có retry loop không |
| Container `running` nhưng `unhealthy` | Healthcheck lỗi; PID 1 vẫn sống | Ứng dụng tự phục hồi hoặc hệ thống quản trị riêng | Không mặc định có restart chỉ vì unhealthy |
| Docker daemon restart hoặc host reboot | Docker Engine ngắt/rồi khởi động lại, container có thể phải start lại | Docker service/daemon + restart policy; có thể thêm boot orchestration | Daemon có tự chạy sau boot, service dependency, volumes/secrets |
| Host hỏng ổ đĩa hoặc không trở lại | Engine và dữ liệu local có thể không truy cập được | Backup/restore, host mới, DR hoặc HA bên ngoài | RPO/RTO, replication, network và DNS cutover |

~~~mermaid
flowchart TD
    E["Sự cố trên một Docker host"] --> C{"Loại sự cố?"}
    C -->|"PID 1 chết"| P["Engine xét restart policy"]
    C -->|"Healthcheck lỗi"| H["Container vẫn có thể running<br/>Cần app/monitor xử lý"]
    C -->|"Daemon/host reboot"| B["Khởi động Docker daemon<br/>Rồi đánh giá policy của container"]
    C -->|"Mất host/disk"| D["Restore/DR từ bản sao ngoài host"]
    P --> V["Kiểm tra readiness + dữ liệu"]
    H --> V
    B --> V
    D --> V
~~~

**Không đánh đồng “service chạy lại” với “hệ thống đã khôi phục”.** Ứng dụng có thể nhận HTTP nhưng schema DB chưa sẵn sàng, cache mất dữ liệu, file mount biến mất hoặc API dùng password cũ.

## 2. Container, process và health là ba khái niệm khác nhau

Mỗi container có một process chính. Trên Linux containers, process đó thường là **PID 1 trong PID namespace** nếu image không dùng init wrapper.

- Nếu process chính **thoát**, container ngừng chạy.
- Nếu process chính **không thoát nhưng treo**, container vẫn có thể `running`.
- Nếu có healthcheck, Docker gắn thêm `starting`, `healthy` hoặc `unhealthy`, độc lập với việc process có còn sống.
- Khi Docker **restart cùng container**, container ID được giữ và process được khởi động lại.
- Khi Compose **recreate** container, container ID thay, dù service name và named volume có thể vẫn giữ.

Ví dụ một service:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "app-healthcheck"]
~~~

Trường `restart` chỉ được áp dụng khi Engine nhận thấy **container process kết thúc** theo ngữ nghĩa policy. Nó **không phải** một bộ điều khiển liên tục tự restart mọi container có health state unhealthy.

### Process chạy nhưng ứng dụng không dùng được

Một API có thể có:

~~~text
Docker state:    running
Health:          healthy
HTTP /healthz:   200
HTTP /readyz:    503
Redis:           unavailable
~~~

Điều này không nhất thiết mâu thuẫn: `/healthz` có thể chỉ đo liveness của API, còn `/readyz` mới đo khả năng xử lý request có dependency.

**Bài học vận hành:** Dùng healthcheck phù hợp, readiness ở mức ứng dụng, retry với backoff và giám sát. Đừng chỉ tăng restart policy rồi tin rằng mọi dependency failure sẽ tự khỏi.

## 3. Bốn restart policy của Docker Engine

Trong Docker Compose, đặt tại **service**:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Các lựa chọn phổ biến:

| Giá trị `restart:` | Khi process crash non-zero | Khi process tự exit 0 | Sau Docker daemon/host restart | Khi đã dừng thủ công |
| --- | --- | --- | --- | --- |
| `"no"` | Không tự restart | Không tự restart | Không tự start do policy | Vẫn dừng |
| `on-failure` | **Có**, nếu đủ điều kiện policy | Không | **Không tự khởi động chỉ vì daemon restart** | Manual stop không phải lỗi để retry |
| `"on-failure:2"` | Thử restart do lỗi, tối đa hai lần theo policy | Không | Không thay thành `always` | Không tự hồi sinh từ manual stop |
| `always` | Có | Có, theo semantics Engine | Được khởi động lại khi daemon trở lại | Bị tạm bỏ qua sau manual stop; **có thể khởi động sau daemon restart** |
| `unless-stopped` | Có | Có, theo semantics Engine | Được khởi động lại **nếu trước đó không bị dừng thủ công** | **Giữ trạng thái đã dừng** qua daemon restart |

`restart: "no"` cần đặt trong dấu nháy cho rõ, tránh việc một số parser YAML cũ diễn giải `no` như boolean.

**Lưu ý quan trọng:** Bảng mô tả chính sách của Docker Engine Linux cho container đang được Engine quản lý. Thời điểm/nhịp retry còn phụ thuộc Engine version, runtime, trạng thái trước reboot và việc container đã được khởi động thành công. Không dùng bảng này làm cam kết thời gian phục hồi.

### 3.1. `"no"`: phù hợp cho job chạy một lần hoặc khi có bộ điều phối khác

~~~yaml
services:
  seed:
    image: example/seed-tool:1.0
    command: ["./seed-once"]
    restart: "no"
~~~

Nếu job đã chạy thành công, nó không cần cứ thoát mã 0 rồi bị khởi động lại. Với migration, backup job hoặc seed, quyết định retry thường cần **logic ứng dụng và trạng thái idempotent**, không thể coi `always` là mặc định tốt.

### 3.2. `on-failure`: retry khi process báo lỗi

~~~yaml
services:
  worker:
    image: example/worker:1.0
    restart: "on-failure:3"
~~~

Lựa chọn này thích hợp khi **exit code khác 0** có khả năng tạm thời, và job được thiết kế idempotent/retry an toàn.

Trường hợp không phù hợp:

- Worker xử lý thanh toán **không có idempotency key** và có nguy cơ thực hiện hai lần.
- Migration không có version tracking, crash rồi thực thi lại có thể phá schema.
- App đọc secret sai, crash lập tức và tạo restart loop.
- Một job đã hoàn tất exit 0: `on-failure` sẽ không restart, đúng với mục đích.

**Giới hạn quan trọng:** `on-failure` **không** dùng để đảm bảo container tự lên lại sau host reboot. Nếu yêu cầu đó có thật, cân nhắc `unless-stopped`/`always` cho service dài hạn hoặc boot orchestration riêng.

### 3.3. `always`: service dài hạn phải lên khi daemon trở lại

~~~yaml
services:
  telemetry:
    image: example/telemetry-agent:1.0
    restart: always
~~~

`always` thường phù hợp khi container phải chạy liên tục nếu còn trong Engine và không có quy trình disable riêng. Tuy nhiên:

- Nếu người vận hành gọi `docker compose stop telemetry`, Docker không lập tức restart nó để “cãi lệnh”.
- Quy tắc Docker cho biết việc dừng thủ công có thể bị bỏ qua khi daemon restart hoặc container được start thủ công; vì vậy **manual stop không phải disable bền vững qua reboot đối với `always`**.
- Nếu muốn tắt hẳn một service đang dùng `always`, cần quy trình rõ: chỉnh policy/Compose model, gỡ service theo change plan hoặc có cơ chế maintenance phù hợp.

### 3.4. `unless-stopped`: lựa chọn phổ biến cho dịch vụ chạy liên tục một host

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
~~~

Ý nghĩa:

- Process crash hoặc tự exit: Engine thường khởi động lại nếu policy được áp dụng.
- Host/daemon restart: container trước đó được phép chạy sẽ tự trở lại khi Docker Engine hoạt động.
- Người vận hành chủ động `docker compose stop api`: container **giữ trạng thái stopped** qua daemon restart; muốn bật lại, dùng `docker compose start api` hoặc `up` theo runbook.

Đây thường là hành vi phù hợp với các service lâu dài cần có **maintenance window**: chủ động dừng để bảo trì và không bất ngờ bật lại sau host reboot.

**Nhưng:** Nếu database chứa dữ liệu quan trọng, `unless-stopped` **không thay thế backup, WAL recovery, data integrity check hoặc replication**.

### 3.5. Khi nào restart policy thực sự bắt đầu giám sát?

Docker Engine có quy tắc container phải **khởi động thành công**, theo tài liệu được mô tả là chạy đủ lâu (khoảng **10 giây**), trước khi restart policy được xem là đã đi vào giám sát bình thường. Vì vậy:

- Process sai command và exit gần như tức thì có thể không biểu hiện giống vòng restart dài hạn.
- Không viết test giả định `on-failure:2` chắc chắn tạo đủ ba log `start` trong mọi cấu hình/runtime.
- Hãy quan sát `RestartCount`, event stream, timestamps, log và trạng thái thực trên Engine mục tiêu.
- Một app phải crash sau 11–12 giây chỉ để thử policy trong lab; đây **không phải** lời khuyên cố ý trì hoãn lỗi trong code production.

## 4. Ba nghĩa khác nhau của chữ “restart” trong Compose

Từ `restart` xuất hiện ở nhiều nơi, nhưng chúng không đồng nghĩa.

| Cơ chế | Ví dụ | Ai kích hoạt? | Có tự xử lý app crash? |
| --- | --- | --- | --- |
| Service restart policy | `restart: unless-stopped` | Docker Engine theo lifecycle của container | **Có**, nếu điều kiện phù hợp |
| Compose CLI restart | `docker compose restart api` | Người vận hành/pipeline | **Không**; là lệnh một lần |
| `depends_on.<service>.restart: true` | Dependency long syntax | Một số thao tác Compose tường minh cập nhật/restart dependency | **Không** tự kích hoạt chỉ vì Engine restart sau crash |
| `deploy.restart_policy` | Deploy specification | Phụ thuộc nền tảng triển khai | Không mặc định giống service-level restart trên mọi tool |
| systemd `Restart=` | Unit của host | systemd | Tùy unit được tạo; không tự thay thế Docker Engine policy |

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

- `api.restart: unless-stopped` nói về **Docker Engine tự khởi động lại chính container API**.
- `api.depends_on.db.restart: true` nói về **phản ứng của Compose với một số thao tác quản lý dependency `db` do Compose thực hiện rõ ràng**, không phải tự restart API khi `db` bị Engine restart vì crash.
- `docker compose restart api` yêu cầu dừng/start container API **ngay bây giờ**, và không áp cấu hình mới như environment/volume/command.

**Không dùng `docker compose restart` để cập nhật YAML**. Khi cần áp cấu hình mới, dùng `docker compose up -d` với đúng `-f`, project name và environment; Compose có thể recreate service cần thiết.

## 5. Khi host reboot: Docker daemon phải trở lại trước

Với single-host deployment, có hai lớp phục hồi:

~~~mermaid
flowchart TD
    H["Máy chủ boot"] --> OS["Hệ điều hành và disk/network ổn định"]
    OS --> E["Docker daemon khởi động"]
    E --> K{"Container còn tồn tại?<br/>Restart policy là gì?"}
    K -->|"unless-stopped/always phù hợp"| S["Engine start lại container"]
    K -->|"no hoặc on-failure"| N["Không được bảo đảm tự start"]
    K -->|"Đã docker compose down"| M["Không còn container object để policy hồi sinh"]
    S --> R["DB/cache recovery, network, secrets"]
    R --> A["API/worker retry + health/readiness"]
    A --> V["Smoke test và giám sát"]
    N --> O["Boot orchestration / người vận hành up"]
    M --> O
    O --> V
~~~

### 5.1. Trên Linux dùng systemd

Kiểm tra trước:

~~~bash
docker context show
docker info --format '{{.ServerVersion}}'
systemctl is-enabled docker
systemctl is-active docker
systemctl status docker
~~~

Trên nhiều bản Linux dùng systemd, Docker Engine thường được quản lý bởi `docker.service`. Nếu service **không được enable**, các container có `restart: unless-stopped` cũng không thể tự khởi động **cho tới khi Docker daemon chạy**.

Việc bật Docker service là thao tác **quản trị host**, cần quyền và change control. Mẫu lệnh tham khảo, **không thực hiện trên host dùng chung nếu chưa được phê duyệt**:

~~~bash
sudo systemctl enable --now docker
~~~

Tùy distro, Docker có thể được khởi động bằng socket activation, service manager khác hoặc quy trình cloud-init. Đừng đánh giá chỉ từ `systemctl is-enabled` mà bỏ qua `is-active`, process thật, cách cài đặt Docker và chính sách khởi động của host.

**Docker Desktop** dùng cơ chế VM/ứng dụng khác; các lệnh `systemctl` trên host desktop không nhất thiết áp dụng. Trên macOS/Windows Docker Desktop, cần thiết lập Desktop/VM tự khởi động theo chính sách người dùng và xác minh Docker Engine có sẵn sau khi đăng nhập/boot.

### 5.2. Restart policy chỉ giúp container **đã tồn tại**

Nếu triển khai đã từng chạy:

~~~bash
docker compose -p myapp up -d
~~~

và containers vẫn tồn tại trong Docker Engine, restart policies có thể đưa chúng trở lại sau host reboot.

Nhưng nếu trước đó chạy:

~~~bash
docker compose -p myapp down
~~~

thì `down` đã **xóa container object**. Restart policy **không có container nào để khởi động lại**, dù named volumes vẫn còn. Phải `docker compose up -d` hoặc có boot orchestration tạo lại project.

**Đây là khác biệt lớn giữa `stop` và `down`:**

- `stop`: giữ container object và policy; ảnh hưởng sau reboot tùy `always`/`unless-stopped` và việc dừng thủ công.
- `down`: xóa container/network; Engine restart policy không thể tạo lại service dựa trên file Compose.
- `down --volumes`: còn có thể xóa dữ liệu bền vững, không bao giờ dùng như bước “khởi động sạch sau reboot” trên hệ thống có dữ liệu cần giữ.

### 5.3. Có cần systemd unit để chạy `docker compose up -d` lúc boot?

**Không phải luôn cần.** Nếu deploy một lần và giữ container object qua reboot, Docker restart policies cùng daemon auto-start có thể đủ cho một stack đơn giản.

Một systemd unit cho `docker compose up -d` hữu ích nếu bạn cần:

- Khôi phục Compose project sau lúc container bị gỡ nhưng model/secret source còn.
- Một quy trình boot dùng đúng file `-f`, `--env-file`, project name và WorkingDirectory.
- Ghi nhận một “deploy bootstrap” tại startup host.
- Điều phối thứ tự ở cấp host (network mount, secret source, disk) trước khi tạo containers.

Mẫu **minh họa**, yêu cầu thay đường dẫn và được quản trị hệ thống review:

~~~ini
[Unit]
Description=Single-host Compose stack bootstrap
Requires=docker.service
After=docker.service network-online.target
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/srv/example-stack
ExecStart=/usr/bin/docker compose -p example-stack -f /srv/example-stack/compose.yaml up -d
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
~~~

**Điểm cần hiểu đúng:**

- `/usr/bin/docker` và `/srv/example-stack` là **đường dẫn minh họa**, phải kiểm tra trên host.
- `Type=oneshot` chỉ chạy **lệnh bootstrap**, không giám sát PID 1 của từng container. Docker restart policy vẫn chịu trách nhiệm xử lý process crash.
- Unit này không có `ExecStop=...down` hoặc `down --volumes`, vì như vậy có thể phá vòng đời containers/data ở thời điểm shutdown.
- `network-online.target` không cam kết DNS/registry/remote DB đã thật sự phục vụ; ứng dụng vẫn cần retry.
- Nếu bí mật nằm trên mount network hoặc nguồn provisioning chưa sẵn sàng, phải thêm dependency/order phù hợp và xác minh.
- Không đặt password trực tiếp trong `ExecStart`, `Environment=` hoặc journal.
- Tránh tạo **hai bộ điều khiển cạnh tranh**: systemd auto-restart một lệnh `up -d` và Engine auto-restart process không giải quyết cùng lỗi; cần quy định rõ ai quản lý thành phần nào.

Bật unit systemd thực tế cần quyền root, kiểm soát truy cập file và thay đổi hệ thống. Lab trong bài **không tạo hoặc enable unit này**.

## 6. Sau reboot: dependency có thể xuất hiện theo thứ tự bất định

Giả sử Compose model:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U labapp -d labdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/api:1.0
    restart: unless-stopped
    depends_on:
      db:
        condition: service_healthy
~~~

Trong lần `docker compose up`, Compose biết dependency graph và có thể chờ `db` đạt `service_healthy` trước khi start API.

**Tuy nhiên khi Docker Engine tự khởi động lại các container sau daemon/host reboot, nó không nhất thiết gọi lại `docker compose up` để thực thi toàn bộ dependency graph.** Các container có thể trở lại với lịch khác nhau; PostgreSQL còn có thể đang replay WAL hoặc chưa ready.

Vì thế ứng dụng phải:

1. **Retry kết nối** khi database/cache chưa phục vụ.
2. Đặt **timeout** để không treo vô hạn và **backoff/jitter** để tránh hàng loạt client retry cùng lúc.
3. **Phân biệt liveness và readiness** để không báo đã sẵn sàng quá sớm.
4. Xử lý **connection bị đứt sau khi đã kết nối**, không chỉ retry ở startup.
5. Kiểm tra **schema/migration** và dữ liệu cần thiết trước khi nhận traffic nghiệp vụ.
6. Tránh xử lý job không idempotent lần hai sau crash.

### Ví dụ retry Python cho kết nối Redis

~~~python
import random
import socket
import time


def connect_with_retry(host="cache", port=6379, max_attempts=20):
    delay = 0.5
    for attempt in range(1, max_attempts + 1):
        try:
            return socket.create_connection(
                (host, port), timeout=2
            )
        except OSError:
            if attempt == max_attempts:
                raise
            time.sleep(delay + random.uniform(0, delay / 3))
            delay = min(delay * 2, 5.0)
~~~

Ví dụ này minh họa **bounded retry với exponential backoff và jitter**, chưa phải Redis client production. Phải đóng socket khi xong, bổ sung health/metrics và xử lý reconnect khi connection đã hoạt động bị đứt.

**Đừng thêm `sleep 30` cứng vào mọi container** như một giải pháp đảm bảo dependency readiness. Một host chậm có thể cần hơn 30 giây, host nhanh lại phải chờ vô ích. Dùng condition và retry theo kết quả thực.

## 7. Dữ liệu và secret qua restart/reboot

Một restart process không có nghĩa reset tất cả dữ liệu.

| Nơi chứa dữ liệu | Sau process restart | Sau host reboot | Sau `down` | Sau `down --volumes` |
| --- | --- | --- | --- | --- |
| RAM của ứng dụng | Mất | Mất | Mất | Mất |
| Writable layer của **cùng container** | Thường giữ | Có thể giữ nếu container object còn | Mất khi container bị xóa | Mất |
| Named volume `db_data` | Giữ | Giữ nếu disk/storage host còn | Mặc định giữ | **Có thể bị xóa** |
| Bind mount file host | Còn nếu file/mount host còn | Cần filesystem/mount host sẵn sàng | Không bị `down` xóa | Không bị `down -v` xóa |
| Redis AOF/RDB trên volume | Phụ thuộc flush/persistence | Phụ thuộc dữ liệu đã đồng bộ xuống storage | Named volume mặc định giữ | Có thể mất volume |
| Secret file-backed | Nguồn file host vẫn cần hợp lệ | Cần đảm bảo source và quyền host khi tạo/recreate | File host không tự mất | File host không tự mất |
| Docker container logs | Tùy logging driver và container retention | Có thể tồn tại nếu storage Engine giữ | Metadata container/log cũ có thể bị gỡ | Tương tự, có thể mất data khác |

**Cảnh báo Redis:** Bật AOF và named volume **không** có nghĩa mọi lệnh ghi đã chắc chắn được fsync trước khi host mất điện. Với cấu hình `appendfsync everysec` thông dụng, có thể có cửa sổ mất dữ liệu gần nhất trong sự cố đột ngột. Cần xác định RPO và chính sách persistence/backup phù hợp.

**Cảnh báo PostgreSQL:** DB có volume không tự thành HA. PostgreSQL cần checkpoint/WAL recovery sau crash; khi nâng major version còn phải xem data format, backup, restore và migration. Không đưa DB vào cùng một volume với API.

**Cảnh báo secret:** Nếu ứng dụng đọc token lúc startup, restart có thể làm nó đọc phiên bản mới của file (nếu source/mount cho phép). Nhưng thay `POSTGRES_PASSWORD_FILE` **không tự rotate** password role trong cluster PostgreSQL cũ. Quản lý secret rotation và server credential riêng.

## 8. Lab: Python HTTP API, Redis bền vững và worker cố ý lỗi

Mục tiêu thực hành:

- Dựng ứng dụng hai tầng API–Redis với healthcheck và named volume.
- Khi **API tự crash code 23**, Engine khởi động lại theo `unless-stopped`.
- Khi **người vận hành dừng API**, nó không tự hồi sinh trái lệnh.
- Khi API **unhealthy nhưng còn running**, policy không tự restart chỉ do health status.
- Redis dùng AOF trên named volume, dữ liệu tồn tại qua restart sạch.
- Một worker tùy chọn dùng `on-failure:2` để quan sát retry có giới hạn.
- Hai service tùy chọn `always_probe` và `unless_probe` hỗ trợ hiểu khác biệt sau manual stop và daemon restart — **không bắt buộc reboot host để hoàn thành lab**.

**Không đưa bài lab lên public Internet:** endpoint `POST /lab/crash` cố ý làm process API thoát; nó **không có cơ chế auth production**. Chỉ publish vào `127.0.0.1` trên Docker host, dùng dữ liệu demo, không chạy trên Docker Engine chứa ứng dụng thật nếu chưa có sandbox riêng.

### 8.1. Yêu cầu và thư mục

Cần Docker Engine/Desktop chạy Linux containers, Docker Compose V2, có thể pull `python:3.12-alpine`, `redis:7-alpine`. Host port TCP **18541** còn trống.

Tạo trong thư mục mới:

~~~text
single-host-restart-lab/
├── compose.yaml
└── app.py
~~~

Các lệnh dùng shell Linux/macOS/WSL; trên PowerShell cần điều chỉnh quoting và cú pháp biến shell khi thao tác nâng cao. **Không thử reboot, restart Docker daemon hoặc chạy systemd trên máy dùng chung** theo bài lab cơ bản.

### 8.2. Viết Python API `app.py`

~~~python
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

UNHEALTHY_FLAG = Path("/tmp/lab-unhealthy")


def cache_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            result = conn.recv(64)
        return result.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in Authorization, cookie hay body request.
        pass

    def send_text(self, code, message):
        body = message.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            if UNHEALTHY_FLAG.exists():
                self.send_text(503, "forced-unhealthy\n")
            else:
                self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            ready = cache_ready()
            self.send_text(
                200 if ready else 503,
                "ready\n" if ready else "cache-unavailable\n"
            )
            return

        if self.path == "/":
            self.send_text(
                200,
                f"environment={os.environ.get('APP_ENV', 'lab')}\n"
                f"pid={os.getpid()}\n"
                f"cache_ready={cache_ready()}\n"
            )
            return

        self.send_text(404, "not-found\n")

    def do_POST(self):
        if self.path != "/lab/crash":
            self.send_text(404, "not-found\n")
            return

        if self.headers.get("X-Lab-Confirm") != "crash":
            self.send_text(403, "lab-confirm-required\n")
            return

        print("app: intentional process exit 23", flush=True)
        # Chỉ dành cho lab. Thoát toàn process, không gửi HTTP body.
        os._exit(23)


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)


def shutdown_on_term(signum, frame):
    print("app: SIGTERM received", flush=True)
    # shutdown() phải được gọi từ thread khác serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGTERM, shutdown_on_term)
print(f"app: started pid={os.getpid()}", flush=True)
server.serve_forever(poll_interval=0.2)
server.server_close()
print("app: gracefully stopped", flush=True)
~~~

**Giải thích các điểm đặc biệt:**

- Command dạng array ở Compose bên dưới giúp Python là process chính, không bị bọc bởi shell không forward SIGTERM.
- `/healthz` dùng cho **liveness**. Khi có file `/tmp/lab-unhealthy`, probe trả HTTP 503 nhưng process vẫn chạy.
- `/readyz` kiểm tra khả năng liên hệ Redis, không chỉ việc Python còn sống.
- `POST /lab/crash` có header xác nhận `X-Lab-Confirm: crash` rồi `os._exit(23)`. Đây là cách cố ý tạo **process exit non-zero** để quan sát Engine policy.
- Do `os._exit` kết thúc process tức thì, client `curl` có thể báo **Empty reply from server**. Đó là kết quả dự kiến trong phép thử, không phải lý do bật `privileged`.
- `SIGTERM` đi vào handler để dừng HTTP server có kiểm soát; khác với `SIGKILL` không thể được xử lý.
- Dữ liệu Python nằm trong RAM; lab không dùng writable layer API để lưu dữ liệu nghiệp vụ.
- API demo không có TLS, authentication thực, request quota hoặc bảo vệ trước người dùng ngoài. **Tuyệt đối không triển khai nguyên endpoint crash vào production.**

### 8.3. Tạo `compose.yaml`

~~~yaml
name: single-host-restart-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s
    stop_grace_period: 20s

  app:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
    environment:
      APP_ENV: single-host-lab
      PYTHONDONTWRITEBYTECODE: "1"
    ports:
      - "127.0.0.1:18541:8000"
    depends_on:
      cache:
        condition: service_healthy
    restart: unless-stopped
    stop_grace_period: 15s
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 2
      start_period: 10s

  retry_worker:
    image: python:3.12-alpine
    profiles: [fault]
    restart: "on-failure:2"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import time

        print("retry_worker: started pid=" + str(os.getpid()), flush=True)
        time.sleep(11)
        print("retry_worker: intentional exit 23", flush=True)
        raise SystemExit(23)

  always_probe:
    image: python:3.12-alpine
    profiles: [policy]
    restart: always
    command:
      - python
      - -u
      - -c
      - |
        import time

        print("always_probe: running", flush=True)
        while True:
            time.sleep(3600)

  unless_probe:
    image: python:3.12-alpine
    profiles: [policy]
    restart: unless-stopped
    command:
      - python
      - -u
      - -c
      - |
        import time

        print("unless_probe: running", flush=True)
        while True:
            time.sleep(3600)

volumes:
  redis_data:
~~~

**Tại sao dùng các policy khác nhau?**

| Service | Policy | Lý do |
| --- | --- | --- |
| `cache` | `unless-stopped` | Redis cần chạy liên tục, nhưng người vận hành có thể tạm dừng để bảo trì |
| `app` | `unless-stopped` | API chạy liên tục, được Engine restart sau process crash |
| `retry_worker` | `on-failure:2` | Minh họa giới hạn retry khi job cố ý exit code 23 |
| `always_probe` | `always` | Dùng làm đối chứng khi học manual stop và daemon reboot |
| `unless_probe` | `unless-stopped` | Dùng làm đối chứng trạng thái đã bị stop thủ công |

**Tại sao không chạy probes theo mặc định?** Hai service thử policy có profile `policy`; `retry_worker` ở profile `fault`. `docker compose up -d` thông thường chỉ chạy app và cache, tránh tạo worker lỗi không cần.

**Tại sao không khai báo `container_name`?** Để Compose quản lý namespace theo project và không gây trùng tên cố định trên Engine dùng chung.

**Tại sao chỉ có cổng `127.0.0.1:18541`?** API demo có endpoint crash, không được công khai ra các interface host khác. Redis chỉ có network Compose nội bộ, không publish cổng 6379 ra host.

**Tại sao cần named volume?** Redis AOF có thể ghi vào `/data`. Named volume `redis_data` giúp dữ liệu còn qua recreate và `down` thường; nó không tự là backup.

### 8.4. Validate model trước khi khởi động

Từ đúng thư mục lab:

~~~bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config --profiles
docker compose config
~~~

Xác nhận:

- `app` và `cache` là core services.
- `fault` và `policy` là profiles tùy chọn.
- `app`, `cache` có `restart: unless-stopped`.
- `retry_worker` có `restart: on-failure:2`.
- `always_probe`, `unless_probe` có policy khác nhau.
- `redis_data` được gắn đúng `/data`.
- Chỉ `app` publish một port loopback, không có cổng Redis trên host.
- `depends_on.condition: service_healthy` giúp Compose chờ cache ready trong quá trình `up`.

`config --quiet` chỉ kiểm tra model. Nó không chứng minh image pull thành công, volume còn dung lượng, process giữ PID 1 hay healthcheck chạy được.

### 8.5. Chạy app và cache; kiểm tra readiness

~~~bash
docker compose up -d
docker compose ps --all
docker compose logs --timestamps --tail=40 app cache
~~~

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18541/healthz
curl -i http://127.0.0.1:18541/readyz
curl -i http://127.0.0.1:18541/
~~~

Khi cache healthy, kỳ vọng HTTP 200 với `alive`, `ready` và body có `environment=single-host-lab`.

Nếu `curl` từ laptop không tới được nhưng `ps` cho thấy app healthy, xác định Docker context: `127.0.0.1` trong published port là **loopback Docker host**, không nhất thiết là máy chạy CLI nếu Engine remote.

### 8.6. Ghi dữ liệu Redis để kiểm tra persistence

~~~bash
docker compose exec cache redis-cli SET lesson:restart persisted
docker compose exec cache redis-cli GET lesson:restart
~~~

Kỳ vọng:

~~~text
OK
persisted
~~~

Redis trong lab bật AOF và có named volume; nhưng không suy một lệnh SET thành công đã bảo đảm **fsync ngay lập tức** dưới mọi kiểu power-loss. Ta sẽ kiểm tra chủ yếu qua **dừng sạch và start lại**, không cắt điện host.

Để xác định named volume vật lý:

~~~bash
docker compose config --volumes
docker volume ls --filter "label=com.docker.compose.project=single-host-restart-lab"
~~~

Tên physical volume thường được prefix theo project, ví dụ `single-host-restart-lab_redis_data`, nhưng nên lấy tên thực tế từ Docker thay vì tự suy trong hệ thống khác.

### 8.7. Mở stream sự kiện trước khi gây lỗi

**Terminal A**:

~~~bash
docker compose events --json
~~~

**Terminal B** dùng để thử các bước tiếp theo.

Các sự kiện hữu ích gồm `die`, `start`, `restart`, `stop`, `health_status`, `destroy`. `docker compose events --json` in JSON object theo dòng, không phải một mảng JSON lớn.

Nếu không mở được hai terminal, có thể xem các event gần đây khi Engine còn giữ:

~~~bash
docker compose events --since 10m --json
~~~

Nhưng Docker events **không phải hệ thống audit bền vững**; không bảo đảm mọi sự kiện cũ còn trong Engine. Với production, cần collector/metrics/log retention riêng.

### 8.8. Ghi lại ID và restart count trước khi crash

Trên POSIX shell:

~~~bash
CID="$(docker compose ps -q app)"
printf 'container-id=%s\n' "$CID"
docker inspect --format 'id={{.Id}} status={{.State.Status}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$CID"
~~~

Kiểm tra policy Engine nhận:

~~~bash
docker inspect --format '{{json .HostConfig.RestartPolicy}}' "$CID"
~~~

Kết quả kỳ vọng có `Name: unless-stopped`.

**Phân biệt:** `docker compose config` cho biết ý định trong file, còn `docker inspect .HostConfig.RestartPolicy` cho thấy policy được Docker Engine lưu ở container thực. Container được tạo từ config cũ có thể khác file mới chỉnh mà chưa `up` lại.

### 8.9. Làm API **tự crash** và xem Engine tự restart

Đảm bảo API đã chạy ổn định; nếu vừa khởi động, có thể kiểm tra `ps` và endpoint trước khi thử.

~~~bash
curl -i --max-time 5 \
  -X POST \
  -H "X-Lab-Confirm: crash" \
  http://127.0.0.1:18541/lab/crash
~~~

`curl` có thể trả lỗi như **Empty reply from server** vì `os._exit(23)` kết thúc process trước khi phản hồi HTTP. Đây là tình huống **cố ý** trong lab.

Quan sát:

~~~bash
docker compose ps --all
docker compose logs --timestamps --tail=50 app
docker inspect --format 'id={{.Id}} status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$CID"
~~~

Kỳ vọng sau khi Engine áp policy:

- Container ID `CID` **không đổi**, vì process restart trong cùng container object.
- Có log `app: intentional process exit 23`, sau đó có thể thấy `app: started pid=...` lần nữa.
- `RestartCount` có thể tăng; `StartedAt` cập nhật.
- Event timeline cho thấy process `die` và `start`/`restart` phù hợp.
- `/healthz` và `/readyz` trở lại HTTP 200 khi Python và Redis sẵn sàng.

**Không đoán exit code hiện tại sẽ luôn là 23** sau khi app đã restart: `.State.ExitCode` trong inspect là snapshot trạng thái gần nhất và có thể thay đổi theo vòng đời. Hãy dùng event/log để xác nhận lần exit 23.

Nếu API không tự trở lại, kiểm tra policy thực tế, Engine logs, container có chạy đủ lâu và có cấu hình khác đang can thiệp không. Không bật `privileged` để khắc phục restart policy.

### 8.10. Unhealthy khác process crash

Tạo một file cờ **chỉ trong container app của lab**:

~~~bash
docker compose exec app sh -c 'touch /tmp/lab-unhealthy'
docker compose ps --all
~~~

Sau vài chu kỳ `interval: 5s`, `retries: 2`, kiểm tra:

~~~bash
docker compose ps --all
docker compose top app
docker compose logs --timestamps --tail=20 app
curl -i http://127.0.0.1:18541/healthz
~~~

Kỳ vọng:

- `app` vẫn **running**.
- Health có thể chuyển thành **unhealthy**.
- `/healthz` trả HTTP 503.
- `RestartCount` **không tự tăng chỉ vì healthcheck unhealthy**.

Sửa cờ và chờ probe kế tiếp:

~~~bash
docker compose exec app sh -c 'rm /tmp/lab-unhealthy'
curl -i http://127.0.0.1:18541/healthz
docker compose ps --all
~~~

Sau khi probe thành công, health có thể quay lại `healthy` mà không cần restart/recreate.

**Bài học:** Nếu mong muốn một hệ thống liên tục thay thế các instances unhealthy, phải thiết kế giám sát/controller tương ứng hoặc sử dụng orchestration phù hợp. Restart policy thông thường dựa trên **process exit**, không phải health state.

### 8.11. Dừng API thủ công và xác minh `unless-stopped`

~~~bash
docker compose stop app
docker compose ps --all
~~~

Kỳ vọng service `app` ở trạng thái `exited`; sau đó nó **không tự restart ngay**, dù cấu hình `restart: unless-stopped`.

Trên event/log, có thể thấy `SIGTERM`, log `app: gracefully stopped`, exit code 0.

Một số điểm cần tránh nhầm:

- `docker compose stop` là một **manual stop**, không phải process crash.
- `restart: unless-stopped` có chủ đích tôn trọng thao tác bảo trì và giữ trạng thái stopped qua daemon restart.
- Nếu người vận hành cần API trở lại, phải dùng `docker compose start app` hoặc thao tác `up` được phê duyệt, không chờ một watchdog giả định.

Khởi động lại:

~~~bash
docker compose start app
docker compose ps --all
curl -i http://127.0.0.1:18541/readyz
~~~

`start` không tạo container mới nếu container object vẫn còn. Named volumes/Redis vẫn được giữ.

### 8.12. Thử Redis ngừng rồi quay lại

Dừng riêng dependency:

~~~bash
docker compose stop cache
docker compose ps --all
curl -i http://127.0.0.1:18541/healthz
curl -i http://127.0.0.1:18541/readyz
~~~

Kỳ vọng:

- API vẫn chạy và `/healthz` 200.
- `/readyz` 503 vì không kết nối Redis.
- Chính sách restart không tự khởi động lại cache do **manual stop**.
- API không nhất thiết restart; nó phải xử lý dependency unavailable.

Khởi động lại cache:

~~~bash
docker compose start cache
docker compose ps --all
curl -i http://127.0.0.1:18541/readyz
docker compose exec cache redis-cli GET lesson:restart
~~~

Khi Redis sẵn sàng, `/readyz` có thể về 200, và key `lesson:restart` kỳ vọng vẫn là `persisted` sau dừng sạch/AOF.

Nếu request quá sớm trả 503, kiểm tra `docker compose ps` và healthcheck rồi thử lại. **Không xóa Redis volume** chỉ để làm endpoint hoạt động.

### 8.13. Quan sát `on-failure:2` trên worker tùy chọn

Bật profile `fault` và chạy riêng worker:

~~~bash
docker compose --profile fault up -d retry_worker
docker compose --profile fault ps --all
docker compose --profile fault logs --timestamps --tail=30 retry_worker
~~~

Worker chạy khoảng 11 giây trước khi thoát 23. Docker Engine có thể restart theo `on-failure:2`. Tiếp tục quan sát event/log trong lúc worker chuyển trạng thái:

~~~bash
docker compose --profile fault logs --timestamps --tail=100 retry_worker
docker compose --profile fault ps --all
~~~

Với shell POSIX:

~~~bash
WORKER_CID="$(docker compose --profile fault ps --all -q retry_worker)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}}' "$WORKER_CID"
~~~

Một worker retry xong có thể ở `exited` với code 23 khi đã hết budget retry. Nếu vẫn đang `restarting` hoặc `running`, xem thời gian và log; không kết luận nó “không giới hạn” khi chưa đủ thời gian chạy.

**Quan trọng:** Mặc dù `on-failure:2` giới hạn retry, nó **không biến một job có side effect thành idempotent**. Trong production, retry worker phải có cơ chế xác nhận job, deduplication và transactional boundary phù hợp.

### 8.14. Hai policy probes cho tình huống host/daemon restart

**Không reboot máy hoặc restart Docker daemon trong lab thông thường.** Nếu bạn có **host sandbox riêng**, đã được phép thực hiện kiểm thử reboot có kiểm soát, có thể dùng hai service không lưu dữ liệu:

~~~bash
docker compose --profile policy up -d always_probe unless_probe
docker compose --profile policy ps --all
~~~

Chủ động dừng cả hai:

~~~bash
docker compose --profile policy stop always_probe unless_probe
docker compose --profile policy ps --all
~~~

Hai container vẫn tồn tại nhưng có manual stop history:

- `always_probe` dùng policy `always`.
- `unless_probe` dùng policy `unless-stopped`.

**Bài kiểm tra tùy chọn chỉ với host disposable được phê duyệt:** Sau khi thu thập trạng thái, người quản trị thực hiện một **Docker daemon restart hoặc host reboot theo quy trình của môi trường lab**, không cần làm như một phần của lệnh bài học. Khi Docker Engine trở lại, xem:

~~~bash
docker compose --profile policy ps --all
docker compose --profile policy logs --timestamps --tail=20 always_probe unless_probe
~~~

Theo semantics Engine thông thường, `always_probe` có thể tự start trở lại sau daemon restart, còn `unless_probe` giữ stopped do bị dừng thủ công. Kết quả phụ thuộc khả năng Engine được khởi động lại, live-restore/platform và cách restart/host reboot được thực hiện. **Phải ghi nhận quan sát thật**, không dựa vào mô tả để kết luận khi không có phép thử.

Nếu không có host sandbox hoặc quyền thay đổi daemon, **bỏ qua hoàn toàn việc restart daemon**. Vẫn có thể học quy tắc bằng bảng chính sách và kiểm tra HostConfig.

Khôi phục hai probe theo ý định:

~~~bash
docker compose --profile policy start unless_probe
docker compose --profile policy ps --all
~~~

Nếu muốn dừng các probe, dùng `docker compose --profile policy stop ...`, hoặc `down` khi đã hoàn tất việc quan sát. Không dùng `down --volumes` để thử khác biệt policy.

### 8.15. Cleanup đúng phạm vi, giữ dữ liệu theo yêu cầu

Khi không còn cần xem restart policy:

~~~bash
docker compose --profile fault --profile policy down
~~~

Dùng cả hai profiles để Compose có đủ phạm vi xử lý các service tùy chọn đã tạo. Named volume `redis_data` được giữ mặc định.

Nếu chỉ muốn dừng các service và giữ container objects/policies:

~~~bash
docker compose --profile fault --profile policy stop
~~~

**Không thực hiện cả hai lệnh liền nhau theo thói quen**; chọn một theo mục đích:

- `stop` giữ containers; thuận tiện kiểm tra manual stop policy sau đó.
- `down` gỡ containers/network; phù hợp khi kết thúc lab, nhưng Engine không còn container để auto restart.
- Chỉ khi xác nhận Redis data trong lab được phép hủy, mới cân nhắc `down --volumes`; không dùng trên database hoặc dữ liệu thật.

## 9. Checklist khôi phục sau **host reboot** — không yêu cầu reboot để học

Nếu bạn quản trị một host single-node thật, chuẩn bị checklist trước khi reboot, rồi thực thi theo change window.

### 9.1. Trước reboot (pre-flight)

1. **Phạm vi và thời gian:** xác nhận host, Docker context, maintenance window và các hệ thống bị ảnh hưởng.
2. **Backup:** kiểm tra database backup, file uploads, named volumes, RPO/RTO và khả năng restore; không coi một lần `down` là backup.
3. **Container ownership:** `docker compose ls --all`, `ps --all`; biết project nào cần chạy lại.
4. **Restart policies:** đọc `docker inspect .HostConfig.RestartPolicy` cho từng service quan trọng.
5. **Manual-stop state:** service nào đã cố ý bị dừng? `unless-stopped` không nên tự hồi sinh.
6. **Docker daemon boot:** xác nhận service manager/desktop có đưa Engine trở lại.
7. **Storage mounts:** volume driver, disk mount, NFS/object storage gateway, quyền file và secret source có sẵn sau reboot.
8. **Images/artifacts:** image digest đã có sẵn; host có khả năng pull nếu boot orchestration yêu cầu?
9. **Environment/config:** ghi version Compose model, file `-f`, profiles và `--env-file` cần thiết.
10. **Health/readiness:** chuẩn bị smoke tests cho API, DB, Redis, worker và gateway.
11. **Traffic coordination:** tránh gửi request ghi dữ liệu khi DB chưa hoàn tất recovery.
12. **Runbook rollback/restore:** ai chịu trách nhiệm nếu host không trở lại, disk lỗi hoặc schema không tương thích.

Các lệnh chỉ đọc hữu ích:

~~~bash
docker context show
docker compose ls --all
docker compose ps --all
docker compose config --quiet
docker compose config --services
docker compose config --volumes
~~~

Với container ID cụ thể:

~~~bash
docker inspect --format '{{json .HostConfig.RestartPolicy}}' <CONTAINER_ID>
docker inspect --format 'status={{.State.Status}} restarts={{.RestartCount}}' <CONTAINER_ID>
~~~

Không in toàn bộ `docker inspect` hoặc `docker compose config` vào ticket/log công khai nếu environment/secret/path nhạy cảm.

### 9.2. Sau reboot (post-flight)

1. **Docker daemon đã chạy chưa?** Nếu chưa, xử lý service manager, disk/mount và daemon logs trước.
2. **Container nào thật sự running?** Phân biệt `exited`, `restarting`, `created`, `healthy`, `unhealthy`.
3. **Policy có đúng kỳ vọng?** `always`/`unless-stopped` và manual-stop history.
4. **Network và ports có sẵn?** DNS, bridge networks, gateway, host port conflicts.
5. **Database/storage phục hồi chưa?** WAL replay, file ownership, volume driver và disk quota.
6. **Secrets và config đúng target chưa?** File source, quyền đọc, phiên bản secret/credential server.
7. **API ready chưa?** Thử health, readiness và nghiệp vụ tối thiểu, không chỉ `running`.
8. **Worker/job queue có mất/nhân bản tác vụ không?** Idempotency, checkpoint, retry backlog.
9. **Logging/monitoring hoạt động chưa?** Không có dữ liệu giám sát thường là một vấn đề độc lập.
10. **Ghi nhận thời gian phục hồi và những bước thủ công** để cải thiện runbook.

Trên Linux systemd:

~~~bash
systemctl is-active docker
journalctl -u docker --since "15 minutes ago" --no-pager
~~~

Trong thư mục project:

~~~bash
docker compose ps --all
docker compose logs --timestamps --since 15m --tail=100
docker compose top
~~~

Nếu host vừa reboot và không dùng boot orchestration tạo mới containers đã bị `down`, bạn có thể cần chạy **`docker compose up -d` bằng đúng Compose model và project name** sau khi xác minh quyền/secret/volume; đó là hành động deploy, không phải bước mặc định nên chạy mù.

**Điểm cần ghi chú:** Docker Desktop/host không dùng systemd phải có cách kiểm tra daemon startup tương đương. Không tự dùng `sudo systemctl restart docker` trên production chỉ để “xem policy có hiệu lực”.

## 10. Thiết kế xử lý restart loop có kiểm soát

Một restart policy có thể vô tình che lỗi. Ví dụ:

~~~text
API start
  -> đọc secret sai
  -> exit 1
  -> Engine restart
  -> đọc secret sai
  -> exit 1
  -> ...
~~~

Các bước phản ứng tốt:

1. **Xem log và exit reason** trước khi tăng số lần retry.
2. **Xác minh secret/config có tồn tại** trong container, nhưng không in giá trị thật.
3. **Xác minh dependency**: DNS, port, DB credentials, schema, migrations.
4. **Xác minh tài nguyên**: CPU/RAM/pids/disk; không suy exit code 137 chắc chắn do OOM.
5. **Phân loại lỗi tạm thời và lỗi cố định**. DB chậm có thể retry; malformed config cần fail-fast và alert.
6. **Đặt backoff tại tầng ứng dụng** cho kết nối transient, đừng quay vòng process dồn dập.
7. **Cảnh báo nếu restart count tăng bất thường** hoặc health không đạt sau ngưỡng.
8. **Không tự restart worker có side effects không idempotent** mà không có cơ chế tránh duplicate.
9. **Đặt chính sách retention logs** để vòng restart không lấp đầy ổ đĩa.
10. **Ghi nguyên nhân sửa lỗi** và kiểm chứng sau rollout, không chỉ chấp nhận container chuyển thành running.

### Exit 137 và OOMKilled

Lệnh:

~~~bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' <CONTAINER_ID>
~~~

- `exit=137` có thể liên quan đến `SIGKILL`, kể cả khi người vận hành gửi signal hoặc stop timeout dẫn tới kill.
- `OOMKilled=true` là bằng chứng mạnh hơn cho OOM kill được Docker ghi nhận.
- Cần ghép thêm `docker events`, cgroup/host metrics, `docker stats` và logs.
- Không cắt điện/ép OOM host dùng chung để làm lab.

### Tại sao không đặt `restart: always` cho mọi job?

Một service chạy migration có thể thành công rồi exit 0. Nếu đặt `always`, Docker có thể tiếp tục khởi động lại tiến trình, gây lặp job hoặc side effects. Mỗi service phải được phân loại:

| Service | Policy gợi ý | Điều kiện |
| --- | --- | --- |
| HTTP API/worker daemon | `unless-stopped` hoặc `always` | Có retry, graceful shutdown, health và log |
| PostgreSQL/Redis single instance | `unless-stopped` thường phù hợp | Storage bền vững, readiness, backup và recovery |
| Job migration/seed one-off | `"no"` hoặc retry có kiểm soát | Version tracking, idempotency và cơ chế orchestration |
| Job queue worker xử lý từng tác vụ | Tùy thiết kế; daemon policy và job retry tách biệt | Tránh duplicate, ack/visibility timeout |
| Debug tool/profile tạm | `"no"` | Không tự khởi động sau host reboot |
| Infrastructure agent quan trọng | `always` hoặc `unless-stopped` theo bảo trì | Chính sách owner và giám sát rõ ràng |

**Đây là gợi ý chứ không phải luật chung.** Ví dụ một database được quản lý bởi operator chuyên biệt có thể yêu cầu không để Docker Engine restart độc lập; khi ấy theo lifecycle của nền tảng đó.

## 11. Tính sẵn sàng, RPO/RTO và giới hạn một host

Restart policy cải thiện thời gian hồi phục khi **container/process** lỗi nhưng **không** tạo redundancy cho host.

| Rủi ro | `restart:` giúp tới đâu? | Biện pháp bổ sung |
| --- | --- | --- |
| API process crash | Có thể khởi động lại | Retry, request idempotency, monitoring |
| Redis process crash | Có thể khởi động lại | AOF/RDB, backup, recovery verification |
| PostgreSQL process crash | Có thể khởi động lại | WAL/data integrity, backup, replication nếu cần |
| Healthcheck unhealthy nhưng process sống | Thường không tự restart | App recovery, alert/controller ngoài |
| Docker daemon tạm ngừng | Policy có thể áp dụng khi daemon trở lại | Auto-start daemon, vận hành host |
| Host reboot | Container có thể trở lại | Boot readiness, mounted storage, secret availability |
| Mất disk/volume local | **Không** khôi phục data | Backup ngoài host, snapshots/restore |
| Host mất hoàn toàn | **Không** tự failover | Host khác, HA/DR, external DB/storage |
| Region/network outage | Không giải quyết | HA đa vùng/phương án networking |
| Secret bị thu hồi hoặc hết hạn | Restart có thể lặp lỗi auth | Rotation workflow, versioned secret, alert |

**RPO** là lượng dữ liệu tối đa chấp nhận mất; **RTO** là thời gian tối đa cho phép để phục hồi. Một host đơn có thể có RTO phù hợp cho dev/internal tool, nhưng không tự đáp ứng SLA nghiêm ngặt chỉ vì mọi service dùng `unless-stopped`.

Nếu yêu cầu không có single point of failure, cần xem xét:

- Nhiều host/availability zones.
- Load balancer và health-aware traffic routing.
- Database replication/failover.
- Object storage hoặc distributed storage phù hợp.
- Backup ngoài host và kiểm thử restore định kỳ.
- Giám sát, cảnh báo và on-call.
- Orchestrator hoặc hệ thống quản trị deployment đáp ứng nhu cầu.

**Không dùng ba replica API trên cùng một Docker host để tuyên bố đã loại bỏ lỗi host.** Tất cả vẫn cùng phụ thuộc vào một máy.

## 12. Bảo mật khi thiết kế tự phục hồi

Một process crash có thể xuất phát từ lỗi xử lý input hoặc khai thác ứng dụng. Restart giúp service trở lại, nhưng không xóa lỗ hổng.

Những quy tắc thiết thực:

- Không dùng `privileged: true` hoặc mount Docker socket chỉ để cho container tự restart.
- Đặt **quyền tối thiểu** cho app, secret, database user và writable mounts.
- Chọn image/tag/digest đã được kiểm tra; không phụ thuộc pull latest bất ngờ lúc boot.
- Không lưu password vào `command`, URL, log hoặc file Compose commit Git.
- Bảo đảm secret source/provisioning có mặt lúc boot/recreate.
- Với file-backed Compose secret, cần bảo vệ file host; Compose local **không tự là KMS**.
- App chỉ có những network cần thiết; database/cache không publish host port khi không cần.
- Đặt giới hạn resources để một restart loop không chiếm toàn host.
- Không tự động xóa volume hoặc reset DB khi startup fail.
- Khi ứng dụng bị khai thác, restart không thay incident response: cần cô lập, điều tra, vá lỗi và rotate credential nếu có nguy cơ lộ.

### Cẩn thận với boot script và quyền Docker Engine

Người có quyền gọi Docker daemon có thể kiểm soát containers, mounts và nhiều tài nguyên host. Một unit `systemd` chạy `docker compose up` dưới root phải dùng:

- Compose files có quyền ghi được giới hạn.
- Secret files chỉ ở đường dẫn đã được phê duyệt.
- Project name và environment cố định có kiểm tra.
- Image reference/digest đáng tin cậy.
- Audit thay đổi unit và deployment.
- Không nhận biến/đường dẫn không tin cậy rồi ghép vào lệnh root.

**Không chuyển việc quản lý host thành một HTTP endpoint “restart all containers” trong API nghiệp vụ.** Nếu cần thao tác quản trị, dùng kênh điều hành được xác thực/phân quyền, có audit.

## 13. Khắc phục sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| API crash rồi không tự trở lại | `restart: "no"`, manual stop, container chưa đủ điều kiện monitor hoặc policy chưa áp dụng | `config`, `inspect .HostConfig.RestartPolicy`, logs/event |
| `restart: on-failure` không chạy khi app exit 0 | Policy chỉ retry khi exit non-zero | Chọn policy phù hợp loại service; đừng ép job thành daemon |
| Docker host reboot xong không có container | Docker daemon chưa lên, container đã `down`, policy `no`/`on-failure` hoặc manually stopped | Kiểm tra daemon, `ps -a`, policies và boot orchestration |
| Service `always` tự lên lại sau daemon restart dù trước đó manual stop | Semantics `always` sau daemon restart | Dùng `unless-stopped` hoặc quy trình disable rõ |
| Service `unless-stopped` không lên sau reboot | Nó từng bị dừng thủ công | Kiểm tra history, start/up có chủ đích |
| Container liên tục restart khi thiếu secret | Lỗi cấu hình cố định | Sửa secret source/permission/server credential; không tăng quyền |
| `running` nhưng `unhealthy` | Probe fail, PID 1 chưa thoát | Health.Log, endpoint, timeout, Redis/DB readiness |
| Redis restart rồi API báo 503 | Startup/dependency race hoặc connection cũ mất | App retry/reconnect, kiểm tra Redis health và readiness |
| API restart nhưng vẫn thấy config cũ | Lệnh `restart` không recreate container với YAML mới | `up -d` đúng model/file/env |
| Sau `down`, policy không tự tạo container lúc boot | Container object đã bị xóa | `up` thủ công hoặc boot orchestration |
| `down --volumes` làm mất Redis/DB data | Named volumes của project bị xóa | Restore backup; không dùng `-v` để chữa restart |
| Đổi PostgreSQL tag rồi DB không start | Data format/PGDATA hoặc major version không tương thích | Đọc docs tag, backup/upgrade, không xóa dữ liệu |
| `on-failure:2` không có chính xác hai lần restart theo log ngay lập tức | Process chưa chạy đủ lâu, retry còn đang diễn ra, Engine semantics khác | Đọc event, `RestartCount`, timestamps |
| Host boot nhưng Docker daemon `inactive` | Service manager chưa enable, mount/disk/daemon lỗi | Kiểm tra systemd/desktop, daemon logs, host storage |
| Port host bị chiếm sau reboot | Process khác khởi động trước, hai project cùng publish port | `ps`, Compose config, host port binding và service manager |
| Container bị SIGKILL sau stop timeout | PID 1 không xử lý/forward SIGTERM, grace period thiếu | `stop_grace_period`, exec form, signal handler, process tree |
| Exit code 137 và suy là OOM | Có thể SIGKILL từ người vận hành | `OOMKilled`, event signal, host metrics |
| Named volume vẫn còn nhưng database không ready | Crash recovery, quyền mount, disk full hoặc corruption | Logs DB, WAL/recovery, disk/permissions, backup |
| Redis key mới nhất biến mất sau power loss | AOF flush policy không bảo đảm mọi write đã fsync | RPO, appendfsync, persistence metrics và backup |
| API connection storm sau boot | Mọi replica retry không backoff | Bounded retry, exponential backoff + jitter, pool limits |
| Worker xử lý trùng job sau restart | Thiếu idempotency/ack | Queue semantics, dedup, transactional processing |
| Log biến mất sau `down` | Container bị xóa, log retention theo Engine | Central logging/retention và thu thập trước cleanup |
| Docker context nhầm host | Lệnh chạy trên Engine khác | `docker context show`, project/host identity, change approval |
| Docker Desktop đóng ứng dụng sau OS login | Engine/VM không auto-start | Cài đặt Desktop/VM theo chính sách máy, kiểm tra Engine |
| `compose config` đúng nhưng service không start | Runtime image/mount/secret/disk/network/permission | `ps -a`, `logs`, Engine logs, `inspect` |

### Bộ lệnh chẩn đoán ít phá hủy

~~~bash
# 1. Đúng Engine và project?
docker context show
docker compose ls --all

# 2. Compose model và service đang có?
docker compose config --quiet
docker compose ps --all

# 3. Lý do vòng đời theo log/events?
docker compose logs --timestamps --since 10m --tail=100
docker compose events --since 10m --json

# 4. Process còn hoạt động?
docker compose top

# 5. Lấy ID của API rồi xem policy/state.
docker compose ps -q app
docker inspect --format '{{json .HostConfig.RestartPolicy}}' <APP_CONTAINER_ID>
docker inspect --format 'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} count={{.RestartCount}}' <APP_CONTAINER_ID>

# 6. Dữ liệu Redis còn không?
docker compose exec cache redis-cli GET lesson:restart

# 7. Host resources ở thời điểm hiện tại?
docker stats --no-stream
~~~

Nếu container đã exited, `docker compose ps -q app` có thể không liệt kê ID; dùng `docker compose ps --all -q app` hoặc lấy ID từ bước trước. Đừng xóa object trước khi đọc metadata cần điều tra.

## 14. Quy trình lựa chọn restart policy

~~~mermaid
flowchart TD
    A["Service của Compose"] --> B{"Có phải job một lần?"}
    B -->|"Có"| C["Ưu tiên restart no<br/>hoặc retry chuyên biệt có idempotency"]
    B -->|"Không"| D{"Cần tự hồi sinh sau host reboot?"}
    D -->|"Không"| E["on-failure hoặc policy theo scheduler"]
    D -->|"Có"| F{"Manual stop phải được giữ sau reboot?"}
    F -->|"Có"| G["unless-stopped"]
    F -->|"Không"| H["always nếu đúng chính sách vận hành"]
    C --> Q["Kiểm chứng runtime + backup + readiness"]
    E --> Q
    G --> Q
    H --> Q
~~~

Đây là cây quyết định **khởi đầu**. Các service có thể được hệ thống bên ngoài quản lý, có khả năng tự hồi phục riêng hoặc yêu cầu hoàn toàn khác. Luôn thử trên môi trường tương đồng và ghi rõ lý do.

### Checklist trước khi phê duyệt single-host deployment

1. **Đúng project và Docker context**; không dùng một tên project cố định cho hai môi trường độc lập.
2. **Đúng image/digest** và version compatibility, không phụ thuộc tag latest không kiểm soát.
3. **Từng service có restart policy với lý do**, không áp `always` cho toàn bộ jobs một cách máy móc.
4. **Docker daemon có kế hoạch auto-start** trên loại host/OS đã chọn.
5. **Biết hành vi sau manual stop** của `always` và `unless-stopped`.
6. **Startup không giả định thứ tự sau daemon restart**; app có retry/backoff.
7. **Healthcheck có ý nghĩa**, tách liveness và readiness nếu cần.
8. **Dependency stateful lưu dữ liệu đúng volume**, không dùng writable layer cho DB.
9. **Có backup ngoài host và restore test**, không chỉ một named volume local.
10. **Biết RPO/RTO**, không quảng cáo single-host như HA.
11. **Graceful shutdown**: PID 1, SIGTERM, `stop_grace_period`, flush và hoàn tất công việc.
12. **Worker có idempotency/ack** để không duplicate job khi restart.
13. **Không có restart loop vì config/secret cố định**; alert và guardrails phù hợp.
14. **Giới hạn CPU/RAM/PIDs**, kiểm tra disk capacity, log rotation.
15. **Cấu hình và secret sẵn sàng sau boot**, quyền file/mount được xác minh.
16. **Published ports và network** không xung đột sau restart/recreate.
17. **Có quy trình deploy config change** bằng `up`, không nhầm với `restart`.
18. **Manual operations được audit**, không bất ngờ bật service đang maintenance.
19. **Giám sát startup/restart metrics** và đủ log để xác định nguyên nhân lỗi.
20. **Có runbook host reboot** với người chịu trách nhiệm và smoke test sau boot.
21. **Không dùng `down --volumes`** trừ khi xác nhận được phép hủy dữ liệu.
22. **Có kế hoạch host failure/restore** riêng ngoài restart policy.

## 15. Tự kiểm tra kiến thức

**Câu 1.** `restart: unless-stopped` giúp gì khi Python API tự thoát code 23?  
**Đáp án:** Docker Engine có thể tự khởi động lại process/container theo policy, nếu điều kiện giám sát/restart phù hợp.

**Câu 2.** `restart: on-failure` có bảo đảm API tự chạy khi máy chủ reboot không?  
**Đáp án:** Không. `on-failure` không khởi động container chỉ vì Docker daemon restart.

**Câu 3.** `restart: always` khác `unless-stopped` khi container đã được manual stop trước daemon restart như thế nào?  
**Đáp án:** `always` có thể start lại sau daemon restart, còn `unless-stopped` giữ trạng thái đã dừng thủ công.

**Câu 4.** Nếu `docker compose down` trước reboot, `restart: always` có tự tạo lại container không?  
**Đáp án:** Không. `down` đã xóa container object; cần `up` hoặc boot orchestration tạo mới.

**Câu 5.** `docker compose stop app` và process tự crash có giống nhau về restart policy không?  
**Đáp án:** Không. Manual stop được Engine nhận diện và không phải lý do để policy lập tức “cãi lệnh”.

**Câu 6.** Container `running` nhưng `unhealthy` có tự restart nhờ `unless-stopped` không?  
**Đáp án:** Thông thường không. Healthcheck không tự khiến PID 1 thoát; restart policy dựa trên process/container exit.

**Câu 7.** Vì sao `depends_on: condition: service_healthy` không đủ sau Docker host reboot?  
**Đáp án:** Docker Engine restart containers theo policy, không nhất thiết chạy lại điều phối Compose dependency graph; app vẫn cần retry.

**Câu 8.** `docker compose restart api` có áp môi trường/secret mount mới sau khi sửa YAML không?  
**Đáp án:** Không. Lệnh restart không recreate theo Compose model mới; dùng `up` thích hợp.

**Câu 9.** `depends_on.db.restart: true` có đảm bảo API tự restart nếu DB process crash rồi Engine tự khởi động lại không?  
**Đáp án:** Không. Nó hướng tới một số thao tác Compose tường minh, không phải tự lan truyền mọi Engine restart.

**Câu 10.** Tại sao dùng `restart: always` cho one-off migration thường không tốt?  
**Đáp án:** Job có thể chạy lại dù đã exit 0 và gây lặp các side effects; cần orchestration/version/idempotency.

**Câu 11.** Khi Docker daemon không được khởi động sau OS reboot, policy của container có phát huy không?  
**Đáp án:** Không cho tới khi Engine trở lại. Cần quản lý Docker daemon/service manager phù hợp.

**Câu 12.** Redis dùng named volume và AOF có bảo đảm không mất một byte khi host mất điện đột ngột không?  
**Đáp án:** Không. Còn phụ thuộc fsync policy, storage và backup; xác định RPO thực tế.

**Câu 13.** Lỗi `exit 137` có luôn là thiếu RAM không?  
**Đáp án:** Không. Nó có thể do SIGKILL; kiểm tra `OOMKilled`, events và metrics.

**Câu 14.** Sau API process restart, container ID có nhất thiết thay đổi không?  
**Đáp án:** Không. Docker restart process trong cùng container object thường giữ ID; `up --force-recreate` mới tạo object khác.

**Câu 15.** Vì sao bài lab dùng endpoint `POST /lab/crash` chỉ trên loopback?  
**Đáp án:** Endpoint này cố tình làm process thoát và không được xác thực ở mức production; không thể công khai ra mạng.

**Câu 16.** Tại sao app lab có cả `/healthz` và `/readyz`?  
**Đáp án:** Để phân biệt process đang sống với dependency Redis đã sẵn sàng phục vụ nghiệp vụ.

**Câu 17.** Khi `docker compose stop cache`, API có được Compose tự restart để “sửa dependency” không?  
**Đáp án:** Không mặc định. App cần trả trạng thái phù hợp, retry/reconnect và chờ cache phục hồi.

**Câu 18.** Vì sao một one-off worker được restart có thể xử lý trùng một job?  
**Đáp án:** Nếu nó đã thực hiện side effect nhưng chưa ack rồi crash, lần chạy lại có thể lặp; cần idempotency/transaction/queue semantics.

**Câu 19.** Nếu một host vật lý hỏng hoàn toàn, `restart: always` có tự đưa service sang host khác không?  
**Đáp án:** Không. Single-host Compose không tự tạo failover đa host; cần HA/DR/restore riêng.

**Câu 20.** Vì sao không nên dùng `down --volumes` trong một runbook chữa API crash?  
**Đáp án:** Nó có thể xóa named volumes database/cache/uploads và gây mất dữ liệu, không giải quyết nguyên nhân crash.

**Câu 21.** Khi thay `POSTGRES_PASSWORD_FILE` trên host rồi restart DB cũ, password role có tự đổi không?  
**Đáp án:** Không. Biến init của official image không tự cập nhật role password trên database đã khởi tạo; cần rotation ở DB.

**Câu 22.** `systemd` unit `Type=oneshot` chạy `docker compose up -d` có tự giám sát process API không?  
**Đáp án:** Không. Nó bootstrap Compose; Docker Engine policies hoặc hệ thống giám sát khác xử lý process lifecycle.

**Câu 23.** Khi host reboot, điều gì cần kiểm tra trước khi kết luận app đã hồi phục?  
**Đáp án:** Docker Engine, container state/health, DB/cache readiness, network/ports, dữ liệu volumes, secret source và smoke test nghiệp vụ.

**Câu 24.** Vì sao một restart loop vì secret sai không được “chữa” bằng cách thêm `privileged: true`?  
**Đáp án:** Đây là lỗi config/authentication; privileged tăng rủi ro và không làm secret đúng.

**Câu 25.** Có thể lấy trạng thái restart policy thực tế của container từ đâu?  
**Đáp án:** `docker inspect --format '{{json .HostConfig.RestartPolicy}}' <ID>` với container ID thực tế.

**Câu 26.** Vì sao `restart: "no"` nên được viết có nháy?  
**Đáp án:** Để tránh mơ hồ với parser YAML cũ có thể coi `no` là boolean.

**Câu 27.** Khi `docker compose ps` không thấy container đã exit, dùng cách nào?  
**Đáp án:** `docker compose ps --all` hoặc `docker ps -a` với filter project, rồi kiểm tra ID/inspect.

**Câu 28.** Nếu môi trường phát triển không có Docker Engine auto-start sau login, `unless-stopped` đã đủ chưa?  
**Đáp án:** Chưa. Cần Docker Desktop/VM/daemon thực sự chạy trước khi policy có tác dụng.

**Ghi nhớ:** Chính sách restart của Docker Engine giải quyết **một phần vòng đời container**, không phải toàn bộ vận hành single-host. Chọn `restart` theo service, hiểu `manual stop` và `host reboot`, bảo vệ named volumes, chuẩn bị Docker daemon tự khởi động, áp dụng retry/readiness và xây runbook có bằng chứng. Nếu host mất hoàn toàn, phải dùng backup/DR hoặc kiến trúc HA ngoài một host.

## Tài liệu tham khảo

- Docker Docs — [Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): `no`, `on-failure`, `always`, `unless-stopped`; manual stop, daemon restart và điều kiện giám sát.
- Docker Docs — [Compose Services: `restart`](https://docs.docker.com/reference/compose-file/services/#restart): cú pháp và ý nghĩa restart policies trong Compose.
- Docker Docs — [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): thao tác restart và giới hạn không áp dụng YAML mới.
- Docker Docs — [Compose `depends_on` và startup order](https://docs.docker.com/compose/how-tos/startup-order/): `service_healthy` và `depends_on.restart: true`.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/recreate container và cập nhật Compose model.
- Docker Docs — [`docker compose stop`](https://docs.docker.com/reference/cli/docker/compose/stop/), [`start`](https://docs.docker.com/reference/cli/docker/compose/start/) và [`down`](https://docs.docker.com/reference/cli/docker/compose/down/): vòng đời service, khác biệt stop/down/volumes.
- Docker Docs — [Configure Docker to start on boot](https://docs.docker.com/engine/install/linux-postinstall/#configure-docker-to-start-on-boot-with-systemd): systemd/daemon auto-start trên Linux.
- Docker Docs — [Live restore](https://docs.docker.com/engine/daemon/live-restore/): tùy chọn giữ container chạy khi Docker daemon tạm ngừng, khác host reboot và app crash.
- Docker Docs — [Compose Volumes](https://docs.docker.com/compose/how-tos/volumes/): named volumes và bảo toàn dữ liệu.
- Docker Docs — [Use secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/): cấp secrets theo service, nguồn file-backed và `*_FILE`.
- Docker Docs — [`docker compose events`](https://docs.docker.com/reference/cli/docker/compose/events/), [`ps`](https://docs.docker.com/reference/cli/docker/compose/ps/), [`logs`](https://docs.docker.com/reference/cli/docker/compose/logs/): quan sát và chẩn đoán lifecycle.
- Docker Docs — [`docker inspect`](https://docs.docker.com/reference/cli/docker/inspect/) và [`docker stats`](https://docs.docker.com/reference/cli/docker/container/stats/): xem policy thực tế, state, OOMKilled, RestartCount, tài nguyên.
- Docker Official Image — [Redis](https://hub.docker.com/_/redis): AOF/RDB persistence và thư mục dữ liệu.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): data directory, init scripts, `POSTGRES_PASSWORD_FILE` và giới hạn khi data đã tồn tại.
