# USER để thay đổi danh tính thực thi

Trong Dockerfile, chỉ thị `USER` quy định **danh tính người dùng và nhóm chính** dùng để thực thi các lệnh `RUN` tiếp theo trong quá trình build, đồng thời đặt danh tính mặc định của tiến trình chính khi container được tạo từ image đó. Chọn đúng `USER` giúp ứng dụng hoạt động theo nguyên tắc **quyền tối thiểu**, tránh để một dịch vụ HTTP hoặc worker không cần quản trị hệ thống chạy với UID `0` (root). Tuy nhiên, đặt `USER` sai vị trí hoặc chưa chuẩn bị quyền thư mục thường dẫn tới lỗi `Permission denied`.

Bài học thuộc chương **Dockerfile** trong module Docker: các quyết định về `USER` liên quan trực tiếp tới Docker Engine, image/layer, BuildKit, container, bind mount, volume, Docker Compose và bảo mật chuỗi cung ứng. Mục tiêu không chỉ là thêm một dòng `USER 10001`, mà còn chứng minh ứng dụng **chạy được**, **ghi đúng nơi** và **không được cấp quá nhiều quyền**.

Sau bài này, bạn có thể:

- Viết đúng cú pháp `USER <user>[:<group>]` bằng tên hoặc UID/GID số.
- Phân biệt hiệu lực của `USER` trong bước `RUN` và trong `CMD`/`ENTRYPOINT`.
- Tạo tài khoản ứng dụng, chuẩn bị quyền trên file/thư mục và sử dụng `COPY --chown`.
- Xác minh user mặc định trong image và user thực tế của container.
- Hiểu thứ tự ưu tiên giữa Dockerfile `USER`, `docker run --user`, Compose `user:` và `docker exec --user`.
- Xử lý lỗi quyền với bind mount, named volume, multi-stage build, BuildKit cache/secret mount.
- Phân biệt cơ chế giảm quyền ứng dụng với rootless Docker, user namespaces và các biện pháp bảo vệ runtime khác.

## 1. User, group và quyền trong Linux container

Linux kiểm tra quyền đối với filesystem theo danh tính tiến trình và dữ liệu quyền của đối tượng. Tên tài khoản là một cách ánh xạ thân thiện; **UID/GID dạng số** mới là thông tin cốt lõi mà kernel dùng để kiểm tra ownership.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| UID | Mã người dùng | `0` thường là root, `10001` có thể là tài khoản ứng dụng |
| Primary GID | Nhóm chính của tiến trình | `10001` |
| Supplementary groups | Nhóm bổ sung có thể cấp quyền truy cập | GID `20000` cho thư mục chia sẻ |
| Owner/group của file | Danh tính sở hữu của đường dẫn | `10001:10001` |
| Mode/ACL | Quyền đọc, ghi, thực thi | Thư mục `750`, file `640` |

Ví dụ thư mục có owner `10001` và mode `700` cho phép chính UID đó truy cập; tiến trình UID `20002` thường bị từ chối trừ khi ACL hoặc cơ chế quyền khác cho phép. Với **thư mục**, quyền execute cần thiết để đi qua đường dẫn, còn quyền write và execute thường cần để tạo file bên trong.

Một tiến trình vẫn có thể chạy với UID `10001` dù image **không có tên người dùng** tương ứng trong `/etc/passwd`. Tuy nhiên, những phần mềm dùng `getpwuid`, `whoami`, `HOME` hoặc cần home directory có thể báo lỗi. Vì vậy UID số là đủ cho một số ứng dụng tối giản, nhưng tạo tài khoản đầy đủ trong image thường tốt hơn khi môi trường ứng dụng cần tên và thư mục home.

~~~mermaid
flowchart TD
    A["Dockerfile: USER 10001:10001"] --> B["Image Config.User"]
    B --> C["Docker Engine tạo container"]
    D["docker run --user / Compose user"] -.->|"Có thể ghi đè"| C
    C --> E["Tiến trình với UID/GID thực tế"]
    E --> F{"File/mount cấp đủ quyền?"}
    F -->|Có| G["Thực thi và ghi thành công"]
    F -->|Không| H["Permission denied"]
~~~

### 1.1. Docker image có mặc định chạy root không?

Nhiều image Linux cơ bản chạy với root khi không định nghĩa người dùng. Nhưng không thể suy luận **mọi image** đều như vậy: base image có thể khai báo `USER` sẵn, hoặc entrypoint có thể tự chuyển quyền sau khi khởi động. Cần đọc tài liệu image và kiểm tra cấu hình thực tế.

Trong container Linux, UID `0` là root của container; không mặc nhiên có mọi quyền của host trong mọi chế độ. Tuy vậy, root cùng capabilities, mount nhạy cảm hoặc Docker socket có thể tạo rủi ro nghiêm trọng. Chạy ứng dụng non-root là bước giảm phạm vi tác động khi ứng dụng có lỗi, **không phải ranh giới bảo mật duy nhất**.

## 2. Cú pháp và thời điểm USER có hiệu lực

Cú pháp:

~~~dockerfile
USER <user>[:<group>]
~~~

Các dạng **thay thế nhau**:

~~~dockerfile
USER appuser
USER appuser:appgroup
USER 10001
USER 10001:10001
~~~

`<user>` là username hoặc UID số. `<group>` là group name hoặc GID số. Dùng tên khi tài khoản/nhóm đã có trong image; dùng số khi muốn gắn với mã quyền rõ ràng, đặc biệt với mount và image tối giản.

Một điểm quan trọng trong Dockerfile: khi chỉ định rõ `USER appuser:appgroup`, group được nêu là primary group, và **các membership nhóm bổ sung cấu hình cho user trong image có thể không được giữ theo cách chạy chỉ với username**. Nếu ứng dụng cần nhóm chia sẻ, cấu hình và xác minh supplementary groups bằng cơ chế phù hợp ở runtime, chẳng hạn `--group-add`.

| Thời điểm | USER tác động ra sao? | Điều không tự xảy ra |
| --- | --- | --- |
| `RUN` xuất hiện **sau** `USER` trong cùng stage | Lệnh build chạy với UID/GID mới | Không tự `sudo` hoặc `chown` file |
| `CMD`/`ENTRYPOINT` khi chạy image | Tiến trình chính dùng user mặc định của image | Không tự giới hạn network/volume/tài nguyên |
| `docker run --user` | Ghi đè user khi tạo container cụ thể | Không sửa image gốc |
| Compose `user:` | Ghi đè cho service runtime | Không tự đổi owner bind mount |
| `docker exec --user` | Thay user **chỉ cho tiến trình exec mới** | Không đổi UID của PID 1 |

**Lưu ý:** `USER` áp dụng cho những lệnh `RUN` **đứng sau nó**, không tác động ngược tới các bước đã build. Trong một Dockerfile có nhiều stage, mỗi stage có môi trường cấu hình riêng.

### 2.1. So sánh USER, ENV USER và WORKDIR

~~~dockerfile
ENV USER=appuser
ENV HOME=/home/appuser
WORKDIR /app
USER 10001:10001
~~~

Đây là những chức năng khác nhau:

- `ENV USER=...` chỉ tạo biến môi trường; kernel không dùng giá trị này để chọn UID.
- `ENV HOME=...` không tạo thư mục home, không cấp quyền truy cập tới thư mục.
- `WORKDIR /app` chọn đường dẫn làm việc và có thể tạo thư mục nếu chưa tồn tại, nhưng **không bảo đảm ownership phù hợp** với user đang chạy.
- `USER 10001:10001` là thay đổi danh tính thực thi; ứng dụng cần quyền với các đường dẫn cụ thể.

Một Dockerfile có `USER` đúng cú pháp vẫn có thể thất bại nếu ứng dụng dùng `HOME` không tồn tại hoặc cố ghi vào `WORKDIR` thuộc root.

## 3. Ví dụ Dockerfile chạy HTTP service non-root

Thực hành với Node.js HTTP server nhỏ, không cần package ngoài Node.js. Thư mục:

~~~text
dockerfile-user-lab/
├── Dockerfile
├── server.js
└── .dockerignore
~~~

### 3.1. Tạo server.js

~~~javascript
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');

const port = Number(process.env.PORT || 3000);
const dataFile = path.join(process.env.DATA_DIR || '/var/lib/demo', 'events.log');

const server = http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/healthz') {
    res.writeHead(200, { 'content-type': 'text/plain' });
    res.end('ok\n');
    return;
  }

  if (req.method === 'POST' && req.url === '/write') {
    try {
      fs.appendFileSync(dataFile, 'event=' + Date.now() + '\n');
      res.writeHead(200, { 'content-type': 'text/plain' });
      res.end('saved\n');
    } catch (error) {
      console.error('Cannot write data:', error.code || error.message);
      res.writeHead(500, { 'content-type': 'text/plain' });
      res.end('write failed\n');
    }
    return;
  }

  res.writeHead(404, { 'content-type': 'text/plain' });
  res.end('not found\n');
});

server.listen(port, '0.0.0.0', () => {
  console.log('Listening on port ' + port
    + '; uid=' + process.getuid() + ' gid=' + process.getgid());
});

function shutdown(signal) {
  console.log('Received ' + signal);
  server.close(() => console.log('Server closed'));
}

process.on('SIGTERM', () => shutdown('SIGTERM'));
process.on('SIGINT', () => shutdown('SIGINT'));
~~~

Endpoint `GET /healthz` xác minh server, còn `POST /write` thêm một dòng dữ liệu thử nghiệm. Đây là ví dụ giáo dục về quyền file, không phải thiết kế API production hoàn chỉnh; hệ thống thực tế cần thêm timeout, retry, xác thực, bảo vệ dữ liệu và xử lý dừng mềm phù hợp.

### 3.2. Tạo Dockerfile

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:24-alpine

# Khi còn quyền cần thiết, tạo tài khoản và thư mục ghi.
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /app /var/lib/demo \
    && chown 10001:10001 /app /var/lib/demo

WORKDIR /app
COPY --chown=10001:10001 server.js ./server.js

ENV NODE_ENV=production \
    PORT=3000 \
    DATA_DIR=/var/lib/demo

# Từ đây, lệnh RUN kế tiếp và tiến trình mặc định dùng user này.
USER 10001:10001
EXPOSE 3000
CMD ["node", "server.js"]
~~~

**Phân tích:**

1. `FROM node:24-alpine` chọn base image có Node.js. Cú pháp `adduser`/`addgroup` trong ví dụ là của Alpine; Debian/Ubuntu có cú pháp và công cụ tài khoản khác.
2. `RUN` tạo account `appuser` với UID `10001`, group `appgroup` với GID `10001`, rồi chuẩn bị thư mục có quyền ghi cho ứng dụng.
3. `COPY --chown=10001:10001` gán owner cho file được copy vào image; không cần chạy một bước `chown` riêng chỉ cho file này.
4. `USER 10001:10001` được đặt **sau khi** chuẩn bị filesystem. Nó quy định danh tính của Node.js khi `CMD` thực thi.
5. `EXPOSE 3000` chỉ mô tả cổng trong image, **không** publish cổng của host.

Một ứng dụng không nhất thiết phải sở hữu toàn bộ mã nguồn mới đọc được mã; chỉ cần quyền đọc/thực thi thích hợp. Hạn chế quyền ghi tại những thư mục thực sự cần: trong ví dụ là `/var/lib/demo`, không phải toàn bộ `/` hoặc `/usr`.

Tạo `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
node_modules
coverage
*.log
*.pem
*.key
~~~

Điều chỉnh theo dự án thật. `.dockerignore` giúp không đưa secret và file phát triển không cần thiết vào build context; không tự bảo vệ nếu Dockerfile tải secret từ nguồn khác hoặc ghi secret trực tiếp trong `RUN`.

### 3.3. Build và xác minh metadata

Đứng trong thư mục chứa Dockerfile:

~~~bash
docker build -t user-lab:1 .
docker image inspect --format '{{.Config.User}}' user-lab:1
docker run --rm user-lab:1 id
~~~

Kết quả kỳ vọng là chuỗi `10001:10001` trong image config và UID/GID tương ứng khi thực thi `id` trong container. Lệnh `id` sau tên image **ghi đè CMD** cho container thử nghiệm này nên server không được khởi động trong lần kiểm tra.

Khởi động server:

~~~bash
docker run -d --name user-lab -p 127.0.0.1:8087:3000 user-lab:1
docker ps --filter name=user-lab
docker logs --tail 20 user-lab
~~~

Trên host, mở `http://127.0.0.1:8087/healthz` hoặc chạy:

~~~bash
curl http://127.0.0.1:8087/healthz
curl -X POST http://127.0.0.1:8087/write
~~~

Kỳ vọng: lần đầu trả `ok` và lần hai trả `saved`. Trong Windows PowerShell 5.1, `curl` có thể là alias, nên dùng `curl.exe` nếu cần cú pháp curl thật. Lệnh publish `127.0.0.1:8087:3000` chỉ mở cổng host trên loopback; ngoài môi trường thử nghiệm, cổng và cơ chế exposure cần được thiết kế riêng.

Kiểm tra danh tính và quyền thực tế:

~~~bash
docker exec user-lab id
docker exec user-lab sh -c 'ls -ldn /var/lib/demo; ls -ln /var/lib/demo'
docker logs --tail 30 user-lab
~~~

Ứng dụng vẫn ghi được file `events.log` dù không phải root, vì thư mục đã được cấp quyền phù hợp. File này nằm trong **writable layer** của container và sẽ biến mất khi xóa container; nếu cần lưu dữ liệu bền, phải dùng volume hoặc lưu trữ ngoài.

Kết thúc:

~~~bash
docker stop user-lab
docker rm user-lab
~~~

## 4. USER ảnh hưởng RUN trong build như thế nào?

Một lỗi thường gặp là chuyển sang non-root **trước** khi cài package hoặc tạo thư mục hệ thống.

~~~dockerfile
# Ví dụ dự kiến thất bại ở bước RUN:
FROM alpine:3.21
USER 10001:10001
RUN echo "demo" > /etc/my-config
~~~

Người dùng `10001` không có quyền ghi vào `/etc`. Tương tự, `RUN apk add` hoặc `RUN apt-get install` thường cần quyền ghi các thư mục hệ thống. Cách tổ chức phù hợp:

- Cài package, tạo tài khoản và chuẩn bị thư mục khi còn quyền phù hợp.
- Đặt `USER` không đặc quyền trước các bước chỉ cần quyền đọc hoặc quyền ghi trong workspace được cấp.
- Sử dụng `COPY --chown` hoặc cấp ownership chọn lọc để tránh phải chạy `chown -R` trên dữ liệu lớn ở layer sau.
- Kết thúc stage runtime bằng `USER` mong muốn.

### 4.1. Có thể thay USER nhiều lần không?

Có. Ví dụ:

~~~dockerfile
FROM alpine:3.21
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser

USER 10001:10001
RUN id

USER root
RUN mkdir -p /opt/config && chown 10001:10001 /opt/config

USER 10001:10001
CMD ["id"]
~~~

Lệnh `RUN id` đầu chạy với UID `10001`, bước tạo thư mục chạy dưới root, và `CMD` cuối cùng lại chạy non-root. Đây là minh họa cú pháp, **không phải khuyến nghị** chuyển đổi quyền nhiều lần không cần thiết. Thông thường, gom các bước root ở phần đầu Dockerfile giúp dễ kiểm tra đặc quyền và cache.

### 4.2. USER không đổi ownership một cách tự động

| Chỉ thị | Vai trò | Lưu ý |
| --- | --- | --- |
| `USER 10001:10001` | Chọn danh tính cho RUN/runtime | Không tự chown file |
| `WORKDIR /app` | Đặt thư mục làm việc | Thư mục được tạo có thể không thuộc user ứng dụng |
| `COPY server.js /app/` | Copy file | Owner mặc định thường là root nếu không dùng tùy chọn khác |
| `COPY --chown=10001:10001 server.js /app/` | Copy với owner cụ thể | Quyền này nằm trong image, không đổi bind mount |
| `RUN chown ...` | Thay quyền sở hữu ở build | Cần quyền thực thi phù hợp |
| `RUN chmod ...` | Thay mode bits | Tránh mở quyền rộng hơn cần thiết |

Nếu dùng `COPY --chown=appuser:appgroup`, builder cần tìm các tên đó trong dữ liệu user/group của image tại bước copy. Với image không có mục tương ứng, dạng số `COPY --chown=10001:10001` đơn giản và dễ dự đoán hơn.

Ở layer image, `RUN chown` với lượng file lớn có thể phát sinh chi phí build và thay đổi layer. Khi có thể, đặt owner ngay tại `COPY`; đồng thời đảm bảo thiết kế layer/cache của BuildKit hợp lý, không tạo các bước thừa chỉ để sửa cùng một file nhiều lần.

## 5. USER trong multi-stage Dockerfile

Mỗi chỉ thị `FROM` mở một stage mới, nhận cấu hình từ **base image của stage đó**. `USER` của stage builder không tự được chuyển sang stage runtime khác.

Ví dụ Dockerfile multi-stage độc lập:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS builder
RUN mkdir -p /out \
    && printf 'built artifact\n' > /out/result.txt

FROM alpine:3.21 AS runtime
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /app \
    && chown 10001:10001 /app

WORKDIR /app
COPY --from=builder --chown=10001:10001 /out/result.txt ./result.txt
USER 10001:10001
CMD ["cat", "/app/result.txt"]
~~~

Lưu ví dụ này trong **thư mục thử nghiệm riêng**; đừng ghi đè Dockerfile Node.js ở phần trước nếu còn dùng nó. Chạy:

~~~bash
docker build -t multi-user:1 .
docker image inspect --format '{{.Config.User}}' multi-user:1
docker run --rm multi-user:1 id
docker run --rm multi-user:1
~~~

Image runtime dùng UID/GID `10001` và chỉ cần artifact `result.txt` từ builder. Việc dùng `COPY --from=builder --chown=10001:10001` tránh bỏ quên owner khi chuyển file giữa stage. Nếu stage cuối có `FROM` từ một base image khác, hãy đọc `Config.User` của base đó thay vì mặc định rằng nó có user giống builder.

### 5.1. Kiểm tra base image đã có USER hay chưa

~~~bash
docker image inspect --format '{{.Config.User}}' node:24-alpine
~~~

Nếu trường này là chuỗi rỗng, trên nhiều Linux image đó có nghĩa default là root. Tuy nhiên entrypoint có thể chuyển quyền khi khởi động, và một số base image khác đã khai báo non-root. Khi dùng base đã có `USER`, những bước cài package có thể cần đặt lại quyền build có kiểm soát rồi **chuyển về user ứng dụng trước khi kết thúc stage runtime**.

## 6. Runtime có thể ghi đè USER của Dockerfile

Image metadata định nghĩa **mặc định**, không khóa danh tính của mọi container.

### 6.1. docker run --user

~~~bash
docker run --rm user-lab:1 id
docker run --rm --user 0:0 user-lab:1 id
docker run --rm --user 20002:20002 user-lab:1 id
~~~

Lệnh đầu dùng user mặc định `10001:10001`; lệnh hai chạy với root trong container để minh họa thứ tự ưu tiên; lệnh ba chạy UID/GID khác. Không nên dùng `--user 0:0` như giải pháp lâu dài cho lỗi permission.

UID `20002` có thể đọc file mã nguồn được cấp quyền đọc, nhưng không nhất thiết ghi được vào `/var/lib/demo` vốn thuộc UID `10001`. Khi đổi danh tính ở runtime, cần đánh giá **tất cả đường dẫn ghi**, đặc biệt là volume và thư mục cache.

### 6.2. Docker Compose user

Ví dụ `compose.yaml`:

~~~yaml
services:
  api:
    image: user-lab:1
    user: "10001:10001"
    ports:
      - "127.0.0.1:8087:3000"
    restart: unless-stopped
~~~

Chạy:

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec api id
docker compose down
~~~

Thuộc tính `user:` của Compose chọn danh tính cho service và có thể ghi đè `USER` của image. Nếu cần supplementary groups cho tài nguyên chia sẻ, sử dụng `group_add:` theo quyền được cấp. Tránh thêm user ứng dụng vào nhóm có quyền điều khiển Docker socket.

Không mặc định biến `UID` hoặc `GID` sẵn có và giống nhau trong PowerShell, Bash, macOS hay runner CI. Nếu dùng UID/GID động, dự án phải mô tả nguồn giá trị và fallback rõ ràng.

### 6.3. docker exec --user

Khi `user-lab` đang chạy:

~~~bash
docker exec user-lab id
docker exec --user 20002:20002 user-lab id
docker inspect --format '{{.Config.User}}' user-lab
~~~

Lệnh `docker exec --user` chỉ thay danh tính **tiến trình phụ mới được tạo**, không thay cấu hình `Config.User` hoặc UID/GID của tiến trình Node.js chính. Khi container đã `exited`, `docker exec` không còn chạy được; hãy xem `docker ps -a`, `docker logs` và exit code.

## 7. USER và quyền trên bind mount, named volume

Runtime mount có thể **che hoàn toàn nội dung và quyền** của thư mục được tạo trong image. Do đó `RUN chown /var/lib/demo` ở build không đảm bảo quyền ghi trên một mount tới chính đường dẫn này.

~~~mermaid
flowchart TD
    A["Image: /var/lib/demo owner 10001"] --> B["Mount vào /var/lib/demo"]
    C["Nguồn bind/volume: ownership riêng"] --> B
    B --> D["Container thấy filesystem của mount"]
    E["Tiến trình UID 10001"] --> F{"Owner/group/mode cho ghi?"}
    D --> F
    F -->|Có| G["Ghi dữ liệu thành công"]
    F -->|Không| H["Permission denied"]
~~~

### 7.1. Bind mount

Ví dụ trên Docker Engine Linux: thư mục host `./data` có owner UID `1000` và mode `700`. Container chạy `USER 10001:10001` thường không thể ghi vào bind mount đó. `COPY --chown` và `chown` trong Dockerfile không sửa ownership của **nguồn mount trên host**.

Quy trình xử lý:

1. Dùng `id` trong container để xác định UID, primary GID và các nhóm bổ sung.
2. Kiểm tra owner/group/mode/ACL của **đường dẫn thật trên host** và các thư mục cha.
3. Cấp owner/group đúng mục đích hoặc dùng nhóm chia sẻ có kiểm soát.
4. Không dùng `chmod -R 777`, `--privileged` hoặc `--user 0` để lách lỗi nếu không có lý do hợp lệ.

Trên Docker Desktop cho Windows/macOS, file sharing qua backend Linux có cơ chế mapping quyền khác Linux host trực tiếp. Vì vậy phép thử local không chứng minh cấu hình sẽ hoạt động y hệt trên CI hoặc máy chủ Linux production.

### 7.2. Named volume và chuyển UID

Named volume được Docker quản lý và có thể tồn tại sau khi container bị xóa. Nhưng dữ liệu trong volume vẫn có owner/mode/ACL. Volume mới và volume đã chứa dữ liệu có thể có ownership khác nhau, nên đừng giả định chỉ cần thêm `USER 10001` là toàn bộ dữ liệu cũ tự đổi quyền.

Khi cập nhật image từ UID `1000` sang UID `10001`, cần coi việc chuyển owner của dữ liệu là **migration**: backup trước, đánh giá tương thích, thay quyền đúng phạm vi, kiểm thử đọc/ghi và có phương án rollback. Không chạy `docker compose down --volumes` như cách “chữa” lỗi permission vì nó có thể xóa dữ liệu bền.

### 7.3. Read-only filesystem

`USER` không làm filesystem tự chuyển sang chỉ đọc. Có thể kết hợp với `--read-only` và cấp đường dẫn ghi qua `--tmpfs` hoặc volume:

~~~bash
docker run --rm --user 10001:10001 --read-only --tmpfs /tmp:rw,size=16m,uid=10001,gid=10001 alpine:3.21 sh -c 'id; echo ok > /tmp/check.txt; cat /tmp/check.txt'
~~~

Tác vụ ví dụ chỉ ghi trong `/tmp`. Với ứng dụng thật, cần thống kê các đường dẫn cache, socket, log, pid file và dữ liệu bền để cấp mount chính xác. Dữ liệu `tmpfs` không phải lưu trữ bền vững.

## 8. USER kết hợp BuildKit cache và secret mount

Sau khi chuyển sang non-root, `RUN --mount` của BuildKit cũng thực thi dưới user đó. Mount tạm phải có owner/mode phù hợp, nếu không các tác vụ cài package hoặc đọc secret vẫn bị từ chối.

### 8.1. Cache mount

Ví dụ syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser \
    && mkdir -p /home/appuser/.cache \
    && chown -R 10001:10001 /home/appuser

USER 10001:10001
RUN --mount=type=cache,target=/home/appuser/.cache,uid=10001,gid=10001 \
    sh -c 'echo cached > /home/appuser/.cache/example.txt'
~~~

`uid`/`gid` ở cache mount quy định ownership khi tạo thư mục cache; chúng không tự chuyển ownership của mọi tệp đã tồn tại trong một cache dùng lại. Cache BuildKit là dữ liệu trung gian được quản lý riêng, không mặc nhiên trở thành layer của image phát hành.

### 8.2. Secret mount với quyền đọc được chỉ định

Không `COPY` token vào image rồi xóa bằng `RUN rm` ở layer sau. Nội dung secret vẫn có thể nằm trong layer cũ. BuildKit cung cấp secret tạm thời:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN addgroup -S -g 10001 appgroup \
    && adduser -S -D -H -u 10001 -G appgroup appuser

USER 10001:10001
RUN --mount=type=secret,id=private_token,uid=10001,gid=10001,mode=0400 \
    sh -c 'test -r /run/secrets/private_token'
~~~

Đây là mẫu minh họa cú pháp; bước build này cần pipeline cấp một secret có `id=private_token` và sẽ lỗi nếu secret bắt buộc không được cung cấp. Trong môi trường thật, chỉ định `docker build --secret id=private_token,src=...` bằng nguồn secret được tổ chức quản lý. Không tạo token thật để luyện tập, không in secret ra log và không copy secret sang artifact. Các giá trị `uid`, `gid` và `mode` quyết định user hiện tại có thể đọc mount hay không.

Ngoài quyền `USER`, chuỗi cung ứng còn đòi hỏi cập nhật base image, kiểm soát dependency, kiểm tra image digest, quét lỗ hổng và quản trị quyền registry.

## 9. Giới hạn bảo mật của USER

Chạy non-root là một lớp phòng vệ, không phải bằng chứng container đã an toàn tuyệt đối.

| Cơ chế | Phạm vi | Quan hệ với USER |
| --- | --- | --- |
| `USER` | User mặc định trong image và các bước `RUN` tiếp theo | Lựa chọn danh tính ứng dụng |
| `--user` / Compose `user:` | User khi tạo một container/service | Có thể ghi đè image USER |
| Rootless Docker | Mô hình daemon/container không chạy với daemon root | Không đồng nghĩa với đặt USER non-root |
| User namespace remapping | Ánh xạ UID/GID của container sang UID/GID khác trên host | Không tự quyết định user ứng dụng |
| `--read-only` | Giới hạn ghi lớp filesystem container | Mount ghi vẫn cần quản lý |
| `--cap-drop`, seccomp, AppArmor/SELinux | Giảm một số quyền và syscall | Bổ sung, không thay UID |
| `--memory`, `--cpus` | Giới hạn tài nguyên | Không thay quyền filesystem |

Ngay cả khi chạy UID `10001`, ứng dụng vẫn có thể đọc secret được cấp cho nó, ghi/xóa file trên volume có quyền, truy cập mạng hoặc thực hiện những syscall được cho phép. Vì vậy nên kết hợp image non-root với cấu hình mount, capabilities, giới hạn tài nguyên, logging, health check, quản lý secret và kiểm soát Docker Engine.

**Docker socket là điểm nhạy cảm:** container được mount `/var/run/docker.sock` và được cấp quyền truy cập socket có thể điều khiển nhiều tài nguyên Engine. Việc user trong container không phải root **không tự loại bỏ** rủi ro nếu nó vẫn có quyền gọi daemon.

## 10. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra / khắc phục |
| --- | --- | --- |
| `RUN apk add` hoặc `apt-get` thất bại | Đã chuyển sang non-root trước khi cài package | Đặt bước cài package trước `USER` hoặc điều chỉnh stage build |
| `unable to find user appuser` | Username không tồn tại trong image | Tạo tài khoản hoặc dùng UID số |
| `unable to find group appgroup` | Group chưa có trong image | Tạo group hoặc sử dụng GID số |
| `COPY --chown=appuser` lỗi | Tên chưa được tạo hoặc image tối giản thiếu thông tin account | Dùng UID/GID số hoặc tạo user trước COPY |
| `whoami` lỗi nhưng `id` đúng | UID số không có entry trong `/etc/passwd` | Bổ sung account nếu ứng dụng cần tra cứu tên |
| Ứng dụng lỗi `EACCES` ở `/app` | Thư mục do WORKDIR tạo chưa được cấp quyền ghi | Dùng `id`, `ls -ldn` và cấp quyền đúng đường dẫn |
| Cache, npm, pip không ghi được | HOME/cache folder thuộc root hoặc không tồn tại | Tạo home/cache và chown trước USER, dùng cache mount phù hợp |
| Chạy trên laptop được nhưng CI lỗi | UID/GID hoặc bind mount mapping khác | So sánh id, owner/mode và backend Docker |
| `COPY --chown` không sửa quyền bind mount | Mount che quyền của thư mục trong image | Sửa quyền trên nguồn mount, không chỉ sửa Dockerfile |
| Image multi-stage cuối chạy root | Chỉ đặt USER trong builder, không ở stage cuối | Kiểm tra Dockerfile runtime và image `Config.User` |
| Thêm user mới làm volume không ghi được | Dữ liệu volume cũ thuộc UID/GID khác | Backup và migration quyền có kiểm soát |
| Service non-root không bind được cổng | Hạn chế cổng đặc quyền hoặc chính sách runtime | Xem listen port/capabilities; ưu tiên cổng cao khi phù hợp |
| `docker exec` báo container không chạy | PID 1 đã thoát | Xem `docker ps -a`, `docker logs`, `docker inspect` |

Các lệnh quan sát:

~~~bash
docker image inspect --format '{{.Config.User}}' user-lab:1
docker ps -a --filter name=user-lab
docker inspect --format '{{.Config.User}} {{.State.Status}}' user-lab
docker logs --tail 50 user-lab
docker exec user-lab id
docker exec user-lab sh -c 'ls -ldn /app /var/lib/demo'
~~~

Những lệnh `docker exec` chỉ chạy được khi container còn ở trạng thái `running`; `inspect` cần đối tượng còn tồn tại. Với image không có shell, `ls` hoặc `id`, phải dùng phương thức debug phù hợp với chính sách tổ chức thay vì mặc định công cụ luôn có sẵn.

Để phân tích một lỗi permission, thu thập tối thiểu: UID/GID và các nhóm của tiến trình, owner/mode/ACL của đường dẫn, nguồn và loại mount, `Config.User` trong image/container, user ghi đè ở Compose và backend Docker. Không suy luận “phải chạy root” từ một thông báo lỗi đơn lẻ.

## 11. Bài thực hành tổng hợp

### Bài A: USER ở build và runtime

1. Tạo `Dockerfile` và `server.js` như phần 3, rồi build `user-lab:1`.
2. Dùng `docker image inspect --format '{{.Config.User}}'` và `docker run --rm user-lab:1 id` để xác minh user.
3. Chạy cùng image với `--user 20002:20002` và so sánh kết quả `id`.
4. Trong bản Dockerfile thử nghiệm, đưa một `RUN` cần ghi vào `/etc` xuống sau `USER` và giải thích vì sao build thất bại. Hoàn tác thử nghiệm.
5. Giải thích khác biệt giữa `USER`, `ENV USER`, `WORKDIR` và `COPY --chown`.

### Bài B: Kiểm tra quyền ghi

1. Khởi động `user-lab`, gọi `GET /healthz` và `POST /write`.
2. Kiểm tra `docker exec user-lab id` và `ls -ln /var/lib/demo`.
3. Dùng container tạm chạy UID `20002` và thử ghi vào một đường dẫn thuộc `10001`; giải thích kết quả `Permission denied`.
4. Mô tả tình huống bind mount từ host có owner `1000` lên `/var/lib/demo`. Đề xuất thay đổi quyền tối thiểu.
5. Nêu vì sao thay UID trên image có volume chứa dữ liệu cũ cần backup và migration.

### Bài C: Multi-stage, Compose và bảo mật

1. Build Dockerfile multi-stage ở phần 5 trong thư mục riêng; kiểm tra `Config.User` của image runtime.
2. Dùng Compose `user: "10001:10001"` và `docker compose exec api id` để xác minh.
3. Giải thích vì sao `COPY --from=builder --chown=10001:10001` hữu ích.
4. Nêu cách dùng BuildKit secret mount khi `RUN` thực thi dưới non-root.
5. Liệt kê ba biện pháp ngoài `USER` để giảm rủi ro: hạn chế mount/socket, giảm capabilities, quản lý secret, kiểm soát resource hoặc quét image.

**Tiêu chí hoàn thành:** bạn dự đoán được danh tính thực thi của mỗi `RUN` và tiến trình runtime, tạo được image chạy non-root nhưng vẫn ghi được vào đúng thư mục, phân biệt default image với runtime override, và giải thích nguyên nhân lỗi quyền trên bind mount/volume. Đây là nền tảng để xây dựng Dockerfile an toàn hơn và triển khai ứng dụng nhất quán qua Docker Engine, BuildKit và Compose.

### Tài liệu tham khảo

- [Dockerfile reference: USER](https://docs.docker.com/reference/dockerfile/#user)
- [Dockerfile reference: COPY --chown](https://docs.docker.com/reference/dockerfile/#copy---chown---chmod)
- [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/)
- [Docker: Multi-stage builds](https://docs.docker.com/build/building/multi-stage/)
- [Docker: Optimize cache](https://docs.docker.com/build/cache/optimize/)
- [Docker: Build secrets](https://docs.docker.com/build/building/secrets/)
- [Docker CLI: docker container run](https://docs.docker.com/reference/cli/docker/container/run/)
- [Docker Compose: services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Engine: rootless mode](https://docs.docker.com/engine/security/rootless/)
- [Docker Engine: user namespace remapping](https://docs.docker.com/engine/security/userns-remap/)
