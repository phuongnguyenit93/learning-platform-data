# Image, manifest và danh sách biến thể theo nền tảng

Một lệnh `docker pull alpine:3.23` có thể được chạy trên máy chủ Linux x86-64, máy ARM64 và nhiều nền tảng khác mà người dùng không phải tự chọn file tải về. Điều này không có nghĩa **một binary chạy được trên mọi CPU**. Registry thường lưu nhiều phiên bản image được xây dựng riêng cho từng nền tảng, còn **image index** (hoặc **manifest list**) giúp Docker tìm đúng phiên bản.

Để hiểu quá trình này, cần phân biệt bốn thứ thường bị gọi chung là “Docker image”: **tag**, **image index**, **image manifest** và **các blob chứa config/layer**. Bài thuộc chương **Image và layer** của mô-đun Docker; kiến thức này nối trực tiếp tới Dockerfile, BuildKit/Buildx, quá trình pull/push, triển khai trên Docker Engine và xử lý lỗi tương thích khi chạy container.

Sau bài học, bạn có thể đọc cấu trúc OCI image, nhận ra digest của từng đối tượng, quan sát các biến thể trong registry, hiểu Docker chọn biến thể nào khi pull, tự tạo image `linux/amd64` và `linux/arm64` bằng Buildx, đồng thời xác định nguyên nhân lỗi `no matching manifest` hoặc `exec format error`.

## 1. Bức tranh tổng thể: một tag có thể dẫn tới nhiều image

```mermaid
flowchart TD
    T["Registry tag: example.org/team/api:1.0"] --> I["OCI Image Index / Docker Manifest List"]
    I --> A["Manifest: linux/amd64"]
    I --> B["Manifest: linux/arm64"]
    I --> C["Manifest: windows/amd64 (nếu có)"]
    A --> AC["Config JSON: amd64"]
    A --> AL["Các layer blob: amd64"]
    B --> BC["Config JSON: arm64"]
    B --> BL["Các layer blob: arm64"]
    C --> CC["Config JSON: Windows"]
    C --> CL["Các layer blob: Windows"]
```

Luồng tổng quát khi chạy:

1. Docker CLI gửi yêu cầu pull/run một **image reference** đến Docker daemon hoặc thành phần quản lý image tương ứng.
2. Registry phân giải reference (tag hoặc digest) thành đối tượng manifest/index.
3. Nếu đó là **index/list**, Docker lựa chọn descriptor có **platform tương thích** với môi trường chạy hoặc `--platform` đã yêu cầu.
4. Docker lấy **manifest của biến thể**, rồi lấy **config** và các **layer blob** tương ứng, kiểm tra digest và chuẩn bị filesystem.
5. Runtime khởi tạo container từ image phù hợp. Nền tảng thực thi vẫn phải có kernel, CPU/ABI và tính năng hệ điều hành đáp ứng yêu cầu ứng dụng.

Một image reference cũng có thể dẫn **thẳng tới một image manifest đơn nền tảng**, không nhất thiết luôn qua index. Đừng nhầm **registry** (nơi phân phối artifact), **image** (artifact và metadata) với **container** (tiến trình được tạo để chạy từ image).

## 2. Những khái niệm nền tảng trong OCI Image Specification

OCI (*Open Container Initiative*) chuẩn hóa cách biểu diễn image và các thành phần để nhiều công cụ có thể trao đổi artifact tương thích. Trong hệ sinh thái Docker còn có các media type tương ứng của Docker Distribution; cấu trúc tương tự nhưng **giá trị `mediaType` có thể khác**.

| Đối tượng | Vai trò | Thông tin chính | Media type OCI tiêu biểu |
| --- | --- | --- | --- |
| **Image index** | Tập hợp các descriptor trỏ tới manifest, thường cho nhiều OS/CPU | `manifests[]`, `annotations` | `application/vnd.oci.image.index.v1+json` |
| **Image manifest** | Mô tả **một image cụ thể** | `config` và `layers[]` | `application/vnd.oci.image.manifest.v1+json` |
| **Image config** | Metadata cấu hình và filesystem của image | `os`, `architecture`, `config`, `rootfs.diff_ids`, `history` | `application/vnd.oci.image.config.v1+json` |
| **Layer blob** | Dữ liệu thay đổi filesystem được phân phối | Tar layer, thường được nén | Ví dụ `application/vnd.oci.image.layer.v1.tar+gzip` |
| **Descriptor** | Tham chiếu đến một đối tượng nội dung trong registry | `mediaType`, `digest`, `size`; có thể có `platform`/`annotations` | Không phải một loại image độc lập |

**Phân biệt tầng tham chiếu:** index liệt kê **manifest**; manifest liệt kê **config** và **layers**. Một image config không chứa tất cả bytes của ứng dụng. Các layer blob cũng không tự cho biết lệnh khởi động, environment hay nền tảng mà image nhắm tới.

Một **descriptor** là “phiếu chỉ đường” tới dữ liệu có nội dung xác định. Các trường thường thấy:

- `mediaType`: định dạng nội dung được tham chiếu.
- `digest`: mã băm định danh nội dung, thường ở dạng `sha256:...`.
- `size`: số byte của nội dung được mô tả bởi descriptor, không phải tổng dung lượng đĩa của container sau khi giải nén.
- `platform`: yêu cầu nền tảng nếu descriptor trỏ tới đối tượng có phụ thuộc nền tảng.
- `annotations`: metadata bổ sung (nếu được khai báo).

Registry và công cụ tiêu thụ image sử dụng **digest** để xác minh các bytes lấy về tương ứng với tham chiếu. Đó là nền tảng của cơ chế lưu trữ theo nội dung (*content-addressable storage*).

### OCI image manifest và Docker schema 2

Trong kết quả thực tế, bạn có thể gặp:

| Định dạng | Media type |
| --- | --- |
| OCI image manifest | `application/vnd.oci.image.manifest.v1+json` |
| Docker image manifest schema 2 | `application/vnd.docker.distribution.manifest.v2+json` |
| OCI image index | `application/vnd.oci.image.index.v1+json` |
| Docker manifest list | `application/vnd.docker.distribution.manifest.list.v2+json` |

Hai cặp trên thường phục vụ các mục đích tương ứng, nhưng cần đọc **media type thực tế** thay vì giả định mọi registry bắt buộc trả cùng một định dạng. Các công cụ Docker/Buildx hiện đại hỗ trợ xử lý những định dạng thường gặp này.

## 3. Bên trong một image manifest: config và layers

Một image manifest OCI cho **một biến thể**, chẳng hạn `linux/amd64`, có hình dạng rút gọn như sau. **Các digest trong ví dụ là ký hiệu minh họa, không dùng làm giá trị thật để pull.**

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:<config-digest>",
    "size": 2048
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<compressed-layer-1-digest>",
      "size": 4300000
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<compressed-layer-2-digest>",
      "size": 120000
    }
  ]
}
```

Image manifest **không nhất thiết chứa `os` và `architecture` ở cấp cao nhất**; hai thuộc tính này nằm trong config JSON, trong khi index có thể đặt `platform` ở descriptor để lựa chọn biến thể trước khi tải config.

Nội dung một **image config** được tham chiếu có thể có cấu trúc:

```json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "Env": ["PATH=/usr/local/bin:/usr/bin:/bin"],
    "WorkingDir": "/app",
    "Entrypoint": ["/app/server"]
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:<uncompressed-layer-1-digest>",
      "sha256:<uncompressed-layer-2-digest>"
    ]
  },
  "history": []
}
```

Lưu ý cấu trúc JSON trên được **lược bớt trường** để minh họa. Trong registry, digest phải hợp lệ và nội dung phải đúng schema của định dạng cụ thể.

### Digest layer nén và `diff_ids` không nhất thiết giống nhau

Đây là điểm nhiều người bỏ qua khi đọc manifest:

- `layers[].digest` ở manifest thường là hash của **blob phân phối**, ví dụ tar đã nén bằng gzip.
- `rootfs.diff_ids[]` ở config là hash của **layer chưa nén** (dữ liệu tar gốc).
- Vì nén làm bytes thay đổi, cùng một layer có thể có **compressed digest khác uncompressed diff ID**.
- `history` mô tả các thao tác build ở mức metadata; một số chỉ thị thay đổi metadata mà **không tạo filesystem layer**, vì vậy không nên mặc định mỗi dòng history tương ứng một layer blob.

Các layer có thể được chia sẻ giữa nhiều image nếu cùng digest. Registry và local content store không cần lưu lặp lại cùng một blob nhiều lần chỉ vì nhiều tag/manifest tham chiếu đến nó.

### Image manifest không phải container writable layer

Manifest mô tả nội dung image được phân phối. Khi tạo container, runtime thường cấp thêm **writable layer riêng**; mọi thay đổi runtime ở đó **không tự sửa image manifest hoặc index trong registry**. Các dữ liệu trên volume/bind mount lại có vòng đời khác nữa. Để xem khác biệt filesystem của container, sử dụng `docker diff`; để xem cấu trúc image, dùng công cụ inspect/history/imagetools phù hợp.

## 4. Image index và Docker manifest list hoạt động thế nào?

Nếu một nhà phát hành muốn hỗ trợ cả máy Linux AMD64 và ARM64, họ có thể push **hai image manifest riêng** rồi xuất bản một **image index** dưới cùng tag phát hành.

Một image index OCI tối giản:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<manifest-amd64-digest>",
      "size": 714,
      "platform": {
        "os": "linux",
        "architecture": "amd64"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<manifest-arm64-digest>",
      "size": 716,
      "platform": {
        "os": "linux",
        "architecture": "arm64"
      }
    }
  ]
}
```

Đây là **bản chỉ mục**, không phải bản sao toàn bộ layer. Index chỉ chứa descriptor tham chiếu tới các manifest có digest riêng; manifest của từng nền tảng lại trỏ tới config và layers của nó.

### Một tag, nhiều artifact cụ thể

Giả sử tag `registry.example.com/team/api:1.0` trỏ tới index có digest `sha256:INDEX` (ký hiệu minh họa):

```text
api:1.0 -> index digest
             |
             +-- linux/amd64 -> manifest digest A -> config A + layers A
             |
             +-- linux/arm64 -> manifest digest B -> config B + layers B
```

Như vậy, **digest của index**, **digest manifest AMD64**, **digest manifest ARM64**, **digest config** và **digest mỗi layer** là các giá trị khác nhau, vì chúng băm **những đối tượng có bytes khác nhau**.

Không cần image index cho image chỉ hỗ trợ một platform: tag có thể trỏ thẳng đến manifest. Ngược lại, một index cũng có thể có **chỉ một manifest** do công cụ build/publish lựa chọn định dạng đó; sự hiện diện của index không đảm bảo có nhiều biến thể chạy được.

### Index không phải danh sách “container đang chạy”

`manifests[]` chứa **các lựa chọn artifact**, không phải số replica, service, container hay node. Việc một image có ba biến thể không có nghĩa Docker sẽ khởi động ba container. Với mỗi pull/run, Docker chọn **biến thể phù hợp môi trường yêu cầu**.

## 5. Nền tảng được mô tả bằng các trường nào?

Một descriptor có thể có trường `platform`:

```json
{
  "os": "linux",
  "architecture": "arm",
  "variant": "v7"
}
```

Trong CLI, platform thường có dạng:

```text
os/architecture[/variant]
linux/amd64
linux/arm64
linux/arm/v7
windows/amd64
```

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `os` | `linux`, `windows` | ABI/hệ điều hành đích của image |
| `architecture` | `amd64`, `arm64`, `arm` | Kiến trúc CPU đích theo cách đặt tên thường dùng của OCI/Go |
| `variant` | `v6`, `v7`, `v8` | Biến thể/đời của kiến trúc khi cần phân biệt |
| `os.version` | Phiên bản Windows | Ràng buộc phiên bản hệ điều hành của biến thể, đặc biệt cần xem với Windows container |
| `os.features` | Danh sách tính năng OS | Ràng buộc tính năng hệ điều hành trong những trường hợp áp dụng |

Một số giá trị:

- `linux/amd64`: Linux trên x86-64; không đồng nghĩa với kiến trúc `arm64`.
- `linux/arm64`: Linux trên ARM 64 bit; ARMv8/AArch64 thường thuộc nhóm này.
- `linux/arm/v7`: Linux ARM 32 bit variant v7, **khác** `linux/arm64`.
- `windows/amd64`: Windows container x86-64; còn cần kiểm tra version và chế độ isolation của Windows host/image.

**Platform không đồng nghĩa bản phân phối Linux.** Một image Debian `linux/amd64` và một image Alpine `linux/amd64` có cùng OS/architecture nhưng khác user space, thư viện hệ thống (ví dụ glibc/musl) và dependency. Manifest giúp chọn artifact đúng platform; nó **không bảo đảm mọi binary và runtime dependency đều chạy được** trên hệ thống đích.

### Image Linux không chạy trực tiếp trên Windows kernel

Trên Windows/macOS, Docker Desktop thường cung cấp một môi trường Linux ảo hóa để chạy image Linux. Việc `docker run alpine` hoạt động trong PowerShell **không có nghĩa** Linux binary được Windows NT kernel thực thi trực tiếp. Tương tự, đặt `--platform windows/amd64` trên daemon chỉ chạy Linux container không tạo ra Windows kernel.

Với Windows image, lựa chọn còn chịu ràng buộc của **Windows host/image version** và **process/Hyper-V isolation**. Khi xử lý Windows container, cần đối chiếu ma trận tương thích do Microsoft công bố; chỉ thấy `windows/amd64` trong index vẫn chưa đủ để khẳng định image chạy được trên host cụ thể.

## 6. Docker chọn biến thể nào khi `pull` hoặc `run`?

Quy trình thường là:

```mermaid
flowchart TD
    R["Yêu cầu pull/run: image:tag"] --> M{"Reference trỏ tới đâu?"}
    M -->|Manifest đơn| S["Kiểm tra manifest/image cho platform tương thích"]
    M -->|Index/list| I["Đọc các descriptor trong manifests[]"]
    I --> P{"Có biến thể khớp platform yêu cầu?"}
    P -->|Có| S
    P -->|Không| E["Lỗi không tìm thấy manifest phù hợp"]
    S --> B["Tải config và layer blob cần thiết"]
    B --> C{"Host/runtime chạy được binary?"}
    C -->|Có| X["Khởi tạo container"]
    C -->|Không| F["Có thể gặp exec format error / lỗi runtime"]
```

Khi không truyền `--platform`, Docker thường dùng nền tảng thích hợp của **daemon/host thực thi container**. Khi truyền cờ, bạn yêu cầu rõ biến thể cần chọn:

```bash
# Kéo biến thể linux/amd64 nếu registry có cung cấp:
docker pull --platform linux/amd64 alpine:3.23

# Kéo biến thể linux/arm64 (không có nghĩa máy này chạy được native):
docker pull --platform linux/arm64 alpine:3.23
```

**Pull thành công không bảo đảm run thành công.** Trên máy AMD64, việc tải thành công image ARM64 không làm CPU x86-64 hiểu binary ARM64. Muốn chạy khác kiến trúc cần runtime giả lập/emulation phù hợp; việc giả lập có thể không có sẵn hoặc làm giảm hiệu năng.

Khi chạy:

```bash
docker run --rm --platform linux/amd64 alpine:3.23 uname -m
```

Lệnh trên chỉ thành công khi daemon/runtime hỗ trợ chạy biến thể được chọn. Kết quả `x86_64` bên trong container cho biết môi trường lệnh `uname` nhìn thấy trong trường hợp đó; trên host ARM64 phải chú ý chế độ giả lập và hệ điều hành thực tế.

### Lỗi cần phân biệt: chọn biến thể và thực thi binary

| Vấn đề | Xảy ra khi nào? | Cách nhìn |
| --- | --- | --- |
| **No matching manifest** | Index/tag không có descriptor phù hợp với platform cần dùng (hoặc thông tin platform không được chấp nhận) | Lỗi ở bước **chọn artifact** |
| **Exec format error** | Image đã được chọn/đưa về nhưng binary hoặc entrypoint không đúng kiến trúc/định dạng, hoặc script thiếu interpreter phù hợp | Lỗi ở bước **thực thi** |
| **Lỗi thiếu thư viện/loader** | Image đúng OS/CPU nhưng ứng dụng thiếu dependency của user space | Lỗi tương thích **runtime bên trong image** |
| **Windows host/image mismatch** | Biến thể Windows không phù hợp version/isolation của host | Lỗi tương thích **OS/kernel** |

Nếu cùng tag có biến thể cho AMD64 và ARM64, Docker chọn một biến thể theo platform. Nó không ghép trộn layer AMD64 và ARM64 thành một image thứ ba.

## 7. Phân biệt tag, manifest digest, index digest và image ID

| Khái niệm | Ví dụ minh họa | Định danh đối tượng nào? | Hệ quả |
| --- | --- | --- | --- |
| **Tag** | `team/api:1.0` | Tên tham chiếu ở registry/local store | Có thể bị cập nhật sang digest khác |
| **Index digest** | `sha256:<index-hash>` | Bytes của index/list | Ghim chính xác danh sách descriptor/biến thể trong index |
| **Manifest digest** | `sha256:<manifest-hash>` | Bytes manifest của một biến thể | Ghim chính xác config và layers mà manifest tham chiếu |
| **Config digest / local image ID** | `sha256:<config-hash>` | Bytes config JSON của image | Phân biệt cấu hình image; local `docker image inspect .Id` thường là config digest |
| **Layer digest** | `sha256:<blob-hash>` | Bytes của blob layer được phân phối | Cho phép kiểm tra/tái sử dụng từng layer |

Vì mỗi cấp có digest riêng, khi chạy:

```bash
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' alpine:3.23
```

Trường `Id` là **image ID ở local**, thông thường trùng digest config của image được lưu ở local; nó **không đồng nghĩa** digest của multi-platform index trên registry. Trường `RepoDigests` trong output inspect có thể cung cấp reference theo digest gắn với repository, nhưng phải xem ngữ cảnh image store/cách pull để biết đó là index hay manifest.

### Tag có thể thay đổi, digest gắn với nội dung

Ví dụ:

```text
team/api:stable  -> digest index X    (hôm nay)
team/api:stable  -> digest index Y    (sau khi cập nhật tag)
```

Nếu cần tái tạo đúng tập artifact ở thời điểm phát hành, có thể pull theo digest của index:

```bash
# Thay <index-sha256> bằng digest thật từ registry:
docker pull registry.example.com/team/api@sha256:<index-sha256>
```

Không thể chạy nguyên lệnh trên cho đến khi thay repository và digest mẫu. Ghim **index digest** giúp cố định tập biến thể mà index tham chiếu. Ghim **manifest digest đơn** thì cố định một artifact cụ thể; nếu đưa manifest chỉ có Linux AMD64 sang host ARM64, không mặc nhiên có bản ARM64 thay thế.

Lưu ý digest chứng minh **đúng bytes của artifact** theo hash, nhưng không tự khẳng định artifact được build an toàn, có nguồn tin cậy hay không chứa lỗ hổng. Phải kết hợp quy trình xác minh nguồn phát hành, chữ ký/chứng thực và quét bảo mật theo nhu cầu.

## 8. Thực hành đọc index và manifest trong registry

Các lệnh sau cần Docker CLI có plugin Buildx, kết nối đến registry được phép truy cập và mạng hoạt động. Dùng `alpine:3.23` để minh họa; **digest và danh sách platform trong kết quả thật có thể thay đổi** khi tag/registry được cập nhật. Không sao chép digest ví dụ vào ứng dụng sản xuất.

### Bước 1. Xem danh sách biến thể của một tag

```bash
docker buildx version
docker buildx imagetools inspect alpine:3.23
```

Thông tin có thể gồm:

```text
Name:      docker.io/library/alpine:3.23
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<index-digest>

Manifests:
  ...
  Platform: linux/amd64
  ...
  Platform: linux/arm64
  ...
```

**Đây là cấu trúc minh họa**: định dạng in ra, media type, số biến thể và digest phụ thuộc artifact thực tế. Đọc trường `MediaType` để biết reference là index/list hay manifest; đọc từng `Platform` để biết registry cung cấp những biến thể nào.

### Bước 2. Xem JSON gốc

```bash
docker buildx imagetools inspect --raw alpine:3.23
```

Nếu đầu ra là **index**, JSON chứa `manifests[]`; từng phần tử có `digest`, `size`, `mediaType` và `platform` khi thích hợp. Nếu đầu ra là **manifest đơn**, JSON lại chứa `config` và `layers[]`.

Trên môi trường có `jq`, có thể tóm tắt danh sách platform từ index:

```bash
docker buildx imagetools inspect --raw alpine:3.23 \
  | jq -r '.manifests[] | [(.platform.os // "?"), (.platform.architecture // "?"), (.platform.variant // "-"), .digest] | @tsv'
```

Lệnh `jq` chỉ chạy đúng nếu reference trả về index có `manifests[]`. Nếu tag đang trỏ thẳng tới manifest đơn, trường đó không tồn tại và phải đọc `config`/`layers` theo cấu trúc manifest.

### Bước 3. Xem manifest của một biến thể

Từ kết quả bước 2, chọn descriptor `platform.os=linux` và `platform.architecture=amd64`, lấy **digest của chính manifest đó**. Sau đó chạy:

```bash
# Thay <manifest-digest> bằng digest manifest thật (64 ký tự hex).
docker buildx imagetools inspect --raw \
  docker.io/library/alpine@sha256:<manifest-digest>
```

Lúc này bạn sẽ thấy `config` và `layers[]` của **một biến thể**, thay vì tập `manifests[]` của index. Kiểm tra các phần tử `layers[]` để hiểu một image đơn nền tảng được chia thành những blob nào.

### Bước 4. So sánh index trong registry với image đang ở local

```bash
docker pull alpine:3.23
docker image inspect --format \
  'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' \
  alpine:3.23

docker image history alpine:3.23
```

- `imagetools inspect` truy vấn đối tượng trong **registry**.
- `docker image inspect` mô tả image được Docker image store của daemon đang sử dụng lưu trữ/giải quyết tại local.
- `docker image history` trình bày lịch sử cấu tạo image mà công cụ có thể đọc, không phải manifest list đa nền tảng trong registry.

**Không dùng `docker images` hoặc một dòng `image inspect` làm bằng chứng rằng tag có tất cả biến thể trong registry.** Một Docker Engine có thể chỉ pull biến thể cần chạy, trong khi registry còn lưu nhiều biến thể khác.

### Bước 5. Đổi yêu cầu platform và quan sát

```bash
docker pull --platform linux/amd64 alpine:3.23
docker pull --platform linux/arm64 alpine:3.23
```

Hai lệnh yêu cầu hai biến thể khác nhau. Kết quả ở local phụ thuộc Docker image store, platform của daemon và phiên bản Docker; các image store cũ có thể không giữ nhiều biến thể dưới cùng một tag theo cách bạn mong đợi. Hãy dùng `imagetools inspect` để xác minh **nội dung registry** khi nghiên cứu multi-platform.

## 9. Lab BuildKit/Buildx — Tự xuất bản image Linux đa nền tảng

Phần này hướng dẫn tạo một chương trình Go tối giản chỉ in OS và kiến trúc CPU mà chương trình được biên dịch cho. Mục đích là nhận ra **các binary khác nhau** nằm sau cùng một tag multi-platform.

### Bước 1. Tạo mã nguồn

Tạo file `main.go`:

```go
package main

import (
    "fmt"
    "runtime"
)

func main() {
    fmt.Printf("binary target: %s/%s\n", runtime.GOOS, runtime.GOARCH)
}
```

Tạo `Dockerfile` cùng thư mục:

```dockerfile
# syntax=docker/dockerfile:1
FROM --platform=$BUILDPLATFORM golang:1.25-alpine AS build

WORKDIR /src
COPY main.go .
ARG TARGETOS
ARG TARGETARCH
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH \
    go build -trimpath -o /out/hello main.go

FROM scratch
COPY --from=build /out/hello /hello
ENTRYPOINT ["/hello"]
```

Giải thích:

- `FROM --platform=$BUILDPLATFORM` dùng môi trường có thể chạy Go compiler theo nền tảng của builder.
- BuildKit cung cấp các build arguments `TARGETOS` và `TARGETARCH` cho nền tảng mục tiêu; phải khai báo `ARG` trong stage muốn dùng.
- `GOOS`/`GOARCH` yêu cầu Go compiler tạo binary cho mục tiêu. `CGO_ENABLED=0` giúp chương trình nhỏ này không cần dynamic C library trong final image.
- `FROM scratch` tạo final image tối giản chỉ chứa binary; không có shell/`ls`/`cat`. Vì vậy không dùng `docker exec ... sh` trong ví dụ này.

Cross-compilation của chương trình Go tối giản ở đây **không đảm bảo** mọi dự án Go dùng CGO, native dependency hoặc mọi ngôn ngữ đều cross-build dễ dàng như nhau.

### Bước 2. Build một biến thể local để thử

```bash
docker buildx build -t platform-demo:local --load .
docker run --rm platform-demo:local
```

Nếu builder mặc định có thể xuất kết quả về local image store, lệnh sẽ tải **một biến thể theo môi trường build** và in ra dạng `binary target: linux/amd64` hoặc `binary target: linux/arm64`. Cờ `--load` phù hợp cho kết quả **đơn nền tảng**; việc lưu nhiều nền tảng vào local image store còn phụ thuộc loại store/driver.

### Bước 3. Build và push hai biến thể cùng một tag

Ví dụ dưới cần registry thật, quyền push và builder có khả năng build đa platform. Thay `registry.example.com/team/platform-demo:1.0` bằng repository bạn sở hữu; nếu registry yêu cầu đăng nhập, thực hiện `docker login` bằng cơ chế phù hợp trước đó.

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/platform-demo:1.0 \
  --push .
```

Khi thành công, Buildx đưa các artifact theo từng nền tảng lên registry và xuất bản index/list để tag `:1.0` tham chiếu tới chúng. Dockerfile ví dụ dùng **Go cross-compilation**, nhưng bản thân Buildx có thể dùng các phương án khác như nhiều builder node hoặc giả lập khi cần.

Với builder chỉ có một kiến trúc, các bước `RUN` dùng công cụ native cho target khác có thể đòi hỏi QEMU/binfmt hoặc cross-compilation. **Chỉ thêm `--platform` không tự giải quyết mọi phụ thuộc nhị phân.**

### Bước 4. Kiểm chứng artifact đã push

```bash
docker buildx imagetools inspect \
  registry.example.com/team/platform-demo:1.0

docker buildx imagetools inspect --raw \
  registry.example.com/team/platform-demo:1.0
```

Đọc `manifests[]` và tìm ít nhất các biến thể `linux/amd64`, `linux/arm64` nếu build đã thành công theo yêu cầu. Có thể tồn tại descriptor khác phục vụ **provenance/attestation**; những mục đó không nhất thiết là biến thể runnable.

Trên một môi trường có khả năng thực thi phù hợp:

```bash
docker run --rm --platform linux/amd64 \
  registry.example.com/team/platform-demo:1.0
```

Đầu ra dự kiến là `binary target: linux/amd64`. Để kiểm chứng bản ARM64, ưu tiên chạy trên host ARM64 thật hoặc môi trường giả lập được cấu hình đúng; không xem lệnh pull thành công là đủ kiểm thử runtime.

### Bước 5. Hiểu giới hạn của image store

Docker Desktop và các phiên bản Docker Engine hiện đại dùng **containerd image store** có thể xử lý multi-platform image tốt hơn. Một số hệ thống nâng cấp từ Docker cũ vẫn dùng **classic image store** với giới hạn lưu image đa nền tảng ở local. Khi gặp lỗi tải kết quả multi-platform vào local, có thể:

- Push image đa nền tảng lên registry bằng `--push`.
- Dùng builder `docker-container` thích hợp khi cần môi trường BuildKit riêng.
- Kiểm tra và cân nhắc cấu hình containerd image store theo tài liệu và phiên bản Docker Engine.

Không kết luận build bị lỗi chỉ vì `docker images` chỉ hiển thị một platform ở local. Phân biệt **builder**, **image store** và **artifact thực tế đã publish trong registry**.

## 10. Ý nghĩa của multi-platform khi dùng Compose và Kubernetes

### Docker Compose

Compose có thể yêu cầu một platform cụ thể cho service:

```yaml
services:
  api:
    image: registry.example.com/team/platform-demo:1.0
    platform: linux/amd64
```

Trường `platform` giúp Docker chọn artifact phù hợp, nhưng **không cung cấp CPU emulation hoặc Linux kernel nếu môi trường chạy thiếu chúng**. Nếu muốn image chạy native trên cả máy AMD64 và ARM64, nên publish index chứa hai biến thể và tránh khóa `platform` không cần thiết.

Một service Compose còn có thể dùng `build.platforms` khi cần build nhiều biến thể; cần hiểu builder và khả năng xuất image theo môi trường triển khai. **`platform` trên service không có nghĩa Compose tự tạo biến thể mới nếu registry thiếu nó.**

### Kubernetes

Kubernetes thường kéo image trên từng node thông qua container runtime. Một image reference chung có index đa nền tảng có thể được dùng bởi node `linux/amd64` và `linux/arm64`; runtime trên mỗi node lấy biến thể tương thích.

Ví dụ yêu cầu Pod chạy trên Linux ARM64:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-arm64
spec:
  nodeSelector:
    kubernetes.io/os: linux
    kubernetes.io/arch: arm64
  containers:
    - name: app
      image: registry.example.com/team/platform-demo:1.0
```

Manifest này chỉ là ví dụ và yêu cầu cluster **thực sự có node ARM64**, có quyền kéo image và runtime hỗ trợ image. Việc thêm selector giúp tránh đặt Pod lên node không đúng kiến trúc; không thay việc publish biến thể ARM64 hợp lệ.

Khi dùng image Windows, còn phải xét Windows node compatibility, OS version và quy tắc isolation. Kubernetes **không tự biên dịch lại binary** nếu manifest list thiếu biến thể cho node được chọn.

## 11. Đừng hiểu nhầm `unknown/unknown` trong image index

Trong một số index do BuildKit xuất bản, bạn có thể thấy descriptor có:

```json
{
  "platform": {
    "os": "unknown",
    "architecture": "unknown"
  },
  "annotations": {
    "vnd.docker.reference.type": "attestation-manifest"
  }
}
```

Đây có thể là **attestation manifest** hoặc metadata phục vụ provenance/SBOM, **không phải image runnable** cho một kiến trúc lạ. Vì vậy:

- Không đếm mọi phần tử của `manifests[]` như một nền tảng có thể chạy.
- Quan sát `mediaType`, `platform` và `annotations` để phân biệt image manifest runnable với artifact/attestation liên quan.
- Không xóa index hoặc vô hiệu hóa provenance chỉ vì thấy `unknown/unknown` mà chưa kiểm tra cấu trúc.
- Khi kiểm tra hỗ trợ AMD64/ARM64, tìm descriptor thực sự có `platform.os=linux` và `architecture` tương ứng, rồi xác minh manifest/config/layers của nó.

OCI image index có thể tham chiếu những đối tượng phục vụ mục đích khác ngoài các image chạy được. Việc hiểu đúng các trường metadata giúp tránh kết luận sai rằng image đã build lỗi.

## 12. Xử lý sự cố khi chọn manifest và chạy image

### Quy trình điều tra

1. **Xác định Docker Engine/context.** Chạy `docker context show` và `docker info --format '{{.OSType}}/{{.Architecture}}'`. Nếu dùng Docker Desktop, kết quả phản ánh backend Docker Engine đang chọn, không nhất thiết là OS máy cá nhân.
2. **Đọc index từ registry.** Chạy `docker buildx imagetools inspect IMAGE:TAG` và `--raw` để xem các descriptor cùng platform.
3. **Xác minh reference đang dùng.** Kiểm tra đó là tag hay digest, digest của index hay manifest đơn. Đừng nhầm `docker image inspect .Id` với digest index.
4. **Đối chiếu OS/CPU.** Kiểm tra `linux/amd64`, `linux/arm64`, variant và Windows `os.version` nếu liên quan.
5. **Xem khả năng thực thi.** Nếu manifest có sẵn nhưng vẫn lỗi, kiểm tra entrypoint, binary format, dynamic loader, user-space libraries và cơ chế giả lập.
6. **Sửa nguồn artifact.** Build/push đúng platform, cập nhật Dockerfile hoặc cấu hình runtime, rồi xác minh lại index và thử trên nền tảng đích.

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `no matching manifest for linux/arm64` | Tag chỉ có AMD64 hoặc index thiếu descriptor ARM64 | Build/push `linux/arm64` rồi xác minh index |
| `image with reference ... was found but does not match specified platform` | Image đã pull/store không trùng platform yêu cầu | Kiểm tra reference, platform, local store và pull lại biến thể thích hợp |
| `exec format error` | Binary không tương thích CPU, entrypoint là script thiếu shebang hoặc sai định dạng | Kiểm tra OS/arch, binary, shebang; cross-build đúng mục tiêu |
| Container start nhưng báo thiếu loader/thư viện | Dependency của user space không có trong final image | Chọn base phù hợp hoặc đóng gói runtime dependency đúng cách |
| `docker buildx build --platform ... --load` không lưu được đa nền tảng | Builder/image store local không hỗ trợ kiểu output yêu cầu | Dùng `--push` hoặc containerd image store/driver phù hợp |
| `imagetools inspect` thấy `unknown/unknown` | Có thể là provenance/attestation manifest | Đọc annotations/mediaType; xác minh runnable variants riêng |
| `docker image inspect` cho một OS/arch dù registry có hai | Local đang biểu diễn một biến thể cụ thể | Dùng `imagetools inspect` để xem registry index |
| Image Windows có `windows/amd64` nhưng chạy lỗi | Windows host/image build hoặc isolation không tương thích | Tra ma trận tương thích của Microsoft, chọn image/mode phù hợp |
| Tag `stable` pull ra image khác giữa hai lần | Tag đã trỏ sang index/manifest digest mới | Ghim digest theo bản phát hành, ghi lại artifact và kiểm chứng |
| Multi-platform build lỗi ở bước `RUN` | Builder không thực thi được binary target hoặc code phụ thuộc platform | Dùng cross-compilation, multi-node builder hoặc emulation phù hợp |

### Tình huống A — CI build trên AMD64, production là ARM64

Pipeline trước đây chỉ chạy `docker build -t team/api:1.0 .` trên runner AMD64 rồi push. Khi đưa lên server ARM64, pull có thể báo thiếu manifest `linux/arm64`. Cách sửa bền vững là kiểm tra ứng dụng hỗ trợ ARM64, dùng Buildx build cho hai platform, đẩy index lên registry và **chạy kiểm thử trên host ARM64 đại diện**. Không chỉ sửa cờ `--platform` trong file Compose.

### Tình huống B — Cùng tag nhưng kết quả khác nhau

Máy A đã pull `api:stable` từ hôm trước, máy B mới pull hôm nay; tag có thể đã bị cập nhật sang digest khác. Khi điều tra, thu thập **digest index/manifest thực tế** và image ID của từng máy. Muốn tái hiện chính xác, dùng digest đã xác thực thay vì dựa vào tên tag có thể thay đổi.

### Tình huống C — Chạy thành công ở x86-64 nhưng lỗi trong ARM64 image

Index có cả `linux/amd64` và `linux/arm64`, pull thành công trên máy ARM64, nhưng entrypoint báo `exec format error`. Có thể image ARM64 **chứa nhầm binary AMD64** do Dockerfile `COPY` một binary build sẵn từ runner x86-64. Cần kiểm tra artifact bên trong biến thể ARM64 và sửa pipeline build theo `TARGETARCH`; chỉ có descriptor ghi `arm64` không đảm bảo bytes bên trong đúng kiến trúc.

## 13. Bảo mật chuỗi cung ứng và khả năng tái lập

Image index là một lớp quan trọng của **security assurance** trong chuỗi cung ứng container:

- **Ghi nhận bản phát hành:** lưu image reference, index digest, danh sách manifest digest theo platform và thời điểm phát hành. Việc này giúp xác định chính xác artifact đã triển khai.
- **Quét từng biến thể:** các image AMD64 và ARM64 có thể dùng binary/base image khác nhau; kết quả quét lỗ hổng của một biến thể không tự đại diện cho toàn bộ index.
- **Xác minh provenance/SBOM:** các attestations có thể liên kết với từng image manifest hoặc được biểu diễn trong index; xem mô hình xuất bản thực tế của công cụ. Không coi sự xuất hiện của một entry attestation là bằng chứng đủ cho tính tin cậy.
- **Ghim digest ở nơi cần tái lập:** tag có thể đổi; digest kiểm soát đúng nội dung tham chiếu. Xác minh nguồn tin cậy và chữ ký khi quy trình yêu cầu.
- **Kiểm soát base image và BuildKit:** nếu một stage dùng `$BUILDPLATFORM` để chạy compiler, vẫn phải bảo đảm output thực sự target đúng `$TARGETOS/$TARGETARCH` và được test.
- **Không lẫn multi-platform với đa môi trường:** index chọn image cho OS/CPU; nó không tự giải quyết secret, volume, network, kiến trúc database, hạn mức CPU/RAM hay rollout của Docker Compose/Kubernetes.

Một chiến lược phát hành thực tế là: **build → kiểm thử từng platform → publish index → inspect manifest/digest → kiểm tra provenance và quét bảo mật → triển khai reference đã xác thực → theo dõi runtime**. Khi có sự cố, hãy phân biệt lỗi artifact/platform với lỗi ứng dụng và hạ tầng.

## 14. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Image index khác image manifest ở điểm nào? Nêu vai trò của `manifests[]`, `config` và `layers[]`.

**Câu 2.** Tag `team/api:1.0` có một index gồm `linux/amd64` và `linux/arm64`. Khi một máy ARM64 chạy image đó, Docker lấy cả hai bộ layer hay chỉ một bộ?

**Câu 3.** Vì sao `docker image inspect .Id` thường khác digest được `docker buildx imagetools inspect` in ở cấp index?

**Câu 4.** Một descriptor báo `linux/arm/v7`. Nó có đồng nghĩa với `linux/arm64` không? Vì sao?

**Câu 5.** Registry có index với descriptor AMD64 nhưng không có ARM64. Dùng `docker run --platform linux/arm64 ...` có tự tạo binary ARM64 không?

**Câu 6.** Manifest chứa `layers[].digest` và config chứa `rootfs.diff_ids[]`. Vì sao hai tập hash này có thể khác nhau?

**Câu 7.** Sau khi chạy Buildx, bạn thấy `linux/amd64`, `linux/arm64` và `unknown/unknown` trong index. Có chắc đã phát hành ba biến thể chạy được không?

**Câu 8.** Khi build với `FROM --platform=$BUILDPLATFORM`, tại sao chương trình Go vẫn cần `GOOS=$TARGETOS GOARCH=$TARGETARCH`?

**Câu 9.** Image có đầy đủ descriptor ARM64 trong index nhưng trên ARM64 vẫn `exec format error`. Nêu hai nguyên nhân khả dĩ.

**Câu 10.** Nêu một quy trình kiểm chứng image multi-platform trước khi triển khai lên cluster có cả node x86-64 và ARM64.

### Gợi ý đáp án

1. Index trỏ tới tập descriptor của các manifest/artifact, thường cho nhiều platform; manifest một biến thể trỏ tới config và layers của image cụ thể.
2. Chọn manifest **ARM64** phù hợp và các blob tương ứng; không ghép cả hai image.
3. `.Id` thường là digest **config JSON local**, còn digest cấp cao của index băm **index JSON**.
4. Không. `arm/v7` là biến thể ARM **32 bit**, khác `arm64` 64 bit.
5. Không. `--platform` yêu cầu chọn artifact; cần build/publish biến thể mới hoặc dùng phương án thực thi tương thích.
6. Manifest thường tham chiếu blob **đã nén**, còn `diff_ids` là hash layer **chưa nén**.
7. Không. `unknown/unknown` có thể là metadata/attestation, cần đọc mediaType/annotations và xác định image runnable.
8. `BUILDPLATFORM` chọn nơi chạy compiler; `TARGETOS/TARGETARCH` chọn nền tảng **binary đầu ra**.
9. Có thể copy nhầm binary x86-64 vào image ARM64, dùng script/entrypoint thiếu interpreter/shebang hợp lệ hoặc có dependency sai kiến trúc.
10. Inspect index/raw manifests, xác minh descriptor mỗi platform, chạy kiểm thử **native** trên từng kiến trúc, quét/đối chiếu nguồn image, ghi digest và triển khai reference kiểm soát phiên bản.

## Tài liệu tham khảo chính thức

- [OCI Image Specification — Image Manifest](https://github.com/opencontainers/image-spec/blob/main/manifest.md): mô hình config/layers và image manifest.
- [OCI Image Specification — Image Index](https://github.com/opencontainers/image-spec/blob/main/image-index.md): `manifests[]`, descriptor, platform và media type.
- [OCI Image Specification — Image Configuration](https://github.com/opencontainers/image-spec/blob/main/config.md): `os`, `architecture`, `rootfs.diff_ids`, `history`.
- [Docker Docs — Multi-platform builds](https://docs.docker.com/build/building/multi-platform/): Buildx, nền tảng, builder và image store.
- [Docker Docs — buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): kiểm tra index/manifest trực tiếp từ registry và `--raw`.
- [Docker Docs — Image annotations](https://docs.docker.com/build/metadata/annotations/): annotations ở index/manifest descriptor.
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): xem metadata image được lưu tại local Docker daemon.
- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): kéo image và chọn platform.

**Điểm cần ghi nhớ:** một image reference có thể trỏ tới **manifest đơn** hoặc **index/list** chứa nhiều descriptor. Index chọn biến thể theo platform; mỗi manifest tham chiếu tới config và layers của biến thể đó; mỗi cấp có digest riêng. Khi điều tra hay phát hành, hãy kiểm tra **đúng cấp artifact**, đối chiếu OS/CPU thật của môi trường chạy và xác thực bản build trên từng nền tảng cần hỗ trợ.
