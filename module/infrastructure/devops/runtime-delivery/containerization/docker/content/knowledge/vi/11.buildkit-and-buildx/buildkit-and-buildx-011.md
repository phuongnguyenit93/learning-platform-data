# Phân biệt dữ liệu cache với đầu ra thực sự của bản dựng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích **BuildKit** dùng cache để tăng tốc build nhưng chỉ **exporter** mới đưa kết quả đến nơi tiêu thụ như Docker Engine, registry hoặc thư mục artifact.
- Phân biệt cache kết quả bước build, **cache mount**, cache ngoài được import/export và **OCI/Docker image** đã được xuất bản.
- Giải thích sự khác biệt thường gặp giữa Buildx builder dùng driver `docker` và driver `docker-container`: build xong nhưng `docker image ls` có thể vẫn không thấy image.
- Chọn đúng `--load`, `--push` hoặc `--output` để đưa kết quả tới Docker Engine local, registry, OCI archive hoặc thư mục trên host.
- Sử dụng `--cache-from`, `--cache-to`, `docker buildx du` và lệnh kiểm tra image để quan sát đúng từng kho dữ liệu.
- Tự làm một lab chứng minh build không xuất image, build có `--load` và export một artifact, đồng thời không nhầm dữ liệu cache với sản phẩm triển khai.
- Chẩn đoán lỗi cache, builder, quyền registry, platform và vòng đời image trong CI/CD.

## 1. Vấn đề: build báo thành công nhưng không thấy image

Hãy xét một tình huống:

~~~bash
docker buildx build --builder my-builder -t web:1.0 .
docker image ls web
~~~

Builder trả kết quả build thành công nhưng lệnh thứ hai không có image `web:1.0`. Người học thường nghĩ build thất bại hoặc cache đang bị lỗi. Tuy nhiên, nếu `my-builder` dùng **driver `docker-container`** và không chọn đầu ra, kết quả build có thể **chỉ nằm ở cache của builder**. Docker Engine mà `docker image ls` truy vấn không tự nhận image.

Ngược lại, với builder mặc định dùng driver `docker`, `docker build` hoặc `docker buildx build` thông thường có thể tự đưa kết quả vào image store của Docker Engine. Khác biệt nằm ở **builder driver và lựa chọn exporter**, chứ không phải image tag có đúng hay không.

Ba câu hỏi phải hỏi riêng:

1. **Có build thành công không?** Builder có tính xong đồ thị thao tác, tạo snapshot/cache record cần thiết không?
2. **Artifact đã được xuất ra đâu?** Image store local, registry, tar/OCI archive, thư mục host hay không có output?
3. **Có dùng được artifact tại nơi triển khai không?** `docker run` local, node production, registry consumer hoặc pipeline release đã nhìn thấy đúng image/digest chưa?

Trong bài này, **“cache” là dữ liệu builder có thể tái sử dụng**; **“đầu ra bản dựng” là sản phẩm đã được xuất qua exporter đến nơi yêu cầu**. Hai loại dữ liệu có thể chia sẻ layer blob bên dưới, nhưng không đồng nhất về mục đích, metadata, vị trí hay vòng đời.

## 2. BuildKit, Buildx, builder driver và exporter: mỗi thành phần làm gì?

**BuildKit** là bộ máy thực thi build. Với Dockerfile, frontend chuyển mô tả thành đồ thị thao tác mà BuildKit có thể giải quyết. Builder tìm kết quả có thể tái sử dụng từ cache, thực hiện những bước cần thiết và tạo kết quả filesystem/config tương ứng.

**Buildx** là giao diện Docker CLI để tạo/chọn builder, chạy BuildKit, cấu hình platform, cache import/export và nơi xuất kết quả. Một bản dựng có thể có nhiều stage; đầu ra được quyết định bởi stage mục tiêu và exporter, không chỉ bởi tag.

~~~mermaid
flowchart LR
    A["Dockerfile + build context"] --> B["Buildx CLI / Dockerfile frontend"]
    B --> C["BuildKit builder / solver"]
    K1["Cache nội bộ<br/>snapshots, records, content"] <--> C
    K2["Cache ngoài<br/>registry/local/gha..."] <--> C
    C --> E{"Exporter được chọn?"}
    E -->|"--load / docker exporter"| D["Image store Docker Engine"]
    E -->|"--push / registry exporter"| R["OCI Registry"]
    E -->|"--output type=local / tar"| F["Thư mục hoặc file artifact"]
    E -->|"Không xuất image với driver phù hợp"| K1
~~~

**Lưu ý sơ đồ:** BuildKit có thể thực hiện các thao tác cache và export trong những bước liên quan, không phải tất cả đối tượng phải được copy vật lý từ một kho duy nhất. Sơ đồ mô tả **đích logic**, giúp tránh nhầm “cache đã có layer” với “image đã hiện diện trong daemon/registry”.

### Các khái niệm thường bị lẫn

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Builder instance** | Môi trường Buildx dùng để giải quyết bản dựng. | Builder tên `bk-output-lab`, driver `docker-container`. |
| **BuildKit cache record** | Kết quả có thể tái sử dụng cho một thao tác khi đầu vào tương đương. | Cache hit cho `RUN npm ci`. |
| **Cache mount** | Thư mục mutable dùng trong một bước `RUN` để tái sử dụng dữ liệu công cụ. | `RUN --mount=type=cache,target=/root/.npm`. |
| **External cache** | Dữ liệu cache được lưu ở backend để builder khác import. | `--cache-to type=registry,...`. |
| **Image result** | Filesystem layers và config có thể xuất thành image/manifest theo cách phù hợp. | Kết quả stage cuối của Dockerfile. |
| **Docker Engine image store** | Kho image mà `docker image ls` và `docker run` trên daemon đó sử dụng. | Image local `web:1.0` sau `--load`. |
| **Registry image** | Manifest/index, image config và các blobs được registry phục vụ qua tag/digest. | `registry.example.org/team/web:1.0` sau `--push`. |
| **Artifact exporter** | Cách lấy filesystem/tar/OCI archive ra đích khác. | `--output type=local,dest=./out`. |

**Một tag** như `web:1.0` là tên dự kiến cho image result. **Chỉ gắn `-t` không luôn đồng nghĩa image đã được nạp hoặc push**.

## 3. Cache của BuildKit chứa gì và không chứa gì?

Builder có thể lưu snapshot hệ thống tệp, metadata và thông tin cần thiết để nhận diện kết quả những thao tác đã thực hiện. Dữ liệu nội bộ có thể giúp build lại nhanh mà không lặp việc tải package hoặc biên dịch.

Ví dụ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /work
COPY deps.txt ./deps.txt
RUN tr '[:lower:]' '[:upper:]' < deps.txt > deps-result.txt
COPY app.txt ./app.txt
RUN cat deps-result.txt app.txt > result.txt
CMD ["cat", "/work/result.txt"]
~~~

Nếu chỉ sửa `app.txt`, builder thường vẫn có thể dùng cache cho phần xử lý `deps.txt`; các bước phụ thuộc vào source mới sẽ cần cập nhật. **Đó là hiệu quả cache**, không quyết định image có được xuất hay không.

Một phép phân biệt dễ nhớ:

- **Cache hit**: “Tôi đã tính bước này với các đầu vào tương đương và có thể tái sử dụng kết quả.”
- **Export image**: “Tôi đã đóng gói kết quả cần triển khai rồi ghi tới image store/registry theo lựa chọn đầu ra.”
- **Push image**: “Registry nhận và lưu manifest/config/layers cần thiết cho tham chiếu được đẩy.”
- **Load image**: “Docker Engine đích đã nhận kết quả vào local image store để `docker image ls/run` truy cập.”

### Cache không phải bản lưu image có thể gọi tên và chạy ngay

Dù các snapshot của BuildKit có đủ dữ liệu cho một số bước, **không nên giả định** rằng một tag image local hay một manifest registry tự tồn tại. Người dùng chỉ nên kiểm tra tính sẵn có của kết quả ở **đích xuất thực sự**. Cache có thể bị garbage collection, xóa riêng hoặc không nằm trên builder mà lệnh Docker khác đang dùng.

Ngược lại, một image đã nạp vào Docker Engine có thể tiếp tục tồn tại khi BuildKit cache record bị dọn. Image store và build cache có các cơ chế tham chiếu/lifecycle riêng.

## 4. Ba loại cache khác nhau: cache bước, cache mount, external cache

### 4.1. Cache kết quả các bước

Khi build lặp lại cùng Dockerfile/context:

~~~bash
docker buildx build --progress=plain -t demo:1.0 .
~~~

Nếu builder và các đầu vào cache phù hợp, log BuildKit có thể hiện `CACHED` cho các bước đã có kết quả. Đây là cache nội bộ theo đồ thị build. Nó không đồng nghĩa cache sẽ tồn tại mãi hoặc được dùng trên một CI runner khác.

### 4.2. Cache mount được dùng trong RUN

~~~dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=cache,target=/root/.npm \
    npm ci --cache /root/.npm --prefer-offline
COPY src/ ./src/
CMD ["node", "src/server.js"]
~~~

Cache mount cho phép npm dùng lại các gói đã tải ngay cả khi lệnh install cần thực thi lại. Đây là **dữ liệu mutable của builder**, không phải thư mục mặc nhiên được ghi vào filesystem của image runtime.

Đặc biệt, cache mount không phải volume Docker gắn vào container sau khi chạy, cũng không phải thư mục `/root/.npm` chắc chắn có sẵn trong image cuối. Muốn kiểm tra, phải biết mount tồn tại ở **bước RUN khi build**, không phải ở tiến trình container.

### 4.3. External cache để dùng giữa các builder

Buildx có thể import/export cache qua backend phù hợp:

~~~bash
# MẪU MINH HỌA: thay registry, quyền và tên image thật trước khi sử dụng
docker buildx build \
  --cache-from type=registry,ref=registry.example.org/team/demo:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/demo:buildcache,mode=max \
  --tag registry.example.org/team/demo:1.0 \
  --push \
  .
~~~

Ở đây:

- `--cache-from` **nhập dữ liệu để tăng khả năng tái sử dụng bước build**.
- `--cache-to` **xuất cache** ra registry reference riêng.
- `--tag ...:1.0 --push` **xuất image sản phẩm** ra registry.
- Hai repository/tag cache và image **có mục đích khác nhau**, dù chúng có thể chia sẻ layer blobs và cùng dùng registry làm hệ thống lưu trữ.

**Quan trọng:** Một cache reference không mặc nhiên là một image phát hành hợp lệ để chạy hoặc triển khai. Không cấu hình Kubernetes/Compose dùng `:buildcache` như image ứng dụng chỉ vì registry hiển thị một manifest ở tham chiếu đó.

## 5. Builder driver quyết định output mặc định như thế nào?

Buildx hỗ trợ nhiều driver, trong đó hai driver phổ biến:

| Driver | Nơi BuildKit chạy | Hành vi output thường gặp |
| --- | --- | --- |
| `docker` | BuildKit gắn với Docker Engine được lựa chọn. | Kết quả build theo luồng Docker thông thường **được nạp vào image store local**. |
| `docker-container` | BuildKit chạy trong một container do Docker quản lý. | Nếu không cấu hình output, **build có thể chỉ giữ kết quả trong cache**; dùng `--load`/`--push`/`--output` hoặc cấu hình mặc định thích hợp. |
| `remote` | BuildKit daemon ở endpoint từ xa. | Phụ thuộc exporter và cấu hình builder; không mặc định local Docker Engine đã có image. |
| `kubernetes` | Builder chạy qua hạ tầng Kubernetes hỗ trợ. | Cần chỉ rõ output và điều kiện truy cập registry/daemon phù hợp. |

Trong các phiên bản Buildx hỗ trợ, builder `docker-container` có thể được tạo với option `default-load=true` để thay đổi cách nạp mặc định. Vì vậy câu “docker-container **luôn luôn** chỉ có cache” là sai khi bỏ qua cấu hình và phiên bản.

Quan sát thực tế:

~~~bash
docker buildx ls
docker buildx inspect
~~~

`docker buildx ls` cho biết danh sách builder, driver, trạng thái và platform được hỗ trợ ở mức tương ứng. `docker buildx inspect` cho thông tin builder hiện tại; với tên cụ thể có thể chạy `docker buildx inspect TEN_BUILDER --bootstrap` để bootstrap và kiểm tra daemon. Builder được chọn không nhất thiết là builder mặc định mà `docker build` trên một Engine khác đang sử dụng.

### Cần phân biệt chọn Docker context với chọn Buildx builder

- **Docker context** quyết định Docker Engine/API mà nhiều lệnh CLI thao tác.
- **Buildx builder** quyết định **BuildKit instance** nào xử lý bản dựng.
- **Exporter** quyết định **đầu ra xuất tới đâu**.

Nếu bạn đang chạy Buildx với builder remote/container, đừng suy luận rằng `docker image ls` trên context đang chọn đã có image. Hãy xác định cả **builder** lẫn **đích output** rồi mới kiểm tra.

## 6. `--load`: nạp image vào Docker Engine

Với `docker buildx build`, `--load` là shorthand cho **Docker image exporter**, thường dùng để nạp kết quả single-platform vào image store Docker Engine mà Docker CLI/Buildx đang làm việc.

~~~bash
docker buildx build \
  --builder my-builder \
  --platform linux/amd64 \
  --tag web:1.0 \
  --load \
  .
~~~

Sau build, trên **đúng Docker Engine nhận output**:

~~~bash
docker image ls web
docker image inspect web:1.0
docker run --rm web:1.0
~~~

`web:1.0` và `my-builder` là placeholder. Lệnh `docker run` chỉ thành công nếu image có command/entrypoint chạy được cho platform/runtime đó.

**Giới hạn đa nền tảng:** Docker exporter và khả năng nạp nhiều platform phụ thuộc image store/Engine và phiên bản. Với classic image store, một lần `--load` thường chỉ hỗ trợ **một platform**; để phát hành multi-platform image index, `--push` tới registry hỗ trợ là phương án phổ biến. Docker Engine có containerd image store có thể hỗ trợ nhiều platform ở mức khác, nhưng không nên khẳng định mọi môi trường đều làm giống nhau.

### Tại sao `--load` không tự làm image “đã deploy”?

Nạp vào local image store chỉ giúp **daemon đó** nhìn thấy image. Nó không tự tạo container, không cập nhật container đang chạy và không đưa image tới các node khác. Cần một bước `docker run`, Compose recreate hoặc cơ chế triển khai tương ứng.

## 7. `--push`: xuất image đến registry, không nạp local

~~~bash
# MẪU: yêu cầu tên registry thật, quyền push và image phù hợp
docker buildx build \
  --builder my-builder \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/web:1.0 \
  --push \
  .
~~~

Với builder có đủ platform/worker/giả lập phù hợp, Buildx có thể xuất các biến thể image và **image index/manifest list** đến registry. Khi thành công, người dùng trên hệ thống khác có thể pull qua repository/tag hoặc digest được cấp quyền.

**`--push` không mặc định nạp image đã push vào `docker image ls` trên laptop.** Muốn kiểm tra kết quả đã push, dùng công cụ dành cho registry:

~~~bash
docker buildx imagetools inspect registry.example.org/team/web:1.0
~~~

Đây là mẫu với registry giả định; nếu chưa push, không có gì để inspect ở địa chỉ đó. Để xác nhận payload, cần kiểm tra digest, platform manifests và chính sách ký/quét phù hợp. Không dùng duy nhất `docker image ls` để chứng minh một image đã được publish thành công.

### Hai kiểm tra tương ứng hai địa điểm

| Bạn muốn xác minh | Nơi kiểm tra | Lệnh điển hình |
| --- | --- | --- |
| Image đã nạp local? | Docker Engine image store. | `docker image ls`, `docker image inspect IMAGE`. |
| Image đã push lên registry? | Registry. | `docker buildx imagetools inspect REPO:TAG`, API/registry UI đáng tin cậy. |
| Image đã được container sử dụng? | Docker daemon triển khai. | `docker container inspect CONTAINER` và kiểm tra runtime. |
| Build có cache không? | Builder cache store. | `docker buildx du`, log `--progress=plain`. |

## 8. `--output`: đầu ra còn có thể là filesystem, tar hoặc OCI archive

Buildx có các exporter khác ngoài nạp image và push registry.

| Chọn output | Nội dung/đích | Tình huống |
| --- | --- | --- |
| `--output type=local,dest=./out` | Xuất **filesystem của stage cuối/target** ra thư mục trên client. | Lấy file HTML, binary, tài liệu build từ stage artifact. |
| `--output type=tar,dest=./out.tar` | Xuất filesystem dưới dạng tar. | Giao artifact filesystem cho công cụ khác. |
| `--output type=oci,dest=./image.oci.tar` | Xuất **OCI image layout** dưới dạng archive theo backend hỗ trợ. | Bàn giao image dạng chuẩn OCI cho quy trình offline/phân tích. |
| `--output type=docker,dest=./image.docker.tar` | Xuất Docker image archive khi hỗ trợ. | Lưu image theo định dạng Docker để nạp vào môi trường thích hợp. |
| `--load` | Nạp Docker image vào image store. | Chạy local ngay sau build. |
| `--push` | Đẩy image/manifest tới registry. | CI phát hành, multi-platform deployment. |

**Filesystem tar không giống image tar/OCI archive.** Một archive từ `type=tar` là filesystem được export; nó **không mặc nhiên có image config, history và manifest để `docker load`**. Nếu muốn bàn giao image, chọn đúng image exporter.

### Ví dụ xuất artifact bằng Buildx

Dockerfile có thể có một target chỉ chứa file cần lấy:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY message.txt .
RUN tr '[:lower:]' '[:upper:]' < message.txt > message.upper.txt

FROM scratch AS artifact
COPY --from=build /work/message.upper.txt /message.upper.txt
~~~

Chỉ xuất stage `artifact`:

~~~bash
docker buildx build \
  --builder my-builder \
  --target artifact \
  --output type=local,dest=./artifacts \
  .
~~~

Kết quả dự kiến là `./artifacts/message.upper.txt` trên máy chạy CLI/build client. Bạn **không có thêm một image local mang tên ứng dụng** chỉ vì đã xuất file này. Với builder remote, việc exporter local ghi file ở phía client là một điểm khác với bind mount khi chạy container trên daemon từ xa.

### Tránh xuất thừa toàn bộ filesystem

Nếu dùng `--output type=local` ngay trên stage dựa vào `alpine` hoặc `node`, exporter có thể ghi cả filesystem của stage ra thư mục đầu ra. Hãy tạo stage `FROM scratch AS artifact` chứa đúng những file cần chuyển ra, như ví dụ trên.

## 9. Cache ngoài không phải image phát hành

Trong pipeline Buildx:

~~~bash
docker buildx build \
  --cache-to type=registry,ref=registry.example.org/team/web:cache,mode=max \
  --cache-from type=registry,ref=registry.example.org/team/web:cache \
  --tag registry.example.org/team/web:1.0 \
  --push \
  .
~~~

Lệnh này (khi đã thay placeholder và cấp quyền) thực hiện **hai nhóm hành động khác nhau**:

1. Export cache theo ref `web:cache` để những bản dựng sau dùng lại kết quả trung gian.
2. Export image phát hành theo ref `web:1.0` để runtime hoặc người dùng có thể pull.

Đừng đổi cấu hình triển khai từ `web:1.0` sang `web:cache`. Cache có thể chứa records và metadata có ích cho builder nhưng **không phải hợp đồng image runtime của ứng dụng**.

### Các chế độ cache cần biết

- `mode=min`: xuất cache giới hạn vào các layer/kết quả cần thiết của image kết quả.
- `mode=max`: có thể xuất dữ liệu cache của nhiều bước/trung gian hơn, thường hữu ích cho build nhiều stage hoặc pipeline chạy lại, nhưng tăng dung lượng và phạm vi dữ liệu lưu.
- Backend `inline` có thể gắn metadata cache vào image được xuất; việc chọn backend và phạm vi dữ liệu phụ thuộc driver, frontend, phiên bản và cách xuất image.
- Backend `local`/`registry`/`gha` và các backend khác có điều kiện và giới hạn riêng; không mặc định cái nào cũng hoạt động với mọi builder.

**Lưu ý bảo mật:** Cache trung gian có thể chứa dữ liệu mà image runtime cuối không chứa. Không copy credential vào stage trước rồi xem multi-stage là đủ an toàn; dữ liệu cache có thể tồn tại trên builder hoặc được xuất tới registry nếu chính sách cho phép.

## 10. Thí nghiệm: build xong chỉ có cache, chưa có image local

Bài thực hành sử dụng một builder riêng mang tên `bk-output-lab` để so sánh ba trạng thái: **chỉ cache**, **image đã load** và **file artifact đã export**.

**Điều kiện:** Docker Engine chạy Linux containers, Docker CLI có plugin Buildx, có quyền tạo builder `docker-container`, tải image `alpine:3.21` và còn đủ dung lượng cho build. Chỉ chạy trên Docker Engine lab được phép, không dùng production. Lệnh nhiều dòng sử dụng Bash/Zsh; trên PowerShell có thể viết một dòng hoặc đổi ký hiệu nối dòng.

### Bước 1 — Chuẩn bị build context

Trong một thư mục mới `cache-output-lab/`, tạo:

~~~text
cache-output-lab/
├── Dockerfile
├── message.txt
└── .dockerignore
~~~

Nội dung `message.txt`:

~~~text
hello from BuildKit cache vs output
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
exported/
*.log
~~~

Thư mục `exported/` sẽ được tạo ở bước xuất file sau này; đưa nó vào ignore giúp tránh kéo output vừa tạo trở lại context của bản dựng kế tiếp.

Nội dung `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21 AS build
WORKDIR /work
COPY message.txt ./message.txt
RUN tr '[:lower:]' '[:upper:]' < message.txt > message.upper.txt

FROM scratch AS artifact
COPY --from=build /work/message.upper.txt /message.upper.txt

FROM alpine:3.21 AS runtime
COPY --from=artifact /message.upper.txt /message.upper.txt
CMD ["cat", "/message.upper.txt"]
~~~

Thiết kế này có hai mục tiêu:

- Stage cuối `runtime` có lệnh `CMD` để chạy trong Docker container.
- Stage `artifact` dựa trên `scratch` chỉ chứa một file, phù hợp xuất filesystem bằng `type=local`.

### Bước 2 — Kiểm tra builder và image trùng tên trước khi tạo

~~~bash
docker context show
docker buildx ls
docker image ls cache-vs-output-lab
~~~

Nếu đã có builder tên `bk-output-lab` hoặc image `cache-vs-output-lab:1.0` từ công việc khác, hãy **chọn tên khác cho toàn bộ lab**. Không xóa builder/image hiện có khi chưa biết chủ sở hữu. Khi thực hành, chạy các bước tiếp theo từ thư mục `cache-output-lab/` để dấu `.` là context chính xác.

### Bước 3 — Tạo builder độc lập dùng driver docker-container

~~~bash
docker buildx create --name bk-output-lab --driver docker-container --bootstrap
docker buildx inspect bk-output-lab --bootstrap
~~~

Lệnh tạo builder có thể khởi chạy container BuildKit riêng trong Docker Engine đích. **Không dùng `--use` trong lab**, nên các lệnh sẽ chọn builder bằng `--builder bk-output-lab` rõ ràng và không cần thay builder mặc định của các công việc khác.

### Bước 4 — Build nhưng không yêu cầu exporter

~~~bash
docker buildx build \
  --builder bk-output-lab \
  --progress=plain \
  --tag cache-vs-output-lab:1.0 \
  .
~~~

Trên cấu hình `docker-container` thông thường **không bật default-load**, Buildx có thể cảnh báo tương tự:

~~~text
No output specified with docker-container driver.
Build result will only remain in the build cache.
~~~

Đây là **thông báo minh họa**, không phải chuỗi cố định giữa các phiên bản. Build vẫn có thể thành công; nhưng **chưa có image được export tới local image store**.

Kiểm tra:

~~~bash
docker image ls cache-vs-output-lab
docker image inspect cache-vs-output-lab:1.0
~~~

Nếu trước lab image chưa tồn tại và builder không cấu hình default-load, `docker image ls` thường không hiển thị image, còn `docker image inspect` báo không tìm thấy. **Đây là kết quả dự kiến của thí nghiệm**, không cần “sửa” bằng cách xóa cache.

Đồng thời thử:

~~~bash
docker buildx du --builder bk-output-lab
~~~

`docker buildx du` liệt kê cache usage của builder được chỉ định khi backend hỗ trợ. Nó có thể ghi nhận dữ liệu dùng để tái sử dụng bước build, nhưng **không chứng minh image đã load**.

### Bước 5 — Build lại cùng source và nạp image với --load

~~~bash
docker buildx build \
  --builder bk-output-lab \
  --progress=plain \
  --tag cache-vs-output-lab:1.0 \
  --load \
  .
~~~

Vì các bước trước đã được tính và cache còn hợp lệ, output BuildKit có thể hiển thị nhiều `CACHED`. **Dù cache hit**, builder vẫn cần thực hiện thao tác **export/load** kết quả tới image store.

Kiểm tra image và chạy container:

~~~bash
docker image ls cache-vs-output-lab
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' cache-vs-output-lab:1.0
docker run --rm cache-vs-output-lab:1.0
~~~

Output chạy container kỳ vọng:

~~~text
HELLO FROM BUILDKIT CACHE VS OUTPUT
~~~

**Kết luận thực nghiệm:** Image xuất hiện sau `--load`, không phải vì lần build này “ít dùng cache hơn”. Cache là quá trình tính/toàn vẹn nội bộ; exporter mới đưa kết quả đến Docker Engine.

### Bước 6 — Xuất riêng file artifact

~~~bash
docker buildx build \
  --builder bk-output-lab \
  --target artifact \
  --output type=local,dest=./exported \
  --progress=plain \
  .
~~~

Sau build, mở file `exported/message.upper.txt` bằng trình soạn thảo hoặc đọc bằng công cụ ở máy local. File này chứa chuỗi uppercase như trên. **Không cần thêm image tag** cho thao tác xuất file.

Thí nghiệm này chứng minh exporter `type=local` tạo **artifact filesystem**, khác `--load` tạo **Docker image trong image store**. Vì `exported/` được ignore, nó cũng không làm context thay đổi ngoài ý muốn ở các lần build sau.

### Bước 7 — Dọn đúng tài nguyên bài lab

~~~bash
# Chỉ gỡ image do lab tạo, khi không còn container tham chiếu
docker image rm cache-vs-output-lab:1.0

# Xem builder trước khi xóa; chỉ xóa builder do bạn đã tạo trong bước 3
docker buildx ls
docker buildx rm bk-output-lab
~~~

Thư mục `cache-output-lab/`, gồm `exported/`, nằm trên máy học và **không tự bị xóa** khi xóa image/builder; giữ hoặc xóa thủ công theo nhu cầu. Build cache có thể được giải phóng khi xóa builder tùy driver/state/options; **đừng dựa vào một tác động dọn dẹp không được kiểm chứng**.

Không chạy `docker system prune -a` hoặc `docker buildx prune -a` trên builder dùng chung chỉ để xóa dữ liệu của bài này. Nếu bước `docker image rm` báo image được container sử dụng, hãy dừng lại và xác minh container nào đang tham chiếu; không thêm `-f` theo phản xạ.

## 11. Nếu muốn xuất cả image archive thay vì load hoặc push

Một pipeline đôi khi không cho builder push trực tiếp, nhưng cần bàn giao image offline tới một bước khác. Với Buildx exporter và backend hỗ trợ:

~~~bash
# Mẫu xuất Docker image archive, cần Dockerfile/context thật
docker buildx build \
  --output type=docker,dest=./web-image.tar \
  --tag web:1.0 \
  .
~~~

Một môi trường tiếp nhận có thể dùng cơ chế `docker image load` với định dạng Docker archive tương thích:

~~~bash
docker image load -i ./web-image.tar
docker image ls web
~~~

Nếu mục tiêu là chuẩn **OCI image layout**:

~~~bash
docker buildx build --output type=oci,dest=./web-image.oci.tar .
~~~

**Đừng nhầm:** `type=oci` xuất archive OCI layout, còn `type=tar` xuất **root filesystem** dưới dạng tar. Việc mở archive OCI bằng công cụ nào phụ thuộc khả năng tương thích và chính sách của bên nhận. Không mặc định `docker image load` hỗ trợ mọi cách đóng gói OCI tar của mọi phiên bản mà không kiểm thử.

Để tránh rò rỉ artifact vào build context, nên ghi file xuất ra một thư mục riêng ngoài context hoặc khai báo ignore rõ ràng trước khi build lại.

## 12. Multi-platform: cache nhiều platform khác output image index

Một build đa kiến trúc:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/web:1.0 \
  --push \
  .
~~~

Builder cần khả năng build từng platform: native workers tương ứng, cross-compile hoặc giả lập khi phù hợp. Nếu thành công, registry có thể chứa một **image index** trỏ tới các manifest theo platform.

**Điều không nên suy diễn:**

- Cache có dữ liệu `linux/arm64` không chứng minh registry đã có biến thể ARM64.
- Kết quả build một platform với `--load` không chứng minh đã load cả image index đa nền tảng.
- Tag cùng tên ở local image store và registry không bảo đảm cùng digest hoặc platform.
- Lệnh `docker image inspect` local chỉ nói về image được daemon đó lưu/hiển thị; muốn xác minh registry index, dùng `docker buildx imagetools inspect`.

Để kiểm tra sau push:

~~~bash
docker buildx imagetools inspect registry.example.org/team/web:1.0
~~~

Kết quả cần xem là danh sách manifest/platform và digest được registry công bố. **Tính deploy được** còn cần kiểm thử thực thi trên các host đích, bởi manifest đúng kiến trúc không bảo đảm binary và thư viện chạy đúng.

## 13. Tại sao cache hit không bảo đảm bản dựng tái lập?

Cache giúp reuse bước có input mà builder coi tương đương. Nó **không phải cam kết** cùng source luôn tạo cùng output ở mọi thời điểm hoặc mọi builder.

Ví dụ:

~~~dockerfile
FROM alpine:3.21
RUN apk add --no-cache ca-certificates
~~~

Nếu build lặp lại và bước `RUN` cache hit, builder có thể không hỏi lại package repository. Nhưng khi cache bị mất hoặc base image được cập nhật, phiên bản package được cài có thể thay đổi tùy chính sách repository và thời điểm. Vì vậy:

- Tag base image có thể đổi nội dung; muốn pin chính xác dùng digest được xác minh.
- Package manager nên dùng lockfile/pinning hoặc nguồn phù hợp với yêu cầu tái lập.
- Build arguments, platform, toolchain, thời gian, mạng và dữ liệu bên ngoài có thể ảnh hưởng artifact.
- “Build hot với cache” và “build cold không cache” đều cần được kiểm tra theo mục tiêu chất lượng.

**Không dùng `--no-cache` như phép thử duy nhất để kết luận image an toàn hơn.** Nó vô hiệu cache bước, không tự xác thực nguồn, quét CVE, cập nhật base image hay sửa code.

## 14. Bảo mật và ranh giới tin cậy của external cache

Cache của các stage trung gian có thể chứa:

- Source code nội bộ mà image runtime không chứa.
- Dependency đã tải, compiler output và file tạm.
- Dữ liệu không mong muốn nếu Dockerfile đã `COPY` thông tin nhạy cảm rồi xóa ở bước sau.
- Metadata cache có liên quan cách build hoặc môi trường runner.

Ví dụ phản diện:

~~~dockerfile
# KHÔNG LÀM: dữ liệu bí mật có thể lưu trong layer/cache
FROM alpine:3.21
COPY token.txt /tmp/token.txt
RUN echo "using token" && rm /tmp/token.txt
~~~

Xóa ở `RUN` sau không làm dữ liệu biến mất khỏi layer đã được tạo bởi `COPY`. Nếu dùng `--cache-to mode=max`, phạm vi dữ liệu trung gian được export còn cần được đánh giá kỹ.

### Dùng secret mount đúng cách

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21
RUN --mount=type=secret,id=registry_token \
    test -s /run/secrets/registry_token
~~~

Secret được BuildKit cấp tạm thời cho bước `RUN` nếu đã khai báo lúc build. Cách này tránh việc copy file secret vào filesystem layer, nhưng vẫn cần bảo đảm script không cố ý ghi secret ra log, cache mount hoặc artifact.

**Đừng nhầm secret mount với cache mount:** secret dành cho dữ liệu nhạy cảm cần giới hạn truy cập; cache mount dành cho dữ liệu có thể tái sử dụng. Không dùng đường dẫn cache công khai làm chỗ lưu credentials.

### Cache từ nhánh không tin cậy

Trong CI/CD:

1. Tách quyền **push image phát hành** và quyền **ghi cache**.
2. Không để pull request không tin cậy ghi đè cache được job phát hành đặc quyền sử dụng mà không có biện pháp xác minh.
3. Đặt quy tắc chọn cache ref/namespace theo nhánh và môi trường.
4. Kiểm soát credential của registry, runner và Docker/BuildKit daemon.
5. Áp dụng quét image, SBOM, provenance/chữ ký theo yêu cầu chuỗi cung ứng; **cache hit không thay thế các bước này**.

## 15. Quan sát và quản trị cache đúng nơi

Để xem builder:

~~~bash
docker buildx ls
docker buildx inspect
~~~

Để xem cache của builder đã chọn:

~~~bash
docker buildx du

# Với builder được đặt tên rõ ràng
docker buildx du --builder bk-output-lab
~~~

Để xem thống kê storage của Docker Engine:

~~~bash
docker system df
docker system df --verbose
~~~

Hai nhóm lệnh **không phải một thước đo giống nhau**. BuildKit cache có thể nằm trong container/volume/backend của một builder riêng; image local nằm trong image store của daemon. Cách hạch toán dung lượng và chia sẻ layer còn tùy driver, image store và cấu hình hệ thống.

### Dọn cache là một hành động khác với xóa image

| Thao tác | Đối tượng chính | Có nên dùng để “xóa một image” không? |
| --- | --- | --- |
| `docker image rm IMAGE` | Tham chiếu image trong Docker Engine. | **Có**, nếu đúng image và không còn container phụ thuộc. |
| `docker buildx prune` | Cache của builder đang chọn theo filter/options. | **Không**; nó nhắm cache chứ không nhắm riêng image tag. |
| `docker buildx rm BUILDER` | Builder instance và có thể cả state liên quan theo driver/options. | **Không**; đây là thao tác quản lý builder. |
| `docker system prune` | Nhiều loại tài nguyên Docker không còn dùng theo điều kiện. | **Không** nếu chỉ muốn gỡ một image cụ thể. |
| `docker container rm CONTAINER` | Container đã tạo. | Chỉ khi chủ đích xóa container, không phải image/cache. |

Khi dùng CI builder dùng chung, cần hạn mức/retention và theo dõi tác động của garbage collection. Đừng dùng prune diện rộng trong lúc pipeline khác đang build hoặc cần cache cho release.

## 16. Bảng xử lý sự cố thường gặp

| Triệu chứng | Khả năng cần kiểm tra | Kiểm tra / xử lý |
| --- | --- | --- |
| Buildx báo success nhưng `docker image ls` không thấy image. | Builder `docker-container`/remote không có output mặc định. | `docker buildx ls`, xem output, dùng `--load` hoặc `--push` theo đích cần. |
| Đã dùng `-t web:1.0` vẫn không thấy local. | Tag không tự kích hoạt image exporter. | Xác định driver và exporter, kiểm tra có `--load`/`--push` không. |
| Đã `--push` nhưng laptop không có image. | Image được đẩy tới registry chứ không mặc nhiên load local. | `docker buildx imagetools inspect` ở registry; pull/load local nếu cần. |
| `--load` thất bại khi chọn nhiều platform. | Docker exporter/image store có giới hạn multi-platform. | Thử một platform hoặc dùng `--push`; xem tính năng Engine/image store. |
| Cache hit nhưng runtime image vẫn không có trên registry. | Cache import/export thành công nhưng chưa xuất image. | Phân biệt `--cache-to` và `--push`, kiểm tra image ref/manifest riêng. |
| `--cache-from` được dùng nhưng build vẫn chậm. | Cache sai ref, builder/driver khác, quyền registry, input thay đổi. | `--progress=plain`, xác minh cache ref, platform và log import. |
| `docker buildx du` cho số liệu nhưng `docker system df` không tương ứng. | Cache thuộc backend/builder khác image store. | Kiểm tra driver, builder và thống kê theo từng hệ thống lưu trữ. |
| `type=local` xuất quá nhiều file hệ thống. | Exporter xuất toàn bộ filesystem của stage đích. | Tạo stage `FROM scratch AS artifact` chỉ chứa file cần xuất. |
| Có file `out.tar` nhưng `docker load` báo sai định dạng. | Dùng `type=tar` filesystem thay cho image archive. | Chọn `type=docker` hoặc OCI exporter phù hợp và kiểm tra công cụ nhận. |
| Registry từ chối `--push` hoặc `--cache-to`. | Chưa login, token sai scope, registry không hỗ trợ dạng cache, thiếu quota. | Kiểm tra quyền push từng ref, backend cache, TLS, proxy, quota. |
| Build thành công nhưng `docker run` báo `No such image`. | Image không nằm trong store của daemon đang dùng hoặc sai tên/tag. | Kiểm tra context, builder, `--load`, `docker image ls` và tên thực tế. |
| Image đã nạp nhưng container cũ vẫn chạy bản trước. | Build không tự recreate container. | So sánh image ID với `docker container inspect`; recreate theo quy trình. |
| Platform trong registry đúng mà chạy bị lỗi. | Binary/dependency/runtime không tương thích, thiếu test. | Kiểm tra manifest và chạy smoke/integration test trên host đích. |
| Dọn cache xong vẫn còn image/tag. | Cache và image store khác vòng đời. | `docker image ls`; dùng `docker image rm` khi đúng yêu cầu. |
| Xóa image rồi `buildx du` vẫn có dữ liệu. | Cache record của builder còn tồn tại. | Quản lý builder cache riêng theo chính sách; không cần xóa nếu vẫn hữu ích. |

### Quy trình điều tra từ “build xong nhưng không chạy được”

1. **Đúng Docker Engine và builder chưa?** Xem `docker context show`, `docker buildx ls`, `docker buildx inspect`.
2. **Đã thực sự build thành công?** Xem log `--progress=plain` và mã thoát Buildx.
3. **Đã chọn output nào?** Không output, `--load`, `--push`, `--output type=local` hay archive?
4. **Kiểm tra đúng đích xuất.** Local image store dùng `docker image inspect`; registry dùng `imagetools inspect`; file artifact kiểm tra file trên client.
5. **Kiểm tra platform và image identity.** Tag/digest, CPU architecture, image index, runtime dependency.
6. **Kiểm tra container thật.** Chỉ khi image đã có ở daemon triển khai, dùng `docker run`/Compose và quan sát log/health để xác nhận ứng dụng chạy.

Không coi “bước BuildKit `CACHED`” là bằng chứng deployment thành công.

## 17. Trường hợp CI/CD: cache riêng, image release riêng

Giả sử pipeline build một ứng dụng trên runner mới mỗi commit. Nhóm muốn tăng tốc bằng registry cache nhưng phải đảm bảo artifact release có thể được kéo về máy production.

Một mẫu lệnh khi **đã có registry thật, credentials, builder phù hợp**:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --cache-from type=registry,ref=registry.example.org/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/api:buildcache,mode=max \
  --tag registry.example.org/team/api:1.4.2 \
  --push \
  .
~~~

Pipeline nên kiểm tra hai đầu ra **riêng biệt**:

| Nhóm kiểm tra | Dữ liệu cần ghi nhận | Mục đích |
| --- | --- | --- |
| **Cache** | Cache backend/ref, trạng thái import/export, tỷ lệ cache hit, thời gian build. | Tăng tốc những lần build tiếp theo. |
| **Image phát hành** | Repository/tag, digest, platform manifests, SBOM/provenance/chữ ký theo chính sách. | Khả năng triển khai, kiểm toán và rollback. |
| **Runtime** | Image digest thật mà container/node đã dùng, trạng thái và kiểm tra sức khỏe. | Xác nhận ứng dụng vận hành đúng. |

Ví dụ sau push:

~~~bash
docker buildx imagetools inspect registry.example.org/team/api:1.4.2
~~~

Nếu bước cache export lỗi nhưng image push thành công theo cách pipeline xử lý, có thể **artifact phát hành vẫn hợp lệ**; hiệu năng build lần sau bị ảnh hưởng. Nếu cache export thành công nhưng image push thất bại, **không thể tuyên bố đã phát hành** chỉ vì `:buildcache` còn có dữ liệu. Trong CI nên kiểm soát trạng thái lỗi từng bước và yêu cầu release job xác minh image digest ở registry.

### Kết hợp Compose/triển khai

Một file Compose dùng:

~~~yaml
services:
  api:
    image: registry.example.org/team/api:1.4.2
    restart: unless-stopped
~~~

Đây là ví dụ; registry phải tồn tại, image đã được push và host có quyền pull. `docker compose pull` đọc **image phát hành**, không đọc cache ref của BuildKit. Nếu cần tái lập chính xác, có thể pin image bằng digest đã được xác minh và quy trình kiểm tra nguồn của tổ chức.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Lệnh `docker buildx build --builder bk-output-lab -t app:1.0 .` chạy thành công trên builder `docker-container` không bật `default-load`. Vì sao `docker image ls app` có thể rỗng?

*Gợi ý:* Không chọn output exporter; kết quả còn nằm trong cache của builder. Dùng `--load` để nạp local hoặc `--push` để đẩy registry.

**Câu 2.** `--cache-to type=registry,ref=...:cache` có tương đương `--push` image `...:1.0` không?

*Gợi ý:* Không. Chúng xuất hai loại sản phẩm phục vụ hai mục đích khác nhau. Cache ref không tự trở thành image release.

**Câu 3.** Sau `--load`, image xuất hiện local. Có thể kết luận các node production đã có image đó không?

*Gợi ý:* Không. Image chỉ ở image store của Docker Engine được nạp; các node khác cần pull/import/triển khai theo quy trình.

**Câu 4.** Cache của `RUN --mount=type=cache,target=/root/.npm` có tự nằm trong image runtime không?

*Gợi ý:* Không. Nó là vùng dữ liệu mutable dùng ở bước build, không tự thành lớp filesystem của image.

**Câu 5.** Exporter `type=tar` và `type=docker` khác nhau thế nào?

*Gợi ý:* `type=tar` xuất filesystem; `type=docker` xuất định dạng Docker image archive phù hợp cho công cụ image.

**Câu 6.** Bạn có image index trong registry cho AMD64/ARM64. `docker image inspect` trên laptop chỉ thể hiện một platform; có mâu thuẫn không?

*Gợi ý:* Không nhất thiết. Local image store và registry index có phạm vi dữ liệu khác nhau. Dùng `imagetools inspect` để kiểm tra registry.

**Câu 7.** Cache hit toàn bộ nhưng image artifact không được ghi ra đâu. Build đã deploy chưa?

*Gợi ý:* Chưa. Cache hit chỉ nói builder tái sử dụng kết quả; vẫn cần exporter và bước triển khai/kiểm tra runtime.

**Câu 8.** Vì sao không nên để CI của pull request không tin cậy ghi cache ref mà release job tin dùng?

*Gợi ý:* Ranh giới tin cậy, quyền ghi và nội dung cache trung gian có thể bị ảnh hưởng. Cần tách quyền và kiểm tra artifact phát hành.

**Câu 9.** Sau khi xóa image bằng `docker image rm`, `docker buildx du` vẫn thấy dung lượng. Điều đó có tự động là lỗi không?

*Gợi ý:* Không. Cache của builder có vòng đời độc lập; số liệu có thể vẫn hiện khi cache record còn được giữ.

**Câu 10.** Pipeline dùng cả `--cache-to` lẫn `--push`. Bước nào cần kiểm tra để xác nhận khách hàng có thể pull bản phát hành?

*Gợi ý:* Xác minh image tag/digest và manifest/platform trong registry sau push; cache export không đủ.

## 19. Checklist kiểm tra một bản dựng Buildx

Trước khi báo cáo một bản dựng đã hoàn thành, hãy xác định:

- [ ] Builder và Docker context đích đã đúng; hiểu driver đang dùng.
- [ ] Build log/mã thoát xác nhận các bước BuildKit giải quyết thành công.
- [ ] Đã chọn **output exporter** đúng: `--load`, `--push`, `--output` hoặc cấu hình mặc định được chứng minh.
- [ ] Image đã được kiểm tra **tại nơi nhận output**: local Engine, registry hoặc archive/artifact.
- [ ] Tag/digest và kiến trúc đúng với hệ thống triển khai.
- [ ] Cache import/export được theo dõi **riêng** với bước xuất image.
- [ ] Nếu cần multi-platform, các manifest/platform đã được kiểm tra tại registry.
- [ ] Không nhầm cache mount, build cache hoặc filesystem tar với image runtime.
- [ ] Cache CI có quyền truy cập, chính sách bảo mật và dọn dẹp phù hợp.
- [ ] Không đặt secret trong layer/cache hoặc log; dùng cơ chế BuildKit secret/SSH mount khi cần.
- [ ] Đã smoke test container chạy thật và giữ bằng chứng runtime, không dừng ở `BUILD SUCCESS`.

Checklist này giúp phân biệt **thành công của thuật toán build**, **sản phẩm đã được xuất**, và **dịch vụ thực tế đã triển khai**.

## 20. Tổng kết

Trong BuildKit/Buildx, **cache là nguồn tái sử dụng công việc đã thực hiện**, còn **đầu ra bản dựng là artifact được exporter ghi đến đích cụ thể**. Build thành công không tự chứng minh image đã được nạp vào Docker Engine, push lên registry hoặc tạo thành file artifact. `--load`, `--push` và `--output` trả lời ba nhu cầu khác nhau; `--cache-from`/`--cache-to` trả lời nhu cầu tái sử dụng kết quả của những lần build sau.

Khi gặp tình huống “Buildx báo thành công mà không thể chạy image”, hãy kiểm tra **builder driver → output lựa chọn → đích lưu trữ → tag/digest/platform → lệnh triển khai** thay vì xóa cache theo phản xạ. Cách tiếp cận này hỗ trợ tối ưu bản dựng, quản trị cache CI và bảo mật chuỗi cung ứng một cách có bằng chứng, đồng thời tránh nhầm dữ liệu tăng tốc build với sản phẩm thực sự được phát hành.

## Tài liệu tham khảo chính thức

- [Docker Docs — Buildx build reference](https://docs.docker.com/reference/cli/docker/buildx/build/): các tùy chọn `--load`, `--push`, `--output`, `--cache-from` và `--cache-to`.
- [Docker Docs — Build drivers](https://docs.docker.com/build/builders/drivers/): các driver `docker`, `docker-container`, remote/Kubernetes và hành vi load.
- [Docker Docs — Build exporters](https://docs.docker.com/build/exporters/): image, registry, local, tar và OCI/Docker archive.
- [Docker Docs — Cache storage backends](https://docs.docker.com/build/cache/backends/): cache local, inline, registry và các backend phù hợp.
- [Docker Docs — Optimize cache usage](https://docs.docker.com/build/cache/optimize/): ranh giới cache và cache mount.
- [Docker Docs — Buildx du](https://docs.docker.com/reference/cli/docker/buildx/du/): quan sát dung lượng build cache.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): kiểm tra image/index đã có trong registry.
- [Docker Docs — Multi-platform images](https://docs.docker.com/build/building/multi-platform/): image index và điều kiện build nhiều kiến trúc.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mount tránh đưa credentials vào image layers.
