# Tag có thể thay đổi và digest nhận diện nội dung image

Trong chương **Cấu trúc image, layers và filesystem của container**, module `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` giúp người học hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups; đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Khi phân phối image qua registry, cần phân biệt tag và digest để biết mình đang tham chiếu tới phiên bản có thể thay đổi hay tới một nội dung cụ thể.

**Tag** là tên dễ đọc gắn với một image trong repository, chẳng hạn `api:1.4` hoặc `api:stable`. Registry có thể cập nhật tag để trỏ tới nội dung khác. **Digest** là mã nhận diện được tính từ nội dung của một đối tượng image theo thuật toán băm, thường gặp là SHA-256. Một tham chiếu theo digest xác định chính xác đối tượng nội dung mà client yêu cầu tải. Hiểu đúng hai cách tham chiếu này giúp tránh triển khai nhầm phiên bản, tăng khả năng tái lập và truy vết image trong CI/CD.

## 1. Cấu trúc tên image và vị trí của tag

Một tên image thường có dạng:

```text
registry-host/namespace/repository:tag
```

Ví dụ:

```text
registry.example.com/team/orders-api:1.4.2
```

Trong đó:

- `registry.example.com` là registry host.
- `team` là namespace hoặc nhóm dự án.
- `orders-api` là tên repository.
- `1.4.2` là tag được gắn cho image trong repository đó.

Nếu không chỉ định registry, công cụ có thể dùng registry mặc định, thường là Docker Hub. Nếu không chỉ định tag, Docker thường dùng tag `latest`. `latest` chỉ là một tên tag theo quy ước; nó không tự động có nghĩa là phiên bản mới nhất, ổn định nhất hay đã được kiểm thử tốt nhất.

Một repository có thể có nhiều tag cùng trỏ tới một nội dung image:

```text
orders-api:1.4.2
orders-api:stable
orders-api:production
```

Ngược lại, cùng một tag có thể được cập nhật để trỏ tới nội dung mới theo thời gian. Vì vậy, tên tag giúp con người lựa chọn và tổ chức phiên bản, nhưng tự nó không bảo đảm nội dung bất biến.

## 2. Tag là tham chiếu có thể thay đổi

Tag hoạt động như một nhãn tham chiếu trong repository. Khi nhà phát triển push một image lên cùng repository và cùng tag, registry có thể cập nhật tag đó để tham chiếu đến manifest mới. Chính sách của registry có thể cho phép hoặc ngăn việc ghi đè tag, nhưng không nên mặc định mọi registry đều bật tính bất biến.

Ví dụ, ở thời điểm đầu, tag `orders-api:stable` trỏ tới bản phát hành A. Sau khi phát hành bản B, pipeline có thể push image mới với cùng tag `stable`; từ đó các lần pull tiếp theo có thể nhận bản B.

```text
Thời điểm T1:
orders-api:stable  ---> Manifest A ---> Config A + Layers A

Thời điểm T2 sau lần push mới:
orders-api:stable  ---> Manifest B ---> Config B + Layers B
```

Tag không thay đổi tên, nhưng nội dung mà nó đại diện đã thay đổi. Một máy đã pull image trước đó có thể vẫn giữ nội dung cũ trong local cache, trong khi máy mới pull cùng tag có thể nhận nội dung mới. Điều này có thể làm hai môi trường tưởng như chạy cùng phiên bản nhưng thực tế dùng hai image khác nhau.

### Vì sao tag vẫn hữu ích?

Tag dễ đọc, dễ gõ và phù hợp với cách tổ chức vòng đời phát triển. Một số quy ước thường gặp:

| Quy ước tag | Mục đích | Lưu ý |
| --- | --- | --- |
| `1.4.2` | Chỉ rõ phiên bản phát hành | Nên tránh ghi đè tag đã phát hành |
| `1.4` | Theo nhánh phiên bản nhỏ | Có thể được cập nhật khi phát hành patch mới |
| `stable` | Kênh phát hành ổn định | Có thể chuyển sang bản mới |
| `dev` hoặc `nightly` | Bản phát triển hoặc bản dựng định kỳ | Thường xuyên thay đổi |
| `git-a1b2c3d` | Gắn với commit hoặc revision | Cần quy ước tạo tag và bảo đảm không tái sử dụng |
| `latest` | Tag mặc định theo quy ước của repository | Không có ý nghĩa bảo đảm chất lượng hay độ mới |

Tag giúp con người và pipeline lựa chọn image theo quy ước. Với môi trường cần tái lập chính xác, chỉ tên tag thường chưa đủ.

## 3. Digest là gì?

Digest là giá trị nhận diện nội dung được tạo bằng cách áp dụng một thuật toán băm lên byte của một đối tượng. Trong image registry, digest thường được biểu diễn theo dạng:

```text
sha256:<chuỗi-hex>
```

Ví dụ minh họa:

```text
sha256:8d4f...<phần-hex-còn-lại>
```

Giá trị thực tế của SHA-256 có 64 ký tự hệ thập lục phân sau tiền tố `sha256:`. Chuỗi rút gọn ở trên chỉ minh họa hình thức, không phải digest có thể dùng để pull.

Khác với tag, digest được tính từ nội dung đối tượng. Nếu byte của đối tượng thay đổi, digest mới sẽ khác với xác suất cực kỳ cao nhờ đặc tính chống va chạm của thuật toán băm. Vì thế, tham chiếu theo digest cho phép client yêu cầu đúng đối tượng nội dung đã xác định.

Tham chiếu image theo digest có dạng:

```text
registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Phần trước dấu `@` xác định registry và repository; phần sau xác định digest. Một tham chiếu có thể chứa cả tag và digest, nhưng khi phân giải nội dung, digest là định danh chính xác được chỉ định trong tham chiếu.

## 4. Digest được tính trên đối tượng nào?

Một image theo chuẩn OCI không chỉ là một file đơn lẻ. Manifest image tham chiếu đến config và các layer; image đa kiến trúc có thể được đại diện bởi một image index chứa nhiều manifest con. Mỗi đối tượng có thể có digest riêng.

```mermaid
flowchart TD
    A[OCI Image Index / Manifest List] -->|linux/amd64| B[Image Manifest AMD64]
    A -->|linux/arm64| C[Image Manifest ARM64]
    B --> D[Image Config]
    B --> E[Layer 1]
    B --> F[Layer 2]
    C --> G[Image Config ARM64]
    C --> H[Layer 1 ARM64]
    C --> I[Layer 2 ARM64]
```

Các loại đối tượng quan trọng:

| Đối tượng | Nội dung | Digest nhận diện |
| --- | --- | --- |
| Image index / manifest list | Danh sách các manifest theo nền tảng hoặc biến thể | Byte của đối tượng index |
| Image manifest | Descriptor trỏ tới config và danh sách layer | Byte của manifest |
| Image config | Metadata cấu hình như entrypoint, environment, history và rootfs diff IDs | Byte của config |
| Layer blob | Nội dung filesystem của một lớp image đã được đóng gói | Byte của blob layer |

Do đó, cần phân biệt **digest của manifest** với **image ID** mà một số công cụ hiển thị. Trong Docker, trường `.Id` của `docker image inspect` thường là digest của config object; nó không nhất thiết giống digest manifest dùng trong tham chiếu registry. Các layer cũng có digest riêng. Không nên lấy một giá trị digest bất kỳ từ log rồi mặc định đó là digest để pin image.

Với image đa kiến trúc, registry có thể trả về digest của index. Index trỏ tới manifest phù hợp với nền tảng, chẳng hạn `linux/amd64` hoặc `linux/arm64`. Nếu pin digest của index, tham chiếu cố định nội dung danh sách nền tảng; runtime vẫn chọn manifest con tương ứng với nền tảng đang chạy. Nếu pin digest của manifest con, tham chiếu đó chỉ tới biến thể nền tảng cụ thể.

## 5. Cách xem tag và digest của image

### Xem tag và digest từ registry

Với Docker Buildx, lệnh sau hiển thị metadata và các nền tảng của image trên registry:

```bash
docker buildx imagetools inspect nginx:alpine
```

Kết quả thường bao gồm digest của đối tượng index hoặc manifest và các manifest con theo platform. Cách hiển thị cụ thể phụ thuộc định dạng image và phiên bản công cụ.

### Xem metadata của image đã tải

Sau khi pull image, dùng:

```bash
docker pull nginx:alpine

# Xem image ID (thường là digest của config object)
docker image inspect nginx:alpine --format '{{.Id}}'

# Xem các repository digest được gắn với image nếu có
docker image inspect nginx:alpine --format '{{json .RepoDigests}}'
```

`.RepoDigests` có thể chứa một hoặc nhiều tham chiếu repository theo digest mà engine ghi nhận. Trường này có thể rỗng với image được build cục bộ hoặc chưa có tham chiếu registry phù hợp. Khi cần pin image trong pipeline, hãy xác minh digest từ registry hoặc từ kết quả push đáng tin cậy.

### Lấy digest sau khi push image

Khi build và push image bằng Buildx, công cụ có thể in digest của kết quả build:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/orders-api:1.4.2 \
  --push .
```

Ghi lại digest được báo cáo sau khi push. Digest này là dữ liệu đầu vào để bước triển khai tham chiếu chính xác image vừa phát hành. Với pipeline tự động, nên lưu digest như một artifact hoặc output có cấu trúc, thay vì đọc lại tag sau đó và giả định tag vẫn trỏ tới đúng bản vừa build.

## 6. Pull và chạy image bằng digest

Pull bằng tag:

```bash
docker pull registry.example.com/team/orders-api:1.4.2
```

Pull bằng digest:

```bash
docker pull registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Để chạy đúng image đã pin, dùng cùng tham chiếu digest:

```bash
docker run --rm \
  registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Thay placeholder bằng digest đầy đủ lấy từ registry hoặc kết quả push. Nếu chỉ pull bằng digest nhưng sau đó chạy bằng tag, bước chạy vẫn phân giải tag và có thể nhận nội dung khác nếu tag đã được cập nhật.

Digest có thể được dùng trong file Compose:

```yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Trong Kubernetes, trường `image` cũng có thể dùng tham chiếu repository theo digest:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-api
spec:
  containers:
    - name: api
      image: registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

Khi dùng digest, manifest được chỉ định vẫn là nội dung mà runtime yêu cầu. Nếu image là index đa kiến trúc, engine chọn manifest con tương ứng với node. Nếu digest là manifest đơn nền tảng, workload cần được chạy trên nền tảng tương thích với manifest đó.

## 7. Tag và digest trong quy trình build, release và deploy

Một pipeline có thể sử dụng tag để con người tìm phiên bản và digest để triển khai chính xác nội dung đã build. Ví dụ:

```mermaid
flowchart TD
    A[Source code tại commit] --> B[Build image]
    B --> C[Push tag phiên bản vào registry]
    C --> D[Registry trả digest]
    D --> E[Lưu digest trong release artifact]
    E --> F[Deploy môi trường kiểm thử bằng digest]
    F --> G[Promote cùng digest sang production]
```

Một quy trình thường gặp:

1. CI lấy source code tại một commit cụ thể và build image.
2. Pipeline gắn tag phiên bản, chẳng hạn `1.4.2`, và có thể gắn thêm tag theo commit.
3. Pipeline push image lên registry.
4. Pipeline thu nhận digest từ kết quả push và lưu cùng metadata build.
5. Môi trường kiểm thử triển khai image bằng digest.
6. Sau khi được phê duyệt, production triển khai chính digest đã kiểm thử.

Việc promote cùng digest giúp bảo đảm môi trường kiểm thử và production sử dụng cùng đối tượng image đã được xác định. Nếu production pull lại bằng tag có thể thay đổi, tag có thể đã được chuyển sang nội dung khác sau khi kiểm thử.

### Chính sách tag trong registry

Registry có thể hỗ trợ chính sách tag bất biến (immutable tags), ngăn một tag đã được tạo bị ghi đè. Với tag phát hành như `1.4.2`, chính sách này giúp tránh vô tình tái sử dụng cùng tên cho nội dung khác. Các tag kênh như `dev`, `nightly` hoặc `stable` thường cần được cập nhật có chủ đích, nên có thể được quản lý theo chính sách riêng.

Ngay cả khi registry bật immutable tag, digest vẫn hữu ích vì nó chỉ rõ nội dung được triển khai. Chính sách tag giảm nguy cơ ghi đè tên; digest giúp tham chiếu trực tiếp tới đối tượng nội dung.

## 8. Digest giúp tái lập nhưng không tự chứng minh image đáng tin

Pin digest cải thiện khả năng tái lập vì cùng một tham chiếu trỏ tới cùng một đối tượng nội dung. Tuy nhiên, digest không tự trả lời các câu hỏi sau:

- Ai đã build image?
- Source code nào được dùng?
- Image có được tạo từ pipeline được phê duyệt không?
- Image có lỗ hổng bảo mật đã biết không?
- Image có chứa secret hoặc thành phần không mong muốn không?

Digest là định danh nội dung, không phải chứng nhận chất lượng hoặc nguồn gốc. Một image độc hại vẫn có thể có digest hợp lệ. Để xác minh nguồn gốc và tính toàn vẹn của quy trình phát hành, cần kết hợp chữ ký image, provenance/attestation, SBOM, chính sách xác minh và quét lỗ hổng.

Ví dụ về các lớp kiểm soát:

| Kiểm soát | Câu hỏi được hỗ trợ trả lời |
| --- | --- |
| Digest pinning | Đang yêu cầu đúng nội dung image nào? |
| Chữ ký image | Image có được ký bởi danh tính được tin cậy không? |
| Provenance/attestation | Image được build từ source, workflow và tham số nào? |
| SBOM | Image chứa những package và thành phần nào? |
| Vulnerability scanning | Các thành phần có lỗ hổng đã biết nào? |
| Admission policy | Workload có đáp ứng điều kiện trước khi được triển khai không? |

Trong hệ thống production, nên xác minh chữ ký và provenance theo chính sách của tổ chức trước khi cho phép triển khai digest. Digest giúp xác định nội dung; các kiểm soát chuỗi cung ứng giúp đánh giá nội dung đó có được phép sử dụng hay không.

## 9. Cân bằng tính ổn định và cập nhật bảo mật

Pin digest giúp tránh việc image thay đổi ngoài ý muốn, nhưng cũng có thể khiến workload tiếp tục dùng một image cũ nếu pipeline không chủ động cập nhật digest. Tag như `stable` có thể tự chuyển sang bản mới, nhưng tính linh hoạt đó cũng khiến kết quả pull thay đổi theo thời gian.

Vì vậy, không nên xem pin digest là lý do để giữ image vô thời hạn. Một quy trình quản lý phiên bản tốt cần:

- Theo dõi image nền và thông báo bảo mật từ nhà cung cấp.
- Build lại image khi cần cập nhật package hoặc bản vá.
- Quét image mới và đánh giá thay đổi.
- Tạo release mới với tag phiên bản và digest mới.
- Kiểm thử image mới trước khi promote.
- Cập nhật manifest triển khai sang digest mới sau khi được phê duyệt.

Nếu chỉ dùng tag mutable trong production, có thể khó xác định chính xác image nào đã chạy tại một thời điểm. Nếu pin digest nhưng không có lịch cập nhật, workload có thể bị đóng băng ở phiên bản dễ tổn thương. Cần kết hợp tính bất biến trong triển khai với quy trình cập nhật có kiểm soát.

## 10. Digest và tính tái lập của quá trình build

Hai lần build từ cùng source code không nhất thiết tạo ra digest giống nhau. Image có thể khác do timestamp, thứ tự file, phiên bản dependency được resolve, metadata, build argument hoặc môi trường build. Nếu muốn build tái lập, cần kiểm soát các đầu vào và chuẩn hóa quy trình:

- Pin phiên bản base image bằng digest trong `FROM` khi yêu cầu build ổn định.
- Pin phiên bản package và dependency, tránh lấy phiên bản mới nhất không kiểm soát.
- Chuẩn hóa timestamp và metadata khi công cụ build hỗ trợ.
- Dùng cùng phiên bản toolchain và builder.
- Ghi nhận build arguments, source revision và thông tin provenance.
- Kiểm tra digest đầu ra và lưu cùng release artifact.

Ví dụ Dockerfile tham chiếu base image bằng digest:

```dockerfile
FROM nginx:alpine@sha256:<64-ky-tu-hex>

COPY ./public/ /usr/share/nginx/html/
```

Khi base image được pin bằng digest, lần build sau không âm thầm lấy một manifest khác chỉ vì tag `alpine` đã được cập nhật. Khi cần cập nhật base image, pipeline chủ động thay digest, build lại, quét và kiểm thử phiên bản mới.

## 11. Các lỗi thường gặp khi sử dụng tag và digest

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Hai máy chạy cùng tag nhưng hành vi khác nhau | Tag đã được cập nhật giữa các lần pull hoặc local cache khác nhau | Kiểm tra digest thực tế và triển khai bằng digest |
| Pull theo digest báo không tìm thấy manifest | Digest sai, repository sai hoặc registry không còn lưu đối tượng | Lấy lại digest từ kết quả push/registry và xác minh repository |
| Image digest không chạy trên node | Digest chỉ tới manifest của kiến trúc khác | Kiểm tra image index và platform của node; dùng digest index đa kiến trúc nếu phù hợp |
| `docker image inspect .Id` khác digest trong registry | `.Id` thường là config digest, còn tham chiếu registry dùng manifest/index digest | Kiểm tra `RepoDigests` và `imagetools inspect` |
| Tag release bị thay đổi ngoài dự kiến | Registry cho phép ghi đè tag hoặc quyền push quá rộng | Bật immutable tags khi phù hợp, giới hạn quyền và audit thao tác push |
| Image vẫn cũ dù tag đã được cập nhật | Local cache hoặc chính sách pull không lấy lại tag | Chủ động pull theo quy trình; triển khai bằng digest mới đã xác minh |
| Digest cố định nhưng image có lỗ hổng | Digest chỉ cố định nội dung, không bảo đảm nội dung an toàn | Quét, cập nhật base/dependency, phát hành digest mới và redeploy |

### Quy trình điều tra khi image không như mong đợi

1. Xác nhận đầy đủ repository và tag/digest trong cấu hình triển khai.
2. Kiểm tra registry đang trả về digest nào cho tag đó.
3. Kiểm tra image local, bao gồm image ID và repository digest nếu có.
4. Xác định node hoặc engine đang chạy kiến trúc nào.
5. Với image đa kiến trúc, kiểm tra index và manifest con được chọn.
6. Ghi nhận digest thực tế của workload đang chạy trong log triển khai hoặc metadata nền tảng.

Tránh xóa toàn bộ cache hoặc pull lại image một cách mù quáng trước khi ghi nhận digest hiện tại; thông tin này có thể cần cho việc truy vết sự cố.

## 12. Ví dụ tổng hợp: phát hành và triển khai một image theo digest

Giả sử nhóm phát triển build ứng dụng `orders-api` và muốn kiểm thử rồi triển khai cùng một nội dung image.

**Build và push với tag phiên bản:**

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/orders-api:1.4.2 \
  --push .
```

Sau khi push, ghi lại digest được công cụ build báo cáo. Có thể kiểm tra lại thông tin registry:

```bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
```

Giả sử digest index được lưu vào biến môi trường `IMAGE_REF` dưới dạng tham chiếu đầy đủ:

```text
registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
```

**Pull và kiểm thử bằng digest:**

```bash
docker pull "$IMAGE_REF"
docker run --rm "$IMAGE_REF" --version
```

Lệnh minh họa cách tái sử dụng cùng tham chiếu ở các môi trường. Thay `--version` bằng tham số phù hợp với ứng dụng thực tế. Với PowerShell, cú pháp biến là `$env:IMAGE_REF`; cần gán giá trị đầy đủ trước khi chạy lệnh.

**Triển khai bằng digest:**

```yaml
services:
  orders-api:
    image: registry.example.com/team/orders-api@sha256:<64-ky-tu-hex>
    restart: unless-stopped
```

Khi phát hành bản `1.4.3`, pipeline tạo digest mới, kiểm thử và cập nhật cấu hình triển khai sang digest mới. Bản cũ vẫn có thể được truy vết bằng digest đã lưu trong release record, miễn là registry còn lưu đối tượng tương ứng.

## Kết luận

Tag là nhãn dễ đọc và có thể được registry cập nhật để trỏ tới nội dung image khác. Digest là định danh được tính từ nội dung của đối tượng image, giúp tham chiếu chính xác tới manifest hoặc image index đã xác định. Với image đa kiến trúc, cần hiểu digest đang nhận diện index hay manifest của một nền tảng cụ thể; đồng thời phân biệt digest manifest với image ID/config digest và digest của từng layer.

Trong quy trình phát hành, tag hỗ trợ tổ chức phiên bản và kênh release, còn digest giúp kiểm thử và triển khai cùng một nội dung qua các môi trường. Để vận hành an toàn, hãy pin digest, xác minh nguồn gốc bằng chữ ký và provenance, quét thành phần, rồi chủ động cập nhật sang digest mới khi có bản vá hoặc phiên bản được phê duyệt.
