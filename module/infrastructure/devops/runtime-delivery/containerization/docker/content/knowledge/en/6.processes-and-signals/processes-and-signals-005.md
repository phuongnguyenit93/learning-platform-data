# Chọn tín hiệu dừng bằng STOPSIGNAL hoặc tùy chọn chạy

Khi dừng một Docker container, Docker Engine thường **gửi tín hiệu (signal) đến tiến trình chính**, chờ ứng dụng tự kết thúc rồi mới buộc kết thúc nếu hết hạn. Tín hiệu gửi đầu tiên quyết định ứng dụng có cơ hội đóng kết nối, hoàn thành tác vụ, ghi checkpoint hoặc trả công việc cho hàng đợi hay không. Docker cho phép chọn tín hiệu này ngay trong **Dockerfile bằng `STOPSIGNAL`**, hoặc khi tạo container bằng **`docker run --stop-signal`**. Với Docker Compose, cấu hình tương ứng là **`stop_signal`**.

Bài học thuộc chương **Tiến trình và tín hiệu** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu tín hiệu dừng là một phần quan trọng khi quản lý Docker Engine, image, container, Dockerfile/BuildKit và Compose: việc thay image hoặc cấu hình chạy có thể làm thay đổi hành vi shutdown; thời gian dừng ảnh hưởng đến tính toàn vẹn dữ liệu trên volume, giới hạn tài nguyên và khả năng khôi phục dịch vụ sau sự cố. Phạm vi ví dụ là **Linux containers**; Windows containers có mô hình tín hiệu và cách dừng khác, cần kiểm tra tài liệu/runtime theo nền tảng cụ thể.

## 1. Signal trong Linux là gì?

**Signal** là thông báo bất đồng bộ từ kernel hoặc tiến trình khác gửi tới một tiến trình, ví dụ để yêu cầu kết thúc, thông báo điều kiện lỗi hoặc điều khiển một số hành vi. Với nhiều signal, ứng dụng có thể cài **signal handler** để xử lý theo cách riêng. Một số signal như `SIGKILL` không thể bị bắt hoặc bỏ qua.

| Signal | Số thường gặp trên Linux x86-64 | Ý nghĩa quy ước | Điều cần chú ý |
| --- | ---: | --- | --- |
| `SIGTERM` | 15 | Yêu cầu tiến trình kết thúc | Thường là lựa chọn mặc định khi Docker dừng Linux container |
| `SIGINT` | 2 | Tín hiệu ngắt, thường phát sinh từ Ctrl+C ở terminal | Ứng dụng phải xử lý đúng nếu được dùng để shutdown |
| `SIGQUIT` | 3 | Yêu cầu thoát, thường có hành vi tạo core dump theo xử lý mặc định | Một số runtime dùng nó để chẩn đoán; không nên chọn chỉ theo tên |
| `SIGHUP` | 1 | Hangup; nhiều daemon dùng để reload cấu hình | Có ứng dụng reload thay vì thoát khi nhận |
| `SIGUSR1` / `SIGUSR2` | 10 / 12 | Tín hiệu dành cho mục đích do ứng dụng quy định | Có thể kích hoạt log, quay vòng dữ liệu hoặc hành vi riêng |
| `SIGKILL` | 9 | Buộc kết thúc tiến trình | Không thể bắt, bỏ qua hoặc thực hiện cleanup do ứng dụng điều khiển |
| `SIGSTOP` | 19 | Yêu cầu dừng thực thi tạm thời | Không phải yêu cầu shutdown; tiến trình có thể tiếp tục khi nhận `SIGCONT` |

Các số trên là ví dụ phổ biến trên **Linux x86-64**. Số signal có thể khác trên kiến trúc/nền tảng khác; khi viết cấu hình Dockerfile hoặc Compose, **tên signal** thường dễ hiểu và dễ bảo trì hơn số. Signal chỉ có ý nghĩa dừng êm khi **chương trình được cấu hình để xử lý nó như yêu cầu dừng**.

Ví dụ, một web server có thể coi `SIGTERM` là lệnh ngừng nhận kết nối mới rồi chờ request hiện tại hoàn tất; một chương trình khác lại chỉ chấm dứt ngay theo hành vi mặc định. `SIGHUP` có thể là thao tác reload cấu hình chứ không phải dừng. Vì vậy, không có một signal “tối ưu” cho mọi ứng dụng.

### Signal khác với exit code

Signal là **nguyên nhân hoặc yêu cầu tác động đến tiến trình**; exit code là **giá trị kết thúc mà runtime ghi nhận**. Trên Linux, nhiều shell/runtime quy ước mã thoát `128 + số signal` khi tiến trình bị signal kết thúc, ví dụ `137` cho `SIGKILL` và `143` cho `SIGTERM`. Tuy nhiên chương trình tự bắt signal có thể chủ động `exit(0)` hoặc mã khác, nên chỉ nhìn exit code không đủ để kết luận signal nào đã được gửi.

## 2. Luồng dừng container: tín hiệu, thời gian chờ và kết thúc cưỡng bức

Một thao tác thông thường:

```bash
docker stop my-service
```

Với Linux container, Docker thực hiện quy trình khái quát:

1. Tìm **tiến trình chính** của container (thường là PID 1 trong PID namespace của container).
2. Gửi **stop signal đã cấu hình**; nếu không có cấu hình đặc biệt, Docker thường dùng `SIGTERM`.
3. Đợi ứng dụng tự thoát trong **thời gian chờ dừng**.
4. Nếu tiến trình vẫn chạy sau khi hết thời gian chờ, Docker áp dụng cơ chế kết thúc cưỡng bức, thường là `SIGKILL` trên Linux.
5. Ghi nhận trạng thái `exited`, thời điểm kết thúc và exit code để quan sát về sau.

```mermaid
sequenceDiagram
    participant O as Người vận hành
    participant D as Docker Engine
    participant P as Tiến trình chính
    O->>D: docker stop my-service
    D->>P: Stop signal (SIGTERM/SIGINT/...)
    alt Ứng dụng thoát kịp thời hạn
        P->>P: Dọn dẹp và kết thúc
        P-->>D: Exit code
        D-->>O: Container đã dừng
    else Quá thời gian chờ
        D->>P: SIGKILL trên Linux
        D-->>O: Dừng cưỡng bức
    end
```

Ba yếu tố độc lập nhưng liên quan:

| Yếu tố | Tác dụng | Cách thiết lập điển hình |
| --- | --- | --- |
| **Stop signal** | Chọn thông báo khởi đầu mà ứng dụng nhận | Dockerfile `STOPSIGNAL`, `docker run --stop-signal`, Compose `stop_signal` |
| **Stop timeout / grace period** | Giới hạn thời gian để ứng dụng tự kết thúc trước khi bị buộc dừng | `docker run --stop-timeout`, `docker stop --timeout`, Compose `stop_grace_period` |
| **Signal handler của ứng dụng** | Quy định ứng dụng sẽ làm gì khi nhận signal | Mã ứng dụng, entrypoint hoặc init phù hợp |

Đổi `SIGTERM` thành `SIGINT` **không tự tăng thời gian chờ**, và đặt timeout dài **không khiến ứng dụng biết cách dọn dẹp**. Cần thiết kế cả ba phần.

## 3. `STOPSIGNAL` trong Dockerfile

Chỉ thị `STOPSIGNAL` đặt **stop signal mặc định trong metadata của image**. Khi tạo container từ image đó, Docker sử dụng giá trị này nếu không có cấu hình khác ghi đè.

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/app.py"]
```

Trong ví dụ, `STOPSIGNAL SIGTERM` tuyên bố chương trình chính được thiết kế để nhận `SIGTERM` khi dừng. `CMD` dùng dạng **exec JSON** để Python làm tiến trình chính và có cơ hội nhận signal trực tiếp.

Cú pháp có dạng:

```dockerfile
STOPSIGNAL SIGTERM
```

Dockerfile cũng hỗ trợ biểu diễn signal bằng số khi hợp lệ với nền tảng đích, ví dụ:

```dockerfile
STOPSIGNAL 15
```

Tuy nhiên, không nên tùy ý dùng số trong tài liệu hoặc image đa kiến trúc nếu tên signal là đủ. Các Dockerfile stage có thể dùng image nền đã có metadata `STOPSIGNAL`; một chỉ thị `STOPSIGNAL` ở stage đang build sẽ thiết lập lại giá trị cho image của stage đó. Hãy kiểm tra **image cuối được tạo** thay vì chỉ suy đoán từ source Dockerfile.

### BuildKit có làm thay đổi ý nghĩa `STOPSIGNAL` không?

BuildKit tối ưu và điều phối quá trình **build** (cache, build nhiều stage, mount cho build...). `STOPSIGNAL` vẫn là metadata của image để runtime sử dụng khi **dừng container**, không phải lệnh yêu cầu BuildKit gửi signal trong lúc build. Dùng `docker build` hoặc công cụ build dựa trên BuildKit không khiến signal dừng phát huy tác dụng ngay thời điểm xây image.

Kiểm tra metadata của image sau khi build:

```bash
docker build -t stop-demo:1.0 .
docker image inspect --format \
  'image={{.Id}} stop_signal={{.Config.StopSignal}}' \
  stop-demo:1.0
```

Nếu kết quả `stop_signal` rỗng đối với một image nào đó, điều này không có nghĩa Docker không thể dừng container; Docker có hành vi mặc định trên nền tảng chạy.

### Khi nào nên chọn signal khác `SIGTERM`?

Chỉ thay đổi khi chương trình hoặc runtime **thực sự yêu cầu**. Ví dụ, một ứng dụng được viết để thực hiện graceful shutdown khi nhận `SIGINT` có thể khai báo `STOPSIGNAL SIGINT`. Với một số hệ thống, `SIGQUIT` được dùng để xuất thông tin chẩn đoán và có thể tạo core dump; việc đặt `STOPSIGNAL SIGQUIT` mà chưa xem hành vi ứng dụng có thể làm mất khả năng dừng êm.

Không dùng `STOPSIGNAL SIGKILL` để “bảo đảm nhanh”: nếu yêu cầu trực tiếp là `SIGKILL`, ứng dụng sẽ không có cơ hội làm cleanup. Nếu muốn chỉ định timeout cho quá trình dừng, đó là một cơ chế khác.

## 4. `docker run --stop-signal`: ghi đè khi tạo container

Khi không thể sửa Dockerfile hoặc cùng một image phục vụ những tình huống chạy khác nhau, có thể chọn signal lúc **tạo container**:

```bash
docker run -d \
  --name stop-demo-int \
  --stop-signal SIGINT \
  --stop-timeout 20 \
  stop-demo:1.0
```

Lệnh này chỉ có ý nghĩa khi image `stop-demo:1.0` đã được build và tiến trình chính hỗ trợ signal `SIGINT`. Nó tạo container có stop signal là `SIGINT`, **ghi đè** giá trị mặc định của image, đồng thời đặt khoảng chờ dừng cho container.

```bash
# Kiểm tra cấu hình đã được gắn với container
docker inspect --format \
  'name={{.Name}} signal={{.Config.StopSignal}}' \
  stop-demo-int

# Đọc thông tin cấu hình dừng, bao gồm timeout nếu Engine/API hỗ trợ
docker inspect --format '{{json .Config}}' stop-demo-int
```

Cần phân biệt các lớp cấu hình:

| Nơi thiết lập | Ví dụ | Hiệu lực |
| --- | --- | --- |
| Mặc định của Docker/Engine | Thường `SIGTERM` trên Linux | Khi image/container không chỉ định stop signal khác |
| Dockerfile | `STOPSIGNAL SIGTERM` | Metadata image được container kế thừa nếu không ghi đè |
| `docker run` | `--stop-signal SIGINT` | Ghi đè signal của image cho container đang tạo |
| Compose | `stop_signal: SIGINT` | Cấu hình signal khi Compose tạo container service |
| Lệnh stop riêng lẻ | `docker stop --timeout 5 NAME` | Thay thời gian chờ **cho lần stop này**; không thay stop signal |

**Quan trọng:** `docker stop` không có lựa chọn `--signal` để tùy ý thay stop signal cho **một lần** theo cách của `docker kill`. Nếu cần đổi stop signal đã ghi vào cấu hình container, thông thường phải **tạo lại container** với cấu hình mong muốn. `docker restart` cũng chỉ khởi động lại cùng container; nó không đọc lại Dockerfile vừa sửa để cập nhật signal.

### Thời gian chờ: đặt lúc tạo và đặt cho từng lệnh

```bash
# Timeout được gắn với container ngay lúc tạo
docker run -d \
  --name stop-demo \
  --stop-timeout 25 \
  stop-demo:1.0

# Khi chủ động dừng, ghi đè timeout cho riêng thao tác này
docker stop --timeout 8 stop-demo

# Khi chạy lại cùng container rồi restart, cũng có thể chỉ định timeout
docker start stop-demo
docker restart --timeout 12 stop-demo
```

`--timeout 8` là giới hạn thời gian **chờ ứng dụng tự kết thúc**, không có nghĩa Docker chắc chắn đợi đủ 8 giây. Nếu ứng dụng thoát sau 1 giây, thao tác có thể hoàn tất sớm. Nếu hết hạn mà tiến trình chưa thoát, Docker buộc dừng theo cơ chế nền tảng. Mặc định thường là 10 giây đối với Linux container và có thể khác theo nền tảng/cấu hình.

## 5. `docker stop` so với `docker kill --signal`

Hai lệnh đều có thể khiến tiến trình nhận signal, nhưng cơ chế điều phối **khác nhau**.

```bash
# Gửi stop signal đã cấu hình, chờ rồi có thể cưỡng bức
docker stop --timeout 10 stop-demo

# Gửi trực tiếp SIGTERM, không tự tạo chu trình chờ rồi SIGKILL giống docker stop
docker kill --signal SIGTERM stop-demo

# Buộc kết thúc ngay trên Linux
docker kill --signal SIGKILL stop-demo
```

| Thao tác | Signal gửi đầu tiên | Có chờ rồi buộc dừng theo timeout của `stop`? | Tác dụng điển hình |
| --- | --- | --- | --- |
| `docker stop` | Giá trị `STOPSIGNAL` hoặc cấu hình container | **Có** | Dừng với thời gian dọn dẹp |
| `docker restart` | Stop signal của container khi đang chạy | **Có**, trước khi chạy lại | Làm mới tiến trình trong cùng container |
| `docker kill` | Mặc định `SIGKILL` trên Linux | **Không** | Kết thúc cưỡng bức |
| `docker kill --signal SIGTERM` | `SIGTERM` | **Không** | Gửi riêng signal đến tiến trình chính |
| `docker kill --signal SIGINT` | `SIGINT` | **Không** | Kiểm tra handler hoặc thực hiện hành vi ứng dụng quy định |

Ví dụ, nếu container đặt stop signal `SIGINT`, `docker stop` gửi `SIGINT` rồi đợi. Trong khi đó, `docker kill --signal SIGTERM` gửi `SIGTERM` **bất kể stop signal đã cấu hình**. Nếu ứng dụng không thoát sau `docker kill --signal SIGTERM`, người vận hành cần quyết định bước tiếp theo; lệnh này không tự trở thành `docker stop`.

Không dùng `docker kill --signal SIGKILL` trên service production chỉ để thử cấu hình `STOPSIGNAL`, vì `SIGKILL` bỏ qua handler của ứng dụng và có thể làm gián đoạn ghi dữ liệu hoặc request.

## 6. PID 1, ENTRYPOINT/CMD và việc chuyển tiếp tín hiệu

Docker gửi stop signal đến **tiến trình chính** của container. Trên Linux container có PID namespace riêng, tiến trình này thường xuất hiện là **PID 1** bên trong container. PID 1 có một số quy tắc xử lý signal khác tiến trình thông thường: các signal có hành vi mặc định kết thúc có thể không làm PID 1 thoát nếu nó không tự cài handler phù hợp.

Hành vi của Dockerfile quyết định tiến trình nào trở thành tiến trình chính:

**Exec form, thường phù hợp để ứng dụng nhận signal trực tiếp:**

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

**Shell form, có thể tạo lớp shell trung gian:**

```dockerfile
ENTRYPOINT python -u /app/app.py
```

Với shell form, runtime có thể chạy `/bin/sh -c ...`. Tùy shell và cách thực thi, shell không nhất thiết chuyển tiếp signal đến chương trình con như mong đợi. Vì vậy, đặt `STOPSIGNAL SIGTERM` chưa đủ nếu signal chỉ đến shell mà ứng dụng cần dọn dẹp không nhận được.

Nếu entrypoint là shell script, khi công việc chuẩn bị kết thúc hãy dùng `exec`:

```sh
#!/bin/sh
set -e

# Ví dụ: kiểm tra file cấu hình, khởi tạo thư mục tạm...
exec python -u /app/app.py
```

`exec` thay thế shell bằng tiến trình Python, giúp signal gửi cho tiến trình chính đến đúng ứng dụng. Với mô hình có nhiều tiến trình con, cần xử lý cả **chuyển tiếp signal** và **thu gom zombie**. Tùy chọn `docker run --init` bổ sung init nhỏ (ví dụ Docker init) có khả năng giúp chuyển tiếp signal và thu gom tiến trình con; ứng dụng vẫn phải có handler và shutdown logic phù hợp.

### Một handler dừng êm nên làm gì?

Tùy loại workload, handler có thể:

1. Đánh dấu ứng dụng **không nhận công việc mới** hoặc chuyển trạng thái readiness.
2. Ngừng nhận kết nối mới, cho request hoặc job đang xử lý hoàn tất trong giới hạn.
3. Đóng listener, trả lại message chưa ack hoặc lưu checkpoint theo thiết kế idempotency.
4. Flush/đồng bộ dữ liệu cần thiết, đóng kết nối database và bộ ghi log.
5. Thoát với exit code thích hợp **trước khi** hết stop timeout.

Trong ứng dụng production, logic này nên có **deadline nội bộ** để tránh treo vô thời hạn. Khi container chạy sau reverse proxy hoặc load balancer, stop signal không tự thông báo cho mọi hệ thống bên ngoài ngừng gửi traffic; cần cấu hình readiness, draining và thời gian chờ ở tầng triển khai.

## 7. Thực hành: chứng minh `STOPSIGNAL` bị ghi đè thế nào

Mục tiêu: tự build một image có `STOPSIGNAL SIGTERM`, tạo hai container từ cùng image, dùng `--stop-signal SIGINT` cho container thứ hai và quan sát log. Bài tập dùng Python để xử lý hai signal, chỉ tạo tài nguyên thử nghiệm có tên rõ ràng.

**Điều kiện:** Docker Engine hoặc Docker Desktop chạy Linux containers, Docker CLI có quyền build/chạy container và truy cập được image nền `python:3.12-alpine`. Chạy trong thư mục riêng có hai file sau. Nếu đã có container tên `sig-default` hoặc `sig-override`, chọn tên mới thay vì xóa container không thuộc bài tập.

### Bước 1. Tạo ứng dụng có handler cho hai signal

Tạo file `app.py`:

```python
import signal
import sys
import time

requested_signal = None


def shutdown_request(signum, _frame):
    global requested_signal
    if requested_signal is None:
        requested_signal = signum
        print(f"RECEIVED={signal.Signals(signum).name}", flush=True)


signal.signal(signal.SIGTERM, shutdown_request)
signal.signal(signal.SIGINT, shutdown_request)

print("READY: waiting for stop signal", flush=True)

while requested_signal is None:
    time.sleep(0.1)

print("CLEANUP: closing resources", flush=True)
time.sleep(2)
print("EXIT: graceful shutdown completed", flush=True)
sys.exit(0)
```

Handler chỉ ghi nhận signal, đặt cờ và để vòng lặp chính làm cleanup sau đó. Cách này giúp tránh làm nhiều việc có thể bị ngắt hoặc không an toàn ngay bên trong handler. Đây là bản minh họa; ứng dụng thật phải điều phối các luồng, kết nối, tác vụ đang chạy và deadline.

Tạo file `Dockerfile`:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

STOPSIGNAL SIGTERM
CMD ["python", "-u", "/app/app.py"]
```

### Bước 2. Build và kiểm tra image

```bash
docker build -t signal-lab:1.0 .

docker image inspect --format \
  'stop_signal={{.Config.StopSignal}}' \
  signal-lab:1.0
```

Kết quả mong đợi là `stop_signal=SIGTERM`. Dockerfile sử dụng exec form để Python nhận tín hiệu từ Docker Engine.

### Bước 3. Chạy container dùng signal từ image

```bash
docker run -d \
  --name sig-default \
  --stop-timeout 5 \
  signal-lab:1.0

docker inspect --format \
  'name={{.Name}} signal={{.Config.StopSignal}}' \
  sig-default

docker stop --timeout 5 sig-default
docker logs sig-default
```

Quan sát log kỳ vọng:

```text
READY: waiting for stop signal
RECEIVED=SIGTERM
CLEANUP: closing resources
EXIT: graceful shutdown completed
```

Thời gian cleanup trong ví dụ khoảng 2 giây, ngắn hơn timeout 5 giây. Nếu host quá tải hoặc runtime có vấn đề, thời gian thực tế có thể khác; kiểm tra thêm exit code và trạng thái bằng `docker inspect`.

### Bước 4. Ghi đè bằng `--stop-signal SIGINT`

```bash
docker run -d \
  --name sig-override \
  --stop-signal SIGINT \
  --stop-timeout 5 \
  signal-lab:1.0

docker inspect --format \
  'name={{.Name}} signal={{.Config.StopSignal}}' \
  sig-override

docker stop --timeout 5 sig-override
docker logs sig-override
```

Lần này log kỳ vọng có dòng `RECEIVED=SIGINT` thay vì `RECEIVED=SIGTERM`. **Cả hai container dùng cùng image**, nhưng stop signal tại thời điểm tạo container khác nhau. Điều này chứng minh cấu hình runtime có thể ghi đè metadata image mà không cần build image khác.

Xác nhận thông tin trạng thái:

```bash
docker inspect --format \
  'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  sig-default

docker inspect --format \
  'name={{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  sig-override
```

Vì chương trình chủ động `sys.exit(0)` sau cleanup, kết quả kỳ vọng là `exited`, exit code `0` và không có dấu OOM. Nếu nhận `137`, cần xem log, timeout và tình trạng host trước khi kết luận nguyên nhân.

### Bước 5. Thử khác biệt giữa timeout và stop signal

Để quan sát tình huống timeout ngắn hơn thời gian cleanup, có thể **khởi động lại đúng container thử nghiệm** `sig-default` rồi dừng với timeout 1 giây:

```bash
docker start sig-default

docker stop --timeout 1 sig-default

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  sig-default

docker logs --timestamps --tail 12 sig-default
```

Do cleanup cần khoảng 2 giây, trên Linux container thường bị buộc kết thúc trước khi in `EXIT: graceful shutdown completed` của lần chạy này. Exit code thường là `137` khi bị `SIGKILL`. Hãy đối chiếu log theo timestamp vì log từ **lần dừng trước** vẫn còn; sự hiện diện của một dòng `EXIT` cũ không chứng minh lần chạy mới đã dọn dẹp xong.

**Dọn dẹp đúng tài nguyên bài tập:**

```bash
docker rm sig-default sig-override
docker image rm signal-lab:1.0
```

Các container được thiết kế để đã dừng ở thời điểm dọn dẹp. Nếu bước trước lỗi khiến container còn chạy, hãy kiểm tra `docker ps -a` và xử lý **đúng container do bạn tạo** trước khi xóa. Không dùng lệnh xóa hàng loạt trên môi trường làm việc chung.

## 8. Cấu hình tương ứng trong Docker Compose

Trong Compose, cấu hình `stop_signal` và `stop_grace_period` ở cấp service:

```yaml
services:
  worker:
    image: signal-lab:1.0
    stop_signal: SIGINT
    stop_grace_period: 10s
```

- `stop_signal: SIGINT` chỉ định signal yêu cầu shutdown đối với container của service `worker`, ghi đè giá trị mặc định trong image khi Compose tạo container.
- `stop_grace_period: 10s` cho ứng dụng thời gian dọn dẹp trước khi bị kết thúc cưỡng bức theo cơ chế runtime.
- Hai cấu hình này thuộc **cấu hình service được dùng để tạo container**. Sửa `compose.yaml` rồi chỉ chạy `docker compose restart` có thể vẫn sử dụng cấu hình cũ.

Sau khi build image của bài tập, đặt `compose.yaml` tại thư mục chứa dự án rồi chạy:

```bash
docker compose config
docker compose up -d
docker compose ps
docker compose stop worker
docker compose logs worker
docker compose down
```

Khi thay `stop_signal` hoặc `stop_grace_period` trong `compose.yaml`, cần để Compose áp dụng thay đổi bằng việc **tạo lại container** khi cần:

```bash
docker compose up -d --force-recreate worker
```

Lệnh trên làm việc trong Compose project hiện tại; khi có dữ liệu, cần đánh giá rủi ro tạo lại container và cách lưu trữ trước khi chạy. `docker compose restart` không phải công cụ cập nhật image, nhãn, biến môi trường hay stop signal từ cấu hình Compose mới.

Khi vận hành nhiều môi trường, kiểm tra **Docker context** và project Compose trước khi dừng: CLI có thể đang gửi lệnh đến Engine từ xa, khiến thao tác thực hiện trên máy chủ khác với terminal hiện tại.

## 9. Chẩn đoán khi signal không cho kết quả mong đợi

Không nên chỉ xem container đã `exited` hay chưa. Hãy kết hợp **cấu hình signal**, tiến trình thực tế, log ứng dụng, exit code, OOM và thời gian dừng.

```bash
# Image dùng metadata stop signal nào?
docker image inspect --format '{{.Config.StopSignal}}' signal-lab:1.0

# Container thực tế có stop signal nào?
docker inspect --format \
  'signal={{.Config.StopSignal}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  sig-default

# Tiến trình chính và lệnh khởi động của container
docker inspect --format \
  'path={{.Path}} args={{json .Args}}' \
  sig-default

# Xem log từ ứng dụng (nếu logging driver hỗ trợ)
docker logs --timestamps --tail 100 sig-default
```

| Hiện tượng | Khả năng nguyên nhân | Kiểm tra / khắc phục |
| --- | --- | --- |
| `docker stop` mất gần hết timeout | Handler shutdown treo hoặc không nhận signal; thời gian dọn dẹp quá dài | Kiểm tra PID 1, exec/shell form, timeout, tác vụ còn mở và log |
| Image khai báo `SIGTERM` nhưng container nhận `SIGINT` | Cấu hình `--stop-signal` hoặc Compose ghi đè | So sánh image `.Config.StopSignal`, container `.Config.StopSignal` và Compose config |
| Đã sửa `STOPSIGNAL` trong Dockerfile nhưng container không đổi | Container cũ vẫn tồn tại; chưa build hoặc chưa tạo lại | Build image mới và tạo container mới theo cấu hình đã được duyệt |
| Gửi `SIGTERM` nhưng ứng dụng không thoát | Chương trình bắt signal để reload, PID 1 không có handler hoặc shell không forward | Kiểm tra contract của ứng dụng và entrypoint; chỉnh handler/chọn signal phù hợp |
| Container thoát `137` | Thường bị `SIGKILL` do timeout, `docker kill` hoặc OOM | Kiểm tra `.State.OOMKilled`, log, cgroup memory events và lịch sử thao tác |
| Container có exit code `0` nhưng request bị lỗi | Cleanup không xử lý hết request hoặc traffic vẫn tiếp tục tới container | Kiểm tra graceful shutdown, readiness, load balancer và retry |
| Dừng xong container tự chạy lại | Restart policy hoặc controller bên ngoài khởi động lại | Kiểm tra `.HostConfig.RestartPolicy`, Compose/orchestrator và sự kiện |
| `SIGKILL` không dừng ngay | Tiến trình bị chặn ở thao tác kernel/I/O hoặc runtime/host gặp lỗi | Kiểm tra process state, filesystem, daemon, log kernel trong giới hạn quyền |

Để kiểm tra restart policy và số lần tự khởi động lại:

```bash
docker inspect --format \
  'restart={{json .HostConfig.RestartPolicy}} count={{.RestartCount}}' \
  sig-default
```

Lưu ý mã thoát `137` không đủ để khẳng định OOM; nếu ứng dụng thoát mã `0` sau `SIGTERM`, cũng chưa chắc toàn bộ giao dịch đã hoàn tất. `docker logs` có thể phản ánh lịch sử nhiều lần chạy của cùng container, do đó cần đối chiếu thời gian và thông tin sự kiện khi điều tra.

### Giới hạn: khi nào signal không thể giải quyết?

Stop signal không tự giải quyết deadlock, lỗi I/O, lỗi cgroup, sự cố network, thiếu bộ nhớ, thiếu volume hoặc chương trình không có handler phù hợp. Nếu tiến trình ở trạng thái kernel không thể ngắt tạm thời, ngay cả `SIGKILL` cũng có thể chưa khiến tài nguyên được thu hồi ngay. Cần tiếp tục kiểm tra lớp runtime, daemon, filesystem và host thay vì liên tục lặp lệnh dừng cưỡng bức.

Đối với các ứng dụng ghi dữ liệu quan trọng, hậu quả của forced shutdown phụ thuộc thiết kế giao dịch và lưu trữ. Dùng volume không đồng nghĩa dữ liệu vừa ghi đã bền vững; phải xét khả năng flush, fsync, journal và recovery của từng ứng dụng.

## 10. Chọn cấu hình dừng theo loại workload

| Workload | Signal phù hợp | Hành vi shutdown cần có | Cách chọn grace period |
| --- | --- | --- | --- |
| HTTP API / reverse proxy | Thường `SIGTERM` nếu ứng dụng hỗ trợ | Ngừng nhận request mới, đợi request đang chạy, đóng listener | Dựa trên request timeout và thời gian drain |
| Queue consumer | Signal mà framework worker hỗ trợ | Ngừng lấy job mới, hoàn tất hoặc trả job chưa ack, giữ idempotency | Dựa trên thời gian xử lý job và chiến lược retry |
| Batch/ETL | Signal mà tác vụ được thiết kế để nhận | Lưu checkpoint, hoàn tất bước nguyên tử, đóng file | Dựa trên thời gian checkpoint và kích thước công việc |
| Database | Signal shutdown được **tài liệu chính thức của DB** hỗ trợ | Flush/journal, hoàn tất transaction theo cơ chế DB | Kiểm thử restore/recovery, dùng timeout có căn cứ |
| CLI interactive chuyển vào container | Có thể là `SIGINT` nếu chương trình hỗ trợ | Kết thúc công việc đang chạy đúng quy ước CLI | Theo yêu cầu tương tác và dữ liệu cần bảo toàn |

Cột signal mang tính định hướng; không thể xác định signal chuẩn chỉ từ loại workload. Ví dụ, một số server dùng `SIGTERM` để dừng êm, số khác phân biệt `SIGTERM`, `SIGQUIT` và `SIGINT` với mức graceful khác nhau. **Hãy dựa vào contract và thử nghiệm của ứng dụng cụ thể** rồi mới khai báo `STOPSIGNAL`.

Trong production, quy trình tốt thường gồm: thông báo ứng dụng không còn sẵn sàng → dừng nhận traffic mới → gửi signal được hỗ trợ → chờ trong thời hạn → kiểm tra exit code, log và chất lượng phục vụ sau khi thay thế. `STOPSIGNAL` chỉ là một mắt xích trong quy trình này.

## 11. Bảo mật và vận hành khi thiết lập stop signal

Signal dừng là **cấu hình hành vi tiến trình**, không phải biện pháp cô lập quyền. Việc đặt `STOPSIGNAL SIGTERM` không làm image an toàn hơn, cũng không áp CPU/RAM limit; các kiểm soát như user không phải root, capabilities tối thiểu, giới hạn cgroups và chính sách filesystem vẫn phải cấu hình riêng.

Khi xây image hoặc pipeline:

- Đặt `STOPSIGNAL` có chủ đích, ghi tài liệu giải thích vì sao ứng dụng xử lý được signal đó.
- Ưu tiên exec-form `ENTRYPOINT`/`CMD`; với shell entrypoint, dùng `exec` để chuyển quyền điều khiển nếu phù hợp.
- Thử nghiệm shutdown trong CI/staging, gồm khi đang nhận request hoặc đang xử lý job.
- Cấu hình timeout đủ cho nghiệp vụ và đồng bộ với deadline ở tầng load balancer, controller hoặc nền tảng triển khai.
- Không dựa vào `SIGKILL` làm đường dừng thông thường. Kiểm tra khôi phục dữ liệu sau forced shutdown có chủ đích trong môi trường thử nghiệm.
- Ghi nhận image digest, container ID/context, signal/timeout, exit code và trạng thái OOM khi điều tra sự cố.
- Không kết luận “đã dừng an toàn” chỉ từ việc Docker báo lệnh `stop` thành công; cần kiểm tra ứng dụng thực sự hoàn tất shutdown.

Với Docker Engine từ xa, các lệnh `docker stop`/`docker kill` tác động đến **daemon đang được CLI chọn**. Trước khi làm trên môi trường quan trọng, hãy kiểm tra `docker context show`, `docker ps` và chính xác tên/ID container đích.

## 12. Tự kiểm tra kiến thức

1. `STOPSIGNAL` quyết định điều gì trong vòng đời container? Nó tác động vào lúc build hay lúc Docker dừng container?
2. Khi nào nên chọn `SIGINT` thay cho `SIGTERM`? Vì sao không có một signal phù hợp cho tất cả ứng dụng?
3. Image có `STOPSIGNAL SIGTERM`, nhưng container được tạo với `--stop-signal SIGINT`: `docker stop` gửi signal nào?
4. `--stop-signal` và `--stop-timeout` giải quyết hai vấn đề khác nhau ra sao?
5. `docker kill --signal SIGTERM` có tự chờ rồi buộc dừng như `docker stop --timeout 10` không?
6. Vì sao exec-form `ENTRYPOINT`/`CMD` thường giúp ứng dụng xử lý stop signal đúng hơn shell form?
7. PID 1 có đặc điểm gì khiến một chương trình không cài handler có thể không dừng như bạn dự đoán?
8. Nếu sửa `STOPSIGNAL` trong Dockerfile rồi chạy `docker restart` container cũ, stop signal có tự đổi không?
9. `stop_signal` và `stop_grace_period` trong Compose tương ứng với cấu hình nào ở Docker CLI?
10. Vì sao exit code `137` chưa đủ để kết luận một container bị kernel OOM kill?
11. Khi chương trình hoàn tất cleanup sau 2 giây và timeout là 5 giây, Docker thường làm gì? Nếu timeout chỉ 1 giây thì sao?
12. Một queue worker nhận stop signal nhưng còn job chưa ack: cần thiết kế shutdown và retry thế nào để tránh mất hoặc nhân đôi hiệu ứng?
13. Vì sao `STOPSIGNAL SIGKILL` thường là lựa chọn tệ cho ứng dụng cần graceful shutdown?
14. Trong triển khai qua Docker context từ xa, bước nào giúp bảo đảm bạn không gửi stop signal nhầm container trên Engine khác?

**Ghi nhớ:** `STOPSIGNAL` trong Dockerfile khai báo signal dừng mặc định của image; `docker run --stop-signal` hoặc Compose `stop_signal` có thể ghi đè khi tạo container. `docker stop` gửi signal đã cấu hình và chờ theo timeout trước khi buộc dừng. Hiệu quả shutdown phụ thuộc **tiến trình chính/PID 1, handler của ứng dụng, thời gian dọn dẹp và quy trình điều phối lưu lượng**, nên luôn kiểm chứng bằng log, trạng thái và thử nghiệm thực tế.
