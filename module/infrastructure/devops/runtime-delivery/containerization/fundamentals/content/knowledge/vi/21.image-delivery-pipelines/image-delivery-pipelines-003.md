# Gắn phiên bản phát hành, mã commit và metadata truy vết cho image

Trong chương **Đưa image vào quy trình tích hợp và phân phối liên tục**, image container là sản phẩm của một quy trình build. Khi image được đẩy lên registry, triển khai qua nhiều môi trường hoặc lưu hành trong thời gian dài, nhóm vận hành cần biết image thuộc release nào, được build từ source commit nào, dùng builder nào và được tạo vào thời điểm nào. Nếu thiếu metadata truy vết, việc tìm lại source, đối chiếu image giữa staging và production, rollback hoặc điều tra lỗ hổng sẽ tốn thời gian và dễ nhầm lẫn.

Với module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học cần hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Bài học tập trung vào việc gắn release version, Git commit và metadata theo chuẩn OCI, ghi nhận digest sau build, tích hợp thông tin vào CI/CD và duy trì khả năng truy vết từ image ngược về source cùng quy trình phát hành.

Sau bài học, người học có thể:

- Phân biệt tag, version, Git commit, image ID và registry digest.
- Chọn bộ metadata đủ để truy vết image trong môi trường phát hành.
- Dùng OCI image labels và annotations đúng mục đích.
- Truyền version, revision và build timestamp vào Dockerfile hoặc BuildKit.
- Tạo tag phát hành và tag theo commit một cách nhất quán.
- Ghi lại digest của image sau khi push, kể cả image đa kiến trúc.
- Phân biệt metadata tự khai báo với provenance và SBOM attestation.
- Tránh đưa secret hoặc dữ liệu nhạy cảm vào image metadata.
- Tạo release manifest để triển khai và rollback theo digest.

## 1. Vì sao image cần metadata truy vết?

Một image thường đi qua nhiều bước:

1. Developer thay đổi source code.
2. CI checkout một commit.
3. Pipeline cài dependency và build image.
4. Image được scan, kiểm thử và push lên registry.
5. Release pipeline triển khai image lên staging rồi production.
6. Khi có lỗi, nhóm vận hành cần xác định image đang chạy được tạo từ source và pipeline nào.

Tên image và tag đơn thuần không trả lời đầy đủ các câu hỏi:

- Image được tạo từ commit nào?
- Commit đó thuộc branch hoặc release nào?
- Phiên bản ứng dụng bên trong image là phiên bản nào?
- Image được build ở thời điểm nào?
- Source repository và tài liệu dự án ở đâu?
- Builder hoặc CI workflow nào tạo image?
- Image đang chạy có đúng artifact đã kiểm thử không?
- Image nền (base image) là phiên bản nào?

Metadata giúp trả lời nhanh các câu hỏi này. Tuy nhiên, metadata trong image chủ yếu là thông tin do pipeline khai báo. Để chứng minh nguồn gốc và tính toàn vẹn, cần kết hợp digest, chữ ký và provenance attestation.

## 2. Phân biệt version, tag, commit và digest

Các khái niệm này liên quan nhưng không thay thế nhau:

| Thành phần | Ví dụ | Ý nghĩa |
|---|---|---|
| Release version | 2.4.1 | Phiên bản sản phẩm theo quy ước của dự án |
| Git commit | a1b2c3d4... | Revision cụ thể của source repository |
| Image tag | api:2.4.1 | Nhãn dễ đọc gắn với image trong registry |
| Image ID | sha256:... | Digest của image configuration trong local image store |
| Registry digest | api@sha256:... | Digest của manifest hoặc image index được registry phân phối |
| Build metadata | created, source, revision, vendor | Thông tin mô tả artifact |

### Release version

Version thường theo Semantic Versioning, ví dụ 2.4.1:

- MAJOR: thay đổi không tương thích.
- MINOR: thêm chức năng tương thích ngược.
- PATCH: sửa lỗi tương thích ngược.

Không phải dự án nào cũng dùng SemVer đầy đủ. Điều quan trọng là nhóm phát hành có quy ước rõ ràng và version không bị tái sử dụng cho nội dung khác.

### Git commit

Commit SHA định danh revision của source. Dùng full commit SHA làm metadata để tránh nhầm hai commit có prefix giống nhau. Short SHA thuận tiện cho tag hoặc hiển thị, nhưng cần đối chiếu được về full SHA.

### Image tag

Tag như 2.4.1 hoặc stable là nhãn tham chiếu. Registry có thể cho phép tag bị cập nhật để trỏ sang digest mới. Vì vậy tag không phải định danh bất biến của nội dung.

### Registry digest

Digest xác định nội dung manifest hoặc image index. Khi cần bảo đảm triển khai đúng image đã kiểm thử, lưu và dùng reference theo digest:

~~~text
registry.example.com/team/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Version và commit giúp con người hiểu artifact. Digest giúp hệ thống tham chiếu chính xác nội dung sẽ pull và chạy.

## 3. Bộ metadata tối thiểu nên có

Một bộ metadata thực tế thường gồm:

| Metadata | OCI key gợi ý | Mục đích |
|---|---|---|
| Ngày tạo image | org.opencontainers.image.created | Thời điểm tạo artifact |
| Version | org.opencontainers.image.version | Release version |
| Revision | org.opencontainers.image.revision | Git commit SHA |
| Source | org.opencontainers.image.source | URL repository |
| Documentation | org.opencontainers.image.documentation | Tài liệu dự án |
| Vendor | org.opencontainers.image.vendor | Tổ chức phát hành |
| Title | org.opencontainers.image.title | Tên image dễ đọc |
| Description | org.opencontainers.image.description | Mô tả ngắn |
| Licenses | org.opencontainers.image.licenses | License của artifact |
| Base name | org.opencontainers.image.base.name | Image nền được dùng |
| Base digest | org.opencontainers.image.base.digest | Digest của image nền |

Có thể bổ sung metadata riêng của tổ chức, ví dụ CI run ID, pipeline URL, build number, release channel, source branch hoặc tag, build environment và owner/team chịu trách nhiệm. Metadata riêng nên dùng namespace có kiểm soát, tránh tạo key tùy tiện hoặc trùng key chuẩn OCI.

Mỗi trường nên trả lời một câu hỏi cụ thể:

- Muốn tìm source: cần source URL và revision.
- Muốn biết release: cần version và tag.
- Muốn đối chiếu build: cần builder/run ID hoặc provenance.
- Muốn tái tạo môi trường: cần base image digest và build parameters không nhạy cảm.
- Muốn xác minh artifact: cần registry digest và chữ ký.

## 4. OCI labels và annotations

OCI Image Specification định nghĩa các annotation key phổ biến có prefix org.opencontainers.image. Các key này giúp công cụ và người vận hành hiểu thông tin image theo một quy ước chung.

Trong Docker, metadata thường được thêm bằng LABEL trong Dockerfile. Các label được lưu trong image configuration và có thể đọc bằng docker image inspect.

OCI annotations có thể được gắn vào manifest, image index hoặc descriptor tùy loại artifact và công cụ build. Chúng không đồng nhất với Docker image labels:

| Cơ chế | Vị trí | Cách đọc thường gặp |
|---|---|---|
| Dockerfile LABEL | Image configuration | docker image inspect |
| OCI manifest annotation | Image manifest | Công cụ đọc OCI manifest |
| OCI index annotation | Multi-platform image index | Công cụ đọc image index |
| Provenance attestation | Artifact tham chiếu image | Công cụ xác minh attestation |

Khi cần metadata dễ truy cập từ Docker CLI, dùng LABEL. Khi cần annotation ở manifest/index, kiểm tra khả năng hỗ trợ của builder và registry. Khi cần chứng minh cách image được tạo, dùng provenance attestation.

## 5. Khai báo OCI labels trong Dockerfile

Có thể truyền thông tin phát hành vào Dockerfile qua ARG rồi ghi thành LABEL ở final image:

~~~dockerfile
FROM eclipse-temurin:21-jre

ARG VERSION=dev
ARG REVISION=unknown
ARG CREATED=unknown
ARG SOURCE_URL=https://example.com/team/api

WORKDIR /app
COPY build/libs/api.jar /app/api.jar

LABEL org.opencontainers.image.title="team-api" \
      org.opencontainers.image.description="API service" \
      org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.created="$CREATED" \
      org.opencontainers.image.source="$SOURCE_URL" \
      org.opencontainers.image.vendor="Example Team"

ENTRYPOINT ["java", "-jar", "/app/api.jar"]
~~~

Các ARG phải được khai báo trong stage nơi chúng được sử dụng. Với Dockerfile multi-stage, LABEL chỉ xuất hiện trong stage chứa lệnh LABEL; nếu cần metadata ở final image, hãy đặt LABEL trong final stage.

Giá trị VERSION, REVISION và CREATED phải được pipeline truyền vào. Giá trị mặc định dev/unknown hữu ích cho build local nhưng không nên được chấp nhận cho release production.

### Kiểm tra label sau build

~~~bash
docker image inspect \
  --format '{{json .Config.Labels}}' \
  team-api:2.4.1
~~~

Hoặc đọc từng trường:

~~~bash
docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  team-api:2.4.1
~~~

Kiểm tra rằng version và revision trong image khớp release metadata của pipeline.

## 6. Lấy version và commit từ Git trong CI

Pipeline nên lấy metadata trực tiếp từ checkout thay vì yêu cầu developer nhập thủ công:

~~~bash
VERSION="$(git describe --tags --exact-match 2>/dev/null || git rev-parse --short=12 HEAD)"
REVISION="$(git rev-parse HEAD)"
SOURCE_URL="$(git config --get remote.origin.url)"
CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
~~~

Đoạn lệnh trên minh họa cách lấy tag nếu commit hiện tại đúng là một tag; nếu không thì dùng short SHA làm giá trị tạm cho VERSION. Release pipeline thực tế nên nhận version từ release tag hoặc hệ thống quản lý phiên bản đã được phê duyệt, không tự coi short SHA là SemVer.

Full commit SHA nên dùng cho revision. Source URL có thể là SSH URL hoặc HTTPS URL; chuẩn hóa về URL canonical của repository trước khi ghi metadata nếu các pipeline dùng nhiều kiểu checkout.

### Kiểm tra working tree

~~~bash
git status --short
git rev-parse HEAD
git show -s --format='%cI' HEAD
~~~

Build phát hành nên dùng một commit xác định và working tree sạch. Nếu build từ source tree có thay đổi chưa commit, chỉ ghi commit SHA là chưa đủ để tái tạo chính xác nội dung đã build.

Nếu pipeline cho phép build từ workspace có thay đổi, phải ghi nhận trạng thái dirty và có cơ chế lưu snapshot/source archive hoặc provenance thể hiện chính xác input. Với release thông thường, nên yêu cầu checkout sạch.

## 7. Gắn metadata khi chạy docker build

Pipeline có thể truyền ARG cho Dockerfile:

~~~bash
docker build \
  --build-arg VERSION="$VERSION" \
  --build-arg REVISION="$REVISION" \
  --build-arg CREATED="$CREATED" \
  --build-arg SOURCE_URL="$SOURCE_URL" \
  --tag registry.example.com/team/api:"$VERSION" \
  .
~~~

Có thể dùng --label nếu không muốn khai báo tất cả label trong Dockerfile:

~~~bash
docker build \
  --label "org.opencontainers.image.version=$VERSION" \
  --label "org.opencontainers.image.revision=$REVISION" \
  --label "org.opencontainers.image.created=$CREATED" \
  --tag registry.example.com/team/api:"$VERSION" \
  .
~~~

Chọn một nơi quản lý metadata làm nguồn chính để tránh Dockerfile và pipeline ghi hai giá trị khác nhau cho cùng một key. Nếu label được khai báo ở cả hai nơi, cần hiểu quy tắc ghi đè của builder và kiểm tra kết quả image cuối.

### ARG không phải nơi lưu secret

Không truyền password, token, private key hoặc credential qua ARG hay LABEL. Build argument có thể xuất hiện trong metadata, history hoặc provenance tùy builder và chế độ phát hành.

Với secret cần trong build, dùng BuildKit secret mount:

~~~bash
docker buildx build \
  --secret id=npmrc,src="$HOME/.npmrc" \
  .
~~~

Trong Dockerfile:

~~~dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=npmrc,target=/root/.npmrc \
    npm ci
~~~

Secret mount chỉ cấp dữ liệu trong thời gian thực hiện bước build và không tự đưa secret thành layer. Ứng dụng vẫn phải tránh copy hoặc log nội dung secret.

## 8. Phân biệt build time với thời điểm source thay đổi

Hai mốc thời gian có thể khác nhau:

- Source commit time: thời điểm commit được tạo.
- Image created/build time: thời điểm image được tạo.

OCI org.opencontainers.image.created mô tả thời điểm image được tạo. CI run timestamp thường phù hợp nếu cần biết lần build cụ thể diễn ra khi nào.

Nếu mỗi lần build đều ghi timestamp hiện tại, image có thể có digest khác nhau dù source và dependency không đổi. Điều này ảnh hưởng khả năng tái lập build.

Nếu mục tiêu là reproducible build, cần thống nhất timestamp đầu vào, ví dụ dùng SOURCE_DATE_EPOCH theo quy ước của dự án và bảo đảm các công cụ build tôn trọng giá trị đó. Không phải mọi Dockerfile instruction hoặc dependency đều tự động trở nên reproducible chỉ nhờ đặt biến này.

Một lựa chọn thực tế:

- Dùng revision để định danh source.
- Dùng build run ID để định danh lần chạy CI.
- Dùng created để ghi thời điểm build.
- Dùng digest để định danh output cụ thể.
- Dùng provenance để ghi input và builder.

## 9. Đặt tên tag phát hành nhất quán

Một image có thể được gắn nhiều tag:

~~~text
registry.example.com/team/api:2.4.1
registry.example.com/team/api:2.4
registry.example.com/team/api:stable
registry.example.com/team/api:sha-a1b2c3d4e5f6
~~~

| Tag | Mục đích | Chính sách |
|---|---|---|
| 2.4.1 | Release cụ thể | Nên immutable |
| 2.4 | Dòng minor mới nhất | Có thể được cập nhật theo chính sách |
| stable | Kênh phát hành ổn định | Có thể di chuyển |
| sha-a1b2c3d4e5f6 | Build gắn với source commit | Không nên tái sử dụng cho nội dung khác |

Không dùng latest hoặc stable làm định danh duy nhất trong production manifest. Chúng hữu ích cho trải nghiệm pull thủ công nhưng có thể thay đổi.

Registry có thể hỗ trợ immutable tag hoặc tag protection. Bật chính sách phù hợp cho release tag và tag theo commit để tránh ghi đè ngoài ý muốn.

Tag theo branch như main hoặc develop có thể thuận tiện cho môi trường tích hợp liên tục. Vì branch tiếp tục thay đổi, tag cũng có thể di chuyển. Không dùng branch tag làm bằng chứng source cố định.

## 10. Multi-platform image và digest

Một image đa kiến trúc có thể chứa image manifest riêng cho linux/amd64, linux/arm64 và các platform khác, được liên kết bởi một OCI image index (manifest list).

Ví dụ build và push:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

Registry digest của image index đại diện cho tập hợp manifest đa platform. Khi client pull theo platform, runtime chọn manifest tương ứng từ index.

Để truy vết release:

- Lưu digest của image index được phát hành.
- Nếu cần điều tra một platform cụ thể, ghi thêm digest của manifest tương ứng.
- Ghi kiến trúc trong build metadata hoặc provenance.
- Không nhầm digest của image index với image configuration digest của một platform.

Kiểm tra:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Khi release manifest chứa digest index, cùng một reference có thể được triển khai trên nhiều kiến trúc mà vẫn khóa được tập artifact đã phát hành.

## 11. Gắn OCI annotations cho manifest và index

Buildx hỗ trợ thêm annotation ở các cấp khác nhau. Ví dụ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --annotation "manifest:org.opencontainers.image.version=2.4.1" \
  --annotation "index:org.opencontainers.image.version=2.4.1" \
  --annotation "index:org.opencontainers.image.revision=a1b2c3d4e5f6" \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  .
~~~

Annotation target có thể gồm manifest, index hoặc descriptor tùy loại metadata cần gắn và phiên bản Buildx hỗ trợ. Cú pháp chính xác nên được kiểm tra với phiên bản buildx trong CI.

Annotations ở index giúp metadata xuất hiện ở cấp manifest list đa kiến trúc. Labels trong image config vẫn có vai trò riêng; nếu consumer đọc label qua Docker inspect, cần bảo đảm label cũng được gắn trong image configuration.

Không coi việc có annotation là bằng chứng image đã được ký. Annotation là metadata mô tả; chữ ký và attestation là các cơ chế bằng chứng riêng.

## 12. Ghi lại digest sau khi build và push

Sau khi push, cần lưu digest do registry/builder trả về. Buildx hỗ trợ ghi metadata build ra file:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

File metadata có thể chứa digest và các thông tin output do Buildx công bố. Schema cụ thể phụ thuộc phiên bản Buildx; pipeline nên đọc đúng field được hỗ trợ và kiểm tra giá trị tồn tại trước khi dùng.

Có thể kiểm tra lại bằng:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Sau khi có digest, tạo reference bất biến:

~~~text
registry.example.com/team/api@sha256:<DIGEST>
~~~

Lưu reference này vào release manifest và dùng nó trong bước triển khai. Không tự tính digest từ tag hoặc lấy digest từ một lần build cũ.

## 13. Thêm provenance và SBOM cho khả năng truy vết

OCI labels cho biết những giá trị pipeline đã ghi vào image. Chúng không tự chứng minh source commit là input thực tế của build.

Provenance attestation cung cấp thông tin có cấu trúc về source repository và revision, builder identity, build invocation và tham số, dependency đầu vào, cùng subject digest của image đầu ra.

Buildx có thể phát hành provenance:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  --provenance=mode=min \
  .
~~~

Chế độ provenance và mức chi tiết phụ thuộc phiên bản Buildx/BuildKit. Trước khi chọn mode=max, cần rà soát thông tin build có thể được đưa vào attestation, bao gồm build arguments và metadata nội bộ. Không truyền secret bằng build args.

SBOM attestation liệt kê package và dependency trong image. Có thể yêu cầu Buildx tạo SBOM:

~~~bash
docker buildx build \
  --tag registry.example.com/team/api:2.4.1 \
  --push \
  --sbom=true \
  .
~~~

Provenance và SBOM giúp truy vết sâu hơn label. Để tin cậy bằng chứng, cần xác minh chữ ký/identity của publisher và kiểm tra subject digest khớp image đang triển khai.

## 14. Metadata không thay thế chữ ký và policy

Bất kỳ ai có quyền build hoặc push image đều có thể khai báo một label với revision bất kỳ nếu pipeline không kiểm soát input. Ví dụ, image có thể ghi revision abc123 nhưng thực tế được build từ working tree khác.

Vì vậy:

- Label hỗ trợ tìm kiếm và hiển thị.
- Digest định danh nội dung.
- Signature liên kết artifact với signer.
- Provenance mô tả source và quy trình build.
- Policy xác định builder, repository và workflow nào được chấp nhận.

Một quy trình phát hành đáng tin cậy cần xác minh các bằng chứng này trước khi triển khai. Không suy luận rằng image an toàn chỉ vì label version hoặc revision trông hợp lệ.

## 15. Tích hợp metadata vào CI/CD

Pipeline nên tạo một tập biến chuẩn ngay sau checkout:

~~~bash
RELEASE_VERSION="2.4.1"
GIT_SHA="$(git rev-parse HEAD)"
GIT_SHA_SHORT="$(git rev-parse --short=12 HEAD)"
SOURCE_URL="https://github.com/example-org/api"
BUILD_CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
IMAGE="registry.example.com/team/api"
~~~

Các biến release version và source URL nên lấy từ metadata release hoặc cấu hình pipeline được quản lý. GIT_SHA lấy từ commit checkout thực tế.

Build và push:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg VERSION="$RELEASE_VERSION" \
  --build-arg REVISION="$GIT_SHA" \
  --build-arg CREATED="$BUILD_CREATED" \
  --build-arg SOURCE_URL="$SOURCE_URL" \
  --tag "$IMAGE:$RELEASE_VERSION" \
  --tag "$IMAGE:sha-$GIT_SHA_SHORT" \
  --metadata-file build-metadata.json \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

Sau build:

1. Đọc digest từ build-metadata.json theo schema Buildx đã pin.
2. Xác minh digest với registry.
3. Kiểm tra OCI labels trong image.
4. Xác minh provenance subject và source revision.
5. Chạy scan/test trên đúng digest.
6. Ký digest nếu quy trình phát hành yêu cầu.
7. Tạo release manifest.
8. Chuyển digest sang bước deploy.

Pipeline nên dừng nếu thiếu version, revision, digest hoặc metadata bắt buộc. Không âm thầm thay giá trị thiếu bằng unknown trong release production.

## 16. Ví dụ workflow CI trung lập

Workflow dưới đây mô tả các bước logic độc lập với nhà cung cấp CI:

~~~yaml
name: build-image

on:
  release:
    types: [published]

permissions:
  source: read
  registry: write

jobs:
  build:
    steps:
      - name: Checkout exact release commit
        run: checkout-release-source

      - name: Derive metadata
        run: |
          RELEASE_VERSION=read-release-version
          GIT_SHA=read-checked-out-commit
          BUILD_CREATED=utc-build-time
          SOURCE_URL=canonical-repository-url

      - name: Build and push
        run: |
          docker buildx build \
            --build-arg VERSION="$RELEASE_VERSION" \
            --build-arg REVISION="$GIT_SHA" \
            --build-arg CREATED="$BUILD_CREATED" \
            --build-arg SOURCE_URL="$SOURCE_URL" \
            --tag "$IMAGE:$RELEASE_VERSION" \
            --metadata-file build-metadata.json \
            --provenance=mode=min \
            --sbom=true \
            --push \
            .
~~~

Đây là sơ đồ workflow, các lệnh checkout-release-source và read-release-version là placeholder cần thay bằng hành động tương ứng của CI provider. Trong triển khai thật, khai báo quyền theo cú pháp provider, pin version của action/plugin và bảo vệ release trigger.

Các kiểm soát quan trọng:

- Checkout đúng commit được phát hành.
- Không build từ workspace chứa thay đổi ngoài commit.
- Version lấy từ release metadata chuẩn.
- Registry credential chỉ có quyền push vào repository cần thiết.
- Build metadata và digest được lưu thành artifact của run.
- Bước kiểm tra xác minh metadata trước khi publish release.

## 17. Gắn metadata trong Docker Compose build

Compose hỗ trợ truyền build arguments:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.4.1
    build:
      context: .
      args:
        VERSION: "2.4.1"
        REVISION: "a1b2c3d4e5f67890"
        CREATED: "2026-12-01T09:00:00Z"
~~~

Trong CI, không nên hard-code commit và timestamp vào Compose file dùng chung. Có thể truyền biến từ pipeline:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:$RELEASE_VERSION
    build:
      context: .
      args:
        VERSION: $RELEASE_VERSION
        REVISION: $GIT_SHA
        CREATED: $BUILD_CREATED
~~~

Compose interpolation lấy giá trị từ môi trường hoặc file env theo quy tắc của Compose. Trước khi chia sẻ output docker compose config, kiểm tra vì biến đã được resolve có thể chứa secret.

Với release production, nên tạo file deployment đã khóa image bằng digest sau khi build và verify; không để Compose tự build lại image khác trong bước deploy.

## 18. Metadata trong multi-stage Dockerfile

Với multi-stage build, metadata phải được gắn vào stage cuối cùng tạo image phát hành:

~~~dockerfile
FROM node:22 AS build
WORKDIR /src
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:stable
ARG VERSION=dev
ARG REVISION=unknown
ARG CREATED=unknown

COPY --from=build /src/dist /usr/share/nginx/html

LABEL org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.created="$CREATED"
~~~

Các label ở build stage không tự động xuất hiện trong final image. Nếu cần metadata của build stage cho kiểm tra nội bộ, dùng cơ chế riêng; không giả định label sẽ được kế thừa qua COPY --from.

Base image cũng là một phần quan trọng của truy vết. Khi yêu cầu độ ổn định cao, pin base image theo digest và ghi base.name/base.digest để biết image cuối được xây trên nền nào.

## 19. Đối chiếu metadata sau khi push

Sau khi build, kiểm tra label:

~~~bash
docker pull registry.example.com/team/api:2.4.1

docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.version"}}' \
  registry.example.com/team/api:2.4.1

docker image inspect \
  --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  registry.example.com/team/api:2.4.1
~~~

Kiểm tra digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/api:2.4.1
~~~

Đối chiếu version trong label với release tag, revision trong label với full commit SHA của workflow, source với repository được phê duyệt, digest registry với digest build metadata, provenance subject với digest đó và SBOM với image phát hành.

Nếu label sai, không sửa label bằng cách tạo tag khác cho cùng image. Cần build lại từ source và metadata đúng, sau đó phát hành digest mới.

## 20. Tạo release manifest

Release manifest là bản ghi liên kết version, source revision, image reference và bằng chứng build:

~~~yaml
release:
  name: api
  version: "2.4.1"
  source:
    repository: https://github.com/example-org/api
    revision: "a1b2c3d4e5f678901234567890abcdef12345678"
  image:
    repository: registry.example.com/team/api
    tag: "2.4.1"
    digest: "sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    platform: "linux/amd64,linux/arm64"
  build:
    created: "2026-12-01T09:00:00Z"
    workflow: "release-image"
    run_id: "123456"
  evidence:
    provenance: present
    sbom: present
    signature: verified
~~~

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Pipeline phải lấy digest, revision và run ID từ kết quả thực tế. Manifest có thể được lưu trong release artifact hoặc repository triển khai.

Không đưa token, password, private key hoặc credential registry vào manifest. Nếu manifest chứa thông tin nội bộ, kiểm soát quyền truy cập và retention theo chính sách.

## 21. Dùng metadata để rollback và điều tra

Khi release mới gây lỗi:

1. Xác định image digest đang chạy.
2. Tra release manifest để tìm version và source revision.
3. Đối chiếu commit với thay đổi code.
4. Kiểm tra provenance để biết builder và workflow.
5. So sánh metadata của image lỗi với image trước đó.
6. Chọn digest đã được kiểm thử trước để rollback.

Không rollback bằng cách kéo tag stable hoặc latest nếu tag có thể đã di chuyển. Dùng digest của release trước:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<PREVIOUS_DIGEST>
~~~

Sau rollback, xác minh container thực sự chạy digest dự kiến và kiểm tra dữ liệu persistent tương thích với phiên bản cũ.

## 22. Bảo vệ metadata khỏi sai lệch và giả mạo

Metadata chỉ có giá trị khi pipeline tạo và kiểm soát nó đúng cách:

- Lấy revision từ checkout thực tế.
- Yêu cầu working tree sạch cho release build.
- Lấy version từ release tag đã được bảo vệ.
- Không cho phép người dùng tùy ý ghi đè metadata release.
- Ghi builder/workflow identity trong provenance.
- Lưu digest từ output registry/buildx.
- Ký digest hoặc attestation theo trust policy.
- Kiểm tra metadata sau khi push.
- Không tái sử dụng release tag cho nội dung khác.

Nếu một người có thể push image và tự khai báo revision bất kỳ, label không đủ để chứng minh image đến từ commit đó. Cần chữ ký và provenance được tạo bởi builder identity tin cậy.

### Metadata không phải nơi lưu cấu hình runtime

Không dùng OCI labels để lưu database password, API token, private key, secret endpoint, credential hoặc dữ liệu cá nhân. Image nên giữ metadata mô tả artifact. Cấu hình runtime và secret được cấp ở thời điểm chạy qua cơ chế quản lý cấu hình/secret riêng.

## 23. Những lỗi thường gặp

**Dùng tag làm định danh duy nhất.** Tag có thể di chuyển. Ghi digest vào release manifest và triển khai theo digest.

**Ghi short SHA rồi không lưu full SHA.** Prefix có thể gây mơ hồ. Lưu full revision trong metadata và dùng short SHA chỉ cho tag hiển thị.

**Ghi version thủ công khác với tag phát hành.** Pipeline nên có một nguồn version chuẩn và kiểm tra tính nhất quán trước build.

**Gắn LABEL ở build stage thay vì final stage.** Metadata không xuất hiện trong image phát hành. Đặt LABEL ở final stage.

**Ghi build timestamp nhưng gọi build là reproducible.** Timestamp thay đổi có thể làm digest thay đổi. Tách thời điểm build khỏi các input deterministic và dùng SOURCE_DATE_EPOCH khi quy trình hỗ trợ.

**Đưa secret qua ARG hoặc LABEL.** Giá trị có thể xuất hiện trong metadata/history/provenance. Dùng BuildKit secret mount.

**Tin label như bằng chứng nguồn gốc.** Label là metadata tự khai báo. Dùng provenance, signature và policy để xác minh.

**Không lưu digest sau push.** Tag có thể bị ghi đè. Lưu digest output của registry/buildx và chuyển nó qua các stage.

**Nhầm image index digest với platform manifest digest.** Multi-platform image có nhiều cấp manifest. Ghi rõ digest đang dùng ở cấp index hay platform.

**Build lại ở production khi deploy.** Artifact có thể khác image đã kiểm thử. Build một lần, xác minh, rồi promote cùng digest qua môi trường.

## 24. Thực hành: gắn version và commit vào image

Giả sử nhóm phát hành API version 2.4.1 từ một commit đã review. Mục tiêu là image có metadata OCI, tag theo release và commit, đồng thời lưu digest.

### Bước 1: Lấy source metadata

~~~bash
RELEASE_VERSION="2.4.1"
GIT_SHA="$(git rev-parse HEAD)"
SOURCE_URL="https://github.com/example-org/api"
BUILD_CREATED="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

git status --short
printf '%s\n' "$GIT_SHA"
~~~

Xác nhận working tree sạch và commit đúng với release.

### Bước 2: Khai báo Dockerfile labels

~~~dockerfile
FROM eclipse-temurin:21-jre
ARG VERSION
ARG REVISION
ARG CREATED
ARG SOURCE_URL

WORKDIR /app
COPY app.jar /app/app.jar

LABEL org.opencontainers.image.version="$VERSION" \
      org.opencontainers.image.revision="$REVISION" \
      org.opencontainers.image.created="$CREATED" \
      org.opencontainers.image.source="$SOURCE_URL"

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
~~~

### Bước 3: Build và push

~~~bash
IMAGE="registry.example.com/team/api"
SHORT_SHA="$(git rev-parse --short=12 HEAD)"

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg VERSION="$RELEASE_VERSION" \
  --build-arg REVISION="$GIT_SHA" \
  --build-arg CREATED="$BUILD_CREATED" \
  --build-arg SOURCE_URL="$SOURCE_URL" \
  --tag "$IMAGE:$RELEASE_VERSION" \
  --tag "$IMAGE:sha-$SHORT_SHA" \
  --metadata-file build-metadata.json \
  --provenance=mode=min \
  --sbom=true \
  --push \
  .
~~~

### Bước 4: Lưu digest

Đọc digest từ build-metadata.json theo schema Buildx của phiên bản đã pin. Sau đó xác minh với registry:

~~~bash
docker buildx imagetools inspect "$IMAGE:$RELEASE_VERSION"
~~~

Ghi digest đầy đủ vào release manifest.

### Bước 5: Kiểm tra label và provenance

~~~bash
docker pull "$IMAGE:$RELEASE_VERSION"
docker image inspect --format '{{json .Config.Labels}}' "$IMAGE:$RELEASE_VERSION"
~~~

Kiểm tra revision trùng full Git SHA, version trùng release và source URL đúng. Xác minh provenance subject trùng digest và builder/source nằm trong policy.

### Bước 6: Triển khai theo digest

Tạo deployment manifest dùng image reference theo digest. Chạy staging test trên đúng digest đó rồi promote cùng artifact sang production.

## 25. Kiểm tra mức độ hiểu bài

Hãy giải thích hoặc thực hiện các tình huống sau:

1. Phân biệt release version, Git commit, image tag, image ID và registry digest.
2. Vì sao full commit SHA nên được lưu trong OCI revision label?
3. Những OCI keys nào giúp truy vết source, version, created time và base image?
4. Docker LABEL khác OCI manifest/index annotation ở điểm nào?
5. Vì sao LABEL trong build stage không tự xuất hiện trong final image?
6. Vì sao không được truyền password hoặc token qua build ARG?
7. Làm thế nào kiểm tra working tree sạch và commit mà CI thực sự build?
8. Tại sao timestamp build hiện tại có thể ảnh hưởng reproducible build?
9. Với multi-platform image, digest index khác digest manifest platform như thế nào?
10. Vì sao metadata label không chứng minh image được tạo từ source revision ghi trong label?
11. Buildx metadata file, provenance và SBOM đóng góp gì cho khả năng truy vết?
12. Làm thế nào bảo đảm image được deploy là cùng digest đã được kiểm thử?
13. Khi rollback, vì sao cần dùng digest của release trước thay vì tag stable?
14. Những trường metadata nào cần tránh vì có thể làm lộ cấu hình hoặc bí mật?

## 26. Ghi nhớ

- Version mô tả release, commit định danh source revision, tag là nhãn có thể thay đổi và digest định danh nội dung image.
- Ghi OCI metadata như created, version, revision, source, vendor, documentation và base image.
- Docker LABEL nằm trong image configuration; OCI annotations có thể nằm ở manifest, index hoặc descriptor.
- Lấy full Git SHA và version từ nguồn phát hành được kiểm soát, không nhập thủ công tùy ý.
- Gắn labels ở final stage và kiểm tra lại sau build/push.
- Không dùng ARG, LABEL hoặc metadata làm nơi chứa secret; dùng BuildKit secret mount cho dữ liệu bí mật trong build.
- Phân biệt build timestamp với source commit time; reproducible build cần input thời gian nhất quán.
- Với multi-platform image, lưu digest của image index và platform manifest khi cần.
- Ghi digest từ Buildx/registry vào release manifest và triển khai theo digest.
- Provenance và SBOM bổ sung bằng chứng về source, builder và dependency; chữ ký cùng policy giúp xác minh nguồn phát hành.
- Build một lần, kiểm thử một digest và promote chính digest đó qua các môi trường.
