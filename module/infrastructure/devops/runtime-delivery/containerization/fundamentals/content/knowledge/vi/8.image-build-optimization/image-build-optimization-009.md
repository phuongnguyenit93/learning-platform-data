# Dùng cache mount cho trình quản lý gói hoặc công cụ biên dịch

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi build image, trình quản lý gói và công cụ biên dịch thường tải dependency hoặc tạo artifact trung gian. Nếu các dữ liệu này phải tải lại sau mỗi lần build, thời gian build có thể tăng đáng kể.

BuildKit cung cấp **cache mount** thông qua `RUN --mount=type=cache`. Cache mount cho phép một bước build dùng lại dữ liệu như package download, dependency repository, compiler cache hoặc object file giữa nhiều lần chạy. Dữ liệu cache được lưu ở builder và không trở thành nội dung của image layer chỉ vì được ghi vào mount đó. Nhờ vậy, bước `RUN` vẫn có thể chạy lại khi source code thay đổi nhưng không nhất thiết phải tải lại toàn bộ dependency.

## 1. Phân biệt layer cache và cache mount

Docker build có nhiều cơ chế cache với mục đích khác nhau. Hai cơ chế thường bị nhầm là **layer/build cache** và **cache mount**.

- **Layer cache** cho phép builder bỏ qua một bước build nếu chỉ thị và các đầu vào liên quan không thay đổi. Ví dụ, nếu `package-lock.json` không đổi, builder có thể tái sử dụng kết quả bước `RUN npm ci`.
- **Cache mount** cung cấp một thư mục cache có thể dùng lại khi bước `RUN` thực sự phải chạy lại. Ví dụ, khi source code thay đổi, bước build chạy lại nhưng npm vẫn có thể dùng các package đã tải trong cache.

```mermaid
flowchart TD
    A[Dockerfile và build context] --> B{Đầu vào bước RUN có thay đổi?}
    B -->|Không| C[Layer cache hit: bỏ qua RUN]
    B -->|Có| D[Chạy lại RUN]
    D --> E[Cache mount được gắn vào target]
    E --> F[Package manager đọc cache cũ]
    F --> G[Chỉ tải hoặc biên dịch phần còn thiếu]
    G --> H[Image layer ghi kết quả ngoài cache mount]
```

Ví dụ: nếu Dockerfile sao chép toàn bộ source trước khi cài dependency, một thay đổi nhỏ trong source có thể làm bước cài dependency mất layer cache. Sắp xếp `COPY` file khai báo dependency trước giúp giữ layer cache khi manifest không đổi. Cache mount bổ sung khả năng tái sử dụng package đã tải khi bước cài đặt vẫn phải thực thi.

| Tiêu chí | Layer cache | Cache mount |
| --- | --- | --- |
| Cách hoạt động | Tái sử dụng kết quả của một bước build | Giữ dữ liệu trong thư mục cache để bước build dùng lại |
| Khi được dùng | Khi builder xác định bước có thể được cache | Khi `RUN` thực thi và mount cache được gắn |
| Dữ liệu lưu ở đâu | Build cache của builder | Cache storage do BuildKit quản lý |
| Có đi vào image không? | Kết quả bước được cache có thể là layer image | Nội dung ghi trong cache mount không được commit như nội dung của layer đó |
| Ví dụ | Bỏ qua `npm ci` khi lockfile và đầu vào không đổi | Dùng lại package tarball khi `npm ci` phải chạy lại |

Hai cơ chế bổ sung cho nhau. Dockerfile tốt thường tối ưu thứ tự layer cache và dùng cache mount cho những dữ liệu trung gian có thể tái tạo.

## 2. Cú pháp `RUN --mount=type=cache`

Cache mount được khai báo ngay trong chỉ thị `RUN`:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip install -r requirements.txt
```

Các thuộc tính thường dùng:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `type=cache` | Chọn loại mount là cache do BuildKit quản lý |
| `target` | Đường dẫn bên trong môi trường thực thi `RUN` nơi cache được gắn |
| `id` | Định danh cache; nếu không khai báo, mặc định thường dựa trên target |
| `sharing` | Quy định cách nhiều build cùng dùng cache: `shared`, `private` hoặc `locked` |
| `uid`, `gid` | UID và GID sở hữu thư mục cache khi được tạo |
| `mode` | Quyền truy cập của thư mục cache khi được tạo |

Ví dụ khai báo id và chế độ chia sẻ:

```dockerfile
RUN --mount=type=cache,id=pip-wheel-cache,target=/root/.cache/pip,sharing=locked \
    python -m pip install -r requirements.txt
```

`target` phải là đường dẫn mà công cụ thực sự sử dụng. Nếu mount cache vào `/root/.cache/pip` nhưng pip đang dùng một cache directory khác, cache mount sẽ không mang lại hiệu quả như mong muốn. Có thể cấu hình công cụ bằng biến môi trường hoặc tham số dòng lệnh để hai đường dẫn khớp nhau.

### Chọn `id` cho cache

`id` cho phép tách cache theo dự án, công cụ, phiên bản hoặc kiến trúc. Ví dụ:

```dockerfile
RUN --mount=type=cache,id=orders-api-npm,target=/root/.npm \
    npm ci
```

Một cache dùng chung có thể tiết kiệm dung lượng nếu nhiều build thực sự tương thích. Tuy nhiên, tách cache theo toolchain hoặc nền tảng có thể tránh xung đột giữa các phiên bản compiler, định dạng cache hoặc kiến trúc CPU. Khi thiết kế id, hãy chọn quy ước dễ hiểu và tránh tạo quá nhiều cache không cần thiết.

### Chọn `sharing`

BuildKit hỗ trợ ba chế độ chia sẻ chính:

- `shared`: nhiều build có thể cùng sử dụng một cache. Đây là giá trị mặc định.
- `private`: nếu có nhiều build đồng thời, mỗi build có thể nhận một cache riêng thay vì cùng ghi vào một cache đang được dùng.
- `locked`: build khác phải chờ cho tới khi cache được giải phóng. Hữu ích với công cụ không an toàn khi nhiều tiến trình cùng thao tác trên một cache.

Ví dụ, cache APT thường dùng `sharing=locked` vì thao tác package database và cache của APT cần tránh nhiều tiến trình cập nhật đồng thời. Với npm hoặc pip, chế độ chia sẻ phù hợp phụ thuộc hành vi công cụ và cách builder tổ chức các build đồng thời.

### Quyền sở hữu cache

Cache mount được tạo với quyền mặc định phù hợp cho user root trong nhiều ví dụ. Nếu bước `RUN` chạy bằng user không đặc quyền, có thể chỉ định `uid`, `gid` và `mode` để user đó đọc/ghi được cache:

```dockerfile
RUN --mount=type=cache,target=/home/app/.cache/pip,uid=10001,gid=10001,mode=0755 \
    python -m pip install -r requirements.txt
```

Đường dẫn và quyền phải phù hợp với user thực tế của bước build. Không nên chuyển toàn bộ thao tác build sang root chỉ để giải quyết một cache directory sai quyền.

## 3. Cache mount không phải dữ liệu đầu ra của image

Cache mount chỉ tồn tại trong thời gian thực thi bước `RUN` và được BuildKit quản lý bên ngoài filesystem layer thông thường. File được ghi vào cache mount không tự động xuất hiện trong image cuối cùng.

Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build
```

Trong ví dụ, package download được giữ trong cache `/root/.npm`. `node_modules` được tạo bởi `npm ci` ở đường dẫn thông thường `/app/node_modules`, nằm ngoài cache mount và có thể trở thành nội dung của layer. Nếu đặt cache mount trực tiếp lên `/app/node_modules`, nội dung node_modules có thể chỉ tồn tại trong cache builder và không có trong image cuối, trừ khi quy trình build sao chép artifact ra một đường dẫn bình thường trước khi kết thúc bước `RUN`.

Nguyên tắc quan trọng: **cache chỉ giúp tăng tốc, không được là nơi duy nhất lưu dữ liệu bắt buộc để image chạy**. Nếu builder xóa cache, build vẫn phải có khả năng tái tạo dependency hoặc artifact từ nguồn đã khai báo.

## 4. Dùng cache mount cho APT

APT lưu package archive và metadata danh sách package. Trong một image Ubuntu hoặc Debian, có thể mount các thư mục cache của APT:

```dockerfile
# syntax=docker/dockerfile:1
FROM ubuntu:24.04

RUN rm -f /etc/apt/apt.conf.d/docker-clean

RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update \
    && apt-get install -y --no-install-recommends \
       ca-certificates curl git
```

Trong ví dụ:

- `/var/cache/apt` chứa package archive được tải xuống.
- `/var/lib/apt/lists` chứa metadata package được lấy từ repository.
- `sharing=locked` tránh nhiều build cùng cập nhật dữ liệu APT trên một cache tại cùng thời điểm.
- File cấu hình `docker-clean` được gỡ để APT không tự xóa package archive cache sau khi cài đặt.

Với cache mount, việc xóa `/var/lib/apt/lists/*` trong bước `RUN` cần được cân nhắc theo mục đích. Nếu thư mục này là cache mount, thao tác xóa sẽ xóa dữ liệu trong cache mount và làm giảm khả năng tái sử dụng metadata ở lần build sau. Khi dùng mẫu cache mount APT, có thể bỏ bước xóa danh sách trong cùng lệnh để cache giữ lại metadata; dữ liệu này vẫn nằm trong cache builder chứ không đi vào image layer. Nếu không dùng cache mount cho lists, cách xóa danh sách sau cài đặt vẫn hữu ích để giảm kích thước image.

Không nên cache toàn bộ `/var/lib/dpkg` hoặc trạng thái database package như một cách tăng tốc tùy tiện. APT cần giữ tính nhất quán giữa package database, metadata và package archive. Dùng đúng các thư mục cache mà package manager hỗ trợ.

## 5. Dùng cache mount cho npm

npm lưu package tarball và metadata trong cache directory. Với image Node.js chạy bằng root, cache mặc định thường ở `/root/.npm`.

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,id=orders-api-npm,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build
```

`npm ci` cài dependency theo lockfile và phù hợp với build tự động. Cache mount giữ package đã tải để giảm lượng tải mạng ở lần build sau. Khi `package-lock.json` không đổi, layer cache có thể giúp bỏ qua hoàn toàn `npm ci`; khi source thay đổi làm bước build chạy lại, npm cache vẫn có thể được tận dụng.

Nếu build bằng user không phải root, npm cache có thể nằm ở home directory khác. Hãy xác định đường dẫn thực tế bằng `npm config get cache` và mount đúng vị trí. Không nên mount cache root vào thư mục cache của user khác nếu quyền sở hữu không phù hợp.

## 6. Dùng cache mount cho pip

pip có thể lưu wheel và package download trong cache directory. Có thể cấu hình đường dẫn tường minh để dễ gắn cache:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS build
WORKDIR /app

COPY requirements.txt ./
RUN --mount=type=cache,id=orders-api-pip,target=/root/.cache/pip \
    python -m pip install --prefix=/install -r requirements.txt

COPY . .
```

Trong ví dụ, pip cache được lưu ở `/root/.cache/pip`, còn package đã cài đặt được ghi vào `/install`. Cache mount không chứa kết quả cài đặt cuối cùng vì `/install` nằm ngoài mount. Với multi-stage build, có thể sao chép `/install` sang stage runtime:

```dockerfile
FROM python:3.12-slim AS runtime
WORKDIR /app
COPY --from=build /install/ /usr/local/
COPY --from=build /app/ /app/
CMD ["python", "app.py"]
```

Đường dẫn cài đặt cần phù hợp với cách package được cài và phiên bản Python của runtime. Nếu cần biên dịch native extension, stage build phải có compiler và header cần thiết; stage runtime chỉ cần các thư viện runtime tương ứng.

## 7. Dùng cache mount cho Maven và Gradle

### Maven

Maven lưu dependency trong local repository, thường ở `~/.m2/repository`. Có thể mount thư mục `.m2`:

```dockerfile
# syntax=docker/dockerfile:1
FROM maven:3.9-eclipse-temurin-21 AS build
WORKDIR /workspace

COPY pom.xml ./
RUN --mount=type=cache,id=orders-api-maven,target=/root/.m2 \
    mvn -B -DskipTests dependency:go-offline

COPY src/ ./src/
RUN --mount=type=cache,id=orders-api-maven,target=/root/.m2 \
    mvn -B package -DskipTests
```

Cache mount giữ các dependency Maven đã tải. Khi source thay đổi, Maven vẫn có thể sử dụng local repository cache thay vì tải lại mọi dependency. Lệnh `dependency:go-offline` cố gắng tải trước dependency và plugin cần thiết, nhưng không bảo đảm mọi plugin hoặc profile tùy điều kiện đều đã có sẵn; bước build cuối vẫn cần xử lý dependency còn thiếu.

### Gradle

Gradle lưu dependency, wrapper distribution và một số dữ liệu build trong Gradle user home, mặc định thường là `~/.gradle`. Có thể gắn cache ở thư mục này:

```dockerfile
# syntax=docker/dockerfile:1
FROM gradle:8.10-jdk21 AS build
WORKDIR /home/gradle/project

COPY --chown=gradle:gradle gradlew settings.gradle build.gradle ./
COPY --chown=gradle:gradle gradle/ ./gradle/

RUN --mount=type=cache,id=orders-api-gradle,target=/home/gradle/.gradle,uid=1000,gid=1000 \
    ./gradlew --no-daemon dependencies

COPY --chown=gradle:gradle src/ ./src/
RUN --mount=type=cache,id=orders-api-gradle,target=/home/gradle/.gradle,uid=1000,gid=1000 \
    ./gradlew --no-daemon build
```

Ví dụ giả định user `gradle` trong image có UID/GID 1000 và dự án dùng các file cấu hình đã liệt kê. Cần điều chỉnh theo image nền và cấu trúc dự án thực tế. Không đưa thư mục output bắt buộc duy nhất vào cache mount; artifact cần sao chép sang stage runtime phải được tạo ở đường dẫn nằm ngoài cache mount, chẳng hạn `build/libs` trong workspace.

## 8. Dùng cache mount cho Go

Go thường sử dụng hai vùng cache chính:

- Module cache, mặc định thường là `/go/pkg/mod` trong image Go chính thức.
- Build cache, thường nằm trong `GOCACHE`, mặc định dưới thư mục cache của user.

Có thể mount riêng hai vùng:

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.23 AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN --mount=type=cache,id=orders-api-go-mod,target=/go/pkg/mod \
    go mod download

COPY . .
RUN --mount=type=cache,id=orders-api-go-mod,target=/go/pkg/mod \
    --mount=type=cache,id=orders-api-go-build,target=/root/.cache/go-build \
    mkdir -p /out \
    && CGO_ENABLED=0 go build -o /out/orders-api ./cmd/orders-api
```

Trong ví dụ, `/out/orders-api` là output nằm ngoài các cache mount nên có thể được dùng ở stage sau. `go mod download` sử dụng module cache; `go build` sử dụng cả module cache và build cache. Khi source thay đổi, Go có thể biên dịch lại phần bị ảnh hưởng và tái sử dụng kết quả build còn hợp lệ.

Nếu build cần CGO, toolchain C và thư viện hệ thống phải tương thích với target. Cache object không thay thế việc cung cấp compiler hoặc dependency hệ thống cần thiết.

## 9. Dùng cache mount cho Rust và compiler cache

### Cargo

Cargo thường lưu registry index, package archive và git checkout dưới Cargo home; thư mục `target` chứa artifact build. Có thể cache riêng các vùng này:

```dockerfile
# syntax=docker/dockerfile:1
FROM rust:1.82 AS build
WORKDIR /app

COPY Cargo.toml Cargo.lock ./
RUN --mount=type=cache,id=orders-api-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-api-cargo-git,target=/usr/local/cargo/git \
    cargo fetch

COPY src/ ./src/
RUN --mount=type=cache,id=orders-api-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-api-cargo-git,target=/usr/local/cargo/git \
    --mount=type=cache,id=orders-api-cargo-target,target=/app/target \
    cargo build --release
```

Trong ví dụ, `target` là cache của artifact trung gian Cargo; vì vậy executable được tạo trong `/app/target/release` nằm trong cache mount. Nếu cần đưa binary vào image cuối, hãy sao chép nó ra một đường dẫn không phải cache mount ngay trong cùng bước `RUN`, hoặc dùng chiến lược build khác để artifact được lưu trong stage filesystem.

Ví dụ điều chỉnh để lưu binary ra `/out`:

```dockerfile
RUN --mount=type=cache,id=orders-api-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-api-cargo-git,target=/usr/local/cargo/git \
    --mount=type=cache,id=orders-api-cargo-target,target=/app/target \
    cargo build --release \
    && mkdir -p /out \
    && cp /app/target/release/orders-api /out/orders-api
```

`/out/orders-api` nằm ngoài cache mount và được lưu trong layer của build stage, nên stage runtime có thể dùng `COPY --from=build /out/orders-api /usr/local/bin/orders-api`. Tên executable và thư mục source cần khớp với project.

### ccache cho C/C++

Compiler cache như `ccache` lưu kết quả biên dịch để có thể tái sử dụng khi source và tham số biên dịch tương thích. Ví dụ:

```dockerfile
# syntax=docker/dockerfile:1
FROM ubuntu:24.04 AS build
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential cmake ccache

WORKDIR /src
COPY . .

ENV CCACHE_DIR=/root/.cache/ccache
RUN --mount=type=cache,id=orders-api-ccache,target=/root/.cache/ccache \
    cmake -S . -B build -DCMAKE_C_COMPILER_LAUNCHER=ccache \
          -DCMAKE_CXX_COMPILER_LAUNCHER=ccache \
    && cmake --build build --parallel
```

Ví dụ giả định dự án dùng CMake và có cấu hình compiler launcher tương thích. `ccache` chỉ có thể tái sử dụng object khi compiler, flags, header và các đầu vào liên quan khớp theo cơ chế kiểm tra của nó. Nếu thay đổi compiler hoặc toolchain, nên tách cache id để tránh dùng chung dữ liệu không phù hợp.

## 10. Chọn cache target theo trình quản lý gói

Trước khi thêm cache mount, cần xác định công cụ lưu cache ở đâu và cache đó chứa loại dữ liệu nào. Có thể dùng lệnh cấu hình hoặc biến môi trường của công cụ để kiểm tra.

| Công cụ | Thư mục cache thường gặp | Nội dung có thể tái sử dụng |
| --- | --- | --- |
| APT | `/var/cache/apt`, `/var/lib/apt/lists` | Package archive và metadata repository |
| npm | `~/.npm` | Package tarball và metadata |
| pip | `~/.cache/pip` | HTTP response và wheel/package cache |
| Maven | `~/.m2/repository` | Dependency và plugin đã tải |
| Gradle | `~/.gradle` | Dependency, wrapper và build cache của Gradle |
| Go | `/go/pkg/mod`, `GOCACHE` | Module download và kết quả build |
| Cargo | `~/.cargo/registry`, `~/.cargo/git`, `CARGO_TARGET_DIR` | Registry, Git dependency và artifact build |
| ccache | Giá trị `CCACHE_DIR` | Kết quả biên dịch có thể tái sử dụng |

Đường dẫn mặc định phụ thuộc user, image nền và cấu hình công cụ. Hãy kiểm tra bên trong đúng stage build, đặc biệt khi dùng `USER` hoặc image nền đã đổi home directory.

## 11. Tổ chức cache trong multi-stage build

Cache mount thường được dùng ở stage build, nơi có compiler và package manager. Stage runtime chỉ nhận artifact cần chạy, không cần nhận package download cache hoặc compiler cache.

```mermaid
flowchart TD
    A[Build stage] --> B[Package manager / compiler]
    C[BuildKit cache mount] <--> B
    B --> D[Artifact trong filesystem stage]
    D --> E[COPY --from=build]
    E --> F[Runtime stage gọn nhẹ]
```

Ví dụ Node.js:

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-bookworm-slim AS build
WORKDIR /app

COPY package.json package-lock.json ./
RUN --mount=type=cache,id=webapp-npm,target=/root/.npm \
    npm ci

COPY . .
RUN npm run build

FROM nginx:alpine AS runtime
COPY --from=build /app/dist/ /usr/share/nginx/html/
```

Cache npm chỉ được sử dụng trong stage build. Stage runtime nhận thư mục `dist` đã build và không chứa package manager cache. Điều này giúp giảm kích thước image cuối và giảm số thành phần không cần thiết trong môi trường chạy.

Khi cần kiểm tra cache, hãy nhớ cache mount được quản lý bởi builder. Chuyển sang builder khác, dùng máy CI khác hoặc xóa build cache có thể khiến cache mount trống. Image vẫn phải build được khi cache rỗng.

## 12. Cache, tính đúng đắn và khả năng build khi cache rỗng

Cache mount là dữ liệu tăng tốc có thể bị xóa hoặc thu gom. BuildKit có thể loại bỏ cache khi cần dung lượng; người vận hành cũng có thể prune cache. Do đó:

- Không lưu source code duy nhất, file cấu hình bắt buộc hoặc artifact cuối cùng chỉ trong cache mount.
- Không giả định cache luôn tồn tại giữa các máy hoặc builder.
- Package manager và compiler phải có khả năng tải hoặc tạo lại dữ liệu khi cache rỗng.
- Không dùng cache để thay thế lockfile, version pinning hoặc khai báo dependency.
- Kiểm tra build trên builder mới hoặc sau khi cache bị xóa để xác nhận tính độc lập.

Layer cache và cache mount cũng có hành vi khác nhau khi dùng `--no-cache`. Tùy chọn này yêu cầu builder không tái sử dụng kết quả layer cache cho build; cache mount là vùng lưu trữ riêng và có thể vẫn chứa dữ liệu được tích lũy từ lần trước. Không nên dựa vào `--no-cache` như một cách xóa sạch mọi cache mount. Khi cần kiểm thử cache lạnh, dùng builder/cache mới hoặc prune cache phù hợp rồi xác minh lại.

### Cache mount và build song song

Nếu nhiều build cùng ghi vào một cache, cần chọn `sharing` theo tính an toàn của công cụ. `shared` có thể cho phép thao tác đồng thời; `locked` tuần tự hóa quyền sử dụng; `private` tách cache cho các build cạnh tranh. Một cache bị ghi đồng thời không an toàn có thể hỏng hoặc làm build thất bại. Hãy xem tài liệu package manager và thử nghiệm với mức song song thực tế.

### Cache phụ thuộc kiến trúc và toolchain

Một số cache chứa binary, object file hoặc kết quả biên dịch phụ thuộc kiến trúc CPU, hệ điều hành, compiler version hoặc flags. Nếu dùng chung cache giữa `linux/amd64` và `linux/arm64`, hoặc giữa hai toolchain không tương thích, có thể phát sinh lỗi hoặc tái sử dụng kết quả không phù hợp. Dùng `id` khác nhau theo platform/toolchain khi cần, ví dụ `ccache-linux-amd64-gcc14` và `ccache-linux-arm64-gcc14`.

## 13. Bảo mật cache và thông tin xác thực

Cache có thể chứa package nội bộ, source artifact, metadata repository hoặc dữ liệu riêng của tổ chức. Người có quyền truy cập builder có thể có khả năng đọc dữ liệu cache. Cần áp dụng chính sách phân quyền và cách ly cache phù hợp với môi trường.

Không ghi token, mật khẩu registry hoặc credential riêng vào cache mount hay Dockerfile. Khi build cần tải package từ registry riêng, dùng BuildKit secret hoặc SSH mount để cung cấp thông tin xác thực tạm thời:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=repo_token \
    --mount=type=cache,target=/root/.cache/pip \
    REPO_TOKEN="$(cat /run/secrets/repo_token)" \
    python -m pip install -r requirements-private.txt
```

Lệnh ví dụ cần được điều chỉnh để package manager thực sự nhận token theo cơ chế xác thực của repository. Tránh in token ra log, đưa token vào URL hoặc ghi nó vào file nằm ngoài secret mount. Secret mount không tự bảo vệ các package riêng đã tải vào cache; cần giới hạn quyền truy cập cache nếu các package đó có tính nhạy cảm.

## 14. Quan sát và chẩn đoán cache mount

BuildKit có thể hiển thị các bước thực thi và thông tin cache qua log tiến trình chi tiết:

```bash
docker buildx build --progress=plain --load -t cache-lab:dev .
```

Với builder phù hợp, có thể xem dung lượng cache:

```bash
docker buildx du
docker buildx inspect --bootstrap
```

Một số dấu hiệu và hướng điều tra:

| Hiện tượng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Build vẫn tải lại toàn bộ dependency | Mount sai target hoặc package manager dùng cache path khác | Kiểm tra cấu hình cache của công cụ và đường dẫn trong `target` |
| Cache không được dùng sau khi đổi user | Cache nằm trong home directory khác hoặc không đủ quyền | Kiểm tra `HOME`, `uid`, `gid`, `mode` và user của bước `RUN` |
| Build song song thỉnh thoảng lỗi | Công cụ không an toàn khi nhiều build cùng ghi cache | Thử `sharing=locked` hoặc tách `id` |
| Build trên máy CI khác không có cache | Cache thuộc builder khác hoặc chưa được chia sẻ | Chấp nhận cache lạnh, dùng builder/cache phù hợp hoặc cơ chế cache export riêng |
| Image cuối chứa cache ngoài ý muốn | Mount target đặt sai hoặc cache được sao chép ra filesystem thường | Kiểm tra `target`, `COPY` và lệnh build/output |
| Build lỗi sau khi prune cache | Quy trình phụ thuộc dữ liệu cache như dữ liệu bắt buộc | Sửa build để có thể tái tạo cache từ dependency khai báo |

Để xác nhận cache thực sự có ích, chạy cùng một build hai lần và so sánh log, thời gian tải dependency hoặc lượng dữ liệu tải xuống. Lần đầu thường tạo cache; lần sau có thể tái sử dụng. Thử thay đổi source mà không đổi lockfile để quan sát layer cache và cache mount hoạt động khác nhau.

## 15. Dọn dẹp cache có kiểm soát

Cache mount không phải dữ liệu ứng dụng cần backup. Khi builder thiếu dung lượng, có thể xem dung lượng và dọn build cache theo chính sách:

```bash
docker buildx du
docker buildx prune
```

`docker buildx prune` có thể xóa dữ liệu cache thuộc builder hiện tại, bao gồm dữ liệu có ích cho các dự án khác. Hãy kiểm tra phạm vi, xác nhận builder đang được chọn và cân nhắc ảnh hưởng trước khi chạy trong môi trường dùng chung. Sau khi prune, build phải có thể tải lại dependency hoặc tạo lại compiler cache.

Không dùng cache mount để lưu file upload, database, artifact cần bàn giao hoặc dữ liệu duy nhất của ứng dụng. Các dữ liệu đó cần nằm trong image layer phù hợp, artifact store, volume hoặc hệ thống lưu trữ riêng theo vòng đời mong muốn.

## 16. Checklist thiết kế cache mount

| Câu hỏi | Điều cần xác nhận |
| --- | --- |
| Công cụ lưu cache ở đâu? | Xác định đúng thư mục bằng cấu hình hoặc lệnh của package manager/compiler |
| Cache có phải đầu ra bắt buộc không? | Nếu cần đưa vào image, ghi artifact ra ngoài mount |
| Layer cache đã được tối ưu chưa? | Sao chép manifest/lockfile trước source khi phù hợp |
| Có cần `id` riêng không? | Tách dự án, kiến trúc hoặc toolchain khi dữ liệu không tương thích |
| Build chạy đồng thời không? | Chọn `shared`, `private` hoặc `locked` theo hành vi công cụ |
| User có quyền truy cập cache không? | Kiểm tra `HOME`, `uid`, `gid` và `mode` |
| Cache có chứa dữ liệu nhạy cảm không? | Giới hạn truy cập và dùng secret mount cho credential |
| Build có chạy được khi cache rỗng không? | Thử trên builder mới hoặc sau khi dọn cache |
| Cache có làm image phình ra không? | Kiểm tra mount target và artifact được sao chép vào stage cuối |

## Những ngộ nhận thường gặp

**“Cache mount và layer cache là một.”** Layer cache có thể bỏ qua cả bước `RUN`; cache mount cung cấp dữ liệu tái sử dụng khi bước `RUN` thực sự chạy.

**“File ghi vào cache mount sẽ nằm trong image.”** Nội dung ghi trong cache mount được BuildKit quản lý riêng và không trở thành nội dung layer thông thường. Artifact cần chạy phải được ghi ra đường dẫn ngoài mount.

**“Cache mount luôn tồn tại.”** Builder có thể thu gom cache, máy CI có thể dùng builder khác và cache có thể bị xóa. Build phải hoạt động đúng khi cache rỗng.

**“Dùng `--no-cache` là xóa sạch cache mount.”** `--no-cache` tác động tới việc tái sử dụng layer cache; cache mount là vùng lưu trữ riêng và có thể vẫn còn dữ liệu.

**“Mọi package manager đều dùng chung một target.”** Mỗi công cụ có cache directory và quy tắc đồng bộ riêng. Phải mount đúng đường dẫn và chọn chế độ chia sẻ phù hợp.

**“Cache có thể lưu secret vì nó không vào image.”** Cache vẫn nằm trên builder và có thể được truy cập bởi người hoặc build có quyền. Credential nên được cung cấp bằng secret/SSH mount, còn cache riêng tư cần được bảo vệ.

**“Có cache mount thì không cần lockfile.”** Cache chỉ tăng tốc. Lockfile và version pinning mới xác định dependency cần cài để build có thể tái lập.

## Kết luận

BuildKit cache mount giúp trình quản lý gói và công cụ biên dịch tái sử dụng dữ liệu trung gian giữa các lần build. Khai báo `RUN --mount=type=cache,target=...` tại đúng cache directory, chọn `id` và `sharing` phù hợp, đồng thời thiết lập quyền truy cập đúng user. Cache mount bổ sung cho layer cache: layer cache bỏ qua bước build khi đầu vào không đổi, còn cache mount tăng tốc khi bước đó phải chạy lại.

Hãy dùng cache mount cho package download, dependency repository và compiler cache; ghi artifact cần chạy ra filesystem thông thường để có thể đưa vào image hoặc stage runtime. Không lưu dữ liệu duy nhất hoặc credential trong cache, không giả định cache luôn tồn tại và luôn kiểm tra build trên cache rỗng. Khi được tổ chức đúng, cache mount giảm thời gian tải và biên dịch mà vẫn giữ image gọn và quy trình build có thể tái tạo.
