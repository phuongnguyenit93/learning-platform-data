# Layer, lịch sử image và dữ liệu bị giữ lại

## 1. Từ một tệp đã xóa đến một sự cố rò rỉ dữ liệu

Khi dùng container, nhiều nhóm phát triển nghĩ image giống một thư mục thông thường: thêm một file, rồi xóa file thì file không còn. Nhưng OCI/Docker image thường là **tập hợp các lớp filesystem bất biến (layers) cùng metadata**. Một thao tác xóa trong lớp mới có thể làm file biến mất khỏi **góc nhìn filesystem cuối cùng**, trong khi bytes của file vẫn còn trong lớp cũ, build cache, image đã push hoặc bản sao ở registry.

Một Dockerfile có thể chứa chuỗi thao tác như:

~~~dockerfile
# Ví dụ KHÔNG AN TOÀN với tệp nhạy cảm.
FROM alpine:3.20
COPY credentials.txt /app/credentials.txt
RUN some-command-that-uses-credentials
RUN rm /app/credentials.txt
~~~

Trong container được tạo từ image cuối, `/app/credentials.txt` có thể không xuất hiện. Điều đó **không chứng minh** dữ liệu đã bị xóa khỏi image. Lớp tạo bởi `COPY` vẫn có thể chứa toàn bộ nội dung tệp. Lệnh `RUN rm` ở lớp sau chủ yếu ghi nhận rằng đường dẫn đó không còn hiển thị trong filesystem được hợp nhất.

Trong chương **Thiết kế image** của module **DEVSECOPS_CONTAINER_SECURITY**, bài học phân tích chính xác những nơi dữ liệu và dấu vết build có thể được giữ lại: **OCI layers, image configuration/history, build context, build cache, registry, CI logs, attestations, image export và runtime volumes**. Mục tiêu gắn với quản lý secrets, SBOM, quét lỗ hổng, bảo vệ registry, Linux privileges, Kubernetes image policy và ứng phó sự cố trong toàn chuỗi build–phân phối–chạy workload.

**Nguyên tắc không được quên:** *không đưa secret thật vào image/build context/history rồi hy vọng lệnh xóa hoặc squash ở cuối sẽ che giấu hoàn toàn dấu vết*. Phòng ngừa từ đầu đáng tin hơn sửa chữa sau khi artifact đã phát hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cấu trúc OCI image gồm manifest/index, config, layers và writable layer khi chạy.
2. Phân biệt **filesystem cuối cùng** với **dữ liệu còn trong layer blob**, **image history** và **build cache**.
3. Phân tích tác động của `FROM`, `RUN`, `COPY`, `ADD`, `ARG`, `ENV` và các lệnh metadata.
4. Đọc `docker image history`, `docker image inspect` và manifest/digest để tìm bằng chứng rủi ro.
5. Nêu lý do xóa tệp ở layer sau, đổi tên tag hoặc rebuild với cùng base không bảo đảm xóa được bí mật.
6. Sử dụng `.dockerignore`, multi-stage build và BuildKit secret mount đúng giới hạn bảo mật của từng cơ chế.
7. Thiết kế kiểm tra layer/history/cache/registry trong CI mà không làm lộ secrets vào log.
8. Thực hành trên dữ liệu giả, phân loại rủi ro và xây runbook thu hồi khi image đã bị lộ.

## 2. Mental model: image là các object OCI, không phải một thư mục đơn

### 2.1. Manifest, config và layers

Một OCI image thường có:

- **Image manifest:** tham chiếu tới một image configuration và danh sách các layer descriptors với digest/media type/size.
- **Image configuration:** mô tả kiến trúc, OS, lệnh chạy, biến môi trường, user, working directory, labels, filesystem diff IDs và các mục history.
- **Layer blobs:** các thay đổi filesystem được đóng gói theo cách container image store/runtime hiểu; layer distributions thường là tar archive đã nén theo media type được khai báo.
- **Image index (nếu có):** tham chiếu nhiều manifests cho các nền tảng, ví dụ `linux/amd64` và `linux/arm64`.

~~~mermaid
flowchart TD
    TAG["Registry tag: service:release"] --> IDX["OCI index (có thể có)"]
    IDX --> MA["Manifest amd64"]
    IDX --> MB["Manifest arm64"]
    MA --> CFG["Image config / history"]
    MA --> L1["Layer 1: filesystem diff"]
    MA --> L2["Layer 2: filesystem diff"]
    MA --> L3["Layer 3: filesystem diff"]
    L1 --> FS["Root filesystem được hợp nhất"]
    L2 --> FS
    L3 --> FS
    FS --> WR["Container writable layer khi chạy"]
~~~

Sơ đồ chỉ minh họa logic của **một manifest**. Trong OCI, image index có thể không tồn tại nếu reference chỉ trỏ tới một manifest; các descriptors và việc dùng blob có thể phức tạp hơn tùy nền tảng.

**Ba loại digest cần phân biệt:**

| Định danh | Tham chiếu điều gì? | Giới hạn của cách hiểu |
|---|---|---|
| Manifest/index digest | Nội dung manifest hoặc image index được registry phân phối | Nếu là index, còn cần chọn manifest theo architecture |
| Layer blob digest trong manifest | Bytes của blob được phân phối, thường là lớp filesystem đã nén | Không nhất thiết bằng digest của nội dung chưa nén |
| `rootfs.diff_ids` trong image config | Digest của nội dung layer **chưa nén** | Không nên so nguyên chuỗi với blob digest mà kết luận bất thường |

**Image ID** do Docker báo thường liên quan digest của image config, trong khi **repo digest** nhận diện artifact ở registry. Các trường này không nhất thiết bằng nhau. Để kiểm soát chuỗi cung ứng, ghi chính xác **loại digest, registry, platform và object được xác minh**.

### 2.2. Layer filesystem và history không có quan hệ một-một tuyệt đối

Không phải dòng nào trong Dockerfile cũng tạo một layer dữ liệu filesystem:

| Dockerfile instruction | Có thể ảnh hưởng | Ghi chú bảo mật |
|---|---|---|
| `FROM` | Chọn base image/layers và mốc stage | Kế thừa dữ liệu và lịch sử từ base theo cơ chế image |
| `RUN` | Thường tạo filesystem diff khi lệnh thay file | Nội dung lệnh và build log có thể để lộ dữ liệu |
| `COPY` | Thêm file từ build context hoặc stage khác | Dữ liệu thêm vào layer có thể tồn tại sau xóa ở layer sau |
| `ADD` | Thêm file, xử lý một số kiểu nguồn/archive theo cú pháp | Cần kiểm soát nguồn, dữ liệu và tính tái lập |
| `ENV` | Metadata cấu hình environment của image | Giá trị có thể được đọc từ image config và container |
| `ARG` | Build-time input | Không phải kho secret; giá trị có thể xuất hiện ở metadata/history/cache/attestation tùy cách dùng |
| `LABEL` | Metadata được lưu trong image config | Không lưu token, mật khẩu hoặc nội dung nhạy cảm |
| `USER`, `WORKDIR`, `CMD`, `ENTRYPOINT` | Metadata và hành vi tiến trình | Thường không tạo layer filesystem mới chỉ vì đổi metadata |
| `EXPOSE`, `VOLUME` | Metadata | Không bảo đảm network, mount hay policy đã được cấu hình đúng |

`docker history` hoặc `history` trong OCI config có thể liệt kê những bước không tạo filesystem layer, ví dụ khi có `empty_layer`. BuildKit hoặc các builder khác còn có thể tối ưu và trình bày khác nhau. Vì vậy **không được lấy số dòng history làm số layer blob**, hoặc cho rằng history đầy đủ mọi byte trong image.

### 2.3. Filesystem cuối cùng là một phép hợp nhất

Runtime/container filesystem trình bày các layers như một root filesystem hợp nhất. Lớp mới có thể thêm, thay thế hoặc “xóa” một path đối với góc nhìn ở trên. Việc hiển thị cuối cùng **không phản ánh toàn bộ nội dung của các layer bên dưới**.

Những bản sao khác của dữ liệu có thể nằm trong:

- Dữ liệu image cũ đã pull về host.
- Build cache, cache mount hoặc remote cache.
- Registry blobs và các bản mirror.
- Image tar/export đã được tải xuống hoặc sao lưu.
- CI workspace, logs, artifact store và máy của developer.
- Image digest cũ mà deployment đã hoặc vẫn đang dùng.

Không thể đánh giá rò rỉ bằng một lệnh `ls` trong container cuối cùng.

## 3. Layers là bất biến theo nội dung và vì sao việc xóa ở lớp sau không đủ

### 3.1. Ví dụ ba bước tạo và xóa file

~~~text
Layer A:
  /opt/app/config.txt

Layer B:
  + /opt/app/demo-marker.txt  (chứa chuỗi LAB_ONLY)

Layer C:
  - /opt/app/demo-marker.txt  (đánh dấu xóa ở filesystem được hợp nhất)

Rootfs cuối:
  /opt/app/config.txt
  không thấy /opt/app/demo-marker.txt

Nhưng blob của Layer B:
  vẫn có thể chứa bytes của demo-marker.txt
~~~

Đối với OCI/Docker tar-based layer filesystems, cơ chế **whiteout** biểu diễn thao tác xóa hoặc che khuất nội dung từ lớp bên dưới. Một whiteout cho file được đặt trong lớp mới không làm sửa lại blob của lớp cũ.

Ví dụ logic:

~~~text
Layer B tar: opt/app/demo-marker.txt
Layer C tar: opt/app/.wh.demo-marker.txt
~~~

Cú pháp whiteout ở trên mang tính minh họa theo OCI filesystem layer format; cách image store/container runtime biểu diễn nội bộ có thể khác. Chỉ cần hiểu: **đường dẫn bị ẩn ở kết quả cuối; nội dung gốc không nhất thiết bị xóa khỏi lịch sử layer**.

### 3.2. Xóa trong cùng một RUN khác xóa ở RUN tiếp theo

So sánh:

~~~dockerfile
# MẪU A: bytes của file có thể tồn tại trong layer trước.
FROM alpine:3.20
RUN printf 'LAB_ONLY_DEMO' > /tmp/demo.txt
RUN rm /tmp/demo.txt
~~~

với:

~~~dockerfile
# MẪU B: file tạm được tạo và xóa trong cùng một RUN.
FROM alpine:3.20
RUN printf 'LAB_ONLY_DEMO' > /tmp/demo.txt && rm /tmp/demo.txt
~~~

Ở mẫu B, nếu quá trình build không lưu thêm file/dữ liệu nào liên quan và layer diff cuối của chính bước đó không chứa path, file tạm **không cần trở thành thành viên của filesystem layer đã xuất**. Tuy nhiên:

- Chuỗi literal `LAB_ONLY_DEMO` nằm ngay trong Dockerfile và lệnh build, có thể lộ qua history, source và CI logs.
- File, biến hay dữ liệu có thể bị ghi vào cache, log, temporary directories hoặc artifact khác.
- Toolchain/build daemon/CI workspace có thể lưu vết ngoài image.
- Dữ liệu bí mật thật **không nên được đưa vào RUN command literal** kể cả khi file bị xóa trong cùng một lệnh.

**Không dùng kỹ thuật “tạo rồi xóa trong một RUN” làm phương án bảo vệ secrets.** Dùng cơ chế cấp secret chuyên dụng và xác minh output/build cache.

### 3.3. Khi sửa hoặc thay một file

Không chỉ `rm`: nếu layer mới **ghi đè một file nhạy cảm bằng phiên bản sạch**, bytes cũ ở layer trước vẫn có thể được giữ. Ví dụ:

~~~dockerfile
FROM alpine:3.20
COPY internal-config-with-token.yaml /etc/app/config.yaml
COPY clean-config.yaml /etc/app/config.yaml
~~~

Filesystem cuối nhìn thấy `clean-config.yaml`; lớp của lệnh `COPY` đầu vẫn có thể giữ bí mật. Đổi tên hoặc thay nội dung ở layer sau không loại bỏ khả năng truy xuất version trước.

### 3.4. Vì sao “squash” không giải quyết toàn bộ sự cố?

Một số công cụ có khả năng squash/flatten layers trong artifact mới. Nó **có thể** làm nội dung của một file bị xóa không còn trong filesystem của image mới nếu thao tác và kiểm chứng đúng. Nhưng:

1. Secrets đã có trong Git history, CI logs, build context hoặc cache vẫn có thể tồn tại.
2. Layer blobs cũ có thể vẫn còn ở registry, mirror và host đã pull image.
3. Image/config/history hoặc provenance của artifact mới vẫn có thể chứa dữ liệu.
4. Squash không thu hồi credential và không xóa được bản sao từ bên ngoài.

Squash không thay cho **ngăn secret đi vào build**, **rotate credential**, **rebuild sạch** và **thu hồi artifact có rủi ro**.

## 4. Image history: xem lại cách image được tạo

### 4.1. docker image history cho thấy gì?

Lệnh đọc thông dụng:

~~~bash
docker image history --no-trunc IMAGE_REF
~~~

Trong đó `IMAGE_REF` là image được phép kiểm tra, có thể là tag hoặc digest. Kết quả thường có các trường như image/layer ID, created, created by, size và comment. Tùy builder và image format, `CreatedBy` mô tả các bước build hoặc lệnh liên quan.

**Cảnh báo:** lịch sử có thể để lộ đường dẫn nội bộ, URL, tham số hoặc cả bí mật nếu Dockerfile/build pipeline xử lý sai. Không copy nguyên `--no-trunc` output vào ticket công khai, kênh chat hoặc hệ thống log không được phân quyền. Hãy redaction trước khi chia sẻ.

### 4.2. Đọc metadata bằng inspect

~~~bash
# Các lệnh đọc, chỉ sử dụng image từ môi trường bạn được phép.
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
docker image inspect IMAGE_REF --format '{{json .Config.Labels}}'
docker image inspect IMAGE_REF --format '{{json .Config.User}}'
docker image inspect IMAGE_REF --format '{{json .RootFS.Layers}}'
~~~

Các trường không phải lúc nào cũng có dữ liệu. Quan trọng hơn, `.Config.Env` có thể chứa thông tin nhạy cảm bị cấu hình sai; chỉ chạy/lưu output ở kênh có quyền phù hợp, ưu tiên kiểm tra tự động bằng rule và báo cáo vị trí thay vì giá trị.

### 4.3. OCI config.history và empty_layer

Ví dụ rút gọn **minh họa cấu trúc**, không phải output của một image cụ thể:

~~~json
{
  "history": [
    {
      "created_by": "RUN apk add --no-cache ca-certificates"
    },
    {
      "created_by": "ENV APP_MODE=production",
      "empty_layer": true
    },
    {
      "created_by": "COPY app /app"
    }
  ]
}
~~~

Một history entry `empty_layer: true` thường tương ứng bước không góp filesystem diff. Nhưng không nên suy diễn rằng một history entry **không** có `empty_layer` luôn chứa một file nhạy cảm. History và filesystem là hai nguồn cần kiểm tra **song song**.

### 4.4. History không phải nguồn duy nhất

Image có thể được xây từ công cụ không tạo history dễ đọc, có thể bị tối ưu hoặc metadata bị rút gọn. Kết quả `docker history` “sạch” **không có nghĩa** không có secret trong layer blob.

Ngược lại, history có thể chứa chuỗi giống secret nhưng là **dữ liệu giả, tên biến hoặc placeholder**. Cần đánh giá giá trị thật, phạm vi ảnh hưởng và bằng chứng trước khi báo cáo sự cố.

## 5. Phân loại dữ liệu có thể bị giữ lại ở đâu

| Vị trí | Có thể lưu gì? | Ai có thể tiếp cận? | Biện pháp giảm rủi ro |
|---|---|---|---|
| Dockerfile/Git | Literal token, endpoint nội bộ, paths, comments | Người có quyền repository; bản sao Git history | Không commit secret; secret scanning và thu hồi khi lộ |
| Build context | `.env`, key, config, source chưa được lọc | Builder/remote builder; có thể vào layer nếu COPY | `.dockerignore`, context tối thiểu, kiểm soát remote builder |
| Image filesystem layers | File đã COPY/ADD/RUN tạo kể cả file bị xóa sau | Người có thể kéo/export image hoặc lấy blob | Không đưa secret vào layer; quét toàn layer |
| Image config/history | `ENV`, labels, command lines, history | Người inspect/pull được image | Không để secret trong metadata/build args |
| BuildKit/local build cache | Intermediate layers, cache mounts, metadata | Người/daemon có quyền cache | Cô lập builder, quyền cache, TTL và dọn theo policy |
| Remote registry cache | Các blob từ bước build trung gian | Người có quyền cache namespace/registry | Hạn chế export/cache access; kiểm tra cache mode |
| CI logs và artifacts | Echoed secrets, command output, test artifacts | Người xem pipeline hoặc tải artifact | Redaction, masking, log retention, secret-safe scripts |
| Provenance/SBOM/attestations | Build inputs, metadata, package inventory, builder info | Người có quyền đọc attestation | Kiểm tra cấu hình công bố và nội dung evidence |
| Registry/mirrors/backups | Image manifests và blobs cũ | Pullers, operators và mirror owners | IAM, retention, deletion/GC, replication inventory |
| Running container writable layer | Các thay đổi file sau khi container chạy | Người có quyền runtime/container store | Read-only rootfs, giám sát và lifecycle rõ |
| Named volumes/host binds/PVC | Dữ liệu ứng dụng runtime và secret được mount | Process theo UID/GID/ACL/LSM + storage admins | Volume ownership, encryption, secrets policy, backup |

**Không đánh đồng writable container layer với OCI image layers.** Việc ứng dụng ghi file khi runtime chạy thường không sửa image manifest đã build. Nếu ai đó tạo image mới từ trạng thái runtime hoặc xuất dữ liệu theo cách khác, cần đánh giá luồng đó riêng.

## 6. Những anti-pattern khiến bí mật ở lại image

### 6.1. COPY secret rồi xóa

~~~dockerfile
# KHÔNG AN TOÀN: file có thể tồn tại ở COPY layer.
FROM alpine:3.20
COPY private-token.txt /tmp/private-token.txt
RUN some-build-step
RUN rm -f /tmp/private-token.txt
~~~

Kể cả container cuối không thấy file, các layer trước vẫn có thể giữ nội dung. Không dùng mẫu này với credentials thật.

### 6.2. Nhúng token vào ARG hoặc ENV

~~~dockerfile
# KHÔNG AN TOÀN: tuyệt đối không dùng bí mật thật như mẫu này.
FROM alpine:3.20
ARG API_TOKEN
ENV APP_TOKEN=not-a-real-token
RUN echo "building app"
~~~

`ENV` lưu giá trị vào image configuration và có thể đi cùng container runtime. `ARG` chỉ là biến build-time theo ngữ nghĩa Dockerfile, nhưng **không phải cơ chế bảo mật secrets**: giá trị hoặc cách sử dụng có thể bị lưu trong history, metadata, cache, provenance hoặc lệnh build tùy builder và pipeline.

**Không coi việc bỏ `ENV` ở stage sau là cách thu hồi dữ liệu đã từng nằm trong image stage/layer hoặc log.**

### 6.3. Chèn mật khẩu trong URL hoặc dòng lệnh

~~~dockerfile
# KHÔNG AN TOÀN: credential trong URL/lệnh thường để lại dấu vết.
FROM alpine:3.20
RUN curl https://user:NOT_REAL_PASSWORD@example.invalid/private.tar.gz -o /tmp/pkg
~~~

Token có thể hiện trong Dockerfile, history, build logs, process arguments ở môi trường build hoặc request logs. Với truy cập private dependency, dùng credential có phạm vi hẹp qua secret mount/SSH mount được quản lý, không hardcode vào command literal hoặc URL trong source.

### 6.4. COPY toàn bộ thư mục gồm .git hoặc file .env

~~~dockerfile
# RỦI RO nếu build context chứa file nhạy cảm:
FROM alpine:3.20
WORKDIR /app
COPY . .
~~~

`COPY . .` không chỉ copy file đang được ứng dụng dùng. Nếu `.dockerignore` thiếu rule, context có thể có `.git`, `.env`, keys, backups hoặc editor artifacts. Một khi đã đưa vào layer, việc `RUN rm` sau đó chưa đủ.

### 6.5. Cài private package và để lại credential trong cache

Một package manager có thể ghi:

- File config chứa token.
- Auth headers/URLs vào logs khi gặp lỗi.
- Cache index, git URL hoặc build artifacts.
- Lockfile chứa URL nội bộ.

Ngay cả khi dùng BuildKit secret mount, nếu tool cố tình **copy nội dung secret vào filesystem hoặc echo ra stdout**, bí mật vẫn có thể rò rỉ. Kiểm tra hành vi thật của npm, pip, Maven, Git, curl hoặc công cụ tương ứng.

### 6.6. Secret trong builder stage vẫn có rủi ro

Multi-stage giúp chỉ copy artifact cần thiết vào final stage. Nhưng builder stage có thể bị giữ trong cache, được export thành remote cache hoặc bị truy cập bởi account có quyền builder. Nếu builder đưa secret vào **binary, metadata hoặc package output**, final stage vẫn có thể mang secret đó.

Multi-stage là **giảm dữ liệu dư thừa**, không phải nơi an toàn mặc định để chứa token.

### 6.7. Dữ liệu đã nằm trong base image

Một image upstream có thể vô tình chứa file nhạy cảm hoặc history không phù hợp. Chạy `FROM approved/base:tag` kế thừa filesystem layers của base được chọn. Nếu base đã có dữ liệu rò rỉ, việc Dockerfile của bạn không chứa secret **không chứng minh final image sạch**.

Chọn nguồn đáng tin, pin digest, xác minh provenance và quét base/final image là các lớp bảo vệ cần thiết.

## 7. .dockerignore là tuyến phòng thủ đầu tiên, không phải duy nhất

### 7.1. Giảm kích thước build context và khả năng COPY nhầm

Với local build context, Docker thường chọn các file theo quy tắc `.dockerignore` trước khi gửi context đến builder. Một mẫu minh họa:

~~~dockerignore
.git
.env
.env.*
**/.env
*.pem
**/*.pem
**/.npmrc
**/id_rsa
secret/
backups/
node_modules/
dist/
~~~

**Kiểm tra quy tắc theo đúng Docker/BuildKit phiên bản và cấu trúc repository.** Cơ chế pattern, negation và Dockerfile-specific ignore file có chi tiết riêng. Chẳng hạn nếu ứng dụng hợp lệ cần một file certificate public `.pem`, rule quá rộng có thể làm build lỗi; nên chuyển artifact public sang tên/thư mục được phép và làm rõ exception.

### 7.2. .dockerignore không thay thế permission

Ignore file có thể giảm nguy cơ gửi file từ build context, nhưng:

1. Không xóa secret đã có trong Git history.
2. Không ngăn secret được tạo qua `RUN` hoặc tải từ network.
3. Không làm sạch base image hoặc cache từ build trước.
4. Không ngăn leak qua CLI arguments, ENV, log hoặc attestation.
5. Không tự bảo vệ Docker socket/remote builder.

**Kiểm tra cả build contexts bổ sung** (named contexts, remote Git contexts hoặc source từ stage khác nếu có). Mỗi context phải có chính sách dữ liệu và nguồn tin cậy phù hợp.

### 7.3. Giữ Dockerfile minh bạch

Tránh Dockerfile chứa hàng loạt lệnh khó review hoặc tải script từ nguồn không xác minh rồi chạy trực tiếp. Nếu build phải truy cập network/private repository, ghi rõ:

- Nguồn tải và cơ chế xác minh artifact.
- Danh tính build job có quyền gì.
- Secret được cấp qua kênh nào, tồn tại trong bước nào.
- File output nào được phép copy sang final image.
- Cache nào được export và ai có thể truy cập.

## 8. BuildKit secret mount: đưa secret vào bước build mà không biến thành layer

### 8.1. Khái niệm

BuildKit hỗ trợ secret mounts với cú pháp Dockerfile như:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
CMD ["sh"]
~~~

Ví dụ chỉ **kiểm tra sự hiện diện** của secret, không đọc ra stdout hoặc copy nó. Với thiết lập BuildKit hỗ trợ, secret được mount trong phạm vi `RUN` và **không tự động được ghi vào filesystem layer của image** chỉ vì đã được mount.

Ở máy lab, cú pháp cấp secret:

~~~bash
docker build \
  --secret id=build_token,src=/path/to/lab-placeholder.txt \
  -t local/buildkit-secret-demo:lab .
~~~

Đường dẫn phải trỏ tới **file placeholder riêng** có dữ liệu giả; không dùng token production trong bài lab. Cú pháp và hỗ trợ của BuildKit phải được xác minh trên môi trường builder.

### 8.2. Bảo đảm mà secret mount không cung cấp

Secret mount **không thể ngăn** lệnh bên trong `RUN` cố tình:

- Sao chép secret sang `/app/config` hoặc artifact đầu ra.
- In nội dung ra build logs.
- Gửi nội dung qua network đến một endpoint không tin cậy.
- Ghi token vào cache của package manager.
- Đưa secret vào binary, metadata hoặc history bằng một lệnh khác.

Vì thế phải kết hợp **kiểm soát build scripts, quyền network/registry, secret lifetime, logging, cache review và image scan**. Đừng cấp secret rộng hơn phạm vi job và bước thật sự cần.

### 8.3. SSH mount cho Git dependencies

Khi cần truy cập private Git trong build, BuildKit có cơ chế SSH mount được hỗ trợ bởi môi trường tương ứng. Đây có thể là phương án phù hợp hơn việc copy private key vào image. Tuy nhiên:

- SSH key/agent vẫn phải có quyền tối thiểu và được quản lý.
- Xác minh host key/known_hosts để tránh tin một máy chủ giả mạo.
- Không đưa nội dung private key vào image hoặc log.
- Không cấp SSH mount cho lệnh không cần truy cập Git.

**SSH mount và secret mount là công cụ vận chuyển credential có giới hạn**, không tự chứng minh source code hoặc dependency từ remote là an toàn.

## 9. Multi-stage build: chỉ đưa artifact cần thiết vào final image

### 9.1. Mục tiêu kiến trúc

~~~mermaid
flowchart LR
    B["Builder stage: source + toolchain"] --> O["/out/app (artifact đã kiểm chứng)"]
    S["Build secret mount tạm thời"] -.-> B
    O --> F["Final runtime image"]
    F --> C["Container chạy non-root"]
    CB["Builder cache có scope riêng"] -.-> B
    V["Quét final image + history"] -.-> F
~~~

Ví dụ cấu trúc, với các **placeholder không chạy nguyên mẫu**:

~~~dockerfile
# syntax=docker/dockerfile:1
# TEMPLATE: thay base digest và paths bằng giá trị thực đã verify.
FROM example.registry/approved/go-builder:release@sha256:<BUILDER_DIGEST> AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -trimpath -o /out/app ./cmd/app

FROM example.registry/approved/minimal-runtime:release@sha256:<RUNTIME_DIGEST> AS final
COPY --from=build /out/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
~~~

Đoạn này là **mẫu kiến trúc**: digest và tên repository giả, không build được nếu chưa thay. Runtime image cần cung cấp đầy đủ thư viện/CA/data mà app sử dụng. Một binary có `CGO_ENABLED=0` không tự đảm bảo mọi chức năng cần file hệ thống đều hoạt động.

### 9.2. Multi-stage giảm rủi ro thế nào?

- Không copy toàn bộ toolchain và source vào final image.
- Không copy folder chứa cache, test fixture hoặc build credentials nếu không cần.
- Dễ kiểm thử final image bằng nguyên tắc non-root/read-only rootfs.
- Tách policies cho builder image và runtime image.
- Có thể tạo SBOM và scan final artifact riêng.

**Giới hạn:** builder stage/cache còn tồn tại ngoài final image theo chính sách build, và nội dung của `/out/app` có thể chứa dữ liệu bí mật nếu bước build đưa nó vào. Phải review output và nơi lưu cache.

### 9.3. File “được xóa” từ stage build không phải secret management

Nếu secret được `COPY` vào builder stage rồi xóa, final image có thể không mang layer đó vì không kế thừa trực tiếp builder filesystem; tuy nhiên intermediate cache, remote cache, logs và source đã từng chứa secret. Phương án đúng vẫn là **không COPY secret**, chỉ cấp qua secret mount hoặc danh tính ngắn hạn được phê duyệt.

## 10. Build cache: nơi dữ liệu vẫn có thể lưu sau khi build xong

### 10.1. Local cache và remote cache

Build cache tăng tốc độ build bằng cách giữ layer/intermediate results khi inputs tương ứng chưa đổi. Với BuildKit/buildx, tùy cấu hình, cache có thể được:

- Giữ cục bộ trên builder.
- Xuất ra registry hoặc storage khác.
- Chia sẻ giữa các build jobs, teams hoặc repositories.
- Sử dụng lại qua các pipeline có quyền phù hợp.

**Remote cache cần được quản trị như artifact có khả năng chứa dữ liệu nhạy cảm**, đặc biệt với chế độ export giữ nhiều intermediate layers. Đừng cho người dùng không tin cậy quyền đọc tất cả cache namespaces hoặc quyền thay cache mà pipeline tin cậy sẽ import.

### 10.2. Secret mount và cache mount khác nhau

| Cơ chế BuildKit | Mục tiêu | Rủi ro cần phân biệt |
|---|---|---|
| `type=secret` | Cấp dữ liệu bí mật trong một bước build | Bản thân mount không được persist như layer, nhưng lệnh có thể làm rò rỉ |
| `type=ssh` | Cấp truy cập SSH agent/connection cho bước build | Build script có thể truy cập nguồn không tin cậy; cần host verification |
| `type=cache` | Lưu và tái sử dụng dữ liệu tăng tốc build | Cache có thể giữ package metadata, binaries và đôi khi file có secret |
| Exported layer cache | Tái sử dụng intermediate filesystem layers | Có thể phát tán layer chứa secret đã tạo sai trước đó |

Không coi cache mount là nơi an toàn để ghi token. Dữ liệu cache có thể tồn tại sau build và được tái sử dụng giữa các lần chạy có quyền tương thích.

### 10.3. Cleanup không đồng nghĩa thu hồi

Lệnh kiểu `docker builder prune` có thể dọn cache trong phạm vi builder, nhưng:

- Có thể ảnh hưởng nhiều build pipelines nếu chạy trên shared builder.
- Không xóa bản sao ở remote registry, backup hoặc máy developer.
- Không thu hồi token đã bị phơi bày.
- Không bảo đảm layer đã phát hành ở registry bị xóa.

Chỉ thực hiện cleanup theo runbook của người sở hữu builder, sau khi xác định object/phạm vi. **Không dùng lệnh prune diện rộng như bước mặc định của bài lab hay sự cố chưa được đánh giá.**

## 11. Registry và image digest: xóa tag không xóa hết bản sao

### 11.1. Registry chứa nhiều object có tham chiếu chung

Một tag có thể trỏ tới manifest/index; manifest tham chiếu layer blobs. Nhiều images có thể dùng chung một số layer. Registry có thể duy trì nhiều tag và digest cũng như replication sang mirror.

~~~mermaid
flowchart TB
    T1["Tag release-A"] --> M1["Manifest digest A"]
    T2["Tag rollback-A"] --> M1
    T3["Tag release-B"] --> M2["Manifest digest B"]
    M1 --> L["Layer blob dùng chung"]
    M2 --> L
    M1 --> OLD["Layer có dữ liệu lỗi"]
    MR["Mirror / cache / backup"] -.-> M1
~~~

**Xóa tag `release-A` không nhất thiết làm manifest A hay layer OLD biến mất** vì còn tag/digest khác, reference từ image khác, các bản sao ở mirror, retention hoặc garbage collection chưa chạy.

### 11.2. Thu hồi một artifact đã phát hành

Khi phát hiện image có secret:

1. Dừng promotion và chặn digest bị ảnh hưởng ở deployment/admission theo policy.
2. Xác định **tất cả tags, manifests, architectures, layers và replicas** liên quan.
3. Tạo image mới từ build context sạch, với credentials đã được thay.
4. Rotate/revoke secret, không chờ quá trình xóa blob hoàn tất.
5. Tùy registry, yêu cầu xóa manifest/digest và thực hiện garbage collection/retention cleanup khi được hỗ trợ.
6. Thông báo người quản trị mirrors, pull-through caches, backups và builder caches.
7. Kiểm tra cluster đã thực sự thay image digest ở mọi workload, kể cả Job, CronJob, sidecar.
8. Lưu bản ghi về mức độ phơi lộ và những bản sao **chưa thể xác nhận đã xóa**.

Khả năng xóa image/artifact, retention, immutable tag và garbage collection **khác nhau theo registry và cấu hình**. Không đưa ra lời hứa rằng xóa một tag hoặc chạy GC sẽ thu hồi được mọi bản copy từng được pull.

### 11.3. Quyền pull là quyền truy cập toàn bộ nội dung image được phép tải

Nếu một tài khoản được phép pull image, không nên giả định tài khoản đó chỉ nhìn thấy filesystem hợp nhất khi chạy container. Tùy công cụ và quyền registry, họ có thể tải và phân tích manifest cùng layer blobs của image.

**Chính sách kéo image là chính sách truy cập thông tin**: kiểm soát IAM, namespace, network egress và danh sách image được phép. Đừng để dữ liệu riêng tư nằm trong image rồi kỳ vọng “container rootfs không thấy” sẽ bảo mật được.

## 12. Quét dữ liệu bị giữ lại: scanner nhìn lớp nào?

### 12.1. Các loại kiểm tra khác nhau

| Kiểu kiểm tra | Tìm gì? | Điểm mù thường gặp |
|---|---|---|
| Repository secret scan | Credentials/keys trong source và Git history | Dữ liệu tải xuống khi build hoặc secret ở base image |
| Dockerfile/IaC lint | `COPY .`, `ARG`/`ENV` nhạy cảm, root user, build policy | Không thấy bytes thực của layer |
| Image filesystem secret scan | Secret patterns trong file của image | Có thể chỉ quét rootfs hợp nhất, bỏ qua file bị xóa ở layer cũ |
| Layer-aware secret scan | Nội dung từng layer blob, kể cả lớp cũ | Metadata/history/log/cache vẫn cần kiểm tra riêng |
| History/config inspection | `CreatedBy`, `Env`, labels, args | Không tìm hết secret nằm trong file layer |
| CVE/vulnerability scan | OS/language packages có advisory | Không phải công cụ chuyên phát hiện secret |
| SBOM generation | Danh sách package và thành phần | Không chứng minh mọi secret đã được phát hiện |
| Registry/CI artifact audit | Bản sao, quyền, retention, provenance | Không tự chứng minh không có bản export ngoài hệ thống |

**Không giả định một image scanner bất kỳ quét cả các file đã bị whiteout hoặc toàn bộ history.** Đọc rõ chế độ scan và phạm vi object được phân tích; khi cần, bổ sung công cụ hoặc kiểm tra layer theo chính sách riêng.

### 12.2. False positives và false negatives

Một chuỗi `API_KEY=EXAMPLE_NOT_SECRET` trong lab có thể trông giống credential nhưng không có giá trị. Ngược lại, một token có định dạng không phổ biến có thể không bị rule tìm kiếm nhận ra.

Thiết kế triage:

- Đối chiếu loại dữ liệu: credential thực hay placeholder?
- Không in lại giá trị nghi ngờ trong ticket.
- Kiểm tra nguồn phát sinh và bề mặt ảnh hưởng.
- Xác minh credential đã được rotate/revoke nếu nghi ngờ đã lộ.
- Ghi lại finding, artifact digest, rule version và kết quả review.

Khi có nghi vấn token thật, ưu tiên coi là đã phơi lộ cho đến khi điều tra đủ; không yêu cầu nhóm phát triển cung cấp token nguyên văn trong kênh chat để “xác minh”.

## 13. Thực hành A — Xóa file ở layer sau nhưng layer trước còn dấu vết

**Mục tiêu:** quan sát sự khác nhau giữa rootfs hợp nhất và lịch sử layer. Bài lab sử dụng **chuỗi giả `LAB_LAYER_ONLY_NOT_A_SECRET`**; tuyệt đối không thử với mật khẩu, SSH key hoặc token thật.

**Điều kiện:** máy Linux/lab được phép dùng Docker Engine hoặc môi trường container engine tương đương; có đủ disk space, image `alpine:3.20` được phép pull theo policy. Không sử dụng registry chung, không push image lab.

### 13.1. Tạo Dockerfile trong thư mục tạm riêng của học viên

Các lệnh sau là **hướng dẫn lab dành cho người học**, không phải yêu cầu tạo file nào bên cạnh tài liệu Knowledge:

~~~bash
LAB_DIR="$(mktemp -d)"
chmod 700 "$LAB_DIR"

cat > "$LAB_DIR/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
RUN mkdir -p /opt/lab && printf 'LAB_LAYER_ONLY_NOT_A_SECRET\n' > /opt/lab/demo-marker.txt
RUN rm /opt/lab/demo-marker.txt
CMD ["sh", "-c", "test ! -e /opt/lab/demo-marker.txt && echo 'not visible in final rootfs'"]
DOCKERFILE
~~~

### 13.2. Build và xem góc nhìn cuối

~~~bash
docker build -t local/layer-retention-demo:lab "$LAB_DIR"
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/layer-retention-demo:lab
~~~

Nếu build/run thành công, ứng dụng kiểm tra thấy `demo-marker.txt` **không hiện trong rootfs cuối**. Đây mới chỉ là góc nhìn runtime, chưa chứng minh bytes đã biến mất khỏi layer blob.

### 13.3. Đọc image history

~~~bash
docker image history --no-trunc local/layer-retention-demo:lab
docker image inspect local/layer-retention-demo:lab \
  --format '{{json .RootFS.Layers}}'
~~~

Tìm các bước tạo file và xóa file. Vì lab dùng chuỗi giả, việc quan sát history không tiết lộ bí mật. Với image thật, tránh chia sẻ nguyên output do history có thể chứa credentials.

### 13.4. Xuất image chỉ trong lab và khảo sát archive

~~~bash
docker image save -o "$LAB_DIR/layer-demo.tar" \
  local/layer-retention-demo:lab
tar -tf "$LAB_DIR/layer-demo.tar" | head -n 30
~~~

Trên Docker Engine dùng định dạng archive truyền thống, danh sách có thể chứa `manifest.json` và các layer tar tương ứng. Với phiên bản/tooling hoặc image export định dạng khác, archive layout có thể khác; **không viết script production dựa trên một cấu trúc chưa kiểm chứng**.

Nếu archive có các member tên `.../layer.tar`, học viên có thể:

1. Chọn layer tar phù hợp trong danh sách đã xem.
2. Dùng công cụ tar trên **archive lab** để liệt kê file của layer.
3. Quan sát một layer chứa `opt/lab/demo-marker.txt` và layer sau có whiteout/marker tương ứng.

Ví dụ cú pháp **chỉ khi đã xác minh tên member từ `tar -tf`**:

~~~bash
# Thay MEMBER_LAYER_TAR bằng tên member thật trong archive lab:
tar -xOf "$LAB_DIR/layer-demo.tar" MEMBER_LAYER_TAR | tar -tf -
~~~

Không áp cách trích xuất thủ công này cho image không tin cậy trên host production: tar có thể chứa đường dẫn hoặc nội dung nguy hiểm nếu giải nén bừa. Để phân tích image nghi vấn, dùng sandbox/công cụ được phê duyệt và xử lý archive dưới dạng dữ liệu, không thực thi file.

### 13.5. Kết luận lab và dọn dẹp

**Kết luận mong đợi:** file bị xóa trong rootfs cuối, nhưng dữ liệu ở layer đã thêm file có thể vẫn còn trong image archive. Lệnh history có thể phản ánh cả hai thao tác.

~~~bash
# Chỉ xóa image lab do chính bạn tạo.
docker image rm local/layer-retention-demo:lab

# Chỉ sau khi xác minh LAB_DIR là thư mục tạm đúng của bài lab,
# và không có dữ liệu khác bên trong:
printf 'Lab directory: %s\n' "$LAB_DIR"
ls -la "$LAB_DIR"
rm -f -- "$LAB_DIR/Dockerfile" "$LAB_DIR/layer-demo.tar"
rmdir -- "$LAB_DIR"
~~~

Đừng chạy các lệnh xóa nếu `LAB_DIR` trỏ sai hoặc mất giá trị. Không dùng `docker image prune -a` hoặc `docker system prune` để dọn cả host lab dùng chung.

## 14. Thực hành B — BuildKit secret mount với dữ liệu giả

**Mục tiêu:** quan sát sự khác nhau giữa secret mount có thời gian sống ngắn và `COPY/ENV` đưa dữ liệu vào artifact. Không dùng secret thật.

### 14.1. Chuẩn bị

~~~bash
SECRET_LAB="$(mktemp -d)"
chmod 700 "$SECRET_LAB"
printf 'LAB_FAKE_TOKEN_DO_NOT_USE\n' > "$SECRET_LAB/fake-token.txt"
chmod 600 "$SECRET_LAB/fake-token.txt"

cat > "$SECRET_LAB/Dockerfile" <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=build_token,required=true \
    test -s /run/secrets/build_token
CMD ["sh", "-c", "test ! -e /run/secrets/build_token && echo 'secret mount is not in final image'"]
DOCKERFILE
~~~

### 14.2. Build với secret mount

~~~bash
docker build \
  --secret id=build_token,src="$SECRET_LAB/fake-token.txt" \
  -t local/secret-mount-demo:lab "$SECRET_LAB"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/secret-mount-demo:lab

docker image history --no-trunc local/secret-mount-demo:lab
docker image inspect local/secret-mount-demo:lab \
  --format '{{json .Config.Env}}'
~~~

**Kỳ vọng:** build step đọc được sự hiện diện của file mount; container cuối không thấy `/run/secrets/build_token` từ bước build. History có thể cho thấy tên secret ID hoặc command, **không cần chứa giá trị của token giả** vì command không echo/copy nội dung.

Đây là một bài kiểm tra cơ bản, không phải chứng minh hệ thống CI production không rò rỉ: ứng dụng build thật có thể đọc và ghi secret ra chỗ khác.

### 14.3. Dọn

~~~bash
docker image rm local/secret-mount-demo:lab
printf 'Secret lab directory: %s\n' "$SECRET_LAB"
ls -la "$SECRET_LAB"
# Chỉ khi đã xác minh đây là thư mục tạm riêng của bài lab:
rm -f -- "$SECRET_LAB/Dockerfile" "$SECRET_LAB/fake-token.txt"
rmdir -- "$SECRET_LAB"
~~~

Không thực hiện những lệnh này trên cache hoặc image chung. Nếu builder tạo intermediate cache, chúng có lifecycle riêng và phải được quản trị qua chính sách builder; bài lab không yêu cầu xóa cache hệ thống.

## 15. Thực hành C — Review Dockerfile và dự đoán nơi dữ liệu còn lại

Cho Dockerfile **chỉ dùng placeholder**, không chạy, không build:

~~~dockerfile
FROM alpine:3.20 AS builder
ARG BUILD_ACCESS_KEY
WORKDIR /src
COPY . .
RUN printf 'DEMO_TEMP_VALUE' > /tmp/temp.txt
RUN rm /tmp/temp.txt
RUN echo "compile..."

FROM alpine:3.20
COPY --from=builder /src/out/app /app
ENV APP_MODE=production
USER 10001
CMD ["/app"]
~~~

Học viên phân loại:

| Dữ liệu/hành vi | Có thể xuất hiện ở đâu? | Tại sao cần review? |
|---|---|---|
| `BUILD_ACCESS_KEY` truyền qua ARG | Build metadata/command usage, logs, attestation hoặc cache tùy pipeline | ARG không dành cho secrets |
| `COPY . .` | Layer của builder, cache; có thể lan sang final nếu artifact chứa dữ liệu | Không có `.dockerignore` rõ ràng |
| `DEMO_TEMP_VALUE` | Layer builder tạo file và command history | File bị xóa sau không xóa layer cũ |
| `/src/out/app` | Final layer, nếu build tạo đúng file | Binary có thể chứa config/secret đã nhúng |
| `APP_MODE=production` | Image config/env | Không nhạy cảm nếu chỉ là chế độ chạy |
| `USER 10001` | Image config | Giảm quyền runtime nhưng không xóa dữ liệu layer |

**Câu hỏi thảo luận:** final image có trực tiếp chứa builder intermediate layers không? Thông thường không nếu hai stage độc lập và chỉ copy output; nhưng builder layers/cache/log vẫn có thể tồn tại ở môi trường build hoặc remote cache. Cần phân biệt **final artifact** và **build infrastructure**.

## 16. Thiết kế CI gate cho layer và history

### 16.1. Chính sách theo thời điểm

| Thời điểm | Gate đề xuất | Bằng chứng tối thiểu |
|---|---|---|
| Trước build | Repo secret scan, Dockerfile lint, `.dockerignore` review | Commit SHA, rule version, danh sách vi phạm |
| Build preparation | Chỉ định approved base digest, secrets qua kênh chuyên dụng | Digest, build identity, secret reference ID không có giá trị |
| Trong build | Giới hạn quyền CI, network egress, log redaction và cache scope | CI logs đã redacted, builder policy |
| Sau build | Secret scan final rootfs **và các layers/history/config cần thiết** | Artifact digest, scanner scope/version, findings |
| Supply chain | SBOM/provenance/signature gắn đúng output digest | Attestation và verification result |
| Trước push/promotion | Image policy, deny untrusted registry, kiểm tra findings | Approval, scan, policy decision |
| Khi deploy | Chỉ chạy artifact đã duyệt; kiểm soát image digest, root/non-root | Admission logs, PodSpec, imageID |
| Sau deploy | Giám sát thay đổi artifact, runtime secrets và mounts | Runtime telemetry, log retention |

### 16.2. Một mẫu rule set quản trị minh họa

~~~yaml
# Đây là pseudo-policy dành cho thiết kế, KHÔNG phải schema của công cụ cụ thể.
image_data_retention_policy:
  dockerfile:
    forbid_secret_literals: true
    forbid_credentials_in_arg_or_env: true
    require_ignore_rules_for_sensitive_paths: true
    review_copy_all: true
  build:
    require_approved_base_digest: true
    require_ephemeral_secret_mounts: true
    restrict_builder_network: true
    isolate_cache_by_trust_boundary: true
  artifact:
    scan_final_filesystem: true
    scan_all_accessible_layers: true
    scan_history_and_config: true
    require_provenance: true
    require_signature_verification: true
  registry:
    scoped_push_pull_permissions: true
    audit_manifest_deletion: true
    retention_and_replication_inventory: true
  incident:
    revoke_exposed_credentials: true
    quarantine_affected_digests: true
    rebuild_from_clean_inputs: true
~~~

Quy tắc trên là **mẫu tư duy**. CI platform cần biến chúng thành checks cụ thể có test dương tính và âm tính, cho biết scanner thật có quét mọi layer không và cách quản lý ngoại lệ khi false positive.

### 16.3. Không in raw finding có secret

Khi phát hiện một giá trị nhạy cảm, báo cáo nên gồm:

- Loại finding, file path/layer identifier/history location.
- Artifact digest/platform và scanner rule/version.
- Trạng thái triage, mức nghiêm trọng, owner.
- Fingerprint/partial redaction đủ để đối chiếu nội bộ mà không tái lộ.
- ID ticket trong kho bằng chứng đã phân quyền.

Không đính kèm raw layer tar, token nguyên văn, entire Docker inspect JSON hoặc CI env dump vào PR công khai.

## 17. Build provenance, SBOM và attestation cũng cần kiểm soát dữ liệu

Các bằng chứng supply chain rất có giá trị để chứng minh **image được build ở đâu, từ nguồn gì và chứa những package nào**, nhưng chúng tạo thêm dữ liệu được lưu:

- **SBOM:** package names, versions, dependency relationships và đôi khi paths hoặc metadata.
- **Provenance:** builder identity, source reference, invocation inputs, build parameters và thời điểm.
- **Signature:** liên kết artifact/attestation với danh tính được tin cậy theo trust policy.
- **CI logs:** lệnh đã chạy, trạng thái test, các thông tin debug.

Trong một số chế độ/tool version, provenance có thể chứa metadata build parameters hoặc nguồn nội bộ. **Không mặc định mọi build args đều được công bố, cũng không mặc định không có gì nhạy cảm được công bố**; cần kiểm tra cấu hình attestation thực tế và quyền đọc evidence.

Phân biệt:

| Công cụ/bằng chứng | Câu hỏi trả lời | Không tự chứng minh |
|---|---|---|
| SBOM | Artifact có thành phần gì? | Không có token trong deleted layers |
| Provenance | Artifact được build thế nào, bởi ai/đâu? | Builder không bị lạm dụng nếu trust chưa đúng |
| Signature | Ai xác nhận artifact và chính sách verify? | Nội dung artifact không có lỗ hổng |
| Secret scan | Có chuỗi/định dạng đáng nghi trong phạm vi scan? | Đã quét hết mọi cache/export và không có false negative |
| Layer archive inspection | Blob có file/bytes nào? | Ai đã download hoặc dữ liệu đã bị exfiltrate chưa |

Muốn phân phối evidence ra ngoài doanh nghiệp, rà soát internal URLs, repository identifiers, đường dẫn và metadata có tính nhạy cảm trước khi publish.

## 18. Runtime data, writable layers và volumes: khác với dữ liệu đã build

### 18.1. Container writable layer

Khi container chạy, runtime thường cung cấp một **writable layer** trên rootfs của image, tùy storage driver. Việc ứng dụng ghi `/tmp/cache` có thể tạo dữ liệu ở lớp runtime, không làm thay đổi image manifest gốc.

Hệ quả:

- Xóa/recreate container có thể làm mất writable layer; không dùng để lưu dữ liệu bền vững.
- Một công cụ tạo image từ trạng thái container có thể đưa dữ liệu runtime vào artifact mới; cần kiểm soát chính sách `commit`/export.
- Container logs, writable layer và runtime snapshots có thể được backup/forensic copy theo chính sách riêng.

### 18.2. Named volumes và bind mounts

Nếu secret được mount từ host hoặc secret store vào container, nó không nhất thiết nằm trong image layers. Nhưng vẫn có rủi ro:

- Ứng dụng hoặc attacker đọc được nếu process có quyền.
- Dữ liệu bị copy từ mount sang writable layer hoặc log.
- Volume/bind mount bị backup/replicate ngoài dự kiến.
- Socket/runtime API bị cấp quá rộng.

Đặt `readOnlyRootFilesystem: true` trong Kubernetes có thể giảm ghi bừa vào rootfs nhưng **không tự làm mọi mounted volume read-only**. Cần kiểm tra từng `volumeMounts.readOnly`, ownership, SELinux/AppArmor và hành vi ứng dụng.

### 18.3. Secret injection tại runtime

Nguyên tắc tốt là **không bake secrets vào image**, mà cấp theo danh tính workload thông qua Secret manager/Kubernetes Secrets/CSI hoặc cơ chế được phê duyệt. Tuy nhiên:

- Kubernetes Secret không tự động đồng nghĩa được mã hóa end-to-end nếu cluster chưa cấu hình phù hợp.
- File được mount vẫn có owner/mode, permission và lifetime.
- Env variables chứa secret có thể hiển thị trong process environment hoặc công cụ debug có quyền phù hợp.
- Secret rotation cần được ứng dụng hỗ trợ; không mặc định update sẽ tự reload.
- Logs và metrics phải không ghi lộ nội dung.

Runtime injection chuyển bài toán secret khỏi image supply chain sang **quản lý quyền truy cập workload**, không loại bỏ nhu cầu bảo vệ dữ liệu.

## 19. Image layers ảnh hưởng thế nào đến quét CVE?

### 19.1. Package “đã xóa” và scanner scope

Một scanner CVE có thể dựa vào filesystem cuối cùng và package database, trong khi công cụ khác phân tích các layers hoặc SBOM khác nhau. Khi một package bị cài ở layer trước rồi gỡ ở layer sau:

- Runtime có thể không còn dùng package đó theo merged filesystem.
- Layer blob trước vẫn có thể chứa bytes của package.
- Kết quả CVE cần xét **đối tượng nào đang được đánh giá**: runtime attack surface hay dữ liệu có thể bị kéo/export.

Không gộp tất cả thành một chỉ số “số CVE trong image”. Security reviews cần phân biệt **exploitable runtime package** với **dữ liệu/secret bị giữ lại ở historical layer**. Một package không còn nằm trong merged rootfs chưa chắc là vấn đề RCE runtime, nhưng credentials trong layer cũ vẫn là vấn đề rò rỉ thông tin.

### 19.2. Multi-stage làm thay đổi phạm vi quét

Với multi-stage:

- Final image chỉ bao gồm các layers kế thừa của final stage và output được copy đến nó.
- Builder image/cache có thể vẫn tồn tại trong môi trường build.
- SBOM final image không tự đại diện cho toàn bộ toolchain.

Do vậy có ít nhất hai policy khác nhau: **runtime image policy** và **builder supply-chain policy**. Không chỉ quét final image rồi bỏ qua builder source hoặc remote cache.

### 19.3. Base image cũng có history riêng

Image base được pull từ registry có thể chứa layers và metadata do publisher xây. Nếu publisher thay đổi cùng một tag, digest mới có thể khác. Pin digest xác định object nhưng không bảo đảm secret-free hoặc còn được hỗ trợ.

Gắn kiểm tra layer/history vào **base selection, rebuild trigger và registry approval** của tổ chức.

## 20. Quy trình xử lý sự cố khi phát hiện secret trong image đã phát hành

Đây là tình huống **bảo mật thực sự**, không chỉ một bài lint.

### 20.1. Triage

1. Xác định secret là thật hay placeholder, loại credential và quyền hiện có.
2. **Không sao chép giá trị nguyên văn**; ghi location/rule/fingerprint được kiểm soát.
3. Xác định digest/image index/platforms/tags/registry/repositories bị ảnh hưởng.
4. Tìm các lần build, release và deployment sử dụng artifact.
5. Kiểm tra credential còn hiệu lực, phạm vi đọc/ghi và có dấu hiệu lạm dụng không.

### 20.2. Khoanh vùng ngay

- Rotate/revoke credential theo mức độ nghiêm trọng; đừng chờ registry garbage collection.
- Chặn hoặc quarantine digest ở pipeline/registry/admission khi chính sách hỗ trợ.
- Ngừng dùng image đã bị phơi lộ cho workload mới.
- Hạn chế quyền pull và kiểm tra access logs, nhưng không coi giới hạn hiện tại là bằng chứng trước đó không ai tải.
- Xem xét các hệ thống khác đang dùng cùng credential, kể cả CI/CD và cloud accounts.

### 20.3. Xóa nguồn rò rỉ

Kiểm tra Dockerfile/source/build scripts, `.dockerignore`, base image, secret delivery, caches và logs. Sửa theo hướng **loại hẳn dữ liệu khỏi build inputs/steps**.

Ví dụ hành động khắc phục:

- Chuyển từ `COPY secret-file` sang BuildKit secret mount có kiểm soát.
- Loại biến secret khỏi `ENV`/`LABEL` và command literal.
- Tạo build context tối thiểu.
- Tách builder/final, kiểm tra artifact output và cache exports.
- Không push image tạm/intermediate chứa dữ liệu không cần thiết.

### 20.4. Rebuild và verify

1. Dùng clean source/CI environment và base digest đáng tin.
2. Build artifact mới với secret handling đúng.
3. Scan **tất cả bề mặt liên quan**: final rootfs, layers, history, config, cache exports khi cần.
4. Tạo SBOM/provenance và verify publisher/builder identity.
5. Push/promote digest mới bằng policy có audit.
6. Rollout và kiểm tra mọi replica/init/sidecar/Job/CronJob đã dùng digest mới.

Đặc biệt, **không tái sử dụng token cũ** dù artifact mới đã sạch.

### 20.5. Dọn bản sao và ghi nhận giới hạn

| Bản sao | Hành động | Khả năng chắc chắn |
|---|---|---|
| Registry chính | Thu hồi reference/manifest và GC theo khả năng registry | Chỉ xác minh trong registry quản lý được |
| Mirror/replica | Thông báo owners, xác minh cleanup/retention | Cần theo dõi riêng từng nơi |
| Developer hosts | Hướng dẫn dọn image/cache phù hợp, không yêu cầu lệnh prune diện rộng | Khó xác nhận toàn bộ hosts |
| Shared CI builders | Định vị cache và làm sạch có kiểm soát | Không tự xóa cache của pipeline khác |
| Build logs/artifacts | Hạn chế truy cập, retention/cleanup theo quy trình | Có thể còn ở backup hoặc archive |
| Kubernetes nodes | Xác minh workload mới và runtime image refs; dọn image cache khi có phê duyệt | Một node có thể còn blob cũ chưa dùng |
| Backups/offline exports | Đánh dấu/thu hồi theo retention, quyền kiểm soát và pháp lý | Không thể cam kết xóa mọi bản copy |

Không khẳng định rủi ro bằng 0 sau khi xóa tag. Đóng incident khi **credential đã được xử lý, nguyên nhân đã được sửa, artifact mới đã rollout, phạm vi còn lại được ghi nhận và kiểm soát**.

## 21. Quy trình review trước khi cho phép image lên production

### 21.1. Tối thiểu hóa dữ liệu xuất vào image

- Build context chỉ chứa file cần dùng.
- Dockerfile dùng `COPY` chọn lọc, tránh `COPY . .` nếu repository chứa dữ liệu nhạy cảm.
- Không đưa secret vào `ARG`, `ENV`, labels, paths, URL hay script parameters.
- Builder không tải tùy tiện artifacts từ nguồn chưa xác minh.
- Đầu ra multi-stage chỉ chứa binary/runtime assets thật sự cần.
- Image chạy non-root và không cần shell/debug tools nếu không phục vụ nhu cầu.

### 21.2. Tích hợp vào registry và admission

Với môi trường Kubernetes:

1. Registry cho phép push từ CI identity đã phê duyệt, giảm quyền sửa tag/digest.
2. Image digest được ghi trong deployment và evidence, tránh chỉ dựa vào mutable tags.
3. Admission policy verify provenance/signature và ngăn digest không được phép.
4. Kubernetes Pod Security/securityContext hạn chế quyền runtime, nhưng **không thay secret scanning của image layer**.
5. Runtime telemetry giám sát việc đọc file, process bất thường, egress và truy cập secrets.

**Một Pod non-root, seccomp RuntimeDefault và read-only rootfs vẫn có thể chạy image đã chứa credential trong layer cũ.** Các lớp kiểm soát có mục đích khác nhau.

### 21.3. Bằng chứng cần lưu cho mỗi phát hành

| Bằng chứng | Vì sao cần? |
|---|---|
| Commit và Dockerfile/context policy | Tìm nguồn data leak |
| Base image digest | Xác định chính xác nội dung kế thừa |
| Final manifest/index digest | Xác định artifact được phát hành |
| Image config/history review | Phát hiện command/env/label nhạy cảm |
| Layer-aware scan result | Bảo đảm phạm vi quét bao gồm file có thể bị xóa ở layer sau |
| Secret scan report đã redacted | Có thể triage mà không tái lộ secret |
| SBOM và CVE scan | Đánh giá packages/phụ thuộc và hỗ trợ |
| Provenance và signature verification | Truy nguồn build/publisher |
| CI cache/remote cache policy | Biết intermediate layers được giữ ở đâu |
| Deployment imageIDs và thời điểm rollout | Chứng minh artifact nào thực sự chạy |

## 22. Bài tập tổng hợp: quyết định có cho deploy hay không?

### Kịch bản A — Token xuất hiện trong layer cũ

Final rootfs không có file token, nhưng layer scanner phát hiện một private key có định dạng hợp lệ trong image đã push.

**Quyết định:** chặn deploy và kích hoạt triage; coi secret có khả năng đã bị lộ, rotate/revoke sau khi xác nhận, rebuild từ input sạch; xem xét registry/mirror/cache/log và mọi phiên bản sử dụng chung secret. Không chấp thuận chỉ vì `docker run ls` không nhìn thấy file.

### Kịch bản B — ARG được truyền một secret từ CI

Dockerfile khai báo `ARG API_KEY` để gọi private registry, CI che giá trị trong log, và team cho rằng đã an toàn.

**Quyết định:** không coi masking là bảo đảm. Thay bằng secret mount/identity mechanism có giới hạn; kiểm tra image history, provenance, cache và logs; rotate nếu giá trị có thể đã bị lộ.

### Kịch bản C — Base image có file nhạy cảm

Team không có `COPY` đáng ngờ, nhưng scan final image thấy một file config có token từ base vendor.

**Quyết định:** xác minh base digest, thông báo vendor, ngừng dùng digest ảnh hưởng, tìm base tin cậy thay thế, đánh giá scope và credential exposure. Không sửa bằng `RUN rm` ở downstream Dockerfile.

### Kịch bản D — BuildKit secret mount được dùng đúng

Pipeline cấp secret qua BuildKit secret mount, lệnh chỉ đọc để xác thực private artifact, không echo/copy. Scanner final image và history không thấy giá trị.

**Quyết định:** tín hiệu tích cực, nhưng cần kiểm tra package manager cache, remote caches, build logs và artifact output, đồng thời xem policy quyền builder. Không tự kết luận tuyệt đối.

### Kịch bản E — Container writable layer chứa secret

Image sạch, nhưng ứng dụng khi chạy sao chép Kubernetes Secret thành file trong writable rootfs để cache.

**Quyết định:** đây là **runtime data leak** chứ không nhất thiết có trong image manifest. Sửa ứng dụng để không persist secret ngoài mount được quản lý, kiểm tra snapshots/logs/backups, xem xét read-only rootfs và rotate secret khi có khả năng phơi lộ.

### Kịch bản F — Đã xóa tag lỗi

DevOps xóa tag `release-old` sau khi tìm thấy token và tuyên bố “mọi layer đã bị xóa”.

**Quyết định:** chưa đủ. Cần kiểm tra manifest digest còn được tham chiếu, registry GC/retention, mirrors, caches, offline exports, nodes và credential rotation. Ghi rõ điều gì xác minh được và điều gì chưa.

## 23. Các ngộ nhận nguy hiểm

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “`RUN rm` xóa bí mật khỏi image.” | Chỉ có thể ẩn path ở merged filesystem; layer cũ vẫn có thể giữ bytes. |
| “Tôi `COPY` secret rồi xóa ngay trong lệnh sau nên không sao.” | COPY đã tạo layer chứa dữ liệu; phải ngăn secret vào image. |
| “Docker history là toàn bộ nội dung mọi layer.” | History mô tả build; phải kiểm tra layer blobs/config riêng. |
| “Một Dockerfile instruction tương đương đúng một layer.” | Metadata instructions và BuildKit optimization khiến mapping khác nhau. |
| “`ENV` chỉ tồn tại lúc build.” | ENV lưu vào image config và có thể đi cùng container. |
| “`ARG` là cách đưa secret an toàn.” | Build args có thể lộ qua metadata/history/cache/log/attestation tùy cách dùng. |
| “`.dockerignore` xóa sạch secret khỏi Git history.” | Ignore chỉ tác động phạm vi build context, không sửa Git history. |
| “Multi-stage bảo đảm secret trong builder không lộ.” | Builder cache/log và output có thể vẫn chứa secret. |
| “BuildKit secret mount luôn làm pipeline không thể rò rỉ.” | Lệnh bên trong RUN vẫn có thể in/copy/gửi secret. |
| “Xóa tag tương đương xóa mọi blob.” | Manifest/layers có thể còn references/mirrors/retention/caches. |
| “Quét final filesystem đủ để tìm deleted files.” | Cần xác minh scanner có kiểm tra các layers cũ/whiteouts. |
| “Image đã ký tức không có secret.” | Chữ ký chứng minh identity theo trust policy, không kiểm tra nội dung tự động. |
| “SBOM sạch nghĩa là không có credential.” | SBOM là danh mục thành phần, không phải kiểm tra bí mật toàn diện. |
| “Rootless và non-root ngăn người có quyền pull xem layer.” | Pull/export image có thể cho phép phân tích blobs độc lập với runtime UID. |
| “Lệnh prune trên máy tôi thu hồi được secret đã push.” | Bản sao ở registry, mirrors và máy khác vẫn có thể còn. |

## 24. Câu hỏi ôn tập

**Câu 1.** Vì sao `COPY private-key.pem /tmp` rồi `RUN rm /tmp/private-key.pem` không đủ?

**Gợi ý:** Lệnh COPY đã tạo filesystem layer chứa file; RUN rm ở layer khác thường chỉ tạo whiteout để ẩn file trong rootfs cuối.

**Câu 2.** Docker image history có thể giúp phát hiện rủi ro nào?

**Gợi ý:** Dấu vết lệnh build, đường dẫn và tham số đáng ngờ; nhưng không thể thay việc kiểm tra nội dung layers và metadata khác.

**Câu 3.** `ENV TOKEN=...` khác `ARG TOKEN` ở đâu?

**Gợi ý:** ENV là cấu hình tồn tại trong image/runtime; ARG được dùng khi build, song không được thiết kế để lưu secret vì có thể lộ qua các đường metadata/build khác.

**Câu 4.** Nếu image cuối được tạo bằng multi-stage và chỉ `COPY --from=build /out/app`, secret từng COPY ở builder có chắc đã được thu hồi?

**Gợi ý:** Không. Final image có thể không chứa builder layers, nhưng builder cache, CI logs, remote caches hoặc artifact output vẫn có thể lưu dữ liệu.

**Câu 5.** Secret mount khác `COPY` như thế nào?

**Gợi ý:** Secret mount cấp file tạm trong bước RUN mà không tự trở thành filesystem layer; COPY đưa file từ context/stage vào filesystem layer.

**Câu 6.** Lệnh `docker image inspect --format '{{json .Config.Env}}'` cần lưu ý gì?

**Gợi ý:** Output có thể chứa giá trị environment nhạy cảm bị cấu hình sai; chỉ chạy/lưu theo quyền phù hợp và redaction.

**Câu 7.** Một scanner không báo secret trên final rootfs có chứng minh image sạch deleted layers không?

**Gợi ý:** Chưa. Cần biết phạm vi scanner và có quét từng layer blob, history/config hay không.

**Câu 8.** Digest của OCI image index có nhất thiết là digest của platform manifest không?

**Gợi ý:** Không. Image index trỏ đến nhiều child manifests; xác minh đúng platform và loại digest.

**Câu 9.** Nếu phát hiện token thật trong image đã push, thứ tự xử lý ưu tiên là gì?

**Gợi ý:** Triage scope, rotate/revoke credential, chặn artifact, sửa nguồn leak, rebuild sạch, rollout digest mới, xử lý registry/caches/mirrors và ghi phần chưa thể xóa.

**Câu 10.** Vì sao xóa tag không bảo đảm layer biến mất?

**Gợi ý:** Có thể còn manifest/digest khác tham chiếu cùng blob; registry GC/retention, mirrors, node caches và offline copies tồn tại độc lập.

**Câu 11.** Một image không có shell, chạy non-root có đảm bảo không chứa secret trong history không?

**Gợi ý:** Không. Đặc quyền runtime và lịch sử build là hai ranh giới khác nhau.

**Câu 12.** Thay `COPY . .` bằng `COPY app/ /app/` đã giải quyết hết nguy cơ chưa?

**Gợi ý:** Giảm phạm vi context copy, nhưng vẫn phải kiểm tra base, build scripts, downloaded dependencies, metadata, cache, logs và artifact output.

## 25. Checklist thiết kế image không giữ dữ liệu nhạy cảm ngoài ý muốn

### Source và build context

- [ ] Không commit credentials, private keys hoặc token vào repository.
- [ ] Có `.dockerignore` phù hợp; quy tắc được test trên context thực.
- [ ] Review mọi `COPY`/`ADD`, đặc biệt `COPY . .` và nhiều build contexts.
- [ ] Không chứa secret literal trong Dockerfile, shell script, build args, ENV hay labels.
- [ ] Xác minh publisher/base image digest trước khi kế thừa layers.

### Build và cache

- [ ] Dùng secret mount/SSH mount hoặc cơ chế danh tính phù hợp, không dùng ARG/ENV cho secrets.
- [ ] Build command không echo/copy/cache secret hoặc gửi ra endpoint không tin cậy.
- [ ] Builder có quyền tối thiểu, chỉ được đọc những secrets cần thiết.
- [ ] Multi-stage chỉ copy artifact cần thiết; builder cache được cô lập.
- [ ] Remote cache có IAM/retention rõ và không export layer có dữ liệu nhạy cảm.
- [ ] CI logs đã được redaction; debug mode không in môi trường/credential.

### Kiểm tra artifact

- [ ] Xác định manifest/index digest và các platform được phát hành.
- [ ] Review image config/history, `Env`, labels và Dockerfile build steps.
- [ ] Secret scan có phạm vi bao gồm các layer cũ khi cần.
- [ ] Quét CVE và tạo SBOM, nhưng không dùng chúng thay cho secret scan.
- [ ] Provenance/signature có trust policy và không công bố dữ liệu nhạy cảm ngoài ý muốn.
- [ ] Artifacts được pin digest và chỉ promote sau khi kiểm thử.

### Registry và deployment

- [ ] Quyền pull/push, retention, immutability, mirror và GC được quản lý.
- [ ] Không cho quyền pull image nhạy cảm tới nhiều principal hơn cần thiết.
- [ ] Admission verify image digest/identity theo khả năng nền tảng.
- [ ] Container non-root, drop capabilities và dùng read-only rootfs khi phù hợp.
- [ ] Runtime secrets được cấp qua cơ chế quản lý, hạn quyền và kiểm soát logging.
- [ ] Kiểm tra workload đang chạy đúng digest đã review, không chỉ tag.

### Sự cố và thu hồi

- [ ] Có quy trình rotate/revoke credential trước khi cleanup.
- [ ] Có danh mục các nơi còn giữ bản sao: registry, caches, mirrors, hosts, backups, CI artifacts.
- [ ] Có runbook quarantine digest và rebuild từ clean inputs.
- [ ] Có bằng chứng rollout mới, giám sát sau thay thế và phần rủi ro còn lại.
- [ ] Không tuyên bố xóa sạch toàn bộ dữ liệu chỉ dựa trên `RUN rm`, squash, xóa tag hoặc prune cục bộ.

## 26. Tài liệu tham khảo

Các nguồn nên đối chiếu theo phiên bản builder/registry/runtime đang triển khai:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — image manifest, index, config, layers, whiteouts và content descriptors.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `FROM`, `COPY`, `ADD`, `RUN`, `ARG`, `ENV`, multi-stage và mounts.
3. [Docker — Understanding image layers](https://docs.docker.com/get-started/docker-concepts/building-images/understanding-image-layers/) — filesystem layers và history.
4. [Docker — Building best practices](https://docs.docker.com/build/building/best-practices/) — giảm dữ liệu không cần thiết, cache và cách tổ chức Dockerfile.
5. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — secret mounts và SSH mounts qua BuildKit.
6. [Docker — Build context](https://docs.docker.com/build/concepts/context/) — nội dung context và `.dockerignore`.
7. [Docker — Cache storage backends](https://docs.docker.com/build/cache/backends/) — local/remote build caches và phạm vi export.
8. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — tách builder và runtime artifact.
9. [Docker — docker image history](https://docs.docker.com/reference/cli/docker/image/history/) — xem lịch sử image.
10. [Docker — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — kiểm tra image config.
11. [Docker — Docker build attestations](https://docs.docker.com/build/metadata/attestations/) — provenance và SBOM.
12. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digests và image pull policies.
13. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — cách cấp secret cho workload và các giới hạn.
14. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — thực hành bảo vệ image/runtime.

## 27. Tổng kết: xóa khỏi góc nhìn không đồng nghĩa xóa khỏi artifact

OCI image gồm **các lớp filesystem bất biến và metadata có lịch sử riêng**. Một file có thể không xuất hiện khi container chạy nhưng vẫn có bytes trong layer cũ, archive, cache hoặc bản sao registry. Một lệnh `docker history` có thể cho biết bước nào tạo dữ liệu nhạy cảm, nhưng cũng không thay được phân tích layer blob.

Quy trình an toàn cần ghi nhớ:

1. **Không đưa secret vào image ngay từ đầu.** Kiểm soát Dockerfile, source, build context và metadata; dùng BuildKit secret/SSH mount đúng cách.
2. **Chỉ đưa artifact cần thiết sang final image.** Multi-stage, base tin cậy, non-root và runtime tối thiểu; kiểm tra builder cache và output.
3. **Kiểm tra đúng đối tượng.** Final rootfs, layer contents, image history/config, SBOM, provenance, CI logs và registry có các điểm mù khác nhau.
4. **Quản trị nơi bản sao tồn tại.** Tag, digest, remote cache, mirrors, backup, hosts và runtime volumes không có vòng đời đồng nhất.
5. **Khi đã lộ, thu hồi trước khi dọn.** Rotate/revoke credential, quarantine artifact, rebuild sạch, rollout digest mới, xác minh kết quả và ghi nhận những bản sao chưa thể xác nhận đã xóa.

Đối với **DEVSECOPS_CONTAINER_SECURITY**, thiết kế image an toàn không chỉ là giảm kích thước và quét CVE. Đó còn là khả năng **chứng minh dữ liệu nào đã đi vào quá trình build, dữ liệu nào được giữ trong layer/history/cache, ai có thể truy cập artifact và tổ chức xử lý thế nào nếu một bí mật đã được phát hành**.
