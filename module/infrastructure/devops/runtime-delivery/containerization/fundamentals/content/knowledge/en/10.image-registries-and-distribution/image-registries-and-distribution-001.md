# Registry và phân phối image có kiểm soát

## Cấu trúc tên image gồm registry, namespace, repository và tag

Tên image là tham chiếu mà Docker client dùng để tìm, tải, gắn tag và đẩy image lên registry. Một tham chiếu đầy đủ có thể chỉ rõ máy chủ registry, namespace hoặc nhóm dự án, repository và tag; ngoài ra có thể gắn digest để xác định chính xác nội dung artifact. Hiểu từng thành phần giúp tránh tải nhầm image, phân phối image tới đúng registry, tổ chức repository theo nhóm và triển khai đúng phiên bản.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng thông qua image, layers, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Cấu trúc tên image là nền tảng của quy trình phân phối: cùng một image có thể được gắn nhiều tag, đẩy qua nhiều registry và được triển khai theo tag hoặc digest tùy yêu cầu kiểm soát.

### 1. Hình dạng tổng quát của image reference

Một tham chiếu image thường có dạng:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG][@DIGEST]
```

Ví dụ:

```text
nginx
nginx:1.27
docker.io/library/nginx:1.27
ghcr.io/example-org/payments-api:2.4.0
registry.example.com:5000/platform/orders/api:2026.12
registry.example.com/platform/orders/api:2026.12@sha256:0123...cdef
```

Các phần chính:

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Registry host | Máy chủ cung cấp Docker/OCI Registry API | `docker.io`, `ghcr.io`, `registry.example.com` |
| Port | Cổng của registry nếu không dùng cổng mặc định | `5000`, `5443` |
| Namespace/project | Nhóm hoặc không gian sở hữu repository | `library`, `example-org`, `platform` |
| Repository | Tên image trong namespace | `nginx`, `payments-api`, `orders/api` |
| Tag | Nhãn phiên bản hoặc kênh phát hành dễ đọc | `1.27`, `2.4.0`, `stable`, `latest` |
| Digest | Mã băm nội dung manifest hoặc image index | `sha256:...` |

Không phải registry nào cũng dùng đúng một cấp namespace. Một số registry hỗ trợ đường dẫn dự án lồng nhau, ví dụ `platform/team/service`. Về mặt tham chiếu, phần path có thể có nhiều thành phần; cách registry diễn giải namespace, project và repository phụ thuộc nền tảng. Trong ví dụ Docker Hub phổ biến, path thường có dạng `NAMESPACE/REPOSITORY`.

### 2. Registry host: image được lưu ở đâu?

Registry là dịch vụ lưu trữ và phân phối image manifest, config và các layer. Registry host xác định endpoint mà Docker client liên hệ để pull hoặc push image.

Một số registry host thường gặp:

| Registry | Host trong image reference | Ví dụ |
|---|---|---|
| Docker Hub | `docker.io` | `docker.io/library/nginx:1.27` |
| GitHub Container Registry | `ghcr.io` | `ghcr.io/example-org/api:2.0` |
| Google Artifact Registry | `<region>-docker.pkg.dev` | `asia-southeast1-docker.pkg.dev/project/repo/api:1.0` |
| Amazon Elastic Container Registry | `<account>.dkr.ecr.<region>.amazonaws.com` | `123456789012.dkr.ecr.ap-southeast-1.amazonaws.com/api:1.0` |
| Azure Container Registry | `<name>.azurecr.io` | `contoso.azurecr.io/team/api:1.0` |
| Registry tự quản lý | hostname hoặc IP kèm port | `registry.example.com:5000/team/api:1.0` |

Registry host thường được phân biệt với namespace. Ví dụ trong `ghcr.io/example-org/payments-api:2.4.0`, `ghcr.io` là registry host, `example-org` là namespace/owner và `payments-api` là repository.

Nếu registry chạy trên cổng khác cổng mặc định, ghi port ngay sau hostname:

```text
registry.example.com:5000/platform/api:1.0
```

Không đặt port sau repository hoặc tag. Cấu trúc `registry.example.com/platform/api:1.0` có nghĩa registry ở host `registry.example.com`; `platform` là thành phần path, còn `1.0` là tag.

### 3. Quy tắc Docker nhận biết registry host

Trong cú pháp image reference, thành phần đầu tiên của path được xem là registry host khi nó có dấu chấm (`.`), dấu hai chấm (`:`) hoặc bằng `localhost`. Nếu không có các dấu hiệu này, Docker hiểu tham chiếu đang dùng registry mặc định và thành phần đầu tiên là namespace/path.

Ví dụ:

| Image reference | Cách Docker diễn giải |
|---|---|
| `nginx` | Registry mặc định, repository `library/nginx` trên Docker Hub |
| `team/api:1.0` | Registry mặc định, namespace `team`, repository `api` |
| `localhost:5000/api:1.0` | Registry host `localhost`, port `5000`, repository path `api` |
| `registry.example.com/team/api:1.0` | Registry host `registry.example.com`, path `team/api` |
| `my-registry/team/api:1.0` | Không có dấu `.`/`:` ở thành phần đầu nên không tự động được xem là host; đây là path trên registry mặc định |

Vì vậy, khi dùng registry riêng, hãy ghi hostname có thể phân biệt rõ như `registry.example.com` hoặc `localhost:5000`. Một tên đơn giản như `my-registry` có thể bị Docker hiểu thành namespace trên registry mặc định thay vì hostname.

### 4. Registry mặc định và namespace `library` trên Docker Hub

Khi bỏ registry host, Docker thường sử dụng Docker Hub (`docker.io`) làm registry mặc định. Với image official thường được viết bằng một thành phần như `nginx`, Docker Hub sử dụng namespace `library`.

Các cách viết sau tương đương về image được tham chiếu:

```text
nginx
nginx:latest
docker.io/library/nginx:latest
```

`ubuntu:24.04` cũng được hiểu là image `ubuntu` trong namespace `library` của Docker Hub với tag `24.04`. Với image do người dùng hoặc tổ chức phát hành, namespace thường được ghi rõ:

```text
docker.io/example-org/backend:2.1.0
```

Khi tài liệu triển khai cần thể hiện rõ nguồn image, nên viết đầy đủ registry và namespace thay vì dựa vào mặc định ngầm. Điều này đặc biệt hữu ích khi tổ chức dùng nhiều registry hoặc mirror.

### 5. Namespace và repository

Namespace nhóm các repository theo người dùng, tổ chức, project hoặc nhóm phát hành. Repository là tên image logic trong registry; repository có thể chứa nhiều tag và nhiều digest tương ứng với các bản phát hành khác nhau.

Ví dụ:

```text
ghcr.io/example-org/payments-api:2.4.0
ghcr.io/example-org/payments-worker:2.4.0
ghcr.io/example-org/platform/base-java:21
```

Trong các tham chiếu trên:

- `example-org` là namespace/owner.
- `payments-api`, `payments-worker` và `platform/base-java` là repository path theo quy ước của registry.
- `2.4.0` hoặc `21` là tag.

Namespace giúp tổ chức quyền push/pull, ownership và quy tắc lưu trữ. Repository là đơn vị thường dùng để quản lý image của một ứng dụng hoặc thành phần. Cách phân quyền chính xác tùy registry: có nơi cấp quyền theo namespace/project, có nơi theo repository, team hoặc policy.

Nên chọn repository name mô tả thành phần và ổn định theo vòng đời ứng dụng. Tránh tạo repository mới chỉ vì mỗi môi trường có một cấu hình khác nhau; thường nên dùng cùng image artifact và cấp cấu hình theo môi trường khi container chạy.

### 6. Quy tắc tên repository và tag

Repository path của Docker Distribution thường dùng chữ thường, chữ số và các dấu phân cách được quy định như `.`, `_`, `-` và `/` giữa các thành phần. Tên repository không nên chứa chữ hoa hoặc khoảng trắng. Tag có quy tắc khác: tag có thể chứa chữ hoa, chữ thường, chữ số, dấu gạch dưới, dấu chấm và dấu gạch ngang; tag tối đa 128 ký tự và bắt đầu bằng chữ/số hoặc dấu gạch dưới theo grammar của Docker reference.

Ví dụ hợp lệ thường gặp:

```text
team/api:1.2.3
team/api:release_candidate-2
team/api:Build2026.12
```

Ví dụ không phù hợp:

```text
Team/API:1.2.3       # repository path có chữ hoa
team/api name:1.0    # có khoảng trắng
team/api:            # tag rỗng
```

Nên dùng tag dễ đọc, ổn định theo quy ước phát hành, ví dụ semantic version (`2.4.0`), release candidate (`2.5.0-rc.1`) hoặc commit identifier (`git-a1b2c3d`). Không nên nhồi thông tin môi trường, thời gian và nhiều thuộc tính không nhất quán vào một tag nếu chúng khiến việc tìm kiếm và tự động hóa khó khăn.

### 7. Tag: nhãn dễ đọc cho một image reference

Tag là phần sau dấu `:` cuối cùng trong repository reference. Nếu không chỉ định tag hoặc digest, Docker thường mặc định tag là `latest`.

Ví dụ:

```bash
# Không ghi tag: Docker dùng latest
docker pull nginx

# Chỉ định tag cụ thể
docker pull nginx:1.27

# Tag có thể là version, release channel hoặc commit
docker pull ghcr.io/example-org/api:2.4.0
docker pull ghcr.io/example-org/api:stable
docker pull ghcr.io/example-org/api:git-a1b2c3d
```

`latest` không có nghĩa là phiên bản mới nhất theo SemVer hoặc mới nhất tuyệt đối. Nó chỉ là một tag thông thường có tên `latest`; publisher quyết định tag đó trỏ tới image nào. Có thể tag `latest` trỏ tới bản cũ, bản thử nghiệm hoặc không tồn tại.

Tag có thể được di chuyển: cùng tên tag có thể trỏ tới digest khác sau lần push mới. Vì vậy, tag phù hợp cho cách gọi dễ đọc và kênh phát hành, nhưng không phải định danh bất biến nếu registry cho phép cập nhật tag.

### 8. Digest: định danh nội dung image

Digest là mã băm của nội dung descriptor được tham chiếu, thường có dạng thuật toán và giá trị hex:

```text
sha256:0123456789abcdef...<64 ký tự hex>...
```

Trong image reference, digest được đặt sau ký tự `@`:

```text
ghcr.io/example-org/payments-api@sha256:0123456789abcdef...
```

Có thể kết hợp tag và digest:

```text
ghcr.io/example-org/payments-api:2.4.0@sha256:0123456789abcdef...
```

Khi có digest, digest xác định nội dung được pull; tag trong cùng reference cung cấp ngữ cảnh dễ đọc. Nếu tag đã được cập nhật để trỏ tới digest khác, tham chiếu kèm digest vẫn chỉ tới nội dung có digest đã chỉ định.

Digest thường được dùng để pin artifact trong production hoặc trong pipeline cần khả năng tái lập. Tuy nhiên, digest chỉ xác định nội dung descriptor; nó không tự chứng minh nhà phát hành đáng tin cậy. Để xác minh nguồn gốc và tính toàn vẹn theo chính sách tổ chức, cần kết hợp chữ ký, provenance/attestation và trust policy phù hợp.

### 9. Phân biệt tag, digest, image ID và container ID

Các định danh sau thường bị nhầm lẫn:

| Khái niệm | Xác định đối tượng nào? | Đặc điểm |
|---|---|---|
| Image reference (`repo:tag`) | Tên tham chiếu tới image trong registry hoặc local image store | Dễ đọc; tag có thể thay đổi |
| Digest (`@sha256:...`) | Nội dung manifest/index được tham chiếu | Content-addressable; phù hợp pin artifact |
| Image ID | Image configuration/content identity trong local engine | Docker thường hiển thị ID dạng `sha256:...`; không đồng nhất với registry manifest digest |
| Container ID | Một instance container được tạo từ image | Mỗi lần tạo container có ID riêng |

Một image có thể có nhiều tag. Một tag có thể được chuyển sang digest mới. Nhiều container có thể được tạo từ cùng image nhưng có container ID khác nhau và trạng thái, cấu hình runtime khác nhau.

Khi cần xác minh image được triển khai, nên lưu lại registry reference và digest thực tế, đồng thời ghi nhận container inspect để biết image ID mà container đang dùng. Không so sánh image ID với manifest digest rồi giả định chúng phải giống nhau; chúng đại diện cho các lớp định danh khác nhau trong cấu trúc image.

### 10. Gắn tag cho image local

Sau khi build image local, dùng `docker image tag` (hoặc `docker tag`) để tạo một reference mới trỏ tới cùng image content trong local image store:

```bash
# Build image local
docker build -t payments-api:dev .

# Tạo reference có registry và namespace để push
docker tag payments-api:dev \
  registry.example.com/platform/payments-api:2.4.0

# Xem các tag local
docker image ls
```

`docker tag` không biên dịch lại ứng dụng và không sửa nội dung layer; nó tạo thêm tên tham chiếu cho image hiện có. Sau khi tag, cùng image ID có thể xuất hiện dưới nhiều repository:tag khác nhau.

Nếu tag nhầm, có thể xóa một reference local bằng `docker image rm repository:tag`; thao tác này xóa tên tham chiếu local và chỉ xóa dữ liệu image khi không còn reference hoặc container nào cần tới. Không nhầm lẫn việc xóa tag local với xóa repository trên registry từ xa.

### 11. Pull image từ registry

`docker pull` tải image từ registry vào local image store:

```bash
# Pull từ Docker Hub
docker pull nginx:1.27

# Pull từ registry riêng
docker pull registry.example.com:5000/platform/api:2.4.0

# Pull theo digest
docker pull registry.example.com/platform/api@sha256:0123456789abcdef...
```

Nếu không ghi registry host, Docker dùng registry mặc định. Nếu repository private, client cần xác thực và có quyền pull. Khi pull thành công, Docker tải manifest/config và các layer còn thiếu; layer đã có trong local cache có thể được tái sử dụng.

Có thể xem các reference và digest local:

```bash
docker image ls --digests
docker image inspect registry.example.com/platform/api:2.4.0
```

### 12. Login và push image lên registry

Trước khi push vào repository private, người dùng hoặc pipeline cần xác thực với registry:

```bash
docker login registry.example.com
```

Với automation, tránh ghi password trực tiếp vào command line hoặc source code. Có thể dùng stdin:

```bash
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Token cần có quyền phù hợp, chẳng hạn quyền push vào namespace/repository được chỉ định. Sau khi xác thực, tag image local với tên đầy đủ rồi push:

```bash
docker tag payments-api:dev \
  registry.example.com/platform/payments-api:2.4.0

docker push registry.example.com/platform/payments-api:2.4.0
```

Đối với registry có hostname và port riêng, dùng cùng reference khi login, tag, pull và push. Quyền push thường được kiểm soát theo namespace/project/repository tùy nền tảng.

Docker CLI có thể lưu thông tin đăng nhập thông qua credential helper hoặc cấu hình Docker client. Trên máy CI dùng chung, nên dùng cơ chế secret và credential store phù hợp, xóa credential sau job khi cần và không in nội dung file cấu hình xác thực vào log.

### 13. Tên image trong registry riêng và môi trường nội bộ

Một tổ chức có thể sử dụng registry riêng để kiểm soát quyền truy cập, lưu trữ image đã kiểm thử, mirror image upstream và áp dụng chính sách quét lỗ hổng.

Ví dụ:

```text
registry.example.com:5000/platform/base/java:21
registry.example.com:5000/payments/api:2.4.0
registry.example.com:5000/payments/worker:2.4.0
```

Trong cấu trúc này:

- `registry.example.com:5000` là endpoint registry.
- `platform`, `payments` là namespace hoặc project path theo quy ước registry.
- `base/java`, `api`, `worker` là repository path.
- `21`, `2.4.0` là tag.

Nên thống nhất cách đặt path theo nhóm sở hữu hoặc domain nghiệp vụ. Ví dụ `team/service` hoặc `project/component`. Nếu registry có cơ chế project riêng, cần tuân theo quy ước và phân quyền của nền tảng thay vì tự suy đoán từ tên path.

### 14. Multi-platform image và tag

Một tag có thể trỏ tới manifest list/image index chứa nhiều manifest cho các nền tảng khác nhau, ví dụ `linux/amd64` và `linux/arm64`. Khi pull tag đó, Docker chọn manifest phù hợp với platform của máy đích.

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/api:2.4.0 \
  --push .
```

Tag `2.4.0` có thể tham chiếu tới một OCI image index hoặc Docker manifest list. Mỗi platform entry lại tham chiếu tới image manifest riêng. Digest của index và digest của từng platform manifest là khác nhau vì chúng định danh các descriptor khác nhau.

Khi pin digest cho workload multi-platform, cần biết digest đang pin là digest của index hay digest của manifest nền tảng cụ thể. Pin index digest giúp giữ cùng tập platform mapping; pin manifest digest có thể ràng buộc vào một platform cụ thể. Việc lựa chọn phụ thuộc yêu cầu triển khai và cách nền tảng xử lý image reference.

### 15. Những lỗi thường gặp khi đọc hoặc tạo image reference

| Biểu hiện | Nguyên nhân có thể có | Cách xử lý |
|---|---|---|
| Docker pull nhầm Docker Hub | Bỏ registry host hoặc dùng hostname không có dấu `.`/`:`/`localhost` ở thành phần đầu | Ghi rõ FQDN registry, và port nếu cần |
| `repository does not exist` | Sai namespace hoặc repository path | Kiểm tra chính tả, project path và quyền truy cập |
| `manifest unknown` | Tag hoặc digest không tồn tại trong repository | Kiểm tra tag đã push và registry đang truy cập |
| `unauthorized` hoặc `denied` | Chưa login, token hết hạn hoặc thiếu quyền pull/push | Xác thực đúng registry và kiểm tra scope quyền |
| Push báo repository/path sai | Tag local chưa có registry/namespace đúng | Dùng `docker tag` với reference đầy đủ trước khi push |
| Tag `latest` tải bản không mong muốn | `latest` chỉ là tag thông thường và có thể được di chuyển | Dùng version tag hoặc digest đã xác minh |
| Repository name không hợp lệ | Path có chữ hoa, khoảng trắng hoặc ký tự không được phép | Chuẩn hóa repository path theo quy tắc Docker reference |
| Tag không tìm thấy dù image local tồn tại | Local image chỉ có tag khác | Gắn tag đúng reference rồi push |
| Digest khác giữa index và platform image | Đang so sánh digest của các descriptor khác nhau | Xác định rõ index digest hay manifest digest |
| Login registry lỗi | Dùng sai host/port hoặc credential không phù hợp endpoint | Login đúng registry host và dùng token có scope cần thiết |

### 16. Quy trình chuẩn hóa tên image trong CI/CD

Một pipeline phân phối image có thể áp dụng quy trình:

1. **Chọn registry đích:** xác định registry host, port, project/namespace và repository theo quyền sở hữu.
2. **Xác định version:** dùng semantic version, release channel hoặc commit identifier theo quy ước.
3. **Build image:** tạo image với tag nội bộ hoặc tag đầy đủ ngay từ đầu.
4. **Kiểm tra artifact:** xác minh kiến trúc, labels, scan result và cấu hình image.
5. **Push image:** xác thực bằng token có quyền tối thiểu và đẩy đúng reference.
6. **Ghi nhận digest:** lấy digest sau push và lưu cùng release metadata.
7. **Triển khai:** ưu tiên reference có digest khi cần tính bất biến; lưu tag để người vận hành dễ nhận biết.
8. **Theo dõi vòng đời:** quản lý retention, cleanup tag cũ và quyền truy cập repository.

Ví dụ quy ước:

```text
registry.example.com/payments/orders-api:2.4.0
registry.example.com/payments/orders-api:git-a1b2c3d
registry.example.com/payments/orders-api:2.4.0@sha256:<digest>
```

Tag version phục vụ giao tiếp và tra cứu release. Tag theo commit giúp truy ngược source. Digest dùng để triển khai đúng artifact đã kiểm thử. Pipeline nên lưu cả ba thông tin khi cần kiểm soát phát hành chặt chẽ.

### 17. Nguyên tắc cần ghi nhớ

- Registry host xác định nơi lưu trữ và phân phối image; port nằm ngay sau hostname.
- Namespace/project tổ chức quyền sở hữu; repository xác định image logic trong registry.
- Tag là tên dễ đọc và có thể thay đổi; nếu bỏ tag, Docker thường dùng `latest`.
- Digest xác định nội dung descriptor và phù hợp pin artifact; nó không tự chứng minh nguồn phát hành đáng tin cậy.
- Docker Hub là registry mặc định khi không ghi host; image official dạng một thành phần thường nằm trong namespace `library`.
- Thành phần đầu chỉ được hiểu là registry host khi có dấu hiệu như `.`, `:` hoặc bằng `localhost`.
- Repository path nên dùng chữ thường và ký tự hợp lệ; tag có grammar riêng và có thể chứa chữ hoa.
- `docker tag` tạo reference local; `docker push` phân phối image lên registry; `docker pull` tải image về.
- Phân biệt image reference, image digest, image ID và container ID.
- Với multi-platform image, phân biệt digest của index với digest của manifest theo platform.
- Dùng credential có quyền tối thiểu và không đưa token vào log hoặc source code.

Tên image kết hợp registry, namespace, repository và tag để chỉ ra nơi lưu trữ, nhóm sở hữu, artifact và phiên bản dễ đọc. Digest bổ sung khả năng tham chiếu nội dung chính xác hơn tag. Khi chuẩn hóa cách đặt tên, xác thực đúng registry, ghi nhận digest và triển khai theo artifact đã kiểm thử, nhóm có thể phân phối image nhất quán qua các môi trường và giảm nguy cơ pull hoặc deploy nhầm phiên bản.
