# Tạo bản dựng đầu tiên bằng docker build và kiểm tra container kết quả

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **Dockerfile**, **build context**, **image** và **container**; giải thích vì sao build thành công chưa đồng nghĩa ứng dụng chạy thành công.
- Tạo một Dockerfile nhỏ, dùng `docker build` để đóng gói ứng dụng, đặt tên image bằng `--tag` và đọc các bước build/cached layer.
- Chạy container từ image vừa tạo với `docker run`, ánh xạ cổng, kiểm tra nội dung HTTP, log, tiến trình, trạng thái và cấu hình thực tế.
- Sử dụng `docker image ls`, `docker image inspect`, `docker ps`, `docker logs`, `docker exec`, `docker port` và `docker container inspect` có chủ đích.
- Hiểu vì sao sửa file nguồn hoặc build lại cùng tag **không tự thay đổi container đã chạy**, và biết cách triển khai phiên bản mới.
- Chẩn đoán các lỗi đầu tiên thường gặp: sai build context, `COPY` không thấy file, daemon không kết nối được, cổng bị chiếm, ứng dụng chỉ bind loopback, hoặc container thoát ngay.

## 1. Bản đồ hành trình: từ thư mục dự án đến ứng dụng chạy

Một lệnh `docker build` yêu cầu builder đọc Dockerfile và dữ liệu từ **build context** để tạo ra **image**. Image là một mẫu bất biến theo nội dung lớp filesystem và cấu hình. Khi dùng `docker run`, Docker Engine tạo **container** từ image; container có tiến trình và các thiết lập runtime riêng.

~~~mermaid
flowchart LR
    A["Thư mục dự án<br/>Dockerfile, index.html, .dockerignore"] --> B["docker build -t first-web:1.0 ."]
    B --> C["Image store<br/>first-web:1.0"]
    C --> D["docker run<br/>container first-web-c1"]
    D --> E["HTTP server trong container<br/>0.0.0.0:8080"]
    F["Trình duyệt / curl trên host"] -->|"127.0.0.1:18080"| D
    G["docker image inspect"] --> C
    H["docker ps / logs / inspect / exec"] --> D
~~~

Chuỗi thao tác cần ghi nhớ:

| Bước | Lệnh chính | Câu hỏi được trả lời |
| --- | --- | --- |
| Chuẩn bị | Tạo `Dockerfile`, file ứng dụng và `.dockerignore` | Builder sẽ nhận những nguồn nào? |
| Build | `docker build -t first-web:1.0 .` | Image có được tạo thành công không? |
| Kiểm tra image | `docker image ls`, `docker image inspect` | Image đã có trong Docker Engine và có cấu hình gì? |
| Chạy | `docker run -d --name ... -p ... IMAGE` | Container được tạo và tiến trình có chạy không? |
| Kiểm tra kết quả | `docker ps`, `docker logs`, `curl`, `docker exec` | Ứng dụng có thực sự phục vụ yêu cầu không? |
| Cập nhật | Sửa nguồn → build lại → tạo container mới | Vì sao phiên bản đang chạy chưa thay đổi? |
| Dọn dẹp | `docker stop`, `docker rm`, `docker image rm` | Thu hồi đúng tài nguyên lab, tránh xóa nhầm? |

> Điểm cốt lõi: **Build tạo image; run tạo và khởi chạy container.** Thành công ở hai bước này còn phải được xác nhận bằng log và một truy vấn thực tế đến ứng dụng.

## 2. Chuẩn bị Docker Engine và chọn đúng môi trường

Bài thực hành sử dụng một Docker Engine chạy **Linux containers**. Có thể là Docker Engine trên Linux hoặc Docker Desktop sử dụng backend Linux. Bạn cần có Docker CLI, quyền thao tác với daemon, kết nối để tải base image lần đầu, và cổng host `18080` chưa bị chiếm.

Trước tiên kiểm tra:

~~~bash
docker version
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
~~~

- `docker version` có hai phần client và server khi kết nối daemon thành công. Chỉ có client version không chứng minh Engine đang hoạt động.
- `docker context show` chỉ tên context đang được chọn; dùng `docker context ls` nếu cần biết các lựa chọn.
- `docker info` thực sự truy vấn daemon và giúp xác minh `OSType=linux` cho lab này.

**Cảnh báo về Docker context:** Nếu CLI đang trỏ tới daemon staging/production từ xa, `docker build` và `docker run` có thể tác động tới Engine đó. Hãy dùng một Engine **local hoặc môi trường lab đã được cấp quyền**, không chạy bài thực hành trên production. Với Buildx, cấu hình builder được chọn có thể còn khác endpoint ngầm định; `docker buildx ls` hữu ích khi có nhiều builder.

### Cách đọc các lỗi tiền kiểm

| Triệu chứng | Kiểm tra trước |
| --- | --- |
| `docker: command not found` | Cài Docker CLI và kiểm tra `PATH`. |
| `Cannot connect to the Docker daemon` | Daemon/Desktop đã khởi động chưa, context/`DOCKER_HOST` có đúng không? |
| `permission denied ... docker.sock` | Tài khoản có quyền dùng Docker socket không? |
| `OSType=windows` | Chuyển sang backend Linux containers hoặc dùng host Linux phù hợp. |
| Pull base image bị TLS/proxy/DNS | Kiểm tra mạng và cấu hình truy cập registry của môi trường builder/Engine. |

Trên Linux, quyền truy cập Docker daemon có thể cấp khả năng quản trị host rất rộng. Không tùy tiện thay quyền socket thành `777` chỉ để vượt lỗi. Trên Docker Desktop, kiểm tra backend đang chạy; trên Engine từ xa, chú ý quyền và đường mạng của daemon.

## 3. Tạo dự án tối giản có một trang web

Để tập trung vào Dockerfile và vòng đời build, ta dùng **Python HTTP server tích hợp**. Không cần cài web framework, package manager hoặc source phức tạp.

Tạo một thư mục mới có cấu trúc:

~~~text
first-docker-build/
├── Dockerfile
├── index.html
└── .dockerignore
~~~

Tên thư mục chỉ là ví dụ. Ba đoạn nội dung dưới đây phải được lưu thành **ba file riêng** trong cùng thư mục. Trên Linux/macOS có thể dùng trình soạn thảo hoặc tạo thư mục bằng `mkdir -p first-docker-build`; trên Windows cũng có thể tạo thư mục/file bằng VS Code hoặc File Explorer.

### 3.1. File `index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Docker build dau tien</title>
</head>
<body>
  <h1>Docker build thanh cong - V1</h1>
  <p>Trang nay duoc dong goi trong Docker image.</p>
</body>
</html>
~~~

File này là nội dung để HTTP server phục vụ; khi build, `COPY` sẽ đưa byte của nó vào image. Tên file `index.html` cần chính xác, nhất là trên filesystem phân biệt chữ hoa/thường.

### 3.2. File `Dockerfile`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /site
COPY index.html ./index.html

USER 10001:10001
EXPOSE 8080

CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/site"]
~~~

Đây là Dockerfile đủ để build và chạy lab trên image Python Alpine có công cụ `python`. Phiên bản `python:3.12-alpine` là **tag tham chiếu**, không phải digest được pin vĩnh viễn; trong production cần quy trình quản lý base image và cập nhật bản vá.

Giải thích từng dòng:

| Chỉ thị | Vai trò trong ví dụ | Điều cần nhớ |
| --- | --- | --- |
| `# syntax=docker/dockerfile:1` | Chọn cú pháp Dockerfile frontend theo kênh ổn định được hỗ trợ bởi BuildKit. | Không phải chỉ thị của shell; backend phải hỗ trợ. |
| `FROM python:3.12-alpine` | Chọn image nền có Python trên Alpine Linux. | Builder có thể phải pull base image; tag có thể cập nhật. |
| `WORKDIR /site` | Đặt thư mục làm việc cho chỉ thị sau và mặc định runtime. | Đường dẫn tương đối ở `COPY` có thể dựa trên đây. |
| `COPY index.html ./index.html` | Copy file trong build context vào `/site/index.html`. | File phải thuộc context và không bị ignore. |
| `USER 10001:10001` | Chạy command mặc định với UID/GID không phải root. | Giảm quyền tiến trình; file/trình phục vụ phải cho phép đọc. |
| `EXPOSE 8080` | Ghi metadata rằng ứng dụng dự kiến lắng nghe TCP cổng 8080. | **Không tự xuất bản cổng ra host.** |
| `CMD ["python", ...]` | Command mặc định khi container được tạo mà không override. | Dạng JSON/exec form giúp tránh một shell wrapper không cần thiết. |

Python `http.server` được dùng **chỉ để học và thử nghiệm**, không phải cấu hình web server production đã harden. Việc chọn port 8080 tránh phụ thuộc quyền bind cổng đặc quyền khi chạy non-root.

### 3.3. File `.dockerignore`

~~~dockerignore
.git
.env
.env.*
*.log
__pycache__/
.venv/
node_modules/
~~~

`.dockerignore` giúp loại những file không cần thiết khỏi build context. Với lab, chỉ cần `index.html` và Dockerfile; không đưa credential, môi trường phát triển, log hoặc thư mục dependency vào image.

**Không xem `.dockerignore` là hệ thống quản lý secret.** Dù một file bị ignore, bạn vẫn cần kiểm soát secret tại CI, build command, repo và runtime. Một file cần cho `COPY` mà bị ignore sẽ khiến build thất bại.

## 4. Hiểu lệnh `docker build` và dấu chấm cuối

Di chuyển vào thư mục dự án, nơi có Dockerfile và `index.html`:

~~~bash
cd first-docker-build
docker build -t first-web:1.0 .
~~~

Cú pháp tổng quát:

~~~text
docker build [OPTIONS] PATH | URL | -
~~~

Trong lệnh thực hành:

- `docker build`: yêu cầu tạo một image dựa trên Dockerfile.
- `-t first-web:1.0`: gắn **repository/tag** cục bộ cho kết quả. Đây là tên do bạn đặt, không tự push lên registry.
- `.`: **build context là thư mục hiện tại**, tức nơi chứa Dockerfile và file ứng dụng.

Builder đọc Dockerfile mặc định từ context, trừ khi bạn chọn file bằng `-f`/`--file`.

~~~bash
# Vẫn sử dụng context thư mục hiện tại, nhưng chỉ rõ Dockerfile
docker build --file Dockerfile --tag first-web:1.0 .
~~~

**Nhầm lẫn phổ biến:** `-f path/to/Dockerfile` chỉ chọn file hướng dẫn build; nó **không tự thay đổi build context**. Với `docker build -f docker/Dockerfile .`, source của `COPY index.html ...` vẫn được tìm theo context `.`, không mặc định theo thư mục `docker/`.

### Docker CLI gửi cái gì tới builder?

Docker xây dựng từ một **build context** gồm những file mà builder được phép truy cập. Với BuildKit hiện đại, việc truyền context có thể tối ưu theo những file thực sự cần dùng, nhưng giới hạn nguồn vẫn là context được chọn và các named/remote context được khai báo riêng.

Trong ví dụ, `COPY index.html ./index.html` đọc từ `first-docker-build/index.html`. Không thể tùy ý `COPY ../secrets.txt` để ra ngoài phạm vi context. Nếu có file nằm bên ngoài, hãy thiết kế lại context hoặc named context phù hợp, không mở cả thư mục home chỉ vì thiếu file.

## 5. Đọc output và phân biệt build thành công với chạy thành công

Với Docker dùng BuildKit, output có thể trông như:

~~~text
[+] Building ...
 => [internal] load build definition from Dockerfile
 => [internal] load metadata for docker.io/library/python:3.12-alpine
 => [internal] load .dockerignore
 => [internal] load build context
 => [1/2] FROM docker.io/library/python:3.12-alpine
 => [2/2] COPY index.html ./index.html
 => exporting to image
 => => naming to docker.io/library/first-web:1.0
~~~

Đây là **minh họa rút gọn**, không phải output cố định; phiên bản builder, backend và cache có thể làm bước/nhãn khác nhau. Một số chỉ thị như `WORKDIR`, `USER`, `EXPOSE`, `CMD` được ghi thành metadata hoặc kết quả snapshot, không nhất thiết mỗi dòng tạo một layer filesystem riêng.

Để xem log chi tiết hơn:

~~~bash
docker build --progress=plain -t first-web:1.0 .
~~~

Khi build thành công:

1. Builder tạo một image với nội dung và cấu hình mặc định.
2. Docker lưu/tag image theo khả năng của image store/builder đang chọn.
3. **Không có container mới được chạy chỉ vì lệnh build thành công**.
4. Chưa thể kết luận HTTP server hoạt động, cổng mở hay trang web đúng nội dung cho tới khi chạy và kiểm tra.

Nếu thấy dòng `CACHED`, nghĩa builder tái sử dụng kết quả đã tính từ lần build trước theo cơ chế cache. Không phải dấu hiệu bỏ qua source sai; nhưng nếu cần đánh giá nguồn vừa thay đổi, phải xác minh file trong context và nội dung image sau build.

### `--pull` và `--no-cache` khác nhau

~~~bash
# Khi cần yêu cầu kiểm tra cập nhật base image theo tag
docker build --pull -t first-web:1.0 .

# Khi muốn không tái sử dụng cache của các bước build
docker build --no-cache -t first-web:1.0 .
~~~

`--pull` yêu cầu builder thử pull image nền mới hơn theo tham chiếu; `--no-cache` yêu cầu không dùng cache cho các bước build. **`--no-cache` không đồng nghĩa luôn cập nhật base image** nếu bạn không yêu cầu pull. Không nên chạy hai tùy chọn này theo thói quen cho mọi build vì làm giảm tốc độ và có thể tăng lưu lượng registry.

## 6. Kiểm tra image vừa tạo, trước khi chạy

Trước khi `docker run`, xác minh image nằm trong Docker Engine:

~~~bash
docker image ls first-web
docker image inspect first-web:1.0
~~~

Lọc các trường quan trọng bằng Go template:

~~~bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' first-web:1.0
docker image inspect --format 'User={{.Config.User}} Workdir={{.Config.WorkingDir}}' first-web:1.0
docker image inspect --format 'Cmd={{json .Config.Cmd}} ExposedPorts={{json .Config.ExposedPorts}}' first-web:1.0
docker image inspect --format 'Layers={{json .RootFS.Layers}}' first-web:1.0
~~~

Kết quả cần kiểm tra:

| Trường | Mong đợi từ Dockerfile | Lưu ý |
| --- | --- | --- |
| `Config.User` | `10001:10001` | Danh tính mặc định; có thể bị ghi đè khi chạy. |
| `Config.WorkingDir` | `/site` | Thư mục làm việc, không phải mount trên host. |
| `Config.Cmd` | Lệnh `python -m http.server ...` | Cấu hình mặc định, không chứng minh tiến trình đã khởi động. |
| `Config.ExposedPorts` | Có `8080/tcp` | Metadata, **chưa phải host port mapping**. |
| `Os` / `Architecture` | Phù hợp biến thể image đã chọn | Nếu khác host, kiểm tra tương thích nền tảng. |
| `Id` / `RootFS.Layers` | Image ID và danh sách layer DiffID | Image ID khác container ID và manifest digest từ registry. |

Lệnh `docker image inspect` xem **image**, trong khi `docker container inspect` xem **cấu hình và trạng thái của container đang/đã tồn tại**. Đừng lẫn `Config.ExposedPorts` với `HostConfig.PortBindings` trong cấu hình container.

## 7. Chạy container từ image với `docker run`

Trên Docker Engine **local dành cho lab**, chạy:

~~~bash
docker run -d \
  --name first-web-c1 \
  --publish 127.0.0.1:18080:8080 \
  --restart no \
  first-web:1.0
~~~

Nếu dùng PowerShell và không muốn xử lý dấu nối dòng, dùng một dòng tương đương:

~~~powershell
docker run -d --name first-web-c1 --publish 127.0.0.1:18080:8080 --restart no first-web:1.0
~~~

Giải thích:

- `-d`: chạy ở chế độ detached; CLI thường trả container ID.
- `--name first-web-c1`: đặt tên dễ nhận diện thay vì dùng tên Docker tự sinh.
- `--publish 127.0.0.1:18080:8080`: ánh xạ **host loopback 18080** tới **container TCP 8080**.
- `--restart no`: không tự restart khi tiến trình kết thúc, thuận tiện quan sát lỗi; đây cũng là mặc định nếu không đặt policy khác.
- `first-web:1.0`: image được dùng để **tạo container mới**.

Vì ta dùng port host `18080`, người dùng trên chính máy chạy Docker Engine local có thể truy cập `http://127.0.0.1:18080` nếu mạng và port forwarding hoạt động đúng. Việc bind vào `127.0.0.1` giúp tránh cố ý xuất bản lên mọi interface; nó **không thay thế firewall, quản lý truy cập hoặc hardening**. Một số phiên bản Docker cũ có hành vi port publishing khác, vì vậy production vẫn cần kiểm chứng.

### Vì sao Python phải bind `0.0.0.0` trong container?

Trong Dockerfile, server dùng:

~~~text
python -m http.server 8080 --bind 0.0.0.0 --directory /site
~~~

`0.0.0.0` ở đây là **địa chỉ lắng nghe bên trong network namespace của container**. Nếu server chỉ bind `127.0.0.1` **bên trong container**, yêu cầu đi qua Docker port publishing tới interface của container thường không truy cập được service. Địa chỉ host `127.0.0.1:18080` và địa chỉ listen trong container là **hai lớp khác nhau**.

> `EXPOSE 8080` chỉ mô tả cổng dự kiến. **`--publish ...` của `docker run` mới tạo host port mapping.** Một web server phải thực sự lắng nghe trong container để mapping có ý nghĩa.

## 8. Kiểm tra trạng thái, log và phản hồi HTTP

Không nên kết luận container hoạt động chỉ vì `docker run -d` trả về ID. Nếu tiến trình thoát ngay sau khi chạy, lệnh `run` vẫn có thể đã tạo container thành công.

### 8.1. Trạng thái và port mapping

~~~bash
docker ps --filter name=first-web-c1
docker ps -a --filter name=first-web-c1
docker port first-web-c1
~~~

Kết quả mong đợi từ `docker ps` thường chứa `Up ...` và `127.0.0.1:18080->8080/tcp`. Nếu container không có trong `docker ps` nhưng có trong `docker ps -a`, xem cột `STATUS` hoặc inspect `State` để biết đã kết thúc.

### 8.2. Kiểm tra bằng một HTTP request thực tế

Trên Linux/macOS hoặc WSL có `curl`:

~~~bash
curl -i http://127.0.0.1:18080/
~~~

Trên Windows PowerShell, để tránh alias `curl` của một số phiên bản PowerShell:

~~~powershell
curl.exe -i http://127.0.0.1:18080/
~~~

Một kết quả hợp lệ thường chứa:

~~~text
HTTP/1.0 200 OK
Content-type: text/html

<!doctype html>
...
<h1>Docker build thanh cong - V1</h1>
...
~~~

Đây là output minh họa; header cụ thể và cách hiển thị tùy phiên bản Python, OS và client. **Kiểm tra status HTTP và nội dung V1** sẽ chứng minh ứng dụng đang phục vụ đúng file đã build vào image.

### 8.3. Đọc log ứng dụng

~~~bash
docker logs --tail 20 first-web-c1
docker logs --timestamps --tail 20 first-web-c1
~~~

`python -m http.server` thường ghi thông tin request ra stderr mà Docker thu thập cùng stdout/stderr theo logging driver phù hợp. Khi đã gọi `curl`, log có thể hiển thị request tới `/` và status 200.

Nếu ứng dụng tự ghi log vào file riêng mà không đẩy ra stdout/stderr, `docker logs` có thể không hiển thị nội dung mong đợi. Hãy kiểm tra logging driver và thiết kế log của ứng dụng thay vì suy ra “container không có hoạt động”.

### 8.4. Kiểm tra PID, UID và file thật trong container

~~~bash
docker top first-web-c1
docker exec first-web-c1 id
docker exec first-web-c1 cat /site/index.html
docker exec first-web-c1 sh -c 'pwd; ls -l /site'
~~~

- `docker top` giúp thấy tiến trình HTTP server.
- `id` cho thấy UID/GID runtime thường là `10001:10001`.
- `cat /site/index.html` cho thấy file đã được copy vào **filesystem image và container**, không nhất thiết là file đang được mount từ máy host.
- `pwd`/`ls` kiểm tra thư mục làm việc và quyền đọc.

`docker exec` đòi container đang chạy và có lệnh tương ứng trong image. Với image distroless không có shell hay `cat`, cần quan sát bằng công cụ khác được cho phép; không cài công cụ debug vào image production chỉ để kiểm chứng lab.

## 9. Kiểm tra cấu hình runtime bằng `docker container inspect`

Đây là bước giúp kết nối Dockerfile với **container thực tế đã tạo**:

~~~bash
docker container inspect first-web-c1
~~~

Lọc các trường quan trọng:

~~~bash
docker container inspect --format 'Name={{.Name}} Status={{.State.Status}} Running={{.State.Running}} Exit={{.State.ExitCode}}' first-web-c1
docker container inspect --format 'ImageID={{.Image}} ConfigImage={{.Config.Image}}' first-web-c1
docker container inspect --format 'User={{.Config.User}} Cmd={{json .Config.Cmd}}' first-web-c1
docker container inspect --format 'Ports={{json .HostConfig.PortBindings}}' first-web-c1
docker container inspect --format 'Started={{.State.StartedAt}} PID={{.State.Pid}}' first-web-c1
~~~

| Trường | Cần hiểu |
| --- | --- |
| `State.Status` / `State.Running` | Container hiện tại còn running hay đã exited. |
| `State.ExitCode` | Mã thoát khi container dừng; khi đang chạy không dùng để kết luận về một lần lỗi chưa xảy ra. |
| `Image` | Image ID cụ thể đã dùng để tạo container. |
| `Config.Image` | Tên image tham chiếu khi tạo container; có thể vẫn là tag cũ dù tag đã được build lại. |
| `Config.User` | User runtime đã được cấu hình. |
| `HostConfig.PortBindings` | Các ánh xạ cổng của container, khác metadata `EXPOSE` trong image. |
| `State.Pid` | PID từ góc nhìn daemon/host Linux hoặc VM chứa Docker Engine. |

Việc `State.Running=true` chỉ cho biết tiến trình chính còn chạy. Nó **không chứng minh HTTP endpoint healthy**. Một ứng dụng có thể đang deadlock, không listen đúng port hoặc liên tục trả lỗi 500 trong khi container vẫn ở trạng thái running. Do đó cần kiểm tra cả **HTTP request** và log ứng dụng.

### Chạy lệnh nào để kiểm tra sức khỏe thực?

Với lab, `curl -i` và xác nhận nội dung V1 là phép kiểm tra trực tiếp. Với dịch vụ thực, nên có endpoint health/readiness phù hợp, metric, monitoring và quy trình kiểm tra dependency. `HEALTHCHECK` trong Dockerfile là cơ chế khác với `EXPOSE`; nó không tự xuất hiện chỉ vì chương trình đang nghe cổng.

## 10. Sửa index.html, build lại và hiểu tính bất biến của image

**Thí nghiệm quan trọng:** Sửa file nguồn trên host **không tự làm đổi byte đã copy vào image**. Build lại cùng tag cũng không tự thay thế filesystem hoặc tiến trình của container cũ.

### Bước 1 — Giữ container cũ đang chạy

Trước khi sửa, xác nhận:

~~~bash
docker image inspect --format '{{.Id}}' first-web:1.0
docker container inspect --format '{{.Image}}' first-web-c1
~~~

Hai giá trị thường bằng nhau tại thời điểm vừa chạy: container `first-web-c1` được tạo từ image ID có tag `first-web:1.0`.

### Bước 2 — Sửa nội dung index.html thành V2

Trong file `index.html` ở build context, đổi tiêu đề:

~~~html
<h1>Docker build thanh cong - V2</h1>
~~~

Chỉ đổi dòng đó trong tài liệu HTML đã tạo; không cần thay cấu trúc khác. Sau khi lưu, lệnh sau **vẫn có thể trả V1** vì container cũ đang phục vụ file được copy vào image cũ:

~~~bash
curl -i http://127.0.0.1:18080/
~~~

### Bước 3 — Build lại cùng tag

~~~bash
docker build -t first-web:1.0 .
docker image inspect --format '{{.Id}}' first-web:1.0
docker container inspect --format '{{.Image}}' first-web-c1
~~~

Khi nội dung `index.html` thực sự thay đổi và được builder dùng, image mới thông thường có **image ID khác**. Tag `first-web:1.0` được cập nhật để trỏ tới image vừa build; **container `first-web-c1` vẫn tham chiếu image ID cũ**.

Không nên dùng tag cố định như `1.0` để gắn tùy tiện nhiều bản nội dung trong production: nên đặt tag phát hành có quy tắc rõ ràng, kiểm soát digest và giữ khả năng rollback. Cách gắn lại cùng tag ở đây chỉ phục vụ thí nghiệm.

### Bước 4 — Tạo container thứ hai từ image mới

~~~bash
docker run -d \
  --name first-web-c2 \
  --publish 127.0.0.1:18081:8080 \
  --restart no \
  first-web:1.0
~~~

Kiểm tra cả hai:

~~~bash
docker ps --filter name=first-web-c
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18081/
docker container inspect --format 'c1 image={{.Image}}' first-web-c1
docker container inspect --format 'c2 image={{.Image}}' first-web-c2
~~~

Trên Windows PowerShell, dùng `curl.exe` thay `curl` nếu cần. Quan sát kỳ vọng:

| Container | Host port | Nội dung | Image ID |
| --- | --- | --- | --- |
| `first-web-c1` | 18080 | V1 | ID của lần build thứ nhất |
| `first-web-c2` | 18081 | V2 | ID của lần build thứ hai |

Đây là một minh họa rõ ràng cho tính bất biến của container/image theo lần tạo. **Không có cơ chế tự động nâng cấp container cũ chỉ vì tag được đổi.** Để thay một container dịch vụ thực, cần quy trình dừng/drain traffic, tạo container mới, chuyển lưu lượng và rollback khi cần.

## 11. Dọn dẹp đúng các tài nguyên của bài thực hành

Khi đã kiểm tra xong cả hai phiên bản:

~~~bash
# Dừng hai container của lab
docker stop first-web-c1 first-web-c2

# Xóa container sau khi dừng
docker rm first-web-c1 first-web-c2

# Xóa tag image của lab (không nhất thiết xóa mọi layer đã chia sẻ)
docker image rm first-web:1.0
~~~

Nếu bạn bỏ qua phần tạo `first-web-c2`, chỉ thao tác với container nào **thực sự đã tạo**. Có thể kiểm tra trước:

~~~bash
docker ps -a --filter name=first-web-
docker image ls first-web
~~~

Một số image ID cũ không còn tag có thể được engine giữ do còn tham chiếu hoặc cache. **Không cần chạy `docker system prune -a`** trong bài này: lệnh đó có phạm vi rộng và có thể xóa những image không được container tham chiếu nhưng vẫn cần cho workload/build khác.

Thư mục `first-docker-build/` trên máy cá nhân cũng **không bị xóa** bởi các lệnh Docker bên trên; hãy giữ lại để thực hành hoặc xóa thủ công khi không còn dùng. Việc xóa image không xóa Dockerfile hay file HTML trong build context.

## 12. Vòng đời container và quan hệ với kết quả build

Các lệnh liên quan nhưng có mục đích khác nhau:

| Lệnh | Kết quả chính | Điều cần chú ý |
| --- | --- | --- |
| `docker build -t NAME .` | Tạo image mới hoặc dùng cache để tạo kết quả image; gắn tag. | Không chạy container. |
| `docker create NAME` | Tạo container chưa chạy. | Có container ID nhưng chưa có tiến trình ứng dụng hoạt động. |
| `docker run NAME` | Tạo và khởi chạy container mới từ image. | Có thể trùng tên/port với container đã có. |
| `docker start CONTAINER` | Khởi động lại **container đã tạo** trước đó. | Không tự cập nhật image tag mới. |
| `docker stop CONTAINER` | Yêu cầu tiến trình chính dừng có kiểm soát rồi có thể ép dừng khi hết hạn. | Thời gian chờ phụ thuộc cấu hình. |
| `docker restart CONTAINER` | Dừng rồi chạy lại **cùng container**. | Không tạo container từ image vừa build lại. |
| `docker rm CONTAINER` | Xóa container. | Có thể mất dữ liệu writable layer chưa được lưu ở volume. |
| `docker image rm IMAGE` | Gỡ tag/image khi điều kiện cho phép. | Không tự xóa container đã chạy từ image ấy. |

**Trường hợp hay bị nhầm:** Build lại `first-web:1.0` rồi `docker restart first-web-c1` **vẫn không nâng cấp** `first-web-c1` lên image mới. Container được tạo từ image ID cụ thể; restart tiếp tục dùng cấu hình/filesystem của container đó.

## 13. Build context, cache và tối ưu bản dựng đầu tiên

Ngay cả một ứng dụng nhỏ cũng có thể build rất chậm nếu context quá lớn hoặc Dockerfile tổ chức chưa hợp lý.

### 13.1. Vì sao phải có build context rõ ràng?

~~~text
project/
├── Dockerfile
├── index.html
├── .dockerignore
├── .git/           # nên ignore
├── .env            # không đưa vào image
└── node_modules/   # không cần cho lab
~~~

Nếu `docker build -t first-web:1.0 .` được chạy ở **thư mục cha không mong muốn**, builder có thể nhận một context quá rộng và `COPY index.html` không khớp vị trí dự định. Vì vậy cần nhìn lại **đường dẫn cuối lệnh build**, không chỉ Dockerfile.

### 13.2. Cache hoạt động theo đầu vào liên quan

Khi build lần đầu, builder phải lấy base image cần thiết và xử lý các chỉ thị. Ở lần sau, nếu base image, Dockerfile, file source và các input được BuildKit xem xét không đổi, các bước có thể sử dụng cache.

Khi sửa `index.html` từ V1 sang V2, kết quả `COPY` phải phản ánh nội dung mới; các bước trước không bị ảnh hưởng có thể dùng lại cache. Đây là lý do Dockerfile cho ứng dụng có nhiều dependency thường copy **manifest/lockfile** trước, cài dependency sau đó mới copy source code, thay vì `COPY . .` ngay đầu.

### 13.3. Quan sát lịch sử và kích thước image

~~~bash
docker image ls first-web
docker image history first-web:1.0
docker system df
~~~

Tham khảo thêm:

- `docker image history` cung cấp lịch sử build/metadata và kích thước tương đối.
- `docker system df` báo cáo mức sử dụng liên quan image, container, volume và build cache.
- Layer có thể chia sẻ giữa nhiều image; không cộng từng dòng `SIZE` rồi suy ra tổng dung lượng đĩa.

**Bản dựng nhỏ chưa chắc là bản dựng an toàn.** Ưu tiên image nền đáng tin cậy, pin phiên bản/digest theo quy trình, không đóng gói secret và chỉ cài dependency thật sự cần.

## 14. Khi nào dùng Compose cho cùng bài thực hành?

Docker Compose cho phép ghi cấu hình build và runtime của service trong một file. Với cùng `Dockerfile` và `index.html` trong thư mục dự án, có thể tạo `compose.yaml`:

~~~yaml
services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: first-web:1.0
    ports:
      - "127.0.0.1:18080:8080"
    restart: "no"
~~~

Chạy khi **không còn container lab cũ đang chiếm cổng 18080**:

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml up -d --build
docker compose -f compose.yaml ps
docker compose -f compose.yaml logs --tail 20 web
~~~

Kiểm tra HTTP bằng `curl` như trước. Khi xong:

~~~bash
docker compose -f compose.yaml down
~~~

Điểm tương đương:

- `build.context: .` tương ứng context ở cuối `docker build ... .`.
- `docker compose up -d --build` yêu cầu build rồi tạo/khởi chạy service phù hợp.
- `ports` tương ứng ánh xạ port ở `docker run -p`.
- `docker compose down` dừng/xóa tài nguyên Compose project quản lý; **không phải `docker image rm`**.

Compose không xóa bỏ kiến thức về image/container: cùng một Dockerfile nhưng một lần build và một lần run vẫn là hai giai đoạn logic khác nhau.

## 15. Xử lý lỗi thường gặp theo triệu chứng

| Triệu chứng | Nguyên nhân hay gặp | Bước kiểm tra và cách sửa |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Docker Engine/Desktop không chạy, context sai, thiếu quyền socket. | `docker version`, `docker context show`, `docker info`; sửa đường kết nối/quyền theo chính sách. |
| `failed to read dockerfile` hoặc `Dockerfile: no such file` | Chạy build sai thư mục hoặc `-f` trỏ sai file. | Xem thư mục hiện hành, tên file, đường dẫn `--file` và context. |
| `COPY ... not found` hoặc `failed to calculate checksum` | File không nằm trong build context, sai chữ hoa/thường hoặc bị `.dockerignore` loại. | Kiểm tra cây thư mục và context cuối lệnh `docker build`. |
| Pull `python:3.12-alpine` thất bại | Registry, mạng, proxy, DNS, TLS, rate limit hoặc xác thực. | Xem thông báo pull; kiểm tra kết nối và quyền registry, không tắt TLS tùy tiện. |
| `exec format error` | Image/binary không phù hợp OS/architecture hoặc định dạng executable sai. | Kiểm tra `docker image inspect`, platform host và cấu hình build. |
| `bind: address already in use` | Host port 18080 đã được một chương trình/container dùng. | `docker ps` và công cụ kiểm tra cổng host; chọn host port khác hoặc giải phóng đúng process. |
| Container được tạo rồi thoát ngay | CMD lỗi, file không tồn tại, thiếu dependency hoặc permission. | `docker ps -a`, `docker logs`, `docker inspect .State.ExitCode`. |
| `docker exec` báo không thể exec container | Container đã dừng hoặc không có executable yêu cầu. | Xác minh `docker ps -a`; dùng `docker logs` hoặc debug qua image phù hợp. |
| `curl localhost:18080` từ laptop thất bại dù container running | CLI dùng remote context, mapping nằm trên host từ xa; hoặc app/port mapping sai. | Kiểm tra `docker context show`, `docker port`, endpoint server, firewall và mạng. |
| Có container running nhưng HTTP trả lỗi | Ứng dụng chưa ready, nội dung không đúng, server bind sai hoặc lỗi runtime. | `docker logs`, `docker exec`, thử request từ host/container theo chính sách. |
| Sửa `index.html` nhưng trang vẫn là V1 | Container đang dùng image cũ; build lại chưa tạo container mới. | So sánh `.Image` của container và `.Id` của image; recreate theo quy trình. |
| `docker run --name ...` báo tên đã được dùng | Container cũ vẫn tồn tại dù đã dừng. | `docker ps -a`, chọn tên mới hoặc dừng/xóa đúng container cũ. |
| `docker image rm` báo image đang được dùng | Container hoặc tag/image khác còn tham chiếu. | Tìm container liên quan; không dùng `-f` trước khi biết tác động. |
| Build rất chậm hoặc image quá lớn | Context rộng, base image lớn, cache không hiệu quả hoặc file thừa. | `.dockerignore`, `docker image history`, `docker system df`; tối ưu Dockerfile. |

### Quy trình chẩn đoán 6 bước

1. **Đúng môi trường?** Xem `docker context show` và `docker info`. Nếu có remote builder, kiểm tra builder đã chọn.
2. **Đúng build context?** Xem đường dẫn cuối `docker build`, Dockerfile và `.dockerignore`.
3. **Image đã có?** `docker image ls` và `docker image inspect`.
4. **Container đang ở trạng thái nào?** `docker ps -a` và `docker container inspect`.
5. **Ứng dụng phục vụ được không?** `docker logs`, `docker port`, HTTP request và test nội dung.
6. **Đã sửa đúng phiên bản?** So sánh image ID của tag mới với image ID container cũ rồi quyết định recreate/rollback.

Không bắt đầu bằng `docker rm -f` hoặc `docker system prune -a` khi chưa lưu log và xác định container nào bị lỗi. Một lỗi chẩn đoán nhỏ có thể biến thành mất dữ liệu nếu container đang giữ state trong writable layer hoặc volume có cấu hình đặc biệt.

## 16. Tính tái lập và bảo mật cho bản dựng đầu tiên

Bài lab chỉ có HTML tĩnh, nhưng các nguyên tắc sau cần hình thành ngay từ bản dựng đầu:

| Vấn đề | Cách thực hiện có kiểm soát |
| --- | --- |
| **Base image** | Chọn nguồn tin cậy, dùng tag rõ ràng và pin digest khi cần tái lập; định kỳ cập nhật bản vá. |
| **Secret** | Không `COPY` token, private key, `.env` chứa bí mật hoặc đưa token vào `ARG`/`ENV` rồi xóa ở layer sau. |
| **Quyền runtime** | Chạy bằng non-root khi phù hợp; xác minh quyền đọc/ghi và không mặc định thêm `--privileged`. |
| **Build context** | Dùng context hẹp, kiểm soát `.dockerignore`, không gửi cả home directory cho builder. |
| **Network exposure** | Hiểu `EXPOSE` là metadata, `-p` là publish; chỉ mở host interface/cổng cần thiết. |
| **Kiểm thử** | Build thành công → inspect image → run → kiểm tra endpoint/log → mới xem như đủ điều kiện triển khai tiếp. |
| **Phát hành** | Đặt tag phiên bản có quy tắc, kiểm soát image digest, SBOM, quét lỗ hổng và provenance/chữ ký theo yêu cầu tổ chức. |
| **Khôi phục** | Giữ khả năng rollback về image ID/digest trước, không phụ thuộc một tag có thể trỏ lại sang nội dung khác. |

Nếu cần truyền secret lúc build cho package manager, hãy tìm hiểu **BuildKit secret mounts** thay vì viết secret vào Dockerfile. Với bài lab này không cần secret nào và không cần cấp Docker socket cho container.

## 17. Câu hỏi tự kiểm tra

**Câu 1.** `docker build -t first-web:1.0 .` có khởi động HTTP server không?

*Gợi ý:* Không. Lệnh build tạo image; phải dùng `docker run` hoặc công cụ triển khai tương đương để tạo/chạy container.

**Câu 2.** Trong lệnh build, dấu `.` ở cuối đại diện cho gì?

*Gợi ý:* Build context là thư mục hiện tại, nơi builder có thể lấy những file thuộc phạm vi context theo quy tắc ignore.

**Câu 3.** Dockerfile khai báo `EXPOSE 8080`. Sau build, ứng dụng có tự xuất hiện tại `http://localhost:8080` trên host không?

*Gợi ý:* Không. EXPOSE chỉ cung cấp metadata; khi tạo container cần publish port nếu muốn truy cập từ host, và ứng dụng phải listen đúng địa chỉ.

**Câu 4.** Vì sao Dockerfile dùng `USER 10001:10001` và port 8080?

*Gợi ý:* Để thực hành chạy tiến trình không phải root. Port 8080 thường không thuộc nhóm cổng đặc quyền; vẫn cần kiểm tra permission và các cơ chế bảo vệ khác.

**Câu 5.** `docker image inspect` hiển thị image có `CMD` đúng, nhưng `docker ps` không thấy container. Có nghĩa gì?

*Gợi ý:* Image chỉ là bản đóng gói; container có thể chưa được tạo hoặc đã thoát. Xem `docker ps -a` và log để biết thêm.

**Câu 6.** Bạn sửa `index.html` thành V2 rồi `docker build -t first-web:1.0 .`. Vì sao container `first-web-c1` vẫn phục vụ V1?

*Gợi ý:* Container cũ gắn với image ID được dùng lúc tạo. Việc đổi tag không làm cập nhật filesystem hiện có; cần tạo container mới.

**Câu 7.** Lệnh `docker restart first-web-c1` sau rebuild có nâng cấp image không?

*Gợi ý:* Không. Restart dùng lại container cũ. Để đổi image, cần recreate container theo quy trình phù hợp.

**Câu 8.** Host port `18080` đã bị chiếm; nên sửa ở đâu nếu ứng dụng trong container vẫn listen 8080?

*Gợi ý:* Có thể chọn host port khác, ví dụ `127.0.0.1:18082:8080`, không cần đổi port bên trong container nếu không có yêu cầu ứng dụng.

**Câu 9.** Docker CLI của bạn đang chọn remote context `staging` và chạy `docker run -p 18080:8080 ...`. Vì sao truy cập `127.0.0.1:18080` trên laptop có thể không thấy trang?

*Gợi ý:* Published port thuộc host đang chạy Docker Engine staging; context không tự tunnel cổng ứng dụng về laptop.

**Câu 10.** Vì sao cần cả `docker logs` và HTTP request, thay vì chỉ dựa vào trạng thái `Up`?

*Gợi ý:* Trạng thái running chứng minh tiến trình chính còn tồn tại, không chứng minh dịch vụ đã ready hoặc trả nội dung đúng.

## 18. Tổng kết và bước tiếp theo

Quy trình tối thiểu cần nhớ là **chuẩn bị Dockerfile và context → `docker build -t` → `docker image inspect` → `docker run -d -p` → `docker ps`/`logs`/`exec`/`inspect` → kiểm tra HTTP → dọn dẹp đúng phạm vi**. Mỗi lệnh trả lời một câu hỏi riêng: đã build đúng image chưa, container có đang chạy không, cấu hình runtime ra sao, và người dùng có thực sự truy cập được ứng dụng không.

Điểm quan trọng nhất của bài thực hành là **image không phải container**. Sửa mã nguồn, build lại hoặc đổi tag không cập nhật tự động những container đã tạo. Khi triển khai Docker/Compose thực tế, cần cơ chế phát hành/recreate có kiểm soát và kiểm chứng kết quả sau mỗi lần thay đổi. Hiểu vững bước đầu này là nền tảng để học BuildKit, multi-stage build, quản lý network/volume, tối ưu image và vận hành chuỗi cung ứng an toàn.

## Tài liệu tham khảo chính thức

- [Docker Docs — docker image build](https://docs.docker.com/reference/cli/docker/image/build/): cú pháp build, context và các tùy chọn.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `FROM`, `WORKDIR`, `COPY`, `USER`, `EXPOSE` và `CMD`.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): các loại context và `.dockerignore`.
- [Docker Docs — Docker build overview](https://docs.docker.com/build/concepts/overview/): vai trò của builder và BuildKit.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): tạo container, detached mode, publish port.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): trạng thái, image ID và cấu hình runtime.
- [Docker Docs — docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/) và [docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): kiểm tra ứng dụng đang chạy.
- [Docker Docs — Compose file build specification](https://docs.docker.com/reference/compose-file/build/): build context và Dockerfile trong Compose.
