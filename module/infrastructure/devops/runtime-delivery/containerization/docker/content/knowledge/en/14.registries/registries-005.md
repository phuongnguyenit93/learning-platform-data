# Docker Hub và registry riêng trong luồng phân phối image

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vai trò của **container registry** trong chuỗi **build → kiểm thử → phát hành → triển khai**, phân biệt registry với Docker Engine, image store và container đang chạy.
- Phân biệt Docker Hub, registry tự vận hành và dịch vụ registry riêng được quản lý; xác định khi nào cần namespace, repository, tag, digest, quyền truy cập và chính sách lưu trữ.
- Sử dụng `docker login`, `docker tag`, `docker push`, `docker pull` và `docker image inspect` đúng đích, tránh nhầm image đã tồn tại cục bộ với image đã được phát hành.
- Hiểu manifest, image index, layer blob và sự khác nhau giữa **tag có thể thay đổi** với **digest định danh nội dung**.
- Đưa image từ CI/CD tới Docker Hub hoặc registry riêng, kiểm tra digest/platform và cấu hình runtime pull theo nguyên tắc quyền tối thiểu.
- Tự thực hành với một registry chạy trên **localhost dành riêng cho lab**, không dùng cấu hình HTTP không xác thực để vận hành production.
- Chẩn đoán lỗi xác thực, thiếu quyền, tag không tồn tại, TLS, sai registry hostname, giới hạn lượt pull và khác biệt platform.

## 1. Registry nằm ở đâu trong kiến trúc phân phối container?

Dockerfile mô tả cách tạo image. BuildKit tạo kết quả build. **Registry** đóng vai trò nơi **lưu trữ và phân phối** các đối tượng của container image qua mạng. Docker Engine trên các máy triển khai có thể pull image từ registry, sau đó tạo container chạy ứng dụng.

~~~mermaid
flowchart LR
    A["Developer / Git repository"] --> B["CI: build và kiểm thử"]
    B --> C["Image cùng tag/digest<br/>được push"]
    C --> D["Docker Hub hoặc<br/>registry riêng"]
    D -->|"pull"| E["Docker Engine staging"]
    D -->|"pull"| F["Docker Engine production"]
    E --> G["Container staging<br/>smoke test"]
    F --> H["Container production<br/>ứng dụng thực chạy"]
~~~

Registry **không tự chạy tiến trình ứng dụng**: nó phân phối image. Docker Engine lấy các thành phần image cần thiết và tạo container từ image store cục bộ. Một hệ thống có thể dùng nhiều registry: Docker Hub cho base image công khai, registry riêng cho artifact của tổ chức.

Ba loại đối tượng cần tách biệt:

| Đối tượng | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| **Image trong registry** | Registry endpoint, repository/tag hoặc digest | Nguồn phân phối giữa CI và các host triển khai. |
| **Image trong Docker Engine** | Image store của một daemon cụ thể | Dùng để tạo container tại daemon đó. |
| **Container đang chạy** | Docker Engine/runtime trên host | Tiến trình, network, mount và trạng thái vận hành thực tế. |

Một lệnh `docker build -t team/api:1.0 .` **không tự push** image; `docker push` **không tự khởi chạy** container; `docker pull` **không tự cập nhật** container đang chạy. Tách đúng từng bước sẽ giúp tìm lỗi triển khai nhanh hơn.

## 2. Registry thực sự lưu những gì?

Theo mô hình OCI/Docker Distribution, registry phục vụ các đối tượng liên quan tới image:

- **Repository:** tên logic chứa các phiên bản/tham chiếu của image, chẳng hạn `team/api`.
- **Tag:** tên tham chiếu có thể thay đổi, chẳng hạn `1.4.2`, `staging` hay `latest`.
- **Manifest:** mô tả image configuration và các layer blobs cần thiết cho một image.
- **Image index (manifest list):** tập hợp nhiều manifest, thường dùng khi phát hành nhiều CPU architecture.
- **Blobs:** dữ liệu content-addressed như layer nén hoặc image configuration.
- **Digest:** hash theo nội dung của một đối tượng manifest/index/blob, thường dạng `sha256:...`.

~~~mermaid
flowchart TD
    T["registry.example.org/team/api:1.4.2"] --> I["OCI image index<br/>nếu multi-platform"]
    I --> A["Manifest linux/amd64"]
    I --> B["Manifest linux/arm64"]
    A --> C["Config amd64 + layer blobs"]
    B --> D["Config arm64 + layer blobs"]
    C --> E["Container trên server amd64"]
    D --> F["Container trên server arm64"]
~~~

Một image single-platform cũng có thể được tham chiếu **trực tiếp bằng manifest**, không nhất thiết có image index. Khi pull, registry và client phối hợp để chọn manifest tương ứng platform cần dùng; các blob đã có trong image store có thể không cần tải lại.

### Tag, digest và image ID không giống nhau

| Giá trị | Ví dụ biểu diễn | Điều nó nói |
| --- | --- | --- |
| **Tag** | `team/api:1.4.2` | Tên phiên bản do publisher quản lý; có thể được trỏ sang nội dung khác. |
| **Repository digest** | `team/api@sha256:<digest>` | Tham chiếu đối tượng registry theo digest; cần thay placeholder bằng giá trị thật. |
| **Image ID** | Giá trị `.Id` trong `docker image inspect` | Thường là hash của image config; không mặc nhiên bằng manifest/index digest. |
| **Layer DiffID** | Giá trị trong `.RootFS.Layers` | Hash của lớp filesystem không nén, khác với digest blob nén trên registry. |

**Không coi `latest` là phiên bản mới nhất một cách chắc chắn**: đó chỉ là tag mặc định khi bạn không chỉ định tag. **Không coi digest là chữ ký xác thực publisher**: digest giúp cố định nội dung nhưng không tự bảo đảm image không có CVE, malware hoặc secret.

## 3. Docker Hub là gì? Khi nào sử dụng?

**Docker Hub** là dịch vụ registry do Docker cung cấp, hỗ trợ repository công khai và riêng tư theo quyền/tài khoản. Đây là nguồn phổ biến cho nhiều image như `alpine`, `nginx` và `python`, bao gồm các Docker Official Images.

Các việc thường thực hiện với Docker Hub:

1. Pull base image để build Dockerfile.
2. Push image ứng dụng mà nhóm đã build vào repository thuộc tài khoản/tổ chức.
3. Quản lý tag, visibility, collaborator/team/role và quyền push/pull.
4. Phân phối image cho CI/CD, developer và hệ thống triển khai.

### Cấu trúc repository trên Docker Hub

~~~text
docker.io/library/alpine:3.21
docker.io/ten-to-chuc/api:1.4.2
~~~

Với `alpine:3.21`, Docker CLI thường hiểu ngầm registry Docker Hub và namespace chính thức `library`. Với image của tổ chức, namespace phải khớp tài khoản hoặc organization được cấp quyền.

**Tạo repository trên Docker Hub** cần thao tác trong tài khoản có quyền. Thường bạn chọn namespace, repository name và mức **public/private** trước khi push. Việc push bằng một tên tự nghĩ ra không mặc nhiên tạo quyền sở hữu namespace đó.

### Public và private có ý nghĩa gì?

| Hạng mục | Repository public | Repository private |
| --- | --- | --- |
| Khả năng tìm và pull | Thông thường mọi người có thể truy cập theo chính sách dịch vụ. | Yêu cầu danh tính/quyền được cấp. |
| Đối tượng sử dụng | Base image phổ biến, dự án open source. | Image nội bộ hoặc bản phát hành chưa công khai. |
| Push | Chỉ người/tác nhân có quyền ghi. | Chỉ người/tác nhân có quyền ghi. |
| Bảo mật nội dung | **Không** bảo đảm image sạch chỉ vì là official/public. | **Không** bảo đảm image sạch chỉ vì là private. |

Các quyền, giới hạn sử dụng và mức cung cấp repository có thể thay đổi theo gói dịch vụ. Khi vận hành CI số lượng lớn, hãy tra chính sách Docker Hub hiện hành thay vì hardcode một hạn mức vào tài liệu nội bộ.

### Rate limit khác với lỗi đăng nhập

Docker Hub có **pull rate limit** và cơ chế bảo vệ chống lạm dụng. Lỗi HTTP `429` có thể chỉ ra vượt giới hạn; thông điệp và cách tính phụ thuộc loại giới hạn và điều kiện tài khoản/IP. Các nguyên nhân không nên đánh đồng:

- `401 Unauthorized` hoặc `denied`: thiếu/sai xác thực hoặc thiếu quyền.
- `429 Too Many Requests`: vượt giới hạn request/pull hoặc bị throttling.
- `manifest unknown`: không tìm thấy tag/digest ở repository.

Làm CI bền vững bằng xác thực đúng cách, quản lý cache/pull, dùng image mirror được phép và quan sát số lượt pull. **Không tìm cách né giới hạn bằng anonymous pull lặp lại hoặc đổi IP hàng loạt**.

## 4. Registry riêng gồm những dạng nào?

“Registry riêng” không nhất thiết là một container tự host. Có ba cách triển khai chính:

| Mô hình | Ví dụ chung | Lợi ích | Trách nhiệm cần tính |
| --- | --- | --- | --- |
| **Docker Hub private repository** | Repository private trong Docker Hub | Không tự quản lý registry server; dùng chung hệ sinh thái Hub. | Quyền, gói dịch vụ, chính sách dữ liệu và mạng đến Hub. |
| **Managed registry** | Dịch vụ registry do nhà cung cấp cloud/SCM vận hành | Thường có tích hợp IAM, audit, replication và chính sách retention. | Quyền cloud, phí, mạng riêng, quota và cách tính digest/retention của nhà cung cấp. |
| **Self-hosted OCI Distribution registry** | Registry chạy trên hạ tầng riêng của tổ chức | Chủ động nơi lưu dữ liệu, network và chính sách vận hành. | TLS, authentication, storage, backup, HA, GC, giám sát và nâng cấp. |

Một số nền tảng quản trị container còn cung cấp giao diện quét image, dự án/team, RBAC, ký và promotion. **Tính năng có hay không tùy sản phẩm**, không phải mặc định của mọi registry server.

### Chọn loại registry theo nhu cầu

- **Dự án nhỏ hoặc học tập:** Docker Hub hoặc registry local để hiểu cơ chế push/pull.
- **Tổ chức có nhiều môi trường:** managed registry tích hợp danh tính, network và audit thường giảm gánh nặng quản trị.
- **Hệ thống có ràng buộc dữ liệu, air-gap hoặc chính sách nội bộ:** cân nhắc self-hosted registry/registry mirror có kiểm soát, nhưng cần ngân sách cho bảo mật và tính sẵn sàng.

Đừng tự host chỉ để “không phụ thuộc Docker Hub” mà bỏ qua vận hành backup, certificate rotation, access control và monitoring.

## 5. Đọc đúng tham chiếu image: registry, namespace, repository, tag

Dạng phổ biến:

~~~text
[registry-host[:port]/][namespace/]repository[:tag]
[registry-host[:port]/][namespace/]repository@sha256:<digest-thuc-te>
~~~

Ví dụ:

~~~text
alpine:3.21
docker.io/library/alpine:3.21
myorg/api:1.4.2
registry.example.org/team/api:1.4.2
registry.example.org:5443/team/api@sha256:<digest-thuc-te>
localhost:5055/course/alpine:3.21
~~~

`registry.example.org` và các giá trị trong dấu `<...>` chỉ là **placeholder**, không phải địa chỉ/chuỗi digest đã có thật.

**Tên registry khi dùng CLI là hostname (có thể có port), không có `https://` phía trước.** Với `docker login`, truyền **server hostname[:port]**, không thêm repository path; ngoại lệ lịch sử riêng của Docker Hub có thể xuất hiện trong một số cấu hình credential.

Một tham chiếu không chỉ định registry thường đi đến Docker Hub. Đừng nhầm `myorg/api` là registry host `myorg`; đó là namespace/repository trên Hub. Để dùng registry riêng, đặt hostname đủ rõ, ví dụ `registry.example.org/team/api`.

### Port của registry không phải port của ứng dụng

Trong `registry.example.org:5443/team/api:1.4.2`:

- `5443` là cổng API của **registry server**.
- `1.4.2` là **image tag**, không phải số cổng.
- Container ứng dụng sau khi pull có thể listen cổng hoàn toàn khác, chẳng hạn 8080.

## 6. Luồng phát hành: build → tag → login → push → verify

Giả sử tổ chức đã cấp namespace Docker Hub là `myorg` và repository `api`. Sau khi kiểm thử Dockerfile:

~~~bash
# Build trên Docker Engine/builder được phép
docker build -t myorg/api:1.4.2 .

# Kiểm tra image vừa build
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' myorg/api:1.4.2
~~~

`docker build` với tag chưa khiến image hiện diện trên Hub. Muốn phát hành phải có quyền push. Các lệnh bên dưới là **quy trình mẫu**; không chạy nguyên xi với namespace người khác:

~~~bash
# Đăng nhập Docker Hub bằng tài khoản có quyền
docker login

# Publish image đã build lên repository của tổ chức
docker push myorg/api:1.4.2
~~~

Trước khi push thật, CI/CD nên hoàn tất test, scan và kiểm tra provenance theo chính sách. Push là hành động **ghi dữ liệu ra registry**, không phải thao tác chỉ đọc.

### Nếu build dưới tên local khác

~~~bash
# Image đã build local: api:ci-test
docker image tag api:ci-test myorg/api:1.4.2
docker image ls api
docker image ls myorg/api
docker push myorg/api:1.4.2
~~~

`docker image tag` tạo **thêm một tham chiếu local** tới image hiện có; nó không tự tạo một bản sao filesystem layer, không tự sửa nội dung image và không push. Tên đầy đủ `myorg/api:1.4.2` hướng `docker push` đến repository tương ứng trên Docker Hub.

### Kiểm tra đã push thật chưa

Sau push, đừng chỉ nhìn `docker image ls`. Lệnh đó kiểm tra local image store, **không xác minh registry**. Có thể dùng:

~~~bash
# Dành cho repository/tag thật đã push
docker buildx imagetools inspect myorg/api:1.4.2
~~~

Kết quả cần xác minh: tag/repository đúng, registry trả digest và manifest/platform dự kiến. Với cơ chế truy cập riêng, lệnh truy vấn registry có thể cần authentication.

## 7. `docker login`, credential helper và quyền tối thiểu

`docker login [SERVER]` xác thực Docker CLI với một registry. Khi gọi `docker login` không có server, mặc định là Docker Hub; phương thức tương tác có thể khác theo phiên bản CLI và hình thức đăng nhập được hỗ trợ.

Với registry riêng:

~~~bash
docker login registry.example.org
docker login registry.example.org:5443
~~~

Không dùng `docker login https://registry.example.org/team/api` vì command cần server hostname/port, **không phải URL repository**.

### CI dùng token theo cơ chế secret của pipeline

Ví dụ Bash khi CI đã cấp hai biến môi trường từ kho secret:

~~~bash
# DOCKERHUB_USER và DOCKERHUB_TOKEN phải do CI secret store cấp.
# Không hardcode token trong script hoặc commit vào Git.
printf '%s' "$DOCKERHUB_TOKEN" |
  docker login --username "$DOCKERHUB_USER" --password-stdin
~~~

`--password-stdin` tránh đưa token trực tiếp vào command-line argument và history. Nó **không có nghĩa credential hoàn toàn không thể bị lộ**: cần chống in biến ra log, phân quyền secret store, giới hạn tuổi thọ/token scope và bảo vệ runner.

Trên Docker Desktop, credential thường được quản lý qua keychain của hệ điều hành. Trên host khác, ưu tiên **credential helper/store** thay vì lưu dạng base64 trong `~/.docker/config.json`: base64 không phải mã hóa bảo mật.

~~~bash
# Đăng xuất khi không còn cần phiên làm việc trên host đó
docker logout registry.example.org
~~~

`docker logout` không xóa image đã push và không tự thu hồi token ở phía nhà cung cấp. Nếu token lộ, cần **revoke/rotate credential** tại hệ thống cấp token và đánh giá quyền bị ảnh hưởng.

### Tách quyền push và pull

| Tác nhân | Quyền thông thường | Không nên cấp nếu không cần |
| --- | --- | --- |
| Developer | Pull các base image/ứng dụng được phép, push vào nhánh/repository development nếu được ủy quyền. | Quyền quản trị toàn bộ registry và xóa image production. |
| CI build/release | Push image vào repository/tag được phê duyệt, đọc base image. | Token cá nhân không thời hạn, quyền xóa mọi repository. |
| Host staging | Pull image staging/release cần chạy. | Quyền push hoặc quản trị registry. |
| Host production | Pull image release đã được xác minh. | Quyền build/push và ghi đè tag. |
| Registry administrator | Quản trị access, storage, retention và backup. | Dùng admin credential cho mọi workload hằng ngày. |

Mỗi nhà cung cấp hỗ trợ mô hình role/scope khác nhau. Điều quan trọng là thiết kế **least privilege** cho cả CI lẫn runtime.

## 8. Pull image và kiểm tra trên máy triển khai

Trên đúng Docker Engine triển khai:

~~~bash
# Pull đúng repository/tag đã được phát hành
docker pull myorg/api:1.4.2

# Xem tham chiếu, image ID, OS và kiến trúc
docker image ls myorg/api
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' myorg/api:1.4.2
docker image inspect --format 'DIGESTS={{json .RepoDigests}}' myorg/api:1.4.2
~~~

Nếu image private, host/agent phải có quyền registry tương ứng. Pull chỉ bảo đảm **image có thể được lấy về**, chưa chứng minh container chạy khỏe.

### Pin image bằng digest khi cần phát hành tái lập

Sau khi xác minh digest thực tế từ registry:

~~~text
registry.example.org/team/api@sha256:<digest-thuc-te>
~~~

Tham chiếu theo digest giúp tránh tag bị dịch chuyển giữa lúc thử nghiệm và triển khai. Tuy nhiên:

- Digest **không tự chứng minh image đáng tin cậy**.
- Pin digest đòi **chủ động cập nhật** khi có bản vá.
- Với multi-platform, cần biết digest đang tham chiếu **image index** hay **manifest một nền tảng**.
- Registry còn phải lưu đối tượng theo digest; retention/GC có thể làm đối tượng không còn sẵn có.

Trong production, có thể ghi image index digest trong release record, kết hợp kiểm tra từng platform và chữ ký/provenance theo chính sách.

## 9. Registry, Docker context và nơi image thực sự được lưu

Nếu Docker CLI trỏ tới Engine từ xa:

~~~bash
docker context show
docker context ls

# Mẫu chỉ chạy khi đã có context staging và được cấp quyền:
docker --context staging pull myorg/api:1.4.2
docker --context staging image ls myorg/api
~~~

Image được pull vào image store của **Docker Engine do context `staging` chọn**, không tự có trên laptop. `docker image ls` ở context local có thể không thấy tag đó.

Khi xây dựng bằng Buildx:

- Một builder `docker-container` có thể chỉ giữ kết quả trong BuildKit cache nếu không chọn exporter.
- `docker buildx build --load` nạp image vào Docker Engine đích thích hợp theo backend hỗ trợ.
- `docker buildx build --push` gửi image đến registry, nhưng **không mặc nhiên nạp image local**.

Trong một pipeline, cần phân biệt **thành công của build**, **thành công của push lên registry** và **thành công của pull/run trên node triển khai**.

## 10. Image đa nền tảng trong registry

Một tag phát hành có thể phục vụ cả AMD64 và ARM64:

~~~bash
# Mẫu dành cho CI có builder, registry và quyền push hợp lệ.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.org/team/api:1.4.2 \
  --push \
  .
~~~

Khi Dockerfile và builder hỗ trợ hai kiến trúc, registry có thể lưu **image index** trỏ tới manifest từng platform. Kiểm tra:

~~~bash
docker buildx imagetools inspect registry.example.org/team/api:1.4.2
~~~

**Điều cần nhớ:**

- `--platform` yêu cầu target; không tự biên dịch lại binary đã `COPY` từ host cho sai kiến trúc.
- Registry có manifest ARM64 không chứng minh chương trình trong image chạy thành công trên ARM64.
- Docker Engine dùng classic image store có những giới hạn với việc load multi-platform local; `--push` là luồng phát hành phổ biến cho index.
- Attestation/SBOM descriptors đôi khi xuất hiện với platform `unknown/unknown`; cần phân biệt metadata với runnable manifest.

Một cách kiểm tra đúng là đối chiếu **index digest, platform manifests, SBOM/provenance và smoke test** trên node đại diện của mỗi kiến trúc.

## 11. Thực hành: tạo registry local, push rồi pull lại

Bài lab này minh họa toàn bộ luồng **Docker Hub → image store local → registry riêng localhost → image store local → container**. Không cần tài khoản Docker Hub có quyền push; ta chỉ pull một image public.

**Điều kiện:** Docker Engine đang chạy **Linux containers trên máy lab local**, có quyền pull `registry:3` và `alpine:3.21`, port host `5055` chưa được sử dụng. Docker Desktop có thể hoạt động nhưng phụ thuộc cơ chế port forwarding/backend; với **remote Docker context**, `localhost` có thể không chỉ đến host bạn nghĩ. Chỉ thực hiện trên máy lab do bạn quản lý.

### Bước 1 — Xác nhận Engine và không đụng tài nguyên có sẵn

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker ps -a --filter name=registry005-lab
docker volume ls --filter name=registry005-data
~~~

Nếu container hoặc volume có tên này **đã tồn tại và không do bạn tạo cho bài lab**, hãy chọn tên khác cho toàn bộ ví dụ. Không xóa tài nguyên cũ của người khác.

### Bước 2 — Tạo volume cho dữ liệu registry

~~~bash
docker volume create registry005-data
~~~

Registry cần lưu manifest và layer blobs. Volume giúp dữ liệu **không phụ thuộc writable layer của container registry**. Trong production, còn cần thiết kế storage backend, backup, tính nhất quán, capacity và quy trình recovery.

### Bước 3 — Chạy registry tự host ở localhost

~~~bash
docker run -d \
  --name registry005-lab \
  --publish 127.0.0.1:5055:5000 \
  --mount type=volume,source=registry005-data,target=/var/lib/registry \
  -e OTEL_TRACES_EXPORTER=none \
  registry:3
~~~

Giải thích:

- Image `registry:3` chạy **CNCF Distribution registry server**.
- Registry container lắng nghe cổng 5000; host xuất cổng 5055 trên loopback `127.0.0.1`.
- Volume `registry005-data` lưu metadata/blobs của lab.
- `OTEL_TRACES_EXPORTER=none` tắt export trace mặc định của image khi không cần một collector trong lab.

Đây là registry **HTTP không cấu hình authentication**, **chỉ phù hợp môi trường thử nghiệm trên loopback**. Không thay `127.0.0.1` thành `0.0.0.0` để mở ra LAN/Internet. Production bắt buộc triển khai TLS/identity/authorization và firewall/network controls phù hợp.

### Bước 4 — Kiểm tra registry sẵn sàng

~~~bash
docker ps --filter name=registry005-lab
docker logs --tail 30 registry005-lab

# Nếu có curl, kiểm tra Registry API V2.
curl -i http://127.0.0.1:5055/v2/
~~~

Registry API V2 có endpoint `/v2/`; với registry lab không authentication, phản hồi `200 OK` là dấu hiệu endpoint đang phục vụ. Khi hệ thống có authentication, endpoint này có thể trả `401 Unauthorized` kèm thử thách xác thực và **không đồng nghĩa registry bị chết**. Không dựa duy nhất vào container `running` nếu registry chưa listen đúng cổng.

### Bước 5 — Pull image public từ Docker Hub

~~~bash
docker pull alpine:3.21
docker image inspect --format 'ID={{.Id}} OS={{.Os}} ARCH={{.Architecture}}' alpine:3.21
~~~

Image `alpine:3.21` được tải vào image store local theo platform phù hợp; chưa có dữ liệu nào được gửi lên registry lab.

### Bước 6 — Gắn tag hướng tới registry riêng

~~~bash
docker image tag alpine:3.21 localhost:5055/course/alpine:3.21
docker image ls alpine
docker image ls localhost:5055/course/alpine
~~~

Tag mới chỉ là **tham chiếu local** đến image đã tải, không phải bản copy thứ hai của layer. Phần `localhost:5055` được Docker hiểu là **registry host:port**; `course/alpine` là repository path bên trong registry đó.

### Bước 7 — Push vào registry local

~~~bash
docker push localhost:5055/course/alpine:3.21
~~~

Nếu thành công, daemon gửi manifest và các blob cần thiết tới registry. Các layer giống nhau có thể được deduplicate theo content-addressing; push không nhất thiết tải lên từng byte nếu registry đã có nội dung.

**Lưu ý cho Docker Engine/daemon:** Khi registry không TLS nằm trên loopback của cùng máy lab, Docker thường cho phép thử nghiệm với `localhost`. Nếu daemon thực tế nằm trên host/VM/remote context khác, `localhost` của daemon không trỏ đến nơi registry đang lắng nghe hoặc chính sách HTTP registry có thể từ chối kết nối. **Không thêm một registry không bảo mật vào cấu hình daemon production chỉ để hoàn thành bài lab.**

### Bước 8 — Chứng minh registry lưu được image độc lập tag local

Gỡ **chỉ tag local** vừa gắn rồi pull lại:

~~~bash
docker image rm localhost:5055/course/alpine:3.21
docker pull localhost:5055/course/alpine:3.21
docker image inspect --format 'TAGS={{json .RepoTags}} DIGESTS={{json .RepoDigests}}' localhost:5055/course/alpine:3.21
~~~

Vì tag local đã được gỡ nhưng registry còn manifest/layers, việc pull lại chứng minh repository của lab có thể cung cấp image. Một số blob có thể vẫn nằm trong image store nhờ `alpine:3.21` và được tái sử dụng; **không cần xóa image gốc** để chứng minh đường truyền.

Kiểm thử một container đơn giản:

~~~bash
docker run --rm localhost:5055/course/alpine:3.21 cat /etc/alpine-release
~~~

Kết quả thường là số phiên bản Alpine 3.21.x tương ứng image đã chọn. Đây là smoke test của image **được pull từ registry riêng**, không phải bằng chứng ứng dụng production đã sẵn sàng.

### Bước 9 — Thu hồi đúng tài nguyên lab

~~~bash
# Chỉ gỡ tag do bài lab thêm; không xóa image gốc alpine:3.21.
docker image rm localhost:5055/course/alpine:3.21

# Dừng rồi xóa registry container do bạn đã tạo.
docker stop registry005-lab
docker rm registry005-lab
~~~

Volume `registry005-data` vẫn tồn tại, giữ nội dung registry để bạn có thể tái sử dụng. **Nếu và chỉ nếu chắc chắn volume này do lab tạo và không còn cần dữ liệu**, xóa riêng:

~~~bash
docker volume rm registry005-data
~~~

Xóa volume sẽ **mất manifest/layer blobs của registry lab** nếu không có backup. Không dùng `docker system prune -a --volumes` để dọn bài tập vì phạm vi có thể ảnh hưởng những ứng dụng khác.

## 12. Registry local khác registry production ở đâu?

| Thành phần | Registry lab trên localhost | Registry production |
| --- | --- | --- |
| Transport | HTTP nội bộ loopback để học. | HTTPS/TLS với CA đáng tin cậy hoặc trust được quản lý. |
| Authentication | Không cấu hình. | Tích hợp token/OIDC, mTLS, basic auth qua TLS hoặc cơ chế phù hợp. |
| Authorization | Không có phân quyền nhóm trong lab. | Quyền pull/push/delete theo namespace/repository và role. |
| Storage | Một local Docker volume. | Storage bền vững, backup/restore, monitoring và chính sách dung lượng. |
| Availability | Một container thử nghiệm. | HA/replication/load balancing khi yêu cầu dịch vụ. |
| Network | Chỉ `127.0.0.1`. | Network phân vùng, firewall, DNS và endpoint có kiểm soát. |
| Lifecycle | Dọn thủ công. | Retention, garbage collection, disaster recovery và audit. |
| Supply chain | Demo tag/push/pull. | Pin digest, kiểm tra nguồn, quét, ký, SBOM/provenance, promotion. |

**Không được biến ví dụ HTTP không authentication thành mẫu triển khai public**. Nếu registry cần truy cập qua mạng, tham khảo tài liệu chính thức của CNCF Distribution về TLS, authentication và storage. Với managed registry, sử dụng các tính năng native của nhà cung cấp theo chính sách tổ chức.

## 13. TLS và authentication trong registry tự vận hành

Một triển khai registry riêng qua Internet hoặc mạng doanh nghiệp cần ít nhất:

1. **DNS và endpoint rõ ràng**: ví dụ `registry.example.org:5443`.
2. **TLS và chain CA hợp lệ**: Docker daemon và các client cần tin cậy certificate.
3. **Authentication**: xác định người/CI/node có quyền tương tác.
4. **Authorization**: giới hạn pull/push/delete theo repository và vai trò.
5. **Bảo vệ credentials**: rotation, secret manager, không ghi token vào image/log.
6. **Auditing/monitoring**: lỗi auth, hoạt động push/pull/delete, storage và khả năng phục hồi.

Ví dụ địa chỉ:

~~~text
registry.example.org:5443/team/api:1.4.2
~~~

Trong `docker login`, `docker push` và `docker pull`, không thêm `https://` vào **tham chiếu image**. Docker Engine thực hiện kết nối API registry theo cấu hình bảo mật của daemon.

### Nếu gặp chứng chỉ tự ký hoặc CA nội bộ

Thông báo:

~~~text
x509: certificate signed by unknown authority
~~~

không phải bằng chứng rằng image tag sai. Cần cấu hình **trust CA** của registry cho Docker Engine/client thích hợp, đồng thời kiểm tra hostname/SAN, thời gian hiệu lực và chain certificate. Không tắt xác minh TLS hoặc đánh dấu registry production là “insecure” chỉ để bỏ lỗi.

**Lưu ý đặc biệt:** Docker CLI và Docker daemon có thể nằm trên hai máy khác nhau. Việc thêm CA vào laptop chưa chắc sửa được TLS trust của daemon đang pull/push.

## 14. Phân biệt registry riêng với registry mirror và cache

Ba khái niệm thường bị gọi chung là “registry nội bộ” nhưng chức năng khác nhau:

| Mô hình | Chức năng | Hành vi cần kiểm tra |
| --- | --- | --- |
| **Private registry repository** | Nhận image do tổ chức push, cung cấp chúng cho deploy. | Ai có quyền push/pull, tag/digest, retention, signing. |
| **Registry pull-through mirror** | Proxy/cache nội dung từ upstream registry theo cấu hình hỗ trợ. | Chính sách cache, freshness, quyền truy cập upstream, rate limits. |
| **BuildKit cache registry reference** | Lưu cache records để build tăng tốc. | `--cache-from`/`--cache-to`; không phải image release. |

Ví dụ Buildx có thể sử dụng:

~~~bash
# MẪU CI, cần registry và quyền thật.
docker buildx build \
  --cache-from type=registry,ref=registry.example.org/team/api:buildcache \
  --cache-to type=registry,ref=registry.example.org/team/api:buildcache,mode=max \
  --tag registry.example.org/team/api:1.4.2 \
  --push \
  .
~~~

`:buildcache` dành cho việc **tái sử dụng các bước build**, `:1.4.2` dành cho **image triển khai**. Không cấu hình Compose/Kubernetes dùng cache ref như image ứng dụng. Mirror cũng không phải phép xác minh publisher: vẫn cần kiểm soát nguồn image và digest.

## 15. Phát hành bằng tag hay digest? Vấn đề promotion

Một tổ chức thường có các giai đoạn:

~~~mermaid
flowchart LR
    A["Commit đã review"] --> B["Build + test + scan"]
    B --> C["Image ứng viên<br/>tag theo commit"]
    C --> D["Staging pull đúng digest"]
    D --> E{"Đạt kiểm thử?"}
    E -->|"Có"| F["Promotion image/digest<br/>sang kênh production"]
    E -->|"Không"| G["Reject và điều tra"]
    F --> H["Production pull đúng digest"]
~~~

### Tag thuận tiện, nhưng có thể di chuyển

Những tag như `dev`, `staging`, `stable` có thể được publisher cập nhật liên tục. Tag release như `1.4.2` nên có chính sách kiểm soát/immutability nếu registry hỗ trợ, nhưng **không phải registry nào mặc định khóa tag**.

### Digest tốt cho tính tái lập

Quy trình có kiểm soát thường gồm:

1. CI build/test/scan image và push vào registry được phép.
2. Ghi nhận digest do registry trả về và metadata source commit/platform.
3. Staging triển khai **chính image digest đó** và thực hiện integration/smoke test.
4. Sau phê duyệt, production pull cùng digest hoặc bản được promotion có nguồn gốc được xác minh.
5. Lưu release record để rollback, không phụ thuộc vào một tag có thể bị cập nhật.

**Không nên chỉ pull một biến thể AMD64, gắn tag rồi push sang registry khác và mặc định toàn bộ multi-platform index vẫn còn.** Với multi-platform promotion, cần công cụ có khả năng sao chép/index đầy đủ hoặc buildx imagetools/provider-native copy được kiểm chứng; sau đó kiểm tra lại danh sách platform và digest ở registry đích.

### Ví dụ Compose pin digest

~~~yaml
services:
  api:
    # Thay bằng digest index/manifest được xác minh từ registry thật.
    image: registry.example.org/team/api@sha256:<digest-thuc-te>
    restart: unless-stopped
~~~

Đây là cấu hình **minh họa, chưa dùng được nếu không thay placeholder**. Compose cần thêm network, port, volume, secret và healthcheck tương ứng ứng dụng thật. Pin digest không tự cấp quyền pull: Docker Engine vẫn cần registry credentials phù hợp.

## 16. Bảo mật chuỗi cung ứng khi phân phối image

Registry là **điểm giao hàng** trong chuỗi cung ứng phần mềm. Nó không tự biến một bản build thành an toàn.

| Rủi ro | Biện pháp kiểm soát |
| --- | --- |
| Dùng image mạo danh hoặc sai namespace | Chỉ cho phép registry/namespace được phê duyệt, xác minh publisher và tham chiếu. |
| Tag bị ghi đè ngoài quy trình | Hạn chế quyền push, bật tag immutability khi có, pin digest cho deploy. |
| Credential registry lộ trong CI | Dùng token scope tối thiểu, secret manager, rotation và log masking. |
| Image chứa CVE/secret | Quét theo từng digest/platform, kiểm tra Dockerfile, SBOM và artifact. |
| Registry bị thay thế bằng endpoint TLS giả | DNS/TLS/CA chính xác, kiểm tra chain, không bỏ qua certificate validation. |
| Cache build chứa dữ liệu nhạy cảm | Không `COPY` secret vào image; dùng BuildKit secret/SSH mount đúng cách. |
| Image có digest đúng nhưng do nguồn không tin cậy tạo | Xác thực nguồn gốc, chữ ký/attestation và chính sách phát hành. |
| Multi-platform tag thiếu một biến thể | Kiểm tra image index, từng platform manifest và smoke test node đích. |
| Image bị xóa khi cần rollback | Chính sách retention, backup, release pinning và kiểm soát quyền delete. |

Một **private repository** giúp hạn chế truy cập nhưng không thay thế mã hóa TLS hay đánh giá nội dung. Ngược lại, một image public có thể phù hợp nếu nguồn đáng tin cậy, digest được pin và các kiểm soát khác đáp ứng tiêu chuẩn tổ chức.

## 17. Storage, retention, garbage collection và độ sẵn sàng

Khi vận hành registry riêng, “xóa tag” không nhất thiết đồng nghĩa “giải phóng ngay dung lượng blob”. Registry lưu nội dung theo digest; nhiều manifest có thể tham chiếu chung layer blobs.

**Các việc cần thiết kế:**

- **Dung lượng:** dự báo số image/tag, số kiến trúc, tốc độ build và retention.
- **Retention:** giữ đủ image để rollback, điều tra sự cố và tuân thủ lưu trữ.
- **Deletion:** chính sách xóa manifest/tag phụ thuộc registry product/config/API.
- **Garbage collection:** giải phóng blob không còn được tham chiếu theo hướng dẫn nhà cung cấp, không chạy tùy tiện khi có writer đang hoạt động.
- **Backup/restore:** bao gồm blob storage, metadata/config, credentials và quy trình khôi phục.
- **Replication/HA:** đảm bảo các worker/pod registry nhìn thấy dữ liệu nhất quán; storage và load balancer phù hợp.
- **Audit:** truy vết ai push/delete và image digest nào đã được dùng trong phát hành.

**Không nhầm lệnh local với xóa trên registry:** `docker image rm` xóa tham chiếu **trong image store của Docker Engine**, không xóa manifest trên Docker Hub hay registry riêng. `docker system prune` cũng không phải công cụ quản lý retention của registry từ xa.

## 18. Bảng chẩn đoán lỗi push/pull

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `denied: requested access to the resource is denied` | Sai namespace/repository hoặc token không có quyền push/pull. | Xác minh repository, đăng nhập đúng server, scope token và quyền organization. |
| `unauthorized: authentication required` | Chưa login, token hết hạn hoặc registry yêu cầu auth. | Kiểm tra `docker login` và credential helper; phân biệt auth với kết nối TLS. |
| `manifest unknown`, `not found` | Tag/digest không tồn tại ở registry/repository. | Kiểm tra tên đầy đủ, tag, digest và chính sách retention. |
| `no matching manifest for linux/arm64` | Registry không có biến thể ARM64. | `docker buildx imagetools inspect`, build/push đúng platform. |
| `x509: certificate signed by unknown authority` | Docker Engine chưa tin CA hoặc cert chain sai. | Sửa CA trust/TLS, hostname/SAN và cert; không tắt TLS tùy tiện. |
| `server gave HTTP response to HTTPS client` | Endpoint registry HTTP nhưng client kỳ vọng HTTPS, hoặc proxy cấu hình sai. | Lab chỉ loopback; production triển khai TLS đúng cách. |
| `connection refused` / `timeout` | Registry không listen, sai port, firewall/DNS/proxy/network. | `docker ps`/logs trên registry host, TCP/TLS connectivity, correct context. |
| `429 Too Many Requests` | Pull rate limit hoặc abuse throttling (đặc biệt với Hub). | Xác thực đúng, quan sát usage, dùng cache/mirror có phép, điều chỉnh pipeline. |
| Push thành công nhưng deploy vẫn chạy bản cũ | Container hiện tại chưa được recreate; tag có thể trỏ nội dung mới. | So sánh image ID/digest, pull và recreate theo quy trình, không chỉ restart. |
| `docker image ls` có tag nhưng registry không có | Chỉ build/tag local, chưa push. | `docker push` và xác minh manifest ở registry. |
| `docker push` bị lỗi nhưng `docker build` thành công | Build và registry push là hai giai đoạn khác nhau. | Kiểm tra auth/TLS/network/quota, không tuyên bố release thành công. |
| Registry có tag nhưng máy remote không pull được | Credentials/network/TLS của **node đó** khác máy phát hành. | Kiểm tra đúng Docker Engine, context, IAM và firewall tới registry. |
| Pull image đa nền tảng nhưng chạy `exec format error` | Binary sai CPU/ABI hoặc runtime không hỗ trợ. | Kiểm tra platform và binary, không chỉ image tag; test trên node đích. |
| Disk registry đầy dù đã gỡ tag | Blob còn tham chiếu hoặc cần garbage collection. | Dùng retention/GC theo product và kiểm tra khả năng rollback trước khi dọn. |
| Registry lab trên `localhost` không truy cập từ remote Docker context | `localhost` của daemon khác với laptop. | Dùng lab local; production dùng endpoint TLS/DNS được phép. |

### Trình tự điều tra có bằng chứng

1. **Tên image chính xác chưa?** Xác định registry host/port, namespace, repository và tag/digest.
2. **Đúng Docker Engine chưa?** `docker context show`, `docker info`, kiểm tra CI builder.
3. **Registry có đang phục vụ không?** Kiểm tra DNS, TLS, `/v2/` endpoint và logs server.
4. **Quyền đã đúng chưa?** Registry credentials, token scope, RBAC và repository visibility.
5. **Image thật sự đã push chưa?** `docker buildx imagetools inspect` hoặc API của registry.
6. **Platform có đúng không?** Kiểm tra manifest/index, binary, thử chạy trên node đích.
7. **Node đã triển khai đúng digest chưa?** Pull trên node, inspect container, smoke test/logs.

Không bắt đầu bằng cách cấp quyền admin toàn registry hoặc tắt TLS nếu chưa chứng minh đó là nguyên nhân.

## 19. Case study: CI báo build xanh, staging vẫn pull lỗi

Một nhóm dùng Docker Hub cho base image và registry riêng `registry.example.org` cho image backend. CI báo “Build succeeded”, nhưng deployment staging ghi:

~~~text
manifest unknown
~~~

**Quan sát:**

1. CI build thành công image local `api:ci-482`.
2. Pipeline đã tag `registry.example.org/team/api:1.4.2` nhưng không có bước push được xác nhận.
3. Staging pull đúng `registry.example.org/team/api:1.4.2` và registry trả `manifest unknown`.
4. Người vận hành kiểm tra `docker image ls` trên CI runner thấy image, tưởng image đã phát hành.

**Phân tích:** `docker image tag` chỉ tạo tên local. Registry chưa có manifest/tag vì bước `docker push` chưa thành công hoặc không được chạy. Sửa đúng phải bổ sung push trong release job được cấp quyền, kiểm tra digest/manifest tại registry sau push, rồi mới cho staging deploy.

**Quy trình được cải thiện:**

~~~text
Source commit
  -> Build + unit/integration test
  -> Scan / kiểm tra SBOM, policy và nguồn
  -> Gắn release tag hoặc commit tag
  -> Push registry (fail pipeline nếu lỗi)
  -> Xác minh digest/platform từ registry
  -> Staging pull đúng digest + smoke test
  -> Phê duyệt production
  -> Production pull đúng digest + quan sát runtime
~~~

Nếu registry có tag đúng nhưng staging vẫn thất bại, bước tiếp theo không phải build lại ngay: cần phân biệt `401/403`, TLS, DNS/port, `429` và platform. Tên lỗi và timeline xác định tầng cần sửa.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Sau `docker build -t team/api:1.0 .`, repository trên Docker Hub có tự xuất hiện image không?

*Gợi ý:* Không. Build tạo image trong đích output builder/image store; phải có bước push được phép và xác minh registry.

**Câu 2.** Vì sao `docker image tag api:ci myorg/api:1.0` không làm image đã hiện diện trên Hub?

*Gợi ý:* Tag chỉ tạo thêm tham chiếu local. `docker push myorg/api:1.0` mới chuyển nội dung/manifest lên registry.

**Câu 3.** `docker push` đã hoàn tất trên CI runner. Có nghĩa production đã chạy image mới chưa?

*Gợi ý:* Chưa. Production còn phải pull đúng tham chiếu/digest, tạo hoặc recreate container và vượt qua kiểm tra sức khỏe.

**Câu 4.** Một image tag đa nền tảng có hai manifest AMD64/ARM64. Hai host pull cùng tag có bắt buộc nhận cùng binary không?

*Gợi ý:* Không. Mỗi platform thường có binary/config/layers riêng qua image index.

**Câu 5.** Bạn thấy `429 Too Many Requests` khi pull Docker Hub. Có nên kết luận image không tồn tại không?

*Gợi ý:* Không. Cần kiểm tra giới hạn sử dụng/throttling và chính sách tài khoản, không nhầm với `manifest unknown`.

**Câu 6.** `docker login registry.example.org/team/api` có đúng server address không?

*Gợi ý:* Không. Đăng nhập theo hostname/port của registry, không kèm repository path.

**Câu 7.** Vì sao một registry chỉ chạy HTTP trên `127.0.0.1` có thể phù hợp lab nhưng không phù hợp production?

*Gợi ý:* Lab giới hạn loopback; production cần TLS, authentication, authorization, network controls, backup và giám sát.

**Câu 8.** Xóa image local bằng `docker image rm` có xóa manifest trong private registry không?

*Gợi ý:* Không. Image store của daemon khác với registry server; deletion/retention của registry là một quy trình riêng.

**Câu 9.** Digest xác định nội dung. Vậy pin digest có chứng minh image không chứa lỗ hổng bảo mật không?

*Gợi ý:* Không. Cần xác thực nguồn gốc, quét lỗ hổng, chữ ký/provenance và quản lý bản vá.

**Câu 10.** Tại sao token production pull không nên có quyền push và delete repository?

*Gợi ý:* Nguyên tắc quyền tối thiểu: workload chỉ cần đọc image để khởi chạy, không cần sửa/xóa artifact phát hành.

## 21. Checklist triển khai luồng phân phối image

- [ ] Xác định registry nào dùng cho base image, image build nội bộ và image production.
- [ ] Tên repository có đủ registry host/port/namespace; không nhầm Docker Hub với registry riêng.
- [ ] Quyền tạo repository, public/private và IAM/RBAC được cấu hình đúng.
- [ ] CI dùng token/service identity có quyền tối thiểu; không hardcode password hoặc token.
- [ ] Image đã được kiểm thử, scan và xác minh theo chính sách trước khi push.
- [ ] Push là bước rõ ràng trong pipeline, lỗi push làm release thất bại.
- [ ] Sau push, image digest và platform manifests được kiểm tra **tại registry**.
- [ ] Deployment dùng tag/digest có chính sách tái lập, rollback và kiểm soát immutability.
- [ ] Docker Engine ở từng node có TLS trust, DNS/network và quyền pull phù hợp.
- [ ] Registry production có TLS, authorization, backup, retention, monitoring và khả năng phục hồi.
- [ ] Cache builder/mirror được phân biệt với repository image phát hành.
- [ ] Đã kiểm tra container thực sự dùng image digest mong muốn và ứng dụng chạy khỏe.

## 22. Tổng kết

Trong Docker, **registry là mắt xích phân phối** giữa nơi build và nơi chạy ứng dụng. Docker Hub mang lại dịch vụ chia sẻ image quy mô lớn; registry riêng giúp tổ chức kiểm soát vị trí lưu trữ, quyền truy cập và quy trình phát hành theo nhu cầu. Dù lựa chọn mô hình nào, quá trình đúng vẫn là **build → kiểm thử → tag → đăng nhập/cấp quyền → push → xác minh digest và platform → pull → triển khai → kiểm tra runtime**.

Đừng đánh đồng **image local với image đã được push**, **tag với digest**, **repository private với image an toàn**, hoặc **cache build với image phát hành**. Khi chủ động tách những ranh giới này và dùng TLS, IAM, pin digest, scan cùng monitoring, đội ngũ có thể vận hành luồng Dockerfile/BuildKit/Compose ổn định hơn và kiểm toán được nguồn gốc container đang chạy.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker Hub repositories](https://docs.docker.com/docker-hub/repos/): quản lý namespace, repository và quyền truy cập.
- [Docker Docs — Create a Docker Hub repository](https://docs.docker.com/docker-hub/repos/create/): tạo repository public/private.
- [Docker Docs — Docker Hub pull usage and limits](https://docs.docker.com/docker-hub/usage/pulls/): quy định pull rate và cách phân biệt lỗi.
- [Docker Docs — docker login](https://docs.docker.com/reference/cli/docker/login/): xác thực, credential helper và `--password-stdin`.
- [Docker Docs — docker image tag](https://docs.docker.com/reference/cli/docker/image/tag/): đặt tham chiếu local và chỉ rõ registry.
- [Docker Docs — docker image push](https://docs.docker.com/reference/cli/docker/image/push/): chuyển image lên registry.
- [Docker Docs — docker image pull](https://docs.docker.com/reference/cli/docker/image/pull/): lấy image từ registry, tag/digest và platform.
- [Docker Docs — Buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): kiểm tra image index/manifest tại registry.
- [CNCF Distribution — Deploy a registry server](https://distribution.github.io/distribution/about/deploying/): local registry, TLS, authentication và storage.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): mô hình API và cách phân phối OCI artifacts.
