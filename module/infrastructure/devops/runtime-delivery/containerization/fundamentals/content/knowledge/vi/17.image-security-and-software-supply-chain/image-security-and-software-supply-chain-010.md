# Khắc phục lỗ hổng bằng rebuild image và thay container đang chạy

> **Chương:** An toàn image và nền tảng chuỗi cung ứng phần mềm

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Image là đơn vị đóng gói phần mềm được dùng để tạo container. Khi image chứa hệ điều hành nền, thư viện hoặc dependency có lỗ hổng, cần tạo image mới đã được vá, kiểm tra image đó và thay các container đang chạy bằng container được tạo từ image mới.

Một container đang chạy không tự nhận bản vá chỉ vì gói phần mềm đã được cập nhật trên máy host hoặc registry. Container sử dụng filesystem và cấu hình được tạo từ image cùng writable layer riêng. Cách khắc phục có thể kiểm soát và lặp lại là xác định thành phần bị ảnh hưởng, cập nhật nguồn gốc hoặc dependency trong quy trình build, dựng image mới, quét lại image cuối, phát hành một phiên bản bất biến, triển khai container mới rồi xác minh phiên bản thực tế đang phục vụ traffic.

## 1. Hiểu đúng phạm vi của việc vá image

Một lỗ hổng có thể xuất hiện ở nhiều lớp của image:

- **Base image:** hệ điều hành tối giản, runtime hoặc thư viện nền như libc, OpenSSL, zlib.
- **OS packages:** gói cài bằng apt, apk, dnf hoặc package manager tương ứng.
- **Application dependencies:** thư viện npm, Maven/Gradle, pip, NuGet, Go modules và các dependency gián tiếp.
- **Build tools:** compiler, package manager hoặc công cụ chỉ dùng trong build stage.
- **Application artifact:** binary, framework hoặc thành phần do đội phát triển đóng gói.
- **Image configuration:** user, entrypoint, quyền file, capability hoặc cấu hình có thể làm tăng tác động của lỗ hổng.

Scanner thường gắn kết quả với package name, phiên bản, distro, layer và mã CVE. Cần đọc chi tiết finding để biết package nằm trong final image hay chỉ tồn tại ở build stage, có phiên bản vá hay chưa và ứng dụng có thực sự sử dụng thành phần đó không.

Không phải mọi finding đều có cùng mức độ rủi ro. Hãy đánh giá:

- Mức độ nghiêm trọng và điểm CVSS nếu có.
- Khả năng khai thác thực tế và điều kiện cần để khai thác.
- Thành phần có được đưa vào runtime hay chỉ nằm trong build stage.
- Service có phơi bày chức năng hoặc cổng liên quan không.
- Có bản vá chính thức hoặc phiên bản thay thế không.
- Việc nâng phiên bản có ảnh hưởng tương thích hay yêu cầu migration không.
- Image có được triển khai ở production, staging hay chỉ dùng trong lab.

Mục tiêu là xử lý finding có căn cứ và tạo bằng chứng rằng image mới không còn chứa phiên bản package bị ảnh hưởng. Không nên chỉ xóa dòng cảnh báo khỏi báo cáo scanner.

## 2. Luồng xử lý từ phát hiện đến thay container

Quy trình tổng quát:

```mermaid
flowchart TD
    A["Phát hiện CVE trong image"] --> B["Xác định image, package và mức ảnh hưởng"]
    B --> C["Chọn bản vá hoặc phiên bản thay thế"]
    C --> D["Cập nhật Dockerfile và dependency lock"]
    D --> E["Rebuild image mới"]
    E --> F["Scan image cuối và tạo SBOM"]
    F --> G{"Kết quả đạt chính sách?"}
    G -- "Không" --> C
    G -- "Có" --> H["Gắn tag bất biến và push registry"]
    H --> I["Triển khai container từ image mới"]
    I --> J["Kiểm tra health, logs, digest và traffic"]
    J --> K{"Hoạt động đúng?"}
    K -- "Không" --> L["Rollback về image đã biết tốt"]
    K -- "Có" --> M["Xác nhận khắc phục và lưu bằng chứng"]
```

Mỗi bước cần gắn với một image digest hoặc build identifier cụ thể. Điều này giúp xác định chính xác image nào đã được scan và image nào đang chạy.

Một bản vá chỉ được coi là triển khai hoàn tất khi container mới đã được tạo từ image đã xác minh và các instance cũ không còn tiếp tục phục vụ workload theo phạm vi phát hành.

## 3. Xác định image và container đang bị ảnh hưởng

Trước khi sửa, xác định container, service, image reference và digest hiện tại:

```bash
docker ps --no-trunc
docker inspect api-service
```

Xem image reference và image ID của container:

```bash
docker inspect --format \
  'Container={{.Name}} ImageRef={{.Config.Image}} ImageID={{.Image}}' \
  api-service
```

Xem image metadata:

```bash
docker image inspect orders-api:2.4
```

Một image tag có thể được trỏ sang image ID khác sau khi pull hoặc build. Vì vậy, tag như `orders-api:2.4` chưa đủ để chứng minh container đang dùng nội dung nào. Ghi lại image ID hoặc registry digest để đối chiếu trước và sau khi thay thế.

Nếu service chạy nhiều replica hoặc nhiều host, cần lập danh sách toàn bộ instance. Chỉ cập nhật một container trong khi các replica khác vẫn dùng image cũ sẽ để lại lỗ hổng trong một phần workload.

Có thể liệt kê container theo label Compose:

```bash
docker ps --filter label=com.docker.compose.service=api \
  --format "table {{.ID}}\t{{.Names}}\t{{.Image}}\t{{.Status}}"
```

Label là cách hữu ích để nhận diện container thuộc một service, nhưng cần kết hợp project name và môi trường để tránh nhầm staging với production.

## 4. Đọc kết quả vulnerability scan

Một báo cáo scan thường cung cấp:

| Trường | Ý nghĩa |
|---|---|
| Vulnerability ID | Mã định danh như CVE |
| Package | Gói bị ảnh hưởng |
| Installed version | Phiên bản có trong image |
| Fixed version | Phiên bản được nhà cung cấp đánh dấu đã vá, nếu có |
| Severity | Mức độ nghiêm trọng theo dữ liệu scanner |
| Target/layer | Image hoặc layer chứa package |
| Status | Trạng thái finding theo scanner |
| References | Advisory, changelog hoặc thông tin nhà cung cấp |

Ví dụ minh họa:

```text
Target: orders-api:2.4
Package: openssl
Installed: 3.0.11
Fixed: 3.0.13
Severity: HIGH
Vulnerability: CVE-20XX-YYYY
```

Các phiên bản và CVE trong ví dụ chỉ minh họa định dạng báo cáo. Khi xử lý thực tế, dùng advisory và fixed version từ nguồn chính thức của distro hoặc nhà cung cấp package.

Trước khi cập nhật:

1. Xác định package có thuộc final runtime image không.
2. Xác định package đến từ base image hay được cài trong Dockerfile.
3. Kiểm tra fixed version có sẵn trong repository đang dùng không.
4. Kiểm tra compatibility với runtime và ứng dụng.
5. Xác định image tag/digest đang triển khai.
6. Ghi lại kết quả scan ban đầu để so sánh sau rebuild.

Nếu scanner báo package không có fixed version, cần kiểm tra advisory mới nhất, cân nhắc thay package hoặc base image, giảm bề mặt tấn công và ghi nhận ngoại lệ có thời hạn theo chính sách tổ chức. Không tự gán trạng thái fixed chỉ vì package đã được rebuild.

## 5. Chọn cách khắc phục phù hợp

### 5.1. Cập nhật base image

Nếu package có lỗ hổng nằm trong base image, cập nhật base image lên phiên bản đã được nhà cung cấp vá.

Dockerfile ban đầu:

```dockerfile
FROM registry.example.com/base/debian-runtime@sha256:OLD_DIGEST
WORKDIR /app
COPY orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

Sau khi xác định tag base image đã chứa bản vá, cập nhật tham chiếu:

```dockerfile
FROM registry.example.com/base/debian-runtime@sha256:PATCHED_DIGEST
WORKDIR /app
COPY orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

Các chuỗi `OLD_DIGEST` và `PATCHED_DIGEST` là placeholder minh họa, cần thay bằng digest thực từ registry tin cậy. Với pipeline production, nên quản lý base image đã được kiểm tra và pin theo digest để build có thể tái lập. Khi cần nhận bản vá mới, cập nhật digest một cách có chủ đích, ghi lại thay đổi và rebuild.

Không nên giữ một digest cũ vô thời hạn chỉ vì build reproducible. Digest giúp cố định đầu vào; quy trình cập nhật bảo mật cần chủ động chuyển sang digest mới đã được kiểm tra.

### 5.2. Cập nhật OS packages trong image

Nếu Dockerfile tự cài package, cập nhật package trong cùng build stage và cùng layer với thao tác cài đặt để tránh giữ cache index không cần thiết.

Ví dụ với Debian/Ubuntu:

```dockerfile
FROM debian:bookworm-slim

RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY orders-api /app/orders-api
ENTRYPOINT ["/app/orders-api"]
```

Trong pipeline thực tế, cân nhắc pin repository snapshot hoặc package version theo yêu cầu tái lập, đồng thời có quy trình cập nhật định kỳ. Package manager và tên package phụ thuộc distro. Không chạy lệnh của Debian trên image Alpine hoặc ngược lại.

Nếu package nằm trong base image nhưng Dockerfile không cài package đó, cập nhật base image thường là bước chính. Việc chạy upgrade trong Dockerfile không thể vá package nếu repository không cung cấp phiên bản phù hợp hoặc package không nằm trong repository đang cấu hình.

### 5.3. Cập nhật application dependencies

Với dependency ứng dụng, cập nhật manifest và lockfile bằng công cụ của hệ sinh thái:

- Node.js: cập nhật `package.json` và `package-lock.json`, cài bằng `npm ci`.
- Python: cập nhật file requirements/lock, cài đúng phiên bản đã khóa và quét dependency.
- Java: cập nhật dependency trong Maven hoặc Gradle, refresh lock/dependency verification nếu dự án sử dụng.
- .NET: cập nhật package reference và lockfile nếu có.
- Go: cập nhật `go.mod` và `go.sum`.

Ví dụ Node.js:

```bash
npm update some-library
npm audit
npm test
```

Sau khi dependency được cập nhật, commit lockfile cùng thay đổi. Build trong CI nên dùng chế độ cài đặt dựa trên lockfile, ví dụ `npm ci`, để tránh kết quả khác nhau giữa máy developer và pipeline.

Không sửa trực tiếp package trong container đang chạy. Thay đổi phải được ghi trong source, manifest, lockfile hoặc Dockerfile để build sau có thể tái tạo.

### 5.4. Loại bỏ package không cần thiết

Nếu package chỉ được cài để build, không nên đưa nó vào final runtime image. Dùng multi-stage build để tách build tools khỏi runtime:

```dockerfile
FROM golang:1.23 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/orders-api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/orders-api /orders-api
USER nonroot:nonroot
ENTRYPOINT ["/orders-api"]
```

Ví dụ chỉ minh họa mô hình build và runtime stage. Cần chọn base image phù hợp với binary, chứng thư CA, timezone, thư viện native và yêu cầu vận hành. Nếu ứng dụng cần shared libraries, không thể tùy tiện chuyển sang static/distroless mà không kiểm tra runtime.

Giảm package trong final image giúp giảm bề mặt tấn công và số finding, nhưng không thay thế việc cập nhật các thành phần vẫn còn được sử dụng.

## 6. Tránh lỗi cache khiến image vẫn chứa package cũ

Docker build cache giúp build nhanh bằng cách tái sử dụng layer khi instruction và đầu vào không thay đổi. Tuy nhiên, nếu Dockerfile hoặc pipeline không làm mới base image và package metadata, image mới có thể vẫn chứa phiên bản cũ.

Một số nguyên nhân thường gặp:

- Base image tag chưa được pull lại.
- Dockerfile dùng digest cũ đã pin.
- Package index hoặc package repository không được refresh trong build.
- Dependency lockfile vẫn khóa phiên bản có lỗ hổng.
- CI tái sử dụng cache hoặc build output cũ.
- Scanner đang quét nhầm tag hoặc digest cũ.
- Pipeline build xong nhưng deploy lại tag khác.

Khi cần làm mới base image và kiểm tra build không tái sử dụng layer cache, có thể dùng:

```bash
docker build --pull --no-cache \
  -t orders-api:2.4.1 .
```

`--pull` yêu cầu kiểm tra và tải base image mới theo reference hiện tại. Nếu reference là digest cũ, pull vẫn lấy đúng digest cũ. `--no-cache` bỏ qua build cache của các layer trong lần build đó; nó không tự thay đổi dependency lockfile hoặc pin digest.

Trong pipeline thông thường, không nhất thiết phải tắt toàn bộ cache ở mọi lần build. Có thể dùng cache để tăng tốc nhưng phải có chính sách refresh base image, cập nhật dependency và quét artifact cuối.

## 7. Xây dựng image mới với tag rõ ràng

Không ghi đè một tag đang được production sử dụng nếu không có quy trình quản lý release rõ ràng. Tạo tag mới thể hiện phiên bản bản vá:

```bash
docker build \
  --pull \
  -t registry.example.com/orders/api:2.4.1 .
```

Hoặc gắn tag theo commit/build identifier:

```bash
docker build \
  --pull \
  -t registry.example.com/orders/api:git-a1b2c3d .
```

Tag bất biến theo quy ước tổ chức giúp đối chiếu source commit, build và image. Không dùng duy nhất `latest` làm định danh release vì tag có thể được di chuyển sang image khác.

Nếu pipeline dùng BuildKit/buildx:

```bash
docker buildx build \
  --pull \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/orders/api:2.4.1 \
  --push .
```

Lệnh này build cho hai kiến trúc và push manifest phù hợp lên registry. Chỉ chỉ định platform mà ứng dụng, base image và runner hỗ trợ. Nếu buildx dùng builder riêng, artifact có thể không xuất hiện trong local Docker image store; kiểm tra trực tiếp registry hoặc pull lại image để scan.

## 8. Quét image mới sau rebuild

Không suy ra image đã an toàn chỉ vì build thành công. Quét chính artifact sẽ được triển khai.

Ví dụ dùng Trivy:

```bash
trivy image --severity HIGH,CRITICAL \
  registry.example.com/orders/api:2.4.1
```

Hoặc dùng công cụ scan được tổ chức chuẩn hóa như Grype, Docker Scout hay scanner của registry. Tùy chọn và định dạng báo cáo khác nhau theo công cụ.

Sau scan, xác minh:

- Package bị ảnh hưởng đã được nâng lên fixed version.
- Finding cũ đã biến mất hoặc có trạng thái được giải thích.
- Không phát sinh finding nghiêm trọng mới do thay dependency.
- Scan đúng tag/digest vừa build.
- Final runtime image đã được quét, không chỉ build stage.
- Các platform image được triển khai đều được đánh giá.
- Báo cáo được lưu cùng build identifier hoặc release record.

Nếu scanner vẫn báo CVE sau rebuild, kiểm tra package version và distro metadata. Có thể package đã được vá bởi distro nhưng version string giữ nguyên và advisory được đánh dấu backport; hoặc scanner chưa có dữ liệu cập nhật. Xác minh với advisory chính thức và nhà cung cấp, lưu bằng chứng phù hợp thay vì tự bỏ qua finding.

## 9. Tạo SBOM và lưu bằng chứng build

SBOM (Software Bill of Materials) mô tả các package và thành phần có trong image. SBOM giúp đối chiếu xem package bị ảnh hưởng còn tồn tại ở phiên bản nào và hỗ trợ truy vấn khi một CVE mới được công bố.

Ví dụ tạo SBOM bằng Syft:

```bash
syft registry.example.com/orders/api:2.4.1 \
  -o cyclonedx-json=orders-api-2.4.1-sbom.json
```

Định dạng đầu ra phụ thuộc phiên bản công cụ. Có thể lưu SBOM, scan report, source commit, Dockerfile revision và image digest làm bằng chứng phát hành.

Một hồ sơ release nên có:

| Bằng chứng | Mục đích |
|---|---|
| Source commit | Xác định source đã build |
| Dockerfile và lockfile revision | Xác định cách đóng gói và dependency |
| Base image digest | Xác định nền tảng build |
| Build ID | Liên kết pipeline và artifact |
| Image tag và digest | Định danh artifact bất biến |
| SBOM | Liệt kê thành phần phần mềm |
| Vulnerability scan report | Bằng chứng kết quả kiểm tra |
| Test report | Bằng chứng kiểm tra chức năng |
| Deployment record | Xác định môi trường và container đã thay |

Nếu quy trình dùng provenance hoặc chữ ký image, phát hành và xác minh theo chính sách supply chain của tổ chức. Không coi chữ ký là bằng chứng rằng image không có lỗ hổng; chữ ký xác nhận nguồn gốc/tính toàn vẹn theo trust policy, còn scanner đánh giá thành phần.

## 10. Push image lên registry

Sau khi image đã được build và scan đạt chính sách, push tag đã chọn:

```bash
docker push registry.example.com/orders/api:2.4.1
```

Đăng nhập registry bằng cơ chế credential được quản lý an toàn. Không truyền token hoặc password trực tiếp trong command line, Dockerfile, build argument hoặc log CI. Dùng secret store hoặc cơ chế xác thực của runner.

Sau push, lấy digest từ registry hoặc pull image trên môi trường triển khai:

```bash
docker pull registry.example.com/orders/api:2.4.1
docker image inspect \
  --format '{{json .RepoDigests}}' \
  registry.example.com/orders/api:2.4.1
```

Digest có dạng `sha256:...` và xác định nội dung image/manifest. Với multi-platform image, digest của manifest index có thể tham chiếu đến manifest riêng theo kiến trúc. Ghi lại digest thực tế được runtime chọn trên từng node khi cần điều tra khác biệt platform.

Trong production, có thể triển khai bằng digest thay vì tag:

```text
registry.example.com/orders/api@sha256:REPLACE_WITH_VERIFIED_DIGEST
```

Dùng digest bảo đảm runtime lấy đúng artifact đã được scan và phát hành, ngay cả khi tag bị di chuyển sau đó.

## 11. Chuẩn bị thay container đang chạy

Trước khi thay container, kiểm kê cấu hình hiện tại:

- Image và digest.
- Environment và file cấu hình.
- Secrets và cách mount secret.
- Port mapping và địa chỉ bind.
- Network và alias.
- Volume/bind mount.
- CPU/memory limits.
- User, capability và security options.
- Restart policy.
- Health check.
- Entrypoint, command và working directory.
- Dependency, migration và yêu cầu tương thích dữ liệu.

Container mới phải được tạo với cấu hình tương đương hoặc thay đổi đã được phê duyệt. Chỉ thay image mà quên volume, secret, network hoặc resource limit có thể khiến ứng dụng khởi động sai hoặc làm lộ dữ liệu.

Không dựa vào writable layer của container cũ để lưu dữ liệu nghiệp vụ. Dữ liệu cần tồn tại qua lần recreate phải nằm trong volume hoặc storage ngoài container và có backup phù hợp.

Trước rollout, xác định:

1. Có bao nhiêu replica đang chạy?
2. Có load balancer hoặc reverse proxy để drain traffic không?
3. Thay container có gây downtime không?
4. Phiên bản mới có tương thích database schema hiện tại không?
5. Có cần chạy migration một lần không?
6. Có thể rollback về image cũ không?
7. Có đủ capacity để chạy tạm thời cả phiên bản cũ và mới không?

## 12. Thay container bằng Docker Compose

Với service được quản lý bằng Compose, cập nhật image reference trong Compose file hoặc biến môi trường đã dùng để chọn image tag/digest. Sau đó kiểm tra cấu hình hiệu lực:

```bash
docker compose config -q
```

Pull image mới:

```bash
docker compose pull api
```

Tạo lại container service từ image mới:

```bash
docker compose up -d --no-deps --force-recreate api
```

`--force-recreate` yêu cầu Compose tạo lại container ngay cả khi nó cho rằng cấu hình chưa thay đổi. `--no-deps` tránh khởi chạy hoặc thay đổi dependency của service; chỉ dùng khi dependency hiện tại đã sẵn sàng và không cần cập nhật. Nếu dependency cần thay đổi cùng release, bỏ tùy chọn này và triển khai theo kế hoạch phụ thuộc.

Có thể dùng tag/digest trong file Compose:

```yaml
services:
  api:
    image: registry.example.com/orders/api:2.4.1
    restart: unless-stopped
    ports:
      - "8080:8080"
```

Sau khi cập nhật file, chạy pull và up với đúng project name và các file `-f` đã dùng trong lần triển khai trước. Nếu project sử dụng profile hoặc override file, phải chọn đúng cấu hình đó.

Compose local thường recreate container của service và có thể gây gián đoạn traffic trong quá trình thay thế. Không mặc định xem `docker compose up` là rolling deployment không downtime. Với yêu cầu availability cao, cần thiết kế blue-green, proxy chuyển traffic hoặc dùng nền tảng điều phối hỗ trợ rolling update.

## 13. Thay container chạy trực tiếp bằng Docker CLI

Nếu container được tạo bằng `docker run`, cần tạo container mới với đầy đủ cấu hình. Không có lệnh thay image của container đang chạy tại chỗ; container mới phải được tạo từ image mới.

Quy trình đơn giản khi chấp nhận downtime:

1. Ghi lại cấu hình container cũ.
2. Pull image mới.
3. Dừng container cũ một cách graceful.
4. Xóa hoặc đổi tên container cũ sau khi đã xác định phương án rollback.
5. Tạo container mới với cùng volume, network, env, port và resource limit.
6. Kiểm tra health và logs.

Ví dụ minh họa:

```bash
docker pull registry.example.com/orders/api:2.4.1

docker stop --time 30 api-service
docker rename api-service api-service-old

docker run -d \
  --name api-service \
  --restart unless-stopped \
  --memory=512m \
  --cpus=1.0 \
  -p 8080:8080 \
  --env-file ./api.env \
  --network app-net \
  -v orders-data:/var/lib/orders \
  registry.example.com/orders/api:2.4.1
```

Các tham số trên chỉ là ví dụ. Trước khi chạy, đối chiếu cấu hình thật của container cũ. Không dùng `--env-file` nếu file không tồn tại hoặc chứa giá trị sai; bảo vệ file chứa secret bằng quyền truy cập phù hợp.

Nếu container mới cần dùng cùng host port `8080`, container cũ phải nhả port trước khi container mới bind. Vì vậy, cách thay trực tiếp này có thể gây downtime. Nếu muốn kiểm tra container mới trước khi chuyển traffic, dùng host port tạm khác hoặc network riêng rồi chuyển traffic qua proxy.

Giữ container cũ ở trạng thái stopped trong thời gian rollback được cho phép, nhưng phải có chính sách dọn dẹp rõ ràng. Container cũ không nên tiếp tục chạy song song nếu nó có thể ghi cùng database hoặc xử lý cùng queue gây xung đột.

## 14. Triển khai blue-green hoặc chuyển traffic qua proxy

Để giảm downtime, có thể chạy phiên bản mới ở một endpoint tạm thời rồi chuyển traffic sau khi kiểm tra.

Mô hình:

```mermaid
flowchart LR
    C["Client"] --> P["Reverse proxy"]
    P -->|Ban đầu| B["Blue: image cũ"]
    P -. "Sau khi xác minh" .-> G["Green: image mới"]
    G --> D["Database / shared services"]
    B --> D
```

Các bước:

1. Giữ phiên bản cũ đang phục vụ traffic.
2. Khởi chạy phiên bản mới trên port hoặc network riêng.
3. Kiểm tra health, startup, logs, metrics và khả năng kết nối dependency.
4. Chạy smoke test với traffic thử nghiệm hoặc route nội bộ.
5. Chuyển proxy/load balancer sang phiên bản mới.
6. Theo dõi latency, error rate, throughput và log.
7. Khi ổn định, drain và dừng phiên bản cũ.
8. Nếu có lỗi, chuyển proxy trở lại phiên bản cũ.

Blue-green yêu cầu đủ capacity cho hai phiên bản trong thời gian chuyển đổi. Database schema và message format phải tương thích để phiên bản cũ và mới có thể cùng tồn tại trong giai đoạn chuyển traffic.

Không chạy hai phiên bản cùng ghi một volume nếu ứng dụng không hỗ trợ truy cập đồng thời. Với database migration, ưu tiên mô hình expand-and-contract: thêm schema tương thích trước, triển khai ứng dụng mới, chuyển traffic, sau đó mới loại bỏ schema cũ trong release riêng.

## 15. Thay container trong hệ thống nhiều replica

Nếu service có nhiều replica, mục tiêu là bảo đảm tất cả replica cuối cùng đều chạy image digest đã được xác minh.

Với Compose, có thể xem replica:

```bash
docker compose ps api
```

Với mỗi container, kiểm tra image reference và image ID:

```bash
docker inspect --format \
  '{{.Name}} {{.Config.Image}} {{.Image}} {{.State.Status}}' \
  CONTAINER_ID
```

Trong nền tảng có rolling update, cấu hình rollout theo batch, giới hạn unavailable replica và health/readiness check. Mỗi batch cần:

- Tạo container/pod mới từ digest mới.
- Chờ readiness đạt.
- Chuyển traffic đến instance mới.
- Drain instance cũ.
- Kiểm tra error rate và latency.
- Tiếp tục batch tiếp theo nếu metric đạt tiêu chí.

Docker Compose trên một host không phải scheduler cluster có chính sách rolling update tương đương Kubernetes hoặc Swarm. Với Compose local, cần thiết kế proxy hoặc quy trình blue-green riêng nếu yêu cầu không downtime.

Sau rollout, kiểm tra tất cả replica, node và platform. Một container cũ còn chạy ở host ít được giám sát vẫn có thể tiếp tục xử lý request hoặc job.

## 16. Xác minh container mới thực sự đang chạy image đã vá

Sau khi recreate, kiểm tra trạng thái:

```bash
docker compose ps
docker compose logs --tail=100 api
```

Kiểm tra health status:

```bash
docker inspect --format \
  'Status={{.State.Status}} Health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}} Image={{.Image}}' \
  api-container
```

Tên container cần thay bằng tên thực tế. Nếu service có nhiều replica, kiểm tra từng container hoặc dùng lệnh phù hợp để tổng hợp.

Xác minh image reference và digest:

```bash
docker inspect --format \
  'Configured={{.Config.Image}} ImageID={{.Image}}' \
  api-container

docker image inspect --format \
  '{{json .RepoDigests}}' \
  registry.example.com/orders/api:2.4.1
```

Đối chiếu image ID/digest của container với artifact đã scan. Container có thể hiển thị tag mới trong cấu hình nhưng vẫn cần xác minh image ID thực tế và digest đã pull.

Kiểm tra ứng dụng:

- Health check chuyển sang healthy.
- Endpoint chính trả response đúng.
- Log không có lỗi startup hoặc lỗi dependency.
- Metrics latency/error rate không vượt ngưỡng.
- Worker nhận và hoàn tất job theo mong đợi.
- Database connection và schema tương thích.
- Port/network/volume hoạt động như trước.
- Security context như user, capability và read-only filesystem vẫn được giữ.

Sau đó quét lại image hoặc xác minh báo cáo scan gắn với đúng digest đã triển khai. Không quét tag đã bị di chuyển rồi mặc định rằng container cũ đang dùng image mới.

## 17. Kiểm tra container cũ và dọn dẹp

Sau khi xác nhận phiên bản mới hoạt động, kiểm tra còn container cũ hay không:

```bash
docker ps -a
```

Nếu có container cũ đã dừng, xóa theo định danh đã xác nhận:

```bash
docker rm api-service-old
```

Không xóa volume dữ liệu khi dọn container. `docker rm -v` có thể xóa anonymous volume gắn với container; không thêm tùy chọn này nếu chưa xác nhận dữ liệu không cần giữ. Named volume và bind mount có vòng đời riêng, cần kiểm kê trước khi dọn.

Với Compose, container cũ thường được Compose thay thế trong quá trình recreate. Dùng `docker compose ps --all` để xem container còn sót và xác định chúng có thuộc project/service hiện tại không.

Việc dọn dẹp phải đi kèm kiểm tra không còn workload chạy image cũ. Có thể dùng container inventory, registry digest và metadata triển khai để đối chiếu trên toàn bộ host/cluster.

## 18. Rollback khi image mới gây lỗi

Rollback là một phần của quy trình vá. Một bản vá có thể sửa CVE nhưng làm thay đổi hành vi runtime, TLS, dependency hoặc database compatibility.

Trước rollout, giữ lại:

- Image digest đã biết tốt.
- Tag release cũ và scan report.
- Cấu hình triển khai trước đó.
- Database migration/rollback plan.
- Quy trình chuyển traffic và người chịu trách nhiệm.

Với Compose, khôi phục image reference cũ trong file hoặc biến môi trường rồi pull/up:

```bash
docker compose pull api
docker compose up -d --no-deps --force-recreate api
```

Lệnh trên giả định cấu hình đã được đổi lại về image release cũ. Nếu registry dùng tag bất biến, pull tag cũ sẽ lấy đúng artifact cũ. Nếu dùng digest, khôi phục digest đã lưu.

Với blue-green, chuyển proxy trở lại phiên bản cũ rồi drain phiên bản mới. Với orchestrator, dùng cơ chế rollout undo hoặc redeploy revision đã biết tốt theo nền tảng.

Rollback ứng dụng không tự rollback database schema. Migration phải được thiết kế tương thích ngược hoặc có kế hoạch phục hồi dữ liệu riêng. Nếu migration đã phá tương thích, chỉ đổi image có thể không khôi phục được hệ thống.

## 19. Trường hợp chưa có bản vá cho CVE

Đôi khi package chưa có fixed version hoặc vendor chưa phát hành bản cập nhật. Có thể xử lý theo các bước:

1. Xác minh finding với advisory chính thức và phiên bản package thực tế.
2. Kiểm tra package có thực sự nằm trong final image không.
3. Tìm phiên bản thay thế được hỗ trợ hoặc base image khác có bản vá.
4. Xem xét loại bỏ thành phần không cần thiết.
5. Giảm bề mặt phơi bày bằng cách tắt tính năng, hạn chế quyền hoặc network access phù hợp.
6. Tăng giám sát và phát hiện hành vi khai thác.
7. Ghi nhận exception có người phê duyệt, lý do, phạm vi và thời hạn xem xét.
8. Theo dõi advisory và rebuild khi bản vá xuất hiện.

Không tự tạo một package version giả hoặc đánh dấu finding đã khắc phục chỉ vì scanner không còn phát hiện. Nếu chấp nhận rủi ro tạm thời, ghi rõ đó là risk exception và duy trì kế hoạch khắc phục.

## 20. Lỗi thường gặp khi rebuild và thay container

**Build thành công nhưng scanner vẫn phát hiện CVE cũ.** Kiểm tra base image digest, package manager, lockfile và cache. Xác minh scanner đang quét image digest mới chứ không phải tag cũ.

**Đã pull tag mới nhưng container vẫn dùng image cũ.** Pull chỉ tải image; container hiện tại không tự thay đổi. Cần recreate container bằng Compose `up` hoặc tạo container mới bằng Docker CLI.

**Container mới chạy nhưng mất dữ liệu.** Có thể volume/bind mount chưa được gắn lại hoặc dữ liệu trước đó chỉ nằm trong writable layer. Kiểm tra cấu hình storage và backup trước khi recreate.

**Ứng dụng không khởi động sau khi nâng package.** Kiểm tra thay đổi ABI, runtime version, certificate, native library, permission và biến môi trường. Đối chiếu log và test trên staging trước khi rollout production.

**Một số replica vẫn dùng image cũ.** Kiểm tra toàn bộ host/node, service replica, autoscaling group và worker. So sánh image digest từng instance.

**Không thể chạy container mới do port đang được sử dụng.** Container cũ còn giữ host port. Dùng quy trình downtime có kiểm soát hoặc khởi chạy phiên bản mới trên port tạm rồi chuyển traffic qua proxy.

**Container mới healthy nhưng request lỗi.** Health check có thể chỉ kiểm tra process hoặc một endpoint đơn giản. Thực hiện smoke test và kiểm tra dependency, auth, database, network và application metrics.

**Rollback image nhưng hệ thống vẫn lỗi.** Có thể database schema, message format hoặc dữ liệu đã thay đổi. Kiểm tra migration và tương thích dữ liệu, không chỉ image tag.

**Scan report không khớp image chạy.** Gắn report với digest và build ID, xác minh container image ID sau deploy và không dựa vào tag mutable.

## 21. Checklist khắc phục lỗ hổng và thay container

### Trước khi rebuild

- [ ] Đã xác định CVE, package, installed version và fixed version.
- [ ] Đã xác định package nằm trong base image, build stage hay runtime stage.
- [ ] Đã xác định toàn bộ container/service/replica bị ảnh hưởng.
- [ ] Đã ghi image tag, image ID và digest hiện tại.
- [ ] Đã kiểm tra advisory, compatibility và tác động migration.
- [ ] Đã xác định cách rollback.

### Trong quá trình build

- [ ] Đã cập nhật base image hoặc dependency có căn cứ.
- [ ] Đã cập nhật lockfile và giữ thay đổi trong source control.
- [ ] Đã làm mới base image và package metadata phù hợp.
- [ ] Đã tránh đưa secret vào Dockerfile hoặc build arguments.
- [ ] Đã build đúng platform và target runtime stage.
- [ ] Đã tạo tag release mới, không phụ thuộc `latest`.

### Trước khi deploy

- [ ] Đã scan final image theo đúng digest.
- [ ] Đã kiểm tra SBOM và lưu scan report.
- [ ] Đã chạy test chức năng, smoke test và compatibility test.
- [ ] Đã push image lên registry và xác minh digest.
- [ ] Đã chuẩn bị cấu hình, secret, volume, network và resource limit.
- [ ] Đã đánh giá downtime hoặc kế hoạch blue-green/rolling update.

### Sau khi deploy

- [ ] Đã recreate toàn bộ container/replica thuộc phạm vi release.
- [ ] Đã xác minh image ID/digest thực tế của container mới.
- [ ] Đã kiểm tra health, logs, endpoint và application metrics.
- [ ] Đã xác nhận không còn replica cũ phục vụ workload.
- [ ] Đã scan hoặc đối chiếu báo cáo với digest đang chạy.
- [ ] Đã giữ image cũ và cấu hình để rollback trong thời hạn cần thiết.
- [ ] Đã ghi nhận bằng chứng khắc phục và đóng finding theo quy trình.

## 22. Kết luận

Khắc phục lỗ hổng trong container image cần bắt đầu từ việc xác định package và phiên bản bị ảnh hưởng, sau đó cập nhật base image, OS package hoặc application dependency trong Dockerfile và lockfile. Build image mới với đầu vào có thể truy vết, quét final artifact, tạo SBOM và phát hành tag/digest bất biến. Container đang chạy sẽ không tự nhận bản vá; cần recreate hoặc triển khai instance mới từ image đã xác minh.

Sau khi thay container, đối chiếu image digest thực tế, health, logs, metrics và toàn bộ replica. Với service yêu cầu availability cao, dùng proxy hoặc cơ chế rolling/blue-green phù hợp để chuyển traffic có kiểm soát. Giữ lại image release cũ và kế hoạch rollback, đồng thời lưu scan report, SBOM, build ID và deployment record để chứng minh lỗ hổng đã được xử lý trên đúng artifact đang chạy.

