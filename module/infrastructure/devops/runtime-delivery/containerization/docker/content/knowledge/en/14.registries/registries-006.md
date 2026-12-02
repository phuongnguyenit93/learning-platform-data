# Tag có thể thay đổi và lựa chọn triển khai theo digest

Khi triển khai Docker image, tên như `registry.example.com/team/api:1.4.0` rất dễ đọc: nhóm phát triển biết ứng dụng nào, phiên bản nào được yêu cầu. Tuy nhiên, **tag là một tên tham chiếu có thể được gán lại**, không phải bằng chứng nội dung image luôn bất biến. Hai lần pull cùng một tag ở hai thời điểm có thể nhận **hai artifact khác nhau** nếu người sở hữu repository đã push lại tag đó.

Ngược lại, **digest** như `sha256:...` là định danh dựa trên nội dung của một đối tượng trong registry. Với một manifest hoặc image index đã xác định, tham chiếu theo digest giúp yêu cầu **đúng đối tượng đó** thay vì giải quyết một tên tag có khả năng thay đổi. Đây là nền tảng để triển khai có thể kiểm chứng, điều tra sự cố, rollback và quản trị chuỗi cung ứng.

Bài thuộc chương **Registry** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Trọng tâm là phân biệt tag và digest, hiểu image manifest/index theo Docker/OCI, sử dụng `docker pull`, `docker image inspect`, `docker buildx imagetools inspect`, Docker Compose và pipeline CI/CD để **chọn artifact cụ thể**. Các nội dung này gắn với Docker Engine, Dockerfile/BuildKit, build đa nền tảng, kiểm soát nguồn image và vận hành bảo mật.

## 1. Tên image gồm những thành phần nào?

Một tham chiếu Docker image thường có dạng:

```text
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY[:TAG]
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY@sha256:DIGEST
[REGISTRY_HOST[:PORT]/]NAMESPACE/REPOSITORY:TAG@sha256:DIGEST
```

Ví dụ:

```text
nginx:stable-alpine
docker.io/library/nginx:stable-alpine
registry.example.com/team/api:1.4.0
registry.example.com/team/api@sha256:<digest-thuc-te>
registry.example.com/team/api:1.4.0@sha256:<digest-thuc-te>
```

Các chuỗi trong ngoặc nhọn là **ký hiệu minh họa**, không phải digest có thể đem đi pull. Digest SHA-256 hợp lệ thường biểu diễn `sha256:` kèm **64 ký tự hex**. Hãy lấy digest thật từ registry theo các bước ở phần thực hành.

| Thành phần | Ý nghĩa | Tính ổn định |
| --- | --- | --- |
| Registry hostname/port | Nơi lưu và phục vụ image | Phụ thuộc DNS, hạ tầng và quyền truy cập |
| Namespace/repository | Nhóm các artifact cùng tên trong registry | Tên logic; có thể chứa nhiều tag, digest |
| Tag `:1.4.0`, `:stable`, `:latest` | Nhãn dễ hiểu trỏ tới một manifest hoặc index | **Có thể gán lại** nếu registry/policy cho phép |
| Digest `@sha256:...` | Định danh dựa trên nội dung đối tượng manifest hoặc index | Cùng chuỗi nội dung cho cùng digest; không phải tên có thể tùy ý trỏ sang nội dung khác |
| Platform `linux/amd64`, `linux/arm64` | Biến thể hệ điều hành và kiến trúc được yêu cầu | Quyết định manifest/binary cụ thể khi index có nhiều platform |

**Tag `latest` không có nghĩa “image mới nhất theo thời gian”.** Đây chỉ là một tag bình thường tên `latest`, được chọn mặc định khi tham chiếu Docker không chỉ rõ tag hoặc digest ở những trường hợp phù hợp. Nó không bảo đảm người phát hành luôn cập nhật, cũng không bảo đảm chất lượng hoặc tính ổn định.

## 2. Tag có thể thay đổi như thế nào?

Giả sử registry đang lưu:

```text
registry.example.com/team/api:stable
                         |
                         +--> digest A (image của release 1.4.0)
```

Hôm sau, pipeline đưa release 1.4.1 lên cùng tag:

```text
registry.example.com/team/api:stable
                         |
                         +--> digest B (image của release 1.4.1)
```

Tag vẫn là `stable`, nhưng **đích tham chiếu khác**. Nếu nhóm vận hành ghi nhận duy nhất `api:stable` trong ticket, không thể chỉ từ chuỗi đó suy ra **nội dung đã chạy vào thời điểm sự cố**.

```mermaid
flowchart LR
    T["Tag :stable<br/>tên tham chiếu thay đổi"] -->|"Thời điểm T1"| A["Manifest/index A<br/>sha256:AAAA..."]
    T -->|"Thời điểm T2"| B["Manifest/index B<br/>sha256:BBBB..."]
    D["Tham chiếu @sha256:AAAA..."] --> A
```

### 2.1. Tại sao tag bị cập nhật?

- Nhóm phát triển dùng tag theo kênh phát hành như `stable`, `beta`, `main` hoặc `latest`.
- CI push nhiều lần cùng tag của nhánh/commit hoặc một bản dựng tái tạo.
- Có quy trình thay image sau khi vá lỗ hổng hoặc thay dependency mà vẫn giữ số phiên bản marketing.
- Nhân viên vận hành tag/push lại một artifact khác.
- Repository không bật chính sách ngăn ghi đè tag.

Ngay cả tag trông “cố định” như `1.4.0` vẫn có thể bị gán lại nếu registry cho phép. Quy ước đặt tên theo semantic version là **chính sách đặt tên**, không phải cơ chế xác thực tính bất biến.

### 2.2. Khi nào tag thực sự không thể bị ghi đè?

Một số registry có **chính sách immutable tags** hoặc cơ chế từ chối cập nhật tag đã tạo. Đây là kiểm soát hữu ích, nhưng phải kiểm chứng chính sách ở **repository thực tế**; không được mặc định mọi registry, mọi tổ chức và mọi tag đều immutable.

Kể cả khi bật immutable tags, cần phân biệt:

- **Không ghi đè tag** là chính sách quản trị registry.
- **Không thay nội dung cùng digest** là thuộc tính của định danh theo nội dung.
- **Artifact có được giữ lại và pull được mãi hay không** còn phụ thuộc retention, xóa, garbage collection, quyền truy cập và tình trạng registry.

Digest pinning và immutable-tag policy **bổ trợ nhau**, chứ không loại trừ nhau.

## 3. Digest là gì? Không được nhầm ba loại hash

Docker/OCI dùng content-addressed objects. Manifest tham chiếu tới image config và các layer bằng các digest tương ứng; image index tham chiếu tới các manifest theo platform.

```mermaid
flowchart TD
    I["Image index<br/>sha256:index-digest"] --> M1["Manifest linux/amd64<br/>sha256:manifest-amd64"]
    I --> M2["Manifest linux/arm64<br/>sha256:manifest-arm64"]
    M1 --> C1["Image config<br/>sha256:config-amd64"]
    M1 --> L1["Các layer AMD64<br/>digest riêng mỗi layer"]
    M2 --> C2["Image config<br/>sha256:config-arm64"]
    M2 --> L2["Các layer ARM64<br/>digest riêng mỗi layer"]
```

| Loại digest | Đối tượng được định danh | Thường thấy ở đâu? |
| --- | --- | --- |
| **Image index digest** | Nội dung JSON của OCI image index/Docker manifest list, chứa tham chiếu nhiều manifest | Digest ở đầu kết quả `buildx imagetools inspect` với tag multi-platform |
| **Image manifest digest** | Nội dung manifest cho một image/platform; chứa tham chiếu config và layer | Từng mục `Manifests` trong image index; hoặc digest top-level của image single-platform |
| **Image config digest** | Nội dung image config JSON: entrypoint, env, metadata, rootfs diff IDs... | `docker image inspect .Id` thường là hash của config image local |
| **Layer digest** | Nội dung blob layer theo media type/định dạng lưu trữ | Trường `layers[].digest` trong manifest |

**Quan trọng:** `docker image inspect --format '{{.Id}}'` và digest dùng trong `repository@sha256:...` **không nhất thiết bằng nhau**. `.Id` thường là **image config digest**, còn `repository@sha256:...` thường nhận digest của **manifest hoặc image index trên registry**. Cùng tiền tố `sha256:` không chứng minh chúng cùng định danh một loại đối tượng.

### 3.1. Digest khẳng định điều gì?

Khi registry trả về đúng manifest/index có digest được yêu cầu và client xác minh nội dung theo cơ chế hỗ trợ, tham chiếu digest giúp bảo vệ khỏi tình trạng **tag silently trỏ sang một manifest/index khác**.

Tuy nhiên digest **không tự chứng minh**:

- Image được build từ source code nào, bởi ai và trên builder đáng tin cậy hay không.
- Thành phần trong image không có lỗ hổng hoặc mã độc.
- Image có chạy đúng trong mọi môi trường.
- Registry còn giữ artifact để pull lại.
- Cấu hình runtime, secret, volume, network và policy triển khai là đúng.
- Hai lần build từ cùng source sẽ luôn sinh digest giống nhau: timestamp, dependency, build arguments, metadata, attestation và cách xuất manifest có thể khác.

**Digest pinning là kiểm soát tính đồng nhất của artifact được tham chiếu, không phải bằng chứng về nguồn gốc và mức độ an toàn.** Muốn tăng bảo đảm, kết hợp xác minh provenance, chữ ký, SBOM, quét vulnerability, chính sách builder và kiểm thử trước phát hành.

### 3.2. Manifest/index digest khác digest của filesystem?

Digest manifest không đơn giản là phép SHA-256 của toàn bộ các tệp đã giải nén trong container. Manifest là một đối tượng metadata chứa tham chiếu tới config/layers, còn mỗi blob lại có digest của riêng nó.

Hệ quả: thay metadata, cách biểu diễn manifest, thành phần index, attestation hoặc xuất lại artifact theo định dạng khác có thể đổi digest **ngay cả khi một số layer filesystem giống hệt**. Khi promote image qua một registry khác, cần xác minh digest ở registry **đích**, không chỉ sao chép máy móc giá trị ở registry nguồn rồi mặc định artifact có đúng cùng biểu diễn.

## 4. Vì sao triển khai bằng tag có thể gây sai lệch?

Hãy xét ba Docker hosts ở các thời điểm:

| Thời điểm | Hành động | Kết quả có thể xảy ra |
| --- | --- | --- |
| 09:00 | Host A pull `api:stable` | Nhận manifest/index A |
| 10:00 | Registry cập nhật `api:stable` | Tag trỏ sang B |
| 11:00 | Host B pull `api:stable` | Nhận manifest/index B |
| 12:00 | Host A vẫn chạy container đã tạo lúc 09:00 | Vẫn dùng image đã tạo trước, không tự đổi sang B |

Hai host có thể cùng khai báo `api:stable` nhưng vận hành hai artifact khác nhau. Một lệnh `docker pull` trên host A sau đó **không tự thay binary đang chạy** trong container cũ. Container hiện tại đã được tạo với image cụ thể; phải có quy trình cập nhật/tái tạo instance để áp dụng artifact mới.

### 4.1. Pull policy không thay thế pin digest

| Cách dùng | Hành vi cần hiểu |
| --- | --- |
| `docker run IMAGE:TAG` | Có thể dùng image local hoặc cần pull theo chính sách CLI/runtime; không bảo đảm luôn giải quyết lại tag |
| `docker run --pull=always IMAGE:TAG` | Yêu cầu kiểm tra/pull lại tham chiếu trước khi tạo container, **vẫn chịu ảnh hưởng tag đang trỏ tới đâu** |
| `docker pull IMAGE:TAG` | Lấy kết quả giải quyết tag tại thời điểm pull, không tự cập nhật container đã tồn tại |
| `docker pull IMAGE@sha256:DIGEST` | Yêu cầu đối tượng có digest chỉ định; tag cập nhật không làm đổi đối tượng được yêu cầu |
| `docker compose up -d` | Áp dụng mô hình Compose theo chính sách và trạng thái hiện tại; khi cần cập nhật, phải kiểm soát pull/recreate rõ ràng |
| Orchestrator dùng mutable tag | Có thể phát sinh drift giữa các lần tạo instance; pull policy không làm instance đang chạy tự đổi image |

Trong production, **lịch cập nhật image**, **thời điểm rollout** và **cơ chế rollback** phải là các thao tác có chủ đích. Chỉ thay một tag trong registry rồi mong toàn bộ container tự cập nhật là hiểu sai vòng đời triển khai.

## 5. Thực hành an toàn: tra digest trên registry công khai

Phần này **chỉ đọc thông tin công khai**, không cần push, không cần credential production. Điều kiện: Docker CLI/Buildx hoạt động, có kết nối registry và quyền dùng các lệnh đọc metadata.

### Bước 1. Xem thông tin tag bằng Buildx

```bash
docker buildx version
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Đầu ra thường có dạng:

```text
Name:      docker.io/library/alpine:3.21
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<digest-cua-index>

Manifests:
  Name:      docker.io/library/alpine:3.21@sha256:<digest-amd64>
  Platform:  linux/amd64
  ...
  Name:      docker.io/library/alpine:3.21@sha256:<digest-arm64>
  Platform:  linux/arm64
```

Đây là **mẫu cấu trúc đầu ra**, không phải các giá trị digest thực tế. `MediaType` có thể là OCI hoặc Docker manifest list; các biến thể và metadata liên quan phụ thuộc image đã phát hành. Với image index multi-platform, digest ở hàng **Digest đầu** có thể là **digest của index**, còn từng mục trong `Manifests` có digest của một platform cụ thể.

### Bước 2. Lấy digest thật, không đoán từ tag

Có thể tự đọc trường `Digest` ở kết quả trên, hoặc khi máy có `jq` dùng kiểu output JSON được tài liệu Buildx hỗ trợ:

```bash
docker buildx imagetools inspect \
  docker.io/library/alpine:3.21 \
  --format '{{json .Manifest}}' | jq -r '.digest'
```

Bước trên trích digest của đối tượng được Buildx inspect. Nếu bản CLI hoặc schema xuất hiện khác, dùng output mặc định rồi đọc digest chính xác theo hướng dẫn của phiên bản đó; không thay bằng `docker image inspect .Id`.

Sau khi có digest thật, lưu vào biến shell trong môi trường thực hành:

```bash
# THAY toàn bộ chuỗi placeholder sau bằng giá trị digest thật vừa tra:
DIGEST='sha256:<64-ky-tu-hex-thuc-te>'
REF="docker.io/library/alpine@$DIGEST"

printf '%s\n' "$REF"
```

Cặp dấu ngoặc nhọn chỉ là placeholder để người học thay, **lệnh pull với giá trị placeholder sẽ thất bại**. Với hệ thống CI, digest phải được lấy bằng một bước tự động có kiểm tra exit status, định dạng và nguồn tin cậy; không copy một phần chuỗi rồi tiếp tục triển khai nếu biến rỗng.

### Bước 3. Pull theo digest

Sau khi đã thay digest bằng giá trị thật:

```bash
docker pull "$REF"
```

Lệnh này yêu cầu Alpine theo digest đã ghi, thay vì hỏi registry “tag `3.21` hiện trỏ tới đâu?”. Nếu registry không còn lưu đối tượng, bạn có thể nhận lỗi không tìm thấy manifest/digest; pinning **không bảo đảm retention vô thời hạn**.

Với một image index hỗ trợ nhiều platform, bạn có thể yêu cầu platform rõ ràng:

```bash
docker pull --platform linux/amd64 "$REF"
```

Khi pull index, Docker chọn manifest thích hợp cho platform được chỉ định và lưu image theo khả năng của image store hiện tại. Nếu một image không có biến thể đó, lệnh có thể báo `no matching manifest for linux/amd64` hoặc lỗi tương đương.

### Bước 4. Kiểm tra image local

```bash
docker image inspect "$REF" \
  --format 'Id={{.Id}} Os={{.Os}} Arch={{.Architecture}}'

docker image inspect "$REF" \
  --format 'RepoDigests={{json .RepoDigests}}'
```

Thông tin `RepoDigests` có thể chứa tham chiếu repository theo digest mà Docker local biết. Tuy nhiên:

- `.Id` là image ID/config digest, **không phải phép thay thế chắc chắn** cho manifest/index digest.
- Kết quả `RepoDigests` phụ thuộc cách pull, image store, platform và metadata local. Đừng dùng nó như nguồn duy nhất để suy ra digest **đầu index** ở registry.
- Để xác nhận một tag remote đang trỏ tới manifest/index nào, ưu tiên `docker buildx imagetools inspect` hoặc công cụ Registry API phù hợp.
- Nếu cần chứng minh chính xác biến thể `linux/arm64`, hãy kiểm tra platform của manifest tương ứng; image index pinning cho phép chọn biến thể nhưng **không biến mọi binary thành đa kiến trúc**.

### Bước 5. Chạy thử và dọn dẹp có kiểm soát

Đối với platform chạy được trên máy của bạn:

```bash
docker run --rm "$REF" cat /etc/alpine-release
```

Lệnh minh họa chỉ chạy được khi biến `REF` đã chứa digest thật và runtime hỗ trợ biến thể platform đã pull. Trên host khác kiến trúc hoặc khi image store chọn một biến thể khác, có thể cần `--platform` tương ứng hoặc QEMU; không dùng giả lập như bằng chứng đầy đủ cho sản xuất.

Khi kết thúc, có thể **giữ image trong local cache** cho những bài học tiếp theo. Nếu muốn dọn, hãy kiểm tra ID/tag đang dùng trước khi xóa; không chạy lệnh xóa tất cả image/volume trên máy chia sẻ.

## 6. Triển khai bằng repository@digest

### 6.1. Docker CLI

Giả sử nhóm phát hành đã xác minh digest thật của image `registry.example.com/team/api`, triển khai:

```bash
# Đây là mẫu tham chiếu, thay bằng digest thật.
docker pull registry.example.com/team/api@sha256:<digest-da-xac-minh>

docker run -d \
  --name api-prod \
  --restart unless-stopped \
  -p 127.0.0.1:8080:8080 \
  registry.example.com/team/api@sha256:<digest-da-xac-minh>
```

**Không chạy nguyên mẫu:** đoạn `<digest-da-xac-minh>` chưa hợp lệ và `registry.example.com` là host minh họa. Trong hệ thống thực, cần chọn cổng, user, volume, env, secret, resource limits và chính sách mạng phù hợp với ứng dụng.

Khi pin digest, tag được cập nhật ở registry sau đó **không tự làm tham chiếu đó trỏ tới image mới**. Muốn nâng cấp, pipeline phải cung cấp **digest mới đã kiểm chứng**, tạo lại instance rồi xác minh chức năng. Muốn rollback, triển khai lại digest cũ **nếu artifact vẫn được lưu và được phép pull**.

### 6.2. Viết tag và digest cùng nhau

Docker hỗ trợ dạng:

```text
registry.example.com/team/api:1.4.0@sha256:<digest-da-xac-minh>
```

Trong tham chiếu này, phần `:1.4.0` giúp người đọc nhận ra nhãn phát hành, nhưng **digest là phần quyết định đối tượng được yêu cầu**. Nếu tag `1.4.0` về sau trỏ sang manifest khác, tham chiếu có digest **vẫn nhắm đối tượng cũ**; không nên dựa vào sự trùng khớp giữa tag và digest để đưa ra khẳng định không được kiểm tra.

Khi cần tính rõ ràng và giảm nhầm lẫn, nhiều nhóm dùng dạng **`repository@sha256:...`** cho cấu hình triển khai và lưu tag/semver/commit ở metadata phát hành riêng. Nếu dùng cả tag và digest, hãy có kiểm tra đối chiếu chúng ở thời điểm phát hành.

### 6.3. Docker Compose

File `compose.yaml` có thể lấy toàn bộ image reference từ biến môi trường:

```yaml
services:
  api:
    image: $APP_IMAGE_REF
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
```

Trong Bash, chỉ khi đã có digest thật:

```bash
export APP_IMAGE_REF='registry.example.com/team/api@sha256:<digest-da-xac-minh>'

docker compose config
docker compose pull api
docker compose up -d --no-deps --force-recreate api
docker compose ps
```

**Giải thích từng bước:**

1. `APP_IMAGE_REF` là **tham chiếu đầy đủ** do pipeline phát hành cung cấp, không phải tên tag `stable` cần giải quyết thêm.
2. `docker compose config` cho phép kiểm tra tham chiếu image sau nội suy; tránh in toàn bộ config lên log công khai nếu stack có dữ liệu nhạy cảm.
3. `docker compose pull api` lấy artifact mà biến hiện trỏ tới. Nó không thay đổi ngay container đang chạy.
4. `docker compose up -d --no-deps --force-recreate api` tạo lại service `api`, là bước **có tác động tới traffic**. Đây chỉ là mẫu cho bài học, không tự đảm bảo zero-downtime.
5. `docker compose ps` và kiểm tra sức khỏe/nghiệp vụ xác nhận service mới hoạt động.

Với production, nên có readiness, chiến lược rollout, nhiều replica/load balancer khi cần, backup và khả năng quay lại artifact cũ. Không dùng mẫu `--force-recreate` đơn giản để thay thế một kế hoạch phát hành phù hợp với SLA.

**Lưu ý về tính bí mật:** digest bản thân nó không phải secret. Tuy nhiên, registry URL, repository, labels và cấu hình Compose có thể tiết lộ tên hệ thống nội bộ; token/password phải được quản lý qua kênh secret riêng.

## 7. Xây workflow CI/CD: build → xác minh → khóa digest → triển khai

Một quy trình phát hành có thể tổ chức như sau:

```mermaid
flowchart TD
    A["Source commit + Dockerfile + lockfile"] --> B["BuildKit/Buildx build image"]
    B --> C["Đẩy artifact tới registry staging"]
    C --> D["Đọc digest từ registry"]
    D --> E["Xác minh platform, scan, SBOM, provenance, test"]
    E --> F{"Đạt chính sách?"}
    F -->|Không| X["Dừng phát hành, ghi bằng chứng"]
    F -->|Có| G["Ghi release record:<br/>commit, tag, digest, platform"]
    G --> H["Cập nhật deployment spec<br/>repository@sha256:..."]
    H --> I["Rollout + kiểm tra health/metric"]
    I --> J{"Sẵn sàng?"}
    J -->|Có| K["Hoàn thành, lưu digest"]
    J -->|Không| L["Rollback về digest trước"]
```

### 7.1. Build và push

Ví dụ Buildx cho image đa nền tảng:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:build-20261130 \
  --push .
```

Cần Dockerfile, builder và registry thực, có quyền push và hỗ trợ hai platform. Tag `build-20261130` là **nhãn để tìm bản dựng**, không được coi là định danh bất biến nếu policy registry vẫn cho ghi đè.

Sau khi push, tra digest từ registry:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api:build-20261130
```

Báo cáo release cần ghi **digest đầu index** nếu mục tiêu là khóa cả tập platform. Với single-platform image, digest top-level có thể là manifest trực tiếp.

### 7.2. Tránh race condition khi tra tag

Một pipeline không nên làm theo chuỗi thiếu kiểm soát:

```text
build A -> push :stable
           |
           +--> pipeline B push đè :stable
                         |
                         +--> pipeline A tra :stable, nhận digest của B
```

Khi nhiều job cùng publish một tag mutable, việc lấy digest từ `:stable` sau đó có thể trả về artifact **không phải** của job vừa build.

Các cách giảm rủi ro:

- Dùng tag tạm duy nhất theo commit/build run và **ngăn ghi đè** nếu registry hỗ trợ.
- Lấy digest trực tiếp từ metadata/output do bước push tạo ra khi hỗ trợ, đồng thời **đối chiếu lại với registry**.
- Chỉ promote một artifact đã được xác minh qua digest, không “build lại từ source tương đương” rồi mặc định digest giống.
- Giới hạn quyền ai được đổi tag `stable`, `prod`; ghi audit và có cơ chế chống race.
- Ghi digest vào release manifest hoặc deployment specification được review; không chỉ nhớ tag trong log.

### 7.3. Buildx metadata file

Trong pipeline Buildx có thể ghi metadata kết quả build:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --metadata-file ./build-metadata.json \
  -t registry.example.com/team/api:build-20261130 \
  --push .
```

Metadata output của Buildx có thể bao gồm trường **`containerimage.digest`** trong những kiểu build/export hỗ trợ. Pipeline nên đọc trường này bằng JSON parser phù hợp, kiểm tra nó là digest hợp lệ, đối chiếu image registry và lưu trong release record. Các field khác phụ thuộc phiên bản Buildx/BuildKit, exporter và cấu hình provenance.

Ví dụ lệnh đọc (máy có `jq`):

```bash
jq -r '."containerimage.digest"' ./build-metadata.json
```

**Không dùng một biến digest rỗng, `null` hoặc sai định dạng để tiếp tục deploy.** Một pipeline production cần cơ chế fail-fast, không tự thay bằng `:latest` khi không lấy được digest.

### 7.4. Ghi release record

Một bản ghi minh họa, các trường phải được điền bằng kết quả thực:

```yaml
service: api
source_commit: "<commit-git-thuc-te>"
registry_image: "registry.example.com/team/api"
human_tag: "1.4.0"
image_index_digest: "sha256:<digest-index-thuc-te>"
platforms:
  - linux/amd64
  - linux/arm64
status: verified
```

Không nhầm bản ghi này với tệp Compose có thể chạy trực tiếp; nó mô tả **artifact được phép đưa vào deploy**. Một hệ thống release tốt còn giữ thời điểm tạo, builder, chính sách scan, chữ ký/provenance, người hoặc workflow phê duyệt, và kết quả health sau rollout.

## 8. Multi-platform: pin digest index hay digest manifest?

Giả sử một image index chứa hai platform:

```text
team/api@sha256:INDEX
    |
    +-- linux/amd64 -> sha256:MANIFEST_AMD64
    |
    +-- linux/arm64 -> sha256:MANIFEST_ARM64
```

### 8.1. Pin image index digest

```text
registry.example.com/team/api@sha256:<digest-index-thuc-te>
```

Cách này khóa **đối tượng index** và các tham chiếu manifest mà index ghi nhận. Khi Docker trên AMD64 và ARM64 pull index đã pin, mỗi host có thể chọn đúng biến thể platform của mình.

Ưu điểm: **một image reference cho deployment đa kiến trúc**. Nhưng cần kiểm tra index thật sự có đủ platform và không giả định mọi descriptor trong index đều là image runnable. Buildx cũng có thể đưa vào index các manifest liên quan attestations với platform `unknown/unknown`; phải phân biệt chúng với manifest chạy ứng dụng.

### 8.2. Pin digest manifest cho một platform

```text
registry.example.com/team/api@sha256:<digest-manifest-amd64-thuc-te>
```

Cách này yêu cầu **manifest cụ thể** dành cho AMD64 (nếu digest là manifest AMD64). Nó hữu ích khi môi trường triển khai chỉ có một platform hoặc chính sách phát hành cần quản lý từng biến thể.

Đánh đổi: dùng cùng tham chiếu manifest AMD64 trên ARM64 có thể lỗi tương thích hoặc không chạy được; không tự có cơ chế chọn manifest ARM64 từ một digest AMD64. Nếu quản lý hạ tầng hỗn hợp, thường hợp lý hơn khi pin **index digest** và khóa platform/cấu hình runtime theo yêu cầu.

### 8.3. Ví dụ kiểm tra trước deploy

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<digest-index-thuc-te>

docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<digest-index-thuc-te> \
  --raw
```

Lệnh thứ nhất cho thông tin diễn giải, gồm digest và danh sách manifest/platform. Lệnh thứ hai cho JSON của manifest/index; có thể dùng JSON parser để kiểm tra các mục `manifests[]`, `mediaType`, `platform` và digest.

Đừng coi chỉ có một dòng `linux/amd64` là đủ: nếu deployment yêu cầu `linux/arm64`, phải xác minh manifest ARM64 thực sự tồn tại và đã qua kiểm thử.

### 8.4. Cross-platform và rollback

Khi rollback một deployment AMD64/ARM64, hãy quay lại **digest index đã được xác minh của release cũ** thay vì chỉ thay tag `:stable` theo hướng ngược lại. Khi registry có retention/GC, cần đảm bảo index và các manifests/layers mà nó tham chiếu **chưa bị xóa**.

Nếu pipeline re-push một index với attestation hay metadata khác, digest index có thể thay đổi. Đó là **một artifact index mới** dù một số manifest theo platform vẫn có nội dung giống trước. Cần cập nhật release record và xác minh đúng digest sau khi thực hiện thao tác promote.

## 9. Vì sao pin digest chưa đủ để bảo vệ chuỗi cung ứng?

### 9.1. Digest không tự nói ai tạo image

Một image có mã độc vẫn có SHA-256 hợp lệ. Digest giúp xác định byte của đối tượng, **không xác thực tác giả hoặc mức độ an toàn**. Một kẻ tấn công kiểm soát pipeline hoặc registry có thể công bố artifact độc hại với digest mới; nếu người triển khai chấp nhận digest mới không kiểm chứng, pinning không ngăn được việc phát hành sai.

Các lớp kiểm soát cần kết hợp:

| Lớp | Câu hỏi |
| --- | --- |
| Digest pinning | Có yêu cầu đúng artifact đã duyệt không? |
| Chữ ký image và chính sách xác minh | Artifact có được ký bởi chủ thể/identity được tin cậy không? |
| Provenance/attestation | Quá trình build, source, builder, input có minh bạch và phù hợp không? |
| SBOM/quét lỗ hổng | Thành phần nào được đóng gói, rủi ro được đánh giá ra sao? |
| Registry ACL/immutable tags | Ai được push, overwrite tag, delete artifact? |
| Runtime policy | Image có được chạy non-root, giới hạn quyền, secret, resource và network phù hợp không? |
| Kiểm thử/health sau rollout | Ứng dụng thực sự phục vụ đúng và có thể rollback không? |

### 9.2. Pin base image trong Dockerfile

Build có thể sử dụng base image bằng tag:

```dockerfile
FROM python:3.13-slim
```

Tag base có thể được cập nhật sau khi upstream vá lỗi, tạo ra kết quả build khác ở lần chạy sau. Nếu dự án cần kiểm soát đầu vào chặt, có thể pin base image theo digest thực từ registry:

```dockerfile
FROM python:3.13-slim@sha256:<digest-da-xac-minh>
```

Điều này giúp xác định base artifact, nhưng **không tự cập nhật bản vá mới**. Cần một quy trình định kỳ phát hiện base version/digest mới, đánh giá thay đổi, rebuild, kiểm thử và cập nhật pin. Pin digest mà không có quy trình cập nhật có thể làm tổ chức kẹt ở image chứa CVE đã biết.

Với BuildKit multi-platform, cần biết digest base đang pin là index hay manifest. Pin một manifest chỉ cho AMD64 có thể làm lỗi build ARM64; nếu dùng index đa nền tảng, cần xác minh các biến thể đích.

### 9.3. Provenance, chữ ký và digest

Một quy trình kiểm tra chữ ký/provenance thường sử dụng **digest bất biến làm định danh đối tượng được ký**. Công cụ và hệ thống chính sách khác nhau có cách lưu/sign/verify riêng; không suy ra chỉ cần thấy phần `@sha256:` trong Compose là image đã được xác minh chữ ký.

Nếu chọn một artifact bằng digest nhưng lại triển khai một tag hoặc digest khác ở bước cuối, bảo đảm kiểm tra **không còn gắn với đúng artifact triển khai**. Hãy truyền nguyên image reference đã kiểm chứng từ bước approval đến bước rollout, kiểm tra lại ID/metadata sau deploy và lưu bằng chứng.

## 10. Quản trị registry: retention, mirror và promotion

### 10.1. Pin digest không bảo đảm artifact còn tồn tại

Digest không giống “đặt trước vô thời hạn” một object trên registry. Tùy sản phẩm và chính sách:

- Một tag bị xóa hoặc đổi có thể làm artifact cũ không còn được tham chiếu theo policy lưu trữ.
- Garbage collection/retention có thể xóa manifest hoặc blob không còn được giữ.
- Repository có thể bị xóa, chuyển quyền hoặc thay cấu hình.
- Credentials/ACL hoặc network có thể ngăn pull dù digest còn tồn tại.

Với yêu cầu rollback, cần chính sách giữ artifact **đủ thời gian** cho các môi trường, cùng kiểm tra định kỳ khả năng pull từ registry đích. Một bản release record có digest nhưng không pull được artifact thì chưa đủ để phục hồi dịch vụ.

### 10.2. Sao chép image sang registry khác

Trong môi trường doanh nghiệp, image có thể được promote từ registry xây dựng sang registry production:

```text
Registry staging: team/api@sha256:SOURCE_DIGEST
                 |
                 +--> copy/promote
                              |
                              v
Registry production: team/api@sha256:DEST_DIGEST
```

Không nên mặc định rằng **`SOURCE_DIGEST` luôn bằng `DEST_DIGEST`** chỉ vì nội dung logic “cùng image”. Nếu hệ thống copy bảo toàn nguyên manifest/index bytes và các descriptor, digest có thể giữ nguyên; nhưng thao tác convert media type, thay annotation, đính kèm/chỉnh index, reserialize hoặc tái tạo index sẽ đổi digest.

**Quy trình an toàn:** copy artifact bằng công cụ có chức năng phù hợp, đối chiếu digest và nền tảng ở registry **đích**, xác minh chữ ký/provenance theo chính sách, sau đó đưa **digest đích** vào deployment spec. Nếu không bảo toàn được artifact theo yêu cầu, coi đây là thay đổi cần duyệt, không tự gắn nhãn “cùng digest”.

### 10.3. Tag có còn hữu ích khi đã dùng digest?

Có. Tag rất hữu ích cho:

- Tra cứu release và hiển thị phiên bản thân thiện.
- Tổ chức kênh `candidate`, `stable`, `v1.4.0`.
- Hỗ trợ developer tải/thử image khi chưa chốt artifact.
- Gắn các bước kiểm thử và promotion trong CI/CD.

Một cách kết hợp hợp lý: **tag để khám phá, digest để triển khai có thể kiểm chứng**. Đừng biến chính sách thành “cấm mọi tag”; mục tiêu là không để tag mutable trở thành **nguồn xác định duy nhất** của binary đang chạy trong production.

## 11. Sự cố thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Hai host dùng cùng `:stable` nhưng chạy khác nhau | Tag thay đổi giữa hai lần pull hoặc cache local khác | Tra digest registry, kiểm tra container/image ID từng host |
| `docker pull :stable` rồi container vẫn chạy bản cũ | Pull không cập nhật instance đã tạo | Kiểm tra thời điểm tạo, `.Image`, kế hoạch recreate/rollout |
| Dùng `--pull=always` mà deploy vẫn khó tái lập | Tag vẫn mutable, kết quả tùy thời điểm | Dùng `repository@digest` đã duyệt |
| `docker image inspect .Id` khác `sha256` trên registry | Hash config image khác hash manifest/index | Dùng `imagetools inspect` và hiểu loại digest |
| `RepoDigests` thiếu hoặc khác kỳ vọng | Image local chưa có metadata registry hoặc image store/platform khác | Kiểm tra nguồn pull, builder/exporter và registry manifest |
| Pin index digest nhưng host ARM64 không pull được | Index thiếu manifest ARM64 hoặc platform runtime không hỗ trợ | Đọc `imagetools inspect`, xem `manifests[].platform` |
| Pull digest báo manifest unknown | Artifact bị xóa/GC, sai repository hoặc digest | Kiểm tra retention, quyền và registry namespace |
| Digest từ staging không dùng được ở production registry | Artifact chưa copy đủ hoặc index bị đổi khi promote | Tra digest từ **registry đích** và verify lại |
| Pin base image rồi không nhận bản vá | Digest được cố định nhưng không có quy trình cập nhật | Xây lịch kiểm tra upstream, scan/rebuild và duyệt digest mới |
| CI push tag xong tra được digest “lạ” | Job khác đã ghi đè tag trong khoảng thời gian đó | Dùng unique/immutable build tag, metadata exporter và kiểm tra race |
| Tag `:latest` bị hiểu nhầm là mới nhất | `latest` là nhãn thường | Xem digest, thời điểm/policy release và provenance |
| Digest hợp lệ nhưng image chứa mã độc | Digest chỉ xác định nội dung, không đánh giá trust | Chữ ký, provenance, SBOM, scan và chính sách approval |
| K8s/Compose không tự chạy bản mới khi tag đổi | Instance hiện tại không tự thay executable | Rollout/tái tạo theo policy; kiểm tra thực tế sau cập nhật |
| Image cũ bị xóa nên rollback thất bại | Registry retention/GC không giữ artifact đã pin | Bảo vệ release digests và kiểm thử pull trước khi cần khôi phục |

### 11.1. Checklist kiểm tra đúng artifact

```bash
# 1. Chọn đúng daemon/context
docker context show

# 2. Kiểm tra tag remote trỏ tới đâu hiện tại
docker buildx imagetools inspect registry.example.com/team/api:stable

# 3. Kiểm tra digest đích đã duyệt có tồn tại
docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<digest-da-duyet>

# 4. Kiểm tra container nào đang chạy và metadata của nó
docker ps -a
docker container inspect TEN_CONTAINER \
  -f 'Name={{.Name}} ImageID={{.Image}} ImageRef={{.Config.Image}}'

# 5. Kiểm tra image local đã biết
docker image inspect IMAGE_LOCAL \
  -f 'Id={{.Id}} RepoDigests={{json .RepoDigests}}'

# 6. Kiểm tra log và health sau rollout
docker logs --tail 100 TEN_CONTAINER
```

Những dòng chứa `registry.example.com`, `<digest-da-duyet>`, `TEN_CONTAINER`, `IMAGE_LOCAL` là mẫu để thay bằng giá trị thực. `.Config.Image` của container lưu tham chiếu được dùng khi tạo, còn `.Image` thường là image config ID. Đừng dựa vào **một trường duy nhất** để kết luận đã chạy đúng index digest ở registry khi quá trình triển khai/convert/pull có nhiều bước. Hãy giữ mối liên kết: release record → digest registry → image ID/manifest platform → container instance → test thực tế.

## 12. Câu hỏi tự kiểm tra

1. **Tag `:1.4.0` có luôn bất biến không?** Không; registry có thể cho ghi đè dù tên giống phiên bản cố định.
2. **Tag `:latest` có tự động chọn build mới nhất?** Không; đó là một tag thông thường.
3. **`repository@sha256:...` giải quyết vấn đề gì?** Yêu cầu một manifest hoặc image index cụ thể theo digest, tránh phụ thuộc tag mutable.
4. **Vì sao `docker image inspect .Id` thường khác digest registry?** Một bên là digest image config; bên kia thường là manifest/index.
5. **Có cần pull lại digest nếu tag `:stable` cập nhật?** Không để đổi nội dung của digest đã pin; tham chiếu đó vẫn yêu cầu object cũ nếu registry còn giữ.
6. **Pin digest index có lợi gì cho hạ tầng AMD64 và ARM64?** Một tham chiếu index có thể dẫn tới manifest riêng cho từng platform.
7. **Pin digest manifest AMD64 có tự chuyển thành manifest ARM64 khi chạy trên ARM64 không?** Không.
8. **Pin digest có chứng minh image sạch mã độc không?** Không. Cần xác minh nguồn gốc, chữ ký, thành phần và kiểm thử.
9. **`docker pull IMAGE:TAG` có tự thay container đang chạy không?** Không. Cần rollout/tái tạo instance.
10. **Vì sao rollback theo digest vẫn có thể thất bại?** Registry có thể đã xóa/GC artifact hoặc quyền/network không cho truy xuất.
11. **Đổi registry rồi có nên dùng nguyên digest nguồn không kiểm chứng?** Không. Phải kiểm tra digest và artifact ở registry đích.
12. **CI nên làm gì nếu không đọc được digest sau push?** Dừng triển khai, không tự fallback sang tag mutable.
13. **Vì sao phải kiểm tra metadata từng platform sau multi-platform push?** Index có nhiều descriptor và không phải mọi descriptor đều là image runnable cho platform yêu cầu.
14. **Muốn biết một tag remote trỏ tới index nào, nên dùng gì?** `docker buildx imagetools inspect REPOSITORY:TAG` hoặc Registry API phù hợp.
15. **Tag có nên bị bỏ hoàn toàn khỏi quy trình phát hành?** Không nhất thiết; tag hữu ích để tra cứu, còn digest phù hợp để khóa artifact triển khai.

## Tài liệu tham khảo

- [Docker Docs – Docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): pull theo tag/digest, ví dụ content-addressed images.
- [Docker Docs – Docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): gán tên/tag cho image.
- [Docker Docs – Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): đọc digest, manifest/index và platform từ registry.
- [Docker Docs – Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): image index và manifest cho nhiều OS/architecture.
- [Docker Docs – Immutable tags](https://docs.docker.com/docker-hub/repos/manage/hub-images/immutable-tags/): ví dụ chính sách tag immutable trên registry hỗ trợ.
- [Docker Docs – Buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--push`, `--metadata-file` và exporter.
- [Docker Docs – Image digests](https://docs.docker.com/dhi/core-concepts/digests/): khái niệm định danh image bằng digest.
- [OCI Image Specification](https://github.com/opencontainers/image-spec): image manifest, image index, config và các content descriptors.

**Mô hình ghi nhớ:** **Tag là tên có thể dịch chuyển**, **digest là định danh nội dung của manifest/index**, còn **image ID local thường là config digest**. Trong quy trình phát hành, dùng tag để trao đổi và tìm bản dựng; sau khi build/push, xác minh **digest ở registry**, kiểm tra platform, bảo mật và chất lượng, rồi triển khai **`repository@sha256:...`**. Pinning không thay thế chữ ký, scan, retention hay rollout có kiểm soát; nó bảo đảm rằng bước triển khai đang **yêu cầu đúng artifact đã được lựa chọn** thay vì một tag có thể thay đổi.
