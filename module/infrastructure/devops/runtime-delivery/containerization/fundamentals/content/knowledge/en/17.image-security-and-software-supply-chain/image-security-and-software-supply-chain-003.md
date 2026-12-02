# Giảm công cụ, package và tài khoản không cần thiết trong runtime image

Trong chương **An toàn image và nền tảng chuỗi cung ứng phần mềm**, một runtime image gọn và có ít thành phần không cần thiết giúp giảm bề mặt tấn công, đơn giản hóa việc cập nhật và làm rõ những gì thực sự được phép xuất hiện trong môi trường chạy ứng dụng. Mục tiêu không chỉ là giảm kích thước image mà còn là giữ lại đúng runtime, thư viện, file hệ thống và danh tính người dùng cần thiết để ứng dụng hoạt động.

Với **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, image là đơn vị đóng gói ứng dụng cùng các phụ thuộc để container có thể chạy nhất quán. Một image chứa compiler, package manager, shell, công cụ debug, tài khoản không dùng đến hoặc package phục vụ build sẽ mang theo các file và khả năng mà tiến trình runtime không cần. Mỗi thành phần bổ sung đều có thể tạo thêm điểm cần vá, cấu hình và kiểm soát. Vì vậy, cần tách môi trường build khỏi runtime, kiểm kê phụ thuộc thực tế và xác minh ứng dụng vẫn hoạt động sau khi loại bỏ thành phần thừa.

## 1. Vì sao cần tối giản runtime image?

Một runtime image thường chỉ cần:

- Binary hoặc artifact của ứng dụng.
- Runtime cần thiết như JRE, Node.js, Python hoặc thư viện hệ thống tương ứng.
- Các thư viện native mà ứng dụng thực sự liên kết.
- CA certificates, timezone data hoặc locale nếu ứng dụng cần.
- File cấu hình mặc định không chứa secret.
- Các thư mục runtime cần thiết.
- Danh tính user/group để chạy tiến trình.
- Một số tiện ích tối thiểu nếu chức năng vận hành thực sự phụ thuộc vào chúng.

Những thành phần thường không cần trong runtime:

- Compiler, build tool và source code.
- Package manager chỉ dùng để cài dependency.
- Header file và development library.
- Git, curl, wget, netcat, debugger hoặc trình soạn thảo.
- Shell tương tác nếu ứng dụng không cần chạy script.
- Cache của package manager và cache build.
- Tài khoản người dùng phục vụ build hoặc đăng nhập.
- Daemon, service và cron job không thuộc kiến trúc ứng dụng.

### 1.1. Giảm bề mặt tấn công

Một package bổ sung có thể mang theo executable, thư viện, cấu hình mặc định và dependency riêng. Nếu package có lỗ hổng, image có thêm thành phần cần đánh giá và cập nhật. Một shell hoặc công cụ truyền file cũng có thể tạo thêm phương tiện để thực hiện thao tác sau khi container bị xâm nhập.

Giảm số package và công cụ giúp:

- Ít thành phần cần theo dõi CVE hơn.
- Giảm số binary có thể bị lạm dụng.
- Hạn chế khả năng tương tác và di chuyển trong container sau khi xâm nhập.
- Dễ tạo SBOM và xác định nguồn gốc dependency.
- Giảm dung lượng tải, lưu trữ và thời gian triển khai.
- Giảm số file cấu hình và tài khoản cần kiểm soát.

Image nhỏ không tự động an toàn. Một image rất nhỏ nhưng chứa binary lỗi thời, cấu hình yếu hoặc ứng dụng có lỗ hổng vẫn có rủi ro. Tối giản cần đi cùng cập nhật, kiểm tra dependency, quyền tối thiểu và cấu hình runtime an toàn.

### 1.2. Phân biệt thành phần cần cho build và thành phần cần cho runtime

Compiler, test runner và package manager thường cần trong quá trình tạo artifact. Runtime chỉ cần artifact cuối cùng cùng những phụ thuộc để thực thi nó.

Ví dụ ứng dụng Java:

| Thành phần | Build stage | Runtime stage |
|---|---|---|
| Maven hoặc Gradle | Cần để build | Thường không cần |
| JDK và compiler | Cần để compile | Có thể chỉ cần JRE |
| Source code | Cần | Thường không cần |
| JAR đã đóng gói | Đầu ra | Cần |
| CA certificates | Tùy build | Cần nếu gọi HTTPS hoặc xác thực TLS |
| Debugger và editor | Có thể hữu ích | Thường không cần |

Tương tự, ứng dụng Node.js có thể cần devDependencies để build frontend hoặc transpile TypeScript, nhưng runtime chỉ cần production dependencies và artifact đã biên dịch.

## 2. Tách build stage và runtime stage bằng multi-stage build

Multi-stage build cho phép dùng một image đầy đủ công cụ để build, sau đó copy đúng artifact cần thiết sang image runtime khác.

Ví dụ Java với Maven:

~~~dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build

WORKDIR /src
COPY pom.xml .
COPY src ./src

RUN mvn -B package -DskipTests

FROM eclipse-temurin:21-jre-jammy AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system --gid 10001 app \
    && useradd --system \
       --uid 10001 \
       --gid app \
       --home-dir /nonexistent \
       --no-create-home \
       --shell /usr/sbin/nologin \
       app \
    && install -d -o 10001 -g 10001 /app /var/lib/app

WORKDIR /app
COPY --from=build --chown=10001:10001 /src/target/app.jar /app/app.jar

USER 10001:10001

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

Build stage có Maven, JDK, source và công cụ build. Runtime stage chỉ nhận JRE, CA certificates, tài khoản ứng dụng, thư mục dữ liệu và JAR cuối cùng.

Những điểm cần chú ý:

- Mỗi chỉ thị FROM mở một stage mới; cấu hình USER của build stage không tự động chuyển sang runtime stage.
- Chỉ copy artifact cần chạy, không copy toàn bộ workspace build.
- Không đưa Maven cache, source code, test report hoặc credential build sang runtime nếu không có yêu cầu.
- Tạo user và chuẩn bị quyền trong runtime stage.
- Dùng COPY --chown để artifact có ownership phù hợp.
- Chọn base image runtime tương thích với artifact và thư viện native.

### 2.1. Không dùng cùng một stage chỉ để tiết kiệm Dockerfile

Nếu build và runtime dùng chung một stage, mọi package đã cài trong stage đó thường tiếp tục tồn tại trong image cuối. Xóa file ở một layer sau không loại bỏ dữ liệu khỏi layer trước; dữ liệu vẫn có thể nằm trong lịch sử layer và làm image lớn.

Multi-stage build giải quyết vấn đề bằng cách chỉ đưa file được chọn từ build stage sang runtime stage. Đây thường là cách rõ ràng hơn so với cài compiler rồi cố xóa compiler trong cùng image.

### 2.2. Chọn artifact cần copy

Artifact runtime có thể gồm nhiều file hơn một binary:

- JAR hoặc file thực thi.
- Shared library cần lúc chạy.
- File cấu hình mặc định.
- Static asset hoặc template.
- Certificate hoặc trust store nếu base image không cung cấp.
- Timezone database hoặc locale data nếu ứng dụng cần.
- File migration hoặc script khởi tạo được gọi lúc runtime.

Không copy mù toàn bộ thư mục build. Hãy xác định file nào thực sự được tiến trình sử dụng và giữ lại đúng tập đó.

## 3. Chọn base image phù hợp

Base image ảnh hưởng tới số package, libc, thư viện hệ thống, user mặc định, package manager và khả năng debug.

Một số nhóm thường gặp:

| Nhóm base image | Đặc điểm | Khi phù hợp |
|---|---|---|
| Full distribution image | Nhiều package và tiện ích, dễ thao tác | Build, debug hoặc ứng dụng cần nhiều thành phần hệ điều hành |
| Slim/minimal distribution | Lược bỏ nhiều package không thiết yếu nhưng vẫn giữ môi trường distro quen thuộc | Runtime cần khả năng tương thích và cập nhật package |
| Alpine | Nhỏ, dùng musl libc và package manager apk | Ứng dụng tương thích musl hoặc đã được kiểm thử kỹ |
| Distroless | Chỉ chứa runtime và dependency cần thiết, thường không có shell/package manager | Ứng dụng đã đóng gói đầy đủ và quy trình debug dùng công cụ bên ngoài |
| Scratch | Filesystem image ban đầu rỗng | Binary tĩnh hoặc workload đã chuẩn bị toàn bộ runtime file cần thiết |

### 3.1. Slim không đồng nghĩa không có công cụ

Một tag slim thường loại bớt package so với image đầy đủ, nhưng có thể vẫn có shell, package manager và các tiện ích hệ thống. Cần kiểm tra nội dung image cụ thể thay vì dựa vào tên tag.

Slim image hữu ích khi muốn giữ khả năng tương thích với distro nhưng giảm bớt package khuyến nghị, tài liệu, locale hoặc công cụ không cần thiết.

### 3.2. Cân nhắc Alpine và musl libc

Alpine thường có kích thước nhỏ, nhưng sử dụng musl libc thay vì glibc như nhiều distro khác. Binary native được build cho glibc có thể không chạy trực tiếp trên Alpine hoặc cần compatibility layer.

Cần kiểm tra:

- Native dependency của ứng dụng.
- Extension của Python hoặc Node.js.
- Thư viện mã hóa, database driver và thư viện xử lý ảnh.
- DNS resolver và hành vi thư viện hệ thống.
- Hiệu năng và tương thích trong môi trường thực tế.

Không chọn Alpine chỉ vì image nhỏ hơn. Hãy build và chạy test trên đúng base image dự kiến triển khai.

### 3.3. Distroless và scratch

Distroless image loại bỏ phần lớn tiện ích quản trị thông thường, package manager và shell. Image thường chỉ chứa runtime cần thiết cùng các thư viện và file hệ thống được lựa chọn. Điều này giảm công cụ có thể bị sử dụng sau khi xâm nhập, nhưng cũng làm thao tác debug trực tiếp khó hơn.

Scratch là image rỗng. Nó phù hợp với binary tĩnh hoặc ứng dụng đã mang theo toàn bộ phụ thuộc cần thiết. Một binary có dynamic linking không thể chạy trong scratch nếu thiếu dynamic loader và shared library tương ứng.

Trước khi dùng distroless hoặc scratch, xác minh ứng dụng cần CA bundle, timezone, passwd entry, thư mục temp, thư viện native và file hệ thống nào.

## 4. Loại bỏ package build khỏi runtime

Một cách tối ưu là chỉ cài runtime dependency trong stage cuối. Không cần cài rồi gỡ compiler nếu compiler chưa từng được đưa vào runtime stage.

Ví dụ dùng Debian/Ubuntu runtime:

~~~dockerfile
FROM ubuntu:24.04 AS runtime

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=build /out/app /usr/local/bin/app

ENTRYPOINT ["/usr/local/bin/app"]
~~~

Tùy ứng dụng, có thể cần thêm thư viện runtime cụ thể. Hãy kiểm tra dependency của binary và test trên image cuối.

### 4.1. --no-install-recommends

Trên Debian/Ubuntu, apt có thể cài các package được đề xuất ngoài dependency bắt buộc. Tùy chọn --no-install-recommends giúp tránh cài các package khuyến nghị không cần cho runtime.

Ví dụ:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       libpq5 \
    && rm -rf /var/lib/apt/lists/*
~~~

Trong ví dụ, libpq5 là thư viện runtime PostgreSQL client nếu ứng dụng thực sự cần nó. Không copy nguyên danh sách package ví dụ sang ứng dụng khác mà không kiểm tra dependency.

### 4.2. Xóa apt lists trong cùng layer

Nếu tạo một RUN để apt-get update và cài package, rồi tạo RUN khác để xóa /var/lib/apt/lists, dữ liệu index vẫn tồn tại trong layer trước. Docker image được xây từ các layer bất biến; xóa ở layer sau không làm layer trước nhỏ lại.

Đặt cập nhật, cài đặt và xóa package index trong cùng một RUN:

~~~dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Không xóa các file cần thiết của hệ thống chỉ để giảm vài megabyte. Chỉ dọn cache và index có thể tái tạo.

### 4.3. Không tùy tiện gỡ package manager khỏi distro

Cố gỡ apt, dpkg hoặc các package hệ thống nền khỏi image slim có thể làm hỏng dependency hoặc khiến quá trình vá lỗi sau này khó quản lý. Nếu mục tiêu là runtime không có package manager, hãy cân nhắc base image distroless phù hợp hoặc một runtime image được thiết kế sẵn cho mục đích đó.

Việc package manager còn tồn tại không nhất thiết đồng nghĩa ứng dụng có thể dùng nó để nâng quyền. Quyền thực tế còn phụ thuộc user, filesystem, capability và cấu hình runtime. Tuy nhiên, bỏ công cụ không cần vẫn giúp giảm bề mặt tấn công.

## 5. Dùng package manager đúng cách trong Alpine

Alpine dùng apk. Tùy chọn --no-cache giúp không lưu index cache của repository trong image:

~~~dockerfile
RUN apk add --no-cache ca-certificates
~~~

Nếu cần package chỉ phục vụ build, hãy cài nó trong build stage:

~~~dockerfile
FROM alpine:3.20 AS build

RUN apk add --no-cache build-base
WORKDIR /src
COPY . .
RUN make

FROM alpine:3.20 AS runtime
COPY --from=build /src/bin/app /usr/local/bin/app

ENTRYPOINT ["/usr/local/bin/app"]
~~~

Trong ví dụ, build-base chỉ xuất hiện trong stage build. Runtime stage không kế thừa các package đó vì bắt đầu từ FROM mới.

### 5.1. Virtual package cho dependency build trong một stage

Nếu không dùng multi-stage, Alpine hỗ trợ tạo virtual package để gom các dependency cài tạm và gỡ chúng sau khi build. Tuy nhiên, khi gỡ package cần bảo đảm không xóa thư viện mà binary runtime vẫn cần.

Multi-stage thường giúp thể hiện rõ ranh giới build/runtime hơn. Virtual package phù hợp trong một số Dockerfile đơn giản, nhưng cần kiểm tra dependency sau khi gỡ.

## 6. Xác định runtime dependency thật sự cần

Không nên xóa package chỉ dựa trên tên hoặc suy đoán. Ứng dụng có thể phụ thuộc gián tiếp vào shared library, certificate, timezone, locale hoặc công cụ hệ thống.

### 6.1. Shared library

Với binary Linux liên kết động, có thể dùng ldd trong môi trường build hoặc debug tương thích để xem shared library được yêu cầu:

~~~bash
ldd /out/app
~~~

Không chạy ldd một cách tùy tiện trên binary không tin cậy; trong một số trường hợp, ldd có thể dẫn tới việc thực thi loader hoặc thành phần của binary. Với artifact không tin cậy, ưu tiên công cụ phân tích ELF tĩnh phù hợp.

Các thư viện xuất hiện trong kết quả phải có mặt trong runtime image. Cần kiểm tra đúng kiến trúc CPU và libc của base image.

### 6.2. Java dependency

Với Java, có thể dùng công cụ như jdeps để phân tích module hoặc dependency class ở mức phù hợp. Tuy nhiên, phân tích tĩnh không luôn phát hiện class được nạp động, JNI, driver hoặc provider được lựa chọn lúc runtime.

JRE có thể đủ cho ứng dụng đã đóng gói; một số workload cần JDK vì sử dụng công cụ hoặc API cụ thể. Hãy kiểm tra chức năng thực tế trước khi thay JDK bằng JRE.

### 6.3. Node.js và native addon

Ứng dụng Node.js có thể cần native addon được biên dịch theo ABI và libc của runtime. Nếu build addon trên glibc rồi chạy trên Alpine/musl, module có thể không nạp được.

Cài production dependency bằng quy trình phù hợp:

~~~bash
npm ci --omit=dev
~~~

Nếu cần build TypeScript hoặc frontend asset, thực hiện trong build stage và chỉ copy artifact cùng production dependencies sang runtime. Không xóa devDependencies nếu chúng thực sự được ứng dụng gọi trong lúc chạy.

### 6.4. Python dependency

Python runtime có thể cần shared library hệ thống cho package có native extension. Một wheel được build trong môi trường khác có thể không tương thích với runtime image. Hãy dùng cùng họ distro/libc hoặc quy trình build wheel tương thích và kiểm tra import trong image cuối.

Không giữ compiler và header package trong runtime chỉ vì chúng được dùng để build một Python package. Build wheel ở stage riêng rồi cài wheel cùng runtime dependency vào stage cuối.

## 7. Những thành phần hệ thống không nên xóa mù quáng

Tối giản không có nghĩa xóa mọi file ngoài binary ứng dụng. Một số file nhỏ nhưng cần cho hành vi đúng và an toàn.

| Thành phần | Vì sao có thể cần |
|---|---|
| CA certificates | Xác minh chứng thư TLS khi gọi HTTPS hoặc kết nối dịch vụ |
| Timezone database | Chuyển đổi thời gian theo múi giờ nếu ứng dụng cần |
| Locale/ICU data | Xử lý ngôn ngữ, collation, định dạng hoặc Unicode theo runtime |
| DNS/NSS configuration | Phân giải hostname và tra cứu danh tính hệ thống |
| /etc/passwd và /etc/group | Một số thư viện tra cứu UID/GID hoặc tên user |
| Dynamic loader và shared library | Khởi chạy binary liên kết động |
| /tmp hoặc thư mục temp | Runtime có thể cần file tạm |
| CA trust store riêng | Kết nối tới hệ thống dùng CA nội bộ |
| Font và fontconfig | Ứng dụng render PDF, ảnh hoặc nội dung cần font |
| tzdata | Ứng dụng cần dữ liệu múi giờ thay vì chỉ UTC |

Không phải mọi ứng dụng đều cần toàn bộ các thành phần này. Kiểm tra dependency và hành vi thực tế trước khi bỏ chúng.

### 7.1. CA certificates

Nếu ứng dụng gọi HTTPS, client TLS thường cần trust store để xác minh chứng thư server. Một image quá tối giản không có CA bundle có thể khiến kết nối TLS thất bại dù DNS và network hoạt động.

Nếu doanh nghiệp dùng private CA, hãy thêm certificate tin cậy theo quy trình quản lý phù hợp. Không tắt xác minh TLS để khắc phục lỗi thiếu CA.

### 7.2. Timezone và locale

Một ứng dụng chỉ làm việc với UTC có thể không cần toàn bộ timezone database. Nhưng ứng dụng xử lý thời gian theo vùng hoặc hiển thị giờ địa phương có thể cần tzdata.

Tương tự, loại bỏ locale/ICU data có thể làm thay đổi sort, format ngày tháng hoặc xử lý Unicode. Hãy test các chức năng liên quan trước khi bỏ package.

### 7.3. User database

Một image có thể chạy bằng UID số mà không có tên user trong /etc/passwd. Kernel vẫn có thể áp dụng UID đó, nhưng thư viện hoặc ứng dụng gọi getpwuid/getpwnam có thể không tìm thấy thông tin.

Nếu ứng dụng cần tra cứu user, giữ entry tương ứng hoặc tạo tài khoản tối thiểu. Không xóa toàn bộ /etc/passwd chỉ để giảm file.

## 8. Giảm công cụ tương tác và công cụ debug

Các công cụ như shell, curl, wget, nc, ping, ps, top, vi và debugger có thể hữu ích khi điều tra sự cố, nhưng không nhất thiết phải nằm trong runtime image.

Một runtime image không có shell có thể giảm khả năng thực hiện lệnh tùy ý sau khi một tiến trình bị khai thác. Nó cũng khiến người vận hành không thể mặc định dùng docker exec -it container sh.

### 8.1. Không cài curl chỉ để health check nếu không cần

Một số Dockerfile cài curl để HEALTHCHECK gọi endpoint HTTP. Nếu image cuối chỉ cần curl cho một phép kiểm tra đơn giản, package đó trở thành runtime dependency bổ sung.

Có thể cân nhắc:

- Health endpoint được kiểm tra bởi orchestrator từ bên ngoài container.
- Một healthcheck executable nhỏ được build riêng.
- Cơ chế kiểm tra nội bộ của ứng dụng nếu phù hợp.
- Giữ curl nếu nó thực sự cần và rủi ro/chi phí đã được chấp nhận.

Không viết health check chỉ kiểm tra process còn tồn tại rồi xem đó là bằng chứng ứng dụng sẵn sàng phục vụ. Readiness nên phản ánh khả năng nhận công việc theo yêu cầu của workload.

### 8.2. Debug bằng công cụ bên ngoài

Nếu runtime image không có shell hoặc công cụ mạng, có thể dùng:

- Container debug tạm thời gắn vào cùng network.
- Ephemeral container hoặc công cụ debug của nền tảng điều phối.
- Host metrics, log và tracing.
- Image debug riêng được build từ cùng source nhưng chứa công cụ bổ sung.
- Công cụ inspect và runtime metadata từ host.

Container debug cần được cấp quyền và network phù hợp, đồng thời được dọn sau khi điều tra. Không cần thêm debugger vào mọi production image chỉ để phòng khi có sự cố.

### 8.3. Tách image runtime và image debug

Có thể duy trì hai mục tiêu build:

- Runtime image nhỏ, ít công cụ và chạy non-root.
- Debug image có shell, curl hoặc công cụ phân tích cần thiết cho môi trường kiểm thử.

Cả hai nên dùng cùng artifact ứng dụng và cùng phiên bản runtime cốt lõi để debug phản ánh đúng hành vi production. Không đưa debug image ra production thay cho runtime image mà không có đánh giá.

## 9. Giảm tài khoản và nhóm không cần thiết

Tài khoản trong image có thể gồm root, user ứng dụng, tài khoản hệ thống của package và tài khoản phục vụ daemon. Một runtime image chạy một tiến trình ứng dụng thường chỉ cần danh tính tối thiểu cho tiến trình đó.

### 9.1. Tạo user hệ thống riêng

Ví dụ trên Debian/Ubuntu:

~~~dockerfile
RUN groupadd --system --gid 10001 app \
    && useradd --system \
       --uid 10001 \
       --gid app \
       --home-dir /nonexistent \
       --no-create-home \
       --shell /usr/sbin/nologin \
       app
~~~

Ví dụ trên Alpine:

~~~dockerfile
RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app
~~~

Sau đó chuẩn bị ownership và đặt USER:

~~~dockerfile
RUN install -d -o 10001 -g 10001 /app /var/lib/app
COPY --chown=10001:10001 app.jar /app/app.jar

USER 10001:10001
~~~

Tài khoản ứng dụng không cần mật khẩu đăng nhập và thường không cần home directory nếu ứng dụng không sử dụng. Nếu runtime cần HOME, hãy tạo thư mục và cấp quyền phù hợp thay vì đặt một đường dẫn không tồn tại.

### 9.2. Không xóa tài khoản hệ thống một cách máy móc

Một số package cần user/group riêng để sở hữu file hoặc chạy service. Nếu xóa tài khoản hệ thống mà package vẫn phụ thuộc, ứng dụng hoặc tiện ích có thể hoạt động sai.

Không xóa root entry chỉ để tuyên bố image không có root. Mục tiêu là tiến trình ứng dụng chạy bằng non-root và các tài khoản không cần thiết được loại bỏ có kiểm soát. Hãy xác định package nào tạo account, account nào còn được sử dụng và có thể bỏ package gốc hay không.

### 9.3. Không cần shell đăng nhập cho service account

Một user chạy ứng dụng thường không cần đăng nhập tương tác. Có thể dùng shell nologin hoặc không cấp home theo khả năng của distro.

Tuy nhiên, một số entrypoint hoặc ứng dụng có thể giả định có shell hoặc HOME. Kiểm tra startup script và thư viện trước khi bỏ account entry hoặc shell.

### 9.4. UID/GID và ownership

Kernel kiểm tra quyền file dựa trên ID số. Nếu volume hoặc bind mount được tạo bởi host với UID/GID khác, user ứng dụng có thể không ghi được.

Hãy xác định:

- UID/GID runtime.
- Owner/group của thư mục cần ghi.
- Quyền mode và ACL.
- Supplementary group cần thiết.
- Hành vi user namespace hoặc rootless runtime.
- Cơ chế của Docker Desktop hoặc storage driver.

Không dùng chmod 777 để làm mọi tài khoản truy cập được. Chọn owner, group và mode tối thiểu theo workload.

## 10. Giảm nội dung trong image bằng cách quản lý layer

Image Docker gồm nhiều layer bất biến. Mỗi RUN, COPY hoặc ADD có thể tạo layer mới. Xóa file trong layer sau không loại bỏ dữ liệu đã ghi trong layer trước.

Ví dụ không hiệu quả:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update
RUN apt-get install -y curl
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
~~~

Các layer trước vẫn có thể giữ dữ liệu được tạo trước khi xóa. Nên gộp thao tác cài đặt và dọn cache:

~~~dockerfile
FROM ubuntu:24.04

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/*
~~~

Cách tốt hơn nữa là dùng multi-stage build để các package build không bao giờ xuất hiện trong runtime stage.

### 10.1. Giảm build context

Dùng .dockerignore để loại file không cần gửi vào build context:

~~~text
.git
node_modules
target
build
dist
coverage
*.log
.env
.env.*
secrets/
tmp/
~~~

Danh sách này là ví dụ và phải điều chỉnh theo project. Không loại artifact mà Dockerfile cần copy. Đặc biệt, không đưa secret vào build context rồi kỳ vọng sẽ xóa nó ở một layer sau.

### 10.2. Không copy cache và file phát triển

Các thư mục như .git, node_modules của host, test report, editor setting và cache build thường không cần trong runtime image. Chỉ copy file đã build hoặc production dependency từ stage phù hợp.

### 10.3. Layer cache và tính tái lập

Sắp xếp Dockerfile để dependency được cài từ manifest trước, sau đó mới copy source thường giúp tận dụng build cache. Tuy nhiên, không vì cache mà giữ cache build trong runtime image. Build cache thuộc quá trình build; runtime chỉ cần artifact.

## 11. Ví dụ runtime image tối giản cho Node.js

Giả sử ứng dụng Node.js đã build thành thư mục dist và chỉ cần production dependencies.

~~~dockerfile
FROM node:22-bookworm AS build

WORKDIR /src
COPY package*.json ./
RUN npm ci

COPY . .
RUN npm run build
RUN npm prune --omit=dev

FROM node:22-bookworm-slim AS runtime

ENV NODE_ENV=production
WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app \
    && install -d -o 10001 -g 10001 /app

COPY --from=build --chown=10001:10001 /src/package*.json /app/
COPY --from=build --chown=10001:10001 /src/node_modules /app/node_modules
COPY --from=build --chown=10001:10001 /src/dist /app/dist

USER 10001:10001

EXPOSE 3000
CMD ["node", "dist/server.js"]
~~~

Ví dụ giả định npm prune --omit=dev tạo node_modules chỉ chứa production dependency và các native addon tương thích với runtime stage. Vì build và runtime cùng họ Debian/glibc, khả năng tương thích native addon thường dễ quản lý hơn việc build trên glibc rồi chạy trên Alpine/musl.

Cần xác minh ứng dụng không cần file ngoài dist, package.json và node_modules. Một số framework cần template, migration, static asset hoặc metadata khác; hãy copy chúng một cách tường minh.

## 12. Ví dụ runtime image cho binary Go

Ứng dụng Go có thể tạo binary tĩnh nếu build và dependency cho phép. Khi đó, runtime image có thể dùng scratch hoặc distroless.

Ví dụ:

~~~dockerfile
FROM golang:1.24 AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM scratch

COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
COPY --from=build /out/server /server

USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Ví dụ này giả định binary không cần CGO và target kiến trúc là amd64. Nếu dùng CGO, cần runtime libc và shared library tương thích. Nếu ứng dụng phân giải user hoặc cần timezone data, có thể cần copy thêm file tương ứng hoặc dùng distroless base phù hợp.

Việc strip symbol bằng ldflags có thể giảm kích thước nhưng làm debug khó hơn. Giữ symbol/debug information trong artifact riêng nếu quy trình vận hành cần.

## 13. Không bỏ sót dependency vận hành

Một runtime image nhỏ vẫn phải hỗ trợ chức năng mà ứng dụng cam kết cung cấp.

Trước khi bỏ package, hãy kiểm tra:

- Ứng dụng có gọi HTTPS hoặc mTLS không?
- Có cần DNS resolver, NSS hoặc file hosts không?
- Có chuyển đổi timezone hoặc locale không?
- Có render PDF, ảnh hoặc font không?
- Có gọi executable bên ngoài như ffmpeg, ImageMagick hoặc git không?
- Có dùng database driver native hoặc extension không?
- Có tạo file tạm hoặc ghi vào thư mục runtime không?
- Có cần healthcheck executable không?
- Có cần user database để tra cứu UID/GID không?
- Có cần CA nội bộ hoặc trust store tùy chỉnh không?

Nếu ứng dụng gọi một chương trình bên ngoài bằng subprocess, chương trình đó là runtime dependency dù không được khai báo trong package manifest của ngôn ngữ.

### 13.1. Không cài tiện ích chỉ để xử lý lỗi cấu hình

Ví dụ lỗi TLS do thiếu CA bundle nên được xử lý bằng cách cung cấp trust store phù hợp, không phải tắt xác minh chứng thư. Lỗi DNS nên được điều tra ở resolver và network; cài thêm curl không tự giải quyết nguyên nhân. Lỗi permission nên được xử lý bằng UID/GID và ownership, không phải cài sudo.

### 13.2. Giữ công cụ vận hành khi có yêu cầu rõ ràng

Một số image cần executable nhỏ để thực hiện migration, gửi signal, kiểm tra trạng thái hoặc quản lý tiến trình con. Nếu đó là chức năng bắt buộc, hãy giữ đúng công cụ và ghi nhận lý do trong Dockerfile hoặc tài liệu build.

Nguyên tắc là loại bỏ thành phần không có mục đích runtime rõ ràng, không phải loại bỏ mọi tiện ích bằng mọi giá.

## 14. Kiểm tra runtime image sau khi tối giản

Sau khi thay base image hoặc loại package, hãy kiểm tra image cuối cùng chứ không chỉ kiểm tra Dockerfile.

### 14.1. Kiểm tra cấu hình image

~~~bash
docker image inspect example/app:1.0
~~~

Có thể kiểm tra user mặc định:

~~~bash
docker image inspect --format '{{.Config.User}}' example/app:1.0
~~~

Kiểm tra entrypoint và command để biết runtime có gọi shell hoặc script không cần thiết hay không:

~~~bash
docker image inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' example/app:1.0
~~~

### 14.2. Kiểm tra layer và kích thước

~~~bash
docker image ls example/app:1.0
docker history example/app:1.0
~~~

docker history giúp xem các layer và lệnh tạo layer. Kích thước image là một chỉ số hữu ích nhưng không đại diện đầy đủ cho attack surface. Cần xem package inventory và file thực tế.

### 14.3. Kiểm tra package inventory

Tùy distro, có thể truy vấn package list trong image bằng công cụ có sẵn:

~~~bash
dpkg-query -W
~~~

hoặc:

~~~bash
apk info
~~~

Nếu runtime image không có package manager, có thể tạo SBOM trong pipeline bằng công cụ phân tích image từ bên ngoài. Không cần thêm package manager vào production image chỉ để phục vụ kiểm kê.

### 14.4. Kiểm tra executable không cần thiết

Dùng công cụ phân tích filesystem hoặc layer từ môi trường build để tìm các binary như compiler, package manager, shell, debugger và network utility. Không cần giữ công cụ kiểm kê trong image cuối.

Nếu dùng distroless, việc không có shell là hành vi dự kiến. Xác minh bằng image metadata và công cụ phân tích bên ngoài thay vì cố chạy sh trong container.

## 15. Kiểm thử chức năng sau khi loại bỏ thành phần

Một image nhỏ nhưng không khởi động được không phải kết quả tốt. Cần test các luồng chính trong chính image cuối.

Các kiểm tra cần có:

1. Container khởi động và tiến trình chính chạy.
2. User hiệu lực là non-root theo thiết kế.
3. Ứng dụng đọc được cấu hình và secret qua cơ chế đã chọn.
4. Ứng dụng ghi được vào đúng data/cache/temp directory.
5. TLS và DNS hoạt động.
6. Database, cache hoặc dịch vụ ngoài có thể kết nối.
7. Health check và readiness hoạt động.
8. Signal shutdown và graceful termination hoạt động.
9. File migration, template hoặc static asset cần thiết có mặt.
10. Runtime không phụ thuộc shell hoặc tool đã bị loại bỏ.

Không chỉ chạy một lệnh version rồi kết luận image hoạt động. Hãy chạy integration test hoặc smoke test với các dependency và cấu hình gần môi trường triển khai.

### 15.1. Test trong image cuối

Ví dụ:

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,nodev,size=32m \
  --user 10001:10001 \
  example/app:1.0
~~~

Nếu ứng dụng cần thêm mount ghi, khai báo đúng đường dẫn. Bài test cần phản ánh cấu hình runtime thực tế, gồm UID/GID, volume, network và giới hạn tài nguyên.

### 15.2. Dùng debug image khi cần

Nếu runtime image không có shell, dùng image debug cùng phiên bản ứng dụng hoặc container debug bên ngoài để kiểm tra network và filesystem. Không thay production image bằng một image có nhiều công cụ chỉ để tiện thao tác mà không đánh giá rủi ro.

## 16. Quản lý cập nhật và lỗ hổng của package

Tối giản image giúp giảm số package, nhưng các package còn lại vẫn cần được cập nhật.

Một quy trình phù hợp:

- Chọn base image được duy trì và có lịch phát hành security update.
- Ghim phiên bản hoặc digest để build có thể tái lập.
- Theo dõi bản cập nhật của base image và runtime.
- Rebuild image khi có bản vá bảo mật.
- Tạo SBOM cho image được phát hành.
- Quét OS package và application dependency.
- Xem xét mức độ khai thác, khả năng ảnh hưởng và đường đi thực tế của lỗ hổng.
- Ký image và xác minh nguồn gốc theo quy trình supply chain của tổ chức.
- Lưu lại phiên bản base image, source revision và build metadata.

Không ghim một digest rồi bỏ quên cập nhật. Pinning giúp xác định chính xác đầu vào của build; quy trình rebuild có kiểm soát giúp tiếp nhận bản vá mới.

### 16.1. Không chỉ đếm số CVE

Một image có ít CVE hơn không nhất thiết an toàn hơn trong mọi trường hợp. Cần đánh giá:

- Package có thực sự được nạp hoặc sử dụng không.
- Lỗ hổng có thể bị kích hoạt từ đường truy cập của ứng dụng không.
- Có bản vá hoặc cách giảm thiểu phù hợp không.
- Package có nằm trong runtime image cuối hay chỉ trong build stage.
- Scanner có nhận diện chính xác distro và package version không.

Không bỏ package cần thiết chỉ để giảm số cảnh báo. Ưu tiên bản vá, base image được duy trì và loại bỏ dependency không cần thiết.

### 16.2. Build stage cũng cần được bảo vệ

Multi-stage giúp không đưa compiler và toolchain vào runtime, nhưng build stage vẫn xử lý source, dependency và có thể cả credential. Pipeline phải bảo vệ build secret, pin dependency phù hợp, kiểm soát network và tạo artifact từ nguồn đáng tin cậy.

Không dùng lệnh COPY để đưa file secret vào image rồi xóa ở layer sau. Dùng cơ chế build secret của BuildKit khi bước build cần credential, và không để credential xuất hiện trong output hoặc cache không được bảo vệ.

## 17. Các lỗi thường gặp khi tối giản image

**Xóa package nhưng ứng dụng không khởi động.** Có thể thiếu shared library, dynamic loader hoặc runtime dependency. Phân tích binary và log trong môi trường debug.

**Dùng scratch cho binary liên kết động.** Binary cần loader hoặc shared library không có trong scratch. Dùng base image có runtime phù hợp hoặc build binary tĩnh nếu có thể.

**Dùng Alpine nhưng native addon không tương thích.** Kiểm tra musl/glibc và build dependency trong môi trường tương thích.

**Xóa CA certificates.** HTTPS hoặc mTLS thất bại khi xác minh chứng thư. Giữ trust store cần thiết.

**Xóa tzdata hoặc locale.** Chức năng ngày giờ, định dạng hoặc xử lý ngôn ngữ thay đổi. Xác định nhu cầu của ứng dụng trước.

**Xóa /etc/passwd.** Một số thư viện không tra cứu được UID hoặc tên user. Giữ account entry tối thiểu nếu ứng dụng cần.

**Dùng non-root nhưng thư mục dữ liệu thuộc root.** Ứng dụng không ghi được. Cấp ownership hoặc group phù hợp.

**Cài curl để health check rồi quên lý do.** Cân nhắc health probe bên ngoài hoặc executable nhỏ phù hợp; giữ curl nếu thật sự cần.

**Gỡ package manager bằng tay.** Có thể làm hỏng dependency hoặc quy trình cập nhật. Dùng base image được thiết kế tối giản.

**Xóa cache trong layer khác.** Dữ liệu vẫn tồn tại trong layer trước. Gộp cài đặt và cleanup trong cùng RUN hoặc dùng multi-stage.

**Chỉ đo kích thước image.** Image nhỏ vẫn có thể chứa package lỗi thời hoặc ứng dụng dễ bị khai thác. Kiểm tra SBOM, package inventory và cấu hình runtime.

**Không test image cuối.** Build thành công không chứng minh TLS, DNS, volume, health check hoặc graceful shutdown hoạt động.

## 18. Quy trình tối giản runtime image

Khi harden một image hiện có, thực hiện theo trình tự:

1. Xác định tiến trình, entrypoint và các chức năng runtime.
2. Lập danh sách binary, thư viện, package và file hệ thống ứng dụng thực sự cần.
3. Phân loại dependency thành build-only, test-only và runtime.
4. Tách build stage khỏi runtime stage bằng multi-stage build.
5. Chọn base image nhỏ nhất vẫn tương thích và được duy trì.
6. Chỉ cài runtime package bắt buộc, tránh package khuyến nghị không cần.
7. Dọn package index và cache trong cùng layer nếu dùng package manager.
8. Copy artifact và file runtime cần thiết một cách tường minh.
9. Tạo user/group tối thiểu và cấp quyền cho đúng thư mục ghi.
10. Bỏ compiler, package manager, shell và công cụ debug nếu runtime không cần.
11. Giữ CA, timezone, locale, DNS và thư viện hệ thống khi ứng dụng phụ thuộc.
12. Tạo SBOM và quét image cuối cùng.
13. Chạy smoke test, integration test và kiểm tra user hiệu lực.
14. Kiểm tra TLS, DNS, storage, health, signal và shutdown.
15. Ghi nhận base image, digest, package inventory và lý do giữ các dependency đặc biệt.
16. Thiết lập quy trình rebuild để tiếp nhận security update.

Thực hiện từng thay đổi có kiểm soát để dễ xác định package hoặc file nào gây lỗi khi test. Sau khi xác nhận, cập nhật Dockerfile và pipeline để lần build tiếp theo tạo lại image tối giản theo cách tái lập.

## 19. Bài thực hành: so sánh build image và runtime image

Bài thực hành minh họa cách tách build tool khỏi runtime. Ví dụ dùng một ứng dụng Go đơn giản; cần Docker Engine và Go source có entrypoint tại cmd/server.

### 19.1. Dockerfile nhiều stage

~~~dockerfile
FROM golang:1.24 AS build

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 GOOS=linux GOARCH=amd64 \
    go build -trimpath -o /out/server ./cmd/server

FROM gcr.io/distroless/static-debian12:nonroot AS runtime

COPY --from=build /out/server /server

USER 65532:65532
ENTRYPOINT ["/server"]
~~~

Build stage có Go compiler và module tooling. Runtime stage chỉ có binary cùng filesystem tối thiểu của distroless static. Ví dụ giả định binary tĩnh, không cần CA bundle bổ sung, timezone database hoặc file ngoài binary. Nếu ứng dụng gọi HTTPS, có thể cần chọn distroless base có CA certificates hoặc copy trust store phù hợp.

### 19.2. Build image

~~~bash
docker build -t minimal-app:1.0 .
~~~

### 19.3. Kiểm tra user và metadata

~~~bash
docker image inspect --format '{{.Config.User}}' minimal-app:1.0
docker image inspect --format '{{json .Config.Entrypoint}}' minimal-app:1.0
docker image ls minimal-app:1.0
docker history minimal-app:1.0
~~~

Runtime image cần có user non-root và entrypoint trỏ tới binary. Không kỳ vọng có shell hoặc package manager trong distroless.

### 19.4. Chạy smoke test

~~~bash
docker run --rm minimal-app:1.0
~~~

Nếu ứng dụng cần cấu hình hoặc dependency ngoài, truyền cấu hình phù hợp và chạy test chức năng. Dùng công cụ debug bên ngoài nếu cần quan sát network hoặc filesystem.

### 19.5. Tạo SBOM và quét image

Trong pipeline, dùng công cụ SBOM và scanner từ môi trường build hoặc CI để phân tích image cuối. Lưu kết quả gắn với digest image được phát hành. Không thêm scanner vào runtime image chỉ để tự quét chính nó khi khởi động.

## 20. Checklist runtime image tối giản

- [ ] Build stage và runtime stage đã được tách khi có thể.
- [ ] Runtime chỉ chứa artifact và dependency thực sự cần.
- [ ] Compiler, source, test tool và build cache không nằm trong runtime.
- [ ] Base image được duy trì, tương thích và có phiên bản/digest được kiểm soát.
- [ ] Đã đánh giá khác biệt glibc/musl nếu dùng Alpine.
- [ ] Không cài package khuyến nghị không cần thiết.
- [ ] Package index và cache được dọn trong cùng layer nếu phù hợp.
- [ ] Không xóa package manager hoặc file hệ thống bằng cách tùy tiện.
- [ ] Shell, curl, wget, debugger và editor chỉ được giữ khi có mục đích runtime rõ ràng.
- [ ] User/group không cần thiết được loại bỏ có kiểm soát.
- [ ] Ứng dụng chạy bằng non-root UID/GID.
- [ ] Chỉ thư mục runtime cần thiết được cấp quyền ghi.
- [ ] CA certificates, DNS, timezone, locale và native library được giữ theo nhu cầu ứng dụng.
- [ ] Health check không tạo dependency công cụ không cần thiết.
- [ ] Debug được thực hiện bằng image hoặc container công cụ riêng khi phù hợp.
- [ ] SBOM và kết quả quét được tạo cho image cuối.
- [ ] Image được rebuild định kỳ để nhận security update.
- [ ] Đã kiểm thử startup, TLS, DNS, volume, health, signal và shutdown.
- [ ] Không có secret trong layer, build context hoặc cache không được bảo vệ.

## 21. Kết luận

Giảm công cụ, package và tài khoản không cần thiết trong runtime image giúp giới hạn thành phần mà tiến trình có thể tương tác và giảm công việc cập nhật, kiểm kê. Cách hiệu quả là tách build stage khỏi runtime stage, chọn base image tương thích, chỉ copy artifact cần thiết, giữ đúng thư viện hệ thống và tạo user/group riêng cho ứng dụng. Các công cụ debug, compiler, package manager và cache build nên ở môi trường build hoặc debug riêng nếu runtime không cần chúng.

Tối giản phải dựa trên dependency thực tế. Loại bỏ CA certificates, timezone data, DNS configuration, user database hoặc shared library có thể làm ứng dụng hỏng hoặc giảm khả năng xác minh TLS. Sau khi thay đổi, hãy kiểm tra image cuối, tạo SBOM, quét package, chạy smoke/integration test và xác minh quyền runtime. Một runtime image tốt là image có ít thành phần cần thiết, được cập nhật và có thể chạy đầy đủ chức năng với quyền tối thiểu.
