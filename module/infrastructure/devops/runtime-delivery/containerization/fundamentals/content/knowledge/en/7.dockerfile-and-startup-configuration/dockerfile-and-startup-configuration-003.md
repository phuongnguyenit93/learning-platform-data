# Thiết lập thư mục làm việc với WORKDIR

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, bài học này hướng dẫn sử dụng `WORKDIR` để xác định thư mục làm việc bên trong image và container. Thư mục làm việc ảnh hưởng đến cách Docker diễn giải các đường dẫn tương đối, nơi lệnh build được thực thi và thư mục mặc định khi ứng dụng khởi chạy.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời phân biệt container với máy ảo. Trong quá trình xây dựng và chạy image, thiết lập `WORKDIR` rõ ràng giúp cấu trúc filesystem dễ hiểu, Dockerfile có thể tái lập và ứng dụng khởi chạy từ đúng vị trí.

## 1. WORKDIR là gì?

`WORKDIR` là chỉ thị trong Dockerfile dùng để đặt thư mục làm việc cho các chỉ thị tiếp theo và cấu hình thư mục làm việc mặc định của container. Docker tạo thư mục nếu nó chưa tồn tại.

Cú pháp:

```dockerfile
WORKDIR /path/to/workdir
```

Ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /usr/src/app
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
```

Sau `WORKDIR /usr/src/app`, các đường dẫn đích tương đối trong `COPY` và các lệnh `RUN` tiếp theo được diễn giải từ `/usr/src/app`. Khi container được khởi chạy, tiến trình mặc định cũng bắt đầu với working directory là `/usr/src/app`, trừ khi cấu hình lúc chạy ghi đè giá trị này.

`WORKDIR` không di chuyển source code từ máy host vào image. Nó chỉ thiết lập thư mục bên trong filesystem của image. Việc đưa file vào image vẫn do `COPY` hoặc `ADD` đảm nhiệm.

## 2. WORKDIR ảnh hưởng đến những chỉ thị nào?

WORKDIR có hiệu lực với các chỉ thị Dockerfile xuất hiện sau nó, đặc biệt:

| Chỉ thị | Ảnh hưởng của WORKDIR |
|---|---|
| `RUN` | Lệnh được thực thi với thư mục hiện tại là WORKDIR |
| `CMD` | Tiến trình mặc định khi container khởi chạy dùng WORKDIR làm thư mục làm việc |
| `ENTRYPOINT` | Tiến trình entrypoint mặc định dùng WORKDIR làm thư mục làm việc |
| `COPY` | Đường dẫn đích tương đối được tính từ WORKDIR |
| `ADD` | Đường dẫn đích tương đối được tính từ WORKDIR |

WORKDIR không thay đổi cách Docker tìm đường dẫn nguồn của `COPY` hoặc `ADD`. Đường dẫn nguồn tương đối của các chỉ thị này được tính từ build context, không phải từ WORKDIR. Sự khác biệt giữa source và destination rất quan trọng khi dự án có nhiều thư mục.

Ví dụ:

```dockerfile
FROM alpine:3.20
WORKDIR /opt/service
COPY config/app.yml ./config/app.yml
COPY scripts/ ./scripts/
RUN pwd && ls -la
```

Trong ví dụ này:

- `config/app.yml` và `scripts/` là đường dẫn nguồn bên trong build context.
- `./config/app.yml` và `./scripts/` là đường dẫn đích bên trong image, tính từ `/opt/service`.
- `RUN pwd` in ra `/opt/service`.

## 3. Đường dẫn tuyệt đối và tương đối

### 3.1. Đường dẫn tuyệt đối

Đường dẫn bắt đầu bằng `/` là đường dẫn tuyệt đối trong filesystem của container. Nó xác định vị trí cụ thể và không phụ thuộc WORKDIR trước đó.

```dockerfile
WORKDIR /app
WORKDIR /var/log/service
```

Sau chỉ thị thứ hai, thư mục làm việc là `/var/log/service`. Docker không nối đường dẫn này với `/app` vì đây là đường dẫn tuyệt đối.

Đường dẫn tuyệt đối thường dễ đọc và ít gây nhầm lẫn khi Dockerfile có nhiều stage hoặc nhiều chỉ thị `WORKDIR`.

### 3.2. Đường dẫn tương đối

Đường dẫn không bắt đầu bằng `/` được tính tương đối với WORKDIR hiện tại. Nếu chưa có WORKDIR được thiết lập trước đó, thư mục làm việc ban đầu của image nền sẽ được sử dụng; nếu image nền không khai báo thư mục làm việc thì mặc định là `/`.

```dockerfile
FROM alpine:3.20
WORKDIR /opt
WORKDIR service
WORKDIR logs
```

Thư mục làm việc cuối cùng là `/opt/service/logs`. Mỗi đường dẫn tương đối được nối vào thư mục làm việc hiện tại.

Khi dùng image nền của bên thứ ba, image đó có thể đã khai báo WORKDIR. Vì vậy, `WORKDIR app` có thể được nối vào thư mục mặc định của image nền thay vì trở thành `/app`. Nếu muốn xác định chính xác vị trí, nên dùng đường dẫn tuyệt đối.

### 3.3. Thay đổi WORKDIR nhiều lần

Dockerfile có thể có nhiều chỉ thị WORKDIR. Mỗi chỉ thị thay đổi thư mục làm việc cho các chỉ thị tiếp theo:

```dockerfile
WORKDIR /workspace
RUN mkdir -p build logs

WORKDIR /workspace/build
RUN pwd

WORKDIR /workspace
RUN pwd
```

Lệnh `pwd` thứ nhất in `/workspace/build`; lệnh thứ hai in `/workspace`. Thay đổi WORKDIR không xóa thư mục trước đó và cũng không chuyển file giữa các thư mục.

## 4. WORKDIR và biến môi trường

Có thể dùng biến môi trường đã được khai báo trước đó trong Dockerfile để tạo đường dẫn làm việc:

```dockerfile
FROM node:22-alpine
ENV APP_HOME=/opt/catalog-service
WORKDIR ${APP_HOME}
COPY package*.json ./
RUN npm ci
COPY . .
CMD ["node", "server.js"]
```

Docker mở rộng biến môi trường trong chỉ thị WORKDIR nếu biến đã được thiết lập trước đó bằng `ENV` hoặc được cung cấp trong phạm vi hợp lệ của Dockerfile. Thứ tự chỉ thị rất quan trọng: biến cần được khai báo trước WORKDIR sử dụng nó.

Nếu thay đổi giá trị `ENV APP_HOME` sau WORKDIR, thư mục làm việc đã được thiết lập không tự động di chuyển theo giá trị mới. Muốn đổi thư mục, cần khai báo một WORKDIR khác:

```dockerfile
ENV APP_HOME=/opt/catalog-service
WORKDIR ${APP_HOME}

ENV APP_LOG_DIR=/var/log/catalog-service
WORKDIR ${APP_LOG_DIR}
```

Khi sử dụng biến để tạo đường dẫn, nên chọn tên biến rõ nghĩa và bảo đảm giá trị không rỗng ngoài dự kiến. Đối với Dockerfile cần dễ đọc, đường dẫn tuyệt đối trực tiếp cũng là lựa chọn tốt.

## 5. WORKDIR và RUN

### 5.1. RUN sử dụng thư mục làm việc hiện tại

Mỗi lệnh `RUN` được thực thi trong thư mục làm việc đã được thiết lập tại thời điểm đó:

```dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
RUN python -m compileall .
```

Các lệnh `pip` và `python` chạy với working directory là `/app`. Đường dẫn `requirements.txt` và `.` cũng được hiểu tương đối với thư mục này trong shell của lệnh RUN.

### 5.2. RUN cd không thay thế WORKDIR

Có thể dùng `cd` trong một lệnh RUN:

```dockerfile
RUN cd /app && python -m compileall .
```

Tuy nhiên, `cd` chỉ thay đổi thư mục của shell đang thực thi lệnh RUN đó. Khi lệnh kết thúc, thư mục hiện tại của shell không được lưu để áp dụng cho RUN tiếp theo. Nếu cần các chỉ thị sau cùng dùng một thư mục, hãy khai báo WORKDIR:

```dockerfile
WORKDIR /app
RUN python -m compileall .
RUN python manage.py collectstatic --noinput
```

WORKDIR thể hiện ý định cấu hình thư mục làm việc của image một cách rõ ràng, thay vì lặp lại `cd` trong nhiều lệnh.

### 5.3. WORKDIR và build cache

WORKDIR là một phần của cấu hình image. Thay đổi WORKDIR có thể làm thay đổi metadata của image và cách thực thi các chỉ thị tiếp theo. Nếu một lệnh RUN dùng đường dẫn tương đối, thay đổi WORKDIR có thể làm kết quả lệnh thay đổi và ảnh hưởng đến cache của các bước build phía sau.

Nên khai báo WORKDIR ổn định trước các bước cài dependency, sau đó tổ chức `COPY` theo cách tận dụng cache. Ví dụ:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
CMD ["node", "src/server.js"]
```

Khi chỉ source code thay đổi mà file manifest dependency không đổi, Docker có thể tái sử dụng layer cài dependency đã được cache. WORKDIR giúp các đường dẫn trong ví dụ nhất quán.

## 6. WORKDIR và COPY/ADD

Đối với `COPY` và `ADD`, cần phân biệt rõ đường dẫn nguồn và đường dẫn đích.

```dockerfile
FROM alpine:3.20
WORKDIR /srv/app
COPY . .
COPY config/ ./config/
COPY README.md /tmp/README.md
```

Ý nghĩa:

- `COPY . .`: sao chép nội dung build context vào `/srv/app`.
- `COPY config/ ./config/`: nguồn `config/` lấy từ build context, đích là `/srv/app/config/`.
- `COPY README.md /tmp/README.md`: đích tuyệt đối `/tmp/README.md`, không phụ thuộc WORKDIR.

Đối với multi-stage build, source của `COPY --from` được xác định trong filesystem của stage hoặc image nguồn. Destination tương đối vẫn được tính từ WORKDIR của stage hiện tại:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /workspace
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:alpine
WORKDIR /usr/share/nginx/html
COPY --from=build /workspace/dist/ ./
```

Stage cuối dùng WORKDIR `/usr/share/nginx/html`; `./` trong destination được tính từ thư mục này. Mỗi stage có cấu hình và filesystem riêng dựa trên image mà nó kế thừa. Nên khai báo WORKDIR tường minh trong từng stage để người đọc biết chính xác các đường dẫn đích và lệnh sẽ hoạt động ở đâu.

## 7. WORKDIR và CMD/ENTRYPOINT

WORKDIR thiết lập thư mục mặc định cho tiến trình khởi chạy bởi `CMD` hoặc `ENTRYPOINT`. Điều này đặc biệt hữu ích khi ứng dụng sử dụng đường dẫn tương đối.

Ví dụ:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY target/app.jar ./app.jar
ENTRYPOINT ["java", "-jar", "app.jar"]
```

Khi container chạy, Java được khởi chạy với working directory là `/app`. Tên file `app.jar` trong lệnh tương đối với thư mục này.

Nếu dùng đường dẫn tuyệt đối trong ENTRYPOINT, vị trí thực thi file đã rõ ràng, nhưng WORKDIR vẫn quyết định thư mục hiện tại của tiến trình. Ứng dụng có thể dùng working directory để đọc file cấu hình tương đối, ghi file tạm hoặc tạo log.

Ví dụ với Node.js:

```dockerfile
FROM node:22-alpine
WORKDIR /usr/src/app
COPY package*.json ./
RUN npm ci --omit=dev
COPY src/ ./src/
CMD ["node", "src/server.js"]
```

Node.js chạy từ `/usr/src/app`; đường dẫn tương đối trong mã ứng dụng có thể được giải quyết từ thư mục này. Nếu ứng dụng tự thay đổi working directory trong lúc chạy, hành vi sau đó phụ thuộc vào logic của ứng dụng.

## 8. Ghi đè working directory khi chạy container

WORKDIR trong image đặt giá trị mặc định. Người vận hành có thể ghi đè thư mục làm việc cho một container cụ thể bằng `docker run --workdir` hoặc `-w`:

```bash
docker run --rm -w /tmp alpine:3.20 pwd
```

Kết quả là `/tmp`, dù image có thể khai báo WORKDIR khác. Nếu thư mục được chỉ định bằng `docker run -w` chưa tồn tại, Docker tạo thư mục đó trong filesystem của container.

Tùy chọn `--workdir` cũng có trên `docker exec` để đặt thư mục làm việc cho tiến trình được tạo thêm:

```bash
docker exec --workdir /app web-api pwd
```

Đường dẫn dùng với `docker exec --workdir` cần tồn tại trong container để tiến trình có thể chuyển vào đó. Việc ghi đè ở runtime chỉ áp dụng cho tiến trình được khởi chạy trong lần gọi đó; nó không sửa WORKDIR mặc định được lưu trong image và không thay đổi working directory của tiến trình chính đã chạy.

Docker Compose cũng có thuộc tính `working_dir` trong cấu hình service để ghi đè thư mục làm việc khi tạo container:

```yaml
services:
  api:
    image: example/api:1.0
    working_dir: /app
    command: ["node", "server.js"]
```

Nếu không khai báo `working_dir`, container sử dụng working directory mặc định của image.

## 9. Quyền sở hữu và user khi sử dụng WORKDIR

WORKDIR tạo thư mục nếu đường dẫn chưa tồn tại. Trong nhiều Dockerfile, các chỉ thị build ban đầu chạy dưới user `root`, do đó thư mục có thể được tạo với quyền sở hữu root. Nếu ứng dụng sau đó chạy bằng user không đặc quyền, cần bảo đảm user đó có quyền đọc, ghi hoặc thực thi ở những vị trí cần thiết.

Ví dụ thiết lập quyền sở hữu rõ ràng:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --chown=10001:10001 target/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Trong ví dụ, `COPY --chown` đặt owner/group của file được sao chép. Nếu ứng dụng cần ghi vào `/app`, phải bảo đảm thư mục đó cũng có quyền ghi phù hợp, ví dụ tạo thư mục và đặt ownership trước khi chuyển sang USER:

```dockerfile
FROM eclipse-temurin:21-jre
RUN mkdir -p /app && chown 10001:10001 /app
WORKDIR /app
COPY --chown=10001:10001 target/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "app.jar"]
```

Thực tế, ứng dụng thường chỉ cần quyền ghi vào thư mục dữ liệu hoặc thư mục tạm cụ thể, không nhất thiết cần ghi toàn bộ thư mục chứa mã ứng dụng. Nên cấp quyền tối thiểu theo yêu cầu thực tế.

## 10. Ví dụ Dockerfile hoàn chỉnh

Ví dụ multi-stage build cho ứng dụng Java:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B dependency:go-offline
COPY src/ ./src/
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
RUN mkdir -p /app && chown 10001:10001 /app
WORKDIR /app
COPY --from=build --chown=10001:10001 /workspace/target/app.jar ./app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Trong stage `build`, WORKDIR là `/workspace`, nơi Maven đọc `pom.xml`, source code và tạo artifact. Stage runtime có WORKDIR `/app`, nơi file JAR được sao chép đến và ứng dụng chạy. Hai stage dùng thư mục làm việc riêng, phù hợp với nhiệm vụ của từng stage.

Build và chạy thử:

```bash
docker build -t sample-java-api:1.0 .
docker run --rm --name sample-java-api -p 8080:8080 sample-java-api:1.0
```

Có thể kiểm tra cấu hình working directory trong image:

```bash
docker image inspect sample-java-api:1.0 \
  --format 'WorkingDir={{.Config.WorkingDir}}'
```

Và kiểm tra working directory của tiến trình trong container đang chạy:

```bash
docker exec sample-java-api pwd
```

Lệnh `docker exec` cần container `sample-java-api` đang chạy. Hãy thực hiện ở terminal khác trong khi lệnh `docker run` vẫn đang giữ container hoạt động.

## 11. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra hoặc xử lý |
|---|---|---|
| File được COPY vào sai thư mục | Nhầm đường dẫn nguồn build context với đường dẫn đích tương đối theo WORKDIR | Kiểm tra từng source/destination; dùng đường dẫn đích tuyệt đối khi cần rõ ràng |
| Lệnh RUN báo không tìm thấy file | Lệnh chạy ở WORKDIR khác với dự kiến | Thêm `RUN pwd && ls -la` để quan sát vị trí thực tế |
| `WORKDIR app` tạo thư mục không mong muốn | Image nền đã có WORKDIR khác | Kiểm tra WORKDIR của image nền hoặc dùng đường dẫn tuyệt đối |
| Ứng dụng không đọc được file cấu hình tương đối | Tiến trình khởi chạy với working directory khác dự kiến | Kiểm tra `.Config.WorkingDir`, lệnh khởi chạy và cấu hình runtime `-w`/`working_dir` |
| Tiến trình không ghi được file | Thư mục do root sở hữu hoặc user chạy ứng dụng không có quyền ghi | Kiểm tra `id`, `ls -ld`, `COPY --chown` và quyền thư mục |
| `docker exec -w` thất bại | Thư mục được chỉ định không tồn tại hoặc user không có quyền truy cập | Kiểm tra đường dẫn và quyền trước khi exec |
| Lệnh `cd` không ảnh hưởng RUN tiếp theo | `cd` chỉ thay đổi shell trong một RUN | Khai báo WORKDIR trước các lệnh cần dùng cùng thư mục |
| Multi-stage COPY đặt file sai vị trí | Nhầm đường dẫn source của stage nguồn với destination của stage hiện tại | Kiểm tra `--from`, source tuyệt đối trong stage nguồn và WORKDIR của stage đích |

Khi cần chẩn đoán, có thể dùng:

```bash
docker image inspect my-image:latest --format '{{.Config.WorkingDir}}'
docker exec my-container pwd
docker exec my-container ls -la
```

Lệnh `docker image inspect` xem cấu hình được lưu trong image. `docker exec` quan sát thư mục làm việc và filesystem của một tiến trình mới trong container đang chạy; nếu container không có `pwd` hoặc `ls`, hãy dùng công cụ sẵn có hoặc kiểm tra từ ứng dụng.

## 12. Nguyên tắc sử dụng WORKDIR

- Khai báo WORKDIR rõ ràng, thường bằng đường dẫn tuyệt đối như `/app`, `/srv/service` hoặc `/workspace`.
- Đặt WORKDIR trước các lệnh `COPY`, `RUN`, `CMD` và `ENTRYPOINT` cần dùng thư mục đó.
- Nhớ rằng source của `COPY` lấy từ build context, còn destination tương đối lấy từ WORKDIR.
- Dùng đường dẫn tương đối khi muốn tận dụng thư mục làm việc đã thiết lập; dùng đường dẫn tuyệt đối khi cần vị trí cố định.
- Khai báo WORKDIR riêng trong từng build stage để Dockerfile dễ đọc và bảo trì.
- Kiểm tra quyền sở hữu và quyền truy cập khi ứng dụng chạy bằng user không phải root.
- Dùng `docker run -w`, `docker exec -w` hoặc Compose `working_dir` khi cần ghi đè giá trị mặc định cho một lần chạy cụ thể.
- Không dựa vào `RUN cd` để cấu hình working directory cho các chỉ thị Dockerfile tiếp theo.

## 13. Kết luận

`WORKDIR` thiết lập thư mục làm việc bên trong image và là cơ sở để Docker diễn giải các đường dẫn tương đối trong những chỉ thị tiếp theo. Nó ảnh hưởng đến `RUN`, đường dẫn đích tương đối của `COPY`/`ADD`, và thư mục mặc định của tiến trình do `CMD` hoặc `ENTRYPOINT` khởi chạy. Đường dẫn tuyệt đối xác định vị trí rõ ràng; đường dẫn tương đối được nối với WORKDIR hiện tại.

Khai báo WORKDIR tường minh trong Dockerfile giúp tổ chức filesystem, giảm lỗi đường dẫn, tận dụng build cache và bảo đảm ứng dụng chạy từ vị trí dự kiến. Khi cần thay đổi cho một container cụ thể, có thể ghi đè bằng `docker run -w`, `docker exec -w` hoặc cấu hình `working_dir` của Compose mà không làm thay đổi mặc định đã lưu trong image.
