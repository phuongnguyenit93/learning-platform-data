# Tối ưu số lượng tệp, phụ thuộc và kích thước image đầu ra

> **Chương:** Build image, tối ưu cache và tổ chức multi-stage build

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Một image được tổ chức tốt chỉ chứa những gì ứng dụng cần để chạy, có số lượng tệp hợp lý, bộ phụ thuộc phù hợp và kích thước dễ phân phối.

Tối ưu image không chỉ là chọn một base image nhỏ. Người xây dựng cần hiểu những tệp nào đi vào build context, những thành phần nào được lưu trong các layer, thư viện nào cần ở runtime và thành phần nào chỉ phục vụ biên dịch hoặc kiểm thử. Khi giảm dữ liệu không cần thiết, image thường build nhanh hơn, tải và giải nén nhanh hơn, giảm dung lượng lưu trữ, giảm bề mặt tấn công và dễ kiểm kê hơn.

## 1. Kích thước image và số lượng tệp ảnh hưởng thế nào?

Docker image được tổ chức thành các layer. Mỗi layer chứa thay đổi filesystem được tạo ra trong quá trình build. Khi container được tạo, các layer được ghép thành filesystem dùng cho tiến trình; container có thêm lớp ghi riêng khi chạy.

Một image có thể lớn do nhiều nguyên nhân:

- Base image chứa hệ điều hành và thư viện rộng hơn nhu cầu của ứng dụng.
- Image runtime chứa compiler, build tool, package manager hoặc header chỉ cần trong lúc biên dịch.
- Build context đưa vào mã nguồn, test, tài liệu, cache, log và thư mục phụ không cần thiết.
- Dependency được cài đầy đủ cả gói development, test và runtime.
- Package manager lưu index, archive tải về hoặc cache sau khi cài.
- Tệp tạm được tạo rồi xóa ở một layer khác, khiến dữ liệu cũ vẫn nằm trong layer trước.
- Artifact build, binary trung gian và nhiều phiên bản thư viện cùng tồn tại trong image cuối.

Số lượng tệp cũng quan trọng. Hàng nghìn hoặc hàng chục nghìn tệp nhỏ có thể làm tăng chi phí tạo layer, giải nén, quản lý metadata filesystem, kiểm kê và quét lỗ hổng. Tuy nhiên, không có một ngưỡng số tệp chung cho mọi workload. Cần đánh giá cùng kích thước dữ liệu, cấu trúc thư mục, loại filesystem, runtime và cách triển khai.

Cần phân biệt các đại lượng:

| Đại lượng | Ý nghĩa |
|---|---|
| Build context size | Dữ liệu được gửi cho builder để thực hiện build |
| Image size | Dung lượng các layer của image theo cách công cụ hiển thị |
| Compressed transfer size | Dữ liệu nén cần truyền lên hoặc xuống registry |
| Container writable layer | Dữ liệu phát sinh khi container chạy và ghi vào lớp ghi |
| Build cache | Các kết quả trung gian builder giữ để tái sử dụng |

Các đại lượng này không bằng nhau. Build context lớn không nhất thiết tạo image lớn nếu Dockerfile chỉ sao chép một phần nhỏ. Image size hiển thị trong CLI thường phản ánh kích thước layer theo cách engine tính, trong khi dữ liệu truyền qua registry được nén và có thể tái sử dụng layer đã có. Container writable layer cũng không phải kích thước của image.

## 2. Đo lường trước khi tối ưu

Tối ưu nên bắt đầu bằng số liệu. Nếu chỉ đổi base image mà không đo, có thể giảm một ít dung lượng nhưng bỏ qua nguyên nhân chính.

### 2.1. Xem kích thước image

Liệt kê image:

```bash
docker image ls
```

Xem kích thước và các layer trong lịch sử build:

```bash
docker image history my-service:1.0
docker image history --no-trunc my-service:1.0
```

`docker image history` giúp nhận diện bước build nào tạo ra layer lớn. Cột SIZE có thể chỉ ra các bước cài package, sao chép artifact hoặc thêm dữ liệu lớn. Thông tin history không phải lúc nào cũng cho biết toàn bộ tệp nằm trong layer; cần kết hợp kiểm tra filesystem và Dockerfile.

Xem metadata image:

```bash
docker image inspect --format 'Size={{.Size}} bytes' my-service:1.0
docker image inspect --format '{{json .RootFS.Layers}}' my-service:1.0
```

Các layer có thể được chia sẻ giữa nhiều image. Vì vậy, không nên cộng đơn giản kích thước hiển thị của mọi image để suy ra dung lượng đĩa thực tế. Registry cũng truyền các layer ở dạng nén, nên dung lượng tải về khác với kích thước filesystem sau khi giải nén.

### 2.2. Đo build context và đếm tệp

Trước khi build, có thể xem tổng dung lượng và số tệp trong thư mục dự án trên Linux:

```bash
du -sh .
find . -type f | wc -l
```

Liệt kê các thư mục chiếm nhiều dung lượng:

```bash
du -h -d 2 . | sort -h
```

Những lệnh này đo thư mục đang đứng, chưa phản ánh chính xác nội dung builder nhận sau khi áp dụng `.dockerignore`. Hãy xem quy tắc ignore và đối chiếu log build để hiểu context thực tế.

Nếu có công cụ phân tích image như `dive`, có thể dùng để xem tệp thuộc từng layer, phát hiện dữ liệu bị xóa ở layer sau nhưng vẫn tồn tại trong layer trước, và tìm những tệp không cần thiết trong image cuối. Công cụ này hỗ trợ phân tích; quyết định loại bỏ vẫn phải dựa trên yêu cầu runtime.

### 2.3. Ghi nhận baseline

Trước khi thay đổi Dockerfile, ghi lại:

- Kích thước image theo `docker image inspect` hoặc `docker image ls`.
- Số layer và các layer lớn theo `docker image history`.
- Số lượng tệp và thư mục lớn trong filesystem image.
- Build context size và thời gian build.
- Thời gian tải, giải nén image trên môi trường triển khai nếu có số liệu.
- Kết quả kiểm thử chức năng và dependency cần thiết ở runtime.

Sau khi tối ưu, đo lại cùng cách và trên cùng môi trường. Như vậy có thể đánh giá thay đổi có hiệu quả mà không làm mất khả năng chạy ứng dụng.

## 3. Giảm dữ liệu ngay từ build context

Build context là đầu vào của builder. Khi dùng lệnh:

```bash
docker build -t my-service:1.0 .
```

dấu chấm chọn thư mục hiện tại làm context. Builder cần đọc và gửi dữ liệu trong phạm vi này, có thể làm build chậm nếu thư mục chứa nhiều tệp không liên quan. Những tệp không cần thiết còn có nguy cơ bị sao chép nhầm vào image bởi lệnh `COPY . .`.

### 3.1. Thiết kế .dockerignore

Tệp `.dockerignore` ở gốc build context loại trừ những đường dẫn không cần gửi cho builder.

Ví dụ cho dự án Node.js:

```text
.git
.github
node_modules
coverage
dist
build
*.log
.env
.env.*
npm-debug.log*
.DS_Store
```

Ví dụ cho dự án Java:

```text
.git
.idea
.vscode
target
.gradle
build
*.log
.env
.env.*
.DS_Store
```

Các mẫu trên là gợi ý, cần điều chỉnh theo quy trình build. Nếu Dockerfile cần lấy artifact đã build từ `target/` hoặc `dist/`, không được loại trừ thư mục đó trước khi builder nhận được artifact. Có thể chọn build context khác hoặc thực hiện compile trong một build stage thay vì phụ thuộc vào thư mục output cục bộ.

Không đưa những dữ liệu sau vào context nếu không cần:

- `.git` và lịch sử repository khi build không cần chúng.
- Thư mục dependency đã cài ở máy phát triển như `node_modules` hoặc `.venv`.
- Kết quả test, coverage, log và cache.
- IDE metadata, file tạm, bản backup và file hệ điều hành.
- Secret như `.env`, private key, token hoặc credential.

`.dockerignore` giảm dữ liệu gửi vào builder và hạn chế nguồn bị `COPY` lấy nhầm. Nó không phải cơ chế quản lý secret hoàn chỉnh. Nếu một secret đã được đưa vào context, cần bảo đảm không có lệnh khác hoặc build step nào ghi secret vào layer.

### 3.2. Chỉ COPY những gì cần

Lệnh `COPY . .` tiện lợi nhưng có thể đưa vào image nhiều tệp không cần thiết. Thay bằng các đường dẫn có chủ đích:

```dockerfile
FROM node:22-alpine
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
COPY config/ ./config/
```

Cách này làm rõ các thành phần được đưa vào image và giúp thay đổi một tệp không liên quan ít ảnh hưởng đến cache hơn. Tuy nhiên, nếu ứng dụng cần thêm file như migration, template hoặc chứng thư công khai, hãy đưa chúng vào một cách tường minh và kiểm thử image sau build.

Có thể gom nhiều nguồn vào một lệnh `COPY` khi chúng có cùng đích và cùng vòng đời. Không nên gom tất cả thành một lệnh duy nhất chỉ để giảm số dòng Dockerfile: tách nhóm dependency và source code thường giúp cache hiệu quả hơn. Mục tiêu là giảm tệp không cần thiết trong image và tổ chức layer hợp lý.

## 4. Tách build dependency khỏi runtime dependency

Dependency của ứng dụng thường chia thành hai nhóm:

- **Build dependency:** compiler, SDK, package manager, header, công cụ sinh mã, test runner và các công cụ chỉ cần để tạo artifact.
- **Runtime dependency:** thư viện động, runtime, chứng thư CA, timezone data hoặc tệp cần thiết để ứng dụng thực thi.

Image production thường không cần giữ toàn bộ build dependency. Multi-stage build cho phép cài công cụ build ở stage đầu rồi chỉ sao chép artifact và runtime dependency cần thiết sang stage cuối.

Ví dụ tổng quát:

```dockerfile
FROM build-image AS build
WORKDIR /src
COPY . .
RUN build-command

FROM runtime-image
WORKDIR /app
COPY --from=build /src/output/app /app/app
ENTRYPOINT ["/app/app"]
```

Stage cuối không kế thừa filesystem của stage build. Chỉ dữ liệu được sao chép qua `COPY --from` mới xuất hiện trong image cuối, cùng với nội dung base image runtime. Đây là cách hiệu quả để loại compiler, source tree và cache khỏi image phát hành.

Không được loại bỏ thư viện chỉ vì nó không phải dependency trực tiếp trong manifest. Binary có thể phụ thuộc thư viện native, font, CA certificate hoặc dữ liệu runtime mà ứng dụng không tự đóng gói. Hãy kiểm thử trong image cuối và kiểm tra dependency động trước khi phát hành.

## 5. Tối ưu dependency theo hệ sinh thái

### 5.1. Node.js

Dự án Node.js thường có dependency cho cả build, test và runtime. Có thể cài production dependency trong stage runtime hoặc dùng multi-stage để giữ node_modules cần thiết.

Ví dụ:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production
COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force
COPY --from=build /app/dist ./dist
CMD ["node", "dist/server.js"]
```

`npm ci` cài theo lockfile và phù hợp cho build có thể lặp lại. `--omit=dev` loại development dependency khỏi cây dependency được cài. Cần xác nhận các package được đặt đúng nhóm trong `package.json`: một package cần ở runtime mà bị khai báo trong `devDependencies` sẽ không có trong image cuối.

Nếu build output tự chứa toàn bộ dependency, stage runtime có thể chỉ cần sao chép output. Nếu ứng dụng cần `node_modules` ở runtime, chỉ sao chép cây dependency production đã cài và các tệp runtime cần thiết. Không sao chép toàn bộ thư mục từ stage build nếu nó chứa compiler, test fixtures, cache hoặc development package.

### 5.2. Python

Python image có thể phình to vì compiler, header, cache wheel và package native. Dùng virtual environment trong stage build rồi sao chép môi trường đã cài sang runtime nếu tương thích về đường dẫn, Python version và thư viện hệ thống.

Ví dụ khái quát:

```dockerfile
FROM python:3.12-slim AS build
WORKDIR /app
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src/ ./src/

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY --from=build /app/src ./src
ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["python", "-m", "src"]
```

Cách sao chép virtual environment này phù hợp khi build và runtime dùng base image tương thích, cùng phiên bản Python và đường dẫn interpreter cần thiết. Nếu package có extension native, runtime phải có các thư viện shared cần thiết. Một số package cần compiler khi build nhưng chỉ cần thư viện runtime khi chạy; cần xác định và cài đúng thư viện đó ở stage cuối.

`pip install --no-cache-dir` tránh lưu cache tải package trong image. Dùng lockfile hoặc phiên bản dependency được cố định để build có thể tái tạo.

### 5.3. Java

Với Java, Maven hoặc Gradle và JDK thường chỉ cần ở stage build. Image runtime thường chỉ cần JRE phù hợp và artifact đã đóng gói.

Ví dụ Maven:

```dockerfile
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace
COPY pom.xml .
RUN mvn -B dependency:go-offline
COPY src/ src/
RUN mvn -B -DskipTests package

FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /workspace/target/service.jar /app/service.jar
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Stage cuối không chứa Maven, JDK compiler và mã nguồn. Nếu ứng dụng cần file cấu hình, migration, truststore hoặc tài nguyên khác, hãy sao chép đúng các tệp đó.

Với ứng dụng Java, có thể cân nhắc `jlink` để tạo runtime Java tùy biến chỉ gồm các module cần thiết. Cần kiểm tra module mà ứng dụng và thư viện sử dụng qua reflection hoặc service loading; runtime quá tối giản có thể gây lỗi chỉ xuất hiện khi chạy một chức năng ít được kiểm thử.

### 5.4. Go và binary biên dịch tĩnh

Go thường cho phép build binary có thể chạy trên image nhỏ. Ví dụ:

```dockerfile
FROM golang:1.24-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/server ./cmd/server

FROM scratch
COPY --from=build /out/server /server
COPY --from=build /etc/ssl/certs/ca-certificates.crt /etc/ssl/certs/
USER 65532:65532
ENTRYPOINT ["/server"]
```

`-trimpath` loại đường dẫn build khỏi binary; `-s -w` loại một số symbol/debug information để giảm kích thước. `CGO_ENABLED=0` có thể tạo binary không phụ thuộc libc trong một số dự án, nhưng không phù hợp nếu ứng dụng cần CGO hoặc thư viện native. Hãy xác minh binary chạy trên nền runtime dự kiến.

Image `scratch` rỗng, nên không có shell, package manager, CA certificate hay timezone database. Ví dụ trên sao chép CA certificate vì ứng dụng có thể cần kết nối TLS. Nếu ứng dụng cần timezone, DNS behavior hoặc dữ liệu hệ thống khác, hãy bổ sung đúng thành phần hoặc dùng base image tối giản có sẵn các thành phần đó.

## 6. Giảm package hệ điều hành và cache cài đặt

Package manager thường tải index và archive trước khi cài package. Nếu cache hoặc index không cần trong runtime, hãy tránh giữ chúng trong image.

### 6.1. Debian và Ubuntu

Ví dụ:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

COPY app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Đặt `apt-get update`, `apt-get install` và xóa danh sách package trong cùng một `RUN` để các tệp index không được giữ lại trong layer riêng. `--no-install-recommends` tránh cài các gói khuyến nghị không cần thiết. Chỉ cài `curl` nếu ứng dụng thực sự cần nó ở runtime; công cụ kiểm tra có thể được dùng ở stage riêng.

Không cài compiler hoặc header vào runtime image nếu chỉ cần để build. Cài các gói đó ở stage build, sau đó chuyển artifact sang stage cuối.

### 6.2. Alpine

Với Alpine, có thể dùng:

```dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
COPY app /usr/local/bin/app
ENTRYPOINT ["/usr/local/bin/app"]
```

Tùy chọn `--no-cache` giúp không lưu package index như cache cài đặt thông thường. Cài đúng package runtime cần thiết. Không nên chọn Alpine chỉ vì image có kích thước nhỏ hơn: Alpine sử dụng musl libc, trong khi nhiều binary hoặc package native được build cho glibc. Kiểm tra tương thích trước khi đổi base image.

### 6.3. Không xóa dữ liệu ở layer sau để mong giảm image

Ví dụ không hiệu quả:

```dockerfile
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y build-essential
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
```

Các lệnh tạo layer riêng. Việc xóa ở layer sau tạo thay đổi filesystem che khuất tệp cũ, nhưng dữ liệu đã được ghi trong layer trước vẫn tồn tại trong image. Cách tốt hơn là cài và dọn trong cùng một `RUN`, hoặc dùng multi-stage build để không đưa build dependency vào stage runtime.

## 7. Chọn base image theo yêu cầu runtime

Base image ảnh hưởng trực tiếp đến kích thước, khả năng tương thích và mức độ bảo trì. Có thể cân nhắc:

| Loại base image | Ưu điểm | Điều cần cân nhắc |
|---|---|---|
| Image đầy đủ của distro | Công cụ và thư viện phong phú, thuận tiện debug | Thường có nhiều package không cần cho runtime |
| Biến thể slim | Giảm package nền nhưng vẫn giữ môi trường quen thuộc | Có thể thiếu tiện ích hoặc thư viện mà ứng dụng giả định |
| Alpine | Kích thước nhỏ, package manager gọn | Dùng musl; cần kiểm tra binary và native dependency |
| Distroless | Chỉ giữ runtime và thành phần cần thiết, ít công cụ quản trị | Không có shell/package manager; debug cần cách khác |
| scratch | Không có filesystem nền, rất nhỏ | Chỉ phù hợp với artifact tự chứa hoặc binary và dữ liệu được bổ sung đầy đủ |

Không chọn base image chỉ dựa trên con số kích thước. Cần cân nhắc kiến trúc CPU, libc, thư viện native, CA certificate, timezone, user, cập nhật bảo mật và hỗ trợ của nhà cung cấp. Một image nhỏ nhưng thiếu thư viện cần thiết hoặc không được cập nhật có thể làm tăng rủi ro vận hành.

Dùng tag có version rõ ràng hoặc digest khi cần tính tái lập. Cập nhật base image định kỳ theo quy trình quản lý lỗ hổng; không nên giữ một digest cũ vô thời hạn chỉ để build luôn cho kết quả giống nhau.

## 8. Tối ưu số lượng tệp trong image cuối

Mục tiêu là để image cuối chứa đúng runtime, artifact và dữ liệu mà ứng dụng cần.

Các nguồn tệp thường có thể loại bỏ:

- Source code nếu artifact đã được biên dịch và runtime không cần source.
- Test, fixture, mock data, benchmark và coverage report.
- Compiler, SDK, header, build tool và package manager chỉ cần trong build stage.
- Cache của npm, pip, Maven, Gradle hoặc package manager hệ điều hành.
- Log, file tạm, crash dump và backup được tạo trong lúc build.
- IDE metadata, `.git`, tài liệu phát triển và script phục vụ CI.
- Nhiều bản artifact hoặc dependency không được sử dụng.

Không loại bỏ mù quáng:

- CA certificates nếu ứng dụng kết nối TLS.
- Thư viện native mà binary cần khi chạy.
- Timezone data nếu ứng dụng xử lý timezone và image không cung cấp dữ liệu thay thế.
- Font, locale hoặc dữ liệu hệ thống mà workload thực sự sử dụng.
- Migration, template, schema, static assets hoặc file cấu hình cần ở runtime.
- User/group hoặc thư mục runtime mà ứng dụng cần quyền truy cập.

Với các thư mục chứa nhiều tệp nhỏ, hãy xác định liệu ứng dụng có thực sự cần tất cả không. Có thể loại test fixture khỏi image, đóng gói tài nguyên bất biến vào artifact nếu framework hỗ trợ, hoặc chỉ sao chép các module được sử dụng. Đóng gói thành một archive không tự động giảm số tệp sau khi giải nén; nếu runtime cần truy cập từng tệp, filesystem cuối vẫn chứa chúng.

## 9. Tổ chức layer và COPY để tận dụng cache

Kích thước image và thời gian build có liên quan nhưng không đồng nhất. Một Dockerfile có thể tạo image nhỏ nhưng build chậm do dependency luôn bị tải lại; ngược lại, cache tốt không đảm bảo image đầu ra nhỏ.

Tổ chức thứ tự lệnh theo mức độ thay đổi:

1. Base image và công cụ build.
2. Manifest hoặc lockfile dependency.
3. Cài dependency.
4. Source code thay đổi thường xuyên.
5. Build artifact.
6. Chuyển artifact và runtime dependency sang stage cuối.

Ví dụ:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
RUN npm run build
```

Nếu chỉ sửa source code, builder có thể tái sử dụng layer cài dependency khi manifest và lockfile không đổi. Đừng đưa `.git`, log, test output và cache cục bộ vào lệnh `COPY . .` nếu chúng không cần thiết.

Với BuildKit, có thể dùng cache mount để giữ cache package manager ngoài filesystem image:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm npm ci
COPY src/ ./src/
RUN npm run build
```

Cache mount giúp tái sử dụng dữ liệu tải về giữa các lần build mà không đưa cache đó vào layer image. Cache có thể bị xóa hoặc không được chia sẻ giữa các builder; build vẫn phải hoạt động đúng khi cache trống.

## 10. Không nhầm kích thước image với build cache

Builder lưu cache của các bước build để tăng tốc lần build sau. Cache có thể chứa intermediate layer, package download hoặc artifact từ stage build không có trong image cuối.

Các dữ liệu đó có thể chiếm dung lượng đĩa trên máy build, nhưng không nhất thiết được push cùng image cuối lên registry. Khi đánh giá dung lượng, phân biệt:

- Dung lượng image cuối cần phát hành.
- Dung lượng cache và intermediate stage trên builder.
- Dung lượng container writable layer khi ứng dụng chạy.
- Dung lượng volume hoặc bind mount chứa dữ liệu ứng dụng.

Có thể xem mức sử dụng builder:

```bash
docker system df
docker buildx du
```

Lệnh `docker system df` hiển thị mức sử dụng tài nguyên Docker như image, container, volume và build cache. `docker buildx du` hiển thị thông tin dung lượng cache của builder được chọn. Cần kiểm tra đúng builder/context trước khi dọn cache.

Không chạy prune chỉ để làm image nhỏ hơn. Dọn build cache có thể giải phóng dung lượng máy build nhưng không thay đổi nội dung image đã phát hành. Trước khi dùng lệnh prune, hãy xác định phạm vi và tác động đến cache cần cho các build khác.

## 11. Đo lại và xác minh image sau tối ưu

Sau mỗi thay đổi, build với tag mới để dễ so sánh:

```bash
docker build -t my-service:optimized .
docker image ls my-service
docker image history my-service:optimized
docker image inspect --format '{{.Size}}' my-service:optimized
```

Kiểm tra nội dung filesystem và dependency trong image cuối. Có thể chạy container với entrypoint tạm thời để liệt kê thư mục hoặc kiểm tra binary:

```bash
docker run --rm --entrypoint sh my-service:optimized -c 'find /app -type f | wc -l'
```

Lệnh trên chỉ dùng được nếu image có shell và `find`. Với distroless hoặc scratch, dùng công cụ phân tích image từ host hoặc tạo debug stage riêng để kiểm tra.

Không dừng ở việc thấy image nhỏ hơn. Hãy kiểm thử:

- Lệnh entrypoint và command chạy đúng.
- Ứng dụng đọc được config, template và static asset.
- Kết nối TLS hoạt động nếu workload cần.
- Dependency native được nạp thành công.
- Health check hoạt động trong image cuối.
- User không đặc quyền có thể đọc và ghi đúng thư mục cần thiết.
- Ứng dụng shutdown và xử lý signal đúng cách.
- Các chức năng quan trọng hoạt động trên kiến trúc CPU mục tiêu.

Khi có pipeline CI, lưu kích thước image và kết quả quét dependency theo từng phiên bản để theo dõi xu hướng. Có thể đặt ngưỡng kích thước như một tín hiệu cảnh báo, nhưng cần tính đến thay đổi tính năng, base image và yêu cầu runtime.

## 12. Ví dụ tổng hợp: giảm image cho một dịch vụ web

Giả sử Dockerfile ban đầu:

```dockerfile
FROM node:22
WORKDIR /app
COPY . .
RUN npm install
RUN npm run build
EXPOSE 3000
CMD ["npm", "start"]
```

Cấu hình này có thể đưa toàn bộ build context vào image, cài cả development dependency và giữ build tool trong image cuối. Image cuối còn phụ thuộc vào `npm start` và toàn bộ source tree.

Có thể tổ chức thành hai stage:

```dockerfile
FROM node:22-alpine AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci

COPY src/ ./src/
COPY public/ ./public/
COPY config/ ./config/
RUN npm run build

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production

COPY package.json package-lock.json ./
RUN npm ci --omit=dev && npm cache clean --force

COPY --from=build /app/dist/ ./dist/
COPY --from=build /app/config/ ./config/

USER node
EXPOSE 3000
CMD ["node", "dist/server.js"]
```

Cùng với `.dockerignore`:

```text
.git
node_modules
coverage
test
tests
docs
*.log
.env
.env.*
.DS_Store
```

Cần điều chỉnh ví dụ theo cấu trúc ứng dụng thật. Nếu `dist` đã chứa config hoặc static assets, không cần sao chép lặp lại. Nếu runtime cần package native, bảo đảm base image cuối có thư viện hệ thống tương ứng. Nếu ứng dụng không cần `config/` riêng, bỏ lệnh COPY đó. Kiểm tra `package.json` để bảo đảm lệnh chạy không cần dev dependency.

Build và so sánh:

```bash
docker build -t web-service:before .
docker build -t web-service:optimized .
docker image history web-service:before
docker image history web-service:optimized
docker image ls web-service
```

Trong thực tế, cần lưu tag hoặc digest của baseline trước khi build lại để tránh ghi đè kết quả so sánh. Đo lại cả thời gian build, số tệp và các chức năng runtime. Mục tiêu là giảm phần không cần thiết mà vẫn giữ đầy đủ hành vi của ứng dụng.

## 13. Những lỗi thường gặp khi tối ưu

**Image nhỏ nhưng ứng dụng không khởi động.** Có thể đã bỏ thư viện native, CA certificate, timezone data, config hoặc asset cần thiết. Kiểm tra log và dependency thực tế trong image cuối.

**COPY không tìm thấy artifact sau khi thêm .dockerignore.** Quy tắc ignore đã loại trừ thư mục mà Dockerfile cần. Điều chỉnh context hoặc thực hiện build trong stage riêng.

**Xóa cache nhưng image vẫn lớn.** Cache được xóa ở layer sau không loại bỏ dữ liệu đã ghi trong layer trước. Gộp cài đặt và dọn dẹp vào cùng RUN hoặc dùng multi-stage.

**Dùng Alpine làm binary không chạy.** Binary hoặc package native có thể phụ thuộc glibc trong khi Alpine sử dụng musl. Chọn base image tương thích hoặc build lại artifact theo môi trường mục tiêu.

**Image cuối vẫn có compiler và test tool.** Có thể Dockerfile đang dùng một stage build làm stage cuối, hoặc đã sao chép cả thư mục build. Tạo runtime stage riêng và chỉ COPY artifact cần thiết.

**Build nhanh nhưng image đầu ra không nhỏ.** Cache chỉ giảm công việc lặp lại. Hãy phân tích layer, dependency và filesystem cuối để tìm dữ liệu không cần thiết.

**Image nhỏ hơn nhưng thời gian tải không giảm tương ứng.** Registry truyền layer nén và có thể tái sử dụng layer đã có trên node. So sánh compressed transfer size, layer cache và kích thước filesystem thay vì chỉ nhìn một con số.

**Xóa dependency làm mất chức năng ít dùng.** Chạy kiểm thử chức năng quan trọng, kiểm tra native library và các đường đi runtime như TLS, locale, migration, plugin hoặc dynamic loading.

## 14. Quy trình tối ưu có thể lặp lại

Có thể áp dụng quy trình sau cho mỗi image:

1. **Đo baseline:** ghi image size, layer lớn, build context, số tệp, thời gian build và kết quả chức năng.
2. **Giảm context:** thêm hoặc sửa `.dockerignore`, loại secret và dữ liệu phát triển không cần thiết.
3. **Giảm đầu vào COPY:** chỉ sao chép manifest, source và asset cần thiết theo từng nhóm.
4. **Phân loại dependency:** xác định build, test và runtime dependency.
5. **Tách stage:** dùng multi-stage để loại compiler, SDK, source tree và công cụ build khỏi image cuối.
6. **Giảm package hệ điều hành:** chỉ cài thư viện runtime cần thiết, tránh giữ cache và package index.
7. **Chọn base image phù hợp:** cân nhắc tương thích, bảo mật, khả năng debug và hỗ trợ cập nhật.
8. **Kiểm tra số tệp và layer:** xác định dữ liệu còn thừa, layer lớn và tệp bị xóa ở layer sau.
9. **Kiểm thử image cuối:** chạy ứng dụng, health check, TLS, quyền, dependency và shutdown.
10. **Đo lại:** so sánh với baseline và lưu kết quả theo tag hoặc digest.

Tối ưu là quá trình có đo lường. Một thay đổi chỉ được xem là có ích khi image đáp ứng yêu cầu runtime, kết quả build có thể tái tạo và mức giảm dung lượng hoặc thời gian được xác nhận bằng số liệu.

## 15. Kết luận

Tối ưu số lượng tệp, dependency và kích thước image đầu ra bắt đầu từ việc kiểm soát build context, sao chép đúng dữ liệu, phân biệt build dependency với runtime dependency và chỉ giữ những thành phần cần thiết trong stage cuối. `.dockerignore`, thứ tự `COPY`, package manager không lưu cache, multi-stage build và base image phù hợp là những công cụ quan trọng.

Hãy đo image và layer trước khi thay đổi, kiểm tra filesystem cuối sau khi build, rồi chạy thử đầy đủ trên môi trường mục tiêu. Image nhỏ hơn chỉ có giá trị khi ứng dụng vẫn hoạt động, được cập nhật an toàn và có thể triển khai ổn định.

