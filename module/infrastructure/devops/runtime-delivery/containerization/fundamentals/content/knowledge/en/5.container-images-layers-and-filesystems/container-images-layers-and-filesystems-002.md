# Phân biệt image manifest với image index cho nhiều nền tảng

Một image container có thể được phát hành cho nhiều kiến trúc CPU dưới cùng một tên và tag, chẳng hạn `my-app:1.4` dùng được trên cả `linux/amd64` và `linux/arm64`. Để làm được điều đó, registry thường lưu một **image index** (còn Docker gọi là manifest list) trỏ đến nhiều **image manifest** riêng, mỗi manifest mô tả image dành cho một nền tảng cụ thể.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image đóng gói ứng dụng qua các layer, cách runtime tạo container và cách phân phối image giữa những môi trường triển khai khác nhau. Hiểu rõ manifest và index giúp chọn đúng image theo nền tảng, kiểm tra nội dung đã push lên registry, tránh lỗi sai kiến trúc và quản lý digest khi phát hành image đa nền tảng.

## 1. Vì sao cần phân biệt manifest và index?

Image container không chỉ là một file tar duy nhất. Image được mô tả bằng metadata và các layer filesystem. Registry lưu các đối tượng này dưới dạng content-addressed blobs và manifests. Client dùng manifest để biết image gồm cấu hình nào và những layer nào cần tải.

Một image manifest thông thường mô tả một image cho một nền tảng. Ví dụ, image `my-app:1.4` dành cho `linux/amd64` có thể chứa một bộ layer và cấu hình riêng; bản `linux/arm64` có thể có bộ layer khác được build cho CPU ARM64.

Nếu phát hành hai image với hai tag khác nhau, người dùng phải biết chọn tag phù hợp. Image index giải quyết việc này bằng cách gom các tham chiếu đến nhiều manifest nền tảng vào một đối tượng cấp cao. Một tag có thể trỏ đến index, để client chọn manifest phù hợp với nền tảng đang chạy.

```mermaid
flowchart TD
    T[Tag: my-app:1.4] --> I[Image index / Docker manifest list]
    I -->|linux/amd64| MA[Manifest cho amd64]
    I -->|linux/arm64| MB[Manifest cho arm64]
    I -->|linux/arm/v7| MC[Manifest cho ARM v7]
    MA --> CA[Config amd64]
    MA --> LA[Layers amd64]
    MB --> CB[Config arm64]
    MB --> LB[Layers arm64]
    MC --> CC[Config arm/v7]
    MC --> LC[Layers arm/v7]
```

Điểm cốt lõi:

- **Image manifest** mô tả nội dung của một image cụ thể: config và danh sách layer.
- **Image index** mô tả một tập các descriptor, thường trỏ đến những manifest tương ứng với các nền tảng khác nhau.
- **Tag** là tên tham chiếu có thể thay đổi trong registry; với image đa nền tảng, tag thường trỏ đến index.

## 2. Image manifest là gì?

Image manifest là tài liệu JSON mô tả cách ghép các thành phần để tạo thành image. Theo OCI Image Specification, một manifest thường có các trường chính:

| Trường | Vai trò |
|---|---|
| `schemaVersion` | Phiên bản cấu trúc manifest; hiện phổ biến là `2` |
| `mediaType` | Loại nội dung của manifest, ví dụ OCI image manifest |
| `config` | Descriptor trỏ đến blob cấu hình image |
| `layers` | Danh sách descriptor trỏ đến các layer filesystem |
| `annotations` | Metadata bổ sung tùy chọn |
| `subject` | Liên kết đến một đối tượng khác trong các trường hợp hỗ trợ, chẳng hạn artifact liên quan |

Một manifest OCI tối giản có dạng minh họa như sau:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:111111...",
    "size": 7023
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:222222...",
      "size": 2810923
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:333333...",
      "size": 184032
    }
  ]
}
```

Các digest và kích thước trong ví dụ chỉ là dữ liệu minh họa. Trong registry thật, mỗi descriptor chứa digest của nội dung tương ứng và kích thước blob theo byte. Client dùng thông tin này để tải đúng blob và xác minh nội dung nhận được.

### 2.1. Config và layer khác nhau như thế nào?

Trường `config` trỏ đến image configuration. Config chứa metadata như OS, kiến trúc CPU, biến môi trường mặc định, working directory, user, command, entrypoint, lịch sử build và các thông tin cấu hình khác. Trường `layers` trỏ đến các lớp filesystem tạo nên nội dung image.

Ví dụ config của một image Linux có thể chứa:

```json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "Entrypoint": ["/app/server"],
    "Env": ["APP_ENV=production"]
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": ["sha256:aaaa...", "sha256:bbbb..."]
  }
}
```

Thông tin `architecture` và `os` ở đây thuộc config blob. Bản thân cấu trúc OCI image manifest cấp cao chủ yếu trỏ đến config và layers; nó không có trường `platform` theo cách mà descriptor của image index có.

Các layer thường là filesystem changeset đã đóng gói. Khi runtime chuẩn bị root filesystem, các layer được kết hợp theo thứ tự cùng một lớp ghi của container. Manifest mô tả layer nào thuộc image; nó không chứa toàn bộ dữ liệu layer bên trong JSON.

### 2.2. Media type của manifest

Một số media type thường gặp:

| Media type | Ý nghĩa |
|---|---|
| `application/vnd.oci.image.manifest.v1+json` | OCI image manifest |
| `application/vnd.oci.image.config.v1+json` | OCI image configuration |
| `application/vnd.oci.image.layer.v1.tar+gzip` | OCI layer dạng tar nén gzip |
| `application/vnd.oci.image.layer.v1.tar` | OCI layer dạng tar không nén |
| `application/vnd.docker.distribution.manifest.v2+json` | Docker schema 2 image manifest |
| `application/vnd.docker.container.image.v1+json` | Docker image configuration |
| `application/vnd.docker.image.rootfs.diff.tar.gzip` | Docker layer dạng tar nén gzip |

Media type cho biết cấu trúc và cách diễn giải nội dung. OCI và Docker schema 2 có nhiều điểm tương đồng, nhưng media type khác nhau. Công cụ và registry cần hỗ trợ loại nội dung được trao đổi.

## 3. Image index là gì?

OCI image index là một đối tượng JSON cấp cao chứa danh sách descriptor tham chiếu đến image manifest hoặc các đối tượng image phù hợp. Trong trường hợp đa nền tảng, mỗi descriptor thường có trường `platform` mô tả OS, kiến trúc và các thuộc tính liên quan.

Ví dụ một OCI image index có thể có dạng:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:aaaaaaaa...",
      "size": 1432,
      "platform": {
        "architecture": "amd64",
        "os": "linux"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:bbbbbbbb...",
      "size": 1436,
      "platform": {
        "architecture": "arm64",
        "os": "linux",
        "variant": "v8"
      }
    }
  ]
}
```

Index không liệt kê trực tiếp từng layer của mọi kiến trúc. Nó trỏ đến manifest tương ứng; mỗi manifest lại trỏ đến config và các layer riêng. Vì vậy, index giúp client khám phá những biến thể image có sẵn mà không phải tải tất cả nội dung image.

### 3.1. Docker manifest list

Docker dùng khái niệm **manifest list** cho cấu trúc tương tự image index của OCI. Docker schema 2 manifest list có media type:

```text
application/vnd.docker.distribution.manifest.list.v2+json
```

OCI image index có media type:

```text
application/vnd.oci.image.index.v1+json
```

Hai cấu trúc có mục đích gần nhau: chứa danh sách descriptor để chọn image phù hợp với nền tảng. Công cụ thường dùng cách gọi “multi-platform image” cho image được phát hành qua một index hoặc manifest list.

### 3.2. Trường platform trong descriptor

Descriptor trong index có thể chứa các thuộc tính:

| Thuộc tính | Ví dụ | Ý nghĩa |
|---|---|---|
| `os` | `linux`, `windows` | Hệ điều hành mục tiêu |
| `architecture` | `amd64`, `arm64`, `386`, `arm` | Kiến trúc CPU mục tiêu |
| `variant` | `v6`, `v7`, `v8` | Biến thể của một số kiến trúc, thường gặp với ARM |
| `os.version` | Giá trị phiên bản Windows | Phiên bản OS cụ thể khi cần phân biệt |
| `os.features` | Danh sách feature | Các tính năng OS cần thiết, ví dụ một số yêu cầu Windows |

Tên kiến trúc trong image metadata thường dùng quy ước như `amd64` và `arm64`, tương ứng với cách gọi phổ biến x86-64 và AArch64. Đừng giả định mọi chuỗi kiến trúc đều giống tên hiển thị của hệ điều hành hoặc tên CPU trên phần cứng.

Descriptor có thể chứa annotations và metadata khác. Platform metadata hỗ trợ client chọn biến thể phù hợp; nội dung config của manifest con vẫn cần nhất quán với nền tảng được công bố.

## 4. Luồng chọn image theo nền tảng

Giả sử registry có tag `registry.example.com/team/api:1.4` trỏ đến một image index chứa hai biến thể:

- `linux/amd64` với manifest digest `sha256:aaaa...`.
- `linux/arm64` với manifest digest `sha256:bbbb...`.

Khi một máy Linux AMD64 pull tag này, luồng khái quát như sau:

1. Docker Engine hoặc thành phần image service yêu cầu registry trả manifest được tag tham chiếu.
2. Registry trả image index hoặc Docker manifest list.
3. Client đọc danh sách descriptor và platform metadata.
4. Client chọn descriptor phù hợp với nền tảng mục tiêu, thường lấy từ daemon host hoặc từ tùy chọn `--platform`.
5. Client yêu cầu manifest con theo digest của descriptor đã chọn.
6. Manifest con cung cấp config và layer descriptors.
7. Client tải các blob cần thiết, xác minh digest và lưu image vào content store.

Máy ARM64 thực hiện quy trình tương tự nhưng chọn manifest `linux/arm64`. Cùng một tag do đó có thể mang đến những nội dung image khác nhau tùy nền tảng, trong khi người dùng vẫn dùng một tên image thống nhất.

```mermaid
sequenceDiagram
    participant User as Người dùng
    participant Engine as Docker Engine
    participant Registry as Registry
    User->>Engine: docker pull team/api:1.4
    Engine->>Registry: Yêu cầu manifest theo tag
    Registry-->>Engine: Image index / manifest list
    Note over Engine: Chọn descriptor theo OS/Arch mục tiêu
    Engine->>Registry: Yêu cầu manifest con theo digest
    Registry-->>Engine: Image manifest của nền tảng đã chọn
    Engine->>Registry: Tải config và các layer blobs
    Registry-->>Engine: Nội dung blobs
    Note over Engine: Xác minh digest và lưu image
    Engine-->>User: Pull hoàn tất
```

Nếu người dùng chỉ định nền tảng bằng `--platform`, Engine chọn biến thể theo yêu cầu đó thay vì mặc định nền tảng server. Nền tảng được yêu cầu cần có trong index và có thể chạy được trên môi trường hiện tại. Nếu không có descriptor phù hợp, pull có thể thất bại hoặc trả cảnh báo tùy công cụ và cấu hình.

## 5. Tag, manifest digest, index digest và image ID

Khi làm việc với registry, cần phân biệt tên tag và các loại digest. Đây là điểm quan trọng khi triển khai production, tạo cache và kiểm soát chuỗi cung ứng phần mềm.

| Định danh | Tham chiếu đến | Đặc điểm |
|---|---|---|
| Tag, ví dụ `api:1.4` | Một đối tượng registry được gắn tag, có thể là manifest hoặc index | Có thể được cập nhật để trỏ đến nội dung khác |
| Index digest | Nội dung JSON của image index / manifest list | Bất biến theo nội dung; xác định tập biến thể nền tảng |
| Manifest digest | Nội dung JSON của manifest một nền tảng | Xác định chính xác config và layer descriptors của biến thể đó |
| Config digest / local image ID trong nhiều công cụ | Blob cấu hình image | Không đồng nhất với manifest digest hoặc index digest |
| Layer digest | Blob của một layer | Xác định nội dung layer tương ứng |

Một tag đa nền tảng thường trỏ đến index. Khi pull tag trên AMD64, Engine tải manifest con AMD64; khi pull cùng tag trên ARM64, Engine tải manifest con ARM64. Index digest giống nhau trong hai lần pull nếu tag chưa đổi, nhưng manifest digest được chọn có thể khác.

Pin image bằng index digest giúp giữ cố định tập biến thể mà nhà phát hành công bố. Pin bằng manifest digest giúp cố định một biến thể nền tảng cụ thể. Trong quy trình triển khai đa nền tảng, cần quyết định rõ muốn khóa toàn bộ index hay chỉ một image manifest theo kiến trúc.

Docker image ID thường dựa trên digest của config blob. Vì thế, giá trị image ID hiển thị bởi `docker image inspect` không nhất thiết bằng digest của manifest mà registry dùng để phân phối image. Không nên so sánh hai giá trị này như thể chúng đại diện cùng một đối tượng.

## 6. Quan sát manifest và index bằng Docker tooling

Có một số lệnh hữu ích để xem cấu trúc image trên registry và image đã pull về máy.

### 6.1. Xem manifest list hoặc image index từ registry

Với Docker Buildx:

```bash
docker buildx imagetools inspect nginx:latest
```

Lệnh này hiển thị thông tin image trên registry, bao gồm digest, media type và danh sách nền tảng khi tag trỏ đến index/manifest list. Kết quả cụ thể phụ thuộc image, registry và phiên bản Buildx.

Để xem nội dung JSON thô:

```bash
docker buildx imagetools inspect --raw nginx:latest
```

Nếu đầu ra có trường `manifests` và mỗi phần tử có `platform`, đối tượng đang xem là image index hoặc manifest list. Nếu đầu ra có `config` và `layers` ở cấp cao nhất, đó thường là image manifest đơn nền tảng.

Một số môi trường có lệnh:

```bash
docker manifest inspect nginx:latest
```

Lệnh này cũng có thể hiển thị manifest hoặc manifest list, nhưng mức hỗ trợ và cách hiển thị phụ thuộc phiên bản Docker CLI. Với quy trình hiện đại dùng Buildx, `docker buildx imagetools inspect` thường là lựa chọn rõ ràng để kiểm tra image trên registry.

### 6.2. Kiểm tra image đã pull trên máy

Pull image cho nền tảng mặc định:

```bash
docker pull nginx:latest
```

Chỉ định nền tảng:

```bash
docker pull --platform linux/arm64 nginx:latest
```

Xem metadata của image đã lưu cục bộ:

```bash
docker image inspect nginx:latest
```

Lấy riêng OS và kiến trúc:

```bash
docker image inspect --format '{{.Os}}/{{.Architecture}}' nginx:latest
```

Đầu ra có thể là `linux/amd64` hoặc `linux/arm64` tùy biến thể image đã pull. Lệnh inspect cục bộ thường hiển thị metadata của image cụ thể đã lưu trên daemon, không phải toàn bộ danh sách platform của index trên registry.

### 6.3. Kiểm tra tag và digest

Khi cần tái lập một bản phát hành, nên ghi lại digest từ kết quả inspect registry hoặc metadata pull. Ví dụ cách tham chiếu:

```text
nginx@sha256:<index-digest>
```

Hoặc một manifest digest nền tảng:

```text
nginx@sha256:<platform-manifest-digest>
```

Các chuỗi trên là placeholder. Hãy sao chép digest thực từ registry của chính image đang triển khai. Không tự tạo digest và không thay thế digest bằng image ID nếu mục tiêu là khóa nội dung registry.

## 7. Build và push image cho nhiều nền tảng

Để phát hành một image hỗ trợ nhiều kiến trúc, có thể dùng Docker Buildx và khai báo danh sách platform trong một lần build. Ví dụ:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.4 \
  --push .
```

Lệnh trên yêu cầu builder build hai biến thể và push kết quả lên registry. Registry sẽ nhận các manifest nền tảng cùng image index/manifest list được tag `1.4` tham chiếu. Cần đăng nhập registry và cấu hình builder phù hợp trước khi chạy.

### 7.1. Vì sao Buildx cần builder phù hợp?

Buildx sử dụng BuildKit để thực hiện build. Tùy môi trường, builder có thể hỗ trợ nhiều kiến trúc thông qua:

- Máy build có CPU native tương ứng.
- QEMU user-mode emulation được cấu hình cho các kiến trúc khác.
- Builder từ xa có worker native cho từng kiến trúc.

Emulation giúp build tiện lợi nhưng có thể chậm hơn hoặc gặp giới hạn với một số workload. Với build production thường xuyên, builder có worker native cho kiến trúc mục tiêu có thể đem lại hiệu năng và độ tin cậy tốt hơn.

### 7.2. Kiểm tra kết quả sau khi push

Sau khi build và push, kiểm tra tag trên registry:

```bash
docker buildx imagetools inspect registry.example.com/team/api:1.4
```

Kết quả cần thể hiện những nền tảng dự kiến, ví dụ `linux/amd64` và `linux/arm64`. Nếu chỉ thấy một nền tảng, hãy kiểm tra lệnh build, builder, log BuildKit và kết quả push.

Có thể thử pull riêng từng nền tảng trên các host phù hợp:

```bash
docker pull --platform linux/amd64 registry.example.com/team/api:1.4
docker pull --platform linux/arm64 registry.example.com/team/api:1.4
```

Trên một host không chạy native kiến trúc được yêu cầu, việc pull có thể vẫn thành công nhưng chạy container cần hỗ trợ emulation hoặc một host phù hợp. Pull thành công không tự chứng minh binary bên trong image thực thi được trên phần cứng hiện tại.

## 8. Những lỗi thường gặp khi làm việc với image đa nền tảng

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `no matching manifest for ...` | Index không có descriptor cho OS/architecture được yêu cầu | Kiểm tra platform list bằng `imagetools inspect`; build và push biến thể còn thiếu |
| `exec format error` khi chạy container | Binary hoặc image không tương thích kiến trúc CPU, hoặc thiếu emulation | Kiểm tra `.Os`, `.Architecture`, binary trong image và nền tảng host |
| Pull tag trên hai máy cho kết quả khác nhau | Tag trỏ đến index đa nền tảng và mỗi máy chọn manifest khác | So sánh index digest và manifest digest theo từng platform |
| `imagetools inspect` chỉ hiện một platform | Tag có thể trỏ đến manifest đơn hoặc index chỉ chứa một descriptor | Kiểm tra kết quả build/push và nội dung raw manifest |
| Image ARM64 chạy trên AMD64 nhưng chậm | Đang dùng QEMU emulation hoặc lớp tương thích | Dùng image native cho host hoặc triển khai trên worker ARM64 |
| Digest không giống image ID local | Đang so sánh manifest/index digest với config digest | Phân biệt loại đối tượng mà mỗi digest định danh |
| Registry từ chối media type | Registry hoặc client không hỗ trợ định dạng manifest/index được push | Kiểm tra khả năng tương thích OCI/Docker schema và cấu hình registry |

Khi chẩn đoán, hãy xác định trước tag đang trỏ đến manifest hay index. Sau đó kiểm tra descriptor, platform, manifest digest, config và layer. Cách này giúp phân biệt lỗi thiếu biến thể, lỗi build binary và lỗi tương thích registry.

## 9. Các lưu ý khi phát hành image đa nền tảng

- Build và kiểm thử từng platform mục tiêu; không chỉ dựa vào việc build thành công trên máy phát triển.
- Dùng base image có hỗ trợ đầy đủ các kiến trúc cần phát hành.
- Đảm bảo binary, thư viện native và package được cài đúng kiến trúc đích.
- Kiểm tra image index sau khi push để xác nhận tất cả descriptor đã xuất hiện.
- Dùng digest khi cần triển khai bất biến và truy vết chính xác nội dung phát hành.
- Không giả định tag luôn trỏ đến index; tag có thể trỏ trực tiếp đến manifest đơn nền tảng.
- Kiểm tra registry và công cụ CI/CD có hỗ trợ media type OCI hoặc Docker manifest list mà pipeline phát hành sử dụng.
- Ghi nhận OS, architecture và variant trong ma trận build/test để phát hiện thiếu biến thể.
- Với Windows container, kiểm tra thêm `os.version` và yêu cầu tương thích giữa image với host Windows.

Image đa nền tảng không đảm bảo ứng dụng tự động tương thích với mọi kiến trúc. Manifest và index chỉ mô tả, liên kết và công bố các biến thể đã build; chất lượng binary, thư viện và hành vi ứng dụng vẫn cần được kiểm thử trên nền tảng mục tiêu.

## 10. Ghi nhớ

- Image manifest mô tả một image cụ thể bằng config descriptor và các layer descriptors.
- Image index (OCI) hoặc manifest list (Docker) chứa các descriptor trỏ đến nhiều manifest nền tảng.
- Platform metadata thường nằm trong descriptor của index; config của manifest con cũng mô tả OS và kiến trúc image.
- Client chọn manifest phù hợp theo nền tảng host hoặc theo tùy chọn `--platform`.
- Cùng một tag đa nền tảng có thể tải manifest khác nhau trên AMD64 và ARM64.
- Tag có thể thay đổi; index digest, manifest digest, config digest và layer digest định danh các đối tượng khác nhau.
- `docker buildx imagetools inspect` giúp kiểm tra image trên registry; `docker image inspect` xem metadata image đã pull cục bộ.
- Buildx có thể build và push nhiều platform trong cùng một lần chạy, tạo index/manifest list để registry phân phối.

Khi phân biệt được manifest đơn nền tảng với index đa nền tảng, người vận hành có thể phát hành một tag dùng chung cho nhiều kiến trúc, xác minh đúng biến thể và khóa chính xác nội dung image trong quy trình triển khai.
