# Truyền tín hiệu đến ứng dụng và nguy cơ bị shell trung gian giữ lại

Một container API chạy bình thường nhưng mỗi lần `docker stop` đều mất hết thời gian chờ rồi bị Docker cưỡng bức kết thúc. Log không ghi nhận bất kỳ thông báo shutdown nào, dù ứng dụng đã có mã xử lý `SIGTERM`. Nguyên nhân có thể nằm ở **đường truyền tín hiệu**: Docker gửi tín hiệu đến tiến trình chính của container, nhưng tiến trình đó lại là một shell trung gian và không chuyển tín hiệu đến ứng dụng.

Bài này thuộc chương **Tiến trình và tín hiệu** của Docker, tập trung giải thích cơ chế tín hiệu của Linux container, vai trò của PID 1, sự khác nhau giữa dạng shell và exec trong Dockerfile, cùng cách kiểm tra và sửa tình trạng shell giữ lại tín hiệu. Hiểu đúng cơ chế này giúp ứng dụng đóng kết nối, hoàn tất công việc dở dang và giải phóng tài nguyên khi triển khai qua Docker Engine, Docker Compose hoặc hạ tầng điều phối container.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích Docker gửi tín hiệu đến tiến trình nào khi gọi `docker stop`, `docker kill --signal` và `docker restart`.
- Nhận biết khi nào shell `/bin/sh -c` hoặc script entrypoint đứng giữa Docker và ứng dụng, làm tín hiệu không đến được tiến trình cần xử lý.
- So sánh dạng exec và shell của `CMD`/`ENTRYPOINT`, giải thích vì sao `exec "$@"` thường là lựa chọn phù hợp trong entrypoint script.
- Phân biệt **tiến trình nhận tín hiệu**, **handler xử lý tín hiệu**, **quy trình dừng có trật tự** và **mã thoát** của container.
- Sử dụng `docker top`, `docker inspect`, `docker logs`, `docker stop` và `docker kill` để kiểm chứng một lỗi signal forwarding.
- Xác định vai trò và giới hạn của `--init`, `STOPSIGNAL`, `stop_grace_period` và chính sách restart trong vận hành.

## 1. Tín hiệu được gửi đến đâu trong container?

Trên Linux, **signal** là thông báo do kernel gửi đến một tiến trình để yêu cầu hoặc báo một sự kiện. Một số tín hiệu thường gặp trong vận hành container:

| Tín hiệu | Ý nghĩa thường gặp | Điều cần nhớ |
| --- | --- | --- |
| `SIGTERM` (15) | Yêu cầu tiến trình kết thúc có trật tự | Ứng dụng có thể đăng ký handler để dừng nhận việc mới, đóng kết nối, ghi dữ liệu |
| `SIGINT` (2) | Yêu cầu ngắt, thường gắn với Ctrl+C ở terminal | Có thể được ứng dụng xử lý tương tự hoặc khác `SIGTERM` |
| `SIGHUP` (1) | Theo quy ước có thể yêu cầu reload cấu hình | Không phải ứng dụng nào cũng hỗ trợ reload |
| `SIGQUIT` (3) | Yêu cầu thoát; hành vi chi tiết tùy chương trình | Có thể tạo core dump hoặc được xử lý riêng |
| `SIGKILL` (9) | Kernel kết thúc tiến trình ngay | Không thể bắt, chặn hoặc bỏ qua bằng handler |

Trong Docker Linux container, tiến trình khởi động chính thường có **PID 1 trong PID namespace của container**. Docker Engine chuyển yêu cầu điều khiển đến runtime và gửi tín hiệu dừng đến tiến trình chính này. **Docker không tự tìm tất cả tiến trình con rồi gửi `SIGTERM` lần lượt cho từng ứng dụng.**

Một tiến trình chỉ xử lý được signal nếu signal đến được tiến trình đó và nó có hành vi phù hợp. Có thể phân biệt ba chặng:

1. **Docker → PID 1:** Docker quyết định tín hiệu và gửi đến tiến trình chính.
2. **PID 1 → ứng dụng:** Nếu PID 1 chính là ứng dụng thì tín hiệu đến trực tiếp; nếu PID 1 là wrapper/supervisor thì thành phần đó phải có cơ chế chuyển tiếp phù hợp.
3. **Ứng dụng → shutdown:** Handler của ứng dụng cần ngừng nhận công việc, xử lý dữ liệu đang làm, đóng tài nguyên và kết thúc trong thời gian được phép.

```mermaid
flowchart LR
    D["docker stop"] -->|"SIGTERM"| P{"PID 1 là gì?"}
    P -->|"Ứng dụng"| A["Handler của ứng dụng"]
    P -->|"Shell / wrapper"| S["Shell nhận tín hiệu"]
    S -->|"Có forward"| A
    S -->|"Không forward"| L["Ứng dụng con không biết phải dừng"]
    A --> G["Cleanup và exit"]
    L --> T["Hết thời gian chờ"]
    T --> K["Docker cưỡng bức kết thúc"]
```

### PID 1 có hành vi đặc biệt

Trên Linux, PID 1 của một PID namespace có ngữ nghĩa xử lý tín hiệu khác tiến trình thông thường: với một số tín hiệu có hành động mặc định là kết thúc, PID 1 **không tự kết thúc theo hành vi mặc định nếu không thiết lập handler thích hợp**. Đây là lý do một chương trình hoạt động bình thường khi chạy trong shell ngoài host nhưng có thể không dừng như mong đợi khi trở thành PID 1 trong container.

Cũng vì vậy, **bỏ shell trung gian là bước sửa quan trọng nhưng chưa đủ**: ứng dụng trực tiếp làm PID 1 vẫn cần xử lý tín hiệu đúng cách. Các chương trình hoặc runtime khác nhau có hành vi khác nhau; phải kiểm chứng bằng thử nghiệm dừng thực tế.

## 2. Docker dừng container theo trình tự nào?

Lệnh:

```bash
docker stop --timeout 10 my-app
```

thực hiện quy trình dừng có thời gian chờ:

1. Docker gửi tín hiệu dừng mặc định là `SIGTERM` đến tiến trình chính của container, trừ khi image hoặc tùy chọn chạy quy định tín hiệu khác.
2. Docker đợi tiến trình chính kết thúc trong khoảng thời gian đã đặt.
3. Nếu thời gian chờ hết và container chưa dừng, Docker gửi `SIGKILL` để cưỡng bức kết thúc.
4. Docker ghi nhận trạng thái, exit code và container chuyển thành `exited` (trừ các trường hợp được tự động xóa hoặc khởi động lại theo policy).

Mặc định trên Docker Linux, thời gian chờ thường là **10 giây**; có thể thay đổi bằng `--timeout`/`-t` khi dừng hoặc cấu hình thời gian dừng. Không nên phụ thuộc cứng vào một mặc định khi triển khai môi trường có chính sách riêng.

```mermaid
sequenceDiagram
    participant O as Người vận hành
    participant D as Docker Engine
    participant P as PID 1 trong container
    participant C as Ứng dụng con
    O->>D: docker stop my-app
    D->>P: SIGTERM
    alt PID 1 chuyển tín hiệu đến ứng dụng
        P->>C: SIGTERM (nếu ứng dụng là tiến trình con)
        C->>C: Hoàn tất công việc và đóng kết nối
        C-->>P: Exit
        P-->>D: Exit
    else PID 1 không chuyển tín hiệu
        Note over C: Ứng dụng con có thể tiếp tục chạy
        D->>D: Chờ tới stop timeout
        D->>P: SIGKILL / cưỡng bức kết thúc container
    end
```

Với container mà ứng dụng chính tự làm PID 1, luồng không cần chặng `PID 1 → ứng dụng con`. Mô hình trên minh họa trường hợp có wrapper.

So sánh ba lệnh:

| Lệnh | Hành vi | Có khoảng chờ shutdown như `stop`? |
| --- | --- | --- |
| `docker stop NAME` | Gửi stop signal, chờ, sau đó cưỡng bức nếu cần | **Có** |
| `docker kill NAME` | Mặc định gửi `SIGKILL` đến tiến trình chính | **Không** có giai đoạn chờ `SIGTERM` |
| `docker kill --signal=TERM NAME` | Gửi đúng `SIGTERM` đến tiến trình chính | **Không** tự bổ sung timeout và `SIGKILL` như `stop` |

Có thể gửi thử `SIGHUP` bằng `docker kill --signal=HUP NAME` nếu **ứng dụng hỗ trợ** reload. Tên lệnh `kill` không có nghĩa nó luôn gửi `SIGKILL`: cờ `--signal` cho phép chỉ định tín hiệu khác.

`docker restart` cũng thực hiện bước dừng có thời gian chờ trước khi khởi động container trở lại. Trong Compose, `docker compose stop` và `docker compose down` cần dừng service theo cơ chế tương ứng.

## 3. Vì sao shell trung gian làm mất tín hiệu của ứng dụng?

Xét Dockerfile có dòng:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py .
CMD python -u app.py
```

Dòng `CMD python -u app.py` là **shell form**. Trên Linux, Docker sử dụng shell được cấu hình (thường là `/bin/sh -c`) để thực thi câu lệnh. Kết quả có thể là:

```text
Docker stop
    |
    v
PID 1: /bin/sh -c "python -u app.py"
    |
    +--- PID khác: python -u app.py
```

Docker gửi `SIGTERM` đến shell ở PID 1. Một shell không có handler/logic chuyển tiếp sẽ **không tự động chuyển `SIGTERM` tới mọi tiến trình con** mà nó đã gọi. Ứng dụng Python có thể không nhận được tín hiệu để làm cleanup. Docker tiếp tục chờ, rồi cưỡng bức kết thúc container khi hết thời gian.

Có một sắc thái quan trọng: một số shell có thể **tối ưu hóa lệnh cuối bằng cách tự thay thế tiến trình bằng chương trình được gọi**. Vì thế không nên khẳng định mọi lệnh shell form luôn có hai tiến trình; nhưng hành vi tối ưu phụ thuộc shell và câu lệnh. Khi cần vòng đời và tín hiệu dự đoán được, hãy diễn đạt lệnh khởi động một cách tường minh.

### Shell form và exec form trong Dockerfile

| Cấu hình | Tiến trình đầu vào | Độ rõ ràng của đường signal |
| --- | --- | --- |
| `CMD python -u app.py` | Shell form; thường thông qua `/bin/sh -c` | Có nguy cơ shell đứng giữa |
| `CMD ["python", "-u", "app.py"]` | Docker yêu cầu chạy trực tiếp Python | Tín hiệu đi thẳng đến Python nếu không có wrapper khác |
| `ENTRYPOINT ["./entrypoint.sh"]` | Script với interpreter trong shebang | Shell interpreter có thể là PID 1 |
| `ENTRYPOINT ["sh", "-c", "python -u app.py"]` | Vẫn là shell dù dùng JSON array | Có nguy cơ shell giữ lại tín hiệu |
| `ENTRYPOINT ["./entrypoint.sh"]` với script kết thúc bằng `exec "$@"` | Interpreter được thay bằng tiến trình ứng dụng | Tín hiệu đến ứng dụng trực tiếp |

**Exec form** là cú pháp mảng JSON; điều quan trọng nhất vẫn là **chương trình cuối cùng ở PID 1**. Chỉ dùng dấu ngoặc vuông nhưng gọi `sh -c` không loại được shell trung gian.

Trong Dockerfile, `ENTRYPOINT` và `CMD` còn ảnh hưởng cách ghép chương trình với đối số. Một mẫu rõ ràng là:

```dockerfile
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

hoặc, khi cần script chuẩn bị:

```dockerfile
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
```

Trong trường hợp thứ hai, **script phải chủ động thay thế chính mình bằng chương trình chính**, như ví dụ ở phần sau.

## 4. Vì sao `exec "$@"` giải quyết vấn đề wrapper?

Một script entrypoint thường cần kiểm tra cấu hình, chuẩn bị quyền truy cập tệp hoặc chờ dependency trước khi chạy ứng dụng.

**Mẫu dễ gây lỗi:**

```sh
#!/bin/sh
set -eu

echo "Checking configuration..."
python -u /app/app.py
```

Shell này vẫn là tiến trình bao ngoài của Python. Khi Docker gửi `SIGTERM` đến PID 1, shell không nhất thiết chuyển tín hiệu đó đến Python đang chạy.

**Mẫu khuyến nghị:**

```sh
#!/bin/sh
set -eu

echo "Checking configuration..."
exec "$@"
```

`exec` là builtin của shell: nó **thay thế tiến trình shell hiện tại** bằng chương trình được cung cấp, chứ không tạo một tiến trình con và đứng chờ. `"$@"` truyền nguyên các đối số vào từ Dockerfile, giữ ranh giới giữa các đối số có khoảng trắng.

Nếu `ENTRYPOINT ["/entrypoint.sh"]` và `CMD ["python", "-u", "/app/app.py"]`, câu lệnh `exec "$@"` sẽ chạy trực tiếp Python. Khi ứng dụng đã khởi động, shell không còn đứng giữa Docker và Python; PID 1 lúc đó là tiến trình Python.

```mermaid
flowchart LR
    D["Docker gửi SIGTERM"] --> P["PID 1: python -u app.py"]
    P --> H["Python signal handler"]
    H --> C["Cleanup / exit"]
```

Việc `exec` cũng giúp Docker nhận exit code từ ứng dụng theo cách rõ ràng hơn. Tuy nhiên, **`exec` không tự cài signal handler**; ứng dụng vẫn phải quyết định dừng ra sao khi `SIGTERM` hoặc `SIGINT` đến.

### Khi nào không thể chỉ dùng `exec`?

Nếu entrypoint phải giám sát nhiều tiến trình con đồng thời, script không thể `exec` vào một chương trình rồi tiếp tục quản lý những chương trình còn lại. Khi đó, người viết wrapper phải chủ động:

- Thiết lập `trap` để bắt tín hiệu nhận từ Docker.
- Chuyển đúng tín hiệu cho các tiến trình con thích hợp.
- Gọi `wait` và thu hồi tiến trình con để tránh zombie.
- Thực hiện cleanup và trả exit code phản ánh kết quả cần quan sát.
- Xử lý trường hợp có nhiều tiến trình, con tạo thêm cháu, tiến trình chết bất thường và thời gian chờ.

Viết shell supervisor chuẩn xác khó hơn một dòng `trap 'kill ...'` vì `wait` có thể bị ngắt khi shell nhận signal, trong khi tiến trình con vẫn đang dừng. Với service thông thường, ưu tiên **một tiến trình chính chạy foreground**, hoặc dùng init/supervisor được thiết kế phù hợp.

## 5. Thực hành: cùng một ứng dụng, hai cách khởi chạy

Thí nghiệm dưới đây cố ý tạo **một ứng dụng Python có handler SIGTERM**, sau đó quan sát khác biệt giữa chạy trực tiếp và đi qua shell. Cần Docker Engine hoặc Docker Desktop chạy Linux container và quyền kéo base image `python:3.12-alpine`.

### 5.1. Tạo ứng dụng có xử lý tín hiệu

Tạo thư mục lab chứa ba tệp: `app.py`, `entrypoint.sh` và `Dockerfile`.

File `app.py`:

```python
import signal
import threading

stop_requested = threading.Event()

def handle_stop(signum, _frame):
    print(f"Application received signal {signum}", flush=True)
    stop_requested.set()

signal.signal(signal.SIGTERM, handle_stop)
signal.signal(signal.SIGINT, handle_stop)

print("Application is ready", flush=True)
while not stop_requested.wait(timeout=1):
    print("heartbeat", flush=True)

print("Graceful cleanup finished", flush=True)
```

Ứng dụng mô phỏng một worker chạy liên tục. Khi nhận `SIGTERM`, handler bật cờ dừng; vòng lặp thoát, in thông báo cleanup và chương trình kết thúc thành công. Trong ứng dụng thật, phần cleanup có thể gồm hoàn tất transaction, đóng connection pool, flush log hoặc hủy consumer subscription.

File `entrypoint.sh`:

```sh
#!/bin/sh
set -eu

echo "Starting application via exec"
exec "$@"
```

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine
WORKDIR /app

COPY app.py /app/app.py
COPY --chmod=755 entrypoint.sh /entrypoint.sh

STOPSIGNAL SIGTERM
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python", "-u", "/app/app.py"]
```

Nếu tạo file trên Windows, lưu shell script với xuống dòng **LF** và giữ dòng shebang `#!/bin/sh`. Ví dụ dùng `COPY --chmod` dựa trên cú pháp Dockerfile hiện hành hỗ trợ cùng BuildKit.

Build image:

```bash
docker build -t signals-lab:1 .
```

### 5.2. Trường hợp tốt: script dùng `exec`

Khởi chạy và kiểm tra tiến trình:

```bash
docker run -d --name signal-good signals-lab:1
docker top signal-good
docker logs --tail 5 signal-good
```

Sau đó dừng:

```bash
docker stop --timeout 5 signal-good
docker logs signal-good
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' signal-good
docker rm signal-good
```

Quan sát mong đợi:

- `docker top` thể hiện chương trình Python là tiến trình chính; trên Linux, PID hiển thị bởi `docker top` có thể là PID theo host, không nhất thiết là PID 1 trong namespace.
- Log có `Starting application via exec`, `Application is ready` và khi dừng có `Application received signal 15` cùng `Graceful cleanup finished`.
- Trạng thái cuối là `exited` với exit code dự kiến `0` vì Python hoàn thành shutdown.
- Docker thường không cần chờ hết timeout.

### 5.3. Trường hợp xấu: cố tình để shell giữ lại tín hiệu

Dùng **cùng image** nhưng ghi đè entrypoint để chạy shell làm PID 1 và đặt Python chạy con:

```bash
docker run -d --name signal-shell --entrypoint /bin/sh \
  signals-lab:1 -c 'python -u /app/app.py & wait'

docker top signal-shell
docker logs --tail 5 signal-shell
```

Shell đang chạy lệnh nền `python ... &` rồi `wait`, nên nó phải tồn tại để đợi Python. Cấu trúc tiến trình dự kiến:

```text
PID 1: /bin/sh -c "python -u /app/app.py & wait"
  └── Python: python -u /app/app.py
```

Thử dừng:

```bash
docker stop --timeout 3 signal-shell
docker logs signal-shell
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}}' signal-shell
docker rm signal-shell
```

Trong cấu hình shell thông thường, shell không chuyển `SIGTERM` nhận được từ Docker cho Python đang chờ ở tiến trình con. Log ứng dụng vì thế **có thể không xuất hiện** dòng `Application received signal 15`; Docker phải dùng bước cưỡng bức kết thúc sau timeout. Exit code thường có thể là `137` khi kết thúc bởi `SIGKILL`, nhưng cần dựa trên output thực tế và môi trường đang kiểm tra.

Đây là một thí nghiệm có chủ đích để quan sát rủi ro của wrapper; không nên triển khai biến thể này làm entrypoint production.

### Bài học từ thí nghiệm

Cả hai container dùng cùng mã Python và cùng image. Khác biệt là **tiến trình nào nhận tín hiệu đầu tiên**. Khi wrapper tự biến mất bằng `exec`, Python nhận `SIGTERM` và cleanup. Khi shell giữ PID 1 mà không forward, handler của Python có thể không chạy, dù nó được viết đúng.

Nếu kết quả trên hệ điều hành/shell của bạn khác mô tả, hãy đọc lại `docker top` và `docker inspect` để xác định PID 1/tiến trình thực tế. Một số shell và cách viết lệnh có cơ chế tối ưu hoặc xử lý tín hiệu riêng.

## 6. Phân biệt tín hiệu đến container và đến tiến trình khác

Tín hiệu Docker gửi qua `docker kill --signal` được nhắm tới **tiến trình chính của container**. Trong khi đó, lệnh `kill` thực thi **bên trong container** có thể nhắm đến PID bất kỳ mà tiến trình gọi có quyền gửi tín hiệu.

Ví dụ, khi container `signal-good` đang chạy:

```bash
docker exec signal-good sh -c 'ps -o pid,ppid,args'
```

Nếu công cụ `ps` có trong image, kết quả cho thấy PID và quan hệ cha–con mà tiến trình trong container nhìn thấy. Với base image tối giản, `ps` có thể thiếu hoặc không hỗ trợ đủ tùy chọn; khi đó có thể dùng `docker top signal-good` từ host.

Lệnh sau gửi `SIGTERM` đến PID 1 từ bên trong container Linux, nếu shell được quyền thực hiện:

```bash
docker exec signal-good sh -c 'kill -TERM 1'
```

Thao tác này sẽ khiến ứng dụng đã thiết kế đúng handler dừng container. Không nên dùng lệnh `kill -TERM 1` tùy tiện trong container vận hành; ở đây nó chỉ minh họa rằng PID 1 là điểm nhận tín hiệu.

Một điểm cần lưu ý: **dùng `docker exec` để chạy thêm một tiến trình không biến tiến trình đó thành tiến trình chính**. Nếu PID 1 dừng, container vẫn kết thúc và các tiến trình còn lại không tiếp tục giữ container sống.

### Process group không mặc nhiên được nhận signal

Ứng dụng có thể tạo worker hoặc subprocess. Docker gửi stop signal đến tiến trình chính, không mặc nhiên phát cho toàn bộ process group. Một supervisor có thể cần gửi tín hiệu đến process group hoặc các con liên quan theo mô hình ứng dụng, nhưng hành động này phải có quản lý quyền, thành viên nhóm và cleanup phù hợp. Đừng giả định `kill -TERM PID_1` đồng nghĩa mọi descendant đều nhận `SIGTERM`.

## 7. `--init` có giải quyết vấn đề shell giữ tín hiệu không?

Docker hỗ trợ khởi tạo một **init process nhỏ** bằng `--init`:

```bash
docker run --init -d --name signal-init signals-lab:1
docker top signal-init
docker stop signal-init
docker rm signal-init
```

Khi dùng `--init`, init process làm PID 1, chuyển tín hiệu đến tiến trình con trực tiếp và thu hồi những tiến trình con đã kết thúc. Điều này hữu ích nếu ứng dụng có tạo subprocess hoặc cần cơ chế reaping. Trong Compose có thể cấu hình `init: true`.

Tuy nhiên, **`--init` không tự biết ứng dụng thật nằm ở cháu/chắt của một shell wrapper**. Nếu init chuyển `SIGTERM` cho shell là tiến trình con trực tiếp, shell vẫn có thể không chuyển tiếp đến Python nằm phía dưới. Vì vậy:

- `--init` hữu ích cho signal forwarding và reaping ở lớp init.
- `exec "$@"` trong entrypoint script giúp loại shell wrapper không cần thiết.
- Ứng dụng vẫn phải triển khai graceful shutdown.
- Khi cần quản lý nhiều tiến trình, dùng supervisor phù hợp và kiểm thử việc chuyển tín hiệu tới toàn bộ tiến trình cần dừng.

Không dùng init như một cách che giấu rằng script khởi động hoặc ứng dụng đang sai vòng đời.

## 8. Dockerfile và Compose cấu hình tín hiệu dừng như thế nào?

Có ba nhóm cấu hình thường gặp:

### 8.1. Chọn stop signal

Trong Dockerfile:

```dockerfile
STOPSIGNAL SIGTERM
```

Khi tạo container, có thể chỉ định:

```bash
docker run --stop-signal=SIGTERM --name signal-app signals-lab:1
```

Trong Compose:

```yaml
services:
  app:
    build: .
    image: signals-lab:1
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 15s
    restart: unless-stopped
```

`stop_signal` quy định tín hiệu dừng; `stop_grace_period` tăng thời gian cho ứng dụng hoàn tất cleanup. `init: true` yêu cầu init process; `restart` chỉ áp dụng theo chính sách khởi động lại, **không tự sửa lỗi signal forwarding**.

Nếu một ứng dụng chủ động hỗ trợ tín hiệu dừng khác `SIGTERM`, có thể cấu hình riêng sau khi đã kiểm chứng handler. Thay `STOPSIGNAL` **không có tác dụng** nếu tín hiệu mới vẫn chỉ đến shell trung gian mà shell không forward.

### 8.2. Timeout phải phù hợp workload

Thời gian shutdown cần dựa trên đặc điểm ứng dụng:

- Một web API có thể cần ngừng nhận request mới, chờ request hiện tại và đóng connection pool.
- Worker xử lý message có thể cần dừng nhận message, hoàn tất hoặc trả lại job, xác nhận trạng thái xử lý.
- Database cần cơ chế flush/checkpoint và thời gian kết thúc phù hợp yêu cầu dữ liệu.

Nếu timeout quá ngắn, Docker có thể gửi `SIGKILL` khi ứng dụng vẫn đang cleanup; nếu quá dài, rollout hoặc dừng dịch vụ có thể kéo dài trong lúc ứng dụng treo. Chọn timeout bằng kiểm thử tình huống thực tế, kết hợp giám sát thời gian shutdown và các deadline ở lớp orchestrator.

### 8.3. Restart policy không chữa được việc dừng sai tín hiệu

`restart: unless-stopped`, `restart: always` hoặc `on-failure` có thể khởi động lại container khi tiến trình chính kết thúc theo quy tắc đã cấu hình. Chúng không thay thế việc xử lý `SIGTERM`. Khi rollout, service vẫn cần dừng có trật tự để tránh mất request, mất dữ liệu hoặc làm chậm quá trình thay thế container.

Tương tự, `HEALTHCHECK` chỉ phản ánh tình trạng ứng dụng; container có thể vẫn `running` nhưng đã `unhealthy`. Health check không bảo đảm chương trình nhận hoặc xử lý stop signal đúng.

## 9. Chẩn đoán container dừng chậm hoặc bị cưỡng bức kết thúc

Khi quan sát `docker stop` đợi hết timeout hoặc ứng dụng bị ngắt đột ngột, hãy đi theo đường tín hiệu:

```mermaid
flowchart TD
    A["docker stop phải đợi timeout"] --> B["docker top / docker inspect"]
    B --> C{"PID 1 thực tế là gì?"}
    C -->|"sh, bash, wrapper"| D["Kiểm tra CMD / ENTRYPOINT / script"]
    D --> E{"Có exec hoặc forwarding?"}
    E -->|"Không"| F["Dùng exec hoặc supervisor có forwarding"]
    E -->|"Có"| G["Kiểm tra wrapper có đợi cleanup không"]
    C -->|"Ứng dụng"| H["Kiểm tra SIGTERM handler"]
    H --> I["Log, thời gian cleanup, kết nối, tác vụ"]
    F --> J["Chạy lại docker stop có thời hạn"]
    G --> J
    I --> J
    J --> K["Đối chiếu logs, exit code, duration"]
```

Các lệnh quan sát cơ bản:

```bash
docker ps -a
docker top <container-name>
docker logs --tail 100 <container-name>
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  <container-name>
docker inspect --format \
  'path={{.Path}} args={{json .Args}} stop_signal={{.Config.StopSignal}}' \
  <container-name>
```

Thay `<container-name>` bằng tên hoặc ID container thật. Dạng `{{...}}` là cú pháp Go template của lệnh `docker inspect`, không cần thay đổi.

Bảng đọc triệu chứng:

| Hiện tượng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Log ứng dụng không có thông báo SIGTERM | Docker gửi đến shell/wrapper, handler chưa được đăng ký, ứng dụng đã dừng | `docker top`, `Entrypoint`/`Cmd`, handler ứng dụng |
| `docker stop` luôn gần hết timeout | Tiến trình không xử lý tín hiệu hoặc cleanup bị treo | Đường signal, log thời điểm nhận TERM, thời gian stop |
| Exit code `137` | Thường là kết thúc bởi `SIGKILL`; có thể là stop timeout hoặc OOM | `OOMKilled`, log host, lịch sử lệnh stop/kill |
| Exit code `143` | Thường liên quan `SIGTERM` (128 + 15) | Kiểm tra handler và cách runtime trả mã thoát |
| `exited (0)` nhưng mất request | Ứng dụng thoát thành công về mặt mã, nhưng cleanup chưa bảo đảm nghiệp vụ | Log request, trạng thái queue, dữ liệu, test shutdown |
| Chạy `--init` vẫn không thấy ứng dụng nhận TERM | Init chuyển tín hiệu cho shell, shell không forward đến chương trình con | Xem process tree và thay wrapper bằng `exec` |
| `docker stop` đúng nhưng `docker kill NAME` làm mất dữ liệu | `docker kill` mặc định gửi SIGKILL không cho cleanup | Dùng stop/grace period phù hợp với nghiệp vụ |

**Không coi exit code `137` là bằng chứng chắc chắn của OOM.** Cả `docker kill` và bước cưỡng bức sau `docker stop` timeout đều có thể tạo tình huống tương tự. Đối chiếu `.State.OOMKilled`, tài nguyên host và sự kiện Docker.

Khi thay đổi Dockerfile/entrypoint, cần **build image mới và tạo container mới** để kiểm chứng. Sửa file Dockerfile trên host không làm thay đổi chương trình khởi động của container đã được tạo từ image trước đó.

## 10. Những nguyên tắc thiết kế để signal đến đúng ứng dụng

Đối với một service Docker thông thường, quy trình thiết kế nên như sau:

1. **Chạy chương trình chính foreground**, không tự daemon hóa hoặc chạy với dấu `&` rồi cho tiến trình cha thoát.
2. **Ưu tiên exec form** cho `CMD`/`ENTRYPOINT`, tránh shell khi không thực sự cần xử lý logic trong shell.
3. Nếu cần entrypoint script, kết thúc bằng **`exec "$@"`** khi có thể.
4. **Triển khai SIGTERM handler** trong ứng dụng, bảo đảm nó kết thúc trước stop timeout và trả mã thoát có ý nghĩa.
5. Nếu ứng dụng sinh tiến trình con, thiết kế **forwarding, reaping và cleanup** phù hợp; cân nhắc `--init` khi cần.
6. **Thử dừng container thực tế** bằng `docker stop` và kiểm tra `docker logs`, `docker inspect`, thời gian shutdown trước khi đưa image vào staging/production.

### Tự kiểm tra

**Câu 1.** Một Dockerfile có `CMD ["sh", "-c", "node server.js"]`. Vì sao đây vẫn có rủi ro truyền tín hiệu dù viết dạng JSON array?

**Gợi ý:** JSON array làm rõ chương trình được Docker khởi động, nhưng chương trình được chỉ định chính là `sh`; Node.js có thể là tiến trình con.

**Câu 2.** Vì sao thay `STOPSIGNAL SIGTERM` thành `STOPSIGNAL SIGINT` không nhất thiết sửa lỗi ứng dụng không shutdown?

**Gợi ý:** Nếu PID 1 là shell không forward, ứng dụng vẫn không nhận tín hiệu; thêm vào đó ứng dụng cần hỗ trợ signal được chọn.

**Câu 3.** `docker kill --signal=TERM` có tương đương `docker stop` không?

**Gợi ý:** Cả hai có thể bắt đầu bằng TERM, nhưng `docker stop` có cơ chế chờ và sau đó cưỡng bức kết thúc; lệnh `kill --signal=TERM` chỉ gửi tín hiệu đã chọn.

**Câu 4.** Tại sao ứng dụng trực tiếp ở PID 1 vẫn có thể không xử lý TERM đúng cách?

**Gợi ý:** Linux có ngữ nghĩa đặc biệt cho PID 1; chương trình cần handler và logic cleanup thực sự.

**Câu 5.** Một container bị dừng với mã 137 và log không có thông báo shutdown. Bạn sẽ kiểm tra gì?

**Gợi ý:** Xem PID 1, shell wrapper, cấu hình signal, `stop timeout`, `OOMKilled` và các sự kiện stop/kill gần thời điểm lỗi.

**Câu 6.** Khi nào cần dùng supervisor thay cho `exec "$@"`?

**Gợi ý:** Khi tiến trình đầu vào phải duy trì vai trò quản lý nhiều tiến trình con, forward tín hiệu và thu hồi chúng; cần đảm bảo supervisor có logic shutdown nhất quán.

## Kết luận

Docker dừng Linux container bằng cách **gửi tín hiệu đến tiến trình chính**, thường là PID 1, rồi đợi trước khi cưỡng bức kết thúc. Nếu PID 1 là shell được tạo từ `CMD`/`ENTRYPOINT` hoặc script wrapper và không forward tín hiệu, ứng dụng bên dưới có thể không bao giờ nhận được `SIGTERM` để shutdown.

Để ứng dụng có vòng đời rõ ràng, hãy ưu tiên exec form, dùng `exec "$@"` khi script chỉ làm bước khởi tạo, xử lý signal trong chính ứng dụng và kiểm thử `docker stop` cùng log/exit code. Khi cần init hoặc supervisor, cần hiểu tiến trình nào nhận signal và ai chịu trách nhiệm chuyển tiếp, chờ và thu hồi tiến trình con. Đó là nền tảng để bảo vệ dữ liệu, rút ngắn thời gian triển khai và vận hành container ổn định.
