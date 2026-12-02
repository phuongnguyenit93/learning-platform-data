# Gắn tag bổ sung và đẩy image lên repository được cấp quyền

Trong chương **Registry và phân phối image có kiểm soát**, bài học này hướng dẫn gắn thêm tên tham chiếu cho image đã có trên máy, xác thực với container registry và đẩy image lên repository mà tài khoản được phép ghi. Quy trình này thường được thực hiện sau khi build và kiểm thử image, trước khi image được triển khai trên máy chủ hoặc nền tảng container khác.

Module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** giúp người học hiểu cách container đóng gói và cô lập ứng dụng qua image, layers, runtime, namespaces và cgroups, đồng thời phân biệt container với máy ảo. Người học thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Registry là điểm phân phối artifact giữa các môi trường; gắn tag đúng repository, xác thực đúng danh tính và kiểm tra digest sau khi push giúp kiểm soát image được phát hành.

## 1. Phân biệt image local, tag và repository

Sau khi build, Docker lưu image trong image store cục bộ. Ví dụ:

```bash
docker build -t sample-api:1.0 .
```

Lệnh này tạo image local có tên `sample-api` và tag `1.0`. Image chưa tự động được gửi lên registry. Để phân phối, cần gắn một tag có tên repository đích, đăng nhập registry và push tag đó.

Tên image thường có cấu trúc:

```text
[REGISTRY_HOST[:PORT]/][NAMESPACE/]REPOSITORY[:TAG]
```

Ví dụ:

```text
registry.example.com/platform/sample-api:1.0
```

| Thành phần | Ý nghĩa trong ví dụ |
|---|---|
| `registry.example.com` | Registry host |
| `platform` | Namespace hoặc nhóm dự án trên registry |
| `sample-api` | Tên repository chứa image |
| `1.0` | Tag mô tả phiên bản hoặc kênh phát hành |

Nếu không chỉ định registry host, Docker mặc định sử dụng Docker Hub. Nếu không chỉ định tag, Docker dùng tag `latest`. Trong môi trường tổ chức, nên ghi đầy đủ registry host, namespace, repository và tag để tránh đẩy nhầm image vào registry hoặc namespace không mong muốn.

Tag là tên tham chiếu có thể thay đổi. Nhiều registry cho phép một tag được cập nhật để trỏ đến nội dung mới; một số repository có chính sách immutable tag để ngăn việc ghi đè. Digest là định danh theo nội dung và phù hợp hơn khi cần pin chính xác artifact.

## 2. Gắn thêm tag bằng docker image tag

Lệnh `docker image tag` tạo một tham chiếu mới đến image đã có trong image store:

```bash
docker image tag SOURCE_IMAGE[:TAG] TARGET_IMAGE[:TAG]
```

Ví dụ, image local `sample-api:1.0` được gắn thêm tag cho repository riêng:

```bash
docker image tag sample-api:1.0 \
  registry.example.com/platform/sample-api:1.0
```

Lệnh này không build lại ứng dụng, không thay đổi filesystem của image và không tải image lên registry. Nó tạo tên tham chiếu `registry.example.com/platform/sample-api:1.0` trỏ đến image local hiện có. Sau đó, Docker có thể dùng tên tham chiếu này làm đầu vào cho lệnh push.

Có thể gắn nhiều tag cho cùng một image:

```bash
docker image tag sample-api:1.0 \
  registry.example.com/platform/sample-api:1.0

docker image tag sample-api:1.0 \
  registry.example.com/platform/sample-api:stable
```

Hai tag trên cùng tham chiếu đến image local tại thời điểm gắn tag. Nếu sau này một tag được cập nhật để trỏ đến image khác, tag còn lại không tự động thay đổi.

### 2.1. Kiểm tra tag trước khi push

Liệt kê các tag local:

```bash
docker image ls sample-api
docker image ls registry.example.com/platform/sample-api
```

Xem ID và digest repository mà Docker biết:

```bash
docker image inspect registry.example.com/platform/sample-api:1.0 \
  --format 'ID={{.Id}} RepoTags={{json .RepoTags}} RepoDigests={{json .RepoDigests}}'
```

`RepoTags` cho biết các tên tham chiếu local. `Id` là image ID, thường tương ứng digest của config JSON. `RepoDigests` có thể chưa có giá trị nếu image chưa được pull hoặc push theo repository đó. Việc gắn tag local không tự tạo manifest digest mới trên registry.

## 3. Chọn đúng repository và quyền ghi

Trước khi push, cần biết chính xác repository đích và danh tính được cấp quyền. Một registry có thể chứa nhiều namespace hoặc project; quyền đăng nhập vào registry không đồng nghĩa tài khoản được phép ghi vào mọi repository.

Thông tin cần xác định:

- Registry host và port nếu registry không dùng cổng mặc định.
- Namespace, organization hoặc project chứa repository.
- Tên repository và quy tắc đặt tag của nhóm.
- Tài khoản, access token hoặc credential được cấp cho thao tác push.
- Quyền cần có: tối thiểu là quyền ghi/push vào repository đích.
- Chính sách tag: tag có được ghi đè hay repository dùng immutable tags.

Ví dụ minh họa tên đích:

```text
registry.example.com/team-a/orders-api:2026.12.01
```

`team-a` phải là namespace mà tài khoản hiện tại có quyền ghi. Nếu repository chưa tồn tại, một số registry tự tạo repository khi push lần đầu nếu quyền và chính sách cho phép; registry khác yêu cầu repository được tạo trước. Hãy tuân theo quy trình của registry đang sử dụng.

## 4. Xác thực với registry

### 4.1. Đăng nhập

Đăng nhập vào registry host:

```bash
docker login registry.example.com
```

Docker CLI yêu cầu thông tin xác thực theo phương thức registry hỗ trợ. Với registry của tổ chức, thông tin đăng nhập có thể là username kết hợp access token, robot account, service account hoặc cơ chế SSO được tích hợp.

Không nên dùng mật khẩu tài khoản cá nhân nếu tổ chức cung cấp token có phạm vi và thời hạn phù hợp. Token dùng cho CI/CD nên có quyền tối thiểu, thời hạn phù hợp và được lưu trong secret store của pipeline.

### 4.2. Truyền token qua stdin

Trong môi trường tự động hóa, có thể truyền token qua stdin để tránh đưa token trực tiếp vào đối số dòng lệnh:

```bash
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
```

`REGISTRY_TOKEN` và `REGISTRY_USER` cần được cung cấp từ secret store hoặc môi trường đã được bảo vệ. Không ghi giá trị thực của token vào Dockerfile, file `.env` được commit, script công khai hoặc log pipeline.

### 4.3. Credential store

Docker có thể lưu thông tin xác thực thông qua credential helper hoặc cơ chế lưu trữ được cấu hình trên máy. Nếu không có credential store phù hợp, thông tin xác thực có thể được lưu trong Docker config dưới dạng mã hóa base64, vốn không phải mã hóa bảo mật. Trên máy cá nhân và máy CI, nên dùng credential helper hoặc secret management được nền tảng hỗ trợ.

Đăng nhập thành công chỉ xác nhận Docker có thông tin xác thực hợp lệ với registry. Quyền push vẫn được kiểm tra ở cấp registry/repository khi thực hiện thao tác ghi.

## 5. Đẩy image bằng docker push

Sau khi gắn tag repository và xác thực, push tag cần phát hành:

```bash
docker push registry.example.com/platform/sample-api:1.0
```

Docker kiểm tra image local tương ứng, sau đó gửi các blob và manifest cần thiết đến registry. Những layer đã có sẵn ở registry có thể được tái sử dụng; vì vậy không phải lần push nào cũng truyền lại toàn bộ dữ liệu layer.

Kết quả push thường hiển thị trạng thái từng layer và digest của manifest được publish. Hãy lưu lại digest này để xác định chính xác artifact vừa đẩy.

Push tag thứ hai:

```bash
docker push registry.example.com/platform/sample-api:stable
```

Nếu cả hai tag cùng trỏ đến một image, registry có thể tái sử dụng các blob layer. Tuy nhiên, mỗi tag là một tham chiếu riêng và chính sách repository có thể xử lý việc ghi đè tag khác nhau.

### 5.1. Push thất bại vì quyền

Một số thông báo thường gặp:

- `unauthorized`: chưa đăng nhập, token không hợp lệ hoặc thông tin xác thực không được chấp nhận.
- `denied`: danh tính đã được xác thực nhưng không có quyền thực hiện thao tác, hoặc policy từ chối.
- `name unknown` / repository not found: sai tên repository, namespace hoặc repository chưa được tạo theo yêu cầu của registry.
- `manifest invalid` hoặc lỗi tương tự: manifest hoặc định dạng image không được registry chấp nhận.

Không nên giải quyết lỗi quyền bằng cách chuyển sang một tài khoản tùy ý hoặc đẩy image vào namespace cá nhân rồi coi đó là repository phát hành. Hãy kiểm tra registry host, namespace, repository, token scope và quyền ghi đã được cấp.

## 6. Ví dụ đầy đủ: build, tag, login và push

Giả sử nhóm có ứng dụng API và registry riêng tại `registry.example.com`, repository `platform/orders-api`.

### Bước 1: Build image

```bash
docker build -t orders-api:1.4.2 .
```

Image được tạo trong image store local với tag `orders-api:1.4.2`.

### Bước 2: Gắn tag repository

```bash
docker image tag orders-api:1.4.2 \
  registry.example.com/platform/orders-api:1.4.2
```

Tag mới chứa đầy đủ registry host, namespace, repository và version.

### Bước 3: Đăng nhập

```bash
docker login registry.example.com
```

Sử dụng tài khoản hoặc token được cấp quyền push vào `platform/orders-api`.

### Bước 4: Push image

```bash
docker push registry.example.com/platform/orders-api:1.4.2
```

Đọc kết quả để xác nhận các layer được xử lý thành công và ghi lại manifest digest mà registry trả về.

### Bước 5: Xác minh image từ registry

Có thể xem manifest và digest bằng Buildx:

```bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
```

Nếu registry hỗ trợ, có thể pull lại image bằng digest vừa ghi nhận:

```bash
docker pull registry.example.com/platform/orders-api@sha256:<digest>
```

Thay placeholder bằng digest thực tế. Thao tác này giúp xác nhận registry cung cấp đúng nội dung được định danh bởi digest.

## 7. Gắn nhiều tag theo quy ước phát hành

Một image có thể cần nhiều tag phục vụ các mục đích khác nhau:

| Loại tag | Ví dụ | Mục đích |
|---|---|---|
| Version cụ thể | `1.4.2` | Nhận diện bản phát hành rõ ràng |
| Commit | `git-a1b2c3d` | Truy vết image về source revision |
| Release channel | `stable` | Chỉ đến bản được nhóm xem là ổn định |
| Môi trường | `staging` | Tham chiếu image đang được dùng cho một môi trường |
| Build number | `build-1842` | Liên kết với lần chạy pipeline |

Ví dụ gắn hai tag cho cùng image:

```bash
docker image tag orders-api:1.4.2 \
  registry.example.com/platform/orders-api:1.4.2

docker image tag orders-api:1.4.2 \
  registry.example.com/platform/orders-api:git-a1b2c3d

docker push registry.example.com/platform/orders-api:1.4.2
docker push registry.example.com/platform/orders-api:git-a1b2c3d
```

Tag version và tag commit giúp tra cứu thuận tiện. Tag channel như `stable` hoặc `latest` có thể thay đổi khi phát hành bản mới, nên không nên dùng riêng tag mutable làm bằng chứng rằng hai môi trường đang chạy cùng một artifact.

### 7.1. Quy tắc đặt tag

Một quy ước tag tốt nên:

- Không dùng cùng một tag cho hai build khác nhau nếu repository yêu cầu tính tái lập.
- Gắn commit hoặc build identifier để truy vết source và pipeline.
- Dùng version cụ thể cho release cần rollback.
- Chỉ cập nhật tag channel theo quy trình phát hành có kiểm soát.
- Tuân thủ chính sách immutable tag nếu registry bật chính sách đó.
- Không đưa secret hoặc thông tin nhạy cảm vào tên tag hay label.

## 8. Phân biệt tag, image ID và digest sau khi push

Sau khi push, có thể gặp nhiều định danh:

| Giá trị | Định danh điều gì? | Ý nghĩa khi phân phối |
|---|---|---|
| Tag | Tên tham chiếu trong repository | Dễ đọc nhưng có thể được cập nhật |
| Image ID | Image config JSON trong image store | Nhận diện cấu hình image local |
| Manifest digest | Nội dung manifest được registry lưu | Tham chiếu bất biến đến manifest |
| Index digest | Nội dung image index/manifest list | Tham chiếu đến tập manifest đa nền tảng |
| Layer digest | Blob dữ liệu layer | Cho phép registry định vị và tái sử dụng layer |

Image ID không nhất thiết giống manifest digest. Khi push image đơn nền tảng, output thường trả digest của manifest được publish. Với image đa nền tảng, registry có thể lưu index tham chiếu đến manifest cho nhiều kiến trúc; cần dùng công cụ inspect để phân biệt digest index và digest từng platform.

Để triển khai một artifact chính xác, có thể ghi lại tham chiếu dạng:

```text
registry.example.com/platform/orders-api@sha256:<manifest-or-index-digest>
```

Digest bảo đảm tham chiếu nội dung cụ thể. Nó không tự chứng minh image an toàn hoặc do đúng nhóm phát hành; cần kết hợp xác thực nguồn, chữ ký, provenance, SBOM và chính sách registry.

## 9. Push image đa nền tảng

Nếu image cần chạy trên nhiều kiến trúc CPU, ví dụ `linux/amd64` và `linux/arm64`, cần publish manifest list hoặc OCI image index chứa manifest phù hợp cho từng platform.

Với Buildx, có thể build và push nhiều platform trong một lệnh:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.com/platform/orders-api:1.4.2 \
  --push \
  .
```

Builder cần hỗ trợ các platform mục tiêu. Tùy builder và phần cứng, quá trình build có thể dùng native node, emulation hoặc cross-compilation. Sau khi push, kiểm tra index:

```bash
docker buildx imagetools inspect \
  registry.example.com/platform/orders-api:1.4.2
```

Lệnh `docker image tag` chỉ tạo tag cho image đang có trong local image store; nó không tự tổng hợp nhiều image local thành một multi-platform index. Với image đa nền tảng, dùng Buildx hoặc quy trình manifest phù hợp để tạo và push index chứa các manifest con.

## 10. Quyền truy cập và bảo vệ credential

Push image là thao tác ghi artifact vào repository. Cần giới hạn quyền ở mức cần thiết:

- Dùng tài khoản hoặc robot/service account riêng cho CI/CD.
- Cấp quyền push chỉ cho namespace hoặc repository cần phát hành.
- Ưu tiên access token có scope tối thiểu và thời hạn phù hợp.
- Lưu credential trong secret manager của CI/CD hoặc credential helper của Docker.
- Không đưa token vào Dockerfile, build argument, source code, shell history hoặc log pipeline.
- Thu hồi token khi không còn cần hoặc khi nghi ngờ bị lộ.
- Bật policy scan, signature hoặc kiểm soát nguồn image nếu registry hỗ trợ.

Không nên nhầm `docker login` thành quyền quản trị toàn registry. Registry có thể xác thực danh tính thành công nhưng vẫn từ chối push do thiếu quyền repository. Khi nhận lỗi `denied`, hãy kiểm tra chính sách và quyền được cấp cho đúng namespace/repository.

## 11. Tình huống thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `docker push` báo repository không tồn tại | Sai registry host, namespace hoặc repository chưa được tạo | Kiểm tra tên đầy đủ và quy trình tạo repository của registry |
| `unauthorized` | Chưa login, token hết hạn hoặc sai registry host | Login đúng host bằng credential được cấp |
| `denied` | Tài khoản không có quyền push hoặc token thiếu scope | Yêu cầu quyền ghi đúng repository; kiểm tra token scope |
| Push nhầm namespace | Tag đích thiếu hoặc sai registry/namespace | Kiểm tra `docker image ls` và `docker image inspect` trước push |
| Push sai phiên bản | Tag local trỏ đến image không đúng | Xác minh source tag, image ID và release metadata trước khi gắn tag |
| Tag không được phép ghi đè | Repository bật immutable tag | Dùng tag version/build mới theo chính sách |
| Push chậm | Layer lớn, mạng chậm hoặc registry ở xa | Tối ưu layer, build cache và kết nối; layer đã tồn tại có thể được tái sử dụng |
| Pull bằng tag nhận image khác dự kiến | Tag đã được cập nhật sau lần push trước | Dùng digest đã ghi nhận để pin artifact |
| Image ARM64 không có trên máy AMD64 | Chỉ publish một platform hoặc index thiếu manifest | Build/push đủ platform và kiểm tra bằng `imagetools inspect` |
| Docker CLI không đọc được log push hoặc auth | Credential helper hoặc cấu hình Docker client gặp lỗi | Kiểm tra Docker config và helper theo quy trình bảo mật; không in secret ra log |

## 12. Quy trình phát hành tham khảo trong CI/CD

Một pipeline phát hành image có thể tổ chức theo trình tự:

1. Checkout source revision đã được xác định.
2. Chạy test, kiểm tra chất lượng và tạo artifact.
3. Build image với tag chứa version hoặc commit SHA.
4. Quét image và tạo SBOM/provenance theo chính sách.
5. Xác thực registry bằng service account hoặc token từ secret store.
6. Gắn tag repository đầy đủ và push image.
7. Lưu digest do registry trả về cùng thông tin build.
8. Xác minh manifest/index và các platform được publish.
9. Triển khai bằng digest đã phê duyệt thay vì phụ thuộc tag mutable.

Ví dụ lệnh rút gọn trong pipeline:

```bash
IMAGE=registry.example.com/platform/orders-api
VERSION=1.4.2

docker build -t orders-api:${VERSION} .
docker image tag orders-api:${VERSION} ${IMAGE}:${VERSION}
printf '%s' "$REGISTRY_TOKEN" | \
  docker login registry.example.com \
    --username "$REGISTRY_USER" \
    --password-stdin
docker push ${IMAGE}:${VERSION}
```

Trong pipeline thực tế, `REGISTRY_TOKEN` và `REGISTRY_USER` phải được inject từ secret store. Nên bật chế độ dừng khi lệnh thất bại (`set -e` trong shell phù hợp hoặc cơ chế fail-fast của runner), trích xuất digest từ output theo cách đáng tin cậy và lưu digest thành artifact/metadata của pipeline. Ví dụ trên chỉ minh họa thứ tự thao tác, không thay thế kiểm tra, scan, ký image và xác minh phát hành.

## 13. Kết luận

Gắn tag bổ sung tạo một tham chiếu có tên repository cho image đã có trong image store local. `docker login` xác thực danh tính với registry; quyền push còn phụ thuộc scope và policy của repository. `docker push` chuyển các blob layer cần thiết cùng manifest lên registry, sau đó trả thông tin digest để nhận diện artifact đã publish.

Một quy trình phân phối đáng tin cậy cần kiểm tra đúng registry, namespace, repository và tag; bảo vệ credential; xác minh digest sau push; và dùng digest khi cần triển khai chính xác cùng một artifact. Với image đa nền tảng, cần build và publish index/manifest phù hợp bằng Buildx hoặc công cụ tương ứng. Những bước này giúp image được phân phối có kiểm soát giữa máy phát triển, CI/CD và môi trường chạy container.
