# Quan hệ giữa image ID, manifest digest và layer digest

Trong chương **Cấu trúc image, layers và filesystem của container**, bài học này giải thích các định danh thường gặp khi build, lưu trữ, push và pull container image. Docker hiển thị một `image ID`; registry cung cấp digest cho manifest hoặc image index; còn từng layer có digest riêng. Những giá trị này liên quan với nhau qua cấu trúc image, nhưng chúng đại diện cho các đối tượng khác nhau.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Trong quy trình xây dựng và phân phối image, hiểu đúng các định danh giúp kiểm tra tính toàn vẹn, chọn đúng phiên bản đa kiến trúc, tái sử dụng layer, triển khai artifact bất biến và truy vết chính xác image đang chạy.

## 1. Ba định danh cần phân biệt

| Định danh | Đối tượng được định danh | Nơi thường gặp | Ý nghĩa |
|---|---|---|---|
| Docker image ID | Image configuration JSON (config object) | `docker image inspect`, cột IMAGE ID | Định danh cấu hình image cục bộ, được tính từ nội dung config |
| Manifest digest | Image manifest hoặc image index/manifest list trong registry | `RepoDigests`, `docker buildx imagetools inspect`, kết quả push | Định danh nội dung chính xác của manifest hoặc index |
| Layer digest | Blob dữ liệu của một layer được manifest tham chiếu | Manifest descriptor, registry | Định danh nội dung blob layer, thường là archive đã nén |

Các digest thường có dạng `sha256:` theo sau bởi chuỗi hex 64 ký tự. Tiền tố cho biết thuật toán băm; phần hex là kết quả băm của bytes thuộc đối tượng được định danh. Một digest chỉ có ý nghĩa đầy đủ khi biết nó áp dụng cho đối tượng nào: config, manifest, index hay layer blob.

Điểm quan trọng nhất: Docker image ID thường chính là digest của config JSON. Nó không phải digest của manifest và cũng không phải digest của layer đầu tiên.

## 2. Cấu trúc image theo OCI

OCI (Open Container Initiative) định nghĩa định dạng image và cách phân phối image qua registry. Một image đơn nền tảng thường gồm một manifest, một config object và một danh sách layer. Với image đa nền tảng, một image index (tương tự Docker manifest list) tham chiếu đến manifest riêng cho từng nền tảng.

```mermaid
flowchart TB
    TAG[Tag trong registry<br/>ví dụ team/api:1.4]
    TAG --> IDX[Image index / manifest list<br/>digest của index]
    IDX --> MAMD[Manifest linux/amd64<br/>manifest digest]
    IDX --> MARM[Manifest linux/arm64<br/>manifest digest]

    MAMD --> CFG[Image config JSON<br/>config digest = Docker image ID]
    MAMD --> L1[Layer blob 1<br/>layer digest]
    MAMD --> L2[Layer blob 2<br/>layer digest]
    MARM --> CFG2[Image config JSON<br/>config digest]
    MARM --> L3[Layer blob 1<br/>layer digest]
    MARM --> L4[Layer blob 2<br/>layer digest]
```

Sơ đồ cho thấy mỗi cấp có thể có digest riêng. Tag trỏ đến index hoặc manifest tùy image được publish. Index chứa danh sách các manifest theo nền tảng; một manifest tham chiếu đến config và các layer. Nhiều manifest có thể dùng chung một config hoặc layer blob nếu nội dung tương ứng giống nhau.

### 2.1. Image manifest

Manifest mô tả một image cho một nền tảng. Nó chứa:

- `schemaVersion` và `mediaType`: phiên bản schema và loại tài liệu manifest.
- `config`: descriptor trỏ đến image config JSON.
- `layers`: danh sách descriptor theo thứ tự, mỗi descriptor trỏ đến một blob layer.

Mỗi descriptor thường có `mediaType`, `digest` và `size`. Registry dùng digest để định vị blob và kiểm tra nội dung được truyền tải. Một manifest tối giản có cấu trúc minh họa như sau:

```json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:<config-digest>",
    "size": 7023
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<layer-blob-digest-1>",
      "size": 2819200
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:<layer-blob-digest-2>",
      "size": 84210
    }
  ]
}
```

Các giá trị trong ví dụ chỉ minh họa cấu trúc. Manifest digest được tính trên bytes chính xác của tài liệu manifest đã serialize. Thay đổi descriptor, thứ tự layer, config digest, layer digest, media type hoặc nội dung JSON đều có thể làm manifest digest thay đổi.

### 2.2. Image config JSON

Config JSON chứa cấu hình chạy của image và thông tin về root filesystem. Các trường thường gặp gồm:

- `architecture` và `os`: kiến trúc CPU và hệ điều hành mục tiêu.
- `config`: các thiết lập như `Env`, `Entrypoint`, `Cmd`, `User`, `WorkingDir`, `ExposedPorts` và `Labels`.
- `rootfs.diff_ids`: danh sách digest của các layer ở dạng archive chưa nén.
- `history`: lịch sử các bước tạo image; một số entry có thể được đánh dấu `empty_layer` và không tạo layer filesystem.

Config JSON được lưu thành một blob riêng. Docker image ID được tính từ nội dung config JSON này. Vì vậy, nếu thay đổi `Env`, `Cmd`, `User`, label hoặc metadata cấu hình, image ID có thể thay đổi ngay cả khi các layer filesystem không đổi.

Ví dụ rút gọn:

```json
{
  "architecture": "amd64",
  "os": "linux",
  "config": {
    "User": "10001",
    "WorkingDir": "/app",
    "Entrypoint": ["java", "-jar", "/app/app.jar"]
  },
  "rootfs": {
    "type": "layers",
    "diff_ids": [
      "sha256:<uncompressed-layer-diff-id-1>",
      "sha256:<uncompressed-layer-diff-id-2>"
    ]
  }
}
```

`diff_ids` không phải layer blob digest trong manifest. Đây là digest của nội dung layer archive sau khi giải nén, được giải thích ở phần sau.

### 2.3. Image index và multi-platform manifest

Một image đa nền tảng có thể được publish dưới một tag duy nhất. Tag đó trỏ đến image index (OCI) hoặc manifest list (Docker), trong đó có các descriptor trỏ đến manifest cụ thể cho từng nền tảng, chẳng hạn `linux/amd64` và `linux/arm64`.

Khi pull tag đa nền tảng, Docker chọn manifest phù hợp với nền tảng được yêu cầu hoặc nền tảng mặc định của môi trường. Do đó, cùng một tag có thể đưa đến các manifest khác nhau trên hai máy có kiến trúc khác nhau. Index digest định danh toàn bộ danh sách nền tảng; manifest digest của từng nhánh định danh nội dung image dành cho một nền tảng cụ thể.

## 3. Docker image ID là gì?

Trong Docker Engine, image ID là digest của image configuration JSON. Khi chạy:

```bash
docker image inspect nginx:alpine --format '{{.Id}}'
```

Docker trả về một giá trị có dạng `sha256:...`. Giá trị đó là ID của config object mà image đang tham chiếu. Cột `IMAGE ID` trong `docker image ls` thường hiển thị một phần rút gọn của ID này.

Image ID hữu ích để nhận diện image trong image store cục bộ và kiểm tra cấu hình image. Nó không nhất thiết giống digest của tag trong registry. Một image được build ở máy local có thể có image ID nhưng chưa có `RepoDigests`, vì nó chưa được push hoặc pull từ repository có digest tương ứng.

Có thể xem các trường quan trọng bằng:

```bash
docker image inspect nginx:alpine \
  --format 'ID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

`RepoDigests` liệt kê các tham chiếu repository@digest mà Docker Engine biết cho image đó. Trường này có thể rỗng với image chỉ được build local. Với image đa nền tảng, giá trị repo digest cục bộ cũng không thay thế việc kiểm tra index và từng manifest trên registry; hãy dùng công cụ xem manifest để xác định rõ digest ở cấp nào.

## 4. Manifest digest định danh điều gì?

Manifest digest là digest của bytes tài liệu manifest. Khi registry nhận một manifest, digest được dùng làm định danh nội dung bất biến của manifest đó. Nếu một tag được di chuyển sang manifest mới, tag vẫn giữ nguyên tên nhưng digest có thể thay đổi.

Với image đa nền tảng, cần phân biệt:

- **Index digest:** digest của tài liệu index chứa danh sách manifest cho các nền tảng.
- **Platform manifest digest:** digest của manifest cụ thể, ví dụ `linux/amd64` hoặc `linux/arm64`.

Nếu chỉ thêm một nền tảng mới vào index, index digest sẽ thay đổi vì nội dung index thay đổi; manifest của nền tảng cũ có thể vẫn giữ nguyên digest nếu nội dung của nó không thay đổi. Nếu sửa một layer của image `linux/amd64`, manifest của nhánh đó sẽ thay đổi; index cũng cần cập nhật descriptor tương ứng nên index digest thay đổi.

Manifest digest có thể được dùng làm tham chiếu bất biến để pull hoặc triển khai image:

```bash
docker pull registry.example.com/team/api@sha256:<manifest-or-index-digest>
```

Nếu digest chỉ đến một platform manifest, đó là nội dung dành cho nền tảng cụ thể. Nếu digest đến index, Docker có thể chọn manifest con theo platform. Khi cần triển khai chính xác một nền tảng, hãy xác định rõ platform và dùng digest của manifest nền tảng tương ứng.

## 5. Layer digest và DiffID

Image thường được xây dựng từ nhiều layer. Một layer phân phối thường là một archive chứa các thay đổi filesystem, được nén bằng gzip, zstd hoặc định dạng được media type hỗ trợ. Manifest chứa descriptor với digest của blob layer được lưu trong registry.

### 5.1. Layer digest

Layer digest là digest của chính blob layer được phân phối, thường là bytes archive đã nén. Nó được đặt trong `layers[].digest` của manifest. Nếu cùng một blob layer được nhiều image tham chiếu, registry hoặc content store có thể tái sử dụng blob đó theo digest, tránh lưu hoặc truyền lại nội dung trùng lặp.

Layer digest phụ thuộc vào bytes thực tế. Nếu cùng nội dung archive chưa nén được nén lại với thuật toán hoặc tham số khác, bytes blob có thể thay đổi và layer digest cũng thay đổi, dù nội dung filesystem sau giải nén tương đương.

### 5.2. DiffID

DiffID là digest của layer archive ở dạng chưa nén. Các DiffID được lưu theo thứ tự trong `rootfs.diff_ids` của image config. DiffID mô tả nội dung layer sau khi giải nén; layer digest trong manifest mô tả blob phân phối đã nén.

Ví dụ:

| Định danh | Dữ liệu được băm | Vị trí |
|---|---|---|
| Layer digest | Blob layer đã nén hoặc blob theo media type được khai báo | `manifest.layers[].digest` |
| DiffID | Tar archive của layer sau khi giải nén | `config.rootfs.diff_ids[]` |

Nếu chỉ thay đổi cách nén nhưng giữ nguyên bytes archive chưa nén, layer digest có thể đổi trong khi DiffID vẫn giữ nguyên. Điều này giải thích vì sao không thể so sánh layer digest và DiffID như thể chúng là cùng một giá trị.

Docker còn sử dụng khái niệm ChainID để định danh một chuỗi layer đã được áp dụng theo thứ tự. ChainID được suy ra từ các DiffID theo thứ tự tích lũy; nó phản ánh root filesystem chain chứ không phải digest của một blob layer riêng lẻ. Trong thao tác hằng ngày, người học thường cần phân biệt layer digest và DiffID trước; ChainID là chi tiết bổ sung khi tìm hiểu sâu về storage driver và image store.

## 6. Quan hệ giữa các định danh

Có thể hình dung chuỗi liên kết như sau:

```mermaid
flowchart TD
    T[Tag: team/api:1.4]
    T --> I[Image index digest<br/>nếu image đa nền tảng]
    I --> M[Platform manifest digest]
    M --> C[Config descriptor digest<br/>Docker image ID]
    M --> B1[Layer descriptor digest 1]
    M --> B2[Layer descriptor digest 2]
    C --> D1[DiffID 1<br/>archive chưa nén]
    C --> D2[DiffID 2<br/>archive chưa nén]
```

Quan hệ này giúp đọc kết quả từ nhiều công cụ:

1. Tag là tên tham chiếu có thể thay đổi trong registry.
2. Index hoặc manifest digest định danh tài liệu mô tả image được publish.
3. Manifest chứa descriptor của config và từng layer.
4. Config descriptor digest chính là Docker image ID trong cách biểu diễn image của Docker.
5. Config lưu danh sách DiffID của các layer chưa nén; chúng khác layer blob digest trong manifest.

Nếu thay đổi cấu hình chạy nhưng giữ nguyên filesystem, config digest và image ID có thể thay đổi; manifest cũng thay đổi vì descriptor config thay đổi. Các layer digest có thể vẫn giữ nguyên. Nếu thay đổi bytes của một layer, layer digest và manifest digest sẽ thay đổi; config digest cũng thay đổi nếu DiffID của layer chưa nén thay đổi. Nếu chỉ đổi cách nén blob, layer digest và manifest digest có thể thay đổi trong khi DiffID và config digest vẫn giữ nguyên.

## 7. Tag và digest trong registry

Tag như `latest`, `1.4` hoặc `stable` là tên dễ đọc để tham chiếu image. Tag có thể được cập nhật để trỏ đến manifest hoặc index mới. Vì vậy, pull lại cùng một tag ở hai thời điểm khác nhau không bảo đảm nhận cùng bytes image.

Digest là định danh theo nội dung. Khi tham chiếu `repository@sha256:...`, người dùng yêu cầu registry cung cấp đúng đối tượng có digest đó. Nếu bytes thay đổi, digest không còn khớp. Digest giúp cố định artifact giữa các bước kiểm thử, phát hành và triển khai.

Ví dụ về sự khác biệt:

```text
registry.example.com/team/api:1.4
    ^ tag có thể được cập nhật

registry.example.com/team/api@sha256:abcdef...
    ^ tham chiếu theo digest của đối tượng registry
```

Digest đảm bảo tính nhất quán nội dung so với digest đã chọn; nó không tự chứng minh ai đã tạo image hoặc image có an toàn hay không. Để xác thực nguồn gốc, cần kết hợp chữ ký image, chính sách tin cậy, provenance, SBOM và quy trình kiểm soát registry.

## 8. Thực hành quan sát ID và digest

### 8.1. Build image local và xem image ID

Tạo một Dockerfile đơn giản:

```dockerfile
FROM alpine:3.20
RUN apk add --no-cache curl
CMD ["sh"]
```

Build image:

```bash
docker build -t sample-tools:1.0 .
```

Xem ID và layer DiffID mà Docker hiển thị:

```bash
docker image inspect sample-tools:1.0 \
  --format 'ID={{.Id}}'

docker image inspect sample-tools:1.0 \
  --format 'DiffIDs={{json .RootFS.Layers}}'
```

ID là digest config; `RootFS.Layers` là danh sách DiffID của các layer filesystem theo thứ tự. Image local chưa push có thể chưa có repository digest.

### 8.2. Push image và xem manifest digest

Đăng nhập registry phù hợp, tag image và push:

```bash
docker tag sample-tools:1.0 registry.example.com/team/sample-tools:1.0
docker push registry.example.com/team/sample-tools:1.0
```

Kết quả push thường hiển thị digest của manifest đã publish. Có thể kiểm tra tag trên registry bằng Buildx:

```bash
docker buildx imagetools inspect registry.example.com/team/sample-tools:1.0
```

Với image đa nền tảng, output thể hiện index digest và các manifest con theo platform. Với image đơn nền tảng, output thể hiện manifest được tag tham chiếu. Hãy đọc media type và danh sách platform để biết digest đang xem là index hay manifest.

### 8.3. So sánh image ID và repository digest

Pull image từ registry rồi xem thông tin:

```bash
docker pull registry.example.com/team/sample-tools:1.0

docker image inspect registry.example.com/team/sample-tools:1.0 \
  --format 'ID={{.Id}} RepoDigests={{json .RepoDigests}}'
```

`ID` là config digest. `RepoDigests` chứa các tham chiếu repository@digest mà engine đã ghi nhận. Hai giá trị có thể khác nhau vì chúng định danh hai loại object khác nhau. Để xác định index digest và manifest theo từng platform, dùng `docker buildx imagetools inspect` trên registry.

### 8.4. Pull bằng digest

Khi đã xác định digest cần triển khai, có thể pull bằng digest thay vì tag:

```bash
docker pull registry.example.com/team/sample-tools@sha256:<digest>
```

Trong pipeline, nên ghi lại repository, digest, platform và thời điểm build để có thể truy vết artifact. Nếu digest là index đa nền tảng, engine chọn manifest phù hợp với platform; nếu digest là platform manifest, nó chỉ định nội dung dành cho platform đó.

## 9. Vì sao layer có thể được tái sử dụng?

Registry và image store sử dụng content addressing: blob được lưu và tra cứu theo digest của nội dung. Nếu hai image tham chiếu cùng layer blob digest, hệ thống có thể tái sử dụng blob thay vì tải hoặc lưu hai bản sao. Đây là một lý do image được tổ chức thành các layer.

Ví dụ, hai image có cùng layer nền Alpine và cùng layer cài thư viện có thể dùng chung các blob đó, sau đó thêm layer ứng dụng riêng. Khi pull image thứ hai trên máy đã có các layer tương ứng, Docker chỉ cần lấy những blob còn thiếu.

Tái sử dụng layer phụ thuộc vào digest chính xác của blob và khả năng tương thích media type. Hai layer tạo ra filesystem tương tự nhưng có bytes archive khác nhau vẫn có thể có digest khác nhau và không được nhận diện là cùng một blob. Ngược lại, cùng digest biểu thị cùng nội dung bytes theo thuật toán digest đó, không chỉ là hai cây filesystem nhìn giống nhau.

Thứ tự layer cũng quan trọng. Mỗi layer ghi nhận thay đổi dựa trên trạng thái filesystem trước đó; khi áp dụng, các layer kết hợp thành root filesystem cuối. Vì vậy, cùng tập layer nhưng thứ tự khác có thể tạo kết quả filesystem khác nhau và manifest khác nhau.

## 10. Các tình huống thường nhầm

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Image ID là manifest digest | Docker image ID là digest của config JSON; manifest digest định danh tài liệu manifest |
| Layer digest là DiffID | Layer digest thường băm blob đã nén; DiffID băm archive layer chưa nén |
| Một tag luôn chỉ một image duy nhất | Tag có thể trỏ đến index đa nền tảng hoặc manifest và có thể được cập nhật |
| Digest nào cũng chỉ một platform | Index digest có thể đại diện danh sách manifest cho nhiều platform; child manifest digest đại diện một platform cụ thể |
| Hai image cùng layer thì luôn cùng image ID | Cấu hình chạy hoặc metadata khác nhau có thể làm config digest và image ID khác nhau |
| Digest chứng minh image đáng tin cậy | Digest xác định nội dung; nguồn gốc và độ tin cậy cần chữ ký, provenance và chính sách riêng |
| `docker image inspect .Id` cho biết digest của tag registry | `.Id` là config digest; dùng `RepoDigests` và công cụ inspect registry để kiểm tra digest publish |

## 11. Áp dụng trong CI/CD và vận hành

Trong pipeline, tag vẫn hữu ích cho con người và quy trình phát hành, nhưng triển khai production nên ghi nhận digest để bảo đảm các môi trường nhận cùng artifact. Một luồng tham khảo:

1. Build image từ source và dependency đã được kiểm soát.
2. Gắn tag dễ đọc, ví dụ commit SHA hoặc phiên bản release.
3. Push image lên registry và lưu digest do registry trả về.
4. Kiểm tra index và manifest theo platform nếu build đa kiến trúc.
5. Quét lỗ hổng, tạo SBOM và provenance, ký image theo chính sách của tổ chức.
6. Triển khai bằng repository@digest đã được phê duyệt.
7. Ghi nhận digest đang chạy để hỗ trợ rollback và điều tra sự cố.

Ví dụ tham chiếu triển khai:

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<approved-digest>
    ports:
      - "8080:8080"
```

Trong cấu hình thực tế, thay placeholder bằng digest đã xác minh. Khi phát hành bản mới, pipeline tạo digest mới và cập nhật cấu hình triển khai có kiểm soát. Rollback có thể quay lại digest trước đó, miễn là image và các dependency liên quan vẫn được lưu trong registry.

Việc pin digest giúp tái lập artifact nhưng không tự giải quyết compatibility của database schema, cấu hình runtime, secret hoặc dữ liệu persistent. Những phần đó vẫn cần chiến lược phát hành và rollback riêng.

## 12. Kết luận

Docker image ID, manifest digest và layer digest mô tả ba cấp đối tượng khác nhau trong cấu trúc image. Docker image ID là digest của config JSON; manifest digest là digest của tài liệu manifest hoặc index trong registry; layer digest là digest của blob layer được manifest tham chiếu. Config còn lưu DiffID, là digest của layer archive sau giải nén, nên DiffID không đồng nhất với layer digest của blob phân phối.

Hiểu quan hệ giữa tag, index, manifest, config, layer digest và DiffID giúp đọc đúng kết quả Docker/OCI, nhận diện image đa nền tảng, tận dụng layer cache, cố định artifact bằng digest và truy vết chính xác image được triển khai trong vòng đời container.
