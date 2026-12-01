# Ghim đầu vào và nhận diện nguyên nhân build không thể tái tạo

Trong chương **Build image, tối ưu cache và tổ chức multi-stage build**, bài học này giải thích cách cố định các đầu vào của quy trình build và tìm nguyên nhân khiến cùng một source code tạo ra image khác nhau ở những lần chạy khác nhau. Một image có thể build thành công nhưng chưa chắc tái tạo được: base image có thể thay đổi theo tag, dependency có thể được tải ở phiên bản mới, công cụ build có thể khác, hoặc bước build có thể phụ thuộc thời gian và trạng thái bên ngoài.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; phân biệt container với máy ảo; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Ghim đầu vào và truy vết nguyên nhân build không tái tạo được giúp tạo image đáng tin cậy, có thể kiểm tra và triển khai nhất quán.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt build thành công, build lặp lại được về chức năng và build tái tạo được về nội dung.
- Nhận diện các đầu vào có thể thay đổi như base image tag, package repository, dependency, toolchain, build context và platform.
- Ghim base image bằng digest và quản lý phiên bản của builder, Dockerfile frontend cùng công cụ build.
- Dùng lockfile, checksum và repository snapshot để cố định dependency.
- Kiểm soát biến môi trường, thời gian, locale, network và dữ liệu sinh tự động trong bước build.
- Phân biệt build cache với tính tái tạo; biết khi nào --no-cache và --pull hữu ích.
- Thu thập thông tin build và so sánh image để tìm nguồn khác biệt.
- Thiết kế quy trình build có đầu vào được khai báo, kiểm tra và lưu dấu vết.

## 1. Build tái tạo được nghĩa là gì?

Một quy trình build nhận đầu vào và tạo ra artifact. Với container image, đầu vào thường gồm source code, Dockerfile, build context, base image, dependency, công cụ build, cấu hình platform và các dữ liệu bên ngoài được tải trong quá trình build.

Có nhiều mức độ tái tạo:

| Mức độ | Ý nghĩa | Ví dụ |
|---|---|---|
| Build thành công | Một lần build hoàn tất và tạo image | docker build trả exit code 0 |
| Có thể build lại | Có thể chạy lại quy trình và nhận image chạy được | Hai lần build đều tạo ứng dụng hoạt động |
| Tương đương về chức năng | Image khác nhau về metadata hoặc byte nhưng cho hành vi ứng dụng tương đương | Timestamp khác nhưng binary hoạt động giống nhau |
| Tái tạo bit-for-bit | Cùng tập đầu vào được kiểm soát tạo ra artifact có nội dung byte giống nhau, thường có cùng digest | Image config và các layer có digest trùng nhau |

Mục tiêu cần đạt phụ thuộc use case. Với nhiều hệ thống, tái tạo chức năng và truy vết nguồn gốc đã là yêu cầu tối thiểu. Với supply chain bảo mật, phát hành có kiểm soát hoặc điều tra sự cố, khả năng tái tạo bit-for-bit giúp xác minh artifact có đúng là kết quả của source và toolchain đã khai báo hay không.

Một build không tái tạo được không nhất thiết là lỗi Docker. Nguyên nhân thường nằm trong đầu vào không được ghim hoặc bước build có phụ thuộc ngầm. Builder chỉ thực thi các instruction; nếu instruction tải dữ liệu mới nhất từ một repository thay đổi, kết quả có thể khác dù Dockerfile không đổi.

## 2. Xem quy trình build như một hàm có đầu vào rõ ràng

Có thể mô hình hóa build như sau:

~~~text
Image output = Build(
  source revision,
  build context,
  Dockerfile,
  base image digests,
  dependency lockfiles,
  package repository state,
  build tools,
  target platform,
  build arguments,
  environment and timestamps,
  external inputs
)
~~~

Nếu một trong các đầu vào thay đổi, image output có thể thay đổi. Vì vậy, chỉ lưu Dockerfile và source commit là chưa đủ để tái tạo một image trong mọi trường hợp.

Các nhóm đầu vào cần kiểm soát:

1. **Source:** commit, submodule, generated files, file permissions và trạng thái working tree.
2. **Base image:** repository, tag, digest, platform và image index.
3. **Dependency:** lockfile, phiên bản package, checksum và nguồn repository.
4. **Toolchain:** compiler, SDK, package manager, Dockerfile frontend, BuildKit và công cụ build.
5. **Build context:** chính xác các file được gửi cho builder và quy tắc .dockerignore.
6. **Môi trường:** OS/architecture, biến môi trường, locale, timezone, thời gian và cấu hình proxy.
7. **Nguồn bên ngoài:** URL tải binary, Git repository, package mirror, API hoặc dữ liệu được truy cập trong RUN.
8. **Output metadata:** timestamp, labels, image config, compression và provenance/attestation.

Quy trình tốt cần khai báo đầu vào quan trọng, ghim những đầu vào có thể thay đổi và lưu lại thông tin để người khác biết image được tạo từ đâu.

## 3. Ghim base image bằng digest

Một nguyên nhân phổ biến của build không tái tạo được là dùng base image với tag có thể thay đổi:

~~~dockerfile
FROM ubuntu:24.04
~~~

Tag ubuntu:24.04 là tên dễ đọc, nhưng registry có thể cập nhật tag để trỏ tới digest mới. Khi builder tải image ở hai thời điểm khác nhau, cùng Dockerfile có thể nhận filesystem nền khác nhau.

Có thể ghim base image bằng digest:

~~~dockerfile
FROM ubuntu:24.04@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Phải thay placeholder bằng digest thực lấy từ registry đáng tin cậy. Khi dùng tag kết hợp digest, tag giúp người đọc nhận biết phiên bản dự kiến, còn digest xác định chính xác nội dung manifest được tham chiếu.

Kiểm tra thông tin image:

~~~bash
docker buildx imagetools inspect ubuntu:24.04
docker image inspect ubuntu:24.04
~~~

Với Dockerfile nhiều stage, cần ghim base image ở từng stage:

~~~dockerfile
FROM golang:1.23@sha256:GO_IMAGE_DIGEST AS build
WORKDIR /src
COPY . .
RUN go build -o /out/service ./cmd/service

FROM gcr.io/distroless/static-debian12@sha256:RUNTIME_IMAGE_DIGEST AS runtime
COPY --from=build /out/service /service
ENTRYPOINT ["/service"]
~~~

Các chuỗi digest ở ví dụ là chỗ thay thế, không phải digest hợp lệ để copy dùng trực tiếp. Cần lấy digest thực cho đúng repository và platform.

Nếu dùng COPY --from=nginx:... hoặc image nguồn bên ngoài trong stage, nguồn đó cũng là đầu vào và cần được ghim. Không chỉ ghim stage cuối cùng rồi bỏ qua các image tham chiếu khác.

### Digest của image đơn nền tảng và image index

Một tag đa nền tảng có thể trỏ đến OCI image index hoặc Docker manifest list, trong đó mỗi platform có manifest riêng. Digest của index khác digest của manifest linux/amd64 hoặc linux/arm64.

Khi ghim digest, cần biết muốn cố định:

- Image index để giữ tập platform được công bố.
- Manifest của một platform cụ thể để cố định image cho kiến trúc đích.

Nếu pipeline chỉ chạy trên linux/amd64, có thể chỉ định rõ platform khi build và xác minh manifest tương ứng. Nếu phát hành đa nền tảng, cần kiểm tra index và từng manifest con.

## 4. Ghim phiên bản Dockerfile frontend, BuildKit và toolchain

Dockerfile có thể chọn frontend bằng chỉ thị syntax:

~~~dockerfile
# syntax=docker/dockerfile:1
~~~

Chỉ thị này giúp chọn phiên bản Dockerfile frontend. Tag frontend cũng là một tham chiếu có thể được cập nhật. Khi yêu cầu tái tạo nghiêm ngặt, cần quản lý phiên bản frontend và builder theo chính sách đã định, thay vì để môi trường build tự chọn một phiên bản không được ghi nhận.

BuildKit là builder thực thi build graph và cache. Phiên bản BuildKit, driver và cấu hình builder có thể ảnh hưởng đến tính năng, cách xuất artifact và metadata. Ghi nhận thông tin builder:

~~~bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker version
~~~

Ngoài Docker/BuildKit, cần ghim các toolchain chạy bên trong image build:

- Compiler và linker.
- JDK, .NET SDK, Go toolchain, Node.js hoặc Python.
- Package manager và plugin.
- Công cụ sinh code, minifier, bundler hoặc tài liệu.
- Công cụ đóng gói và nén artifact.

Ví dụ với Go:

~~~dockerfile
FROM golang:1.23.4@sha256:GO_IMAGE_DIGEST AS build
WORKDIR /src

COPY go.mod go.sum ./
RUN go mod download

COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/api ./cmd/api
~~~

Ví dụ này cố định phiên bản Go và dùng go.sum để xác minh module. Để tái tạo chặt chẽ hơn, cần ghim digest image chứa toolchain, giữ module proxy đáng tin cậy và kiểm soát dependency cùng build flags.

Không nên dùng các tag trôi nổi như golang:latest, node:current hoặc python:3 trong quy trình phát hành cần tái tạo chính xác.

## 5. Ghim dependency bằng lockfile và checksum

Dependency là nguồn biến động rất phổ biến. Nếu Dockerfile tải package theo khoảng phiên bản hoặc tên package không có version, lần build sau có thể nhận bản mới.

Ví dụ không ổn định:

~~~dockerfile
RUN npm install
RUN pip install requests
RUN apt-get update && apt-get install -y curl
~~~

Các lệnh này không tự mô tả đầy đủ phiên bản dependency. Kết quả có thể thay đổi theo thời điểm, trạng thái registry và dependency bắc cầu.

### Node.js: dùng lockfile và npm ci

Giữ package-lock.json trong source và dùng:

~~~dockerfile
COPY package.json package-lock.json ./
RUN npm ci
~~~

npm ci cài theo lockfile và phù hợp với build tự động. Cần cố định phiên bản Node.js và npm trong toolchain; thay đổi lockfile phải được review cùng thay đổi package.

### Python: pin version và kiểm tra hash

Một file requirements có thể ghi phiên bản cụ thể:

~~~text
requests==2.32.3
urllib3==2.2.3
~~~

Để xác minh nội dung package, có thể tạo lockfile chứa hash và cài bằng:

~~~bash
pip install --require-hashes -r requirements.lock
~~~

Chỉ pin version có thể chưa đủ nếu nguồn package cho phép thay artifact dưới cùng tên/version hoặc dependency bắc cầu chưa được khóa. Hash giúp xác nhận nội dung package tải về khớp với artifact đã được phê duyệt.

### Java/Maven: tránh version động

Ưu tiên version cố định và dependency management được kiểm soát. Tránh version range và SNAPSHOT trong build phát hành nếu cần kết quả ổn định. Giữ wrapper và cấu hình plugin có version:

~~~bash
./mvnw -B -ntp verify
~~~

Maven Wrapper giúp chọn phiên bản Maven nhất quán, nhưng vẫn cần ghim JDK, plugin, dependency và repository. Với Gradle, dùng Gradle Wrapper và dependency locking/verification khi phù hợp.

### Hệ điều hành: package repository có thể thay đổi

Ví dụ:

~~~dockerfile
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*
~~~

Đặt apt-get update và apt-get install trong cùng một instruction giúp tránh cache cũ của danh sách package. Tuy nhiên, cách này **không tự bảo đảm tái tạo bit-for-bit**: package repository có thể cập nhật phiên bản và dependency bắc cầu.

Để cố định đầu vào, cần dùng repository snapshot có thời điểm xác định hoặc mirror nội bộ bất biến, ghim version package và ghi nhận metadata của repository. Phải kiểm tra package version cùng dependency bắc cầu, không chỉ package trực tiếp.

## 6. Kiểm soát các binary hoặc source tải từ Internet

Một lệnh tải binary trực tiếp từ URL có thể nhận nội dung khác ở lần build sau nếu file tại URL được thay thế:

~~~dockerfile
RUN curl -fsSL https://example.com/tool/latest/tool.tar.gz -o /tmp/tool.tar.gz
~~~

URL latest không xác định nội dung cố định. Thay vào đó, dùng version cụ thể và xác minh checksum:

~~~dockerfile
ARG TOOL_VERSION=2.4.1
ARG TOOL_SHA256=REPLACE_WITH_APPROVED_SHA256

RUN curl -fsSLo /tmp/tool.tar.gz \
      "https://example.com/tool/$TOOL_VERSION/tool-linux-amd64.tar.gz" \
    && echo "$TOOL_SHA256  /tmp/tool.tar.gz" | sha256sum -c - \
    && tar -xzf /tmp/tool.tar.gz -C /usr/local/bin \
    && rm /tmp/tool.tar.gz
~~~

Checksum phải đến từ nguồn tin cậy hoặc metadata phát hành đã được xác minh. Nếu tải từ Git, nên ghim commit SHA đầy đủ thay vì branch như main hoặc tag có thể bị thay đổi. Với Git submodule, cần ghi nhận commit của từng submodule.

Nếu công cụ hỗ trợ chữ ký số, xác minh chữ ký và nguồn phát hành bên cạnh checksum. Checksum chứng minh file tải về trùng với hash được cung cấp; nó không tự chứng minh hash đó đến từ nhà phát hành đáng tin cậy.

## 7. Ghim build context và source revision

Cùng Dockerfile nhưng build context khác có thể tạo image khác. Build context có thể chứa:

- Source code chưa commit.
- File được sinh bởi bước trước.
- File cấu hình cục bộ.
- File có quyền thực thi hoặc metadata khác.
- Git submodule ở commit khác.
- File bị thêm hoặc loại bỏ bởi .dockerignore.

Trong CI, nên checkout một commit xác định và build từ working tree sạch. Ghi lại commit SHA:

~~~bash
git rev-parse HEAD
git status --short
git submodule status
~~~

Nếu git status --short có thay đổi chưa commit, cần xác định những file đó có thuộc build context hay không. Một build từ máy developer có file sinh cục bộ có thể khác build từ CI dù commit giống nhau.

.dockerignore cũng là một phần của đầu vào build. Thay đổi file này có thể làm file được đưa vào hoặc loại khỏi context, ảnh hưởng cache và output. Không dùng quy tắc ignore quá rộng mà không kiểm tra.

Nên lưu dấu vết của context bằng commit SHA, trạng thái submodule, hash của các file sinh tự động và thông tin build. Khi cần mức kiểm soát cao, tạo context từ source archive hoặc checkout sạch theo quy trình chuẩn.

## 8. Cố định platform và môi trường thực thi

Image có thể khác nhau theo OS và CPU architecture. Build trên linux/amd64 và linux/arm64 có thể tạo binary, package hoặc layer khác nhau. Nếu không chỉ định platform, builder có thể dùng platform mặc định của môi trường.

Chỉ định rõ platform:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag example/api:repro-test \
  --load \
  .
~~~

Với multi-platform:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:1.2.0 \
  --push \
  .
~~~

Cần ghi nhận:

- Platform đích.
- Platform của builder.
- Có dùng QEMU/emulation hay native builder không.
- Phiên bản compiler và toolchain cho từng platform.
- Các dependency có binary native hay không.

Build bằng QEMU có thể khác build native do môi trường thực thi và toolchain. Nếu cần so sánh chính xác, hãy chạy trên builder cùng platform hoặc ghi nhận rõ cấu hình emulation.

Ngoài architecture, các biến môi trường như LANG, LC_ALL, TZ, umask và cấu hình timezone có thể ảnh hưởng đến thứ tự sắp xếp, encoding, định dạng ngày giờ hoặc file sinh ra. Nên đặt giá trị rõ ràng thay vì dựa vào mặc định của host.

Ví dụ:

~~~dockerfile
ENV LANG=C.UTF-8 \
    LC_ALL=C.UTF-8 \
    TZ=UTC
~~~

Cần bảo đảm image có dữ liệu timezone phù hợp nếu ứng dụng phụ thuộc vào timezone database. Chỉ đặt biến TZ không tự cài hoặc cập nhật dữ liệu timezone.

## 9. Kiểm soát timestamp và dữ liệu sinh theo thời gian

Một nguyên nhân khó nhận diện là build output chứa timestamp của thời điểm chạy. Ví dụ:

~~~dockerfile
RUN date -u > /app/build-time.txt
~~~

Mỗi lần build sẽ ghi một nội dung khác, khiến layer và image thay đổi. Công cụ đóng gói cũng có thể lưu thời gian sửa file, thời gian archive hoặc metadata được sinh trong quá trình build.

Một số dự án hỗ trợ biến SOURCE_DATE_EPOCH để chuẩn hóa timestamp. Có thể lấy timestamp của commit:

~~~bash
export SOURCE_DATE_EPOCH="$(git log -1 --format=%ct)"
docker buildx build \
  --build-arg SOURCE_DATE_EPOCH="$SOURCE_DATE_EPOCH" \
  --tag example/api:repro-test \
  --load \
  .
~~~

Dockerfile cần khai báo ARG nếu build step sử dụng biến này:

~~~dockerfile
ARG SOURCE_DATE_EPOCH
~~~

BuildKit có thể sử dụng SOURCE_DATE_EPOCH cho một số metadata và quy trình; các công cụ tạo binary, archive hoặc package bên trong image cũng phải hỗ trợ biến này hoặc có tùy chọn chuẩn hóa timestamp riêng. Chỉ truyền biến mà không có công cụ nào sử dụng thì không làm mọi file trở nên deterministic.

Tránh sinh dữ liệu theo thời gian thực trong image nếu không cần. Nếu cần lưu thời điểm build để truy vết, hãy cân nhắc đặt nó trong provenance/attestation hoặc metadata phát hành tách biệt, vì timestamp thay đổi có thể làm digest image khác nhau.

## 10. Build argument, environment và secret có thể làm thay đổi output

ARG và ENV có vai trò khác nhau:

- ARG cung cấp giá trị trong quá trình build.
- ENV đặt biến môi trường trong image và có thể được kế thừa khi container chạy.

Nếu build phụ thuộc ARG, cần ghi lại giá trị được truyền. Ví dụ:

~~~dockerfile
ARG APP_VERSION
RUN ./build.sh --version "$APP_VERSION"
~~~

Nếu pipeline truyền APP_VERSION khác nhau, output có thể khác dù source không đổi. Các build argument dùng để chọn dependency hoặc feature phải được lưu trong metadata build.

Không dùng ARG hoặc ENV để truyền secret. Secret có thể bị lưu trong layer, build history hoặc metadata. Với BuildKit, dùng secret mount:

~~~dockerfile
# syntax=docker/dockerfile:1.7
RUN --mount=type=secret,id=package_token \
    ./download-private-dependencies.sh
~~~

Build command:

~~~bash
docker buildx build \
  --secret id=package_token,src=./package-token.txt \
  --tag example/api:1.0 \
  .
~~~

Secret mount tránh đưa secret trực tiếp vào layer theo cách thông thường, nhưng script vẫn có thể vô tình ghi secret ra file hoặc log. Nếu nội dung dependency tải về thay đổi theo quyền hoặc trạng thái secret, kết quả build vẫn có thể thay đổi. Hãy ghim dependency và ghi nhận phiên bản secret hoặc policy truy cập, không ghi giá trị bí mật vào log.

## 11. Phân biệt build cache với tính tái tạo

Build cache là cơ chế tối ưu thời gian. Builder có thể bỏ qua một instruction nếu xác định đầu vào liên quan không thay đổi và có kết quả cache phù hợp.

Cache không phải nguồn chân lý về tính tái tạo:

- Cache hit không chứng minh các đầu vào bên ngoài được ghim.
- Cache miss không bảo đảm output giống lần trước.
- Đặt tag mới không buộc builder chạy lại các instruction.
- --no-cache không làm package repository hoặc URL bên ngoài trở nên bất biến.
- --pull có thể cập nhật base image khi dùng tag mutable, làm output thay đổi.

Hai tùy chọn thường bị nhầm:

~~~bash
# Bỏ qua build cache
docker build --no-cache -t example/api:check .

# Kiểm tra/tải image nền theo pull policy
docker build --pull -t example/api:check .

# Kết hợp cả hai khi cần chẩn đoán
docker build --pull --no-cache -t example/api:check .
~~~

Nếu base image được ghim bằng digest, --pull có thể tải nội dung tương ứng digest đó nhưng không làm digest đổi sang nội dung khác. Nếu base image dùng tag mutable, --pull có thể nhận bản mới hơn.

Khi chẩn đoán, hãy chạy thử cả build có cache và không cache, nhưng không kết luận chỉ từ một kết quả. Cần kiểm tra đầu vào và layer nào thay đổi. Cache có thể che việc một bước phụ thuộc dữ liệu ngoài không được ghim, nhưng xóa cache không sửa nguyên nhân đó.

## 12. Nguồn gây build không tái tạo được

Bảng dưới đây tổng hợp các nguyên nhân phổ biến và cách kiểm tra:

| Nguồn biến động | Dấu hiệu | Cách kiểm soát |
|---|---|---|
| Base image dùng tag mutable | Build ở thời điểm khác có filesystem nền khác | Ghim digest cho từng stage |
| Package repository thay đổi | Cùng lệnh cài package nhận phiên bản khác | Snapshot repository, pin version và dependency bắc cầu |
| Dependency không có lockfile | Phiên bản hoặc cây dependency thay đổi | Lockfile, checksum/hash verification |
| URL tải binary không cố định | File tải về thay đổi theo thời gian | Version cụ thể, checksum và chữ ký |
| Git branch hoặc tag thay đổi | Source bên ngoài thay đổi dù Dockerfile không đổi | Ghim commit SHA |
| Build context không sạch | Máy developer và CI có file khác nhau | Checkout sạch, kiểm tra status, kiểm soát generated files |
| Toolchain không cố định | Compiler hoặc package manager tạo output khác | Pin image/toolchain và wrapper |
| Platform khác nhau | Binary hoặc package khác theo architecture | Chỉ định --platform, builder và emulation rõ ràng |
| Timestamp hoặc random data | Image thay đổi sau mỗi lần build | Chuẩn hóa timestamp, seed và thứ tự sinh file |
| Locale/timezone mặc định | Nội dung sinh ra khác theo host | Đặt LANG, LC_ALL, TZ rõ ràng |
| Biến môi trường hoặc build args ẩn | Build local khác CI | Khai báo và lưu mọi giá trị ảnh hưởng output |
| Network/API trong RUN | Kết quả phụ thuộc trạng thái dịch vụ bên ngoài | Vendoring, snapshot, checksum hoặc tắt network ở bước build |
| Dockerfile frontend/BuildKit thay đổi | Cache, metadata hoặc output khác | Ghi nhận và quản lý phiên bản builder/frontend |
| Metadata/provenance/compression | Manifest hoặc digest khác dù filesystem tương tự | So sánh config/layer digest và chuẩn hóa output policy |

## 13. Quy trình chẩn đoán khi hai lần build cho kết quả khác nhau

Khi cùng source revision tạo image khác digest, nên điều tra theo thứ tự từ đầu vào đến output:

### Bước 1: xác nhận source và build context

~~~bash
git rev-parse HEAD
git status --short
git submodule status
~~~

So sánh commit, submodule, generated files và .dockerignore. Nếu context khác, hãy xử lý sự khác biệt trước khi so sánh builder.

### Bước 2: kiểm tra Dockerfile và base image

Tìm tất cả chỉ thị FROM, COPY --from, ADD dùng URL/Git và các lệnh RUN tải dữ liệu. Xác định tag nào mutable, digest nào đã được ghim và platform nào được chọn.

### Bước 3: kiểm tra dependency

Xem lockfile có được commit không, package version có chính xác không, repository có snapshot không và công cụ cài dependency có được cố định không. Kiểm tra dependency bắc cầu, không chỉ package trực tiếp.

### Bước 4: kiểm tra builder và môi trường

~~~bash
docker version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
~~~

So sánh BuildKit, driver, platform, OS/architecture, build args, environment, locale và timezone giữa hai môi trường.

### Bước 5: so sánh build có và không có cache

~~~bash
docker buildx build --no-cache --platform linux/amd64 --load -t example/api:rebuild-a .
~~~

Chạy lại với cùng đầu vào và tag tạm khác. Nếu kết quả thay đổi, kiểm tra các bước có timestamp, tải network hoặc dữ liệu động. Không dùng tag khác làm bằng chứng nội dung khác nhau; cần so sánh image ID, config và layer digest.

### Bước 6: xác định phần nào khác nhau

Có thể xem thông tin image:

~~~bash
docker image inspect \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}} CREATED={{.Created}}' \
  example/api:rebuild-a
~~~

Image ID của Docker là digest của image configuration, không phải digest của manifest registry. Để kiểm tra manifest và digest đã push:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:rebuild-a
~~~

Nếu image config digest khác, so sánh config metadata, history, timestamps, environment, labels và entrypoint. Nếu config giống nhưng manifest digest khác, xem xét manifest annotations, compression, media type, provenance hoặc cách export. Với layer digest khác, tìm layer tương ứng và kiểm tra file hoặc command tạo ra layer đó.

### Bước 7: loại bỏ phụ thuộc ngầm

Thay URL mutable bằng version và checksum, pin base image, thêm lockfile, chuẩn hóa timestamp, cố định platform và đưa mọi tham số ảnh hưởng output thành input có ghi nhận. Sau đó build lại trong môi trường sạch.

## 14. Ví dụ Dockerfile có đầu vào được ghim rõ ràng

Ví dụ sau minh họa một Dockerfile Go. Các digest cần thay bằng giá trị thực đã xác minh:

~~~dockerfile
# syntax=docker/dockerfile:1.7

FROM golang:1.23.4@sha256:GO_BUILDER_DIGEST AS build
WORKDIR /src

ENV CGO_ENABLED=0 \
    GOOS=linux

COPY go.mod go.sum ./
RUN go mod download

COPY . .
ARG SOURCE_DATE_EPOCH
RUN go build \
    -trimpath \
    -ldflags="-buildid=" \
    -o /out/api \
    ./cmd/api

FROM gcr.io/distroless/static-debian12@sha256:RUNTIME_IMAGE_DIGEST AS runtime
COPY --from=build /out/api /api
USER 65532:65532
ENTRYPOINT ["/api"]
~~~

Các điểm kiểm soát trong ví dụ:

- Base image của cả build stage và runtime stage được ghim bằng digest.
- Phiên bản Go được chỉ định rõ trong tag và digest.
- go.mod và go.sum được dùng để khóa module.
- Build context được kiểm soát bởi source revision và .dockerignore.
- Binary được build với -trimpath để giảm đường dẫn máy build trong output.
- Runtime stage chỉ chứa binary cần chạy, không mang theo compiler.

SOURCE_DATE_EPOCH được khai báo để có thể truyền timestamp chuẩn hóa nếu các bước build hoặc công cụ sử dụng nó. Ví dụ này không tự bảo đảm mọi output bit-for-bit; vẫn cần xác minh toolchain, module proxy, builder, digest thực, platform và metadata.

## 15. Ghi nhận provenance và metadata của build

Để có thể điều tra image sau này, nên lưu metadata gắn với lần build:

| Metadata | Giá trị cần ghi |
|---|---|
| Source revision | Commit SHA và submodule commits |
| Build context | Nguồn context, trạng thái checkout và hash dữ liệu sinh |
| Dockerfile | Đường dẫn và nội dung/version |
| Base images | Repository, platform và digest từng stage |
| Dependencies | Lockfile hash và repository snapshot |
| Toolchain | Docker CLI, BuildKit, frontend, compiler và package manager |
| Build parameters | Build args không nhạy cảm, target và platform |
| Output | Repository, tag, image/config digest và manifest digest |
| Thời gian | Thời điểm build và SOURCE_DATE_EPOCH nếu dùng |
| Provenance | Attestation hoặc metadata do pipeline tạo, nếu có |

BuildKit có thể tạo provenance attestation tùy phiên bản và cấu hình. Attestation giúp mô tả nguồn gốc và quy trình tạo artifact; nó không tự làm build deterministic. Cần kiểm tra policy của builder và registry để biết attestation được xuất, lưu hoặc gắn với image như thế nào.

Không ghi secret vào provenance, build log hoặc labels. Chỉ lưu định danh an toàn, version hoặc reference cần thiết để truy vết.

## 16. Thiết kế build hermetic hơn

Một build hermetic là build chỉ sử dụng những đầu vào được khai báo và kiểm soát, thay vì âm thầm truy cập trạng thái bên ngoài. Mức hermetic có thể tăng dần:

1. Ghim base image và toolchain.
2. Dùng lockfile và xác minh hash dependency.
3. Dùng package mirror hoặc snapshot repository.
4. Kiểm soát source, submodule và generated files.
5. Truyền rõ build args và environment.
6. Chuẩn hóa timestamp, locale, timezone và random seed khi công cụ hỗ trợ.
7. Hạn chế network ở các bước không cần tải dữ liệu.
8. Lưu provenance và digest của artifact.

BuildKit hỗ trợ giới hạn network cho một instruction:

~~~dockerfile
RUN --network=none ./build-from-vendored-dependencies.sh
~~~

Cách này phù hợp khi mọi dependency đã được tải hoặc vendored trước đó. Nếu bước build vẫn cần package repository hoặc gọi API, tắt network sẽ làm build thất bại; khi đó hãy thiết kế bước fetch riêng với version và checksum, sau đó build offline từ dữ liệu đã cố định.

Hermetic build giảm phụ thuộc môi trường, nhưng không tự bảo đảm an toàn hay đúng chức năng. Cần kiểm tra tính toàn vẹn của input, nguồn phát hành, quyền truy cập và chất lượng artifact.

## 17. Checklist trước khi công bố image

- [ ] Source revision và submodule được xác định rõ.
- [ ] Working tree sạch; generated files và build context được kiểm soát.
- [ ] Mọi base image trong tất cả stage đã được ghim digest.
- [ ] Dockerfile frontend, BuildKit và toolchain có version được ghi nhận.
- [ ] Dependency lockfile được commit và được dùng trong build.
- [ ] Package repository hoặc mirror có trạng thái được kiểm soát.
- [ ] Binary tải ngoài được xác minh bằng checksum/chữ ký.
- [ ] Platform, architecture và chế độ emulation được xác định.
- [ ] Build args và environment ảnh hưởng output được khai báo.
- [ ] Timestamp, locale và timezone được chuẩn hóa khi cần.
- [ ] Secret không bị ghi vào image, layer hoặc log.
- [ ] Build cache được xem như tối ưu, không phải nguồn bảo đảm tính tái tạo.
- [ ] Image config, layer digest và registry manifest digest được ghi nhận.
- [ ] Smoke test và kiểm tra artifact đã hoàn tất.
- [ ] Provenance hoặc metadata build được lưu cùng release record.

## Những nhầm lẫn thường gặp

### Dùng tag version nghĩa là đã ghim base image

Tag có thể được cập nhật. Muốn cố định nội dung image nền, hãy dùng digest và xác định platform tương ứng.

### Có lockfile là build chắc chắn tái tạo được

Lockfile khóa một phần dependency. Vẫn cần kiểm soát package manager, toolchain, repository, base image, source, platform và timestamp.

### --no-cache làm build luôn tái tạo được

--no-cache chỉ yêu cầu builder không dùng cache cho các bước build. Nó không cố định URL, package repository, base image tag hoặc dữ liệu động.

### --pull luôn làm build đáng tin cậy hơn

--pull kiểm tra/tải image nền theo pull policy. Với tag mutable, nó có thể làm đầu vào thay đổi; với digest cố định, nội dung được xác định rõ hơn.

### Hai image có tag giống nhau thì nội dung giống nhau

Tag là tham chiếu có thể thay đổi. Cần so sánh digest hoặc metadata nội dung, không chỉ tên tag.

### Hai manifest digest khác nhau nghĩa là binary ứng dụng chắc chắn khác

Manifest có thể khác do metadata, compression, annotation hoặc provenance trong khi binary giống nhau. Cần so sánh config digest, layer digest và nội dung ở mức phù hợp.

### Build offline tự động đồng nghĩa an toàn

Tắt network giảm phụ thuộc bên ngoài trong bước build, nhưng input đã tải vẫn cần được xác minh nguồn gốc, checksum và quyền truy cập.

## Tự kiểm tra

1. Vì sao FROM ubuntu:24.04 có thể tạo image khác ở hai thời điểm dù Dockerfile không đổi?
2. Digest khác tag ở điểm nào và cần ghim digest cho những stage nào trong Dockerfile multi-stage?
3. Lockfile và checksum bổ sung hai lớp kiểm soát nào cho dependency?
4. Vì sao apt-get update && apt-get install trong cùng một RUN vẫn chưa bảo đảm build tái tạo bit-for-bit?
5. --pull và --no-cache khác nhau như thế nào?
6. Những nguồn nào trong build context có thể khiến máy developer và CI tạo image khác nhau?
7. SOURCE_DATE_EPOCH hỗ trợ điều gì và vì sao chỉ truyền biến này chưa đủ?
8. Nếu hai lần build có manifest digest khác nhưng layer digest giống nhau, cần kiểm tra metadata nào?
9. Hãy thiết kế quy trình build hermetic hơn cho ứng dụng dùng package manager và tải một binary bên ngoài.
10. Những metadata nào cần lưu để truy vết image đã phát hành về source revision và toolchain?

Khi ghim được base image, dependency, toolchain, build context, platform và các nguồn dữ liệu bên ngoài, người học có thể giảm biến động giữa các lần build và chẩn đoán có hệ thống khi image đầu ra không tái tạo được.

