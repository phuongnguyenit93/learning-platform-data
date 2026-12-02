# LABEL để lưu metadata phục vụ nhận diện và truy vết

Khi một image được build, lưu trong registry rồi triển khai ở nhiều môi trường, tên tag như `api:1.0` thường không đủ để trả lời các câu hỏi: **image này thuộc ứng dụng nào, do nhóm nào quản lý, đại diện cho bản phát hành nào và được build từ revision mã nguồn nào?** Chỉ thị **`LABEL` trong Dockerfile** cho phép gắn các cặp khóa–giá trị vào metadata của image để những thông tin này có thể được đọc bằng Docker CLI hoặc công cụ quản trị.

Bài học thuộc chương **Dockerfile** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Việc quản lý nhãn liên kết kiến thức về Docker Engine, image/layer, Dockerfile, BuildKit, Compose và registry với các mục tiêu **truy vết phiên bản, tối ưu bản dựng, triển khai có kiểm soát và bảo mật chuỗi cung ứng**. Tuy nhiên, `LABEL` là thông tin **mô tả**, không phải cơ chế xác thực nguồn gốc, phân quyền, bảo mật secret hay kiểm soát tài nguyên của container.

## 1. Vai trò của `LABEL` trong Dockerfile

Cú pháp hiện đại, dễ đọc của chỉ thị:

```dockerfile
LABEL key=value
```

Một chỉ thị có thể đặt nhiều nhãn:

```dockerfile
LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.version="1.4.2" \
      com.example.team="platform"
```

Khi image được build, những cặp khóa–giá trị này xuất hiện trong **image configuration** (thường đọc qua `Config.Labels`). Chúng đi cùng image khi được phân phối bằng những cơ chế bảo toàn metadata tương ứng. Các hệ thống khác có thể đọc nhãn để hiển thị tên ứng dụng, nhóm phụ trách, phiên bản và đường dẫn nguồn.

Ví dụ truy vấn:

```bash
docker image inspect --format \
  '{{json .Config.Labels}}' \
  orders-api:1.4.2
```

Lệnh chỉ thành công nếu image `orders-api:1.4.2` hiện có trong Docker Engine mà CLI kết nối; tên ở đây là ví dụ.

### `LABEL` giải quyết và không giải quyết những gì?

| Nhu cầu | `LABEL` hỗ trợ ra sao? | Giới hạn |
| --- | --- | --- |
| Nhận diện ứng dụng | Gắn tên, mô tả, component, team | Tên tự khai báo không chứng minh nguồn đáng tin |
| Truy vết phiên bản | Gắn version, commit revision, liên kết repository | Không bảo đảm revision thực sự tạo ra binary trong image |
| Tìm kiếm và phân loại | Docker CLI có thể lọc image/container theo nhãn | Chỉ lọc đối tượng thuộc Engine được truy vấn |
| Hỗ trợ quan sát | Công cụ có thể lấy metadata để liên hệ log, image, deployment | Không tự tạo log, metric hoặc trace |
| Tối ưu quản trị | Chuẩn hóa cách mô tả artifact giữa các pipeline | Không tự thay đổi cấu hình runtime, network hay resource limit |
| Bảo mật chuỗi cung ứng | Cung cấp gợi ý để đối chiếu với digest, SBOM và provenance | Không thay thế chữ ký, attestation và xác minh nguồn gốc |

**Câu ghi nhớ:** `LABEL` lưu **metadata mô tả**, không tạo tệp dữ liệu nghiệp vụ, không công bố cổng, không khởi chạy chương trình và không cấp quyền cho ứng dụng.

## 2. `LABEL` nằm ở đâu trong cấu trúc Docker image?

Một Docker image thông dụng gồm các **filesystem layers**, một đối tượng **image config** và manifest tham chiếu đến config cùng các layer. `LABEL` ghi dữ liệu trong **config**, không tương đương lệnh `COPY` tạo tệp trong root filesystem.

```mermaid
flowchart TB
    DF["Dockerfile"] --> LABEL["LABEL title, version, revision, team"]
    DF --> FS["COPY / RUN: thay đổi filesystem"]
    LABEL --> CONFIG["Image config JSON: Config.Labels"]
    FS --> LAYERS["Filesystem layers"]
    CONFIG --> MANIFEST["Image manifest"]
    LAYERS --> MANIFEST
    MANIFEST --> REGISTRY["Image trong Docker image store / registry"]
    REGISTRY --> CONTAINER["Tạo container từ image"]
```

Trong nhiều trường hợp:

- **`COPY`** thêm hoặc thay nội dung file trong một filesystem layer.
- **`RUN`** chạy lệnh trong thời điểm build và có thể tạo filesystem diff.
- **`LABEL`** chỉ cập nhật metadata của image; không cần một filesystem layer có nội dung file mới.
- Việc thay `LABEL` vẫn có thể thay **image config digest (thường là image ID)**, vì JSON config mới có nội dung khác.
- Nếu manifest mới tham chiếu config mới, **manifest digest** cũng có thể đổi, dù các filesystem layer không đổi.

Vì vậy, **image có cùng nội dung file nhưng không nhất thiết cùng image ID**. Không được suy luận rằng hai image có nội dung layer như nhau sẽ có nhãn và metadata giống nhau.

### Quan hệ với image history và cache

`docker image history` có thể hiển thị các bước tạo image, bao gồm bước metadata như `LABEL`, nhưng **một dòng history không luôn tương đương một filesystem layer**.

```bash
docker image history --no-trunc orders-api:1.4.2
```

Lệnh này có thể cho thấy giá trị hoặc chuỗi lệnh build. Cần rà soát trước khi chia sẻ output với người khác.

Nếu chỉ thay version label, kết quả build vẫn có thể có image ID mới. Khi muốn thay đổi thường xuyên các metadata phát hành mà không khiến những bước xây dựng tốn kém phía sau phải chạy lại, đặt các `LABEL` thay đổi theo từng release **gần cuối Dockerfile** là lựa chọn hữu ích. Tuy nhiên BuildKit quyết định cache từ chỉ thị và đầu vào thực tế; vị trí nhãn không phải bảo đảm duy nhất về cache hit.

## 3. Quy tắc cú pháp: khóa, giá trị và cách ghi nhãn

### 3.1. Một nhãn hoặc nhiều nhãn

```dockerfile
LABEL com.example.service="orders-api"
LABEL com.example.team="platform"
```

Hoặc gộp các nhãn liên quan:

```dockerfile
LABEL com.example.service="orders-api" \
      com.example.team="platform" \
      com.example.environment="test"
```

Mỗi nhãn có **khóa** và **giá trị chuỗi**. Dùng dạng `key=value` để rõ ràng; cú pháp kế thừa dạng `LABEL key value` có ý nghĩa khác khi ghi nhiều từ và nên tránh trong Dockerfile mới.

### 3.2. Dấu cách và ký tự đặc biệt

Giá trị có khoảng trắng cần được quote/escape theo cú pháp Dockerfile:

```dockerfile
LABEL org.opencontainers.image.title="Orders API" \
      org.opencontainers.image.description="API xu ly don hang"
```

Không viết một giá trị chứa dấu cách như những token không được quote rồi kỳ vọng parser tự hiểu đó là một chuỗi. Với dấu nháy hoặc ký tự đặc biệt, cần kiểm tra quy tắc escape của Dockerfile frontend đang sử dụng.

**Chú ý:** nhãn không phải cấu trúc JSON lồng nhau. Nếu muốn lưu một object JSON, người dùng phải mã hóa thành chuỗi và công cụ đọc phải tự parse; đối với metadata quản trị phổ biến, nên ưu tiên những khóa đơn giản, dễ tìm kiếm.

### 3.3. Quy ước đặt khóa theo namespace

Để tránh trùng khóa giữa các nhóm, nên sử dụng tiền tố reverse-DNS mà tổ chức kiểm soát:

```text
com.example.team=platform
com.example.service=orders-api
com.example.owner=infra
com.example.release.channel=staging
```

Với metadata image phổ biến, có thể sử dụng khóa đã được cộng đồng/OCI chuẩn hóa như `org.opencontainers.image.*`.

Không tự tạo khóa thuộc các namespace do Docker sử dụng, ví dụ `com.docker.*` hoặc `io.docker.*`. Các khóa `com.docker.compose.*` là metadata Compose quản lý khi tạo container; tránh ghi đè theo cách gây hiểu nhầm hệ thống.

Nên xây dựng **từ điển nhãn** trong tổ chức: tên khóa, ý nghĩa, phạm vi hợp lệ, chủ sở hữu và quy trình cập nhật. Tránh việc một nhóm viết `com.example.env=prod`, nhóm khác viết `com.example.environment=production` rồi script lọc bỏ sót đối tượng.

### 3.4. Kế thừa và ghi đè nhãn

Nếu image nền đã có labels, image dẫn xuất có thể **kế thừa** chúng. Khi Dockerfile mới khai báo cùng một khóa, giá trị mới có thể ghi đè giá trị được kế thừa trong config cuối.

```dockerfile
FROM alpine:3.21
LABEL com.example.component="base"
LABEL com.example.component="worker"
```

Image cuối có giá trị `worker` cho khóa `com.example.component` (không có hai giá trị độc lập cùng khóa). Nên tránh khai báo một khóa nhiều lần nếu không có lý do rõ ràng, vì làm khó người đọc lịch sử build.

**Lưu ý multi-stage:** `COPY --from=build ...` chuyển các **tệp được chọn** từ stage `build`, không tự sao chép labels của stage đó sang image cuối. Nếu cần nhãn truy vết trên artifact phát hành, phải đảm bảo chúng có trong **stage cuối** hoặc được kế thừa từ base của stage cuối.

## 4. Các nhãn OCI thường dùng để nhận diện và truy vết

Tập khóa `org.opencontainers.image.*` giúp các công cụ khác nhau có ngôn ngữ mô tả artifact thống nhất hơn. Những khóa hay gặp:

| Khóa | Ý nghĩa gợi ý | Ví dụ |
| --- | --- | --- |
| `org.opencontainers.image.title` | Tên dễ đọc của image/ứng dụng | `orders-api` |
| `org.opencontainers.image.description` | Mô tả ngắn | `HTTP API for orders` |
| `org.opencontainers.image.version` | Phiên bản phát hành do dự án quy định | `1.4.2` |
| `org.opencontainers.image.revision` | Revision của nguồn, thường là Git commit | `a2b3c4d...` |
| `org.opencontainers.image.source` | URL tới nguồn mã hoặc dự án | `https://example.com/team/orders-api` |
| `org.opencontainers.image.created` | Thời điểm tạo artifact, thường ở dạng RFC 3339 | `2026-11-30T00:00:00Z` |
| `org.opencontainers.image.licenses` | Định danh giấy phép theo quy ước phù hợp | `Apache-2.0` |
| `org.opencontainers.image.documentation` | URL tài liệu sử dụng | `https://example.com/docs/orders-api` |
| `org.opencontainers.image.authors` | Tác giả/nhóm liên hệ | `Platform Team` |
| `org.opencontainers.image.vendor` | Nhà cung cấp hoặc tổ chức phát hành | `Example Organization` |

Các URL và tên trong bảng chỉ là ví dụ. Không coi chúng là tài liệu, repository hoặc dịch vụ thực sự tồn tại.

### Nhãn OCI khác OCI annotations ở mức kỹ thuật

Các tên khóa OCI này thường được **dùng làm Dockerfile labels** trong `Config.Labels`. Trong hệ sinh thái OCI, cùng hệ thống tên khóa có thể xuất hiện dưới dạng **annotations** trên manifest, index hoặc descriptor tùy công cụ phát hành. **Image config labels và manifest/index annotations là những vị trí metadata khác nhau.**

Điều đó có nghĩa:

- `docker image inspect ... .Config.Labels` đọc **nhãn trong config của image mà Docker Engine đang giữ**.
- Công cụ xem OCI manifest/index ở registry có thể hiển thị **annotations khác** hoặc không hiển thị config labels theo cùng định dạng.
- Gắn `LABEL org.opencontainers.image.revision=...` trong Dockerfile **không tự bảo đảm** mọi manifest annotation cũng có khóa tương ứng.
- Cần xác định công cụ downstream đọc từ **config labels**, **annotations**, hay **attestation** trước khi thiết kế pipeline.

### Nên lưu những thông tin gì?

Một bộ tối thiểu, hữu ích cho truy vết:

```dockerfile
LABEL org.opencontainers.image.title="orders-api" \
      org.opencontainers.image.version="1.4.2" \
      org.opencontainers.image.revision="a2b3c4d" \
      org.opencontainers.image.source="https://example.com/team/orders-api" \
      com.example.team="platform"
```

`version` và `revision` trả lời hai câu hỏi khác nhau. Nhiều commit có thể thuộc một release candidate; một tag có thể bị trỏ lại; còn image digest xác định một artifact cụ thể. Không dùng chuỗi version trong label để thay thế cơ chế pin/vérify digest.

## 5. Gắn version và Git revision tự động từ pipeline build

Gõ thủ công commit hash vào Dockerfile dễ bị quên khi phát hành. Thực tế có thể lấy `version`, `revision` và `created` từ CI rồi truyền vào build dưới dạng **build arguments không nhạy cảm**.

Ví dụ Dockerfile:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY hello.sh ./hello.sh
CMD ["sh", "/app/hello.sh"]

ARG BUILD_VERSION=dev
ARG VCS_REF=unknown
ARG BUILD_DATE=unknown

LABEL org.opencontainers.image.title="hello-metadata" \
      org.opencontainers.image.description="Docker LABEL training" \
      org.opencontainers.image.version="${BUILD_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.source="https://example.com/team/hello-metadata" \
      com.example.team="platform"
```

Ví dụ truyền dữ liệu từ Bash khi working directory là repository Git phù hợp:

```bash
REVISION="$(git rev-parse HEAD)"
DATE_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

docker build \
  --build-arg BUILD_VERSION=1.4.2 \
  --build-arg "VCS_REF=$REVISION" \
  --build-arg "BUILD_DATE=$DATE_UTC" \
  -t hello-metadata:1.4.2 .
```

Đây là **mẫu quy trình**, chỉ chạy được sau khi `hello.sh` và Dockerfile tồn tại, Git hoạt động và repository hiện tại phù hợp. Trên PowerShell, cú pháp truyền biến shell khác.

Tại thời điểm Dockerfile xử lý `LABEL`, frontend hỗ trợ phép thay thế biến đã khai báo bằng `ARG`/`ENV`. `ARG` dùng làm giá trị build-time và không tự trở thành biến môi trường runtime; **nhưng giá trị có thể được lưu vào metadata nhãn và các đầu ra build khác**. Chỉ dùng dữ liệu công khai hoặc được phép hiển thị.

### Không truyền secret qua `ARG` hoặc `LABEL`

Không thực hiện:

```dockerfile
# Không làm theo: sẽ lưu thông tin nhạy cảm trong metadata image.
ARG API_TOKEN
LABEL com.example.api-token="${API_TOKEN}"
```

Người có quyền đọc image config ở local Engine hoặc registry có thể thấy token; metadata cũng có thể được thu thập bởi công cụ scan, logging và artifact inventory. Với secret cần thiết trong bước build, dùng **BuildKit secret mount / SSH mount** có kiểm soát và không ghi giá trị vào output cuối.

Nếu đã lỡ đưa token vào label của image được phát hành, chỉ sửa Dockerfile hoặc xóa tag không đủ: cần **thu hồi/rotate credential**, rà soát nơi image đã được lưu/sao chép, và phát hành artifact sạch.

### Có thể truyền nhãn từ lệnh build

Một số workflow không muốn sửa Dockerfile chỉ để đổi metadata:

```bash
docker build \
  --label com.example.pipeline="ci" \
  --label com.example.release.channel="candidate" \
  -t hello-metadata:candidate .
```

`docker build --label` đặt labels cho **image output**, hữu ích khi CI bổ sung metadata của lần build. Các nhãn được khai báo ở Dockerfile và các nhãn truyền từ CLI cần được thống nhất để tránh xung đột khóa hoặc giá trị không nhất quán. Nếu định nghĩa cùng khóa ở nhiều nơi, kiểm tra **kết quả image cuối** thay vì dựa vào giả định thứ tự áp dụng của mọi frontend/builder.

## 6. Phân biệt image labels với container labels

**Image labels** thuộc metadata của artifact image. **Container labels** thuộc cấu hình của từng container đã được tạo từ image. Hai tập này có quan hệ kế thừa nhưng không hoàn toàn giống nhau.

| Câu hỏi | Image labels | Container labels |
| --- | --- | --- |
| Được cấu hình ở đâu? | Dockerfile `LABEL` hoặc tùy chọn `docker build --label` | `docker run --label`, `--label-file`, cấu hình Compose service |
| Được xem bằng lệnh nào? | `docker image inspect` | `docker container inspect` |
| Gắn với đối tượng nào? | Image dùng làm khuôn mẫu | Instance/container cụ thể |
| Đổi khi `docker restart`? | Không thay image | Không tự cập nhật theo Dockerfile/Compose mới |
| Cập nhật khi build image mới? | Có thể thay metadata image mới | Container cũ không tự lấy nhãn mới |
| Có thể chứa thông tin môi trường chạy? | Chỉ nên mô tả thuộc tính artifact tương đối ổn định | Thích hợp hơn cho deployment environment, instance hoặc project |

Ví dụ image có label:

```dockerfile
LABEL org.opencontainers.image.version="1.4.2"
```

Khi tạo container:

```bash
docker run -d \
  --name app-instance \
  --label com.example.environment="staging" \
  --label com.example.deployment="release-42" \
  nginx:alpine
```

Lệnh ví dụ dùng `nginx:alpine`, nên **không tự có version label trong Dockerfile ở trên** trừ khi image Nginx thực tế có một nhãn tương ứng. Mục đích là minh họa những nhãn được gắn lúc tạo container; hãy kiểm tra cụ thể thay vì coi hai ví dụ là cùng image.

```bash
docker image inspect --format \
  '{{json .Config.Labels}}' \
  nginx:alpine

docker container inspect --format \
  '{{json .Config.Labels}}' \
  app-instance
```

Nhãn của image thường được áp dụng cho container khi tạo; `docker run --label` có thể bổ sung hoặc ghi đè khóa cùng tên trên container được tạo. Việc thay label của image đã build **không đồng bộ ngược vào container cũ**.

**Không có lệnh phổ thông `docker update --label` để sửa tùy ý tất cả labels của container đang tồn tại.** Nếu cần cập nhật nhãn theo cấu hình chính thức, thường phải **tạo lại container**. `docker rename` chỉ đổi tên quản trị, `docker restart` chỉ chạy lại tiến trình cùng container.

### Phạm vi của label khác phạm vi image tag

- Image có thể mang một hoặc nhiều tag cùng tham chiếu đến cùng image ID.
- Image labels nằm trong config của image đó; đổi tag bằng `docker tag` không làm Dockerfile labels thay đổi.
- Container có ID/name riêng; dùng label để nhóm các instance theo service/team/release, nhưng vẫn cần ID để xác định instance cụ thể.
- Tên Docker Engine hoặc context quyết định tập đối tượng đang kiểm tra. Hai máy chủ khác nhau có thể có các container cùng tên, cùng nhãn nhưng không phải cùng instance.

## 7. Quan sát nhãn với Docker CLI

### 7.1. Xem toàn bộ labels của image

```bash
docker image inspect --format \
  '{{json .Config.Labels}}' \
  hello-metadata:1.4.2
```

Định dạng JSON tiện cho kiểm tra tự động; nếu cần một khóa cụ thể, dùng Go template:

```bash
docker image inspect --format \
  '{{index .Config.Labels "org.opencontainers.image.version"}}' \
  hello-metadata:1.4.2

docker image inspect --format \
  '{{index .Config.Labels "org.opencontainers.image.revision"}}' \
  hello-metadata:1.4.2
```

Nếu khóa không tồn tại, template có thể hiển thị giá trị rỗng hoặc một cách biểu diễn thiếu giá trị tùy trường hợp; không nên âm thầm mặc định `unknown` là commit thực khi triển khai.

### 7.2. Lọc image theo nhãn

```bash
docker image ls \
  --filter "label=org.opencontainers.image.title=hello-metadata"

docker image ls \
  --filter "label=com.example.team"
```

Bộ lọc dạng `label=key=value` tìm image mang khóa và giá trị tương ứng; `label=key` tìm image mang khóa. Các lệnh đọc danh sách đối tượng ở **local Docker Engine được CLI chọn**.

Trên hệ thống có nhiều image, lọc nhãn giúp phân loại, nhưng không đủ để xác nhận một artifact được phê duyệt: tên và giá trị nhãn có thể do người tạo image tự chọn.

### 7.3. Xem nhãn của container

```bash
docker ps -a \
  --filter "label=com.example.environment=staging"

docker container inspect --format \
  '{{json .Config.Labels}}' \
  app-instance
```

`docker ps` không có `-a` chỉ liệt kê container đang chạy, nên có thể bỏ sót instance đã dừng. Nếu cần thao tác dừng/xóa theo bộ lọc nhãn, **phải đối chiếu ID, context và phạm vi ảnh hưởng**. Không tạo script xóa hàng loạt từ nhãn môi trường không được kiểm chứng.

## 8. LABEL trong Docker Compose và sự khác biệt quan trọng

Compose có thể vừa **build image** vừa **tạo container**, nên hai nơi gắn nhãn có ý nghĩa khác nhau:

```yaml
services:
  api:
    build:
      context: .
      labels:
        org.opencontainers.image.title: "compose-api-image"
        com.example.build.team: "platform"
    image: compose-api:dev
    labels:
      com.example.environment: "lab"
      com.example.service: "api"
    command: ["sleep", "600"]
```

Cấu hình giả định Dockerfile và các đầu vào build tồn tại trong context `.`.

| Vị trí trong Compose | Đối tượng được gắn nhãn | Công dụng |
| --- | --- | --- |
| `services.api.build.labels` | **Image được build** | Mô tả artifact/image hoặc metadata quá trình build |
| `services.api.labels` | **Container được tạo cho service** | Mô tả môi trường triển khai và instance/service |
| `services.api.deploy.labels` | **Service metadata** trong ngữ cảnh deployment hỗ trợ | Không đồng nghĩa container labels trong mọi nền tảng |
| `com.docker.compose.*` | Nhãn do Compose tự quản lý trên các đối tượng liên quan | Liên kết project/service; không nên tự sửa |

Sau khi tạo project thử nghiệm, có thể kiểm tra:

```bash
docker compose config
docker compose up -d --build

docker image inspect --format \
  '{{json .Config.Labels}}' \
  compose-api:dev

docker compose ps
```

Để xem nhãn container service theo Compose, xác định container ID:

```bash
docker compose ps -q api
```

Sau đó dùng kết quả ID với:

```bash
docker container inspect --format \
  '{{json .Config.Labels}}' \
  CONTAINER_ID
```

`CONTAINER_ID` chỉ là chỗ giữ chỗ; thay bằng ID thật từ câu lệnh trước. Khi hoàn tất với đúng project thử nghiệm:

```bash
docker compose down
```

Lệnh `down` có thể xóa container và network của project, nên không chạy ở project đang phục vụ người dùng nếu chưa đánh giá tác động.

**Lưu ý:** nếu đã sửa `build.labels` hoặc Dockerfile labels, `docker compose restart` **không** tự build hoặc thay image đã gắn với container. Cần quy trình build và tạo lại container phù hợp (`docker compose up -d --build`, và khi cần chủ động dùng `--force-recreate` theo đánh giá). Dữ liệu phải nằm ở volume hoặc lưu trữ bền vững nếu container có thể được tạo lại.

## 9. Thực hành: cùng filesystem, khác metadata

Bài thực hành giúp quan sát bằng chứng thay vì ghi nhớ máy móc:

1. Build image v1 với version/revision label.
2. Build image v2 với **cùng các file filesystem**, chỉ đổi giá trị labels.
3. So sánh **image ID**, **RootFS.Layers** và bộ labels.
4. Tạo container có thêm label của môi trường, so sánh metadata container với image.

**Điều kiện:** có Docker CLI, Docker Engine/BuildKit chạy Linux containers và có thể tải `alpine:3.21`. Làm trong một thư mục thực hành riêng. Các tên `label-lab:*` và `label-lab-run` chỉ dùng cho bài tập; nếu trùng tài nguyên quan trọng, hãy chọn tên khác.

### Bước 1 — Tạo file ứng dụng và Dockerfile

Tạo `hello.sh`:

```sh
#!/bin/sh
printf 'Hello from LABEL lab\n'
```

Tạo `Dockerfile`:

```dockerfile
FROM alpine:3.21

WORKDIR /app
COPY hello.sh ./hello.sh
CMD ["sh", "/app/hello.sh"]

ARG BUILD_VERSION=dev
ARG VCS_REF=unknown

LABEL org.opencontainers.image.title="label-lab" \
      org.opencontainers.image.description="Docker metadata example" \
      org.opencontainers.image.version="${BUILD_VERSION}" \
      org.opencontainers.image.revision="${VCS_REF}" \
      org.opencontainers.image.source="https://example.com/team/label-lab" \
      com.example.team="platform"
```

Tạo `.dockerignore`:

```dockerignore
.git
.env
.env.*
*.key
*.pem
*.log
```

Ở đây `LABEL` đặt gần cuối để dễ thay đổi metadata mà không ảnh hưởng những bước đã copy file vào image. `ARG` là giá trị của quá trình build. Không dùng `ARG` để truyền mật khẩu, khóa API hay private key.

### Bước 2 — Build image v1

```bash
docker build \
  --build-arg BUILD_VERSION=1.0.0 \
  --build-arg VCS_REF=lab-revision-a \
  -t label-lab:v1 .
```

Quan sát:

```bash
docker image inspect --format \
  'id={{.Id}}' label-lab:v1

docker image inspect --format \
  '{{json .Config.Labels}}' label-lab:v1

docker image inspect --format \
  '{{json .RootFS.Layers}}' label-lab:v1

docker image history label-lab:v1
docker run --rm label-lab:v1
```

Kết quả `docker run` kỳ vọng in `Hello from LABEL lab`. File `hello.sh` là nội dung filesystem, còn các nhãn ở config có thể xem qua image inspect.

### Bước 3 — Chỉ đổi nhãn khi build image v2

Không sửa `Dockerfile` hoặc `hello.sh`, chỉ đổi hai build arguments:

```bash
docker build \
  --build-arg BUILD_VERSION=1.1.0 \
  --build-arg VCS_REF=lab-revision-b \
  -t label-lab:v2 .
```

So sánh:

```bash
docker image inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  label-lab:v1

docker image inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  label-lab:v2

docker image inspect --format \
  '{{json .RootFS.Layers}}' label-lab:v1

docker image inspect --format \
  '{{json .RootFS.Layers}}' label-lab:v2
```

Trong điều kiện nguồn build và base image không đổi:

- `org.opencontainers.image.version` và `revision` **khác nhau**.
- Image config/ID **dự kiến khác nhau** vì metadata config khác.
- Các filesystem layer DiffID **dự kiến giữ nguyên**, vì không thay đổi dữ liệu được `COPY` hoặc tạo bởi `RUN`.

Nếu không giống kỳ vọng, kiểm tra base image có thay đổi, builder/platform, các bước sinh dữ liệu không tái lập và đầu vào build thực tế.

### Bước 4 — Thêm label riêng cho container

```bash
docker run \
  --name label-lab-run \
  --label com.example.environment="training" \
  --label com.example.deployment="exercise-01" \
  label-lab:v2
```

Container kết thúc sau khi in thông báo, nhưng vẫn tồn tại vì không dùng `--rm`. Kiểm tra:

```bash
docker container inspect --format \
  'id={{.Id}} labels={{json .Config.Labels}}' \
  label-lab-run

docker ps -a \
  --filter "label=com.example.environment=training"
```

Kết quả: nhãn có trong image v2 thường xuất hiện trên container, đồng thời có thêm hai nhãn thuộc instance được gắn khi `docker run`.

### Bước 5 — Chứng minh label không đổi khi restart

Vì chương trình kết thúc rất nhanh, dùng `docker start` để chạy lại container đã dừng:

```bash
docker start -a label-lab-run

docker container inspect --format \
  '{{json .Config.Labels}}' label-lab-run
```

Container vẫn có các nhãn đã thiết lập **khi tạo**. Nó không tự lấy metadata mới nếu sau đó bạn build lại image hoặc đổi nội dung Dockerfile. Với workload cần chạy lâu, nguyên tắc này cũng đúng khi `docker restart`.

### Bước 6 — Dọn dẹp tài nguyên thử nghiệm

```bash
docker rm label-lab-run
docker image rm label-lab:v1 label-lab:v2
```

Chỉ xóa đúng container và image tag của bài tập. Nếu đang có container dùng image, Docker có thể từ chối xóa; không mặc định thêm `-f` và không xóa toàn bộ image trên máy.

## 10. LABEL, image tag, digest và bằng chứng chuỗi cung ứng

### 10.1. Đừng coi nhãn là định danh bất biến

| Thông tin | Điều nó cho biết | Giới hạn |
| --- | --- | --- |
| Image tag: `orders-api:1.4.2` | Tên phiên bản do registry/người dùng quản lý | Tag có thể được trỏ đến image khác |
| Image config ID | Digest của metadata config theo mô hình image thông dụng | Không đồng nhất digest manifest/OCI index |
| Manifest hoặc index digest | Digest của artifact manifest/index tương ứng | Cần biết nền tảng khi dùng image đa kiến trúc |
| `org.opencontainers.image.version` | Phiên bản do bên build công bố | Không tự xác minh source hoặc artifact |
| `org.opencontainers.image.revision` | Revision được ghi trong metadata | Có thể nhập sai hoặc cố ý khai gian |
| SBOM | Bảng kê thành phần phần mềm của artifact được tạo/phân tích | Cần kiểm tra chất lượng và liên kết tới đúng artifact |
| Provenance/attestation | Bằng chứng về quá trình build theo định dạng và công cụ tương ứng | Cần xác minh người ký, nguồn và nội dung |
| Chữ ký artifact | Cơ chế kiểm tra chữ ký trên nội dung tham chiếu | Cần chính sách tin cậy với khóa/danh tính bên ký |

Một release có thể được biểu diễn bằng tên tag và version label, nhưng quy trình triển khai nên ghi lại **digest**, nguồn registry, nền tảng (OS/architecture) và bằng chứng build phù hợp. Cùng một tag đa kiến trúc có thể dẫn tới nhiều manifest/config riêng cho từng nền tảng.

### 10.2. Nhãn giúp liên kết, không thay thế chứng thực

Giả sử labels công bố:

```text
org.opencontainers.image.source=https://example.com/team/orders-api
org.opencontainers.image.revision=abc123
org.opencontainers.image.version=1.4.2
```

Một người build image khác hoàn toàn có thể tự ghi ba giá trị y hệt. Để xác minh image thực sự xuất phát từ commit đó, cần kết nối artifact digest với pipeline được kiểm soát, quyền của builder, attestation/provenance hoặc chữ ký theo chính sách tổ chức.

Nhãn `com.example.security.approved=true` **không được coi là chứng nhận** khi chính người build có quyền ghi `true`. Bộ kiểm soát nên xác thực bằng nguồn dữ liệu đáng tin cậy chứ không chỉ đọc nhãn bên trong artifact đang bị đánh giá.

### 10.3. Bảo mật metadata

Không đưa vào label:

- Mật khẩu, token, API key, secret truy cập database, private key.
- Dữ liệu cá nhân hoặc định danh người dùng không cần thiết.
- URL có chứa token hoặc thông tin truy cập nội bộ không được phép tiết lộ.
- Toàn bộ nội dung cấu hình nhạy cảm, chứng chỉ/credential hoặc dấu vết hệ thống không cần thiết.

Các giá trị label có thể xuất hiện trong `docker image inspect`, `docker history --no-trunc`, registry, công cụ quét, dashboard hoặc artifact inventory. Ngay cả khi label không hiển thị trong container filesystem, nó **vẫn có thể được đọc từ metadata**. Nếu cần giữ bí mật, không lưu vào image.

## 11. Các lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Khả năng nguyên nhân | Cách kiểm tra / xử lý |
| --- | --- | --- |
| `docker image inspect` không thấy label mới | Image đang dùng tag cũ, build chưa thành công hoặc kiểm tra sai Engine | Xem image ID, tag, context và build log |
| `LABEL ...` hiển thị trong history nhưng không thấy file tương ứng | LABEL chỉ thay metadata config | Đọc `.Config.Labels` thay vì tìm file |
| Thay version label khiến image ID thay đổi | Config digest thay đổi, dù layer filesystem có thể giữ nguyên | So sánh `.Id`, `.RootFS.Layers` và labels |
| Container vẫn giữ label cũ sau khi rebuild image | Container cũ không tự lấy lại metadata image mới | Tạo lại container theo quy trình triển khai |
| Label hiện diện ở build stage nhưng biến mất trên image cuối | Multi-stage không tự chuyển nhãn giữa các stage khi `COPY --from` | Đặt label tại final stage |
| Lọc `docker ps` không thấy container | Container đã dừng, sai khóa/value hoặc sai Engine | Dùng `docker ps -a`, xem `.Config.Labels`, kiểm tra context |
| Version/revision thành `unknown` | Không truyền `--build-arg`, biến môi trường CI bị thiếu | Kiểm tra nguồn biến và lệnh build |
| Nhãn có dấu cách bị tách sai | Quote/escape Dockerfile không hợp lệ | Dùng `LABEL key="value with spaces"` |
| Dockerfile sửa nhưng nhãn trong image không đổi | Build cache, build sai Dockerfile/context hoặc kiểm tra sai tag | Kiểm tra `-f`, context và image ID thực tế |
| `docker compose restart` không cập nhật nhãn | Restart không build hoặc recreate | Dùng quy trình Compose build/up phù hợp |
| Nhãn khai báo `production` nhưng container chạy ở test | Nhãn tự khai báo không phản ánh phạm vi Engine thật | Đối chiếu context, deployment record và tài khoản CI |
| Công cụ đọc OCI annotations không thấy nhãn Dockerfile | Config labels và manifest annotations là các vị trí khác nhau | Kiểm tra công cụ đang đọc artifact nào |
| Truy vết commit không khớp image | Revision được nhập sai, tag bị thay, pipeline không khóa source | Đối chiếu digest, source checkout và provenance |
| Lộ credential trong label | Metadata đã đưa secret vào artifact | Rotate credential, rà soát phạm vi phát tán, phát hành image sạch |

### Cách điều tra theo thứ tự

Khi không thấy label mong đợi:

1. **Kiểm tra Docker context:** CLI có đang trỏ đến đúng Docker Engine không?
2. **Kiểm tra image ID/tag:** bạn đã build và đọc đúng artifact chưa?
3. **Kiểm tra `.Config.Labels`:** khóa có tồn tại đúng kiểu chữ, dấu chấm và giá trị không?
4. **Kiểm tra bước build:** Dockerfile được chọn bằng `-f`, context và build args có đúng không?
5. **Nếu dùng multi-stage:** label đã được đặt trong stage xuất image cuối chưa?
6. **Nếu dùng Compose:** đang cần image `build.labels` hay instance `services.*.labels`?
7. **Nếu dùng registry/OCI:** công cụ downstream đọc config labels hay annotations? Digest và platform có đúng không?

Không nên kết luận “Docker làm mất metadata” chỉ từ việc một công cụ không tìm thấy một khóa; trước hết phải xác định **đối tượng và lớp metadata** mà công cụ đó đọc.

## 12. Checklist gắn nhãn cho image trong CI/CD

| Nội dung cần kiểm tra | Mục đích |
| --- | --- |
| Dùng khóa `org.opencontainers.image.*` hoặc namespace nội bộ được quy ước | Giảm xung đột và tăng tương thích |
| Có `title`, `version`, `revision`, `source` khi có căn cứ rõ ràng | Liên kết image với release và mã nguồn |
| Revision và thời điểm lấy từ pipeline đáng tin, không gõ tay tùy tiện | Giảm metadata sai lệch |
| Không chứa secret/credential/thông tin cá nhân | Ngăn rò rỉ qua image config |
| Các nhãn thường đổi nằm cuối quá trình build khi phù hợp | Hạn chế tác động tới cache của bước tốn kém |
| Đối chiếu image labels và runtime container labels | Tránh nhầm thuộc tính artifact với deployment |
| Kiểm tra final stage trong multi-stage build | Bảo đảm metadata có trên image phát hành |
| Ghi cả tag, digest, platform, builder và revision | Tăng khả năng truy vết |
| Kết hợp SBOM, provenance/attestation, chữ ký nếu chính sách yêu cầu | Đánh giá nguồn gốc bằng bằng chứng độc lập |
| Không dùng nhãn tự khai báo để tự phê duyệt bảo mật | Tránh tin cậy dữ liệu do đối tượng bị đánh giá tự cung cấp |
| Chạy `docker image inspect` và kiểm tra artifact sau build | Phát hiện build args trống hoặc metadata sai |
| Tạo lại container khi cần áp dụng image/label mới | Tránh nghĩ restart sẽ cập nhật cấu hình |

## 13. Câu hỏi tự kiểm tra

1. `LABEL` trong Dockerfile lưu thông tin ở đâu: filesystem layer hay image config?
2. Vì sao thay một `LABEL` có thể thay image ID dù nội dung file không đổi?
3. `LABEL` và `ENV` khác nhau như thế nào về mục đích và việc sử dụng khi container chạy?
4. Vì sao nên đặt namespace cho khóa nhãn của tổ chức?
5. `org.opencontainers.image.version` và `org.opencontainers.image.revision` trả lời hai câu hỏi khác nhau thế nào?
6. Metadata label trong Docker image config có phải chính là OCI manifest annotation không?
7. Dockerfile gắn `LABEL` ở build stage, sau đó `COPY --from` sang final stage: label có tự chuyển theo không?
8. Vì sao `ARG VCS_REF` có thể phù hợp để truyền Git revision nhưng không nên dùng để truyền API token?
9. `docker build --label` được dùng cho tình huống gì? Cần kiểm tra điều gì khi Dockerfile và CLI cùng khai báo một khóa?
10. Image label khác container label như thế nào, đặc biệt sau khi tạo container?
11. Trong Compose, `build.labels` và `services.api.labels` gắn lên hai đối tượng nào?
12. `docker image ls --filter label=...` và `docker ps -a --filter label=...` đọc nhãn của những đối tượng nào?
13. Vì sao `docker compose restart` không tự cập nhật các labels mới?
14. Khi image có `source`, `revision` và `version` được khai báo đẹp, liệu có đủ bằng chứng image đó được build từ repository đã ghi không?
15. Khi phát hành image đa kiến trúc, vì sao cần hiểu digest của index và manifest nền tảng?
16. Nếu secret đã được lưu vào label trong image được push, cần làm gì ngoài việc xóa tag?
17. Vì sao label `com.example.security.approved=true` không nên là căn cứ duy nhất của policy cấp quyền?
18. Những thông tin và bằng chứng nào cần ghi nhận để truy vết image triển khai trên nhiều Docker Engine?

**Ghi nhớ:** `LABEL` tạo các cặp khóa–giá trị trong **image config** để nhận diện image, mô tả ứng dụng, phiên bản và nguồn mã. Dùng khóa OCI và namespace nội bộ nhất quán, lấy revision/version từ pipeline, kiểm tra kết quả bằng `docker image inspect`, và phân biệt **image labels** với **container labels** và **OCI annotations**. Labels giúp truy vết nhưng **không tự chứng thực nguồn gốc**; triển khai an toàn vẫn cần digest, quy trình build đáng tin, SBOM/provenance/chữ ký theo chính sách và không bao giờ lưu secret trong metadata.
