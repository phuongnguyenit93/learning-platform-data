# Truyền lệnh và đối số khi chạy một image

## 1. Từ image đến lệnh khởi động của container

Một Docker image chứa hệ thống tệp và cấu hình mặc định để khởi động ứng dụng. Khi tạo container từ image, Docker Engine kết hợp **cấu hình trong image** với **tham số khi chạy** để xác định chương trình thực thi, danh sách đối số và các thiết lập runtime. Lệnh khởi động thường là tiến trình chính của container, vì vậy nó quyết định cả hành vi phục vụ lẫn vòng đời container.

Ví dụ, một image chứa Python có thể được thiết kế để mặc định chạy HTTP server ở cổng 8000. Người vận hành có thể đổi cổng phục vụ ở lần tạo container mới mà không cần sửa Dockerfile hoặc build lại image.

Ba câu hỏi cần phân biệt:

1. **Chương trình nào được chạy?** Chẳng hạn `python`, `nginx`, `java` hay `/app/server`.
2. **Đối số nào được truyền cho chương trình đó?** Chẳng hạn `--port 8080`, `--config /etc/app/config.yml`.
3. **Docker dùng thiết lập chạy nào?** Chẳng hạn cổng publish, biến môi trường, mount, network, user và giới hạn tài nguyên.

Đối số của chương trình khác với tùy chọn của Docker CLI. Tách đúng hai loại này giúp tránh những lỗi như `unknown flag`, ứng dụng thoát ngay hoặc container chạy nhưng không phục vụ trên cổng mong muốn.

```mermaid
flowchart LR
    A["Image: ENTRYPOINT, CMD và metadata"] --> D["Docker Engine"]
    B["docker run: OPTIONS"] --> D
    C["docker run: COMMAND và ARG..."] --> D
    D --> E["Cấu hình container + tiến trình chính"]
    E --> F["Ứng dụng nhận argv, env và tài nguyên runtime"]
```

## 2. Cú pháp `docker run`: điểm ngăn cách rất quan trọng

```text
docker run [OPTIONS] IMAGE [COMMAND] [ARG...]
           ^^^^^^^       ^^^^^^^^^^^^^^^^^
           tùy chọn Docker  lệnh/đối số phía ứng dụng
```

Các vị trí mang ý nghĩa khác nhau:

| Thành phần | Ví dụ | Ai xử lý? |
|---|---|---|
| `docker run` | `docker run` | Docker CLI yêu cầu tạo và chạy container. |
| `[OPTIONS]` | `--name web -d -p 8080:80 -e APP_ENV=prod` | Docker Engine/CLI dùng để cấu hình container. |
| `IMAGE` | `alpine:3.20` hoặc `demo/http-args:1` | Xác định image sẽ được dùng để tạo container. |
| `[COMMAND]` | `sh`, `echo` hoặc một đối số dành cho ENTRYPOINT | Có thể thay cấu hình `CMD` của image. |
| `[ARG...]` | `-c 'echo hi'`, `--port 9000` | Được truyền vào lệnh chạy cuối cùng trong container. |

Ví dụ thực thi một lệnh đơn giản:

```bash
docker run --rm alpine:3.20 echo "Xin chao Docker"
```

Trong đó `--rm` là tùy chọn Docker: xóa container khi kết thúc. Phần `echo "Xin chao Docker"` là lệnh chạy trong container. Vì image Alpine mặc định không có ENTRYPOINT buộc phải chạy ứng dụng cụ thể, `echo` được dùng làm chương trình chính.

Trái lại, lệnh sau **không** bật chế độ interactive hay gắn TTY:

```bash
docker run --rm alpine:3.20 -it sh
```

Vì `-it` nằm **sau tên image**, Docker coi nó là tên chương trình cần chạy (trong trường hợp image không có ENTRYPOINT), dẫn đến lỗi tương tự executable file not found. Viết đúng:

```bash
docker run --rm -it alpine:3.20 sh
```

Các tùy chọn như `-e`, `-p`, `-v`, `--mount`, `--user`, `--workdir` và `--memory` cũng thuộc phần `[OPTIONS]`, nên đặt trước `IMAGE`. Sau image là vị trí dành cho lệnh và đối số ứng dụng.

## 3. Hai thành phần mặc định trong image: `CMD` và `ENTRYPOINT`

Dockerfile thường dùng hai chỉ thị để xác định lệnh khởi động:

- **`CMD`** cung cấp **lệnh mặc định**, hoặc **đối số mặc định** cho một `ENTRYPOINT` đã có. Phần `[COMMAND] [ARG...]` sau tên image trong `docker run` có thể thay thế `CMD`.
- **`ENTRYPOINT`** xác định **chương trình thực thi mặc định** mà image muốn sử dụng. Khi dùng exec form, các đối số từ `CMD` hoặc từ phần sau `IMAGE` được nối vào `ENTRYPOINT`.

Ví dụ:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

Khi tạo container mà không thêm lệnh sau image, Docker chạy tương đương:

```text
python -m http.server 8000 --bind 0.0.0.0
```

Khi ghi thêm đối số sau image:

```bash
docker run --rm demo/http-args:1 9000 --bind 0.0.0.0
```

Docker sử dụng `ENTRYPOINT` từ image và **thay toàn bộ `CMD` mặc định** bằng danh sách `["9000", "--bind", "0.0.0.0"]`:

```text
python -m http.server 9000 --bind 0.0.0.0
```

Không phải chỉ thay riêng giá trị cổng 8000 bằng 9000: **cả danh sách CMD bị thay thế**. Nếu chỉ truyền `9000`, tùy chọn mặc định `--bind 0.0.0.0` cũng không còn, và hành vi bind sẽ theo giá trị mặc định của ứng dụng.

### 3.1. Bảng quy tắc ghép lệnh

| `ENTRYPOINT` trong image | `CMD` trong image | Phần sau tên IMAGE khi chạy | Lệnh thực thi (ý nghĩa) |
|---|---|---|---|
| Không có | `["echo", "default"]` | Không có | `echo default` |
| Không có | `["echo", "default"]` | `echo new` | `echo new` |
| `["echo"]` | `["default"]` | Không có | `echo default` |
| `["echo"]` | `["default"]` | `new` | `echo new` |
| `["python", "-m", "http.server"]` | `["8000", "--bind", "0.0.0.0"]` | `9000 --bind 0.0.0.0` | `python -m http.server 9000 --bind 0.0.0.0` |
| `["python", "-m", "http.server"]` | `["8000"]` | `--help` | `python -m http.server --help` |

Các hàng trên giả định **dạng exec (JSON array)** cho `ENTRYPOINT` và `CMD`. Dạng shell có những khác biệt cần xét riêng ở phần tiếp theo.

Quy tắc thực hành:

- Image chỉ có `CMD`: có thể thay **toàn bộ chương trình và đối số** bằng cách viết lệnh mới sau `IMAGE`.
- Image có exec-form `ENTRYPOINT` và `CMD`: phần sau `IMAGE` thay **CMD**, rồi được **nối vào ENTRYPOINT**.
- Muốn thay hẳn `ENTRYPOINT`: dùng tùy chọn Docker `--entrypoint` **trước** tên image.
- Nếu cần lệnh khởi động ổn định và cho phép người dùng thay tham số, cặp `ENTRYPOINT` cho executable và `CMD` cho giá trị mặc định thường dễ dùng.

## 4. Dạng exec và dạng shell: cách truyền đối số khác nhau

Dockerfile hỗ trợ hai dạng thường gặp:

### 4.1. Exec form — dạng mảng JSON

```dockerfile
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

Mỗi phần tử là **một phần tử argv**, không phải một đoạn shell command. Trong ví dụ, chương trình thực thi là `python`, còn `-m`, `http.server`, `8000`, `--bind` và `0.0.0.0` là các đối số riêng.

Ưu điểm: dấu cách trong một đối số có thể giữ nguyên, không cần shell tách token; tiến trình chính thường nhận tín hiệu trực tiếp; rõ ràng hơn khi kiểm tra bằng `docker inspect`.

Exec form **không tự chạy shell**, do đó không tự mở rộng các biểu thức như `$PORT`, `*.txt`, `&&` hay dấu `>` thành cú pháp shell:

```dockerfile
# Đây là chuỗi literal "$PORT" khi không có shell xử lý.
CMD ["echo", "$PORT"]
```

Lệnh trên không lấy giá trị biến môi trường `PORT` của container. Để ứng dụng đọc `PORT`, nên để ứng dụng tự đọc environment. Chỉ dùng shell rõ ràng nếu thực sự cần tính năng của shell.

### 4.2. Shell form

```dockerfile
CMD echo "Start app"
```

Trên Linux, dạng shell thường được thực thi thông qua `/bin/sh -c`. Nhờ vậy cú pháp như `$VAR`, pipeline và chuyển hướng có thể được shell xử lý. Tuy nhiên, nếu shell trở thành PID 1 và không chuyển tiếp tín hiệu tới ứng dụng con, việc `docker stop` có thể không dừng ứng dụng gọn gàng.

```dockerfile
# Shell form: có thêm shell ở phía trước ứng dụng.
ENTRYPOINT python -m http.server 8000 --bind 0.0.0.0
```

Với **shell-form `ENTRYPOINT`**, các đối số `CMD` và các đối số viết sau `IMAGE` **không được truyền cho executable bên trong shell theo cách ghép ENTRYPOINT + CMD của exec form**. Vì vậy nếu muốn thay cổng bằng đối số runtime, nên viết ENTRYPOINT theo **exec form**.

Để dùng shell cho một bước chuẩn bị nhưng vẫn chuyển tín hiệu đúng tới ứng dụng, có thể chủ động gọi `exec` trong script:

```sh
#!/bin/sh
set -e
echo "Khoi dong ung dung"
exec python -m http.server "$@"
```

Nếu script này là ENTRYPOINT, `"$@"` chuyển **từng đối số riêng biệt** từ `CMD` hoặc `docker run IMAGE ARG...` cho Python; `exec` thay thế shell bằng tiến trình Python. Đây là mẫu phổ biến cho entrypoint script, với điều kiện image có script và quyền thực thi phù hợp.

### 4.3. Lưu ý về cú pháp mảng

```dockerfile
# Đúng: mảng JSON dùng dấu ngoặc kép.
CMD ["python", "app.py", "--port", "8000"]

# Không phải JSON hợp lệ:
# CMD ['python', 'app.py']
```

Trong Linux container, nếu ghi đường dẫn có dấu cách vào một chuỗi exec form, đó vẫn là **một đối số**. Docker không tự tách chuỗi `"app.py --port 8000"` thành ba đối số. Về nguyên tắc, nên cho mỗi đối số một phần tử của mảng JSON.

## 5. Thực hành 1: truyền lệnh trực tiếp vào image có sẵn

Chuẩn bị Docker CLI kết nối được với Docker Engine và quyền tải image `alpine:3.20` nếu image chưa có tại máy.

### 5.1. Ghi đè lệnh mặc định

```bash
docker run --rm alpine:3.20 echo hello
docker run --rm alpine:3.20 uname -s
docker run --rm alpine:3.20 sh -c 'echo first; echo second'
```

Ở mỗi lệnh, phần sau `alpine:3.20` xác định chương trình chạy trong container. Lệnh `sh -c ...` là cách yêu cầu **shell bên trong container** thực hiện một chuỗi lệnh.

Lệnh `echo` hoặc `uname` hoàn tất rất nhanh nên container chuyển sang trạng thái đã dừng sau khi in kết quả. Điều này bình thường: một container không bắt buộc phải chạy liên tục như web server.

### 5.2. Tùy chọn Docker và đối số của chương trình

```bash
# Tùy chọn Docker: -e, --workdir.
# Ứng dụng bên trong: sh -c 'pwd; echo "$APP_ENV"'.
docker run --rm -e APP_ENV=staging --workdir /tmp \
  alpine:3.20 sh -c 'pwd; echo "$APP_ENV"'
```

Kết quả dự kiến:

```text
/tmp
staging
```

`--workdir /tmp` đặt thư mục làm việc của tiến trình. `-e APP_ENV=staging` đưa biến môi trường vào cấu hình container. Shell **bên trong** container đọc biến `APP_ENV` do Docker truyền vào.

Với Windows PowerShell, có thể chạy ví dụ đơn giản trên **một dòng**:

```powershell
docker run --rm -e APP_ENV=staging --workdir /tmp alpine:3.20 printenv APP_ENV
```

Các ví dụ xuống dòng bằng ký tự `\` ở cuối dòng dùng cú pháp shell POSIX (Linux/macOS); PowerShell không dùng `\` để tiếp tục dòng lệnh. Nếu muốn sử dụng đa nền tảng, ưu tiên viết lệnh thành một dòng.

## 6. Thực hành 2: tạo image có ENTRYPOINT và CMD

Ví dụ này cho phép người học quan sát cách **cùng một image** chạy dịch vụ HTTP ở nhiều cổng khác nhau.

Tạo thư mục dự án `http-args` và file `Dockerfile` như sau:

```dockerfile
FROM python:3.13-slim

WORKDIR /srv
RUN printf 'Hello from Docker image\n' > index.html

EXPOSE 8000
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

Giải thích:

- `WORKDIR /srv` tạo/chọn thư mục phục vụ tài liệu HTTP; `RUN` tạo file `index.html` trong image.
- `ENTRYPOINT` giữ cố định executable `python -m http.server`.
- `CMD` cung cấp các đối số mặc định `8000 --bind 0.0.0.0`.
- `EXPOSE 8000` chỉ là metadata về cổng dự kiến; **không publish cổng ra host**.
- Image `python:3.13-slim` là ví dụ thuận tiện; trong triển khai có yêu cầu tái lập cần khóa base image theo digest và cập nhật có kiểm soát.

### 6.1. Build và xem cấu hình image

Trong thư mục chứa Dockerfile:

```bash
docker build -t demo/http-args:1 .
docker image inspect demo/http-args:1 \
  --format 'ENTRYPOINT={{json .Config.Entrypoint}} CMD={{json .Config.Cmd}}'
```

Kết quả dự kiến có cấu trúc tương đương:

```text
ENTRYPOINT=["python","-m","http.server"] CMD=["8000","--bind","0.0.0.0"]
```

Cấu hình này nằm trong **image** trước khi có container. Docker Engine sẽ kết hợp metadata với tùy chọn của từng `docker run` để tạo tiến trình thực tế.

### 6.2. Chạy với đối số mặc định

```bash
docker run -d --rm --name http-default \
  -p 127.0.0.1:8080:8000 demo/http-args:1
docker ps
curl http://127.0.0.1:8080/
```

Kết quả HTTP mong đợi:

```text
Hello from Docker image
```

Tiến trình thực tế chạy `python -m http.server 8000 --bind 0.0.0.0`. Tùy chọn `-p 127.0.0.1:8080:8000` thuộc Docker: publish cổng 8000 của container ra địa chỉ loopback/cổng 8080 trên host. Nó **không thay đối số cổng** bên trong Python.

Trong Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; có thể dùng `curl.exe http://127.0.0.1:8080/` hoặc `Invoke-WebRequest` để thử.

### 6.3. Ghi đè CMD khi chạy cùng image

```bash
docker run -d --rm --name http-custom \
  -p 127.0.0.1:8081:9000 demo/http-args:1 \
  9000 --bind 0.0.0.0
curl http://127.0.0.1:8081/
```

Câu lệnh gồm hai nhóm:

- `-p 127.0.0.1:8081:9000`: tùy chọn của Docker, nối host port 8081 đến container port 9000.
- `9000 --bind 0.0.0.0`: thay danh sách `CMD` của image, được nối vào exec-form `ENTRYPOINT`.

Vì vậy lệnh cuối cùng bên trong container tương đương:

```text
python -m http.server 9000 --bind 0.0.0.0
```

Hai container `http-default` và `http-custom` chạy từ **cùng một image** và phục vụ trên hai cổng host khác nhau. Không cần sửa Dockerfile để thay một tham số được ứng dụng cho phép cấu hình lúc chạy.

Khi đã hoàn thành:

```bash
docker stop http-default http-custom
```

Do có `--rm`, Docker xóa hai container khi dừng; image vẫn còn.

## 7. Ghi đè ENTRYPOINT khi cần chạy chương trình khác

Đôi khi cần kiểm tra runtime trong image, xem phiên bản interpreter hoặc chạy một công cụ sửa lỗi mà **không** sử dụng executable mặc định. Docker cung cấp `--entrypoint`:

```bash
docker run --rm --entrypoint python demo/http-args:1 --version
```

Lúc này Docker sử dụng `python` làm executable mới và `--version` làm đối số:

```text
python --version
```

Lệnh trên không khởi động HTTP server. `--entrypoint` được đặt **trước `IMAGE`** vì nó là tùy chọn của Docker. Giá trị của `--entrypoint` chỉ xác định executable; không nên nhét cả chuỗi `"python --version"` vào giá trị này rồi mong Docker tự tách qua shell.

Khi `--entrypoint` ghi đè ENTRYPOINT, `CMD` mặc định của image không được giữ lại theo cách thông thường; nên **chỉ rõ các đối số cần thiết sau tên image**.

Ví dụ mở một shell bên trong container để kiểm tra filesystem:

```bash
docker run --rm -it --entrypoint /bin/sh demo/http-args:1
```

Image phải thực sự chứa executable `/bin/sh`. Với image tối giản hoặc *distroless*, có thể **không có shell**, và cách debug này sẽ thất bại. Khi đó cần dùng công cụ chẩn đoán phù hợp hoặc quan sát log/metadata, thay vì mặc định shell luôn tồn tại.

### 7.1. `--entrypoint` khác gì `docker exec`?

| Lệnh | Hành vi |
|---|---|
| `docker run --entrypoint ... IMAGE ...` | **Tạo container mới**, khởi động executable mới thay ENTRYPOINT của image. |
| `docker exec CONTAINER COMMAND ...` | **Tạo tiến trình bổ sung** trong một container đang chạy, không thay tiến trình chính hiện có. |

Ví dụ, sau khi có container `http-default` đang chạy:

```bash
docker exec http-default python --version
```

Lệnh này cho biết phiên bản Python trong container đang chạy nhưng không làm HTTP server đổi lệnh khởi động. Muốn đổi lệnh chính, thường phải **tạo container mới** từ image với cấu hình chạy tương ứng.

## 8. Khi nào lệnh khởi động quyết định container dừng?

Container có vòng đời gắn với **tiến trình chính**. Với image không dùng init trung gian, executable khởi động ở vị trí PID 1 trong PID namespace của container. Nếu nó hoàn thành hoặc gặp lỗi, container chuyển sang trạng thái `exited`.

```mermaid
flowchart TD
    A["docker run IMAGE ..."] --> B["Xác định ENTRYPOINT + CMD/ARG"]
    B --> C["Runtime khởi động tiến trình chính"]
    C --> D{"Tiến trình còn chạy?"}
    D -->|Có| E["Container running"]
    E --> D
    D -->|Không| F["Container exited"]
```

Ví dụ `docker run --rm alpine:3.20 echo hi` không tạo dịch vụ tồn tại lâu dài: `echo` in xong rồi thoát. Trái lại, HTTP server duy trì một vòng lặp nhận request nên container tiếp tục chạy.

Docker thường gửi `SIGTERM` cho tiến trình chính khi gọi `docker stop`, sau đó có thể gửi `SIGKILL` nếu hết thời gian chờ. Để nhận tín hiệu trực tiếp, ưu tiên exec-form ENTRYPOINT hoặc startup script dùng `exec`. Nếu ứng dụng có nhiều tiến trình con, có thể cân nhắc `docker run --init ...` để dùng init tối giản hỗ trợ chuyển tín hiệu và thu gom zombie.

Phải phân biệt:

- **`-d`**: detach Docker CLI khỏi terminal; không làm ứng dụng tự chạy nền bên trong container.
- **`-it`**: kết hợp mở stdin và cấp pseudo-TTY, thích hợp khi dùng shell tương tác.
- **`--restart`**: thiết lập chính sách restart của Docker cho container; không sửa lệnh thực thi.
- **`--rm`**: xóa container khi kết thúc; nên bỏ tùy chọn này khi cần giữ container lỗi để điều tra.

Không nên khởi động ứng dụng chính bằng `myserver &` rồi để shell thoát; container có thể dừng ngay cả khi bạn muốn server chạy lâu dài.

## 9. Truyền giá trị bằng đối số hay biến môi trường?

Cả **argv** và **environment** đều là đầu vào của tiến trình nhưng có vai trò khác:

| Cách truyền | Ví dụ | Đặc điểm |
|---|---|---|
| Đối số của ứng dụng | `docker run IMAGE --port 9000` | Thay CMD khi có ENTRYPOINT dạng exec; phụ thuộc CLI mà ứng dụng định nghĩa. |
| Biến môi trường | `docker run -e APP_ENV=staging IMAGE` | Docker đưa `APP_ENV` vào môi trường tiến trình; ứng dụng phải chủ động đọc biến này. |
| Working directory | `docker run --workdir /tmp IMAGE pwd` | Docker đặt thư mục làm việc trước khi chạy executable. |
| User chạy process | `docker run --user 10001:10001 IMAGE ...` | Docker yêu cầu chạy chương trình dưới UID/GID đã chọn, nếu có quyền với tệp cần dùng. |
| File cấu hình qua mount | `docker run --mount ... IMAGE --config /path` | Dữ liệu file đến từ mount, còn `--config` là đối số ứng dụng. |

Ví dụ hai cách:

```bash
# Đối số: truyền cổng thẳng cho http.server.
docker run --rm demo/http-args:1 9000 --bind 0.0.0.0

# Môi trường: Python in giá trị biến APP_ENV.
docker run --rm --entrypoint python -e APP_ENV=staging \
  demo/http-args:1 -c 'import os; print(os.getenv("APP_ENV"))'
```

Trong ví dụ thứ hai, `-e APP_ENV=staging` phải được đặt **trước image**, còn `-c ...` là đối số của executable `python` đã được chọn qua `--entrypoint`. Nếu một ứng dụng không đọc biến `APP_ENV`, việc đặt biến này không tự làm thay đổi hành vi của nó.

### 9.1. Quoting: shell của host và chương trình trong container

Trước khi Docker CLI nhận lệnh, **shell trên host** đã phân tách các đối số và có thể mở rộng biến môi trường. Sau đó Docker đưa danh sách đối số đã nhận vào cấu hình container. Nếu lệnh trong container gọi `sh -c`, mới có thêm một vòng phân tích cú pháp ở **shell trong container**.

Ví dụ trên Bash:

```bash
docker run --rm -e MESSAGE="Xin chao" alpine:3.20 \
  sh -c 'printf "%s\n" "$MESSAGE"'
```

Trong ví dụ này dấu nháy đơn bao quanh chương trình shell giúp `$MESSAGE` **không bị Bash của host mở rộng trước**; shell trong container mới đọc biến do Docker truyền vào.

Không có shell ở container khi dùng exec form thông thường, nên `"$MESSAGE"` trong argv sẽ không tự được biến thành giá trị của biến. Quoting trên Windows PowerShell và `cmd.exe` có những khác biệt về cách chuyển dấu nháy cho native executable; với command phức tạp nên thử trên đúng shell triển khai hoặc đưa logic vào script có thể kiểm thử được.

Không nên gửi password, access token hoặc private key bằng đối số dòng lệnh vì chúng có thể xuất hiện trong lịch sử shell, hệ thống quan sát tiến trình hoặc Docker metadata. Biến môi trường cũng có nguy cơ bị xem qua `docker inspect`/công cụ khác nếu không được bảo vệ; secrets nên được cung cấp bằng cơ chế phù hợp với nền tảng và quyền truy cập.

## 10. Kiểm tra Docker thực sự chạy lệnh nào

Có ba lớp thông tin cần so sánh khi một container chạy không như ý:

1. **Image mặc định**: `ENTRYPOINT`/`CMD` từ Dockerfile.
2. **Container đã tạo**: các override, biến môi trường, working directory và runtime options.
3. **Tiến trình thực tế**: executable đang chạy, PID, đối số và log.

### 10.1. Xem metadata của image

```bash
docker image inspect demo/http-args:1 \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
```

### 10.2. Xem cấu hình và tiến trình của container

Khi `http-default` đang chạy:

```bash
docker inspect http-default \
  --format 'Path={{.Path}} Args={{json .Args}}'
docker inspect http-default \
  --format 'Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
docker top http-default
docker logs --tail 30 http-default
```

`Path` và `Args` giúp thấy executable cùng danh sách đối số được Docker dùng khi khởi động container. `docker top` và `docker logs` cung cấp thêm bằng chứng về tiến trình và hành vi của ứng dụng. Cột `COMMAND` của `docker ps` có thể bị rút gọn nên không nên chỉ nhìn cột đó khi cần kiểm tra chính xác đối số.

Nếu container đã thoát, chạy `docker ps -a` và `docker inspect` để xem exit code và lỗi. Container chạy với `--rm` có thể đã bị xóa, vì thế khi tái hiện lỗi hãy cân nhắc **không dùng `--rm`** để giữ lại dữ liệu chẩn đoán.

### 10.3. Kiểm tra exit code

```bash
docker run --name one-shot alpine:3.20 sh -c 'exit 7'
docker inspect --format '{{.State.ExitCode}}' one-shot
docker rm one-shot
```

Kết quả inspect dự kiến là `7`, bởi tiến trình chính trả exit code 7. Ngoài các mã của ứng dụng, Docker CLI thường dùng `125` cho lỗi Docker/daemon, `126` khi lệnh được chỉ định không thể gọi, và `127` khi không tìm thấy executable. Phân tích log và thông điệp lỗi vẫn cần thiết để kết luận nguyên nhân.

## 11. Liên hệ với Docker Compose và quy trình triển khai

Khi dùng Compose, hai trường `command` và `entrypoint` cũng tương ứng với việc ghi đè `CMD` và `ENTRYPOINT` của image. Với image `demo/http-args:1` đã tạo:

```yaml
services:
  web:
    image: demo/http-args:1
    command: ["9000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8081:9000"
```

Compose giữ exec-form ENTRYPOINT từ image và dùng danh sách `command` làm đối số thay CMD, nên ứng dụng chạy ở cổng 9000 trong container. Trường `entrypoint` của Compose có thể thay executable mặc định; nếu đặt entrypoint khác, cần kiểm tra cả `command` tương ứng. Trong Compose, giá trị chuỗi của `command` không được tự hiểu giống shell-form `CMD` của Dockerfile, vì vậy khi cần shell hãy viết rõ `/bin/sh -c`.

Trong CI/CD, image nên được build/test một lần rồi triển khai nhất quán theo digest hoặc phiên bản đã phê duyệt. Các môi trường dev/staging/production có thể dùng **cùng nội dung image** nhưng chọn đối số runtime khác nhau, chẳng hạn cấu hình cổng hoặc chế độ chạy. Cần ghi rõ `ENTRYPOINT`, `CMD` và cách override trong tài liệu vận hành để người khác có thể tái hiện hành vi.

Khi thay `CMD` trong Dockerfile, cần build lại image mới và tạo container mới để nhận cấu hình. Đổi trực tiếp lệnh mặc định khi chạy bằng `docker run IMAGE ...` thì không cần build lại; nhưng **container đã được tạo trước đó không tự nhận các đối số mới**.

## 12. Những lỗi phổ biến và cách xử lý

| Hiện tượng | Lỗi thường gặp | Cách xác định và khắc phục |
|---|---|---|
| Docker báo `executable file not found` | Đặt Docker option sau image; executable sai tên hoặc image không có chương trình đó. | Kiểm tra vị trí `IMAGE`, tên binary trong image và `ENTRYPOINT` bằng `docker image inspect`. |
| Docker báo `unknown flag` từ ứng dụng | Đưa một Docker option như `-p` sau image nên nó trở thành đối số của ứng dụng. | Chuyển Docker options lên trước `IMAGE`; xem lệnh khởi động thực tế. |
| Thêm `9000` nhưng ứng dụng vẫn không bind như dự kiến | `9000` đã thay toàn bộ `CMD`, làm mất các đối số mặc định khác. | Truyền **đủ danh sách** tham số cần thiết, ví dụ `9000 --bind 0.0.0.0`. |
| `docker run IMAGE --help` lại in help của ứng dụng | Image có `ENTRYPOINT` nên `--help` là đối số của executable mặc định. | Đây có thể là hành vi đúng; dùng `--entrypoint` nếu muốn chạy công cụ khác. |
| `--entrypoint "sh -c"` báo không tìm thấy lệnh | Docker xem toàn bộ chuỗi là tên executable, không tự tách như shell. | Viết `--entrypoint sh IMAGE -c '...'` hoặc dùng script rõ ràng. |
| CMD có `$PORT` nhưng in nguyên ký tự | Exec form không tự thực hiện shell expansion. | Cho ứng dụng đọc biến môi trường hoặc gọi shell tường minh. |
| Container thoát ngay | Lệnh chính chạy xong, lỗi đối số, thiếu tệp hoặc quyền thực thi. | `docker ps -a`, `docker logs`, `docker inspect` và exit code; chạy foreground để quan sát. |
| Container không dừng gọn | Shell-form ENTRYPOINT giữ PID 1 và không chuyển tiếp tín hiệu cho ứng dụng. | Dùng exec form, `exec` trong entrypoint script, xử lý `SIGTERM`; cân nhắc `--init`. |
| HTTP server chạy nhưng không truy cập được | Cổng bên trong và port mapping không khớp, app bind loopback trong container, hoặc Docker options đặt sai. | Đối chiếu đối số `--port` của app với cổng container trong `-p HOST:CONTAINER` và log. |
| Override ENTRYPOINT mà startup lỗi | Executable mới không có trong image; CMD mặc định không còn phù hợp. | Xác minh đường dẫn chương trình, truyền đối số mới rõ ràng và kiểm tra image contents. |
| Cấu hình sửa rồi nhưng container cũ vẫn giữ hành vi trước | Container đã tạo vẫn có lệnh và đối số cũ. | Xem `docker inspect`; tạo container mới từ image/cấu hình muốn dùng. |

## 13. Bài tập tự kiểm tra

1. Với Dockerfile có `ENTRYPOINT ["echo"]` và `CMD ["hello"]`, kết quả của `docker run IMAGE world` là gì? Vì sao?
2. Với Dockerfile chỉ có `CMD ["echo","hello"]`, `docker run IMAGE echo bye` thay phần nào?
3. Với `ENTRYPOINT ["python","-m","http.server"]`, tại sao `docker run IMAGE 9000` có thể làm mất `--bind 0.0.0.0` đã khai báo trong CMD?
4. Muốn chạy `python --version` thay vì HTTP server trên image ví dụ, cần dùng `--entrypoint` thế nào?
5. Sự khác biệt giữa `-p 8080:8000` và đối số ứng dụng `8000` là gì? Hai giá trị được Docker hay Python xử lý?
6. Tại sao `CMD ["echo","$PORT"]` không tự in giá trị biến môi trường `PORT`?
7. Khi dùng một shell script làm ENTRYPOINT, câu lệnh `exec "$@"` giúp ích gì cho tín hiệu và PID 1?
8. Tại sao `docker exec` không thể thay lệnh khởi động chính của container đang chạy?
9. Muốn ghi lại chính xác lệnh thực thi và đối số từ một container đang lỗi, nên kiểm tra những trường nào của `docker inspect`?

### Đáp án định hướng

- Câu 1: chạy `echo world` vì `world` thay `CMD` rồi nối vào exec-form `ENTRYPOINT`.
- Câu 2: chạy `echo bye`; phần sau image thay toàn bộ CMD mặc định.
- Câu 3: Docker thay **cả danh sách CMD**, nên cần cung cấp đủ những đối số phải giữ.
- Câu 4: `docker run --rm --entrypoint python IMAGE --version`.
- Câu 5: `-p` là cấu hình publish port của Docker; `8000` là đối số để ứng dụng chọn cổng lắng nghe trong container.
- Câu 6: exec form không khởi tạo shell để mở rộng biến.
- Câu 7: `exec` thay thế shell bằng executable, giúp chương trình chính nhận tín hiệu trực tiếp; `"$@"` giữ ranh giới của từng đối số.
- Câu 8: `docker exec` khởi động tiến trình bổ sung; không sửa cấu hình đã dùng khi container được tạo.
- Câu 9: so sánh `Config.Entrypoint`, `Config.Cmd`, `Path`, `Args` và log/exit code thực tế.

Nắm rõ cú pháp `docker run` cùng cách ghép `ENTRYPOINT` và `CMD` giúp truyền đúng lệnh, đối số và cấu hình runtime, qua đó triển khai cùng một image cho nhiều môi trường mà vẫn dự đoán được tiến trình khởi động và cách xử lý sự cố.
