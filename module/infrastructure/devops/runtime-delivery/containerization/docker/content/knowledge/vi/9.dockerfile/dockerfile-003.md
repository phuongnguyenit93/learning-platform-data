# WORKDIR và đường dẫn làm việc trong các chỉ thị tiếp theo

`WORKDIR` trong Dockerfile **đặt thư mục làm việc hiện tại trong filesystem của image**. Sau chỉ thị này, Docker dùng thư mục đã chọn để thực hiện các lệnh `RUN`, giải quyết **đích tương đối** của `COPY` và `ADD`, đồng thời làm working directory mặc định của tiến trình chạy qua `CMD` hoặc `ENTRYPOINT`. Một dòng `WORKDIR` thường ngắn, nhưng sai đường dẫn có thể khiến image build thành công mà ứng dụng không tìm thấy tệp lúc chạy.

Ví dụ:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
COPY index.html ./index.html
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Ở đây `COPY` đặt tệp tại **`/srv/web/index.html` bên trong image**. Khi container khởi động, Python được chạy với current working directory là `/srv/web`; vì `http.server` mặc định phục vụ thư mục hiện tại, nó có thể trả trang HTML đó.

Bài thuộc chương **Dockerfile** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Hiểu rõ `WORKDIR` giúp đóng gói ứng dụng bằng Dockerfile và BuildKit, xử lý tình huống Docker Compose ghi đè cấu hình chạy, chuẩn bị các build stage đúng đường dẫn, kiểm soát quyền filesystem và giải quyết lỗi khi vận hành container.

## 1. WORKDIR thực hiện điều gì?

Cú pháp cơ bản:

```dockerfile
WORKDIR /duong/dan/tuyet/doi
WORKDIR duong/dan/tuong/doi
```

Những nguyên tắc quan trọng:

1. `WORKDIR` xác định current working directory cho các **chỉ thị Dockerfile ở phía sau** có sử dụng khái niệm thư mục làm việc.
2. Nếu đường dẫn chưa tồn tại, builder **tạo thư mục cần thiết**, kể cả khi phía sau chưa có `RUN` hoặc `COPY`.
3. Đây là **chỉ thị của Dockerfile**, không phải một lệnh `cd` gửi vào shell. Nó cập nhật cấu hình working directory của image kết quả.
4. `WORKDIR` có thể xuất hiện nhiều lần. Đường dẫn tuyệt đối chọn vị trí mới; đường dẫn tương đối được nối vào working directory hiện tại.
5. Trong multi-stage build, mỗi `FROM` tạo một stage có cấu hình nền riêng; `WORKDIR` của stage cũ **không tự truyền** sang stage mới.

Hãy phân biệt ba loại đường dẫn:

| Đường dẫn | Nó nằm ở đâu? | Ví dụ |
| --- | --- | --- |
| Thư mục hiện tại trên host | Nơi terminal đang chạy lệnh `docker build` | `/home/dev/project` |
| Build context | Nguồn tệp builder được cấp quyền đọc khi build | Dấu `.` ở cuối `docker build -t demo .` |
| `WORKDIR` trong image | Cwd của bước build và mặc định của container | `/srv/web`, `/app` |

`WORKDIR /app` **không chuyển terminal trên host** sang `/app`; nó chỉ tác động đến filesystem/ngữ cảnh thực thi của image và container.

## 2. Đường dẫn tuyệt đối, tương đối và WORKDIR nhiều lần

### 2.1. Đường dẫn tuyệt đối

```dockerfile
FROM alpine:3.21
WORKDIR /workspace
RUN pwd
```

Đầu ra của `RUN pwd` trong quá trình build:

```text
/workspace
```

Dấu `/` đầu tiên làm đường dẫn có nghĩa tuyệt đối trong filesystem Linux của image, **không phải thư mục tuyệt đối của máy đang gõ lệnh Docker**.

### 2.2. Đường dẫn tương đối nối tiếp WORKDIR trước

```dockerfile
FROM alpine:3.21
WORKDIR /workspace
WORKDIR services
WORKDIR api
RUN pwd
```

Các bước chọn thư mục lần lượt là:

```text
/workspace
/workspace/services
/workspace/services/api
```

Đường dẫn `services` và `api` không có `/` mở đầu nên được nối vào thư mục hiện tại. Ngược lại, nếu thêm `WORKDIR /tmp`, working directory thành **`/tmp`**, không phải `/workspace/services/api/tmp`.

### 2.3. Vì sao nên khai báo WORKDIR tuyệt đối sớm?

Một base image có thể đã khai báo `WORKDIR`. Ví dụ:

```dockerfile
FROM some-base:version
WORKDIR project
COPY . .
```

Nếu base image đang có current working directory là `/opt`, kết quả sẽ là `/opt/project`. Khi đổi phiên bản base image, thư mục mặc định có thể thay đổi và khiến đích `COPY` bất ngờ.

Cách rõ ràng hơn:

```dockerfile
FROM some-base:version
WORKDIR /opt/project
COPY . .
```

Với mỗi stage trong Dockerfile dùng Linux containers, nên chọn một đường dẫn tuyệt đối dễ nhận diện để giảm sự phụ thuộc vào metadata của base image.

### 2.4. Biến môi trường trong WORKDIR

```dockerfile
FROM alpine:3.21
ENV APP_HOME=/opt/demo
WORKDIR $APP_HOME/src
RUN pwd
```

`RUN pwd` in `/opt/demo/src`. Dockerfile hỗ trợ mở rộng **biến môi trường được khai báo trước** trong `WORKDIR`. Hãy dùng biến xác định rõ ràng; việc mở rộng giá trị là quy tắc của Dockerfile builder, không phải thao tác `cd` của shell trên host.

## 3. Những chỉ thị chịu ảnh hưởng của WORKDIR

| Chỉ thị | WORKDIR ảnh hưởng như thế nào? | Ví dụ với `WORKDIR /app` |
| --- | --- | --- |
| `RUN` | Lệnh build chạy tại working directory hiện tại | `RUN pwd` in `/app` |
| `COPY` | Đích tương đối được giải quyết theo WORKDIR | `COPY main.py ./` đặt `/app/main.py` |
| `ADD` | Đích tương đối được giải quyết theo WORKDIR | `ADD config.txt ./` đặt `/app/config.txt` |
| `CMD` | Tiến trình khi container chạy nhận cwd mặc định | `CMD ["python", "main.py"]` tìm `main.py` từ `/app` nếu dùng đường dẫn tương đối |
| `ENTRYPOINT` | Tiến trình chính khi khởi chạy nhận cwd mặc định | `ENTRYPOINT ["./server"]` chạy `/app/server` |
| `WORKDIR` tiếp theo | Có thể nối đường dẫn tương đối | `WORKDIR lib` thành `/app/lib` |

`WORKDIR` không làm mọi đường dẫn trong Dockerfile thành đường dẫn tương đối; **đường dẫn nguồn của `COPY` thông thường xuất phát từ build context**, không từ WORKDIR.

### 3.1. RUN cd không tồn tại sang RUN tiếp theo

```dockerfile
FROM alpine:3.21
WORKDIR /app
RUN pwd
RUN cd /tmp && pwd
RUN pwd
```

Các lần `pwd` in lần lượt:

```text
/app
/tmp
/app
```

Lệnh `cd /tmp` thay directory của **shell đang chạy trong một chỉ thị RUN**, không cập nhật metadata WORKDIR. Đến `RUN` kế tiếp, builder bắt đầu một tiến trình mới với working directory đã khai báo.

Muốn thay đổi cwd cho tất cả bước phía sau, viết `WORKDIR /tmp`. Muốn chỉ một bước hoạt động trong thư mục khác, `RUN cd /tmp && command` vẫn phù hợp.

### 3.2. CMD và ENTRYPOINT thực thi lúc runtime

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/app
COPY main.py ./
CMD ["python", "main.py"]
```

`CMD` **không chạy `main.py` lúc build**. Nó lưu command mặc định cho thời điểm Docker tạo/chạy container. Lúc đó tiến trình Python nhận cwd ban đầu là `/srv/app`.

Tương tự, với:

```dockerfile
WORKDIR /opt/app
ENTRYPOINT ["./server"]
```

đường dẫn tương đối `./server` được tìm từ `/opt/app`. Dùng `ENTRYPOINT ["/opt/app/server"]` để chỉ trực tiếp đường dẫn tuyệt đối cho executable khi cần. Dù dùng đường dẫn tuyệt đối, **các file tương đối được chính ứng dụng mở** vẫn có thể phụ thuộc cwd.

Ứng dụng có thể tự gọi `chdir` sau khi khởi chạy; `WORKDIR` chỉ xác định **giá trị ban đầu**, không cố định cwd của mọi tiến trình mãi mãi.

## 4. COPY: nguồn từ build context, đích tính theo WORKDIR

```mermaid
flowchart LR
    H["Thư mục dự án trên host<br/>build context"] -->|"COPY nguồn: index.html"| B["Docker builder"]
    W["WORKDIR /srv/web<br/>trong image"] -->|"COPY đích: ./index.html"| B
    B --> I["Image<br/>/srv/web/index.html"]
    I --> R["Container<br/>cwd mặc định /srv/web"]
```

Giả sử thư mục dự án:

```text
web-project/
├── Dockerfile
├── index.html
└── assets/
    └── style.css
```

Dockerfile:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
COPY index.html ./
COPY assets/ ./assets/
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Khi đứng tại `web-project` và chạy `docker build -t demo-web:1.0 .`, dấu `.` cuối lệnh chỉ **build context** là thư mục dự án. Các nguồn `index.html` và `assets/` được giải quyết từ context đó.

| Chỉ thị | Source ở host/build context | Destination trong image |
| --- | --- | --- |
| `COPY index.html ./` | `web-project/index.html` | `/srv/web/index.html` |
| `COPY assets/ ./assets/` | `web-project/assets/` | `/srv/web/assets/` |
| `COPY index.html renamed.html` | `web-project/index.html` | `/srv/web/renamed.html` |
| `COPY index.html /tmp/index.html` | `web-project/index.html` | `/tmp/index.html` |

Điểm quan trọng:

- **Source** của `COPY` thông thường nằm trong build context; builder có xét tệp `.dockerignore`.
- **Destination** tương đối được đặt theo `WORKDIR`; destination tuyệt đối bắt đầu bằng `/` không phụ thuộc `WORKDIR`.
- Dấu `/` ở đích và việc source là file hay thư mục có quy tắc riêng. Để tạo thư mục chứa nội dung, hãy ghi đường dẫn đích rõ ràng, ví dụ `./assets/`.
- `WORKDIR` **không cho phép `COPY` đọc tệp tùy ý nằm ngoài build context**.

### 4.1. Hiểu đúng COPY . .

```dockerfile
WORKDIR /app
COPY . .
```

Dấu `.` **thứ nhất** là nguồn (nội dung build context); dấu `.` **thứ hai** là đích, được tính từ `WORKDIR /app`. Tệp được đưa vào `/app` trong image, không phải thư mục `/app` của host.

`COPY . .` có thể làm image chứa tệp không cần thiết như `.git`, cache, log, artifact và cả secret nếu không loại trừ đúng. Dùng `.dockerignore`, ưu tiên copy chọn lọc và truyền bí mật bằng cơ chế secret được hỗ trợ của builder. **Không copy secret vào layer rồi `RUN rm` ở layer sau** vì dữ liệu vẫn có thể còn trong layer cũ.

### 4.2. Dockerfile path khác build context path

Nếu từ thư mục cha chạy:

```bash
docker build -f web-project/Dockerfile -t demo-web:1.0 .
```

context là thư mục cha. Do đó `COPY index.html ./` tìm `index.html` **tại gốc context cha**, không tự tìm trong thư mục chứa Dockerfile. Nếu tệp chỉ nằm trong `web-project`, build có thể báo `not found`.

Lệnh đúng để dùng `web-project` làm context:

```bash
docker build -f web-project/Dockerfile -t demo-web:1.0 web-project
```

Tham số `-f` chỉ **vị trí Dockerfile**, còn tham số cuối chọn **build context**. `WORKDIR` không làm thay đổi quy tắc này.

## 5. Thực hành: xác minh WORKDIR lúc build và khi chạy

Điều kiện: Docker Engine hoạt động, có quyền chạy Docker CLI, image Python phù hợp với môi trường Linux containers và cổng `18080` trên host chưa bị chiếm.

### Bước 1. Tạo dự án nhỏ

```text
workdir-demo/
├── Dockerfile
└── index.html
```

Nội dung `index.html`:

```html
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>WORKDIR demo</title></head>
  <body><h1>Trang duoc phuc vu tu /srv/web</h1></body>
</html>
```

Nội dung `Dockerfile`:

```dockerfile
FROM python:3.13-alpine
WORKDIR /srv/web
COPY index.html ./index.html
RUN pwd && test -f ./index.html
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
```

Trong ví dụ, `RUN pwd` xác nhận cwd trong quá trình build, `test -f` xác nhận file nằm đúng nơi. `EXPOSE` là metadata mô tả cổng; cần `-p` để publish từ host.

### Bước 2. Build và inspect image

Trong thư mục `workdir-demo`:

```bash
docker build -t workdir-demo:1.0 .
docker image inspect -f 'WorkDir={{.Config.WorkingDir}}' workdir-demo:1.0
```

Dự kiến:

```text
WorkDir=/srv/web
```

Nếu builder đã có cache, bước `RUN pwd` có thể không chạy lại; metadata image vẫn cho biết WORKDIR cuối cùng.

### Bước 3. Tạo container và kiểm tra cwd

```bash
docker run -d \
  --name workdir-demo \
  -p 127.0.0.1:18080:8000 \
  workdir-demo:1.0

docker container inspect -f 'WorkDir={{.Config.WorkingDir}}' workdir-demo
docker exec workdir-demo python -c 'import os; print(os.getcwd())'
```

Kết quả dự kiến của hai phép kiểm tra sau:

```text
WorkDir=/srv/web
/srv/web
```

`docker exec` tạo **tiến trình mới** trong container, nên lệnh Python kiểm tra cwd của tiến trình exec đó; nếu web server tự đổi cwd sau khi chạy, kết quả không bảo đảm trùng cwd hiện tại của tiến trình web server.

### Bước 4. Gửi HTTP request và thu log

```bash
curl -fsS http://127.0.0.1:18080/
docker logs --tail 20 workdir-demo
```

Nếu dùng daemon từ xa, cổng `18080` thuộc **host đang chạy Docker daemon**, không chắc là máy chạy CLI. Cần chọn đúng địa chỉ đích. Kết quả HTML chứng minh Python đang phục vụ nội dung từ thư mục đã chọn ở runtime.

Dọn container sau thực hành:

```bash
docker rm -f workdir-demo
```

Image `workdir-demo:1.0` vẫn còn cho các ví dụ tiếp theo.

## 6. Ghi đè WORKDIR khi tạo container

### 6.1. Docker run --workdir / -w

Dù image lưu `/srv/web`, ta có thể chọn working directory khác **cho một container**:

```bash
docker run --rm --workdir /tmp workdir-demo:1.0 \
  python -c 'import os; print(os.getcwd())'
```

Kết quả:

```text
/tmp
```

Lệnh `python -c ...` sau tên image thay thế `CMD` mặc định trong ví dụ. Tham số `-w /tmp` ghi đè cwd khi tạo container, **không sửa Dockerfile hoặc image gốc**. Không chỉ định `-w` thì container dùng mặc định `/srv/web`.

### 6.2. Docker exec --workdir

Nếu container ở mục 5 còn đang chạy, có thể thực hiện:

```bash
docker exec --workdir /tmp workdir-demo \
  python -c 'import os; print(os.getcwd())'
```

Lệnh trả `/tmp`. Tùy chọn này chỉ áp dụng cho **tiến trình exec mới**, không đổi cwd của tiến trình ứng dụng, image hoặc cấu hình working directory gốc. Nếu container đã bị xóa sau mục 5, phải tạo lại trước khi chạy ví dụ.

### 6.3. Docker Compose working_dir

Ví dụ `compose.yaml`:

```yaml
services:
  web:
    image: workdir-demo:1.0
    working_dir: /tmp
    command:
      - python
      - -m
      - http.server
      - "8000"
      - --bind
      - 0.0.0.0
      - --directory
      - /srv/web
    ports:
      - "127.0.0.1:18081:8000"
```

`working_dir: /tmp` ghi đè cwd mặc định từ image cho container mà Compose tạo. `command` chỉ rõ Python phục vụ `/srv/web` thông qua `--directory`, vì cwd lúc chạy nay là `/tmp`. Nếu bỏ `--directory /srv/web`, Python sẽ phục vụ `/tmp` và trang `index.html` trong `/srv/web` không còn là trang mặc định.

Có thể kiểm tra bằng:

```bash
docker compose config
docker compose up -d
docker compose ps -q web
```

Lấy container ID của service `web` rồi dùng `docker container inspect -f '{{.Config.WorkingDir}}' ID` để thấy giá trị `/tmp`. Việc **chỉnh Compose file không tự đổi container đã tồn tại**; cần áp dụng triển khai/tái tạo theo cách phù hợp.

## 7. WORKDIR và COPY --from trong multi-stage build

Mỗi `FROM` khởi đầu một build stage với cấu hình của **base image mới**. `WORKDIR` ở stage build không tự biến thành WORKDIR của stage runtime.

Ví dụ dự án Go có `go.mod`, `go.sum` và mã nguồn trong `cmd/server`:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=linux go build -o /out/server ./cmd/server

FROM scratch AS runtime
WORKDIR /srv/app
COPY --from=build /out/server ./server
USER 65532:65532
ENTRYPOINT ["./server"]
```

| Giai đoạn | WORKDIR | Ý nghĩa |
| --- | --- | --- |
| `build` | `/src` | Tất cả bước `RUN` và đích COPY tương đối trong stage build xuất phát từ `/src` |
| `go build -o /out/server` | Đang chạy tại `/src` | Artifact ghi vào **đường dẫn tuyệt đối** `/out/server` |
| `runtime` | `/srv/app` | `COPY --from=build /out/server ./server` đặt binary tại `/srv/app/server` |
| `ENTRYPOINT ["./server"]` | Cwd runtime `/srv/app` | Chạy executable từ đường dẫn tương đối `./server` |

Với `COPY --from=build`, **source được giải quyết từ gốc filesystem của stage `build`**, không phải từ WORKDIR của stage `runtime`; do đó sử dụng `/out/server` ở ví dụ trên. Đích `./server` vẫn được giải quyết theo WORKDIR stage hiện tại là `/srv/app`.

Một lỗi phổ biến là viết `COPY --from=build server ./server` và kỳ vọng Docker tự lấy từ `/src/server` do stage build có WORKDIR `/src`. Nên dùng **source tuyệt đối** rõ ràng cho artifact giữa các stage.

Với `scratch`, binary phải chạy được mà không cần shell hoặc loader/shared library bị thiếu. `CGO_ENABLED=0` phù hợp với ví dụ Go thuần; ứng dụng thực tế còn có thể cần CA certificate, timezone hoặc các tài nguyên runtime khác. Việc không có shell **không làm WORKDIR mất tác dụng**: executable vẫn nhận cwd do runtime cấu hình.

## 8. Quyền filesystem và mount liên quan đến WORKDIR

### 8.1. Tạo directory không đồng nghĩa được quyền ghi

`WORKDIR` có thể tạo thư mục chưa tồn tại, nhưng **không tự đảm bảo user runtime được ghi vào đó**.

```dockerfile
FROM alpine:3.21
WORKDIR /app
USER 65532:65532
CMD ["sh", "-c", "echo data > output.txt"]
```

Nếu `/app` được tạo với owner và mode không cấp quyền ghi cho UID `65532`, command có thể lỗi `Permission denied`.

Cấu hình quyền rõ ràng hơn:

```dockerfile
FROM alpine:3.21
RUN mkdir -p /app && chown 65532:65532 /app
WORKDIR /app
USER 65532:65532
CMD ["sh", "-c", "echo data > output.txt"]
```

Có thể dùng `COPY --chown=UID:GID` cho tệp sao chép vào image, nhưng cần xem **quyền của thư mục cha** nếu ứng dụng phải tạo tệp mới. Trong production nên hạn chế đường dẫn có quyền ghi, tránh `chmod 777` chỉ để “chạy cho được”.

### 8.2. WORKDIR không phải volume

`WORKDIR /app` **không tự tạo named volume** và không làm dữ liệu bền vững. File ghi vào writable layer container có thể mất khi container bị xóa và tạo lại.

Ví dụ mount dữ liệu riêng:

```bash
docker run -d \
  --name app-with-data \
  --mount type=volume,source=app-data,target=/app/data \
  my-app:1.0
```

Đây là lệnh minh họa, đòi hỏi image `my-app:1.0` đã tồn tại và ứng dụng được cấu hình phù hợp. Mount volume/bind mount lên một đường dẫn có thể **che nội dung đã có trong image** tại đường dẫn đó. Nếu bind mount thư mục host rỗng lên **toàn bộ `/app`**, chương trình trước đó được `COPY` vào `/app` có thể không còn nhìn thấy lúc chạy.

Khi nghi ngờ mount che tệp, kiểm tra:

```bash
docker container inspect -f '{{.Config.WorkingDir}}' TEN_CONTAINER
docker container inspect -f '{{json .Mounts}}' TEN_CONTAINER
```

Một đường dẫn vừa là WORKDIR vừa là đích mount cần được xem theo **filesystem hợp nhất lúc runtime**, không chỉ nội dung layer của image tại lúc build.

## 9. Các lỗi đường dẫn thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `RUN pwd` khác kỳ vọng | Inherited WORKDIR hoặc WORKDIR tương đối nối tiếp | Đọc toàn bộ chỉ thị WORKDIR, dùng đường dẫn tuyệt đối đầu stage |
| `COPY file.txt ./` báo `not found` | Source không thuộc build context, hoặc bị `.dockerignore` loại | Kiểm tra tham số cuối của `docker build` và cấu trúc context |
| Image build được nhưng `CMD` không tìm thấy file | Tệp nằm ở đích khác hoặc runtime ghi đè cwd | Kiểm tra `.Config.WorkingDir`, `.Config.Cmd` và đường dẫn tệp |
| `RUN cd /tmp` xong, RUN sau trở lại `/app` | `cd` chỉ có hiệu lực cho shell trong lần RUN trước | Dùng `WORKDIR /tmp` nếu muốn thay đổi cho các bước sau |
| `WORKDIR app` tạo tại nơi bất ngờ | Base image đã đặt cwd khác `/` | Đổi thành `WORKDIR /app` |
| `COPY --from` không tìm thấy output | Nhầm source của stage trước với đường dẫn tương đối theo WORKDIR | Dùng source tuyệt đối như `/out/server` |
| Ghi tệp ở cwd báo `Permission denied` | Directory tồn tại nhưng UID/GID runtime không được ghi | Kiểm tra owner/mode, `USER`, `COPY --chown` |
| Tệp có trong image nhưng mất khi chạy | Bind mount hoặc volume che đường dẫn | Kiểm tra `.Mounts` của container |
| Sửa Compose `working_dir` nhưng không thấy đổi | Container cũ chưa được tái tạo, hoặc sai Compose project/context | So sánh `docker compose config` và inspect container thực |
| `docker exec -w` thấy cwd khác ứng dụng | Exec chỉ ghi đè cwd của tiến trình mới | Quan sát đúng tiến trình cần chẩn đoán |
| Thay WORKDIR làm bước build mất cache | Đường dẫn đích hoặc ngữ cảnh thực thi phía sau đã thay đổi | Đọc output BuildKit, tổ chức thứ tự chỉ thị hợp lý |

### Bộ lệnh kiểm tra nhanh

```bash
docker context show
docker image inspect -f 'ImageWorkDir={{.Config.WorkingDir}}' workdir-demo:1.0

docker container inspect -f \
  'ContainerWorkDir={{.Config.WorkingDir}} Image={{.Config.Image}} User={{.Config.User}}' \
  TEN_CONTAINER

docker container inspect -f '{{json .Mounts}}' TEN_CONTAINER
docker logs --tail 100 TEN_CONTAINER
```

Lệnh `docker image inspect` xem metadata image, còn `docker container inspect` xem cấu hình **instance thực tế** có thể đã bị ghi đè. Kết quả inspect phản ánh metadata Docker Engine đang lưu; để xác định ứng dụng thực sự đọc file nào, kết hợp log và thử nghiệm phù hợp.

Khi một bước lỗi, hãy trả lời theo thứ tự: **(1) source nằm ở context, stage, image hay mount? (2) destination là tuyệt đối hay tính theo WORKDIR? (3) đường dẫn được dùng ở build hay runtime?** Cách phân tích này tránh sửa nhầm `COPY`, `WORKDIR`, `-w`, mount hoặc quyền.

## 10. Tự kiểm tra kiến thức

1. **`WORKDIR /app` rồi `WORKDIR src` có cwd cuối là gì?** `/app/src`, vì `src` là đường dẫn tương đối.
2. **`WORKDIR /app` rồi `WORKDIR /tmp` có thành `/app/tmp` không?** Không. Đường dẫn tuyệt đối làm cwd thành `/tmp`.
3. **`WORKDIR` có tạo thư mục chưa tồn tại không?** Có; tuy nhiên quyền ghi còn phụ thuộc owner, mode và user.
4. **Sau `RUN cd /tmp`, một `RUN pwd` mới có in `/tmp` không?** Không, nếu WORKDIR vẫn là `/app`.
5. **Trong `COPY index.html .`, nguồn `index.html` được tìm từ đâu?** Gốc build context, không phải WORKDIR trong image.
6. **`COPY --from=build /out/server ./server` có dùng hai WORKDIR không?** Source tuyệt đối `/out/server` thuộc filesystem stage build; destination `./server` tương đối theo WORKDIR stage hiện tại.
7. **`docker run -w /tmp IMAGE ...` có sửa image không?** Không, chỉ ghi đè working directory của container được tạo.
8. **WORKDIR `/app` có làm `/app` thành volume không?** Không; phải mount lưu trữ riêng khi cần dữ liệu bền vững.
9. **File có trong image nhưng container không thấy, cần xem gì?** Mount có đang che thư mục đó không, và runtime working directory có bị ghi đè không.
10. **Vì sao nên khai báo WORKDIR tuyệt đối trong mỗi stage?** Giúp tránh phụ thuộc vào cwd của base image và tạo đường dẫn dễ dự đoán.

## Tài liệu tham khảo

- [Docker Docs – Dockerfile WORKDIR](https://docs.docker.com/reference/dockerfile/#workdir): cú pháp và phạm vi ảnh hưởng của WORKDIR.
- [Docker Docs – Dockerfile COPY](https://docs.docker.com/reference/dockerfile/#copy): quy tắc source từ build context và destination.
- [Docker Docs – Build context](https://docs.docker.com/build/concepts/context/): nội dung có thể truy cập trong build.
- [Docker Docs – Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách stage và sao chép artifact.
- [Docker Docs – docker run](https://docs.docker.com/reference/cli/docker/container/run/): tham số `--workdir` tại runtime.
- [Docker Docs – Compose working_dir](https://docs.docker.com/reference/compose-file/services/#working_dir): ghi đè cwd cho service Compose.

**Mô hình ghi nhớ:** `WORKDIR` đặt **thư mục làm việc bên trong image**, tác động đến `RUN`, đích tương đối của `COPY`/`ADD` và cwd ban đầu của `CMD`/`ENTRYPOINT`. **Nguồn của COPY thông thường luôn được xác định từ build context**; multi-stage cần WORKDIR riêng cho từng stage; Docker CLI và Compose có thể ghi đè cwd ở runtime. Khi có lỗi, phân biệt đường dẫn host, context, image, container và mount rồi kiểm chứng bằng `inspect` và một phép thử cụ thể.
