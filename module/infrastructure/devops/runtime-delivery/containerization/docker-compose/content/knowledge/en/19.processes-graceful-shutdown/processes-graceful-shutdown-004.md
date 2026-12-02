# Cấu hình stop_signal và stop_grace_period

Khi dừng một service bằng `docker compose stop` hoặc hạ stack bằng `docker compose down`, Docker không nhất thiết phải kết thúc ứng dụng ngay lập tức. Thông thường, Docker gửi một **tín hiệu yêu cầu dừng** đến tiến trình chính của container, chờ tiến trình tự kết thúc trong một khoảng thời gian, rồi mới buộc dừng nếu nó không thoát. Docker Compose cho phép tùy chỉnh hai phần của cơ chế này bằng **`stop_signal`** và **`stop_grace_period`**.

Thiết lập đúng giúp HTTP server hoàn tất request đang xử lý, worker ngừng nhận job và xác nhận công việc đã ghi bền vững, hoặc tiến trình database đóng tài nguyên theo cách được ứng dụng hỗ trợ. Thiết lập sai có thể dẫn đến kết thúc cưỡng bức, mất tiến độ công việc, request bị ngắt và khó phân biệt lỗi ứng dụng với lỗi shutdown.

Bài thuộc chương **Tiến trình và dừng an toàn** trong module **DEVOPS_DOCKER_COMPOSE**. Sau bài này, bạn sẽ biết cách chọn tín hiệu dừng theo ứng dụng, đặt thời hạn hợp lý, kiểm tra signal có đến đúng tiến trình hay không, phân biệt graceful shutdown với `SIGKILL`, và thử hành vi bằng một lab tự chứa. Các nguyên tắc áp dụng cho stack nhiều container có service, network, volume, biến môi trường, healthcheck, secrets và phụ thuộc khi chạy môi trường phát triển hoặc kiểm thử tích hợp.

## 1. Cơ chế dừng một container: gửi tín hiệu rồi chờ

Trên Docker Engine chạy Linux containers, luồng dừng điển hình là:

```text
docker compose stop / down / recreate
                 │
                 ▼
        Xác định stop signal
        (thường là SIGTERM)
                 │
                 ▼
     Gửi tín hiệu tới tiến trình
         chính trong container
                 │
           ┌─────┴──────────────┐
           │                    │
     App tự thoát          App chưa thoát
     trong thời hạn        hết grace period
           │                    │
           ▼                    ▼
    Container dừng        Docker gửi SIGKILL
    bình thường           để buộc kết thúc
```

**Graceful shutdown** không phải một tính năng tự được Docker thêm vào ứng dụng. Docker chỉ cung cấp tín hiệu và thời hạn; **chính ứng dụng** phải có khả năng nhận tín hiệu, dừng nhận công việc mới, hoàn tất hoặc checkpoint công việc đang xử lý, đóng kết nối và thoát. Nếu ứng dụng không có hành vi đó, tăng thời gian chờ không tự biến nó thành một ứng dụng graceful.

Hai tham số trả lời hai câu hỏi khác nhau:

| Cấu hình | Trả lời câu hỏi | Ví dụ | Điều không làm được |
| --- | --- | --- | --- |
| `stop_signal` | Docker nên gửi **tín hiệu gì** khi yêu cầu tiến trình dừng? | `SIGTERM`, `SIGINT`, `SIGQUIT` | Không tự bổ sung signal handler cho chương trình. |
| `stop_grace_period` | Docker nên **chờ tối đa bao lâu** trước khi cưỡng bức dừng? | `12s`, `45s`, `1m30s` | Không bảo đảm công việc hoàn thành trong thời hạn hoặc dữ liệu đã được commit. |

Nếu tiến trình kết thúc sau hai giây, Docker không chờ hết `45s` chỉ vì bạn đặt grace period lớn. Nếu tiến trình vẫn chưa thoát sau thời hạn, Docker sẽ thực hiện bước dừng cưỡng bức; trên Linux, `SIGKILL` không thể bị ứng dụng bắt hoặc bỏ qua theo cách thông thường.

## 2. Khai báo trong Docker Compose

Ví dụ cấu hình một service:

```yaml
services:
  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 45s
```

Trong ví dụ, Compose yêu cầu dừng `api` bằng `SIGTERM` và chờ đến khoảng `45s` để tiến trình có cơ hội kết thúc. Đây là **mẫu cú pháp**: image `example/api:1.0` chỉ là tên minh họa, không phải image bắt buộc phải có trên registry.

Một số cách viết thời lượng hợp lệ theo cú pháp duration được Compose hỗ trợ:

```yaml
stop_grace_period: 30s
```

```yaml
stop_grace_period: 1m30s
```

Sử dụng giá trị có đơn vị rõ ràng giúp người review không nhầm mili giây với giây. Giá trị được đặt **theo từng service**; không phải tổng thời gian chờ cố định cho toàn stack. Nếu nhiều service cùng cần dừng, thời gian dừng thực tế còn phụ thuộc thứ tự phụ thuộc, việc dừng song song và thời gian của các tiến trình liên quan.

### Mặc định và mức ưu tiên

Khi không khai báo `stop_signal`, Docker thường dùng `SIGTERM` trên Linux, trừ khi image có chỉ thị `STOPSIGNAL` trong Dockerfile hoặc nền tảng quy định khác. Ví dụ:

```dockerfile
FROM alpine:3.20
STOPSIGNAL SIGQUIT
CMD ["sleep", "3600"]
```

Nếu một service build từ image này và **không** khai báo `stop_signal`, chỉ thị `STOPSIGNAL` của image có thể xác định tín hiệu dừng. Khi thêm `stop_signal: SIGTERM` vào Compose, cấu hình service ghi đè lựa chọn tín hiệu mặc định của image trong hoạt động do Docker/Compose quản lý.

Nếu không đặt `stop_grace_period`, Compose sử dụng khoảng chờ mặc định, thường là **10 giây** trước khi yêu cầu dừng cưỡng bức. Một số lệnh Docker/Compose có tùy chọn timeout riêng cho lần thao tác; timeout do người vận hành truyền tường minh có thể ảnh hưởng thời gian chờ của lần đó. Khi điều tra, phải kiểm tra **cả YAML lẫn lệnh thực tế được chạy**, không chỉ xem một trong hai.

## 3. Chọn tín hiệu nào cho đúng ứng dụng?

Tín hiệu là hợp đồng giữa runtime và tiến trình. Chỉ chọn tín hiệu mà **ứng dụng hoặc process manager của image tài liệu hóa là cách dừng an toàn**.

| Tín hiệu | Ý nghĩa thường gặp trên Linux | Lưu ý khi dùng |
| --- | --- | --- |
| `SIGTERM` | Yêu cầu tiến trình kết thúc; lựa chọn mặc định phổ biến | Phù hợp cho đa số app có handler graceful shutdown. |
| `SIGINT` | Tín hiệu ngắt, thường xuất hiện khi người dùng nhấn Ctrl+C trong terminal | Một số ứng dụng xử lý graceful; không tự giả định mọi daemon dùng như `SIGTERM`. |
| `SIGQUIT` | Một số server/process manager dùng để dừng graceful hoặc xuất trạng thái; ý nghĩa phụ thuộc chương trình | Kiểm tra tài liệu image cụ thể; hành vi mặc định của tiến trình có thể là kết thúc kèm core dump. |
| `SIGUSR1` / `SIGUSR2` | Tín hiệu do ứng dụng tự quy định, có thể reload, rotate log hoặc thao tác khác | Không chọn làm stop signal nếu ứng dụng không định nghĩa đây là lệnh dừng. |
| `SIGKILL` | Buộc kết thúc tiến trình | **Không** cho ứng dụng cơ hội cleanup; không thích hợp để cấu hình graceful shutdown. |

Ví dụ Nginx có các quy ước signal riêng cho việc dừng nhanh, dừng graceful, reload cấu hình và mở lại log. Chương trình Python, Node.js, Java hay Go lại có handler và thời gian cleanup khác nhau. Không có một cặp `stop_signal`/`stop_grace_period` tối ưu cho mọi image.

**Nguyên tắc:** Ưu tiên `SIGTERM` nếu ứng dụng đã xử lý tốt. Chỉ đổi sang `SIGINT`, `SIGQUIT` hoặc tín hiệu khác khi tài liệu image hoặc bài kiểm thử chứng minh đó là hành vi dừng mong muốn. Đổi tín hiệu không tương thích có thể làm container thoát ngay hoặc không cleanup.

## 4. PID 1 và vấn đề shell không chuyển tiếp tín hiệu

Trên Linux containers, tín hiệu dừng được gửi tới **tiến trình chính**. Trong nhiều trường hợp, đó là tiến trình PID 1 trong namespace của container. Cách viết `ENTRYPOINT`/`CMD` trong Dockerfile và `command`/`entrypoint` trong Compose quyết định tín hiệu đến ứng dụng trực tiếp hay bị một lớp wrapper chặn.

Một cấu hình dễ gây lỗi:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["sh", "-c", "python /app/server.py"]
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

Ở ví dụ này, tiến trình chính có thể là `sh`, còn Python là tiến trình con. **Không được mặc định rằng shell sẽ chuyển tiếp `SIGTERM` cho tiến trình con.** Khi shell không forward signal hoặc không chờ/thu dọn tiến trình con đúng cách, ứng dụng có thể không chạy handler shutdown, hết grace period và bị kill.

Một cách sửa điển hình khi cần dùng shell để chuẩn bị môi trường là dùng `exec`:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["sh", "-c", "exec python /app/server.py"]
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

`exec` thay thế shell bằng tiến trình Python, giúp ứng dụng trở thành tiến trình chính và trực tiếp nhận tín hiệu do runtime gửi. Đây chỉ là mẫu; `/app/server.py` phải tồn tại trong image hoặc được mount thì container mới chạy được.

### Dạng exec và init process

Với ứng dụng không cần shell expansion, dùng dạng danh sách để giảm khả năng có shell wrapper ngoài ý muốn:

```yaml
command: ["python", "-u", "/app/server.py"]
```

Nếu image vẫn khai báo một `ENTRYPOINT` là shell script, `command` dạng danh sách **không tự xóa** lớp wrapper đó; phải xem Dockerfile hoặc cấu hình entrypoint thực. Một wrapper script nên kết thúc bằng `exec "$@"` khi chuyển quyền điều khiển cho chương trình chính.

Compose cũng có `init: true` (trong môi trường được hỗ trợ) để chèn một init process nhỏ, giúp chuyển tiếp tín hiệu và thu nhận tiến trình zombie:

```yaml
services:
  worker:
    image: example/worker:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 45s
```

Khi có init process, **PID 1 có thể là init**, không phải ứng dụng; init sẽ chịu trách nhiệm chuyển tiếp tín hiệu theo cách triển khai. `init: true` không sửa được một ứng dụng hoàn toàn không xử lý shutdown, cũng không thay thế việc đặt thời hạn phù hợp. Hãy kiểm tra process tree và logs nếu signal không tới nơi.

## 5. Phòng lab: quan sát graceful shutdown và forced stop

Lab này chỉ dùng **một file `compose.yaml`** và image `python:3.12-alpine`. Không cần Dockerfile riêng, database, cổng host, volume hoặc secrets. Python chạy trực tiếp để nhận `SIGTERM`/`SIGINT` và mô phỏng việc dọn tài nguyên trong sáu giây.

Chuẩn bị thư mục thực hành riêng, mở terminal trong đó rồi tạo file:

```yaml
services:
  handler:
    image: python:3.12-alpine
    stop_signal: SIGTERM
    stop_grace_period: 12s
    command:
      - python
      - -u
      - -c
      - |
        import os
        import signal
        import sys
        import time

        def shutdown(signum, frame):
            print("SIGNAL=" + signal.Signals(signum).name, flush=True)
            print("DRAIN_START", flush=True)
            time.sleep(6)
            print("DRAIN_DONE", flush=True)
            sys.exit(0)

        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)

        print("READY PID=" + str(os.getpid()), flush=True)
        while True:
            time.sleep(1)
```

Giải thích: `python -u` dùng chế độ output không buffer để các dấu mốc log xuất hiện ngay. Hàm `shutdown` chỉ làm một việc đơn giản: in tên signal nhận được, đợi `6s`, in `DRAIN_DONE` và thoát mã `0`. Trong ứng dụng thật, sáu giây đó có thể dành để hoàn tất request, commit transaction hoặc flush dữ liệu — **không nên thay cleanup thật bằng `sleep`**.

### Bước 1 — Kiểm tra mô hình hiệu lực

```bash
docker context show
docker compose version
docker compose -p graceful-stop-lab -f compose.yaml config --quiet
docker compose -p graceful-stop-lab -f compose.yaml config
```

Đảm bảo service `handler` có `stop_signal: SIGTERM` và `stop_grace_period: 12s`. `config --quiet` chỉ xác nhận Compose đọc được cấu hình; nó không chứng minh signal handler trong Python chạy thành công.

### Bước 2 — Dựng container

```bash
docker compose -p graceful-stop-lab -f compose.yaml up -d
docker compose -p graceful-stop-lab -f compose.yaml ps
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=20 handler
```

Kỳ vọng thấy dòng dạng `READY PID=1` nếu Python chạy trực tiếp làm PID 1 theo image và cấu hình lab. Nếu môi trường container có lớp init/wrapper riêng, PID có thể khác; điều quan trọng là đúng tiến trình nhận signal. Không suy rằng tên command đã bảo đảm PID trong mọi image khác.

### Bước 3 — Dừng với đủ thời gian và quan sát cleanup

```bash
docker compose -p graceful-stop-lab -f compose.yaml stop handler
docker compose -p graceful-stop-lab -f compose.yaml ps -a
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=30 handler
```

Kỳ vọng logs chứa các mốc theo thứ tự:

```text
READY PID=1
SIGNAL=SIGTERM
DRAIN_START
DRAIN_DONE
```

Vì ứng dụng mô phỏng cleanup khoảng sáu giây và grace period là mười hai giây, container có đủ thời gian để thoát `0`. Lệnh `stop` **không xóa container**; có thể xem trạng thái `Exited (0)` bằng `ps -a`. Thời gian dừng có thể có chênh lệch nhỏ do tải máy và scheduling.

### Bước 4 — Dùng thời hạn quá ngắn để thấy dừng cưỡng bức

Sau khi container đã dừng, **sửa một dòng** trong `compose.yaml`:

```yaml
stop_grace_period: 2s
```

Giữ nguyên `stop_signal: SIGTERM` và toàn bộ code Python. Tạo container theo cấu hình mới rồi dừng:

```bash
docker compose -p graceful-stop-lab -f compose.yaml up -d --force-recreate handler
docker compose -p graceful-stop-lab -f compose.yaml stop handler
docker compose -p graceful-stop-lab -f compose.yaml ps -a
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=30 handler
```

Kỳ vọng signal handler in `SIGNAL=SIGTERM` và `DRAIN_START` nhưng **không kịp in `DRAIN_DONE`**. Sau khoảng thời hạn ngắn, Docker có thể phải dùng `SIGKILL`. Trên Linux, container bị dừng do `SIGKILL` thường có exit code **137** (`128 + 9`); cần xem trạng thái thực thay vì kết luận chỉ dựa vào mã thoát.

Phép thử này cho thấy `stop_grace_period` là **thời hạn tối đa cho cleanup**, không phải cài đặt khiến handler chạy nhanh hơn.

### Bước 5 — Thử đổi loại stop signal

Vì Python của lab có handler cho cả `SIGTERM` và `SIGINT`, bạn có thể đổi lại:

```yaml
stop_signal: SIGINT
stop_grace_period: 12s
```

Rồi thực hiện:

```bash
docker compose -p graceful-stop-lab -f compose.yaml up -d --force-recreate handler
docker compose -p graceful-stop-lab -f compose.yaml stop handler
docker compose -p graceful-stop-lab -f compose.yaml logs --tail=30 handler
```

Kỳ vọng log của **lần chạy mới nhất** có `SIGNAL=SIGINT` và `DRAIN_DONE`. Điều này chỉ đúng vì chính chương trình Python đã được viết để nhận `SIGINT`. Không chuyển một service thật sang `SIGINT` nếu chưa kiểm tra behavior của runtime và ứng dụng đó.

### Bước 6 — Xem exit code khi cần điều tra

Với Bash/Zsh hoặc WSL, sau khi container đã stop:

```bash
CID=$(docker compose -p graceful-stop-lab -f compose.yaml ps -a -q handler)
docker inspect "$CID" \
  --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'
```

Trong PowerShell:

```powershell
$cid = docker compose -p graceful-stop-lab -f compose.yaml ps -a -q handler
docker inspect $cid --format 'ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}'
```

`ExitCode=0` là kết quả bình thường khi handler hoàn tất và thoát thành công. `ExitCode=137` có thể cho thấy bị `SIGKILL`, nhưng cũng có những nguyên nhân kill khác, bao gồm thiếu bộ nhớ. Thuộc tính `OOMKilled`, thời gian dừng và log ứng dụng giúp phân biệt các trường hợp. Không coi riêng exit code là chứng cứ duy nhất rằng `stop_grace_period` quá ngắn.

### Bước 7 — Dọn lab

```bash
docker compose -p graceful-stop-lab -f compose.yaml down
```

Lab không có named volume hay dữ liệu bền vững. Trong dự án thật, **không thêm `--volumes` chỉ để thử graceful shutdown**: tùy chọn đó có thể xóa volume managed chứa database và dữ liệu ứng dụng.

## 6. `stop`, `restart`, `down`, `up` và `kill` khác nhau thế nào?

| Lệnh | Hành vi chính | Liên quan đến `stop_signal` / `stop_grace_period` |
| --- | --- | --- |
| `docker compose stop api` | Yêu cầu container service dừng nhưng giữ container | Thường dùng cơ chế gửi tín hiệu rồi chờ trước khi buộc dừng. |
| `docker compose restart api` | Dừng rồi chạy lại container **hiện tại** | Pha dừng vẫn cần graceful handling; **không nạp lại** thay đổi YAML, env hoặc mount. |
| `docker compose down` | Dừng và xóa container/network do project quản lý | Các container được dừng trước khi bị xóa; cân nhắc khoảng chờ và vòng đời dữ liệu. |
| `docker compose up -d --force-recreate api` | Thay container đang có bằng container mới | Pha dừng của container cũ vẫn có thể phải chờ shutdown; container mới dùng cấu hình hiệu lực mới. |
| `docker compose kill api` | Gửi tín hiệu kiểu kill tới container; mặc định thường là `SIGKILL` | **Không phải** quy trình graceful stop với thời gian chờ như `stop`. |
| `docker compose start api` | Khởi động container đã được tạo và đang dừng | Không thay `stop_signal` hoặc môi trường được lưu trong container. |

Compose CLI có thể cung cấp `-t`/`--timeout` cho `stop` hoặc `down` để đặt thời gian chờ **của lần chạy lệnh**. Ví dụ:

```bash
docker compose -p graceful-stop-lab -f compose.yaml stop --timeout 20 handler
```

Đây là cách truyền giới hạn thời gian trực tiếp ở CLI. Khi quy trình tự động hóa dùng timeout khác với `stop_grace_period` trong YAML, không nên mặc định thời gian hiệu lực đúng bằng giá trị trong YAML. Hãy kiểm tra phiên bản Compose và help của lệnh trong môi trường thực tế, đặc biệt trên runner CI.

**Không thử `kill` trên service có dữ liệu thật chỉ để đo thời gian dừng.** Với database/worker chưa có backup hoặc cơ chế checkpoint, dừng cưỡng bức có thể gây mất tiến độ hoặc yêu cầu recovery dài hơn sau lần khởi động tiếp theo.

### Dừng nhiều service theo quan hệ phụ thuộc

Nếu `api` phụ thuộc `db` và `worker` cũng dùng `db`, khi hạ project Compose thường xử lý thứ tự gỡ service theo quan hệ phụ thuộc: các service dùng database được dừng trước database. Điều đó hỗ trợ graceful shutdown, nhưng **không bảo đảm** request luôn được drain, queue được ack, hoặc mọi transaction hoàn tất. Ứng dụng vẫn cần trình tự dừng riêng và kết nối lại khi start.

Nếu muốn kiểm soát chi tiết thứ tự dừng ở production, hãy xác định service nào cần giữ dependency còn sống cho đến khi flush xong. Cân nhắc từng `stop_grace_period` của API, worker và database, và kiểm chứng bằng logs thay vì chỉ nhìn thứ tự trong YAML.

## 7. Chọn thời hạn dựa trên công việc cần hoàn tất

Không có một giá trị duy nhất cho mọi ứng dụng. `stop_grace_period` nên phản ánh **độ dài hợp lý của hoạt động cần dọn** cộng một khoảng dự phòng; đồng thời cần bị chặn bởi yêu cầu thời gian deploy/incident response.

| Loại service | Những việc có thể cần làm khi dừng | Điều cần tính vào thời hạn |
| --- | --- | --- |
| HTTP API | Ngừng nhận request mới, hoàn tất request đang chạy, đóng keep-alive | Request timeout thực tế, thời gian xử lý dài nhất, policy của proxy. |
| Worker xử lý job | Dừng lấy job mới, hoàn tất/rollback job hiện tại, ack/nack sau commit | Thời gian job hợp lệ, khả năng checkpoint/requeue, timeout queue. |
| Database | Flush bộ đệm, xử lý transaction, kết thúc connection theo engine | Hướng dẫn shutdown của DB, kích thước dữ liệu, recovery requirement. |
| Message broker | Ngừng consumer/producer, flush dữ liệu, duy trì tính nhất quán | Cơ chế durability và protocol của broker. |
| Reverse proxy | Ngừng chấp nhận request mới, đợi upstream xử lý request đang mở | Graceful signal mà proxy hỗ trợ, keep-alive, timeout client/upstream. |
| Job chạy một lần | Hoàn tất hoặc lưu checkpoint trước khi dừng | Idempotency và điểm có thể resume nếu chưa xong. |

Ví dụ, nếu worker đôi khi xử lý job trong 40 giây nhưng chỉ được chờ 10 giây, job có thể bị cắt giữa chừng. Có hai hướng: tăng grace period nếu thời gian vận hành cho phép, hoặc thiết kế job có checkpoint/requeue để không cần chờ trọn thời gian trong mọi lần shutdown. **Tăng grace period không đảm bảo exactly-once processing**; phải thiết kế ack, transaction, retry và idempotency thích hợp.

### Thời hạn của proxy và backend phải tương thích

Giả sử proxy dừng nhận request ngay và API được chờ 45 giây, nhưng một thành phần khác như queue/db bị dừng ngay trước khi API flush xong. Khi đó API vẫn có thể thất bại. Với stack nhiều service:

1. Xác định ai **tạo request/job mới** và ai **xử lý/ghi dữ liệu**.
2. Thiết kế cách ngừng nhận công việc mới trước khi shutdown.
3. Giữ dependency quan trọng hoạt động đủ lâu để hoàn tất những công việc đang chạy.
4. Kiểm tra cả route, network, database, volume, secrets và hành vi ứng dụng trong giai đoạn dừng.

Compose không tự thực hiện một giao thức “drain toàn stack” hay loại backend khỏi load balancer theo chuẩn production. Healthcheck và `depends_on` không tự giải quyết toàn bộ bài toán này.

## 8. Vòng đời dữ liệu và những hiểu nhầm phổ biến

### Graceful shutdown không thay thế durability

Một process có thể in `DRAIN_DONE` mà dữ liệu vẫn chưa được lưu bền vững nếu nó chỉ đẩy vào buffer trong bộ nhớ. Ngược lại, một database có transaction log và recovery tốt có thể phục hồi sau sự cố bất ngờ, nhưng thời gian khôi phục và nguy cơ ảnh hưởng công việc vẫn cần được quản lý. `stop_grace_period` chỉ cho **cơ hội** hoàn tất hành vi ứng dụng hỗ trợ.

Nếu service ghi dữ liệu quan trọng vào lớp writable của container, recreate/down có thể làm mất dữ liệu đó. Dùng named volume hoặc bind mount phù hợp, backup và kiểm thử restore. Những thứ này là một bài toán **khác** với việc PID 1 nhận `SIGTERM`.

### Restart policy không phải grace period

Ví dụ:

```yaml
services:
  worker:
    image: example/worker:1.0
    restart: unless-stopped
    stop_signal: SIGTERM
    stop_grace_period: 1m
```

`restart: unless-stopped` mô tả chính sách Docker Engine khởi động lại container khi đáp ứng điều kiện; `stop_signal`/`stop_grace_period` mô tả **cách yêu cầu container dừng**. Chúng không thay thế nhau. Một process bị OOM kill, crash hoặc bị kill từ bên ngoài có thể không nhận được grace period chuẩn của lệnh `compose stop`.

### Healthcheck không tự chuyển container sang trạng thái “draining”

Trong Compose, healthcheck giúp biểu thị healthy/unhealthy; nó không tự phát tín hiệu dừng, ngắt traffic ở reverse proxy hoặc đảm bảo công việc trong queue được hoàn thành. Nếu ứng dụng cần trạng thái `draining`, phải thiết kế riêng cơ chế readiness/ingress và quy trình shutdown, rồi kiểm tra trên network thật của stack.

## 9. Khắc phục sự cố khi container không dừng an toàn

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra hoặc xử lý |
| --- | --- | --- |
| `stop` chờ hết thời gian rồi container bị kill | App không xử lý stop signal, shell wrapper chặn signal hoặc cleanup lâu hơn thời hạn | Xem `command`/`entrypoint`, PID 1, signal handler, logs và tăng grace có kiểm chứng. |
| Đặt `stop_signal: SIGINT` nhưng app thoát ngay | Ứng dụng không bắt `SIGINT` hoặc xử lý nó như ngắt thông thường | Đọc tài liệu app, thử `SIGTERM` và xác minh handler thật. |
| Đổi `stop_grace_period` rồi `restart` nhưng hành vi không đổi | Container cũ chưa được recreate theo YAML mới, hoặc CLI có timeout khác | `docker compose config`, dùng `up -d --force-recreate` sau khi dừng an toàn. |
| Logs có `SIGNAL=SIGTERM` nhưng không có `DRAIN_DONE` | Handler không hoàn tất trước timeout, bị kill hoặc chương trình crash giữa cleanup | So sánh thời gian log, grace period, exit code và `OOMKilled`. |
| Exit code `137` | Có thể đã nhận `SIGKILL` do timeout hoặc bị OOM kill | Kiểm tra `docker inspect .State.OOMKilled`, log và sự kiện host; không kết luận nguyên nhân chỉ từ exit code. |
| Dùng `sh -c "app"`, app không nhận signal | Shell PID 1 không forward signal | Dùng exec form/`exec app` hoặc init phù hợp; kiểm tra process tree. |
| Worker mất job giữa chừng | Ack trước khi commit, shutdown không checkpoint hoặc job quá dài | Sửa thứ tự ack/commit, retry/idempotency và thời gian chờ. |
| Docker Compose `down` làm API lỗi database trước khi kịp flush | Thứ tự phụ thuộc khai báo chưa phản ánh nhu cầu shutdown hoặc app không drain | Rà soát DAG, thời hạn từng service và logic đóng kết nối. |
| `SIGTERM` handler hoạt động local nhưng CI dừng cưỡng bức | Runner/job timeout ngắn hơn grace period hoặc lệnh CI dùng `kill` | So sánh timeout runner, command thực tế và phương thức hủy job. |
| Dừng bình thường nhưng mất dữ liệu file | Dữ liệu nằm trong lớp ghi container hoặc chưa được flush vào storage bền vững | Dùng volume, transaction/flush và backup/restore phù hợp. |
| Container dừng lâu dù app không có việc | Handler đang chờ khóa, kết nối mạng hoặc timeout không giới hạn | Đặt timeout cho cleanup; log từng bước dừng; tránh deadlock. |
| Process còn zombie khi có nhiều tiến trình con | PID 1/entrypoint không reap child processes | Cân nhắc `init: true` và sửa quản lý tiến trình con. |

### Quy trình kiểm tra theo thứ tự

1. **Xác nhận đúng service và Docker context**: `docker context show`, `docker compose ps -a`, project name và file `-f` đang dùng.
2. **Xem cấu hình hiệu lực**: `docker compose config`; kiểm tra `stop_signal` và `stop_grace_period`, đồng thời lưu ý lệnh `stop --timeout` nếu có.
3. **Xem process chính**: Dockerfile `ENTRYPOINT`/`CMD`, Compose `command`/`entrypoint`, `init`; xác định shell có chuyển tiếp signal không.
4. **Xem log vòng đời**: dấu mốc nhận signal, bắt đầu drain, hoàn tất drain, exit code, sự kiện OOM.
5. **Đo thời gian cleanup**: xét thời gian job/request thực tế ở p95/p99 hoặc deadline tối đa, không chọn một con số bằng cảm tính.
6. **Kiểm tra dependency và storage**: app có cần DB/queue còn sống để hoàn tất không? Có ghi bền vững vào volume/transaction không?
7. **Thử trên môi trường test**: stop và recreate có kiểm soát, xác minh request/job không mất và có thể phục hồi; không chạy phép thử `kill` trên dữ liệu production.

## 10. Mẫu áp dụng cho ứng dụng đa service trong CI

Ví dụ một stack thật có thể tách thời hạn theo vai trò:

```yaml
services:
  proxy:
    image: example/proxy:1.0
    stop_signal: SIGQUIT
    stop_grace_period: 20s
    depends_on:
      - api

  api:
    image: example/api:1.0
    stop_signal: SIGTERM
    stop_grace_period: 45s
    depends_on:
      - db

  worker:
    image: example/worker:1.0
    stop_signal: SIGTERM
    stop_grace_period: 1m30s
    depends_on:
      - db

  db:
    image: example/db:1.0
    stop_grace_period: 1m
```

Đây là **mẫu thiết kế, không phải cấu hình chạy ngay**: các image `example/*` là placeholder và tín hiệu `SIGQUIT` chỉ đúng nếu proxy cụ thể hỗ trợ dừng graceful bằng tín hiệu đó. Trong một dự án thật, healthcheck, biến môi trường, secrets, volume, network và timeout của reverse proxy/queue/database phải được cấu hình đúng. Không đặt `stop_grace_period` lớn mà không xét thời hạn deploy chung và khả năng chờ của hệ thống orchestration.

Một bài kiểm thử shutdown trong CI có thể:

1. Tạo stack test từ cùng Compose files/image tag được kiểm soát.
2. Khởi động một request dài hoặc một job giả có thời lượng đo được.
3. Gửi yêu cầu stop theo cách production sẽ sử dụng.
4. Quan sát log `SIGNAL_RECEIVED`, `DRAIN_START`, `DRAIN_DONE` và exit code.
5. Kiểm tra trạng thái dữ liệu/queue sau khi khởi động lại, không chỉ xem container đã exit.
6. Giới hạn các timeout của job runner, test và cleanup để tránh treo vĩnh viễn; lưu log cần thiết nhưng không lộ secrets.

Trong Docker Compose, thay đổi `environment`, mount hoặc `stop_signal`/`stop_grace_period` trong YAML cần được áp dụng vào container mới bằng `up` khi service được recreate. **`docker compose restart` chỉ start lại container hiện tại**, không phải cơ chế cập nhật cấu hình đã lưu. Nếu muốn test cấu hình mới, xác minh mô hình bằng `config` rồi tạo lại container có kiểm soát.

## 11. Checklist và câu hỏi tự kiểm tra

- [ ] Phân biệt `stop_signal` (tín hiệu) và `stop_grace_period` (thời gian chờ trước cưỡng bức).
- [ ] Hiểu stop thông thường gửi tín hiệu tới tiến trình chính và có thể kết thúc bằng `SIGKILL` nếu quá thời hạn.
- [ ] Biết mặc định phổ biến là `SIGTERM` và thời hạn khoảng 10 giây khi không cấu hình khác.
- [ ] Kiểm tra chỉ thị Dockerfile `STOPSIGNAL` và ưu tiên `stop_signal` ở service.
- [ ] Biết vai trò PID 1, rủi ro shell wrapper và lợi ích của `exec`/`init: true` trong ngữ cảnh phù hợp.
- [ ] Chọn tín hiệu theo ứng dụng cụ thể; không coi `SIGQUIT`/`SIGINT` luôn graceful cho mọi image.
- [ ] Biết cấu hình duration như `12s`, `45s` hoặc `1m30s` và xác định timeout của CLI/CI.
- [ ] Phân biệt `stop`, `restart`, `down`, `up --force-recreate` và `kill`.
- [ ] Có thể kiểm chứng signal, mốc drain, exit code và nguyên nhân OOM trong lab.
- [ ] Không coi grace period là bảo đảm dữ liệu được lưu; ứng dụng cần flush, transaction, checkpoint và volume/backup.
- [ ] Thiết kế được thời hạn dừng cho proxy/API/worker/database theo nhu cầu, không xóa volume khi thử shutdown.

**Câu hỏi 1:** Service đặt `stop_signal: SIGTERM` và `stop_grace_period: 30s`, nhưng handler hoàn tất trong 3 giây. Lệnh `docker compose stop` có phải chờ đủ 30 giây không? **Không.** Thời gian chờ là giới hạn tối đa; khi tiến trình chính thoát, container có thể dừng sớm hơn.

**Câu hỏi 2:** Vì sao `command: ["sh","-c","python /app/server.py"]` có thể làm graceful shutdown thất bại? **Vì shell có thể là tiến trình chính và không chuyển tiếp stop signal đến Python.** Dùng `exec python ...` hoặc entrypoint phù hợp và kiểm chứng PID/process tree.

**Câu hỏi 3:** Ứng dụng cần sáu giây cleanup, nhưng `stop_grace_period: 2s`. Điều gì có thể xảy ra? **Docker có thể buộc dừng bằng `SIGKILL` trước khi cleanup xong.** Tăng thời hạn có cơ sở hoặc thiết kế cơ chế checkpoint/hoàn tất công việc nhanh hơn.

**Câu hỏi 4:** Đổi `stop_signal` trong `compose.yaml` rồi chạy `docker compose restart` có đảm bảo container dùng tín hiệu mới không? **Không.** Restart không cập nhật cấu hình container cũ; cần tạo lại container theo mô hình hiệu lực.

**Câu hỏi 5:** Container exit code `137` có chứng minh chắc chắn grace period quá ngắn? **Không.** Đây thường là dấu hiệu kết thúc bởi `SIGKILL` trên Linux, nhưng cần kiểm tra `OOMKilled` và log để xác định nguyên nhân.

**Câu hỏi 6:** Dùng named volume rồi thì có thể bỏ graceful shutdown cho database/worker không? **Không.** Volume bảo toàn nơi lưu dữ liệu qua vòng đời container, nhưng không tự đảm bảo transaction được commit, queue ack đúng thời điểm hay tiến trình thoát an toàn.

**Kết luận:** `stop_signal` quyết định cách Docker **yêu cầu** ứng dụng dừng, còn `stop_grace_period` quyết định ứng dụng có **bao nhiêu thời gian** trước khi bị buộc kết thúc. Hai cấu hình chỉ phát huy tác dụng khi signal tới đúng tiến trình và ứng dụng có quy trình cleanup thật. Hãy thử stop/recreate bằng log và exit code, thiết kế timeout theo công việc đang xử lý, và bảo vệ dữ liệu bằng cơ chế durability/backup riêng để vận hành stack Docker Compose nhiều container an toàn.
