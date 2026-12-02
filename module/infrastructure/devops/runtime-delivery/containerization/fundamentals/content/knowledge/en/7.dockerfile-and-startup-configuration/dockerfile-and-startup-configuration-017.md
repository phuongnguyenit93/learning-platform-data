# Thực hành đọc một Dockerfile từ base image đến lệnh khởi chạy

Trong chương **Viết Dockerfile và cấu hình khởi chạy ứng dụng**, bài học này hướng dẫn đọc một Dockerfile theo đúng thứ tự Docker xử lý các chỉ thị: chọn image nền, thiết lập thư mục làm việc, sao chép mã nguồn, chạy lệnh build, cấu hình môi trường và quyền, rồi xác định tiến trình được khởi chạy khi container bắt đầu.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Đọc được Dockerfile giúp người học hiểu image chứa những gì, bước nào diễn ra lúc build, bước nào diễn ra lúc chạy, dữ liệu nào nằm trong layer và tiến trình nào quyết định vòng đời container.

## 1. Đọc Dockerfile như một chuỗi câu hỏi

Khi nhận một Dockerfile, hãy lần lượt trả lời:

1. **Bắt đầu từ đâu?** `FROM` chọn image nền hoặc stage trước đó.
2. **Đang đứng ở đâu?** `WORKDIR` thiết lập thư mục làm việc cho các chỉ thị tiếp theo.
3. **File nào được đưa vào?** `COPY` hoặc `ADD` chuyển nội dung từ build context hoặc stage khác vào image.
4. **Lệnh nào chạy lúc build?** `RUN` thực thi lệnh trong quá trình tạo image và tạo ra filesystem layer khi có thay đổi.
5. **Image lưu cấu hình nào?** `ENV`, `USER`, `EXPOSE`, `LABEL` và các chỉ thị cấu hình khác thiết lập metadata hoặc môi trường.
6. **Container bắt đầu bằng lệnh nào?** `ENTRYPOINT` và `CMD` xác định tiến trình mặc định khi tạo container.

Điểm cần giữ rõ trong đầu là ranh giới giữa build time và runtime. `RUN` chạy khi build image. `ENTRYPOINT` và `CMD` xác định lệnh chạy khi container được tạo. `COPY` đưa file vào image; nó không tự chạy ứng dụng. `EXPOSE` mô tả cổng ứng dụng dự kiến sử dụng; nó không tự publish cổng ra host.

## 2. Dockerfile mẫu dùng trong bài thực hành

Ta sẽ đọc một Dockerfile multi-stage cho ứng dụng Java Spring Boot. Ví dụ giả định dự án Maven đơn module và cấu hình Maven tạo artifact tại `target/app.jar` (ví dụ đặt `finalName` là `app` trong `pom.xml`).

```dockerfile
# Stage 1: build ứng dụng
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

# Sao chép metadata dependency trước để tận dụng build cache
COPY pom.xml ./
RUN mvn -B dependency:go-offline

# Sao chép source và đóng gói JAR
COPY src/ ./src/
RUN mvn -B -DskipTests package

# Stage 2: image runtime
FROM eclipse-temurin:21-jre
WORKDIR /app

# Chỉ lấy artifact từ stage build
COPY --from=build --chown=10001:10001 /workspace/target/app.jar ./app.jar

ENV SERVER_PORT=8080
USER 10001:10001
EXPOSE 8080

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.application.name=container-demo"]
```

Đây là một Dockerfile gồm hai stage. Stage `build` có Maven và JDK để biên dịch ứng dụng. Stage cuối chỉ dùng JRE để chạy JAR. Khi build image cuối, các file công cụ build và source không được sao chép sang stage runtime trừ artifact được chỉ định bằng `COPY --from`.

```mermaid
flowchart TB
    CT[Build context<br/>pom.xml và src/]
    subgraph B[Stage build]
        BM[FROM Maven + JDK]
        BW[WORKDIR /workspace]
        BP[COPY pom.xml]
        BD[RUN dependency:go-offline]
        BS[COPY src/]
        BR[RUN mvn package]
        JAR[/workspace/target/app.jar]
        BM --> BW --> BP --> BD --> BS --> BR --> JAR
    end
    subgraph R[Stage runtime - image cuối]
        RJ[FROM JRE]
        RW[WORKDIR /app]
        RC[COPY JAR từ build]
        CFG[ENV / USER / EXPOSE]
        START[ENTRYPOINT + CMD]
        RJ --> RW --> RC --> CFG --> START
    end
    CT --> BP
    CT --> BS
    JAR --> RC
```

## 3. Đọc từ FROM: image nền và build stage

### 3.1. `FROM maven:... AS build`

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
```

`FROM` chọn image nền cho một stage. Ở đây, image Maven có sẵn Maven và JDK 21, phù hợp để tải dependency và đóng gói ứng dụng Java.

`AS build` đặt tên cho stage là `build`. Tên này cho phép các stage sau tham chiếu đến filesystem của stage hiện tại bằng `COPY --from=build`. Tên stage giúp Dockerfile dễ đọc và tránh phải dùng chỉ số stage.

Một Dockerfile có thể có nhiều chỉ thị `FROM`. Mỗi `FROM` bắt đầu một stage mới với filesystem và cấu hình nền riêng. Khi dùng multi-stage build, stage cuối cùng thường là image mặc định được build và tag, trừ khi chỉ định target khác bằng tùy chọn build.

### 3.2. `FROM eclipse-temurin:21-jre`

```dockerfile
FROM eclipse-temurin:21-jre
```

Đây là stage thứ hai và cũng là stage cuối. Nó bắt đầu từ một JRE để chạy ứng dụng Java. Stage này không cần Maven hoặc JDK nếu artifact đã được build ở stage trước.

Lựa chọn image nền ảnh hưởng đến:

- Hệ điều hành và các thư viện hệ thống có trong image.
- Kiến trúc CPU và nền tảng mà image hỗ trợ.
- Runtime hoặc công cụ có sẵn.
- Kích thước image, bề mặt tấn công và yêu cầu cập nhật bảo mật.

Tag như `21-jre` giúp nhận diện phiên bản, nhưng tag có thể được cập nhật theo chính sách của nhà phát hành. Trong pipeline cần tính tái lập cao, tổ chức có thể pin digest của image nền và cập nhật digest theo quy trình kiểm soát.

## 4. Đọc WORKDIR: các lệnh đang chạy ở đâu?

```dockerfile
WORKDIR /workspace
```

Trong stage build, `WORKDIR /workspace` thiết lập thư mục làm việc. Docker tạo thư mục nếu chưa tồn tại. Những đường dẫn tương đối trong các chỉ thị tiếp theo được tính từ thư mục này; lệnh `RUN` cũng được thực thi với working directory là `/workspace`.

Ở stage runtime:

```dockerfile
WORKDIR /app
```

Docker thiết lập thư mục làm việc là `/app`. WORKDIR của stage build không được tự động chuyển sang stage runtime vì mỗi `FROM` tạo một stage độc lập.

Khi đọc Dockerfile, hãy ghi lại working directory hiện tại sau mỗi chỉ thị `WORKDIR`. Điều này giúp xác định đúng vị trí file được sao chép và lệnh được thực thi.

## 5. Đọc COPY: file đến từ đâu và đi đâu?

### 5.1. `COPY pom.xml ./`

```dockerfile
COPY pom.xml ./
```

`COPY` có hai phần: đường dẫn nguồn và đường dẫn đích.

- Nguồn `pom.xml` được tìm trong build context mà người dùng truyền cho `docker build`.
- Đích `./` là thư mục làm việc hiện tại của stage, tức `/workspace`.

Vì vậy, file được đặt tại `/workspace/pom.xml` trong stage build.

### 5.2. `COPY src/ ./src/`

```dockerfile
COPY src/ ./src/
```

Docker lấy thư mục `src/` từ build context và sao chép vào `/workspace/src/`. Đường dẫn nguồn không được tính từ WORKDIR. Đây là điểm thường gây nhầm lẫn: WORKDIR ảnh hưởng destination tương đối và thư mục chạy lệnh, còn nguồn COPY lấy từ build context.

### 5.3. `COPY --from=build ...`

```dockerfile
COPY --from=build --chown=10001:10001 /workspace/target/app.jar ./app.jar
```

Chỉ thị này lấy file JAR từ stage có tên `build` thay vì từ build context. Source `/workspace/target/app.jar` là đường dẫn trong filesystem của stage build. Destination `./app.jar` được tính từ WORKDIR của stage hiện tại, tức `/app/app.jar`.

`--chown=10001:10001` đặt user ID và group ID sở hữu file trong image runtime. Điều này giúp tiến trình chạy bằng UID/GID 10001 có quyền đọc file JAR mà không cần chạy ứng dụng dưới root.

### 5.4. Build context và `.dockerignore`

Khi chạy:

```bash
docker build -t sample-api:1.0 .
```

Dấu `.` cuối lệnh xác định thư mục hiện tại là build context. Các nguồn tương đối trong `COPY` được lấy từ phạm vi này. Docker không thể COPY một file tùy ý nằm ngoài build context thông thường.

Nên dùng `.dockerignore` để loại trừ file không cần thiết, ví dụ:

```text
.git
target/
node_modules/
*.log
.env
```

Build context nhỏ giúp giảm dữ liệu gửi cho builder, tránh vô tình đưa file bí mật hoặc artifact cũ vào image và cải thiện hiệu quả build. Mẫu `.dockerignore` cần điều chỉnh theo cấu trúc dự án; không loại trừ file mà Dockerfile thực sự cần.

## 6. Đọc RUN: những gì xảy ra lúc build

### 6.1. Tải dependency

```dockerfile
RUN mvn -B dependency:go-offline
```

`RUN` thực thi lệnh trong quá trình build image. Lệnh này gọi Maven để tải các dependency và plugin cần thiết dựa trên `pom.xml`. Tùy dự án, Maven có thể cần các file cấu hình hoặc parent POM bổ sung; ví dụ hiện tại giả định `pom.xml` tự mô tả đầy đủ dự án đơn module.

### 6.2. Đóng gói ứng dụng

```dockerfile
RUN mvn -B -DskipTests package
```

Lệnh này chạy Maven ở thư mục `/workspace`, biên dịch source và tạo artifact trong `target/`. `-B` bật chế độ batch phù hợp với CI. `-DskipTests` bỏ qua chạy test trong ví dụ; pipeline thực tế nên chạy test ở bước phù hợp trước khi phát hành image.

Hai chỉ thị RUN là hai bước build riêng. Khi bước trước đã tạo layer và các đầu vào không đổi, builder có thể tái sử dụng cache. Việc đặt `COPY pom.xml` và tải dependency trước khi `COPY src/` giúp thay đổi source code không nhất thiết làm mất cache dependency.

`RUN` không phải lệnh khởi chạy ứng dụng khi container chạy. Khi build hoàn tất, tiến trình Maven đã kết thúc; image chỉ giữ lại filesystem và metadata kết quả.

## 7. Đọc ENV, USER và EXPOSE

### 7.1. `ENV SERVER_PORT=8080`

```dockerfile
ENV SERVER_PORT=8080
```

`ENV` thiết lập biến môi trường được lưu trong image config và có mặt trong môi trường của tiến trình container khi chạy, trừ khi bị ghi đè lúc runtime. Spring Boot có thể ánh xạ biến `SERVER_PORT` thành thuộc tính `server.port` theo quy tắc tên biến môi trường của Spring Boot.

Có thể ghi đè biến khi chạy:

```bash
docker run --rm -e SERVER_PORT=9090 sample-api:1.0
```

Giá trị runtime được ưu tiên cho container đó. ENV trong Dockerfile là giá trị mặc định, không phải bí mật; không đưa password, token hoặc private key vào ENV của image.

### 7.2. `USER 10001:10001`

```dockerfile
USER 10001:10001
```

`USER` đặt danh tính mặc định cho các chỉ thị build tiếp theo và tiến trình runtime. Ở đây ứng dụng chạy bằng UID/GID 10001 thay vì root.

Trước đó, `COPY --chown` đã đặt quyền sở hữu file JAR cho UID/GID 10001. Khi thiết kế image thực tế, cần bảo đảm user này có quyền đọc file ứng dụng và quyền ghi vào những thư mục dữ liệu hoặc thư mục tạm mà ứng dụng cần. Không nên cấp quyền ghi rộng cho toàn bộ filesystem nếu không cần.

### 7.3. `EXPOSE 8080`

```dockerfile
EXPOSE 8080
```

`EXPOSE` ghi metadata rằng ứng dụng dự kiến lắng nghe trên cổng 8080 trong container. Nó không tự mở firewall, không tạo network rule và không publish cổng ra máy host.

Muốn truy cập ứng dụng từ host, khi chạy container cần publish cổng:

```bash
docker run --rm -p 8080:8080 sample-api:1.0
```

Vế trái là cổng host; vế phải là cổng container. Cổng container phải khớp với cổng mà ứng dụng thực sự lắng nghe.

## 8. Đọc ENTRYPOINT và CMD: lệnh khởi chạy

Hai chỉ thị cuối xác định tiến trình mặc định của container:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
CMD ["--spring.application.name=container-demo"]
```

`ENTRYPOINT` chỉ định chương trình chính. Ở đây Docker chạy Java để thực thi file JAR. Cú pháp JSON array là exec form: Docker khởi chạy executable trực tiếp, không thông qua shell mặc định.

`CMD` cung cấp tham số mặc định được nối vào ENTRYPOINT dạng exec. Lệnh thực tế tương đương:

```bash
java -jar /app/app.jar --spring.application.name=container-demo
```

Khi người dùng truyền tham số sau tên image trong `docker run`, các tham số đó thay thế CMD mặc định và được nối vào ENTRYPOINT:

```bash
docker run --rm -p 8080:8080 sample-api:1.0 --spring.application.name=demo-local
```

Lệnh thực tế lúc này là:

```bash
java -jar /app/app.jar --spring.application.name=demo-local
```

ENTRYPOINT vẫn giữ nguyên; CMD mặc định bị thay thế bởi đối số mới. Nếu image chỉ dùng CMD mà không có ENTRYPOINT, lệnh runtime truyền sau tên image có thể thay thế toàn bộ CMD.

### 8.1. Vì sao nên dùng exec form?

Exec form như:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

giúp Java trở thành tiến trình chính trong container và nhận signal trực tiếp hơn. Với shell form:

```dockerfile
ENTRYPOINT java -jar /app/app.jar
```

Docker chạy lệnh qua shell, khiến shell có thể trở thành PID 1 và cần chuyển tiếp signal đến ứng dụng. Nếu thực sự cần shell expansion hoặc shell logic, có thể dùng dạng rõ ràng `ENTRYPOINT ["sh", "-c", "..."]`, nhưng phải cân nhắc việc quản lý process và signal.

### 8.2. Lệnh khởi chạy và vòng đời container

Container tiếp tục ở trạng thái running khi tiến trình chính còn chạy. Khi Java process kết thúc, container chuyển sang stopped với exit code tương ứng. `docker exec` có thể tạo tiến trình phụ để chẩn đoán, nhưng tiến trình phụ không thay thế ENTRYPOINT và không quyết định vòng đời chính của container.

## 9. Đọc Dockerfile theo dòng thời gian

Có thể chia Dockerfile mẫu thành hai giai đoạn:

| Giai đoạn | Chỉ thị | Điều xảy ra |
|---|---|---|
| Build stage | `FROM maven... AS build` | Tạo stage có Maven và JDK |
| Build stage | `WORKDIR /workspace` | Đặt thư mục làm việc |
| Build stage | `COPY pom.xml ./` | Đưa metadata Maven từ build context vào stage |
| Build stage | `RUN mvn ... go-offline` | Tải dependency trong lúc build |
| Build stage | `COPY src/ ./src/` | Đưa source code vào stage |
| Build stage | `RUN mvn ... package` | Biên dịch và tạo JAR |
| Runtime stage | `FROM eclipse-temurin:21-jre` | Bắt đầu filesystem runtime mới từ JRE |
| Runtime stage | `WORKDIR /app` | Đặt thư mục ứng dụng |
| Runtime stage | `COPY --from=build ...` | Chỉ sao chép JAR từ build stage |
| Runtime stage | `ENV`, `USER`, `EXPOSE` | Thiết lập môi trường, user và metadata cổng |
| Runtime stage | `ENTRYPOINT`, `CMD` | Định nghĩa chương trình và tham số mặc định lúc chạy |

```mermaid
flowchart TD
    A[Người dùng chạy docker build] --> B[Builder đọc build context]
    B --> C[Thực thi chỉ thị build trong stage Maven]
    C --> D[Tạo JAR tại target/app.jar]
    D --> E[Bắt đầu stage JRE]
    E --> F[Copy JAR sang /app/app.jar]
    F --> G[Đóng gói image runtime]
    G --> H[Người dùng chạy docker run]
    H --> I[Docker tạo container và cấu hình runtime]
    I --> J[Chạy java -jar /app/app.jar với CMD mặc định]
    J --> K[Tiến trình Java quyết định vòng đời container]
```

## 10. Thực hành build, inspect và chạy image

### 10.1. Chuẩn bị dự án

Ví dụ giả định thư mục dự án có cấu trúc:

```text
sample-api/
├── Dockerfile
├── .dockerignore
├── pom.xml
└── src/
    └── main/
        └── java/...
```

`pom.xml` cần cấu hình Maven tạo artifact tên `app.jar` trong `target/`. Nếu tên file thực tế khác, sửa đường dẫn source trong `COPY --from=build` cho khớp.

### 10.2. Build image

Chạy tại thư mục `sample-api`:

```bash
docker build -t sample-api:1.0 .
```

Docker dùng Dockerfile mặc định trong thư mục và gửi build context `.` đến builder. Nếu build thành công, image cuối được gắn tag `sample-api:1.0`.

### 10.3. Đọc cấu hình image

Kiểm tra image và các metadata quan trọng:

```bash
docker image inspect sample-api:1.0 \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}} ExposedPorts={{json .Config.ExposedPorts}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
```

Kết quả giúp xác nhận WORKDIR, USER, cổng metadata, ENTRYPOINT và CMD đã được lưu trong image config. `docker history sample-api:1.0` có thể dùng để quan sát lịch sử các bước/layer build, dù output không phải lúc nào cũng thể hiện đầy đủ mọi chỉ thị metadata.

### 10.4. Chạy container với mặc định

```bash
docker run --rm --name sample-api -p 8080:8080 sample-api:1.0
```

Docker tạo container, thiết lập môi trường, filesystem, user và network, sau đó chạy Java với tham số CMD mặc định. Nếu ứng dụng lắng nghe cổng 8080, có thể truy cập qua `http://localhost:8080`.

### 10.5. Ghi đè cấu hình lúc chạy

Ghi đè biến môi trường:

```bash
docker run --rm -e SERVER_PORT=9090 -p 9090:9090 sample-api:1.0
```

Ghi đè tham số CMD:

```bash
docker run --rm -p 9090:9090 sample-api:1.0 --server.port=9090
```

Hai cách đều có thể làm ứng dụng Spring Boot lắng nghe cổng 9090, nhưng thông qua hai cơ chế khác nhau: biến môi trường và tham số dòng lệnh. Cấu hình ứng dụng quyết định thứ tự ưu tiên giữa các nguồn cấu hình. Cổng host/container trong `-p` phải khớp với cổng thực tế ứng dụng sử dụng.

## 11. Các câu hỏi để tự đọc một Dockerfile khác

Khi đọc Dockerfile không quen thuộc, hãy tự trả lời:

1. Có bao nhiêu `FROM`? Stage nào là stage cuối và stage nào được dùng qua `COPY --from`?
2. Image nền có runtime, thư viện và kiến trúc nào?
3. WORKDIR hiện tại là gì ở từng stage?
4. Các nguồn COPY đến từ build context hay từ stage khác?
5. RUN nào tải dependency, compile, test hoặc tạo artifact?
6. Layer nào có thể được cache khi chỉ source thay đổi?
7. ENV nào là mặc định runtime và có thể bị ghi đè?
8. USER cuối cùng là ai? User đó có quyền đọc ứng dụng và ghi dữ liệu cần thiết không?
9. EXPOSE mô tả cổng nào? Ứng dụng có thực sự lắng nghe cổng đó không?
10. ENTRYPOINT là executable nào? CMD bổ sung đối số gì? Lệnh `docker run` có thể thay thế phần nào?
11. Khi tiến trình chính kết thúc, container sẽ có trạng thái gì?

Một cách ghi chú nhanh là lập bảng `chỉ thị → tác động → thời điểm → đường dẫn/giá trị`. Cách này giúp tránh nhầm lẫn giữa thao tác build image và hành vi runtime.

## 12. Lỗi thường gặp khi đọc và chạy Dockerfile

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `COPY` báo không tìm thấy file | Nguồn không nằm trong build context hoặc sai đường dẫn/case | Kiểm tra thư mục chạy `docker build`, build context và `.dockerignore` |
| `COPY --from` không tìm thấy artifact | Stage build không tạo file đúng đường dẫn hoặc tên stage sai | Kiểm tra output Maven và đường dẫn source trong stage build |
| Image build được nhưng container thoát ngay | Lệnh ENTRYPOINT/CMD kết thúc hoặc ứng dụng lỗi khi khởi động | Dùng `docker logs`, `docker inspect` và kiểm tra exit code |
| Ứng dụng không truy cập được từ host | Chưa publish port, mapping sai hoặc ứng dụng bind vào cổng khác | Kiểm tra `-p`, `EXPOSE`, biến môi trường và cấu hình ứng dụng |
| Permission denied khi chạy ứng dụng | USER không có quyền đọc file hoặc ghi thư mục cần thiết | Kiểm tra `COPY --chown`, quyền thư mục và UID/GID |
| Tham số khi `docker run` không có tác dụng như mong đợi | Nhầm việc thay CMD với thay ENTRYPOINT hoặc sai thứ tự tham số | Xem `.Config.Entrypoint` và `.Config.Cmd` bằng `docker image inspect` |
| Image cuối quá lớn | Dùng image build đầy đủ làm runtime hoặc sao chép cả source/cache không cần thiết | Dùng multi-stage và chỉ COPY artifact cần thiết |
| Build dependency chạy lại liên tục | Thay đổi thứ tự COPY khiến source được sao chép trước dependency metadata | COPY manifest trước, cài dependency, rồi mới COPY source |

## 13. Kết luận

Đọc Dockerfile hiệu quả là lần theo luồng từ image nền đến tiến trình khởi chạy. `FROM` chọn môi trường cho từng stage; `WORKDIR` xác định vị trí làm việc; `COPY` đưa file từ build context hoặc stage khác; `RUN` thực hiện công việc trong lúc build; các chỉ thị như `ENV`, `USER` và `EXPOSE` thiết lập cấu hình image; `ENTRYPOINT` và `CMD` xác định lệnh runtime.

Khi kết hợp cách đọc theo thứ tự với việc kiểm tra build context, layer cache, đường dẫn, user và cấu hình khởi chạy, người học có thể giải thích image được tạo ra như thế nào, container sẽ chạy tiến trình nào và cần kiểm tra ở đâu khi triển khai gặp lỗi.
