# Truyền đối số và chuyển tiếp tín hiệu qua entrypoint script

Một container thường cần thực hiện một số bước chuẩn bị trước khi chạy ứng dụng: tạo thư mục dữ liệu, kiểm tra cấu hình, thiết lập quyền hoặc sinh file cấu hình từ biến môi trường. Docker cho phép đóng gói các bước này trong một entrypoint script. Tuy nhiên, script phải nhận đúng các đối số do `CMD` hoặc `docker run` truyền vào và chuyển quyền điều khiển cho tiến trình ứng dụng đúng cách. Nếu script giữ vai trò tiến trình cha mà không chuyển tiếp tín hiệu, lệnh dừng container có thể không đến được ứng dụng.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học xây dựng image, cấu hình khởi chạy và quản lý vòng đời tiến trình trong container. Chủ đề này kết nối cách Docker ghép `ENTRYPOINT` với `CMD`, cách shell xử lý tham số và cách kernel gửi tín hiệu đến tiến trình chính, để container có thể khởi động linh hoạt và dừng có kiểm soát.

## 1. Vai trò của ENTRYPOINT và CMD

`ENTRYPOINT` xác định chương trình chính được chạy khi container khởi động. `CMD` cung cấp lệnh mặc định hoặc các đối số mặc định cho `ENTRYPOINT`. Hai chỉ thị thường được dùng cùng nhau:

```dockerfile
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["/app/server", "--port", "8080"]
```

Khi chạy image không có đối số bổ sung:

```bash
docker run my-app:1.0
```

Docker khởi chạy entrypoint với các đối số từ `CMD`, tương đương về mặt ý tưởng với:

```text
/usr/local/bin/docker-entrypoint.sh /app/server --port 8080
```

Nếu người dùng truyền command sau tên image:

```bash
docker run my-app:1.0 /app/server --port 9090
```

các đối số mặc định trong `CMD` được thay bằng phần command-line mới. Với `ENTRYPOINT` ở exec form, phần command-line đó được nối vào sau `ENTRYPOINT`:

```text
/usr/local/bin/docker-entrypoint.sh /app/server --port 9090
```

Điều này cho phép giữ một quy trình chuẩn bị chung trong entrypoint nhưng vẫn thay đổi chương trình hoặc tham số khi cần.

### 1.1. Exec form và shell form

Dockerfile hỗ trợ hai cách viết `ENTRYPOINT` và `CMD`:

| Dạng | Ví dụ | Đặc điểm |
|---|---|---|
| Exec form | `ENTRYPOINT ["/app/server"]` | Chạy executable trực tiếp, không tự thêm shell |
| Shell form | `ENTRYPOINT /app/server` | Chạy thông qua shell mặc định, thường là `/bin/sh -c` trên Linux |

Với entrypoint cần nhận tham số và xử lý tín hiệu, exec form thường dễ kiểm soát hơn. Shell form có thể khiến shell trở thành tiến trình chính, làm thay đổi cách `CMD` và đối số lúc `docker run` được xử lý.

Khi dùng `ENTRYPOINT` để nhận các đối số mặc định từ `CMD`, nên viết cả hai ở exec form:

```dockerfile
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["/app/server", "--port", "8080"]
```

Nếu `ENTRYPOINT` dùng shell form, Docker chạy nó qua shell và không xử lý `CMD` hoặc command-line override theo cách nối đối số thông thường của exec-form entrypoint. Shell form cũng có thể làm tín hiệu dừng chỉ đến shell, thay vì trực tiếp đến ứng dụng.

### 1.2. Đối số sau tên image thay đổi phần nào?

Khi có exec-form `ENTRYPOINT`:

- `CMD` cung cấp đối số mặc định cho entrypoint.
- Command được truyền sau tên image thay thế phần `CMD` mặc định.
- `--entrypoint` thay thế chương trình entrypoint được khai báo trong image; cách dùng này thường dành cho chẩn đoán hoặc chạy tác vụ đặc biệt.

Ví dụ:

```bash
# Dùng ENTRYPOINT và CMD mặc định
docker run --rm my-app:1.0

# Thay các đối số CMD bằng command mới
docker run --rm my-app:1.0 /app/server --port 9090

# Ghi đè ENTRYPOINT để chạy shell chẩn đoán
docker run --rm -it --entrypoint /bin/sh my-app:1.0 -i
```

Khi ghi đè entrypoint bằng `--entrypoint`, cần tự truyền command hoặc tham số phù hợp cho chương trình mới. Không nên mặc định rằng script chuẩn bị của image vẫn được thực thi.

## 2. EntryPoint script nhận đối số như thế nào?

Một shell script nhận các đối số từ vị trí tham số:

- `$0`: tên hoặc đường dẫn được dùng để gọi script.
- `$1`, `$2`, ...: từng đối số theo vị trí.
- `$#`: số lượng đối số.
- `"$@"`: toàn bộ đối số, giữ nguyên ranh giới từng tham số.
- `"$*"`: các đối số được ghép thành một chuỗi theo quy tắc của shell.

Với entrypoint script, `"$@"` là cách phổ biến để chuyển nguyên vẹn command và các đối số nhận được sang chương trình cuối cùng.

Ví dụ script đơn giản:

```sh
#!/bin/sh
set -eu

echo "Preparing application environment..."
mkdir -p /app/data

if [ "$#" -eq 0 ]; then
  echo "No command was supplied" >&2
  exit 64
fi

exec "$@"
```

Nếu Docker gọi script với:

```text
/app/server --message "hello container" --port 8080
```

thì `"$@"` giữ nguyên bốn phần đối số sau tên executable: `--message`, `hello container`, `--port` và `8080`. Mỗi phần vẫn là một argument riêng, kể cả chuỗi có dấu cách.

### 2.1. Vì sao phải quote `"$@"`?

Trong shell, dùng `$@` không có dấu nháy có thể khiến tham số bị word splitting và pathname expansion. Ví dụ đối số `hello container` có thể bị tách thành hai từ; ký tự `*` có thể được mở rộng thành danh sách tên file trong thư mục hiện tại.

So sánh:

```sh
# Giữ nguyên từng argument
exec "$@"

# Có nguy cơ tách từ và mở rộng wildcard
exec $@
```

Không nên dùng `eval` để ghép command từ chuỗi rồi thực thi. `eval` diễn giải lại dữ liệu như mã shell, có thể làm hỏng cách quote và mở ra rủi ro command injection nếu đối số chứa dữ liệu không tin cậy.

### 2.2. Chuyển tiếp một command mặc định

Một entrypoint có thể nhận command từ `CMD`, hoặc cung cấp command mặc định khi được gọi trực tiếp mà không có đối số:

```sh
#!/bin/sh
set -eu

mkdir -p /app/data

if [ "$#" -eq 0 ]; then
  set -- /app/server --port 8080
fi

exec "$@"
```

`set --` thay danh sách positional parameters bằng command mặc định. Sau đó `exec "$@"` chạy command đó. Nếu Docker đã truyền command từ `CMD` hoặc người dùng đã ghi đè command, nhánh mặc định không chạy và script chuyển tiếp các đối số hiện có.

### 2.3. Thêm tham số mà vẫn giữ command do người dùng truyền

Nếu cần thêm một tùy chọn mặc định, hãy xây dựng danh sách đối số có chủ đích thay vì ghép chuỗi tùy tiện. Ví dụ, script có thể thêm một cờ cấu hình trước command:

```sh
#!/bin/sh
set -eu

if [ "$#" -eq 0 ]; then
  set -- /app/server
fi

exec "$@" --config /app/config.yaml
```

Ví dụ này chỉ phù hợp nếu chương trình nhận tùy chọn `--config` ở cuối command. Nhiều chương trình yêu cầu option xuất hiện trước subcommand hoặc có quy tắc parsing riêng. Hãy thiết kế thứ tự đối số theo hợp đồng CLI của ứng dụng.

Nếu cần thêm đối số ở đầu, có thể dùng một danh sách positional parameters mới:

```sh
set -- /app/server --config /app/config.yaml "$@"
exec "$@"
```

Không áp dụng mẫu này khi `$@` đã chứa chính executable cần chạy, vì nó sẽ lặp lại command. Trước khi sửa danh sách đối số, cần xác định rõ `ENTRYPOINT` đang nhận command hay chỉ nhận các tham số của một executable cố định.

## 3. Mẫu Dockerfile kết hợp entrypoint script

Ví dụ dưới đây dùng Python image để minh họa một server HTTP. Script tạo thư mục dữ liệu và chuyển tiếp command cuối cùng. Ứng dụng được chạy ở foreground để Docker theo dõi đúng vòng đời tiến trình.

### 3.1. File docker-entrypoint.sh

```sh
#!/bin/sh
set -eu

mkdir -p /app/data

if [ "$#" -eq 0 ]; then
  set -- python -m http.server 8080 --bind 0.0.0.0
fi

exec "$@"
```

### 3.2. File Dockerfile

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint
RUN chmod 0755 /usr/local/bin/docker-entrypoint

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/docker-entrypoint"]
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
```

Vì `CMD` đã cung cấp command mặc định, entrypoint nhận các đối số Python khi container khởi động. Nếu không có `CMD`, nhánh mặc định trong script vẫn cung cấp server HTTP.

Build image:

```bash
docker build -t entrypoint-demo:1.0 .
```

Chạy mặc định:

```bash
docker run --rm --name entrypoint-demo -p 8080:8080 entrypoint-demo:1.0
```

Mở `http://localhost:8080` để kiểm tra server. Tiến trình Python trở thành tiến trình mà Docker theo dõi vì shell script đã được thay thế bởi lệnh `exec`.

### 3.3. Ghi đè command và kiểm tra đối số

Có thể thay command mặc định bằng một tác vụ khác:

```bash
docker run --rm entrypoint-demo:1.0 \
  python -c 'import sys; print(repr(sys.argv))' \
  'value with spaces' '*'
```

EntryPoint script nhận command Python cùng hai đối số dữ liệu, rồi `exec "$@"` chuyển chúng nguyên vẹn cho Python. Chuỗi có dấu cách vẫn là một argument; dấu `*` vẫn là ký tự dấu sao, không bị shell script mở rộng thành danh sách file.

## 4. Vì sao `exec` quan trọng với tín hiệu?

Docker quản lý container dựa trên tiến trình chính. Trên Linux, tiến trình đầu tiên trong PID namespace của container thường có PID `1`. Khi người vận hành dừng container, Docker gửi tín hiệu dừng đến tiến trình chính theo cấu hình stop signal. Mặc định là `SIGTERM`; nếu tiến trình không kết thúc trong thời gian chờ, Engine gửi `SIGKILL`.

Nếu entrypoint script chạy ứng dụng như một tiến trình con mà không dùng `exec`, cây tiến trình có thể như sau:

```text
PID 1  /bin/sh /usr/local/bin/docker-entrypoint.sh
  └─ PID 7  /app/server
```

Docker gửi `SIGTERM` đến PID `1`, tức shell script. Shell không tự động chuyển tiếp tín hiệu đến tiến trình con trong mọi trường hợp. Ứng dụng có thể không nhận được yêu cầu dừng, tiếp tục chạy cho đến khi Docker hết thời gian chờ và gửi `SIGKILL`.

Khi script dùng:

```sh
exec "$@"
```

shell được thay thế bằng chương trình ứng dụng. PID không đổi trong thao tác thay thế:

```text
PID 1  /app/server
```

Khi không dùng init process riêng, Docker gửi tín hiệu trực tiếp đến tiến trình ứng dụng. Khi ứng dụng kết thúc, exit status của nó trở thành exit status của tiến trình chính container. Nếu container chạy với `--init`, init process là PID `1` và chuyển tiếp tín hiệu đến tiến trình ứng dụng ở bên dưới.

```mermaid
flowchart TD
    A[Docker stop] --> B[Engine gửi SIGTERM đến PID 1]
    B --> C{Entrypoint dùng exec?}
    C -->|Có| D[Ứng dụng là PID 1]
    D --> E[Ứng dụng nhận SIGTERM]
    E --> F[Ứng dụng dừng có kiểm soát]
    C -->|Không| G[Shell vẫn là PID 1]
    G --> H[Tín hiệu đến shell]
    H --> I[Ứng dụng con có thể không nhận tín hiệu]
    I --> J[Hết grace period: Engine gửi SIGKILL]
```

`exec` không tạo thêm một tiến trình con. Nó thay thế process image của shell bằng executable mới, giữ nguyên PID và các file descriptor còn mở theo quy tắc của hệ điều hành. Đây là lý do entrypoint script thường kết thúc bằng `exec`.

## 5. Xử lý tín hiệu dừng trong ứng dụng

`exec` giúp ứng dụng nhận tín hiệu trực tiếp, nhưng ứng dụng vẫn phải xử lý tín hiệu đúng cách. Với server, khi nhận `SIGTERM`, ứng dụng thường cần:

Trên Linux, PID `1` trong một PID namespace có quy tắc xử lý tín hiệu đặc biệt: kernel không áp dụng hành động mặc định của nhiều tín hiệu có thể bắt đối với PID `1` như với tiến trình thông thường. Vì vậy, ứng dụng chạy trực tiếp ở PID `1` cần cài handler cho tín hiệu dừng mà nó muốn xử lý. `SIGKILL` và `SIGSTOP` vẫn có quy tắc riêng và không thể bị bắt.

1. Ngừng nhận request hoặc công việc mới.
2. Hoàn tất hoặc hủy các công việc đang xử lý theo chính sách.
3. Đóng socket, kết nối cơ sở dữ liệu và tài nguyên đang mở.
4. Ghi log trạng thái dừng nếu cần.
5. Thoát trước khi hết thời gian chờ của Docker.

Ví dụ minh họa một ứng dụng Python xử lý `SIGTERM`:

```python
import signal
import time

stopping = False

def request_shutdown(signum, frame):
    global stopping
    stopping = True

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

print("server started", flush=True)
while not stopping:
    # Thay bằng vòng lặp phục vụ request của ứng dụng.
    time.sleep(1)

print("server shutting down", flush=True)
```

Đây là ví dụ đơn giản về vòng lặp có thể nhận yêu cầu dừng. Ứng dụng web thực tế nên dùng cơ chế graceful shutdown của framework/server đang sử dụng để chờ request đang xử lý và đóng tài nguyên đúng cách.

Có thể cấu hình tín hiệu dừng trong Dockerfile:

```dockerfile
STOPSIGNAL SIGTERM
```

`STOPSIGNAL` xác định tín hiệu mà Docker dùng khi dừng container theo cấu hình image. Nếu ứng dụng yêu cầu tín hiệu khác, cần chọn tín hiệu mà ứng dụng thực sự xử lý và thống nhất với quy trình vận hành.

Thời gian chờ có thể đặt khi dừng container:

```bash
docker stop --timeout 20 entrypoint-demo
```

Nếu ứng dụng không kết thúc trong thời gian chờ, Docker buộc kết thúc bằng `SIGKILL`. `SIGKILL` không thể bị bắt hoặc xử lý trong ứng dụng, vì vậy dữ liệu chưa flush hoặc công việc chưa hoàn tất có thể bị mất.

## 6. Khi entrypoint cần quản lý tiến trình con

Mẫu `exec "$@"` phù hợp khi script chỉ chuẩn bị môi trường rồi chạy một tiến trình chính. Nếu script cần giữ vai trò supervisor và quản lý nhiều tiến trình con, nó phải chịu trách nhiệm chuyển tiếp tín hiệu, chờ tiến trình con và thu hồi trạng thái kết thúc của chúng.

Một shell script tự viết để quản lý nhiều tiến trình dễ mắc các lỗi:

- Chỉ nhận tín hiệu nhưng không gửi tiếp đến child process.
- Gửi tín hiệu đến một PID đã thay đổi hoặc không còn tồn tại.
- Thoát trước khi child process kết thúc.
- Không gọi `wait`, khiến tiến trình con kết thúc nhưng trạng thái chưa được thu hồi.
- Xử lý không đầy đủ nhiều child process hoặc child process tạo thêm tiến trình con.

Nếu ứng dụng chỉ có một tiến trình chính, hãy dùng `exec`. Nếu container cần một init process để chuyển tiếp tín hiệu và thu hồi tiến trình mồ côi/zombie, có thể dùng init nhỏ do Docker cung cấp:

```bash
docker run --init --name app my-app:1.0
```

Tùy chọn `--init` đặt một init process nhỏ làm PID `1`; entrypoint và ứng dụng chạy bên dưới nó. Init chuyển tiếp tín hiệu và thực hiện công việc thu hồi tiến trình con theo chức năng của nó. Trong Docker Compose có thể bật tương tự bằng:

```yaml
services:
  app:
    image: my-app:1.0
    init: true
```

Nếu container thực sự cần quản lý nhiều daemon hoặc nhiều tiến trình có quan hệ phụ thuộc, hãy cân nhắc một process supervisor phù hợp và thiết kế rõ cách dừng từng tiến trình. Không nên dùng một shell script ngắn làm supervisor tổng quát nếu chưa xử lý đầy đủ vòng đời child process.

## 7. Những lỗi phổ biến trong entrypoint script

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Dùng `exec $@` không quote | Đối số có dấu cách bị tách; wildcard có thể được mở rộng | Dùng `exec "$@"` |
| Chạy `"$@"` mà không có `exec` | Shell vẫn giữ PID `1`; tín hiệu có thể không đến ứng dụng | Dùng `exec "$@"` cho tiến trình chính |
| Dùng shell form `ENTRYPOINT script.sh` | Shell wrapper có thể trở thành PID `1`; đối số `CMD` không được ghép như mong muốn | Dùng `ENTRYPOINT ["/path/script.sh"]` |
| Dùng `eval "$*"` | Mất ranh giới đối số và có thể thực thi dữ liệu như mã shell | Truyền đối số bằng `"$@"` |
| Chạy ứng dụng ở background bằng `&` rồi script thoát | Container có thể kết thúc dù child process còn chạy hoặc bị thu dọn | Chạy foreground và `exec`, hoặc dùng supervisor đúng nghĩa |
| Script bỏ qua exit status của ứng dụng | Trạng thái container không phản ánh đúng kết quả của command | Để `exec` thay shell hoặc chủ động trả exit status đã thu được |
| Dừng ứng dụng không có timeout phù hợp | Container có thể bị `SIGKILL` trước khi hoàn tất công việc | Xử lý graceful shutdown và đặt timeout phù hợp |

### 7.1. Phân biệt lỗi command và lỗi truyền đối số

Nếu container thoát ngay khi khởi động, kiểm tra command thực tế mà entrypoint nhận được. Có thể tạm ghi log số lượng và từng đối số:

```sh
printf 'argc=%s\n' "$#" >&2
for arg do
  printf 'arg=<%s>\n' "$arg" >&2
done
```

Không ghi các đối số nhạy cảm như password hoặc token vào log. Sau khi xác định lỗi, bỏ log chẩn đoán không cần thiết.

Kiểm tra cấu hình container:

```bash
docker inspect --format '{{json .Config.Entrypoint}}' entrypoint-demo
docker inspect --format '{{json .Config.Cmd}}' entrypoint-demo
docker inspect --format '{{.State.ExitCode}} {{.State.Error}}' entrypoint-demo
```

Xem log:

```bash
docker logs entrypoint-demo
```

Nếu container kết thúc quá nhanh, dùng `docker ps -a` để tìm container đã dừng. Khi kiểm tra trong môi trường thử nghiệm, có thể tạm thay command để in đối số hoặc mở shell bằng `--entrypoint`.

## 8. Thực hành kiểm tra truyền đối số và tín hiệu

Thực hiện trong một môi trường Docker thử nghiệm với image ví dụ ở phần 3.

### Bước 1: Khởi động command mặc định

```bash
docker run -d --name entrypoint-test -p 8080:8080 entrypoint-demo:1.0
```

Xem command và trạng thái:

```bash
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' entrypoint-test
docker top entrypoint-test
```

Với entrypoint dùng `exec`, tiến trình Python sẽ là tiến trình ứng dụng chính mà Docker theo dõi. Tùy công cụ hiển thị, tên executable và đối số có thể được trình bày theo cách khác nhau.

### Bước 2: Ghi đè command mặc định

```bash
docker run --rm entrypoint-demo:1.0 \
  python -c 'import sys; print(len(sys.argv), repr(sys.argv))' \
  'argument with spaces' 'two'
```

Quan sát output để xác nhận chuỗi có dấu cách vẫn là một argument và command mới đã thay `CMD` mặc định.

### Bước 3: Dừng container và quan sát kết quả

```bash
docker stop --timeout 10 entrypoint-test
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' entrypoint-test
docker logs entrypoint-test
```

Ứng dụng Python HTTP server mặc định có thể kết thúc khi nhận tín hiệu dừng. Với ứng dụng thực tế, hãy kiểm tra log hoặc metric để xác nhận quá trình graceful shutdown đã hoàn tất.

### Bước 4: Dọn môi trường thử nghiệm

```bash
docker rm entrypoint-test
```

Nếu container được chạy với `--rm`, Docker tự xóa đối tượng sau khi tiến trình kết thúc và không cần lệnh `docker rm` riêng.

## 9. Checklist thiết kế entrypoint script

- Dùng exec form cho `ENTRYPOINT` và `CMD` khi muốn Docker ghép đối số rõ ràng.
- Xác định script nhận command hoàn chỉnh hay chỉ nhận tham số cho một executable cố định.
- Dùng `"$@"` để giữ nguyên ranh giới đối số.
- Tránh `eval`, chuỗi command ghép thủ công và shell form nếu không cần shell.
- Thực hiện các bước chuẩn bị trước khi khởi chạy ứng dụng.
- Kết thúc bằng `exec "$@"` khi chỉ có một tiến trình chính.
- Đảm bảo ứng dụng chạy foreground và xử lý tín hiệu dừng phù hợp.
- Dùng `STOPSIGNAL` khi ứng dụng cần tín hiệu khác mặc định.
- Dùng `--init` hoặc supervisor phù hợp khi cần quản lý tiến trình con.
- Kiểm tra cả command mặc định, command override và dữ liệu đối số có dấu cách.
- Kiểm tra graceful shutdown bằng `docker stop` và quan sát exit status/log.

## 10. Ghi nhớ

- `ENTRYPOINT` xác định chương trình chính; `CMD` cung cấp command hoặc đối số mặc định.
- Với exec-form `ENTRYPOINT`, command sau tên image thay phần `CMD` và được nối vào entrypoint.
- `ENTRYPOINT` và `CMD` ở exec form giúp kiểm soát đối số và tín hiệu rõ ràng.
- Trong shell script, `"$@"` giữ nguyên từng đối số; `$@` không quote có thể làm mất ranh giới tham số.
- `exec "$@"` thay thế shell bằng ứng dụng, giữ nguyên PID và để ứng dụng nhận tín hiệu trực tiếp.
- Docker gửi stop signal đến tiến trình chính; mặc định là `SIGTERM`, sau thời gian chờ có thể gửi `SIGKILL`.
- Ứng dụng cần xử lý graceful shutdown; `exec` không tự viết logic dừng thay cho ứng dụng.
- Dùng `--init` hoặc process supervisor khi container cần quản lý tiến trình con.
- Kiểm tra `ENTRYPOINT`, `CMD`, log, tiến trình và exit status để chẩn đoán lỗi khởi chạy.

Khi entrypoint truyền đúng đối số và kết thúc bằng `exec` trong mô hình một tiến trình chính, Docker có thể theo dõi đúng ứng dụng, gửi tín hiệu dừng trực tiếp và nhận exit status phù hợp với vòng đời container.
