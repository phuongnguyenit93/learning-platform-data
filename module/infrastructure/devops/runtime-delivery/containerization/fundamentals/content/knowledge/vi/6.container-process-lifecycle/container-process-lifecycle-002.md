# Chạy container và quản lý vòng đời tiến trình

## Quan hệ giữa lệnh khởi chạy, tiến trình chính và trạng thái container

Container được tạo để chạy một tiến trình đã được cấu hình cùng các tài nguyên cần thiết như filesystem, network, namespace và giới hạn tài nguyên. Lệnh khởi chạy xác định chương trình và đối số mà runtime sẽ thực thi. Tiến trình được runtime khởi chạy làm tiến trình chính của container thường được gọi là **PID 1** bên trong PID namespace của container. Vòng đời của tiến trình này quyết định trạng thái chạy của container: khi tiến trình chính kết thúc, container chuyển sang trạng thái đã dừng, kể cả khi ứng dụng từng tạo thêm tiến trình con.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image đóng gói ứng dụng, runtime tạo tiến trình trong môi trường cô lập bằng namespaces và cgroups, đồng thời thực hành chạy image, quản lý tài nguyên, mạng, lưu trữ, bảo mật và vòng đời triển khai. Hiểu quan hệ giữa lệnh khởi chạy, PID 1 và trạng thái container giúp thiết kế Dockerfile đúng, xử lý tín hiệu dừng, chẩn đoán container thoát sớm và xây dựng quy trình restart đáng tin cậy.

### 1. Từ lệnh khởi chạy tới tiến trình trong container

Khi người dùng chạy `docker run`, Docker CLI gửi yêu cầu tới Docker daemon. Daemon chuẩn bị image, filesystem, network, mount, giới hạn tài nguyên và cấu hình container. Sau đó, daemon phối hợp với runtime cấp thấp để tạo và bắt đầu tiến trình theo cấu hình đã giải quyết từ image và các tham số của lệnh `docker run`.

Luồng khái quát:

```mermaid
flowchart TD
    U[Người dùng: docker run IMAGE ARGS] --> C[Docker CLI]
    C --> D[Docker daemon]
    D --> I[Chuẩn bị image, rootfs, network, mounts, limits]
    I --> R[Container runtime]
    R --> P[Khởi chạy process.args]
    P --> M[Tiến trình chính PID 1]
    M --> S{Tiến trình chính còn chạy?}
    S -->|Có| RUN[Container running]
    S -->|Không| EXIT[Container exited]
```

Runtime khởi chạy một chương trình trong môi trường container đã được thiết lập. Container không nhất thiết chạy một hệ điều hành khách đầy đủ với init system như máy ảo. Trong mô hình phổ biến, container chạy trực tiếp ứng dụng hoặc một tiến trình init nhỏ làm PID 1.

Các thành phần cần phân biệt:

- **Image:** cung cấp filesystem và metadata mặc định như `ENTRYPOINT`, `CMD`, `ENV`, `WORKDIR` và user.
- **Lệnh `docker run`:** tạo container mới và có thể ghi đè command/arguments, cấu hình môi trường, mount, network hoặc tài nguyên.
- **Runtime:** thiết lập môi trường cô lập và thực thi chương trình đã cấu hình.
- **Tiến trình chính (PID 1):** tiến trình đầu tiên được khởi chạy trong PID namespace của container; trạng thái của nó quyết định container còn chạy hay đã kết thúc.
- **Container state:** trạng thái vòng đời do engine/runtime quản lý, chẳng hạn created, running, paused hoặc exited.

### 2. `ENTRYPOINT` và `CMD` quyết định chương trình nào chạy

Trong Dockerfile, `ENTRYPOINT` và `CMD` cùng xác định command và arguments mặc định. Có thể dùng chúng ở dạng exec (mảng JSON) hoặc shell. Dạng exec thường dễ dự đoán hơn vì chương trình được thực thi trực tiếp, không tự thêm shell trung gian.

Ví dụ:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT ["python", "/app/app.py"]
CMD ["--port", "8080"]
```

Với image này:

```bash
# Chạy bằng arguments mặc định từ CMD
docker run --name api my-api:1.0

# Ghi đè arguments của CMD
docker run --name api-test my-api:1.0 --port 9090

# Ghi đè cả ENTRYPOINT
docker run --rm --entrypoint python my-api:1.0 --version
```

Trong trường hợp `ENTRYPOINT` dạng exec kết hợp `CMD` dạng exec, Docker ghép executable từ `ENTRYPOINT` với arguments từ `CMD`. Các đối số đặt sau tên image trong `docker run` thay thế phần `CMD` mặc định. Tùy chọn `--entrypoint` thay executable được cấu hình trong image.

| Cấu hình Dockerfile | Vai trò | Kết quả điển hình |
|---|---|---|
| Chỉ có `CMD ["app", "--port", "8080"]` | Command và arguments mặc định | Chạy `app --port 8080`; command sau image có thể thay thế CMD |
| `ENTRYPOINT ["app"]` và `CMD ["--port", "8080"]` | ENTRYPOINT cố định, CMD cung cấp arguments mặc định | Chạy `app --port 8080`; arguments sau image thay CMD |
| `ENTRYPOINT ["app"]` không có CMD | Executable cố định, không có arguments mặc định | Chạy `app`; arguments sau image được nối vào ENTRYPOINT |
| `ENTRYPOINT app` dạng shell | Chạy qua shell | Shell trở thành tiến trình đầu; việc nhận arguments và chuyển tín hiệu khác với exec form |

Shell form thường được viết như `CMD python /app/app.py` hoặc `ENTRYPOINT python /app/app.py`. Docker chạy shell để diễn giải chuỗi lệnh, thường là `/bin/sh -c` trên Linux. Shell có thể trở thành PID 1 và chạy ứng dụng như tiến trình con. Khi đó, ứng dụng không nhất thiết nhận trực tiếp tín hiệu mà Docker gửi tới PID 1. Với `ENTRYPOINT` shell form, arguments từ `CMD` hoặc dòng lệnh `docker run` cũng không được ghép theo cách giống exec form.

Đối với dịch vụ container, nên ưu tiên exec form khi có thể. Nếu cần shell script để chuẩn bị môi trường, script nên chuyển tiếp quyền điều khiển bằng `exec` khi khởi chạy ứng dụng.

### 3. Tiến trình chính và PID 1

PID là định danh tiến trình trong một PID namespace. Tiến trình đầu tiên của PID namespace có PID 1 trong namespace đó, dù trên host nó có thể mang PID khác. Runtime khởi chạy command của container làm tiến trình đầu tiên; do đó ứng dụng thường trở thành PID 1.

PID 1 có một số hành vi đặc biệt của Linux:

- Là tiến trình gốc của cây tiến trình trong PID namespace đó.
- Có trách nhiệm nhận nuôi các tiến trình mồ côi khi tiến trình cha của chúng kết thúc.
- Cần thu hồi (reap) các tiến trình con đã kết thúc bằng cách gọi `wait()` hoặc cơ chế tương đương, nếu không có thể tích tụ zombie process.
- Với các tín hiệu có hành vi mặc định kết thúc tiến trình, PID 1 có quy tắc xử lý đặc biệt; ứng dụng nên cài signal handler rõ ràng thay vì dựa vào hành vi mặc định như một tiến trình thông thường.

Khi tiến trình PID 1 kết thúc, PID namespace không còn init process. Kernel sẽ kết thúc các tiến trình còn lại trong namespace và container được xem là đã dừng. Vì vậy, việc chạy một shell script khởi tạo rồi để shell kết thúc trong khi ứng dụng chạy nền có thể khiến container kết thúc ngoài dự kiến.

#### 3.1. Vì sao không nên chạy ứng dụng nền rồi thoát?

Ví dụ không phù hợp cho container:

```bash
#!/bin/sh
python /app/server.py &
echo "server started"
exit 0
```

Script khởi chạy server ở chế độ nền rồi thoát với mã 0. Shell là tiến trình chính, vì vậy container kết thúc khi shell thoát. Kernel kết thúc những tiến trình còn lại trong PID namespace. Trạng thái `exited` của container không có nghĩa server đã chạy ổn định.

Thay vào đó, để ứng dụng chạy foreground:

```bash
#!/bin/sh
set -eu

# Có thể chuẩn bị cấu hình hoặc kiểm tra thư mục ở đây
exec python /app/server.py
```

Lệnh `exec` thay thế tiến trình shell bằng Python process. Ứng dụng trở thành PID 1 và nhận tín hiệu dừng trực tiếp từ runtime/daemon.

#### 3.2. Khi nào cần init process nhỏ?

Nếu container phải quản lý nhiều tiến trình con, thu hồi zombie hoặc chạy một tiến trình chính không xử lý tín hiệu/child process đúng cách, có thể dùng một init process nhỏ như `tini`. Init process làm PID 1, chuyển tiếp tín hiệu tới tiến trình ứng dụng và thu hồi tiến trình con đã kết thúc.

Docker có tùy chọn `--init` để chạy init process nhỏ do Docker cung cấp:

```bash
docker run -d --init --name worker my-worker:1.0
```

Init process không thay thế việc thiết kế vòng đời ứng dụng. Ứng dụng vẫn cần xử lý shutdown đúng cách, dừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy và đóng tài nguyên trước khi kết thúc.

### 4. Tiến trình chính quyết định trạng thái container

Container engine theo dõi tiến trình chính được runtime khởi chạy. Khi tiến trình đó vẫn hoạt động, container thường ở trạng thái `running`. Khi tiến trình chính kết thúc, engine ghi nhận exit code và chuyển container sang `exited` (trừ khi chính sách restart tự động khởi chạy lại container).

Các trạng thái thường gặp trong Docker:

| Trạng thái | Ý nghĩa | Điều gì thường xảy ra tiếp theo? |
|---|---|---|
| `created` | Container đã được tạo nhưng tiến trình chính chưa được bắt đầu | Có thể gọi `start` |
| `running` | Tiến trình chính đang chạy | Có thể stop, kill, pause hoặc chờ tiến trình kết thúc |
| `paused` | Các tiến trình trong container bị đóng băng tạm thời | Có thể unpause để tiếp tục |
| `restarting` | Engine đang thực hiện chính sách khởi động lại | Có thể quay lại running hoặc kết thúc nếu không khởi động được |
| `exited` | Tiến trình chính đã kết thúc và container không còn chạy | Có thể xem exit code, logs, rồi start lại hoặc remove |
| `dead` | Engine không thể hoàn tất việc quản lý container trong một tình huống lỗi | Cần kiểm tra daemon/runtime và log để xử lý |

`created`, `running`, `paused`, `restarting`, `exited` và `dead` là các trạng thái thường thấy ở Docker Engine. Chi tiết hiển thị và trạng thái chuyển tiếp có thể thay đổi theo phiên bản engine. Trạng thái container cũng khác với trạng thái health check: một container có thể `running` nhưng `unhealthy`.

Ví dụ:

```bash
# Tạo container nhưng chưa chạy
docker create --name one-shot alpine:3.20 echo "hello"
docker ps -a

# Bắt đầu tiến trình chính
docker start one-shot

# Xem container còn chạy hay đã kết thúc
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' one-shot
```

Với `alpine echo "hello"`, tiến trình `echo` thực hiện công việc rồi kết thúc ngay. Container có thể chuyển sang `exited` gần như lập tức, mặc dù việc tạo và khởi chạy đã thành công.

### 5. `docker run`, foreground, detached và attached

`docker run` tạo container mới và bắt đầu tiến trình chính. Ở chế độ attached mặc định, client nhận stdout/stderr; stdin được giữ mở khi dùng `-i`, còn pseudo-terminal được cấp khi dùng `-t`. Client chờ tiến trình kết thúc. Thêm `-d` (detached) làm client trả về sau khi khởi chạy và chạy container ở chế độ nền; nó không biến tiến trình ứng dụng thành daemon và không giữ container sống khi command kết thúc.

```bash
# Chạy lệnh ngắn và chờ kết quả
docker run --rm alpine:3.20 echo "done"

# Chạy web server ở chế độ detached
docker run -d --name web -p 8080:80 nginx:alpine

# Theo dõi log của tiến trình chính
docker logs -f web

# Gắn terminal vào stream của container đang chạy
docker attach web
```

Các khái niệm cần phân biệt:

- **Foreground/attached:** client đang kết nối tới stream của container; việc đóng terminal hoặc nhấn phím phụ thuộc TTY và cách client xử lý tín hiệu.
- **Detached:** client trả về, container tiếp tục chạy nếu tiến trình chính còn sống.
- **Daemon process trong container:** một tiến trình ứng dụng có thể tự chạy nền, nhưng nếu tiến trình chính PID 1 kết thúc thì container vẫn dừng. Nên chạy dịch vụ foreground.
- **`docker exec`:** tạo một tiến trình bổ sung bên trong container đang chạy; tiến trình này không thay thế PID 1 và việc nó kết thúc không tự làm container dừng.

Ví dụ `docker exec`:

```bash
# Mở shell bổ sung bên trong container đang chạy
docker exec -it web sh

# Chạy một lệnh kiểm tra mà không thay PID 1
docker exec web nginx -t
```

Nếu tiến trình được tạo bằng `docker exec` thoát, container chính vẫn tiếp tục chạy miễn là tiến trình chính còn sống. Ngược lại, nếu PID 1 kết thúc, container dừng dù có một tiến trình `exec` đang hoạt động.

### 6. Tín hiệu dừng và thời gian graceful shutdown

Khi người dùng gọi `docker stop`, Docker gửi tín hiệu dừng (mặc định là `SIGTERM`) tới tiến trình chính của container. Engine chờ một khoảng thời gian grace period để ứng dụng kết thúc có trật tự. Nếu tiến trình chưa dừng khi hết thời gian, engine gửi `SIGKILL` để buộc kết thúc.

```bash
# Yêu cầu dừng và chờ tối đa 20 giây
docker stop --time 20 web

# Gửi tín hiệu cụ thể tới tiến trình chính
docker kill --signal SIGUSR1 web

# Buộc kết thúc ngay bằng SIGKILL
docker kill --signal SIGKILL web
```

`docker stop` phù hợp cho shutdown thông thường. Tín hiệu gửi ban đầu mặc định là `SIGTERM`, nhưng image có thể khai báo tín hiệu khác bằng chỉ thị `STOPSIGNAL`. `docker kill` gửi tín hiệu được chỉ định (mặc định là `SIGKILL` nếu không nêu rõ), vì vậy cần cẩn trọng khi dùng trong production. Nếu ứng dụng cần flush dữ liệu, hoàn tất request hoặc đóng kết nối, hãy dành đủ thời gian cho graceful shutdown.

Ứng dụng cần cài signal handler để xử lý tín hiệu phù hợp:

1. Ngừng nhận công việc mới.
2. Hoàn tất hoặc hủy công việc đang chạy theo chính sách.
3. Flush buffer và ghi dữ liệu cần thiết.
4. Đóng kết nối mạng, file descriptor và các tài nguyên khác.
5. Thoát với exit code phản ánh kết quả.

Nếu dùng shell wrapper, hãy dùng `exec` để thay shell bằng ứng dụng hoặc viết logic chuyển tiếp tín hiệu rõ ràng. Nếu shell giữ PID 1 và không chuyển tín hiệu, ứng dụng con có thể không nhận được `SIGTERM` và chỉ bị kết thúc khi timeout dẫn tới `SIGKILL`.

### 7. Exit code và cách chẩn đoán container kết thúc

Khi tiến trình chính kết thúc, engine lưu exit code. Theo quy ước Unix phổ biến, `0` thường biểu thị thành công, giá trị khác `0` biểu thị lỗi hoặc một tình huống kết thúc đặc biệt. Một số mã có ý nghĩa thường gặp như `137` (thường tương ứng bị kết thúc bởi SIGKILL, tức 128 + 9) hoặc `143` (thường tương ứng SIGTERM, tức 128 + 15), nhưng cần kiểm tra ngữ cảnh để xác định nguyên nhân thực tế.

Container có thể thoát do:

- Command chạy xong theo thiết kế, ví dụ `echo`, batch job hoặc migration.
- Ứng dụng gặp lỗi và trả exit code khác 0.
- Tiến trình bị gửi tín hiệu từ người vận hành hoặc hệ thống.
- Container bị OOM kill khi vượt giới hạn bộ nhớ hoặc host thiếu bộ nhớ.
- Entrypoint script kết thúc sớm, sai đường dẫn executable, thiếu dependency hoặc cấu hình không hợp lệ.
- PID 1 kết thúc trong khi các tiến trình con vẫn còn chạy.

Các lệnh kiểm tra:

```bash
# Xem container đang chạy và đã dừng
docker ps
docker ps -a

# Xem trạng thái, exit code, lỗi và OOMKilled
docker inspect --format '{{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} error={{.State.Error}}' web

# Đọc log stdout/stderr
docker logs --timestamps web

# Chờ container kết thúc và lấy exit code
docker wait web
```

`docker logs` chỉ có dữ liệu nếu ứng dụng ghi ra stdout/stderr hoặc logging driver lưu log theo cấu hình. Nếu ứng dụng chỉ ghi vào file bên trong writable layer, cần truy cập file qua công cụ phù hợp và cân nhắc chuyển log sang stdout/stderr hoặc hệ thống thu thập log tập trung.

### 8. Restart policy không thay thế tiến trình chính

Docker có restart policy để tự động khởi động lại container khi tiến trình chính kết thúc. Chính sách này hữu ích cho dịch vụ cần tự phục hồi sau lỗi tiến trình, nhưng không sửa được nguyên nhân khiến ứng dụng thoát.

| Policy | Hành vi tổng quát |
|---|---|
| `no` | Không tự khởi động lại; là mặc định |
| `on-failure` | Khởi động lại khi tiến trình kết thúc với exit code khác 0; có thể giới hạn số lần thử |
| `always` | Khởi động lại khi container kết thúc; thao tác stop thủ công có quy tắc riêng và container có thể được khởi động lại khi daemon khởi động lại |
| `unless-stopped` | Tương tự `always`, nhưng giữ trạng thái dừng nếu container đã được dừng thủ công khi daemon khởi động lại |

Ví dụ:

```bash
docker run -d \
  --name api \
  --restart unless-stopped \
  my-api:1.0

# Xem restart policy và số lần restart
docker inspect --format '{{.HostConfig.RestartPolicy.Name}} {{.RestartCount}}' api
```

Restart policy áp dụng cho vòng đời container do daemon quản lý. Nếu command sai, cấu hình thiếu hoặc ứng dụng thoát ngay, container có thể lặp lại trạng thái restart và tạo vòng lặp lỗi. Hãy xem logs, exit code và `RestartCount`; không dùng restart policy để che giấu lỗi khởi chạy.

Restart policy cũng khác health check. Health check đánh giá tình trạng ứng dụng bằng lệnh kiểm tra; container có thể vẫn `running` nhưng health là `unhealthy`. Docker Engine không mặc định tự restart một container chỉ vì health check báo unhealthy. Nền tảng điều phối có thể dùng health/readiness để quyết định hành động riêng.

### 9. Health check và trạng thái tiến trình là hai khái niệm khác nhau

Trạng thái vòng đời cho biết tiến trình chính còn chạy hay không. Health check cho biết ứng dụng có đáp ứng điều kiện kiểm tra hay không. Một server có thể vẫn giữ PID 1 và trạng thái `running`, nhưng không nhận request do deadlock hoặc mất kết nối cơ sở dữ liệu. Ngược lại, một batch job có thể chạy bình thường mà không cần health check kiểu HTTP.

Ví dụ Dockerfile:

```dockerfile
FROM nginx:alpine
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/ || exit 1
```

Health check có thể có trạng thái `starting`, `healthy` hoặc `unhealthy`. Nó bổ sung thông tin vận hành nhưng không thay thế tiến trình chính, exit code hoặc restart policy. Nên chọn probe phản ánh khả năng phục vụ thực tế và tránh probe quá nặng hoặc phụ thuộc quá nhiều dịch vụ bên ngoài.

### 10. Ví dụ: thiết kế entrypoint đúng cách

Giả sử một ứng dụng cần tạo thư mục dữ liệu, kiểm tra cấu hình rồi chạy server. Có thể viết entrypoint script:

```sh
#!/bin/sh
set -eu

mkdir -p /var/lib/app

if [ ! -r /etc/app/config.yml ]; then
  echo "configuration file is missing or unreadable" >&2
  exit 1
fi

exec /usr/local/bin/app-server --config /etc/app/config.yml "$@"
```

Dockerfile:

```dockerfile
FROM alpine:3.20
COPY app-server /usr/local/bin/app-server
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN adduser -D -H -u 10001 app \
    && mkdir -p /var/lib/app \
    && chown 10001:10001 /var/lib/app \
    && chmod 0755 /usr/local/bin/app-server /usr/local/bin/entrypoint.sh
USER 10001
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["--port", "8080"]
```

Khi chạy image, script thực hiện kiểm tra và sau đó `exec` ứng dụng. `"$@"` chuyển tiếp các arguments mặc định từ `CMD` hoặc arguments do `docker run` cung cấp. Vì `exec` thay thế shell process, app server trở thành PID 1 và nhận tín hiệu dừng trực tiếp.

Nếu ứng dụng cần ghi vào `/var/lib/app`, thư mục này phải có quyền phù hợp hoặc được gắn volume với owner/group đúng. Việc tạo thư mục trong entrypoint không đảm bảo có thể ghi nếu root filesystem ở chế độ chỉ đọc hoặc user không có quyền.

### 11. Theo dõi quan hệ giữa lệnh, PID 1 và trạng thái

Khi một container kết thúc ngoài dự kiến, hãy kiểm tra theo trình tự:

1. **Xác định command thực tế:** dùng `docker inspect` để xem `Config.Entrypoint`, `Config.Cmd`, `Path` và `Args`.
2. **Kiểm tra tiến trình:** khi container còn chạy, dùng `docker top` hoặc `docker exec` để quan sát cây tiến trình; xác định PID 1 có phải ứng dụng mong muốn hay shell wrapper.
3. **Xem trạng thái và exit code:** kiểm tra `.State.Status`, `.State.ExitCode`, `.State.Error`, `.State.OOMKilled` và `.RestartCount`.
4. **Đọc log:** dùng `docker logs` để tìm lỗi cấu hình, thiếu file, lỗi bind port hoặc lỗi khởi tạo dependency.
5. **Kiểm tra tín hiệu:** xác định container bị stop thủ công, bị timeout rồi SIGKILL, bị OOM kill hay ứng dụng tự thoát.
6. **Kiểm tra restart policy và health:** phân biệt tiến trình đã thoát, đang restart và ứng dụng đang unhealthy.

Các lệnh hỗ trợ:

```bash
# Xem command và arguments thực tế
docker inspect --format 'entrypoint={{json .Config.Entrypoint}} cmd={{json .Config.Cmd}} path={{.Path}} args={{json .Args}}' api

# Xem tiến trình trong container
docker top api

# Xem trạng thái chi tiết
docker inspect --format '{{json .State}}' api

# Xem lịch sử log gần nhất
docker logs --tail 100 api
```

Nếu container thoát ngay, `docker exec` không thể chạy vì không còn container ở trạng thái running. Khi đó hãy dùng `docker logs`, `docker inspect`, hoặc tạo container chẩn đoán với command thay thế để kiểm tra filesystem/config mà không làm thay đổi image gốc.

### 12. Nguyên tắc thiết kế và vận hành

- Xác định rõ executable và arguments mặc định bằng `ENTRYPOINT`/`CMD`; ưu tiên exec form để tiến trình ứng dụng nhận tín hiệu trực tiếp.
- Giữ ứng dụng chính ở foreground; tránh chạy nền rồi để entrypoint shell kết thúc.
- Nếu cần shell script, dùng `exec` để thay shell bằng ứng dụng sau bước chuẩn bị.
- Dùng init process nhỏ khi workload tạo nhiều tiến trình con và cần reaping/signal forwarding.
- Thiết kế ứng dụng xử lý `SIGTERM`, graceful shutdown và exit code có ý nghĩa.
- Đặt stop timeout đủ cho ứng dụng đóng kết nối và hoàn tất công việc; chỉ dùng `SIGKILL` khi cần buộc dừng.
- Phân biệt `docker run`, `docker exec`, `docker attach`, detached mode và trạng thái vòng đời.
- Dùng restart policy để phục hồi có kiểm soát, đồng thời theo dõi exit code, logs và số lần restart.
- Phân biệt container state với health status; probe cần phản ánh khả năng phục vụ thực tế.
- Kiểm tra command thực tế, PID 1 và quyền filesystem khi container thoát sớm hoặc không dừng đúng cách.

Container là đơn vị thực thi được quản lý quanh một tiến trình chính. Image và lệnh khởi chạy xác định chương trình cùng arguments; runtime thiết lập môi trường rồi bắt đầu tiến trình đó. Khi tiến trình chính còn sống, container tiếp tục chạy; khi nó kết thúc, container chuyển sang trạng thái dừng và engine ghi nhận exit code. Nắm vững mối quan hệ này giúp viết entrypoint đúng, xử lý tín hiệu an toàn, phân biệt lỗi ứng dụng với lỗi vòng đời và xây dựng quy trình triển khai có thể quan sát, phục hồi.
