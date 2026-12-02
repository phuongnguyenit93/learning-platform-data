# Sao chép artifact giữa các stage và build một target cụ thể

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, bài học này hướng dẫn lấy artifact từ một build stage để đưa vào image runtime, đồng thời chọn đúng stage cần build bằng tùy chọn `--target`. Đây là hai thao tác thường đi cùng nhau trong Dockerfile nhiều stage: một stage tạo ra artifact, stage khác chỉ nhận những file cần thiết; các target bổ sung phục vụ kiểm thử, kiểm tra hoặc phát triển.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Trong quy trình xây dựng và phân phối image, multi-stage build giúp tách công cụ build khỏi môi trường chạy, giảm kích thước image cuối và tổ chức các bước kiểm thử, đóng gói, phát hành thành những target có thể gọi độc lập.

## 1. Vì sao cần sao chép artifact giữa các stage?

Ứng dụng thường cần nhiều công cụ trong quá trình build hơn khi chạy. Ví dụ, ứng dụng Java cần Maven và JDK để tải dependency, biên dịch và đóng gói JAR. Khi chạy, ứng dụng thường chỉ cần JRE hoặc một runtime phù hợp.

Nếu dùng một image duy nhất chứa cả Maven, JDK, source code, cache dependency và JAR, image runtime sẽ mang theo nhiều thành phần không cần thiết. Điều này làm image lớn hơn, tăng thời gian truyền tải và có thể mở rộng bề mặt tấn công.

Multi-stage build giải quyết vấn đề bằng cách khai báo nhiều stage trong cùng Dockerfile. Stage build tạo artifact; stage runtime bắt đầu từ một image nền khác và chỉ sao chép artifact cần thiết từ stage trước.

```mermaid
flowchart LR
    SRC[Source code + dependency metadata]
    SRC --> BUILD[Build stage<br/>Maven + JDK]
    BUILD --> ART[Artifact<br/>app.jar]
    ART --> COPY[COPY --from=build]
    COPY --> RUN[Runtime stage<br/>JRE + app.jar]
    RUN --> IMG[Image phát hành]
```

Kết quả là image cuối chỉ cần chứa runtime, artifact, cấu hình và những file ứng dụng cần khi chạy. Các công cụ build vẫn tồn tại trong quá trình build nhưng không được đưa vào image cuối nếu không có chỉ thị sao chép chúng sang stage runtime.

## 2. Khai báo và đặt tên stage

Mỗi chỉ thị `FROM` bắt đầu một stage mới. Có thể đặt tên cho stage bằng `AS`:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
```

`build` là tên stage. Stage sau có thể tham chiếu filesystem của stage này bằng `COPY --from=build`. Tên stage giúp Dockerfile dễ đọc và ổn định hơn so với tham chiếu bằng chỉ số như `--from=0`.

Ví dụ có hai stage:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml ./
COPY src/ ./src/
RUN mvn -B package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar ./app.jar
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

Stage `build` dùng Maven và JDK để tạo JAR. Stage `runtime` dùng JRE và nhận JAR từ đường dẫn `/workspace/target/app.jar` trong stage `build`.

Một số điểm cần nhớ:

- Tên stage được khai báo sau image nền bằng `AS <name>`.
- Tên stage dùng trong `COPY --from` phải trỏ đến stage có trong Dockerfile.
- Có thể dùng chỉ số stage, nhưng tên có ý nghĩa thường dễ bảo trì hơn.
- Mỗi stage có filesystem và cấu hình riêng; `WORKDIR` của stage trước không tự động áp dụng cho stage sau.
- Stage cuối là target mặc định nếu người dùng không chỉ định `--target`.

## 3. Đọc cú pháp COPY --from

Cú pháp cơ bản:

```dockerfile
COPY --from=<source> <source-path> <destination-path>
```

Trong đó:

- `<source>` là tên stage, chỉ số stage hoặc tham chiếu image bên ngoài.
- `<source-path>` là đường dẫn file/thư mục trong filesystem của nguồn.
- `<destination-path>` là đường dẫn trong filesystem của stage hiện tại.

Ví dụ:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY . .
RUN mvn -B package

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=build /workspace/target/app.jar ./app.jar
```

Đường dẫn nguồn `/workspace/target/app.jar` được tìm trong stage `build`, không phải trên máy host và cũng không phải trong stage runtime. Đích `./app.jar` được tính từ WORKDIR hiện tại của stage runtime là `/app`, nên file kết quả nằm tại `/app/app.jar`.

### 3.1. Đường dẫn nguồn và đích

Với `COPY --from`, đường dẫn nguồn được hiểu từ gốc filesystem của stage hoặc image nguồn. Nên viết đường dẫn tuyệt đối để tránh nhầm lẫn với WORKDIR của stage nguồn.

Đường dẫn đích được diễn giải trong stage hiện tại. Nếu là đường dẫn tương đối, Docker tính từ WORKDIR của stage hiện tại; nếu là đường dẫn tuyệt đối, Docker dùng chính vị trí đó.

```dockerfile
FROM alpine:3.21 AS prepare
RUN mkdir -p /out && printf 'hello\n' > /out/message.txt

FROM alpine:3.21 AS final
WORKDIR /app
COPY --from=prepare /out/message.txt ./message.txt
```

File được sao chép từ `/out/message.txt` trong stage `prepare` đến `/app/message.txt` trong stage `final`.

### 3.2. Sao chép thư mục và nhiều artifact

Có thể sao chép cả thư mục:

```dockerfile
COPY --from=build /workspace/dist/ ./public/
```

Hoặc sao chép nhiều file trong các chỉ thị riêng:

```dockerfile
COPY --from=build /workspace/target/app.jar ./app.jar
COPY --from=build /workspace/config/default.yml ./config/default.yml
```

Tổ chức đường dẫn artifact đầu ra ổn định, chẳng hạn `/out`, giúp stage runtime không phụ thuộc quá nhiều vào cấu trúc thư mục nội bộ của công cụ build.

### 3.3. Điều chỉnh quyền sở hữu bằng --chown

Khi stage runtime chạy bằng user không phải root, có thể đặt quyền sở hữu file ngay lúc sao chép:

```dockerfile
COPY --from=build --chown=10001:10001 /out/app.jar ./app.jar
```

`--chown` nhận user/group dạng tên hoặc UID/GID tùy nội dung image đích. Dùng UID/GID số giúp tránh phụ thuộc vào việc image đích có sẵn tên user/group tương ứng hay không. Cần bảo đảm user chạy ứng dụng có quyền đọc file và truy cập các thư mục cần thiết.

## 4. COPY từ image bên ngoài

`COPY --from` không chỉ lấy file từ stage được đặt tên. Nó còn có thể lấy file từ một image bên ngoài bằng cách truyền image reference:

```dockerfile
FROM alpine:3.21 AS runtime
COPY --from=nginx:alpine /etc/nginx/mime.types /usr/share/nginx/mime.types
```

Trong ví dụ này, Docker lấy file `mime.types` từ image `nginx:alpine` và sao chép vào stage hiện tại. Image nguồn có thể được tải từ registry nếu chưa có trong cache cục bộ.

Với image bên ngoài, cần lưu ý:

- Image reference phải xác định được image nguồn và file cần sao chép phải tồn tại trong filesystem của image đó.
- Có thể pin image bằng digest để bảo đảm nội dung nguồn ổn định giữa các lần build.
- Image đa kiến trúc có thể cung cấp filesystem khác nhau theo platform; builder chọn platform phù hợp với cấu hình build.
- Chỉ sao chép những file thực sự cần thiết, tránh đưa thêm công cụ hoặc nội dung không liên quan vào image cuối.

Ví dụ pin nguồn theo digest:

```dockerfile
COPY --from=nginx:alpine@sha256:<digest> \
  /etc/nginx/mime.types /usr/share/nginx/mime.types
```

Thay `<digest>` bằng digest đã xác minh của image. Digest cố định nội dung được tham chiếu, còn tag như `alpine` có thể được cập nhật theo thời gian.

## 5. Tổ chức stage theo mục đích

Một Dockerfile có thể có các stage dành cho dependency, kiểm thử, đóng gói, runtime và debug. Ví dụ:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS dependencies
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B dependency:go-offline

FROM dependencies AS verify
COPY src/ ./src/
RUN mvn -B test

FROM verify AS package
RUN mvn -B -DskipTests package
RUN mkdir -p /out && cp target/app.jar /out/app.jar

FROM eclipse-temurin:21-jre AS runtime
WORKDIR /app
COPY --from=package --chown=10001:10001 /out/app.jar ./app.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]

FROM package AS debug
RUN ls -lah /out /workspace/target
CMD ["sh"]
```

Vai trò các stage:

| Stage | Nhiệm vụ | Nội dung chính |
|---|---|---|
| `dependencies` | Chuẩn bị dependency | Maven, JDK, `pom.xml`, dependency cache |
| `verify` | Kiểm thử | Source code và kết quả chạy Maven test |
| `package` | Đóng gói artifact | JAR tại `/out/app.jar` |
| `runtime` | Chạy ứng dụng | JRE và JAR được sao chép từ `package` |
| `debug` | Quan sát artifact và filesystem build | Công cụ build và output để kiểm tra |

Stage `verify` là tổ tiên của `package`, vì `package` bắt đầu bằng `FROM verify`. Do đó, khi build target `runtime`, bước kiểm thử trong `verify` nằm trên đường phụ thuộc và được thực hiện trước khi tạo artifact runtime. Stage `debug` không phải tổ tiên của `runtime` và không cần thiết cho image phát hành.

Trong thực tế, lệnh debug cuối cùng nên phù hợp với image nền và công cụ có sẵn. Ví dụ trên dùng `sh`, vì stage `package` kế thừa image Maven có shell.

## 6. Build một target cụ thể với --target

`--target` chọn stage cần build theo tên stage hoặc chỉ số stage:

```bash
docker build --target verify -t sample-api:verify .
```

Lệnh trên chọn stage `verify` làm kết quả build. Nó hữu ích khi cần chạy kiểm thử hoặc kiểm tra một giai đoạn trung gian mà không cần tạo image runtime cuối.

Build target runtime:

```bash
docker build --target runtime -t sample-api:1.0 .
```

Build target debug:

```bash
docker build --target debug -t sample-api:debug .
```

Không truyền `--target` thì Docker build stage cuối cùng của Dockerfile, trong ví dụ là `debug`. Nếu muốn image runtime làm mặc định, hãy đặt stage runtime cuối cùng hoặc luôn chỉ định `--target runtime` trong pipeline.

### 6.1. --target không phải --from

Hai tùy chọn có mục đích khác nhau:

| Tùy chọn | Dùng ở đâu | Mục đích |
|---|---|---|
| `COPY --from=package` | Trong Dockerfile | Chọn stage hoặc image nguồn để sao chép file |
| `docker build --target runtime` | Trong lệnh build | Chọn stage sẽ được build làm target kết quả |

`--from` xác định nơi lấy artifact; `--target` xác định stage mà builder cần tạo. Có thể dùng cả hai trong cùng một quy trình: build target `runtime`, trong khi chỉ thị COPY của runtime lấy artifact từ stage `package`.

### 6.2. BuildKit và các stage không liên quan

Với BuildKit, builder phân tích đồ thị phụ thuộc của target. Các stage cần thiết để tạo target sẽ được build; stage không nằm trên đường phụ thuộc có thể được bỏ qua. Ví dụ, `debug` không phải dependency của `runtime`, nên khi build `--target runtime`, BuildKit không cần thực thi stage `debug`.

Với legacy builder cũ, các stage đứng trước target có thể được xử lý tuần tự ngay cả khi target không phụ thuộc vào chúng. Vì vậy, hành vi tối ưu stage không liên quan khác nhau giữa BuildKit và legacy builder. Docker hiện đại thường sử dụng BuildKit; có thể bật hoặc kiểm tra builder theo cấu hình môi trường.

## 7. Chọn target trong CI/CD

Có thể chia pipeline thành các bước có mục tiêu rõ ràng:

```bash
# Build target kiểm thử
docker build --target verify -t sample-api:verify .

# Sau khi bước verify thành công, build image runtime
docker build --target runtime -t sample-api:1.0 .

# Build target debug khi cần điều tra
docker build --target debug -t sample-api:debug .
```

Trong ví dụ Dockerfile ở phần trước, `runtime` phụ thuộc vào `package`, và `package` phụ thuộc vào `verify`. Do đó lệnh build runtime vẫn chạy các bước verify trong đồ thị phụ thuộc.

Một pipeline có thể dùng target riêng cho lint, test, package và runtime. Điều quan trọng là bảo đảm target phát hành phụ thuộc vào các bước kiểm tra bắt buộc. Nếu test stage là một nhánh độc lập không được runtime tham chiếu, `docker build --target runtime` có thể bỏ qua nhánh test với BuildKit. Pipeline khi đó phải chạy target test riêng và chỉ phát hành khi bước đó thành công.

### 7.1. Dùng Buildx

`docker buildx build` cũng hỗ trợ `--target`:

```bash
docker buildx build \
  --target runtime \
  --tag sample-api:1.0 \
  --load \
  .
```

Với một platform, `--load` nạp kết quả build vào image store cục bộ của Docker Engine. Nếu build đa nền tảng hoặc dùng builder driver không hỗ trợ load trực tiếp, cần chọn output phù hợp, chẳng hạn push lên registry bằng `--push`.

Build và push target runtime:

```bash
docker buildx build \
  --target runtime \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/sample-api:1.0 \
  --push \
  .
```

Lệnh trên build target runtime cho hai platform và đẩy kết quả lên registry. Các stage build phải hỗ trợ kiến trúc mục tiêu hoặc được cấu hình cross-compilation phù hợp.

## 8. Theo dõi artifact và kiểm tra target

### 8.1. Xác minh artifact đã được tạo

Trong build stage, nên đặt artifact ở đường dẫn dễ dự đoán:

```dockerfile
RUN mkdir -p /out \
    && cp target/app.jar /out/app.jar \
    && test -s /out/app.jar
```

Lệnh `test -s` làm build thất bại nếu file không tồn tại hoặc có kích thước bằng 0. Nhờ vậy lỗi artifact được phát hiện ngay ở stage tạo file thay vì đến lúc COPY sang runtime.

### 8.2. Kiểm tra image target

Sau khi build:

```bash
docker image ls sample-api
docker image inspect sample-api:1.0 \
  --format 'WorkingDir={{.Config.WorkingDir}} User={{.Config.User}} Entrypoint={{json .Config.Entrypoint}} Cmd={{json .Config.Cmd}}'
```

Có thể xem lịch sử layer:

```bash
docker history sample-api:1.0
```

Nếu target `runtime` được thiết kế đúng, cấu hình image cuối chỉ nên chứa runtime và artifact cần thiết. Những file Maven cache, source hoặc công cụ build không nên xuất hiện trong image cuối trừ khi có lý do rõ ràng.

### 8.3. Kiểm tra file trong image

Nếu image runtime có shell, có thể tạo container tạm để kiểm tra:

```bash
docker run --rm --entrypoint sh sample-api:1.0 \
  -c 'ls -lah /app && test -s /app/app.jar'
```

Nếu image runtime không có shell, không nên thêm shell chỉ để debug nếu mục tiêu là image tối giản. Có thể kiểm tra artifact trong build stage hoặc tạo một debug target riêng có công cụ cần thiết.

## 9. Tối ưu cache khi sao chép artifact

Thứ tự các chỉ thị ảnh hưởng đến khả năng tái sử dụng cache. Với dự án Maven, nên sao chép file mô tả dependency trước, tải dependency, rồi mới sao chép source:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS dependencies
WORKDIR /workspace
COPY pom.xml ./
RUN mvn -B dependency:go-offline

FROM dependencies AS package
COPY src/ ./src/
RUN mvn -B package \
    && mkdir -p /out \
    && cp target/app.jar /out/app.jar
```

Khi chỉ source thay đổi, Docker có thể tái sử dụng layer tải dependency nếu `pom.xml` và các đầu vào liên quan không đổi. Khi `pom.xml` thay đổi, bước tải dependency cần chạy lại.

Việc sao chép artifact sang runtime cũng tạo ra một ranh giới rõ ràng: runtime nhận đúng file đầu ra thay vì toàn bộ filesystem build. Điều này giúp kiểm soát nội dung image, nhưng không tự động làm sạch artifact chứa thông tin nhạy cảm; cần kiểm tra nội dung artifact và không đưa secret vào build output.

## 10. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `COPY --from` không tìm thấy file | Sai tên stage hoặc sai đường dẫn artifact | Kiểm tra tên `AS`, đường dẫn source và lệnh tạo artifact trong stage nguồn |
| Build target báo không tồn tại | Tên target sai hoặc stage chưa được khai báo | Kiểm tra tên sau `AS` và dùng đúng giá trị `--target` |
| Image runtime thiếu file | Artifact chưa được tạo hoặc COPY sai destination | Thêm kiểm tra `test -s`, xác minh đường dẫn nguồn/đích và inspect image |
| Build runtime không chạy test | Test stage là nhánh độc lập, không nằm trong đồ thị phụ thuộc runtime | Chạy target test riêng trong pipeline hoặc thiết kế runtime phụ thuộc stage verify |
| Build target debug lại tạo image runtime | Debug không phải target cuối hoặc target được chỉ định không đúng | Dùng `--target debug` và kiểm tra tên stage |
| Image cuối vẫn chứa Maven/JDK | Stage runtime kế thừa từ stage build hoặc sao chép quá nhiều file | Bắt đầu runtime bằng `FROM` image phù hợp và chỉ COPY artifact cần thiết |
| External image source không có file | Đường dẫn không tồn tại trong image nguồn hoặc platform không phù hợp | Kiểm tra filesystem của image nguồn, tag/digest và platform |
| Artifact sai quyền truy cập | File được sao chép với owner mặc định không phù hợp | Dùng `COPY --chown` và kiểm tra user runtime |
| Cache không được tái sử dụng | COPY source sớm làm mất cache dependency hoặc đầu vào dependency thay đổi | Tách COPY manifest dependency khỏi COPY source |

## 11. Thực hành tổng hợp

Với Dockerfile multi-stage có các target `dependencies`, `verify`, `package`, `runtime` và `debug`, hãy thực hiện:

1. Đọc các chỉ thị `FROM` và ghi lại tên, image nền và thứ tự từng stage.
2. Xác định stage nào tạo artifact và đường dẫn artifact bên trong stage đó.
3. Tìm `COPY --from` ở stage runtime, ghi lại source stage, source path và destination path.
4. Kiểm tra runtime có bắt đầu từ image nền riêng hay kế thừa toàn bộ build stage.
5. Build target `verify` để chạy kiểm thử.
6. Build target `runtime` và inspect cấu hình image cuối.
7. Build target `debug` khi cần quan sát artifact hoặc công cụ build.
8. So sánh nội dung và kích thước image runtime với target build/debug; xác định vì sao runtime không cần các công cụ build.

Các lệnh chính:

```bash
docker build --target verify -t sample-api:verify .
docker build --target runtime -t sample-api:1.0 .
docker build --target debug -t sample-api:debug .
docker image inspect sample-api:1.0
docker history sample-api:1.0
```

## 12. Kết luận

`COPY --from` lấy file từ một stage đã đặt tên, một stage theo chỉ số hoặc một image bên ngoài, rồi đưa artifact vào filesystem của stage hiện tại. Đường dẫn nguồn thuộc filesystem của nguồn; đường dẫn đích thuộc stage nhận và chịu ảnh hưởng của WORKDIR. Đặt artifact ở một đường dẫn ổn định và kiểm tra nó ngay trong stage build giúp giảm lỗi khi ghép các stage.

`--target` chọn stage mà Docker cần build làm kết quả. Nó hữu ích để gọi riêng target kiểm thử, đóng gói, runtime hoặc debug. `--target` và `COPY --from` giải quyết hai việc khác nhau: một tùy chọn chọn stage đầu ra, tùy chọn kia chọn nguồn artifact. Khi tổ chức đúng đồ thị phụ thuộc, multi-stage build giúp pipeline kiểm thử có kiểm soát, image runtime gọn và quy trình phát hành dễ tái lập.
