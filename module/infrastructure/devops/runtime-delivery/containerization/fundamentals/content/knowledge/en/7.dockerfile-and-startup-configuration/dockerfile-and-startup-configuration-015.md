# Viết Dockerfile và cấu hình khởi chạy ứng dụng

## Gắn metadata bằng LABEL và các nhãn OCI thông dụng

`LABEL` là chỉ thị Dockerfile dùng để gắn metadata dạng key/value vào image. Metadata giúp người vận hành, registry, pipeline CI/CD và công cụ quản trị nhận biết image thuộc ứng dụng nào, được tạo bởi ai, lấy mã nguồn từ đâu, dùng phiên bản nào và phát hành theo revision nào. Docker cũng hỗ trợ label trên container và các đối tượng khác, cho phép lọc và quản lý tài nguyên theo thuộc tính thay vì chỉ dựa vào tên hoặc ID.

Các khóa có prefix `org.opencontainers.image.*` là nhóm nhãn được OCI Image Specification khuyến nghị cho metadata image phổ biến. Dùng những khóa này theo quy ước chung giúp công cụ khác nhau hiểu được thông tin về tiêu đề, mô tả, phiên bản, mã nguồn, giấy phép và image nền. Nhãn chỉ mô tả artifact; chúng không tự kiểm tra nội dung image, xác minh chữ ký, tạo provenance hay cấp quyền truy cập.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Metadata nhất quán giúp truy vết image qua các bước build, registry và triển khai, hỗ trợ kiểm kê, xử lý lỗ hổng, xác định nguồn phát hành và phân biệt artifact giữa các môi trường.

### 1. `LABEL` trong Dockerfile là gì?

`LABEL` khai báo một hoặc nhiều cặp key/value. Cú pháp thường dùng:

```dockerfile
LABEL key=value
```

Có thể khai báo nhiều cặp trong một chỉ thị:

```dockerfile
LABEL org.opencontainers.image.title="Orders API" \
      org.opencontainers.image.description="API xử lý đơn hàng" \
      org.opencontainers.image.vendor="Example Engineering"
```

Giá trị label là chuỗi. Nếu giá trị chứa khoảng trắng, nên đặt trong dấu nháy kép. Dockerfile parser xử lý dấu nháy và ký tự escape theo cú pháp Dockerfile; `LABEL` không chạy shell command để tạo giá trị. Vì vậy, không viết biểu thức shell như `$(git rev-parse HEAD)` và kỳ vọng Docker tự thực thi nó. Hãy lấy giá trị trong pipeline rồi truyền qua build argument hoặc tạo Dockerfile đã được chuẩn bị trước.

Một image có thể chứa nhiều label. Label được lưu trong image configuration, vì vậy công cụ có thể đọc metadata mà không cần khởi chạy container. Label không làm thay đổi nội dung file trong root filesystem của image, nhưng thay đổi metadata image và có thể ảnh hưởng digest của image configuration cũng như artifact được tạo.

### 2. Gắn nhãn cho image và container

Có hai thời điểm thường dùng để gắn label:

- **Trong Dockerfile:** `LABEL` gắn metadata với image artifact. Thông tin như title, source, version, revision và licenses thường phù hợp ở cấp image vì mô tả nội dung được build.
- **Khi tạo container:** `docker run --label` hoặc `--label-file` gắn metadata cho instance. Thông tin như environment, owner, deployment, team hoặc purpose thường phù hợp ở cấp container vì thay đổi theo cách image được triển khai.

Ví dụ Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY service.jar /app/service.jar

LABEL org.opencontainers.image.title="Billing Service" \
      org.opencontainers.image.description="Dịch vụ xử lý thanh toán" \
      org.opencontainers.image.vendor="Example Engineering" \
      org.opencontainers.image.version="2.4.0"

ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Tạo container với metadata triển khai riêng:

```bash
docker run -d \
  --name billing-api \
  --label com.example.environment=production \
  --label com.example.owner=payments-team \
  --label com.example.component=api \
  billing-service:2.4.0
```

Label image và label container thuộc hai đối tượng metadata khác nhau. Khi cần bảo đảm bộ lọc vận hành có các thuộc tính như môi trường hoặc chủ sở hữu, hãy khai báo rõ các label đó khi tạo container và kiểm tra đối tượng thực tế bằng `docker inspect`. Không dùng một label image để thay thế quy ước label triển khai của container.

### 3. Quy ước đặt tên label

Docker không áp đặt schema nghiệp vụ cho label. Nhóm phát triển nên chuẩn hóa key để tránh trùng tên, sai chính tả hoặc nhiều cách biểu diễn cùng một thuộc tính.

Một quy ước thường dùng là prefix thuộc quyền kiểm soát của tổ chức, ví dụ `com.example.*`:

| Nhóm metadata | Key ví dụ | Giá trị ví dụ | Mục đích |
|---|---|---|---|
| Dịch vụ | `com.example.service` | `billing-api` | Nhận diện workload |
| Môi trường | `com.example.environment` | `production` | Phân loại nơi triển khai |
| Chủ sở hữu | `com.example.owner` | `payments-team` | Xác định nhóm chịu trách nhiệm |
| Thành phần | `com.example.component` | `api` | Phân biệt API, worker, scheduler |
| Công cụ quản lý | `com.example.managed-by` | `deployment-pipeline` | Nhận biết hệ thống tạo đối tượng |
| Phân loại dữ liệu | `com.example.data-classification` | `internal` | Hỗ trợ kiểm kê theo chính sách nội bộ |

Với metadata image có ý nghĩa chung giữa nhiều công cụ, ưu tiên các khóa OCI được khuyến nghị thay vì tự tạo khóa riêng. Với metadata chỉ có ý nghĩa trong tổ chức, dùng prefix riêng như `com.example` hoặc tên miền mà tổ chức kiểm soát.

Các nguyên tắc nên áp dụng:

- Key ổn định, ngắn gọn, có ý nghĩa và dùng nhất quán giữa các repository.
- Value có định dạng thống nhất; ví dụ dùng `production` thay vì lúc `prod`, lúc `prd`.
- Tránh đổi nghĩa của key sau khi đã được pipeline và công cụ vận hành sử dụng.
- Không dùng label để lưu mật khẩu, token, private key hoặc dữ liệu nhạy cảm.
- Không xem label là bằng chứng rằng nội dung image thực sự khớp với metadata đã khai báo.

### 4. Các nhãn OCI thông dụng

OCI Image Specification khuyến nghị một nhóm annotation key có prefix `org.opencontainers.image`. Những khóa này thường được dùng làm label trong image configuration để công cụ có thể hiển thị metadata nhất quán.

| Key OCI | Ý nghĩa | Ví dụ giá trị |
|---|---|---|
| `org.opencontainers.image.title` | Tên dễ đọc của image hoặc artifact | `Billing Service` |
| `org.opencontainers.image.description` | Mô tả ngắn nội dung image | `Dịch vụ xử lý thanh toán` |
| `org.opencontainers.image.created` | Thời điểm tạo artifact | `2026-12-01T04:00:00Z` |
| `org.opencontainers.image.authors` | Thông tin tác giả hoặc nhóm liên hệ | `Payments Platform Team` |
| `org.opencontainers.image.url` | URL trang thông tin của artifact | `https://example.com/billing` |
| `org.opencontainers.image.documentation` | URL tài liệu sử dụng hoặc vận hành | `https://docs.example.com/billing` |
| `org.opencontainers.image.source` | URL repository mã nguồn | `https://git.example.com/payments/billing` |
| `org.opencontainers.image.version` | Phiên bản artifact | `2.4.0` |
| `org.opencontainers.image.revision` | Mã revision của source, thường là commit identifier | `a1b2c3d4` |
| `org.opencontainers.image.vendor` | Nhà cung cấp hoặc tổ chức phát hành | `Example Engineering` |
| `org.opencontainers.image.licenses` | Thông tin giấy phép, thường theo SPDX license expression | `Apache-2.0` |
| `org.opencontainers.image.ref.name` | Tên tham chiếu của image trong ngữ cảnh descriptor | `2.4.0` |
| `org.opencontainers.image.base.name` | Tên image nền được dùng để tạo image hiện tại | `eclipse-temurin:21-jre` |
| `org.opencontainers.image.base.digest` | Digest của image nền | `sha256:...` |

Một số khóa như `base.name` và `base.digest` được bổ sung trong phiên bản mới hơn của OCI Image Specification. Công cụ có thể hỗ trợ các phiên bản đặc tả khác nhau; hãy kiểm tra phiên bản schema và khả năng tương thích của registry/build tool khi phụ thuộc vào một annotation cụ thể.

#### 4.1. Thời gian tạo: `created`

`org.opencontainers.image.created` nên biểu diễn thời điểm tạo image theo định dạng timestamp RFC 3339, thường dùng UTC:

```text
org.opencontainers.image.created=2026-12-01T04:00:00Z
```

Không nên gắn thời gian build hiện tại một cách tùy tiện nếu mục tiêu là build tái lập byte-for-byte; timestamp thay đổi sẽ làm metadata khác nhau giữa các lần build. Pipeline cần quyết định rõ thời gian này biểu thị thời điểm build, thời điểm đóng gói hay thời điểm phát hành.

#### 4.2. Phiên bản và revision

`version` mô tả phiên bản sản phẩm hoặc artifact theo quy ước dự án, ví dụ `2.4.0`. `revision` thường chứa mã commit hoặc revision identifier của source code được dùng để build image. Hai giá trị này bổ sung cho nhau: version giúp người dùng nhận diện release, còn revision giúp truy ngược chính xác source.

Không nên dùng tag image làm nguồn duy nhất để xác định version. Tag có thể được di chuyển hoặc ghi đè trong registry; digest xác định nội dung artifact cụ thể hơn. Label version/revision là metadata để đọc và truy vết, còn digest dùng để định danh nội dung image.

#### 4.3. Source, documentation và URL

`source` chỉ tới nơi lưu mã nguồn; `documentation` chỉ tới tài liệu kỹ thuật hoặc hướng dẫn; `url` là trang thông tin liên quan tới artifact. Các URL nên có tính ổn định và không chứa token hoặc query string nhạy cảm.

#### 4.4. Licenses

`licenses` mô tả giấy phép áp dụng cho image/artifact. Khi phù hợp, có thể dùng biểu thức SPDX như `Apache-2.0`, `MIT` hoặc biểu thức kết hợp được định nghĩa theo SPDX. Không nên điền giá trị suy đoán; cần xác định giấy phép của thành phần được phân phối và tuân thủ chính sách pháp lý của tổ chức.

### 5. Ví dụ Dockerfile dùng nhãn OCI

Một Dockerfile có thể khai báo metadata ngay sau base image hoặc ở vị trí phù hợp trước khi kết thúc stage cuối:

```dockerfile
FROM eclipse-temurin:21-jre

ARG APP_VERSION=2.4.0
ARG VCS_REF=unknown
ARG BUILD_DATE

WORKDIR /app
COPY --chown=10001:10001 service.jar /app/service.jar
USER 10001:10001

LABEL org.opencontainers.image.title="Billing Service" \
      org.opencontainers.image.description="Dịch vụ xử lý thanh toán" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="https://git.example.com/payments/billing" \
      org.opencontainers.image.documentation="https://docs.example.com/billing" \
      org.opencontainers.image.vendor="Example Engineering" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="eclipse-temurin:21-jre"

ENTRYPOINT ["java", "-jar", "/app/service.jar"]
```

Build image từ pipeline:

```bash
docker build \
  --build-arg APP_VERSION=2.4.0 \
  --build-arg VCS_REF="$(git rev-parse HEAD)" \
  --build-arg BUILD_DATE="2026-12-01T04:00:00Z" \
  -t billing-service:2.4.0 .
```

Ví dụ dùng `BUILD_DATE` để minh họa cách truyền timestamp từ pipeline. Nếu yêu cầu build tái lập, cần quy định timestamp ổn định hoặc không đưa timestamp biến đổi vào artifact. Giá trị `VCS_REF` nên được lấy từ revision thực tế đã checkout; không nhập tay nếu pipeline có thể tự xác định.

`ARG` được dùng để đưa giá trị build vào label. Sau khi image được tạo, các label trở thành metadata của image; `APP_VERSION`, `VCS_REF` và `BUILD_DATE` không tự trở thành biến môi trường runtime chỉ vì chúng được khai báo bằng `ARG`.

### 6. `LABEL` trong multi-stage build

Với Dockerfile nhiều stage, metadata của image cuối nên được khai báo trong stage cuối cùng hoặc stage được chọn làm output. Label khai báo ở build stage không tự động trở thành label của stage runtime độc lập.

```dockerfile
ARG GO_VERSION=1.23

FROM golang:${GO_VERSION}-alpine AS build
ARG VCS_REF=unknown
WORKDIR /src
COPY . .
RUN go build -o /out/service ./cmd/service

FROM alpine:3.20 AS runtime
ARG APP_VERSION=1.0.0
ARG VCS_REF=unknown
COPY --from=build /out/service /usr/local/bin/service
LABEL org.opencontainers.image.title="Example API" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}"
ENTRYPOINT ["/usr/local/bin/service"]
```

Nếu cần cùng một build argument ở nhiều stage độc lập, hãy khai báo lại trong từng stage cần sử dụng. Các label trong stage cuối mô tả image runtime được phân phối; không nên dựa vào metadata của stage trung gian để mô tả artifact cuối.

### 7. Phân biệt Docker image labels với OCI annotations

Tên gọi “label” và “annotation” thường được dùng gần nhau nhưng chúng không hoàn toàn là cùng một trường trong cấu trúc OCI:

- **Docker image labels** được lưu trong image configuration, thường ở trường `config.Labels` của image config. Chỉ thị Dockerfile `LABEL` tạo metadata theo cách này.
- **OCI annotations** là cặp key/value có thể gắn vào các đối tượng OCI như image manifest, image index hoặc descriptor. Annotation ở các vị trí này thuộc cấu trúc manifest/index và được công cụ tạo hoặc đóng gói artifact quản lý.
- **OCI recommended image annotation keys** là bộ tên khóa chuẩn hóa như `org.opencontainers.image.version`, `source` hoặc `revision`. Các khóa đó có thể được dùng trong image config labels hoặc ở vị trí annotation phù hợp theo OCI spec.

Vì vậy, việc khai báo `LABEL org.opencontainers.image.version=...` trong Dockerfile tạo label ở image configuration; không nên mặc định rằng thao tác đó tự thêm annotation vào mọi manifest, index hoặc descriptor của OCI image layout. Khi cần metadata ở cấp manifest/index, dùng build/publishing tool hỗ trợ annotation và kiểm tra artifact sau khi xuất.

### 8. Đọc và kiểm tra label của image

`docker image inspect` hiển thị metadata của image:

```bash
# Xem toàn bộ label map
docker image inspect \
  --format '{{json .Config.Labels}}' \
  billing-service:2.4.0

# Lấy một label cụ thể
docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}' \
  billing-service:2.4.0
```

Có thể xem JSON đầy đủ:

```bash
docker image inspect billing-service:2.4.0
```

Khi dùng template Go, cần chú ý cách truy cập key có dấu chấm. Dùng hàm `index` giúp đọc key chứa dấu chấm mà không bị hiểu như đường dẫn field lồng nhau.

### 9. Lọc image và container theo label

Docker CLI hỗ trợ lọc image theo label:

```bash
# Tìm image có label vendor
docker image ls \
  --filter 'label=org.opencontainers.image.vendor=Example Engineering'

# Tìm image theo version
docker image ls \
  --filter 'label=org.opencontainers.image.version=2.4.0'
```

Có thể lọc container theo label triển khai:

```bash
# Tìm container production của nhóm payments
docker ps -a \
  --filter 'label=com.example.environment=production' \
  --filter 'label=com.example.owner=payments-team'
```

Label filter thường hữu ích khi quản lý nhiều container, image, volume hoặc network. Cần xác nhận loại đối tượng và lệnh hỗ trợ filter tương ứng; không phải mọi filter có sẵn trên `docker ps` đều có cùng hành vi ở `docker image ls` hoặc `docker volume ls`.

### 10. Gắn label cho container, Compose và các đối tượng khác

Label của container thường mô tả instance triển khai:

```bash
docker run -d \
  --name billing-api-prod \
  --label com.example.environment=production \
  --label com.example.owner=payments-team \
  --label com.example.release=2.4.0 \
  billing-service:2.4.0
```

Trong Docker Compose:

```yaml
services:
  billing-api:
    image: billing-service:2.4.0
    labels:
      com.example.environment: production
      com.example.owner: payments-team
      com.example.component: api
```

Compose cũng gắn một số label nội bộ để nhận diện project, service và container do Compose quản lý. Không nên ghi đè các label do Compose quản lý nếu không có lý do rõ ràng; dùng prefix riêng cho metadata của ứng dụng.

Label còn có thể gắn cho volume hoặc network để phân loại tài nguyên:

```bash
docker volume create \
  --label com.example.owner=payments-team \
  --label com.example.environment=production \
  billing-data

docker network create \
  --label com.example.owner=payments-team \
  billing-backend
```

Việc gắn label cho các loại đối tượng giúp truy vấn và kiểm kê tài nguyên nhất quán. Tuy nhiên, label không tự động áp dụng chính sách bảo mật hoặc quyền truy cập cho volume, network hay container.

### 11. Label, digest, tag và provenance

Các khái niệm sau phục vụ những mục đích khác nhau:

| Thành phần | Ý nghĩa | Có chứng minh nội dung image không? |
|---|---|---|
| Tag, ví dụ `billing-service:2.4.0` | Tên tham chiếu dễ đọc tới image | Không; tag có thể được di chuyển hoặc ghi đè |
| Digest, ví dụ `sha256:...` | Định danh theo nội dung manifest hoặc artifact tương ứng | Có thể xác định nội dung được tham chiếu; cần xác minh đúng digest và chuỗi phân phối |
| Label `version` | Metadata phiên bản do nhà build khai báo | Không tự xác minh phiên bản thực tế |
| Label `revision` | Metadata revision nguồn được khai báo | Không tự chứng minh image được build từ commit đó |
| Provenance/attestation | Bằng chứng về quy trình build, builder, source và tham số theo định dạng hỗ trợ | Có thể cung cấp bằng chứng có thể kiểm tra nếu được tạo và xác minh đúng |
| Signature | Chữ ký xác thực artifact theo trust policy | Có thể xác minh nguồn ký và tính toàn vẹn theo cơ chế chữ ký |

Label giúp con người và công cụ tra cứu nhanh, nhưng có thể bị khai báo sai hoặc bị sửa khi build lại image. Để kiểm soát chuỗi cung ứng, kết hợp metadata với digest, chữ ký và provenance/attestation được xác minh theo chính sách của tổ chức.

### 12. Những lỗi thường gặp khi dùng `LABEL`

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng key tự đặt không có prefix | Dễ trùng tên với công cụ hoặc tổ chức khác | Dùng OCI key khi phù hợp hoặc prefix thuộc quyền kiểm soát của tổ chức |
| Cùng một thuộc tính có nhiều key khác nhau | Bộ lọc và dashboard không nhất quán | Chuẩn hóa schema label và kiểm tra trong CI |
| Ghi version nhưng không ghi revision | Khó truy về commit tạo artifact | Gắn cả version và revision thực tế từ pipeline |
| Dùng timestamp thay đổi ở mọi build | Giảm khả năng build tái lập và làm metadata luôn khác | Quy định rõ ý nghĩa thời gian và nguồn tạo giá trị |
| Đưa token hoặc password vào label | Dữ liệu nhạy cảm có thể lộ qua inspect/registry | Dùng secret manager hoặc secret mount |
| Cho rằng label xác minh nội dung | Metadata có thể không khớp binary thực tế | Kết hợp digest, provenance và signature |
| Đặt label triển khai vào image dùng chung nhiều môi trường | Image chứa metadata không đúng với instance | Gắn environment/owner ở cấp container hoặc service |
| Nghĩ `LABEL` tự tạo OCI manifest annotation | Metadata nằm ở vị trí khác với yêu cầu | Dùng công cụ hỗ trợ manifest/index annotation và kiểm tra artifact |

### 13. Quy trình gắn metadata trong CI/CD

Một pipeline có thể tạo metadata nhất quán theo quy trình:

1. Lấy version từ release/tag theo quy ước của dự án.
2. Lấy revision từ commit đã checkout, không nhập thủ công.
3. Xác định source repository, vendor, documentation và licenses từ metadata đã được quản lý.
4. Tạo image với các OCI recommended labels trong stage cuối.
5. Build và gắn tag dễ đọc; ghi lại digest sau khi push lên registry.
6. Kiểm tra label bằng `docker image inspect` hoặc công cụ đọc OCI image config.
7. Nếu quy trình yêu cầu, tạo provenance/attestation và ký artifact.
8. Khi triển khai, gắn label instance như environment, owner, component và release.
9. Dùng filter để kiểm kê và đối chiếu metadata với danh sách triển khai.

Ví dụ phần lệnh build trong pipeline:

```bash
APP_VERSION="2.4.0"
VCS_REF="$(git rev-parse HEAD)"

docker build \
  --build-arg APP_VERSION="$APP_VERSION" \
  --build-arg VCS_REF="$VCS_REF" \
  -t registry.example.com/payments/billing:"$APP_VERSION" .

docker image inspect \
  --format '{{json .Config.Labels}}' \
  registry.example.com/payments/billing:"$APP_VERSION"
```

Pipeline cần bảo đảm giá trị được truyền vào build là giá trị của source/artifact đang tạo. Nếu tag được build lại từ source khác nhưng giữ nguyên version, label có thể gây nhầm lẫn; digest và revision giúp phát hiện khác biệt này.

### 14. Nguyên tắc cần ghi nhớ

- `LABEL` gắn metadata key/value vào image; `docker run --label` gắn metadata cho container instance.
- Dùng `org.opencontainers.image.*` cho metadata image thông dụng như title, description, created, version, revision, source, documentation, vendor và licenses.
- Dùng prefix riêng cho metadata nội bộ như owner, environment, team hoặc managed-by.
- Đặt metadata ở đúng cấp: thông tin artifact ở image, thông tin triển khai ở container/service.
- Label là dữ liệu mô tả, không phải secret, authorization policy, chữ ký hay bằng chứng provenance.
- Phân biệt image configuration labels với OCI annotations ở manifest, index hoặc descriptor.
- Kiểm tra label bằng `docker image inspect`, `docker inspect` và filter của Docker CLI.
- Kết hợp label với digest, signature và provenance khi cần truy vết và kiểm soát chuỗi cung ứng.

Metadata có cấu trúc giúp image dễ kiểm kê, tra cứu và truy vết trong toàn bộ vòng đời phát triển và vận hành. Khi sử dụng `LABEL` cùng các khóa OCI thông dụng theo quy ước nhất quán, nhóm có thể mô tả artifact rõ ràng, tách metadata image khỏi metadata triển khai và tích hợp thông tin đó vào pipeline, registry và hệ thống quản trị container.
