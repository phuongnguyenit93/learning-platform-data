# Giới hạn thời gian dừng và công việc cần hoàn tất trước khi thoát

Khi dừng hoặc thay thế một Docker container, hệ thống cần cho ứng dụng cơ hội **kết thúc công việc đang xử lý, ghi dữ liệu quan trọng và giải phóng tài nguyên**. Docker hỗ trợ cơ chế dừng có kiểm soát (*graceful shutdown*): gửi tín hiệu dừng cho tiến trình chính, chờ trong một khoảng thời gian giới hạn, rồi buộc kết thúc nếu container vẫn chưa thoát.

Bài học thuộc chương **Tiến trình và tín hiệu** của module Docker. Hiểu đúng cơ chế dừng giúp triển khai và cập nhật ứng dụng bằng Docker Engine, Docker Compose, kiểm soát dữ liệu trên volume, xử lý tác vụ hàng đợi, giới hạn thời gian gián đoạn và chẩn đoán lỗi khi vận hành.

> **Phạm vi:** Các ví dụ thực hành hướng tới **Linux container** trên Docker Engine/Docker Desktop. Windows container có cách xử lý tín hiệu và giá trị timeout mặc định khác. Chỉ sử dụng container thử nghiệm, không dừng service đang phục vụ người dùng để làm bài tập.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt dừng **có kiểm soát** với việc bị kết thúc cưỡng bức, giải thích vai trò của `SIGTERM` và `SIGKILL`.
2. Xác định ảnh hưởng của `docker stop`, `--stop-timeout`, `--stop-signal`, `STOPSIGNAL` và hai cấu hình tương ứng trong Compose.
3. Hiểu vì sao tiến trình **PID 1**, dạng `ENTRYPOINT` và việc chuyển tiếp tín hiệu quyết định khả năng shutdown.
4. Thiết kế danh sách việc cần làm khi dừng web server, worker hoặc tác vụ ghi dữ liệu, trong một **ngân sách thời gian hữu hạn**.
5. Quan sát trạng thái, mã thoát và log để phân biệt ứng dụng kết thúc chủ động với container bị kill do vượt thời gian chờ.

## 2. Điều gì xảy ra khi gọi docker stop?

Trong tình huống thông thường, Docker không lập tức hủy một container đang chạy. Lệnh `docker stop` kích hoạt quá trình dừng theo thứ tự:

```mermaid
sequenceDiagram
    participant O as Người vận hành / Compose
    participant E as Docker Engine
    participant P as PID 1 của container
    O->>E: docker stop CONTAINER
    E->>P: Gửi tín hiệu dừng đã cấu hình
    Note over E,P: Mặc định trên Linux là SIGTERM
    alt Tiến trình thoát trước hạn
        P->>P: Drain, hoàn tất công việc, cleanup
        P-->>E: Thoát (exit code)
        E-->>O: Lệnh stop hoàn tất
    else Hết thời gian chờ
        E->>P: Cưỡng bức dừng bằng SIGKILL
        Note over P: Không chạy thêm cleanup handler
        E-->>O: Container đã dừng
    end
```

Luồng này mô tả một lần dừng container Linux tiêu chuẩn. Docker gửi **tín hiệu dừng đã cấu hình cho tiến trình chính (PID 1 trong PID namespace của container)**. Nếu tiến trình chính vẫn còn sống sau thời gian chờ, Docker buộc dừng các tiến trình thuộc container. Những bước Docker làm với cgroups, shim và kernel là cơ chế triển khai; ứng dụng chỉ nên dựa trên hợp đồng về **tín hiệu**, **thời hạn**, và **thoát tiến trình**.

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **Stop signal** | Tín hiệu thông báo ứng dụng nên bắt đầu kết thúc, mặc định thường là `SIGTERM` với Linux container |
| **Grace period / stop timeout** | Khoảng Docker chờ sau khi gửi tín hiệu dừng trước khi cưỡng bức kết thúc |
| `SIGTERM` | Tín hiệu Linux có thể được ứng dụng bắt và xử lý để thoát có kiểm soát |
| `SIGKILL` | Tín hiệu buộc tiến trình kết thúc; ứng dụng **không thể bắt, bỏ qua hay trì hoãn** để chạy cleanup |
| **Exit code** | Giá trị kết thúc tiến trình chính; hữu ích để phân tích nguyên nhân, nhưng phải đọc cùng log và ngữ cảnh |

Trên Linux, thời gian chờ mặc định của `docker stop` thường là **10 giây** nếu không có cấu hình ghi đè; Docker tài liệu hóa mặc định **30 giây** cho Windows container. Khi timeout kết thúc, ứng dụng không còn thời gian để ghi nốt dữ liệu trong bộ nhớ, đóng giao dịch hay xác nhận message của hàng đợi.

### 2.1. Đừng nhầm những lệnh có vẻ giống nhau

| Lệnh | Thao tác | Có khoảng chờ graceful? |
| --- | --- | --- |
| `docker stop CONTAINER` | Yêu cầu container dừng theo stop signal và stop timeout | **Có** |
| `docker restart CONTAINER` | Dừng rồi khởi động lại chính container đó | **Có** ở bước dừng |
| `docker kill CONTAINER` | Mặc định gửi `SIGKILL` cho container | **Không** có quá trình chờ của `docker stop` |
| `docker kill --signal=SIGTERM CONTAINER` | Gửi một tín hiệu `SIGTERM` | **Chỉ gửi tín hiệu**; không tự triển khai cùng cơ chế deadline/kill của `docker stop` |
| `docker rm -f CONTAINER` | Buộc dừng nếu đang chạy rồi xóa container | Không nên dùng khi cần shutdown có kiểm soát |
| `docker pause CONTAINER` | Đóng băng việc thực thi tiến trình | **Không phải stop** và không giải phóng tiến trình |

Một ứng dụng kết thúc quá chậm có thể vẫn bị kill khi operator dùng lệnh phù hợp như `docker stop`: tín hiệu dừng chỉ mở **cơ hội** cleanup, không bảo đảm cleanup sẽ được hoàn tất.

## 3. Đặt giới hạn thời gian dừng

### 3.1. Đặt timeout cho một lần dừng

```bash
docker stop --timeout 30 my-container
```

Lệnh yêu cầu Docker dành tối đa khoảng **30 giây** chờ tiến trình kết thúc sau tín hiệu dừng. Cú pháp hiện hành là `--timeout` hoặc `-t`; tên cũ `--time` đã bị đánh dấu không nên dùng từ Docker 28.0, dù vẫn được giữ để tương thích với lệnh cũ. Cách dùng ngắn thông dụng:

```bash
docker stop -t 30 my-container
```

`-t 30` **không bắt ứng dụng chờ đủ 30 giây**. Nếu ứng dụng hoàn tất sau 2 giây, container có thể dừng sau khoảng 2 giây. Timeout là **giới hạn tối đa cho thời gian xử lý graceful**, không phải thời gian nghỉ cố định.

Trên Linux, cấu hình `docker stop -t -1` cho phép chờ vô hạn. Cách này chỉ thích hợp khi người vận hành có chủ đích và cơ chế giám sát độc lập; trên production, một tiến trình bị kẹt có thể khiến dừng/deploy treo vô hạn. `-t 0` khiến thời gian chờ rất ngắn, dễ làm ứng dụng bị cưỡng bức kết thúc.

### 3.2. Đặt stop timeout khi tạo container

Docker CLI hỗ trợ đặt thời gian chờ mặc định riêng cho container:

```bash
docker run -d --name report-worker --stop-timeout 30 \
  busybox:1.36 sh -c 'while :; do sleep 60; done'
```

Khi container được dừng mà không chỉ định thời gian khác, Docker có thể sử dụng `--stop-timeout 30`. Lệnh `docker stop -t 5 report-worker` cho phép chỉ định **giới hạn cho riêng lần dừng đó**, khác với cấu hình đã đặt lúc tạo.

Xem cấu hình đã lưu:

```bash
docker inspect --format '{{.HostConfig.StopTimeout}}' report-worker
docker inspect --format '{{.Config.StopSignal}}' report-worker
```

Một số trường có thể hiển thị `<nil>` hoặc giá trị rỗng khi sử dụng mặc định, tùy phiên bản và cấu hình. Cấu hình có timeout dài **không giúp được gì** nếu ứng dụng bỏ qua tín hiệu dừng hoặc không thực hiện cleanup.

Ví dụ kiểm tra dùng `report-worker` chỉ nhằm minh họa cờ timeout. Nếu đã tạo container này, dọn bằng:

```bash
docker stop -t 30 report-worker
docker rm report-worker
```

### 3.3. Cấu hình stop signal

Mặc định Linux thường dùng `SIGTERM`, nhưng một số ứng dụng có giao ước tín hiệu riêng. Docker cho phép khai báo trong Dockerfile:

```dockerfile
FROM alpine:3.21
STOPSIGNAL SIGTERM
CMD ["sh", "-c", "exec sleep 3600"]
```

Hoặc ghi đè tại lúc tạo container:

```bash
docker run --stop-signal SIGINT --stop-timeout 20 IMAGE
```

Trong trường hợp đó Docker gửi `SIGINT` thay cho `SIGTERM`. **Chỉ đổi stop signal khi ứng dụng thực sự được thiết kế xử lý tín hiệu đó.** `STOPSIGNAL` là metadata trong image, còn `--stop-signal` là lựa chọn của container khi chạy.

Một lưu ý kỹ thuật: `SIGTERM` hoặc `SIGINT` là tín hiệu có thể bị PID 1 bỏ qua theo hành vi của tiến trình; `SIGKILL` không có handler. Ví dụ Dockerfile dùng `exec sleep` chỉ để minh họa tín hiệu trực tiếp đến tiến trình; `sleep` không có logic cleanup ứng dụng.

### 3.4. Cấu hình với Docker Compose

Trong `compose.yaml`, đặt trên từng service:

```yaml
services:
  api:
    image: example/api:1.0.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
    ports:
      - "8080:8080"
```

Đây là **đoạn cấu hình minh họa**: image `example/api:1.0.0` cần được thay bằng image ứng dụng thực. Thuộc tính `stop_signal` chỉ tín hiệu dừng, còn `stop_grace_period` là khoảng chờ trước khi buộc dừng. Compose mặc định chờ khoảng **10 giây** khi không khai báo `stop_grace_period` theo quy tắc của Compose.

Các lệnh `docker compose stop`, `docker compose down` và thao tác thay thế container khi `docker compose up` có thể đi qua quá trình dừng service; xem cấu hình và tùy chọn timeout của lệnh Compose đang dùng. Ví dụ `docker compose stop -t 30` yêu cầu timeout **cho thao tác dừng đó**.

Khi cần tránh gián đoạn request, chỉ tăng `stop_grace_period` **chưa đủ**: ứng dụng phải ngừng nhận request mới, service discovery/load balancer phải ngừng chuyển traffic sang instance đang thoát và còn đủ instance khác phục vụ người dùng.

## 4. Vì sao PID 1 và ENTRYPOINT quyết định khả năng nhận tín hiệu?

Docker chủ yếu thông báo dừng cho **tiến trình chính** của container (PID 1 trong PID namespace). Nếu PID 1 không chuyển tiếp tín hiệu cho tiến trình ứng dụng, việc dừng có kiểm soát có thể thất bại dù code ứng dụng có handler đúng.

### 4.1. Shell form và exec form của Dockerfile

**Dạng shell form**:

```dockerfile
CMD python app.py
```

Trong Linux container, shell form thường được chạy thông qua `/bin/sh -c`. Shell có thể trở thành PID 1 và tiến trình Python là con. Nếu shell không chuyển tiếp tín hiệu như kỳ vọng, Python không nhận được SIGTERM trực tiếp và Docker sẽ dùng SIGKILL khi hết timeout.

**Dạng exec form**:

```dockerfile
CMD ["python", "-u", "app.py"]
```

Đây là JSON array được Docker chạy trực tiếp; nếu không có wrapper khác, Python là PID 1 và có thể nhận tín hiệu dừng. Với `ENTRYPOINT` cũng nên dùng exec form:

```dockerfile
ENTRYPOINT ["python", "-u", "app.py"]
```

Nếu cần dùng script `entrypoint.sh` để chuẩn bị môi trường, script có thể kết thúc bằng:

```sh
#!/bin/sh
set -eu
# Chuẩn bị cấu hình, kiểm tra điều kiện khởi động...
exec "$@"
```

`exec "$@"` **thay thế shell** bằng tiến trình ứng dụng, giúp tín hiệu được gửi trực tiếp cho ứng dụng. Nếu script còn phải làm cleanup riêng, cần thiết kế handler, chuyển tiếp tín hiệu và đợi tiến trình con rõ ràng; một script chỉ gọi `python app.py` mà không `exec` dễ khiến tín hiệu bị xử lý ở sai tiến trình.

### 4.2. PID 1 có hành vi đặc biệt

Trên Linux, PID 1 trong PID namespace có quy tắc xử lý tín hiệu đặc biệt: một số tín hiệu có hành vi mặc định kết thúc tiến trình có thể bị bỏ qua khi không có handler được cài đặt. Vì vậy **đừng giả định** một ứng dụng không đăng ký handler sẽ luôn thoát đúng cách khi nhận SIGTERM nếu chạy như PID 1.

Khi một ứng dụng tạo nhiều tiến trình con, PID 1 cũng cần quản lý và thu gom tiến trình đã kết thúc để tránh zombie. Docker có lựa chọn `--init` để chèn một init process nhỏ làm PID 1, hỗ trợ chuyển tiếp tín hiệu và dọn tiến trình con:

```bash
docker run --init IMAGE
```

`--init` có ích với một số ứng dụng nhiều process, nhưng **không thay thế handler shutdown** của ứng dụng: nếu ứng dụng cần hoàn tất giao dịch hoặc checkpoint, nó vẫn phải tự thực hiện khi nhận tín hiệu.

## 5. Cần làm gì trước khi ứng dụng thoát?

Khi có tín hiệu dừng, ứng dụng nên **chuyển từ trạng thái nhận việc mới sang trạng thái hoàn thành việc cũ**, và có thời hạn rõ ràng cho từng hoạt động.

```mermaid
flowchart TD
    A["Nhận stop signal"] --> B["Đánh dấu đang shutdown"]
    B --> C["Ngừng nhận request/job mới"]
    C --> D["Cho request/job đang chạy cơ hội hoàn tất"]
    D --> E["Commit/rollback, checkpoint, ack đúng thứ tự"]
    E --> F["Flush dữ liệu cần thiết, đóng kết nối và tài nguyên"]
    F --> G["Thoát tiến trình, trả exit code"]
    D --> H{"Sắp hết deadline?"}
    H -->|Có| I["Hủy việc an toàn, ghi trạng thái để retry"]
    I --> E
    H -->|Chưa| D
```

| Loại công việc | Hành động shutdown phù hợp | Nếu bỏ qua |
| --- | --- | --- |
| HTTP/API server | Ngừng tiếp nhận kết nối mới; cho request đang xử lý hoàn tất trong giới hạn; đóng listener | Request bị cắt giữa chừng, client nhận timeout hoặc lỗi 5xx |
| Worker nhận job từ queue | Ngừng nhận job mới; hoàn tất job đang làm hoặc đưa về trạng thái có thể retry | Job bị mất, xử lý trùng hoặc queue treo |
| Giao dịch cơ sở dữ liệu | Commit các giao dịch thành công hoặc rollback giao dịch dở dang; đóng connection pool | Lock tồn đọng, ghi dở, dữ liệu không nhất quán ở cấp ứng dụng |
| Ghi file/volume | Flush buffer, đảm bảo atomic write và đồng bộ xuống đĩa khi yêu cầu độ bền cao | File hỏng, dữ liệu chỉ ở bộ đệm bị mất |
| Kết nối ngoài | Hủy/đóng stream, socket, session và lease có thể trả lại được | Tài nguyên phía ngoài tiếp tục bị chiếm hoặc timeout chậm |
| Log, tracing, metrics | Flush những hàng đợi xuất dữ liệu quan trọng trong giới hạn | Mất sự kiện cuối, khó điều tra lần triển khai lỗi |
| Khóa phân tán/leader | Chuyển quyền hoặc giải phóng lease đúng giao thức | Nhiều instance cùng nhận trách nhiệm, lỗi đồng bộ |

**Nguyên tắc dữ liệu:** Nếu ứng dụng xử lý message từ queue, chỉ xác nhận thành công (**ack**) **sau khi** hiệu ứng nghiệp vụ đã được ghi bền vững. Nếu job đang làm dở khi deadline tới, để message có thể được giao lại hoặc nộp lại tùy queue. Thiết kế handler **idempotent** (lặp lại an toàn) và dùng khóa định danh tránh chạy trùng hiệu ứng nghiệp vụ.

**Nguyên tắc về dọn tài nguyên:** Việc Docker đóng container, gỡ mount và xóa network namespace là trách nhiệm của Engine/kernel. Ứng dụng nên ưu tiên đóng file/socket/giao dịch do **chính ứng dụng quản lý**, không cần cố gỡ mount của Docker bằng lệnh trong handler.

### 5.1. Đặt ngân sách thời gian rõ ràng

Giả sử tổ chức cho phép dừng container trong **30 giây**. Đừng để mỗi bước cleanup chờ tối đa 30 giây; tổng các bước sẽ vượt timeout. Có thể phân bổ ví dụ:

| Pha | Ngân sách mẫu |
| --- | ---: |
| Chặn nhận việc mới và báo đang dừng | 2 giây |
| Cho request/job đang chạy hoàn tất | 18 giây |
| Rollback/checkpoint, flush, đóng kết nối | 6 giây |
| Dự phòng độ trễ runtime và I/O | 4 giây |
| **Tổng** | **30 giây** |

Đây chỉ là **ví dụ phân bổ**, không phải giá trị chuẩn cho mọi hệ thống. Hãy đo thời gian xử lý thực tế, tail latency, thời gian timeout của dependency và yêu cầu vận hành để chọn `stop_grace_period`. Nếu tác vụ có thể chạy hàng giờ, không thể giải quyết chỉ bằng cách tăng Docker stop timeout: cần checkpoint, resume và cơ chế giao việc có thể tiếp tục sau khi container bị thay thế.

Trong code, nên ghi nhận một **deadline chung** khi nhận tín hiệu dừng, sau đó truyền thời gian còn lại vào timeout của từng dependency. Việc timeout ở chính ứng dụng trước vài giây so với Docker là cần thiết để kịp flush log và trả mã thoát.

## 6. Thực hành quan sát graceful shutdown

Ví dụ dưới đây có thể chạy trên terminal **Bash** của Linux/macOS hoặc trong Linux shell. Nó dùng BusyBox và chỉ ghi log; không đụng tới dữ liệu thật.

### 6.1. Trường hợp cleanup hoàn tất trước hạn

Tạo một shell làm PID 1, khai báo handler cho SIGTERM và giả lập dọn dẹp trong 3 giây:

```bash
docker run -d --name graceful-demo --stop-timeout 8 \
  busybox:1.36 sh -c 'trap "echo SIGTERM_received; sleep 3; echo cleanup_completed; exit 0" TERM; while :; do sleep 1 & wait $!; done'
```

Lệnh `sleep 1 & wait $!` khiến shell đợi tiến trình ngủ ở nền; khi có SIGTERM, lệnh `wait` có thể bị ngắt để shell xử lý trap. Vòng lặp này chỉ phục vụ bài demo; trong ứng dụng production phải dùng cơ chế shutdown của ngôn ngữ/framework đang chạy.

Quan sát trạng thái trước khi dừng:

```bash
docker ps --filter name=graceful-demo
docker inspect --format 'status={{.State.Status}} pid={{.State.Pid}} timeout={{.HostConfig.StopTimeout}}' graceful-demo
```

Dừng và xem kết quả:

```bash
docker stop -t 8 graceful-demo
docker logs graceful-demo
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' graceful-demo
docker rm graceful-demo
```

Nếu hoạt động bình thường, log có thể chứa:

```text
SIGTERM_received
cleanup_completed
```

Và trạng thái cuối cùng là `exited` với `exit=0`. Điểm cần hiểu: Docker **không** cần chờ hết 8 giây; tiến trình hoàn thành cleanup và tự thoát sau khoảng 3 giây.

### 6.2. Trường hợp cleanup vượt quá thời gian chờ

Thử một biến thể cố ý dọn dẹp chậm, vẫn trên container thử nghiệm:

```bash
docker run -d --name timeout-demo --stop-timeout 2 \
  busybox:1.36 sh -c 'trap "echo begin_cleanup; sleep 6; echo cleanup_completed; exit 0" TERM; while :; do sleep 1 & wait $!; done'
docker stop -t 2 timeout-demo
docker logs timeout-demo
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' timeout-demo
docker rm timeout-demo
```

Thường chỉ thấy `begin_cleanup` mà không thấy `cleanup_completed`, vì quá hạn 2 giây và Docker buộc dừng container. Exit code thường là `137` (tương ứng tiến trình bị SIGKILL), nhưng **không suy ra container bị hết RAM chỉ vì có mã 137**. Cần kiểm tra thêm `.State.OOMKilled`, log Engine và sự kiện khác để phân biệt timeout, OOM hoặc kill thủ công.

**Lưu ý khi tự chạy:** Kết quả và thời gian có thể khác đôi chút theo scheduler, phiên bản Docker và shell BusyBox. Đừng lấy thời gian thực đo ở container giả lập làm SLO shutdown của ứng dụng production.

### 6.3. Quan sát sự kiện dừng

Trong một terminal khác, **trước khi** gọi `docker stop`, chạy:

```bash
docker events --filter type=container --filter container=graceful-demo
```

Khi lệnh dừng được thực hiện, Docker phát các sự kiện liên quan tới container. Có thể đọc thêm `docker inspect` (trạng thái, mã thoát) và `docker logs` (log ứng dụng) để ghép diễn biến. Dùng `Ctrl+C` để kết thúc theo dõi. Nếu đã xóa container thử nghiệm ở mục 6.1, hãy tạo lại nó trước khi thực hành với events.

## 7. Mẫu xử lý SIGTERM ở cấp ứng dụng

Đây là ví dụ Python đơn giản để minh họa cách tiếp nhận SIGTERM, **ngừng sinh công việc mới**, hoàn tất nhiệm vụ ngắn và dọn tài nguyên. Chương trình chỉ chạy với Python 3 trong container Linux. Đặt nội dung vào `app.py` trong bài tập của bạn:

```python
import signal
import time

stopping = False


def request_shutdown(signum, frame):
    global stopping
    stopping = True
    print(f"received signal {signum}", flush=True)


signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

print("worker started", flush=True)

try:
    while not stopping:
        # Giả lập xử lý một đơn vị việc nhỏ có thời gian giới hạn.
        time.sleep(0.2)

    print("stop accepting new jobs", flush=True)
    # Trong hệ thực: đợi job hiện hành, commit/rollback, flush,
    # đóng connection; từng việc phải có deadline riêng.
    time.sleep(1)
    print("cleanup completed", flush=True)
finally:
    print("worker exited", flush=True)
```

Với Dockerfile ở cùng thư mục:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py .
CMD ["python", "-u", "app.py"]
```

Ví dụ chạy trong **môi trường học tập**:

```bash
docker build -t graceful-python-demo:local .
docker run -d --name graceful-python --stop-timeout 10 graceful-python-demo:local
docker stop graceful-python
docker logs graceful-python
docker inspect --format 'exit={{.State.ExitCode}}' graceful-python
docker rm graceful-python
```

Với vòng lặp demo đơn giản, handler chỉ đổi cờ `stopping` rồi trả về; vòng lặp chính mới chạy cleanup. Cách này tránh thực hiện tác vụ I/O phức tạp ngay trong signal handler. Với web framework, message consumer hoặc process manager thật, cần dùng **API shutdown chính thức** của framework để dừng listener, chờ request hoặc đóng worker pool.

**Bẫy thường gặp:** Một handler chỉ gọi `print("Stopping")` nhưng không yêu cầu vòng lặp chính thoát, không đóng listener hoặc không kiểm soát công việc nền sẽ khiến ứng dụng vẫn chạy và bị SIGKILL khi timeout hết.

## 8. Liên hệ đến triển khai nhiều instance và dữ liệu bền vững

Trong một lần cập nhật dịch vụ bằng Compose hoặc công cụ điều phối, việc dừng tiến trình không đồng nghĩa hệ thống đã dừng chuyển lưu lượng:

1. **Ngừng nhận việc mới:** Đánh dấu instance đang shutdown; loại nó ra khỏi đường phân phối request/job theo cơ chế load balancer, service discovery hoặc queue.
2. **Drain việc hiện hữu:** Đợi những request còn xử lý hoặc job đã lấy khỏi queue, có giới hạn tổng thời gian.
3. **Ghi trạng thái đủ để retry:** Các hoạt động quá lâu cần checkpoint, idempotency key và cơ chế giao lại; tránh ack sớm trước khi commit.
4. **Kết thúc và thay thế:** Ứng dụng thoát, Docker báo trạng thái; instance mới được kiểm tra khả năng phục vụ qua cơ chế health/readiness phù hợp.

Một Docker healthcheck báo `healthy` chỉ đo phép thử cấu hình, không mặc nhiên đưa container ra khỏi load balancer khi đang shutdown. Docker Engine độc lập cũng không tự bảo đảm zero-downtime rolling update chỉ nhờ `--stop-timeout`. Muốn giảm gián đoạn cần thiết kế quy trình chuyển traffic, số lượng replica và chiến lược cập nhật tương ứng.

Khi ứng dụng dùng **named volume** hoặc **bind mount**, dữ liệu trên storage có thể tồn tại sau khi container bị xóa. Tuy nhiên, điều đó không thay thế việc commit transaction, flush buffer hoặc ghi file theo phương thức atomic. Một container bị kill giữa lúc cập nhật file vẫn có thể để lại dữ liệu chưa hoàn chỉnh trên storage bền vững.

Đối với ứng dụng có job dài, cấu trúc dữ liệu bền vững và hàng đợi nên hỗ trợ **at-least-once delivery** hoặc quy tắc khôi phục phù hợp. Sau restart, ứng dụng phải biết job nào chưa xác nhận, thao tác nào có thể thực hiện lại và làm thế nào tránh tác động nghiệp vụ lặp.

## 9. Chẩn đoán khi container không dừng sạch

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh và khắc phục |
| --- | --- | --- |
| `docker stop` chờ hết timeout rồi mới dừng | PID 1 không xử lý tín hiệu; cleanup quá lâu; có tiến trình/lock bị kẹt | Xem `docker logs`, `docker inspect`, entrypoint và thời gian cleanup; bổ sung handler/deadline |
| Ứng dụng không ghi log `SIGTERM received` | Shell wrapper nuốt tín hiệu; handler chưa đăng ký; tín hiệu đến PID 1 khác | Kiểm tra `ENTRYPOINT`/`CMD`, `docker top`; dùng exec form, `exec "$@"` hoặc init phù hợp |
| Có log bắt đầu cleanup nhưng thiếu log kết thúc | Cleanup vượt timeout hoặc deadlock | Đo các pha drain/commit/flush, đặt timeout cho dependency, tăng stop timeout trong giới hạn hợp lý |
| Thấy `exit=137` | Có thể do SIGKILL sau timeout, OOM hoặc kill thủ công | Kiểm tra `.State.OOMKilled`, sự kiện Docker, log và lịch sử lệnh |
| `running` vẫn nhận request khi sắp dừng | Không có cơ chế drain/mark readiness | Thêm trạng thái shutdown, ngừng accept job mới và phối hợp load balancer |
| Worker xử lý lại job sau restart | Job chưa ack hoặc chưa checkpoint | Thiết kế idempotency, ghi kết quả trước ack, chuẩn bị retry |
| Dừng xong nhưng file bị hỏng | Ghi file không atomic, buffer chưa flush, storage không bảo đảm durability | Ghi file tạm rồi rename atomic khi phù hợp, flush/fsync theo yêu cầu |
| Cấu hình `stop_grace_period` dài mà stop vẫn rất nhanh | Ứng dụng tự thoát trước hạn | Đây là bình thường: timeout là **giới hạn tối đa**, không phải delay bắt buộc |
| Lệnh `docker rm -f` làm mất log cleanup | Container bị buộc dừng và xóa ngay | Dùng quy trình `stop` có hạn và thu log trước khi xóa nếu cần điều tra |

Một quy trình điều tra gọn cho container **còn tồn tại**:

```bash
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' CONTAINER
docker inspect --format 'signal={{.Config.StopSignal}} timeout={{.HostConfig.StopTimeout}}' CONTAINER
docker inspect --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' CONTAINER
docker logs --tail 100 CONTAINER
```

Có thể bổ sung `docker top CONTAINER` lúc nó còn đang chạy để xem tiến trình chính và các process con. Khi phân tích sự cố, cần quan sát **trước và trong lúc dừng**, vì sau khi tiến trình đã bị kill nhiều thông tin động không còn.

## 10. Câu hỏi tự kiểm tra và bài tập

1. Vì sao `docker stop -t 30` không bắt buộc container phải dừng sau đúng 30 giây? Khi nào Docker gửi SIGKILL?
2. Đâu là khác biệt thực tế giữa `docker stop`, `docker kill` và `docker kill --signal SIGTERM`?
3. Vì sao image dùng shell form `CMD python app.py` có thể không chuyển tiếp SIGTERM đến ứng dụng, dù Python đã đăng ký signal handler?
4. Với worker hàng đợi, vì sao cần commit dữ liệu trước khi ack message? Điều gì xảy ra khi deadline tới mà job vẫn chưa xong?
5. Hãy đề xuất ngân sách dừng 30 giây cho API server có các pha ngừng accept, drain request, đóng database pool và flush telemetry.
6. Khi thấy `exit=137`, tại sao không thể kết luận ngay là OOM? Cần thêm những bằng chứng gì?
7. Trong Compose, phân biệt `stop_signal` và `stop_grace_period`. Nếu ứng dụng không bắt tín hiệu, tăng thời gian chờ có giải quyết tận gốc không?
8. Khi nào cần checkpoint cho job dài thay vì tăng Docker stop timeout lên hàng phút hoặc hàng giờ?

**Bài tập thực hành:** Chạy lần lượt hai ví dụ `graceful-demo` và `timeout-demo` ở mục 6, ghi `docker logs` và `.State.ExitCode` sau khi dừng. Giải thích vì sao ví dụ thứ nhất hoàn tất cleanup, còn ví dụ thứ hai có thể bị kill trước khi in dòng cuối. Sau đó thay `--stop-timeout 2` thành `--stop-timeout 8` trong ví dụ thứ hai và dự đoán sự khác biệt **trước khi chạy**.

## Tài liệu tham khảo

- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): tín hiệu mặc định, thời gian chờ, `--time`/`-t` và dừng cưỡng bức khi quá hạn.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--stop-signal`, `--stop-timeout` và `--init`.
- [Dockerfile reference — STOPSIGNAL, ENTRYPOINT, CMD](https://docs.docker.com/reference/dockerfile/): tín hiệu dừng của image, exec form và shell form.
- [Docker Compose — Container specification / stop_grace_period](https://docs.docker.com/reference/compose-file/container-spec/#stop_grace_period): thời gian cho service hoàn tất shutdown.
- [Docker Compose — Container specification / stop_signal](https://docs.docker.com/reference/compose-file/container-spec/#stop_signal): tín hiệu Compose gửi khi dừng container.
- [Docker CLI — docker container kill](https://docs.docker.com/reference/cli/docker/container/kill/): khác biệt giữa gửi một tín hiệu và dừng có timeout.
- [Docker Docs — Multi-process containers](https://docs.docker.com/engine/containers/multi-service_container/): chuyển tiếp tín hiệu, init process và xử lý tiến trình con.
