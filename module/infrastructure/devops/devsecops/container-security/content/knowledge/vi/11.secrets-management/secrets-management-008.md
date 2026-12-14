# Phát hiện bí mật bị đóng gói nhầm trong image

> **Chương:** Quản lý bí mật  
> **Module:** DEVSECOPS_CONTAINER_SECURITY  
> **Bối cảnh:** Trong chuỗi bảo mật container từ build, phân phối đến runtime, việc quét lỗ hổng, tạo SBOM và bảo vệ registry chỉ có hiệu quả đầy đủ khi image không mang theo thông tin xác thực. Bài này tập trung phát hiện bí mật bị đưa nhầm vào image, xác định đường rò rỉ và kiểm chứng bản sửa trước khi phát hành.

## Mục tiêu học tập

Sau khi học xong, người học có thể:

1. Phân biệt **secret có trong filesystem đang chạy**, **secret còn trong layer đã bị che/xóa**, **secret trong cấu hình/history/metadata** và dữ liệu nhạy cảm tồn tại trong **build cache, log, provenance**.
2. Nhận ra các nguyên nhân phổ biến: `COPY . .`, chép `.env`/khóa riêng, `ARG` và `ENV`, script build, cache phụ thuộc riêng tư, và lỗi cấu hình multi-stage build.
3. Sử dụng các kiểm tra độc lập: xem Dockerfile, `docker image inspect`, `docker history`, quét secret trong image bằng Trivy và kiểm tra archive/layer khi cần điều tra sâu.
4. Tự tái hiện bằng **secret giả** một trường hợp file còn trong image, một trường hợp đã bị xóa khỏi filesystem cuối nhưng vẫn còn trong layer, và một cách build an toàn hơn.
5. Thiết kế cổng kiểm tra CI/CD, xử lý false positive/false negative và lập phương án ứng phó khi đã phát hành image chứa secret thật.

> **Quy tắc của toàn bài thực hành:** Chỉ dùng chuỗi giả `TRAINING_NOT_REAL_73154962`. Không thử với token, khóa SSH, certificate riêng tư, `.env` hay tài khoản thật; không công khai log, báo cáo scan hoặc archive nghi ngờ chứa secret.

## 1. “Bí mật nằm trong image” nghĩa là gì?

**Secret** là thông tin được dùng để chứng minh danh tính, truy cập tài nguyên hoặc bảo vệ dữ liệu và cần được giới hạn người biết: mật khẩu, API token, private key, credential cloud, SSH key, signing key, chứng chỉ có private key, chuỗi kết nối kèm mật khẩu, kubeconfig có credential, npm/PyPI token, file `.dockerconfigjson`, v.v.

Không phải mọi chuỗi có tên `password` đều là secret thật. Ngược lại, secret có thể nằm trong file không mang tên “secret”, được mã hóa/biến đổi, hoặc xuất hiện trong output của một lệnh build. **Phát hiện** là quá trình tìm bằng chứng có thể kiểm chứng, xác định mức độ lộ và giảm thiểu ảnh hưởng; một câu lệnh `grep` hoặc kết quả “0 findings” của scanner chưa đủ để kết luận an toàn.

### Các bề mặt cần kiểm tra

| Bề mặt | Secret bị đưa vào bằng cách nào? | Người khác có thể thấy ở đâu? | Phép kiểm tra phù hợp |
| --- | --- | --- | --- |
| **Filesystem cuối** | `COPY . .`, `ADD`, package chứa token, file cấu hình app | Container chạy từ image, người tải image, scanner image | Secret scanner trên image và kiểm tra cây file |
| **Layer cũ** | `COPY token` rồi `RUN rm token` trong bước sau | Image archive, layer blob trong registry, cache có chứa layer | Kiểm tra lịch sử build và từng layer/archive |
| **Image config** | `ENV API_KEY=...` hoặc giá trị `ENV` sinh từ `ARG` | OCI/Docker image config, `docker image inspect` | Kiểm tra `Config.Env`, label và các trường cấu hình nhạy cảm |
| **Image history / provenance** | Đưa token vào build arg, lệnh `RUN`, template sinh lệnh | `docker history --no-trunc`, attestation theo chế độ xuất | Xem history, build provenance và CI definition |
| **Build cache / stage trung gian** | Download repo riêng tư, copy credential vào stage, export cache rộng | Builder, cache backend, registry cache; có thể không nằm trong image cuối | Kiểm tra Dockerfile, quyền builder, cache export và lưu trữ |
| **Log/artifact CI** | `set -x`, `echo token`, command line lộ giá trị, report scan | CI console, artifact store và hệ thống logging | Soát log có kiểm soát, cấu hình redaction và quyền truy cập |

**Phân biệt quan trọng:** Một image có thể sạch khi chạy `find /` nhưng vẫn chứa secret trong layer cũ. Một image cũng có thể không chứa secret mà **quá trình build** vẫn đã làm lộ secret qua log/cache. Bài này kiểm tra cả hai hướng, nhưng phạm vi phát hiện “trong image” chủ yếu là filesystem, layer và metadata của artifact.

## 2. Vì sao xóa file sau khi `COPY` không giải quyết rủi ro?

Container image thường có nhiều layer. Mỗi instruction tạo thay đổi filesystem; khi file bị xóa ở layer sau, image biểu diễn thao tác che/xóa (thường bằng *whiteout*) thay vì quay lại xóa dữ liệu trong layer trước.

~~~mermaid
flowchart TB
  A["Layer 1: FROM alpine<br/>base filesystem"] --> B["Layer 2: COPY .env /app/.env<br/>chứa credential"]
  B --> C["Layer 3: RUN rm /app/.env<br/>đánh dấu file đã xóa"]
  C --> D["Merged final filesystem<br/>không thấy /app/.env"]
  B -. "dữ liệu layer cũ vẫn có thể được tải" .-> E["Image archive / Registry layers"]
~~~

Dockerfile dễ gây hiểu nhầm:

~~~dockerfile
FROM alpine:3.21
WORKDIR /app
COPY .env .env
RUN rm .env
CMD ["sh"]
~~~

Lệnh xóa ở instruction thứ ba chỉ làm file không còn hiển thị ở filesystem kết quả. Nếu layer `COPY` đã được xuất cùng image, dữ liệu vẫn có thể được giải nén từ layer đó. **Lệnh `docker run` kiểm tra file không tồn tại không chứng minh image archive sạch.**

Một Dockerfile nhiều stage cần đánh giá tinh tế hơn:

~~~dockerfile
FROM alpine:3.21 AS builder
COPY private-config.txt /tmp/private-config.txt
RUN echo "do build" && rm -f /tmp/private-config.txt

FROM alpine:3.21
COPY --from=builder /bin/sh /bin/sh
CMD ["/bin/sh"]
~~~

Image final **thường không chứa toàn bộ layer của stage `builder`** nếu chỉ xuất stage cuối và chỉ `COPY --from` các artifact cần thiết. Tuy vậy, builder/cache, image stage trung gian nếu xuất riêng, hoặc artifact được chép sang stage cuối vẫn có thể lộ dữ liệu. Do đó multi-stage là kỹ thuật giảm bề mặt image phát hành, không phải giải pháp bảo vệ secret trong quá trình build.

## 3. Các nguyên nhân phổ biến và tín hiệu cảnh báo

### 3.1. Copy cả build context

~~~dockerfile
FROM node:22-alpine
WORKDIR /srv/app
COPY . .
RUN npm ci --omit=dev
CMD ["node", "server.js"]
~~~

Nếu context chứa `.env.production`, `id_rsa`, `.npmrc` với token hoặc `kubeconfig`, lệnh `COPY . .` có thể đưa chúng vào image. `.gitignore` không phải `.dockerignore`; file không được Git theo dõi **vẫn có thể** nằm trong context khi build từ thư mục local.

Biện pháp phòng ngừa:

~~~dockerignore
# Bản minh họa denylist, cần kết hợp giới hạn context / COPY tường minh.
.git
**/.env
**/.env.*
**/*.pem
**/id_rsa
**/id_ed25519
**/.npmrc
**/kubeconfig
**/*.key
~~~

Denylist có thể bỏ sót tên/đuôi mới. Với release build, nên dùng **context tối thiểu**, allowlist theo nhu cầu, `COPY package*.json ./` và `COPY src/ ./src/` thay vì copy toàn bộ repo. Nếu có ignore file riêng theo Dockerfile (ví dụ `Release.Dockerfile.dockerignore`), phải xem file đó vì nó được ưu tiên hơn `.dockerignore` chung.

### 3.2. Gán secrets vào `ENV` hoặc `ARG`

~~~dockerfile
# Sai: chỉ mang tính ví dụ, tuyệt đối không đặt secret thật trong đây.
ARG PRIVATE_TOKEN
ENV PRIVATE_TOKEN=$PRIVATE_TOKEN
~~~

`ENV` được ghi vào cấu hình image và có thể được đọc bằng `docker image inspect`. `ARG` không tự trở thành biến môi trường của container cuối, **nhưng không thích hợp truyền secret** vì có thể xuất hiện trong history, provenance, lệnh build hoặc dữ liệu hệ thống build; mức lộ phụ thuộc cách dùng và builder. Đừng suy luận rằng vì `ARG` không nằm trong `Config.Env` nên nó an toàn.

Lệnh `RUN echo "$TOKEN"`, dùng shell tracing `set -x`, hoặc ghi credential vào `LABEL` cũng tạo đường rò rỉ. Build checks có thể cảnh báo tên biến nhạy cảm (`SecretsUsedInArgOrEnv`), nhưng đây là kiểm tra theo dấu hiệu và không thay được secret scanning thực tế.

### 3.3. Copy file xác thực của package manager

Ví dụ:

~~~dockerfile
# Sai: token có thể bị lưu trong layer mặc dù đã xóa ở bước tiếp theo.
COPY .npmrc /root/.npmrc
RUN npm ci
RUN rm /root/.npmrc
~~~

`.npmrc`, `pip.conf`, `settings.xml`, `.netrc`, `.pypirc` và credential cloud thường bị đưa nhầm vào image vì quá trình build cần tải dependency riêng tư. Lựa chọn phù hợp hơn là BuildKit secret mount hoặc SSH mount cho đúng lệnh cần xác thực; token có quyền tối thiểu và không chạy các script không đáng tin khi secret đang được cấp.

### 3.4. Đầu vào không đến từ context

Secret có thể đến từ base image, image trung gian, script download, Git URL, package artifact hoặc cấu hình CI. `.dockerignore` chỉ lọc context áp dụng, không xóa secret đã tồn tại trong base image, không quét registry/cache và không kiểm soát việc `RUN` tự tải thêm nội dung.

## 4. Chiến lược phát hiện: kết hợp nhiều góc nhìn

~~~mermaid
flowchart TD
  A["Xác định image theo digest<br/>và đường build"] --> B["Đọc Dockerfile / CI config<br/>COPY, ARG, ENV, secrets"]
  A --> C["Quét filesystem image<br/>Trivy secret scanner"]
  A --> D["Xem image config/history<br/>Env, label, command"]
  A --> E["Điều tra layer/archive<br/>đặc biệt nếu đã xóa file"]
  B --> F["Đối chiếu & phân loại phát hiện"]
  C --> F
  D --> F
  E --> F
  F --> G{"Có secret thật hoặc nghi lộ?"}
  G -->|Có| H["Dừng phát hành<br/>thu hồi/rotate, điều tra"]
  G -->|Không, có bằng chứng| I["Sửa nguồn lộ + quét lại<br/>lưu bằng chứng đã che giá trị"]
~~~

### 4.1. Xác định artifact đang kiểm tra

Ảnh quét và image phát hành phải **cùng một artifact**. Tag `latest` có thể thay đổi giữa lúc scan và push; với registry, ưu tiên ghi lại digest `sha256:...` cùng repository và platform. Image multi-platform có thể khác nhau giữa `linux/amd64` và `linux/arm64`; scan đúng tập platform sẽ phân phối.

~~~bash
# Xem danh sách local image, ID và dung lượng.
docker image ls

# Xem thông tin đầy đủ của image đã build ở máy.
docker image inspect IMAGE_NAME:TAG

# Nếu image đã push, kiểm tra repository digest (có thể rỗng
# với image mới chỉ --load, chưa có RepoDigests).
docker image inspect IMAGE_NAME:TAG --format '{{json .RepoDigests}}'
~~~

Không đưa output `inspect` nguyên văn của image nghi ngờ lên ticket công khai: một số trường metadata có thể chứa credential.

### 4.2. Kiểm tra cấu hình và lịch sử

~~~bash
# Chỉ dùng nguyên dạng trên image lab / image không có secret thật.
docker image inspect IMAGE_NAME:TAG \
  --format '{{json .Config.Env}}'

docker image inspect IMAGE_NAME:TAG \
  --format '{{json .Config.Labels}}'

docker history --no-trunc IMAGE_NAME:TAG
~~~

Cần tìm các dấu hiệu: `TOKEN=`, `PASSWORD=`, `PRIVATE_KEY`, URL kèm thông tin xác thực, `--build-arg` và lệnh tải private artifact. `docker history` thường ghi tên/lệnh bước build và có thể lộ build arg; nó **không** liệt kê mọi byte dữ liệu trong layer. `inspect` không kiểm tra source/context hoặc cache đã được builder sử dụng.

Khi điều tra thực tế, hạn chế số người được đọc kết quả và dùng bộ lọc loại bỏ giá trị trước khi chia sẻ. Chỉ ghi nhận *vị trí, loại secret, fingerprint đã che, image digest, thời điểm* trong báo cáo thông thường.

### 4.3. Quét secret trong filesystem image

Một công cụ thực hành phổ biến là **Trivy**, hỗ trợ image, filesystem và Git repository. Trong các phiên bản hiện hành, `--scanners secret` chỉ bật bộ quét secret. Cần cài Trivy theo hướng dẫn chính thức và có quyền truy cập image:

~~~bash
# Quét image đã build hoặc đã tải.
trivy image --scanners secret IMAGE_NAME:TAG

# Xuất kết quả dạng JSON để hệ thống CI xử lý.
# File này có thể chứa dữ liệu nhạy cảm: hạn chế người đọc và thời gian giữ.
trivy image --scanners secret --format json \
  --output secret-findings.json IMAGE_NAME:TAG

# Làm job thất bại khi tool phát hiện vấn đề theo policy.
trivy image --scanners secret --exit-code 1 IMAGE_NAME:TAG
~~~

Lưu ý:

- Theo mặc định, một số công cụ scanner **có thể trả exit code 0 dù có finding**. Phải cấu hình cổng `--exit-code` và kiểm tra đường truyền lỗi trong pipeline; không coi câu “scan chạy thành công” là “image sạch”.
- Trivy quét các file theo quy tắc và loại trừ mặc định; kết quả tùy phiên bản, config, loại file và định dạng secret. Secret tự đặt tên hoặc bị biến đổi có thể không khớp regex/entropy.
- Theo tài liệu secret scanner, Trivy khi quét image đi qua **cây filesystem kết quả**; vì vậy không dùng kết quả này làm bằng chứng rằng mọi **layer đã bị che/xóa** đều sạch.
- Mở/tải báo cáo, scan archive và thực thi công cụ bên ngoài đều phải thực hiện trong môi trường tin cậy; không phát tán token qua stdout.

### 4.4. Điều tra layer khi nghi “đã COPY rồi xóa”

`docker image save` xuất image và các layer cha của nó thành archive. Archive có thể rất lớn và chứa dữ liệu nhạy cảm; chỉ lưu trong thư mục cách ly, phân quyền hạn chế và dọn theo quy trình ứng phó.

~~~bash
docker image save --output suspect-image.tar IMAGE_NAME:TAG
tar -tf suspect-image.tar
~~~

Tùy image store và định dạng export, archive có thể chứa file `layer.tar` hoặc các blob OCI. Trong Docker archive có `layer.tar`, giải nén **ở thư mục lab/quarantine** rồi liệt kê từng layer để tìm tên file:

~~~bash
mkdir -p image-unpacked
tar -xf suspect-image.tar -C image-unpacked

find image-unpacked -type f -name layer.tar -print

# Chỉ liệt kê tên file có dấu hiệu; không in giá trị secret.
find image-unpacked -type f -name layer.tar -print0 |
  while IFS= read -r -d '' layer; do
    if tar -tf "$layer" | grep -Eq '(^|/)(\.env|lab-token\.txt)$'; then
      printf 'PHAT_HIEN_TEN_FILE_TRONG_LAYER: %s\n' "$layer"
    fi
  done
~~~

Lệnh dùng `find`, `grep` và Bash. Nếu archive không có `layer.tar`, không kết luận “âm tính”; cần dùng công cụ đọc đúng định dạng OCI/blob/layer đã xuất hoặc quy trình pháp chứng phù hợp. Tìm *tên file* chỉ là tín hiệu: dữ liệu có thể được lưu dưới tên khác, file được nén hoặc value bị ghi vào metadata. Để khẳng định secret thật, chuyên gia được cấp quyền phải kiểm tra nội dung trong không gian cách ly, tránh đưa mẫu vào log.

## 5. Lab A — phát hiện secret giả còn trong filesystem cuối

**Mục tiêu:** Tạo một image cố ý chứa chuỗi giả, quan sát qua Docker và cấu hình quét riêng của Trivy. Thực hiện trong thư mục trống, không đặt cạnh repository có credential thật.

**Điều kiện:** Docker Engine/Desktop, Docker Buildx, Bash, `tar`, `find`, `grep`; Trivy cần cho phần scanner. Các lệnh Linux/macOS/WSL/Git Bash dùng các công cụ trên.

### Bước 1. Tạo dữ liệu tổng hợp

~~~bash
mkdir -p image-secret-lab
cd image-secret-lab

# Giá trị hoàn toàn giả, không mở khóa bất kỳ dịch vụ nào.
printf 'LAB_FAKE_TOKEN=TRAINING_NOT_REAL_73154962\n' > lab-token.txt

cat > Dockerfile.visible <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY lab-token.txt ./lab-token.txt
CMD ["sh", "-c", "echo running demo"]
EOF

docker buildx build --load --no-cache --progress=plain \
  -f Dockerfile.visible -t image-secret-lab:visible .
~~~

### Bước 2. Kiểm chứng file thực sự được đóng gói

~~~bash
docker run --rm --entrypoint sh image-secret-lab:visible \
  -c 'test -f /opt/demo/lab-token.txt && echo FOUND_IN_FINAL_FS'

docker history --no-trunc image-secret-lab:visible
~~~

**Kết quả mong đợi:** In `FOUND_IN_FINAL_FS`. `history` có thể cho biết đã thực hiện `COPY lab-token.txt`; chỉ riêng dòng COPY chưa xác minh giá trị bên trong, nhưng cùng với kiểm tra file cho thấy nguyên nhân.

### Bước 3. Thêm quy tắc scanner để có kết quả ổn định trong lab

Chuỗi giả không nhất thiết giống token thật nên có thể **không bị rule mặc định bắt được**. Ta cấu hình một rule riêng khớp chuỗi bài tập, giúp tách biệt việc học quy trình với thay đổi heuristic của tool:

~~~bash
cat > trivy-secret.yaml <<'EOF'
rules:
  - id: training-lab-fake-token
    category: general
    title: "Synthetic secret only for training"
    severity: HIGH
    regex: 'LAB_FAKE_TOKEN=(?P<secret>TRAINING_NOT_REAL_[0-9]{8})'
EOF

trivy image --scanners secret --secret-config ./trivy-secret.yaml \
  image-secret-lab:visible
~~~

**Kết quả mong đợi:** Trivy hiển thị finding liên quan `training-lab-fake-token` tại `opt/demo/lab-token.txt` (đường dẫn hiển thị có thể khác chút tùy phiên bản). Nếu scanner không chạy được, kiểm tra quyền truy cập image, phiên bản Trivy, file YAML, tên rule và xem tool có tự bỏ qua file đó không. **Không** bỏ qua lỗi scanner rồi đánh dấu PASS.

**Giải thích:** Kết quả cho biết scanner đọc được file còn tồn tại trong filesystem cuối và phát hiện chuỗi theo rule. Nó chưa xác nhận mọi layer/metadata của mọi image khác đều sạch.

## 6. Lab B — file biến mất khỏi container nhưng vẫn nằm trong layer

### Bước 1. Tạo image cố ý làm sai

~~~bash
cat > Dockerfile.deleted <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY lab-token.txt ./lab-token.txt
RUN rm ./lab-token.txt
CMD ["sh", "-c", "echo running demo"]
EOF

docker buildx build --load --no-cache --progress=plain \
  -f Dockerfile.deleted -t image-secret-lab:deleted .

docker run --rm --entrypoint sh image-secret-lab:deleted \
  -c 'test ! -e /opt/demo/lab-token.txt && echo ABSENT_IN_FINAL_FS'
~~~

**Kết quả mong đợi:** In `ABSENT_IN_FINAL_FS`. Đây là **âm tính giả nếu chỉ kiểm tra merged filesystem**. Lệnh `RUN rm` không hoàn tác layer từ bước `COPY`.

### Bước 2. Kiểm tra layer trên archive (Docker archive truyền thống)

~~~bash
docker image save --output lab-deleted.tar image-secret-lab:deleted
mkdir -p lab-deleted-unpacked
tar -xf lab-deleted.tar -C lab-deleted-unpacked

find lab-deleted-unpacked -type f -name layer.tar -print0 |
  while IFS= read -r -d '' layer; do
    if tar -tf "$layer" | grep -Eq '(^|/)lab-token\.txt$'; then
      printf 'FOUND_IN_HISTORICAL_LAYER: %s\n' "$layer"
    fi
  done
~~~

**Kết quả mong đợi:** Khi `docker image save` xuất Docker archive với `layer.tar`, tìm được một layer chứa đường dẫn `lab-token.txt`; các layer sau có thể chứa whiteout tương ứng. `image-secret-lab:deleted` không còn file trong merged filesystem nhưng layer `COPY` vẫn có dữ liệu. Nếu không tìm được `layer.tar`, trước tiên xem `tar -tf lab-deleted.tar`: có thể là layout blobs/OCI khác, **không** coi “không có kết quả” là đã chứng minh an toàn.

**Thử đối chiếu:** Quét `image-secret-lab:deleted` bằng Trivy cùng config lab. Có thể không thấy finding từ file đã bị che vì công cụ tập trung vào filesystem kết quả. Đây là lý do bổ sung kiểm tra layer/history khi Dockerfile hoặc quá trình điều tra chỉ ra file từng được COPY.

## 7. Lab C — sửa quy trình bằng context tối thiểu và BuildKit secret mount

**Mục tiêu:** Không đưa file chứa secret vào context/image. Nếu build cần đọc token để tải dependency riêng tư, chỉ cấp tạm ở đúng bước bằng `--secret`. Lab không gửi token ra mạng; chỉ xác minh mount hiện diện.

~~~bash
# Tiếp tục trong image-secret-lab.
mkdir -p app
printf 'Day la artifact ung dung demo\n' > app/README.txt

# Allowlist context: chỉ có app/, không có lab-token.txt.
cat > .dockerignore <<'EOF'
*
!app/
!app/**
EOF

cat > Dockerfile.safe <<'EOF'
# syntax=docker/dockerfile:1
FROM alpine:3.21
WORKDIR /opt/demo
COPY app/ ./app/
RUN --mount=type=secret,id=training_token,required=true \
    sh -eu -c 'test -s /run/secrets/training_token; echo "mount available for this step"'
CMD ["sh", "-c", "cat /opt/demo/app/README.txt"]
EOF

docker buildx build --load --no-cache --progress=plain \
  --secret id=training_token,src=lab-token.txt \
  -f Dockerfile.safe -t image-secret-lab:safe .

docker run --rm --entrypoint sh image-secret-lab:safe \
  -c 'test -f /opt/demo/app/README.txt &&
      test ! -e /opt/demo/lab-token.txt &&
      test ! -e /run/secrets/training_token &&
      echo SAFE_FS_CHECK_PASSED'

trivy image --scanners secret --secret-config ./trivy-secret.yaml \
  image-secret-lab:safe
docker history --no-trunc image-secret-lab:safe
docker image inspect image-secret-lab:safe \
  --format '{{json .Config.Env}}'
~~~

**Kết quả mong đợi:** Build thành công; `SAFE_FS_CHECK_PASSED` xuất hiện; rule `training-lab-fake-token` không báo file giả trong filesystem cuối; history/config không chứa giá trị token giả. Một finding khác theo rule mặc định cần được kiểm tra độc lập, không đơn giản bỏ qua.

**Vì sao cải thiện:** Secret cung cấp qua `--secret id=...,src=...` được mount tạm trong bước `RUN` có khai báo `--mount=type=secret`; Dockerfile không dùng `COPY` hay `ENV` cho token. `.dockerignore` ngăn file lab đi vào context thông thường. BuildKit vẫn cho process trong bước đó **đọc** secret nên chỉ cấp cho build code đáng tin, với token ngắn hạn và quyền tối thiểu. Nếu process cố tình ghi token sang file hoặc log, secret mount không tự chặn việc đó.

**Cách xác minh âm tính đúng:** Quét filesystem, đối chiếu Dockerfile/`.dockerignore`, inspect config/history, rà soát việc export cache và secret mounts. Để chắc chắn không rò rỉ trong layer, có thể kiểm tra archive của image an toàn như Lab B. Việc một công cụ in “0 findings” không thay thế các bằng chứng trên.

> **Quan trọng:** Các build `image-secret-lab:visible` và `image-secret-lab:deleted` vẫn ở local image store nếu chưa xóa. Build bản mới không thu hồi image cũ, không xóa remote registry, cache hoặc bản tar đã xuất. Trong lab chỉ có dữ liệu giả; ngoài thực tế luôn thực hiện bước thu hồi token nếu nghi đã lộ.

## 8. Đưa phát hiện vào CI/CD

Chính sách thực tiễn nên có ba giai đoạn:

1. **Trước build:** quét mã nguồn/workspace, kiểm tra Dockerfile và ignore file, ngăn secret thật vào repo/context; không cấp secret phát hành cho pull request không tin cậy.
2. **Sau build, trước phân phối:** quét **chính image sẽ được phát hành**, rà soát metadata/history và kiểm tra layer rủi ro cao. Gắn kết quả với commit, digest, platform, builder và scanner config.
3. **Sau push hoặc trong registry:** quét lại theo digest, thực hiện kiểm tra định kỳ khi quy tắc scanner đổi; giới hạn quyền pull, thời hạn giữ và kiểm soát provenance/SBOM, bảo vệ registry. Với multi-platform, phải có bằng chứng cho từng platform hoặc một công cụ xác nhận quét toàn bộ index.

### Ví dụ cổng kiểm tra trước push

~~~bash
#!/usr/bin/env bash
set -euo pipefail

IMAGE_REF="registry.example.invalid/team/app:ci-example"

# Build trong runner được quản lý; chỉ với source đã xác minh.
docker buildx build --load --no-cache -t "$IMAGE_REF" .

# Bản quét tối thiểu (chỉ secret). --exit-code 1 giúp CI fail nếu có finding.
trivy image --scanners secret --exit-code 1 "$IMAGE_REF"

# Bổ sung kiểm tra config/history theo policy của tổ chức;
# nếu không đạt, dừng trước dòng push.
# Chỉ push sau khi tất cả các cổng đều PASS.
docker push "$IMAGE_REF"
~~~

Đây là **mẫu logic**, chưa bao gồm login registry, quản lý quyền, kiểm tra mọi layer và chính sách phát hành của tổ chức. Với multi-platform build không thể `--load` toàn bộ image theo cách này ở một số driver; thường cần build ra artifact/registry nội bộ hạn chế quyền, quét theo từng digest/platform, rồi **promote** digest đã kiểm tra sang nơi phân phối. Không dùng `latest` làm định danh duy nhất giữa các bước quét và phát hành.

### Định nghĩa cổng đánh giá

| Điều kiện | Hành vi pipeline | Dấu vết kiểm toán |
| --- | --- | --- |
| Tool scan lỗi, timeout hoặc thiếu quyền đọc image | **FAIL CLOSED**, không cho phát hành | Exit code và lỗi tool đã che dữ liệu |
| Có finding nghi secret thật, chưa được phân loại | Dừng phát hành; chuyển cho người có quyền xử lý | Rule ID, đường dẫn, digest, thời điểm; không ghi nguyên value |
| False positive được xác minh | Cho ngoại lệ hẹp theo rule/file/digest hoặc policy, có người phê duyệt và hạn | Lý do, bằng chứng, thời hạn xem xét lại |
| Không có finding và các kiểm tra metadata/layer bắt buộc đã PASS | Có thể tiếp tục các cổng SBOM, lỗ hổng, provenance, ký image | Phiên bản scanner, config, digest, commit |
| Image đã phát hành và mới phát hiện secret | Kích hoạt ứng phó sự cố, thu hồi/rotate credential và dừng promotion | Incident ID, phạm vi registry/cache, quyết định xử lý |

Nên kiểm soát nơi lưu report JSON: scanner có thể ghi đường dẫn, đoạn trích hoặc bằng chứng có tính nhạy cảm. Không commit output scan vào Git, không đính kèm toàn bộ report vào issue công khai và không in token vào dòng CI vì mục tiêu “debug”.

## 9. Xử lý false positive và false negative

| Dấu hiệu | Cách xác minh | Quyết định đúng |
| --- | --- | --- |
| File test chứa chuỗi giống API key | Kiểm tra quyền truy cập/khả năng xác thực của token bằng quy trình phê duyệt; đối chiếu tài liệu test | Nếu thực sự giả, ghi ngoại lệ hẹp; tránh bỏ qua cả thư mục ứng dụng |
| Scanner không thấy file đã `RUN rm` | Đọc Dockerfile/history; kiểm tra layer/archive | Không đánh dấu sạch nếu thiếu kiểm tra layer |
| Chuỗi kết nối có mật khẩu bị encode | Xem lệnh tạo config, nơi lấy biến và loại encoding | Không coi base64/URL encoding là bảo vệ secret |
| Secret nằm trong binary, archive nén hoặc output mã hóa | Scanner có thể bỏ qua hoặc không giải mã; xem bước build và artifact cấu thành | Bổ sung kiểm tra chuyên biệt hoặc điều tra thủ công an toàn |
| Token nằm trong `Config.Env` nhưng scan filesystem ra 0 | Kiểm tra riêng metadata/config | Xử lý secret đã nằm trong image config |
| Có file `.npmrc` nhưng không có token | Kiểm tra file có credential thật hay chỉ cấu hình registry public | Phân loại theo nội dung và nguồn, không kết luận qua tên file |
| Scanner loại trừ quá rộng hoặc lỗi cơ sở quy tắc | Kiểm tra config/rule version, allowlist, file được skip | Sửa policy, quét lại, coi kết quả cũ không đủ điều kiện PASS |

**Tại sao cần nhiều phép kiểm tra?** Secret scanner dựa vào mẫu/heuristic, Dockerfile review dựa vào hành vi build dự kiến, inspect dựa vào metadata, và layer inspection dựa vào dữ liệu thực có trong image archive. Mỗi cách bao phủ một phần sự thật và có thể bỏ sót phần còn lại.

## 10. Xử lý khi phát hiện secret thật trong image đã phát hành

Giả sử đội vận hành phát hiện private key trong image đã push lên registry và một số cluster đã pull. Hãy coi là **nghi vấn lộ credential**, không chờ xác nhận có người đã sử dụng key mới hành động.

1. **Khoanh vùng:** dừng pipeline promotion, hạn chế quyền kéo image theo chính sách ứng phó, ghi image digest, tag, repo, cluster/workload, thời điểm push/pull, nơi export cache và attestation/log liên quan.
2. **Thu hồi và luân chuyển:** vô hiệu hóa token/key/mật khẩu bị nghi lộ, cấp credential mới, cập nhật hệ thống sử dụng. Nếu credential có nhiều quyền hoặc thời gian tồn tại dài, ưu tiên xử lý khẩn.
3. **Giữ bằng chứng tối thiểu:** lưu metadata, fingerprint đã che, log audit và các thông tin cần điều tra trong kho hạn chế quyền; tránh sao chép nguyên secret vào ticket/chat/CI artifacts.
4. **Sửa nguyên nhân:** giới hạn context và `COPY`, bỏ `ARG`/`ENV` nhạy cảm, áp dụng secret mount và tách build không tin cậy. Quét cả image, history, layer, cache liên quan sau sửa.
5. **Rebuild và phân phối bằng digest mới:** build lại từ source/credential sạch, quét và phê duyệt artifact, cập nhật deployment/rollout, cân nhắc ký image và kiểm chứng provenance theo chính sách.
6. **Xử lý bản cũ:** gỡ/khóa digest bị ảnh hưởng theo quy trình registry, xem xét cache, local image trên runner/node và bản sao. **Xóa tag hoặc xóa file ở commit sau không thể thu hồi bản sao đã bị tải**; credential cần được rotate dù đã xóa artifact.
7. **Theo dõi hậu sự cố:** xem log sử dụng credential, sự kiện truy cập registry và hệ thống đích; ghi nguyên nhân gốc, cập nhật policy và thêm bài kiểm thử regression với secret giả.

### Mẫu biên bản phát hiện đã che dữ liệu

~~~text
Incident ID: SEC-IMAGE-EXAMPLE
Image: registry.example.invalid/team/service@sha256:<digest-redacted>
Platform: linux/amd64
Detected surface: historical layer, file /root/.npmrc
Secret type: package-registry credential
Value: [REDACTED]
Fingerprint: [approved non-reversible identifier]
Evidence: Dockerfile COPY step + restricted layer scan
Exposure: pushed to internal registry; pull audit pending
Immediate action: revoke/rotate credential; block promotion
Owner: platform-security + service-owner
Rebuild requirement: new digest; scanner and layer checks PASS
~~~

Không chia sẻ fingerprint dưới dạng một hash yếu của một mật khẩu ngắn có thể brute force; dùng định danh không thể suy ngược hoặc cơ chế tra cứu nội bộ đã được phê duyệt.

## 11. Checklist kiểm toán image trước khi release

| Kiểm tra | Câu hỏi xác minh | Minh chứng |
| --- | --- | --- |
| Build context | `docker build` chỉ nhận thư mục cần thiết? Có `.dockerignore` đúng vị trí và Dockerfile-specific ignore? | Lệnh build, ignore file và danh sách `COPY/ADD` |
| Nguồn secret | Có `ARG`/`ENV`, `.npmrc`/`.env`/SSH key/credential cloud trong source/context không? | Review Dockerfile, source scan, secret store policy |
| Quyền builder | Có cấp secret thật cho PR hoặc builder dùng chung không? | Runner/IAM permissions, job secret scopes |
| Image cuối | Secret scanner quét **đúng digest/platform** và đủ rule chưa? | Report có kiểm soát, version/config scanner |
| Metadata | `Config.Env`, labels, history có lộ giá trị hoặc đường dẫn nhạy cảm không? | Kết quả inspect/history đã che giá trị |
| Layer cũ | Có lệnh `COPY`/`ADD` credential trước bước `rm` không? Có kiểm tra layers khi nghi lộ? | Dockerfile diff, archive investigation |
| Multi-stage/cache | Credential trong stage bị export riêng hoặc cache được chia sẻ không? | Build output, cache export rules, builder configuration |
| Gate CI | Scanner lỗi hoặc có finding chưa xử lý có dừng phát hành không? | Job exit status, policy-as-code, logs redacted |
| Hành động khi lộ | Có cơ chế revoke/rotate, quarantine và cập nhật digest deployment không? | Incident playbook và bản ghi kiểm chứng |

**Tiêu chí hoàn thành bài lab:** (a) chứng minh có file giả trong image `visible`; (b) chứng minh file không hiện trong container `deleted` nhưng có thể tìm lại đường dẫn ở layer archive phù hợp; (c) build `safe` dùng `--secret` và không có chuỗi giả trong filesystem/config/history; (d) mô tả đúng giới hạn của mỗi phép kiểm tra; (e) giải thích vì sao secret thật phải được rotate nếu đã có nguy cơ lộ.

## 12. Câu hỏi tự đánh giá

**Câu 1.** Image dùng `COPY .env /app/.env` rồi `RUN rm /app/.env`. Quét filesystem cuối trả 0 finding. Có thể phê duyệt release ngay không?

**Câu 2.** Kết quả `docker image inspect` cho thấy `Config.Env` chứa `DB_PASSWORD`. Vì sao việc repository đã có `.dockerignore` loại `.env` vẫn chưa đủ?

**Câu 3.** Nếu Dockerfile chỉ có `ARG NPM_TOKEN` (không có `ENV`) thì có được phép truyền token thật vào `--build-arg` không?

**Câu 4.** Image multi-stage stage cuối không chứa credential, nhưng CI export build cache lên registry dùng chung. Điều gì còn cần kiểm tra?

**Câu 5.** Tại sao không nên gửi nguyên report scanner và image archive nghi ngờ lên một issue công khai?

### Đáp án gợi ý

1. Chưa. File có thể còn trong layer cũ; phải kiểm tra Dockerfile, layer và đầu ra/cache liên quan.
2. `.dockerignore` chỉ lọc context, không ngăn biến giá trị được đưa vào `ENV`, không sửa base image và không gỡ metadata đã phát hành.
3. Không. Build arguments không dành cho secrets; dùng BuildKit secret mount, quyền tối thiểu và code build đáng tin.
4. Kiểm soát quyền đọc/ghi cache, khả năng lộ secret trong stage/cache, cách export cache, builder và artifact đã phát tán.
5. Báo cáo/archive có thể chứa chính credential, đường dẫn nội bộ hoặc mẫu dùng để khai thác; phải giữ và chia sẻ theo quy trình bảo mật.

## 13. Tài liệu tham khảo

- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts và rủi ro dùng build arguments để truyền credential.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): hành vi `COPY`, `RUN`, `ARG`, `ENV` và multi-stage.
- [Docker Docs — SecretsUsedInArgOrEnv build check](https://docs.docker.com/reference/build-checks/secrets-used-in-arg-or-env/): phát hiện tên build argument hoặc environment variable đáng ngờ.
- [Docker Docs — Build context](https://docs.docker.com/build/concepts/context/): phạm vi context và các luật `.dockerignore`.
- [Docker Docs — docker image save](https://docs.docker.com/reference/cli/docker/image/save/): archive image và các parent layers.
- [Trivy Docs — Secret scanning](https://trivy.dev/docs/latest/guide/scanner/secret/): quét secret, rule mặc định/tùy chỉnh và giới hạn đường dẫn quét.
- [Trivy Docs — CLI image](https://trivy.dev/docs/latest/references/configuration/cli/trivy_image/): `--scanners`, `--secret-config`, `--exit-code` và định dạng output.

**Điều cần ghi nhớ:** “Không thấy secret trong container đang chạy” chỉ là một phép kiểm tra. Để kết luận image đủ điều kiện phát hành, cần truy vết source/context, quét filesystem, xem config/history, kiểm tra layer khi có dấu hiệu đã xóa, đánh giá cache và gắn các bằng chứng với **đúng artifact theo digest**. Khi có bằng chứng secret thật từng bị xuất ra ngoài ranh giới tin cậy, ưu tiên **thu hồi/rotate**, điều tra phạm vi lộ và rebuild bằng digest mới.
