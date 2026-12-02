# Kiểm tra exit code và lý do container thoát

## 1. Khi container dừng, câu hỏi đầu tiên không phải “restart thế nào?”

Một service trong Docker Compose có thể ngừng chạy vì nhiều nguyên nhân: hoàn tất công việc theo thiết kế, ứng dụng chủ động trả lỗi, tiến trình bị tín hiệu hệ điều hành kết thúc, thiếu bộ nhớ, cấu hình sai, hoặc bị người vận hành dừng khi triển khai phiên bản mới.

Giả sử bạn quan sát:

```text
api-1      Exited (1)
worker-1   Exited (0)
db-1       Exited (137)
```

Ba dòng trên chưa trả lời hết nguyên nhân:

- `Exited (0)`: tiến trình chính kết thúc với mã thành công theo quy ước. Điều này **bình thường với job hữu hạn**, nhưng có thể là sự cố nếu web server phải phục vụ liên tục mà lại tự thoát.
- `Exited (1)`: tiến trình chính báo một lỗi tổng quát. Cần xem log, command, cấu hình, secret, network và tài nguyên để biết lỗi thực sự.
- `Exited (137)`: thường liên quan đến tiến trình bị **SIGKILL (9)** vì `128 + 9 = 137`. Nhưng chỉ riêng mã 137 **không chứng minh container bị OOM**; người vận hành cũng có thể gửi `SIGKILL` hoặc Docker có thể buộc dừng khi hết thời gian chờ.

Vì vậy, một phương pháp chẩn đoán tốt phải kết hợp **exit code + trạng thái Docker + thời điểm + log ứng dụng + tín hiệu/sự kiện + ngữ cảnh tác vụ**. Không nên kết luận “OOM” từ một con số, hay tự động xóa volume, thay restart policy hoặc build lại image trước khi hiểu điều gì đã xảy ra.

Bài **“Kiểm tra exit code và lý do container thoát”** thuộc chương **Tiến trình và dừng an toàn** trong module **DEVOPS_DOCKER_COMPOSE**. Phạm vi là các stack Compose có service, network, volume, biến môi trường, healthcheck và secrets, thường dùng cho phát triển, kiểm thử tích hợp hoặc vận hành trên một máy chủ.

Sau bài học, bạn sẽ có thể:

1. Đọc `State.Status`, `State.ExitCode`, `State.Error`, `State.OOMKilled`, `State.StartedAt`, `State.FinishedAt` và `RestartCount` bằng `docker inspect`.
2. Phân biệt **job kết thúc thành công**, **app crash**, **dừng có chủ đích**, **SIGTERM**, **SIGKILL**, **OOM kill** và **lỗi ngay khi tạo container**.
3. Hiểu vai trò **PID 1**, cách chuyển tiếp tín hiệu, `exec`, `init: true`, `stop_signal` và `stop_grace_period` đối với graceful shutdown.
4. Tái hiện các exit code `0`, `23` và `137` trong lab có phạm vi an toàn, đồng thời quan sát xử lý `SIGTERM` ghi checkpoint vào named volume.
5. Lấy đúng exit code của test job trong CI mà không nhầm với mã thoát của lệnh quản lý Compose.
6. Giữ được bằng chứng cần chẩn đoán trước khi container bị xóa/tạo lại, và biết cách xử lý dữ liệu bền vững.

> **Quy tắc an toàn:** Lab sử dụng image BusyBox và project riêng. Không chạy `docker compose kill`, `down --volumes` hoặc xóa container trên production khi chưa biết chính xác project/service và hệ quả dữ liệu.

## 2. Exit code là của tiến trình nào?

Khi Docker khởi động container, tiến trình chính trong namespace của container thường có **PID 1**. Docker theo dõi vòng đời tiến trình chính; khi tiến trình đó kết thúc, container dừng và Docker ghi lại **exit code của tiến trình chính**.

Ví dụ Dockerfile:

```dockerfile
FROM busybox:1.36
CMD ["sh", "-c", "echo done; exit 0"]
```

Một container tạo từ image này chạy xong sẽ dừng với `ExitCode=0`. Đây có thể là thành công cho batch job, nhưng không phải thiết kế web server chạy mãi.

Nếu tiến trình là một shell wrapper:

```yaml
services:
  task:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        ./run-something
        echo "wrapper finished"
```

thì Docker theo dõi **shell wrapper**. Nếu wrapper không chuyển tiếp mã lỗi của `./run-something`, exit code container có thể là mã của lệnh cuối `echo`, không phản ánh đúng thất bại ban đầu. Ví dụ `echo` thành công thường có exit code `0` dù lệnh trước đã thất bại.

Do đó, khi kiểm tra container đã thoát, phải hỏi:

- Lệnh chính thực tế là `ENTRYPOINT` + `CMD` hoặc `entrypoint` + `command` nào?
- Tiến trình chính có dùng `exec` để thay chính nó bằng ứng dụng không?
- Shell/script có nuốt lỗi hoặc trả mã thoát của lệnh cuối không?
- Đây là **service chạy lâu dài** hay **job hữu hạn**?
- Docker đang báo **mã của tiến trình chính**, không nhất thiết của mọi tiến trình con.

### 2.1. Lệnh shell và lệnh exec

So sánh:

```dockerfile
# Dạng exec: chương trình ứng dụng có thể làm PID 1
CMD ["my-server", "--port", "8080"]
```

```dockerfile
# Dạng shell: thường có shell làm lớp trung gian
CMD my-server --port 8080
```

Với shell form, tín hiệu dừng gửi tới PID 1 có thể không được chuyển tiếp đúng đến tiến trình con, nhất là khi shell wrapper không xử lý signal. Để ứng dụng nhận tín hiệu trực tiếp khi dùng shell:

```dockerfile
CMD ["sh", "-c", "exec my-server --port 8080"]
```

`exec` thay thế shell bằng chương trình, giúp tránh thêm một lớp trung gian không cần thiết. `my-server` ở đây là tên minh họa, không phải binary có sẵn trong BusyBox.

## 3. Những mã thoát thường gặp và giới hạn diễn giải

| Exit code | Cách hiểu thường gặp | Điều **không** được kết luận chỉ từ mã |
| --- | --- | --- |
| `0` | Tiến trình kết thúc thành công theo quy ước | Service chạy lâu dài đã vận hành đúng; job thật sự hoàn tất nghiệp vụ |
| `1` | Lỗi ứng dụng tổng quát | Nguyên nhân chính xác là mạng, dữ liệu, secrets hay code |
| `2` | Một số chương trình/shell dùng cho lỗi cách gọi hoặc tham số | Mọi chương trình đều thống nhất dùng mã `2` |
| `23` | Mã lỗi **do ứng dụng lab chủ động chọn** | Docker có một định nghĩa chung cho `23` |
| `126` | Shell thường dùng khi tìm thấy lệnh nhưng không thể thực thi | Bất kỳ mã 126 nào cũng do permission; còn tùy chương trình |
| `127` | Shell thường dùng khi không tìm thấy command | Docker Engine bị lỗi; cần xem log/command |
| `130` | Quy ước thường gặp cho kết thúc vì `SIGINT (2)` | Chắc chắn có người nhấn Ctrl+C trên terminal này |
| `137` | Quy ước thường gặp cho `SIGKILL (9)` = `128+9` | Chắc chắn OOM; có thể do kill thủ công hoặc stop timeout |
| `139` | Quy ước thường gặp cho `SIGSEGV (11)` = `128+11` | Mọi trường hợp đều là bug ứng dụng; cần thêm log/core dump |
| `143` | Quy ước thường gặp cho `SIGTERM (15)` = `128+15` | Chắc chắn shutdown thất bại; TERM có thể là dừng có chủ đích |

**Lưu ý về bảng:** Quy ước `128 + signal number` phổ biến trên Linux và trong nhiều shell/runtime, nhưng **không phải ngôn ngữ hợp đồng bắt buộc cho mọi chương trình**. Một ứng dụng có thể tự gọi `exit(137)`; một handler nhận SIGTERM có thể chủ động `exit(0)`. Để xác định nguyên nhân, phải xem thêm `OOMKilled`, log, events và cách process xử lý signal.

### 3.1. Exit 0 vẫn có thể là sự cố

Một service `worker` được thiết kế chạy liên tục nhưng lại nhận giá trị rỗng của `QUEUE_NAME`, in “No queue configured” rồi `exit 0`. Docker báo container dừng thành công, nhưng hệ thống **không còn worker xử lý job**.

Vì vậy cần đối chiếu:

- **Job batch:** `Exited (0)` thường là điều mong đợi.
- **Web server, database, message worker dài hạn:** `Exited (0)` không đồng nghĩa mục tiêu vận hành đã đạt nếu service không được phép dừng.

Trong CI, đừng chỉ đánh giá “không có lỗi kỹ thuật khi dựng container”. Hãy yêu cầu **exit code và kết quả nghiệp vụ** của đúng job.

### 3.2. Exit 137 chưa đủ chứng minh OOM

Một container có thể nhận SIGKILL vì:

1. Tiến trình vượt giới hạn bộ nhớ/cgroup và bị hệ thống kết thúc do OOM.
2. Người vận hành chạy `docker kill -s SIGKILL` hoặc `docker compose kill -s SIGKILL`.
3. Docker gửi SIGTERM khi dừng nhưng tiến trình không thoát kịp; hết thời gian chờ, Docker buộc kill.
4. Một tác nhân quản trị hoặc cơ chế hệ thống khác gửi tín hiệu kết thúc cưỡng bức.

Trong những tình huống đó, `137` có thể giống nhau, nhưng `.State.OOMKilled`, sự kiện và timeline khác nhau. Dùng bảng điều tra ở phần 5.

## 4. Dùng Compose và Docker để đọc container đã thoát

### 4.1. Giữ container lại để còn inspect

Khi một service dừng, hãy **chưa vội chạy `docker compose down`**, vì `down` xóa container và làm mất cơ hội đọc trạng thái/hồ sơ của container cũ bằng `inspect`.

Từ thư mục có `compose.yaml`:

```bash
docker compose -p exit-reason-lab ps -a
docker compose -p exit-reason-lab logs --timestamps --tail=100
```

`-a` rất quan trọng: lệnh `ps` mặc định có thể không cho bạn thấy đầy đủ các service đã dừng tùy lệnh/phiên bản. `logs --timestamps` giúp gắn dòng log với thời điểm thực hiện stop, lỗi ứng dụng hoặc tín hiệu hệ thống.

Nếu dùng nhiều file `-f`, `--env-file`, project name hoặc Docker context, hãy sử dụng **đúng bộ tham số như lúc `up`**. Sai project khiến bạn tưởng container “biến mất”, dù thực tế đang inspect nhầm stack.

### 4.2. Lấy container ID theo service, không đoán tên

Với bash/zsh:

```bash
cid="$(docker compose -p exit-reason-lab ps -a -q exit-fail)"
printf 'container ID: %s\n' "$cid"
```

Với PowerShell:

```powershell
$cid = docker compose -p exit-reason-lab ps -a -q exit-fail
Write-Output $cid
```

Lệnh này giả định có service `exit-fail` trong project lab ở phần 7. Nếu `cid` trống, hãy xác nhận service đã được tạo, project name đúng, và container chưa bị xóa; **không** dùng chuỗi rỗng để inspect rồi suy diễn kết quả.

### 4.3. Các trường trong `docker inspect`

```bash
# Tất cả metadata trạng thái của một container
docker inspect --format '{{json .State}}' "$cid"

# Chỉ những trường quan trọng
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' "$cid"

# Timestamps để đối chiếu với logs/events
docker inspect --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' "$cid"

# Restart count nằm ở cấp metadata container
docker inspect --format 'restarts={{.RestartCount}}' "$cid"
```

Trên PowerShell, dùng cùng các Go template nhưng thay `"$cid"` bằng `$cid` nếu muốn cú pháp tương ứng.

| Trường | Ý nghĩa | Cách diễn giải đúng |
| --- | --- | --- |
| `.State.Status` | `running`, `exited`, `restarting`, … | Cho biết container ở pha vòng đời nào |
| `.State.ExitCode` | Mã thoát ghi nhận cho tiến trình chính | Dùng sau khi process **đã kết thúc**; đừng xem như kết quả cuối khi còn running |
| `.State.OOMKilled` | Docker ghi nhận tiến trình/container bị kill do out-of-memory | `true` là chứng cứ mạnh cho hướng OOM; `false` không loại trừ mọi vấn đề bộ nhớ ở hệ thống |
| `.State.Error` | Thông điệp lỗi Docker Engine khi tạo/chạy container | Có thể trống dù ứng dụng tự lỗi; **không phải stack trace ứng dụng** |
| `.State.StartedAt` | Thời điểm container bắt đầu một lượt chạy | So với log startup và sự kiện |
| `.State.FinishedAt` | Thời điểm container dừng lần gần nhất | So với log shutdown, deployment hoặc OOM |
| `.State.Running` | Tiến trình chính còn chạy không | Phân biệt long-running service với job đã kết thúc |
| `.RestartCount` | Số lần container hiện tại được restart theo metadata Docker | Dùng nhận diện crash loop; có thể thay đổi khi container được **recreate** |

**Không quên `.State.Health`:** Một container có healthcheck có thể `running (unhealthy)`, nghĩa là nó **chưa exit** dù probe thất bại. `.State.Health.Log[*].ExitCode` là mã thoát của **lệnh kiểm tra sức khỏe**, **khác với** `.State.ExitCode` của tiến trình chính. Đây là hai loại exit code dễ nhầm.

### 4.4. `State.Error` không thay thế log ứng dụng

Ví dụ ứng dụng gặp lỗi:

```text
FATAL: DATABASE_URL is required
```

rồi `exit 1`. Trong Docker inspect, `State.Error` có thể là **chuỗi rỗng**, bởi Docker Engine đã tạo và chạy container bình thường; chính ứng dụng chủ động thoát với mã 1. Nguyên nhân nằm trong:

```bash
docker compose -p exit-reason-lab logs --timestamps --tail=100 exit-fail
```

Ngược lại, nếu image không khởi chạy được vì executable sai, mount source không đúng loại, thiếu quyền hoặc lỗi runtime, Docker có thể báo lỗi ngay ở `up`/`run` hoặc ghi thông tin vào `State.Error` nếu container đã được tạo. Không phải mọi lỗi ở bước tạo container đều để lại một container có thể inspect; cần giữ nguyên error output của lệnh Docker/Compose.

## 5. Quy trình phân biệt crash, SIGTERM, SIGKILL và OOM

### 5.1. Bắt đầu bằng chứng cứ, không bắt đầu bằng giả thuyết

```mermaid
flowchart TD
    A["Service biến mất / Exited"] --> B["Compose ps -a + lấy container ID"]
    B --> C["Inspect Status, ExitCode, OOMKilled, FinishedAt, RestartCount"]
    C --> D{"OOMKilled == true?"}
    D -->|Có| E["Điều tra memory/cgroup, logs, OOM events"]
    D -->|Không| F{"Exit code và timeline?"}
    F -->|0| G["Job xong hay long-running service thoát sai ý định?"]
    F -->|137| H["Kiểm tra SIGKILL thủ công, timeout sau TERM, events"]
    F -->|143 hoặc handler TERM| I["Kiểm tra stop/deploy và log graceful shutdown"]
    F -->|Mã ứng dụng khác| J["Đọc app logs, command, biến env, secrets, dependency"]
    E --> K["Khắc phục nguyên nhân; kiểm thử restart/recovery"]
    G --> K
    H --> K
    I --> K
    J --> K
```

Thực tế có thể có nhiều yếu tố cùng lúc: thiếu RAM khiến API phản hồi chậm, lệnh stop không hoàn thành trong grace period và Docker phải SIGKILL. Khi đó **mã 137** không tự kể toàn bộ chuỗi nguyên nhân.

### 5.2. Những dấu hiệu giúp phân loại

| Quan sát | Hướng giải thích | Kiểm tra thêm |
| --- | --- | --- |
| `exited`, `ExitCode=0`, log “completed” | Job hoàn tất chủ động | Test result, artifact, số bản ghi đã xử lý |
| `exited`, `ExitCode=1`, log stack trace | Ứng dụng báo lỗi và kết thúc | Stack trace, env, secrets, DNS, schema, dependency |
| `exited`, `ExitCode=143` ngay sau `compose stop` | Có thể đã nhận SIGTERM và kết thúc theo quy ước 128+15 | Timeline operator/deploy, logs, handler |
| `exited`, `ExitCode=0` sau `SIGTERM` | App có thể trap TERM rồi chủ động thoát sạch | Log flush/checkpoint, volume, exit handler |
| `exited`, `ExitCode=137`, `OOMKilled=true` | Hướng OOM rất đáng tin cậy | Memory limit/usage, sự kiện OOM, kernel/daemon logs |
| `exited`, `ExitCode=137`, `OOMKilled=false` | Có thể do SIGKILL khác OOM | Lệnh kill, grace timeout, events/audit |
| `restarting`, `RestartCount` tăng | Crash loop/restart policy kích hoạt | Exit code mỗi lượt, log đầu và cuối, cấu hình restart |
| `running (unhealthy)` | Tiến trình chưa thoát; probe thất bại | `.State.Health.Log`, log ứng dụng, readiness |
| Không tạo được container | Lỗi image, executable, mount, permission, cấu hình Compose | Error output `up`/`run`, `config` và Docker daemon |

### 5.3. OOMKilled là bằng chứng, không phải lời giải đầy đủ

Nếu `.State.OOMKilled=true`:

- Kiểm tra giới hạn bộ nhớ của container nếu có và khả năng tiêu thụ của ứng dụng.
- Xem có đột biến workload, cache, leak hay chạy nhiều worker/replica cùng host.
- Đọc sự kiện Docker và log hệ thống/daemon có quyền phù hợp; các nguồn này có thể cho thêm thông tin về OOM.
- Tìm lỗi trong ứng dụng trước khi tăng giới hạn bộ nhớ; tăng RAM chỉ che memory leak chứ không giải quyết bản chất.
- Với database, kiểm tra tính nhất quán và khả năng phục hồi sau kill; không xóa named volume để “reset” theo phản xạ.

`OOMKilled=false` **không bảo đảm** hệ thống hoàn toàn không chịu áp lực bộ nhớ. Một process con có thể bị kill, ứng dụng có thể tự thoát do lỗi cấp phát, hoặc host có hành vi khác không phản ánh thành cờ này. Kết luận cần nhiều nguồn.

### 5.4. Docker events giúp đối chiếu thời điểm

Nếu container vẫn tồn tại:

```bash
cid="$(docker compose -p exit-reason-lab ps -a -q exit-fail)"

# Theo dõi sự kiện liên quan container; dừng bằng Ctrl+C
docker events --filter "container=$cid"
```

Muốn xem một khoảng gần đây, trên daemon có hỗ trợ lịch sử sự kiện:

```bash
docker events --since 30m --filter "container=$cid"
```

Các sự kiện như `start`, `die`, `kill` hoặc `oom` (khi được Engine ghi nhận) có thể giúp xác định chuỗi. `docker events` có thể tiếp tục theo dõi sự kiện mới đến khi bạn dừng; daemon cũng không lưu một lịch sử vô hạn. Với điều tra dài hạn, phải thu thập events/logs/metrics tập trung **trước khi** container bị xóa.

## 6. Docker dừng container như thế nào?

### 6.1. Luồng shutdown thông thường

Với Compose service chạy trên Linux, khi bạn gọi `docker compose stop` hoặc `docker compose down`, Docker thường tiến hành:

1. Gửi **stop signal** đến tiến trình chính trong container; mặc định thường là `SIGTERM`, trừ khi cấu hình/image chọn tín hiệu khác.
2. Cho ứng dụng **một khoảng thời gian ân hạn** để ngừng nhận việc mới, hoàn tất việc đang làm, đóng kết nối và lưu dữ liệu.
3. Nếu tiến trình chưa dừng sau thời gian chờ, Docker có thể gửi **SIGKILL** để buộc container kết thúc.

`SIGTERM` là **yêu cầu dừng có thể xử lý**. `SIGKILL` không thể bị ứng dụng bắt/ignore theo cách thông thường, nên công việc đang dang dở có nguy cơ bị cắt ngang.

```mermaid
sequenceDiagram
    participant Op as Operator / Compose
    participant D as Docker Engine
    participant P as PID 1 / App
    Op->>D: compose stop
    D->>P: SIGTERM (stop signal)
    Note over P: Ngừng nhận việc mới, flush/close, exit
    alt Thoát trong grace period
        P-->>D: Exit code từ app/handler
        D-->>Op: Container stopped
    else Hết grace period
        D->>P: SIGKILL
        Note over P: Không có cơ hội xử lý tiếp
        D-->>Op: Container stopped (thường exit 137)
    end
```

**Đừng nhầm** việc chủ động `compose stop` là lỗi ứng dụng: một container dừng trong deployment, backup hoặc bảo trì có thể là **hành vi mong muốn**. Exit code giúp hiểu kết quả tiến trình, còn **lý do lệnh stop được gọi** có thể cần xem audit/deployment log.

### 6.2. `stop_signal` và `stop_grace_period`

```yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

- `stop_signal` chọn tín hiệu Docker gửi đầu tiên khi stop theo cơ chế Engine. Ứng dụng phải thực sự xử lý tín hiệu ấy.
- `stop_grace_period` chọn thời gian chờ để ứng dụng thoát sạch trước khi Docker buộc dừng.
- `stop_grace_period` lớn **không** bảo đảm shutdown thành công nếu app bị deadlock, bỏ qua TERM hoặc cần lâu hơn thời gian đó.
- Thời gian chờ nên dựa vào yêu cầu thực tế: HTTP request đang xử lý, message acknowledgements, transaction, flush log/checkpoint, đóng listener và kết nối.

Một số lệnh Compose cũng có cờ timeout riêng, ví dụ `docker compose stop --timeout 10`. Giá trị ở CLI có thể ảnh hưởng lần thao tác cụ thể, do đó khi phân tích timeout cần xét **cả cấu hình service lẫn lệnh được chạy** và phiên bản CLI.

### 6.3. Vai trò của PID 1, `exec` và `init: true`

Docker gửi tín hiệu stop tới tiến trình chính. Nếu PID 1 là wrapper shell và ứng dụng thật nằm ở process con, shell có thể không chuyển tiếp TERM như mong đợi. Kết quả là Docker hết grace period rồi buộc SIGKILL, dù code ứng dụng có handler shutdown tốt.

Một entrypoint shell hợp lý:

```sh
#!/bin/sh
set -eu

# Kiểm tra cấu hình và chuẩn bị những tài nguyên tối thiểu.
# Không in secrets ra log.

exec "$@"
```

`exec "$@"` thay shell bằng tiến trình ứng dụng, giúp nó trực tiếp nhận signal của Docker. Nếu buộc phải giữ wrapper, cần xử lý việc forward signal và `wait` cho child một cách đúng đắn.

Compose cũng hỗ trợ:

```yaml
services:
  api:
    image: example/api:1.0
    init: true
```

`init: true` chèn một init process nhỏ vào container để hỗ trợ **chuyển tiếp tín hiệu và thu gom zombie processes**. Nó hữu ích với một số ứng dụng có nhiều tiến trình con, nhưng không thay thế việc ứng dụng tự thiết kế graceful shutdown, timeout và xử lý trạng thái dữ liệu.

### 6.4. Graceful shutdown phải làm gì?

Với API hoặc worker lâu dài, một quy trình shutdown có thể gồm:

1. Nhận TERM và đánh dấu **không nhận request/job mới**.
2. Nếu có reverse proxy/load balancer, chủ động chuyển trạng thái readiness và phối hợp drain traffic theo kiến trúc thực tế.
3. Hoàn tất hoặc hủy có kiểm soát những công việc đang chạy với deadline.
4. Commit/rollback transaction và xác nhận message theo đúng semantics của hệ thống.
5. Flush checkpoint/log; đóng kết nối database/broker và release lock.
6. Trả exit code phản ánh kết quả, trước khi hết `stop_grace_period`.

**Không đồng nhất** “trap TERM rồi `exit 0`” với một hệ thống đã bảo đảm không mất dữ liệu. Bài lab có ví dụ checkpoint để quan sát, còn ứng dụng thật cần thiết kế idempotency, retry, transaction và kiểm chứng dữ liệu.

## 7. Lab: đọc exit code sau khi kết thúc bình thường, lỗi, TERM và KILL

Lab dùng **BusyBox** với năm service nhỏ, không cần publish cổng host hoặc kết nối Internet ngoài việc tải image lần đầu:

- `exit-ok`: job chủ động `exit 0`.
- `exit-fail`: job chủ động `exit 23`, in lý do ra stderr.
- `graceful`: tiến trình chạy lâu dài, bắt `SIGTERM` và ghi checkpoint vào **named volume** rồi `exit 0`.
- `forced`: tiến trình chạy lâu dài và bị gửi `SIGKILL` chủ động; thường exit `137`.
- `restart-fail`: thử restart policy có giới hạn khi tiến trình liên tục trả lỗi.

Các service sử dụng `profiles` để chỉ khởi động nhóm đang thử. Bạn **không cần chạy mọi phần** nếu chỉ muốn xem exit code của job.

### 7.1. Điều kiện

- Docker Engine và Docker Compose V2 hoạt động.
- Có thể pull image `busybox:1.36`.
- Tạo thư mục **mới** `exit-reason-lab/`, chỉ có file `compose.yaml` bên dưới.
- Dùng đúng project `exit-reason-lab` để không dừng/kill service không liên quan.
- Chỉ sử dụng `docker compose kill` với **service `forced` trong lab**. Không chạy lệnh này trên project thật.

### 7.2. File `compose.yaml` đầy đủ

```yaml
services:
  exit-ok:
    image: busybox:1.36
    profiles: ["jobs"]
    command:
      - sh
      - -c
      - |
        echo "[exit-ok] completed successfully"
        exit 0
    restart: "no"

  exit-fail:
    image: busybox:1.36
    profiles: ["jobs"]
    command:
      - sh
      - -c
      - |
        echo "[exit-fail] invalid test input; exiting 23" >&2
        exit 23
    restart: "no"

  graceful:
    image: busybox:1.36
    profiles: ["signals"]
    command:
      - sh
      - -c
      - |
        on_term() {
          echo "[graceful] received SIGTERM"
          printf 'checkpoint-saved\n' > /data/checkpoint.txt
          echo "[graceful] checkpoint written; exit 0"
          exit 0
        }
        trap on_term TERM
        echo "[graceful] started"
        while :; do
          sleep 1 &
          wait $!
        done
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: "no"
    volumes:
      - checkpoints:/data

  forced:
    image: busybox:1.36
    profiles: ["signals"]
    command:
      - sh
      - -c
      - |
        echo "[forced] sleeping until killed"
        exec sleep 3600
    restart: "no"

  restart-fail:
    image: busybox:1.36
    profiles: ["restart"]
    command:
      - sh
      - -c
      - |
        echo "[restart-fail] simulated crash; exit 17"
        exit 17
    restart: "on-failure:3"

volumes:
  checkpoints:
```

**Các lựa chọn trong file:**

- `restart: "no"` giúp container đã dừng **được giữ lại để inspect** mà Engine không chủ động restart do policy.
- `graceful` dùng shell như PID 1, khai báo trap TERM. Vòng lặp `sleep 1 & wait $!` cho phép shell nhận/trap tín hiệu trong lúc chờ child theo hành vi shell phổ biến; khi TERM đến, handler ghi checkpoint rồi exit.
- `checkpoints` là named volume giữ file checkpoint qua lần tạo lại/dừng container, **miễn là không xóa volume**.
- `forced` dùng `exec sleep 3600` để tiến trình `sleep` trở thành process chính trước khi ta gửi SIGKILL. Không có handler SIGKILL.
- `restart-fail` khai báo policy `on-failure:3` để thử restart có giới hạn sau khi process trả mã 17. Tùy phiên bản/Engine, nhịp restart và thời điểm kết thúc có thể khác; đây là phần tùy chọn.
- Không có `ports`, `networks` riêng hoặc healthcheck vì bài đo **lý do tiến trình thoát**, không đo readiness hoặc host connectivity.

## 8. Lab A — hai job: `exit 0` so với `exit 23`

### 8.1. Dựng hai job ở chế độ nền

```bash
docker compose -p exit-reason-lab --profile jobs config --quiet

docker compose -p exit-reason-lab --profile jobs \
  up -d exit-ok exit-fail

# Bao gồm cả container đã exited
docker compose -p exit-reason-lab --profile jobs ps -a

# Đọc log có timestamps
docker compose -p exit-reason-lab --profile jobs \
  logs --timestamps exit-ok exit-fail
```

Sau khi hai tiến trình chạy xong, bạn thường thấy:

```text
exit-ok     Exited (0)
exit-fail   Exited (23)
```

Log `exit-ok` ghi “completed successfully”; log `exit-fail` ghi “invalid test input; exiting 23”.

**Lưu ý:** `docker compose up -d` có thể **trả mã thành công vì đã tổ chức khởi chạy container**, dù `exit-fail` ngay sau đó dừng với mã 23. Mã thoát của **lệnh quản lý Compose** không đồng nghĩa mã thoát của **service chạy ở chế độ detached**.

### 8.2. Xác minh mã thoát thật qua inspect

Bash/zsh:

```bash
ok_id="$(docker compose -p exit-reason-lab --profile jobs ps -a -q exit-ok)"
fail_id="$(docker compose -p exit-reason-lab --profile jobs ps -a -q exit-fail)"

docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$ok_id"
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' "$fail_id"
```

Kết quả dự kiến:

```text
exited 0
exited 23
```

Xem thêm thông tin nguyên nhân:

```bash
docker inspect --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}} finished={{.State.FinishedAt}}' "$fail_id"
```

Bạn thường thấy `OOMKilled=false` và `State.Error` rỗng ở `exit-fail`. Điều đó **không phủ nhận thất bại**: ứng dụng cố ý trả mã 23 và đã in nguyên nhân ra stderr. Với ví dụ này, **log + exit code** là bằng chứng chính.

### 8.3. Kiểm tra mã thoát trong CI

Nếu mục tiêu là cho pipeline thất bại khi test job thất bại, có thể chạy **one-off container** và lấy mã ngay từ lệnh:

```bash
# Chạy riêng job và trả exit code của nó cho shell gọi lệnh
docker compose -p exit-reason-lab --profile jobs \
  run --rm --no-deps exit-fail

# NGAY SAU lệnh trên, trong bash/zsh:
status=$?
printf 'CI job exit code=%s\n' "$status"
```

Trong ví dụ, mã dự kiến là **23**. Trên PowerShell, sau lệnh `docker compose ... run` dùng:

```powershell
$status = $LASTEXITCODE
Write-Output "CI job exit code=$status"
```

**Quan trọng:** `--rm` xóa container **one-off** sau khi chạy. Nó phù hợp khi CI đã thu log/exit status, nhưng nếu bạn cần inspect container để điều tra, **đừng xóa ngay**: bỏ `--rm` hoặc lưu bằng chứng trước khi cleanup. Trong bash, biến `$?` phải được lấy **ngay sau** lệnh cần đo; chạy lệnh khác sẽ ghi đè giá trị này. Trong pipeline có `set -e`, cần xử lý đoạn lấy mã lỗi sao cho shell không kết thúc trước khi lưu status.

Khi dùng `docker compose up --exit-code-from <service>` cho job kết thúc, cũng cần hiểu rằng nó chạy theo quy trình gắn với kết thúc container và thường kéo theo dừng các service khác khi job hoàn tất; không dùng tùy tiện trên một stack production đang phục vụ request.

## 9. Lab B — SIGTERM được xử lý và checkpoint vẫn tồn tại

### 9.1. Khởi chạy hai service signal

```bash
docker compose -p exit-reason-lab --profile signals \
  up -d graceful forced

docker compose -p exit-reason-lab --profile signals ps
docker compose -p exit-reason-lab --profile signals \
  logs --tail=20 graceful forced
```

Cả hai service nên ở trạng thái `running`. Với `graceful`, bạn thấy log `[graceful] started`.

### 9.2. Gửi yêu cầu dừng sạch

```bash
# Stop CHỈ service graceful của project lab
docker compose -p exit-reason-lab --profile signals stop graceful

docker compose -p exit-reason-lab --profile signals \
  logs --timestamps --tail=30 graceful

cid="$(docker compose -p exit-reason-lab --profile signals ps -a -q graceful)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} finished={{.State.FinishedAt}}' "$cid"
```

Trong điều kiện bình thường, log có dạng:

```text
[graceful] started
[graceful] received SIGTERM
[graceful] checkpoint written; exit 0
```

Và inspect có thể cho:

```text
status=exited exit=0 finished=...
```

**Tại sao exit 0 sau SIGTERM?** Handler `on_term` chủ động lưu checkpoint rồi `exit 0`. Nếu ứng dụng không xử lý SIGTERM theo cách này, mã thoát có thể là `143` hoặc một mã khác tùy shell/runtime. Cả hai trường hợp đều **có thể liên quan đến một lệnh dừng bình thường**; không được dùng riêng con số để đánh giá dữ liệu đã được flush thành công.

### 9.3. Kiểm tra checkpoint ở named volume

Vì container `graceful` đã dừng, bạn không dùng `compose exec` trên nó để đọc file. Thay vào đó, chạy **một container tạm** với volume của project lab:

```bash
docker run --rm \
  --mount type=volume,source=exit-reason-lab_checkpoints,target=/data,readonly \
  busybox:1.36 cat /data/checkpoint.txt
```

Kết quả dự kiến:

```text
checkpoint-saved
```

Lệnh `docker run --rm` chỉ tạo container kiểm tra, mount volume **read-only** và xóa container tạm khi kết thúc. Named volume được giữ nguyên. Tên mặc định thường là `exit-reason-lab_checkpoints` vì project `exit-reason-lab`; nếu cấu hình có `name` hoặc `external` tùy chỉnh, hãy kiểm tra tên thực qua:

```bash
docker volume ls --filter label=com.docker.compose.project=exit-reason-lab
```

**Điểm cần đánh giá:** Exit code 0 là kết quả mà handler báo, checkpoint file là một dấu hiệu **dữ liệu đã được viết**. Nhưng đối với database thực, sự hiện diện của file không bảo đảm transaction đã commit, fsync/flush đã bền vững hoặc dữ liệu có thể khôi phục; phải dùng cách xác nhận theo chính ứng dụng.

### 9.4. Khi handler không thoát kịp

Nếu handler bị kẹt hoặc cần lâu hơn `stop_grace_period`, Docker có thể gửi SIGKILL sau khi đợi. Khi đó exit code có thể chuyển thành 137 và checkpoint có thể thiếu hoặc chỉ ghi dở.

Khắc phục đúng không nhất thiết là đặt timeout rất lớn: cần xác định công việc shutdown bị kẹt ở đâu, deadline có phù hợp với request/transaction không và ứng dụng có giới hạn thời gian/drain/retry hợp lý không.

## 10. Lab C — SIGKILL chủ động và exit 137

**Cảnh báo thao tác:** `docker compose kill` là lệnh gửi tín hiệu kết thúc tiến trình. Chỉ thực hiện với service `forced` trong **project lab `exit-reason-lab`**, tuyệt đối không thay service/project bằng database hoặc ứng dụng sản xuất.

```bash
# Xác minh đúng project và service vẫn đang chạy
docker compose -p exit-reason-lab --profile signals ps

# Gửi SIGKILL trực tiếp vào service forced của lab
docker compose -p exit-reason-lab --profile signals \
  kill -s SIGKILL forced

# Kiểm tra mã thoát và cờ OOM
cid="$(docker compose -p exit-reason-lab --profile signals ps -a -q forced)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' "$cid"

docker compose -p exit-reason-lab --profile signals \
  logs --timestamps --tail=20 forced
```

Kết quả thường thấy:

```text
status=exited exit=137 oom=false
```

**Đây là phản ví dụ quan trọng:** Container exit 137 **không phải OOM**, vì ta chủ động gửi SIGKILL. `.State.OOMKilled=false` phù hợp với tình huống. Nếu bạn chỉ nhìn `137` rồi đề xuất tăng RAM, bạn đã bỏ qua nguyên nhân thực sự.

`SIGKILL` không cho process cơ hội chạy handler để ghi checkpoint hoặc hoàn thành giao dịch. Trong production, dùng kill cưỡng bức có thể làm mất tiến trình đang xử lý, đòi hỏi cơ chế recovery/idempotency và kiểm tra dữ liệu.

### So sánh hai cách kết thúc

| Quan sát | `graceful` nhận TERM | `forced` nhận KILL |
| --- | --- | --- |
| Tín hiệu | `SIGTERM` theo stop signal | `SIGKILL` do operator gửi |
| Có cơ hội chạy handler? | Có nếu PID 1 xử lý đúng | Không |
| Log cuối trong lab | Có thông điệp đã nhận TERM và ghi checkpoint | Có thể chỉ thấy log khởi động |
| Exit code dự kiến | `0` do handler chủ động trả | `137` theo quy ước signal |
| `OOMKilled` | Thường `false` | **`false` trong lab kill thủ công** |
| Dữ liệu checkpoint | File được ghi trong named volume nếu handler thành công | Không có cơ chế checkpoint của `forced` |
| Kết luận | Dừng có chủ đích, có bằng chứng handler chạy | Dừng cưỡng bức, không tự suy ra OOM |

## 11. Lab D — restart policy và lịch sử nhiều lần thoát

Đây là phần **tùy chọn** để quan sát cách Engine xử lý một tiến trình thoát liên tiếp bằng mã khác 0. Service `restart-fail` có:

```yaml
restart: "on-failure:3"
```

Khi container chạy xong với `exit 17`, Docker có thể khởi động lại nó theo policy cho đến khi đạt giới hạn retry. Tại thời điểm quan sát, `RestartCount` có thể đang tăng. Chờ các lượt thử kết thúc rồi đọc trạng thái:

```bash
docker compose -p exit-reason-lab --profile restart \
  up -d restart-fail

docker compose -p exit-reason-lab --profile restart ps -a
docker compose -p exit-reason-lab --profile restart \
  logs --timestamps --tail=50 restart-fail

cid="$(docker compose -p exit-reason-lab --profile restart ps -a -q restart-fail)"
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} restarts={{.RestartCount}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' "$cid"
```

**Điểm cần rút ra:**

- `RestartCount` có thể cho thấy container hiện tại đã được tự khởi động lại.
- `.State.ExitCode` và `FinishedAt` phản ánh lượt chạy gần nhất được ghi nhận, **không phải một bảng toàn bộ exit codes trong lịch sử**.
- `docker compose logs` của cùng container có thể có nhiều lượt in `[restart-fail] simulated crash; exit 17`, giúp nhận diện crash loop.
- Không mặc nhiên dự đoán số lần restart cuối cùng khi bạn quan sát quá sớm hoặc khi Engine/Compose đang áp dụng chính sách.
- Khi Compose **recreate** container, container ID thay đổi và `RestartCount`/state của container mới không phải toàn bộ lịch sử của container cũ.

Một policy khác:

```yaml
restart: unless-stopped
```

thường phục vụ long-running service cần chạy lại sau một số kiểu dừng/thoát, nhưng **không làm sửa được lỗi cấu hình khiến app crash liên tục**. Với job hữu hạn, chọn policy có chủ đích; nếu dùng `always` cho một job `exit 0`, bạn có thể vô tình tạo vòng lặp chạy lại công việc.

### 11.1. `unhealthy` khác với crash loop

Giả sử service có PID 1 vẫn chạy, healthcheck trả lỗi:

```yaml
services:
  api:
    image: example/api:1.0
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "exit 1"]
      interval: 5s
      retries: 2
```

Container có thể ở trạng thái `running (unhealthy)` mà `RestartCount` **không tăng**. Mã `1` trong `.State.Health.Log[*].ExitCode` là mã của **probe**, không phải `.State.ExitCode` của ứng dụng.

Docker restart policy thông thường **không tự restart container chỉ vì unhealthy** khi tiến trình chính còn sống. Đừng “sửa” crash loop bằng cách tăng healthcheck retries; hai nhóm nguyên nhân cần xử lý riêng.

## 12. Những lệnh dễ làm mất bằng chứng

| Thao tác | Tác dụng chính | Có thể làm gì với bằng chứng? |
| --- | --- | --- |
| `docker compose ps -a` | Xem cả container đang chạy và đã dừng | Không xóa container |
| `docker compose logs` | Đọc log của service | Thường không xóa container |
| `docker inspect <id>` | Đọc state/metadata của container | Không xóa container |
| `docker compose stop` | Yêu cầu dừng tiến trình và chờ graceful period | Sau stop còn container để inspect |
| `docker compose restart` | Restart container hiện có | Thay state của lượt chạy hiện hành; cần lưu bằng chứng trước |
| `docker compose up -d` | Hội tụ service theo model Compose | Có thể **recreate** container khi image/config đổi |
| `docker compose down` | Dừng và **xóa** container/network của project | Mất khả năng inspect container cũ sau xóa |
| `docker compose rm` | Xóa container đã dừng | Mất state của container bị xóa |
| `docker compose run --rm` | Chạy one-off rồi xóa khi kết thúc | Phải lưu mã thoát/log trước khi mất container |
| `docker compose kill` | Gửi tín hiệu, mặc định thường là SIGKILL | Có thể cắt ngang ghi dữ liệu và log |
| `down --volumes` | Gỡ thêm các volume trong phạm vi lệnh | Có thể **xóa dữ liệu bền vững**; không dùng để “lấy exit code” |

Muốn tìm **nguyên nhân một container vừa chết**, thứ tự làm việc phù hợp là:

1. Chụp `ps -a`, lấy ID và `inspect .State`.
2. Lưu log ứng dụng có timestamps, thu các sự kiện có liên quan nếu còn.
3. Xem config/image/datasource/health và thông số tài nguyên đúng thời điểm.
4. Chỉ sau đó mới quyết định `restart`, `up`, rollback, chỉnh code, migration hoặc cleanup.

Trong CI, có thể tự động thu các file log/inspect như artifact khi job lỗi. Những artifact đó có thể chứa endpoint, đường dẫn host hoặc secrets; cần kiểm soát quyền truy cập và thời gian lưu.

## 13. Ứng dụng thực tế: API, database, test runner và shutdown

### 13.1. API thoát mã 1 vì phụ thuộc chưa sẵn sàng

Một API đọc `DATABASE_HOST=db`, cố kết nối ngay lúc container `db` mới `running` rồi `exit 1`. Đây có thể là startup race, không phải Docker “tự dừng” API.

Trong Compose:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD: training_value_only
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U appuser -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10

  api:
    image: example/private-api:1.0  # Minh họa, không phải image được cung cấp
    environment:
      DATABASE_HOST: db
    depends_on:
      db:
        condition: service_healthy

volumes:
  db_data:
```

`condition: service_healthy` giúp chờ DB qua healthcheck trong lúc khởi động, nhưng không thay retry/timeout khi DB gián đoạn về sau. `pg_isready` không đảm bảo schema đã migrate; nếu API đòi bảng mới, cần job migration hoàn thành với mã 0 trước khi khởi chạy API.

Password trong YAML trên là **giá trị giả để giải thích**; không dùng trong production. Dùng runtime secrets phù hợp, tránh đưa credentials thật vào image, Git hoặc logs.

### 13.2. Job kiểm thử kết thúc là điều bình thường

Một service `test` có thể:

```yaml
services:
  test:
    image: busybox:1.36
    command: ["sh", "-c", "echo 'tests passed'; exit 0"]
    restart: "no"
```

Nếu CI dùng `docker compose run --rm test`, job trả mã 0 và kết thúc là hợp lý. Nhưng nếu CI chỉ dùng `docker compose up -d` rồi coi “container đã tạo thành công” là test pass, có thể bỏ qua test job exit 23 hoặc mã lỗi khác.

Trong workflow CI:

- Dùng project name riêng, ví dụ `-p ci-4821`, tránh ghép nhầm container và mạng giữa các job.
- Chờ service phụ thuộc ready; đừng chỉ đợi container started.
- Chạy test với cách lấy **exit code thật của service**.
- Lưu log/inspect nếu thất bại, rồi mới dọn.
- Đặt cleanup vào bước `finally/always`, không để exit code cleanup che trạng thái test.

### 13.3. Database bị SIGKILL và volume không bị xóa

Khi container database bị buộc dừng, named volume thường vẫn tồn tại sau khi container bị xóa hoặc được recreate nếu không có thao tác xóa volume. Tuy nhiên:

- Volume còn đó **không chứng minh** transaction cuối đã được commit hoặc filesystem đã ở trạng thái nhất quán.
- Database có thể có cơ chế WAL/journal/recovery riêng; cần theo dõi log recovery và chạy kiểm tra theo loại database.
- Không dùng `down --volumes` để “làm sạch lỗi” trên production.
- Trước khi nâng cấp image/schema, phải có backup/restore đã thử và quy trình migration/rollback phù hợp.

Khi điều tra exit 137 của database, giữ cả **mã thoát, OOMKilled, event/log, cấu hình bộ nhớ và trạng thái volume**; không suy diễn chỉ từ con số.

## 14. Bảng chẩn đoán khi container thoát bất ngờ

| Triệu chứng | Khả năng cần kiểm tra | Hành động tiếp |
| --- | --- | --- |
| `Exited (0)` nhưng web không phục vụ | PID 1 đã kết thúc bình thường dù service phải chạy lâu dài | Kiểm tra `command`, `ENTRYPOINT`, wrapper và mục đích service |
| `Exited (1)`, `State.Error` rỗng | Lỗi do chính ứng dụng báo | Đọc `logs`, biến môi trường, secrets, network, schema |
| `Exited (23)` trong lab | App chủ động `exit 23` | Đọc log xác định lựa chọn nghiệp vụ |
| `Exited (126)` hoặc `(127)` | Executable không chạy được hoặc không tìm được trong shell | Kiểm tra image, command, PATH, permission và entrypoint |
| `Exited (137)`, `OOMKilled=true` | OOM kill có bằng chứng | Kiểm tra memory limit, metrics, workload, daemon/kernel log |
| `Exited (137)`, `OOMKilled=false` | SIGKILL thủ công, timeout sau TERM hoặc tác nhân khác | Xem timeline, stop/kill events và audit |
| `Exited (143)` sau deploy | Có thể là tín hiệu TERM khi stop có chủ đích | Xem stop signal, handler, log flush và dữ liệu |
| `running (unhealthy)` | Probe fail nhưng PID 1 chưa exit | Inspect `.State.Health.Log`; không áp restart-policy suy diễn |
| Container cứ `restarting` | Policy restart và app exit lặp lại | Inspect `RestartCount`, lấy log từng lượt, sửa nguyên nhân |
| `up` lỗi nhưng không có container ID | Có thể lỗi trong bước tạo/khởi động runtime | Lưu stderr của Compose/Engine, kiểm tra image/mount |
| File checkpoint không thấy sau stop | Handler không chạy, sai đường dẫn mount hoặc bị SIGKILL sớm | Kiểm tra PID 1, `stop_grace_period`, logs và volume |
| Sau `down` không inspect được container cũ | Container đã bị xóa | Thu bằng chứng trước cleanup; dùng logs/metrics tập trung |
| CI báo pass dù test job exit khác 0 | Chỉ kiểm tra `up -d` hoặc exit code sai lệnh | Dùng `run --rm`/`--exit-code-from` và giữ mã lỗi |
| RestartCount bằng 0 dù service từng crash | Có thể container đã **recreate** với ID mới | Đối chiếu container ID, events và orchestration history |
| Exit 0 sau SIGTERM nhưng nghiệp vụ mất dữ liệu | Handler chủ động trả 0 nhưng flush/transaction chưa bảo đảm | Kiểm tra checkpoint, commit, ack, recovery và test tình huống stop |

### Bộ lệnh điều tra có kiểm soát

```bash
# 1. Danh sách service/container, kể cả exited
docker compose -p exit-reason-lab ps -a

# 2. Log tiến trình chính
docker compose -p exit-reason-lab logs --timestamps --tail=100

# 3. Inspect container cụ thể (ví dụ exit-fail)
cid="$(docker compose -p exit-reason-lab ps -a -q exit-fail)"
docker inspect --format '{{json .State}}' "$cid"
docker inspect --format 'restarts={{.RestartCount}}' "$cid"

# 4. Cấu hình Compose cuối cùng; cẩn trọng vì có thể hiện secrets
docker compose -p exit-reason-lab config

# 5. Kiểm tra image/phiên bản Engine và Compose khi cần
docker compose version
docker context show
```

**Ghi nhớ phạm vi thông tin:** `docker compose config` hiển thị mô hình YAML sau nội suy, không chứng minh app đã sử dụng giá trị đúng. `docker inspect .State` ghi tình trạng container, nhưng không phải bản ghi đầy đủ mọi lần crash hoặc lý do có người gửi signal. Để điều tra tin cậy, cần đối chiếu nhiều nguồn và giữ timestamp.

## 15. Dọn lab và bảo vệ named volume

Sau khi đã thu log, inspect và đối chiếu checkpoint, dừng và xóa **chỉ container/network của project lab**:

```bash
docker compose -p exit-reason-lab \
  --profile jobs --profile signals --profile restart down
```

Lệnh này giữ named volume `checkpoints` theo mặc định. Do đó, file checkpoint đã ghi trong lab có thể còn ở Docker volume store dù container `graceful` đã bị xóa.

Để xem volume của project còn lại:

```bash
docker volume ls --filter label=com.docker.compose.project=exit-reason-lab
```

**Chỉ khi đã xác nhận toàn bộ dữ liệu thuộc lab và được phép xóa**, có thể chủ động chạy `docker compose down --volumes` với đúng project/profile, hoặc xóa đúng một named volume được kiểm chứng. Việc xóa volume sẽ làm mất checkpoint bền vững và **không khôi phục được chỉ bằng cách chạy lại container**.

Không dùng một lệnh cleanup quá rộng hoặc dựa vào biến tên project có thể rỗng. Trong môi trường thật, việc giữ volume của database khi restart/redeploy là điều khác hoàn toàn với thao tác loại bỏ dữ liệu.

## 16. Bài tập tự kiểm tra

### Câu 1. Exit 0 của web server

Một service HTTP được thiết kế chạy liên tục, nhưng `docker compose ps -a` báo `Exited (0)`. Có thể kết luận ứng dụng khỏe và không cần điều tra không?

**Đáp án:** Không. Mã 0 chỉ cho biết tiến trình chính báo hoàn tất thành công theo quy ước. Nếu service phải chạy liên tục, việc thoát vẫn bất thường; cần kiểm tra command, entrypoint, PID 1, log và lệnh quản trị đã tác động.

### Câu 2. Exit 137 có phải lúc nào cũng do OOM?

Inspect cho:

```text
Status=exited
ExitCode=137
OOMKilled=false
```

**Đáp án:** Không. Mã 137 thường gắn với SIGKILL, nhưng có thể do `docker compose kill -s SIGKILL`, hết stop grace period hoặc tác nhân khác. `OOMKilled=false` làm giả thuyết Docker ghi nhận OOM kém thuyết phục hơn; cần xem events, logs và bối cảnh thao tác.

### Câu 3. SIGTERM có nhất thiết là 143?

Một shell trap `TERM`, ghi checkpoint rồi `exit 0`. Container nhận SIGTERM từ `docker compose stop`. Exit code dự kiến là gì?

**Đáp án:** `0` nếu handler chạy thành công và chủ động exit 0. `143` là quy ước thường thấy khi process bị kết thúc bởi SIGTERM, không bắt buộc nếu app tự xử lý tín hiệu rồi trả mã khác.

### Câu 4. State.Error rỗng nhưng app vẫn lỗi

Container thoát mã 1; `.State.Error` là chuỗi rỗng. Có phải không có lỗi thật?

**Đáp án:** Không. Docker Engine có thể đã tạo và chạy container bình thường; chính ứng dụng báo lỗi. Đọc `docker compose logs` và kiểm tra runtime configuration/dependency; `State.Error` không phải application stack trace.

### Câu 5. Đọc health probe và exit của tiến trình chính

Container có `.State.Status=running`, `.State.Health.Status=unhealthy`; health log chứa `ExitCode=1`. Tiến trình chính đã kết thúc mã 1 chưa?

**Đáp án:** Chưa. Mã 1 ở `Health.Log` thuộc lệnh probe; `running` cho biết PID 1 còn hoạt động. Phải đợi tiến trình chính dừng mới dùng `.State.ExitCode` làm kết quả cuối của container.

### Câu 6. Shell wrapper che mã lỗi

Một script gọi chương trình trả mã 23, sau đó chạy `echo done` và kết thúc không có `exit` tường minh. Mã của container có thể là bao nhiêu?

**Đáp án:** Có thể là `0` nếu lệnh cuối `echo` thành công, tùy cách script kiểm soát lỗi. Nên dùng `exec` nếu chỉ chạy một chương trình, hoặc thu mã lỗi và `exit` đúng mã sau cleanup.

### Câu 7. Job CI và detached mode

`docker compose up -d test` trả trạng thái thành công cho lệnh CLI; sau đó container `test` hiện `Exited (17)`. CI nên báo pass không?

**Đáp án:** Không. Mã exit của lệnh tổ chức khởi chạy không thay exit code job. Dùng lệnh `run --rm test` và thu mã trực tiếp, hoặc `up --exit-code-from test` khi phù hợp, hoặc inspect job sau khi kết thúc.

### Câu 8. RestartCount bằng 0 sau deployment

Service có log từ một container cũ từng crash nhiều lần. Sau `up -d` áp dụng image mới, inspect container hiện tại cho `RestartCount=0`. Có thể khẳng định service chưa từng crash không?

**Đáp án:** Không. Compose có thể đã recreate container với ID mới; metadata RestartCount gắn với container hiện tại. Muốn truy vết dài hạn cần lưu ID, events, logs và metrics từ trước.

### Câu 9. Grace period và dữ liệu database

Database bị SIGKILL sau khi shutdown vượt timeout. Named volume vẫn tồn tại. Vậy có bảo đảm transaction cuối an toàn không?

**Đáp án:** Không. Volume tồn tại không chứng minh dữ liệu đã flush/commit nhất quán. Cần dựa vào transaction/WAL/recovery của database, kiểm tra backup/restore và test graceful shutdown.

### Câu 10. Lệnh nào giữ bằng chứng?

Bạn thấy `Exited (1)` và chuẩn bị `docker compose down`. Hãy nêu ba thao tác nên làm trước.

**Đáp án:** Chạy `ps -a` để lấy container ID; `docker inspect` xem `State.ExitCode`/`OOMKilled`/`Error`/timestamps/`RestartCount`; lưu `docker compose logs --timestamps` (và events nếu cần). Chỉ sau đó cleanup/redeploy.

## 17. Checklist trước khi kết luận container vì sao thoát

- [ ] Tôi xác nhận đúng **Compose project**, service, container ID, file `-f`, env source và Docker context.
- [ ] Tôi phân biệt **job hữu hạn** với **service phải chạy lâu dài**.
- [ ] Tôi đọc `.State.Status` và chỉ diễn giải `.State.ExitCode` như mã cuối khi process đã thoát.
- [ ] Tôi không nhầm `.State.Health.Log.ExitCode` của healthcheck với mã thoát PID 1.
- [ ] Tôi đã lấy `.State.OOMKilled` trước khi gọi exit 137 là OOM.
- [ ] Tôi xem `State.Error` nhưng vẫn đọc log ứng dụng nếu trường này rỗng.
- [ ] Tôi đối chiếu `StartedAt` và `FinishedAt` với logs, deployment và Docker events.
- [ ] Tôi kiểm tra `RestartCount`, restart policy và khả năng container đã được recreate.
- [ ] Tôi biết `SIGTERM` cho cơ hội shutdown và `SIGKILL` không thể bị handler bắt để flush.
- [ ] Tôi kiểm tra entrypoint/PID 1 có nhận hoặc chuyển tiếp signal đúng không; cân nhắc `exec` hoặc `init: true`.
- [ ] Tôi chọn `stop_grace_period` dựa trên nhu cầu drain/flush/transaction thực tế, không chỉ tăng timeout ngẫu nhiên.
- [ ] Tôi không tin exit 0 sau TERM là bằng chứng dữ liệu chắc chắn bền vững.
- [ ] Tôi không coi `restart: unless-stopped` là cơ chế tự sửa mọi ứng dụng unhealthy.
- [ ] Tôi giữ được mã thoát **của job test** trong CI, không nhầm với `up -d`.
- [ ] Tôi thu log/inspect trước khi `down`, `rm`, `run --rm` hoặc recreate làm mất container cũ.
- [ ] Tôi bảo vệ secrets khỏi log/config/inspect và tránh để healthcheck in credentials.
- [ ] Tôi có quy trình backup, migration, recovery và kiểm chứng dữ liệu volume trước thay đổi phá hủy.

**Ghi nhớ:** Để tìm lý do một container thoát trong Docker Compose, **đừng đọc mỗi `Exited (N)`**. Hãy kiểm tra **`State.ExitCode`, `OOMKilled`, `Error`, `StartedAt`, `FinishedAt`, `RestartCount`**, rồi đối chiếu **logs + events + bối cảnh lệnh stop/kill/deploy**. `137` có thể là SIGKILL mà không phải OOM; `0` có thể là bất thường đối với long-running service; `143` có thể là dừng bình thường. Muốn shutdown an toàn, ứng dụng phải xử lý tín hiệu ở đúng PID 1, có thời gian hoàn tất công việc và xác minh dữ liệu — không chỉ có một restart policy.
