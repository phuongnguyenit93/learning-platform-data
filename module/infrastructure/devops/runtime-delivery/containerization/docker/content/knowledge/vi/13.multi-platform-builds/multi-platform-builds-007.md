# Kiểm tra manifest và chọn biến thể phù hợp khi pull

## 1. Vì sao phải kiểm tra manifest trước khi kéo image?

Một nhóm phát hành ứng dụng dưới tên `registry.example.com/team/api:1.8.0`. Laptop của người phát triển dùng CPU ARM64, máy CI dùng AMD64, còn máy chủ production chạy Linux/AMD64. Cùng một tên image không nhất thiết có nghĩa ba máy nhận **cùng binary hoặc cùng filesystem layers**: registry có thể cung cấp một **image index** chứa nhiều biến thể, mỗi biến thể phù hợp một hệ điều hành và kiến trúc CPU.

Trên máy ARM64, Docker có thể tự chọn `linux/arm64`; trên Docker Engine AMD64, Docker thường chọn `linux/amd64`. Nếu image chỉ có ARM64 mà hệ thống yêu cầu AMD64, lệnh pull có thể báo `no matching manifest`. Nếu cố chạy binary không phù hợp mà không có cơ chế tương thích, chương trình có thể gặp `exec format error`.

Bài này thuộc chương **Đa nền tảng** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Khả năng đọc image manifest và chọn đúng biến thể giúp vận hành Docker Engine, BuildKit/Buildx, kiểm soát image/layer, triển khai Compose, xử lý lỗi kiến trúc và đảm bảo một release có thể truy vết trong chuỗi cung ứng.

Sau bài học, bạn có thể:

1. Phân biệt **OCI image index/manifest list** với **image manifest** của từng platform.
2. Đọc các trường `os`, `architecture`, `variant`, `mediaType` và `digest` của manifest descriptor.
3. Xác định platform thật sự của **Docker daemon/target host**, tránh nhầm với CPU máy đang chạy Docker CLI.
4. Kiểm tra image trên registry bằng `docker buildx imagetools inspect` và thông tin image đã kéo bằng `docker image inspect`.
5. Chọn biến thể rõ ràng bằng `docker pull --platform`, `docker run --platform` hoặc trường `platform` trong Compose khi cần.
6. Giải thích sự khác nhau giữa **pin index digest** và **pin manifest digest theo platform**, cũng như giới hạn khi chạy cross-architecture.
7. Chẩn đoán lỗi thiếu manifest, sai OS/CPU, không có emulation, cache cục bộ và quyền registry.

> Các lệnh tập trung vào **Linux containers**. Docker Desktop trên Windows/macOS thường chạy Linux daemon trong VM, vì vậy OS của image có thể là `linux` dù hệ điều hành desktop là Windows hoặc macOS. Tên miền và các digest giữ chỗ trong ví dụ chỉ minh họa; không dùng nguyên văn để pull một artifact thật.

## 2. Platform là gì: OS, architecture và variant?

Trong hệ sinh thái OCI, một descriptor cho image có thể gắn metadata về platform:

```json
{
  "platform": {
    "os": "linux",
    "architecture": "arm",
    "variant": "v7"
  }
}
```

Tên platform thường được trình bày dưới dạng:

```text
os/architecture[/variant]
```

Ví dụ:

| Platform | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `linux/amd64` | Linux, kiến trúc x86-64 (AMD64) | Phổ biến trên máy chủ Intel/AMD x86-64 |
| `linux/arm64` | Linux, kiến trúc AArch64 | Phổ biến trên ARM server, Apple Silicon khi chạy Linux containers |
| `linux/arm/v7` | Linux, ARM 32-bit variant v7 | **Khác** ARM64; cần image hỗ trợ ARM 32-bit |
| `linux/386` | Linux, x86 32-bit | Không đồng nghĩa với AMD64 |
| `windows/amd64` | Windows containers trên AMD64 | Cần môi trường Windows containers tương thích; còn có ràng buộc OS version |

Một số hệ thống hiện `linux/arm64/v8` cho ARM64; thông tin variant có thể xuất hiện hoặc không tùy image descriptor/công cụ. Đừng coi sự khác biệt cách hiển thị là bằng chứng chắc chắn hai binary không tương thích: cần xét descriptor và runtime thực tế.

Các điểm quan trọng:

- **OS** không chỉ là OS của máy laptop. Docker CLI có thể ở Windows/macOS nhưng Docker daemon đang chạy Linux containers.
- **Architecture** phải tương thích với tập lệnh CPU mà binary sử dụng hoặc có một cơ chế giả lập/chuyển đổi được hỗ trợ.
- **Variant** hữu ích khi một họ CPU có các biến thể khác nhau, đặc biệt ARM 32-bit.
- Ngoài ba trường này, với Windows, metadata như `os.version` có thể ảnh hưởng đến khả năng chọn/chạy image; chỉ khớp chữ `windows/amd64` chưa chắc đủ.
- Platform ghi trong manifest là **metadata phân phối**, không thay thế kiểm tra executable thật. Nếu publisher gắn metadata sai hoặc đưa binary không phù hợp, pull có thể thành công nhưng container không chạy đúng.

### 2.1. Phân biệt host platform, builder platform và target platform

Trong workflow Docker thường có ba ngữ cảnh:

| Thuật ngữ | Câu hỏi nó trả lời |
| --- | --- |
| Docker CLI host | Terminal/laptop đang chạy lệnh là máy gì? |
| Docker daemon/runtime platform | Docker Engine sẽ pull, lưu và chạy container ở môi trường nào? |
| Build target platform | Buildx đang cố tạo image cho OS/architecture nào? |

Ví dụ bạn dùng laptop macOS/ARM64, nhưng `docker context` trỏ tới Docker daemon Linux/AMD64 ở xa. Lệnh pull được daemon xử lý có thể tự chọn `linux/amd64`, không phải `darwin/arm64` hay `linux/arm64`. Vì vậy, phải xác nhận **Docker context và Engine** trước khi cố sửa platform.

## 3. OCI image index và manifest: cấu trúc phân phối image đa nền tảng

Một repository và tag có thể trỏ đến **image index**; index này liệt kê các manifest cho những platform khác nhau.

```mermaid
flowchart TD
    Tag["registry/team/api:1.8.0\nTag có thể thay đổi"] --> Index["OCI image index\nDigest của index"]
    Index --> AMD["Manifest linux/amd64\nDigest AMD riêng"]
    Index --> ARM["Manifest linux/arm64\nDigest ARM riêng"]
    Index --> ARMv7["Manifest linux/arm/v7\nDigest ARMv7 riêng"]
    AMD --> C1["Image config AMD64\nImage ID"]
    AMD --> L1["Layers AMD64"]
    ARM --> C2["Image config ARM64\nImage ID"]
    ARM --> L2["Layers ARM64"]
    ARMv7 --> C3["Image config ARMv7\nImage ID"]
```

**Image index** là một danh mục các descriptors. Mỗi descriptor cho biết digest, media type, size và thường có thông tin platform để client chọn manifest phù hợp. **Image manifest** lại mô tả image config và layer blobs của một biến thể cụ thể.

Hai loại media type phổ biến:

| Đối tượng | OCI media type | Docker v2 tương ứng |
| --- | --- | --- |
| Image index / manifest list | `application/vnd.oci.image.index.v1+json` | `application/vnd.docker.distribution.manifest.list.v2+json` |
| Image manifest | `application/vnd.oci.image.manifest.v1+json` | `application/vnd.docker.distribution.manifest.v2+json` |

Một image tag không bắt buộc phải trỏ đến index: nó có thể trỏ **trực tiếp đến manifest một platform**. Nếu thế, việc yêu cầu một platform khác không được manifest đó hỗ trợ có thể thất bại dù tên tag tồn tại.

### 3.1. Một image index tối giản

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.index.v1+json",
  "manifests": [
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<digest-amd64>",
      "size": 2048,
      "platform": {
        "os": "linux",
        "architecture": "amd64"
      }
    },
    {
      "mediaType": "application/vnd.oci.image.manifest.v1+json",
      "digest": "sha256:<digest-arm64>",
      "size": 2048,
      "platform": {
        "os": "linux",
        "architecture": "arm64"
      }
    }
  ]
}
```

Đây là **JSON mô phỏng** để học cấu trúc, không phải tài liệu hợp lệ để gửi vào registry vì digest đang ở dạng giữ chỗ. Trong index thật, mỗi digest phải chứa checksum thực tế của manifest được tham chiếu và `size` phải phù hợp.

Để chọn `linux/arm64`, Docker đọc danh sách descriptors và tìm manifest có platform phù hợp; sau đó lấy config và layers của **manifest ARM64**, chứ không trộn layer từ nhiều kiến trúc.

### 3.2. Có thể có descriptor không phải image để chạy

Một số index do Buildx xuất bản chứa thêm descriptor cho **attestations**, SBOM hoặc metadata; công cụ inspect có thể hiển thị `unknown/unknown` hay các annotations tương ứng.

Điều đó **không nhất thiết là một CPU architecture bị lỗi**. Cần đọc `mediaType`, `platform` và annotations để phân biệt manifest thực thi với descriptor phục vụ chứng cứ chuỗi cung ứng. Không đếm mọi phần tử trong `manifests` thành số biến thể hệ điều hành/CPU có thể chạy.

### 3.3. Cùng index digest, khác Image ID là bình thường

Registry digest của image index và Image ID của image đã pull là các giá trị khác nhau:

```text
Index digest       = sha256(OCI index JSON bytes)
Manifest digest    = sha256(platform manifest JSON bytes)
Image ID           = sha256(image config JSON bytes)
Layer blob digest  = sha256(layer blob bytes, thường là dữ liệu đã nén)
```

Máy AMD64 và ARM64 có thể cùng yêu cầu `repo@sha256:<index-digest>` nhưng có Image ID cục bộ **khác nhau** vì mỗi máy lấy config của biến thể được chọn. Đây không phải bằng chứng registry gửi nhầm release.

## 4. Xác định Docker Engine đang kéo image cho platform nào

Trước khi kiểm tra một registry image, cần biết lệnh sẽ chạy đối với **daemon nào**:

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

`docker context ls` giúp nhận biết endpoint/context. `docker version` hiển thị thông tin Client và Server. `docker info` lấy thông tin hệ thống Docker Engine/daemon, gồm OS và architecture của server theo khả năng API/Engine.

**Phân biệt thực tế:**

- Terminal trên Windows dùng Docker Desktop ở chế độ **Linux containers** có thể thấy `os=linux` và `arch=x86_64` hoặc `aarch64` tùy Engine.
- Terminal trên máy macOS Apple Silicon thường dùng Linux daemon ARM64 trong Docker Desktop, dù OS host là macOS.
- CLI từ laptop ARM64 dùng `docker context use ...` để kết nối daemon từ xa AMD64: image được chọn theo **daemon** khi không nêu `--platform`.
- Khi đã dùng `--platform`, bạn yêu cầu một platform cụ thể; request đó vẫn phải được registry hỗ trợ và môi trường Docker/worker đáp ứng.

Cách hiển thị `.Architecture` của Docker Engine có thể khác chuỗi platform chuẩn hóa, ví dụ `x86_64` so với `amd64` hoặc `aarch64` so với `arm64`. Nếu cần biết chính xác kiến trúc, xem cả thông tin daemon và `os/architecture` từ image metadata.

Đối với host Linux, `uname -m` hỗ trợ tìm CPU architecture của **máy chạy lệnh**, nhưng **không đủ** khi Docker daemon ở xa. Nếu nhập lệnh trong container hoặc VM, `uname -m` cũng có thể phản ánh môi trường kernel/runtime hoặc cơ chế giả lập đang dùng. Xác định đúng đích của Docker trước.

## 5. Kiểm tra manifest trên registry bằng Buildx imagetools

### 5.1. Xác nhận Buildx có sẵn

```bash
docker buildx version
docker buildx ls
```

Nếu `docker buildx` không khả dụng, cần cài/kích hoạt plugin Buildx phù hợp với Docker CLI đang dùng hoặc chọn công cụ registry inspection được cho phép trong tổ chức. Không tự giả định mọi phiên bản Docker đều tích hợp cùng tính năng.

### 5.2. Xem index và danh sách platform từ xa

Dùng một image công khai làm mẫu:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Lệnh này truy vấn metadata image trên registry; thông thường **không cần tải toàn bộ filesystem layers của image về local Docker Engine**. Tùy registry, plugin và cấu trúc artifact, kết quả có thể trình bày:

```text
Name:       docker.io/library/alpine:3.21
MediaType:  application/vnd.oci.image.index.v1+json
Digest:     sha256:<index-digest>

Manifests:
  Name:     docker.io/library/alpine@sha256:<amd64-manifest-digest>
  Platform: linux/amd64
  ...
  Name:     docker.io/library/alpine@sha256:<arm64-manifest-digest>
  Platform: linux/arm64
  ...
```

Đây là **output minh họa về cấu trúc**, không phải bản chép kết quả thực tại thời điểm đọc. Image/tag có thể thay đổi theo chính sách publisher; hãy dựa trên output trên máy của bạn.

Cách đọc:

1. `Name`: repository và tag/digest được yêu cầu.
2. `MediaType`: cho biết kết quả top-level là image index hay image manifest.
3. `Digest`: checksum của đối tượng top-level (index nếu là index).
4. `Manifests`: các descriptor tham chiếu tới manifest con.
5. `Platform`: hệ điều hành/kiến trúc/variant của từng manifest; dùng để chọn biến thể.

Nếu kết quả không có mục `Manifests` và `MediaType` là manifest một platform, đừng tự kết luận image hỗ trợ mọi architecture. Cần xem thông tin image config/descriptor của manifest cụ thể.

### 5.3. Xem JSON gốc của manifest/index

```bash
docker buildx imagetools inspect --raw \
  docker.io/library/alpine:3.21
```

`--raw` hữu ích khi cần xem chính xác các trường `manifests`, `platform`, `os`, `architecture`, `variant`, `mediaType` và digest, hoặc xem descriptor có annotation về attestation.

Nếu máy có tiện ích `jq` thì có thể lọc JSON. Đây là **lựa chọn tùy ý**; không cần cài thêm công cụ chỉ để xem một image:

```bash
docker buildx imagetools inspect --raw \
  docker.io/library/alpine:3.21 \
  | jq -r '.manifests[]? | [.platform.os, .platform.architecture, (.platform.variant // "-"), .digest] | @tsv'
```

Nếu top-level là manifest đơn, JSON không có `manifests` nên filter ở trên không liệt kê biến thể; hãy xem `mediaType` hoặc dùng inspect thông thường. Nếu index chứa attestation với `unknown/unknown`, cần lọc và phân tích thêm thay vì tin tất cả dòng là platform runnable.

**Lưu ý audit:** Không nên chỉ đọc tag mutable khi cần chứng minh đã triển khai đúng release trước đó. Dùng tham chiếu `repository@digest` đã ghi nhận ở thời điểm publish để kiểm tra chính xác artifact.

## 6. Những cách inspect khác và giới hạn của chúng

### 6.1. `docker manifest inspect`

Docker CLI có nhóm lệnh manifest trên những phiên bản/cấu hình hỗ trợ:

```bash
docker manifest inspect docker.io/library/alpine:3.21
```

Cách này cũng có thể trả metadata của manifest list/index. Tùy bản Docker CLI, việc truy cập registry, nội dung output và trạng thái hỗ trợ có thể khác so với Buildx imagetools. Đối với nội dung học tập dùng Buildx, nên ưu tiên `docker buildx imagetools inspect` để kiểm tra remote artifact.

Nếu image ở registry riêng:

```bash
# Thay tên bên dưới bằng repository thật mà bạn được cấp quyền.
docker buildx imagetools inspect \
  registry.example.com/team/api:1.8.0
```

Registry riêng có thể yêu cầu `docker login` hoặc credential helper cấu hình sẵn. Không nhúng username/password hoặc access token trực tiếp vào Dockerfile, log hoặc ví dụ lệnh để chia sẻ.

### 6.2. `docker image inspect` đọc image local, không thay thế index remote

Sau khi đã pull một image:

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  alpine:3.21
```

Lệnh này đọc metadata từ **image store mà Docker CLI đang kết nối**, thường phản ánh image/config của một platform đã được lưu local. Nó **không tự chứng minh** registry có những biến thể platform khác. `.Id` là config digest, trong khi `.RepoDigests` nếu có thường chứa repository@manifest/index digest đã ghi nhận.

Một image mới build local có thể có `RepoDigests=[]`; điều đó không có nghĩa image thiếu Image ID hoặc không có filesystem hợp lệ. Nếu cần kiểm tra tập platform trên registry, đọc index bằng imagetools.

Với image store/driver khác nhau, Docker có thể lưu hoặc hiển thị nhiều biến thể của một image reference theo cách khác nhau. Đừng mặc định image store truyền thống có thể giữ hai platform của **cùng một tag** và truy xuất chúng đồng thời giống với store hỗ trợ multi-platform.

### 6.3. `docker buildx imagetools inspect` và `docker pull` giải quyết hai câu hỏi

| Lệnh | Câu hỏi chính | Tác động |
| --- | --- | --- |
| `docker buildx imagetools inspect repo:tag` | Registry quảng bá những manifest/platform nào? | Xem metadata remote, không phải pull filesystem để chạy |
| `docker buildx imagetools inspect --raw repo:tag` | JSON descriptor/mediaType/digest thật ra sao? | Xem biểu diễn registry |
| `docker pull repo:tag` | Hãy tải image phù hợp daemon/platform mặc định | Có thể tải và cập nhật tag trong image store |
| `docker pull --platform linux/arm64 repo:tag` | Hãy chọn biến thể Linux/ARM64 của image | Tải manifest/layers theo platform yêu cầu nếu registry có |
| `docker image inspect repo:tag` | Image local có OS/architecture/Image ID nào? | Không chứng minh đủ danh sách platform remote |
| `docker run --platform ... repo:tag` | Hãy tạo/chạy container với platform được chỉ định | Cần image và runtime phù hợp, không tự tạo emulation |

Cách thực hành đáng tin: **xem platform remote trước → chọn/đọc platform daemon → pull có chủ đích → xác minh image local → chỉ chạy nếu runtime có khả năng thực thi**.

## 7. Chọn biến thể khi pull bằng `--platform`

Khi một image tag tham chiếu tới index chứa nhiều manifest, Docker thường chọn platform phù hợp với Docker Engine/daemon. Để chọn tường minh một platform, sử dụng:

```bash
docker pull --platform linux/amd64 \
  docker.io/library/alpine:3.21
```

Lệnh trên yêu cầu image biến thể Linux/AMD64. Nếu registry hiện đang quảng bá manifest tương thích và client/daemon hỗ trợ, Docker tải các nội dung cần thiết rồi lưu image theo cơ chế của image store đang dùng.

### 7.1. Các trường hợp thực tế

| Mục tiêu | Lệnh hoặc lựa chọn | Điều phải kiểm tra |
| --- | --- | --- |
| Dùng biến thể mặc định phù hợp Docker Engine | `docker pull alpine:3.21` | Platform daemon, local image store và tag được chọn |
| Muốn Linux/AMD64 | `docker pull --platform linux/amd64 alpine:3.21` | Index/manifest có `linux/amd64` |
| Muốn Linux/ARM64 | `docker pull --platform linux/arm64 alpine:3.21` | Index/manifest có `linux/arm64` |
| Muốn Linux/ARM 32-bit v7 | `docker pull --platform linux/arm/v7 IMAGE` | Publisher có manifest ARMv7; không nhầm ARM64 |
| Muốn một release cố định có nhiều biến thể | `docker pull --platform linux/amd64 repo@sha256:<index-digest>` | Digest phải trỏ index và chứa AMD64 |
| Muốn một manifest platform cụ thể | `docker pull repo@sha256:<manifest-digest>` | Phải đúng manifest của platform cần dùng |

Trong bảng, các chuỗi `<index-digest>` và `<manifest-digest>` là giữ chỗ **không thể chạy nguyên văn**; phải thay bằng digest đầy đủ của registry sau khi inspect/publish.

**Không tự cho rằng --platform tải tất cả platform cùng lúc.** Tham số này yêu cầu một biến thể; hỗ trợ lưu trữ nhiều biến thể trong cùng local image store còn tùy Docker Engine, image store và driver. Nếu đang sử dụng image store kiểu cũ, pull một biến thể khác dưới cùng tag có thể thay thế tham chiếu cục bộ trước đó; tránh dựa vào việc hai biến thể luôn tồn tại song song mà không xác minh.

### 7.2. Kiểm tra image đã pull có đúng OS/architecture không

Ngay sau khi pull:

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  docker.io/library/alpine:3.21
```

Khi đã yêu cầu `linux/amd64`, một kết quả thông thường là `os=linux arch=amd64`. Nếu yêu cầu ARM64 và local store có biến thể đó, bạn thường thấy `os=linux arch=arm64`.

Tuy nhiên, nếu image store có **nhiều platform dưới cùng reference**, việc không nêu platform trong thao tác inspect có thể gây mơ hồ về bản nào đang được đọc. Hãy kiểm tra khả năng chọn platform của phiên bản Docker CLI/image store, hoặc đối chiếu manifest digest và metadata được báo trong lần pull. Không dùng `.Id` của một platform để kết luận cho mọi platform trong index.

### 7.3. Kiểm tra tham chiếu registry được ghi nhận

```bash
docker image inspect \
  --format '{{json .RepoDigests}}' \
  docker.io/library/alpine:3.21

docker image ls --digests alpine
```

`RepoDigests` thể hiện những reference repository@digest mà local store đã ghi nhận. Chúng có thể bao gồm digest index hoặc manifest, tùy cách pull và cơ chế quản lý image. **Không đồng nhất** `RepoDigests` với `.Id` của image config.

Nếu output không có RepoDigest, chưa chắc image hỏng: image build local hoặc được load theo cách không có metadata registry có thể thiếu thông tin này.

### 7.4. Chọn đúng platform không đồng nghĩa đã chạy được

`docker pull --platform linux/amd64` có thể thành công trên máy ARM64: đó chỉ là thao tác **tải dữ liệu**. Khi chạy image AMD64 trên host ARM64, kernel/runtime thường cần **emulation** hoặc cơ chế thực thi khác tương thích. Một manifest hợp lệ **không tự tạo** emulator, không tự cài QEMU và không bảo đảm hiệu suất gần native.

Nếu mục tiêu là ứng dụng production, ưu tiên **image có binary native cho platform đích** khi có thể. Cross-architecture emulation hữu ích cho thử nghiệm hoặc build, nhưng cần kiểm tra tính tương thích, hiệu năng, tính ổn định và chính sách vận hành.

## 8. `docker run --platform` và Compose `platform`: từ pull đến thực thi

### 8.1. Yêu cầu platform khi chạy container

Docker CLI cho phép chọn platform cho thao tác run:

```bash
# Chỉ chạy khi Docker host là AMD64 hoặc có cơ chế thực thi AMD64 phù hợp.
docker run --rm \
  --platform linux/amd64 \
  docker.io/library/alpine:3.21 \
  uname -m
```

Với host AMD64 native, `uname -m` trong Linux container thường in `x86_64`. Đây là một **smoke test ngắn** của việc chương trình có thể thực thi trong môi trường ấy, không phải xác nhận mọi binary của ứng dụng đều chạy thành công.

Lệnh `docker run --platform` có thể ảnh hưởng đến việc tìm image/pull image phù hợp (theo pull policy) và yêu cầu nền tảng khi tạo container. Nó **không có chức năng biên dịch lại binary** để chuyển từ x86-64 sang ARM64.

Nếu engine/native runtime không thể thực thi platform được chỉ định, bạn có thể gặp cảnh báo mismatch, `exec format error` hoặc một lỗi runtime tương ứng. Để tránh rủi ro, trước tiên chạy một platform native của Docker daemon rồi mới chủ động kiểm thử biến thể khác trên máy lab.

### 8.2. Biến môi trường mặc định của Docker CLI

Một số thao tác Docker CLI/Buildx cho phép dùng `DOCKER_DEFAULT_PLATFORM` làm giá trị platform mặc định khi không chỉ rõ `--platform`:

```bash
# Ví dụ shell POSIX: chỉ áp dụng cho một lệnh, không thay môi trường lâu dài.
DOCKER_DEFAULT_PLATFORM=linux/amd64 \
  docker pull alpine:3.21
```

Nếu một máy ARM64 liên tục kéo AMD64 ngoài dự kiến, hãy kiểm tra biến môi trường này và các tùy chọn platform hiện có. Đối với PowerShell, cú pháp đặt biến khác với shell POSIX; không copy trực tiếp dòng trên nếu không dùng môi trường tương thích.

Trong môi trường CI/CD, **nêu `--platform` rõ ràng** giúp dễ đọc và tránh thừa hưởng cấu hình ẩn từ máy runner.

### 8.3. Chọn platform trong Docker Compose

Trong `compose.yaml`, thuộc tính `platform` của service thể hiện OS/architecture được yêu cầu khi chạy/pull image:

```yaml
services:
  api:
    image: "registry.example.com/team/api:1.8.0"
    platform: linux/amd64
    ports:
      - "127.0.0.1:8080:8080"
```

Đây chỉ là **cấu hình mẫu**, vì `registry.example.com` là registry giả định. Trong môi trường thật, hãy chọn `platform` khớp máy đích, hoặc bỏ tùy chọn để runtime chọn platform tự động từ index khi image hỗ trợ nhiều kiến trúc. Chỉ đặt `linux/amd64` nếu thực sự muốn chạy AMD64, đặc biệt khi host đang dùng ARM64.

Phân biệt trong Compose:

- `services.api.platform`: platform **service container** sẽ chạy.
- `services.api.build.platforms`: danh sách platform **khi build image**, trên các phiên bản Compose/Buildx hỗ trợ.
- `services.api.build.target`: chọn **stage Dockerfile** để build, không phải architecture.
- `image: repo@sha256:...`: xác định artifact của image, còn platform quyết định biến thể phù hợp bên trong index.

Nếu vừa dùng `build` vừa cấu hình `platform`, cần xem quy tắc Compose/Builder về platform build để tránh cấu hình mâu thuẫn. Không giả định một Dockerfile build được tất cả platform chỉ vì service khai báo một trường `platform`.

### 8.4. Dừng ở đúng tầng khi gặp lỗi

```mermaid
flowchart TD
    Ask["Yêu cầu repo:tag hoặc repo@digest"] --> Inspect["Inspect registry index/manifest"]
    Inspect --> Available{"Có variant phù hợp?"}
    Available -->|Không| Missing["Pull thất bại: no matching manifest"]
    Available -->|Có| Pull["Pull manifest/config/layers"]
    Pull --> Runtime{"Host thực thi được binary?"}
    Runtime -->|Không| Exec["Run lỗi / exec format error"]
    Runtime -->|Có| App["Container khởi động"]
    App --> Ready{"Ứng dụng đã sẵn sàng?"}
    Ready -->|Không| Diagnose["Xem logs, health, config, dependency"]
    Ready -->|Có| Success["Phục vụ workload"]
```

Những bước trên giúp không xử lý sai nguyên nhân: thiếu variant **ở registry** khác với đã tải được image nhưng **runtime không chạy**; runtime chạy được khác với **ứng dụng phục vụ đúng**.

## 9. Pin digest: nên chọn index digest hay manifest digest?

### 9.1. Tag có thể thay đổi

Tag như `api:prod` hoặc `alpine:3.21` là một tên tham chiếu. Registry có thể thay đổi manifest/index mà tag trỏ tới theo chính sách phát hành. Hai máy pull cùng tag ở hai thời điểm khác nhau có thể nhận hai artifact khác nhau.

Nếu release cần khả năng tái lập và audit, lưu **repository + digest đã được phê duyệt** sau khi push.

### 9.2. Index digest phù hợp cho cùng một release đa nền tảng

Giả sử pipeline publish một OCI image index có cả `linux/amd64` và `linux/arm64`. Khi pin digest **của index**:

```text
registry.example.com/team/api@sha256:<index-digest>
```

Docker có thể chọn đúng manifest AMD64 hoặc ARM64 **trong cùng index cố định** tùy platform requested. Hai host có binary/config khác nhau nhưng vẫn thuộc cùng tập artifact đã phát hành. Bản thân index digest không đổi trừ khi nội dung index thay đổi.

Ví dụ lệnh dạng mẫu:

```bash
# Thay <index-digest> bằng 64 ký tự hex thực từ registry.
docker pull --platform linux/amd64 \
  registry.example.com/team/api@sha256:<index-digest>
```

Đây không phải lệnh để chạy nguyên văn. Phải xác nhận index digest chứa đúng manifest AMD64 và registry còn giữ artifact.

### 9.3. Manifest digest phù hợp khi cố định đúng một biến thể

Nếu bạn pin trực tiếp digest **manifest AMD64**:

```text
registry.example.com/team/api@sha256:<amd64-manifest-digest>
```

Bạn đang chọn một image manifest **cho platform cụ thể**. Một host ARM64 yêu cầu platform ARM64 sẽ không thể tự chuyển sang ARM64 manifest khác chỉ từ digest AMD64 đó. Nếu pipeline có nhiều platform, cần lưu mối quan hệ giữa **index digest và các child manifest digests**.

| Điều cần cố định | Tham chiếu phù hợp | Hệ quả |
| --- | --- | --- |
| Tag môi trường dễ thay | `repo:prod` | Dễ dùng nhưng mutable |
| Release có nhiều platform | `repo@sha256:INDEX` | Giữ cố định index và tập manifest đã phát hành |
| Đúng binary/image của AMD64 | `repo@sha256:MANIFEST_AMD64` | Chỉ biến thể AMD64, không tự chọn ARM64 |
| Config image đã nằm trong local store | Image ID `sha256:CONFIG` | Không thay cho manifest/index reference để pull từ registry |

INDEX, MANIFEST_AMD64 và CONFIG là ký hiệu minh họa, không phải digest hợp lệ.

### 9.4. Digest không đồng nghĩa với niềm tin hoặc tính sẵn có vĩnh viễn

Một digest đúng chỉ chứng minh **nội dung định danh** nhất quán theo hash. Nó không tự chứng minh publisher đáng tin, không có malware, không có CVE, hay platform metadata đã được cấu hình đúng.

Một registry cũng có thể xóa artifact cũ theo retention/garbage collection. Nếu muốn rollback theo digest, cần xác minh digest cũ vẫn truy xuất được, có quyền pull và tương thích với database/config hiện hành.

Khi cần bảo mật chuỗi cung ứng, kết hợp pin digest với chữ ký/attestation, provenance, SBOM, scan, kiểm soát quyền registry và chính sách chấp thuận platform.

## 10. Bài thực hành có kiểm soát: inspect → chọn → pull → xác minh

Mục tiêu lab: dùng một image công khai để so sánh **platform trên registry** với **platform của image đã pull**. Không cần push/build image mới và không phải xóa Docker cache.

### 10.1. Chuẩn bị

Xác nhận CLI đang kết nối đúng Docker Engine và Buildx sẵn có:

```bash
docker context ls
docker version
docker buildx version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

Ghi lại context, server OS/architecture và thời điểm quan sát. Những thông tin này giúp giải thích vì sao CLI trên laptop nhưng engine ở host khác chọn một biến thể khác.

### 10.2. Bước A — Kiểm tra registry image

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Ghi lại top-level `MediaType`, `Digest` và các platform được liệt kê trong `Manifests`. Đừng sao chép digest giả từ tài liệu này.

Nếu output có nhiều manifest, chọn một platform thực sự hiện diện, ví dụ `linux/amd64` khi index quảng bá nó. Nếu image/tag không có platform bạn cần, dừng lại và tìm image có platform hỗ trợ; `--platform` không thể tự tạo manifest thiếu.

### 10.3. Bước B — Pull đúng một platform đã xác minh

Trên Docker daemon native AMD64 hoặc khi chỉ muốn **tải** AMD64 để phân tích:

```bash
docker pull --platform linux/amd64 \
  docker.io/library/alpine:3.21
```

Nếu daemon là ARM64 và bạn muốn biến thể native ARM64, thay tham số thành `linux/arm64`. Không thực hiện pull biến thể không hỗ trợ trên registry.

**Quan trọng:** Nếu bạn pull cả AMD64 và ARM64 dưới **cùng tag** trên một image store kiểu truyền thống, tham chiếu local của tag có thể bị thay; ghi kết quả sau từng lần pull và đừng suy luận cả hai biến thể đồng thời tồn tại.

### 10.4. Bước C — Xác minh image local

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  docker.io/library/alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  docker.io/library/alpine:3.21

docker image ls --digests alpine
```

Kiểm tra `os=linux` và architecture tương ứng với platform đã chọn. Nếu không khớp, xem lại CLI/daemon, local image store, tag hoặc hỗ trợ inspect platform của phiên bản bạn đang chạy. Đối chiếu index/manifest digest chứ không chỉ so Image ID.

### 10.5. Bước D — Chạy thử nếu platform có thể thực thi

Khi Docker daemon chạy native AMD64:

```bash
docker run --rm \
  --platform linux/amd64 \
  docker.io/library/alpine:3.21 \
  sh -c 'echo "runtime platform test"; uname -m'
```

Ở host ARM64 native, dùng `--platform linux/arm64` thay vì copy lệnh AMD64 nếu không chủ ý kiểm thử emulation.

Lệnh thử nhanh chỉ xác nhận có thể khởi chạy process shell trên platform đó. Nó không kiểm tra tất cả library, workload, healthcheck, hiệu năng hoặc tính tương thích của một ứng dụng thực tế.

### 10.6. Bước E — Đối chiếu với digest của release

Nếu bạn đang kiểm tra **image do chính nhóm phát hành**, dùng registry digest đã được CI ghi nhận:

```bash
# Minh họa cú pháp, KHÔNG chạy với placeholder:
docker buildx imagetools inspect \
  registry.example.com/team/api@sha256:<release-index-digest>
```

Kiểm tra index có manifest cho platform đích, và child manifest digest của biến thể ấy có nằm trong release đã phê duyệt không. Nếu chỉ có digest của manifest riêng, xác minh OS/architecture trước khi triển khai.

### 10.7. Bước F — Ghi kết quả thực hành

Bảng ghi nhận đề xuất:

| Thông tin | Giá trị do bạn đo trong lab |
| --- | --- |
| Docker context/daemon | Tên và OS/architecture thực tế |
| Image repository/tag | Ví dụ `docker.io/library/alpine:3.21` |
| Top-level mediaType | Index hay manifest |
| Top-level registry digest | Giá trị SHA-256 từ imagetools |
| Platform yêu cầu khi pull | Ví dụ `linux/amd64` |
| Child manifest digest | Digest của platform được chọn nếu có |
| OS/architecture local inspect | Kết quả `docker image inspect` |
| Local Image ID | Config SHA-256 |
| Chạy container thành công? | Có/không, điều kiện native/emulation |

**Kết luận mong đợi:** manifest/index digest không nhất thiết giống Image ID; chọn `--platform` thay đổi biến thể được lấy; một image index có thể phát hành nhiều platform nhưng không nhất thiết mọi host đều có runtime thực thi tất cả biến thể.

## 11. Xử lý lỗi khi manifest không khớp hoặc container không chạy

### 11.1. Phân biệt lỗi ở registry và lỗi ở runtime

| Triệu chứng | Vấn đề khả dĩ | Bước điều tra |
| --- | --- | --- |
| `no matching manifest for linux/arm64 ...` | Tag/index không có biến thể ARM64 tương ứng | `docker buildx imagetools inspect` để xem danh sách platform, mediaType và tag |
| `no match for platform in manifest` | Digest trỏ manifest/index không chứa platform yêu cầu | Xác minh digest là **index** hay **manifest riêng** |
| `manifest unknown` hoặc `manifest not found` | Sai repository/tag/digest, artifact đã bị xóa, hoặc registry không phân phối nó | Kiểm tra tên ref, quyền, retention và digest phát hành |
| `pull access denied` / `unauthorized` | Quyền truy cập registry/repository hoặc credentials sai | Xác nhận registry, Docker context, tài khoản và quyền đọc |
| `exec format error` khi khởi chạy | Binary/entrypoint không phù hợp CPU/OS hoặc thiếu emulator thích hợp | Đọc platform từ image, kiểm tra binary, entrypoint và runtime |
| Warning `image's platform ... does not match ... host platform` | Image local khác platform daemon, không chỉ rõ platform | Kiểm tra `docker info`, `docker image inspect`, `--platform` |
| Image pull được nhưng process lỗi ngay | Thiếu shared library, dependency runtime, config, quyền hoặc binary | `docker ps -a`, `docker logs`, `docker inspect` exit code |
| Máy AMD64 và ARM64 cùng tag nhưng Image ID khác | Mỗi platform có config khác, hoặc tag/cache khác thời điểm | So sánh **index digest** và các child digests |
| ARMv7 được quảng bá nhưng ARM64 không có | ARM 32-bit và ARM64 là hai platform khác nhau | Kiểm tra `architecture` và `variant` thực tế |
| Image Windows không chạy trong Linux containers | Sai OS hoặc Windows compatibility/version | Xác minh Docker Engine mode, OS và `os.version` |
| Buildx inspect hiển thị `unknown/unknown` | Có thể là descriptor cho attestation hoặc metadata | Xem `mediaType` và annotations, không chọn nó làm CPU variant |
| `--platform` được chỉ định nhưng không thấy image sau Buildx build | Output exporter/driver không load image local | Dùng `--load` khi phù hợp hoặc xác minh `--push` và image store |

Một lỗi có thể có nhiều nguyên nhân; bảng chỉ cung cấp **hướng xác minh**, không bảo đảm mỗi thông báo chỉ tương ứng một lỗi.

### 11.2. Quy trình chẩn đoán năm bước

**Bước 1 — Xác định ref và Docker daemon:**

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

**Bước 2 — Kiểm tra registry artifact và danh sách platform:**

```bash
docker buildx imagetools inspect \
  docker.io/library/alpine:3.21
```

Nếu image private, kiểm tra credentials và quyền truy cập trước khi kết luận thiếu platform.

**Bước 3 — Kiểm tra request lựa chọn platform:** xem lệnh `docker pull --platform`, `docker run --platform`, biến `DOCKER_DEFAULT_PLATFORM` hoặc `services.*.platform` trong Compose. Tất cả phải diễn đạt cùng ý định với platform đích thực tế.

**Bước 4 — Xác minh image đã tải và lỗi ứng dụng:**

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  alpine:3.21

# Thay TEN_CONTAINER bằng tên/ID container thực tế nếu có.
docker ps -a
docker logs --tail 100 TEN_CONTAINER
docker inspect --format \
  'state={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  TEN_CONTAINER
```

Không chạy các dòng có `TEN_CONTAINER` nếu chưa thay bằng container thực tế. Nếu pull đã thất bại, không có container/layer mới để xem log; cần giải quyết lỗi registry trước.

**Bước 5 — Kiểm tra khả năng thực thi:** nếu image đúng manifest và config nhưng process lỗi, đánh giá CPU instruction set, runtime/emulation, OS compatibility, dynamic libraries, đường dẫn `ENTRYPOINT`/`CMD` và quyền filesystem. Nếu chạy qua emulator, đo hiệu năng và chẩn đoán giới hạn riêng của môi trường giả lập.

### 11.3. Khi tag làm kết quả kiểm tra có vẻ mâu thuẫn

Một CI job inspect `team/api:prod` vào buổi sáng, nhưng máy production pull `team/api:prod` buổi chiều. Nếu pipeline khác đã cập nhật tag trong khoảng thời gian này, hai thao tác **có thể đọc hai index khác nhau**.

Khắc phục: ghi digest top-level của image sau khi publish, sử dụng `repository@digest` để inspect và triển khai. Khi cần nhiều platform, pin **index digest** (hoặc ghi riêng manifest digest của từng platform) để bảo đảm tập artifact phát hành không thay đổi theo lần di chuyển tag.

### 11.4. Khi pull đúng nhưng host vẫn không tương thích

Nếu image chỉ có `linux/amd64` còn host ARM64:

- **Giải pháp ưu tiên:** dùng image có bản `linux/arm64` được publisher hỗ trợ.
- **Giải pháp build:** tạo và publish ARM64 variant bằng Buildx, kiểm tra toolchain và dependencies.
- **Giải pháp thử nghiệm:** cấu hình emulation trên môi trường cho phép và kiểm thử thật, chấp nhận giới hạn hiệu năng/độ tương thích.
- **Không phải giải pháp:** đổi tên tag từ `amd64` sang `arm64`, vì tag không tự chuyển byte của binary sang tập lệnh khác.

Nếu publisher chỉ cung cấp Linux image nhưng daemon đang ở Windows containers mode, cần chuyển môi trường chạy đúng loại container hoặc chọn image Windows phù hợp; `--platform linux/amd64` không biến Windows container runtime thành Linux kernel.

## 12. Áp dụng trong CI/CD và kiểm soát chuỗi cung ứng

### 12.1. Kiểm tra platform trước khi phê duyệt release

Một pipeline đa kiến trúc nên có quy trình:

```mermaid
flowchart TD
    Source["Source + Dockerfile / BuildKit"] --> Build["Buildx tạo linux/amd64, linux/arm64"]
    Build --> Test["Test/scan theo từng platform cần hỗ trợ"]
    Test --> Publish["Push manifest/index lên registry"]
    Publish --> Pin["Ghi top-level digest"]
    Pin --> Inspect["Inspect index và kiểm tra platform bắt buộc"]
    Inspect --> Gate{"Đủ variant + chính sách pass?"}
    Gate -->|Không| Fail["Không phát hành"]
    Gate -->|Có| Deploy["Deploy repository@index-digest"]
    Deploy --> Observe["Smoke test / healthcheck / monitoring"]
```

Mục đích không chỉ là “có hai chuỗi `linux/amd64` và `linux/arm64` trong output”. Cần kiểm tra manifest thực thi cho từng platform, digest đúng và quy trình build/test/scan có đủ chứng cứ tương ứng.

Ví dụ cú pháp Buildx publish đa platform (không tự chạy, vì sẽ thực hiện hành động lên registry):

```bash
# Registry và repository chỉ minh họa.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --push \
  -t registry.example.com/team/api:1.8.0 .
```

Lệnh yêu cầu Dockerfile, builder và base images tương thích với hai platform, cùng quyền push. Bài này tập trung **kiểm tra artifact đã có và lựa chọn khi pull**, không hướng dẫn cấu hình toàn bộ hạ tầng cross-build.

### 12.2. Release metadata cần lưu gì?

| Trường nên lưu | Ý nghĩa |
| --- | --- |
| Repository và tag phát hành | Tên dễ đọc, nhưng có thể mutable |
| Top-level image index digest | Định danh tập các manifest trong một release đa platform |
| Manifest digest theo từng platform | Đối chiếu đúng binary/layers cho AMD64, ARM64... |
| OS/architecture/variant và các ràng buộc OS | Rõ ràng nơi image có thể chạy |
| Commit, build ID, builder/frontend và provenance | Truy vết cách artifact được tạo |
| Test/scan/SBOM/chữ ký | Bằng chứng kiểm soát chất lượng và chuỗi cung ứng |
| Thời điểm, môi trường và digest đã deploy | Phân biệt artifact dự kiến và thực tế vận hành |

Digest pin giúp phát hiện nội dung thay đổi, nhưng một image có digest hợp lệ vẫn có thể có lỗ hổng, dependency độc hại hoặc được phát hành bởi nguồn không được tin cậy. Xác minh chữ ký, provenance, registry access, SBOM và scanner cần được tổ chức theo chính sách riêng.

### 12.3. Chỉ kiểm tra manifest không đủ chứng minh build đa platform hoạt động

OCI index có thể quảng bá một biến thể với metadata đúng nhưng bản binary lại sai kiến trúc, thiếu thư viện runtime hoặc crash khi khởi động. Bởi vậy, ngoài kiểm tra manifest, pipeline nên:

1. **Smoke test** executable trên runner native phù hợp khi có thể.
2. Kiểm tra các bài test thực tế cho từng OS/architecture quan trọng.
3. Kiểm tra image entrypoint, runtime dependencies và log.
4. Kiểm tra ảnh hưởng khi sử dụng emulation hoặc khả năng fallback.
5. Đảm bảo source commit/release metadata khớp với artifact được ký và xuất bản.

Nếu chỉ có runner AMD64 nhưng release cả ARM64, có thể cần runner ARM64 hoặc môi trường giả lập để test; **build thành công không thay thế kiểm thử runtime**.

### 12.4. Chọn platform theo chính sách, không theo thói quen

Hãy chọn policy tùy hệ thống:

- Phát hành đa nền tảng cho nhiều loại host: pin **index digest** và để runtime chọn manifest tương thích.
- Production một kiến trúc cố định: pin index digest kèm `--platform` tường minh hoặc manifest digest tương ứng để dễ audit.
- Development trên Apple Silicon nhưng CI AMD64: test cả native ARM64 và mục tiêu AMD64 nếu ứng dụng triển khai lên server AMD64.
- Windows containers: ngoài kiến trúc, cần quản trị Windows base-image/host version compatibility.
- Các nền tảng không được nhà phát hành hỗ trợ: không giả định emulator có thể giải quyết toàn bộ vấn đề hay đạt SLA production.

## 13. Các tình huống vận dụng

### Tình huống A — Laptop ARM64, server AMD64

Bạn chạy Docker Desktop ARM64, còn hệ thống production dùng Linux/AMD64. Index `team/api:release` chứa `linux/arm64` và `linux/amd64`.

**Câu hỏi:** Vì sao cùng tag nhưng Image ID ở hai máy có thể khác? Để kiểm tra đúng release đã được phê duyệt, bạn nên so sánh **top-level index digest** hay so hai Image ID? Nếu cần thử nghiệm chính binary AMD64 trên laptop ARM64, cần điều kiện gì ngoài `docker pull --platform linux/amd64`?

**Gợi ý:** Index cố định tập manifest; Image ID là hash của config platform cụ thể. Khi muốn thực thi image khác kiến trúc, cần môi trường native hoặc emulation phù hợp.

### Tình huống B — Lỗi “no matching manifest”

Một image chỉ phát hành `linux/amd64` nhưng server dùng Linux/ARM64. Người vận hành thêm `--platform linux/arm64` vào lệnh pull và vẫn gặp lỗi.

**Câu hỏi:** Tại sao việc thêm tham số không tạo được manifest mới? Có những giải pháp nào hợp lệ: tìm image ARM64 được hỗ trợ, build/push variant mới, hay chạy image AMD64 trong môi trường có giả lập được kiểm chứng?

### Tình huống C — Child digest và index digest

CI đã lưu `repo@sha256:INDEX`. Người vận hành inspect thấy trong index có một manifest digest `M_AMD64` và một manifest digest `M_ARM64`. Host ARM64 được triển khai từ tham chiếu INDEX.

**Câu hỏi:** Host ARM64 dùng manifest nào? Nếu pin trực tiếp `M_AMD64` rồi yêu cầu `--platform linux/arm64`, khả năng xảy ra lỗi gì? Vì sao một index digest có thể giữ nguyên dù Image ID giữa hai platform khác nhau?

### Tình huống D — Manifest hợp lệ nhưng process crash

`docker pull --platform linux/amd64` thành công trên host ARM64. Tuy nhiên, `docker run` báo `exec format error`.

**Câu hỏi:** Vì sao pull thành công không chứng minh runtime thực thi được? Hãy nêu thứ tự kiểm tra manifest, binary/entrypoint, emulator/runtime và log trước khi kết luận image có bug.

### Tình huống E — Image index có `unknown/unknown`

`docker buildx imagetools inspect` xuất thêm một dòng platform `unknown/unknown` với annotations về chứng cứ build. Người vận hành đếm dòng này là “nền tảng thứ ba”.

**Câu hỏi:** Vì sao cách đếm đó sai? Metadata nào cần xem để phân biệt descriptor attestation với manifest chạy được?

## 14. Câu hỏi tự kiểm tra và checklist

1. Khác biệt cơ bản giữa **image index** và **image manifest** là gì?
2. Ba thành phần `os`, `architecture`, `variant` có ý nghĩa nào khi Docker chọn image?
3. Tại sao `linux/arm/v7` không đồng nghĩa `linux/arm64`?
4. Vì sao CLI chạy trên macOS vẫn có thể pull image `linux/amd64` hoặc `linux/arm64`?
5. Lệnh nào kiểm tra platform được registry quảng bá mà không cần tải toàn bộ image layers?
6. Khi nào nên dùng `docker buildx imagetools inspect --raw` thay vì chỉ output thông thường?
7. `docker image inspect .Architecture` có chứng minh registry chứa mọi biến thể platform không?
8. `docker pull --platform` khác `docker run --platform` ở ý định và yêu cầu runtime thế nào?
9. Vì sao `docker pull --platform linux/amd64` có thể thành công trên ARM64 nhưng chạy container vẫn thất bại?
10. `DOCKER_DEFAULT_PLATFORM` có thể gây khó hiểu gì trong CI?
11. Khi pin **index digest**, điều gì cố định và điều gì vẫn được chọn theo platform?
12. Nếu pin một manifest digest AMD64, Docker có tự chọn manifest ARM64 không?
13. Vì sao RepoDigests và Image ID không nhất thiết bằng nhau?
14. Docker Compose `platform` khác `build.platforms` và `build.target` ra sao?
15. Trường hợp nào có thể dẫn tới `no matching manifest`, `manifest unknown` hoặc `exec format error`?
16. Tại sao chữ ký/provenance và kiểm thử runtime vẫn cần thiết khi đã pin digest?

### Checklist trước khi đưa image lên môi trường đích

- [ ] Docker context và daemon OS/architecture đã được xác nhận.
- [ ] Tham chiếu image được phê duyệt dùng repository@digest thay vì chỉ dựa vào tag mutable.
- [ ] Top-level media type đã được xác minh là image index hoặc manifest đúng với ý định.
- [ ] Mỗi OS/architecture/variant cần hỗ trợ đều có manifest thực thi tương ứng.
- [ ] Không nhầm descriptor metadata/attestation với biến thể chạy được.
- [ ] `--platform` hoặc Compose `platform` khớp runtime đích, nếu có chỉ định.
- [ ] Image đã pull được kiểm tra OS/architecture/Image ID và digest theo platform.
- [ ] Binary/entrypoint đã được chạy thử trên runtime native hoặc emulator được hỗ trợ.
- [ ] CI có kết quả scan, test, provenance và quy trình retention/rollback.
- [ ] Có smoke test và healthcheck sau khi triển khai thực tế.

**Ghi nhớ:** **Image index** cho phép một repository/tag hoặc repository@digest đại diện nhiều biến thể; **manifest riêng** xác định image config và layers của một platform. Dùng `docker buildx imagetools inspect` để xem index, `docker pull --platform` để yêu cầu biến thể, rồi xác minh bằng `docker image inspect` và thử runtime nếu phù hợp. Pin **index digest** giúp cố định tập artifact đa nền tảng nhưng không thay thế khả năng thực thi, kiểm thử ứng dụng và bảo mật chuỗi cung ứng.


