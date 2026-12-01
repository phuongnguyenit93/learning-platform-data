# Xuất kết quả về kho image cục bộ, registry hoặc hệ thống tệp

## 1. Build thành công chưa chắc image đã có trong Docker Engine

Trong Docker Engine truyền thống, nhiều người quen với quy trình:

```bash
docker build -t demo/web:1 .
docker run --rm demo/web:1
```

Kết quả build thường được đưa vào **kho image của Docker Engine đang kết nối**, cho phép dùng ngay bằng `docker run`. Nhưng khi sử dụng **BuildKit** qua **Docker Buildx**, nhất là builder với driver `docker-container` hoặc builder từ xa, việc build thành công **không mặc nhiên đồng nghĩa** image đã được nạp vào image store của Docker Engine cục bộ.

Buildx hỗ trợ nhiều cách **export kết quả build**:

1. **Kho image cục bộ:** nạp một image vào Docker Engine để `docker images`, `docker inspect` và `docker run` sử dụng.
2. **Container registry:** đẩy image/manifest đến registry để CI/CD hoặc các host khác pull bằng tên, tag và digest.
3. **Hệ thống tệp:** xuất root filesystem thành thư mục/tar, hoặc đóng gói image thành tar theo định dạng Docker/OCI để lưu trữ, bàn giao, kiểm tra.

Đích xuất là một phần của quy trình phát hành; chọn sai đích có thể dẫn đến tình huống builder báo `DONE` nhưng `docker run` báo không tìm thấy image, hoặc chỉ có artifact tệp thay vì image có metadata khởi chạy.

```mermaid
flowchart TD
    A["Dockerfile + build context"] --> B["Buildx điều phối BuildKit builder"]
    B --> C["Build cache / kết quả nội bộ builder"]
    C --> D{"Chọn output exporter"}
    D -->|"--load / type=docker"| E["Docker image store cục bộ"]
    D -->|"--push / type=registry"| F["Container registry"]
    D -->|"type=local / type=tar"| G["Thư mục hoặc tar của root filesystem"]
    D -->|"type=oci / type=docker,dest"| H["Tệp archive của image"]
    E --> I["docker run, docker image inspect"]
    F --> J["docker pull, buildx imagetools inspect"]
    G --> K["Đọc/copy artifact như tệp thông thường"]
    H --> L["Lưu trữ, chuyển giao hoặc import phù hợp"]
```

**Tách biệt hai khái niệm:** *build cache* dùng để tái sử dụng các bước build; *output artifact* là kết quả được cung cấp cho Docker Engine, registry hoặc hệ thống tệp. `--cache-to` không thay thế `--push`, và một bản build nằm trong cache không tự trở thành image có thể chạy từ Docker Engine khác.

## 2. Vai trò BuildKit, Buildx, builder driver và image store

**BuildKit** là thành phần thực hiện việc giải quyết các bước build, quản lý cache, dữ liệu layer và exporter. **Buildx** là giao diện mở rộng của Docker CLI để chọn builder, platform và kiểu output.

Các lệnh khởi đầu:

```bash
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker context show
docker info
```

Thông tin cần kiểm tra:

| Khái niệm | Câu hỏi cần trả lời | Vì sao quan trọng? |
|---|---|---|
| **Docker context** | Docker CLI đang kết nối Docker Engine nào? | `docker image ls` có thể đang truy vấn một daemon khác với máy bạn nghĩ. |
| **Builder** | Buildx đang sử dụng builder nào? | Các builder có thể lưu cache riêng và hỗ trợ output khác nhau. |
| **Driver** | `docker`, `docker-container` hay driver từ xa? | Ảnh hưởng đến hành vi xuất mặc định và khả năng sử dụng exporter. |
| **Image store** | Engine sử dụng kiểu kho image nào? | Ảnh hưởng khả năng lưu manifest/index đa nền tảng. |
| **Platform** | Build cho `linux/amd64`, `linux/arm64` hay nhiều nền tảng? | Định dạng và đích xuất phải phù hợp với tập platform được tạo. |

### 2.1. Driver `docker`

Builder dùng driver `docker` được tích hợp với Docker Engine, nên quá trình build image thường tự đưa kết quả về image store của Engine đó. Nhiều lệnh `docker build` hoạt động theo kiểu này. Tuy nhiên, hỗ trợ exporter và multi-platform còn phụ thuộc phiên bản Docker Engine và kiểu image store; **không nên suy luận chỉ từ tên driver**.

### 2.2. Driver `docker-container`

Driver `docker-container` chạy BuildKit daemon trong một container riêng. Build cache thuộc môi trường builder; nếu không chọn exporter, kết quả có thể chỉ ở trong cache builder và **không thấy dưới `docker image ls`**. Buildx thường cảnh báo khi build với driver này mà không chỉ định output.

Ví dụ cách tạo builder có chủ đích cho lab (chỉ chạy khi cần, tránh đặt tên trùng builder đang có):

```bash
docker buildx create --name export-lab --driver docker-container --use
docker buildx inspect --bootstrap
docker buildx ls
```

Lệnh tạo builder làm thay đổi lựa chọn builder hiện tại của Buildx; hãy ghi lại lựa chọn trước khi đổi, đặc biệt trên máy dùng chung. Với các phiên bản hỗ trợ tùy chọn driver `default-load=true`, một builder `docker-container` có thể tự nạp kết quả theo cấu hình; do đó vẫn cần kiểm tra builder thực tế. Khi thực hành xong, có thể chọn lại builder cũ bằng `docker buildx use TEN_BUILDER_CU`.

### 2.3. Kho image của Engine khác kho cache của builder

Giả sử chạy:

```bash
docker buildx build -t demo/web:lab .
docker image ls demo/web
```

Nếu builder đang dùng là `docker-container` với cấu hình xuất mặc định không nạp image, dòng đầu có thể build thành công nhưng dòng sau không thấy tag. **Không nên kết luận build thất bại hoặc cache bị mất.** Cách giải quyết là xác định đích xuất mong muốn rồi chọn `--load`, `--push` hoặc `--output` phù hợp.

## 3. Ba nhóm đích xuất và cách chọn

| Mục tiêu | Cách gọi thường dùng | Kết quả | Kiểm chứng |
|---|---|---|---|
| Chạy thử image trên Docker Engine cục bộ | `docker buildx build --load -t demo/app:dev .` | Nạp image vào image store của Engine | `docker image inspect`, `docker run` |
| Phát hành image cho nhiều host | `docker buildx build --push -t registry.example.com/team/app:1 .` | Push image/index lên registry | `docker buildx imagetools inspect`, pull từ host khác |
| Lấy riêng file đã build | `--output type=local,dest=./out` | Thư mục chứa filesystem kết quả | Xem nội dung thư mục `out` |
| Xuất filesystem dưới dạng tar | `--output type=tar,dest=./rootfs.tar` | Tar của root filesystem, không phải docker image archive | `tar -tf rootfs.tar` |
| Bàn giao image kiểu Docker archive | `--output type=docker,dest=./image.tar` | Tar lưu image và metadata phù hợp với Docker loader | `docker load -i image.tar` (với artifact tương thích) |
| Bàn giao image kiểu OCI layout | `--output type=oci,dest=./image.oci.tar` | Tar của OCI image layout | Kiểm tra `oci-layout`, `index.json` và blobs |
| Xuất image với thông số chi tiết | `--output type=image,name=...,push=true` | Image exporter có lựa chọn push | Kiểm tra registry/image store theo cấu hình |

`--load` là cách viết thuận tiện tương ứng với output kiểu **`docker` nạp vào image store**, còn `--push` tương ứng với output kiểu **`registry`** (về cơ bản là image exporter với `push=true`). Hai flag không phải những chế độ “build khác nhau” về source; chúng chọn **nơi chuyển kết quả** sau khi builder hoàn tất.

**Chú ý:** Không phải mọi driver, kiểu image store hoặc tổ hợp exporter/platform đều hỗ trợ mọi ví dụ. Hãy kiểm tra `docker buildx inspect --bootstrap` và thông báo của Buildx đang chạy trước khi điều chỉnh builder hoặc chuyển sang xuất theo registry.

## 4. Thực hành thống nhất: một Dockerfile, nhiều đầu ra

Ví dụ này dùng một Dockerfile có **ba stage** để cùng một build graph tạo được cả image chạy HTTP và một artifact tệp nhỏ. Không cần source code hoặc dependency ngoài image nền. Docker Engine và Buildx cần hoạt động, và registry cần truy cập được để tải base image nếu chưa có trong cache.

Tạo thư mục `export-lab`:

```text
export-lab/
├── Dockerfile
└── .dockerignore
```

Nội dung `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1

# Stage 1: tạo nội dung bằng một bước RUN.
FROM alpine:3.20 AS prepare
RUN mkdir -p /out \
    && printf 'Hello from Buildx export\n' > /out/index.html

# Stage 2: stage chỉ có artifact, không mang toàn bộ hệ điều hành.
FROM scratch AS artifact
COPY --from=prepare /out/index.html /index.html

# Stage cuối: image chạy được, phục vụ file từ stage artifact.
FROM python:3.13-alpine AS runtime
WORKDIR /site
COPY --from=artifact /index.html /site/index.html
USER 10001:10001
EXPOSE 8080
CMD ["python", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/site"]
```

Nội dung `.dockerignore`:

```dockerignore
# Không gửi output của những lần build trước vào context.
exported/
*.tar
*.oci.tar
.git/
.env
**/.env
```

Tác dụng từng stage:

1. `prepare` sinh nội dung HTML tại thời điểm build. Kết quả file không thay đổi theo môi trường nếu base và toolchain được kiểm soát.
2. `artifact` dùng `FROM scratch`, sao chép riêng `index.html`. Khi export bằng `type=local` hoặc `type=tar`, filesystem đầu ra chỉ chứa artifact cần thiết, không có bộ công cụ của Alpine.
3. `runtime` dùng Python chạy HTTP server và sao chép cùng một file từ `artifact`. Đây là **stage mặc định** vì nó ở cuối Dockerfile.

Trong các ví dụ sau, chạy lệnh trong thư mục `export-lab` và thay đổi tên/dest phù hợp với môi trường. Tag base image ở đây dùng cho lab; một pipeline production nên pin base theo digest và kiểm soát platform, dependency, metadata.

## 5. Đích 1: nạp image vào Docker Engine cục bộ bằng `--load`

```bash
docker buildx build \
  --platform linux/amd64 \
  --load \
  -t demo/buildx-export:local \
  .
```

Lệnh trên thực hiện build stage cuối cùng (`runtime`), rồi **nạp image vào image store của Docker Engine được Buildx kết nối**. Nó thích hợp cho vòng phát triển: build → test bằng Docker CLI → sửa source/Dockerfile → build lại.

Kiểm chứng:

```bash
docker image ls demo/buildx-export
docker image inspect demo/buildx-export:local \
  --format 'ID={{.Id}} Cmd={{json .Config.Cmd}}'
docker run -d --rm --name buildx-export-web \
  -p 127.0.0.1:8080:8080 demo/buildx-export:local
curl http://127.0.0.1:8080/
docker stop buildx-export-web
```

Kết quả HTTP mong đợi:

```text
Hello from Buildx export
```

`-p 127.0.0.1:8080:8080` giới hạn cổng host vào loopback cho bài lab. Nếu dùng Windows PowerShell, có thể thử bằng `curl.exe` hoặc `Invoke-WebRequest`; các dấu `\` cuối dòng trong ví dụ là cú pháp nối dòng của POSIX shell, không phải PowerShell.

### 5.1. Điều gì xảy ra với build multi-platform?

```bash
docker buildx build --platform linux/amd64,linux/arm64 \
  --load -t demo/buildx-export:multi .
```

Lệnh này **có thể thất bại** trên Docker Engine sử dụng kiểu image store cổ điển không hỗ trợ nạp một manifest list/index đa nền tảng theo exporter đang dùng. Một số cấu hình Docker Engine với **containerd image store** hỗ trợ khả năng này.

Với môi trường chưa xác minh hỗ trợ multi-platform local load:

- Chọn **một platform** phù hợp host khi dùng `--load`.
- Dùng `--push` để đưa index cùng các manifest con lên registry có hỗ trợ multi-platform.
- Hoặc export theo định dạng phù hợp và nạp vào hệ thống có image store hỗ trợ.

Đừng cho rằng chỉ vì BuildKit có thể **build** nhiều platform thì Docker Engine cục bộ chắc chắn có thể **nạp và chạy** mọi biến thể.

### 5.2. Không nhầm Docker context khi nạp image

`docker image ls` và `docker run` truy vấn Engine của Docker context hiện tại. Nếu vừa chuyển `docker context use ...` hoặc builder có điểm kết nối riêng, image có thể nằm ở Engine khác. Kiểm tra `docker context show`, `docker buildx ls` và `docker image inspect` trên đúng endpoint trước khi tìm lỗi.

## 6. Đích 2: xuất image lên registry bằng `--push`

Registry là nơi phân phối image cho CI/CD, máy triển khai và các môi trường khác. Ví dụ cú pháp sau dùng **tên registry minh họa**, không phải lệnh có thể push thành công nếu chưa có registry và quyền truy cập phù hợp.

```bash
# Chỉ đăng nhập vào registry do bạn quản trị hoặc được cấp quyền.
docker login registry.example.com

docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/buildx-export:1 \
  --push \
  .
```

Builder cần có cách build các platform tương ứng (native node, cross-compilation hoặc cơ chế emulation đã cấu hình). Khi thành công, exporter tạo/push các blob, manifest và có thể cả image index theo định dạng được hỗ trợ. Một tag ở registry có thể trỏ đến index chứa nhiều kiến trúc.

Kiểm chứng từ registry:

```bash
docker buildx imagetools inspect registry.example.com/team/buildx-export:1
```

Sau khi đã phát hành một bản được phép truy cập, một host khác có thể pull đúng platform:

```bash
docker pull --platform linux/amd64 \
  registry.example.com/team/buildx-export:1
docker image inspect registry.example.com/team/buildx-export:1 \
  --format 'ID={{.Id}} Architecture={{.Architecture}}'
```

### 6.1. `--push` không bắt buộc nạp image vào local Docker Engine

Một build chỉ dùng `--push` có thể hoàn tất mà không để lại tag tương ứng ở image store của Docker Engine local. Điều này bình thường: **đích xuất đang là registry**. Muốn chạy thử local có thể pull lại từ registry (sau khi đã xác nhận nội dung) hoặc thực hiện một build riêng với `--load`.

Với image production, nên ghi nhận **digest thực** mà registry trả về, kết hợp provenance/SBOM và chính sách kiểm tra; không chỉ dựa vào tên tag có thể được cập nhật. Việc sử dụng một digest đã duyệt làm điểm tham chiếu giúp các môi trường triển khai cùng artifact thay vì build lại từ tag trôi nổi.

### 6.2. Cấu hình exporter chi tiết

Hai cách thể hiện cùng ý định push image:

```bash
docker buildx build \
  --output=type=registry \
  -t registry.example.com/team/buildx-export:1 \
  .

docker buildx build \
  --output=type=image,name=registry.example.com/team/buildx-export:1,push=true \
  .
```

`type=registry` là cách viết tiện lợi tương đương image exporter có `push=true` trong trường hợp thông thường. Khi cần thêm tuỳ chọn exporter và làm việc với hạ tầng riêng, dùng dạng `--output=type=image,...` có thể giúp cấu hình tường minh.

**Đừng push lên repository không thuộc quyền sử dụng của mình.** Bài này chỉ minh họa câu lệnh; không có registry thực hoặc credentials nào được cung cấp.

## 7. Đích 3: xuất root filesystem thành thư mục bằng `type=local`

Đây là lựa chọn khi mục tiêu là **tệp được tạo ra trong bản dựng**, không phải image để chạy trực tiếp.

```bash
docker buildx build \
  --target artifact \
  --output=type=local,dest=./exported \
  .
```

Vì stage `artifact` được xây từ `scratch` và chỉ có một file `/index.html`, kết quả thường là:

```text
exported/
└── index.html
```

Kiểm tra:

```bash
cat ./exported/index.html
```

Kết quả dự kiến là `Hello from Buildx export`. File được xuất **ra filesystem mà Buildx client/đích exporter có quyền ghi**, không biến thành một Docker image có thể dùng bằng `docker run demo/buildx-export:...`.

**Khác biệt quan trọng:** `type=local` xuất **filesystem đã hợp nhất của stage được chọn**, không chỉ riêng các file được tạo bởi lệnh `RUN` cuối cùng. Nếu dùng `--target runtime` với base image Python, thư mục export có thể chứa cả filesystem của image Python; đó thường không phải điều mong muốn khi chỉ cần artifact.

### 7.1. Bảo vệ thư mục đích

- Chọn thư mục đích không chứa dữ liệu quan trọng; exporter có thể ghi/ghi đè đường dẫn trùng tên.
- Đặt output **ngoài build context** hoặc thêm đường dẫn output vào `.dockerignore` để tránh bản dựng sau lại lấy output cũ làm đầu vào.
- Không xuất root filesystem của image chứa secrets hoặc dữ liệu độc quyền ra thư mục chia sẻ công khai.
- Nếu build multi-platform với local exporter, xác minh cách builder sắp xếp file theo platform; các output có thể nằm trong thư mục con platform để tránh trùng tên, tùy cấu hình exporter.

## 8. Xuất filesystem thành tar với `type=tar`

`type=tar` tạo **một tar archive của root filesystem**, phù hợp khi bàn giao file tree cho hệ thống khác:

```bash
docker buildx build \
  --target artifact \
  --output=type=tar,dest=./artifact-rootfs.tar \
  .

tar -tf ./artifact-rootfs.tar
```

Kết quả tar chứa `index.html` (cách hiển thị đường dẫn phụ thuộc công cụ tar). Đây **không phải** định dạng Docker image archive có metadata `CMD`, `ENTRYPOINT`, config và layers cho `docker load`.

Phân biệt:

- `type=local`: dữ liệu xuất thành **thư mục**.
- `type=tar`: dữ liệu xuất thành **tar của filesystem**.
- Cả hai không tự biến filesystem thành image mà Docker Engine hiểu đầy đủ.

Nếu mục tiêu là chuyển một image để chạy, dùng `type=docker` hoặc `type=oci` theo khả năng importer đích, chứ không dùng `type=tar` rồi kỳ vọng `docker load` nhận diện được image.

## 9. Xuất Docker image archive và OCI image layout

Đôi khi quy trình phải vận chuyển image qua hệ thống không nối trực tiếp registry, kiểm tra offline hoặc lưu artifact trong kho CI. Hai exporter cung cấp **định dạng image**, khác với rootfs tar.

### 9.1. Docker image archive: `type=docker,dest=...`

```bash
docker buildx build \
  --platform linux/amd64 \
  -t demo/buildx-export:archive \
  --output=type=docker,dest=./docker-image.tar \
  .

docker load -i ./docker-image.tar
docker image inspect demo/buildx-export:archive \
  --format 'ImageID={{.Id}}'
```

Ở đây, `dest` yêu cầu exporter **ghi image archive ra tệp** thay vì nạp trực tiếp qua `--load`. Sau khi dùng `docker load -i`, Docker Engine nhận image và có thể chạy theo cấu hình metadata nếu archive phù hợp.

Docker image archive không phải rootfs tar từ `type=tar`. Với hệ thống dùng image store cổ điển, tính năng nạp **multi-platform** qua Docker exporter có giới hạn; ví dụ này chọn một platform cho an toàn và dễ dự đoán.

### 9.2. OCI image layout: `type=oci,dest=...`

```bash
docker buildx build \
  --platform linux/amd64 \
  -t demo/buildx-export:oci \
  --output=type=oci,dest=./image.oci.tar \
  .

tar -tf ./image.oci.tar
```

Một OCI image layout archive thường chứa các thành phần như:

```text
oci-layout
index.json
blobs/sha256/...
```

Đây là bố cục OCI với manifest/index, config và content-addressed blobs. Không nên giả định `docker load` trên **mọi phiên bản Docker Engine/image store** đều hỗ trợ nạp trực tiếp OCI layout tar. Khi cần nhập hoặc chuyển đổi, dùng công cụ/importer hỗ trợ OCI phù hợp và kiểm chứng format/manifest của artifact.

### 9.3. So sánh bốn loại output hệ thống tệp

| Exporter | Nội dung đầu ra | Có metadata image để chạy? | Cách kiểm tra |
|---|---|---|---|
| `type=local` | File tree/root filesystem dưới thư mục đích | Không theo định dạng image | Liệt kê và đọc file trong thư mục |
| `type=tar` | Tar của root filesystem | Không theo định dạng image | `tar -tf`, giải nén có kiểm soát |
| `type=docker,dest=...` | Archive image theo định dạng Docker | Có | `docker load`, `docker image inspect` |
| `type=oci,dest=...` | OCI image layout trong tar | Có | Xem `oci-layout`/`index.json`, dùng OCI-aware importer |

## 10. Multi-platform: quyết định cách xuất trước khi build

Buildx có thể build nhiều platform trong một lệnh:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/buildx-export:multi \
  --push \
  .
```

Đây là tình huống điển hình để tạo **image index/manifest list** trên registry. Nhưng việc build cho nhiều platform không có nghĩa:

- Docker image store cục bộ nào cũng tải được mọi biến thể.
- Root filesystem exporter tự biết cách gộp các hệ điều hành/kiến trúc thành một cây file duy nhất có thể chạy.
- File tar OCI/Docker hay registry manifest sẽ giống nhau ở mọi cấu hình exporter.

Khi xuất file tree cho nhiều platform, hãy phân tách đích hoặc kiểm tra hành vi tạo thư mục con platform. Khi xuất image đa nền tảng, cần builder, base image và công cụ chạy phù hợp, đồng thời kiểm tra từng manifest con/kiến trúc trong registry hoặc OCI layout.

Với ứng dụng có binary biên dịch, ngay cả khi Dockerfile giống nhau, `linux/amd64` và `linux/arm64` có thể chứa binary khác. **Digest của index** và **digest manifest từng platform** là các đối tượng khác nhau; nếu pin image ở môi trường triển khai, phải hiểu đang pin cấp nào.

## 11. Cache export khác với export artifact

BuildKit có những tùy chọn riêng cho **cache**:

```bash
# Ví dụ cú pháp cache local, không tạo một image chạy được trong thư mục này.
docker buildx build \
  --cache-to=type=local,dest=./build-cache \
  -t demo/buildx-export:cache-test \
  --load \
  .

# Dùng lại cache local ở lần build tiếp theo.
docker buildx build \
  --cache-from=type=local,src=./build-cache \
  -t demo/buildx-export:cache-test2 \
  --load \
  .
```

`--cache-to=type=local,dest=...` lưu dữ liệu **cache build** cho lần sau, khác với `--output=type=local,dest=...` xuất filesystem kết quả. Hai thư mục có cấu trúc và mục tiêu hoàn toàn khác nhau.

Tương tự, cache có thể xuất lên registry trong CI khi builder hỗ trợ:

```bash
docker buildx build \
  --cache-to=type=registry,ref=registry.example.com/team/build-cache:main,mode=max \
  --cache-from=type=registry,ref=registry.example.com/team/build-cache:main \
  -t registry.example.com/team/buildx-export:1 \
  --push \
  .
```

Ở đây **ref cache** phục vụ việc tái sử dụng bước build; **ref image** là artifact sẽ triển khai. Đừng dùng cùng một ref cho cache và image phát hành nếu không có cơ chế quản lý rõ ràng, vì chúng có định dạng/vòng đời riêng.

Cache có thể chứa metadata và nội dung build cần được bảo vệ. Secret mount của BuildKit được thiết kế để không đưa nội dung secret vào layer mặc định, nhưng nếu lệnh `RUN` chủ động ghi secret vào filesystem, log hoặc artifact, việc export cache/image có thể làm lộ dữ liệu. Kiểm soát quyền truy cập cache registry cũng quan trọng như quyền truy cập kho image.

## 12. Kiểm tra đầu ra và truy vết build

Quy trình CI/CD nên xác minh **đúng đích xuất** chứ không chỉ kiểm tra process `docker buildx build` trả exit code 0.

| Sau kiểu export | Bằng chứng nên thu thập | Không nên suy luận |
|---|---|---|
| `--load` | `docker image inspect`, chạy smoke test bằng `docker run` | Không mặc định image đã push tới registry |
| `--push` | Registry manifest/index, digest xuất bản, pull test theo platform | Không mặc định image đã nạp vào daemon local |
| `type=local` | Tên file, nội dung, hash/checksum artifact | Không coi thư mục này là image archive |
| `type=tar` | Danh sách file/tar checksum | Không dùng `docker load` nếu đây chỉ là rootfs tar |
| `type=docker` | Kiểm tra archive, `docker load` vào môi trường thích hợp | Không giả định multi-platform luôn được hỗ trợ |
| `type=oci` | OCI layout/index, manifest và digest, importer tương thích | Không mặc định importer Docker nào cũng đọc được |
| `--cache-to` | Cache tồn tại và `--cache-from` dùng lại được | Không coi cache ref là image deploy |

### 12.1. Ghi metadata build

Buildx có thể xuất metadata về kết quả qua `--metadata-file`:

```bash
docker buildx build \
  --platform linux/amd64 \
  --metadata-file ./build-metadata.json \
  --load -t demo/buildx-export:metadata .
```

Tùy phiên bản Buildx, exporter và cấu hình, JSON metadata có thể chứa digest hoặc thông tin bổ sung. Cần **đọc các trường thực sự tồn tại**, không tự giả định digest này luôn là digest manifest ở registry khi chỉ xuất local.

Nếu quy trình yêu cầu kiểm chứng chuỗi cung ứng, hãy kết hợp source commit, Dockerfile/build args, base image digest, platform, builder version, SBOM, provenance/attestations và digest của artifact đã phát hành. Việc bật attestations hoặc thay đổi cấu hình export có thể ảnh hưởng image index/digest ở registry; điều đó cần được ghi nhận khi so sánh build.

### 12.2. Hướng dẫn kiểm chứng file export

Với artifact có thể phân phối, nên tính checksum trên **tệp xuất thực tế** thay vì tính từ log:

```bash
sha256sum ./artifact-rootfs.tar
sha256sum ./docker-image.tar
sha256sum ./image.oci.tar
```

Lệnh `sha256sum` thuộc môi trường POSIX phổ biến; trên PowerShell có thể dùng `Get-FileHash`. Hash file archive sẽ phụ thuộc chính byte archive được tạo, bao gồm metadata/format và cách export; hash giống nhau có ý nghĩa so sánh **archive**, không tự chứng minh binary bên trong đáp ứng yêu cầu bảo mật.

## 13. Lỗi phổ biến và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra/giải quyết |
|---|---|---|
| Build báo thành công nhưng `docker image ls` không thấy image | Builder `docker-container` không có output nạp vào Engine | Kiểm tra `docker buildx ls`; build với `--load` hoặc pull image đã push |
| Buildx cảnh báo không chỉ định output | Builder không tự load, kết quả nằm trong build cache | Chọn `--load`, `--push` hoặc `--output` đúng mục đích |
| `--load` multi-platform thất bại | Image store/exporter không hỗ trợ nhập multi-platform | Dùng single platform local, containerd image store hỗ trợ hoặc push index lên registry |
| `--push` báo unauthorized/denied | Chưa login, sai repository, token không có quyền | Kiểm tra registry hostname, `docker login` và permission |
| `--push` thất bại vì platform | Builder không build được target, thiếu runtime/emulation hoặc base image không có platform | `docker buildx inspect --bootstrap`; kiểm tra `imagetools inspect`, builder node |
| `--output=type=local` làm xuất hiện rất nhiều file | Stage xuất có cả filesystem base image | Tạo stage `FROM scratch AS artifact` và export bằng `--target artifact` |
| Output directory gây cache/context phình to | Thư mục output nằm trong build context và bị `COPY . .` kéo vào | Đưa dest ra ngoài context hoặc thêm vào `.dockerignore` |
| `docker load -i rootfs.tar` thất bại | `type=tar` là filesystem tar, không có metadata Docker image | Dùng `type=docker,dest=...` để tạo Docker archive |
| `docker load` không nhận OCI archive | Importer/image store không hỗ trợ định dạng này | Dùng công cụ OCI-aware hoặc exporter Docker khi phù hợp |
| Pull tag được nhưng architecture sai | Đang dùng manifest/platform khác với đích build | Kiểm tra index và `--platform`, pin digest phù hợp |
| `docker run` không tìm thấy image sau `--push` | Push không tự load vào Engine cục bộ | `docker pull` từ registry hoặc build riêng với `--load` |
| Dùng `--cache-to` nhưng không có image để chạy | Cache export không phải output artifact | Thêm output exporter phù hợp và kiểm chứng qua image store/registry |
| `docker images` hiển thị tag cũ | CLI đang dùng daemon/context khác hoặc không ghi đè tag tại đó | Kiểm tra `docker context show`, builder, `image inspect`, digest |
| Khác digest dù cùng Dockerfile | Platform, base image, metadata, compression, attestation hoặc dữ liệu động khác | So sánh input, output format, layer/config và provenance |

### 13.1. Bộ lệnh chẩn đoán ưu tiên

```bash
docker context show
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker image ls
docker system df -v
```

Nếu vấn đề thuộc registry, tiếp tục bằng `docker buildx imagetools inspect REF`; nếu thuộc tệp export, kiểm tra loại file và cấu trúc nội dung; nếu thuộc Docker Engine local, kiểm tra `docker image inspect` và chạy container thử trên đúng daemon.

## 14. Lựa chọn exporter trong quy trình DevOps

Một quy trình thực tế có thể dùng các exporter khác nhau qua từng giai đoạn:

```mermaid
flowchart LR
    A["Developer build"] --> B["--load"]
    B --> C["Smoke test bằng docker run"]
    C --> D["CI build đa nền tảng"]
    D --> E["--push vào registry"]
    D --> F["type=local: artifact/coverage"]
    E --> G["Deploy bằng digest đã kiểm tra"]
    F --> H["Lưu artifact CI"]
```

- **Phát triển local:** ưu tiên `--load` để chạy thử image; cố định một platform phù hợp máy.
- **Pipeline phát hành:** dùng `--push` với registry có phân quyền, kiểm tra manifest/digest, ký/attest theo chính sách và triển khai bằng digest.
- **Build tạo static artifact:** dùng `--target artifact --output=type=local,dest=...` hoặc `type=tar` để lấy file, tránh đóng gói cả runtime image khi không cần.
- **Bàn giao offline:** chọn `type=docker` hoặc `type=oci` theo importer và chính sách lưu trữ; kiểm chứng checksum/tính tương thích.
- **Tối ưu tốc độ:** cấu hình cache riêng, không lẫn cache output với image/artifact output.

Với Docker Compose, `docker compose build` và `docker compose up` thường hướng tới việc build image để chạy các service ở Docker Engine liên quan; điều này khác workflow xuất artifact `type=local` hoặc image index đa nền tảng tới registry qua Buildx. Khi xây pipeline có nhiều đích xuất, nên chạy các lệnh `docker buildx build` riêng và nêu rõ exporter thay vì suy luận Compose sẽ lưu kết quả theo ý định của CI.

## 15. Câu hỏi tự kiểm tra

1. Tại sao `docker buildx build -t demo/app:1 .` có thể báo thành công nhưng `docker image ls` không thấy tag?
2. `--load` và `--push` khác nhau ở nơi lưu kết quả và cách kiểm chứng thế nào?
3. Khi nào `--target artifact --output=type=local,dest=./out` hợp lý hơn xuất một image Docker?
4. Vì sao `type=tar` không tương đương `type=docker,dest=image.tar`?
5. Trong một OCI image layout có những file/đường dẫn nền tảng nào? Vì sao `docker load` không phải lúc nào cũng nhập được?
6. Khi build đa nền tảng, điều kiện nào khiến `--load` gặp giới hạn? Cách phân phối phù hợp thay thế là gì?
7. `--cache-to=type=local,dest=...` khác `--output=type=local,dest=...` ở điểm nào?
8. Vì sao một image được push lên registry nhưng không xuất hiện trong image store local có thể là hành vi đúng?
9. Khi cần đo tính tái lập, digest của image config, layer và manifest/index có nhất thiết giống nhau không?
10. Vì sao nên đưa thư mục output Buildx ra ngoài build context hoặc thêm vào `.dockerignore`?
11. Bản build chỉ xuất `type=local` root filesystem của stage `runtime` có thể mang theo những tệp không mong đợi nào?
12. Trước khi triển khai image từ registry, cần kiểm chứng thông tin nào ngoài việc lệnh `--push` đã trả exit code 0?

### Gợi ý đối chiếu

- **Câu 1–2:** Driver/exporter quyết định nơi xuất; `--load` đưa vào image store của Docker Engine, `--push` đưa lên registry.
- **Câu 3–5:** `local`/`tar` là root filesystem; `docker`/`oci` có metadata image. Tính tương thích importer phải được kiểm tra.
- **Câu 6–8:** Local classic store có giới hạn đa nền tảng; registry là đích phổ biến cho image index. Cache export khác output image.
- **Câu 9–10:** Config, filesystem layers và manifest/index là những đối tượng khác nhau; output trong context có thể ảnh hưởng cache và bloat.
- **Câu 11–12:** Export rootfs của runtime stage có thể mang theo cả base filesystem; phát hành cần xác minh digest, platform, quyền registry và provenance.

**Nguyên tắc kết luận:** BuildKit quyết định cách xây kết quả, còn **exporter quyết định kết quả được gửi đi đâu và ở định dạng gì**. Chọn đúng `--load`, `--push`, `type=local`, `type=tar`, `type=docker` hoặc `type=oci`, rồi kiểm chứng tại chính đích xuất đó, sẽ giúp bản dựng Docker trở thành artifact có thể chạy thử, phân phối và truy vết rõ ràng trong quy trình triển khai.
