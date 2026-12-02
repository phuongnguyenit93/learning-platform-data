# Chia sẻ cache giữa các job và tránh phụ thuộc cache để bảo đảm tính đúng

Cache giúp rút ngắn thời gian build image bằng cách tái sử dụng layer đã tạo, package đã tải hoặc kết quả biên dịch từ lần chạy trước. Trong CI/CD, các job thường chạy trên runner hoặc builder khác nhau, vì vậy chia sẻ cache có thể giảm thời gian tải dependency và build lại. Tuy nhiên, cache là dữ liệu tối ưu hiệu năng, không phải đầu vào có thẩm quyền của artifact. Một build đúng phải vẫn chạy được khi cache rỗng, bị xóa, hết hạn, không tương thích hoặc được tạo bởi một job khác.

Để chia sẻ cache an toàn, cần phân biệt cache layer của BuildKit với cache mount mutable của công cụ build; chọn khóa cache theo dự án, target, kiến trúc và trust domain; xử lý ghi đồng thời; kiểm tra tính toàn vẹn dependency; và không để cache quyết định phiên bản phần mềm cuối cùng. Cache miss chỉ nên làm build chậm hơn. Cache hit cũng không được phép bỏ qua việc khai báo đầu vào, xác minh artifact hoặc kiểm tra bảo mật.

Trong chương **Đưa image vào quy trình tích hợp và phân phối liên tục**, người học tìm hiểu cách tổ chức build image, tái sử dụng kết quả giữa các job và giữ cho pipeline có thể tái lập. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành xây dựng, phân phối và chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Cache trong pipeline image giải quyết vấn đề gì?

Một lần build image có thể tải base image, cài package hệ điều hành, tải dependency ứng dụng, biên dịch mã nguồn, chạy test và đóng gói artifact. Nếu mỗi job phải làm lại tất cả, thời gian chờ và lưu lượng registry/package repository tăng lên.

Các loại cache thường gặp:

- BuildKit layer cache: tái sử dụng kết quả instruction khi đầu vào liên quan không thay đổi theo quy tắc cache.
- BuildKit cache mount: giữ thư mục cache mà package manager hoặc compiler có thể dùng lại giữa các lần thực thi build.
- External build cache: lưu cache BuildKit ở registry hoặc backend CI để job khác có thể import.
- CI dependency cache: lưu package download hoặc thư mục công cụ theo cache key của nền tảng CI.
- Compiler cache: lưu object file hoặc kết quả biên dịch có thể tái sử dụng khi source và toolchain tương thích.

Các loại cache có vòng đời và quy tắc invalidation khác nhau. Không nên gọi chung tất cả là Docker cache rồi áp dụng cùng một cách xóa, chia sẻ hoặc kiểm tra.

### 1.1. Cache là tối ưu hiệu năng

Một pipeline đúng phải có thể hoàn tất trong các tình huống:

- Job chạy trên runner mới chưa có cache.
- Cache key thay đổi và không có entry phù hợp.
- Cache backend tạm thời không truy cập được.
- Cache bị xóa theo retention policy.
- Cache đến từ branch hoặc job khác nhưng không được tin cậy.
- Hai job cùng chạy và cache bị cập nhật đồng thời.

Nếu thiếu cache khiến build sai, thiếu file bắt buộc hoặc bỏ qua bước tạo artifact, pipeline đang phụ thuộc vào trạng thái ẩn. Cần sửa dependency graph và build instructions để mọi đầu vào cần thiết được khai báo tường minh.

### 1.2. Cache hit không chứng minh artifact đúng

Cache hit chỉ cho biết công cụ tìm được một kết quả có khóa phù hợp theo quy tắc cache của nó. Nó không tự chứng minh dependency đến từ nguồn đáng tin cậy, toolchain đúng, cache không bị ghi bởi job không đáng tin cậy hoặc artifact đã được kiểm thử và quét. Vẫn cần lockfile, checksum, signature/provenance, test và policy gate tương ứng.

## 2. Phân biệt các loại cache

| Loại cache | Nội dung | Phạm vi tái sử dụng | Điều cần chú ý |
|---|---|---|---|
| BuildKit layer cache | Kết quả instruction và filesystem layer | Các build có cùng đầu vào theo quy tắc invalidation | Instruction không khai báo đầu vào có thể được tái sử dụng dù nguồn bên ngoài đã đổi |
| BuildKit cache mount | Thư mục mutable cho package/compiler cache | Những lần build dùng cùng builder/cache mount identity | Không phải layer đầu ra; nội dung có thể cũ hoặc không đầy đủ |
| Registry cache exporter | Cache record/layer được xuất vào registry | Job hoặc builder khác có thể import | Cần quản lý cache reference, quyền ghi và cạnh tranh cập nhật |
| CI cache | File/thư mục do nền tảng CI lưu theo key | Job khác trong phạm vi quyền và policy của CI | Cache key, restore key và trust boundary rất quan trọng |
| Compiler cache | Kết quả compile theo source và toolchain | Các lần compile tương thích | Phải phân biệt cấu hình compiler, flags, platform và dependency |

### 2.1. BuildKit layer cache

BuildKit có thể tái sử dụng kết quả instruction khi các yếu tố đầu vào mà nó xét không thay đổi. Với COPY hoặc ADD, nội dung file và metadata liên quan được dùng để xác định cache key. Với RUN, BuildKit không tự chạy lại lệnh chỉ vì dữ liệu trên package repository từ xa đã thay đổi; nếu instruction và đầu vào cache key không đổi, layer cũ có thể được dùng lại.

Ví dụ:

~~~dockerfile
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl
COPY . /app
~~~

Nếu layer RUN được cache hit, apt-get update không chạy lại. Việc repository có package mới không tự làm cache invalid. Nếu muốn cập nhật package, cần có chính sách cập nhật rõ ràng, thay đổi đầu vào cache có chủ đích hoặc build theo lịch với quy trình kiểm thử phù hợp.

### 2.2. BuildKit cache mount

Cache mount cung cấp thư mục lưu trữ có thể được tái sử dụng bởi lệnh RUN:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
COPY . .
RUN npm run build
~~~

Thư mục /root/.npm là cache của npm. Khi cache mount trống, npm vẫn phải tải package theo lockfile. Khi cache có dữ liệu, npm có thể tải nhanh hơn. Dependency được cài vào filesystem của stage bởi npm ci; cache mount không phải nơi lưu dependency bắt buộc duy nhất của ứng dụng.

Cache mount có thể tồn tại trên builder và được dùng lại giữa nhiều build. Không giả định cache mount tự động được export/import giống hệt layer cache qua mọi backend. Cần xác minh khả năng lưu cache mount của builder, runner và phiên bản BuildKit đang dùng.

### 2.3. External cache

External cache cho phép job import cache từ registry hoặc backend CI. Ví dụ dùng registry:

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:buildcache \
  --cache-to type=registry,ref=registry.example.com/team/orders-api:buildcache,mode=max \
  --tag registry.example.com/team/orders-api:build-123 \
  --push \
  .
~~~

--cache-from đọc cache đã xuất trước đó; --cache-to xuất cache của lần build hiện tại. mode=max yêu cầu xuất thêm cache của các stage trung gian so với chế độ chỉ xuất cache cần cho image cuối, tùy backend và phiên bản BuildKit.

Cache reference nên tách biệt với tag image release. Cache là dữ liệu có thể tái tạo và có thể được thay thế; không dùng cache tag làm tag triển khai.

## 3. Chia sẻ cache giữa các job

Trong CI, mỗi job có thể chạy trên runner hoặc builder riêng. Có một số cách phổ biến để chia sẻ:

1. Dùng external cache backend của BuildKit như registry hoặc GitHub Actions cache.
2. Dùng một builder dùng chung đã được quản lý và giới hạn quyền.
3. Lưu package cache trong CI cache với key có cấu trúc.
4. Dùng cache service chuyên dụng cho compiler hoặc dependency manager.
5. Dùng artifact bất biến để chuyển kết quả build giữa các job thay vì yêu cầu job sau tự tìm lại trong cache.

Lựa chọn phụ thuộc nền tảng CI, loại cache, kích thước dữ liệu, mức độ tin cậy giữa branch và yêu cầu cách ly.

### 3.1. External registry cache

Một repository cache riêng có thể phục vụ nhiều job:

~~~text
registry.example.com/team/orders-api:buildcache-main
registry.example.com/team/orders-api:buildcache-feature-123
registry.example.com/team/orders-api:buildcache-linux-amd64
registry.example.com/team/orders-api:buildcache-linux-arm64
~~~

Job feature có thể import cache từ main và cache riêng của branch, sau đó export vào cache branch. Job release có thể import cache đã được kiểm soát và xuất cache chuẩn theo chính sách.

Không để mọi branch ghi đè cùng một cache reference nếu chúng chạy đồng thời. Nhiều writer có thể tranh chấp manifest hoặc làm cache reference trỏ tới kết quả cuối cùng của một job khác. Tạo cache ref riêng cho job/branch hoặc serialize bước cập nhật cache chuẩn.

### 3.2. GitHub Actions cache backend

Với Buildx trong GitHub Actions, backend gha có thể được dùng để import/export cache:

~~~yaml
- name: Build and push
  uses: docker/build-push-action@v6
  with:
    context: .
    push: true
    tags: ghcr.io/example/orders-api:commit-123
    cache-from: type=gha,scope=orders-api-linux-amd64
    cache-to: type=gha,mode=max,scope=orders-api-linux-amd64
~~~

Backend này phụ thuộc runtime token và cấu hình do GitHub Actions cung cấp; không phải một registry cache phổ quát cho mọi runner. Cần đọc giới hạn dung lượng, retention và rate limit của nền tảng đang dùng. Tách scope cho các image/target/platform để tránh các job ghi đè cache không liên quan.

### 3.3. Cache key của CI

Nếu lưu package cache trực tiếp bằng chức năng cache của CI, key nên phản ánh các đầu vào có ảnh hưởng đến nội dung:

- Hệ điều hành và kiến trúc runner.
- Phiên bản compiler hoặc runtime.
- Phiên bản package manager.
- Lockfile hoặc checksum dependency.
- Build target và cấu hình compiler.
- Phiên bản base image hoặc toolchain khi phù hợp.
- Trust domain hoặc loại branch.

Ví dụ key khái niệm:

~~~text
linux-amd64-node22-npm10-orders-api-package-lock-HASH
~~~

Đây là quy ước minh họa, không phải cú pháp cache key của một CI cụ thể. Dùng hash lockfile để cache bị thay khi dependency graph thay đổi. Nếu restore key cho phép lấy cache gần đúng, package manager vẫn phải xác minh package theo lockfile và integrity metadata.

## 4. Chọn cache key và phạm vi chia sẻ

Cache key quá rộng có thể khiến hai môi trường không tương thích dùng chung dữ liệu. Cache key quá hẹp làm giảm tỷ lệ hit nhưng thường an toàn hơn về mặt cách ly.

### 4.1. Tách theo project và target

Không dùng chung cache mount ID cho những project hoặc toolchain không tương thích. Có thể đặt ID theo project, package manager và target:

~~~dockerfile
RUN --mount=type=cache,id=orders-api-npm-linux-amd64,target=/root/.npm \
    npm ci
~~~

Nếu build đồng thời nhiều target, thêm platform hoặc runtime version vào ID khi dữ liệu cache có thể khác nhau. Tên ID giúp tách phạm vi nhưng không phải cơ chế xác thực hoặc phân quyền.

### 4.2. Tách theo trust domain

Không chia sẻ cache ghi được giữa job từ pull request không tin cậy và job phát hành production nếu cache có thể ảnh hưởng nội dung build. Một pull request độc hại có thể thay đổi script, ghi dữ liệu vào cache hoặc tạo artifact gây ảnh hưởng job sau.

Chia cache theo fork/untrusted pull request, branch nội bộ đã được kiểm soát, main/release và build production có quyền push. Job không tin cậy không nên có quyền ghi vào cache được job release tin cậy sử dụng.

### 4.3. Tránh đưa secret vào cache key hoặc cache contents

Không đưa token, password hoặc private key vào cache key. Key có thể xuất hiện trong log, metadata và hệ thống CI. Cache package manager cũng không nên chứa credential hoặc file cấu hình xác thực. Nếu một công cụ lưu token trong thư mục cache, cấu hình nó dùng secret store riêng hoặc loại file xác thực khỏi cache.

Cache không phải secret manager. Quyền truy cập cache cần được giới hạn và retention cần được xác định.

## 5. Ghi đồng thời và tính nhất quán

Nhiều job có thể đọc hoặc ghi cùng cache trong một thời điểm. Hành vi phụ thuộc backend:

- Một số package manager hỗ trợ nhiều tiến trình cùng đọc cache nhưng cần khóa khi cập nhật index.
- Một số cache backend dùng thao tác thay thế reference, nên writer cuối có thể ghi đè cache pointer của writer trước.
- Một builder dùng chung có thể chia sẻ cache mount giữa build song song.
- Cache filesystem có thể bị hỏng nếu công cụ không hỗ trợ truy cập đồng thời.

### 5.1. Dùng sharing=locked khi cần tuần tự hóa

BuildKit hỗ trợ thuộc tính sharing cho cache mount:

| Giá trị | Hành vi |
|---|---|
| shared | Nhiều build có thể dùng chung cache đồng thời |
| private | Mỗi build nhận cache riêng theo ngữ nghĩa của BuildKit |
| locked | Build tiếp theo chờ quyền truy cập cache cho tới khi build trước nhả khóa |

Ví dụ với apt:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM debian:bookworm-slim
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt/lists,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends ca-certificates
~~~

sharing=locked hữu ích khi package manager cần tránh nhiều tiến trình cập nhật cùng metadata hoặc cache. Không dùng locked một cách máy móc cho mọi cache vì nó có thể làm giảm concurrency. Chọn theo hành vi của công cụ.

### 5.2. Tách cache ref cho các writer đồng thời

Ví dụ hai job:

~~~text
job feature-A -> cache:orders-api-feature-A
job feature-B -> cache:orders-api-feature-B
job release   -> import cache:orders-api-main
job release   -> export cache:orders-api-release-RUN-ID
~~~

Sau khi job tin cậy hoàn tất, một bước promotion có kiểm soát có thể cập nhật cache main. Nếu cần nhiều writer vào một ref chuẩn, serialize bước publish hoặc dùng backend có semantics đồng thời đã được xác minh.

### 5.3. Cache bị hỏng phải có thể xóa và tạo lại

Pipeline cần có đường phục hồi:

- Phát hiện lỗi đọc/giải nén cache.
- Bỏ cache entry lỗi và thử build sạch.
- Không tự động hạ kiểm tra bảo mật hoặc bỏ test để vượt qua lỗi cache.
- Ghi nhận cache key, backend và job tạo cache.
- Cho phép xóa cache theo phạm vi mà không ảnh hưởng artifact đã phát hành.

Nếu build chỉ chạy được khi một cache cụ thể tồn tại, hãy tìm file hoặc dependency chưa được tạo đúng trong build graph.

## 6. Không để layer cache che giấu đầu vào thay đổi

BuildKit chỉ có thể xác định cache invalid dựa trên các đầu vào được mô tả trong build graph và quy tắc của instruction. Một lệnh RUN gọi nguồn bên ngoài nhưng không khai báo phiên bản hoặc checksum có thể được cache lại dù nội dung nguồn bên ngoài đã thay đổi.

Ví dụ:

~~~dockerfile
RUN curl -fsSL https://example.com/tool/latest -o /usr/local/bin/tool
~~~

URL latest có thể trả binary khác theo thời gian, nhưng cache layer có thể được tái sử dụng nếu instruction không đổi. Kết quả build phụ thuộc thời điểm cache miss và cache hit.

### 6.1. Cố định phiên bản và checksum

Tốt hơn:

~~~dockerfile
ARG TOOL_VERSION=1.8.4
ARG TOOL_SHA256=EXPECTED_SHA256
RUN curl -fsSLo /tmp/tool.tar.gz \
      "https://example.com/tool/releases/$TOOL_VERSION/tool-linux-amd64.tar.gz" && \
    echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c - && \
    tar -xzf /tmp/tool.tar.gz -C /usr/local/bin
~~~

Trong pipeline thực tế, checksum phải được lấy từ nguồn phát hành tin cậy và được review. Không dùng chuỗi giả EXPECTED_SHA256 như giá trị build. Với binary, package hoặc archive quan trọng, xác minh chữ ký hoặc provenance nếu nhà cung cấp hỗ trợ.

### 6.2. Pin base image

Base image tag cũng có thể thay đổi. Để kiểm soát nội dung đầu vào, tham chiếu base image bằng digest:

~~~dockerfile
FROM node:22-bookworm-slim@sha256:BASE_IMAGE_DIGEST
~~~

Khi muốn cập nhật base image, thay digest qua một thay đổi có review, quét và kiểm thử. --pull có thể yêu cầu kiểm tra image mới từ registry, nhưng nếu Dockerfile pin digest thì nội dung vẫn bị cố định theo digest đó.

### 6.3. Lock dependency

Dùng lockfile và chế độ cài đặt tái lập:

~~~dockerfile
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci
~~~

npm ci cài theo package-lock và kiểm tra tính nhất quán giữa manifest với lockfile. Cache npm chỉ giúp tái sử dụng package đã tải; nó không được dùng làm nguồn quyết định phiên bản.

Với Python, có thể dùng requirements lock kèm hash và chế độ yêu cầu hash:

~~~text
package-a==2.4.1 \
    --hash=sha256:FULL_PACKAGE_HASH
~~~

~~~dockerfile
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --require-hashes -r requirements.txt
~~~

Với Go, giữ go.mod và go.sum; với Rust, giữ Cargo.lock; với các hệ sinh thái khác, dùng cơ chế lock/checksum tương ứng. Lockfile cần được cập nhật có chủ đích và review như một phần source.

## 7. Cache package manager không được là dependency bắt buộc

Cache mount thường giữ package đã tải hoặc metadata để lần sau dùng lại. Nếu cache rỗng, package manager phải tải dependency từ nguồn đã khai báo. Nếu cache chứa file lỗi, package manager phải xác minh hoặc tải lại theo integrity metadata.

### 7.1. npm

~~~dockerfile
RUN --mount=type=cache,id=orders-npm,target=/root/.npm \
    npm ci
~~~

Lockfile xác định dependency tree; npm cache giảm tải mạng. Không copy node_modules từ cache mount vào runtime image nếu pipeline chưa xác minh cách tạo và tính tương thích của thư mục đó.

### 7.2. pip

~~~dockerfile
RUN --mount=type=cache,id=orders-pip,target=/root/.cache/pip \
    pip install --require-hashes -r requirements.txt
~~~

Hash trong lock/requirements giúp xác minh artifact tải về. Nếu cache bị xóa, pip tải lại; nếu cache không chứa package phù hợp, build vẫn phải lấy đúng phiên bản từ index được cấu hình.

### 7.3. Go modules

~~~dockerfile
RUN --mount=type=cache,id=orders-go-mod,target=/go/pkg/mod \
    go mod download
~~~

go.sum ghi checksum module để xác minh nội dung. Cache module giúp tránh tải lại nhưng không thay thế go.mod/go.sum và chính sách kiểm soát module.

### 7.4. Rust/Cargo

~~~dockerfile
RUN --mount=type=cache,id=orders-cargo-registry,target=/usr/local/cargo/registry \
    --mount=type=cache,id=orders-cargo-git,target=/usr/local/cargo/git \
    cargo build --locked --release
~~~

--locked yêu cầu dùng Cargo.lock mà không tự thay đổi dependency resolution. Cần cân nhắc tách target directory nếu chia sẻ cache compiler giữa platform hoặc cấu hình build khác nhau.

## 8. Cache compiler và artifact trung gian

Compiler cache có thể giảm thời gian compile khi source thay đổi một phần. Tuy nhiên, khóa cache phải bao gồm các yếu tố ảnh hưởng tới object file:

- Compiler version và target triple.
- Compiler flags, optimization level và feature flags.
- Header, generated code và build script.
- ABI, libc và toolchain sysroot.
- Environment variables ảnh hưởng compile.
- Platform và kiến trúc CPU.

Ví dụ, sccache trong build Rust hoặc C/C++ có thể tái sử dụng compilation result. Nếu key không phân biệt compiler hoặc flags, cache entry không tương thích có thể dẫn đến lỗi hoặc artifact sai.

Không dùng một compiler cache chung cho mọi project và mọi toolchain chỉ vì chúng dùng cùng một compiler family. Tách theo toolchain identity và cấu hình build.

## 9. Cache poisoning và trust boundary

Cache poisoning xảy ra khi dữ liệu cache bị đưa vào bởi nguồn không đáng tin cậy và được job tin cậy sử dụng như thể nó đã được xác minh. Tác động có thể gồm:

- Tái sử dụng binary hoặc package bị thay thế.
- Đưa generated file độc hại vào artifact.
- Làm sai kết quả build hoặc test.
- Lộ source hoặc dependency private qua cache dùng chung.
- Đưa dữ liệu do pull request tạo vào cache release.

### 9.1. Không cho pull request không tin cậy ghi cache release

Một pull request từ fork có thể sửa Dockerfile, script hoặc build command. Nếu job đó ghi cache vào cùng namespace với release, job phát hành sau có thể đọc cache do code không tin cậy tạo.

Biện pháp:

- Dùng cache namespace riêng cho fork/untrusted jobs.
- Chặn quyền ghi cache production/release đối với pull request không tin cậy.
- Chỉ promote cache từ job đã qua policy gate.
- Tách credential đọc cache và ghi cache nếu backend hỗ trợ.
- Không để job untrusted truy cập secret cần cho publish artifact.

### 9.2. Cache không thay thế xác minh package

Package manager cần xác minh checksum, signature hoặc integrity metadata. Nếu công cụ không có cơ chế integrity đủ mạnh, dùng nguồn package đáng tin cậy, artifact mirror có kiểm soát và xác minh bổ sung.

Không bỏ kiểm tra checksum chỉ vì package đã được tải trong một job trước. Cache có thể bị hỏng, bị thay thế hoặc chứa file không còn đúng với lockfile.

### 9.3. Bảo vệ cache private

Cache có thể chứa source code, binary nội bộ, package private hoặc file cấu hình. Quyền đọc cache cần tương ứng với quyền truy cập source/artifact đó. Không lưu secret trong cache; không chia cache giữa tenant hoặc project có mức tin cậy khác nhau nếu backend không bảo đảm cách ly.

### 9.4. Không coi cache hit là bằng chứng provenance

Cache entry không tự cho biết artifact được tạo bởi commit, builder hoặc danh tính nào. Cache không thay thế provenance gắn với digest. Với release quan trọng, build hoặc xác minh artifact theo quy trình provenance của tổ chức.

## 10. Đảm bảo build đúng khi cache rỗng

Một kiểm tra quan trọng là chạy build sạch trong môi trường không có cache. Build phải lấy đủ đầu vào, chạy đủ bước và tạo artifact hợp lệ.

Ví dụ:

~~~bash
docker buildx build \
  --no-cache \
  --pull \
  --tag orders-api:clean-check \
  .
~~~

--no-cache bỏ qua việc tái sử dụng layer cache thông thường cho build đó. Nó không nhất thiết xóa cache mount đã tồn tại và không thay thế việc cố định base image/dependency. --pull yêu cầu cập nhật kiểm tra base image reference; với digest đã pin, nội dung được xác định bởi digest đó.

Để kiểm tra cache mount thực sự có thể rỗng, dùng builder mới hoặc cache ID mới trong một lần xác minh riêng. Không xóa cache dùng chung của production chỉ để thử nếu điều đó ảnh hưởng job khác.

### 10.1. So sánh build có cache và không cache

Với cùng source commit, base image digest, lockfile, build args và platform:

1. Build một lần có cache.
2. Build một lần trên builder sạch.
3. So sánh test results, package inventory, SBOM và cấu hình runtime.
4. Nếu yêu cầu reproducible build, so sánh digest hoặc byte-level output theo quy trình của tổ chức.
5. Điều tra mọi khác biệt không giải thích được.

Không phải mọi build đều tạo byte-for-byte identical image nếu timestamp hoặc metadata biến đổi. Khi không thể tái lập byte-level, vẫn phải xác minh artifact có cùng dependency, source revision, behavior và policy; ghi rõ yếu tố làm digest khác.

### 10.2. Cache miss không được bỏ qua bước

Không viết pipeline theo kiểu nếu cache không tồn tại thì bỏ qua test. Test, scan, signing và policy check phải chạy theo pipeline graph độc lập với cache. Cache chỉ tăng tốc việc chuẩn bị đầu vào hoặc tái sử dụng kết quả đã được xác minh theo quy tắc rõ ràng.

## 11. Không phụ thuộc cache để lấy secret hoặc cấu hình

Secret và cấu hình runtime phải được cung cấp từ nguồn quản lý riêng, không lấy ngầm từ thư mục cache. Nếu build cần secret để tải private dependency, dùng BuildKit secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22 AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc,required \
    --mount=type=cache,target=/root/.npm \
    npm ci
~~~

Build:

~~~bash
docker buildx build \
  --secret id=npmrc,src=/secure/path/npmrc \
  --tag orders-api:build \
  .
~~~

Secret mount cung cấp credential cho lệnh cần dùng mà không đưa file secret thành một layer thông thường. Cache package manager vẫn là cache; nó không được dùng làm nơi lưu credential. Kiểm tra script không copy hoặc in secret vào cache/log.

## 12. Chiến lược cache nhiều branch

Một mô hình thường dùng:

~~~text
main/release cache
       |
       +---- import vào feature job
       |          |
       |          +---- export feature cache riêng
       |
       +---- import vào release job
                  |
                  +---- export cache candidate riêng
                              |
                              v
                    promote cache main sau kiểm tra
~~~

Feature branch có thể import cache main để tăng hit rate, nhưng export vào namespace riêng. Sau khi merge và pipeline tin cậy chạy thành công, có thể cập nhật cache main. Việc promote cần được serialize hoặc dùng ref theo run ID rồi cập nhật pointer bằng một bước có kiểm soát.

### 12.1. Cache key theo branch

Key branch cần có fallback có chủ đích. Có thể thử cache riêng của branch hiện tại, cache chuẩn của main, rồi build sạch nếu không có cache. Không restore cache từ một branch không liên quan chỉ vì prefix key trùng.

Restore key càng rộng thì tỷ lệ hit có thể tăng nhưng khả năng lấy dữ liệu không tương thích cũng tăng.

### 12.2. Cache theo platform

Không dùng cache compiler hoặc package có binary native giữa linux/amd64 và linux/arm64 nếu công cụ không bảo đảm tương thích. Tách key theo platform, architecture, libc và toolchain khi chúng ảnh hưởng nội dung.

Với BuildKit layer cache, platform thường là một phần của build context/target; tuy nhiên, cache mount ID và CI cache key do người dùng đặt cần phân biệt rõ các target nếu dữ liệu có thể khác nhau.

## 13. Retention và dọn cache

Cache nên có retention policy để tránh tăng dung lượng vô hạn và giảm rủi ro lưu dữ liệu không còn cần:

- Giới hạn tuổi cache theo mức sử dụng.
- Giới hạn dung lượng và số entry.
- Ưu tiên giữ cache main/release đang hoạt động.
- Dọn cache branch đã xóa hoặc không còn hoạt động.
- Xóa cache có dấu hiệu hỏng hoặc bị nghi poisoning.
- Không xóa image release hoặc artifact rollback chỉ vì muốn dọn build cache.

Cache registry và image release là hai loại artifact khác nhau. Xóa cache ref không nên xóa nhầm tag release; ngược lại, xóa tag release không nhất thiết thu gom blob nếu manifest còn được tham chiếu.

## 14. Quan sát hiệu quả cache

Không đánh giá cache chỉ bằng tỷ lệ hit. Theo dõi:

- Thời gian build tổng và thời gian từng stage.
- Tỷ lệ layer cache hit/miss.
- Dung lượng cache import/export.
- Thời gian truyền cache qua mạng.
- Thời gian package manager tải và cài dependency.
- Tỷ lệ build thất bại do cache backend.
- Số lần retry và cache corruption.
- Tuổi cache và số branch/job cùng sử dụng.
- Chênh lệch giữa build cache-hit và clean build.

Cache lớn có thể làm build chậm hơn nếu chi phí tải cache vượt thời gian tính lại. Chỉ cache những dữ liệu có chi phí tái tạo đáng kể và có thể xác minh.

### 14.1. BuildKit progress output

Có thể dùng output tiến trình plain để xem cache hit và các bước build:

~~~bash
docker buildx build --progress=plain .
~~~

Thông tin hiển thị giúp xác định instruction nào được cache. Không đưa secret hoặc output nhạy cảm vào build log. Khi cần so sánh, lưu log theo run ID và commit, đồng thời bảo vệ quyền đọc.

### 14.2. Đặt mục tiêu hiệu năng hợp lý

Đo baseline với builder sạch và so sánh với cache warm. Tính cả thời gian restore/upload cache, không chỉ thời gian RUN. Nếu cache hit rate cao nhưng pipeline tổng không nhanh hơn, xem xét giảm phạm vi cache hoặc dùng mirror dependency gần runner hơn.

## 15. Ví dụ pipeline Buildx có cache tách biệt

Ví dụ shell khái niệm cho branch build:

~~~bash
BRANCH_CACHE="registry.example.com/team/orders-api:cache-$BRANCH_SLUG"
MAIN_CACHE="registry.example.com/team/orders-api:cache-main"

docker buildx build \
  --cache-from "type=registry,ref=$MAIN_CACHE" \
  --cache-from "type=registry,ref=$BRANCH_CACHE" \
  --cache-to "type=registry,ref=$BRANCH_CACHE,mode=max" \
  --tag "registry.example.com/team/orders-api:$GIT_SHA" \
  --push \
  .
~~~

BRANCH_SLUG phải được chuẩn hóa thành tên ref hợp lệ và không được chứa dữ liệu tùy ý có thể chèn shell. Trong PowerShell hoặc CI YAML, cú pháp biến sẽ khác. Job branch chỉ ghi cache branch của chính nó; job release tin cậy quản lý cache main theo một bước riêng.

### 15.1. Release build

~~~bash
docker buildx build \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:cache-main \
  --cache-from type=registry,ref=registry.example.com/team/orders-api:cache-release-candidate \
  --cache-to type=registry,ref=registry.example.com/team/orders-api:cache-release-candidate,mode=max \
  --tag registry.example.com/team/orders-api:1.4.2 \
  --push \
  .
~~~

Sau khi build, chạy test, scan, SBOM, provenance và signature verification theo policy. Chỉ promote cache candidate thành cache main khi job đạt yêu cầu và quyền ghi cache được kiểm soát.

### 15.2. Cache không được quyết định tag phát hành

Tag image release phải được tạo từ version/release policy và source revision, không lấy từ cache key. Cache reference không nên được dùng để deploy hoặc đưa vào runtime manifest.

## 16. Kiểm thử pipeline khi không có cache

Nên có một job định kỳ hoặc một loại pipeline kiểm tra clean build:

~~~text
Job A: build thường có cache
  - import cache
  - build image
  - test/scan

Job B: clean build
  - builder mới hoặc cache ID mới
  - không import layer cache
  - cache mount trống
  - build image
  - test/scan

So sánh:
  - source revision
  - base image digest
  - dependency inventory/SBOM
  - test results
  - runtime behavior
~~~

Clean build có thể chạy theo lịch, trên release candidate hoặc khi thay đổi Dockerfile/toolchain quan trọng. Không nhất thiết build sạch trong mọi commit nếu chi phí cao, nhưng phải có bằng chứng pipeline không phụ thuộc vào trạng thái cache tồn tại từ trước.

## 17. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Job mới không có cache | Runner/builder mới hoặc cache backend chưa cấu hình | Cấu hình external cache hoặc chấp nhận clean build |
| Cache hit nhưng dependency đã cũ | RUN layer được tái sử dụng dù repository từ xa đổi | Pin version, lockfile và có quy trình refresh |
| Hai branch ghi đè cache nhau | Dùng chung cache ref hoặc scope | Tách ref/scope theo branch và serialize promotion |
| Build sai khi cache bị xóa | Có đầu vào ẩn hoặc file chỉ tồn tại trong cache | Khai báo dependency và tạo artifact trong build graph |
| Build trên amd64 dùng cache arm64 | Cache key không phân biệt platform | Tách theo platform/architecture/toolchain |
| Package manager báo database lock | Nhiều build cập nhật cùng cache mount | Dùng sharing=locked hoặc cache riêng |
| Cache từ fork ảnh hưởng release | Trust boundary không tách | Chặn untrusted writer và tách namespace |
| Cache chứa token | Credential được lưu trong thư mục cache | Tách secret khỏi cache, rotate nếu đã lộ |
| Cache restore mất nhiều thời gian | Cache quá lớn hoặc backend chậm | Đo chi phí, thu hẹp dữ liệu cache |
| Clean build khác build thường | Đầu vào không cố định hoặc build không deterministic | Pin dependency, toolchain và điều tra khác biệt |
| --no-cache nhưng vẫn dùng dữ liệu cũ | Cache mount vẫn tồn tại | Dùng builder/cache ID sạch để kiểm tra cache mount |

## 18. Quy trình thiết kế cache an toàn

1. Liệt kê từng loại cache và công cụ sở hữu nó.
2. Xác định dữ liệu cache có ảnh hưởng trực tiếp tới artifact hay chỉ tăng tốc.
3. Khai báo source, version, lockfile, checksum và toolchain rõ ràng.
4. Tách layer cache, cache mount và CI cache theo semantics riêng.
5. Chọn cache key theo project, target, platform và trust domain.
6. Tách cache ref của branch/job để tránh writer cạnh tranh.
7. Dùng sharing=locked khi package manager cần tuần tự hóa truy cập.
8. Không lưu secret hoặc credential trong cache.
9. Chỉ cho job tin cậy ghi cache dùng bởi release.
10. Giữ test, scan, signing và policy check độc lập với cache.
11. Có cơ chế bỏ cache hỏng và build lại sạch.
12. Chạy clean build định kỳ để chứng minh cache không phải dependency.
13. Theo dõi hit rate, thời gian, dung lượng và lỗi cache.
14. Dọn cache theo retention mà không xóa nhầm release artifact.

## 19. Checklist trước khi phát hành

- Cache được xem là dữ liệu tối ưu hiệu năng, không phải nguồn chân lý.
- Build hoàn tất khi cache layer và cache mount đều rỗng.
- Source revision, base image, package version và toolchain được cố định.
- Lockfile và checksum được dùng để xác minh dependency.
- Layer cache và cache mount được phân biệt trong thiết kế.
- External cache ref/scope tách theo image, target và platform phù hợp.
- Job không tin cậy không thể ghi cache release.
- Cache mount dùng sharing mode phù hợp với công cụ.
- Cache không chứa secret, credential hoặc cấu hình nhạy cảm.
- Nhiều writer không cập nhật cùng cache ref không kiểm soát.
- Cache backend lỗi không làm bỏ qua test, scan hoặc signing.
- Có clean build định kỳ và so sánh với build cache-hit.
- Có retention và quy trình xóa cache hỏng.
- Artifact phát hành được xác định bằng digest và provenance, không bằng cache key.

## 20. Nguyên tắc kết luận

Chia sẻ cache giữa các job giúp giảm thời gian build image, nhưng cần tách đúng loại cache, chọn phạm vi và khóa cache phù hợp, xử lý ghi đồng thời và bảo vệ trust boundary. BuildKit layer cache, cache mount, registry cache và CI cache có semantics khác nhau; không giả định chúng được export, invalidation hoặc khóa theo cùng một cách.

Tính đúng của build phải độc lập với cache. Khai báo đầy đủ đầu vào, pin base image và dependency, dùng lockfile/checksum, giữ test và policy gate luôn chạy, đồng thời kiểm tra bằng clean build có cache rỗng. Cache hit chỉ là cơ hội tái sử dụng kết quả; nó không thay thế xác minh artifact, provenance hoặc bảo mật chuỗi cung ứng.
