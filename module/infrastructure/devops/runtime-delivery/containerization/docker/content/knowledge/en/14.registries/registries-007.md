# Xác minh image đã đẩy có đúng nội dung mong muốn

Pipeline CI thông báo `docker push` thành công cho image `registry.example.com/team/api:1.4.0`. Nhưng khi máy chủ kéo tag này, ứng dụng lại chạy mã nguồn của bản trước. Một trường hợp khác, registry có image đúng tag nhưng chỉ chứa biến thể `linux/amd64`, trong khi production chạy `linux/arm64`. Hoặc image vừa đẩy có nhãn phiên bản đúng nhưng file thực thi bên trong vẫn là artifact cũ.

Vì vậy, **“push thành công” không đồng nghĩa “image trên registry đúng nội dung muốn phát hành”**. Cần phân biệt tên tham chiếu, digest của manifest/index trên registry, các biến thể nền tảng, cấu hình image, nội dung file thực tế và khả năng chạy ứng dụng.

Bài học thuộc chương **Registry** của module Docker, tập trung xây dựng quy trình **xác minh sau khi push** bằng Docker CLI, Buildx, digest và các phép kiểm tra nội dung. Kiến thức này kết nối quá trình Dockerfile/BuildKit/Buildx, image layer, CI/CD, bảo mật chuỗi cung ứng và khắc phục sự cố triển khai.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tag**, **image ID/config digest**, **manifest digest**, **image index digest** và checksum của một tệp tar.
2. Kiểm tra image thực sự hiện diện trên **registry đích** bằng `docker buildx imagetools inspect`, không chỉ nhìn `docker image ls` trên máy build.
3. Đối chiếu digest trả về khi push với digest đang được registry phục vụ; phát hiện tag bị gán lại hoặc pipeline nhầm repository.
4. Kiểm tra image đa nền tảng chứa đúng biến thể `linux/amd64`, `linux/arm64` và phân biệt index với manifest của từng nền tảng.
5. Pull theo **digest bất biến**, kiểm tra metadata, file thực tế và chạy smoke test trên nền tảng phù hợp.
6. Dùng OCI image labels, revision, SBOM, provenance và chữ ký như **các lớp bằng chứng bổ sung**, không coi một label đơn lẻ là xác thực mật mã.
7. Lập checklist kiểm chứng image trong CI trước khi triển khai hoặc cho phép promotion sang production.

## 1. Thế nào là “đúng image”?

Có nhiều mức kiểm chứng, mỗi mức trả lời một câu hỏi khác nhau:

| Mức | Câu hỏi kiểm chứng | Bằng chứng phù hợp |
| --- | --- | --- |
| **Đúng đích** | Image được push lên đúng host registry, repository và tag chưa? | Reference đầy đủ, output push, kiểm tra trực tiếp registry |
| **Đúng hiện vật** | Registry đang trả về đúng manifest/index đã phát hành chưa? | **Digest** được ghi nhận sau push, đối chiếu digest từ registry |
| **Đúng nền tảng** | Có biến thể tương ứng từng hệ điều hành/CPU mục tiêu không? | Image index/manifest list, platform và per-platform manifest digest |
| **Đúng cấu hình** | Lệnh chạy, labels, user, ENV, entrypoint có đúng không? | Image config sau pull/inspect |
| **Đúng nội dung** | Binary, static assets, version file và dependencies thực sự là bản dự kiến? | Kiểm tra hash/artifact, smoke test, integration test |
| **Đúng nguồn gốc và chính sách** | Image được tạo bởi pipeline được tin cậy, có qua kiểm thử và ký/xác minh không? | Provenance/attestation, signature, SBOM, policy và kết quả kiểm thử |

**Không có một lệnh đơn lẻ thay thế được tất cả các mức này.** Digest giúp xác định chính xác những byte mà manifest/index tham chiếu; nó không tự chứng minh mã ứng dụng có đúng commit, không độc hại hoặc tương thích runtime.

Một quy trình tốt phải xác định rõ **expected identity** trước khi push, **observed identity** trên registry sau khi push, rồi chứng minh chúng khớp.

```mermaid
flowchart TD
    S["Commit + lockfile + Dockerfile + CI inputs"] --> B["BuildKit/Buildx build"]
    B --> I["Image kết quả"]
    I --> P["Push vào registry"]
    P --> D["Ghi nhận digest đã phát hành"]
    D --> Q["Query registry bằng imagetools inspect"]
    Q --> C{"Digest, platform khớp?"}
    C -->|"Không"| X["Chặn promotion và điều tra"]
    C -->|"Có"| R["Pull theo digest"]
    R --> V["Kiểm tra labels / file / smoke test"]
    V --> T{"Đạt tiêu chí nội dung?"}
    T -->|"Không"| X
    T -->|"Có"| A["Phê duyệt phát hành theo digest"]
```

## 2. Tag, manifest digest và image ID là ba thứ khác nhau

Một tham chiếu image thường có dạng:

```text
registry.example.com/team/api:1.4.0
|------------------| |------| |-----|
      registry       repository  tag
```

Tag là tên giúp con người chọn phiên bản, nhưng **tag thường có thể bị gán lại** nếu registry/chính sách không khóa nó. Cùng `api:1.4.0` hôm nay và ngày mai có thể trỏ đến hai manifest khác nhau nếu có ai đó push lại tag.

Tham chiếu theo digest:

```text
registry.example.com/team/api@sha256:<digest-thực-tế>
```

Trong đó digest (thường SHA-256) xác định nội dung của **manifest hoặc index** mà registry trả về. Khi Docker pull theo reference này, việc lựa chọn hiện vật được neo vào digest thay vì tag có thể di chuyển.

### Những digest dễ nhầm

| Loại | Nó băm cái gì? | Công cụ/nguồn quan sát |
| --- | --- | --- |
| **Image ID / config digest** | Nội dung **image configuration JSON** | `docker image inspect --format '{{.Id}}'` |
| **Manifest digest** | Nội dung JSON manifest cho một image/biến thể, tham chiếu đến config và layers | Registry, `docker buildx imagetools inspect` hoặc nội dung raw manifest |
| **Image index digest** | Nội dung index/manifest list trỏ đến nhiều manifest nền tảng hoặc artifact liên quan | Registry, `docker buildx imagetools inspect` |
| **Layer digest** | Nội dung blob của một layer được tham chiếu trong manifest | Manifest/registry |
| **Checksum tệp tar** | Byte của một archive được lưu/chuyển qua kênh khác | Ví dụ `sha256sum image.tar` |

Những digest trên **không được so sánh trực tiếp như thể chúng cùng băm một đối tượng**. Thông thường:

```text
docker image inspect .Id
    != digest manifest trên registry
    != digest index đa nền tảng
```

Đây không phải dấu hiệu image sai. Với image đa nền tảng, một **index digest** đại diện toàn bộ tập manifest; còn `docker image inspect` thường hiển thị **config digest của một biến thể có trong local image store**.

### Vì sao `RepoDigests` cũng cần hiểu cẩn thận?

Lệnh:

```bash
docker image inspect IMAGE \
  --format '{{json .RepoDigests}}'
```

có thể cho thấy những tham chiếu repository@digest gắn với image trong local image store. Tuy nhiên kết quả có thể trống hoặc thay đổi theo cách image được build, tag, pull, push, nền tảng và loại image store.

**Không dùng `.RepoDigests` như bằng chứng duy nhất về tag đang trỏ đến gì trên registry ngay lúc này.** Muốn biết registry đang phục vụ digest nào, hãy hỏi chính registry qua công cụ hỗ trợ manifest như `docker buildx imagetools inspect`.

## 3. Trước khi push: xác định chính xác đầu ra mong muốn

Để có tiêu chuẩn so sánh, pipeline nên biết rõ:

- Registry và repository đích, ví dụ `registry.example.com/team/api`.
- Phiên bản hoặc tag phát hành, ví dụ `1.4.0`.
- Commit/source revision, dependency lockfile, Dockerfile và tham số build được phê duyệt.
- Các platform phải có, ví dụ `linux/amd64` và `linux/arm64`.
- Lệnh khởi chạy, port, user, biến môi trường không nhạy cảm và vị trí artifact.
- Kiểm thử bắt buộc, kết quả scan, chữ ký hoặc provenance theo chính sách.

Có thể đặt OCI labels để hỗ trợ truy vết:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION=1.4.0
ARG SOURCE_REVISION=lab-revision-001

LABEL org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.title="api-example"

RUN mkdir -p /app \
    && printf 'version=%s\nrevision=%s\n' \
       "$APP_VERSION" "$SOURCE_REVISION" > /app/build-info.txt

CMD ["cat", "/app/build-info.txt"]
```

`org.opencontainers.image.version` và `org.opencontainers.image.revision` là **metadata do build cung cấp**, không phải chữ ký mật mã. Nếu pipeline truyền revision sai hoặc ai đó có quyền build cố tình gán nhãn giả, label vẫn có thể trông hợp lệ.

Trong một bản dựng thật, CI nên tự lấy revision từ commit đã checkout và ghi lại mối liên hệ giữa commit, image digest, build run và kết quả kiểm thử. Không để người triển khai tự nhập một revision bất kỳ rồi coi là đã xác minh.

### Không dùng tag `latest` như chứng cứ phiên bản

`latest` chỉ là tên tag thông thường, không nhất thiết là bản mới nhất theo thời gian hay bản mới nhất được kiểm thử. Ngay cả tag có dạng semantic version cũng có thể được ghi đè nếu registry cho phép.

Đối với release cần kiểm soát, hãy **ghi nhận digest thực tế** sau khi push và triển khai bằng digest, hoặc áp dụng chính sách tag bất biến kết hợp xác minh digest.

## 4. Sau push: hỏi trực tiếp registry

Giả sử bạn có quyền truy cập registry và đã đẩy image:

```bash
docker push registry.example.com/team/api:1.4.0
```

Output của lệnh push có thể cho biết digest của hiện vật vừa phát hành, chẳng hạn:

```text
1.4.0: digest: sha256:<digest-thực-tế> size: ...
```

Hãy **lưu digest do lệnh push/build trả về** vào bản ghi release. Không dựa vào câu “pushed successfully” mà không xác định hiện vật cụ thể.

### 4.1. Kiểm tra manifest/index từ registry

Lệnh chính:

```bash
docker buildx imagetools inspect \
  registry.example.com/team/api:1.4.0
```

Lệnh này truy vấn image reference ở registry; thông tin hiển thị thường gồm **Name**, **MediaType**, **Digest** và các platform nếu reference trỏ đến index.

Ví dụ đầu ra được rút gọn, chỉ nhằm minh họa:

```text
Name:      registry.example.com/team/api:1.4.0
MediaType: application/vnd.oci.image.index.v1+json
Digest:    sha256:<digest-index>
Manifests:
  Name:     registry.example.com/team/api@sha256:<digest-amd64>
  Platform: linux/amd64
  Name:     registry.example.com/team/api@sha256:<digest-arm64>
  Platform: linux/arm64
```

Nếu là image đơn nền tảng, registry có thể trả về **image manifest** trực tiếp thay vì index. Với image đa nền tảng, digest ở cấp trên là **digest của index**, còn mỗi platform có manifest digest riêng.

Cần đối chiếu:

1. Reference là **đúng hostname/repository/tag**.
2. Digest trả về từ registry **khớp digest đã ghi nhận** cho cùng cấp manifest/index.
3. Các platform cần triển khai **có mặt và đúng OS/architecture/variant**.
4. Những entries phụ trợ, nếu có, không bị nhầm là platform có thể chạy ứng dụng.

### 4.2. Khi cần xem JSON gốc

```bash
docker buildx imagetools inspect --raw \
  registry.example.com/team/api:1.4.0
```

Đầu ra là manifest hoặc index JSON mà registry phục vụ, ví dụ có các trường `schemaVersion`, `mediaType` và `manifests` nếu là index. Với manifest đơn nền tảng, JSON thường chứa `config` và `layers` thay vì danh sách `manifests` nhiều platform.

**Đừng dựa vào việc đếm entries trong index như đếm số kiến trúc ứng dụng.** Buildx có thể gắn provenance/SBOM attestation hoặc manifest phụ trợ, đôi khi xuất hiện với platform `unknown/unknown`. Chúng không tự là biến thể Linux thực thi được.

### 4.3. Cùng một digest, khác media type?

Registry và công cụ có thể thao tác với Docker manifest format hoặc OCI manifest/index format. Digest tính trên byte của đối tượng manifest/index; nếu có chuyển đổi định dạng hoặc cách tuần tự hóa, digest có thể khác dù các lớp nội dung giống nhau.

Vì thế đối chiếu phải cùng **đối tượng và format quan sát**, lý tưởng là từ metadata mà registry phục vụ sau push. Không so sánh config digest trên host với index digest trên registry rồi kết luận image bị thay đổi.

## 5. Buildx đa nền tảng: cần xác minh từng biến thể

Ví dụ build và push hai nền tảng:

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.4.0 \
  --push .
```

Đây là cú pháp minh họa: chỉ chạy khi registry có thật, bạn có quyền push, builder hỗ trợ cả hai nền tảng và Dockerfile có thể tạo artifact tương ứng.

Một tag multi-platform thường trỏ đến **image index**:

```mermaid
flowchart TD
    T["registry.example.com/team/api:1.4.0"] --> IX["OCI index / Docker manifest list"]
    IX --> M1["linux/amd64 manifest"]
    IX --> M2["linux/arm64 manifest"]
    IX -.-> AT["Attestation / metadata phụ trợ (nếu có)"]
    M1 --> C1["Config + layers AMD64"]
    M2 --> C2["Config + layers ARM64"]
```

Khi production host AMD64 pull reference này, client/daemon chọn image tương ứng `linux/amd64`. Host ARM64 chọn biến thể ARM64. Hai biến thể có thể chứa **binary và layer khác nhau** nhưng được phát hành dưới cùng một tag.

### Checklist riêng cho image index

| Kiểm tra | Tại sao quan trọng? |
| --- | --- |
| Index digest khớp release record | Tránh chạy tag đã bị gán lại |
| Có đúng `linux/amd64`, `linux/arm64` | Tránh lỗi không có manifest phù hợp khi pull |
| Manifest digest từng platform được ghi nhận | Có thể truy vết/kiểm tra riêng từng biến thể |
| Binary thực sự khớp platform | Manifest ghi ARM64 không tự biến binary AMD64 thành ARM64 |
| Base image và native dependencies đúng OS/CPU | Tránh `exec format error`, thiếu loader hoặc thư viện |
| Test, scan và provenance cho từng biến thể | Tập packages và binary có thể khác nhau |

Dùng `docker buildx imagetools inspect` để kiểm tra index/manifest từ registry. Sau đó **pull và kiểm thử** ít nhất những biến thể mà môi trường phát hành yêu cầu.

## 6. Pull theo digest: xác minh thứ thực sự sẽ được triển khai

Tag có thể dịch chuyển. Để tránh tình trạng “CI kiểm tra một image, production kéo một image khác”, hãy dùng digest đã ghi nhận:

```bash
docker pull \
  registry.example.com/team/api@sha256:<digest-release>
```

Cú pháp trên cần thay `<digest-release>` bằng **hex digest thực tế đầy đủ**. Nếu đó là digest của index đa nền tảng, Docker thường chọn manifest phù hợp với platform được yêu cầu/daemon hỗ trợ trong index ấy.

Có thể chỉ định platform cụ thể:

```bash
docker pull --platform linux/amd64 \
  registry.example.com/team/api@sha256:<digest-index>
```

Ở đây `--platform` chọn biến thể thích hợp **bên trong index đã pin**, không biến file thực thi ARM64 thành AMD64. Nếu digest là **manifest đơn nền tảng**, việc dùng `--platform` không thể tạo thêm biến thể còn thiếu.

### Khi nào nên dùng tag@digest?

Docker cho phép tham chiếu kiểu:

```text
registry.example.com/team/api:1.4.0@sha256:<digest>
```

Trong đó digest quyết định nội dung được lấy; tag có thể giúp người đọc hiểu release. Nhưng cần chắc chắn digest đã được lấy từ đúng repository/manifest; đừng ghép tag mô tả phiên bản này với digest của phiên bản khác rồi làm giảm khả năng truy vết.

Trong manifest triển khai, ghi reference theo digest thay vì chỉ theo tag là cách giảm rủi ro tag bị thay đổi giữa **thời điểm xác minh** và **thời điểm deploy**.

### Vì sao chỉ chạy `docker pull TAG` là chưa đủ?

`docker pull TAG` kéo reference mà registry đang phục vụ tại lúc pull. Nó không chứng minh reference đó giống image đã được pipeline kiểm thử trước đó.

Khi đã biết expected digest, hãy **đối chiếu remote digest trước**, rồi **pull bằng digest**, sau đó kiểm tra nội dung/behavior. Đây là bước quan trọng để tránh race condition và tag mutation.

## 7. Kiểm tra cấu hình image và nội dung ứng dụng sau pull

Một manifest/digest đúng chỉ trả lời “đúng hiện vật đã pin”, chưa xác nhận tiêu chí nghiệp vụ. Với image đã pull theo digest, có thể kiểm tra:

```bash
docker image inspect IMAGE_REFERENCE \
  --format 'image_id={{.Id}} os={{.Os}} arch={{.Architecture}}'

docker image inspect IMAGE_REFERENCE \
  --format '{{json .Config.Labels}}'

docker image inspect IMAGE_REFERENCE \
  --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'

docker image inspect IMAGE_REFERENCE \
  --format 'user={{.Config.User}} workdir={{.Config.WorkingDir}}'
```

Thay `IMAGE_REFERENCE` bằng reference theo digest đã xác nhận hoặc một tag local đã được chứng minh trỏ đến hiện vật đó.

Các trường nên xem:

| Thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `.Id` | Image config digest của bản local | Không phải remote index digest |
| `.Os`, `.Architecture` | Nền tảng của biến thể image local | Không đủ chứng minh binary bên trong đúng arch |
| `.Config.Labels` | Revision, version, source, build metadata | Giá trị có thể được build khai báo sai |
| `.Config.Entrypoint`/`Cmd` | Lệnh khởi động mặc định | Có thể bị override tại runtime |
| `.Config.User` | UID/tên user mặc định | Cần kiểm tra quyền file và mounts |
| `.Config.Env` | Biến môi trường mặc định | Có thể chứa cấu hình nhạy cảm nếu image được xây sai |
| `.RootFS.Layers` | Các layer ở image local | Không thay thế việc kiểm tra nội dung chạy thực tế |

### Smoke test sau pull

Giả sử image có lệnh mặc định in version:

```bash
docker run --rm IMAGE_REFERENCE
```

Sau đó kiểm tra một file cụ thể:

```bash
docker run --rm --entrypoint /bin/sh IMAGE_REFERENCE \
  -c 'cat /app/build-info.txt && test -s /app/build-info.txt'
```

Lệnh này chỉ phù hợp khi image có `/bin/sh` và file nêu trên. Với image distroless hoặc `scratch`, không giả định có shell; có thể dùng entrypoint hỗ trợ `--version`, chạy kiểm thử qua stage build hoặc dùng phương án phân tích artifact phù hợp.

**Không chạy image không đáng tin trong môi trường có quyền truy cập secret thật, host network, Docker socket hoặc volume quan trọng.** Kiểm chứng runtime nên được thực hiện trên môi trường cô lập với quyền tối thiểu và giới hạn tài nguyên thích hợp.

### Hash file bên trong image

Khi có **expected hash** của một artifact từ pipeline, có thể so với byte file của image đã pull:

```bash
docker run --rm --entrypoint sha256sum IMAGE_REFERENCE \
  /app/my-binary
```

Điều kiện: image có công cụ `sha256sum` và đường dẫn file đúng. Nếu không, có thể xác minh artifact trong build stage hoặc môi trường kiểm tra riêng. Đừng chỉ kiểm tra tên file hoặc label rồi kết luận binary đúng; **hash của artifact và test chức năng** là bằng chứng mạnh hơn về nội dung.

## 8. Thực hành: build, push và xác minh qua registry loopback

Bài thực hành sử dụng một registry chạy **chỉ trên loopback** để mô phỏng quy trình phát hành mà không cần tài khoản registry thật. Cần Docker Engine hoặc Docker Desktop chạy Linux containers, Buildx plugin và quyền tải image `registry:2` cùng `alpine:3.21`.

**Phạm vi an toàn:** registry thí nghiệm không bật xác thực/TLS; chỉ dùng trên máy cá nhân hoặc môi trường lab biệt lập, không đưa lên mạng công cộng. Một Docker daemon từ xa có cách hiểu riêng về `localhost`: các lệnh dưới đây giả định Docker CLI và daemon có thể truy cập registry tại `localhost:5000` theo cách tương thích. Nếu daemon/Buildx không chấp nhận registry HTTP loopback trong cấu hình hiện có, hãy dùng registry HTTPS được phép thay vì tùy tiện nới lỏng trust của môi trường production.

### Bước 1 – Khởi động registry thử nghiệm

```bash
docker run -d \
  --name registry-verify-lab \
  -p 127.0.0.1:5000:5000 \
  registry:2

docker ps --filter name=registry-verify-lab
```

Registry chạy ở `localhost:5000` trên host của Docker daemon theo cách publish port ở ví dụ. Chỉ tạo nếu chưa có container hoặc dịch vụ dùng cổng 5000; không xóa tài nguyên trùng tên thuộc dự án khác.

### Bước 2 – Tạo Dockerfile có nội dung kiểm chứng được

Tạo thư mục lab riêng và đặt `Dockerfile` như sau:

```dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION=1.0.0
ARG SOURCE_REVISION=lab-revision-001

LABEL org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$SOURCE_REVISION"

RUN mkdir -p /app \
    && printf 'version=%s\nrevision=%s\n' \
       "$APP_VERSION" "$SOURCE_REVISION" > /app/build-info.txt

CMD ["cat", "/app/build-info.txt"]
```

Bản dựng chỉ tạo tệp văn bản có nội dung rõ ràng. Trong production, revision phải lấy từ commit đã kiểm thử, không phải chuỗi minh họa.

### Bước 3 – Build và kiểm tra trước push

Trong Bash/WSL, tại thư mục chứa Dockerfile:

```bash
REF=localhost:5000/verify-demo:1.0.0

docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg SOURCE_REVISION=lab-revision-001 \
  -t "$REF" .

docker image inspect "$REF" \
  --format 'id={{.Id}} labels={{json .Config.Labels}}'

docker run --rm "$REF"
```

Đầu ra dự kiến:

```text
version=1.0.0
revision=lab-revision-001
```

**Lưu ý:** lần `docker run` này chạy **image local vừa build**, chưa chứng minh registry đã nhận image.

### Bước 4 – Push và ghi lại digest

```bash
docker push "$REF"
```

Đọc dòng `digest: sha256:...` trong output và lưu nó vào bản ghi lab. Một release pipeline thực tế nên ghi reference, digest, commit và kết quả kiểm thử vào release metadata được bảo vệ.

Nếu push thất bại do registry HTTP không được daemon/builder hỗ trợ, xem lại cấu hình và vùng mạng được phép. Không sửa cơ chế xác thực/TLS của Docker Engine production để chạy bài học này.

### Bước 5 – Query registry, đối chiếu digest

```bash
docker buildx imagetools inspect "$REF"
docker buildx imagetools inspect --raw "$REF"
```

Đọc trường `Digest` ở cấp manifest/index và so với digest ghi ở bước 4. Registry thí nghiệm ở đây dự kiến chỉ nhận **image một nền tảng**, nên response có thể là image manifest trực tiếp thay vì index hai platform.

**Không so sánh trường `.Id` của `docker image inspect` với manifest digest**. Chúng đại diện hai đối tượng khác nhau.

### Bước 6 – Pull bằng digest thật và kiểm tra nội dung

Thay chuỗi bên dưới bằng digest thực sự lấy từ registry:

```bash
REMOTE_DIGEST=sha256:PASTE_ACTUAL_FULL_HEX_DIGEST
PINNED="localhost:5000/verify-demo@${REMOTE_DIGEST}"

docker pull "$PINNED"
docker image inspect "$PINNED" \
  --format 'id={{.Id}} labels={{json .Config.Labels}}'

docker run --rm "$PINNED"
docker run --rm --entrypoint sha256sum "$PINNED" /app/build-info.txt
```

Kết quả mong đợi là file chứa:

```text
version=1.0.0
revision=lab-revision-001
```

Đối chiếu hash file với byte kỳ vọng trong Bash/WSL:

```bash
printf 'version=1.0.0\nrevision=lab-revision-001\n' | sha256sum
```

Hash từ lệnh `printf` và hash của `/app/build-info.txt` trong container **phải bằng nhau** khi file đúng nội dung. Nếu dùng PowerShell, cách tạo bytes hoặc xuống dòng có thể khác; hãy dùng công cụ so sánh đảm bảo encoding và newline tương ứng.

**Giới hạn của lab:** vì đang dùng cùng Docker daemon, một số layer đã có sẵn sau build; pull theo digest vẫn xác định manifest được yêu cầu, nhưng chưa mô phỏng đầy đủ một máy nhận hoàn toàn mới. Để kiểm thử release end-to-end, thực hiện pull theo digest trên một Docker context/máy độc lập và kiểm tra artifact ở đó.

### Bước 7 – Cố tình gán lại tag để quan sát rủi ro

Chỉ thực hiện trong **registry lab** và với tag thử nghiệm `verify-demo:1.0.0`, không áp dụng cho repository release thật.

```bash
docker build \
  --build-arg APP_VERSION=1.0.0 \
  --build-arg SOURCE_REVISION=lab-revision-002 \
  -t "$REF" .

docker push "$REF"
docker buildx imagetools inspect "$REF"
```

Bây giờ tag giống trước nhưng tệp `build-info.txt` đã đổi thành revision `lab-revision-002`, nên digest manifest được registry trả về dự kiến **khác** digest ở bước 4.

Thử lại reference `$PINNED` đã ghi ở bước 6:

```bash
docker run --rm "$PINNED"
```

Nếu manifest cũ và các blobs vẫn còn được registry/local store giữ, image được pin theo digest cũ sẽ hiển thị revision cũ; tag mới thì trỏ revision mới. **Không mặc định registry giữ manifest cũ vô hạn**: garbage collection/retention có thể loại hiện vật không còn được tham chiếu; cần chính sách giữ release được pin theo digest.

Bài học: một tag trông như phiên bản cố định vẫn có thể di chuyển. **Digest mới là định danh đáng dùng để neo deployment vào hiện vật cụ thể**, song bạn vẫn phải quản lý tính sẵn có và retention ở registry.

### Bước 8 – Dọn riêng tài nguyên lab

Sau khi hoàn thành và không cần registry thử nghiệm:

```bash
docker rm -f registry-verify-lab
```

Lệnh này xóa **container registry thử nghiệm**, đồng thời dữ liệu registry lưu trong writable layer của container có thể bị mất. Nếu image `registry:2` tạo hoặc sử dụng volume riêng, việc xóa container không nhất thiết xóa volume; kiểm tra và dọn theo chính sách môi trường lab. Không áp dụng lệnh này cho registry production.

Các image/tag `localhost:5000/verify-demo` trong Docker daemon cũng được quản lý riêng. Chỉ xóa đúng những tag/image thử nghiệm khi chắc chắn không container nào khác sử dụng; không chạy `docker system prune -a` trên máy chung chỉ để kết thúc bài học.

## 9. Đối chiếu digest trong CI/CD mà không bị tag thay đổi giữa chừng

Một pipeline release đáng tin không chỉ push tag rồi lập tức triển khai theo tag. Quy trình có thể tổ chức như sau:

```mermaid
flowchart TD
    A["CI checkout commit đã khóa"] --> B["Build và test artifact"]
    B --> C["Buildx push đúng repository"]
    C --> D["Ghi digest từ output build/push"]
    D --> E["Query registry theo tag"]
    E --> F{"Digest khớp digest đã push?"}
    F -->|"Không"| X["Chặn release; nghi tag bị thay hoặc push sai"]
    F -->|"Có"| G["Query/pull lại bằng digest"]
    G --> H["Kiểm tra platform + labels + binary/test"]
    H --> I{"Kiểm thử đạt?"}
    I -->|"Không"| X
    I -->|"Có"| J["Ghi immutable release ref"]
    J --> K["Deploy repository@digest"]
```

Ví dụ nguyên tắc CLI:

```bash
# Dùng đúng registry/repository/tag do CI cấu hình.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  -t registry.example.com/team/api:1.4.0 \
  --push .

# Query registry sau push.
docker buildx imagetools inspect \
  registry.example.com/team/api:1.4.0

# Kiểm tra image đã pin bằng digest thực tế ở môi trường xác minh.
docker pull \
  registry.example.com/team/api@sha256:<digest-release>
```

Các lệnh là khung quy trình; CI cần thực sự **thu thập và so sánh digest**, không chỉ in output rồi cho job pass. Nếu digest khác, fail job và điều tra. Khi đã ghi đúng digest, các bước downstream (scan, sign, deployment) nên sử dụng **cùng tham chiếu theo digest**, tránh lại dùng tag trần và vô tình lấy một hiện vật khác.

### Tránh sai registry do context/credential

Một máy có thể đăng nhập vào nhiều registry và dùng Docker contexts khác nhau. Image local tên `api:1.4.0` không tương đương `registry.example.com/team/api:1.4.0`.

Kiểm tra:

```bash
docker context show
docker image ls
docker image inspect registry.example.com/team/api:1.4.0 \
  --format '{{.Id}}'
```

Các lệnh local trên giúp tìm nguồn nhầm lẫn nhưng **không thay việc query registry**. Khi tag/repository sai, `docker push` có thể đẩy đến nơi không được pipeline phát hành mong muốn nếu tài khoản có quyền. Hãy giữ repository/reference đầy đủ trong biến release và log an toàn.

## 10. Xác minh image không đồng nghĩa xác minh chữ ký

Có ba vấn đề khác nhau:

**Tính toàn vẹn nội dung (integrity).** Digest bảo đảm các manifest/blobs mà bạn tham chiếu được ràng buộc bằng hash. Nếu image đã được pin và kiểm tra đúng digest thì tag mutation không đổi được nội dung của reference đó một cách im lặng.

**Nguồn gốc (authenticity/provenance).** Ai đã build và đẩy image? Mã nguồn, công cụ và phụ thuộc nào tham gia? Digest **không tự trả lời**. Chữ ký số, attestation/provenance và kiểm soát quyền pipeline cung cấp bằng chứng bổ sung, khi được xác minh bằng trust policy thích hợp.

**Tính phù hợp/không có lỗ hổng.** Ngay cả image có signature hợp lệ vẫn có thể chứa CVE, cấu hình nguy hiểm hoặc logic ứng dụng sai. Cần scanning, test, review và chính sách phát hành độc lập.

### Nhãn OCI không phải chữ ký

Ví dụ:

```dockerfile
LABEL org.opencontainers.image.revision="abc123"
LABEL org.opencontainers.image.source="https://example.org/team/api"
```

Các nhãn này hữu ích cho truy vết nhưng do người tạo image cung cấp. Bất cứ ai có thể xây image đều có thể gán nhãn mô tả commit hoặc repository không có thật. **Không dùng label làm bằng chứng xác thực mật mã**.

### SBOM, provenance và signature

Với BuildKit/Buildx, tùy cấu hình và phiên bản, bản dựng có thể phát hành **SBOM** (liệt kê thành phần phần mềm), **provenance attestation** (thông tin quá trình build) và dữ liệu xác minh khác. Các dữ liệu này có thể được gắn với OCI index/artifact và làm xuất hiện entries phụ trong manifest.

Trong quy trình bảo mật:

1. Ghi nhận digest image/index.
2. Thu thập SBOM, provenance và chữ ký **liên kết với đúng digest**.
3. Xác minh chữ ký bằng danh tính/trust root được tổ chức chấp nhận.
4. Đánh giá chính sách về source, builder, dependencies, kiểm thử và vulnerability.
5. Triển khai đúng digest đã được phê duyệt.

Không nên chỉ bật một tùy chọn attestation rồi coi image đã được chứng thực; **bằng chứng phải được kiểm tra**, không chỉ được tạo.

## 11. Registry API: hiểu `Docker-Content-Digest` và yêu cầu xác thực

Registry tương thích Docker Registry HTTP API V2/OCI Distribution có thể trả header `Docker-Content-Digest` khi client truy vấn manifest. Khái niệm này giúp hiểu cách Buildx xác định digest từ registry.

Một yêu cầu HTTP mang tính minh họa:

```http
HEAD /v2/team/api/manifests/1.4.0 HTTP/1.1
Host: registry.example.com
Accept: application/vnd.oci.image.index.v1+json, application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, application/vnd.docker.distribution.manifest.v2+json
Authorization: Bearer <token-hợp-lệ>
```

Nếu có quyền và registry hỗ trợ, response có thể chứa:

```http
Docker-Content-Digest: sha256:<digest-trả-về>
Content-Type: application/vnd.oci.image.index.v1+json
```

Đây là **ví dụ giao thức**, không phải lệnh cần dùng trong lab. Registry có thể trả `401 Unauthorized` trước để yêu cầu token; một số proxy/registry có hành vi và quyền riêng. Header `Accept` cũng có vai trò vì digest cần được hiểu trong ngữ cảnh **media type mà client đã yêu cầu**.

Để tránh xử lý thủ công xác thực/token và các khác biệt định dạng, phần lớn workflow Docker nên ưu tiên:

```bash
docker buildx imagetools inspect REGISTRY/REPOSITORY:TAG
```

Chỉ dùng API trực tiếp khi bạn cần xây một hệ thống kiểm chứng hoặc tự động hóa đặc biệt và đã hiểu auth challenge, TLS, quyền truy cập manifest, pagination/registry behavior tương ứng.

## 12. Troubleshooting: push thành công nhưng image “sai”

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `docker image ls` có tag mới nhưng registry không có | Build chưa push hoặc push sai repository | Xem log push, `docker buildx imagetools inspect` đúng reference |
| `imagetools inspect` báo không tìm thấy | Sai hostname/repository/tag, chưa push, thiếu quyền pull hoặc lỗi registry | Kiểm tra reference đầy đủ, login, TLS, quyền repository |
| Tag trả digest khác digest ghi trong CI | Tag bị ghi đè, pipeline push nhầm hoặc có chuyển đổi manifest/định dạng | Đối chiếu release record và media type; pin digest gốc để điều tra |
| `docker image inspect .Id` khác remote `Digest` | Đang so config digest với manifest/index digest | So sánh cùng cấp đối tượng, không nhầm ID |
| Tag có trên registry nhưng ARM64 pull lỗi | Index thiếu `linux/arm64` hoặc base image/manifest không tương thích | `imagetools inspect`, kiểm tra platform list |
| Image ghi `linux/arm64` nhưng container `exec format error` | Binary bên trong sai kiến trúc hoặc host thiếu hỗ trợ | Kiểm tra binary, cross-compilation, smoke test target |
| Revision label đúng nhưng ứng dụng chạy mã cũ | Layer/artifact build bị reuse không đúng, code build sai hoặc label được gán thủ công | Hash binary/file, source revision, cache và CI artifact |
| Pull theo digest báo `manifest unknown` | Sai digest/repository, manifest đã bị retention/GC loại hoặc chưa được phân phối | Kiểm tra manifest còn trên registry, chính sách giữ release |
| Pull by tag vẫn ra bản cũ | Tag được push sai nơi, cache/endpoint/mirror, image không được tạo lại hoặc đã pin digest khác | Query registry chuẩn, context, deployment reference, rollout |
| Signature đúng nhưng scan thất bại | Chữ ký xác nhận nguồn gốc, không bảo đảm không có CVE | Đọc báo cáo scan và chính sách cập nhật dependency |
| `--load` báo lỗi đa nền tảng | Image store/exporter không hỗ trợ multi-platform như yêu cầu | Dùng `--push` đến registry rồi inspect image index |
| Query registry lỗi x509 hoặc `401` | CA/TLS hoặc credential/token không phù hợp | Kiểm tra chứng chỉ, auth, quyền pull, network và proxy |

### Quy trình điều tra nhanh

```mermaid
flowchart TD
    A["Image deploy sai"] --> B["Ghi reference chính xác đang chạy"]
    B --> C["Query registry: imagetools inspect"]
    C --> D{"Remote digest khớp release record?"}
    D -->|"Không"| E["Kiểm tra push target, tag mutation, race"]
    D -->|"Có"| F["Kiểm tra index và platform"]
    F --> G{"Đúng platform?"}
    G -->|"Không"| H["Xem Buildx --platform và binary target"]
    G -->|"Có"| I["Pull theo digest ở môi trường kiểm thử"]
    I --> J["Inspect labels/config + hash artifact"]
    J --> K["Smoke/integration test"]
    K --> L{"Đúng nghiệp vụ?"}
    L -->|"Không"| M["Điều tra Dockerfile, cache, CI build inputs"]
    L -->|"Có"| N["Kiểm tra rollout/config/secret/data ở runtime"]
```

Nếu đúng digest nhưng ứng dụng vẫn khác kỳ vọng, **đừng liên tục push lại cùng tag mà không ghi nhận bằng chứng**. Hãy xác định commit, binary, file content và runtime configuration đã được chấp nhận; lỗi có thể nằm ở bản dựng trước push hoặc ở cấu hình triển khai sau pull.

## 13. Checklist xác minh image trước khi promotion

Có thể dùng checklist sau cho một lần phát hành:

| Bước | Tiêu chí đạt |
| --- | --- |
| 1. Xác định release inputs | Source revision, Dockerfile, dependency lock và version được ghi nhận |
| 2. Chạy build/test | Pipeline build thành công, các kiểm thử bắt buộc đạt |
| 3. Ghi đúng reference | Registry, repository và tag phát hành chính xác |
| 4. Ghi nhận digest push | Digest manifest/index có trong release metadata |
| 5. Hỏi lại registry | Remote digest khớp expected digest ở cùng cấp đối tượng |
| 6. Kiểm tra các platform | Tất cả target platform được hỗ trợ xuất hiện, không nhầm attestation thành runtime |
| 7. Pull bằng digest | Dùng image reference bất biến thay tag trần |
| 8. Kiểm tra artifact | Labels/revision, hash file hoặc binary và cấu hình khớp đầu vào |
| 9. Test runtime | Smoke/integration test trên đúng kiến trúc, user và runtime assumptions |
| 10. Xác minh supply chain | Signature/provenance/SBOM và scan đáp ứng policy nếu bắt buộc |
| 11. Ghi nhận release | Lưu digest, build run, commit, kết quả kiểm chứng, người/khâu phê duyệt |
| 12. Deploy | Manifest triển khai tham chiếu đúng digest đã được phê duyệt |

Với môi trường có nhiều service (Docker Compose, Kubernetes hoặc hệ thống điều phối khác), nên có release manifest chứa **từng service → image digest** và cấu hình triển khai tương ứng. Điều này giúp rollback đúng image thay vì đoán lại tag có thể đã thay đổi.

## 14. Những hiểu nhầm thường gặp

| Nhận định | Đúng hay sai? | Giải thích |
| --- | --- | --- |
| “`docker push` thành công là đã xác minh image đúng commit.” | **Sai** | Push không chứng minh source/build artifact đúng |
| “`docker image ls` chứng minh registry đang có image.” | **Sai** | Đây là danh sách local |
| “Image ID và registry manifest digest luôn bằng nhau.” | **Sai** | Config digest và manifest digest băm những đối tượng khác nhau |
| “Tag `1.4.0` không thể bị ghi đè.” | **Sai** nếu registry không khóa tag | Chính sách immutability phụ thuộc registry |
| “Pull theo digest giảm nguy cơ tag mutation.” | **Đúng** | Reference được neo vào đối tượng manifest/index |
| “Cùng tag multi-platform nghĩa mọi host chạy cùng binary.” | **Sai** | Mỗi platform có thể dùng layers/binary khác nhau |
| “`--platform linux/arm64` tự sửa binary AMD64 bên trong image.” | **Sai** | Build pipeline phải tạo artifact đúng target |
| “Label ghi revision đủ chứng minh source gốc.” | **Sai** | Label có thể bị gán sai hoặc giả mạo |
| “Chữ ký hợp lệ có nghĩa image không có CVE.” | **Sai** | Chữ ký không thay scanning/kiểm thử |
| “Không có `.RepoDigests` đồng nghĩa push chắc chắn thất bại.” | **Sai** | Metadata local phụ thuộc cách image được quản lý |
| “Một manifest có platform `unknown/unknown` luôn là image lỗi.” | **Sai** | Có thể là attestation/metadata phụ trợ |
| “Digest đã ghi bảo đảm registry giữ image vĩnh viễn.” | **Sai** | Retention/garbage collection vẫn phải được quản lý |

## 15. Câu hỏi và bài tập

**Bài 1 – Sai loại digest.** `docker image inspect` trên máy build trả về `.Id=sha256:A`, còn `docker buildx imagetools inspect` từ registry trả `Digest=sha256:B`. Có thể kết luận push sai không? Cần xác định hai giá trị băm đối tượng nào?

**Bài 2 – Tag bị ghi đè.** CI push `team/api:2.0.0` và ghi digest D1. Một giờ sau query registry cùng tag lại thấy digest D2. Bạn sẽ làm gì trước khi cho phép rollout? Làm thế nào triển khai được đúng hiện vật D1 nếu nó còn tồn tại?

**Bài 3 – Hai kiến trúc.** Index có `linux/amd64` và `linux/arm64` nhưng image ARM64 lỗi khi chạy. Nêu ba kiểm tra ngoài việc nhìn danh sách platform.

**Bài 4 – Label và nội dung.** Image có `org.opencontainers.image.revision=abc123` đúng với commit phát hành, nhưng file binary cho ra version cũ. Vì sao không thể coi label là bằng chứng đủ mạnh? Nên đối chiếu gì?

**Bài 5 – Registry lab.** Bạn build, push và query `localhost:5000/verify-demo:1.0.0`. Hãy viết trình tự lệnh để ghi nhận remote digest, pull reference theo digest, đọc file `/app/build-info.txt` và so sánh hash kỳ vọng.

**Bài 6 – Image đa nền tảng sau push.** `docker image inspect` chỉ thấy một biến thể AMD64, nhưng `imagetools inspect` cho thấy index chứa AMD64 và ARM64. Vì sao hai kết quả có thể cùng đúng?

**Bài 7 – Bảo mật.** Hãy phân biệt vai trò của digest, chữ ký số, provenance attestation, SBOM và vulnerability scanning. Vì sao không nên dùng chỉ một thứ để thay tất cả?

**Bài 8 – Lưu trữ.** Một deployment tham chiếu image theo digest nhưng registry GC xóa manifest đó. Điều gì xảy ra khi một node mới cần pull? Cần chính sách vận hành nào để tránh lỗi này?

### Đáp án định hướng

1. Không. `.Id` thường là config digest; `Digest` remote là manifest hoặc index digest. Chỉ so sánh các digest cùng loại và cùng đối tượng.
2. Chặn rollout theo tag, điều tra ghi đè và quyền push. Nếu registry còn manifest D1, pull/deploy theo `repository@sha256:D1` sau khi kiểm tra lại nội dung và chính sách.
3. Kiểm tra binary architecture, dynamic loader/native dependencies, runtime base/user/permissions, smoke test trên host ARM64 và nguồn artifact của pipeline.
4. Label do builder cung cấp, có thể sai. Kiểm tra hash binary, nội dung file, build inputs/provenance và test ứng dụng đã phát hành.
5. Dùng `docker push`, `docker buildx imagetools inspect` để ghi digest, `docker pull repository@sha256:...`, `docker run --rm ...` và `sha256sum` theo ví dụ lab.
6. Local image store có thể chỉ chứa một biến thể, trong khi registry lưu image index trỏ đến nhiều manifest nền tảng.
7. Digest xác định byte hiện vật; signature xác minh người/khóa ký theo trust policy; provenance mô tả build; SBOM liệt kê thành phần; scan đánh giá rủi ro lỗ hổng. Chúng bổ sung, không thay nhau.
8. Node mới có thể không pull được hiện vật đã pin; cần chính sách retention cho release digest, kiểm tra khả năng truy xuất và rollback, cùng quản lý vòng đời registry.

## Kết luận

**Đúng tag không đồng nghĩa đúng image.** Để xác minh image đã push có đúng nội dung mong muốn, hãy chuẩn bị tiêu chí trước khi build, ghi lại digest của manifest/index đã phát hành, hỏi trực tiếp registry bằng `docker buildx imagetools inspect`, kiểm tra đầy đủ các biến thể kiến trúc, rồi pull theo digest để xác minh cấu hình, artifact và hành vi thực tế.

Digest giúp ràng buộc deployment vào hiện vật cụ thể; labels giúp truy vết; chữ ký/provenance/SBOM và kiểm thử cung cấp bằng chứng bổ sung. Kết hợp các lớp này với quyền registry, chính sách tag bất biến, retention và cơ chế release có kiểm soát sẽ giảm nguy cơ triển khai sai phiên bản, sai kiến trúc hoặc sản phẩm chưa được xác minh khi vận hành Docker.
