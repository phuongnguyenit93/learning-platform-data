# RUN để tạo nội dung image và CMD để khai báo lệnh mặc định

## 1. Hai chỉ thị giống một dòng lệnh nhưng thực thi ở hai thời điểm

Trong Dockerfile, `RUN` và `CMD` đều có thể chứa tên chương trình hoặc câu lệnh shell. Tuy nhiên, chúng phục vụ **hai giai đoạn khác nhau** trong vòng đời ứng dụng Docker:

- **`RUN` thực hiện công việc trong quá trình build image.** Nó thường dùng để cài thư viện, biên dịch mã, tạo thư mục hoặc chuẩn bị các tệp cần có trong filesystem của image. Khi bước build hoàn thành, builder lưu những thay đổi filesystem cần thiết vào image.
- **`CMD` khai báo lệnh hoặc đối số mặc định khi tạo và chạy container từ image.** Nó là cấu hình của image; chương trình được chỉ định chưa chạy khi chỉ thực hiện `docker build`. Docker dùng cấu hình này khi `docker run` khởi động container, trừ khi người dùng thay lệnh hoặc các thiết lập tương ứng.

Ví dụ ngắn:

```dockerfile
FROM alpine:3.20
WORKDIR /app

# Chạy lúc docker build: tạo file nằm trong image.
RUN printf 'Noi dung duoc tao khi build\n' > /app/message.txt

# Khai báo mặc định: chỉ chạy khi container được khởi động.
CMD ["cat", "/app/message.txt"]
```

Sau khi build, image có file `/app/message.txt` nhưng **chưa có container đang chạy lệnh `cat`**. Khi chạy image, Docker tạo container và chạy `cat /app/message.txt`. Lệnh in nội dung rồi kết thúc; container cũng dừng vì tiến trình chính đã thoát.

```mermaid
flowchart TD
    A["Dockerfile: FROM, WORKDIR, RUN, CMD"] --> B["docker build"]
    B --> C["RUN thực thi trong môi trường build"]
    C --> D["Image: filesystem layers + Config.Cmd"]
    D --> E["docker run IMAGE"]
    E --> F["Docker Engine tạo container"]
    F --> G["Chạy lệnh mặc định từ CMD, nếu không bị ghi đè"]
    G --> H["Tiến trình thực thi và kết thúc/duy trì dịch vụ"]
```

Mối liên hệ với kiến trúc Docker: Dockerfile mô tả cách **đóng gói ứng dụng**, image là artifact dùng để phân phối, còn container cung cấp môi trường chạy ứng dụng cùng tài nguyên, mạng và dữ liệu runtime. Phân biệt đúng `RUN`/`CMD` giúp xây image có thể tái lập, tối ưu layer và tránh nhầm lẫn khi khắc phục sự cố triển khai.

## 2. Bảng so sánh `RUN` và `CMD`

| Tiêu chí | `RUN` | `CMD` |
|---|---|---|
| Giai đoạn có hiệu lực | Khi **build image** | Khi **run container** |
| Mục đích | Tạo hoặc biến đổi nội dung image | Khai báo lệnh/đối số mặc định để khởi động |
| Thời điểm thực thi chương trình | Builder thực thi bước RUN nếu không sử dụng cache tương ứng | Runtime thực thi lệnh cuối được xác định từ CMD/ENTRYPOINT hoặc override |
| Thay đổi filesystem | Có thể tạo filesystem diff, được lưu trong image | Bản thân CMD **không thực thi lệnh** hay tạo filesystem diff trong build |
| Thông tin lưu vào image | Kết quả filesystem và bản ghi lịch sử build | Metadata cấu hình `Config.Cmd` (và bản ghi history liên quan) |
| Số lần sử dụng | Có thể có nhiều RUN; mỗi bước góp phần xây filesystem | Có thể khai báo nhiều CMD nhưng chỉ **CMD cuối cùng** có hiệu lực trong Dockerfile |
| Có thể ghi đè lúc chạy? | Kết quả đã nằm trong image, không bị thay bằng tham số sau IMAGE | Có thể thay CMD bằng `docker run IMAGE COMMAND [ARG...]` |
| Đầu ra tiêu chuẩn | Thường xuất hiện trong **build log** | Đầu ra của tiến trình lúc chạy đi vào terminal/logging subsystem tùy cấu hình |
| Cache | Có thể được BuildKit tái sử dụng, nên không nhất thiết chạy lại ở mọi build | Là cấu hình, không phải một bước chạy ứng dụng để cache |
| Thường dùng cho | Cài dependency, build binary, chuẩn bị assets, tạo user/thư mục | Chạy web server, worker, chương trình CLI hoặc truyền tham số mặc định |

Hai điều dễ nhầm:

1. `RUN` có thể chạy lệnh có thời gian lâu, nhưng **tiến trình đó không tiếp tục tồn tại như một service** sau khi builder kết thúc bước. Muốn ứng dụng phục vụ request, cần chương trình chính được khởi động lúc runtime.
2. `CMD` trông giống lệnh trong Dockerfile, nhưng là **dữ liệu cấu hình** cho lệnh khởi chạy; `docker build` không chạy chương trình bên trong CMD để kiểm tra ứng dụng có hoạt động.

## 3. `RUN` làm thay đổi image như thế nào?

Hãy xem:

```dockerfile
FROM alpine:3.20
WORKDIR /app
RUN mkdir -p /app/data
RUN printf 'hello\n' > /app/data/greeting.txt
RUN chmod 644 /app/data/greeting.txt
```

Trong quá trình build, builder thực hiện các bước RUN trong một môi trường build có filesystem từ các bước trước. Thay đổi còn lại sau một bước được ghi nhận trong đầu ra image. Kết quả ở ví dụ là image có thư mục `/app/data` và file `greeting.txt` với quyền phù hợp.

Một số đặc điểm cần nhớ:

- `RUN` có thể tạo tệp, đổi quyền, cài package và chạy compiler. **Kết quả filesystem được giữ lại**, còn tiến trình tạo ra kết quả không duy trì sau build.
- Lệnh `RUN` không được chạy trong container production mỗi lần start. Nếu cần một thao tác phải thực hiện ở mỗi lần khởi động, nó thuộc cơ chế runtime của ứng dụng/entrypoint, không phải bước RUN đã build.
- Lệnh `RUN` có thể được phục vụ từ cache. Khi kết quả được tái sử dụng, builder không nhất thiết thực thi lại lệnh ngay trong lần build hiện tại.
- Các mount đặc biệt của BuildKit, chẳng hạn cache mount và secret mount, có vòng đời riêng. Không phải mọi dữ liệu tạm hiện diện trong quá trình RUN đều được đưa vào filesystem layer kết quả.

### 3.1. RUN tạo lớp filesystem, CMD thường là metadata

Docker image hiện đại lưu filesystem dưới dạng các lớp thay đổi và lưu metadata cấu hình như `Cmd`, `Env`, `WorkingDir`, `User`. `RUN` có thể tạo một lớp filesystem có dữ liệu. `CMD` thường chỉ thay metadata nên bản ghi tương ứng trong `docker history` có kích thước bằng 0.

Không nên khẳng định “mỗi chỉ thị Dockerfile luôn tạo một lớp filesystem riêng”: các chỉ thị metadata như `CMD` không tạo filesystem diff, và hành vi xuất layer còn phụ thuộc builder/frontend. Những lệnh `RUN` không để lại thay đổi filesystem cũng có thể tạo kết quả diff rỗng.

### 3.2. Xóa file ở RUN sau không thu hồi dữ liệu của RUN trước

```dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/tmp/build-data.bin bs=1M count=5
RUN rm /tmp/build-data.bin
CMD ["echo", "ready"]
```

Ở filesystem hợp nhất của image, file đã bị xóa. Tuy nhiên, dữ liệu 5 MiB đã được ghi vào filesystem layer ở RUN trước có thể vẫn thuộc image. Layer xóa phía sau thường chỉ che file đó. Điều này có thể làm image lớn bất thường, đồng thời cực kỳ nguy hiểm nếu tệp bị xóa chứa bí mật.

Nên xử lý file tạm trong **cùng bước tạo nó** nếu không cần giữ lại:

```dockerfile
FROM alpine:3.20
RUN dd if=/dev/urandom of=/tmp/build-data.bin bs=1M count=5 \
    && rm /tmp/build-data.bin
CMD ["echo", "ready"]
```

Kết quả cuối bước RUN không còn file tạm để ghi vào lớp. Trong dự án thực tế, còn cần cân đối chiến lược cache và multi-stage build, thay vì gộp mọi lệnh vào một RUN không kiểm soát.

## 4. `CMD` không tạo file trong image lúc build

Với Dockerfile:

```dockerfile
FROM alpine:3.20
CMD ["sh", "-c", "printf 'runtime\n' > /tmp/result.txt"]
```

Thực hiện `docker build` **không tạo** `/tmp/result.txt` trong image. Lệnh shell chỉ được thực thi khi một container được chạy từ image và không bị thay CMD. File `/tmp/result.txt` khi đó nằm trong lớp ghi của container, trừ khi `/tmp` được mount bằng cơ chế khác.

Một cách kiểm chứng là tạo một container từ image, để CMD tạo file rồi kết thúc, sau đó dùng một container **mới** để kiểm tra:

```bash
docker build -t demo/runtime-file:1 .
docker run --rm demo/runtime-file:1
docker run --rm demo/runtime-file:1 sh -c \
  'test ! -f /tmp/result.txt && echo "Container moi khong co file cu"'
```

Ở lần chạy thứ hai, phần `sh -c ...` sau tên image **thay CMD mặc định**. Do đó, file `result.txt` từ container đầu tiên không xuất hiện trong container mới. Ví dụ giả định `/tmp` không được mount vào volume chia sẻ và image nền không có sẵn file cùng tên.

Sự khác biệt này giải thích vì sao:

- Dữ liệu trong `RUN` có thể được nhiều container tạo từ cùng image đọc được.
- Dữ liệu do CMD/ứng dụng ghi vào writable layer của **mỗi container** không tự đi vào image và thường mất khi container bị xóa.
- Muốn lưu dữ liệu runtime lâu dài cần volume, bind mount hoặc dịch vụ lưu trữ phù hợp.
- `docker restart` không chạy lại `RUN`. Nó khởi động lại tiến trình chính của **chính container đó** với cấu hình được lưu khi tạo container.

## 5. Dạng shell và dạng exec của `RUN`/`CMD`

Hai chỉ thị đều có thể dùng **shell form** hoặc **exec form**, nhưng ý nghĩa thời điểm vẫn khác nhau.

### 5.1. Shell form

```dockerfile
FROM alpine:3.20

# RUN: builder thực thi qua shell mặc định.
RUN echo "created during build" > /app.txt

# CMD: shell được dùng khi container chạy.
CMD echo "container started" && cat /app.txt
```

Trên Linux, shell form thường được thực thi qua `/bin/sh -c`. Vì vậy các toán tử `&&`, `|`, `>` và biểu thức `$VARIABLE` có thể được shell xử lý trong bối cảnh tương ứng:

- Với `RUN`, đó là **môi trường build**, bao gồm `ARG`, `ENV` và filesystem có sẵn tại bước build.
- Với `CMD`, đó là **môi trường runtime của container**, có các biến môi trường, mount và cấu hình được truyền khi chạy.

Shell form của CMD có thể tạo thêm shell đứng giữa Docker và tiến trình ứng dụng. Nếu shell giữ PID 1 mà không chuyển tiếp tín hiệu phù hợp, dịch vụ có thể không nhận `SIGTERM` như mong muốn.

### 5.2. Exec form

```dockerfile
FROM alpine:3.20
RUN ["sh", "-c", "echo created-at-build > /message.txt"]
CMD ["cat", "/message.txt"]
```

Exec form là **mảng JSON với dấu nháy kép**. Phần tử đầu xác định executable; các phần tử sau là đối số. Docker không tự gọi shell, nên khi cần `>` trong ví dụ RUN, ta phải chỉ định `sh -c` rõ ràng.

Ví dụ không thực hiện shell expansion:

```dockerfile
ENV MESSAGE=hello
CMD ["echo", "$MESSAGE"]
```

Chương trình `echo` nhận chuỗi nguyên văn `$MESSAGE`. Nếu ứng dụng cần dữ liệu từ biến môi trường, nên cho ứng dụng trực tiếp đọc biến; nếu cần shell, gọi shell tường minh và kiểm soát quoting/tín hiệu.

### 5.3. So sánh hai dạng với cùng mục đích

| Mục tiêu | Shell form | Exec form |
|---|---|---|
| Tạo file lúc build | `RUN echo hi > /a.txt` | `RUN ["sh", "-c", "echo hi > /a.txt"]` |
| Chạy một chương trình lúc runtime | `CMD python app.py` | `CMD ["python", "app.py"]` |
| Chạy nhiều lệnh lúc runtime | `CMD echo start && ./app` | `CMD ["/bin/sh", "-c", "echo start && exec ./app"]` |
| Đọc biến thông qua shell | `CMD echo "$MODE"` | `CMD ["/bin/sh", "-c", "echo \"$MODE\""]` |

Đối với dịch vụ cần chạy lâu dài, **exec-form CMD** thường rõ ràng hơn vì chương trình có thể trực tiếp nhận tín hiệu từ Docker khi không có init trung gian. Điều này không thay thế việc ứng dụng phải xử lý shutdown đúng cách.

## 6. Thực hành tự chứa: RUN chuẩn bị nội dung, CMD chạy HTTP server

Trong ví dụ này, ta build **một Docker image có nội dung HTML được tạo ở build time**. Khi chạy container, CMD khởi động HTTP server để phục vụ nội dung đó.

Tạo thư mục `run-cmd-demo` với đúng một file:

```text
run-cmd-demo/
└── Dockerfile
```

Nội dung Dockerfile:

```dockerfile
FROM python:3.13-slim

WORKDIR /app

# Build time: tạo nội dung mà server sẽ phục vụ.
RUN mkdir -p /app/public \
    && printf 'Xin chao tu RUN trong image\n' > /app/public/index.html

# Runtime: dùng user không phải root.
USER 10001:10001

# Metadata thông báo cổng ứng dụng dự kiến lắng nghe.
EXPOSE 8080

# Chỉ là cấu hình lệnh mặc định, chưa chạy lúc build.
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/app/public"]
```

Phân tích từng phần:

1. `FROM` chọn image nền đã có Python. Tag `3.13-slim` chỉ phục vụ ví dụ; trong CI/CD yêu cầu tái lập nên pin phiên bản/digest có kiểm soát.
2. `WORKDIR /app` thiết lập thư mục làm việc và có thể tạo thư mục đó nếu chưa tồn tại.
3. `RUN` tạo `/app/public/index.html`. Đây là sản phẩm build sẽ có sẵn trong image dù container chưa chạy.
4. `USER 10001:10001` cấu hình mặc định chạy ứng dụng dưới UID/GID không phải root; nội dung file tạo ở RUN vẫn đọc được qua quyền mặc định.
5. `EXPOSE 8080` khai báo cổng dự kiến. Nó **không tự publish** cổng trên Docker host.
6. `CMD` chọn chương trình Python HTTP server. Chỉ khi runtime tạo container và không ghi đè CMD, chương trình mới bắt đầu lắng nghe.

Đây là server thư viện chuẩn dùng để minh họa RUN/CMD và không phải web server production đầy đủ: chưa có TLS, xác thực, healthcheck ứng dụng hay cơ chế graceful shutdown chuyên biệt.

### 6.1. Build image và quan sát đầu ra

Mở terminal tại thư mục `run-cmd-demo`:

```bash
docker build --progress=plain -t demo/run-cmd:1 .
```

Dấu `.` là đường dẫn **build context**. Builder sẽ lấy Dockerfile trong context và chạy các bước cần thiết. Trong build log, bạn có thể thấy bước `RUN mkdir -p ... && printf ...` được thực hiện hoặc dùng cache nếu đã build trước đó.

**Sẽ không có HTTP server phục vụ tại cổng 8080 chỉ vì build thành công.** CMD mới là metadata để container dùng sau này.

Đọc image:

```bash
docker image ls demo/run-cmd
docker history --no-trunc demo/run-cmd:1
docker image inspect demo/run-cmd:1 \
  --format 'Cmd={{json .Config.Cmd}} User={{.Config.User}}'
```

Lệnh `history` thường cho thấy bản ghi RUN tạo file và bản ghi CMD với kích thước filesystem bằng 0; `inspect` cho biết chính xác mảng CMD đã được lưu. Nội dung dòng CREATED BY có thể khác nhau theo builder.

### 6.2. Chứng minh RUN đã tạo file, dù không chạy server

```bash
docker run --rm demo/run-cmd:1 cat /app/public/index.html
```

Kết quả dự kiến:

```text
Xin chao tu RUN trong image
```

Ở lệnh này, `cat /app/public/index.html` sau tên image **thay toàn bộ CMD** vì image không đặt ENTRYPOINT riêng. Docker không khởi động HTTP server. Lệnh `cat` đọc được file chứng minh nội dung `RUN` đã được đóng gói vào image.

### 6.3. Chạy lệnh mặc định để phục vụ HTTP

```bash
docker run -d --rm --name run-cmd-web \
  -p 127.0.0.1:8080:8080 \
  demo/run-cmd:1
docker ps --filter name=run-cmd-web
docker logs run-cmd-web
curl http://127.0.0.1:8080/
```

Kết quả HTTP mong đợi:

```text
Xin chao tu RUN trong image
```

Ở đây:

- Docker dùng CMD từ image để chạy `python -m http.server ...`.
- Python lắng nghe `0.0.0.0:8080` trong network namespace của container.
- `-p 127.0.0.1:8080:8080` publish cổng container ra địa chỉ loopback của host để thử nghiệm cục bộ.
- Lệnh `RUN` **không được thực thi lại** ở lần chạy container này.

Nếu dùng Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; hãy dùng `curl.exe http://127.0.0.1:8080/` hoặc `Invoke-WebRequest`. Các lệnh nhiều dòng sử dụng ký tự `\` để nối dòng theo POSIX shell (Linux/macOS); trong PowerShell có thể viết thành một dòng.

Khi đã quan sát xong:

```bash
docker stop run-cmd-web
```

Vì có `--rm`, container được xóa sau khi dừng; image `demo/run-cmd:1` vẫn còn. Nếu container không chạy do trùng cổng/tên, kiểm tra `docker ps -a` và cổng host trước khi thử lại. Với container `--rm`, log/metadata của container đã bị xóa sau khi dừng, nên trong tình huống điều tra lỗi hãy tạm bỏ `--rm`.

### 6.4. Ghi đè CMD mà không rebuild

```bash
docker run --rm demo/run-cmd:1 python --version
docker run --rm demo/run-cmd:1 sh -c 'pwd && ls -l /app/public'
```

Cả hai lệnh tạo container từ **cùng image**, nhưng thay CMD để chạy một chương trình khác. Kết quả file trong image vẫn được giữ nguyên. Lệnh `docker restart` một container đã tạo trước đó không tự thay CMD của nó; muốn đổi lệnh khởi động cần tạo container mới với override phù hợp.

## 7. Khi image có cả `ENTRYPOINT` và `CMD`

Một Dockerfile có thể khai báo executable chính bằng `ENTRYPOINT` và dùng `CMD` để cung cấp **đối số mặc định**.

```dockerfile
FROM python:3.13-slim
ENTRYPOINT ["python", "-m", "http.server"]
CMD ["8000", "--bind", "0.0.0.0"]
```

Nếu chạy:

```bash
docker run --rm demo/http-entry:1
```

Docker sử dụng exec-form ENTRYPOINT và CMD tương đương chương trình:

```text
python -m http.server 8000 --bind 0.0.0.0
```

Nếu truyền đối số sau image:

```bash
docker run --rm demo/http-entry:1 9000 --bind 0.0.0.0
```

Docker **thay toàn bộ CMD mặc định** bằng danh sách `9000 --bind 0.0.0.0`, rồi nối danh sách đó vào exec-form ENTRYPOINT. Không có cơ chế tự thay riêng giá trị `8000` và giữ các phần tử CMD cũ còn lại.

Lưu ý: hai lệnh dùng image `demo/http-entry:1` chỉ minh họa ngữ nghĩa của Dockerfile thứ hai; muốn chạy thực tế phải lưu Dockerfile và build image tương ứng. Các server chạy foreground sẽ tiếp tục cho tới khi được dừng bằng `Ctrl+C`, `docker stop` hoặc cơ chế khác tùy cách chạy.

Nếu image chỉ có `CMD` và không có `ENTRYPOINT`, `docker run IMAGE [COMMAND] [ARG...]` thay toàn bộ command mặc định. Nếu muốn đổi executable ENTRYPOINT của image, dùng `docker run --entrypoint PROGRAM IMAGE ARG...`; đây là tùy chọn Docker, cần đặt trước `IMAGE`.

**Kết luận thiết kế:** `RUN` chuẩn bị nội dung cần thiết của image; `ENTRYPOINT` có thể giữ executable ổn định; `CMD` cung cấp lệnh hoặc bộ đối số mặc định để người vận hành dễ ghi đè khi chạy.

## 8. Cache và thứ tự RUN ảnh hưởng tốc độ build

BuildKit và các Docker builder hiện đại có thể sử dụng cache để tránh chạy lại những bước đã có kết quả phù hợp. Vì vậy câu “RUN thực thi khi build” cần hiểu là **RUN thuộc giai đoạn build**, nhưng builder có thể tái sử dụng kết quả của bước thay vì thực thi nó trong mỗi lần build.

Ví dụ điển hình của dự án Python có dependency:

```dockerfile
FROM python:3.13-slim
WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
CMD ["python", "app.py"]
```

Đặt `COPY requirements.txt` và `RUN pip install` trước `COPY app.py` giúp khi sửa riêng mã ứng dụng, builder có cơ hội sử dụng cache cài package nếu dependency và các đầu vào liên quan không đổi.

Nếu đảo ngược thành `COPY . .` rồi mới cài dependency, một thay đổi nhỏ trong source có thể làm cache của bước cài package bị vô hiệu hóa thường xuyên hơn.

### 8.1. Cache không đồng nghĩa lệnh luôn chạy lại để cập nhật dữ liệu bên ngoài

Với:

```dockerfile
RUN apt-get update && apt-get install -y ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Khi có cache hit, builder có thể không gọi mạng hoặc package manager. Vì vậy cần có chiến lược cập nhật image nền, khóa/kiểm soát dependency và chủ động làm mới cache khi yêu cầu nhận bản vá. Chạy `docker build --no-cache` là một cách buộc các bước build được đánh giá lại, nhưng không thay thế việc quản lý nguồn gói và pin image nền.

Lệnh `RUN` cài package thường nên kết hợp update/install/cleanup trong **cùng một bước**, giúp tránh để lại dữ liệu cache package không cần thiết ở layer trước. Tùy nền tảng, BuildKit còn có `RUN --mount=type=cache` để dùng cache phục vụ build mà không đưa toàn bộ cache đó vào filesystem layer cuối.

### 8.2. CMD thay đổi thì RUN có cần chạy lại?

Giả sử image đã có `CMD ["python", "app.py"]` và chỉ sửa thành `CMD ["python", "-u", "app.py"]`. Thay đổi này chủ yếu nằm ở **metadata**; nếu các bước trước vẫn có cache phù hợp, builder thường có thể tái sử dụng filesystem đã tạo bởi RUN/COPY. Image ID có thể thay đổi vì cấu hình thay đổi, nhưng không có nghĩa mọi lớp filesystem đều được tạo lại.

Với image đã được triển khai, sửa Dockerfile rồi build lại **không tự thay lệnh của container đang chạy**. Cần tạo container mới hoặc dùng cơ chế rollout/recreate của Compose/orchestrator.

## 9. Những lỗi phổ biến khi chọn sai RUN hoặc CMD

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh/khắc phục |
|---|---|---|
| Build thành công nhưng không thấy web server chạy | `CMD` chưa thực thi ở build time | Chạy container bằng `docker run`, kiểm tra log và cổng publish |
| Build bị treo ở `RUN python app.py` | Chạy ứng dụng server vô hạn trong bước build | Đưa lệnh phục vụ sang `CMD`/`ENTRYPOINT`; RUN chỉ dùng để chuẩn bị image |
| Container thoát ngay | CMD chạy chương trình một lần như `echo`/`cat`, hoặc ứng dụng lỗi | Xem `docker ps -a`, `docker logs` và `State.ExitCode` |
| Tệp có từ RUN nhưng không thấy tệp tạo khi chạy ở container mới | Tệp runtime chỉ ở writable layer của container cũ | Dùng volume/bind mount cho dữ liệu cần bền vững |
| Thêm `CMD ["echo", "$PORT"]` mà in literal `$PORT` | Exec form không tự mở rộng biến môi trường | Ứng dụng đọc env hoặc gọi shell tường minh |
| `CMD ["python app.py"]` báo executable not found | Cả chuỗi bị coi là tên một executable | Viết `CMD ["python", "app.py"]` |
| Viết nhiều CMD nhưng chỉ CMD cuối hoạt động | Dockerfile chỉ có một CMD cuối cùng có hiệu lực | Gộp cấu hình lệnh cần thiết hoặc dùng ENTRYPOINT/CMD đúng mục đích |
| `docker run IMAGE --port 9000` không hoạt động | Image có/không có ENTRYPOINT theo cách khác mong đợi | Xem `Config.Entrypoint`/`Config.Cmd`; kiểm tra cách override |
| Image lớn dù đã `RUN rm` xóa file tải về | Nội dung vẫn nằm trong filesystem layer trước | Xóa ngay trong cùng RUN hoặc dùng multi-stage build |
| RUN không thực thi lại khi build | Cache hit | Xem log BuildKit và cơ chế cache; chỉ làm mới khi thực sự cần |
| Image đã thay CMD nhưng container vẫn chạy command cũ | Container có cấu hình được chốt lúc tạo | Recreate container từ image mới |
| Docker báo permission denied khi CMD ghi file | `USER` runtime khác chủ sở hữu/quyền tệp được tạo bởi RUN | Kiểm tra quyền ở build time và user/mount lúc chạy, tránh chạy root tùy tiện |

### 9.1. Bộ lệnh quan sát thích hợp

```bash
# Quan sát lịch sử build, phân biệt RUN và các chỉ thị metadata.
docker history --no-trunc demo/run-cmd:1

# Xem cấu hình lệnh được lưu trong image.
docker image inspect demo/run-cmd:1 \
  --format 'Cmd={{json .Config.Cmd}} Entrypoint={{json .Config.Entrypoint}}'

# Xem tiến trình/log của container đang chạy.
docker ps -a
docker logs run-cmd-web
docker inspect run-cmd-web \
  --format 'Path={{.Path}} Args={{json .Args}} Status={{.State.Status}}'
```

Hai lệnh kiểm tra container chỉ dùng được nếu container `run-cmd-web` còn tồn tại. Vì ví dụ ban đầu bật `--rm`, sau khi dừng thì container bị xóa và các lệnh `logs`/`inspect` dành cho container đó không còn hoạt động. Khi điều tra lỗi, tạo container **không dùng `--rm`** để giữ bằng chứng.

## 10. Bảo mật và độ tin cậy khi viết RUN/CMD

RUN và CMD có thể ảnh hưởng đến bảo mật ở **hai giai đoạn khác nhau**:

- **Build time:** RUN có thể tải phần mềm từ mạng, chạy script, cài dependency hoặc vô tình ghi credentials vào layer/log. Nên giới hạn nguồn tải, pin dependency, cập nhật base image và kiểm tra artifact sau build.
- **Runtime:** CMD khởi động tiến trình có quyền, network và filesystem theo cấu hình container. Nên chạy non-root khi khả thi, hạn chế capability/mount, thiết lập resource limit và kiểm tra ứng dụng lắng nghe đúng interface/cổng.

Ví dụ **không nên** lưu một secret trong Dockerfile:

```dockerfile
# Ví dụ cần tránh: giá trị nhạy cảm có thể lưu trong metadata/layer.
ENV API_KEY=do-not-put-real-secrets-here
RUN echo "$API_KEY" > /app/key.txt
```

Xóa `/app/key.txt` bằng một RUN sau đó vẫn có thể để dữ liệu ở layer trước. Cần dùng cơ chế truyền secret trong lúc build mà không lưu nội dung vào image, ví dụ secret mount của BuildKit:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token \
    test -s /run/secrets/build_token
CMD ["echo", "build completed"]
```

Ở đây secret được mount tạm vào môi trường RUN và không được sao chép vào filesystem layer kết quả, trừ khi lệnh chạy chủ động ghi/tiết lộ nội dung. Builder/CI phải cung cấp secret thông qua kênh an toàn; vẫn cần kiểm tra log và chính sách truy cập. Các giá trị `ARG`/`ENV` không phải nơi phù hợp để chứa secret.

Với CMD, tránh đưa token/mật khẩu trực tiếp vào chuỗi command line vì tham số có thể bị lộ qua thông tin tiến trình, Docker metadata hoặc hệ thống quan sát. Truyền cấu hình runtime có phân quyền phù hợp, và để ứng dụng nhận tín hiệu dừng nhằm tránh mất dữ liệu khi deploy/rollback.

## 11. RUN và CMD trong multi-stage build, BuildKit và Compose

Multi-stage Dockerfile có thể dùng `RUN` để build chương trình ở **stage build**, còn stage cuối dùng `CMD` hoặc `ENTRYPOINT` để chạy artifact:

```dockerfile
FROM golang:1.23 AS builder
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /out/server .

FROM alpine:3.20
COPY --from=builder /out/server /usr/local/bin/server
USER 10001:10001
CMD ["/usr/local/bin/server"]
```

Đây là ví dụ cấu trúc; dự án thực tế cần xác minh binary tương thích kiến trúc/runtime và khóa phiên bản dependency. `RUN go build` chỉ thực hiện khi build stage, còn `CMD ["/usr/local/bin/server"]` chỉ có hiệu lực lúc tạo container từ image cuối. Multi-stage giảm nhu cầu đưa compiler/source và công cụ build vào runtime image.

Trong Docker Compose, `build:` chỉ định cách build image, còn `command:` có thể **ghi đè CMD** khi tạo container:

```yaml
services:
  web:
    build: .
    command: ["python", "-m", "http.server", "9000", "--bind", "0.0.0.0", "--directory", "/app/public"]
    ports:
      - "127.0.0.1:8081:9000"
```

Ví dụ này giả định Compose file dùng Dockerfile của phần thực hành. Compose `command` thay CMD để web server phục vụ tại cổng 9000; Docker Engine publish cổng này ra host 8081. Thay `command` không chạy lại `RUN`. Nếu Dockerfile, source hoặc dependency thay đổi, phải rebuild image và recreate container theo quy trình phát hành phù hợp.

## 12. Câu hỏi tự kiểm tra

1. Tại sao `docker build` chạy thành công một Dockerfile có `CMD ["python", "app.py"]` nhưng vẫn chưa có HTTP server đang lắng nghe?
2. `RUN mkdir -p /app/data` và `CMD ["mkdir", "-p", "/app/data"]` khác nhau ở thời điểm nào, dữ liệu lưu ở đâu và có được dùng lại giữa các container không?
3. Vì sao `RUN apk add ...` chỉ cần thuộc build time, còn ứng dụng phục vụ request phải thuộc CMD/ENTRYPOINT lúc runtime?
4. Nếu Dockerfile có ba chỉ thị `RUN` và hai chỉ thị `CMD`, những chỉ thị nào có hiệu lực trong image cuối cùng?
5. Với exec-form CMD, tại sao `CMD ["echo", "$MODE"]` không tự in giá trị biến môi trường `MODE`?
6. Khi chạy `docker run demo/run-cmd:1 cat /app/public/index.html`, Docker dùng CMD mặc định để khởi động HTTP server hay dùng lệnh nào?
7. Vì sao file được tạo trong `RUN` đầu tiên rồi xóa bằng `RUN` thứ hai có thể vẫn chiếm dung lượng image?
8. Sửa CMD của Dockerfile rồi `docker build` lại có tự đổi command của container đang chạy không?
9. Khi image có exec-form ENTRYPOINT, các đối số sau IMAGE trong `docker run` thay thế phần nào? Docker ghép chúng với ENTRYPOINT thế nào?
10. Làm sao phân biệt output của RUN trong build log với stdout/stderr của ứng dụng do CMD khởi động?
11. Vì sao không nên chèn mật khẩu vào RUN, ENV hoặc CMD, kể cả khi dự định xóa file tạm ở bước sau?
12. Trong Compose, `command` tác động đến CMD hay kết quả filesystem của RUN?

### Gợi ý đối chiếu

- **Câu 1–3:** RUN thuộc build time, tạo artifact và tệp cần cho image; CMD chỉ khai báo lệnh mặc định để Docker khởi động khi run container.
- **Câu 4–5:** Mỗi RUN có thể góp phần tạo filesystem; chỉ CMD cuối có hiệu lực. Exec form không tự gọi shell để mở rộng biến.
- **Câu 6–7:** `cat` sau IMAGE thay CMD của image không có ENTRYPOINT; file ở layer cũ vẫn tồn tại dù bị đánh dấu xóa ở layer sau.
- **Câu 8–9:** Container đã tạo không tự đổi command khi image thay đổi. Với exec-form ENTRYPOINT, runtime args thay toàn bộ CMD rồi nối vào ENTRYPOINT.
- **Câu 10–12:** Log build và log runtime là hai nguồn khác nhau; secret phải được quản lý theo từng giai đoạn. Compose `command` ghi đè cấu hình chạy, không thay nội dung đã build bởi RUN.

Khi nắm chắc sự khác biệt giữa **RUN tạo filesystem image** và **CMD khai báo cách container bắt đầu chạy**, người học có thể thiết kế Dockerfile dễ bảo trì, tiết kiệm dung lượng, tránh rò rỉ dữ liệu build và chẩn đoán đúng nguyên nhân khi ứng dụng không khởi động như mong đợi.
