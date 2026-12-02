# Cấu trúc Dockerfile và mối quan hệ với build context

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Dockerfile là bản mô tả các bước tạo image; build context là tập tin mà builder được phép sử dụng trong quá trình build. Hai thành phần này phối hợp để tạo ra image có thể tái lập và phân phối.

Hiểu rõ Dockerfile và build context giúp tránh những lỗi phổ biến như `COPY` sai đường dẫn, vô tình đưa file bí mật vào image, làm cache build mất hiệu quả hoặc tạo image chứa nhiều công cụ và dữ liệu không cần thiết. Bài học này trình bày cấu trúc Dockerfile, vai trò của các chỉ thị thường gặp, cách Docker chọn build context và quy trình tổ chức một lần build.

## 1. Dockerfile và build context là hai phần khác nhau

**Dockerfile** là file văn bản chứa các chỉ thị để builder tạo image. Nó mô tả image nền, thư mục làm việc, các lệnh cài đặt, file cần sao chép, người dùng và lệnh mặc định khi container khởi chạy.

**Build context** là tập hợp file và thư mục được gửi hoặc cung cấp cho builder để sử dụng trong quá trình build. Với lệnh `docker build`, đối số cuối cùng thường chỉ định context. Khi dùng một thư mục trên máy, thư mục đó là gốc để phân giải các đường dẫn nguồn trong `COPY` và `ADD`.

Ví dụ cấu trúc dự án:

```text
orders-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
├── mvnw
├── .mvn/
│   └── wrapper/
├── src/
│   ├── main/
│   └── test/
├── README.md
└── local-data/
```

Chạy lệnh từ thư mục dự án:

```bash
docker build -t orders-api:1.0 .
```

Dấu `.` cuối lệnh là build context: thư mục hiện tại `orders-api`. Dockerfile mặc định được tìm tại `Dockerfile` trong context. Các đường dẫn nguồn trong `COPY` được tính từ gốc context, không phải từ thư mục chứa lệnh `COPY` trong Dockerfile.

```mermaid
flowchart TD
    A[Thư mục dự án: build context] --> B[Dockerfile]
    A --> C[Source code và dependency]
    A --> D[.dockerignore lọc nội dung]
    B --> E[Docker builder]
    C --> E
    D --> E
    E --> F[Image gồm các layer và metadata]
```

Dockerfile chỉ thị builder cần làm gì; context cung cấp những file mà các chỉ thị được phép tham chiếu. Dockerfile có thể nằm ở một đường dẫn khác với context nếu chỉ định `-f`, nhưng điều đó không làm thay đổi gốc context.

## 2. Chọn Dockerfile và build context khi chạy lệnh build

Cú pháp tổng quát:

```bash
docker build [OPTIONS] PATH | URL | -
```

Đối số cuối là nguồn build context. Một số cách dùng thường gặp:

```bash
# Dockerfile mặc định và context là thư mục hiện tại
docker build -t orders-api:1.0 .

# Chỉ định Dockerfile riêng, context vẫn là thư mục dự án
docker build -f docker/Dockerfile -t orders-api:1.0 .

# Context là thư mục con; Dockerfile được chỉ định riêng
docker build -f ./build/Dockerfile -t orders-api:1.0 ./service
```

Ở lệnh thứ ba, context là `./service`. Do đó, `COPY` phải tham chiếu các file bên trong `service`, kể cả khi Dockerfile nằm trong thư mục `build`. Việc chỉ định `-f` chọn Dockerfile; đối số cuối mới xác định context.

Một số builder còn hỗ trợ context từ Git repository, URL hoặc tar archive. Khi dùng remote context, cần hiểu builder lấy revision hoặc nội dung nào, nhất là khi URL trỏ tới nhánh có thể thay đổi. Trong bài thực hành cơ bản, dùng thư mục cục bộ giúp nhìn rõ file nào được đưa vào build.

### Ví dụ minh họa sự khác nhau giữa vị trí Dockerfile và context

Giả sử dự án có cấu trúc:

```text
workspace/
├── service/
│   ├── pom.xml
│   └── src/
└── build/
    └── Dockerfile
```

Lệnh:

```bash
docker build -f build/Dockerfile -t sample-api:1.0 service
```

chọn `build/Dockerfile` làm Dockerfile và `service` làm context. Trong Dockerfile, có thể dùng:

```dockerfile
COPY pom.xml /workspace/pom.xml
COPY src/ /workspace/src/
```

Những đường dẫn trên được tính từ `service`, không phải từ `workspace` hay `build`. Dockerfile không thể dùng `COPY ../secret.txt ...` để đi ra ngoài context. Giới hạn này giúp builder chỉ truy cập tập file được chọn làm đầu vào build.

## 3. Cấu trúc cơ bản của Dockerfile

Dockerfile gồm các chỉ thị, thường viết mỗi chỉ thị trên một dòng. Tên chỉ thị không phân biệt chữ hoa chữ thường, nhưng quy ước viết chữ hoa giúp dễ đọc.

Một Dockerfile đơn giản:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

COPY target/orders-api.jar app.jar

EXPOSE 8080

USER 10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Ý nghĩa:

1. `FROM` chọn image nền.
2. `WORKDIR` đặt thư mục làm việc cho các chỉ thị tiếp theo và command mặc định.
3. `COPY` đưa artifact từ build context vào image.
4. `EXPOSE` mô tả cổng ứng dụng dự kiến lắng nghe.
5. `USER` đặt danh tính chạy các chỉ thị tiếp theo và tiến trình mặc định.
6. `ENTRYPOINT` xác định chương trình chính khi container chạy.

Dockerfile có thể chứa nhiều giai đoạn build (multi-stage), nhiều chỉ thị `COPY`/`RUN` và các cấu hình bổ sung. Mỗi chỉ thị có ngữ nghĩa riêng; cần phân biệt chỉ thị tạo filesystem layer với chỉ thị đặt metadata.

### Parser directive và comment

Dockerfile hỗ trợ comment bắt đầu bằng `#`. Một số parser directive như `syntax` có thể xuất hiện ở đầu file để chọn Dockerfile frontend, ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
```

Parser directive cần đặt ở đầu file trước các chỉ thị thông thường. Dòng comment thường chỉ dành cho người đọc và không tạo layer. Các dòng lệnh dài có thể nối bằng ký tự `\` theo cú pháp Dockerfile; cần đặt ký tự nối đúng vị trí và tránh ký tự trắng ngoài ý muốn sau dấu nối.

## 4. Các chỉ thị Dockerfile quan trọng

### `FROM`: chọn image nền

`FROM` xác định image nền cho một build stage. Dockerfile có thể có nhiều `FROM` để tạo multi-stage build.

```dockerfile
FROM eclipse-temurin:21-jdk AS build
```

`AS build` đặt tên cho stage để stage khác có thể tham chiếu bằng `COPY --from=build`. Có thể dùng tag hoặc digest cho image nền; pin digest giúp cố định nội dung image được dùng trong build khi cần tái lập.

Dockerfile có thể khai báo `ARG` trước `FROM` để tham số hóa tên image nền:

```dockerfile
ARG JDK_IMAGE=eclipse-temurin:21-jdk
FROM ${JDK_IMAGE} AS build
```

`ARG` trước `FROM` có phạm vi dùng trong các lệnh `FROM`; nếu cần dùng lại giá trị bên trong stage, khai báo lại `ARG` trong stage đó.

### `RUN`: thực thi lệnh trong quá trình build

`RUN` chạy lệnh khi builder tạo image. Thay đổi filesystem do lệnh tạo ra được lưu trong layer của stage.

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
```

Gộp các bước liên quan trong một `RUN` giúp dọn cache package trong cùng layer tạo ra nó. Nếu tạo một layer rồi mới xóa file ở layer sau, dữ liệu vẫn có thể nằm trong layer trước và làm image lớn.

`RUN` có shell form và exec form. Shell form thường chạy qua shell mặc định của image; exec form truyền trực tiếp executable và đối số:

```dockerfile
RUN ["/bin/sh", "-c", "echo building"]
```

Không đưa secret vào câu lệnh `RUN` thông qua build argument hoặc biến môi trường nếu giá trị có thể bị lưu trong metadata, log hoặc layer. Với BuildKit, dùng secret mount cho dữ liệu xác thực cần thiết trong thời gian build.

### `COPY`: đưa file từ context vào image

`COPY` sao chép file hoặc thư mục từ build context vào filesystem của stage hiện tại:

```dockerfile
WORKDIR /app
COPY pom.xml ./
COPY src/ ./src/
```

Đường dẫn nguồn được tính từ gốc context. Đường dẫn đích được tính theo filesystem của image và có thể là đường dẫn tuyệt đối hoặc tương đối với `WORKDIR`. Có thể dùng nhiều nguồn nếu đích là thư mục.

Một số tùy chọn hữu ích:

```dockerfile
COPY --chown=10001:10001 app.jar /app/app.jar
COPY --chmod=0444 config/default.yml /app/config/default.yml
```

`--chown` đặt owner/group cho file được sao chép trên Linux; `--chmod` đặt mode khi frontend và builder hỗ trợ. Những tùy chọn nâng cao như `--link` cũng có thể được hỗ trợ tùy phiên bản Dockerfile frontend.

### `ADD`: sao chép với một số khả năng bổ sung

`ADD` tương tự `COPY` nhưng có thêm hành vi, ví dụ tự giải nén một số archive tar cục bộ vào đích và hỗ trợ nguồn URL hoặc Git trong các trường hợp được định nghĩa bởi builder/frontend. Vì hành vi bổ sung có thể làm build khó dự đoán hơn, nên ưu tiên `COPY` cho việc sao chép thông thường. Chỉ dùng `ADD` khi thực sự cần chức năng bổ sung và hiểu rõ nguồn dữ liệu.

### `WORKDIR`: đặt thư mục làm việc

`WORKDIR` đặt thư mục làm việc cho các chỉ thị `RUN`, `CMD`, `ENTRYPOINT`, `COPY` và `ADD` tương đối ở phía sau:

```dockerfile
WORKDIR /app
COPY app.jar ./app.jar
```

Nếu thư mục chưa tồn tại, Docker tạo nó. Dùng đường dẫn tuyệt đối rõ ràng giúp Dockerfile dễ hiểu và tránh phụ thuộc vào thư mục làm việc ngầm của image nền.

### `ARG` và `ENV`: cấu hình lúc build và lúc chạy

`ARG` định nghĩa biến có thể nhận giá trị khi build. Biến này có thể dùng để điều chỉnh build nhưng không tự trở thành biến môi trường runtime của container.

```dockerfile
ARG APP_VERSION=1.0.0
RUN echo "Building ${APP_VERSION}"
```

Truyền giá trị khi build:

```bash
docker build --build-arg APP_VERSION=1.2.0 -t orders-api:1.2.0 .
```

`ENV` đặt biến môi trường được lưu trong image config và có sẵn khi container chạy, trừ khi bị ghi đè:

```dockerfile
ENV APP_HOME=/app
ENV APP_MODE=production
```

Không dùng `ARG` hoặc `ENV` làm kho lưu secret. Giá trị có thể bị lộ qua metadata, lịch sử build, cấu hình container hoặc hệ thống quan sát. Secret nên được cấp ở runtime qua secret manager hoặc cơ chế phù hợp; secret cần thiết trong build nên dùng secret mount của BuildKit.

### `USER`: chọn user chạy ứng dụng

`USER` đặt user và group cho các chỉ thị tiếp theo cũng như tiến trình mặc định khi container chạy:

```dockerfile
RUN groupadd --system app && useradd --system --gid app app
WORKDIR /app
COPY --chown=app:app app.jar ./app.jar
USER app
ENTRYPOINT ["java", "-jar", "app.jar"]
```

Chạy ứng dụng bằng user không đặc quyền giúp giảm hậu quả nếu tiến trình bị khai thác. Cần bảo đảm các thư mục ứng dụng, file cấu hình và volume được cấp quyền đọc/ghi phù hợp với user đó.

### `CMD` và `ENTRYPOINT`: cấu hình lúc khởi chạy

`ENTRYPOINT` xác định executable chính của container. `CMD` cung cấp command mặc định hoặc các đối số mặc định. Khi kết hợp, `CMD` thường trở thành đối số cho `ENTRYPOINT`.

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--server.port=8080"]
```

Khi chạy container mà không truyền đối số mới, ứng dụng nhận `--server.port=8080`. Nếu truyền đối số khi `docker run`, nội dung `CMD` mặc định có thể được thay thế. `ENTRYPOINT` exec form giúp chương trình trở thành tiến trình chính và nhận tín hiệu dừng trực tiếp.

Shell form và exec form có hành vi khác nhau:

```dockerfile
# Exec form: khuyến nghị cho ứng dụng chính
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

# Shell form: chạy qua shell, có thể ảnh hưởng chuyển tiếp signal
# ENTRYPOINT java -jar /app/app.jar
```

Nếu dùng script entrypoint, hãy dùng `exec "$@"` để thay shell bằng ứng dụng khi script hoàn tất bước chuẩn bị. Chủ đề PID 1, signal và tiến trình con cần được xem xét khi ứng dụng tạo worker hoặc subprocess.

### `EXPOSE`, `VOLUME`, `HEALTHCHECK` và `STOPSIGNAL`

| Chỉ thị | Ý nghĩa | Điều không tự thực hiện |
| --- | --- | --- |
| `EXPOSE 8080` | Ghi metadata rằng ứng dụng dự kiến lắng nghe cổng 8080 | Không tự publish cổng ra host |
| `VOLUME ["/data"]` | Khai báo mount point cho dữ liệu | Không tạo backup hoặc bảo đảm dữ liệu được lưu ở vị trí mong muốn |
| `HEALTHCHECK ...` | Định nghĩa lệnh kiểm tra trạng thái sức khỏe container | Không tự sửa lỗi ứng dụng hoặc thay thế giám sát bên ngoài |
| `STOPSIGNAL SIGTERM` | Chỉ định signal mặc định gửi để yêu cầu tiến trình dừng | Không tự bảo đảm ứng dụng xử lý signal đúng cách |

Ví dụ:

```dockerfile
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
  CMD ["/app/healthcheck"]
STOPSIGNAL SIGTERM
```

`EXPOSE` chỉ mô tả cổng. Muốn truy cập từ host, cần port mapping khi chạy container hoặc cấu hình `ports` trong Compose. `HEALTHCHECK` cần một chương trình kiểm tra có trong image; nếu binary không tồn tại, container có thể chuyển sang trạng thái unhealthy. `STOPSIGNAL` phải phù hợp với cách ứng dụng xử lý shutdown.

### `SHELL` và `ONBUILD`

`SHELL` thay đổi shell được dùng cho các chỉ thị shell form như `RUN`, `CMD` hoặc `ENTRYPOINT` tùy nền tảng. Nó hữu ích khi cần dùng shell cụ thể, nhưng làm Dockerfile phụ thuộc môi trường shell đó.

`ONBUILD` đăng ký một chỉ thị sẽ được thực thi khi image hiện tại được dùng làm base image cho một build khác. Chỉ thị này thường dùng trong image nền dành cho nhóm dự án; cần ghi rõ hành vi vì build từ image nền có thể phát sinh bước bổ sung mà Dockerfile con không thể hiện trực tiếp.

## 5. Dockerfile tạo image theo các layer và ảnh hưởng tới cache

Nhiều chỉ thị thay đổi filesystem như `RUN`, `COPY` và `ADD` tạo layer hoặc snapshot tương ứng trong image. Các chỉ thị metadata như `ENV`, `USER`, `WORKDIR`, `CMD` và `ENTRYPOINT` cũng ảnh hưởng cấu hình image và cache build, dù không phải tất cả đều tạo layer filesystem theo cùng cách.

Builder có thể tái sử dụng kết quả của bước trước nếu đầu vào và chỉ thị liên quan không thay đổi. Khi một bước thay đổi, các bước phụ thuộc phía sau có thể cần chạy lại. Vì vậy, thứ tự chỉ thị ảnh hưởng đáng kể đến thời gian build.

Ví dụ chưa tối ưu:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY . .
RUN mvn -B package
```

Chỉ cần thay đổi một file README hoặc test không liên quan, bước `COPY . .` có thể thay đổi và làm cache của bước build phía sau mất hiệu lực.

Một cách tổ chức thường hiệu quả hơn là sao chép file khai báo dependency trước:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline

COPY src/ ./src/
RUN mvn -B package
```

Khi `pom.xml` không thay đổi, bước chuẩn bị dependency có thể được dùng lại từ cache dù source code thay đổi. Hiệu quả thực tế còn phụ thuộc Maven plugin, dependency, BuildKit và cách build được cấu hình.

Không nên tách quá nhiều layer chỉ để giảm số dòng hoặc gộp mọi thứ thành một lệnh khó đọc. Hãy nhóm các thao tác liên quan, giữ cache hữu ích và dọn file tạm trong cùng bước tạo chúng khi phù hợp.

## 6. Build context và `COPY`: quy tắc đường dẫn

Với local directory context, các nguồn của `COPY` và `ADD` phải nằm trong phạm vi context. Ví dụ:

```text
project/
├── Dockerfile
├── app.jar
└── config/
    └── app.yml
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY app.jar ./app.jar
COPY config/ ./config/
```

Build:

```bash
docker build -t sample-app:1.0 .
```

`COPY app.jar` tìm file `app.jar` trong context `project`. Nếu chạy lệnh từ thư mục cha với context `project`, kết quả vẫn như vậy:

```bash
docker build -f project/Dockerfile -t sample-app:1.0 project
```

Không thể sao chép file ở thư mục cha của context bằng cách đi ngược ra ngoài:

```dockerfile
# Không dùng để truy cập file bên ngoài build context
COPY ../shared/config.yml /app/config.yml
```

Nếu build thực sự cần file dùng chung, hãy chọn context ở một thư mục cha có kiểm soát hoặc dùng named build context nếu builder hỗ trợ. Không mở rộng context lên toàn bộ ổ đĩa hoặc thư mục người dùng chỉ để giải quyết một đường dẫn, vì việc đó làm tăng lượng dữ liệu được cung cấp cho builder và nguy cơ đưa nhầm file vào build.

### Named build context

BuildKit hỗ trợ truyền thêm context có tên trong một số cách build:

```bash
docker buildx build \
  --build-context shared=../shared \
  -f Dockerfile \
  -t sample-app:1.0 .
```

Dockerfile có thể tham chiếu context bổ sung trong các chỉ thị hỗ trợ, ví dụ:

```dockerfile
COPY --from=shared config/default.yml /app/config/default.yml
```

Named context cần builder/frontend hỗ trợ và phải được khai báo trong lệnh build. Với bài tập cơ bản, nên bắt đầu bằng một context duy nhất để dễ xác định nguồn file.

## 7. `.dockerignore`: lọc nội dung build context

`.dockerignore` là file đặt ở gốc build context, dùng để loại trừ file và thư mục không cần đưa vào context. Nó giúp giảm dữ liệu truyền tới builder, tránh làm cache thay đổi vì file không liên quan và giảm nguy cơ đưa dữ liệu nhạy cảm vào image.

Ví dụ `.dockerignore` cho dự án Java:

```dockerignore
.git
.idea
.vscode
target/
build/
*.log
.env
.env.*
!.env.example
local-data/
tmp/
```

Các mẫu trên loại bỏ thư mục Git/IDE, artifact build cũ, log, file môi trường thật, dữ liệu cục bộ và file tạm. Dòng `!.env.example` cho phép giữ lại file mẫu sau khi nhóm pattern `.env.*` loại trừ các file môi trường khác.

### Vì sao cần `.dockerignore`?

- **Giảm kích thước context:** builder không cần nhận các file không liên quan như `.git`, log, thư mục build cũ hoặc dữ liệu test lớn.
- **Bảo vệ thông tin:** giảm nguy cơ secret, credential, file `.env` hoặc khóa riêng bị đưa vào image qua `COPY . .`.
- **Tăng hiệu quả cache:** thay đổi file không liên quan không nhất thiết làm thay đổi đầu vào của bước `COPY`.
- **Làm build rõ ràng:** xác định cụ thể những gì được phép tham gia vào quá trình build.

`.dockerignore` không thay thế việc kiểm soát secret. Nếu secret đã được sao chép vào một layer, xóa nó ở layer sau không loại bỏ byte nhạy cảm khỏi layer trước. Cần tránh đưa secret vào context ngay từ đầu và dùng secret mount khi build cần xác thực.

### Kiểm tra tác động của ignore

Trước khi build, đọc lại `.dockerignore` và kiểm tra các lệnh `COPY` để chắc chắn file cần thiết không bị loại bỏ. Nếu Dockerfile báo không tìm thấy file, hãy xác định file có nằm trong context hay bị pattern ignore loại trừ. BuildKit có thể hiển thị thông tin về context và bước chuyển file trong log build; bật tiến trình chi tiết khi cần điều tra.

## 8. Multi-stage build: tách môi trường build và runtime

Một Dockerfile có thể dùng nhiều `FROM` để tạo nhiều stage. Stage build chứa compiler, build tool và dependency phát triển; stage cuối chỉ nhận artifact cần chạy. Cách này giúp image runtime nhỏ hơn và giảm số công cụ không cần thiết có mặt trong môi trường production.

Ví dụ ứng dụng Java dùng Maven:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
RUN mvn -B -DskipTests dependency:go-offline
COPY src/ ./src/
RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
RUN useradd --system --uid 10001 app
COPY --from=build /workspace/target/orders-api.jar /app/app.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Stage `build` có Maven và JDK để biên dịch. Stage `runtime` chỉ dùng JRE, tạo user không đặc quyền và sao chép file JAR từ stage build. File được lấy qua `COPY --from=build`, không cần xuất toàn bộ thư mục build vào image cuối.

Build stage cuối cùng:

```bash
docker build -t orders-api:1.0 .
```

Có thể chỉ định một target trung gian để gỡ lỗi hoặc kiểm thử:

```bash
docker build --target build -t orders-api-build:debug .
```

Multi-stage build không tự bảo đảm image an toàn. Vẫn cần chọn base image phù hợp, cập nhật bản vá, chạy bằng user ít quyền, loại bỏ secret và kiểm tra artifact được sao chép sang stage cuối.

## 9. Secret và dữ liệu nhạy cảm trong quá trình build

Không đưa credential vào Dockerfile bằng `ARG` hoặc `ENV`:

```dockerfile
# Không làm theo: secret có thể xuất hiện trong metadata hoặc lịch sử build
ARG REPOSITORY_PASSWORD
RUN download-private-dependency --password "$REPOSITORY_PASSWORD"
```

Với BuildKit, có thể mount secret tạm thời cho một bước `RUN`:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=repo_token \
    token="$(cat /run/secrets/repo_token)" \
    && ./fetch-private-dependency "$token"
```

Truyền secret khi build:

```bash
docker build \
  --secret id=repo_token,src=./repo-token.txt \
  -t private-app:1.0 .
```

Secret mount chỉ cung cấp file trong thời gian chạy bước build tương ứng và không tự đưa secret vào layer kết quả. Tuy vậy, lệnh build vẫn phải tránh in secret ra log hoặc sao chép secret vào filesystem. File `repo-token.txt` cũng cần nằm ngoài context hoặc được loại trừ bằng `.dockerignore`, đồng thời được quản lý quyền truy cập phù hợp.

## 10. Một Dockerfile hoàn chỉnh và cách build

Ví dụ dưới đây minh họa một dự án Java đã có artifact JAR trong thư mục `target/`:

```text
orders-api/
├── Dockerfile
├── .dockerignore
└── target/
    └── orders-api.jar
```

Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre

WORKDIR /app

RUN useradd --system --uid 10001 app

COPY --chown=app:app target/orders-api.jar /app/app.jar

ENV JAVA_OPTS=""
EXPOSE 8080
USER app

ENTRYPOINT ["sh", "-c", "exec java $JAVA_OPTS -jar /app/app.jar"]
```

`.dockerignore`:

```dockerignore
.git
.idea
*.log
.env
local-data/
```

Build:

```bash
docker build -t orders-api:1.0 .
```

Run thử:

```bash
docker run --rm \
  --name orders-api-lab \
  -p 127.0.0.1:8080:8080 \
  orders-api:1.0
```

Lệnh `-p` ánh xạ cổng host 8080 tới cổng 8080 trong container. `EXPOSE` không tự mở cổng; ứng dụng cũng cần lắng nghe trên địa chỉ phù hợp bên trong container. `ENTRYPOINT` ở ví dụ dùng shell form để mở rộng `JAVA_OPTS`, nhưng có `exec` để thay shell bằng tiến trình Java, giúp Java nhận stop signal trực tiếp. Trong ứng dụng production, nên cân nhắc cách truyền JVM options phù hợp và tránh mở rộng biến shell không cần thiết.

## 11. Quy trình build và điều tra lỗi

Một quy trình build có thể thực hiện theo các bước:

1. Xác định thư mục gốc dự án và build context cần thiết.
2. Chọn Dockerfile bằng mặc định hoặc tùy chọn `-f`.
3. Viết `.dockerignore` để loại bỏ file không cần thiết và dữ liệu nhạy cảm.
4. Kiểm tra mọi đường dẫn nguồn trong `COPY`/`ADD` đều tồn tại trong context và không bị ignore.
5. Sắp xếp chỉ thị để tận dụng cache, tách dependency ổn định khỏi source thay đổi thường xuyên.
6. Build image với tag rõ ràng và theo dõi log.
7. Kiểm tra image, cấu hình và kích thước; chạy thử container theo cấu hình runtime dự kiến.

Các lệnh hữu ích:

```bash
# Xem các file trong thư mục build context
find . -maxdepth 3 -type f -print

# Build với log tiến trình chi tiết
docker build --progress=plain -t orders-api:1.0 .

# Xem thông tin image sau build
docker image inspect orders-api:1.0
docker image history orders-api:1.0

# Chạy thử và xem log
docker run --rm -p 127.0.0.1:8080:8080 orders-api:1.0
```

Nếu `COPY` báo không tìm thấy file, kiểm tra context cuối lệnh build, vị trí Dockerfile, đường dẫn tương đối và `.dockerignore`. Nếu build luôn chạy lại từ đầu, xem chỉ thị nào thay đổi trước bước bị cache miss; việc `COPY . .` quá sớm thường làm cache kém hiệu quả. Nếu image quá lớn, kiểm tra base image, package build tool, file log, artifact thừa và việc dùng multi-stage build.

## 12. Những ngộ nhận thường gặp

**“Build context chính là thư mục chứa Dockerfile.”** Không nhất thiết. Context được xác định bởi đối số cuối của lệnh build; Dockerfile có thể được chọn riêng bằng `-f`.

**“`COPY ../file` có thể lấy file ở thư mục cha.”** Với local directory context, nguồn `COPY` phải thuộc context. Hãy chọn context có chủ đích hoặc dùng named context khi phù hợp.

**“`.dockerignore` chỉ giúp build nhanh hơn.”** Nó còn giới hạn file được cung cấp cho builder và giảm nguy cơ đưa secret hoặc dữ liệu cục bộ vào image.

**“Xóa secret ở một layer sau là đủ an toàn.”** Byte secret có thể còn trong layer trước. Không đưa secret vào context hoặc layer; dùng secret mount khi build cần credential.

**“`EXPOSE` tự mở cổng ra host.”** `EXPOSE` là metadata. Cần port mapping lúc chạy container hoặc cấu hình `ports` trong Compose.

**“`CMD` và `ENTRYPOINT` có cùng vai trò.”** `ENTRYPOINT` xác định chương trình chính; `CMD` cung cấp command hoặc đối số mặc định và có thể bị thay thế khi chạy container.

**“Multi-stage build tự động tạo image an toàn.”** Nó giúp tách công cụ build khỏi runtime, nhưng vẫn cần kiểm soát base image, user, secret, dependency và cấu hình bảo mật.

## Kết luận

Dockerfile mô tả cách tạo image thông qua các chỉ thị như `FROM`, `RUN`, `COPY`, `WORKDIR`, `ARG`, `ENV`, `USER`, `CMD` và `ENTRYPOINT`. Build context xác định tập file mà builder có thể sử dụng; đối số context trong lệnh build là gốc để phân giải nguồn `COPY` và `ADD`, còn `-f` chỉ chọn vị trí Dockerfile. `.dockerignore` giúp lọc file thừa và giảm nguy cơ đưa dữ liệu nhạy cảm vào quá trình build.

Một Dockerfile dễ bảo trì cần tổ chức chỉ thị để tận dụng cache, tách build stage khỏi runtime khi phù hợp, chạy ứng dụng bằng user ít quyền và cấu hình command rõ ràng. Khi build, hãy kiểm tra context, đường dẫn nguồn và ignore rules trước; sau đó xác minh image và chạy thử bằng cấu hình thực tế. Sự phối hợp đúng giữa Dockerfile và build context tạo nền tảng cho image gọn, có thể tái lập và thuận tiện vận hành.
