# Build và phát hành image index cho nhiều nền tảng

Trong chương **Tính tương thích giữa kiến trúc CPU và hệ điều hành**, một image container cần chạy được trên các môi trường có kiến trúc CPU và hệ điều hành khác nhau. Máy phát triển có thể dùng x86-64, máy chủ production dùng ARM64, còn một số thiết bị biên dùng ARM 32-bit. Nếu chỉ build image cho một platform, registry sẽ không có artifact phù hợp cho các máy còn lại. OCI image index giải quyết vấn đề này bằng cách gom nhiều image manifest theo platform vào một tham chiếu phát hành chung.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào quy trình build, kiểm thử và phát hành image đa nền tảng bằng Docker Buildx, OCI image index, registry digest và metadata tương ứng.

Sau bài học, người học có thể:

- Giải thích quan hệ giữa OCI image index, image manifest, config và layers.
- Đọc platform tuple gồm OS, architecture và variant.
- Cấu hình Buildx để build nhiều platform trong một lần phát hành.
- Phân biệt QEMU emulation, native multi-node builder và cross-compilation.
- Viết Dockerfile tận dụng BUILDPLATFORM và TARGETPLATFORM.
- Phát hành image index lên registry và kiểm tra các manifest thành phần.
- Ghi nhận digest của index và digest của từng platform.
- Kiểm thử image trên đúng kiến trúc mục tiêu.
- Phát hành provenance, SBOM và metadata cho image đa nền tảng.
- Triển khai theo digest để giữ đúng artifact đã kiểm thử.

## 1. Vì sao cần image đa nền tảng?

Một image được build cho Linux/AMD64 có thể chạy trên máy Linux dùng CPU x86-64, nhưng không tự động chạy được trên Linux/ARM64. Kiến trúc CPU khác nhau có tập lệnh và quy ước nhị phân khác nhau. Hệ điều hành và ABI cũng ảnh hưởng khả năng thực thi.

Ví dụ, một nhóm phát triển có thể cần phát hành cùng một ứng dụng cho:

| Platform | Môi trường thường gặp |
|---|---|
| linux/amd64 | Server và workstation x86-64 |
| linux/arm64 | Server ARM64, máy tính ARM và thiết bị edge |
| linux/arm/v7 | Một số thiết bị ARM 32-bit |
| windows/amd64 | Windows container trên host Windows tương thích |

Nếu chỉ đẩy image AMD64 nhưng máy chạy là ARM64, runtime có thể báo lỗi dạng exec format error khi cố chạy binary không tương thích. Có thể dùng emulation trong một số trường hợp, nhưng đó không thay thế việc phát hành đúng artifact cho platform đích.

Mục tiêu của multi-platform image là để người dùng tham chiếu cùng một repository và tag hoặc digest; registry trả về index, sau đó runtime chọn manifest phù hợp với platform của máy.

## 2. Cấu trúc OCI image index

OCI image distribution có nhiều lớp metadata:

- **OCI image index:** danh sách các manifest và thông tin platform tương ứng.
- **Image manifest:** tham chiếu image configuration và các layer.
- **Image configuration:** thông tin hệ điều hành, kiến trúc, environment, entrypoint, history và root filesystem diff IDs.
- **Layers:** các nội dung filesystem được phân phối dưới dạng blob.

~~~mermaid
flowchart TD
    TAG["Repository:tag hoặc repository@digest"] --> INDEX["OCI image index"]
    INDEX --> AMD["Manifest linux/amd64"]
    INDEX --> ARM["Manifest linux/arm64"]
    INDEX --> WIN["Manifest windows/amd64"]
    AMD --> AMDCFG["Config amd64"]
    AMD --> AMDLAYERS["Layers amd64"]
    ARM --> ARMCFG["Config arm64"]
    ARM --> ARMLAYERS["Layers arm64"]
    WIN --> WINCFG["Config Windows"]
    WIN --> WINLAYERS["Layers Windows"]
~~~

Index không chứa toàn bộ filesystem của tất cả platform. Nó chứa descriptor trỏ tới manifest tương ứng. Mỗi manifest lại tham chiếu config và các layer của platform đó.

Khi client pull một image reference:

1. Registry trả index nếu reference trỏ tới image đa nền tảng.
2. Runtime hoặc client đọc danh sách platform trong index.
3. Client chọn manifest phù hợp với OS/architecture/variant của môi trường.
4. Client tải config và các layer của manifest đã chọn.
5. Container runtime tạo container từ image platform đó.

## 3. Platform được xác định bằng những trường nào?

Một platform thường được biểu diễn bằng:

os/architecture[/variant]

Ví dụ:

| Platform | Ý nghĩa |
|---|---|
| linux/amd64 | Linux trên x86-64 |
| linux/arm64 | Linux trên ARM 64-bit |
| linux/arm/v7 | Linux trên ARM 32-bit variant v7 |
| linux/arm/v6 | Linux trên ARM 32-bit variant v6 |
| linux/386 | Linux trên x86 32-bit |
| windows/amd64 | Windows trên x86-64 |

Không phải mọi kiến trúc đều cần variant. Với ARM, variant có thể phân biệt mức instruction set hoặc ABI. Một image linux/arm/v7 không mặc nhiên tương thích với mọi thiết bị ARM.

Đối với Windows container, compatibility còn phụ thuộc phiên bản Windows base image và host OS build. Chỉ ghi windows/amd64 chưa đủ để bảo đảm mọi Windows host đều chạy được image; cần kiểm tra yêu cầu version compatibility của Windows container.

## 4. Image index khác với nhiều tag riêng lẻ

Có thể phát hành từng platform bằng tag riêng:

~~~text
api:2.4.1-amd64
api:2.4.1-arm64
~~~

Người triển khai phải tự chọn tag đúng. Cách này có thể dùng được nhưng tạo thêm logic lựa chọn platform ở mỗi nơi sử dụng image.

Với image index, có thể phát hành một tag chung:

~~~text
api:2.4.1
~~~

Tag đó trỏ tới index chứa nhiều manifest. Runtime chọn manifest tương ứng với máy. Điều này giúp deployment manifest thống nhất giữa các kiến trúc.

Image index không làm binary trở thành portable. Nó chỉ cung cấp một tham chiếu phân phối chung tới các image đã được build riêng cho từng platform.

## 5. Docker Buildx và BuildKit

Docker Buildx là CLI plugin mở rộng khả năng build image, sử dụng BuildKit làm build engine. Buildx hỗ trợ:

- Chọn nhiều platform trong một lệnh build.
- Dùng QEMU emulation khi builder được cấu hình hỗ trợ.
- Dùng nhiều builder node có kiến trúc native khác nhau.
- Cross-compile binary trong build stage.
- Push image index lên registry.
- Xuất metadata build, provenance và SBOM.

Kiểm tra Buildx:

~~~bash
docker buildx version
docker buildx ls
~~~

Chọn builder:

~~~bash
docker buildx inspect --bootstrap
~~~

Builder cần driver và môi trường phù hợp. Driver docker-container thường được dùng cho BuildKit builder riêng và hỗ trợ các tính năng build nâng cao. Docker Desktop cũng tích hợp Buildx/BuildKit; môi trường Linux server có thể cần tạo builder riêng.

## 6. Tạo builder dùng docker-container driver

Tạo builder:

~~~bash
docker buildx create \
  --name multiarch-builder \
  --driver docker-container \
  --use
~~~

Khởi tạo BuildKit:

~~~bash
docker buildx inspect --bootstrap
~~~

Xem builder đang dùng:

~~~bash
docker buildx ls
~~~

Driver docker-container chạy BuildKit trong container riêng. Nó cho phép cấu hình builder độc lập với Docker daemon image store mặc định và thường phù hợp với build đa nền tảng.

Một builder có thể sử dụng emulation nếu môi trường hỗ trợ QEMU/binfmt, hoặc có thể được mở rộng bằng các node native.

## 7. Build nhiều platform bằng một lệnh

Ví dụ build và push image cho AMD64 và ARM64:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

Buildx thực hiện build cho các platform được yêu cầu rồi phát hành index lên registry. Registry reference api:2.4.1 sẽ trỏ tới image index có manifest của từng platform nếu builder tạo output đa nền tảng thành công.

Có thể thêm tag commit:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --tag registry.example.com/team/api:sha-a1b2c3d4e5f6 \
  --push \
  .
~~~

Tag theo release và commit cần tuân theo chính sách registry. Với production, lưu digest của index sau push và dùng digest trong deployment manifest.

## 8. Vì sao --push thường phù hợp với multi-platform build?

Buildx có nhiều output type. --push là cách viết tắt cho output registry, đưa kết quả lên registry.

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --output=type=registry \
  .
~~~

Một số local image store kiểu truyền thống không thể lưu đồng thời image index cùng toàn bộ manifest platform như registry. Vì vậy, --load có thể không phù hợp cho multi-platform output hoặc chỉ nạp một platform tùy builder và image store.

Đối với phát hành, push thẳng lên registry thường rõ ràng hơn. Nếu cần artifact offline, có thể dùng output OCI archive khi builder hỗ trợ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --output=type=oci,dest=api-multiarch.tar \
  .
~~~

OCI archive có thể chứa index và các manifest được tham chiếu. Kiểm tra archive bằng công cụ OCI phù hợp trước khi chuyển sang môi trường khác.

## 9. Ba cách tạo image đa nền tảng

Có ba chiến lược phổ biến:

| Chiến lược | Cách hoạt động | Điểm cần cân nhắc |
|---|---|---|
| QEMU emulation | Chạy lệnh build của kiến trúc khác thông qua giả lập | Dễ thiết lập nhưng có thể chậm và có giới hạn tương thích |
| Native multi-node | Dùng builder node chạy trực tiếp trên từng kiến trúc | Hiệu năng và tính tương thích tốt hơn, cần quản lý nhiều node |
| Cross-compilation | Dùng compiler trên build host tạo binary cho target | Nhanh với ngôn ngữ hỗ trợ cross-compile, cần quản lý toolchain và ABI |

Có thể kết hợp các chiến lược. Ví dụ, build binary bằng cross-compilation rồi chạy test integration trên native ARM64 node.

## 10. QEMU emulation và binfmt_misc

QEMU có thể giả lập kiến trúc CPU khác để thực thi binary trong môi trường build. Trên Linux, binfmt_misc cho phép kernel chuyển binary có định dạng phù hợp tới emulator đã đăng ký.

Một số môi trường Docker Desktop đã tích hợp khả năng emulation. Trên Linux server, quản trị viên có thể cần đăng ký QEMU handlers. Một cách thiết lập thường dùng trong môi trường lab:

~~~bash
docker run --privileged --rm tonistiigi/binfmt --install all
~~~

Lệnh trên yêu cầu quyền privileged và thay đổi cấu hình binfmt trên host. Chỉ chạy trên builder host được quản trị và theo chính sách của tổ chức.

Kiểm tra các platform builder hỗ trợ:

~~~bash
docker buildx inspect --bootstrap
~~~

QEMU tiện khi dự án nhỏ, build không thường xuyên hoặc cần kiểm tra nhanh image trên platform khác mà không có sẵn máy native. QEMU có thể chậm đáng kể với compile nặng, xử lý compression hoặc thao tác syscall đặc thù. Một số build script có thể phụ thuộc hành vi CPU hoặc kernel không được giả lập hoàn toàn. Vì vậy, build thành công dưới QEMU không thay thế kiểm thử trên phần cứng đích.

## 11. Native multi-node builder

Với dự án build thường xuyên hoặc có compile nặng, có thể kết hợp các node native. Ví dụ có một Docker context trỏ tới builder AMD64 và một context trỏ tới builder ARM64:

~~~bash
docker buildx create \
  --name native-multiarch \
  --node amd64 \
  --platform linux/amd64 \
  context-amd64

docker buildx create \
  --name native-multiarch \
  --append \
  --node arm64 \
  --platform linux/arm64 \
  context-arm64

docker buildx use native-multiarch
docker buildx inspect --bootstrap
~~~

Tên context-amd64 và context-arm64 là Docker contexts đã được cấu hình trước để kết nối tới host tương ứng. Builder node cần có Docker/BuildKit runtime tương thích và quyền truy cập registry.

Ưu điểm:

- Lệnh build chạy trực tiếp trên CPU native.
- Giảm chi phí emulation.
- Có thể chạy test native trên từng node.
- Phù hợp pipeline build nhiều lần trong ngày.

Đổi lại, nhóm phải quản lý bảo mật kết nối, phiên bản BuildKit, cache, dung lượng đĩa và trạng thái các node.

## 12. Cross-compilation với BUILDPLATFORM và TARGETPLATFORM

BuildKit cung cấp các predefined build arguments:

- BUILDPLATFORM: platform của builder đang thực hiện build stage.
- BUILDOS, BUILDARCH, BUILDVARIANT: các thành phần platform của builder.
- TARGETPLATFORM: platform được yêu cầu cho output.
- TARGETOS, TARGETARCH, TARGETVARIANT: các thành phần platform đích.

Các predefined args có sẵn ở global scope. Để dùng trong RUN của một stage, khai báo ARG tương ứng trong stage đó.

Ví dụ Dockerfile Go:

~~~dockerfile
# syntax=docker/dockerfile:1

FROM --platform=$BUILDPLATFORM golang:1.24 AS build
ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .

RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/api /api
USER nonroot:nonroot
ENTRYPOINT ["/api"]
~~~

Build stage chạy trên BUILDPLATFORM để compiler không cần được giả lập. Compiler Go tạo binary theo TARGETOS và TARGETARCH. Final stage mặc định dùng target platform mà build yêu cầu.

Build:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

Ví dụ trên giả định ứng dụng Go không cần CGO. Nếu bật CGO, cần toolchain và thư viện hệ thống cho target architecture, hoặc dùng native builder phù hợp.

### Xử lý ARM variant

Với ARM 32-bit, chỉ TARGETARCH có thể chưa đủ. Cần kiểm tra TARGETVARIANT và cấu hình compiler tương ứng, ví dụ GOARM cho Go. Không mặc định mọi binary ARM đều tương thích với mọi ARM variant.

## 13. Cross-compilation không áp dụng giống nhau cho mọi ngôn ngữ

Một số compiler có hỗ trợ target architecture rõ ràng:

- Go: GOOS và GOARCH.
- Rust: target triple và target linker.
- C/C++: cross compiler, sysroot và toolchain file.
- Java: bytecode thường portable hơn, nhưng JNI/native library vẫn phụ thuộc OS/architecture.
- Node.js: JavaScript portable, nhưng native npm modules có thể phụ thuộc platform và ABI.
- Python: source Python có thể portable, nhưng wheel chứa extension native cần đúng platform/ABI.

Với C/C++, cần chọn compiler và sysroot phù hợp. Ví dụ dùng BuildKit target args:

~~~dockerfile
FROM --platform=$BUILDPLATFORM debian:bookworm AS build
ARG TARGETARCH

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential

WORKDIR /src
COPY . .

# Placeholder: chọn cross compiler và sysroot theo TARGETARCH.
RUN ./build-for-target.sh "$TARGETARCH"
~~~

Đoạn script build-for-target.sh cần được dự án cung cấp và chọn toolchain tương ứng. Chỉ đặt TARGETARCH không tự cài cross compiler hoặc chuyển đổi dependency.

## 14. Chọn base image đúng platform

Với Dockerfile thông thường:

~~~dockerfile
FROM alpine:3.21
~~~

Nếu registry cung cấp image index cho Alpine, BuildKit chọn manifest phù hợp với target platform. Không phải mọi tag base image đều hỗ trợ mọi kiến trúc.

Kiểm tra platform được hỗ trợ:

~~~bash
docker buildx imagetools inspect alpine:3.21
~~~

Nếu một base image không có manifest cho platform cần build, build sẽ thất bại ở bước resolve hoặc pull. Cần chọn base image khác hoặc tự build base image cho platform đó.

Pin base image theo digest giúp cố định nội dung, nhưng với multi-platform base index cần hiểu digest đang pin là index digest hay manifest digest. Nếu pin index digest, registry/runtime vẫn có thể chọn manifest theo platform từ index đó.

## 15. Phát hành image index từ các image đã build riêng

Không nhất thiết phải build mọi platform trong cùng một job. Một pipeline có thể build và push từng platform riêng, sau đó tạo index chung.

Ví dụ build AMD64:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag registry.example.com/team/api:2.4.1-amd64 \
  --push \
  .
~~~

Build ARM64:

~~~bash
docker buildx build \
  --platform linux/arm64 \
  --tag registry.example.com/team/api:2.4.1-arm64 \
  --push \
  .
~~~

Sau khi kiểm thử từng image, tạo index:

~~~bash
docker buildx imagetools create \
  --tag registry.example.com/team/api:2.4.1 \
  registry.example.com/team/api:2.4.1-amd64 \
  registry.example.com/team/api:2.4.1-arm64
~~~

Lệnh tạo một index mới tham chiếu tới các manifest đầu vào. Cần bảo đảm các reference đầu vào đúng image đã kiểm thử, không chỉ dựa vào tag có thể bị ghi đè. Với quy trình nghiêm ngặt, dùng digest của từng manifest làm input.

## 16. Kiểm tra image index sau khi push

Dùng:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Kết quả cần cho thấy:

- Media type của index hoặc manifest list.
- Digest của index.
- Danh sách platform.
- Digest tương ứng với từng platform.

Có thể inspect một image cụ thể với:

~~~bash
docker manifest inspect --verbose registry.example.com/team/api:2.4.1
~~~

Lệnh manifest inspect là công cụ Docker CLI khác để xem manifest; output và khả năng hiển thị tùy phiên bản. Buildx imagetools thường thuận tiện hơn trong workflow Buildx.

Kiểm tra rằng mọi platform dự kiến đều xuất hiện. Một index chỉ có AMD64 dù tag được đặt tên multiarch vẫn không đáp ứng yêu cầu.

## 17. Chọn platform khi pull và chạy

Thông thường Docker tự chọn platform phù hợp với host:

~~~bash
docker pull registry.example.com/team/api:2.4.1
docker run --rm registry.example.com/team/api:2.4.1
~~~

Có thể chỉ định platform:

~~~bash
docker pull --platform linux/arm64 registry.example.com/team/api:2.4.1
~~~

Hoặc:

~~~bash
docker run --rm --platform linux/arm64 registry.example.com/team/api:2.4.1
~~~

Chỉ định platform hữu ích khi kiểm thử hoặc khi cần xác nhận manifest được chọn. Nếu host không có CPU phù hợp hoặc emulation chưa được cấu hình, chạy binary khác kiến trúc có thể thất bại.

Lệnh pull chỉ tải image; nó không chứng minh ứng dụng hoạt động đúng trên kiến trúc đó. Cần chạy test trên native host hoặc môi trường emulation được đánh giá phù hợp.

## 18. Kiểm thử từng platform

Một quy trình multi-platform không nên chỉ kiểm tra index tồn tại. Cần xác minh từng manifest:

1. Build image cho platform.
2. Kiểm tra architecture/OS trong image configuration.
3. Chạy smoke test.
4. Chạy integration test phù hợp.
5. Kiểm tra native dependencies và executable format.
6. Ghi digest của image platform đã test.
7. Chỉ tạo index từ những manifest đạt yêu cầu.

Kiểm tra config local:

~~~bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}}' \
  registry.example.com/team/api:2.4.1
~~~

Đối với image được lưu trên registry, xem platform qua:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

### Những lỗi chỉ xuất hiện trên một kiến trúc

- Native library được build sai architecture.
- Dependency chỉ phát hành binary cho AMD64.
- Script tải binary theo tên platform sai.
- ARM variant không tương thích với CPU đích.
- Giả định alignment hoặc instruction set không đúng.
- Khác biệt endianness trong một số hệ thống đặc thù.
- Lỗi race hoặc timing chỉ xuất hiện khi hiệu năng CPU khác.
- Base image không cung cấp package cho platform đó.

Vì vậy, test trên QEMU nên được bổ sung bằng native test cho các platform quan trọng.

## 19. Registry và khả năng lưu trữ image index

Registry cần hỗ trợ OCI image index hoặc Docker manifest list để lưu và phân phối image đa nền tảng. Các registry phổ biến hiện nay thường hỗ trợ, nhưng cấu hình proxy, mirror hoặc registry nội bộ cũ có thể xử lý không đầy đủ.

Khi gặp lỗi:

- Kiểm tra registry có hỗ trợ media type OCI index không.
- Kiểm tra proxy/cache có làm biến đổi hoặc loại bỏ manifest không.
- Kiểm tra quyền push cho manifest và các blob liên quan.
- Kiểm tra retention policy có xóa manifest con không.
- Kiểm tra client/runtime có hỗ trợ định dạng được phát hành không.

Không kết luận Buildx tạo sai index chỉ từ lỗi pull. Hãy inspect registry output và so sánh digest/manifest.

## 20. Metadata, provenance và SBOM cho từng platform

Một image index có thể chứa nhiều manifest. Metadata nên giúp xác định:

- Release version chung.
- Source revision chung.
- Platform cụ thể.
- Digest của manifest platform.
- Digest của index.
- Builder và workflow tạo artifact.
- Thời điểm build và dependency.

OCI labels thường nằm trong image configuration của từng platform. OCI annotations có thể được gắn ở index hoặc manifest tùy công cụ. Vì vậy, metadata của index và metadata của các image con có thể khác nhau.

Với provenance và SBOM:

- Subject digest phải khớp artifact được mô tả.
- Nếu mỗi platform được build riêng, provenance có thể được tạo riêng cho từng manifest.
- Index-level metadata cần liên kết được tới các manifest con.
- Khi xác minh release, kiểm tra cả index digest và bằng chứng của platform được triển khai.

Ví dụ Buildx phát hành provenance và SBOM:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

Không mặc định mọi registry hoặc consumer đều hiển thị attestation theo cùng cách. Xác minh bằng công cụ tương thích và kiểm tra subject digest thực tế.

## 21. Ghi nhận digest và release manifest

Sau khi index được push, lưu digest của index:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Một release manifest có thể ghi:

~~~yaml
release:
  name: api
  version: "2.4.1"
  source_revision: "a1b2c3d4e5f678901234567890abcdef12345678"
  image:
    reference: registry.example.com/team/api
    tag: "2.4.1"
    index_digest: "sha256:1111111111111111111111111111111111111111111111111111111111111111"
    platforms:
      - platform: linux/amd64
        digest: "sha256:2222222222222222222222222222222222222222222222222222222222222222"
        test: passed
      - platform: linux/arm64
        digest: "sha256:3333333333333333333333333333333333333333333333333333333333333333"
        test: passed
~~~

Các digest trong ví dụ là placeholder minh họa, không phải digest thực. Pipeline phải lấy digest từ registry/build output và lưu vào manifest tự động.

Manifest giúp:

- Biết platform nào đã được phát hành.
- Đối chiếu test result với digest.
- Triển khai theo index digest.
- Điều tra một platform cụ thể.
- Rollback về release trước.

Không ghi kết quả test passed nếu test chỉ chạy trên một kiến trúc nhưng manifest có nhiều platform.

## 22. Triển khai và rollback theo index digest

Tham chiếu bằng tag:

~~~text
registry.example.com/team/api:2.4.1
~~~

Tham chiếu bằng index digest:

~~~text
registry.example.com/team/api@sha256:<INDEX_DIGEST>
~~~

Digest giúp khóa index cụ thể, bao gồm tập manifest platform mà index tham chiếu. Khi triển khai trên AMD64 hoặc ARM64, runtime chọn manifest con từ index đã khóa.

Trong production, nên:

1. Build và push index.
2. Kiểm tra platform list.
3. Test từng platform theo chính sách.
4. Xác minh provenance/signature.
5. Ghi index digest vào release manifest.
6. Promote cùng digest qua staging và production.
7. Rollback bằng digest index của release trước.

Nếu chỉ rollback bằng tag stable hoặc latest, registry có thể đã di chuyển tag sang index khác.

## 23. Lỗi thường gặp khi build đa nền tảng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| exec format error | Binary hoặc image không đúng kiến trúc | Kiểm tra platform, compiler và manifest |
| Build rất chậm trên ARM64 giả lập | QEMU emulation tốn thời gian | Dùng native builder hoặc cross-compile |
| Thiếu manifest cho platform | Base image hoặc output không hỗ trợ target | Kiểm tra index của base image và build target |
| Image index chỉ có một platform | Build/push không tạo đủ output | Kiểm tra --platform, builder và registry |
| Native module không load | Dependency binary sai architecture/ABI | Build dependency theo target hoặc dùng native node |
| Build Go thành công nhưng runtime lỗi | CGO hoặc thư viện native không tương thích | Kiểm tra target linker, libc và runtime base |
| Pull chọn sai variant | Platform metadata hoặc client không phù hợp | Inspect index và chỉ định platform để kiểm chứng |
| Registry từ chối manifest | Media type hoặc quyền push không tương thích | Kiểm tra OCI index support và registry policy |
| Index có manifest nhưng test không có | Pipeline chỉ test một platform | Bổ sung matrix test trước khi publish |

## 24. Thực hành: build và phát hành API cho AMD64 và ARM64

Giả sử nhóm phát hành API version 2.4.1 cho server AMD64 và ARM64. Dockerfile dùng Go cross-compilation để tạo binary theo target.

### Bước 1: Kiểm tra builder

~~~bash
docker buildx version
docker buildx create --name api-multiarch --driver docker-container --use
docker buildx inspect --bootstrap
~~~

Xác nhận builder hỗ trợ platform yêu cầu hoặc đã có node/emulation phù hợp.

### Bước 2: Dùng Dockerfile hỗ trợ target platform

~~~dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.24 AS build
ARG TARGETOS
ARG TARGETARCH

WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/api ./cmd/api

FROM gcr.io/distroless/static-debian12
COPY --from=build /out/api /api
USER nonroot:nonroot
ENTRYPOINT ["/api"]
~~~

### Bước 3: Build và push index

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --tag registry.example.com/team/api:sha-a1b2c3d4e5f6 \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

### Bước 4: Inspect index

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Xác nhận có cả linux/amd64 và linux/arm64, đồng thời ghi digest index và digest từng manifest.

### Bước 5: Test từng platform

Trên runner AMD64:

~~~bash
docker run --rm --platform linux/amd64 \
  registry.example.com/team/api:2.4.1 --version
~~~

Trên runner ARM64:

~~~bash
docker run --rm --platform linux/arm64 \
  registry.example.com/team/api:2.4.1 --version
~~~

Sau smoke test, chạy integration test trên môi trường native tương ứng. Nếu chỉ dùng QEMU, ghi rõ đây là test emulated.

### Bước 6: Tạo release manifest

Ghi version, full commit SHA, index digest, từng platform digest và kết quả test. Chỉ đánh dấu platform đạt khi test trên platform đó đã hoàn tất.

### Bước 7: Deploy theo digest

Dùng index digest trong manifest triển khai. Xác minh staging và production chạy cùng digest đã được kiểm tra.

## 25. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. OCI image index khác image manifest và image configuration ở điểm nào?
2. Khi runtime pull một index có AMD64 và ARM64, nó chọn manifest như thế nào?
3. Vì sao một image AMD64 không tự chạy trên ARM64?
4. Platform tuple gồm những trường nào? Khi nào cần variant?
5. So sánh QEMU emulation, native multi-node builder và cross-compilation.
6. Vì sao QEMU build thành công chưa đủ chứng minh image hoạt động đúng trên phần cứng đích?
7. Vai trò của BUILDPLATFORM và TARGETPLATFORM trong Dockerfile là gì?
8. Vì sao phải khai báo ARG TARGETARCH trong build stage trước khi dùng trong RUN?
9. Khi nào cross-compilation cần toolchain hoặc sysroot riêng?
10. Vì sao --push thường phù hợp với multi-platform output hơn --load?
11. Làm thế nào tạo image index từ hai manifest đã build riêng?
12. Cần kiểm tra những gì trong buildx imagetools inspect?
13. Vì sao cần test từng platform trước khi gắn trạng thái release passed?
14. Phân biệt index digest và platform manifest digest.
15. Vì sao deployment production nên khóa index bằng digest?

## 26. Ghi nhớ

- OCI image index liên kết nhiều image manifest theo OS, architecture và variant.
- Runtime chọn manifest phù hợp với platform của máy; index không biến một binary thành portable.
- Buildx dùng BuildKit để build nhiều platform và phát hành index lên registry.
- QEMU thuận tiện nhưng có thể chậm; native multi-node phù hợp build nặng; cross-compilation hiệu quả khi toolchain hỗ trợ.
- Dùng BUILDPLATFORM cho build stage và TARGETPLATFORM/TARGETARCH cho artifact đích.
- Kiểm tra base image có manifest cho mọi platform cần phát hành.
- Với multi-platform output, push lên registry hoặc xuất OCI archive; hiểu giới hạn của local image store và --load.
- Dùng imagetools inspect để xác nhận index và manifest thành phần.
- Test từng platform, ưu tiên native runner cho workload quan trọng.
- Ghi index digest và platform digest vào release manifest cùng kết quả test.
- Provenance, SBOM, signature và metadata cần gắn đúng subject digest.
- Build một lần, kiểm thử các platform, rồi promote cùng index digest qua các môi trường.
