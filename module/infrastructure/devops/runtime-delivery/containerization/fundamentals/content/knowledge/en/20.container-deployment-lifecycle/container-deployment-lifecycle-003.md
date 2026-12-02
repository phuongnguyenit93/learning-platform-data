# Cố định phiên bản image và lưu bằng chứng phiên bản đang chạy

Một container production cần chạy từ image đã được xác định rõ và có thể truy xuất lại sau triển khai. Dùng tag như latest, stable hoặc 1.2.0 giúp con người đọc cấu hình dễ hơn, nhưng tag là tên tham chiếu có thể được registry chuyển sang một image khác. Nếu cùng một tag được push lại, hai lần triển khai ở hai thời điểm có thể nhận nội dung khác nhau dù file cấu hình không đổi.

Cách cố định artifact đáng tin cậy là tham chiếu image bằng digest, ví dụ repository@sha256:.... Digest định danh nội dung manifest của image trong registry; với image đa nền tảng, digest có thể định danh một manifest index chứa nhiều manifest theo platform. Khi container đã được tạo, cần lưu thêm image ID mà Docker Engine thực sự dùng, platform, container ID, thời điểm chạy và thông tin build tương ứng. Các bằng chứng này giúp trả lời hai câu hỏi khác nhau: hệ thống đã yêu cầu chạy artifact nào và runtime thực sự đã tạo container từ image nào.

Trong chương **Vòng đời triển khai và cập nhật ứng dụng an toàn**, người học tìm hiểu cách phát hành, cập nhật và xác minh phiên bản ứng dụng trong suốt vòng đời triển khai. Nội dung thuộc module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, nơi người học thực hành đóng gói, phân phối và chạy image, quản lý network, storage, tài nguyên, bảo mật và vòng đời triển khai.

## 1. Vì sao cần cố định phiên bản image?

Image là artifact được build từ Dockerfile, build context, base image, dependency và công cụ build. Khi đã phát hành, một image nên được xem là bất biến. Mỗi thay đổi source, dependency hoặc build input cần tạo một artifact mới có danh tính riêng.

Nếu triển khai chỉ dựa trên tag mutable, cùng cấu hình có thể tạo ra kết quả khác nhau:

~~~text
Ngày 1:
  registry.example.com/team/orders-api:stable
      -> digest sha256:aaa...
  host A pull và chạy image A

Ngày 2:
  registry.example.com/team/orders-api:stable
      -> digest sha256:bbb...
  host B pull và chạy image B

Cùng chuỗi tag stable, nhưng nội dung image khác nhau.
~~~

Điều này làm khó tái lập triển khai, điều tra sự cố, rollback và kiểm toán. Tag vẫn hữu ích để phân loại phiên bản hoặc làm alias dễ đọc, nhưng không đủ làm bằng chứng duy nhất cho nội dung artifact.

### 1.1. Tag, digest và image ID là ba khái niệm khác nhau

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Tag | registry.example.com/team/orders-api:1.4.2 | Tên tham chiếu do registry quản lý; có thể được cập nhật để trỏ tới nội dung khác |
| Registry digest | registry.example.com/team/orders-api@sha256:abc... | Digest của manifest hoặc image index trong registry |
| Image ID | sha256:def... | ID cục bộ của image config object mà Docker Engine dùng để nhận diện image |
| Container ID | 64 ký tự hex | Định danh một container cụ thể được tạo từ image |

Registry digest và image ID thường không giống nhau vì chúng băm các đối tượng khác nhau. Digest của manifest bao gồm tham chiếu tới config và layer; image ID trong Docker thường là digest của config JSON. Không được lấy một giá trị thay thế cho giá trị kia khi lập bằng chứng.

### 1.2. Tag có thể thay đổi dù tên phiên bản trông cố định

Tag 1.4.2 hoặc v1.4.2 không tự động bất biến. Nếu registry cho phép ghi đè tag, một người hoặc pipeline có quyền push có thể cập nhật tag đó để trỏ sang manifest khác.

Có thể dùng tag bất biến nếu registry hỗ trợ immutable tag policy và chính sách được bật cho repository. Dù vậy, deployment record vẫn nên lưu digest vì digest định danh nội dung cụ thể và không phụ thuộc quy ước đặt tag.

### 1.3. Container đang chạy không tự cập nhật khi tag đổi

Container được tạo từ một image ID cụ thể. Nếu registry thay đổi tag mà container đang chạy tham chiếu, filesystem và image ID của container hiện tại không tự thay đổi. Muốn chạy artifact mới, cần pull image mới và tạo lại container hoặc thực hiện rollout theo cơ chế của nền tảng.

Điều này cũng có nghĩa chỉ nhìn tag trong cấu hình chưa đủ để chứng minh container đang chạy bản mới nhất mà nhóm phát hành mong muốn.

## 2. Cố định image bằng digest

Một image reference có thể dùng tag:

~~~text
registry.example.com/team/orders-api:1.4.2
~~~

Hoặc dùng digest:

~~~text
registry.example.com/team/orders-api@sha256:0123456789abcdef...
~~~

Trong triển khai cần khả năng tái lập, ưu tiên digest đã được xác minh và lưu trong deployment configuration. Digest phải là giá trị đầy đủ do registry trả về; chuỗi minh họa rút gọn không dùng được trong triển khai thực tế.

### 2.1. Pull theo digest

~~~bash
docker pull registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Docker yêu cầu nội dung theo digest thay vì yêu cầu registry phân giải một tag có thể thay đổi. Nếu nội dung không còn khả dụng hoặc digest không hợp lệ, thao tác pull thất bại thay vì âm thầm nhận một image khác.

Sau khi pull, kiểm tra metadata:

~~~bash
docker image inspect registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Lưu ý: quyền truy cập registry, chứng thực và chính sách trust vẫn cần được kiểm soát. Digest xác định nội dung, nhưng tự nó không chứng minh ai đã build hoặc nội dung có an toàn hay không.

### 2.2. Chạy container theo digest

~~~bash
docker run -d \
  --name orders-api \
  --pull=always \
  registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Tùy phiên bản Docker CLI, tùy chọn pull có thể có cách hỗ trợ khác nhau. Nếu phiên bản không hỗ trợ --pull=always cho docker run, pull rõ ràng trước rồi chạy bằng cùng digest. Điều quan trọng là không chuyển lại sang tag mutable ở bước tạo container.

### 2.3. Gắn tag dễ đọc cho digest đã phát hành

Registry có thể giữ tag phiên bản để thuận tiện tra cứu:

~~~bash
docker tag LOCAL_IMAGE_ID registry.example.com/team/orders-api:1.4.2
docker push registry.example.com/team/orders-api:1.4.2
~~~

Sau khi push, lấy digest từ kết quả push hoặc truy vấn registry. Deployment configuration nên dùng repository@digest. Tag là alias hỗ trợ con người; digest là định danh artifact được triển khai.

Không giả định digest có thể tính từ tag hoặc image ID bằng cách ghép chuỗi. Hãy lấy digest từ registry hoặc công cụ OCI tương thích.

## 3. Image đa nền tảng và manifest index

Một tag hoặc digest có thể đại diện cho image index chứa nhiều manifest theo nền tảng, ví dụ linux/amd64 và linux/arm64. Docker client chọn manifest phù hợp với platform của host khi pull image index.

~~~text
orders-api@sha256:INDEX_DIGEST
  |
  +-- linux/amd64 -> manifest digest A
  |                   |
  |                   +-- config digest
  |                   +-- layer digests
  |
  +-- linux/arm64 -> manifest digest B
                      |
                      +-- config digest
                      +-- layer digests
~~~

Digest của index cố định tập nội dung và các tham chiếu platform của index đó. Tuy nhiên, để giải thích chính xác artifact được host chạy, deployment record nên lưu cả platform mà host chọn và manifest digest tương ứng nếu registry/tooling cung cấp.

### 3.1. Xem manifest và platform

Với Docker Buildx:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api:1.4.2
~~~

Lệnh hiển thị thông tin manifest/index và các platform được công bố. Có thể truy vấn theo digest:

~~~bash
docker buildx imagetools inspect registry.example.com/team/orders-api@sha256:INDEX_DIGEST
~~~

Kiểm tra platform của image cục bộ:

~~~bash
docker image inspect --format 'os={{.Os}} arch={{.Architecture}} variant={{.Variant}} id={{.Id}}' LOCAL_IMAGE
~~~

Không dùng cùng một platform label cho mọi host nếu fleet có nhiều kiến trúc. Ghi lại OS, architecture và variant khi chúng có ý nghĩa với artifact.

### 3.2. Digest nào nên đưa vào deployment?

Nếu muốn deployment chọn đúng image index đa nền tảng đã phát hành, dùng digest của index và khai báo platform/kiến trúc của node trong deployment record. Nếu quy trình yêu cầu cố định một artifact platform cụ thể, có thể dùng digest của manifest nền tảng đó.

Phải bảo đảm công cụ deploy và runtime hỗ trợ reference đã chọn. Một số công cụ hiển thị digest của index, trong khi runtime có thể báo image identifier gắn với manifest platform hoặc config. Vì vậy, lưu nguyên giá trị từng nguồn cùng tên trường của nó; không gộp tất cả thành một trường chung tên image digest.

## 4. Cố định image trong Docker Compose

Trong Compose file, có thể khai báo image theo digest:

~~~yaml
services:
  api:
    image: registry.example.com/team/orders-api@sha256:FULL_DIGEST
    ports:
      - "8080:8080"
    restart: unless-stopped
~~~

Khi dùng digest, Compose sẽ tham chiếu artifact cụ thể. Không khai báo tag và digest theo hai trường khác nhau rồi giả định Compose tự kiểm tra chúng khớp nhau. Nếu muốn lưu tag dễ đọc, ghi nó trong deployment metadata hoặc OCI labels, còn trường image của service dùng digest.

### 4.1. Kiểm tra cấu hình đã render

~~~bash
docker compose config
~~~

Lệnh render Compose model sau khi xử lý file và biến nội suy. Kiểm tra trường image của từng service có digest đầy đủ. Output config có thể chứa giá trị biến môi trường nhạy cảm; không lưu nguyên văn vào artifact công khai nếu file có secret.

Có thể chỉ kiểm tra các image reference từ file đã render bằng công cụ YAML phù hợp trong pipeline. Hãy giữ kiểm tra này trong CI để chặn deployment dùng tag mutable ngoài chính sách.

### 4.2. Pull và recreate theo digest

~~~bash
docker compose pull
docker compose up -d --force-recreate
~~~

Compose pull image được tham chiếu trong file; up tạo hoặc thay container theo cấu hình. Khi digest trong file đổi, container cần được recreate để chạy artifact mới. Với phiên bản Compose hỗ trợ, có thể dùng tùy chọn pull phù hợp trong lệnh up, nhưng pipeline nên tách rõ bước pull và kiểm tra để lưu bằng chứng.

Nếu digest không đổi, recreate container vẫn tạo một container mới từ cùng artifact. Điều này có thể hữu ích khi cần áp dụng thay đổi cấu hình runtime, nhưng không phải là cập nhật image.

### 4.3. Nhiều file Compose và override

Khi dùng nhiều file Compose, image cuối cùng có thể bị override bởi file sau. Cần kiểm tra cấu hình đã hợp nhất:

~~~bash
docker compose -f compose.yaml -f compose.production.yaml config
~~~

Không chỉ kiểm tra file gốc. Deployment record nên ghi danh sách file Compose và digest của từng image sau khi merge, cùng commit của các file cấu hình.

## 5. Cố định image trong pipeline CI/CD

Một pipeline phát hành có thể chia thành các bước:

1. Xác định source commit.
2. Build image từ base image và dependency đã cố định.
3. Gắn metadata như source revision, version và build time.
4. Quét image và tạo SBOM.
5. Tạo provenance/attestation nếu quy trình hỗ trợ.
6. Push image vào registry.
7. Lấy digest trả về từ registry.
8. Xác minh chữ ký, provenance và chính sách phát hành.
9. Cập nhật deployment configuration bằng digest.
10. Rollout và thu thập bằng chứng runtime.

Không dùng tag mới được sinh từ branch làm bằng chứng duy nhất. Gắn commit SHA vào tag hoặc OCI label giúp tra cứu, nhưng digest vẫn là danh tính nội dung.

### 5.1. Dùng tag duy nhất cho bước build

Ví dụ:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.revision=FULL_GIT_COMMIT \
  --label org.opencontainers.image.version=1.4.2 \
  -t registry.example.com/team/orders-api:build-FULL_GIT_COMMIT \
  --push \
  .
~~~

Tag build duy nhất giúp tìm artifact sau khi push. Sau đó lấy digest từ output push hoặc truy vấn registry và ghi vào deployment manifest. Không dùng tag build làm giá trị pin nếu registry cho phép ghi đè.

### 5.2. Gắn OCI labels

Một số label chuẩn thường dùng:

| Label | Mục đích |
|---|---|
| org.opencontainers.image.created | Thời điểm tạo artifact |
| org.opencontainers.image.version | Phiên bản ứng dụng hoặc bản phát hành |
| org.opencontainers.image.revision | Commit source tương ứng |
| org.opencontainers.image.source | URL repository source |
| org.opencontainers.image.title | Tên artifact |
| org.opencontainers.image.description | Mô tả image |
| org.opencontainers.image.vendor | Đơn vị phát hành |

Labels giúp liên kết image với source và release. Chúng là metadata, không phải bằng chứng mật mã: người có quyền build hoặc sửa image có thể khai báo giá trị tùy ý. Cần đối chiếu với CI provenance, signature và registry digest.

Không đặt token, password, private key hoặc dữ liệu nhạy cảm vào labels. Metadata có thể được đọc qua image inspect, registry API và event.

### 5.3. Lưu digest từ kết quả push

Buildx có thể xuất metadata build ra file:

~~~bash
docker buildx build \
  --tag registry.example.com/team/orders-api:build-12345 \
  --push \
  --metadata-file build-metadata.json \
  .
~~~

Metadata output có thể chứa digest và thông tin build tùy phiên bản Buildx. Bảo vệ file theo chính sách artifact, đọc đúng trường digest mà công cụ cung cấp và xác minh với registry. Không tự đoán JSON path dựa trên phiên bản khác; cố định phiên bản Buildx trong pipeline và kiểm tra schema output.

Nếu pipeline dùng công cụ khác, lưu nguyên output digest của thao tác push cùng registry, repository và platform.

## 6. Bằng chứng phiên bản image đang chạy

Bằng chứng runtime cần phân biệt tham chiếu được yêu cầu và image thực tế. Với Docker, hai trường quan trọng trong container inspect là:

- Config.Image: chuỗi image reference được dùng khi tạo container, có thể là tag hoặc digest.
- Image: image ID/config digest mà container được tạo từ đó.

Để xác định registry digest, cần đối chiếu image ID với metadata image cục bộ hoặc registry. RepoDigests có thể chứa repository@digest liên kết với image đã pull; nếu không có, phải lấy digest từ registry hoặc build record.

### 6.1. Ghi container ID, trạng thái và image reference

~~~bash
docker inspect --format 'container_id={{.Id}} created={{.Created}} status={{.State.Status}} started_at={{.State.StartedAt}} image_ref={{.Config.Image}} image_id={{.Image}}' orders-api
~~~

Output ghi:

- Container ID: định danh đối tượng runtime.
- Created và StartedAt: mốc tạo và bắt đầu chạy.
- State.Status: trạng thái tại thời điểm truy vấn.
- Config.Image: reference đã yêu cầu khi tạo container.
- Image: image ID thực tế gắn với container.

Lưu output cùng thời điểm thu thập và daemon/host identity. Nếu container đã bị recreate, container ID cũ và mới khác nhau; giữ cả hai bản ghi để có lịch sử rollout.

### 6.2. Đối chiếu image ID với registry digest

Lấy image ID từ container:

~~~bash
docker inspect --format '{{.Image}}' orders-api
~~~

Dùng giá trị nhận được để xem metadata image:

~~~bash
docker image inspect --format 'id={{.Id}} os={{.Os}} arch={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' sha256:IMAGE_CONFIG_ID
~~~

Nếu RepoDigests có giá trị, lưu nguyên repository@digest. Nếu danh sách rỗng, không suy ra image không có nguồn gốc; image có thể được build cục bộ hoặc metadata registry chưa được gắn. Đối chiếu image ID với build record và truy vấn registry theo digest.

### 6.3. Lưu image inspect có chọn lọc

Có thể lưu metadata image dưới dạng JSON:

~~~bash
docker image inspect sha256:IMAGE_CONFIG_ID > image-inspect.json
~~~

Image inspect có thể chứa biến môi trường, command, labels hoặc thông tin nội bộ. Kiểm tra nội dung và bảo vệ file trước khi upload vào ticket hoặc kho dùng chung. Trong hồ sơ thông thường, ưu tiên xuất các trường cần thiết thay vì toàn bộ cấu hình.

Tương tự, không lưu toàn bộ docker inspect container một cách vô điều kiện. Config.Env, mount source, command và labels có thể tiết lộ secret hoặc đường dẫn nhạy cảm.

## 7. Thu thập bằng chứng bằng script

Một script đơn giản có thể ghi các trường runtime cần thiết. Ví dụ shell:

~~~bash
#!/bin/sh
set -eu

CONTAINER_NAME="orders-api"
OUTPUT="runtime-evidence.txt"

docker inspect --format \
  'container_id={{.Id}} created={{.Created}} status={{.State.Status}} started_at={{.State.StartedAt}} requested_image={{.Config.Image}} image_id={{.Image}}' \
  "$CONTAINER_NAME" > "$OUTPUT"

IMAGE_ID="$(docker inspect --format '{{.Image}}' "$CONTAINER_NAME")"

docker image inspect --format \
  'image_id={{.Id}} os={{.Os}} architecture={{.Architecture}} variant={{.Variant}} repo_digests={{json .RepoDigests}}' \
  "$IMAGE_ID" >> "$OUTPUT"

docker context show >> "$OUTPUT"
docker version --format 'client={{.Client.Version}} server={{.Server.Version}}' >> "$OUTPUT"
date -u '+collected_at=%Y-%m-%dT%H:%M:%SZ' >> "$OUTPUT"
~~~

Script giả định Docker CLI có quyền truy cập daemon và container đã tồn tại. Trong PowerShell, cú pháp biến và chuyển hướng khác; cần viết phiên bản phù hợp với runner thay vì chạy nguyên shell script POSIX.

### 7.1. Ghi daemon identity

docker context show chỉ ghi tên context hiện hành. Để hồ sơ có ý nghĩa lâu dài, ghi thêm endpoint/host identity từ inventory hoặc cấu hình triển khai đã được quản lý. Không lưu thông tin xác thực trong context hoặc credential helper vào bằng chứng.

Có thể lấy một phần thông tin daemon:

~~~bash
docker info --format 'name={{.Name}} id={{.ID}} operating_system={{.OperatingSystem}} architecture={{.Architecture}}'
~~~

Output và field có thể thay đổi theo Engine version. Kết hợp với host inventory ID, môi trường và cluster/node identity do nền tảng quản lý.

### 7.2. Ghi thời điểm UTC

Lưu thời điểm thu thập theo UTC để đối chiếu giữa các host. Timestamp Created và StartedAt từ Docker inspect cũng cần được giữ nguyên; đừng thay chúng bằng thời điểm script chạy. Chênh lệch giữa thời điểm tạo, bắt đầu và thu thập giúp xác định container đã chạy bao lâu.

Đồng bộ clock host bằng NTP hoặc cơ chế time synchronization của nền tảng. Nếu clock lệch, event và deployment record có thể khó đối chiếu chính xác.

### 7.3. Lưu kết quả như một deployment evidence bundle

Một hồ sơ phát hành có thể gồm:

~~~text
release-2026-12-01/
  release.json
  image-digest.txt
  manifest-platforms.txt
  runtime-evidence.txt
  deployment-config.yaml
  sbom.spdx.json
  provenance.json
  signature-verification.txt
~~~

Chỉ lưu các file thực sự được tạo trong pipeline. Không tạo file giả để lấp cấu trúc. Bảo vệ deployment-config.yaml nếu có biến nội suy hoặc tham số nhạy cảm; bản lưu nên được sanitize và gắn digest của cấu hình gốc nếu cần bằng chứng toàn vẹn.

## 8. Bằng chứng bổ sung từ ứng dụng và image metadata

Image digest xác định nội dung image, nhưng người vận hành thường cần biết source revision, build pipeline và phiên bản ứng dụng.

Nên kết hợp:

- Registry digest của manifest/index.
- Platform manifest digest nếu cần xác định biến thể được chọn.
- Docker image ID/config digest.
- Container ID và trạng thái runtime.
- OCI labels về version, revision, source và created.
- CI run ID, builder identity và source commit.
- SBOM gắn với digest.
- Provenance/attestation và kết quả xác minh chữ ký.
- Deployment ID, môi trường, node và thời điểm rollout.
- Phiên bản ứng dụng do endpoint hoặc telemetry ứng dụng báo cáo nếu có.

### 8.1. Phiên bản ứng dụng không thay thế image digest

Endpoint /version có thể trả:

~~~json
{
  "application": "orders-api",
  "version": "1.4.2",
  "revision": "a1b2c3d4"
}
~~~

Thông tin này hữu ích để xác minh ứng dụng đang chạy đúng source revision. Tuy nhiên, nó có thể bị cấu hình sai hoặc không phản ánh toàn bộ filesystem image. Lưu nó cùng image digest và container identity, không dùng thay cho digest.

### 8.2. SBOM gắn với artifact

Software Bill of Materials liệt kê thành phần phần mềm có trong image. SBOM cần gắn với digest cụ thể để biết nó mô tả artifact nào. Nếu build lại cùng tag nhưng nội dung khác, SBOM cũ không còn là bằng chứng đúng cho image mới.

Có thể tạo SBOM bằng công cụ tương thích như Syft:

~~~bash
syft registry.example.com/team/orders-api@sha256:FULL_DIGEST -o spdx-json > sbom.spdx.json
~~~

Lưu phiên bản công cụ và digest đầu vào cùng kết quả. Kiểm tra output không chứa dữ liệu nhạy cảm ngoài phạm vi mong muốn.

### 8.3. Provenance và chữ ký

Provenance mô tả nguồn đầu vào, builder và quy trình tạo artifact. Chữ ký giúp xác minh artifact hoặc attestation đến từ danh tính được tin cậy. Có thể dùng công cụ như Cosign hoặc hệ thống ký artifact của tổ chức.

Quy trình xác minh phải kiểm tra danh tính signer, issuer, repository, source revision và policy, không chỉ xác nhận rằng có một chữ ký bất kỳ. Digest là khóa nối giữa image, SBOM, provenance và chữ ký.

Không coi OCI label hoặc tag là chữ ký. Metadata tự khai báo có thể bị thay đổi bởi người có quyền build/push.

## 9. Rollout và xác minh phiên bản sau triển khai

Sau khi cập nhật deployment configuration sang digest mới:

1. Pull artifact theo digest.
2. Xác minh chữ ký/provenance theo policy.
3. Kiểm tra platform mà node sẽ chạy.
4. Tạo container mới hoặc rollout workload.
5. Chờ health/readiness đạt yêu cầu.
6. Thu thập container ID, image reference và image ID.
7. Đối chiếu registry digest, platform, source revision và release record.
8. Kiểm tra tất cả replica, không chỉ một container.
9. Lưu bằng chứng trước khi cleanup container cũ nếu cần lịch sử.

### 9.1. Kiểm tra từng replica

Một service có nhiều replica có thể tạm thời chạy nhiều phiên bản trong quá trình rolling update. Hãy thu thập bằng chứng theo từng container ID hoặc pod UID. Không lấy một container đại diện rồi kết luận toàn bộ service đã cập nhật.

Trong Docker Compose:

~~~bash
docker compose ps --all
docker ps --no-trunc --filter label=com.docker.compose.project=orders-production
~~~

Lấy container ID từng replica rồi inspect image reference và image ID. Đối chiếu tất cả với digest mục tiêu.

### 9.2. Container cũ vẫn tồn tại sau khi tag thay đổi

Nếu tag được cập nhật trong registry, container hiện tại vẫn chạy image ID cũ. Cần recreate hoặc rollout để dùng image mới. Chỉ chạy docker pull không thay đổi filesystem của container đã tồn tại.

Ví dụ với Compose:

~~~bash
docker compose pull
docker compose up -d --force-recreate
~~~

Sau đó kiểm tra container ID mới, thời điểm Created/StartedAt và image ID. Nếu digest trong Compose không đổi, thao tác recreate có thể vẫn dùng cùng artifact.

### 9.3. Xác minh ứng dụng đã sẵn sàng

Image digest đúng chưa đủ để kết luận rollout thành công. Kiểm tra health check, readiness, request thực tế, error rate và dependency. Lưu thời điểm readiness thành công cùng release record.

Một container có thể đang running nhưng ứng dụng chưa phục vụ được request. Trạng thái runtime và trạng thái ứng dụng là hai bằng chứng riêng.

## 10. Rollback bằng digest

Rollback cần một artifact đã biết và đã được giữ lại. Nếu deployment trước dùng tag mutable, tag đó có thể đã trỏ sang nội dung khác kể từ lần phát hành.

Lưu digest của từng release đã được phê duyệt:

~~~text
orders-api
  release 1.4.1 -> sha256:PREVIOUS_DIGEST
  release 1.4.2 -> sha256:CURRENT_DIGEST
~~~

Khi rollback, cập nhật deployment configuration về digest trước đó, xác minh chữ ký/provenance nếu policy yêu cầu và rollout lại. Không giả định chỉ đổi tag về tên phiên bản cũ sẽ khôi phục đúng artifact.

### 10.1. Giữ artifact đủ lâu

Registry retention policy phải giữ các digest cần cho rollback, điều tra và yêu cầu tuân thủ. Không xóa manifest/blob của release cũ khi vẫn còn deployment hoặc kế hoạch rollback phụ thuộc vào nó.

Tag có thể bị xóa nhưng digest vẫn còn nếu manifest còn được tham chiếu hoặc registry chưa garbage collect. Ngược lại, sau garbage collection, digest có thể không còn pull được. Quy trình retention phải dựa trên artifact và deployment record, không chỉ danh sách tag.

### 10.2. Không rollback bằng cách sửa container đang chạy

Không sửa trực tiếp filesystem trong container để giả lập phiên bản trước. Thao tác đó tạo trạng thái không còn khớp image digest và khó tái lập. Rollback đúng là triển khai lại artifact bất biến đã được phê duyệt.

## 11. Docker Compose deployment record

Một release record tối thiểu có thể lưu:

~~~yaml
application: orders-api
environment: production
release: 1.4.2
source_revision: a1b2c3d4
image:
  reference: registry.example.com/team/orders-api
  digest: sha256:FULL_DIGEST
  platform: linux/amd64
deployment:
  id: deploy-2026-1201-0042
  started_at: "2026-12-01T08:30:00Z"
  completed_at: "2026-12-01T08:32:14Z"
  config_revision: f6e5d4c3
runtime:
  container_id: FULL_CONTAINER_ID
  image_id: sha256:IMAGE_CONFIG_DIGEST
  status: running
  verified_at: "2026-12-01T08:33:00Z"
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc. Dùng digest đầy đủ, ID thật và timestamp thực tế. Không điền giá trị giả hoặc dùng chuỗi mẫu trong hồ sơ phát hành.

### 11.1. Tách release metadata khỏi secret runtime

Không lưu password, token, private key hoặc toàn bộ environment vào release record. Nếu cần chứng minh cấu hình runtime, lưu digest của file cấu hình đã sanitize, revision của secret reference hoặc version ID từ secret manager; không lưu giá trị secret.

### 11.2. Toàn vẹn hồ sơ bằng chứng

Có thể lưu release record trong hệ thống artifact có versioning, ký record hoặc ghi vào hệ thống audit bất biến. Đảm bảo:

- Có quyền ghi và đọc được kiểm soát.
- Gắn hồ sơ với release ID và image digest.
- Có timestamp và danh tính pipeline/operator.
- Không thể âm thầm sửa hồ sơ mà không để lại dấu vết.
- Retention phù hợp thời hạn điều tra và rollback.

## 12. Tình huống Kubernetes

Nếu triển khai container qua Kubernetes, khai báo image theo digest trong Pod template:

~~~yaml
containers:
  - name: api
    image: registry.example.com/team/orders-api@sha256:FULL_DIGEST
~~~

Sau khi pod chạy, Kubernetes Pod status có thể cung cấp containerStatuses[].imageID. Giá trị này do container runtime báo cáo và format có thể khác giữa containerd, CRI-O hoặc runtime khác.

Lấy thông tin:

~~~bash
kubectl get pod orders-api-xxxxx -o jsonpath='{range .status.containerStatuses[*]}{.name}{" "}{.image}{" "}{.imageID}{"\n"}{end}'
~~~

Lưu pod UID, node name, container ID, image đã khai báo, imageID runtime và thời điểm bắt đầu. Một Deployment có nhiều Pod; kiểm tra tất cả Pod thuộc rollout.

Không so sánh imageID với Docker image ID bằng cách giả định format giống nhau. Đối chiếu theo runtime, registry digest và platform manifest tương ứng.

## 13. Bằng chứng cần lưu theo từng thời điểm

| Giai đoạn | Bằng chứng |
|---|---|
| Source | Git repository, commit SHA, trạng thái working tree và revision của Dockerfile |
| Build | Pipeline ID, builder/version, build parameters không nhạy cảm, base image digest |
| Artifact | Repository, tag, manifest/index digest, platform manifest digest nếu có |
| Trust | Signature verification, signer identity, provenance, SBOM |
| Deployment | Deployment ID, config revision, môi trường, host/node, thời điểm |
| Runtime | Container ID, image reference, image ID, OS/architecture, Created/StartedAt, trạng thái |
| Application | Version/revision endpoint, health/readiness và telemetry liên quan |
| Rollback | Digest trước đó, thời điểm và kết quả rollback |

Lưu bằng chứng ở từng giai đoạn thay vì đợi tới khi xảy ra sự cố. Sau khi container cũ bị xóa, một số metadata runtime có thể không còn truy vấn được.

## 14. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng latest trong production | Cùng cấu hình có thể nhận artifact khác nhau | Pin digest và lưu release record |
| Cho rằng tag semver bất biến | Tag có thể bị ghi đè | Bật immutable tag policy và dùng digest |
| Nhầm registry digest với image ID | Đối chiếu sai artifact | Lưu từng loại ID với tên trường rõ ràng |
| Chỉ ghi Config.Image | Không biết nội dung thực tế nếu reference là tag mutable | Ghi thêm container Image ID và RepoDigests/registry evidence |
| Chỉ kiểm tra một replica | Có thể bỏ sót container còn chạy phiên bản cũ | Kiểm tra mọi container/pod |
| Pull image nhưng không recreate | Container hiện tại vẫn dùng image ID cũ | Rollout/recreate rồi xác minh runtime |
| Dùng tag cũ để rollback | Tag có thể đã bị đổi nội dung | Rollback theo digest đã lưu |
| Không lưu platform | Khó giải thích manifest được chọn trên host đa kiến trúc | Ghi OS/architecture/variant và manifest phù hợp |
| Lưu toàn bộ inspect output | Có thể lộ environment hoặc mount path nhạy cảm | Chỉ xuất trường cần thiết và sanitize |
| Không giữ artifact cũ | Không thể pull lại để rollback/điều tra | Thiết kế retention theo digest và release |
| Dùng OCI labels làm bằng chứng duy nhất | Metadata tự khai báo có thể không đáng tin | Đối chiếu provenance, signature và CI record |

## 15. Quy trình chuẩn cho một lần phát hành

1. Chốt source commit và cấu hình build.
2. Cố định base image và dependency theo digest hoặc lockfile phù hợp.
3. Build image với tag duy nhất phục vụ truy vết.
4. Tạo SBOM và provenance, ký artifact theo policy.
5. Push image và lấy manifest/index digest từ registry.
6. Kiểm tra platform manifests và lưu digest liên quan.
7. Xác minh signature, provenance và kết quả scan.
8. Cập nhật Compose/Kubernetes manifest bằng digest.
9. Lưu deployment config revision và release ID.
10. Pull và rollout image đã pin.
11. Kiểm tra mọi replica/pod, container ID và image ID thực tế.
12. Xác minh application version, health/readiness và telemetry.
13. Lưu runtime evidence cùng daemon/node identity và timestamp UTC.
14. Giữ artifact trước đó theo retention để rollback.
15. Đóng release record sau khi xác nhận rollout và bằng chứng đầy đủ.

## 16. Checklist trước khi phát hành

- Image reference trong production dùng digest đầy đủ.
- Tag dễ đọc được quản lý theo immutable policy nếu tổ chức yêu cầu.
- Registry digest được lấy từ kết quả push hoặc registry, không tự suy đoán.
- Đã phân biệt manifest/index digest với Docker image ID.
- Đã ghi platform và manifest tương ứng cho host đa kiến trúc.
- OCI labels liên kết source revision và release nhưng không chứa secret.
- SBOM, provenance và signature được gắn với digest chính xác.
- Deployment config sau khi merge/override vẫn dùng digest đã phê duyệt.
- Đã xác minh tất cả replica/pod sau rollout.
- Runtime evidence có container ID, requested image reference, image ID và timestamp.
- Đã đối chiếu RepoDigests hoặc registry evidence.
- Đã lưu daemon/host/node identity.
- Không lưu environment hoặc inspect output có secret vào hồ sơ công khai.
- Có health/readiness và application version evidence.
- Digest release trước đó vẫn pull được theo retention policy.
- Rollback dùng digest đã biết, không phụ thuộc tag mutable.

## 17. Nguyên tắc kết luận

Tag giúp con người nhận diện phiên bản, còn digest cố định nội dung artifact được triển khai. Image ID của Docker là định danh config cục bộ và khác registry manifest/index digest; container ID lại định danh một lần chạy cụ thể. Với image đa nền tảng, cần lưu platform và manifest được chọn để giải thích chính xác artifact trên từng host.

Một deployment record có thể kiểm chứng phải nối source commit, build pipeline, registry digest, platform, container ID, image ID và thời điểm runtime. Thu thập bằng chứng ngay sau rollout, kiểm tra tất cả replica, kết hợp image metadata với health và application version, đồng thời bảo vệ hồ sơ khỏi lộ secret. Khi rollback, triển khai lại digest cũ đã lưu thay vì dựa vào tag có thể đã thay đổi.
