# Quản lý gói, bộ nhớ đệm và dữ liệu tạm trong layer

> **Chương:** Dockerfile an toàn  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Trọng tâm:** Hiểu cách OCI/Docker image lưu các lớp filesystem, cài và cập nhật package có kiểm soát, tránh để cache/file tạm phình image hoặc lưu bí mật, và phân biệt dữ liệu trong image với cache của builder và dữ liệu ghi lúc container chạy.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích layer bất biến, image manifest/config, filesystem diff và whiteout; hiểu vì sao xóa file ở layer sau **không xóa bytes đã ghi ở layer trước**.
2. Viết lệnh cài package và dọn package metadata/cache trong **cùng một RUN**, để phần không cần không được commit vào layer runtime.
3. Áp dụng cách quản lý cache phù hợp cho APT, APK, DNF, pip, npm, Go, Maven/Gradle và các công cụ build khác.
4. Phân biệt image layer cache, BuildKit cache mount, remote build cache, build context, writable container layer, volume và tmpfs.
5. Dùng BuildKit `RUN --mount=type=cache` để tăng tốc build mà không copy cache vào final image; biết rủi ro cache poisoning, dữ liệu nhạy cảm và cache sharing.
6. Quản lý dữ liệu tạm: file download, package archives, compiler output, test reports, logs, PID files, sockets, `/tmp`, `/var/tmp` và runtime cache.
7. Xây Dockerfile multi-stage, dùng package versions/digest có kiểm soát, không để credential trong `ARG`, `ENV`, build context, layer hoặc logs.
8. Kiểm tra image history, filesystem, size, SBOM/CVE và kết quả runtime; phân biệt một image nhỏ với một image an toàn và có thể cập nhật.
9. Thiết kế CI/CD có cache isolation, refresh dependency, vulnerability gates, cleanup có phạm vi và khả năng rebuild/rollback.

## 1. Vì sao quản lý package, cache và file tạm là vấn đề bảo mật?

Một Dockerfile thường cài package để biên dịch, kiểm thử hoặc chạy ứng dụng. Package manager tải index, metadata, archive, dependency và đôi khi tạo cache; compiler/test tools lại tạo object files, logs và temporary directories. Nếu các nội dung này đi vào image, chúng sẽ trở thành một phần của artifact được lưu trong registry và có thể được triển khai lên nhiều node.

Rủi ro không chỉ là image lớn:

- **Attack surface:** runtime image có thể mang theo package manager, shell, compiler, debugger và thư viện không cần cho ứng dụng.
- **CVE và patch burden:** càng nhiều package, càng nhiều thành phần phải theo dõi advisory và cập nhật.
- **Secret leakage:** token, private package credentials, file `.env`, SSH keys hoặc config có thể bị ghi vào layer, history, build logs hay cache.
- **Thông tin nội bộ:** source, test data, repository metadata, file tạm và đường dẫn CI có thể bị đóng gói ngoài ý muốn.
- **Availability:** cache hoặc file log/temp không được giới hạn có thể làm đầy filesystem của builder, writable container layer hoặc node.
- **Supply-chain integrity:** cache dùng chung sai cách có thể tái sử dụng output từ một build không tin cậy; package mirror hoặc dependency bị thay đổi có thể làm artifact không tái lập.
- **Vận hành:** dọn file tạm sai thời điểm có thể xóa nhầm dữ liệu cần để chạy, debug hoặc rollback.

Mục tiêu là **chỉ giữ lại những gì cần cho giai đoạn tiếp theo**. Build cache có thể cần thiết để tăng tốc; runtime image có thể cần một số thư viện và CA bundle; ứng dụng có thể cần `/tmp`. Cần đặt mỗi loại dữ liệu đúng nơi, đúng vòng đời và đúng quyền.

### 1.1. Bốn câu hỏi trước khi thêm một lệnh RUN

1. Lệnh này tạo ra file nào, ở thư mục nào?
2. File nào cần trong stage hiện tại, stage sau và lúc runtime?
3. File nào phải được lưu trong image, file nào có thể là cache hoặc temporary mount?
4. Nếu lệnh thất bại giữa chừng, file/credential nào còn lại trong layer, cache, logs hoặc workspace?

Nếu chưa trả lời được, chưa nên thêm một lệnh cài package/download rộng vào Dockerfile production.

## 2. Image layer: dữ liệu đã ghi không biến mất khi xóa ở layer sau

### 2.1. Image được tạo từ nhiều lớp filesystem

Container image thường gồm:

- **Manifest hoặc image index:** tham chiếu các layer và cấu hình image theo digest.
- **Image config:** thông tin như `USER`, `ENV`, `WORKDIR`, `ENTRYPOINT`, `CMD`, labels và lịch sử build.
- **Filesystem layers:** các thay đổi file/directory được lưu theo thứ tự.

Khi build, một lệnh `RUN` có thể tạo một layer mới. Lệnh tiếp theo không sửa trực tiếp layer cũ; nó tạo thêm thay đổi được áp dụng phía trên. Khi container chạy, runtime trình bày các lớp read-only cùng writable layer theo cơ chế storage driver/snapshotter.

```mermaid
flowchart TD
  A["Layer 1: base OS"]
  B["Layer 2: package index + archive"]
  C["Layer 3: cài ứng dụng"]
  D["Layer 4: xóa index/archive"]
  E["Image filesystem nhìn thấy sau khi ghép layer"]
  A --> B --> C --> D --> E
  B -. "Bytes cũ vẫn ở layer" .-> E
```

Sơ đồ đơn giản hóa cách hợp nhất filesystem. Một số định dạng lưu trữ biểu diễn thao tác xóa bằng **whiteout** hoặc metadata tương đương; file cũ bị che khỏi filesystem view nhưng bytes ở layer trước vẫn tồn tại trong image.

### 2.2. Ví dụ sai: cài và xóa ở hai RUN khác nhau

```dockerfile
# KHÔNG NÊN DÙNG:
FROM debian:bookworm

RUN apt-get update
RUN apt-get install -y --no-install-recommends curl
RUN rm -rf /var/lib/apt/lists/*

CMD ["curl", "--version"]
```

Vấn đề:

- Layer đầu có thể chứa package lists.
- Layer tiếp theo chứa package đã cài và có thể chứa cache/archive.
- Layer cuối tạo thay đổi xóa package lists khỏi filesystem view, nhưng các bytes ở layer trước vẫn nằm trong image.
- Docker có thể cache từng instruction; sửa lệnh cuối không có nghĩa các layer đầu được tạo lại hoặc package metadata được cập nhật.

Nếu `curl` là runtime dependency thật thì cần giữ nó. Nếu chỉ cần để tải artifact trong build, nên đặt nó ở builder stage và không đưa vào final image.

### 2.3. Cách đúng: cài và dọn trong cùng một RUN

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       libsqlite3-0 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/apt/archives/*.deb
```

Trong ví dụ này:

- `apt-get update` làm mới package indexes ngay trước khi cài.
- `apt-get install` cài các package runtime được liệt kê rõ.
- `--no-install-recommends` tránh cài thêm các package gợi ý không cần thiết theo mục tiêu của image.
- Xóa package lists và downloaded `.deb` archives **trong cùng lệnh RUN**, trước khi layer được commit.

Không xóa `/var/lib/dpkg`, package database hoặc các file cần thiết để quản lý trạng thái package. Không xóa thư viện chỉ vì thấy tên file lớn; cần biết dependency của ứng dụng và OS.

### 2.4. Vì sao apt-get update và apt-get install nên ở cùng RUN?

Anti-pattern:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y curl
```

Nếu layer `apt-get update` được cache, lần build sau có thể tái sử dụng package index cũ trong khi lệnh cài package vẫn chạy với metadata không còn phù hợp. Gộp hai lệnh:

```dockerfile
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
```

giúp thay đổi instruction/inputs phù hợp làm mới bước cập nhật và cài package cùng nhau. Tuy nhiên, **cache layer vẫn có thể khiến toàn bộ RUN được reuse** nếu BuildKit xác định input không đổi. Nếu cần refresh base hoặc package state, cần quy trình rebuild phù hợp, ví dụ cập nhật digest/base inputs, policy refresh hoặc lựa chọn cache invalidation có chủ đích.

### 2.5. Xóa file sau khi build không phải công cụ xóa lịch sử layer

| Hành động | Filesystem view cuối | Bytes ở layer cũ |
|---|---|---|
| Tạo `/tmp/token`, sau đó xóa ở RUN khác | Không còn đường dẫn file | Có thể vẫn tồn tại |
| Cài package, xóa cache ở RUN khác | Cache có thể bị che/xóa | Archive/index cũ vẫn có thể tồn tại |
| Cài và dọn trong cùng RUN | Phần đã dọn không được commit ở layer đó | Không có bản lưu riêng trong layer đó, trừ file khác/copy khác |
| Dùng `RUN --mount=type=tmpfs` | File mount tạm không được commit vào layer | Dữ liệu mount hết vòng đời của instruction |
| Dùng `RUN --mount=type=cache` | Cache không được commit như output layer thông thường | Cache vẫn tồn tại trong builder backend và cần quản lý riêng |
| Dùng multi-stage, chỉ copy artifact | Final image không chứa filesystem builder ngoài file đã copy | Builder/cache có thể vẫn được lưu riêng |

**Kết luận:** Muốn giảm bytes và dữ liệu thừa trong image, cần thiết kế ngay tại instruction/stage tạo dữ liệu. Xóa ở layer sau không thể thay cho việc tránh commit file không cần vào layer trước.

## 3. Phân biệt các loại cache và dữ liệu

Không phải mọi thứ có chữ “cache” đều nằm trong image. Phải phân loại trước khi quyết định dọn.

| Loại | Ví dụ | Nằm ở đâu? | Có được phát hành trong final image? |
|---|---|---|---|
| Image layer | Package, app, file cấu hình | OCI image layers | Có, nếu layer thuộc final image |
| Layer/build cache | Kết quả instruction `RUN`, `COPY` | Builder storage hoặc remote cache backend | Không nhất thiết; cache có thể tham chiếu layer trung gian |
| BuildKit cache mount | `/root/.cache/go-build`, npm/pip cache | Builder-managed cache mount | Không commit như layer output bình thường |
| Build context | Source, Dockerfile, file được gửi cho builder | Workspace/builder context | Chỉ những gì được copy/tạo trong image; context vẫn là dữ liệu cần bảo vệ |
| Writable container layer | File app ghi lúc chạy | Storage của container | Không tự thay đổi image gốc; có thể mất khi container bị xóa |
| Named volume/PVC | DB data, persistent uploads | Volume/storage backend | Không phải image layer |
| `tmpfs` | Temporary file trong memory | Memory mount/namespace | Không nằm trong image layer; vòng đời theo mount/container |
| Log backend | stdout/stderr, log driver | Runtime/platform logging | Không mặc định là image layer |
| Registry cache | Remote BuildKit cache manifest/layers | Registry/object store | Có thể chứa intermediate build results; cần phân quyền |

### 3.1. Layer cache khác cache mount

**Layer cache** lưu kết quả của một instruction khi builder có thể tái sử dụng nó. Ví dụ một lệnh `RUN npm ci` có thể tạo filesystem layer chứa `node_modules`; nếu input không đổi, builder có thể reuse layer.

**Cache mount** là thư mục được builder quản lý và gắn vào một instruction. Ví dụ:

```dockerfile
RUN --mount=type=cache,target=/root/.cache/go-build \
    go build -o /out/server ./cmd/server
```

Cache Go compiler được giữ ngoài layer output thông thường của lệnh. Lệnh vẫn tạo `/out/server` trong filesystem stage, còn cache mount có vòng đời và cơ chế dọn riêng của builder.

### 3.2. Cache mount không phải nơi lưu secret

Cache mount có thể tồn tại lâu hơn một lần build và được tái sử dụng. Nếu lệnh build ghi token, credential hoặc private package content vào cache, người có quyền đọc cache/backend có thể truy cập dữ liệu đó. Không đặt secret vào cache mount để “tránh image layer”.

Dùng secret mount cho credential; dùng cache mount cho dữ liệu có thể tái tạo, có kiểm soát quyền và không chứa thông tin nhạy cảm.

### 3.3. Writable layer của container không phải persistent storage

Khi app ghi `/tmp/output`, log file hoặc cache vào writable container layer:

- Dữ liệu có thể tồn tại trong suốt vòng đời container.
- Xóa và tạo container mới thường làm mất dữ liệu ở writable layer cũ.
- Layer writable có thể làm tăng dung lượng node và gây disk pressure.
- Nếu dữ liệu phải tồn tại sau restart/reschedule, cần volume/PVC hoặc storage bên ngoài.

Đừng ghi dữ liệu nghiệp vụ quan trọng vào writable container layer và giả định nó sẽ được backup.

### 3.4. tmpfs và volume có vòng đời khác nhau

- `tmpfs` thường dùng bộ nhớ, phù hợp file tạm ngắn hạn; dữ liệu không được xem là persistent.
- `emptyDir` của Kubernetes tồn tại theo vòng đời Pod; có thể là disk-backed hoặc memory-backed, tùy cấu hình.
- PVC/volume ngoài có thể tồn tại sau khi Pod bị xóa, tùy reclaim policy/storage class.
- Named volume Docker được quản lý riêng khỏi image và container writable layer.

Chọn theo nhu cầu **tạm thời, tồn tại theo Pod hay tồn tại độc lập với Pod**; không dùng cache để thay storage có backup.

## 4. Quản lý APT, APK, DNF và package manager hệ điều hành

### 4.1. Debian/Ubuntu: APT

Pattern phổ biến cho package runtime:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       tzdata \
       libpq5 \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/apt/archives/*.deb
```

Giải thích:

- Chỉ giữ `ca-certificates`, `tzdata`, `libpq5` nếu ứng dụng thực sự cần.
- `--no-install-recommends` hạn chế package gợi ý.
- Dọn index và archive trong cùng RUN.
- Không xóa các file thư viện runtime hoặc package database cần thiết.

Nếu app cần build PostgreSQL extension, compiler và `libpq-dev` có thể chỉ cần ở builder; final có thể chỉ cần `libpq5`, tùy binary và ABI.

### 4.2. Alpine: APK

Với Alpine, có thể dùng `apk add --no-cache`:

```dockerfile
FROM alpine:3.21

RUN apk add --no-cache \
    ca-certificates \
    tzdata \
    libpq
```

`--no-cache` giúp không lưu local APK index/cache theo cách thông thường của `apk add`. Tag `alpine:3.21` chỉ là ví dụ; chọn version được hỗ trợ, pin digest và có lịch cập nhật.

Không nhầm package build và runtime. `build-base`, `gcc`, `musl-dev`, headers có thể chỉ cần trong builder:

```dockerfile
FROM alpine:3.21 AS build
RUN apk add --no-cache build-base openssl-dev
# Compile application...

FROM alpine:3.21 AS runtime
RUN apk add --no-cache ca-certificates libssl3
# Copy executable and required runtime files...
```

Tên package thực tế phụ thuộc Alpine release/repository; phải xác minh ABI và shared libraries. Không copy binary glibc vào Alpine/musl rồi cho rằng `apk add` vài gói là đủ.

### 4.3. Fedora/RHEL-like: DNF

Ví dụ pattern:

```dockerfile
FROM fedora:REVIEWED_VERSION

RUN dnf install -y \
      ca-certificates \
      tzdata \
    && dnf clean all \
    && rm -rf /var/cache/dnf
```

`REVIEWED_VERSION` là placeholder, không phải tag chạy được. Package names, cache layout và lệnh clean có thể khác theo distro/version. Cần theo tài liệu của base image và repository được duyệt.

### 4.4. Package database cần được giữ đúng

Không xóa bừa:

- `/var/lib/dpkg` hoặc trạng thái package cần thiết của Debian.
- APK database nếu runtime hoặc công cụ quản lý package cần nó.
- RPM database trong `/var/lib/rpm`.
- Thư viện shared runtime hoặc symlink mà ứng dụng cần.

Mục tiêu là dọn **downloaded archives, transient indexes và cache không cần**, không phá package database hoặc filesystem của distro.

### 4.5. Version pinning và security updates

Pin version có thể giúp build tái lập hơn, nhưng package version cũ có thể giữ CVE. Không pin rồi quên cập nhật.

| Chiến lược | Lợi ích | Trách nhiệm |
|---|---|---|
| Pin base digest | Xác định chính xác base artifact | Theo dõi advisory và chủ động cập nhật digest |
| Pin package version | Kiểm soát version package trong build | Cập nhật version khi có patch, không giữ version vulnerable |
| Dùng distro security repository | Có thể nhận backported security fixes | Đối chiếu advisory và version của distro |
| Dùng tag trôi | Có thể nhận thay đổi mới hơn khi rebuild | Build không tái lập nếu không ghi digest/inputs |
| Rebuild định kỳ | Làm mới dependency/base khi cần | Test, scan, ký và rollout lại |

**Digest pinning và cập nhật bảo mật bổ sung cho nhau.** Pin để biết chính xác đang dùng gì; refresh để không mắc kẹt với artifact cũ.

## 5. Quản lý cache của package manager ngôn ngữ

Package manager ngôn ngữ cũng tạo cache, metadata, archive, compiled artifacts và có thể lưu credential. Dọn chúng cần theo đúng semantics của công cụ.

### 5.1. Python và pip

Một builder có thể cài dependencies vào virtual environment:

```dockerfile
FROM python:3.13-slim-bookworm AS build
WORKDIR /app
COPY requirements.txt .
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir \
       --requirement requirements.txt

FROM python:3.13-slim-bookworm AS runtime
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY app/ ./app/
ENV PATH="/opt/venv/bin:$PATH"
USER 65532:65532
CMD ["python", "-m", "app.main"]
```

Lưu ý:

- `--no-cache-dir` tránh pip giữ HTTP/wheel cache trong filesystem của stage.
- Nếu dùng BuildKit cache mount cho pip, cache tồn tại trong builder backend chứ không ở final layer; phải tách cache theo trust domain.
- Copy virtualenv chỉ an toàn khi builder/runtime tương thích về Python version, ABI, OS/libc, đường dẫn và native libraries.
- `requirements.txt` nên khóa version và integrity theo chính sách; pin version mà không refresh vẫn có thể giữ CVE.
- `~/.config/pip/pip.conf` có thể chứa token; không copy nó sang runtime.

Ví dụ cache mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm AS build
WORKDIR /app
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install \
      --requirement requirements.txt \
      --target /opt/python-deps
```

Cache pip được giữ trong BuildKit cache mount; các package cài vào `/opt/python-deps` vẫn là output của lệnh và có thể được copy sang stage sau. Nếu requirements chứa private package, dùng secret mount riêng cho credential; đừng ghi token vào cache directory hoặc URL trong lockfile.

### 5.2. Node.js và npm

Pattern cho production dependencies:

```dockerfile
FROM node:24-bookworm AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM dependencies AS build
COPY . .
RUN npm run build && npm test

FROM node:24-bookworm-slim AS production-deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev \
    && npm cache clean --force

FROM node:24-bookworm-slim AS runtime
WORKDIR /app
COPY --from=production-deps /app/node_modules ./node_modules
COPY --from=build /app/dist ./dist
COPY --from=build /app/package.json ./package.json
USER node
CMD ["node", "dist/server.js"]
```

Đây là cấu trúc minh họa; đường output, user, runtime và native modules phải khớp ứng dụng thực. Các điểm cần review:

- `npm ci` cài từ lockfile và fail khi package manifest/lockfile không đồng bộ.
- `npm ci --omit=dev` tạo tập dependencies production, không mang toàn bộ dev packages sang runtime.
- `npm cache clean --force` dọn cache trong cùng layer cài production deps; có thể không cần nếu dùng cache mount và cache không nằm trong layer.
- Lifecycle scripts của dependencies có thể thực thi code trong builder. Không cấp signing key/production token cho job xử lý source không tin cậy.
- Native modules cần đúng Node ABI, architecture và libc; build trên glibc rồi copy vào Alpine/musl có thể lỗi.
- Không copy `/root/.npm` hoặc `~/.npmrc` chứa token sang final image.

Cache mount cho npm:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
```

Nếu private registry yêu cầu token, cung cấp qua secret mount hoặc cơ chế identity được duyệt; npm có thể đọc config trong thời gian lệnh chạy, nhưng không được ghi config/token vào cache hay output.

### 5.3. Go module và compiler cache

Go thường có hai nhóm cache riêng:

- Module download cache (ví dụ `/go/pkg/mod`): source module đã tải.
- Build cache (ví dụ `/root/.cache/go-build`): object/compile artifacts.

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.25-bookworm AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    --mount=type=cache,target=/root/.cache/go-build \
    CGO_ENABLED=0 go build -trimpath -o /out/server ./cmd/server
```

Điểm quan trọng:

- `go mod download` và `go build` sử dụng module cache có thể tái sử dụng.
- `/out/server` là artifact cần copy; module/build caches không cần xuất hiện trong final image.
- Quản lý module dependency bằng `go.sum`, review `go.mod`, source proxy và checksum database theo policy.
- Cache build không thay thế việc quét Go module dependencies hoặc theo dõi CVE của Go toolchain.
- Không dùng chung cache có quyền ghi từ untrusted PR sang trusted release nếu chưa có cách cô lập và xác minh.

### 5.4. Maven và Gradle

Maven thường lưu dependency ở `~/.m2/repository`; Gradle lưu ở `~/.gradle/caches`. Có thể dùng BuildKit cache mount:

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:REVIEWED_TAG AS build
WORKDIR /src
COPY pom.xml .
COPY src/ ./src/
RUN --mount=type=cache,target=/root/.m2/repository \
    mvn -B verify
```

Với Gradle:

```dockerfile
# syntax=docker/dockerfile:1
FROM gradle:REVIEWED_TAG AS build
WORKDIR /src
COPY build.gradle settings.gradle ./
COPY src/ ./src/
RUN --mount=type=cache,target=/home/gradle/.gradle/caches \
    gradle --no-daemon build
```

`REVIEWED_TAG` là placeholder, không chạy nguyên trạng. Cần pin toolchain/plugins/dependencies theo dự án, xem Gradle Wrapper/Maven Wrapper và checksum, và bảo đảm cache không được ghi bởi untrusted job rồi dùng cho release trust domain.

### 5.5. Rust và Cargo

Cargo thường lưu:

- Registry/index và crate downloads dưới `$CARGO_HOME/registry`.
- Git dependencies dưới `$CARGO_HOME/git`.
- Build outputs dưới `target/`.

Có thể tách cache:

```dockerfile
# syntax=docker/dockerfile:1
FROM rust:REVIEWED_TAG AS build
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY src/ ./src/
RUN --mount=type=cache,target=/usr/local/cargo/registry \
    --mount=type=cache,target=/usr/local/cargo/git \
    --mount=type=cache,target=/src/target \
    cargo build --release --locked
```

`REVIEWED_TAG` là placeholder. Cargo cache giúp tăng tốc, nhưng dependency Git cần pin revision và nguồn phải được kiểm chứng. `target` chỉ là cache build; binary cuối phải được copy từ đúng target triple và runtime libs cần thiết. Không copy cả `target` vào production nếu chỉ cần một executable.

### 5.6. Quy tắc chung cho package manager

| Công cụ | Cache phổ biến | Cách xử lý thường dùng | Cần chú ý |
|---|---|---|---|
| APT | `/var/lib/apt/lists`, `/var/cache/apt/archives` | Update/install/cleanup cùng RUN; hoặc BuildKit cache mount theo tài liệu | Không xóa dpkg database; pin và refresh |
| APK | `/var/cache/apk` và index | `apk add --no-cache` | Xác minh Alpine release/package/ABI |
| DNF | `/var/cache/dnf` | `dnf clean all` | Cache layout thay đổi theo distro |
| pip | `~/.cache/pip` | `--no-cache-dir` hoặc cache mount | Lock versions/hashes, native wheels, private index token |
| npm | `~/.npm`, `node_modules` | `npm ci`, `--omit=dev`, cache mount/cleanup | Lifecycle scripts, lockfile, native ABI |
| Go | `/go/pkg/mod`, `~/.cache/go-build` | BuildKit cache mount | Module integrity, cache isolation |
| Maven | `~/.m2/repository` | Cache mount | Plugin/dependency versions, repository credentials |
| Gradle | `~/.gradle/caches`, `build/` | Cache mount | Wrapper/plugin/dependency verification |
| Cargo | `~/.cargo/registry`, `~/.cargo/git`, `target/` | Cache mount | `Cargo.lock`, Git revisions, target triple |

Không có một lệnh cleanup chung cho mọi package manager. Đọc tài liệu đúng tool/version, rồi kiểm tra filesystem layer và cache backend riêng.

## 6. BuildKit cache mounts: tăng tốc mà không đưa cache vào layer

### 6.1. Cú pháp và vòng đời

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/my-tool \
    my-tool build --output /out/app
```

BuildKit gắn một cache directory vào target trong thời gian chạy instruction. Nội dung cache mount không được commit như filesystem output thông thường của layer. File output ghi ở vị trí khác trong stage (ví dụ `/out/app`) vẫn thuộc layer và có thể được copy sang final.

Thuộc tính thường gặp:

- `target`: đường dẫn trong stage nơi cache được mount.
- `id`: định danh cache; có thể dùng để phân tách cache theo dự án/tool/trust domain.
- `sharing`: chính sách chia sẻ như `shared`, `private`, `locked` theo hỗ trợ của builder.
- `mode`, `uid`, `gid`: một số tùy chọn kiểm soát quyền/cache directory theo Dockerfile frontend.

Kiểm tra tài liệu BuildKit/Dockerfile frontend của phiên bản đang chạy; không giả định mọi builder legacy hỗ trợ cùng cú pháp.

### 6.2. Ví dụ cache mount cho APT

Với BuildKit và APT, pattern thường dùng có `sharing=locked` vì APT cần tránh nhiều tiến trình cùng ghi database/cache:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates \
       curl
```

Ở đây, cache mount cho index/archive được giữ trong builder cache backend, không commit vào image layer như thư mục bình thường. Không nhất thiết xóa chúng bằng `rm -rf` trong instruction này vì đó là nội dung mount được quản lý riêng; cần theo pattern của BuildKit và APT tương ứng.

**Điều kiện:** `apt-get` có thể cần quyền root trong builder stage để cài package. Điều đó không có nghĩa runtime container phải chạy root. Final stage nên dùng `USER` không đặc quyền nếu ứng dụng hỗ trợ.

### 6.3. ID để tách cache

Ví dụ:

```dockerfile
RUN --mount=type=cache,id=team-a-go-mod,target=/go/pkg/mod \
    --mount=type=cache,id=team-a-go-build,target=/root/.cache/go-build \
    go build -o /out/server ./cmd/server
```

ID có thể giúp phân tách cache logic giữa các dự án, toolchain hoặc trust domain. Tuy nhiên, tên ID **không phải cơ chế authorization**; quyền đọc/ghi thật sự phụ thuộc builder/backend/CI access controls. Không dùng cache ID dễ đoán như một cách thay thế phân quyền.

### 6.4. sharing có các chế độ nào?

Tùy builder/frontend hỗ trợ:

- `shared`: nhiều build có thể dùng chung cache đồng thời; phù hợp tool cache có cơ chế concurrency an toàn.
- `private`: tạo cache riêng khi có build cạnh tranh; chi phí dung lượng cao hơn nhưng giảm va chạm.
- `locked`: một build chờ build khác nhả cache; phù hợp cache/tool cần truy cập độc quyền như ví dụ APT.

Chọn theo semantics của công cụ. Nếu không chắc, ưu tiên tài liệu vendor và test concurrency trong CI. `sharing=locked` không tự chống cache poisoning từ một build có quyền ghi hợp lệ.

### 6.5. Cache mount có thể bị stale hoặc poison

Cache là dữ liệu có thể tái sử dụng, không phải nguồn chân lý. Rủi ro:

- Artifact cũ/stale khiến kết quả test/build khác với kỳ vọng.
- Một job untrusted ghi nội dung vào cache mà job trusted dùng lại.
- Package manager giữ metadata hoặc archive từ mirror bị compromise.
- Cache có dữ liệu private, license-restricted hoặc credential.
- Cache dùng chung nhiều toolchain/architecture làm sai assumptions.

Biện pháp:

1. Dùng lockfile/checksum và xác minh integrity của dependency.
2. Tách cache theo project, branch/trust tier, toolchain và architecture khi cần.
3. Giới hạn ai có quyền ghi remote cache; không cho PR bên ngoài ghi cache release.
4. Có chính sách retention, eviction và quy trình xóa cache khi nghi compromise.
5. Lưu provenance và build evidence; không chỉ tin cache hit.
6. Có thể rebuild sạch trong môi trường kiểm soát để điều tra, nhưng không coi `--no-cache` là biện pháp duy nhất.

### 6.6. Cache mount không tự giảm mọi dung lượng build

Cache mount không tạo layer output chứa cache, nhưng:

- Cache vẫn chiếm dung lượng trên builder.
- Cache remote vẫn truyền/lưu trên registry hoặc object store theo cấu hình.
- Các output từ tool có thể ghi ra target khác và trở thành layer.
- Layer cache của instruction vẫn tồn tại độc lập với cache mount.

Đo cả **image size**, **builder disk usage**, **remote cache size**, **build time** và **retention**. Không chỉ nhìn `docker image ls`.

## 7. Quản lý file tạm và artifact trung gian

### 7.1. Nhận diện dữ liệu tạm

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Package downloads | .deb, .rpm, .apk, wheel, npm tarball | Dọn trong cùng RUN hoặc dùng cache mount |
| Package indexes | APT lists, APK indexes, repository metadata | Dọn theo package manager; giữ database cần thiết |
| Compiler output | .o, .a, generated code, target/, build/ | Multi-stage; chỉ copy artifact cần |
| Test artifacts | Coverage, JUnit XML, test binaries | Lưu ở CI artifact store theo retention |
| Downloaded source | .tar.gz, source checkout, Git metadata | Giữ trong builder; verify checksum/signature |
| Temporary files | /tmp, /var/tmp | Dọn trong build hoặc mount tạm lúc runtime |
| Logs | Build logs, app logs, debug logs | CI log system hoặc stdout/stderr |
| PID/socket files | /run/*.pid, Unix sockets | Tạo lúc runtime với owner/mode đúng |
| Credentials | .npmrc, .netrc, SSH key, token file | Secret mount/identity; không copy vào layer |
| App cache | /root/.cache, framework cache | Chỉ giữ nếu cần; cấp quyền và quota |

### 7.2. Tải, xác minh, cài và xóa trong cùng một stage

Ví dụ với artifact public có checksum từ một kênh tin cậy:

```dockerfile
FROM debian:bookworm-slim AS fetch
WORKDIR /tmp/download
ARG TOOL_VERSION
ARG TOOL_SHA256
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl
RUN curl --fail --location --show-error "https://downloads.example.invalid/tool-$TOOL_VERSION.tar.gz" -o /tmp/tool.tar.gz
RUN echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c -
RUN mkdir -p /out && tar -xzf /tmp/tool.tar.gz -C /out && rm -rf /tmp/download /tmp/tool.tar.gz /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
```

Đây là **mẫu cấu trúc để thảo luận, chưa tối ưu layer**: các lệnh RUN riêng vẫn tạo layer riêng. Hãy gộp việc cài package, tải, xác minh, giải nén và dọn file tạm vào **một RUN duy nhất** nếu tất cả cùng thuộc một thao tác logic:

```dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl \
    && curl --fail --location --show-error "https://downloads.example.invalid/tool-$TOOL_VERSION.tar.gz" -o /tmp/tool.tar.gz \
    && echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c - \
    && mkdir -p /out && tar -xzf /tmp/tool.tar.gz -C /out \
    && rm -rf /tmp/download /tmp/tool.tar.gz /var/lib/apt/lists/* /var/cache/apt/archives/*.deb
```

Domain .invalid, version và checksum phải được thay bằng nguồn thực đã duyệt. ARG chỉ dùng cho version/checksum công khai, **không dùng ARG cho secret**. Chỉ xác minh checksum nếu checksum đến từ nguồn tin cậy độc lập với file tải; nếu attacker thay được cả archive lẫn checksum, phép kiểm tra không chứng minh nguồn gốc.

### 7.3. Dữ liệu tạm có thể ghi ra layer nếu không chú ý

Ví dụ không tối ưu:

```dockerfile
RUN curl -o /tmp/source.tar.gz https://example.invalid/source.tar.gz
RUN tar -xzf /tmp/source.tar.gz -C /opt/app
RUN rm -rf /tmp/source.tar.gz
```

File tạm được ghi ở layer đầu; lệnh xóa ở layer sau không xóa bytes của layer cũ. Có thể gộp các thao tác tải/giải nén/xóa trong cùng RUN, hoặc thực hiện ở builder stage rồi chỉ copy artifact sang final. Nếu file chứa credential, **không đưa vào layer rồi xóa**; dùng secret mount và tránh để script ghi lại nội dung secret.

### 7.4. RUN mount dạng tmpfs

BuildKit có thể cung cấp mount tạm trong khi instruction chạy:

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim AS build
RUN --mount=type=tmpfs,target=/tmp generate-artifact --output /out/app
```

File ghi trong mount /tmp không được commit như file output thông thường của layer. File ghi ở /out/app vẫn là output của stage. Tmpfs bị giới hạn bởi tài nguyên builder và biến mất khi instruction kết thúc. Nếu tool cần file tạm ở instruction khác, file sẽ không còn. Tmpfs cũng không bảo vệ secret nếu tool in nó ra logs hoặc copy sang output.

### 7.5. /tmp và /var/tmp trong container runtime

Với runtime read-only, chỉ cấp tmpfs/volume tại đường dẫn app thật sự cần; giới hạn dung lượng, permission và mount options. Chạy bằng UID/GID ứng dụng cần ghi, không đổi sang root chỉ để tạo file. Không lưu dữ liệu cần tồn tại sau khi container/Pod bị thay vào tmpfs.

Ví dụ Docker, với image đã kiểm tra:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,nosuid,nodev,noexec,size=32m,mode=1777 --cap-drop=ALL --security-opt=no-new-privileges IMAGE_APPROVED
```

IMAGE_APPROVED là placeholder. mode=1777 là permission kiểu thư mục tạm dùng chung; chỉ dùng nếu app/OS cần semantics này. noexec có thể làm hỏng ứng dụng tạo/chạy executable trong /tmp; đánh giá theo threat model và chức năng.

### 7.6. Kubernetes emptyDir cho dữ liệu tạm

Fragment minh họa:

```yaml
spec:
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 64Mi
  containers:
    - name: api
      volumeMounts:
        - name: tmp
          mountPath: /tmp
```

Đoạn này phải ghép vào Pod spec hiện có; không tạo duplicate container. emptyDir mặc định thường nằm trên backing storage của node; medium: Memory dùng tmpfs và được tính vào memory accounting theo cách Kubernetes quản lý. sizeLimit và memory limit phải phối hợp để tránh node/Pod memory pressure.

emptyDir tồn tại theo vòng đời Pod. Nếu Pod bị xóa và tạo lại, dữ liệu cũ không được xem là persistent. Không dùng nó làm nơi lưu DB state, upload quan trọng hoặc dữ liệu cần backup.

### 7.7. Logs, PID files và sockets

- Ứng dụng container nên ghi log ra stdout/stderr để runtime/platform thu thập; không build log file lịch sử vào image.
- PID file và Unix socket thường được tạo lúc chạy trong directory có owner/mode đúng; không nên tồn tại như file stale từ builder.
- Nếu app ghi socket vào /run, có thể cần writable volume/tmpfs cho riêng đường dẫn đó.
- Không để log chứa access token, password, private key, session cookie hoặc dữ liệu cá nhân không cần thiết.
- Log rotation/retention là trách nhiệm của runtime/logging platform; đừng dựa vào việc xóa log trong Dockerfile để giới hạn log production.

## 8. Secrets và dữ liệu nhạy cảm trong layer/cache

### 8.1. Các anti-pattern phổ biến

```dockerfile
# KHÔNG DÙNG:
ARG NPM_TOKEN
ENV API_TOKEN=example-token
COPY .npmrc /root/.npmrc
RUN echo "$API_TOKEN" > /tmp/token
RUN rm -f /tmp/token /root/.npmrc
```

Rủi ro:

- ARG/ENV có thể lộ qua image config/history, build metadata hoặc tooling.
- File được COPY vào layer có thể còn trong layer dù bị xóa sau.
- RUN echo có thể ghi secret vào logs/cache.
- .npmrc hoặc .netrc có thể bị copy sang final nếu COPY --from quá rộng.
- BuildKit remote cache hoặc builder storage có thể giữ intermediate data.

### 8.2. Dùng BuildKit secret mount

Ví dụ cấu trúc:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:24-bookworm AS dependencies
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required=true npm ci
```

CI cung cấp secret từ kho credential được duyệt. Mẫu lệnh minh họa:

```bash
# Chỉ dùng khi file cấu hình private registry tồn tại ở đường dẫn an toàn.
# docker build --secret id=npmrc,src=/secure/path/npmrc --target runtime -t app:reviewed .
```

Secret mount:

- Được gắn trong thời gian instruction chạy và không tự động commit thành image layer.
- Không bảo vệ khỏi code/script đang chạy trong instruction đọc rồi ghi lại secret.
- Không ngăn secret xuất hiện trong logs, error messages, generated config hoặc cache do script tự tạo.
- Phải dùng credential scope hẹp, TTL ngắn và không cấp cho PR untrusted.

### 8.3. Build-time secret khác runtime secret

| Loại | Nhu cầu | Cách cấp |
|---|---|---|
| Token tải private package | Trong một lệnh build cụ thể | BuildKit secret mount/identity ngắn hạn |
| SSH deploy key để clone source | Trong một bước fetch | SSH forwarding và known_hosts được xác minh |
| Registry push credential | Chỉ ở release job | CI identity/credential store; không cấp cho PR build |
| Database password của app | Khi workload chạy | Secret manager/workload identity/Secret volume |
| Signing key | Ký artifact | KMS/HSM hoặc signing service; không đưa vào builder tùy tiện |
| Public CA certificate | Xác minh TLS | Trust store/config được quản lý, không phải private key |

Không copy database secret hoặc registry token vào image để giảm số bước deploy. Runtime secret cần rotate mà không phải rebuild image.

### 8.4. Nếu nghi secret đã vào layer/cache

1. Xác định loại secret, scope và nơi đã sử dụng.
2. Thu hồi/rotate credential theo quy trình; không chờ xác minh mọi bản sao mới xử lý nếu credential có thể bị lộ.
3. Kiểm tra final image, intermediate layers, registry cache, local builder cache, CI logs và artifacts theo quyền.
4. Xóa/expire dữ liệu đã lộ theo retention policy và kiểm tra ai đã truy cập.
5. Sửa Dockerfile/build script, secret mounts, .dockerignore, cache permissions và CI isolation.
6. Rebuild artifact sạch, scan, ký digest mới và triển khai.
7. Ghi nhận incident evidence và xác minh không còn token cũ có hiệu lực.

Xóa tag image hoặc xóa file trong layer cuối **không thu hồi** credential đã lộ. Việc cleanup cache phải theo phạm vi/owner, không dùng lệnh prune rộng trên builder đang phục vụ dự án khác.

## 9. Remote cache và cache poisoning trong CI

### 9.1. Remote cache là một artifact có quyền truy cập riêng

BuildKit có thể export/import cache tới registry hoặc backend từ xa. Điều này giúp nhiều runner tái sử dụng kết quả, nhưng remote cache có thể chứa intermediate layers và dữ liệu không xuất hiện trong final image.

Rủi ro:

- Người có quyền đọc cache có thể xem nội dung intermediate đã được lưu.
- Người có quyền ghi cache có thể ảnh hưởng dữ liệu mà build khác tái sử dụng, tùy cache key, trust policy và cách builder xác minh.
- PR untrusted có thể làm cache chứa output từ source không tin cậy.
- Cache dùng chung giữa dev/test/release có thể tạo đường truyền dữ liệu vượt trust boundary.
- Cache retention quá dài có thể giữ artifact/metadata đã hết nhu cầu.

### 9.2. Tách cache theo trust domain

| Nhóm build | Quyền cache đề xuất | Ví dụ |
|---|---|---|
| PR từ fork/untrusted | Cache riêng theo job hoặc read-only cache đã được duyệt; không ghi cache release | Không có quyền write cache production |
| Trusted branch CI | Cache namespace theo project/trust tier | Có quyền write cache CI của dự án |
| Release/signing | Cache được kiểm soát và provenance rõ | Không dùng cache writeable bởi PR |
| Build chứa proprietary source | Backend private, access/retention giới hạn | Không export cache ra registry công khai |

Tên cache ID không đủ để cô lập. Phải cấu hình quyền registry/object store, builder instance, runner identity và policy read/write.

### 9.3. Ví dụ cache exporter/importer

Các lệnh sau chỉ minh họa mô hình, cần thay registry và tag bằng nơi được phê duyệt:

```bash
# Build trusted branch và export cache vào namespace CI riêng.
docker buildx build \
  --cache-to type=registry,ref=registry.example.invalid/team/app:buildcache,mode=min \
  --cache-from type=registry,ref=registry.example.invalid/team/app:buildcache \
  --target runtime \
  --tag registry.example.invalid/team/app:reviewed \
  .
```

`registry.example.invalid` là placeholder. Không chạy lệnh này trước khi xác nhận registry, quyền push/pull, retention, image target và policy. `mode=min`/`mode=max` có ý nghĩa về mức cache export; `max` có thể đưa thêm intermediate results tùy builder, do đó cần review dữ liệu trước khi dùng.

### 9.4. Không dùng --no-cache làm cách xử lý duy nhất

Build không cache có thể hữu ích để tái hiện một lỗi hoặc loại trừ một cache hit cụ thể. Nhưng:

- Nếu base tag không pin digest, build vẫn có thể tải base khác.
- Nếu package version không lock, dependency vẫn có thể thay đổi.
- Nếu source/mirror bị compromise, build sạch vẫn lấy nội dung độc hại.
- Nếu CI runner có quyền quá rộng, `--no-cache` không giảm quyền của runner.
- Build sạch tốn thời gian và network; cần có lý do, không phải nút sửa mọi lỗi.

Biện pháp chính là lock inputs, verify integrity, partition cache, giới hạn quyền và lưu provenance.

### 9.5. Quy trình khi nghi cache poisoning

1. Dừng việc promote artifact từ pipeline/cache namespace bị nghi ngờ.
2. Giữ log/audit và xác định runner, job, branch, cache reference, digest liên quan.
3. Cô lập quyền write của identity có thể bị chiếm.
4. Xóa/rotate cache trong namespace bị ảnh hưởng theo hướng dẫn backend; không prune builder dùng chung ngoài phạm vi.
5. Rebuild từ inputs đã xác minh trong runner sạch, cache trống hoặc cache trusted đã kiểm chứng.
6. Chạy test, scan, SBOM, ký artifact mới và kiểm tra deployed digest.
7. Rà soát credential và dữ liệu proprietary có thể đã được cache lưu lại.

## 10. Kiểm tra image và layer sau khi build

### 10.1. Kiểm tra cấu hình và kích thước image

Trong VM lab có image đã build:

```bash
docker image ls
docker image inspect app:reviewed
docker image inspect app:reviewed --format '{{.Size}}'
docker history --no-trunc app:reviewed
```

Các lệnh này giúp quan sát:

- Tổng kích thước image theo metadata Docker.
- Các layer/instruction được thể hiện trong history.
- Một số metadata như User, Env, Entrypoint, WorkingDir và labels.

**Giới hạn:** `docker history` không phải công cụ chứng minh image không có secret; output có thể không hiển thị toàn bộ nội dung layer, cache mount hoặc dữ liệu từng xuất hiện trong build logs. `docker image ls` không phản ánh builder cache, writable container layers, volume hoặc remote cache.

### 10.2. Kiểm tra layer content

Để điều tra sâu hơn, có thể dùng công cụ phân tích image theo OCI format (ví dụ công cụ được tổ chức phê duyệt) để:

1. Liệt kê layer và digest.
2. Xem file path và metadata trong từng layer.
3. Phát hiện file bị xóa ở layer sau nhưng vẫn tồn tại trong layer trước.
4. Kiểm tra file secret/key/config, package archive, cache, test output và source không nên phát hành.
5. Liên kết nội dung với image digest và build provenance.

Chỉ kiểm tra filesystem view cuối là chưa đủ để tìm file đã bị whiteout. Khi kiểm tra dữ liệu nhạy cảm, cần scan **các layer có thể truy cập**, không chỉ chạy `find` trong một container đang chạy.

### 10.3. Kiểm tra image history không thay secret scanning

Ví dụ:

```dockerfile
FROM debian:bookworm-slim
COPY token.txt /tmp/token.txt
RUN rm -f /tmp/token.txt
```

Container cuối có thể không nhìn thấy `/tmp/token.txt`, nhưng layer `COPY` trước đó vẫn có thể giữ bytes. Scanner chuyên phân tích image layers có thể phát hiện nội dung mà `docker exec`/filesystem view không còn hiển thị.

Nếu token thật đã vào image, cần **rotate/thu hồi** trước, sau đó xử lý registry/cache/log theo incident process. Xóa tag hoặc build image mới không thu hồi token cũ.

### 10.4. So sánh image size đúng cách

Khi đo hiệu quả cleanup, ghi lại:

| Chỉ số | Cách hiểu |
|---|---|
| Compressed bytes | Dữ liệu truyền qua registry/network theo manifest/layer compression |
| Uncompressed layer size | Kích thước dữ liệu layer sau giải nén |
| Shared layers | Layer dùng chung giữa image có thể không phải tải lại |
| Builder cache size | Dung lượng builder lưu để tái sử dụng |
| Remote cache size | Dữ liệu cache ở registry/object store |
| Writable container layer | Dữ liệu phát sinh khi app chạy |
| Volume/PVC usage | Dữ liệu persistent ngoài image |
| Pull time/cold start | Tác động thực tế tới thời gian triển khai |

Một image có thể nhỏ hơn nhưng build cache vẫn tăng, hoặc layer dùng chung làm giảm lượng bytes cần tải. Hãy đo cả image, cache và runtime storage.

### 10.5. Công cụ phân tích và giới hạn

Các công cụ như Docker Buildx/BuildKit, dive, Syft, Trivy hoặc công cụ tương đương có thể hỗ trợ xem layer, SBOM và vulnerability findings. Chọn công cụ được tổ chức duyệt và kiểm tra version, database freshness, phạm vi local/remote image.

- Công cụ xem layer giúp tìm file thừa nhưng không tự chứng minh nguồn gốc package.
- SBOM giúp inventory component nhưng có thể không nhận diện đầy đủ dữ liệu nhúng trong binary.
- Vulnerability scanner phụ thuộc database/advisory, package mapping và khả năng nhận diện.
- Secret scanner có thể phát hiện token pattern nhưng không thay việc quản lý secret/rotate.
- Không có findings không đồng nghĩa không có vulnerability; cần đánh giá coverage.

## 11. Lab: so sánh layer cleanup với BuildKit cache mount

### 11.1. Mục tiêu và điều kiện

Lab này dùng package public và một file output không nhạy cảm. Thực hiện trong VM/container build environment được cấp, không dùng credential thật và không đẩy image lên production registry.

Người học tạo ba Dockerfile thử nghiệm:

- **Bản A:** package lists được tạo trong một RUN và xóa ở RUN sau; quan sát layer.
- **Bản B:** update/install/cleanup trong cùng RUN; quan sát filesystem/layer.
- **Bản C:** dùng BuildKit cache mount cho package metadata; quan sát cache builder khác với final image.

Mục tiêu là chứng minh cơ chế layer/cache; không cần khai thác, xóa dữ liệu host hoặc làm đầy disk.

### 11.2. Bản A — anti-pattern có chủ đích

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y --no-install-recommends ca-certificates
RUN rm -rf /var/lib/apt/lists/*
CMD ["sh", "-c", "test -r /etc/ssl/certs/ca-certificates.crt"]
```

Đây là image lab để quan sát, không phải mẫu production. Ba lệnh RUN tạo ba thay đổi riêng. Dù package lists không còn trong filesystem view cuối, layer trước có thể còn dữ liệu.

### 11.3. Bản B — cài và dọn trong cùng RUN

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /var/cache/apt/archives/*.deb
CMD ["sh", "-c", "test -r /etc/ssl/certs/ca-certificates.crt"]
```

Trong bản B, package lists/archive đã dọn trước khi layer được commit. Certificate file được giữ vì đó là runtime data cần cho TLS client.

### 11.4. Bản C — BuildKit cache mount

```dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates
CMD ["sh", "-c", "test -r /etc/ssl/certs/ca-certificates.crt"]
```

Bản C yêu cầu builder hỗ trợ BuildKit/Dockerfile frontend tương ứng. Package lists và archives được đặt ở cache mounts, không được commit như filesystem output bình thường. Cache vẫn chiếm dung lượng trong builder backend và phải có retention/access policy.

### 11.5. Build và quan sát

Trong thư mục lab có từng Dockerfile, có thể build:

```bash
docker build -f Dockerfile.a -t layer-lab:a .
docker build -f Dockerfile.b -t layer-lab:b .
docker build -f Dockerfile.c -t layer-lab:c .

docker history --no-trunc layer-lab:a
docker history --no-trunc layer-lab:b
docker history --no-trunc layer-lab:c

docker image inspect layer-lab:a --format '{{.Size}}'
docker image inspect layer-lab:b --format '{{.Size}}'
docker image inspect layer-lab:c --format '{{.Size}}'
```

Tên Dockerfile và build context là do người học tạo trong VM lab. Nếu không có BuildKit, bỏ bản C và ghi rõ blocker môi trường; không bật tính năng hoặc nâng quyền host trái policy.

### 11.6. Câu hỏi quan sát

1. Layer history của A có bao nhiêu RUN instructions?
2. Vì sao rm -rf ở layer cuối không xóa bytes trong layer trước?
3. B có giữ file CA cần thiết không?
4. C đặt package metadata/cache ở đâu?
5. C có làm builder disk usage bằng 0 không?
6. Kích thước image có tương quan tuyệt đối với CVE không?
7. Nếu A/B/C dùng cùng tag base, khi base tag thay đổi thì rebuild có thể tạo kết quả khác không?

**Kết quả cần giải thích:** B giảm dữ liệu thừa được commit so với A; C tách cache khỏi image layer nhưng cache vẫn tồn tại trong builder. So sánh size có thể thay đổi theo base, compression, cache và builder version; không cần ép kết quả phải có một số MB cố định.

### 11.7. Dọn lab đúng phạm vi

```bash
docker image rm layer-lab:a layer-lab:b layer-lab:c
```

Lệnh chỉ xóa các image tag lab đã tạo nếu không còn container dùng chúng. Không chạy `docker system prune -a --volumes`, không xóa named volumes hoặc builder cache dùng chung. Nếu muốn dọn BuildKit cache, chỉ làm trên builder lab riêng sau khi xác nhận owner và phạm vi.

## 12. Package update, pinning và vòng đời bảo mật

### 12.1. Cài package ít nhưng phải cập nhật

Một runtime image chỉ cài vài package vẫn cần patch. Quản lý tốt gồm:

- Chọn base image từ nhà phát hành có quy trình security updates.
- Pin digest/version để biết chính xác artifact được build.
- Theo dõi security advisory và fixed package versions của đúng distro.
- Rebuild định kỳ hoặc khi có CVE phù hợp.
- Quét lại final image sau rebuild và kiểm tra chức năng.
- Không để một image nhỏ nhưng cũ nhiều tháng chỉ vì ít package.

### 12.2. Pin version có thể làm cache ổn định, nhưng không đảm bảo an toàn

| Cách làm | Kết quả | Cần thêm |
|---|---|---|
| `apt-get install package` không pin | Có thể nhận package khác khi repository thay đổi | Ghi build inputs, repository state và update policy |
| Cài exact version | Tái lập hơn nếu version còn repository | Theo dõi CVE, update pin khi có patch |
| Pin base digest | Xác định base chính xác | Chủ động refresh digest |
| `npm ci` với lockfile | Dùng dependency graph được khóa | Verify integrity, audit dependencies, rebuild |
| `pip install` không lock | Dependency có thể thay đổi | Lock version/hashes và nguồn |
| `go mod download` với go.sum | Có checksum module theo Go module system | Theo dõi advisory và toolchain |

Không dùng package version pinning như lý do bỏ qua CVE scanning. Nếu package version bị xóa khỏi repository hoặc không còn support, cần migration có kế hoạch.

### 12.3. Distro backport và version hiển thị

Debian/Ubuntu và các distro khác có thể backport security fixes vào package version có upstream version thấp hơn. Vì vậy:

- Không kết luận vulnerable chỉ bằng so sánh số version upstream.
- Đọc distro security tracker/advisory và package release cụ thể.
- Dùng scanner có mapping phù hợp distro; kiểm tra DB freshness.
- Nếu scanner chưa hiểu backport, ghi evidence/exception có owner và hạn review.
- Không tự suppress finding hàng loạt chỉ vì “distro thường backport”.

### 12.4. Base refresh và rebuild định kỳ

Một quy trình tham chiếu:

1. Theo dõi advisory của base OS, package manager, language runtime và builder.
2. Tạo change đề xuất base digest/package version mới.
3. Build lại từ source/lockfiles đã xác minh.
4. Chạy tests, SBOM, scan và secret scan.
5. So sánh image digest, layer changes và runtime behavior.
6. Ký artifact mới và rollout canary.
7. Xác minh deployment đang dùng digest mới, không còn Pod dùng digest cũ ngoài kế hoạch.

Không dùng tag trôi trong production mà không lưu digest thực tế. Cũng không pin digest mãi mãi và quên quy trình refresh.

## 13. CI/CD: quản lý cache, artifact và quyền phát hành

### 13.1. Luồng kiểm soát đề xuất

```mermaid
flowchart TD
  SRC["Source review + lockfile + base digest"]
  RUN["Ephemeral / isolated build runner"]
  BUILD["Build stages + test gates"]
  FINAL["Final image by digest"]
  SBOM["SBOM + CVE + secret/layer scan"]
  SIGN["Sign + provenance"]
  REG["Trusted registry"]
  DEPLOY["Admission + canary"]
  MON["Runtime monitoring + rescan"]
  SRC --> RUN --> BUILD --> FINAL --> SBOM --> SIGN --> REG --> DEPLOY --> MON
```

Sơ đồ là luồng kiểm soát tham chiếu; một số bước có thể chạy song song. Điều bắt buộc là mọi evidence phải liên kết với **cùng source commit, build inputs và final digest**.

### 13.2. Phân tách quyền theo trust domain

| Thành phần | Quyền cần có | Không nên có |
|---|---|---|
| PR build từ fork | Build/test trong runner cô lập, đọc dependency public hoặc credential scope hẹp đã duyệt | Signing key, production registry push, cloud-admin token |
| Trusted branch build | Build artifact đã review, cache namespace riêng | Quyền truy cập secrets không liên quan |
| Release job | Promote final digest, sign/attest theo identity được phép | Chạy source PR tùy ý với signing identity |
| Registry | Push/pull theo repo/path, audit và retention | Anonymous write hoặc dùng chung token toàn tổ chức |
| Deployment controller | Pull digest đã xác minh, admission policy | Tin tag có tên production mà không kiểm tra nguồn |
| Builder/cache backend | Lưu cache theo owner/trust domain | Public read/write đối với intermediate chứa source nội bộ |

Dockerfile multi-stage không thay thế CI isolation. Lệnh RUN trong builder thực thi code từ source và dependencies; nếu code không tin cậy có thể truy cập environment, network, filesystem và credential mà runner cung cấp.

### 13.3. Các gates cần có

| Gate | Kiểm tra | Điều kiện chặn/review |
|---|---|---|
| Build context | File list, .dockerignore, secret scan | Có private key/token hoặc file ngoài scope |
| Package install | Lockfile, repository, checksum, version | Dependency không xác minh được hoặc nguồn không duyệt |
| Cache | Namespace, write access, retention | PR untrusted ghi cache release |
| Layer hygiene | Package indexes, archives, compiler/cache không cần | File thừa/secret trong layer |
| Runtime contents | Chỉ có app và dependency cần | Toolchain/dev packages ngoài mục đích |
| Image security | SBOM, CVE, configuration scan | Finding vượt policy hoặc coverage gap nghiêm trọng |
| Runtime policy | USER, capabilities, seccomp, read-only filesystem | Chạy root/privileged hoặc writable paths quá rộng |
| Artifact identity | Digest, signature, provenance | Signer/attestation không hợp lệ |
| Deploy | Admission, imageID, canary, SLO | Chạy sai digest hoặc regression |
| Lifecycle | Re-scan, rebuild, patch | Artifact stale/vulnerable chưa xử lý |

### 13.4. Chỉ phát hành final image

Đặt tên stage dễ nhận biết:

```dockerfile
FROM golang:1.25-bookworm AS build
# compiler, source, cache...

FROM build AS test
# unit/integration tests...

FROM scratch AS runtime
COPY --from=test /out/server /server
USER 65532:65532
ENTRYPOINT ["/server"]
```

CI cần build đúng target runtime và gắn test evidence. Không tag stage build/test thành production. Cũng cần xem builder graph: stage test phải là dependency của runtime target hoặc được chạy như gate riêng fail-closed.

### 13.5. Cache trong pipeline không phải artifact release

- Layer cache, cache mounts và remote cache phục vụ tăng tốc build.
- Final image digest là artifact được kiểm tra/ký/phát hành.
- SBOM, scan result và provenance phải liên kết với final digest.
- Cache không được promote như ứng dụng runtime.
- Cache có thể chứa intermediate source/build data; retention và quyền truy cập cần chính sách riêng.

Nếu cần export remote cache, dùng namespace riêng và quyền tối thiểu. Không cấp quyền ghi cache trusted release cho pipeline PR không tin cậy.

### 13.6. Rebuild sạch để điều tra có kiểm soát

Khi nghi cache sai hoặc dependency không tái lập:

1. Ghi nhận digest, source commit, builder version, cache reference và build args công khai.
2. Tạo một build trong runner sạch/namespace riêng.
3. Giữ lockfiles, base digests và nguồn package đã xác minh.
4. So sánh artifact digest và SBOM.
5. Nếu khác, xác định input nào thay đổi; không mặc định cache là nguyên nhân.
6. Chỉ xóa cache trong builder/namespace thuộc phạm vi điều tra sau khi giữ evidence cần thiết.

`--no-cache` có thể giúp chẩn đoán nhưng không làm dependency tự đáng tin, không thu hồi secret và không thay runner isolation.

## 14. Runtime: package/cache và dữ liệu tạm khi container chạy

### 14.1. Không cài package khi container khởi động

Anti-pattern:

```dockerfile
FROM debian:bookworm
CMD ["sh", "-c", "apt-get update && apt-get install -y curl && ./server"]
```

Vấn đề:

- Runtime cần network/repository để khởi động; lỗi mirror có thể làm service không start.
- Container thường cần root để cài package; điều này mở rộng quyền.
- Artifact thay đổi sau build/scan/sign, phá tính bất biến và provenance.
- Mỗi replica có thể cài package khác thời điểm, khó tái lập.
- Cache/metadata mới được tạo lúc chạy và có thể làm đầy writable layer.

Hãy cài dependency trong build stage, scan/ký final image, rồi deploy digest bất biến. Khi cần patch, tạo image mới.

### 14.2. Phân biệt image layer với runtime writable layer

Khi container chạy, runtime thường kết hợp các image layers read-only với writable layer của container. App ghi file vào root filesystem sẽ tạo dữ liệu runtime riêng; dữ liệu này không thay đổi image gốc.

Điều đó có nghĩa:

- Image size không phản ánh toàn bộ disk usage sau nhiều ngày chạy.
- File tạm/cache/log ghi vào writable layer có thể tăng dung lượng node.
- Xóa container có thể làm mất writable-layer data.
- Volume có vòng đời độc lập hơn và có thể persist.
- Dữ liệu runtime cần quota, retention, backup và monitoring riêng.

### 14.3. Docker read-only root filesystem

Ví dụ cho app đã được kiểm thử và chỉ cần /tmp:

```bash
docker run --rm --read-only --tmpfs /tmp:rw,nosuid,nodev,size=32m --cap-drop=ALL --security-opt=no-new-privileges --pids-limit=64 --memory=128m IMAGE_APPROVED
```

`IMAGE_APPROVED` là placeholder. Lệnh minh họa các lớp giới hạn, không bảo đảm mọi app có thể chạy với /tmp duy nhất. Nếu ứng dụng cần cache khác, hãy khai báo một volume/tmpfs cụ thể, owner/mode và quota; không bật writable root filesystem toàn bộ để né lỗi.

### 14.4. Kubernetes volume cho dữ liệu tạm

Fragment minh họa:

```yaml
spec:
  volumes:
    - name: app-tmp
      emptyDir:
        sizeLimit: 64Mi
  containers:
    - name: api
      volumeMounts:
        - name: app-tmp
          mountPath: /tmp
```

Nếu cần memory-backed tmpfs, có thể đặt `medium: Memory`, nhưng phải tính vào memory usage và limits. Với dữ liệu cần tồn tại sau khi Pod thay thế, dùng PVC hoặc storage phù hợp, có backup và access policy.

### 14.5. Cache của ứng dụng khi chạy

Không phải cache nào cũng nên tắt:

| Cache runtime | Có thể cần? | Kiểm soát |
|---|---|---|
| Python bytecode/cache | Tùy app và performance | Đặt path, owner, size/retention; có thể tắt ghi bytecode |
| Node runtime/framework cache | Tùy framework | Dùng volume/tmpfs riêng, tránh ghi vào rootfs |
| Java temp/class cache | Tùy JVM/app | Cấu hình temp directory, memory/disk limits |
| Go build cache | Thường không cần trong runtime | Không mang compiler/build cache vào runtime image |
| Application response cache | Có thể cần cho hiệu năng | TTL, eviction, dữ liệu nhạy cảm và quota |
| DNS cache | Tùy runtime/network | TTL và behavior resolver, không lưu secret |

Cache runtime cần được xem là dữ liệu có thể tái tạo, không phải nguồn dữ liệu chính. Không ghi password/token vào cache và không mount toàn bộ home của host để app tìm cache.

### 14.6. Log và temporary storage

Ưu tiên stdout/stderr và log collector thay vì file log tồn tại trong container. Nếu app bắt buộc ghi file:

- Đặt directory rõ ràng và mount riêng.
- Giới hạn dung lượng và retention.
- Xoay vòng log ở đúng lớp vận hành.
- Không ghi secret/PII không cần thiết.
- Theo dõi disk pressure và inode exhaustion.

Đối với upload hoặc dữ liệu nghiệp vụ, dùng object storage/PVC theo yêu cầu durability; không coi /tmp, emptyDir hoặc writable container layer là persistent storage.

## 15. Troubleshooting: lỗi package, layer, cache và temporary storage

### 15.1. Ma trận lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| Image vẫn lớn dù đã xóa cache | File được tạo ở layer trước rồi xóa ở layer sau | Xem history và layer content; gộp cài/dọn trong cùng RUN |
| APT báo package index lỗi/stale | Update và install tách layer, cache reuse hoặc repository thay đổi | Gộp apt-get update/install; kiểm tra base digest và repository |
| APT bị lock khi build song song | Nhiều instruction dùng chung cache directory | Với BuildKit cache mount, cân nhắc sharing=locked theo tài liệu |
| APK không tìm thấy package | Repository/tag sai hoặc package đổi theo release | Kiểm tra Alpine version và repository được duyệt |
| DNF image vẫn lớn | Cache metadata/archive còn ở layer | Dùng dnf clean all và xóa cache trong cùng RUN |
| pip cài chậm hoặc image phình | Cache wheel/http nằm trong layer hoặc dependency tải lặp | --no-cache-dir hoặc BuildKit cache mount |
| npm ci fail do lockfile | package.json và package-lock không đồng bộ | Cập nhật lockfile trong source review; không đổi sang npm install tùy tiện |
| Native module không load | Builder/runtime khác ABI, libc, architecture | Kiểm tra ELF/shared libs và build target |
| Go build chậm | Module/build cache không được tái sử dụng | Dùng cache mounts riêng cho module/build cache |
| Cache không cập nhật | Cache key/input không đổi hoặc cache backend stale | Kiểm tra build inputs, cache ref, policy invalidation |
| Secret xuất hiện trong image scan | ARG/ENV/COPY/RUN đã ghi credential | Rotate secret, kiểm tra mọi layer/cache/log và sửa build |
| Final image sạch nhưng cache chứa file nhạy cảm | Intermediate build/cache backend lưu file | Kiểm tra cache export/retention/access riêng |
| BuildKit báo unsupported mount | Builder/frontend cũ hoặc không dùng BuildKit | Xác minh builder version và syntax directive |
| App báo no space left | Writable layer, tmpfs, volume hoặc node disk đầy | Xem node/container storage, quotas, inode và log retention |
| App không ghi được /tmp | Rootfs read-only, mount thiếu hoặc UID/GID sai | Kiểm tra volume mount, owner/mode và runtime security context |
| Pod bị Evicted | Node ephemeral storage hoặc memory pressure | Xem events, ephemeral-storage requests/limits, emptyDir size |
| Dữ liệu mất sau Pod restart | Lưu trong writable layer/emptyDir | Dùng PVC/object storage nếu cần persistence |
| Cache poison nghi ngờ | Untrusted job ghi cache trusted dùng lại | Cô lập cache namespace/identity, rebuild sạch và audit |
| Rebuild ra digest khác | Base tag, package repo, timestamps, toolchain hoặc inputs thay đổi | So provenance, lockfiles, base digests và generated artifacts |

### 15.2. Quy trình chẩn đoán theo lớp

```mermaid
flowchart TD
  A["Image/build có vấn đề"]
  B{"Vấn đề xuất hiện ở build?"}
  C["Kiểm tra RUN order, cache key, package source, BuildKit"]
  D{"File có trong final image?"}
  E["Kiểm tra layer, COPY, whiteout, build context"]
  F{"Vấn đề chỉ khi container chạy?"}
  G["Kiểm tra writable layer, tmpfs, volume, UID/GID, quota"]
  H["Kiểm tra remote cache, CI identity, provenance, logs"]
  A --> B
  B -->|"Có"| C
  B -->|"Không"| D
  D -->|"Có"| E
  D -->|"Không"| F
  F -->|"Có"| G
  F -->|"Không"| H
```

Đây là cách phân loại ban đầu; một sự cố có thể đi qua nhiều lớp. Ví dụ package cache có thể xuất hiện trong layer, remote cache và runtime writable layer ở các thời điểm khác nhau.

### 15.3. Bằng chứng nên thu thập

| Bằng chứng | Nội dung |
|---|---|
| Source/build identity | Commit, Dockerfile revision, builder version, target |
| Base/dependency inputs | Digest, package versions, lockfiles, repository |
| Layer information | Image digest, history, layer list, file inventory |
| Cache information | Cache IDs/refs, backend, sharing mode, owner/retention |
| Secret handling | Loại credential, mount scope, log/cache exposure review; không ghi giá trị secret |
| Runtime storage | Writable layer, tmpfs/volume, size, owner/mode |
| Node health | Disk/inode pressure, memory pressure, eviction events |
| Security evidence | SBOM, scanner DB timestamp, CVE triage, signature/provenance |

Không đính kèm token/password hoặc toàn bộ environment vào báo cáo sự cố. Che dữ liệu nhạy cảm và lưu evidence theo quyền truy cập phù hợp.

## 16. Tình huống thực tế và cách xử lý

### Tình huống A — Xóa APT lists nhưng image không nhỏ đi

Dockerfile có một RUN cài package và một RUN khác xóa /var/lib/apt/lists. docker image ls gần như không thay đổi.

**Nguyên nhân:** thao tác xóa ở layer sau che file khỏi filesystem view nhưng không xóa bytes đã ghi ở layer trước.

**Khắc phục:** gộp apt-get update, apt-get install, xóa lists/archive trong cùng RUN; kiểm tra layer history và build lại. Nếu package chỉ cần lúc build, chuyển sang builder stage.

### Tình huống B — Tắt cache làm build nhanh hơn ở lần sau?

Một nhóm dùng --no-cache vì nghĩ cache luôn không an toàn. Mỗi build phải tải lại compiler dependencies, thời gian tăng mạnh và registry bị tải nhiều.

**Phân tích:** Cache có giá trị nếu input/identity được kiểm soát. Vấn đề nằm ở quyền ghi/đọc, integrity và trust boundary, không phải bản thân cache.

**Khắc phục:** dùng lockfiles/checksum, cache namespace riêng theo trust tier, giới hạn write access và retention. Chỉ rebuild sạch khi điều tra hoặc theo policy.

### Tình huống C — Cache mount chứa credential

Một script tải private package và ghi file cấu hình/token vào thư mục cache của npm. Final image không chứa token nhưng remote cache vẫn giữ dữ liệu.

**Phân tích:** Cache mount không commit vào final layer, nhưng cache backend tồn tại độc lập và có thể được nhiều build/identity đọc.

**Khắc phục:** rotate token, audit cache/log access, chuyển credential sang secret mount, sửa script không ghi token vào cache và tách cache namespace.

### Tình huống D — PR untrusted ghi remote cache dùng chung

Pipeline cho PR fork quyền export cache vào cùng registry reference với trusted release. Sau đó release build import cache đó.

**Rủi ro:** cache poisoning hoặc reuse output từ một trust domain không phù hợp.

**Khắc phục:** PR không có quyền ghi cache release; tách registry/cache namespace, runner identity và policy. Rebuild release từ inputs đã xác minh, audit cache history và kiểm tra artifact digest.

### Tình huống E — App bị disk pressure sau nhiều ngày chạy

Image đã được cleanup tốt, nhưng app ghi file upload và debug logs vào writable container layer. Node disk tăng liên tục.

**Nguyên nhân:** cleanup image không kiểm soát dữ liệu runtime. Writable layer tăng theo vòng đời container.

**Khắc phục:** chuyển logs sang stdout/log platform, uploads sang object storage/PVC, temp data sang emptyDir có sizeLimit và thêm metrics/alerts cho ephemeral storage.

### Tình huống F — Pod mất file cache sau khi restart

App lưu kết quả xử lý cần thiết trong /tmp, nhưng Pod bị thay thế và dữ liệu mất.

**Nguyên nhân:** /tmp/emptyDir là dữ liệu tạm theo vòng đời container/Pod, không phải persistent store.

**Khắc phục:** xác định dữ liệu có thể tái tạo hay là dữ liệu nghiệp vụ. Nếu cần durability, dùng PVC/object storage/database có backup; không cố biến cache thành nguồn dữ liệu chính.

### Tình huống G — APT build fail khi hai build chạy đồng thời

Nhiều BuildKit jobs cùng dùng một APT cache mount và một job gặp lỗi lock/metadata.

**Nguyên nhân:** APT cần điều phối truy cập cache/database; chia sẻ đồng thời không phù hợp với semantics của package manager.

**Khắc phục:** dùng cache mount sharing=locked theo tài liệu BuildKit/APT hoặc tách cache ID/runner. Test concurrency và không xóa lock file thủ công để ép build.

### Tình huống H — Image nhỏ nhưng CVE vẫn xuất hiện

Team đã loại package manager và cache, scanner báo ít findings hơn nhưng CVE trong thư viện ứng dụng vẫn tồn tại.

**Nguyên nhân:** cleanup giảm file thừa, không vá dependency đang được sử dụng. Static-linked libraries cũng có thể nằm trong binary.

**Khắc phục:** sinh SBOM từ dependency graph, scan final image bằng công cụ phù hợp, cập nhật package/library, rebuild và kiểm thử. Không dùng size/findings count làm KPI duy nhất.

### Tình huống I — Secret đã bị xóa khỏi layer cuối

Token từng được COPY vào builder rồi xóa trước final. Secret scanner final image không phát hiện.

**Nguyên nhân:** scanner chỉ xem final filesystem hoặc không kiểm tra intermediate layers/cache/logs.

**Khắc phục:** rotate token, kiểm tra toàn bộ layer/cache/logs/registry theo quyền, loại secret khỏi build context, dùng secret mount và xác minh bằng scanner phân tích layers.

### Tình huống J — Cache mount không làm image nhỏ hơn

BuildKit cache mount cho pip/npm được bật nhưng final image vẫn lớn.

**Nguyên nhân:** cache mount chỉ tách cache directory; package đã cài vào target hoặc node_modules vẫn là output của stage. Nếu final copy toàn bộ dependency/build directory, dung lượng vẫn tăng.

**Khắc phục:** phân loại runtime/dev dependencies, dùng production-only install hoặc multi-stage, chỉ copy artifact cần và kiểm tra final layer content.

### Tình huống K — DNF clean all ở RUN sau

Một image Fedora cài package, sau đó mới clean cache. Kích thước image vẫn lớn.

**Nguyên nhân:** cleanup được commit thành layer mới, không xóa archive/metadata khỏi layer cài trước.

**Khắc phục:** đặt dnf install, dnf clean all và cleanup cần thiết trong cùng RUN; kiểm tra cache path đúng với Fedora/RHEL release.

### Tình huống L — Build cache bị xóa nhầm trên builder dùng chung

Một người chạy prune toàn bộ cache để giải phóng disk, làm nhiều team mất cache và build chậm; một số job đang cần evidence điều tra.

**Nguyên nhân:** cleanup không có scope/owner và không giữ retention/evidence.

**Khắc phục:** xác định builder/namespace, owner, retention và cache reference trước khi xóa. Dùng builder lab riêng cho cleanup thử nghiệm; giữ evidence incident theo policy.

## 17. Bài tập và tự đánh giá

### Bài tập 1 — Giải thích layer và whiteout

Cho Dockerfile:

```dockerfile
FROM debian:bookworm-slim
RUN apt-get update
RUN apt-get install -y curl
RUN rm -rf /var/lib/apt/lists/*
```

Trả lời:

1. Mỗi RUN tạo ra thay đổi layer như thế nào?
2. Vì sao xóa lists ở RUN cuối không xóa bytes ở layer trước?
3. Có thể xác minh điều này bằng những loại công cụ nào?
4. Viết lại Dockerfile để cài và dọn trong cùng một RUN.
5. Nếu curl chỉ dùng trong build, hãy đề xuất multi-stage thay thế.

**Gợi ý:** Phân biệt filesystem view cuối với layer contents. Xóa file tạo whiteout/metadata thay đổi, không viết lại layer bất biến trước đó.

### Bài tập 2 — Review package manager

Một Dockerfile:

```dockerfile
FROM debian:bookworm
RUN apt-get update
RUN apt-get install -y gcc make libpq-dev
RUN apt-get clean
RUN rm -rf /var/lib/apt/lists/*
CMD ["./server"]
```

Yêu cầu:

- Chỉ ra các vấn đề về RUN/layer, package build/runtime, version/base và user.
- Đề xuất cách chuyển gcc/make/libpq-dev vào builder.
- Xác định runtime cần thư viện nào (ví dụ libpq runtime) dựa trên binary thật.
- Viết cleanup cùng RUN trong builder.
- Nêu cách pin base digest và refresh khi có CVE.

**Gợi ý:** Không tự đoán mọi binary cần libpq runtime; kiểm tra dynamic linking/ABI và code path của ứng dụng.

### Bài tập 3 — So sánh APT, APK và DNF

Điền cách cleanup/cache phù hợp:

| Distro/package manager | Lệnh cài | Cache/index cần xem | Cleanup trong cùng RUN |
|---|---|---|---|
| Debian/Ubuntu APT | ? | ? | ? |
| Alpine APK | ? | ? | ? |
| Fedora DNF | ? | ? | ? |

Giải thích vì sao không nên xóa package database như /var/lib/dpkg hoặc /var/lib/rpm chỉ để giảm size. Nêu cách xác minh package names theo release.

### Bài tập 4 — Tách cache khỏi final image

Một Go builder tạo:

- Module cache trong /go/pkg/mod.
- Build cache trong /root/.cache/go-build.
- Binary trong /out/server.

Hãy viết Dockerfile có hai BuildKit cache mounts, build binary, sau đó dùng final scratch/distroless stage chỉ copy /out/server. Giải thích dữ liệu nào là cache, dữ liệu nào là artifact.

**Gợi ý:** Cache mount không được commit như output layer bình thường; /out/server vẫn là file output cần copy. Nếu dùng scratch, kiểm tra binary static, CA và runtime data.

### Bài tập 5 — Xử lý secret trong build

Một Dockerfile:

```dockerfile
ARG TOKEN
RUN curl -H "Authorization: Bearer $TOKEN" https://repo.example.invalid/pkg -o /tmp/pkg
RUN rm -f /tmp/pkg
```

Yêu cầu:

1. Xác định các nơi token có thể lộ.
2. Viết lại ý tưởng bằng BuildKit secret mount.
3. Giải thích vì sao secret mount không bảo vệ khỏi script ghi token ra logs/cache.
4. Nêu cách rotate token nếu đã build/push image.
5. Liệt kê cache/log/registry artifacts cần rà soát.

**Gợi ý:** Không chỉ scan final filesystem. Kiểm tra intermediate layers, remote cache và build logs.

### Bài tập 6 — Cache poisoning

Một CI cho PR fork quyền ghi remote cache mà trusted release job import. Hãy vẽ trust boundary, phân loại các identity, đề xuất cache namespace/permission và quy trình điều tra khi phát hiện artifact bất thường.

Nêu rõ:

- Ai có quyền write cache?
- Ai có quyền read cache?
- Cache có chứa proprietary source hoặc credentials không?
- Làm sao xác minh artifact release không dùng output không tin cậy?
- Khi nào cần rebuild sạch và khi nào cần thu hồi credential?

### Bài tập 7 — Quản lý temporary files

Ứng dụng cần:

- /tmp để giải nén file tải lên.
- /var/cache/app để lưu cache response.
- /var/log/app.log để ghi log.
- /data để lưu upload cần tồn tại qua Pod reschedule.

Hãy phân loại từng path: tmpfs, emptyDir, volume/PVC, object storage hoặc stdout/stderr. Đặt quota/retention/permission và giải thích vòng đời của mỗi loại.

**Gợi ý:** /tmp có thể là tmpfs/emptyDir giới hạn; log nên qua logging platform; upload persistent cần storage bền vững; cache phải có eviction.

### Bài tập 8 — Phân tích image history

Một image nhỏ hơn sau khi dọn cache. Hãy lập checklist kiểm tra:

1. Image config/history.
2. Layer contents và whiteouts.
3. Package archive/index.
4. BuildKit cache mounts và remote cache.
5. Build context/secret scan.
6. Runtime writable layer/volume.
7. SBOM/CVE scanner coverage.

Giải thích vì sao image size giảm không chứng minh secret không còn trong cache hoặc mọi CVE đã được vá.

### Bài tập 9 — Dựng lab A/B/C

Thực hiện lab ở mục 11 trong VM được cấp:

- Build ba biến thể A/B/C.
- Ghi image digests, sizes và history.
- Xác minh CA bundle có trong filesystem cuối.
- So sánh layer data với builder cache.
- Ghi lại builder version và kết quả.
- Dọn đúng image lab, không prune cache của team khác.

**Bằng chứng nộp:** Dockerfile A/B/C, lệnh build, kết quả quan sát, giải thích khác biệt layer/cache và giới hạn của phép đo.

### Bài tập 10 — Review một pipeline release

Một pipeline có:

- PR build và release build dùng chung runner/cache.
- Token private registry truyền qua ARG.
- Build stage cài compiler và runtime stage copy toàn bộ /app.
- Cleanup chạy ở RUN cuối.
- Final image được ký nhưng không có SBOM.

Hãy ưu tiên ít nhất sáu thay đổi, phân loại theo source/build, cache/secret, final image, artifact provenance và runtime. Đề xuất gate nào phải fail trước khi phát hành.

### Bài tập 11 — Chẩn đoán disk pressure

Kubernetes node báo DiskPressure. Image đã được tối giản. Hãy liệt kê các nguồn có thể:

- Image layers và image garbage collection.
- Writable container layers.
- emptyDir disk-backed.
- Container logs.
- Build cache nếu node cũng là builder.
- Container runtime snapshots và orphaned resources.

Nêu metrics/events/logs cần kiểm tra, cách xác định owner và cách cleanup có phạm vi. Không xóa volume hoặc builder cache trước khi biết chủ sở hữu.

### Bài tập 12 — Lập chính sách cache

Viết chính sách cho ba trust domains: PR untrusted, main branch trusted và release/signing. Quy định:

- Cache namespace.
- Read/write permissions.
- TTL/retention.
- Cache invalidation/eviction.
- Secret handling.
- Incident response khi cache bị nghi compromise.
- Bằng chứng provenance cần gắn với final digest.

### Bài tập 13 — Pin package version và cập nhật CVE

Một package được pin ở version X để build tái lập. Distro phát hành bản security update nhưng upstream version hiển thị không thay đổi nhiều do backport. Hãy mô tả cách đọc advisory, xác định fixed package release, cập nhật pin và test. Giải thích vì sao không nên chỉ so sánh số version upstream.

### Bài tập 14 — Thiết kế runtime storage

Một API chạy non-root, rootfs read-only, cần cache 20 MiB, temp upload 50 MiB và log tập trung. Hãy thiết kế:

- Volume/tmpfs và mount path.
- UID/GID owner/mode.
- Size limits và memory/ephemeral-storage budgets.
- TTL/eviction cho cache.
- Nơi lưu upload nếu phải tồn tại sau Pod replacement.
- Cách giám sát node disk pressure và cleanup.

### Bài tập 15 — Phản biện các khẳng định

Đánh giá đúng/sai/có điều kiện và giải thích:

1. “Xóa file ở RUN cuối thì bytes ở layer trước cũng biến mất.”
2. “BuildKit cache mount không nằm trong final image nên không cần bảo vệ.”
3. “Image không có package manager thì không có CVE.”
4. “Dùng --no-cache luôn an toàn hơn cache.”
5. “Secret mount đảm bảo script không thể làm lộ secret.”
6. “emptyDir là persistent storage.”
7. “Image nhỏ hơn đồng nghĩa node ít disk pressure hơn.”
8. “Pin digest nghĩa là image luôn được vá.”

**Gợi ý:** Nêu scope, điều kiện và evidence cần có; tránh trả lời tuyệt đối khi hành vi phụ thuộc runtime/backend.

## 18. Checklist review package, cache và temporary files

### 18.1. Package installation

- [ ] Package được liệt kê rõ; không cài nhóm development tools vào runtime nếu không cần.
- [ ] APT update/install cùng RUN và cleanup package lists/archive trong cùng RUN.
- [ ] APK dùng --no-cache khi phù hợp; DNF clean cache đúng cách.
- [ ] Không xóa package database hoặc thư viện runtime cần thiết.
- [ ] Version/base digest được quản lý và có quy trình refresh theo CVE.
- [ ] Distro advisory/backport được xem xét, không chỉ so sánh upstream version.
- [ ] Build dependencies và runtime dependencies được tách bằng multi-stage.

### 18.2. Cache

- [ ] Đã phân biệt layer cache, cache mount, remote cache, writable layer và volume.
- [ ] Cache mount chỉ chứa dữ liệu có thể tái tạo, không chứa secret.
- [ ] Cache IDs/namespace được phân tách theo project/trust domain/toolchain khi cần.
- [ ] Remote cache read/write được giới hạn; PR untrusted không ghi cache release.
- [ ] Retention/eviction và owner của cache được xác định.
- [ ] Cache poisoning có quy trình cô lập, rebuild và audit.
- [ ] Builder disk usage và remote cache size được giám sát riêng khỏi image size.

### 18.3. Temporary files và secrets

- [ ] File tạm không cần thiết được xóa trong cùng RUN hoặc đặt trong tmpfs/cache mount phù hợp.
- [ ] Source/archive/compiler/test output không bị copy rộng vào final image.
- [ ] Không COPY secret rồi xóa ở RUN sau.
- [ ] Không dùng ARG/ENV làm nơi lưu credential.
- [ ] BuildKit secret/SSH mounts được cấp theo scope hẹp; script và logs không ghi lại secret.
- [ ] CI logs/cache/intermediate artifacts có retention và quyền truy cập phù hợp.
- [ ] Logs app đi qua stdout/stderr hoặc logging platform; không lưu file lịch sử trong image.

### 18.4. Runtime storage

- [ ] Root filesystem read-only nếu ứng dụng hỗ trợ.
- [ ] Mỗi writable path có lý do, owner/mode và quota.
- [ ] /tmp, /var/tmp, cache và sockets dùng tmpfs/volume riêng khi cần.
- [ ] emptyDir không được dùng cho dữ liệu cần tồn tại sau Pod replacement.
- [ ] Upload/DB state dùng PVC/object storage và backup theo yêu cầu.
- [ ] Ephemeral storage, inode, memory và node pressure có metrics/alerts.

### 18.5. Supply chain và vận hành

- [ ] SBOM của final image và build dependencies được tạo.
- [ ] Scanner coverage đối với static binaries/language dependencies được đánh giá.
- [ ] Image layers được scan secrets/file thừa, không chỉ filesystem cuối.
- [ ] Final digest được ký/attest và registry/deployment xác minh theo policy.
- [ ] Builder/toolchain được vá độc lập với runtime image.
- [ ] Có quy trình rebuild khi base/package có CVE mới.
- [ ] Canary, rollback theo digest và runtime verification được chuẩn bị.

## 19. Câu hỏi thường gặp

**1. Vì sao xóa cache ở RUN cuối không làm image nhỏ?**  
Vì lệnh xóa tạo một layer mới che file cũ trong filesystem view; bytes đã ghi ở layer trước vẫn có thể nằm trong image. Hãy cài và dọn trong cùng RUN hoặc dùng cache mount phù hợp.

**2. Có phải lúc nào cũng nên dùng BuildKit cache mount?**  
Không. Dùng khi tool có cache có thể tái tạo và builder/backend được quản lý. Nếu cache chứa secret hoặc được chia sẻ giữa trust domains không phù hợp, rủi ro có thể lớn hơn lợi ích.

**3. Cache mount có được lưu trong final image không?**  
Nội dung mount không được commit như filesystem output bình thường của instruction. Nhưng cache vẫn tồn tại trong builder backend/remote cache và cần retention, permission, audit riêng.

**4. Có nên xóa toàn bộ package manager database để giảm size?**  
Không. Chỉ dọn archive/index/cache không cần; giữ package database, thư viện và metadata mà runtime/công cụ cần.

**5. Dùng --no-cache có giải quyết cache poisoning không?**  
Không hoàn toàn. Nó có thể bỏ qua cache hit cho một build, nhưng không khắc phục dependency source bị compromise, runner quyền rộng, secret leak hoặc remote cache access sai.

**6. Có nên dùng một cache chung cho mọi pipeline?**  
Không nên nếu pipeline có trust levels khác nhau. Tách cache namespace/identity và giới hạn quyền write; tên cache ID một mình không phải authorization.

**7. File trong /tmp có tự biến mất khi container dừng không?**  
Không nhất thiết. Nếu /tmp nằm trên writable container layer, dữ liệu tồn tại trong vòng đời container. Nếu mount tmpfs, dữ liệu có vòng đời theo mount; nếu dùng volume, lifecycle theo volume.

**8. emptyDir có giữ dữ liệu sau khi Pod bị xóa không?**  
Không. emptyDir gắn với vòng đời Pod. Nếu cần dữ liệu bền vững, dùng PVC hoặc storage bên ngoài phù hợp.

**9. BuildKit secret mount có an toàn tuyệt đối?**  
Không. Nó tránh tự động commit secret thành layer, nhưng code trong RUN có thể đọc rồi in/copy secret vào logs, output hoặc cache. Cần tin cậy script và giới hạn identity.

**10. Image nhỏ hơn có luôn an toàn hơn?**  
Không. Size không cho biết scanner coverage, embedded libraries, host CVE, secret exposure hoặc runtime privileges. Cần đánh giá artifact, cache, host và deployment policy.

**11. Có cần scan builder image nếu final image không chứa compiler?**  
Có. Builder có thể ảnh hưởng tính toàn vẹn artifact hoặc chứa công cụ vulnerable; quản lý builder là một phạm vi rủi ro riêng.

**12. Vì sao package version pinning vẫn cần cập nhật?**  
Pin giúp tái lập và biết version cụ thể, nhưng có thể giữ CVE. Cần theo dõi advisory, nâng pin, rebuild, test và phát hành digest mới.

## 20. Tài liệu tham khảo

- [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/): cách viết Dockerfile, package installation và giảm layer không cần.
- [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): tách builder và runtime, chỉ copy artifact cần thiết.
- [Docker — BuildKit overview](https://docs.docker.com/build/buildkit/): kiến trúc builder và cache.
- [Docker — Cache optimization](https://docs.docker.com/build/cache/optimize/): thứ tự instruction, cache mounts và tối ưu build.
- [Docker — Cache backends](https://docs.docker.com/build/cache/backends/): export/import remote cache và các backend.
- [Docker — Build secrets](https://docs.docker.com/build/building/secrets/): secret mounts và SSH mounts.
- [Dockerfile reference](https://docs.docker.com/reference/dockerfile/): RUN mounts, COPY, ARG, ENV, USER và syntax.
- [Docker — Storage drivers](https://docs.docker.com/engine/storage/drivers/): cơ chế lưu trữ container/image layers.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, config, layers và whiteout semantics.
- [Debian — apt-get manual](https://manpages.debian.org/apt-get): quản lý package/index và tùy chọn APT.
- [Alpine Linux — apk tools](https://wiki.alpinelinux.org/wiki/Alpine_Package_Keeper): package manager và cache behavior.
- [DNF documentation](https://dnf.readthedocs.io/): quản lý package và metadata/cache.
- [pip user guide](https://pip.pypa.io/en/stable/user_guide/): dependency installation và cache.
- [npm documentation](https://docs.npmjs.com/): lockfiles, npm ci và cache.
- [Go Modules Reference](https://go.dev/ref/mod): module download, checksum và dependency management.
- [Kubernetes — Volumes](https://kubernetes.io/docs/concepts/storage/volumes/): emptyDir, PVC và vòng đời volume.
- [Kubernetes — Resource Management](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): resource requests/limits và ephemeral storage.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): non-root, read-only filesystem và capabilities.
- [SPDX Specifications](https://spdx.dev/specifications/): định dạng SBOM.
- [CycloneDX](https://cyclonedx.org/): SBOM và thông tin supply chain.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): rủi ro và kiểm soát container image, runtime, registry và host.

Khi áp dụng, ưu tiên tài liệu tương ứng với version Docker/BuildKit, package manager, distro, kernel và Kubernetes đang dùng. Tên cache path, package name, storage backend và tính năng có thể khác giữa các phiên bản; không chạy nguyên một ví dụ placeholder trong production.

## Tổng kết

Quản lý package, cache và dữ liệu tạm là một phần của thiết kế bảo mật Dockerfile. **Layer đã commit là bất biến**: xóa file ở layer sau không thu hồi bytes đã ghi ở layer trước. Vì vậy, cài và dọn package/cache trong cùng RUN, tách build artifacts bằng multi-stage, dùng cache mounts cho dữ liệu có thể tái tạo và kiểm soát remote cache theo trust domain.

**Cache không phải secret store và cũng không phải persistent database.** Build context, intermediate layers, cache mounts, remote cache, writable container layer, tmpfs và volume có vòng đời/quyền truy cập khác nhau. Đặt dữ liệu đúng chỗ, giới hạn dung lượng/retention, không đưa credential vào ARG/ENV/layers/logs và có quy trình rotate nếu lộ.

Cuối cùng, một image gọn chỉ là một phần của hệ thống. Cần giữ builder và runtime được vá, SBOM/CVE scanning có coverage, artifact digest/provenance được kiểm chứng, runtime non-root/read-only khi phù hợp, volumes có quota và CI/CD có cache isolation. Kết quả mong muốn là **image có thể tái lập, cập nhật, kiểm tra và vận hành an toàn**, không phải chỉ image nhỏ nhất.
