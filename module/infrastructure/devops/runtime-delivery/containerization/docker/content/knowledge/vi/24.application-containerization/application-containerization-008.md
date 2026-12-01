# Tác vụ nền, lịch chạy và xử lý công việc khi container dừng

Một ứng dụng container hóa thường không chỉ nhận HTTP requests. Nó còn gửi email theo hàng đợi, tạo báo cáo PDF, xử lý ảnh, đồng bộ dữ liệu, quét hạn thanh toán, thực hiện công việc định kỳ hoặc chạy migration một lần. Những tác vụ đó **không có cùng vòng đời** với HTTP server. Nếu không phân biệt chúng, khi triển khai hay dừng container có thể xuất hiện các lỗi khó thấy: job bị cắt giữa chừng, gửi email hai lần, cron chạy ba lần sau khi scale, hàng đợi được ACK quá sớm, hoặc một tiến trình nền chết nhưng container vẫn báo `running`.

Trong chương **Container hóa ứng dụng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, bài này tập trung thiết kế và vận hành **background workers**, **scheduled jobs** và **one-off jobs** trên Docker Engine/Compose. Nội dung kết nối kiến trúc image/container, Dockerfile, BuildKit, networking, volumes, healthcheck, giới hạn tài nguyên và bảo mật với các yêu cầu quan trọng: **khởi động đúng, tiếp nhận công việc an toàn, dừng mềm, khôi phục và không xử lý trùng ngoài ý muốn**.

**Nguyên tắc cốt lõi:** Docker quản lý vòng đời **container/process**, không tự bảo đảm tính chính xác của **mỗi công việc nghiệp vụ**. Ứng dụng và hệ thống hàng đợi/scheduler phải cùng định nghĩa khi nào một job được nhận, hoàn thành, ghi nhận và được phép chạy lại.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **HTTP service**, **background worker**, **scheduler**, **one-off job** và **batch container**.
2. Chọn đúng mô hình tiến trình: một trách nhiệm chính/container; phân biệt `CMD`, `ENTRYPOINT`, `docker compose up`, `run` và `exec`.
3. Mô tả luồng xử lý tín hiệu `SIGTERM` → ngừng nhận job mới → hoàn tất/nhả job đang xử lý → thoát trước grace period.
4. Giải thích khác biệt giữa `docker stop`, `docker kill`, restart policy, healthcheck và ứng dụng tự khởi chạy lại.
5. Nhận biết nguy cơ từ `sh -c "worker &"`, PID 1, signal forwarding và zombie processes; sử dụng exec form hoặc `init: true` khi thích hợp.
6. Thiết kế ACK/lease, visibility timeout, retry/backoff, idempotency key và dead-letter policy theo semantics của queue.
7. Phân biệt lịch chạy **bên ngoài Docker** (host cron/CI/scheduler) với cron chạy **bên trong một container**, cùng tác động khi scale nhiều replicas.
8. Thực hành lab Python + SQLite volume tự chứa: enqueue, xử lý, dừng mềm, khởi động lại và khôi phục job bị bỏ dở.
9. Quan sát logs, exit code, OOM, trạng thái health, mức sử dụng CPU/RAM và dữ liệu bền mà không để lộ secret.
10. Xác định giới hạn của lab và chọn công cụ phù hợp cho production nhiều nodes, database hoặc message broker thực tế.

## 1. Phân loại công việc trước khi viết Dockerfile

| Loại công việc | Điểm kích hoạt | Vòng đời mong muốn | Ví dụ |
| --- | --- | --- | --- |
| **HTTP/API server** | Client gửi request | Chạy lâu dài, phục vụ đồng thời | REST API, website |
| **Background worker** | Queue có job hoặc cơ chế nhận task | Chạy lâu dài, chờ job mới | Gửi email, resize ảnh |
| **Scheduled job** | Đến lịch do scheduler xác định | Thường chạy một lần rồi thoát | Tổng hợp số liệu mỗi giờ |
| **One-off job** | Operator/pipeline gọi có chủ đích | Chạy xong và trả exit code | Database migration, import |
| **Batch job** | File/dữ liệu đầu vào hoặc job ticket | Kết thúc sau một lô xử lý | ETL, xuất báo cáo hàng ngày |
| **Event consumer** | Dòng sự kiện từ broker | Chạy lâu dài với offset/ACK | Kafka/RabbitMQ consumer |

Một ứng dụng có thể chứa cùng mã nguồn nhưng chạy ở **nhiều role**, ví dụ web và worker dùng chung image nhưng `command` khác nhau. Điều quan trọng là process chính, scaling, healthcheck và shutdown của từng role có hành vi đúng.

### 1.1. Quyết định có nên chạy một job trong HTTP request?

Ví dụ người dùng gửi yêu cầu tạo file báo cáo lớn:

~~~text
POST /reports
    |
    +-- phương án đồng bộ: request chờ render 2 phút rồi tải PDF
    |
    '-- phương án bất đồng bộ:
          tạo job + trả 202 và job_id
                    |
                queue/worker
                    |
             cập nhật trạng thái
                    |
          GET /reports/{job_id}
~~~

Mô hình bất đồng bộ thường thích hợp khi công việc tốn thời gian, có thể retry, cần giới hạn concurrency hoặc có khả năng chạy lâu hơn HTTP/proxy timeout. Nhưng không nên tự dùng queue chỉ vì gọi một hàm trong code là “async”: phải có **lưu trạng thái job**, cách theo dõi tiến độ, ngữ nghĩa lỗi và thời hạn giữ kết quả.

### 1.2. Các thành phần nên tách theo trách nhiệm

~~~mermaid
flowchart LR
    C["Client / API consumer"] --> A["HTTP API"]
    A -->|"enqueue job + idempotency key"| Q[("Durable queue / job store")]
    S["Scheduler"] -->|"enqueue scheduled job"| Q
    Q -->|"claim / lease"| W1["Worker replica A"]
    Q -->|"claim / lease"| W2["Worker replica B"]
    W1 --> D[("Database / object storage")]
    W2 --> D
    W1 -->|"ACK/commit result"| Q
    W2 -->|"ACK/commit result"| Q
    O["Observability"] -.-> A
    O -.-> S
    O -.-> W1
    O -.-> W2
~~~

Trong production, queue có thể là RabbitMQ, SQS, Kafka, Redis Streams, PostgreSQL-backed jobs hoặc nền tảng job queue chuyên dụng. Mỗi công nghệ có **ACK, visibility, retry, order và delivery semantics khác nhau**. Mô hình trên là kiến trúc logic, không khẳng định Docker Compose tự sinh queue hoặc scheduler.

### 1.3. Một container không nhất thiết là một job

- Một **worker container lâu dài** có thể xử lý hàng nghìn jobs, từng job có trạng thái riêng.
- Một **one-off container** có thể làm đúng một batch rồi exit; exit code là kết quả ở mức process/container.
- Một **scheduler container** có thể chỉ phát job tickets vào queue, không tự xử lý.

Nếu một job thất bại nhưng worker process còn chạy, Docker có thể vẫn cho container trạng thái `running` hoặc `healthy`. Ngược lại, worker thoát code 0 chỉ nói rằng process hoàn tất theo logic của nó, **không chứng minh giao dịch đã được commit đúng nơi**. Cần mô hình trạng thái job riêng.

## 2. Vòng đời container không bằng vòng đời công việc

Docker Engine giám sát tiến trình chính (PID 1 theo namespace), các processes khác trong container có thể là con hoặc phụ thuộc vào nó. Khi process chính thoát, container chấm dứt; việc một subprocess nào đó còn sống không đủ để giữ container chạy đúng nghĩa.

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Job được enqueue
    Pending --> Claimed: Worker claim/lease
    Claimed --> Processing: Bắt đầu xử lý
    Processing --> Completed: Kết quả commit và ACK
    Processing --> Retryable: Lỗi tạm thời / worker chết
    Retryable --> Pending: Backoff hoặc lease hết hạn
    Processing --> Failed: Lỗi vĩnh viễn / đạt max attempts
    Failed --> DeadLetter: Quy trình điều tra riêng
    Completed --> [*]
~~~

Trạng thái job trong sơ đồ là **hợp đồng ứng dụng/hệ thống queue**, không phải trạng thái mặc định của Docker Engine. Trong Docker, trạng thái container thường là `created`, `running`, `exited`, `restarting`, kèm health `starting`/`healthy`/`unhealthy` nếu có HEALTHCHECK.

| Sự kiện | Docker đảm nhiệm | Ứng dụng/queue phải đảm nhiệm |
| --- | --- | --- |
| Tạo và khởi động worker container | Tạo namespaces, mounts, process | Kết nối queue, kiểm tra config |
| Job được enqueue | Không biết nội dung job | Ghi durable record / gửi message |
| Worker nhận job | Không cấp lease nghiệp vụ | Claim/ACK theo transaction/queue semantics |
| `docker stop` | Gửi tín hiệu và đợi rồi cưỡng bức dừng khi hết hạn | Dừng nhận, drain, checkpoint hoặc nhả lease |
| Worker crash/OOM | Thấy process/container exit | Retry/reclaim job chưa ACK |
| `restart: unless-stopped` | Có thể khởi động lại container theo policy | Tránh chạy trùng side effects khi job chạy lại |
| Tăng `--scale worker=3` | Tạo nhiều containers | Concurrency control, idempotency và capacity |

### 2.1. PID 1 và shell wrapper

Dockerfile nên dùng exec form cho tiến trình chính:

~~~dockerfile
CMD ["python", "-u", "/app/worker.py"]
~~~

Ví dụ dễ sai:

~~~dockerfile
CMD sh -c "python /app/worker.py & wait"
~~~

Khi dùng shell hoặc một supervisor không forward tín hiệu đúng, Docker gửi `SIGTERM` cho PID 1 nhưng **worker thực** có thể không nhận, hoặc shell có thể exit trước khi job được dọn. Dấu `&` đưa worker vào background trong shell; Docker không tự coi đó là service chính.

**Cách phù hợp:** chạy process chính ở foreground, dùng exec-form hoặc entrypoint thực hiện `exec worker` nếu cần shell; chỉ chạy nhiều processes trong một container khi có lý do và supervisor được cấu hình nhận signal/reap child đúng.

~~~sh
#!/bin/sh
set -eu
# Thực hiện setup ngắn, không làm việc nền hoặc nuốt lỗi.
exec python -u /app/worker.py
~~~

Tệp entrypoint ở ví dụ phải có quyền thực thi và đường dẫn hợp lệ trong image. `exec` thay shell bằng process worker, giúp tín hiệu đi tới worker thay vì mắc lại ở shell trung gian.

### 2.2. init: true giúp gì và không giúp gì?

Trong Compose:

~~~yaml
services:
  worker:
    image: example/worker:1
    init: true
~~~

Với Engine hỗ trợ, `init: true` chạy một init process nhẹ (ví dụ Tini trong setup thông dụng) ở PID 1 để forward signals và reap zombie children. Nhưng nó **không** tự lưu job, gia hạn lease, rollback giao dịch hoặc biết một task đã gửi email chưa. Ứng dụng vẫn phải xử lý tín hiệu và giới hạn thời gian dừng.

### 2.3. Chỉ định trách nhiệm rõ giữa web và worker

Nếu image dùng chung mã nguồn:

~~~yaml
services:
  api:
    image: myapp:1
    command: ["python", "-m", "myapp.web"]

  worker:
    image: myapp:1
    command: ["python", "-m", "myapp.worker"]
~~~

Đây là **cấu trúc minh họa**, không phải một image sẵn có để chạy. Hai services có thể chia sẻ image build một lần bằng BuildKit/multi-stage, nhưng có **lifecycle, scaling, resource budgets và log streams riêng**. Không đặt worker queue vào cron ngầm chạy ở mọi web replica nếu muốn kiểm soát concurrency.

## 3. Dừng container: SIGTERM, grace period và SIGKILL

Trong trường hợp thông thường, `docker stop` gửi một tín hiệu dừng mềm (mặc định `SIGTERM`, có thể thay bằng `STOPSIGNAL` của image hoặc `stop_signal` trong Compose), đợi một khoảng rồi gửi `SIGKILL` nếu process vẫn chưa kết thúc.

~~~mermaid
sequenceDiagram
    participant O as Docker/Compose operator
    participant E as Docker Engine
    participant W as Worker PID 1
    participant Q as Queue / job store
    O->>E: docker stop / compose stop
    E->>W: SIGTERM (mặc định)
    W->>W: Set draining=true
    W->>Q: Không claim jobs mới
    W->>W: Chờ job đang chạy hoàn tất hoặc checkpoint
    W->>Q: Commit kết quả + ACK / nhả lease
    W-->>E: Exit trước stop_grace_period
    Note over E,W: Nếu quá hạn, Engine cưỡng bức SIGKILL
~~~

### 3.1. Các trạng thái cần xử lý khi nhận SIGTERM

Một worker robust có thể thực hiện:

1. **Chuyển sang draining**: không lấy job mới từ queue, không nhận request phụ mới.
2. **Thông báo readiness** phù hợp: tạm ngừng nhận traffic/đăng ký consumer mới theo cơ chế đang dùng.
3. **Hoàn thành job đang chạy** nếu thời gian còn đủ; hoặc checkpoint, trả message, release lock/lease theo khả năng queue.
4. **Commit side effect và ACK đúng thứ tự** theo semantics hệ thống.
5. Đóng connection pool và flush log một cách có giới hạn.
6. Thoát với exit code được thiết kế, trước khi Engine buộc dừng.

Không có một trình tự commit/ACK phổ quát cho mọi broker và loại side effect. Với nhiều queue kiểu at-least-once, nguyên tắc quan trọng là **không ACK job trước khi kết quả bền đã được ghi nhận**, trừ khi nghiệp vụ chấp nhận mất job theo semantics cụ thể.

### 3.2. Thời hạn dừng là hữu hạn

Compose cho phép:

~~~yaml
services:
  worker:
    image: example/worker:1
    stop_signal: SIGTERM
    stop_grace_period: 30s
~~~

Đây là **mẫu cấu hình**. `stop_grace_period` là thời gian Docker/Compose cho process dừng mềm trước khi cưỡng bức, không phải bảo đảm job luôn kết thúc trong 30 giây. Nếu worker có job dài 5 phút, phải thiết kế checkpoint/resume, job cancellation hoặc lease-based recovery thay vì chỉ tăng grace period vô hạn.

Với `docker stop` CLI, timeout cũng có thể được chỉ định bằng tùy chọn phù hợp, ví dụ:

~~~bash
docker stop --timeout 20 WORKER_CONTAINER
~~~

`WORKER_CONTAINER` chỉ là placeholder. Không chạy lệnh trên container production nếu chưa có quyền và kế hoạch drain. Quy tắc mặc định về timeout có thể khác theo hệ điều hành/container backend, nên khi cần chính xác hãy đặt giá trị rõ và đo kết quả.

### 3.3. SIGKILL không thể được xử lý bởi ứng dụng

`SIGKILL` hoặc OOM kill khiến process kết thúc ngay; không có callback cleanup đáng tin cậy. Cúp điện hoặc Docker host crash cũng không cho cơ hội drain. Vì vậy **bền vững của job không thể chỉ dựa vào handler SIGTERM**.

Các biện pháp bổ trợ:

- Durable queue hoặc job store thay vì chỉ giữ task trong RAM.
- Lease/visibility timeout để job chưa ACK có thể được giao lại.
- Idempotency keys để xử lý lại không tạo side effects trùng.
- Database transaction/outbox khi phối hợp nhiều writes và events.
- Số lần retry tối đa, backoff/jitter và dead-letter queue.
- Monitoring stuck jobs, lease expired, retry storms.

### 3.4. Những lệnh dễ bị nhầm

| Lệnh/cấu hình | Hành vi thường gặp | Có đảm bảo job đã xử lý đúng không? |
| --- | --- | --- |
| `docker stop` | Gửi tín hiệu dừng mềm rồi kill nếu quá hạn | Không |
| `docker kill` (mặc định) | Gửi `SIGKILL` ngay | Không, có thể mất cơ hội cleanup |
| `docker compose stop worker` | Dừng các container worker của project theo logic Compose | Không |
| `docker compose down` | Dừng/xóa containers và networks của project | Không; cần bảo vệ dữ liệu/lease |
| `docker restart` | Dừng và khởi động lại container | Không tự khôi phục job/ACK |
| `restart: unless-stopped` | Restart khi process dừng theo policy, trừ trạng thái stopped do người dùng | Không tự ACK/retry |
| `HEALTHCHECK` | Engine ghi nhận trạng thái healthy/unhealthy | Không tự restart khi unhealthy |

Một healthcheck chỉ xác nhận worker hiện đang đủ khả năng hoạt động theo contract đã định nghĩa. Nó **không phải** cơ chế tạo job, scheduler hay trình quản lý ACK của message broker.

## 4. Lịch chạy: cron ở đâu và ai chịu trách nhiệm kích hoạt?

Docker Engine **không tự biến một service Compose thành cron job**. Trong Compose, `restart` chỉ mô tả hành vi đối với vòng đời process/container, không có cú pháp chung kiểu “chạy mỗi thứ Hai lúc 03:00” với ngữ nghĩa scheduler đầy đủ.

Một lịch chạy cần trả lời:

- Ai là **nguồn sự thật** về lịch? Host cron, systemd timer, CI scheduler, Kubernetes CronJob, ứng dụng scheduler hay dịch vụ quản lý cloud?
- Mỗi mốc lịch phát sinh **một job** hay **một container job**?
- Nếu scheduler chạy trùng hoặc node restart, làm sao ngăn double enqueue?
- Nếu kỳ chạy bị bỏ lỡ do downtime, có chạy bù (catch-up) không?
- Múi giờ, DST, giờ lệch/đồng bộ NTP và lịch lễ được xử lý như thế nào?
- Một phiên chạy dài hơn chu kỳ kế tiếp thì **skip, queue hay chạy song song**?

### 4.1. Các mẫu thường gặp

| Mẫu | Cách dùng | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Host cron gọi `docker compose run --rm`** | Mỗi tick tạo one-off container | Đơn giản trên một host | Phụ thuộc host, Docker CLI permissions, overlap/missed run |
| **systemd timer gọi Compose** | Tạo one-off job theo timer | Có logs/quản lý service host, tùy cấu hình có persistent timer | Phụ thuộc OS/systemd |
| **CI scheduled pipeline** | Chạy job image theo lịch trong pipeline | Gắn với version/audit CI | CI runner downtime, credentials, hạn mức |
| **Scheduler service duy nhất** | Process scheduler phát job vào queue | Tùy biến lịch/nghiệp vụ | Cần HA/leader election và lưu trạng thái lịch |
| **Cron daemon trong container** | Daemon cron kích hoạt tasks bên trong container | Đóng gói runtime schedule cùng image | Signal/log/overlap/singleton và timezone khó hơn |
| **Job platform (CronJob/cloud scheduler)** | Scheduler tạo jobs theo policy nền tảng | Concurrency/retry/TTL theo hệ thống | Phụ thuộc platform và semantics cụ thể |

Không có mẫu nào tự bảo đảm **exactly-once side effect**. Với công việc tạo hóa đơn hoặc chuyển tiền, phải xử lý transaction/idempotency ở tầng nghiệp vụ, không chỉ dựa vào cron chạy đúng phút.

### 4.2. Dùng one-off container cho tác vụ định kỳ

Một mẫu lệnh được scheduler bên ngoài gọi:

~~~bash
docker compose -f /srv/app/compose.yaml -p batch-prod run --rm --no-deps -T worker python /app/tasks.py enqueue-slot
~~~

Đây là **mẫu đường dẫn và service**: file `/srv/app/compose.yaml`, image, script, mount/credentials cần tồn tại thật. `--no-deps` ngăn `run` tự khởi động dependencies do Compose mô tả; chỉ dùng khi backend/queue cần thiết đã được vận hành và bạn muốn fail rõ nếu chúng unavailable.

Lệnh `docker compose run` tạo **container một lần**, thực hiện lệnh rồi kết thúc; `--rm` dọn container kết thúc, nhưng dữ liệu phải được ghi **ra nguồn bền** (DB/object storage/queue) mới tồn tại qua vòng đời đó. Điều hành bằng lệnh này **khác** với `docker compose up -d` dùng cho workers hoạt động liên tục.

Trong host crontab (chỉ là ví dụ):

~~~crontab
*/5 * * * * /usr/bin/docker compose -f /srv/app/compose.yaml -p batch-prod run --rm --no-deps -T worker python /app/tasks.py enqueue-slot
~~~

Đừng sao chép nguyên crontab nếu Docker CLI không nằm ở `/usr/bin/docker` hoặc user chạy cron không có quyền Docker Engine. Cần thêm cơ chế ghi log, timeout, no-overlap/locking nếu task có thể chạy quá năm phút. **Quyền điều khiển Docker daemon rất nhạy cảm**; không cấp quyền này rộng rãi cho một cron user không tin cậy.

### 4.3. Cron bên trong container: được nhưng cần hiểu giới hạn

Một số hệ thống chạy cron daemon như process chính của container:

~~~dockerfile
# Ví dụ mang tính kiến trúc, không phải Dockerfile độc lập.
# Cron cần được cài và cron schedule được tạo trong image.
CMD ["crond", "-f", "-l", "8"]
~~~

`crond` và các flags phụ thuộc distro/implementation (BusyBox, Debian cron, cronie). Cần bảo đảm command thực sự tồn tại, ghi logs ra stdout/stderr hoặc hệ thống logging phù hợp, xử lý signal và có chính sách job concurrency.

**Vấn đề khi scale:** nếu `docker compose up --scale scheduler=3` và mỗi scheduler có cùng crontab, **cả ba** có thể phát cùng một job ở cùng phút. Với tác vụ phải chạy một lần, cần một scheduler duy nhất hoặc leader-election/distributed lock và idempotent enqueue. Việc không có published ports không giải quyết trùng lịch.

### 4.4. Timezone, DST, missed schedules

Một lịch `0 2 * * *` có thể xảy ra **0, 1 hoặc 2 lần** vào ngày chuyển giờ mùa hè ở một số timezone; một máy chạy UTC khác máy local. Đừng lấy giờ hiện tại của một container làm lịch chuẩn nếu công việc liên quan thời hạn thanh toán hoặc báo cáo pháp lý.

Nguyên tắc:

1. Ghi timezone sử dụng (ví dụ UTC) và cách quy đổi giờ nghiệp vụ.
2. Định nghĩa kỳ chạy bằng **slot ID** hoặc business date rõ ràng.
3. Khi kích hoạt trùng một slot, lưu job với **unique key**, coi enqueue trùng là idempotent.
4. Quy định có chạy bù cho slot bị bỏ lỡ không; nếu có, giới hạn backlog và thứ tự.
5. Dùng thời gian từ một nguồn đáng tin cậy khi cần phân tán; tránh dựa vào clock cục bộ sai lệch.

Trong lab bên dưới, một slot 5 phút được gắn ID dựa trên Unix epoch bucket. Đây là cách **minh họa chống enqueue trùng**; nó không tự trở thành lịch chạy bảo đảm ở production.

## 5. Queue semantics: ACK, lease và nguy cơ xử lý trùng

Khi worker nhận một message/job, phải xác định hệ thống phân phối công việc bảo đảm điều gì. Một số hệ thống giao **at-most-once**, nhiều hệ thống phổ biến theo hướng **at-least-once**, còn các tuyên bố exactly-once thường có phạm vi hẹp (ví dụ commit transaction ở trong một broker/DB) chứ không bảo đảm mọi side effect ở hệ thống ngoài.

### 5.1. ACK trước hay sau side effect?

Giả sử một job gửi email:

~~~mermaid
sequenceDiagram
    participant Q as Durable queue
    participant W as Worker
    participant E as Email provider
    Q->>W: Giao job J
    W->>E: Gửi email
    E-->>W: Provider chấp nhận
    W-xQ: Crash trước ACK
    Note over Q: Job J chưa được ACK
    Q->>W: Redeliver J
    W->>E: Gửi lại nếu thiếu dedupe
~~~

Nếu **ACK trước khi gửi**, crash sau ACK có thể khiến email **không bao giờ gửi**. Nếu **ACK sau khi gửi**, crash giữa gửi và ACK có thể khiến email được gửi **hai lần**. Docker restart policy không giải quyết được cửa sổ bất định này.

Giải pháp tùy nghiệp vụ:

- Dùng **idempotency key** để một lệnh nghiệp vụ chỉ được áp dụng một lần ở nơi có thể kiểm soát.
- Dùng transactional outbox khi cần phối hợp ghi DB và phát event.
- Với external provider, tận dụng request idempotency API khi provider hỗ trợ; nếu không, thiết kế dedupe hoặc xử lý trường hợp “không biết đã thực hiện chưa”.
- Chấp nhận rõ semantics at-least-once, giám sát duplicates, thử nghiệm crash ở từng ranh giới.

### 5.2. Lease/visibility timeout

Một queue có thể **ẩn job khỏi consumers khác** trong thời gian worker xử lý:

~~~text
pending --claim--> processing(owner=A, lease_until=T)
                     |-- complete + ACK --> completed
                     |-- worker dies --> lease expires --> pending/reclaim
~~~

Nếu worker chết do `SIGKILL` hay host crash, lease đến hạn sẽ cho phép job được giao lại. Để tránh **hai workers cùng xử lý** khi một job hợp lệ chạy quá thời hạn lease, cần **gia hạn lease/heartbeat** và kiểm tra **owner hoặc fencing token** khi commit.

Một lease cố định 30 giây **không an toàn** cho job có thể chạy 5 phút nếu có nhiều workers. Một worker cũ vẫn có thể ghi side effect sau khi bị coi lease-expired; kiểm tra owner tại bảng job chỉ ngăn một số updates của job store, **không ngăn mọi side effect ngoài DB**.

### 5.3. Retry, backoff và dead-letter

Không retry mọi lỗi như nhau:

| Loại lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Tạm thời** | Broker mất kết nối ngắn, HTTP 503 | Retry có backoff và jitter |
| **Giới hạn tốc độ** | HTTP 429 | Tôn trọng Retry-After/quota, giảm concurrency |
| **Lỗi dữ liệu vĩnh viễn** | Payload sai schema, thiếu trường bắt buộc | Không lặp vô hạn; đưa DLQ/điều tra |
| **Lỗi authorization** | Token không đủ quyền | Không spam retries khi chưa sửa quyền |
| **Kết quả bất định** | Timeout sau khi gửi request thanh toán | Tra cứu trạng thái/idempotency key trước retry |
| **Worker bị SIGKILL** | Đang xử lý chưa ACK | Reclaim sau lease, chống side effect trùng |

Đặt **max attempts**, retry budget, delay/backoff, dead-letter retention và khả năng replay theo policy. Poison message không được khiến worker crash liên tục và khóa toàn bộ queue.

### 5.4. Định danh job theo ý nghĩa nghiệp vụ

Ví dụ:

~~~text
report:customer-123:2026-11
invoice:order-456:v2
daily-sync:tenant-789:2026-11-30
~~~

Các ID trên chỉ là ví dụ tổng quát, **không** chứa dữ liệu bí mật. Unique key cần gắn với “một thao tác nghiệp vụ không được lặp” theo yêu cầu, không chỉ dựa vào random UUID khi có thể phát lại cùng yêu cầu. Dùng job ID cố định cho một slot không chứng minh kết quả cuối luôn exactly-once nếu side effect nằm ở hệ thống khác.

## 6. Scale workers: tăng song song nhưng không nhân cron

Với một worker service không có `container_name` hoặc published host port cố định:

~~~yaml
services:
  worker:
    image: example/worker:1
    command: ["python", "-m", "app.worker"]
    restart: unless-stopped
~~~

Có thể yêu cầu:

~~~bash
docker compose -p example-app up -d --scale worker=3
~~~

**Chỉ là cấu trúc minh họa:** image `example/worker:1` cần tồn tại; queue backend và handler phải được triển khai đúng. Nếu cùng message có thể được nhiều workers thấy, queue phải hỗ trợ **atomic claim/consumer group** hoặc lock/transaction tương đương.

### 6.1. Ba workers và một scheduler là hai con số khác nhau

~~~mermaid
flowchart TB
    S["Một scheduler duy nhất\nhoặc elected leader"] -->|"enqueue theo slot"| Q[("Queue / job store")]
    Q --> W1["worker-1"]
    Q --> W2["worker-2"]
    Q --> W3["worker-3"]
~~~

Bạn có thể tăng workers để giải quyết backlog nhưng vẫn giữ **một nơi phát job theo lịch**. Nếu scale luôn scheduler lên ba mà không có leader election, cả ba có thể enqueue trùng. Unique job ID/DB constraint giúp chống trùng, nhưng không thay thế quản trị lịch và khả năng catch-up.

### 6.2. Tài nguyên và giới hạn phụ thuộc

Một worker có 10 threads và DB connection pool 20; tăng lên 8 replicas có thể tạo tổng cộng **80 threads và tới 160 DB connections**. Số lượng phù hợp phải căn cứ CPU/RAM/IOPS, limits của database, rate limit API ngoài và thời gian xử lý mỗi job.

Nên theo dõi queue depth, oldest-job age, jobs completed/failed per minute, retries, dead-letter count, active leases, CPU, memory, network và downstream latency. Chỉ thấy `docker compose ps` hiển thị ba containers không chứng minh queue đang được giải phóng nhanh hơn.

### 6.3. Healthcheck riêng cho worker

Worker không có HTTP listener không cần tạo web server chỉ để có một `/healthz` bề ngoài. Có thể dùng tiến trình/probe kiểm tra consumer loop hoặc heartbeat mới, nhưng:

- Queue trống **không phải** worker unhealthy.
- Một job hợp lệ chạy lâu không phải worker stuck.
- Kiểm tra PID có thể báo khỏe khi consumer thread bị deadlock.
- Một queue mất kết nối ngắn có thể cần retry/backoff, không phải restart toàn bộ fleet.
- HEALTHCHECK `unhealthy` không tự restart container trong Docker Engine thông thường.

Với batch one-off, **exit code và job result** thường có ý nghĩa hơn container health status định kỳ.

## 7. Lab tự chứa: một worker với durable job store và graceful shutdown

Lab này sử dụng **Python standard library** (`sqlite3`, `signal`, `time`) và **named volume** trên **một Docker Engine**. Nó mô phỏng một durable job store đơn giản để quan sát vòng đời: `pending` → `processing` → `done`, cùng cơ chế owner/lease và trùng ID.

**Phạm vi an toàn:** lab không gửi email, không gọi Internet trong bước xử lý, không publish host port, không dùng database thật và không ghi thông tin nhạy cảm. Các “side effects” chỉ là log và cập nhật SQLite. **Không dùng mã lab làm production job queue**: thiếu renewal của lease, dead-letter queue, authentication, retry policy đầy đủ, multi-host storage và xử lý external side effects.

Tạo thư mục riêng:

~~~text
container-worker-lab/
├── Dockerfile
├── compose.yaml
├── tasks.py
└── .dockerignore
~~~

### 7.1. Tạo tasks.py — mã vòng đời jobs

Đoạn mã hoàn chỉnh:

~~~python
import os
import re
import signal
import socket
import sqlite3
import sys
import time
import uuid


DB_PATH = os.getenv("DB_PATH", "/data/jobs.sqlite3")
WORK_SECONDS = float(os.getenv("WORK_SECONDS", "8"))
LEASE_SECONDS = float(os.getenv("LEASE_SECONDS", "30"))
stopping = False


def connect():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def setup():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = connect()
    try:
        with conn:
            conn.execute(
                """CREATE TABLE IF NOT EXISTS jobs (
                       id TEXT PRIMARY KEY,
                       state TEXT NOT NULL,
                       attempts INTEGER NOT NULL DEFAULT 0,
                       owner TEXT,
                       lease_until REAL NOT NULL DEFAULT 0,
                       created_at REAL NOT NULL,
                       completed_at REAL
                   )"""
            )
    finally:
        conn.close()


def add(job_id):
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,80}", job_id):
        raise ValueError("Job ID must use 1..80 safe characters")
    conn = connect()
    try:
        with conn:
            cursor = conn.execute(
                """INSERT OR IGNORE INTO jobs
                   (id, state, created_at) VALUES (?, 'pending', ?)""",
                (job_id, time.time()),
            )
        print(
            "enqueued" if cursor.rowcount == 1 else "already exists",
            job_id,
            flush=True,
        )
    finally:
        conn.close()


def list_jobs():
    conn = connect()
    try:
        rows = conn.execute(
            """SELECT id, state, attempts, owner,
                      CAST(lease_until AS INTEGER)
               FROM jobs ORDER BY created_at, id"""
        )
        for job_id, state, attempts, owner, lease_until in rows:
            print(job_id, state, attempts, owner, lease_until)
    finally:
        conn.close()


def claim(owner):
    conn = connect()
    try:
        now = time.time()
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            """SELECT id FROM jobs
               WHERE state = 'pending'
                  OR (state = 'processing' AND lease_until <= ?)
               ORDER BY created_at, id LIMIT 1""",
            (now,),
        ).fetchone()
        if row is None:
            conn.commit()
            return None
        job_id = row[0]
        conn.execute(
            """UPDATE jobs
               SET state = 'processing', owner = ?,
                   attempts = attempts + 1, lease_until = ?
               WHERE id = ?""",
            (owner, now + LEASE_SECONDS, job_id),
        )
        conn.commit()
        return job_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def complete(owner, job_id):
    conn = connect()
    try:
        with conn:
            cursor = conn.execute(
                """UPDATE jobs
                   SET state = 'done', owner = NULL,
                       lease_until = 0, completed_at = ?
                   WHERE id = ? AND state = 'processing'
                     AND owner = ? AND lease_until > ?""",
                (time.time(), job_id, owner, time.time()),
            )
        return cursor.rowcount == 1
    finally:
        conn.close()


def handle_term(signum, frame):
    global stopping
    stopping = True
    print("SIGTERM: stop claiming; finish current job", flush=True)


def work():
    signal.signal(signal.SIGTERM, handle_term)
    owner = f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"
    print("worker started", owner, flush=True)

    while not stopping:
        job_id = claim(owner)
        if job_id is None:
            time.sleep(1)
            continue

        print("job started", job_id, flush=True)
        # Chỉ mô phỏng một công việc; không có side effect bên ngoài.
        time.sleep(WORK_SECONDS)
        if complete(owner, job_id):
            print("job completed", job_id, flush=True)
        else:
            print("lease lost; do not acknowledge", job_id, flush=True)

    print("worker stopped gracefully", flush=True)


def main():
    setup()
    if len(sys.argv) < 2:
        raise SystemExit("usage: tasks.py add ID | enqueue-slot | list | work")
    command = sys.argv[1]
    if command == "add" and len(sys.argv) == 3:
        add(sys.argv[2])
    elif command == "enqueue-slot" and len(sys.argv) == 2:
        # Một ID chung cho mỗi khung 5 phút UTC theo Unix epoch.
        add("scheduled-" + str(int(time.time()) // 300))
    elif command == "list" and len(sys.argv) == 2:
        list_jobs()
    elif command == "work" and len(sys.argv) == 2:
        work()
    else:
        raise SystemExit("invalid command or arguments")


if __name__ == "__main__":
    main()
~~~

**Cách đọc mã:**

- `setup()` tạo bảng **nếu chưa có**, dùng unique primary key `id` để ngăn *enqueue trùng cùng ID*.
- `claim()` dùng `BEGIN IMMEDIATE` của SQLite để **chọn và cập nhật một job trong transaction**, tránh hai worker bình thường claim cùng record tại cùng thời điểm.
- Job được đánh `processing` với `owner` và `lease_until`. Nếu worker biến mất, một lượt `claim` sau khi lease hết hạn có thể nhận lại job.
- `complete()` chỉ ghi `done` khi caller còn là **owner hiện hành** và lease chưa hết; đây là kiểm soát job-store, **không** phải bảo đảm exactly-once cho side effects bên ngoài.
- `handle_term()` chỉ đặt cờ, **không xử lý phức tạp trong signal handler**. Worker ngừng claim job mới và hoàn tất job đang làm trước khi thoát.
- `WORK_SECONDS` phải nhỏ hơn `LEASE_SECONDS` trong demo; nếu chạy quá lease, công việc có thể bị nhận lại và owner cũ không được ACK. Production cần renewal/fencing phù hợp.
- `enqueue-slot` tạo một ID ổn định cho mỗi khung năm phút, giúp hai lần gọi trong cùng slot không tạo hai bản ghi.

**Giới hạn quan trọng:** đây là cơ chế at-least-once **minh họa**, dùng đồng hồ host/Unix epoch và SQLite trên một filesystem. Nó không có cấp phát lease liên tục, không xử lý hoàn chỉnh crash của scheduler, dead-letter, backoff, transactional outbox, multi-node queue, mã hóa dữ liệu hoặc job cancellation. Không dùng kết quả chạy lab để tuyên bố cơ chế đã đạt exactly-once processing.

### 7.2. Dockerfile dùng một process chính

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app
COPY tasks.py /app/tasks.py
CMD ["python", "-u", "/app/tasks.py", "work"]
~~~

Image chỉ chứa Python stdlib và script. Không cần `curl`, SSH hoặc package manager để xử lý jobs. Không có `EXPOSE`/published port vì worker **không phục vụ HTTP**.

Vì lab dùng named volume mới ở `/data` và chưa có bước cấp quyền sở hữu, ví dụ cố ý sử dụng user mặc định của base image để tránh lỗi quyền khi tạo SQLite lần đầu. **Đây không phải cấu hình production đã harden**: production cần user không phải root, cấp quyền volume/UID/GID rõ ràng, root filesystem read-only khi phù hợp, resource limits, pin image digest và policy secrets/network. Không dùng `--privileged` để chữa lỗi quyền volume.

`.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.key
*.pem
__pycache__/
*.pyc
*.sqlite3
*.sqlite3-*
logs/
~~~

Không đưa credential hay file database phát sinh từ host vào build context. Các file job-state của lab sẽ nằm trong named volume lúc runtime, không được bake vào image.

### 7.3. Compose file cho worker và named volume

~~~yaml
services:
  worker:
    build: .
    image: jobs-lab:1
    init: true
    command: ["python", "-u", "/app/tasks.py", "work"]
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: unless-stopped
    environment:
      DB_PATH: /data/jobs.sqlite3
      WORK_SECONDS: "8"
      LEASE_SECONDS: "30"
    volumes:
      - jobs-data:/data

volumes:
  jobs-data:
~~~

Các giá trị cố ý phối hợp: công việc demo mất khoảng **8 giây**, thời gian dừng mềm **15 giây**, lease **30 giây**. Trong lab, khi nhận SIGTERM giữa một job 8 giây, worker thường có đủ thời gian hoàn tất và ACK trước khi hết grace period. Không áp dụng phép so sánh này cho công việc thực có thời gian xử lý không giới hạn.

`restart: unless-stopped` giúp worker được khởi động lại khi process tự thoát hoặc gặp lỗi theo restart policy, **không** tạo backup cho SQLite hoặc xử lý việc ACK/trùng job. Lệnh dừng thủ công không nên bị hiểu là yêu cầu restart worker ngay.

**Dữ liệu:** `jobs-data` là một named volume được Compose quản lý; khi container bị recreate, dữ liệu trong volume có thể tồn tại độc lập. Không dùng `docker compose down -v` khi muốn giữ trạng thái jobs. SQLite shared trên một Docker host trong lab **không phải** HA DB hoặc distributed broker.

### 7.4. Build image và enqueue một job trước khi worker chạy

Trong thư mục `container-worker-lab`:

~~~bash
docker compose -p worker-lab config
docker compose -p worker-lab build
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-001
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Kỳ vọng ban đầu:

~~~text
enqueued demo-001
demo-001 pending 0 None 0
~~~

Đây là **output minh họa**; cột `lease_until` ban đầu bằng 0. Lệnh `run` thực hiện một tác vụ CLI rồi tạo **container ngắn hạn**, không khởi động worker chạy vòng lặp lâu dài trong cấu hình `command` mặc định của service.

Vì tệp SQLite nằm trên named volume, container của lệnh `run` đầu tiên có thể bị xóa sau khi kết thúc mà bản ghi job vẫn tồn tại. Tệp database không nằm trong image hoặc writable layer của container tạm.

### 7.5. Bắt đầu worker lâu dài

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab ps
docker compose -p worker-lab logs --tail 40 worker
~~~

Worker khởi động, claim `demo-001`, đợi khoảng `WORK_SECONDS=8` rồi commit `done`. Quan sát sau khi job có đủ thời gian hoàn thành:

~~~bash
docker compose -p worker-lab exec -T worker python /app/tasks.py list
docker compose -p worker-lab logs --tail 80 worker
~~~

Kết quả thường có:

~~~text
demo-001 done 1 None 0
~~~

`attempts=1` nghĩa là đã được claim một lần trong lab. Nó không có nghĩa một email bên ngoài đã được gửi exactly once; chương trình không thực hiện side effect ngoài SQLite.

### 7.6. Thử duplicate enqueue

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-001
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Kỳ vọng in `already exists demo-001`. Unique primary key của SQLite giúp **không tạo hai records có cùng id**. Nó không tự ngăn hai HTTP API requests khác ID cùng tạo một nghiệp vụ trùng; idempotency key phải theo **ý nghĩa nghiệp vụ**.

### 7.7. Thử SIGTERM trong lúc xử lý job

Dùng **hai terminal** cùng thư mục lab. Trong terminal thứ nhất:

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-stop
docker compose -p worker-lab logs --follow worker
~~~

Khi log xuất hiện `job started demo-stop` (trong khoảng tám giây xử lý), ở terminal thứ hai:

~~~bash
docker compose -p worker-lab stop worker
~~~

Quan sát terminal thứ nhất: worker có thể log `SIGTERM: stop claiming; finish current job`, sau đó `job completed demo-stop` và `worker stopped gracefully`. Nếu thao tác quá chậm, job có thể đã hoàn tất trước khi bạn gửi SIGTERM; đó không phải lỗi, hãy thử với một ID khác.

Trong lab này, `stop_grace_period: 15s` lớn hơn một công việc giả lập tám giây nên worker **thường** hoàn tất trước khi bị cưỡng bức dừng. Đây chỉ là ví dụ có điều kiện; host bị tải nặng hoặc signal không được forward đúng có thể cho kết quả khác.

Kiểm tra sau stop:

~~~bash
docker compose -p worker-lab ps -a
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Đừng gộp việc dừng worker với dừng database hoặc xóa volume trong cùng thao tác: cần giữ job store để kiểm tra kết quả và khôi phục.

### 7.8. Bắt đầu lại sau khi dừng mềm

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab logs --tail 40 worker
docker compose -p worker-lab exec -T worker python /app/tasks.py list
~~~

Các job `done` không được `claim()` chọn lại vì truy vấn chỉ xét `pending` hoặc `processing` có lease hết hạn. Lý do là **trạng thái bền** trong SQLite, không phải vì Docker nhớ job nào “đã hoàn thành”.

### 7.9. Tuỳ chọn nâng cao: mô phỏng bị SIGKILL

**Chỉ áp dụng cho project `worker-lab` tự tạo trong lab.** Không gửi `SIGKILL` tới worker production nếu chưa có kế hoạch khôi phục.

Ở terminal thứ nhất:

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add demo-kill
docker compose -p worker-lab logs --follow worker
~~~

Ngay khi thấy `job started demo-kill`, ở terminal thứ hai:

~~~bash
docker compose -p worker-lab kill -s SIGKILL worker
docker compose -p worker-lab ps -a
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Tùy restart policy/Engine và thời điểm quan sát, worker có thể được khởi động lại hoặc ở trạng thái đã dừng. Job chưa hoàn thành thường còn `processing` cùng `owner` và `lease_until`. Ngay sau SIGKILL, **không nhất thiết** được claim lại vì lease chưa hết.

Sau khi **lease của job đó thực sự hết hạn** (xem timestamp epoch trong `list`) và worker đã chạy trở lại:

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab logs --tail 100 worker
docker compose -p worker-lab exec -T worker python /app/tasks.py list
~~~

Worker có thể reclaim job và `attempts` tăng từ 1 lên 2. Nếu log chỉ thấy một lần claim vì job đã kịp hoàn thành trước khi kill, hãy thử lại với ID mới và gửi tín hiệu sớm hơn.

**Điểm quan trọng:** lab không gửi thông tin ra bên ngoài nên reprocessing không gây trùng email/thanh toán. Một worker production phải có **idempotency, fencing/lease renewal và kiểm soát side effects**, không thể chỉ copy đoạn SQLite này.

### 7.10. Thử scheduled slot và chống enqueue trùng

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py enqueue-slot
docker compose -p worker-lab run --rm -T worker python /app/tasks.py enqueue-slot
docker compose -p worker-lab run --rm -T worker python /app/tasks.py list
~~~

Nếu hai lệnh được gọi trong **cùng khung 5 phút UTC theo Unix epoch**, lệnh thứ hai thường in `already exists scheduled-...`. Nếu qua ranh giới slot, chúng tạo hai ID khác nhau — đó là hành vi đúng theo phép chia thời gian.

Đây là mẫu chống **duplicate enqueue trong cùng slot**, không tự xử lý missed schedules. Một scheduler production cần đánh dấu slot đã phát, quét bù sau downtime và giới hạn backlog theo chính sách riêng.

### 7.11. Dọn container nhưng giữ dữ liệu bền

~~~bash
docker compose -p worker-lab down
docker volume ls
~~~

`down` thông thường xóa containers và network của project nhưng **không tự xóa named volume** `jobs-data`. Có thể thử tạo lại worker hoặc chạy một lệnh `run ... list` để thấy bản ghi vẫn tồn tại.

Nếu bạn **thực sự muốn xóa dữ liệu của lab**, chỉ thực hiện sau khi đã xác minh chính xác project và volume, không dùng lệnh xóa tổng quát:

~~~bash
# CHỈ dành cho lab, xóa vĩnh viễn named volume thuộc project này.
docker compose -p worker-lab down -v
~~~

**Cảnh báo:** `down -v` có thể xóa named volumes được khai báo của project; trên production nó có thể xóa dữ liệu không thể khôi phục nếu thiếu backup. Không thực hiện chỉ để “khởi động lại job”, không dùng `docker system prune --volumes` trên Engine dùng chung.

## 8. Đọc đúng kết quả lab: điều gì được chứng minh?

| Thử nghiệm | Điều lab chứng minh | Điều **không** được chứng minh |
| --- | --- | --- |
| Enqueue rồi xóa one-off container | Job record tồn tại trên named volume | Named volume là HA storage nhiều nodes |
| Gửi SIGTERM giữa job 8 giây | Worker có thể drain job trong grace | Mọi job bất kỳ luôn hoàn tất trước shutdown |
| Gửi SIGKILL giữa job | Job chưa ACK có thể reclaim khi lease hết | Side effects bên ngoài exactly once |
| Gọi add cùng ID hai lần | Unique key ngăn tạo record trùng ID | Mọi thao tác cùng nghiệp vụ đều được dedupe |
| Enqueue-slot hai lần | Slot ID giúp chống phát job trùng slot | Scheduler sẽ không bỏ lỡ lịch |
| `docker compose up` sau `down` | Container mới thấy dữ liệu trên volume | Docker Compose tự backup/replicate volume |
| `restart: unless-stopped` | Worker process có thể được khởi động lại | Queue ACK, compensation hoặc retry nghiệp vụ tự có |

### 8.1. Vì sao không scale worker SQLite lab lên nhiều host?

SQLite là database nhúng trên một filesystem và có cơ chế locking/transactions phù hợp cho một số mẫu concurrent local access. Nhưng **named volume local của Docker Engine không phải shared/distributed storage** trên nhiều nodes. Driver/network filesystem có thể có semantics locking khác nhau; không dùng một file SQLite qua nhiều máy bằng cách mount tùy tiện rồi kỳ vọng nó hoạt động như message broker phân tán.

Với nhiều replicas và production, dùng backend queue/DB có giao thức, ACK/transaction, retry/visibility semantics và HA phù hợp. Sau đó thử crash recovery, duplicate delivery, network partition và failover theo công nghệ được chọn.

### 8.2. Vì sao lease owner check vẫn chưa đủ?

Một worker cũ có thể thực hiện side effect bên ngoài (ví dụ đã chuyển khoản) **trước khi** gọi `complete()`. Nếu lease hết hạn và một worker mới xử lý cùng job, hai side effects có thể đã xảy ra dù SQLite từ chối ACK của owner cũ.

Đó là lý do production cần idempotency keys **ở nơi phát sinh side effect**, transaction/outbox hoặc cơ chế dedupe mạnh tại provider, kết hợp fencing token/ownership kiểm soát những writes có thể bị worker cũ thực hiện. Không được tuyên bố “có lease nghĩa là exactly once”.

## 9. Chọn cách chạy tác vụ trong Docker Compose

### 9.1. Worker lâu dài: up -d

~~~bash
docker compose -p worker-lab up -d worker
docker compose -p worker-lab ps
docker compose -p worker-lab logs --tail 100 worker
~~~

Thích hợp với worker cần liên tục đọc queue. Nếu container dừng bất ngờ, restart policy có thể giúp khởi động lại process; việc phục hồi jobs phụ thuộc queue/job store. Các biến môi trường hoặc file cấu hình cập nhật **không tự xuất hiện** trong process đang chạy, cần kế hoạch recreate đúng và safe drain.

### 9.2. One-off job: run --rm

~~~bash
docker compose -p worker-lab run --rm -T worker python /app/tasks.py add one-off-01
~~~

Một container mới chạy command được truyền vào thay command mặc định của service. Nếu command trả exit code khác 0, scheduler/CI phải ghi nhận **job command failed**; không coi `--rm` là bảo đảm thành công.

**Không** dùng `docker compose exec worker ...` nếu mục tiêu là chạy one-off độc lập không phụ thuộc worker đã chạy. `exec` chỉ chạy được khi container đích đang running và gắn với vòng đời container đó; `run` phù hợp hơn khi cần scheduler tạo một tác vụ riêng. Tuy vậy, `exec` hữu ích để chẩn đoán hoặc gọi command quản trị đã được kiểm soát.

### 9.3. Khởi tạo database/migration: one-off có checkpoint

Ví dụ mô hình:

~~~yaml
services:
  migrate:
    image: example/app:1
    command: ["./app", "migrate"]
    restart: "no"

  api:
    image: example/app:1
    command: ["./app", "serve"]
~~~

Đây là cấu hình **minh họa**. Migrations phải được thực hiện bởi một tác vụ **được điều phối**, có thể idempotent hoặc có migration history/lock; không lặp trong mỗi replica của `api`. `restart: "no"` không ngăn operator/CI gọi migration hai lần, nên migration vẫn phải chịu được retry theo yêu cầu.

Compose có thể mô tả `depends_on: condition: service_completed_successfully` khi phiên bản CLI hỗ trợ, để một service đợi job init hoàn thành. Nhưng **đợi thành công khi startup** không đồng nghĩa migration được điều phối an toàn qua mọi deploy/rollback hay bảo đảm schema tương thích với phiên bản app cũ. Cần runbook và kiểm soát concurrency.

### 9.4. Vì sao không chỉ thêm sleep infinity?

Đôi khi người phát triển viết:

~~~yaml
services:
  batch:
    image: example/app:1
    command: ["sleep", "infinity"]
~~~

để giữ container sống, rồi gọi `docker compose exec batch ./task` từ bên ngoài. Đây có thể hữu ích cho **môi trường debug**, nhưng thường là thiết kế sai cho **production scheduled job**:

- PID 1 không phản ánh tiến độ/thành công của task thật.
- Task chết nhưng container vẫn `running`.
- Restart policy chỉ thấy `sleep`, không biết task đã thất bại.
- Khi `down`, tác vụ `exec` có thể bị cắt không có contract riêng.

Ưu tiên một **one-off container cho từng batch**, trả exit code và kết quả có thể kiểm tra, hoặc một worker process thực sự làm PID 1 cho queue consumer lâu dài.

## 10. Chiến lược dừng mềm theo loại tác vụ

Không phải mọi tác vụ đều cần “đợi hoàn thành bằng mọi giá”. Hãy phân loại:

| Loại tác vụ | Khi SIGTERM | Nếu hết grace |
| --- | --- | --- |
| Job ngắn, idempotent | Ngừng claim, hoàn tất, ACK | Retry từ queue nếu chưa ACK |
| Upload/resize lớn | Checkpoint/ghi phần có thể tiếp tục | Xóa partial artifact hoặc resume theo marker |
| Transaction DB | Commit nếu đã hoàn tất hoặc rollback an toàn | DB transaction cleanup/rollback theo driver |
| HTTP request worker | Ngừng nhận request mới, drain active requests | Client retry; dùng idempotency cho side effects |
| Email/SMS provider call | Ghi idempotency key/trạng thái provider | Tra cứu kết quả trước khi gửi lại |
| Streaming consumer | Ngừng poll, xử lý/commit offsets theo semantics broker | Redelivery từ offset/lease chưa commit |
| Cron scheduler | Ngừng phát job mới, lưu trạng thái lịch nếu có | Reconcile/missed slots từ durable schedule |

### 10.1. Thứ tự graceful drain nên kiểm chứng

~~~mermaid
flowchart TD
    A["SIGTERM nhận được"] --> B["draining=true / readiness giảm"]
    B --> C["Ngừng poll hoặc claim job mới"]
    C --> D{"Có job đang chạy?"}
    D -->|Không| H["Flush log, đóng kết nối, exit"]
    D -->|Có| E{"Job kết thúc kịp grace?"}
    E -->|Có| F["Commit bền/ACK có xác minh"]
    F --> H
    E -->|Không| G["Checkpoint/nhả lease hoặc chấp nhận reclaim theo policy"]
    G --> H
~~~

Không phải mọi broker đều cho phép “nhả lease” ngay; một số hệ thống chỉ redeliver sau visibility timeout. Đừng ép xóa một message khỏi queue khi job chưa commit kết quả. Và không xử lý SIGTERM bằng một thao tác `exit(0)` ngay lập tức nếu có công việc đang chạy cần được lưu.

### 10.2. Dừng thật và restart policy

Một số người thấy `restart: always`/`unless-stopped` rồi cho rằng “bất kỳ lý do nào container dừng thì Docker luôn tạo lại worker”. Restart policy có quy tắc riêng với **manual stop**, thời điểm policy có hiệu lực và daemon restart. Phải thử theo Engine/Compose version thực tế và kiểm tra `docker events`/`docker compose ps`.

Nếu worker chủ động thoát `0` khi queue đang rỗng nhưng mục tiêu là chạy **liên tục**, restart policy có thể gây vòng start/exit. Ngược lại, nếu worker được thiết kế là một **batch kết thúc bình thường**, đừng đặt restart policy khiến batch lặp mãi sau khi exit 0.

### 10.3. Dừng quá nhanh là một lỗi cấu hình, không chỉ là lỗi code

Ví dụ app cần khoảng 45 giây để hoàn thành công việc hiện tại, nhưng Compose đặt:

~~~yaml
stop_grace_period: 5s
~~~

Container thường sẽ bị cưỡng bức trước khi worker kịp hoàn tất. Nếu job không có checkpoint/retry, dữ liệu có thể mất. Nhưng không nên chỉ tăng grace period thành một giờ khi shutdown ảnh hưởng rollout/host maintenance. Hãy giảm kích thước job, chia subtasks, hỗ trợ cooperative cancellation, gia hạn lease và đặt grace theo đo lường có giới hạn.

## 11. Observability: xem job, worker và scheduler như ba đối tượng khác nhau

Một dashboard chỉ có `container running`/`CPU` sẽ không đủ để biết hệ thống xử lý công việc tốt. Nên theo dõi ở ba tầng:

**Tầng container**

- Số replicas running/restarting/exited, PID 1 exit code, `OOMKilled`, health status nếu có.
- CPU, memory, file descriptors, disk usage, network reachability.
- SIGTERM arrival, shutdown duration, signal forwarding, stop grace timeout.

**Tầng worker**

- Worker identity, số tasks đang xử lý, thời gian idle, thời gian xử lý.
- Lỗi kết nối queue, lease renewal, ACK failures, pool saturation.
- Số worker đang draining và số lần worker bị kill trong khi còn active job.

**Tầng job/scheduler**

- Queue depth và **tuổi của job cũ nhất**, không chỉ số lượng pending.
- Jobs completed/failed/retried trên đơn vị thời gian, p95/p99 processing latency.
- Lease expired, attempts, poison messages, dead-letter count.
- Các kỳ lịch đã chạy, bị bỏ lỡ, được chạy bù và số duplicate enqueue.
- Tính đúng đắn của side effects và duplicate suppression.

### 11.1. Lệnh Docker cơ bản khi điều tra

~~~bash
docker compose -p worker-lab ps -a
docker compose -p worker-lab logs --timestamps --tail 100 worker
docker stats --no-stream
docker compose -p worker-lab ps -q worker
~~~

Nếu có container ID, có thể:

~~~bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' CONTAINER_ID
~~~

Thay `CONTAINER_ID` bằng ID **thật** trong project. Không chạy một lệnh kill/remove khi bạn chỉ định điều tra.

### 11.2. Vì sao log cần job ID và attempt?

Một log dạng:

~~~text
job_id=demo-001 attempt=2 owner=worker-abc event=started
job_id=demo-001 attempt=2 owner=worker-abc event=completed
~~~

hữu ích hơn chỉ ghi `done`. Nó giúp phân biệt job chạy lần đầu, chạy lại do crash, hoặc hai workers xử lý song song do lease expired. Trong production cần correlation/request ID, trace across API → queue → worker → dependency, **không log toàn bộ payload có dữ liệu cá nhân hoặc access token**.

### 11.3. Timeout và backpressure

Nếu queue tăng mãi nhưng CPU worker thấp, có thể worker chờ database/API, timeout dài hoặc connection pool nhỏ. Nếu CPU worker 100% mà queue tăng, cần đo throughput và tối ưu trước khi tăng replicas. Nếu downstream rate limited, scale workers quá nhiều có thể gây retry storm.

Nguyên tắc backpressure:

1. Có giới hạn concurrency theo worker và tổng fleet.
2. Có retry budget và backoff/jitter.
3. Có cơ chế tạm ngừng nhận jobs khi không đủ tài nguyên.
4. Đo age of oldest job và yêu cầu SLA, không chỉ CPU utilization.
5. Có phương án giảm rate producer hoặc ưu tiên jobs khẩn cấp khi backlog lớn.

## 12. Bảo mật khi triển khai tác vụ nền

Worker thường có quyền chạm tới dữ liệu nhạy cảm, database, file storage hoặc third-party APIs. Việc không publish HTTP port **không tự khiến worker an toàn**.

### 12.1. Chỉ cấp quyền cần thiết

- Dùng user không phải root nếu có thể; cấp sở hữu/permissions cho mounted volumes trước khi chạy.
- Không mount `/var/run/docker.sock` cho worker nếu không thật sự cần điều khiển Engine; quyền Docker API rất nhạy cảm.
- Chỉ gắn worker vào network cần để kết nối queue/database, không phải mọi network của project.
- Không publish database/queue admin ports lên host chỉ để worker kết nối; dùng service DNS và container ports trong user-defined network.
- Đặt resource limits thích hợp để một job lỗi không làm nghẽn toàn host.
- Kiểm soát egress/allowlists/TLS theo yêu cầu khi worker gọi external provider.

### 12.2. Secrets phải được xử lý riêng

Không đưa token vào Dockerfile `ARG`/`ENV`, CLI command, tên job, log hoặc ảnh build. Với Docker Compose, cân nhắc `secrets:`/secret manager và file permissions theo runtime, không coi `.env` là kho bí mật an toàn.

Khi một API key bị lộ qua logs/history, cần thu hồi/rotate credential và đánh giá phạm vi, không chỉ xóa một dòng khỏi Git.

### 12.3. Chống job payload injection

Nếu job store nhận dữ liệu từ người dùng, validate schema và types, giới hạn kích thước payload, không nối payload thành lệnh shell kiểu:

~~~python
# KHÔNG AN TOÀN: shell command nhận trực tiếp dữ liệu người dùng.
os.system("convert " + user_supplied_filename)
~~~

Thay vào đó dùng API thư viện hoặc `subprocess.run([...], shell=False)` với allowlist, đường dẫn được xác thực và sandbox theo chính sách. Worker thường chạy ngoài request/response nên việc khai thác có thể âm thầm; cần audit logs, hạn mức và cập nhật dependencies.

### 12.4. Tăng worker replicas làm tăng phạm vi credential

Nếu mọi replica dùng cùng secret, số processes có quyền truy cập secret cũng tăng. Khi cần identity riêng từng workload, dùng cơ chế cấp phát danh tính dịch vụ của hạ tầng phù hợp, không tự tạo “credential theo container index” dựa vào tên Compose sinh ra. Tránh để một scheduler có quyền khởi tạo container tùy ý trên production host nếu chỉ cần enqueue jobs.

### 12.5. Image supply chain vẫn quan trọng

Pin image reference/digest theo policy, dùng multi-stage/BuildKit phù hợp, tránh copy secret vào layer, scan vulnerability/SBOM, quản lý provenance và thực hiện smoke tests đúng final runtime image. Worker không có HTTP listener vẫn có thể mang dependency lỗi thời hoặc rò credential qua môi trường.

## 13. Chẩn đoán lỗi tác vụ nền, lịch và shutdown

| Triệu chứng | Giả thuyết ưu tiên | Bằng chứng cần xem | Hướng xử lý |
| --- | --- | --- | --- |
| Worker không xử lý job nào | Sai queue name, config, network, consumer loop | Logs, queue depth, DNS, env | Sửa kết nối/consumer; thử một job giả |
| Container `running` nhưng queue không giảm | Worker bị kẹt, dependency chậm, concurrency thấp | Job start/end metrics, pool, tracing | Tìm bottleneck, timeout, backpressure |
| Container restart liên tục | PID 1 exit/crash/OOM, restart policy | `ps -a`, `logs`, ExitCode/OOMKilled | Sửa root cause, không che bằng restart loop |
| Container không thoát khi `stop` | Signal không tới worker, job không huỷ được, shell wrapper | Process tree, logs SIGTERM, grace config | Dùng exec form/init, drain và deadline |
| Job mất sau khi restart | Chỉ giữ task trong RAM/writable layer | Queue/DB persistence, volume mount | Durable job store, ACK đúng thời điểm |
| Job chạy hai lần | At-least-once redelivery, lease hết hạn, scheduler trùng | ID/attempt/owner, broker logs | Idempotency, lease renewal, fencing |
| Job `processing` mãi | Worker chết, lease không hết, không có sweeper | Lease timestamp, worker heartbeat | Reclaim theo policy, cảnh báo stuck |
| Cả ba replicas chạy cùng cron | Scheduler nằm trong từng replica | Crontab, số replica, log từng instance | Singleton scheduler/leader + unique slot |
| Lịch chạy bị bỏ lỡ | Host/CI downtime, timezone, cron misconfig | Scheduler logs, missed-slot table | Catch-up policy và lịch bền |
| One-off job liên tục chạy lại | `restart`/scheduler gọi trùng, exit policy sai | Scheduler invocation, container events | Tách one-off, kiểm soát retry |
| Queue backlog tăng sau khi scale | Downstream bão hòa, rate limit, contention | DB connections, 429, p95 latency | Pool/rate budgets, backpressure |
| `SIGKILL` khiến trùng side effects | ACK sau external effect, redelivery | Provider request ID, job attempts | Dedupe tại hệ thống đích, outbox |
| Named volume vẫn có dữ liệu sau `down` | Đó là hành vi bền có chủ đích | `docker volume ls`, Compose volumes | Giữ/backup; đừng `down -v` tùy tiện |
| Worker thiếu quyền ghi `/data` | UID/GID không khớp volume | Error permission denied, mount owner | Provision quyền đúng; không dùng privileged |
| `HEALTHCHECK` healthy nhưng job bị kẹt | Probe chỉ kiểm tra PID hoặc DB kết nối | Probe command, job progress metrics | Đổi health contract, thêm stuck job alarm |

### 13.1. Quy trình chẩn đoán theo tầng

~~~mermaid
flowchart TD
    A["Job chưa hoàn tất"] --> B{"Có durable job record/message?"}
    B -->|Không| C["Producer/transaction/enqueue failed"]
    B -->|Có| D{"Có worker running?"}
    D -->|Không| E["ps, logs, exit, OOM, restart policy"]
    D -->|Có| F{"Job được claim/leased?"}
    F -->|Không| G["Queue config, network, permissions, pool"]
    F -->|Có| H{"Worker có tiến triển?"}
    H -->|Không| I["Dependency, deadlock, timeout, resource"]
    H -->|Có| J{"Kết quả commit/ACK?"}
    J -->|Không| K["Transaction, provider state, retry semantics"]
    J -->|Có| L["Kiểm tra đúng nghiệp vụ, không chỉ exit code"]
~~~

Đây là thứ tự điều tra **đã có bằng chứng**. Không vội scale workers chỉ vì backlog lớn nếu lỗi thực nằm ở database bị khóa, secret hết hạn hoặc rate limit của external API.

### 13.2. Điều tra khi SIGTERM không đến worker

Kiểm tra Dockerfile:

~~~dockerfile
# Ưu tiên:
CMD ["python", "-u", "/app/worker.py"]
~~~

So với shell:

~~~dockerfile
# Dễ gây vấn đề signal nếu shell không forward:
CMD python -u /app/worker.py
~~~

Không phải mọi shell form đều luôn sai, nhưng PID 1 thường là shell và hành vi forwarding có thể khác mong muốn. Nếu cần setup ở entrypoint shell, dùng `exec` cho tiến trình chính. Với nhiều child processes, cân nhắc `init: true` và supervisor đúng.

### 13.3. Khi log báo "permission denied" sau khi chuyển non-root

Một lỗi phổ biến là Dockerfile đặt `USER 10001:10001`, còn named volume `/data` được tạo/khôi phục với owner root và không cho phép UID đó ghi. Cách khắc phục đúng là **provision ownership/permissions** của volume qua deployment step, init container/service được cấp quyền có kiểm soát hoặc storage driver có hỗ trợ, rồi chạy worker dưới UID không phải root.

Không chuyển sang `chmod 777` hoặc `--privileged` chỉ vì tiện. Trên Docker Desktop/Windows/macOS, ownership/mount semantics có thể khác Engine Linux trực tiếp; phải thử trên backend tương đồng production.

### 13.4. Khi healthcheck unhealthy nhưng worker vẫn chạy

Docker Engine **không tự restart** container chỉ vì trạng thái unhealthy. Nếu probe xác minh “queue có backlog = 0” thì worker sẽ unhealthy bất cứ khi nào hệ thống có nhiều jobs — **định nghĩa health sai**. Probe nên đo khả năng consumer tiếp tục tiến triển, còn backlog là **metric** để alert/scale riêng.

### 13.5. Khi lệnh cron thành công nhưng không có kết quả

Kiểm tra ít nhất bốn bước:

1. Scheduler **có thật sự gọi** command (timestamp, exit code, stderr) không?
2. Command có **enqueue được durable job** (có record/message và idempotency key) không?
3. Worker có **claim/ACK job** và ghi kết quả bền không?
4. Người dùng/consumer có đọc đúng trạng thái kết quả không?

Một lệnh `docker compose run --rm` exit code 0 của **producer** chỉ nói enqueue command hoàn tất; công việc được xử lý bất đồng bộ **chưa chắc đã hoàn thành**.

## 14. Thiết kế triển khai nhiều môi trường

### 14.1. Development

- Một worker replica, queue giả/test DB, jobs ID không chứa thông tin nhạy cảm.
- Lịch chạy có thể được kích hoạt thủ công để quan sát rõ từng lần.
- Dùng log stdout/stderr và dữ liệu test có thể xoá.
- Kiểm tra SIGTERM trong lúc job đang chạy, SIGKILL/timeout và retry.
- Không dừng Engine/host dùng chung để mô phỏng crash nếu không có quyền.

### 14.2. CI / Integration tests

- Test một one-off job trả exit code đúng khi thành công/thất bại.
- Test idempotent enqueue cùng key từ hai producers đồng thời.
- Test worker redelivery khi bị kill trước ACK và sau side effect đã commit.
- Test backlog, lease expiry, retry budget, DLQ và ordering theo backend thực.
- Kiểm tra Compose `config`, mount paths, secrets, runtime UID và signal forwarding trên final image.
- Không lưu thông tin nhạy cảm trong logs/artifacts CI.

### 14.3. Production

- Chọn durable broker/DB được vận hành có backup/HA khi cần.
- Đặt queue/topic names, identity, TLS, permissions và quotas theo môi trường.
- Phân tách scheduler khỏi workers; có leader election nếu scheduler chạy nhiều replicas.
- Dùng rollout/drain có deadline, không xem `up --scale` trên một host là HA.
- Giới hạn concurrency theo database, provider, I/O, CPU/RAM và job priority.
- Có alert cho oldest-job age, poison messages, stuck leases và missed schedules.
- Có runbook replay/DLQ, idempotency và điều tra trạng thái không chắc chắn.
- Có rollback cho code, nhưng cũng có kế hoạch tương thích schema/payload khi jobs cũ còn tồn đọng.

### 14.4. Tương thích payload khi rolling deploy

Một vấn đề thường bị bỏ qua: khi deploy image worker mới, **queue còn jobs được tạo bởi API phiên bản cũ**. Worker mới phải hiểu payload schema cũ hoặc có migration/upcasting. Ngược lại, trong rolling deploy, API mới có thể enqueue payload mà worker cũ chưa đọc được.

Nên version payload:

~~~json
{
  "job_type": "generate_report",
  "schema_version": 2,
  "job_id": "report-2026-11-30-001",
  "payload": {
    "report_key": "demo"
  }
}
~~~

Đây là **dữ liệu giả**. Trong hệ thống thật, cần schema validation, backward/forward compatibility policy, TTL, DLQ/replay, giới hạn kích thước và tách secrets khỏi payload.

### 14.5. Multi-stage builds và command theo role

Có thể build một image gồm application binary, rồi chạy với command role khác nhau:

~~~yaml
services:
  api:
    image: example/app:sha256-pinned
    command: ["/app", "serve"]
  worker:
    image: example/app:sha256-pinned
    command: ["/app", "consume"]
  scheduler:
    image: example/app:sha256-pinned
    command: ["/app", "schedule"]
~~~

Ví dụ trên chỉ thể hiện **kiến trúc**, không phải image tồn tại thật; chuỗi `example/app:sha256-pinned` cũng không phải cú pháp pin image digest thực tế. Khi pin digest, dùng dạng `repository@sha256:<digest-hex>` theo registry/image thực và bảo đảm multi-platform compatibility.

Không dùng cùng `restart`/`healthcheck` cho mọi role nếu hành vi khác nhau; one-off batch nên trả exit code, scheduler cần chính sách phát job theo slot, worker cần drain/ACK, còn API cần readiness theo HTTP contract.

## 15. Bài tập và tình huống ứng dụng

### Bài A — Phân loại ba loại process

Một ứng dụng thương mại điện tử có web API, xử lý ảnh upload, báo cáo doanh thu mỗi đêm và migration khi deploy.

1. Xác định thành phần nào chạy lâu dài, thành phần nào chạy theo job, thành phần nào nên chạy một lần.
2. Phác thảo service `api`, `worker` và cơ chế scheduler trong Compose.
3. Giải thích tại sao không đặt cron gửi báo cáo trong **mỗi web replica**.
4. Xác định dữ liệu nào cần nằm ngoài container writable layer.
5. Nêu các sự kiện nào phải dùng idempotency key.

### Bài B — Dừng mềm worker đang xử lý

Theo lab phần 7:

1. Enqueue `demo-stop` và chờ worker log `job started`.
2. Gửi `docker compose stop worker` trong khoảng xử lý.
3. Ghi log SIGTERM/finish/exit và so sánh với cấu hình `stop_grace_period`.
4. Kiểm tra `tasks.py list` sau stop, xác định job đã `done` hay còn `processing`.
5. Nêu cách xử lý nếu job có thể chạy 20 phút nhưng grace chỉ 30 giây.

**Câu hỏi:** vì sao không gọi `exit(0)` ngay trong signal handler để “dừng nhanh”?

### Bài C — Bị SIGKILL và redelivery

1. Enqueue một ID mới, bắt đầu xử lý, kill **đúng container lab** bằng SIGKILL.
2. Kiểm tra record `processing`, `owner`, `lease_until`.
3. Dự đoán khi lease chưa hết hạn và khi đã hết hạn.
4. Khởi động worker lại; xem `attempts` của record.
5. Giải thích vì sao SQLite có unique `id` vẫn không bảo đảm không gửi email hai lần nếu worker thật gửi email trước ACK.
6. Nêu điều kiện cần để một lease owner cũ không được phép ghi side effect sau khi lease đã bị thay.

### Bài D — Thiết kế lịch chạy mỗi năm phút

Một job thu thập số liệu được chạy theo lịch:

1. Chọn cron host, CI scheduler, container cron hay một scheduler service. Giải thích tradeoff.
2. Định nghĩa slot ID ổn định cho từng kỳ năm phút (UTC/epoch bucket).
3. Nếu scheduler gọi cùng slot ba lần, phải làm gì để chỉ có một record job?
4. Nếu host downtime 17 phút, có cần chạy bù ba hoặc bốn slots không? Nêu quy tắc nghiệp vụ thay vì đoán.
5. Nếu job chạy 9 phút nhưng lịch mỗi 5 phút, chọn **skip/queue/parallel** và giải thích.
6. Thiết kế cảnh báo khi một slot không được phát hoặc quá lâu chưa completed.

### Bài E — Scale worker queue

Giả sử ba workers cùng đọc 500 jobs:

- Vì sao cần atomic claim/consumer-group semantics?
- Vì sao không đặt `container_name: worker-fixed` rồi yêu cầu `--scale worker=3`?
- Với job gửi email 3 phút, lease 30 giây gây nguy cơ gì?
- Database cho tối đa 100 connections, mỗi worker dùng pool 25: còn được scale tối đa bao nhiêu trước khi tính những client khác?
- Nếu provider trả HTTP 429, tăng worker replicas có giúp không?
- Vì sao queue depth và oldest-job age cần được theo dõi cùng nhau?

### Bài F — Mổ xẻ một sự cố deployment

Giả sử:

~~~text
12:00  CI deploy web+worker: version B
12:01  Hai worker replicas nhận cùng job report-01
12:02  Hệ thống gửi báo cáo hai lần
12:03  Worker cũ SIGKILL khi đang chờ ACK
12:04  Worker mới nhận lại job report-01
~~~

Hãy đề xuất cách thu thập bằng chứng: producer job ID, consumer owner/attempt, broker delivery flags, provider request ID, ACK/commit timestamps, tín hiệu shutdown và deployment event. Sau đó lập kế hoạch sửa **idempotency ở side effect**, lease renewal, draining/rollout và retry policies.

**Không** sửa chỉ bằng cách tắt toàn bộ retry hoặc tăng lease lên một ngày nếu job bị crash: cách đó có thể làm jobs mắc kẹt lâu hơn.

### Bài G — Kiểm thử batch one-off

Một lệnh migration phải chạy đúng một lần trong mỗi release:

1. Vì sao gọi `docker compose run --rm migrate` phù hợp hơn đưa migration vào mỗi `web` replica?
2. Nếu CI retry job sau timeout, làm sao chứng minh migration đã/đang chạy?
3. Tại sao `restart: "no"` vẫn không bảo đảm exactly-once execution?
4. Cần log/exit code/migration history/lock transaction nào?
5. Khi rollback app image, cần làm gì nếu schema đã được migrate?

## 16. Checklist khi review tác vụ nền

| Hạng mục | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Vai trò process | Web, worker, scheduler hay one-off? | `CMD`/`ENTRYPOINT`, Compose services |
| PID 1 | Có nhận và forward signal đúng? | SIGTERM lab, logs/process tree |
| Shutdown | Có ngừng claim và drain active job? | Draining logs, stop_grace_period |
| Kill/crash | SIGKILL/OOM xảy ra thì job được recover? | Lease expiry test |
| Persistence | Job store/queue bền ngoài container? | Volume/broker, backup policy |
| ACK/commit | Commit side effect và ACK ở đâu? | Transaction traces |
| Idempotency | Job duplicate có gây side effect trùng? | Replay test, unique key/provider idempotency |
| Retry | Backoff/jitter, max attempts, DLQ? | Queue config, tests |
| Scheduling | Ai phát lịch, timezone/missed slots? | Scheduler run history |
| Scaling | N workers có atomic claim và capacity? | Queue concurrency tests, resource metrics |
| Health | Worker rỗng queue vẫn được coi healthy đúng nghĩa? | Probe contract |
| Image/security | Non-root, secret, pinned image, scan? | Dockerfile/build audit |
| Storage | UID/GID, backup, concurrent writes? | Mount config, restore tests |
| Observability | Có job ID/attempt/latency/oldest age? | Metrics/log dashboard |
| Rollout | Payload cũ/mới tương thích và graceful drain? | Integration tests/runbook |
| Recovery | Có thể replay/DLQ/compensate? | Incident drill |

## 17. Tóm tắt kiến thức

| Phát biểu | Kết luận |
| --- | --- |
| Container `running` đồng nghĩa mọi background jobs đang được xử lý đúng | **Sai** |
| Lệnh `docker stop` cho ứng dụng cơ hội xử lý SIGTERM trước khi bị kill | **Đúng trong điều kiện được cấu hình**, nhưng deadline hữu hạn |
| SIGKILL có thể được bắt để chạy cleanup | **Sai** |
| Restart policy của Docker tự ghi ACK và khôi phục job | **Sai** |
| Có queue durable là đủ bảo đảm không xử lý job hai lần | **Sai** |
| Unique job ID giúp tránh enqueue trùng theo cùng idempotency key | **Đúng**, nhưng không tự bảo vệ side effects ngoài |
| Scale ba cron containers khiến lịch chạy đúng một lần | **Sai**, có thể phát trùng |
| Job dài hơn lease cần heartbeat/renewal và fencing phù hợp | **Đúng** |
| Named volume tồn tại độc lập với writable layer của container | **Đúng**, theo lifecycle và tùy chọn xóa volume |
| One-off job thường cần exit code và job result rõ ràng | **Đúng** |

**Kết luận:** Docker giúp đóng gói và quản lý process, nhưng độ tin cậy của tác vụ nền phụ thuộc vào **phân tách web/worker/scheduler**, **dữ liệu job bền**, **ACK/lease/idempotency**, **SIGTERM có drain**, cùng khả năng phục hồi sau **SIGKILL/host crash**. Khi chạy trong Docker Compose, dùng `up -d` cho worker lâu dài, `run --rm` cho tác vụ một lần, lịch từ scheduler có quản lý và không scale cron một cách mù quáng. Kiểm tra kết quả ở **tầng job và tác động nghiệp vụ**, không chỉ ở trạng thái container.

### Tài liệu tham khảo chính thức

- [Docker: Multi-container applications](https://docs.docker.com/get-started/docker-concepts/running-containers/multi-container-applications/)
- [Dockerfile reference: CMD, ENTRYPOINT, STOPSIGNAL](https://docs.docker.com/reference/dockerfile/)
- [Docker CLI: docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker CLI: docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/)
- [Docker: Start containers automatically / restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/)
- [Docker CLI: docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker CLI: docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker CLI: docker compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker CLI: docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose: Service attributes (init, stop_signal, stop_grace_period, restart)](https://docs.docker.com/reference/compose-file/services/)
- [Docker: Volumes and persistence](https://docs.docker.com/engine/storage/volumes/)
- [Docker: Bridge networking](https://docs.docker.com/engine/network/drivers/bridge/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Python: sqlite3 transactions](https://docs.python.org/3/library/sqlite3.html)
- [Python: signal handling](https://docs.python.org/3/library/signal.html)





