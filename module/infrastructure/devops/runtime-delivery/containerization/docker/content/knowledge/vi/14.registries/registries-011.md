# Trao đổi image ngoại tuyến bằng save/load và kiểm tra nền tảng

## 1. Khi nào cần trao đổi Docker image mà không có registry trực tuyến?

Trong hệ thống thông thường, máy chủ có thể dùng `docker pull` để tải image từ registry. Nhưng một số môi trường **air-gapped** không có kết nối Internet, mạng sản xuất bị cô lập, đường truyền registry bị gián đoạn hoặc doanh nghiệp phải kiểm duyệt artifact trước khi đưa vào vùng mạng bảo mật. Khi đó, có thể chuẩn bị image trên máy có quyền truy cập registry, **đóng gói thành tệp archive**, chuyển qua kênh được phê duyệt rồi nạp image vào Docker Engine tại nơi đích.

Hai lệnh cốt lõi:

```bash
docker image save -o images.tar ten-image:tag
docker image load -i images.tar
```

`docker image save` xuất **image** đã có trong image store của Docker Engine thành một archive. `docker image load` nhập archive ấy vào image store của Docker Engine đích. Đây là cơ chế **chuyển artifact**, không tự chạy container, không chuyển volume đang chứa dữ liệu và không tạo registry.

Bài thuộc chương **Registry** trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Ngoài kiến thức Docker Engine, image/layer, Dockerfile/BuildKit và Compose, việc trao đổi image ngoại tuyến còn đòi hỏi xác định **nền tảng đích** (`linux/amd64`, `linux/arm64`...), bảo vệ nguồn gốc image, kiểm tra digest, kiểm soát tài nguyên lưu trữ và xử lý lỗi triển khai.

Sau bài học, bạn sẽ có thể:

1. Phân biệt `docker image save/load` với `docker export/import`, `pull/push` và xuất artifact bằng Buildx.
2. Chuẩn bị image có **đúng OS/architecture/variant** cho Docker Engine trong mạng cô lập.
3. Tạo archive từ một hoặc nhiều tag, nén tệp khi phù hợp và hiểu nội dung/giới hạn của archive.
4. Chuyển file an toàn, xác minh checksum file và tránh xung đột tag ở máy đích.
5. Nạp image, so sánh Image ID và metadata nền tảng, rồi chạy thử có kiểm soát.
6. Biết khi nào có thể dùng `--platform` cho `save`/`load`, và vì sao nó không tạo ra biến thể image chưa có.
7. Thiết kế quy trình air-gap có thể audit, phù hợp cho CI/CD, registry nội bộ và bảo mật chuỗi cung ứng.

> **Phạm vi:** Ví dụ chủ yếu dành cho Linux containers. Docker CLI, Docker Engine và image store có những khác biệt phiên bản về hỗ trợ nhiều platform và các cờ `--platform` của `save/load`. Hãy kiểm tra `docker image save --help` và `docker image load --help` trên phiên bản thực tế. Không chạy lệnh xóa hoặc thao tác registry sản xuất chỉ để thử bài học.

## 2. Nguyên lý save/load: đóng gói rồi nạp lại image store

Quy trình ngoại tuyến điển hình:

```mermaid
flowchart LR
    Registry["Registry có kết nối"] -->|docker pull| Source["Docker Engine nguồn\nImage + config + layers"]
    Source -->|docker image save| Tar["Tệp archive .tar\nvà checksum/metadata"]
    Tar -->|Kênh chuyển giao được duyệt| Airgap["Mạng cô lập"]
    Airgap -->|docker image load| Dest["Docker Engine đích\nImage store"]
    Dest -->|docker run / Compose| Container["Container chạy từ image đã nhập"]
```

Trong một image archive do `docker image save` tạo ra, thường có **metadata image**, các lớp filesystem và thông tin tham chiếu/tag được lưu bởi Docker. Archive không phải bản sao của tất cả dữ liệu runtime trên máy nguồn.

| Thành phần | Có được save/load image chuyển không? | Giải thích |
| --- | --- | --- |
| Image config: `CMD`, `ENTRYPOINT`, `ENV`, `USER`... | **Có** | Thuộc cấu hình image |
| Filesystem layers của image | **Có** | Cần để dựng root filesystem của image |
| Repository/tag được lưu trong archive | **Có**, theo tham chiếu có trong archive | Sau load thường khôi phục những tag được đóng gói |
| Image ID / config hash | Nội dung config được giữ | Cùng image config thì Image ID tương ứng không đổi |
| Container đang chạy/đã dừng | **Không** | Container là đối tượng khác image |
| Container writable layer đang thay đổi | **Không** | Không dùng save để backup thay đổi runtime |
| Docker named volumes/bind mounts | **Không** | Cần chính sách sao lưu/khôi phục riêng |
| Docker networks, ports, restart policy runtime | **Không** | Đây là cấu hình khi tạo/chạy container |
| Docker login credentials và registry permissions | **Không** | Không bao gồm trạng thái xác thực registry |
| Registry tag history, manifest signatures, SBOM/referrers | **Không được bảo đảm** | Cần chuyển giao/xác minh các artifact và metadata này riêng |
| BuildKit cache và cache mounts | **Không** | Cache build khác với nội dung image |

### 2.1. File archive không phải là Docker registry

Archive của `docker image save` là **tệp truyền tải**. Nó không khởi chạy HTTP Registry API, không tạo repository được host khác `docker pull` trực tiếp và không tự đồng bộ sang các node khác.

Tương tự, `docker image load` **nạp image vào đúng Docker daemon mà CLI đang kết nối**, không nạp vào mọi Docker host hoặc toàn cluster. Nếu một ứng dụng dùng nhiều node, mỗi node cần truy cập artifact theo một trong hai cách: được load tại chỗ hoặc pull từ **registry nội bộ** phục vụ mạng đó.

### 2.2. Docker save archive và OCI image layout là hai khái niệm liên quan nhưng khác format

Các archive do `docker image save` tạo ra thường được gọi là **Docker image archive**. Khi giải nén để xem bằng công cụ phù hợp, có thể thấy tệp như `manifest.json`, các config JSON và dữ liệu layer, nhưng cấu trúc chi tiết phụ thuộc phiên bản/định dạng xuất.

Trong khi đó, **OCI image layout** có cấu trúc/định dạng riêng, thường sử dụng `oci-layout`, `index.json` và thư mục `blobs/`. Không coi một file `docker save` bất kỳ là OCI layout chỉ vì nó chứa image manifest/config. Các chế độ exporter của Buildx như `type=oci` hoặc `type=docker` cũng có đặc điểm khác nhau.

**Quy tắc thực hành:** archive được tạo bằng `docker image save` nên được thử nhập bằng `docker image load`; nếu dùng exporter/build tool khác, phải xác minh định dạng đầu ra và công cụ nạp phù hợp.

## 3. Phân biệt save/load với export/import, pull/push và Buildx

Đây là nhóm nhầm lẫn quan trọng nhất khi xử lý ảnh Docker ngoại tuyến.

| Cặp thao tác | Đối tượng chính | Khi nào dùng? |
| --- | --- | --- |
| `docker image save` / `docker image load` | **Image**: config, layers, tags | Chuyển image offline giữa Docker Engines |
| `docker container export` / `docker image import` | **Filesystem của container** được xuất thành tar rồi tạo image mới | Tình huống đặc biệt cần snapshot filesystem phẳng |
| `docker pull` / `docker push` | Image artifact qua **registry API** | Đồng bộ bằng mạng và repository có quản lý |
| `docker buildx build --output ...` | Kết quả **build**, có thể chọn OCI/docker archive/registry tùy exporter | Tạo artifact từ source, không phải sao chép mọi image sẵn có |

### 3.1. Vì sao không dùng docker export/import để chuyển image thông thường?

Ví dụ các lệnh **không tương đương** với save/load:

```bash
# Minh họa cú pháp cho một container có thật:
docker container export TEN_CONTAINER -o container-fs.tar
docker image import container-fs.tar ten-image:moi
```

`export` xuất filesystem của container thành dạng snapshot/phẳng, không giữ nguyên toàn bộ cấu trúc image layers, history và cấu hình thực thi như image nguồn. Dữ liệu trên mounted volume cũng không được bảo toàn theo cách một công cụ backup volume phải làm; một mount có thể che dữ liệu tại đường dẫn tương ứng.

`import` tạo một image mới từ filesystem archive, với metadata image không giống bản gốc nếu không tự bổ sung cấu hình. Điều này có thể làm mất `CMD`/`ENTRYPOINT` và khiến người học gặp lỗi khi chạy container. **Để chuyển image phục vụ triển khai, ưu tiên `save/load`.**

### 3.2. Vì sao không chỉ dùng docker push/pull?

`push/pull` là cơ chế chuẩn khi có registry. Nhưng nó cần endpoint registry reachable, quyền truy cập và chính sách mạng phù hợp. Với môi trường air-gapped không thể truy cập registry nguồn, `save/load` là lựa chọn thiết thực để vận chuyển qua file.

Nếu mạng cô lập có **registry nội bộ**, có thể load image trên một máy có quyền push vào registry đó rồi push nội bộ; các host ứng dụng sau đó pull từ registry nội bộ. Phải quản lý tag/digest và xác thực riêng trong bước publish này.

### 3.3. Buildx --load không giống docker load -i

Cú pháp có vẻ giống nhưng khác ý định:

- `docker buildx build --load ...`: **xuất kết quả một bản dựng** vào Docker image store.
- `docker image load -i image.tar`: **nhập một image archive đã có** vào Docker image store.

Nếu image được Buildx tạo trên builder khác hoặc exporter không tự nạp local image, không thể gọi `docker image save` trên Docker Engine đang thiếu image đó. Cần chọn đúng đầu ra Buildx (`--load`, `--push` hoặc exporter archive phù hợp) trước khi thực hiện bước vận chuyển.

## 4. Preflight: xác định daemon, nền tảng và image nguồn

Trước khi save, phải biết **image sẽ chạy ở đâu**, không chỉ máy đang gõ lệnh.

### 4.1. Kiểm tra Docker context và daemon

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
```

`docker context ls` cho thấy các endpoint Docker mà CLI biết. `docker info` truy vấn daemon được chọn; trên Docker Desktop, daemon Linux có thể nằm trong VM. Nếu Docker CLI kết nối daemon từ xa, image được lấy từ **image store của daemon ấy**.

Ví dụ: laptop ARM64 nhưng Docker context trỏ đến daemon Linux/AMD64. Một lệnh `docker pull` không chỉ định platform thường chọn theo daemon/thiết lập hiện hành, **không phải cứ theo CPU laptop**.

### 4.2. Kiểm tra image đang có và kiến trúc của nó

```bash
docker image ls
docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  alpine:3.21

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  alpine:3.21
```

`.Id` thường là SHA-256 của image config; `.RepoDigests` là những tham chiếu digest registry mà image store đã ghi nhận. **Image ID không đồng nghĩa với registry manifest/index digest.**

Nếu image chưa có local, phải pull trước, hoặc xây image bằng Dockerfile/BuildKit rồi đảm bảo bản build được xuất vào đúng image store cần save. Nếu kết quả lệnh inspect báo `No such image`, đừng tiếp tục save rồi đoán archive chứa image đó.

### 4.3. Kiểm tra các platform mà registry hỗ trợ

Trên máy có quyền truy cập registry và Buildx:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Lệnh này giúp xem registry đang quảng bá image index/manifest nào, danh sách `linux/amd64`, `linux/arm64` hoặc biến thể khác và digest top-level. Nó **không tự tải đầy đủ image layers để chạy**.

Khi mạng đích là air-gapped, bước inspect này phải được làm **trước khi rời vùng mạng có kết nối**, rồi ghi kết quả vào manifest chuyển giao. Nếu chỉ có một tag mutable như `:prod` và không ghi digest, không thể chứng minh máy nguồn và đích dùng cùng release khi tag đã được cập nhật.

### 4.4. Cần biết platform đích trước lúc chọn image

Một số ví dụ:

| Nguồn | Đích | Image cần chuẩn bị |
| --- | --- | --- |
| Máy nguồn AMD64 | Docker Engine Linux/AMD64 | `linux/amd64` |
| Máy nguồn AMD64 | Docker Engine Linux/ARM64 | `linux/arm64`, dù máy nguồn không chạy native ARM64 |
| Docker Desktop macOS ARM64 | Server Linux/AMD64 | `linux/amd64`; không mặc định image ARM64 local chạy native trên server |
| Linux host | Windows containers daemon | **Windows container image** tương thích OS/version, không phải Linux image được đổi tag |

Đối với Windows containers, `os.version` và yêu cầu tương thích host/base image có thể ảnh hưởng; chỉ ghi `windows/amd64` chưa đủ để kết luận chạy được.

**Lưu ý bảo mật:** Nên xem checksum/digest, chữ ký, provenance và kết quả scan của image trước khi đưa vào môi trường cô lập. Air gap là rào cản mạng, không phải cơ chế tự xác thực image.

## 5. Chuẩn bị image nguồn và chọn biến thể phù hợp

### 5.1. Pull đúng OS/architecture trước khi save

Nếu hệ thống đích dùng Linux/AMD64, ngay cả khi Docker daemon nguồn là ARM64, bạn có thể yêu cầu tải biến thể AMD64:

```bash
docker pull --platform linux/amd64 \
  docker.io/library/alpine:3.21
```

Với hệ thống đích Linux/ARM64:

```bash
docker pull --platform linux/arm64 \
  docker.io/library/alpine:3.21
```

`docker pull --platform` chỉ yêu cầu **biến thể đã được registry phát hành**. Nó không biên dịch binary ARM64 thành AMD64, không tạo manifest mới và không cài emulator lên máy nguồn.

Sau khi pull, kiểm tra platform local:

```bash
docker image inspect \
  --format 'os={{.Os}} arch={{.Architecture}} id={{.Id}}' \
  docker.io/library/alpine:3.21
```

Nếu image store hỗ trợ nhiều platform cho cùng reference, thao tác inspect không chỉ rõ platform có thể đọc một biến thể mặc định theo API/công cụ. Ghi nhận kết quả của lần pull và dùng khả năng inspect có chọn platform khi phiên bản hỗ trợ. Không dựa vào một lệnh inspect mơ hồ để kết luận archive đã có đủ AMD64 và ARM64.

### 5.2. Pin artifact theo registry digest trước khi qua air gap

Một tag như `team/api:prod` có thể bị cập nhật. Để một lô artifact offline có thể audit, quy trình nên:

1. Xác định tag/release được phép và image index/manifest digest thực tế trên registry.
2. Kiểm tra các platform trong index, chọn đúng platform mạng đích.
3. Pull đúng tham chiếu và platform; ghi lại Image ID/config, OS/architecture và child manifest digest khi có.
4. Đặt tên **tag nội bộ rõ ràng** cho mục đích chạy, nhưng lưu digest registry gốc **ngoài archive** trong phiếu chuyển giao.
5. Scan và kiểm tra provenance/chữ ký/SBOM theo chính sách trước khi vận chuyển.

Ví dụ cú pháp với digest đã xác minh:

```bash
# Thay <digest-thuc-te> bằng checksum registry thật.
docker pull --platform linux/amd64 \
  registry.example.com/team/api@sha256:<digest-thuc-te>
```

Đây là **mẫu**, không chạy nguyên văn với placeholder. Digest có thể thuộc **index** đa nền tảng hoặc **manifest** một nền tảng; phải xác nhận loại trước khi dùng. Nếu reference trỏ trực tiếp tới manifest ARM64 thì `--platform linux/amd64` không tự tạo manifest AMD64.

### 5.3. Dùng tag riêng khi save

Image pull bằng digest có thể thiếu tag dễ đọc. Trong lab, bạn có thể thêm tên local:

```bash
docker pull --platform linux/amd64 alpine:3.21
docker image tag alpine:3.21 offline-transfer-lab:1.0
```

`docker image tag` không build/push image mới; nó tạo tham chiếu local. Khi save bằng `offline-transfer-lab:1.0`, archive có thể khôi phục tên lab này ở máy nhận, giúp tránh va chạm với các tag được hệ thống khác dùng.

Với production, tag phải có quy tắc quản trị và không thay thế **digest/chứng cứ nguồn gốc**; cùng một tên tag vẫn có thể chỉ các nội dung khác nhau nếu không có kiểm soát.

## 6. Tạo archive bằng `docker image save`

### 6.1. Lưu một image

Sau khi image đã tồn tại trong Docker Engine nguồn:

```bash
docker image save \
  -o offline-transfer-lab-1.0.tar \
  offline-transfer-lab:1.0
```

`-o` hoặc `--output` chỉ định **file xuất**. Nếu không dùng cờ này, Docker ghi archive ra stdout, thường là dữ liệu nhị phân; tránh để nó in trực tiếp lên terminal hoặc luân chuyển qua pipeline xử lý text.

Với Docker CLI kết nối daemon từ xa, dữ liệu image được đọc từ **daemon đã chọn**, nhưng file `-o` được tạo ở **máy chạy CLI** theo quyền ghi và đường dẫn của CLI. Cần biết file nằm ở host nào trước khi chuyển.

```bash
# Linux/macOS:
ls -lh offline-transfer-lab-1.0.tar
```

Nếu export lỗi do image thiếu, hết disk, không có quyền ghi hoặc mất kết nối daemon, đừng coi một file rỗng/chưa hoàn tất là artifact hợp lệ.

### 6.2. Một archive có thể chứa nhiều image

```bash
# Giả định các tham chiếu đã có trong local image store.
docker image save \
  -o approved-images.tar \
  offline-transfer-lab:1.0 \
  alpine:3.21
```

Archive có thể chứa nhiều tag và chia sẻ layer bên trong. Hữu ích để giao một bộ image cho Compose, nhưng file lớn và khó kiểm kê hơn. Với quy trình kiểm soát, hãy **liệt kê tag chính xác**, tránh vô tình lưu thêm nhiều tag ngoài dự kiến khi save theo tên repository không chỉ định tag.

### 6.3. Nén file để vận chuyển

Trên Linux/macOS, có thể tạo tar trước rồi nén riêng:

```bash
docker image save -o offline-transfer-lab-1.0.tar \
  offline-transfer-lab:1.0

gzip -c offline-transfer-lab-1.0.tar \
  > offline-transfer-lab-1.0.tar.gz
```

Hoặc dùng pipeline nhị phân trong shell POSIX:

```bash
docker image save offline-transfer-lab:1.0 \
  | gzip > offline-transfer-lab-1.0.tar.gz
```

**Lưu ý PowerShell 5.1:** Không sao chép máy móc pipeline/redirection nhị phân ở trên, vì một số cơ chế xử lý stdout có thể biến đổi byte. Dùng `docker image save -o ten-file.tar` và công cụ nén xử lý file nhị phân phù hợp; thử `docker image load` trên một Docker Engine kiểm thử trước khi bàn giao.

`.tar` không nén thường dễ tương thích. Nếu dùng `.tar.gz` hoặc định dạng nén khác, hãy xác nhận phiên bản CLI/daemon đích hỗ trợ việc load archive tương ứng.

### 6.4. Chọn platform khi save, nếu công cụ hỗ trợ

Một số phiên bản Docker CLI/daemon có cờ `--platform` cho `docker image save`:

```bash
# Chỉ chạy nếu docker image save --help có --platform
# và image store đã lưu biến thể linux/amd64.
docker image save --platform linux/amd64 \
  -o offline-amd64.tar \
  alpine:3.21
```

Nếu không chỉ định `--platform`, save thông thường xuất những platform variants **đang có trong image store** của các reference được yêu cầu; nó không tự pull mọi platform trên registry. Nếu biến thể đích chưa lưu, lệnh có thể báo thiếu platform.

**Không nhầm:** `docker image save --platform linux/amd64` **không chuyển** binary ARM64 thành AMD64. Nó chỉ lọc/chọn biến thể đã có. Với phiên bản thiếu cờ này, pull đúng platform trước và xác minh image store, hoặc dùng exporter/build pipeline phù hợp.

### 6.5. Archive không thay thế chứng cứ từ registry

Image archive phục vụ khôi phục **cấu hình, layers, tags**. Nó không phải bản sao hoàn chỉnh của registry metadata, chữ ký qua OCI referrers, SBOM, vulnerability reports, attestations hoặc quyền repository.

Sau `docker image load`, `RepoDigests` có thể khác, thiếu hoặc rỗng so với nguồn tùy định dạng/phiên bản; **không tự coi đây là bằng chứng archive đã bị sửa**. Trong manifest chuyển giao bên ngoài archive, nên giữ repository nguồn, index/manifest digest, platform, Image ID, checksum file, build ID, chữ ký và chứng cứ kiểm thử.

Không lấy **SHA-256 của file tar** để thay thế **digest của OCI manifest**. Hai đối tượng khác nhau; nén tar theo cách khác có thể đổi file checksum dù image config/layers bên trong không đổi.

## 7. Chuyển archive ngoại tuyến có kiểm tra toàn vẹn

### 7.1. Tính checksum trên nguồn

```bash
# Linux/macOS:
sha256sum offline-transfer-lab-1.0.tar
```

Trên PowerShell:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\offline-transfer-lab-1.0.tar
```

Ghi kết quả vào phiếu bàn giao. Nếu chuyển `.tar.gz`, hãy tính checksum **của chính file nén được chuyển**, không so checksum tar chưa nén với file nén.

### 7.2. Chuyển theo kênh được phê duyệt

Quy trình tối thiểu:

1. Xác nhận **image source, digest và platform** đã phê duyệt.
2. Quét archive và phương tiện/kênh chuyển theo chính sách bảo mật.
3. Lưu checksum SHA-256, kích thước, thời điểm xuất, người bàn giao và nơi nhận.
4. Chuyển artifact và bằng chứng/phê duyệt theo cơ chế tin cậy phù hợp, tách khỏi khả năng bị thay thế cùng lúc khi cần.
5. Tại đích, tính lại checksum của file nhận và **so sánh trước khi load**.
6. Lưu hồ sơ chuyển giao, phiên bản và kịch bản thu hồi artifact khi phát hiện rủi ro.

Checksum giúp phát hiện file bị thay đổi, nhưng nếu kẻ tấn công thay **cả file lẫn checksum không được xác thực**, bản thân checksum chưa chứng minh nguồn. Cần chữ ký và kênh xác thực phù hợp với mô hình đe dọa của tổ chức.

### 7.3. Kiểm tra dung lượng

Archive có thể lớn, và Docker Engine đích cần không gian cho layer image sau load; không nên chỉ xét kích thước `.tar.gz` đã nén.

```bash
# Linux:
df -h .
docker info --format 'Docker root={{.DockerRootDir}}'
```

`DockerRootDir` là đường dẫn dữ liệu daemon; Docker Desktop có thể đặt nó trong VM. Không dọn cache, images hoặc volumes hàng loạt chỉ để đủ chỗ: kiểm tra đối tượng được sử dụng và chính sách giữ dữ liệu trước.

Nếu file truncated hoặc hết disk, `load` có thể thất bại. Chỉ xác nhận bàn giao thành công sau khi checksum, load và kiểm tra image đều đạt.

## 8. Nạp archive vào Docker Engine đích

### 8.1. Preflight và tránh đè tag cũ

```bash
docker context ls
docker version
docker info --format 'os={{.OSType}} arch={{.Architecture}}'
docker image ls
```

Xác minh daemon OS/architecture khớp platform chuẩn bị. Kiểm kê những tag đã có; `docker image load` có thể nhập tag trùng tên với tag tồn tại, làm **tham chiếu tag cục bộ** thay đổi. Trên máy production, nên kiểm tra archive trong daemon/staging riêng và quản trị release tag trước khi import.

### 8.2. Load từ file tar

```bash
docker image load -i offline-transfer-lab-1.0.tar
```

`-i`/`--input` đọc file trên máy CLI rồi import vào **daemon được kết nối**. Kết quả thường báo image/tag đã load, nhưng định dạng thông báo thay đổi theo CLI/Engine.

### 8.3. Load file nén

Nếu Docker CLI/daemon đích hỗ trợ gzip archive:

```bash
docker image load -i offline-transfer-lab-1.0.tar.gz
```

Nếu có nghi ngờ tương thích, giải nén thành tar bằng công cụ xử lý file của hệ điều hành và nạp bằng `docker image load -i ...tar`. Đừng dùng pipeline text để xử lý file nhị phân.

### 8.4. Chọn platform khi load, nếu có

Trên những phiên bản hỗ trợ `--platform` của `docker image load`:

```bash
# Chỉ chạy nếu docker image load --help có --platform
# và archive chứa biến thể linux/amd64.
docker image load --platform linux/amd64 \
  -i approved-images.tar
```

Cờ chọn một biến thể **đã nằm trong archive**; nó không tạo manifest mới nếu image chỉ có ARM64. Với archive chỉ chứa đúng một biến thể phù hợp, không nhất thiết phải chỉ định platform lúc load.

### 8.5. Xác minh metadata sau load

```bash
docker image ls

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  offline-transfer-lab:1.0

docker image inspect \
  --format 'cmd={{json .Config.Cmd}} entrypoint={{json .Config.Entrypoint}} user={{.Config.User}}' \
  offline-transfer-lab:1.0
```

Nếu nguồn và đích chứa **cùng image config**, Image ID cho biến thể tương ứng phải trùng. Đồng thời kiểm tra OS/architecture, tag, lệnh mặc định, user. Load trả exit code 0 chưa chắc image là đúng release/platform.

### 8.6. Chạy thử khi runtime tương thích

Trên máy Linux/AMD64 hoặc có cơ chế chạy AMD64 phù hợp:

```bash
docker run --rm --platform linux/amd64 \
  offline-transfer-lab:1.0 \
  cat /etc/alpine-release
```

Nếu đích native ARM64, chỉ đổi sang `linux/arm64` khi archive có biến thể ấy. Pull/load một image AMD64 trên ARM64 **có thể thành công** trong khi chạy thất bại nếu thiếu emulator. Với dịch vụ thật còn phải kiểm tra `ENTRYPOINT`, dependency, config, secret, network, volume, healthcheck và quyền.

**Không cần registry online** để chạy image đã load với đầy đủ layers, nếu ứng dụng không phụ thuộc dịch vụ bên ngoài. Nhưng một dịch vụ thật vẫn có thể cần database, queue, DNS hoặc storage; việc offline với registry không có nghĩa offline với toàn bộ dependency.

## 9. Trường hợp khó: một image có nhiều platform trong cùng archive

### 9.1. Phân biệt tag, image ID, manifest digest và platform

Một repository tag có thể trỏ tới **OCI image index** chứa nhiều manifest cho `linux/amd64`, `linux/arm64`. Nhưng image archive chỉ lưu những biến thể mà nguồn **đã có và đã được chọn để export**.

```mermaid
flowchart TD
    Remote["Registry: repo:1.0\nOCI index digest D"] --> M1["Manifest AMD64"]
    Remote --> M2["Manifest ARM64"]
    M1 --> Pull1["Nguồn pull AMD64"]
    M2 --> Pull2["Nguồn pull ARM64"]
    Pull1 --> Store["Docker image store nguồn"]
    Pull2 --> Store
    Store --> Save{"docker image save\nall hoặc --platform"}
    Save --> Archive["Archive đã tạo"]
    Archive --> Load["Docker image load\nmặc định hoặc --platform"]
    Load --> Dest["Image store đích"]
```

Điểm chính: **index trên registry có nhiều platform không bảo đảm archive có nhiều platform**. Nếu máy nguồn mới pull AMD64 vào một image store kiểu truyền thống, save theo tag đó thường chỉ có variant đã được lưu. Với một image store hỗ trợ đa platform, nhiều variant có thể được giữ và xuất cùng lúc. Các cờ `--platform` được hỗ trợ ở phiên bản mới giúp chọn/bỏ qua biến thể, không tạo chúng.

### 9.2. Không phải máy nguồn nào cũng phải chạy được image nó lưu

Máy nguồn AMD64 có thể pull blob ARM64 và đưa vào archive để chuyển cho server ARM64 dù máy nguồn không có emulator. Vì **pull/save** cần xử lý dữ liệu, không cần chạy binary của image.

Ngược lại, **test runtime** ARM64 trên nguồn AMD64 cần runner ARM64, emulator phù hợp hoặc cơ chế cross-architecture khác. Không đánh đồng “pull/save thành công” với “ứng dụng đã được kiểm thử trên platform ấy”.

### 9.3. Khi cần một archive cho cả AMD64 và ARM64

Quy trình nên là:

1. Xác minh registry index có cả hai manifest bằng `docker buildx imagetools inspect`.
2. Chọn Docker image store hoặc phương thức exporter **có khả năng lưu/xuất nhiều platform**.
3. Pull/build các biến thể cần thiết; không dựa vào việc pull lần thứ hai sẽ giữ nguyên biến thể của lần thứ nhất nếu image store không hỗ trợ.
4. Save archive và kiểm tra kết quả export theo các platform thực có.
5. Load thử ở môi trường kiểm thử tương ứng hoặc với cơ chế chọn platform được hỗ trợ.
6. Ghi index digest, child manifest digests, image IDs và checksum archive vào manifest bàn giao.

Nếu hạ tầng không hỗ trợ archive đa platform đáng tin cậy, cách đơn giản và dễ kiểm soát là **tạo riêng một archive cho AMD64 và một archive cho ARM64**, ghi rõ tên file và platform đích. Không làm cho cả hai archive có cùng tên tag trên cùng một daemon rồi mặc định biến thể tự đồng tồn tại.

### 9.4. Những gì không được suy ra từ --platform

| Cách nghĩ sai | Cách hiểu đúng |
| --- | --- |
| `docker save --platform linux/arm64` sẽ biên dịch lại binary | Cờ chỉ chọn biến thể **đã có** |
| `docker load --platform linux/amd64` chuyển ARM64 thành AMD64 | Không; archive phải **chứa** biến thể AMD64 |
| `docker run --platform linux/amd64` là đủ trên host ARM64 | Runtime còn cần khả năng chạy binary AMD64 |
| Index digest giữ nguyên nghĩa là Image ID mọi platform giống nhau | Image config khác platform có thể có Image ID khác |
| Pull một tag trên mạng rồi save luôn toàn bộ index | Archive thường chỉ chứa những variant được store hỗ trợ và đã có local |
| Archive không có RepoDigests sau load nghĩa là đổi image | RepoDigests không phải metadata chắc chắn được giữ trong save/load; kiểm tra Image ID + checksum và provenance |

## 10. Lab hoàn chỉnh: mô phỏng chuyển image offline trên một máy

Bài lab này mô phỏng vai trò **máy nguồn** và **máy đích** trên cùng Docker Engine để kiểm tra đúng cặp `save/load`. Trong hệ thống thật, hai bước nằm ở **hai máy/daemon khác nhau**, và file tar được chuyển bằng kênh được cho phép.

**Điều kiện:** Docker Engine có quyền pull `alpine:3.21`, còn đủ dung lượng và image tag `offline-transfer-lab:1.0` chưa thuộc ứng dụng khác. Chỉ thực hiện xóa **tag lab tự tạo**, không xóa image đang được sử dụng.

### Bước 1 — Xác định platform muốn chuẩn bị

```bash
docker context ls
docker info --format 'os={{.OSType}} arch={{.Architecture}}'

# Ở lab này chọn Linux/AMD64 làm ví dụ.
docker pull --platform linux/amd64 alpine:3.21
```

Nếu Docker host thực tế là ARM64 và muốn **chạy smoke test native**, thay `linux/amd64` bằng `linux/arm64` ở các bước chọn platform. Trước khi sửa, xác nhận registry có biến thể tương ứng.

### Bước 2 — Gắn tag riêng và ghi Image ID của nguồn

```bash
docker image tag alpine:3.21 offline-transfer-lab:1.0

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  offline-transfer-lab:1.0

docker image inspect \
  --format 'tags={{json .RepoTags}} digests={{json .RepoDigests}}' \
  offline-transfer-lab:1.0
```

Ghi lại Image ID và platform thực tế vào kết quả lab. Hai tham chiếu `alpine:3.21` và `offline-transfer-lab:1.0` trỏ đến cùng image config tại thời điểm tag.

### Bước 3 — Xuất image thành tar

```bash
docker image save -o offline-transfer-lab-1.0.tar \
  offline-transfer-lab:1.0
```

Chỉ xuất tag lab; không đụng tới tag hệ thống khác. File tar được tạo trong thư mục làm việc của **Docker CLI**.

### Bước 4 — Tính checksum file

```bash
# Linux/macOS:
sha256sum offline-transfer-lab-1.0.tar
```

Ghi checksum và kích thước file. Với hai máy thật, bước này thực hiện ở nguồn; tại đích tính lại sau khi copy file. Kiểm tra trùng checksum để phát hiện hư hỏng hay thay đổi file trong quá trình truyền.

### Bước 5 — Bỏ riêng tag lab để mô phỏng máy đích chưa có image

Chỉ trong **máy lab**, và chỉ khi không có container quan trọng nào dùng tag lab:

```bash
docker image rm offline-transfer-lab:1.0

# Tham chiếu gốc vẫn có thể tồn tại.
docker image inspect --format '{{.Id}}' alpine:3.21
```

Lệnh `docker image rm offline-transfer-lab:1.0` nhằm bỏ alias tự tạo, không phải lệnh xóa toàn bộ image/layers. Nếu tag còn được container sử dụng, **không ép xóa**; có thể dùng Docker Engine/VM lab thứ hai để kiểm tra nạp thay vì xóa alias.

### Bước 6 — Nạp lại tar đã xuất

```bash
docker image load -i offline-transfer-lab-1.0.tar

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  offline-transfer-lab:1.0
```

So sánh Image ID và OS/architecture với giá trị tại bước 2. Khi round-trip thành công với cùng image config, Image ID phải tương ứng. Không yêu cầu `RepoDigests` sau load phải giống hệt metadata registry ở nguồn.

### Bước 7 — Chạy thử khi tương thích platform

Nếu đã chọn đúng biến thể native của Docker Engine:

```bash
docker run --rm \
  offline-transfer-lab:1.0 \
  sh -c 'echo "image loaded"; cat /etc/alpine-release'
```

Không chạy nếu biến thể image không tương thích runtime và chưa có emulator phù hợp; bản thân bài lab vẫn có thể hoàn tất bằng các kiểm tra metadata. Lệnh thử không cần quyền mạng tới registry nếu image đã load hoàn chỉnh.

### Bước 8 — Dọn đúng đối tượng lab

```bash
docker image rm offline-transfer-lab:1.0
```

File `offline-transfer-lab-1.0.tar` là bản lưu ngoài Docker image store; chỉ xóa nó bằng thao tác quản lý file của máy lab khi đã chắc chắn không còn nhu cầu bàn giao. Không xóa `alpine:3.21` nếu đang được dùng cho bài tập hoặc ứng dụng khác.

### Tách lại thành hai host khi triển khai thật

| Máy nguồn có mạng | Máy đích air-gapped |
| --- | --- |
| Inspect registry index/digest | Xác nhận daemon OS/architecture |
| Pull đúng platform và scan | Nhận thông tin approval/checksum |
| Gắn tag release và save archive | Nhận tar qua kênh được phê duyệt |
| Tính checksum và lập phiếu bàn giao | Tính lại checksum trước load |
| Chuyển archive + metadata | Load vào Docker Engine đã chọn |
| Giữ bản release/bằng chứng | Inspect Image ID, platform, smoke test |

Đây là **hai phạm vi tin cậy khác nhau**. Không tự dùng cùng Docker context cho cả hai rồi nghĩ đã chuyển artifact qua air gap.

## 11. Sử dụng image đã load trong Compose hoặc registry nội bộ

### 11.1. Compose có thể dùng image local mà không pull từ Internet

Ví dụ `compose.yaml` dành riêng cho một bài kiểm tra ngắn:

```yaml
services:
  alpine-check:
    image: offline-transfer-lab:1.0
    pull_policy: never
    command: ["cat", "/etc/alpine-release"]
```

`pull_policy: never` yêu cầu Compose chỉ dùng image đã có local, trên những phiên bản Compose hỗ trợ tùy chọn này. Nó giúp tránh vô tình cố tải image từ registry khi môi trường cô lập.

```bash
docker compose config
docker compose run --rm alpine-check
```

Bài lab này tạo container chạy một lệnh rồi thoát, **không phải dịch vụ lâu dài**. Nếu Compose CLI quá cũ không hỗ trợ `pull_policy`, phải kiểm tra khả năng tương thích và cách tắt pull phù hợp với phiên bản đang dùng. Khi chạy trên nhiều host, mỗi host cần image trong daemon riêng hoặc có registry nội bộ được phép truy cập.

**Lưu ý:** Tên image trong Compose phải **khớp tag đã load**. Nếu Compose trỏ tới `registry.example.com/team/api:1.0` nhưng archive chỉ khôi phục `offline-transfer-lab:1.0`, Docker có thể báo không có image phù hợp hoặc cố pull khi policy cho phép. Hãy quản lý tên/phiên bản cẩn thận thay vì phụ thuộc tìm image theo Image ID một cách ngầm định.

### 11.2. Load không đồng nghĩa publish vào registry nội bộ

Nếu doanh nghiệp có registry phục vụ mạng air-gapped, quy trình có thể là:

1. Load image trên máy có quyền **đẩy vào registry nội bộ**.
2. Đặt tag theo tên registry/repository nội bộ.
3. Push qua network nội bộ được phê duyệt.
4. Các node khác pull bằng **tên và digest được registry nội bộ phát hành**, theo chính sách xác thực và TLS của tổ chức.

Ví dụ **cú pháp minh họa, không chạy nếu chưa có registry/quyền đẩy**:

```bash
docker image tag offline-transfer-lab:1.0 \
  registry.internal.example:5000/team/alpine-lab:1.0

docker image push \
  registry.internal.example:5000/team/alpine-lab:1.0
```

`registry.internal.example:5000` là endpoint giả định; tổ chức phải cung cấp registry thật, CA/certificate, quyền truy cập và chính sách trust. Không tắt TLS verification hoặc cấu hình insecure registry tùy tiện để khắc phục lỗi kết nối.

Một lần push vào registry nội bộ có thể tạo hoặc quảng bá **manifest digest ở registry đó**; không tự giả định mọi digest metadata từ nguồn được tái hiện y hệt sau quá trình save/load/retag/push. Ghi lại digest của artifact cuối được publish nếu muốn deploy pin digest.

### 11.3. Docker run/Compose chỉ lấy image, không di chuyển dữ liệu ứng dụng

`docker image load` không khôi phục database, named volume, bind mount, network hay secret của workload cũ. Nếu ứng dụng cần các thứ này, deployment air-gapped phải có quy trình riêng cho:

- Dữ liệu bền vững và backup/restore.
- Config/env/secrets quản lý ngoài image.
- Image của **mọi dịch vụ phụ thuộc** cần khởi chạy, kể cả sidecar/agent.
- DNS, network, certificates, cổng và chính sách bảo mật.
- Runtime healthcheck, rollback và kiểm soát version schema.

Container được tạo từ image đúng nhưng thiếu volume hoặc secret vẫn có thể khởi động lỗi. Đừng sửa `CMD`/`ENTRYPOINT` hoặc ép restart vô hạn trước khi kiểm tra phụ thuộc.

## 12. Bảo mật, toàn vẹn và khả năng truy vết của gói offline

### 12.1. Kiểm tra đúng loại hash

Một lô image air-gapped có thể có ba lớp định danh:

| Thông tin | Hash của đối tượng nào? | Dùng để làm gì? |
| --- | --- | --- |
| SHA-256 của `offline-images.tar` | **Toàn bộ bytes file archive** | Phát hiện file hỏng/thay đổi trong quá trình chuyển |
| Image ID `sha256:...` | **Image configuration JSON** | Đối chiếu config image đã load với nguồn |
| `repository@sha256:...` | **Image manifest hoặc OCI index** trên registry | Pin artifact đã publish, kiểm tra biến thể/release |

Các giá trị này **không cần và thường không giống nhau**. Hash file tar còn phụ thuộc cách tạo/nén archive; hash manifest/image config định danh đối tượng nội dung bên trong hệ sinh thái image.

Không nên công bố rằng “checksum file khớp nên image đã được phê duyệt” nếu không có hồ sơ ràng buộc checksum đó với release/artifact được phê duyệt và không có cơ chế xác thực hồ sơ.

### 12.2. Chuyển cả chứng cứ, không chỉ tệp tar

Một gói bàn giao dành cho production nên bao gồm hoặc liên kết đáng tin cậy tới:

- **Nguồn:** registry/repository, tag, digest index/manifest được xác minh.
- **Nền tảng:** OS, architecture, variant và những image cụ thể cần cho từng máy đích.
- **Nội dung:** danh sách image và Image ID cho từng platform, kích thước archive, file checksum.
- **Build provenance:** source commit, build pipeline, builder, thời điểm phê duyệt.
- **Bảo mật:** SBOM, kết quả scan/chính sách, chữ ký hoặc attestation và trạng thái xác minh.
- **Vận hành:** người bàn giao/nhận, ngày chuyển, cách chạy, smoke test, dự phòng và rollback.
- **Tính sẵn có:** nơi lưu giữ các archive cũ và chính sách retention khi cần khôi phục sự cố.

Chữ ký hoặc provenance liên quan đến registry artifact không tự xuất hiện từ `docker image load`. Nếu cần verification trong vùng air-gapped, phải chuyển cả chứng cứ và trust root/public key được quản lý, đồng thời kiểm tra bằng công cụ và chính sách được tổ chức cho phép.

### 12.3. Archive là dữ liệu không tin cậy cho đến khi được xác minh

Image có thể chứa binary độc hại hoặc dependency lỗi dù checksum đúng. Tệp tar từ nguồn không rõ có thể làm tăng rủi ro khi được parse/load, và image đã load có thể được chạy với quyền cao nếu người dùng vô ý. Biện pháp phòng ngừa:

1. Chỉ nhận image/archives từ nguồn được cho phép và có bản phê duyệt.
2. Xác minh checksum qua kênh tin cậy; kiểm tra chữ ký/provenance nếu chính sách yêu cầu.
3. Scan image và lưu SBOM/đánh giá lỗ hổng ngay khi còn môi trường có dữ liệu cập nhật.
4. Dùng daemon/staging cô lập để thử load và smoke test khi có thể.
5. Không chạy image không tin cậy với `--privileged`, mount Docker socket hoặc bind mount thư mục nhạy cảm.
6. Bảo vệ file archive khi vận chuyển/lưu trữ bằng quyền truy cập và mã hóa theo yêu cầu. **Checksum không cung cấp bảo mật nội dung**.
7. Thiết lập chu kỳ phát hành bản vá mới, kể cả ở môi trường offline; air gap không loại bỏ CVE mới được phát hiện sau khi triển khai.

### 12.4. Không nhầm image metadata với bí mật ứng dụng

`docker image save` có thể mang theo `ENV`, lịch sử image, tệp đã `COPY` và các layers xây dựng. Nếu Dockerfile đã đưa mật khẩu/token vào `ENV` hoặc ghi secret vào layer, secret đó **có thể có mặt trong archive**. Gỡ một file ở layer sau không chắc loại nội dung khỏi layer trước.

Dùng BuildKit secrets cho bước build cần credential, quản lý runtime secrets bằng cơ chế được phê duyệt và kiểm tra image trước khi chia sẻ. Không dùng `ARG`/`ENV` như kho lưu giữ secret an toàn.

## 13. Xử lý lỗi khi save, chuyển giao và load

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| `No such image` khi save | Tag/ID chưa có trong daemon đang kết nối | Kiểm tra `docker context ls`, `docker image ls` và pull/build đúng image |
| Image có trên host A nhưng save ở CLI trỏ host B không thấy | Docker context/daemon khác | Xác định endpoint nguồn, không suy từ máy đang gõ lệnh |
| Lệnh save báo không ghi được file | Thiếu quyền thư mục, thiếu disk, đường dẫn sai | Kiểm tra đường dẫn/permissions/dung lượng của máy CLI |
| Archive nhỏ bất thường hoặc load báo `unexpected EOF` | File chuyển bị cắt hoặc archive hỏng | So SHA-256, kiểm tra kích thước, tạo lại và chuyển lại |
| `invalid tar header` hoặc `invalid tar` | File không phải Docker save archive, hỏng hoặc dùng sai exporter/format | Xác định cách archive được tạo, dùng đúng công cụ nhập |
| Load báo `no space left on device` | Docker data root hoặc filesystem liên quan thiếu chỗ | Kiểm tra dung lượng Docker daemon, không prune/xóa dữ liệu ngoài phạm vi |
| Cờ `--platform` của save/load không được nhận | CLI/daemon hiện tại chưa hỗ trợ | Xem `docker image save --help`/`load --help`; chọn quy trình tương thích |
| `requested platform ... not found` | Image store/archive không có biến thể yêu cầu | Inspect registry index, pull đúng platform, xác minh archive |
| Load xong `RepoDigests=[]` | Archive không giữ đủ metadata digest registry | So checksum file, Image ID và hồ sơ digest/phê duyệt |
| Load xong tag trỏ nội dung ngoài dự kiến | Archive có tag trùng tên hoặc bàn giao không được kiểm kê | Kiểm kê tag trước load, dùng tên release riêng, kiểm tra Image ID |
| `docker run` báo `exec format error` | Image/binary không phù hợp CPU/OS, không có môi trường thực thi tương thích | Kiểm tra `.Os`/`.Architecture`, ELF/entrypoint, native runtime/emulation |
| Docker Compose cố pull dù đã load | Tên image khác tag local, pull policy hoặc daemon khác | `docker image ls`, `docker compose config`, kiểm tra service image và context |
| Container chạy rồi lỗi config | Thiếu env, secret, volume, database, port hoặc network | Kiểm tra `docker logs`, `docker inspect` và deployment config |
| Registry nội bộ không thấy image vừa load | Load vào Docker daemon, **chưa push registry** | Tag theo registry nội bộ và push có quyền/TLS, rồi ghi digest mới |
| Registry auth/TLS lỗi khi publish | Credentials, CA trust, hostname hoặc firewall sai | Kiểm tra cấu hình registry và chứng chỉ; không hạ chuẩn bảo mật tùy tiện |
| Hai host có Image ID khác dù cùng release | Multi-platform config khác hoặc image thực sự khác | So index digest, child manifest/platform và checksum/archive metadata |

### 13.1. Quy trình chẩn đoán tuần tự

**Bước 1 — Xác định đúng Docker daemon và image:**

```bash
docker context ls
docker version
docker image ls
docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  TEN_IMAGE
```

Thay `TEN_IMAGE` bằng reference đã có. Nếu `inspect` báo không tìm thấy image, quay lại kiểm tra pull/build/load thay vì tiếp tục chạy container.

**Bước 2 — Kiểm tra file chuyển giao:**

```bash
# Linux/macOS:
ls -lh approved-images.tar
sha256sum approved-images.tar
```

So sánh checksum với phiếu bàn giao. Với PowerShell, dùng `Get-FileHash -Algorithm SHA256`. Không thay file bằng một archive mới cùng tên mà không ghi nhận lại checksum và release.

**Bước 3 — Kiểm tra định dạng, platform và dung lượng:** xác nhận archive tạo bằng `docker image save`, daemon target có OS/architecture phù hợp, image store/archive có variant cần thiết, Docker data root đủ chỗ.

**Bước 4 — Thử load trên môi trường được phép và đọc metadata:**

```bash
docker image load -i approved-images.tar

docker image inspect \
  --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  TEN_IMAGE
```

Lệnh `TEN_IMAGE` phải được thay bằng tag thực được archive khôi phục. Không giả định tên file tar đồng thời là tên image: một archive có thể chứa nhiều image và tag.

**Bước 5 — Smoke test và theo dõi:** chỉ chạy image khi platform có runtime phù hợp; xem log/exit code/health và phụ thuộc. Nếu lỗi phát sinh sau khởi động, đó không nhất thiết là lỗi của `save/load`.

### 13.2. Những trường hợp không nên tự “sửa nhanh”

- **Không** thêm `--privileged` chỉ vì container ngoại tuyến không chạy.
- **Không** tắt TLS verification của registry nội bộ để né lỗi chứng chỉ.
- **Không** xóa cache/volumes/hàng loạt image chỉ để nhường chỗ cho một archive.
- **Không** giả mạo tag `arm64` trên binary AMD64 rồi coi như đã tạo biến thể mới.
- **Không** lấy SHA-256 của tar làm manifest digest và dùng `repository@<tar-checksum>` để pull.
- **Không** coi checksum file đúng là đủ để bỏ qua scan/chữ ký/provenance.

## 14. Bài tập tình huống, câu hỏi tự kiểm tra và checklist

### 14.1. Tình huống A — Nguồn AMD64, đích ARM64 không có Internet

Máy chuẩn bị artifact dùng Linux/AMD64, server air-gapped dùng Linux/ARM64. Registry công khai chứa một image index có cả AMD64 lẫn ARM64.

Hãy mô tả từng bước: inspect index, pull ARM64 trên máy nguồn dù nguồn không chạy ARM64 native, save biến thể đã có, tính checksum, chuyển file, load trên daemon ARM64, kiểm tra `.Architecture` và chạy smoke test. Giải thích vì sao **không cần chạy ARM64 binary ở máy nguồn chỉ để save**, nhưng phải test runtime ở nơi phù hợp.

### 14.2. Tình huống B — Load thành công nhưng Compose lại cố truy cập registry

Archive chứa tag `offline-transfer-lab:1.0`, nhưng Compose khai báo `registry.example.com/team/api:1.0`. Đích không có Internet.

Hãy xác định nguyên nhân có thể: tag không khớp, service pull policy, Docker context đang trỏ daemon khác hoặc image chưa được load. Đề xuất đặt tag đúng theo kế hoạch (không làm thay đổi nội dung image) và chọn pull policy phù hợp, sau đó đọc lại `docker compose config`.

### 14.3. Tình huống C — Cùng image nhưng RepoDigests rỗng

Máy nguồn ghi được registry index digest D, Image ID C. Sau khi save/load, máy đích có cùng Image ID C nhưng `RepoDigests=[]`.

Có thể kết luận file hỏng không? **Không đủ cơ sở**. Cần so checksum archive nguồn/đích, đọc config/Image ID của biến thể, đối chiếu hồ sơ manifest/index digest, chữ ký và quá trình xuất/nhập. RepoDigests không phải metadata được bảo đảm khôi phục giống hệt registry.

### 14.4. Tình huống D — Một archive, hai kiến trúc

Một nhóm muốn chuyển **một** file tar cho hai máy AMD64 và ARM64. Máy nguồn dùng image store không giữ được hai biến thể của cùng tag một cách tiện lợi.

Hãy so sánh hai phương án: (a) chuyển sang image store/exporter hỗ trợ multi-platform, xác minh archive chứa cả hai variant; (b) tạo hai archive riêng, đặt tên/manifest bàn giao rõ platform. Vì sao chỉ chạy `docker image save -o all.tar repo:tag` không chứng minh file có đủ mọi biến thể trên registry?

### 14.5. Câu hỏi tự kiểm tra

1. `docker image save` và `docker image load` thao tác lên image hay container?
2. Vì sao `docker container export`/`docker image import` không thay thế tốt cho `save/load` khi triển khai?
3. Archive của `docker image save` có bao gồm named volumes, container networks và secret runtime không?
4. Khi dùng Docker CLI kết nối daemon từ xa, image nguồn và file tar được đọc/ghi ở đâu?
5. Tại sao phải biết OS/architecture của **daemon đích** trước khi tạo archive?
6. `docker pull --platform linux/arm64` có chạy ARM64 binary ngay trên máy nguồn không?
7. `docker image save --platform` làm gì và không làm gì?
8. `docker image load --platform` có thể sinh ra một manifest chưa có trong archive không?
9. Digest của registry manifest/index và SHA-256 của tar khác nhau về đối tượng hash như thế nào?
10. Vì sao checksum tar cần được xác thực qua kênh tin cậy nếu chống lại thay thế có chủ đích?
11. Tại sao `RepoDigests` có thể khác hoặc rỗng sau khi load nhưng Image ID vẫn đúng?
12. Nếu một image chứa ARM64 binary, điều gì cần có để chạy trên AMD64?
13. Tại sao lệnh `docker image load` không tự đưa image lên registry nội bộ?
14. Compose có thể dùng image đã load mà không pull registry bằng cách nào?
15. Những kiểm tra nào phải bổ sung ngoài checksum trước khi phát hành image vào mạng bảo mật?
16. Vì sao image đã load thành công vẫn có thể thiếu thư viện, cấu hình, quyền hay dữ liệu để chạy ứng dụng?

### 14.6. Checklist bàn giao image offline

- [ ] Xác nhận nguồn registry, repository, release tag và digest được phê duyệt.
- [ ] Kiểm tra index/manifest có platform OS/architecture/variant cần thiết.
- [ ] Xác định Docker context và daemon nguồn, daemon đích.
- [ ] Pull hoặc build đúng variant; xác minh Image ID/config và platform.
- [ ] Kiểm kê mọi image/tag cần chuyển, bao gồm dependency images của stack.
- [ ] Tạo archive bằng `docker image save`, kiểm tra hỗ trợ `--platform` nếu dùng.
- [ ] Tính checksum chính file archive được chuyển; bảo vệ chứng cứ/checksum.
- [ ] Có SBOM, scan, chữ ký/provenance và phê duyệt theo chính sách.
- [ ] Kiểm tra đủ dung lượng cho archive và Docker data root đích.
- [ ] Đối chiếu checksum sau khi nhận, trước khi load.
- [ ] Kiểm tra xung đột tag local và chính sách pull ở đích.
- [ ] Load đúng daemon và xác minh image tag, Image ID, OS/architecture, config.
- [ ] Chạy smoke test trên platform tương thích; theo dõi log và health.
- [ ] Quản lý volume, secrets, network, phụ thuộc và rollback **ngoài** image.
- [ ] Ghi nhật ký bàn giao/deployment và duy trì kế hoạch cập nhật CVE/release mới.

**Ghi nhớ:** `docker image save/load` chuyển **image config, layers và tag** qua file khi không thể dùng registry trực tuyến. Chọn đúng platform bằng cách kiểm tra registry index/manifest và pull biến thể cần dùng trước; `--platform` ở save/load (nếu có) chỉ **chọn dữ liệu đã tồn tại**, không chuyển kiến trúc binary. Một quy trình air-gapped an toàn cần **checksum file, digest artifact, chứng cứ nguồn gốc, kiểm tra Image ID/platform và thử runtime**, cùng quản lý dữ liệu/registry nội bộ riêng biệt.
