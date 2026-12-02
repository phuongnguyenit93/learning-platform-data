# Đặt lại tên bằng docker tag trước khi đẩy image

## 1. Tại sao cần đặt lại tên image trước khi push?

Khi build một Docker image trên máy phát triển, ta thường gắn tên đơn giản như `myapp:dev`. Tuy nhiên, để đẩy image lên **container registry** mà CI/CD, máy chủ hoặc đồng đội có thể truy cập, tên image phải thể hiện **repository đích** và, khi cần, **địa chỉ registry**.

Ví dụ, sau khi có image cục bộ `demo/tag-lab:build`, ta muốn phát hành phiên bản `1.0.0` vào repository `team/tag-lab` ở registry `registry.example.com`. Thao tác trước tiên là:

```bash
docker tag demo/tag-lab:build registry.example.com/team/tag-lab:1.0.0
```

Lệnh `docker tag` tạo **một tham chiếu tên mới tới image đang có ở image store cục bộ**. Nó **không build lại image, không đổi filesystem layer, không đổi chương trình và không tự push dữ liệu ra mạng**. Sau đó mới dùng `docker push` để gửi nội dung đến registry.

```mermaid
flowchart LR
    A["Dockerfile + source"] -->|"docker build"| B["Image trong Docker Engine"]
    B --> C["Tag cục bộ: demo/tag-lab:build"]
    B --> D["Tag đích: registry.example.com/team/tag-lab:1.0.0"]
    C -.->|"docker tag: thêm tham chiếu"| D
    D -->|"docker push"| E["Registry: repository team/tag-lab, tag 1.0.0"]
    E -->|"docker pull"| F["Docker Engine của môi trường triển khai"]
```

Trong sơ đồ, hai tag phía bên trái cùng trỏ tới một image. **Tag không phải bản sao vật lý của image**, và đẩy một tag không đồng nghĩa toàn bộ các tag khác cũng được phát hành.

Đây là một thao tác quan trọng của chuỗi delivery Docker: build và kiểm thử artifact, đặt tên đúng nơi phân phối, xác thực quyền truy cập registry, đẩy image, xác minh bản đã phát hành rồi triển khai có kiểm soát.

## 2. Cấu trúc tên đầy đủ của một Docker image

Một tham chiếu image theo tên thường có dạng:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
```

Ví dụ:

| Tên image | Registry | Repository/namespace | Tag |
|---|---|---|---|
| `alpine:3.20` | Docker Hub mặc định | `library/alpine` | `3.20` |
| `myaccount/tag-lab:1.0.0` | Docker Hub mặc định | `myaccount/tag-lab` | `1.0.0` |
| `docker.io/myaccount/tag-lab:1.0.0` | Docker Hub (ghi rõ) | `myaccount/tag-lab` | `1.0.0` |
| `ghcr.io/myorg/tag-lab:1.0.0` | `ghcr.io` | `myorg/tag-lab` | `1.0.0` |
| `registry.example.com/team/api:2.3.1` | `registry.example.com` | `team/api` | `2.3.1` |
| `localhost:5000/team/api:dev` | `localhost:5000` | `team/api` | `dev` |

Lưu ý:

1. Nếu không ghi registry host, Docker thường sử dụng Docker Hub (`docker.io`). Tên không có namespace như `alpine` được hiểu là official image trong `library` của Docker Hub.
2. `registry.example.com` và `localhost:5000` ở đây là **ví dụ cú pháp**. Để push thành công, registry phải có thật, có kết nối thích hợp và tài khoản của bạn phải được phép ghi vào repository.
3. Dấu `:` ở `localhost:5000` là **cổng của registry**; dấu `:` sau tên repository là **dấu phân cách tag**.
4. Tên repository cần tuân thủ quy tắc của registry/Docker, thường sử dụng chữ thường; tránh chữ hoa trong đường dẫn repository để khỏi gặp lỗi `repository name must be lowercase`.
5. Nếu không chỉ rõ tag, Docker thường mặc định tag `latest` đối với một tham chiếu theo tên. `latest` **không có ý nghĩa tự động là phiên bản mới nhất hoặc an toàn nhất**.
6. Một tham chiếu cũng có thể sử dụng **digest** như `repo@sha256:...`. Digest là định danh theo nội dung của đối tượng registry, khác với tag có thể được gán lại.

### 2.1. Tag mô tả phiên bản, không phải danh tính bất biến

Các tag như `1.0.0`, `2026-11-30`, `commit-abc1234` hoặc `staging` đều là **tên**, không phải cam kết kỹ thuật rằng bytes không thể thay đổi. Tùy quyền và chính sách registry, cùng một tag có thể được đẩy lại với image khác.

Trong quy trình phát hành nghiêm ngặt, có thể đặt tag theo phiên bản hoặc commit để người dùng dễ nhận biết, **đồng thời lưu digest** của image/manifest sau khi push. Registry có thể áp dụng tag immutability để ngăn ghi đè ngoài ý muốn.

## 3. Cú pháp `docker tag` và hành vi thực tế

Hai cách gọi tương đương:

```text
docker tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]
docker image tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]
```

Ví dụ:

```bash
# Thêm một tên đích để chuẩn bị push.
docker image tag demo/api:build registry.example.com/team/api:1.0.0

# Gắn thêm nhãn cho cùng image.
docker tag demo/api:build demo/api:test

# Có thể dùng một image ID hiện có làm nguồn.
docker tag IMAGE_ID_DA_XAC_MINH demo/api:verified
```

Trong lệnh thứ ba, `IMAGE_ID_DA_XAC_MINH` là placeholder cần thay bằng image ID thực từ `docker image ls` hoặc `docker image inspect`.

`docker tag` thực hiện ở image store của **Docker Engine hiện được CLI kết nối**. Nếu nguồn không tồn tại ở Engine này, Docker báo lỗi; nó không tự lên registry tải nguồn chỉ vì bạn biết tên từ máy khác.

### 3.1. Cùng image ID, nhiều tag

Giả sử:

```bash
docker tag demo/api:build registry.example.com/team/api:1.0.0
docker image ls
```

Bảng minh họa (ID và kích thước chỉ là ví dụ):

```text
REPOSITORY                      TAG     IMAGE ID       SIZE
demo/api                        build   12ab34cd56ef   80MB
registry.example.com/team/api   1.0.0   12ab34cd56ef   80MB
```

Hai hàng cùng IMAGE ID bởi vì hai tag tham chiếu cùng một đối tượng image cục bộ. **Không có chuyện Docker nhân đôi 80 MB layer chỉ vì thêm tag thứ hai.** Dung lượng vật lý còn liên quan đến cơ chế lưu và chia sẻ layer của image store.

### 3.2. `docker tag` không phải thao tác đổi tên theo kiểu “move”

Sau khi chạy `docker tag SOURCE TARGET`, tag `SOURCE` thông thường vẫn còn. Nếu muốn bỏ tên cũ, có thể dùng:

```bash
docker image rm demo/api:build
```

Lệnh trên bỏ tham chiếu tag cũ; khi image vẫn có tag khác trỏ tới, Docker không cần xóa toàn bộ nội dung đang được tham chiếu. Tuy nhiên, **không nên xóa image/tag trên môi trường dùng chung một cách tùy tiện**: container hoặc automation đang sử dụng tham chiếu đó có thể bị ảnh hưởng khi tạo mới.

Việc gắn lại một tag **đã tồn tại** có thể khiến tag cục bộ trỏ sang image ID khác. Vì vậy khi làm việc nhóm/CI, hãy kiểm tra image ID và chủ động tránh vô tình tái sử dụng tên phát hành.

### 3.3. Gắn tag không sửa platform của image

Nếu `demo/api:build` chứa image `linux/amd64`, gắn `docker tag ...:arm64` **không biến binary amd64 thành arm64**. Phần đuôi `:arm64` chỉ là chuỗi tag do bạn tự đặt, không có quyền lực thay đổi kiến trúc.

Muốn phát hành đúng nhiều nền tảng, phải build và cung cấp manifest tương ứng cho `linux/amd64`, `linux/arm64`, thường dùng Buildx với một index đa nền tảng. Lệnh `docker tag` một image cục bộ không tự tạo image index đa nền tảng từ các binary khác kiến trúc.

## 4. Quy trình chuẩn: build → tag → login → push → verify

```mermaid
sequenceDiagram
    participant D as Developer/CI
    participant L as Docker Engine image store
    participant R as Container Registry
    D->>L: docker build -t demo/tag-lab:build .
    L-->>D: Image ID
    D->>L: docker tag demo/tag-lab:build REGISTRY/REPO:VERSION
    L-->>D: Thêm tag đích cho cùng image
    D->>R: docker login REGISTRY
    R-->>D: Xác thực theo quyền được cấp
    D->>R: docker push REGISTRY/REPO:VERSION
    R-->>D: Manifest/tag/digest
    D->>R: buildx imagetools inspect REGISTRY/REPO:VERSION
    R-->>D: Thông tin manifest/platform đã lưu
```

Tách biệt các bước giúp chẩn đoán:

- **Build lỗi:** xem Dockerfile, build context, dependency và BuildKit.
- **Tag lỗi:** kiểm tra image nguồn tại local Engine và cú pháp tên đích.
- **Login lỗi:** kiểm tra registry host, tài khoản, token và đường truyền.
- **Push lỗi:** kiểm tra namespace, quyền push, kết nối/TLS và chính sách registry.
- **Verify lỗi:** kiểm tra tên/tag vừa push, digest và các manifest hiện có.

## 5. Thực hành tự chứa: tạo và gắn tag cho một image

Ví dụ dùng `alpine:3.20` và chỉ một Dockerfile, không tải dependency ứng dụng. Cần Docker CLI và Docker Engine hoạt động. Phần **build/tag/inspect** có thể làm cục bộ; bước **push** chỉ thực hiện khi bạn có registry thật và quyền hợp lệ.

### 5.1. Tạo Dockerfile

Tạo thư mục `tag-lab`, trong đó có một tệp `Dockerfile`:

```dockerfile
FROM alpine:3.20
WORKDIR /demo

# Chuẩn bị nội dung tại build time.
RUN printf 'Image da duoc dong goi va gan tag\n' > /demo/message.txt

# Khi run container, in nội dung rồi kết thúc.
CMD ["cat", "/demo/message.txt"]
```

Phần `RUN` đưa file vào layer image; phần `CMD` ghi cấu hình lệnh mặc định khi container khởi chạy. Tag của image không làm thay đổi nội dung này.

### 5.2. Build một lần, chạy kiểm thử một lần

Tại thư mục chứa Dockerfile:

```bash
docker build -t demo/tag-lab:build .
docker run --rm demo/tag-lab:build
docker image inspect demo/tag-lab:build \
  --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}'
```

Lệnh `docker run` dự kiến in:

```text
Image da duoc dong goi va gan tag
```

Lưu ý: image nền `alpine:3.20` là một tag có thể được cập nhật. Trong quy trình tái lập nghiêm ngặt, hãy ghim base theo digest đã được xác minh và lưu platform, không tự coi ví dụ lab là bản dựng bit-for-bit ổn định qua mọi thời điểm.

### 5.3. Gắn thêm tag đích ở local

Giả sử tài khoản Docker Hub của bạn là `yourdockerid`. **Phải thay `yourdockerid` bằng username/namespace thực mà bạn có quyền push**:

```bash
docker tag demo/tag-lab:build docker.io/yourdockerid/tag-lab:1.0.0

docker image ls demo/tag-lab
docker image ls docker.io/yourdockerid/tag-lab
```

Docker thường hiển thị các tag này cùng IMAGE ID. Để kiểm tra chính xác hai tham chiếu:

```bash
docker image inspect demo/tag-lab:build \
  --format '{{.Id}}'
docker image inspect docker.io/yourdockerid/tag-lab:1.0.0 \
  --format '{{.Id}}'
```

Nếu kết quả `.Id` giống nhau, hai tham chiếu cục bộ hiện trỏ tới cùng image config. Cho đến đây **không có image nào được đẩy lên Docker Hub bằng lệnh tag**.

### 5.4. Đăng nhập registry và push đúng tham chiếu

Với Docker Hub:

```bash
# Docker có thể sử dụng quy trình đăng nhập phù hợp với phiên bản CLI và tài khoản.
docker login

# Chỉ push một tag đích đã tạo.
docker push docker.io/yourdockerid/tag-lab:1.0.0
```

Trên Docker Hub, namespace/repository phải cho phép tài khoản đã xác thực ghi dữ liệu; một số quy trình cần tạo repository hoặc được cấp quyền trước. Docker có thể tái sử dụng các layer đã tồn tại trong registry và chỉ tải blob còn thiếu.

**Không chạy nguyên văn lệnh push với `yourdockerid`.** Đây là chỗ giữ chỗ cho namespace của người học; không có thông tin tài khoản hoặc quyền registry nào được giả định.

Trong môi trường tổ chức dùng registry riêng, thao tác tương tự:

```bash
docker tag demo/tag-lab:build registry.example.com/team/tag-lab:1.0.0
docker login registry.example.com
docker push registry.example.com/team/tag-lab:1.0.0
```

`registry.example.com` là hostname minh họa; phải thay bằng registry thật và đúng quyền của nhóm. Đăng nhập vào **host của registry**, không phải đường dẫn repository `registry.example.com/team/tag-lab`.

### 5.5. Xác minh image đã được phát hành

Sau khi push thành công với repository bạn có quyền:

```bash
docker buildx imagetools inspect docker.io/yourdockerid/tag-lab:1.0.0
```

`imagetools inspect` truy vấn manifest/index ở registry. Cần ghi nhận digest thực của artifact đã đẩy và platform được hỗ trợ. Tùy cách build/push, tag có thể trỏ tới manifest một platform hoặc image index chứa nhiều manifest.

Muốn kiểm tra khả năng người khác sử dụng, hãy pull trên **một Docker Engine độc lập** hoặc một môi trường kiểm thử có chủ đích:

```bash
docker pull docker.io/yourdockerid/tag-lab:1.0.0
docker run --rm docker.io/yourdockerid/tag-lab:1.0.0
```

Nếu chạy trên chính Engine vừa build, `docker run` có thể vẫn dùng image local và **không chứng minh** registry đang cung cấp đúng image. Một phép kiểm tra trên Engine độc lập hoặc pull theo digest đã ghi nhận đem lại bằng chứng tốt hơn.

### 5.6. Dọn tag thử nghiệm

Khi không cần hai tên ở local:

```bash
docker image rm demo/tag-lab:build
docker image ls docker.io/yourdockerid/tag-lab
```

Chỉ thực hiện sau khi chắc chắn không cần tag `demo/tag-lab:build` nữa. Lệnh xóa local tag không xóa image đã push trên Docker Hub/registry, và cũng không làm thay đổi tag trong registry.

## 6. Ghi rõ đích Docker Hub, GHCR hoặc registry có cổng

Chọn tên tag theo registry nơi bạn có quyền truy cập:

| Registry đích | Ví dụ tham chiếu đích | Lưu ý |
|---|---|---|
| Docker Hub | `docker.io/yourdockerid/api:1.0.0` | Có thể viết gọn `yourdockerid/api:1.0.0`; cần quyền trên namespace Docker Hub |
| GitHub Container Registry | `ghcr.io/yourorg/api:1.0.0` | Quyền push phụ thuộc package/repository và token/workflow |
| Registry riêng HTTPS | `registry.example.com/team/api:1.0.0` | Kiểm tra DNS, TLS trust và quyền push repository |
| Registry có cổng tùy chỉnh | `registry.example.com:5000/team/api:1.0.0` | Cổng nằm trong phần registry host |
| Registry kiểm thử local | `localhost:5000/team/api:dev` | `localhost` phải có ý nghĩa đúng đối với Docker Engine đang kết nối |

Các lệnh tương ứng về mặt cú pháp:

```bash
docker tag demo/api:build ghcr.io/yourorg/api:1.0.0
docker tag demo/api:build registry.example.com:5000/team/api:1.0.0
docker tag demo/api:build localhost:5000/team/api:dev
```

Việc tạo tag **không kiểm tra registry có tồn tại hoặc bạn có quyền truy cập**. Docker có thể chấp nhận một tag với hostname không thể phân giải; lỗi chỉ xuất hiện khi thực hiện thao tác mạng như push/pull.

Khi dùng registry tự lưu trữ, ưu tiên TLS/HTTPS có chứng chỉ tin cậy. Registry HTTP “insecure” chỉ phù hợp một số môi trường thử nghiệm được quản lý và yêu cầu cấu hình ở Docker daemon; **không nên vô hiệu hóa kiểm tra TLS trong production để vượt qua một lỗi push**.

## 7. Push một tag hay tất cả tag?

`docker push` thường thao tác với **tham chiếu đích được nêu**:

```bash
docker push docker.io/yourdockerid/api:1.0.0
```

Lệnh này không tự phát hành mọi tag như `:dev`, `:test`, `:stable` đang cùng trỏ tới image cục bộ. Nếu muốn đưa nhiều tag lên registry, hãy tạo từng tag và push theo quy trình đã kiểm soát:

```bash
docker tag demo/api:build docker.io/yourdockerid/api:1.0.0
docker tag demo/api:build docker.io/yourdockerid/api:release-abc1234

docker push docker.io/yourdockerid/api:1.0.0
docker push docker.io/yourdockerid/api:release-abc1234
```

`release-abc1234` chỉ là ví dụ tag gắn với commit; không xác minh đó thật sự là commit đã build. Trong CI, lấy SHA từ source đã kiểm tra và lưu cùng provenance.

Docker còn hỗ trợ cơ chế `docker image push --all-tags REPOSITORY` để push các tag local thuộc repository được chỉ định. Nhưng khi repository có nhiều tag thử nghiệm hoặc tag không được phép phát hành, **push tường minh từng tag** giúp tránh đưa nhầm image/tag lên registry.

### 7.1. Tag `latest` có thể gây nhầm lẫn

`docker tag demo/api:build yourdockerid/api` thường được hiểu là thêm tag `latest` do không chỉ định tag. Tuy nhiên:

- `latest` không bảo đảm được tạo gần đây nhất.
- `latest` có thể bị ghi đè bởi nhiều pipeline/máy phát triển.
- Triển khai chỉ dựa vào `:latest` khó khẳng định đã chạy phiên bản nào.
- Một container đang chạy không tự đổi image khi tag của registry được cập nhật.

Đối với phát hành, nên dùng tag có ý nghĩa (version/commit), lưu digest và triển khai theo cơ chế pin/rollout được kiểm soát. `latest` có thể hữu ích cho demo nhưng không thay thế chính sách versioning.

## 8. Phân biệt local tag, registry tag, image ID và digest

| Khái niệm | Ý nghĩa | Có bất biến không? |
|---|---|---|
| **Local image ID** | Thường là digest của image config hiện có trong image store local | Nội dung cấu hình được định danh theo hash, nhưng tham chiếu tag tới ID có thể đổi |
| **Local tag** | Tên mà Docker Engine gắn cho image trong kho cục bộ | Không; `docker tag` có thể gán lại |
| **Registry repository/tag** | Tên phiên bản do registry quản lý, trỏ tới manifest hoặc index | Thường có thể thay đổi, trừ khi registry áp dụng chính sách immutability |
| **Manifest digest** | Hash nội dung manifest của một image cụ thể | Là tham chiếu theo nội dung |
| **Image index digest** | Hash nội dung index/manifest list đa nền tảng | Là tham chiếu theo nội dung |
| **Filesystem layer digest** | Hash nội dung layer trong một định dạng/biểu diễn xác định | Khác image ID và tag |

Sau khi tag rồi push, các giá trị này có thể liên quan nhưng **không nên đồng nhất**. Ví dụ, một image `linux/amd64` được build local có image ID; manifest registry được tạo khi push có digest riêng. Với image đa nền tảng, tag registry có thể trỏ tới index digest chứa nhiều manifest con.

### 8.1. Cách kiểm tra từng cấp

```bash
# Cấp image local (phải có tag tại Engine đang chọn).
docker image inspect demo/tag-lab:build \
  --format 'ID={{.Id}} RepoTags={{json .RepoTags}}'

# Cấp registry (phải có repository/tag thực sự tồn tại và có quyền đọc).
docker buildx imagetools inspect docker.io/yourdockerid/tag-lab:1.0.0
```

`.RepoDigests` trong `docker image inspect` đôi khi hữu ích nhưng có thể rỗng, khác nhau theo thao tác pull/push và kiểu image store. **Không suy ra mọi chi tiết registry manifest chỉ từ một image ID local.**

### 8.2. Tại sao không dùng `docker tag` để tạo tên có digest mới?

Tag thường được đặt **trước khi push** bằng một tên như `repo:1.0.0`. Digest được xác định bởi **nội dung manifest/index thực xuất lên registry**, nên không phải là một chuỗi bạn tùy ý chọn như tên tag. Không nên viết `docker tag SOURCE repo@sha256:CHUOI_TU_CHON` để “đặt digest”.

Với deployment yêu cầu bất biến, quy trình thường là: push một tag đã kiểm soát → lấy và xác minh digest thực → lưu/truyền tham chiếu `repo@sha256:...` vào manifest triển khai.

## 9. Khi nào cần Buildx thay vì chỉ `docker tag`?

`docker tag` phù hợp khi **đã có một image cụ thể trong image store local** và chỉ cần thêm tên phù hợp registry. Nhưng có những tình huống đòi hỏi Buildx hoặc công cụ quản lý manifest:

### 9.1. Build và push nhiều kiến trúc trong một lần

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.0.0 \
  --push .
```

Lệnh trên (cần registry thật, quyền truy cập và builder hỗ trợ các platform) có thể tạo/push **image index đa nền tảng**. Nó không giống việc gắn tag `:arm64` cho một image amd64.

### 9.2. Đã có image trên registry, muốn tạo thêm một tag từ xa

Nếu muốn gắn tag mới cho **manifest/index đã có trên registry** mà không cần pull tất cả layer rồi push lại, có thể dùng những công cụ quản lý image từ xa phù hợp. Ví dụ, Buildx có lệnh `imagetools create`:

```bash
# Cú pháp minh họa: nguồn phải là tham chiếu registry thực, đã xác minh.
docker buildx imagetools create \
  --tag registry.example.com/team/api:stable \
  registry.example.com/team/api:1.0.0
```

Hành vi chính xác phụ thuộc registry, quyền, loại manifest/index và phiên bản Buildx; cần đọc lại digest, platform và provenance sau thao tác. Đây **không phải** một lệnh `docker tag` thông thường vì nó tương tác với registry và metadata từ xa.

### 9.3. Promote artifact giữa các môi trường

Một nguyên tắc CI/CD tốt là build artifact, kiểm thử, rồi **promote cùng artifact đã được duyệt** giữa staging/production thay vì tự rebuild source ở mỗi môi trường. Tag có thể giúp người vận hành dễ đọc, nhưng digest và provenance mới cho biết chính xác nội dung được phê duyệt.

Nếu registry có chế độ tag bất biến, workflow phải sử dụng tag mới thay vì cố ghi đè tag đã phát hành. Việc promotion qua các registry khác nhau có thể yêu cầu sao chép manifest/blobs và xác minh lại digest; `docker tag` local một mình không thực hiện việc sao chép xuyên registry.

## 10. Bảo mật thông tin đăng nhập và quyền push

Khi thao tác registry private hoặc public, cần bảo vệ quyền truy cập:

1. **Xác thực đúng registry host.** Với Docker Hub có thể dùng `docker login`; với registry riêng dùng `docker login REGISTRY_HOST`.
2. **Dùng quyền tối thiểu.** Tài khoản/token CI nên chỉ có quyền push những repository cần thiết, thời hạn/rotation phù hợp và chính sách audit.
3. **Tránh đưa mật khẩu vào CLI arguments.** Không dùng `docker login -p MAT_KHAU` vì có thể lộ qua lịch sử shell hoặc thông tin tiến trình.
4. **Trong automation, dùng secret store và `--password-stdin`.** Ví dụ dưới đây giả định biến môi trường đã được CI cấp an toàn:

```bash
printf '%s' "$REGISTRY_TOKEN" | docker login registry.example.com \
  --username "$REGISTRY_USER" --password-stdin
```

Không đưa token thực vào Dockerfile, `ARG`, image layer hoặc log. Tắt shell tracing khi xử lý secrets và dùng credential helper phù hợp để tránh lưu plaintext trong `config.json` khi môi trường hỗ trợ.

5. **Bảo đảm kết nối đáng tin cậy.** Kiểm tra DNS, chứng chỉ TLS và chính sách registry; không chỉnh daemon thành insecure registry chỉ để bypass vấn đề chứng chỉ trong production.
6. **Đánh giá image trước khi push.** Quét dependency, kiểm tra SBOM/provenance và chữ ký theo chính sách; không coi quyền push thành công là bằng chứng image an toàn.

`docker tag` thuần local thường không cần login. Quyền và kết nối chỉ trở thành vấn đề khi thao tác với registry như `push`/`pull` hoặc truy vấn manifest private.

## 11. Các lỗi phổ biến và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| `No such image` khi `docker tag` | IMAGE nguồn không có ở image store của Docker Engine hiện tại | `docker image ls`, `docker context show`; build/pull nguồn đúng |
| `docker push` báo `An image does not exist locally with the tag` | Chưa tạo local tag chính xác hoặc gõ sai repository/tag | `docker image ls`, chạy lại `docker tag SOURCE TARGET` |
| `denied: requested access to the resource is denied` | Không có quyền push namespace/repository hoặc tên đích sai | Kiểm tra tên registry, owner và quyền token/repository |
| `unauthorized` hoặc `no basic auth credentials` | Chưa login, token hết hạn hoặc daemon/credential store không dùng được thông tin hợp lệ | Đăng nhập đúng registry, xem credential helper và quyền |
| `repository name must be lowercase` | Repository chứa chữ hoa/sai cú pháp | Dùng tên repository theo quy tắc chữ thường |
| Push vô tình đến Docker Hub | Thiếu registry host trong tên đích | Dùng `registry.example.com/team/app:TAG` thay vì `team/app:TAG` |
| `latest` được push nhưng không thấy phiên bản dự kiến | Push thiếu tag, dùng nhầm default `latest` | Ghi đầy đủ `:VERSION` và kiểm tra tag đang tồn tại |
| `docker tag` chạy thành công nhưng registry không có image | Tag chỉ tạo tham chiếu local, không truyền qua mạng | Chạy `docker push` đúng tên đích, sau đó xác minh registry |
| Đã push nhưng `docker pull` báo manifest unknown | Sai tên/tag, push chưa thành công, registry khác hoặc tag đã bị sửa/xóa | `buildx imagetools inspect` với tham chiếu đầy đủ, kiểm tra repository |
| Push gặp TLS certificate error | Chứng chỉ không tin cậy/không khớp hostname hoặc proxy lỗi | Cấu hình CA/TLS đúng, không vô hiệu TLS tùy tiện |
| `http: server gave HTTP response to HTTPS client` | Registry HTTP nhưng Docker client/daemon kỳ vọng HTTPS | Dùng registry HTTPS; local test HTTP phải được cấu hình có kiểm soát |
| Push tag xong nhưng host khác chạy sai kiến trúc | Image chỉ có manifest cho platform khác | Kiểm tra `imagetools inspect`, dùng Buildx phát hành multi-platform |
| Tag mới bị từ chối do immutability | Registry cấm ghi đè tag đã tồn tại | Phát hành tag version mới, giữ digest đã kiểm duyệt |
| `docker image ls` trên máy khác không thấy tag | `docker tag` chỉ ảnh hưởng local Engine, không đồng bộ sang máy khác | Push/pull qua registry hoặc dùng phương thức phân phối image |
| Push chậm/lỗi do mạng | Blob lớn, kết nối proxy/registry không ổn định, quota hoặc giới hạn dịch vụ | Xem log/HTTP lỗi, dung lượng layer, quota, retries do quy trình quản lý |
| Local IMAGE ID và registry digest khác | Đây là hai loại digest đối tượng khác nhau | So sánh manifest/index, config và image store đúng cấp |

### 11.1. Bộ lệnh quan sát thường dùng

```bash
docker context show
docker image ls
docker image inspect demo/tag-lab:build \
  --format 'ID={{.Id}} RepoTags={{json .RepoTags}} OS={{.Os}} ARCH={{.Architecture}}'

# Tham chiếu dưới đây chỉ dùng được sau khi đã push thật.
docker buildx imagetools inspect docker.io/yourdockerid/tag-lab:1.0.0
```

Khi chẩn đoán push, ghi nguyên văn **hostname/repository/tag** (nhưng không ghi secret) và đối chiếu với repository mà tài khoản có quyền. Một lỗi “image không tồn tại” có thể do gõ sai tag local; một lỗi “denied” thường liên quan quyền hoặc tên đích, nên cần xử lý ở đúng lớp.

## 12. Quy tắc đặt tag phục vụ CI/CD và rollback

Một chiến lược có thể dùng:

| Tag | Mục đích | Cần lưu ý |
|---|---|---|
| `:1.4.2` | Phiên bản release dễ hiểu | Bảo vệ khỏi overwrite nếu chính sách yêu cầu |
| `:commit-a1b2c3d` | Liên kết với source revision | Tag chỉ đáng tin khi CI xác minh SHA nguồn và provenance |
| `:rc-1.4.2` | Release candidate | Không thay thế test/digest/approval |
| `:staging` | Con trỏ cho môi trường staging | Có thể dịch chuyển, không thích hợp làm định danh bất biến |
| `:stable` | Con trỏ tới bản được tổ chức duyệt | Cần phân quyền cập nhật, lưu lịch sử digest |
| `:latest` | Tag mặc định/thuận tiện cho demo | Không đảm bảo mới nhất hoặc tương thích production |

Quy trình phát hành gợi ý:

1. Build image một lần từ commit và dependency đã kiểm soát; chạy test.
2. Gắn tag version/commit cho **đúng repository đích**, kiểm tra image ID và platform.
3. Xác thực registry bằng credential có quyền tối thiểu rồi push **đúng tag dự định**.
4. Lấy digest thực đã xuất, kiểm tra manifest, image vulnerability/SBOM và provenance theo chính sách.
5. Deploy bằng digest hoặc tag bất biến được kiểm soát, lưu release record cho rollback.
6. Muốn thay tag ổn định, promote artifact đã duyệt thay vì build lại khác đầu vào.

Điểm trọng tâm là **tách tên dễ đọc khỏi danh tính nội dung**. Tag giải quyết câu hỏi “image này được công bố ở repository/tên nào?”, còn digest giúp trả lời “chính xác artifact nào đã được phát hành?”.

## 13. Câu hỏi tự kiểm tra

1. `docker tag demo/api:build registry.example.com/team/api:1.0.0` có tạo image mới hoặc tải image lên registry không?
2. Sau khi tạo tag đích, tại sao `docker image ls` thường hiển thị hai dòng nhưng cùng IMAGE ID?
3. Đối với `localhost:5000/team/api:dev`, phần nào là registry host/port, phần nào là repository và tag?
4. Nếu chỉ dùng `docker tag demo/api:build team/api:1.0.0` mà không ghi registry host, Docker thường hiểu đích là registry nào?
5. Tại sao `docker login` thành công chưa đủ để kết luận bạn có quyền `docker push` vào mọi repository?
6. `docker push repo:1.0.0` có tự push tag `repo:dev` đang cùng trỏ một image không?
7. `docker tag` có thể biến một image `linux/amd64` thành `linux/arm64` không? Nếu không, cần giải pháp nào?
8. Vì sao không nên triển khai production chỉ bằng `:latest` mà không lưu digest?
9. Tại sao `docker run repo:1.0.0` trên chính máy vừa build chưa chắc chứng minh image trong registry đã đúng?
10. Khi nhận lỗi `requested access to the resource is denied`, những thông tin nào cần kiểm tra trước?
11. Nếu một registry cấm overwrite tag đã phát hành, bạn nên sửa release process thế nào?
12. Sự khác nhau giữa image ID, manifest digest và image index digest là gì?

### Gợi ý đối chiếu

- **Câu 1–2:** `docker tag` chỉ thêm tên local cho cùng image nên IMAGE ID giữ nguyên; push là thao tác mạng riêng.
- **Câu 3–4:** `localhost:5000` là registry host/port, `team/api` là repository, `dev` là tag; thiếu registry host thường mặc định Docker Hub.
- **Câu 5–6:** Login xác thực danh tính, quyền push tùy repo/token; push một tag không tự phát hành mọi tag khác.
- **Câu 7–8:** Tag không đổi ISA; build và push image đa nền tảng với Buildx. Digest giúp cố định artifact được triển khai.
- **Câu 9–10:** Test trên Engine độc lập/pull theo digest kiểm tra registry tốt hơn; kiểm tra hostname, namespace, credentials và quyền repository.
- **Câu 11–12:** Dùng tag version mới khi immutable; image ID định danh config local, manifest/index digest định danh đối tượng registry khác nhau.

**Kết luận:** `docker tag` là bước **đặt thêm tên và đường dẫn phát hành** cho image đã có, không phải thao tác build hoặc push. Quy trình an toàn là xác định đúng registry/repository, gắn tag version có ý nghĩa, xác thực quyền, push tham chiếu chính xác, rồi kiểm chứng manifest/digest trước khi triển khai. Hiểu rõ ranh giới giữa local tag, registry tag và digest giúp tránh push sai namespace, nhầm kiến trúc và rollback nhầm phiên bản Docker image.
