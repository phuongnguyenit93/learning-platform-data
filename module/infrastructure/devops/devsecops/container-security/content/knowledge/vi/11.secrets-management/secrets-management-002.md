# Bí mật bị lộ qua image layer, metadata và lịch sử

## 1. Một token đã bị xóa vẫn có thể bị lộ

Hãy hình dung nhóm phát triển cần truy cập private package registry khi build image. Một developer tạm sao chép file chứa token vào image, cài dependency, rồi xóa file. Khi chạy container, lệnh `ls` không còn thấy token và người viết Dockerfile cho rằng vấn đề đã được xử lý. Nhưng container image không vận hành giống một thư mục có thể sửa tại chỗ: một bước thêm tệp có thể tạo **filesystem layer bất biến**; bước xóa về sau chỉ làm tệp không hiển thị trong filesystem được hợp nhất, trong khi layer trước vẫn giữ dữ liệu.

Ví dụ *không an toàn* (chỉ mô tả lỗi, **không làm theo với credential thật**):

~~~dockerfile
FROM alpine:3.20
COPY private-credential.txt /tmp/private-credential.txt
RUN ./install-private-dependency.sh
RUN rm -f /tmp/private-credential.txt
~~~

Ngoài layer, bí mật có thể để lại dấu vết trong:

- **Image configuration:** `ENV`, `LABEL`, lệnh chạy và các trường metadata.
- **Image history:** mô tả các bước build, đôi khi chứa tham số hoặc chuỗi đã chèn từ build.
- **Build context và intermediate artifacts:** source, file tạm, package manager cache, builder cache.
- **CI/CD và provenance:** command line, logs, build parameters hoặc attestations tùy cấu hình.
- **Registry và các bản sao:** blobs, image đã pull, mirrors, backups, exported tar.

Vì vậy vấn đề không chỉ là “bí mật có còn trong container lúc chạy không?” mà là **“những ai có thể tiếp cận từng bản sao của bí mật trên toàn bộ đường build–publish–run?”**

Trong chương **Quản lý bí mật** thuộc module **DEVSECOPS_CONTAINER_SECURITY**, bài học làm rõ nguồn rò rỉ qua image layer, metadata và lịch sử; cách dùng secret mounts đúng chỗ; cơ chế kiểm tra trước khi phát hành; cùng quy trình ứng phó khi credential đã vào artifact. Đây là một mảnh ghép của bảo mật image, SBOM, registry, Linux privilege, Pod/Kubernetes, runtime monitoring và phản ứng sự cố.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt một secret trong source/build context, image layer, config/history, cache và runtime.
2. Giải thích tại sao `COPY` rồi `RUN rm` không thu hồi được bí mật trong layer đã tạo.
3. Chỉ ra rủi ro với `ARG`, `ENV`, `LABEL`, lệnh `RUN`, URL có credential và logs.
4. Quan sát metadata bằng `docker image inspect`, `docker image history` và đọc đúng giới hạn của chúng.
5. Dùng `.dockerignore`, multi-stage, BuildKit secret/SSH mounts và scope của CI secret để giảm rủi ro.
6. Thiết kế secret scanning có phạm vi bao gồm image layers và history, không chỉ filesystem cuối.
7. Làm ba bài lab chỉ với **dữ liệu giả không hoạt động**, không push image lên registry.
8. Xây runbook rotate/revoke, quarantine digest, rebuild sạch và đánh giá những bản sao chưa thu hồi.

## 2. Secret nào đặc biệt nguy hiểm khi được đóng gói vào image?

**Secret** là dữ liệu mà việc sở hữu nó có thể cấp quyền truy cập, chứng minh danh tính, giải mã dữ liệu hoặc tiết lộ thông tin nhạy cảm. Secret có thể là:

| Loại | Ví dụ | Nếu lộ, điều gì có thể xảy ra? |
|---|---|---|
| API token | Token gọi payment/cloud API | Gọi API trái phép hoặc lấy dữ liệu |
| Credential registry | Tài khoản/token private package/container registry | Pull/push image, thay package hoặc đọc artifact riêng |
| Private key | SSH, TLS, service signing key | Giả danh dịch vụ, kết nối hệ thống, ký nội dung trái phép |
| Database password | Tài khoản ứng dụng hoặc backup user | Đọc/sửa dữ liệu nếu các điều kiện mạng và quyền cho phép |
| Kubernetes credential | kubeconfig, service-account token | Truy cập Kubernetes API theo RBAC được cấp |
| Cloud credentials | Access keys hoặc workload identity token | Tiếp cận tài nguyên theo IAM scope |
| Encryption material | Data encryption key, key-encryption key | Giải mã dữ liệu nếu các yếu tố liên quan cũng bị lộ |
| Session secret | JWT signing secret, cookie signing key | Giả mạo token hoặc session trong phạm vi ứng dụng |
| Dữ liệu nhạy cảm không phải credential | PII, customer dumps, private documents | Vi phạm bí mật dữ liệu và nghĩa vụ pháp lý |

Không phải mọi chuỗi trông giống token đều là credential thật; một placeholder dùng trong lab có thể vô hại. Tuy nhiên, **không cần xác thực token bằng cách thử đăng nhập hệ thống production**. Khi phát hiện dữ liệu nghi ngờ, xử lý theo quy trình kiểm chứng có phân quyền, không in lại toàn bộ giá trị.

### 2.1. Secret có vòng đời riêng

Một secret có các trạng thái:

~~~text
Tạo/cấp phát
  → lưu ở secret manager
  → phân phối cho workload/build step được phép
  → sử dụng trong phạm vi cần thiết
  → rotate/revoke
  → thu hồi bản sao và kết thúc lưu giữ
~~~

Khi secret được bake vào image, một bản sao trở thành dữ liệu phát hành theo **vòng đời image** — thường dài hơn nhu cầu dùng secret. Image có thể được cache, backup, mirror hoặc giữ để rollback. Vì vậy **vòng đời secret và vòng đời artifact bị buộc chặt sai cách**, làm tăng chi phí thu hồi.

### 2.2. Scope của secret quyết định mức độ thiệt hại

Một read-only token chỉ pull một package riêng khác xa token có quyền push tất cả images hoặc quyền admin cluster. Nhưng cả hai đều không nên nằm trong image. Các thuộc tính cần ghi nhận:

- Chủ sở hữu, nguồn cấp và loại credential.
- Quyền cho phép (actions, repository/bucket/namespace).
- Thời hạn sống, khả năng rotate/revoke, ràng buộc audience/IP.
- Hệ thống có thể truy cập bằng credential đó.
- Ứng dụng và builder nào thật sự cần dùng.
- Dấu vết sử dụng và khả năng phát hiện bất thường.

Nguyên tắc phòng vệ: **quyền tối thiểu + thời hạn ngắn + danh tính riêng cho từng công việc + audit**. Một token build không nên có quyền deploy production nếu không cần.

## 3. OCI image lưu gì: layers, config, manifests và history

### 3.1. Image không phải một thư mục đơn

Một OCI image có thể được biểu diễn bằng manifest (hoặc image index cho nhiều nền tảng), image configuration và các filesystem layer blobs.

~~~mermaid
flowchart TB
  T["Tag có thể thay đổi"] --> IDX["OCI index hoặc manifest"]
  IDX --> M["Platform manifest"]
  M --> C["Image config: Env, Labels, User, Cmd, history"]
  M --> A["Layer A: base filesystem"]
  M --> B["Layer B: thêm file"]
  M --> D["Layer C: xóa/ghi đè path"]
  A --> R["Merged container rootfs"]
  B --> R
  D --> R
  R --> W["Runtime writable layer / mounts"]
~~~

Tham chiếu bằng **digest** xác định object có nội dung tương ứng, nhưng không chứng minh nội dung đó không có credential hoặc nhà phát hành đáng tin. Image index digest có thể khác digest của từng platform manifest. Khi lập phạm vi sự cố phải ghi rõ **repository, index/manifest digest, nền tảng và những tags tham chiếu**.

### 3.2. Ba vùng chứa dữ liệu cần phân tích riêng

| Vùng | Nội dung có thể được giữ | Cách nhìn |
|---|---|---|
| Filesystem layers | File, packages, cấu hình, binaries, dữ liệu đã bị xóa ở layer sau | Inspect/export layer theo công cụ được phép |
| Image config | Environment, labels, entrypoint, command, default user và history | `docker image inspect`; OCI config |
| Registry/image references | Manifest/index, blobs và mapping tag→digest | Registry API/CLI, inventory và audit |

Một số bước trong history **không tạo filesystem layer** (ví dụ metadata instructions), nên số dòng history không nhất thiết bằng số filesystem blobs. Ngược lại, một blob có thể chứa file dù history bị rút gọn.

### 3.3. Image distribution blob và diff ID khác nhau

Image manifest thường tham chiếu digest của **layer blob đã nén**. Image config có thể chứa `rootfs.diff_ids` là digest của các diff layer **chưa nén**. Không so hai loại digest rồi kết luận bị giả mạo khi chúng khác nhau. Khi phục vụ incident response, cần biết công cụ trả về object nào.

### 3.4. Runtime layer không tự trở thành image

File do application ghi lúc container chạy thường nằm trong writable container layer hoặc mounted volume, **không thay đổi image manifest gốc**. Tuy nhiên, một thao tác tạo artifact từ container state, backup runtime hoặc copy file vào build lại có thể đưa dữ liệu runtime sang nơi khác. Phân loại đúng giữa:

- **Build-time secret leak:** dữ liệu vào image/CI/cache khi build.
- **Runtime secret leak:** dữ liệu cấp cho tiến trình sau khi deploy, bị ghi ra logs, core dumps hoặc writable storage.

Hai sự cố có thể cùng xảy ra, nhưng hướng điều tra và các bản sao liên quan khác nhau.

## 4. Vì sao xóa file ở layer mới không xóa bytes của layer cũ?

### 4.1. Mô hình overlay theo từng lần thay đổi

Giả sử build có các bước:

~~~text
Layer 1: tạo /opt/app/
Layer 2: COPY /opt/app/config-with-token.json
Layer 3: RUN rm /opt/app/config-with-token.json

Merged rootfs cuối: không còn đường dẫn config-with-token.json
Layer 2 blob: vẫn có thể chứa nội dung config-with-token.json
Layer 3 blob: ghi nhận thao tác xóa/che khuất path
~~~

Trong OCI filesystem layers kiểu tar, **whiteout** được dùng để biểu thị xóa/che phủ đối tượng thuộc lớp thấp hơn. Ví dụ logic:

~~~text
# Không phải đường dẫn cần tạo trong lab:
opt/app/config-with-token.json
opt/app/.wh.config-with-token.json
~~~

Whiteout làm path biến mất khỏi góc nhìn filesystem hợp nhất; nó **không viết lại toàn bộ blob của layer đã chứa file**. Bất kỳ bên nào tải được image layers và có công cụ phân tích phù hợp có thể kiểm tra bytes của layer cũ.

### 4.2. Những Dockerfile anti-pattern

~~~dockerfile
# SAI: sao chép credential rồi xóa ở bước sau.
FROM alpine:3.20
COPY deploy-identity.json /tmp/deploy-identity.json
RUN /usr/local/bin/private-package-install
RUN rm /tmp/deploy-identity.json
~~~

~~~dockerfile
# SAI: dùng hai RUN để ghi rồi xóa file; chuỗi dưới đây chỉ là marker giả.
FROM alpine:3.20
RUN printf 'FAKE_LAB_MARKER_NOT_A_SECRET\n' > /tmp/marker.txt
RUN rm /tmp/marker.txt
~~~

~~~dockerfile
# SAI: ghi đè file sạch ở layer sau không loại bytes ban đầu.
FROM alpine:3.20
COPY old-config-with-credentials.yaml /etc/app/config.yaml
COPY new-public-config.yaml /etc/app/config.yaml
~~~

### 4.3. Ghi và xóa trong một RUN có an toàn không?

Khi tạo và xóa file tạm trong **cùng một `RUN`**, layer diff cuối có thể không chứa file đó, khác với việc xóa trong `RUN` ở layer sau. Nhưng điều này **không biến nó thành cơ chế secret management**:

- Dòng lệnh chứa literal có thể còn trong Dockerfile/history/log.
- Build tool có thể ghi file vào cache, thư mục khác hoặc output artifact.
- CI workspace và network request vẫn là điểm lộ.
- File có thể đã xuất hiện trong **build context** hoặc Git.

Vì vậy không truyền token thật bằng `echo TOKEN > /tmp/file && rm /tmp/file`. Dùng cơ chế secret được thiết kế cho build.

### 4.4. Squash/flatten không thể thu hồi mọi bản sao

Một thao tác flatten/squash được thực hiện đúng có thể tạo **artifact mới** không còn blob chứa file cũ trong chain của image mới. Nhưng nó **không**:

- Xóa old image/layer blobs đã được push, mirror hoặc pull.
- Xóa Git commits, CI logs, build cache hoặc backups.
- Vô hiệu hóa credential đã bị truy cập.
- Bảo đảm image config, build history hay attestations của artifact mới không ghi lại dữ liệu.

Khi nghi ngờ credential thật đã lộ, ưu tiên **rotate/revoke**, sau đó rebuild sạch và xử lý artifact cũ theo quy trình. Squash không thay được những bước này.

## 5. Bí mật bị giữ trong image configuration

Không cần tạo file, chỉ một Dockerfile metadata instruction đã có thể làm lộ giá trị nhạy cảm.

### 5.1. ENV

~~~dockerfile
# KHÔNG BAO GIỜ làm với credential thật:
FROM alpine:3.20
ENV API_TOKEN=FAKE_LAB_VALUE_NOT_VALID
CMD ["sh"]
~~~

`ENV` là một phần của image configuration. Một giá trị khai báo ở đây có thể được đọc qua `docker image inspect` và được truyền vào môi trường process khi chạy container, trừ khi bị ghi đè. Đây là lựa chọn đúng cho **cấu hình không nhạy cảm**, không phải nơi lưu mật khẩu.

Ví dụ output đọc metadata:

~~~bash
# IMAGE_REF phải là image lab hoặc image được phép audit.
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
~~~

Output của image thật có thể chứa credential vì cấu hình sai; chỉ dùng ở môi trường audit được phân quyền. **Không paste toàn bộ output vào ticket công khai hoặc CI log không giới hạn truy cập.**

### 5.2. LABEL

~~~dockerfile
# Chỉ sử dụng metadata công khai, không dùng token:
LABEL org.opencontainers.image.title="example-service"
LABEL org.opencontainers.image.description="demo-runtime"
~~~

Labels hữu ích cho owner, version, build source và governance, nhưng người có quyền inspect image có thể đọc chúng. Không đưa private key, session secret, token, cookie hoặc URL có user/password vào label.

### 5.3. CMD, ENTRYPOINT, HEALTHCHECK và URL chứa credential

Các lệnh metadata có thể lưu command arguments; một lệnh dùng literal credential để gọi endpoint có thể bị người inspect thấy. Nếu một value cần cho runtime, thiết kế đọc từ secret manager hoặc mount có quyền giới hạn, **không ghi literal vào command**. Với HEALTHCHECK, tránh đặt token vào URL/HTTP headers dưới dạng lệnh cứng trong Dockerfile.

## 6. ARG, build parameters và lịch sử: hiểu đúng giới hạn

### 6.1. ARG là build-time input, không phải secret channel

~~~dockerfile
# KHÔNG dùng secret thật theo cách này:
FROM alpine:3.20
ARG PACKAGE_TOKEN
RUN test -n "$PACKAGE_TOKEN"
~~~

`ARG` có vòng đời và ngữ nghĩa khác `ENV`, nhưng **không cung cấp bảo đảm bảo mật cho giá trị**. Tùy builder, Dockerfile, history format và cấu hình provenance, giá trị hoặc cách dùng argument có thể xuất hiện trong:

- Build commands hoặc cache metadata.
- History/metadata và provenance/attestations ở các chế độ tương ứng.
- CLI invocation, CI logs, troubleshooting output.
- File được script ghi hoặc artifact được build.

Không khẳng định **mọi** ARG luôn được nhúng nguyên văn vào final image: mức độ hiển thị phụ thuộc cách dùng và builder. Kết luận đúng là **không được dùng ARG cho credential thật**.

### 6.2. Tránh truyền token trên command line

Lệnh dạng:

~~~bash
# Không chạy: ví dụ anti-pattern.
docker build --build-arg PACKAGE_TOKEN=REAL_TOKEN_HERE .
~~~

có thể để lại giá trị trong shell history, process command line, CI logs hoặc build metadata. Đặc biệt không gõ credential thật vào terminal được screen-record, shared logs hay task ticket.

### 6.3. Lệnh RUN và URL có user/password

~~~dockerfile
# Sai: username/password trong URL hoặc command literal.
FROM alpine:3.20
RUN wget 'https://user:FAKE_PASSWORD@example.invalid/private.tgz' -O /tmp/pkg
~~~

Ngay cả khi URL chỉ là ví dụ giả, hình thức này cho thấy nơi dữ liệu có thể tồn tại trong source/history/log. Với private dependency, dùng build secret/SSH forwarding/short-lived identity và xác minh registry/host key.

### 6.4. CreatedBy và empty_layer

History trong OCI image config có thể chứa những entry dạng:

~~~json
{
  "history": [
    {"created_by": "RUN apk add --no-cache ca-certificates"},
    {"created_by": "ENV APP_MODE=prod", "empty_layer": true},
    {"created_by": "COPY service /service"}
  ]
}
~~~

Ví dụ chỉ minh họa schema. `empty_layer: true` biểu thị bước không góp filesystem diff, nhưng **metadata của bước đó vẫn có thể tồn tại**. Điều này giải thích vì sao “không có file” không đồng nghĩa “không còn dấu vết”.

## 7. Image history có thể tiết lộ gì?

### 7.1. Kiểm tra history

~~~bash
docker image history --no-trunc IMAGE_REF
~~~

Người kiểm tra có thể nhận thấy:

- Lệnh `RUN` tải dữ liệu từ private repository.
- Đường dẫn nội bộ của builder hoặc source.
- Tham số build đã được nhúng sai.
- Tên biến secret hoặc URL có credential.
- Các bước copy rồi xóa file đáng ngờ.

**Nhưng history không phải bằng chứng đầy đủ.** Một file binary hoặc data dump có thể tồn tại trong layer mà history không ghi nội dung của nó. Một số builders tối ưu hóa hoặc trình bày CreatedBy khác nhau. Cần phối hợp **filesystem/layer-aware secret scanning** và config inspection.

### 7.2. Các lệnh inspect thường dùng

~~~bash
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
docker image inspect IMAGE_REF --format '{{json .Config.Labels}}'
docker image inspect IMAGE_REF --format '{{json .Config.Cmd}}'
docker image inspect IMAGE_REF --format '{{json .Config.Entrypoint}}'
docker image inspect IMAGE_REF --format '{{json .RootFS.Layers}}'
~~~

Trong báo cáo, không nên công khai giá trị `Env` nếu nghi là credential. Có thể ghi trường/phạm vi, fingerprint an toàn và digest của image. Đảm bảo người thực hiện được phép truy cập image và audit output.

### 7.3. “history sạch” không chứng minh không có secret

Một chương trình có thể nhúng token vào binary, một package manager có thể ghi `.npmrc` vào file cache, hoặc base image có file nhạy cảm nhưng history rút gọn. Không thể phát hiện bằng cách chỉ grep chuỗi `TOKEN=` trong history.

Phòng vệ cần:

1. Scan repo và Git history theo chính sách.
2. Xác minh build context/ignore rules.
3. Scan config/history.
4. Scan final filesystem và layers cũ khi cần.
5. Review builder cache, CI logs, artifacts và provenance.
6. Kiểm soát quyền pull image trong registry.

## 8. Build context và .dockerignore: ngăn rò rỉ trước khi COPY

### 8.1. COPY . . có thể đóng gói nhiều thứ ngoài ý định

~~~dockerfile
FROM alpine:3.20
WORKDIR /app
COPY . .
~~~

Nếu context bao gồm `.env`, `.git`, backup dữ liệu hoặc private keys, chúng có thể trở thành files trong một image layer. Việc xóa ở layer sau không đủ. Dùng `.dockerignore` và `COPY` chọn lọc:

~~~dockerignore
.git
.env
.env.*
**/.env
**/.env.*
**/*.key
**/*.p12
**/*.pfx
**/.npmrc
**/.aws
**/.kube
**/*.tfstate
**/*.tfstate.*
secrets/
backups/
~~~

Đây là **mẫu bắt đầu**; các rule cần được kiểm tra trên đúng builder, context root và Dockerfile-specific ignore files. Không copy nguyên mẫu nếu dự án có artifact hợp lệ bị loại. Đối với dữ liệu đặc biệt nhạy cảm, **không lưu cùng build directory** là phòng thủ tốt hơn việc chỉ kỳ vọng ignore luôn đúng.

### 8.2. .gitignore không có cùng chức năng

`.gitignore` ảnh hưởng hành vi Git với các file untracked; nó **không** phải bộ lọc cho Docker build context. File `.env.local` bị Git ignore nhưng vẫn tồn tại trên máy developer có thể được đưa vào local Docker context nếu không bị `.dockerignore` loại.

### 8.3. Không phải mọi dữ liệu build đều đến từ default context

BuildKit có thể dùng named contexts, remote Git/tar contexts, secrets/SSH mounts, network downloads và outputs từ stage khác. `.dockerignore` của context mặc định **không tự bảo vệ các nguồn dữ liệu khác**. Với mỗi input cần biết owner, nguồn, credential cấp, retention và output được phép.

### 8.4. Khi file đã từng lọt vào image

Bổ sung `.dockerignore` chỉ giúp **các build tương lai** loại tệp theo quy tắc đúng; không xóa bytes khỏi image digest cũ, cache, CI workspace, Git server hoặc registry mirror. Nếu file là credential thật, vẫn cần rotate/revoke và điều tra.

## 9. Multi-stage: cần thiết nhưng không phải nơi cất secret

### 9.1. Builder stage và final stage

~~~mermaid
flowchart LR
  G["Source + build context"] --> B["Builder stage"]
  S["Secret mount tạm"] -.-> B
  B --> O["Output được kiểm soát"]
  O --> F["Final runtime stage"]
  B -.-> K["Builder cache/CI logs"]
  F --> I["Final OCI image"]
~~~

Multi-stage có thể giúp final image không bao gồm compiler, package manager và toàn bộ builder filesystem. Nhưng:

- Builder stage có thể tồn tại trong local/remote cache.
- Private dependencies hoặc dữ liệu tạm có thể nằm ở build output nếu script sai.
- Source context/Git và CI logs vẫn là bề mặt rò rỉ.
- Build secrets bị copy hoặc echo trong stage sẽ không được bảo vệ chỉ bởi việc có `FROM ... AS final`.

### 9.2. Mẫu kiến trúc

~~~dockerfile
# TEMPLATE; thay digest giả bằng digest đã verify và đường dẫn theo dự án.
# syntax=docker/dockerfile:1
FROM example.registry/approved/builder:release@sha256:<VERIFIED_BUILDER_DIGEST> AS build
WORKDIR /src
COPY manifest.lock ./
COPY src/ ./src/
RUN --mount=type=secret,id=private_package_token,required=true \
    ./build-with-approved-dependency-script.sh

FROM example.registry/approved/runtime:release@sha256:<VERIFIED_RUNTIME_DIGEST> AS final
COPY --from=build /src/out/app /app
USER 10001:10001
ENTRYPOINT ["/app"]
~~~

**Đây là pseudotemplate, không chạy nguyên trạng:** registry/digest, script, manifest và artifact là placeholders. Điểm cần nhớ là secret được cấp **chỉ cho bước cần nó** và chỉ artifact đã kiểm tra được copy sang final. Bản thân script có trách nhiệm không ghi secret ra output, cache hoặc logs.

### 9.3. Tách quyền build với quyền deploy

Build job cần pull private dependency nhưng không nhất thiết cần quyền push production hoặc admin cluster. Cấp hai danh tính/credential riêng, giới hạn audience, scope và thời hạn. Một secret bị lộ trong builder không nên tự trở thành quyền takeover toàn bộ pipeline.

## 10. BuildKit secret mount: đường cấp secret phù hợp cho build

### 10.1. Secret mount hoạt động ra sao?

Với Dockerfile frontend/BuildKit hỗ trợ:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=demo_token,required=true \
    test -s /run/secrets/demo_token
CMD ["sh"]
~~~

Secret được cung cấp trong phạm vi bước `RUN` qua mount. **Việc mount secret không tự động biến nội dung file thành filesystem layer đã xuất**. Dùng cho các thao tác cần credential trong khi build, thay vì `COPY` file credential hoặc dùng `ARG`.

Với file giả trên host:

~~~bash
docker build \
  --secret id=demo_token,src=/path/to/FAKE_LAB_FILE \
  -t local/secret-mount-demo:lab .
~~~

Đây chỉ là mẫu cú pháp: file nguồn phải tồn tại và chỉ chứa marker giả. Cần bảo đảm build thực sự sử dụng BuildKit/frontend phù hợp.

### 10.2. Secret mount không thể ngăn lệnh ác ý

Script chạy trong `RUN` có thể:

- `cp` secret ra một đường dẫn trong layer.
- `echo` nội dung secret ra stdout/stderr.
- Đưa token vào binary được đóng gói.
- Ghi vào package manager cache hoặc artifact khác.
- Gửi secret qua network ra endpoint ngoài.

Do đó không khẳng định “đã có `--mount=type=secret` thì không thể leak”. Cần kiểm tra scripts, kiểm soát network, build environment, cache và output.

### 10.3. Secret mount khác cache mount

| Mount type | Mục đích | Dấu vết cần lưu ý |
|---|---|---|
| `type=secret` | Cấp nội dung nhạy cảm tạm cho build step | Lệnh vẫn có thể copy/log/exfiltrate |
| `type=ssh` | Forward SSH agent/socket/connection theo chính sách | Phải xác minh host key và nguồn Git; build step có thể lạm dụng quyền |
| `type=cache` | Tái sử dụng package cache/build output | Có thể tồn tại qua nhiều build, không dùng làm nơi lưu token |
| `type=bind` trong build | Trình bày dữ liệu nguồn theo quyền/cấu hình build | Dữ liệu được mount có thể bị bước build copy nếu không kiểm soát |

Build secret nên được cấp theo **nguyên tắc tối thiểu về thời gian và danh tính**; không dùng nguyên token có quyền mạnh cả đời chỉ để tải một package.

## 11. SSH mount, package registry và host trust

### 11.1. Tình huống private Git dependency

Nếu build cần lấy mã nguồn từ Git riêng, dùng SSH forwarding được builder hỗ trợ có thể an toàn hơn việc `COPY ~/.ssh/id_ed25519` vào build context. Nhưng cần:

- Có quyền đọc đúng repo, không phải toàn bộ Git organization.
- Xác minh host key/trust để tránh kết nối tới máy chủ giả mạo.
- Hạn chế egress đến Git host được phép.
- Không log private key, SSH_AUTH_SOCK contents hoặc nội dung agent.
- Không cấp SSH mount cho mọi lệnh `RUN` không cần.

### 11.2. Package managers có thể để lại token trong cache

Ngay cả khi secret mount được dùng để cấp cấu hình tạm, công cụ như npm, pip, Maven, NuGet hoặc Git có thể lưu URL, auth config hoặc diagnostics vào file:

| Nguồn | Vị trí rủi ro ví dụ | Cách giảm |
|---|---|---|
| npm | `.npmrc`, cache, verbose logs | Secret mount, npm config đúng scope, không copy auth file |
| pip | pip config, URL trong log/cache | Credential ngắn hạn, dùng index tin cậy, kiểm tra cache |
| Maven/Gradle | settings credentials, caches, logs | Secret mount cho settings, giảm log nhạy cảm |
| Git | Remote URL, credential helper config, clone diagnostics | SSH mount, URL không có password, verify host |
| curl/wget | URL chứa userinfo, verbose headers | Không đưa token vào command literal, tránh verbose logs |

Mỗi package manager có semantics riêng. Không dựa vào lời hứa chung rằng “lệnh chạy thành công” nghĩa không để lại credential.

### 11.3. Test cả output lẫn intermediate cache

Một build có thể tạo binary hợp lệ nhưng vô tình nhúng private registry URL hoặc token trong source maps, debug symbols hoặc resource files. Cần kiểm tra:

1. Filesystem của final artifact.
2. Các layers có thể phân tích.
3. History và config.
4. Builder/cache exports, đặc biệt khi dùng remote cache.
5. Logs và chứng cứ provenance liên quan.

## 12. Cache, CI logs và provenance là các bản sao riêng

### 12.1. Build cache

BuildKit và các builder có thể giữ intermediate layers, cache mounts và metadata để tăng tốc. Một build sai đã từng copy credential có thể để lại dữ liệu trong cache **sau khi Dockerfile đã được sửa**.

Remote cache exported vào registry hoặc storage khác có thể được nhiều jobs import, tùy IAM và cache mode. Vì vậy:

- Không cho users/teams không tin cậy quyền đọc chung cache namespace.
- Không cấp quyền ghi cache cho đối tượng có thể đầu độc pipeline.
- Đặt retention/TTL và cleanup có kiểm soát.
- Với sự cố đã xảy ra, định vị cache theo builder/project/time range; không prune cả host khi chưa kiểm kê.

### 12.2. CI/CD logs

Token có thể bị lộ do:

- Shell `set -x` hoặc verbose commands.
- Build script in toàn bộ environment.
- Error messages in HTTP URL/headers.
- Debug output của package manager.
- Artifact test, error report hoặc file đính kèm.

CI secret masking **không phải bảo đảm tuyệt đối**: token có thể bị encoding, tách chuỗi, dùng trong URL hoặc xuất theo định dạng scanner không phát hiện. Không xuất giá trị nhạy cảm ra logs ngay từ đầu.

### 12.3. Provenance và SBOM

Provenance giúp ghi lại build inputs, builder identity và source; SBOM liệt kê thành phần phần mềm. Tuy nhiên:

- Attestation có thể lưu build invocation/parameters hoặc đường dẫn nguồn tùy chế độ và builder.
- SBOM có thể tiết lộ thông tin về dependencies/paths, nhưng **không phải công cụ xác định mọi secret**.
- Signed artifact vẫn có thể chứa credential thật; chữ ký chứng minh nguồn gốc/identity theo trust policy chứ không tự chứng minh nội dung an toàn.

Kiểm tra nội dung attestations và quyền xem trước khi publish; gắn SBOM/provenance với **đúng output digest**.

### 12.4. Tạo image mới không tự dọn image cũ

Một CI job đã push image chứa credential, sau đó build phiên bản sạch với tag tương tự. Dù tag giờ trỏ tới image mới, digest cũ có thể vẫn còn trong registry, builder cache, local nodes hoặc bản mirror. Thu hồi phải được quản lý theo digest và bản sao, không theo tên tag duy nhất.

## 13. Ai có thể đọc secret trong image đã phát hành?

### 13.1. Người có quyền pull không chỉ thấy rootfs khi chạy

Nếu một account có quyền pull OCI image, account đó có thể sử dụng công cụ để lấy và xem manifests/layer blobs mà registry cho phép phân phối. Họ không nhất thiết phải chạy image hoặc có quyền root trên host để đọc dữ liệu đã được bake vào image.

Do đó **“container chạy non-root/rootless” không ngăn người có quyền tải image phân tích layer**. Hai lớp bảo vệ khác nhau:

- User namespace, seccomp, capabilities, LSM: giảm đặc quyền/hành vi runtime.
- Registry IAM, image content policy và scanning: quản lý người được tải artifact và dữ liệu nằm trong artifact.

### 13.2. Các bản sao và vòng đời

~~~mermaid
flowchart TD
  I["Image chứa secret trong layer/config"] --> R["Registry chính"]
  R --> K["Kubernetes nodes / image cache"]
  R --> M["Registry mirror / pull-through cache"]
  R --> D["Developer machine"]
  R --> X["CI artifacts / exported tar"]
  M --> B["Backups / retention"]
  D --> O["Offline copies"]
~~~

Không biết chính xác ai đã tải một digest chỉ dựa vào image hiện tại trong registry. Phải thu thập:

- Registry access/audit logs và retention của logs.
- CI/CD build/push/pull events.
- Inventory imageIDs và manifests đang dùng trên cluster.
- Mirrors/replicas/backup policies.
- Quyền đọc trên cache, artifact store và developer endpoints.

### 13.3. Xóa tag, digest và garbage collection

Registry thường quản lý manifests và blobs có thể được nhiều references chia sẻ. **Xóa một tag không nhất thiết xóa manifest hoặc blob**: có thể còn references khác hoặc garbage collection chưa chạy. Khả năng delete/GC khác nhau theo registry, version và policy; với mirror/offline copy còn cần xử lý độc lập.

Ngay cả khi đã xác minh xóa artifact khỏi các hệ thống do tổ chức kiểm soát, **credential phải được thu hồi** vì không thể chứng minh mọi bản copy đã biến mất.

## 14. Kiểm tra rò rỉ secret phải bao phủ đúng bề mặt

### 14.1. Không phải scanner nào cũng quét từng layer

Một công cụ có thể giải nén image thành **filesystem cuối** và tìm chuỗi giống secret trong các file đang hiển thị. Một công cụ khác có thể đọc **tất cả filesystem layer tar** (kể cả file đã bị whiteout ở layer mới), và công cụ thứ ba chỉ đọc image config/history.

| Phương pháp | Có thể phát hiện | Điểm mù |
|---|---|---|
| Source/Git secret scan | Credentials được commit, lịch sử Git và file hiện tại trong phạm vi scan | Dữ liệu download khi build, base image, registry cache |
| Dockerfile policy/lint | `COPY` rộng, `ARG`/`ENV` đáng ngờ, command có URL nhạy cảm | Binary hoặc file chứa token nhưng tên bình thường |
| Final rootfs secret scan | File còn hiện diện sau khi hợp nhất layers | File đã bị whiteout ở layer sau |
| **Layer-aware secret scan** | File/token nằm trong intermediate filesystem diff | CI logs, image config, artifact ngoài phạm vi scan |
| Image config/history audit | `Env`, `Labels`, `CreatedBy`, build commands | Dữ liệu nằm trong file layer hoặc remote cache |
| Builder/CI artifact audit | Cache, generated files, debug logs, attestations | Bản copy từ developer/registry mirror bên ngoài phạm vi quản trị |
| CVE scan | Dependency có advisory liên quan | Không chuyên để tìm API tokens hoặc private keys |
| SBOM | Danh mục packages/thành phần | Không chứng minh image không có secret |

Kết quả “no findings” có ý nghĩa **chỉ trong phạm vi và thời điểm scanner đã thực hiện**. Người quản trị cần ghi scanner, version, rule set, thời gian, digest/platform và những lớp thực sự được kiểm tra.

### 14.2. Những rủi ro false negative

- Token không có định dạng phổ biến.
- Secret bị split/encoded/compressed hoặc nhúng trong binary.
- Scanner không mở archive lồng nhau hoặc chỉ đọc một platform.
- Base image chứa file được copy từ vendor mà tool không truy vết được.
- Credential chỉ xuất hiện trong build cache/CI logs, không có ở image phát hành.
- File từng tồn tại nhưng đã bị xóa bằng whiteout nên không xuất hiện ở merged rootfs.

Không thể giải quyết bằng một biểu thức chính quy duy nhất. Khi có nghi vấn thực tế, kết hợp điều tra nguồn, file lineage, audit logs và việc rotate credential.

### 14.3. False positive và cách xử lý an toàn

Một chuỗi như `FAKE_LAB_VALUE_NOT_VALID` có thể bị detector xem là token dù không được bất kỳ hệ thống nào chấp nhận. Khi triage:

1. Ghi loại rule và vị trí file/layer/config, **không in lại toàn bộ giá trị**.
2. Liên hệ secret owner hoặc người có thẩm quyền theo quy trình.
3. Kiểm tra sự tồn tại/hiệu lực của credential bằng hệ thống inventory/secret manager có quyền, không thử “đăng nhập xem được không”.
4. Đánh giá phạm vi publish và hành động khắc phục.
5. Lưu kết quả false positive/accepted risk có bằng chứng và ngày xem xét lại.

### 14.4. Multi-architecture cũng là phạm vi secret scan

Một image reference có thể trỏ đến OCI image index gồm `linux/amd64` và `linux/arm64`, mỗi platform có layers/binaries khác. Nếu chỉ scan image được pull cho kiến trúc laptop, không thể kết luận platform khác sạch. Pipeline phát hành đa kiến trúc cần xác định **index digest và child manifest digests**, sau đó scan đúng các platforms mà tổ chức deploy.

## 15. Threat model: ai có thể lấy secret, ở đâu và hậu quả ra sao?

### 15.1. Đối thủ và đường tiếp cận

| Tác nhân | Quyền ban đầu | Nơi có thể tiếp cận dữ liệu đã lộ |
|---|---|---|
| Người có quyền pull registry | `pull` image từ repository | Config, history, layers của image được phép tải |
| Developer/contractor được chia sẻ artifact | Tải tar hoặc inspect image | Bản local, exported archive, metadata |
| Người dùng shared CI builder | Quyền truy cập cache/worker theo policy | Intermediate layers, logs và outputs |
| Kẻ tấn công chiếm CI identity | Quyền build/push và bí mật được cấp cho job | Build environment, cache, artifacts, registry |
| Kẻ tấn công xâm nhập workload | RCE trong process container | Secrets runtime đã cấp; file đã bake vào image nếu quyền cho phép |
| Người dùng có quyền backup/mirror | Truy cập bản sao image/cache | Artifacts được retain ngoài registry chính |

### 15.2. Rủi ro quan trọng theo kiểu bí mật

| Secret bị bake vào image | Tấn công có thể xảy ra | Hành động sớm |
|---|---|---|
| Registry push token | Đẩy image độc hại hoặc thay artifact được phép | Revoke token; kiểm tra pushes/digests |
| Cloud access key | Truy cập bucket/VM/KMS theo IAM | Revoke/rotate; xem cloud audit events |
| Database password | Truy cập hoặc thay đổi dữ liệu nếu reachable | Rotate; kiểm tra network/auth logs |
| TLS private key | Giả danh service hoặc tấn công liên quan TLS trong điều kiện phù hợp | Thay key/certificate; kiểm tra trust/revocation |
| Kubeconfig với quyền cao | Thao tác Kubernetes API theo RBAC | Thu hồi credential; audit API, giảm RBAC |
| Signing key | Ký artifact/token không được phép | Thu hồi key/trust, đánh giá artifact phát hành |
| Token ngắn hạn đã hết hạn | Có thể không còn quyền hiện tại nhưng vẫn là dữ liệu bị lộ | Xác minh expired/revoked; điều tra khoảng thời gian còn hiệu lực |

Không xếp hạng độ nghiêm trọng chỉ từ tên file. Cần xem **credential scope, hiệu lực, thời gian lộ, audience, quyền đọc artifact và dấu hiệu khai thác**.

### 15.3. Một image “private” vẫn có nhiều bên đọc

Các principal có thể có quyền pull vì deployment, CI, vulnerability scanning, backup, mirror hoặc debugging. Private registry là một lớp hạn chế phân phối, **không phải bảo đảm chỉ application được nhìn thấy image contents**. Vì vậy không bake secrets rồi hy vọng registry private giữ an toàn.

## 16. Quy trình audit image ở chế độ chỉ đọc

### 16.1. Xác định artifact trước khi inspect

Một báo cáo có thể bắt đầu bằng:

~~~text
Service: example-service
Repository: registry.example.org/team/example-service
Tag: release-placeholder
Manifest/index digest: sha256:<VERIFIED_DIGEST>
Platform: linux/amd64
CI run ID: <AUTHORIZED_BUILD_ID>
Inspection date: <ISO_8601_DATE>
Owner: <SERVICE_OWNER>
~~~

Đây là template chứa placeholders, không phải kết quả thực tế. Đảm bảo người thực hiện được quyền tải và kiểm tra image. **Tránh phát tán artifact nghi vấn sang registry/công cụ public** chỉ để scan.

### 16.2. Lệnh audit cơ bản

~~~bash
# Chỉ chạy với image được phép kiểm tra; output có thể nhạy cảm.
docker image history --no-trunc IMAGE_REF
docker image inspect IMAGE_REF --format '{{json .Config.Env}}'
docker image inspect IMAGE_REF --format '{{json .Config.Labels}}'
docker image inspect IMAGE_REF --format '{{json .RootFS.Layers}}'
~~~

Sử dụng môi trường/log có kiểm soát. Với image nghi vấn:

- Không paste raw `history`/`Env`/`Labels` vào kênh mở.
- Nếu buộc phải ghi evidence, lưu tại vùng bảo vệ và redaction trước khi chia sẻ.
- Dùng quyền tối thiểu để pull/inspect; không bắt buộc chạy image.
- Nếu cần phân tích layers thủ công, xử lý archive như **dữ liệu chưa tin cậy**, không thực thi code và không giải nén bừa trên host production.

### 16.3. Phân biệt image scan và container runtime scan

`docker run IMAGE_REF ...` giúp quan sát merged rootfs nhưng **không cho thấy đầy đủ deleted files ở layers cũ**. Một container chạy ở chế độ non-root có thể thiếu quyền đọc path runtime, nhưng người sở hữu image blob vẫn có thể dùng công cụ đọc layer. Vì vậy đánh giá retention cần kiểm tra image artifact thay vì chỉ `ls` trong container.

### 16.4. Hỏi scanner những câu cần thiết

1. Scanner đọc manifest/index hay chỉ local image ID?
2. Có quét tất cả platform manifests hay chỉ architecture hiện tại?
3. Có kiểm tra historical layers và whiteouts không?
4. Có đọc `Config.Env`, `Labels`, `History.CreatedBy` không?
5. Có kiểm tra credential trong file nén/binary và giới hạn kích thước ra sao?
6. Có lưu lại raw secret trong báo cáo/log của scanner không?
7. Có quy trình để rotate/revoke nếu rule tìm thấy token hiệu lực không?

## 17. Lab A — Quan sát dữ liệu giả trong image metadata

**Mục tiêu:** tự chứng minh `ENV` và `LABEL` có thể được đọc từ image config mà không cần chạy dịch vụ và không dùng credential thật.

**Điều kiện:** máy lab được phép sử dụng Docker Engine/BuildKit; image Alpine được cho phép trong policy. Nếu môi trường chỉ có rootful daemon trên máy chung, không tự cấp `sudo` để hoàn thành bài. Không push bất kỳ image lab nào.

### 17.1. Chuẩn bị directory riêng

~~~bash
META_LAB="$(mktemp -d)"
chmod 700 "$META_LAB"
cat > "$META_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
ENV TRAINING_MARKER=FAKE_META_VALUE_NOT_A_CREDENTIAL
LABEL training.scope="LOCAL_LAB_ONLY"
CMD ["sh", "-c", "echo lab"]
DOCKERFILE
~~~

Trong lab này `TRAINING_MARKER` là **dữ liệu giả**, tuyệt đối không thay bằng token, password, private key hoặc endpoint nhạy cảm.

### 17.2. Build và quan sát

~~~bash
docker build -t local/secret-metadata-demo:lab "$META_LAB"
docker image inspect local/secret-metadata-demo:lab \
  --format '{{json .Config.Env}}'
docker image inspect local/secret-metadata-demo:lab \
  --format '{{json .Config.Labels}}'
docker image history --no-trunc local/secret-metadata-demo:lab
~~~

**Quan sát mong đợi:** marker giả ở `ENV` hiện trong image config; label cũng xuất hiện. History có thể diễn giải các bước metadata theo format do builder tạo. Nếu output khác, ghi builder/version và kết quả thật; không giả lập output.

### 17.3. Giải thích kết quả

Một người được cấp quyền inspect image không cần chạy container mới thấy marker. Nếu giá trị đó là credential thật, secret đã được lưu ở artifact metadata và cần coi là có nguy cơ phơi lộ theo phạm vi phân phối image.

### 17.4. Dọn lab

~~~bash
docker image rm local/secret-metadata-demo:lab
printf 'META_LAB=%s\n' "$META_LAB"
ls -la "$META_LAB"
# Chỉ nếu đã xác nhận META_LAB là thư mục tạm riêng, chứa đúng file giả:
rm -f -- "$META_LAB/Dockerfile"
rmdir -- "$META_LAB"
~~~

Nếu biến trỏ sai hoặc không xác định, **không chạy lệnh dọn**. Không dùng `docker system prune` trên host dùng chung.

## 18. Lab B — File mất khỏi rootfs nhưng vẫn tồn tại ở layer cũ

**Mục tiêu:** phân biệt việc một path biến mất với việc bytes bị xóa khỏi mọi layer. Chỉ dùng `FAKE_LAYER_MARKER_NOT_A_CREDENTIAL`, không có secret thật.

### 18.1. Build hai layer tạo/xóa tệp giả

~~~bash
LAYER_LAB="$(mktemp -d)"
chmod 700 "$LAYER_LAB"
cat > "$LAYER_LAB/Dockerfile" <<'DOCKERFILE'
FROM alpine:3.20
RUN mkdir -p /opt/training \
 && printf 'FAKE_LAYER_MARKER_NOT_A_CREDENTIAL\n' > /opt/training/demo.txt
RUN rm -f /opt/training/demo.txt
CMD ["sh", "-c", "test ! -e /opt/training/demo.txt && echo 'not visible in merged rootfs'"]
DOCKERFILE

docker build -t local/secret-layer-demo:lab "$LAYER_LAB"
docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/secret-layer-demo:lab
~~~

Nếu lệnh container in dòng xác nhận, điều đó chỉ chứng minh file không hiện trong merged rootfs cuối.

### 18.2. Quan sát history

~~~bash
docker image history --no-trunc local/secret-layer-demo:lab
docker image inspect local/secret-layer-demo:lab \
  --format '{{json .RootFS.Layers}}'
~~~

History có thể cho thấy cả lệnh tạo và lệnh xóa. Dữ liệu marker giả trong Dockerfile cũng có thể có trong history. **Không sử dụng phương pháp này để thử token thật**.

### 18.3. Xuất image ra archive lab

~~~bash
docker image save -o "$LAYER_LAB/demo-image.tar" \
  local/secret-layer-demo:lab
tar -tf "$LAYER_LAB/demo-image.tar" | head -n 40
~~~

Với một số Docker archive layouts, danh sách có `manifest.json` và các `.../layer.tar`. Định dạng có thể khác theo engine/version/export mode. Học viên có thể xem tên member thực tế trong tar, rồi **liệt kê** các file của layer tương ứng mà không giải nén tùy tiện:

~~~bash
# Chỉ sau khi xác định member thật từ tar -tf, thay placeholder.
tar -xOf "$LAYER_LAB/demo-image.tar" MEMBER_LAYER_TAR | tar -tf -
~~~

Khi phân tích archive lab, mong đợi có layer chứa `opt/training/demo.txt` và layer khác ghi dấu xóa/whiteout tương ứng. Không đoán sẵn tên member hoặc tự động thực thi file trích ra. Với image không tin cậy, thao tác nên thực hiện trong sandbox chuyên dụng, không giải nén lên production host.

### 18.4. Phân tích bảo mật

Giả sử đó là token thật, ta sẽ không coi `RUN rm` là remediation hợp lệ. Secret có thể được phục hồi từ layer; phải rotate/revoke, loại bỏ nguồn vào build, rebuild image mới và xử lý các bản sao cũ.

### 18.5. Dọn đúng các đối tượng lab

~~~bash
docker image rm local/secret-layer-demo:lab
printf 'LAYER_LAB=%s\n' "$LAYER_LAB"
ls -la "$LAYER_LAB"
# Chỉ khi xác nhận đúng directory lab:
rm -f -- "$LAYER_LAB/Dockerfile" "$LAYER_LAB/demo-image.tar"
rmdir -- "$LAYER_LAB"
~~~

Không xóa các file khác và không chạy lệnh prune ở phạm vi daemon toàn hệ thống.

## 19. Lab C — BuildKit secret mount thay cho ARG/COPY

**Mục tiêu:** chứng minh secret mount chỉ xuất hiện trong bước build được cho phép, không tự trở thành file trong image cuối. Dữ liệu sử dụng **hoàn toàn giả**.

### 19.1. Chuẩn bị

~~~bash
MOUNT_LAB="$(mktemp -d)"
chmod 700 "$MOUNT_LAB"
printf 'FAKE_TOKEN_FOR_TRAINING_ONLY\n' > "$MOUNT_LAB/mock-token.txt"
chmod 600 "$MOUNT_LAB/mock-token.txt"

# Không đưa file mock vào default build context:
cat > "$MOUNT_LAB/.dockerignore" <<'IGNORE'
mock-token.txt
IGNORE

cat > "$MOUNT_LAB/Dockerfile" <<'DOCKERFILE'
# syntax=docker/dockerfile:1
FROM alpine:3.20
RUN --mount=type=secret,id=training_token,required=true \
    test -s /run/secrets/training_token
CMD ["sh", "-c", "test ! -e /run/secrets/training_token && echo 'secret mount absent at runtime'"]
DOCKERFILE
~~~

### 19.2. Build bằng secret mount

~~~bash
docker build \
  --secret id=training_token,src="$MOUNT_LAB/mock-token.txt" \
  -t local/secret-buildkit-demo:lab "$MOUNT_LAB"

docker run --rm --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges \
  local/secret-buildkit-demo:lab

docker image history --no-trunc local/secret-buildkit-demo:lab
docker image inspect local/secret-buildkit-demo:lab \
  --format '{{json .Config.Env}}'
~~~

**Kỳ vọng:** build step có thể kiểm tra file mount tồn tại, nhưng runtime không có file ở đường dẫn đó; image history có thể tiết lộ **tên/id của secret mount**, không cần chứa giá trị giả, vì build command chỉ dùng `test -s` và không copy hoặc in nó.

Đây là minh họa điều kiện bình thường, không phải chứng minh mọi build dùng secret mount đều an toàn. Một script nhận mount mà cố tình copy/log token vẫn có thể gây rò rỉ.

### 19.3. Dọn sạch lab

~~~bash
docker image rm local/secret-buildkit-demo:lab
printf 'MOUNT_LAB=%s\n' "$MOUNT_LAB"
ls -la "$MOUNT_LAB"
# Chỉ dọn sau khi xác nhận directory là lab riêng:
rm -f -- "$MOUNT_LAB/Dockerfile" "$MOUNT_LAB/.dockerignore"
rm -f -- "$MOUNT_LAB/mock-token.txt"
rmdir -- "$MOUNT_LAB"
~~~

## 20. Lab D — Review tĩnh đường đi của secret qua Dockerfile

**Mục tiêu:** luyện suy luận ngay cả khi không có Docker Engine. Tất cả giá trị là marker giả.

### 20.1. Dockerfile tình huống

~~~dockerfile
# Chỉ để phân tích, không dùng production.
FROM alpine:3.20 AS build
ARG REGISTRY_PASSWORD
WORKDIR /src
COPY . .
RUN printf 'FAKE_FILE_MARKER\n' > /tmp/demo.txt
RUN rm /tmp/demo.txt
RUN echo "compile-demo"

FROM alpine:3.20 AS final
COPY --from=build /src/out/app /app
ENV APP_MODE=production
USER 10001:10001
CMD ["/app"]
~~~

### 20.2. Phân loại từng dữ liệu

| Thành phần | Có thể ở đâu? | Đánh giá |
|---|---|---|
| `ARG REGISTRY_PASSWORD` | Build inputs, invocation/metadata/log/cache tùy builder | Không dùng nhận mật khẩu thật |
| `COPY . .` | Builder layer/cache; nếu output copy dữ liệu thì lan sang final | Cần `.dockerignore` và selective COPY |
| `FAKE_FILE_MARKER` | Builder layer trước và CreatedBy/history | Xóa ở layer sau không loại blob cũ |
| `/src/out/app` | Final image nếu bước build tạo được file | Phải scan output, có thể bị nhúng dữ liệu |
| `APP_MODE=production` | Final config/env | Không nhạy cảm nếu là giá trị cấu hình public |
| `USER 10001` | Config/process identity | Giảm quyền runtime; không xóa secret khỏi image |

**Bài tập:** sửa về kiến trúc dùng default context hẹp, `COPY` chọn lọc, BuildKit secret mount, multi-stage chỉ copy output hợp lệ, final non-root và CI secret scan. Giải thích vì sao builder cache vẫn phải kiểm soát.

### 20.3. Câu hỏi mở

- Nếu `REGISTRY_PASSWORD` chưa được dùng trong lệnh nào, có thể kết luận nó được lưu trong final image không?
- Một lệnh `RUN rm` ở builder có thể làm sạch remote cache export chưa?
- Nếu `COPY --from=build` chỉ copy binary, binary có thể vẫn chứa token không?
- Nếu image final sạch, CI logs có thể vẫn chứa token không?

Gợi ý: cần xem **cách ARG được truyền và sử dụng**, builder mode, output/caches và log thực tế. Không suy tuyệt đối chỉ từ việc có một dòng `ARG`.

## 21. Xây policy as code để chặn secret trước khi image được push

### 21.1. Chuỗi kiểm soát tối thiểu

~~~mermaid
flowchart TD
  SRC["Git commit + Dockerfile"] --> S1["Repo/Git secret scan"]
  S1 --> S2["Context/.dockerignore/COPY review"]
  S2 --> B["Build với scoped identity + secret mounts"]
  B --> S3["Final filesystem + layers + history/config scan"]
  S3 --> S4["SBOM + provenance + signature verification"]
  S4 --> G{"Policy gate pass?"}
  G -->|"Không"| BL["Quarantine, ticket, xử lý secret"]
  G -->|"Có"| PR["Push/promote theo digest"]
  PR --> AD["K8s/registry admission verify"]
  AD --> RT["Runtime monitoring + secret rotation"]
~~~

Một rule “không được dùng `ENV PASSWORD`” hữu ích nhưng không đủ; token có thể nằm trong file binary, cache hoặc file tên không đáng nghi. CI gate nên kết hợp:

- Source/history secret scanning.
- Dockerfile rules (`ARG`/`ENV`/`LABEL`, `COPY .`, URL có credential).
- Context validation, ignore rules và build target inventory.
- Image content scan **có nêu rõ có kiểm tra historical layers hay không**.
- Config/history inspection.
- Builder/remote cache access policy.
- Secret manager integration và identity của pipeline.
- Digest-based promotion và admission policy.

### 21.2. Pseudo-policy minh họa

~~~yaml
# MÔ HÌNH quản trị; KHÔNG phải schema của một công cụ CI/Kubernetes cụ thể.
secret_protection_policy:
  input:
    scan_repository_history: true
    validate_dockerignore: true
    review_copy_all: true
    prohibit_literal_credentials: true
  builder:
    use_scoped_short_lived_identity: true
    secrets_via_ephemeral_mounts: true
    deny_secrets_in_build_args_or_env: true
    restrict_network_egress: true
    isolate_cache_by_trust_boundary: true
  artifact:
    inspect_config_and_history: true
    scan_final_filesystem: true
    scan_historical_layers: true
    check_all_published_platforms: true
    verify_provenance_and_signatures: true
  release:
    push_only_approved_digests: true
    restrict_registry_pull_permissions: true
    retain_redacted_scan_evidence: true
  incident:
    revoke_compromised_credentials: true
    quarantine_affected_artifacts: true
    rebuild_from_clean_inputs: true
    investigate_registry_mirrors_and_caches: true
~~~

Đoạn cấu hình chỉ là **mẫu tư duy** để chuyển thành quy tắc thực tế của tổ chức. Cần có tests chứng minh policy không chỉ kiểm tra có file cấu hình mà thực sự từ chối Dockerfile cố tình chứa marker giả.

### 21.3. Bảo vệ báo cáo scan

Scanner tìm thấy secret có thể chính nó trở thành nơi phát tán secret nếu log nguyên giá trị. Hãy:

1. Giới hạn quyền xem report và retention.
2. Redact giá trị, chỉ giữ path/rule/type/fingerprint cần triage.
3. Không đẩy raw findings sang Slack/email/PR comments.
4. Có quy trình khẩn cấp cho finding là credential có hiệu lực.
5. Xác minh tool không gửi mẫu token đến dịch vụ bên ngoài không được phê duyệt.

### 21.4. Không coi “Build xanh” là một bằng chứng duy nhất

Một CI job có thể:

- Chạy scanner chỉ trên source nhưng không trên image.
- Quét tag cũ thay vì digest vừa build.
- Quét `amd64` nhưng phát hành cả `arm64`.
- Để scanner report ở chế độ informational mà không enforce.
- Publish artifact trước khi kiểm tra hoàn tất.

Policy phải gắn **đúng digest, đúng job/commit, đúng platforms và đúng gate status** trước khi publish hoặc promote.

## 22. Ứng phó khi phát hiện secret thật đã đi vào image

### 22.1. Mục tiêu kép

Cần thực hiện **hai việc song song**:

1. **Vô hiệu hóa tác dụng của secret đã lộ** càng sớm càng tốt theo rủi ro: revoke/rotate/disable.
2. **Loại bỏ nguồn và bản sao có thể kiểm soát:** sửa Dockerfile/build, rebuild sạch, quarantine artifact và xử lý mirrors/cache.

Không đợi hoàn tất xóa blob mới rotate. Không tuyên bố đã khắc phục chỉ vì secret bị thay trong image mới nhưng bản cũ còn được dùng.

### 22.2. Runbook theo thứ tự

| Bước | Việc phải làm | Evidence cần lưu |
|---|---|---|
| 1. Xác thực | Loại secret, owner, hiệu lực, mức quyền | Type, owner, thời gian, fingerprint đã che |
| 2. Khoanh vùng | Xác định digest, layers/config/history, platforms, tags | Manifest/index IDs, vị trí finding |
| 3. Revoke/rotate | Thu hồi credential, cấp credential mới theo least privilege | Record rotation, access audit |
| 4. Ngăn phát hành | Chặn push/promote/deploy digest ảnh hưởng | Registry/admission policy events |
| 5. Đánh giá truy cập | Registry pulls, mirrors, builder cache, CI logs, node caches | Khoảng thời gian và principal liên quan |
| 6. Sửa nguồn | Loại `COPY/ARG/ENV` sai, dùng secret manager/mount | Reviewed commit, pipeline change |
| 7. Build sạch | Dùng base/toolchain tin cậy, scan layers/history/config | New digest, SBOM, scan, provenance |
| 8. Deploy và verify | Rollout tất cả workloads dùng digest bị ảnh hưởng | Pod imageIDs, service telemetry |
| 9. Cleanup có kiểm soát | Retention/deletion/GC trên registry/cache/mirrors trong quyền quản trị | Cleanup tickets và xác nhận từng hệ thống |
| 10. Post-incident | Root cause, gap policy, timeline, owner | Runbook, test, monitoring updates |

### 22.3. Đánh giá sự lạm dụng credential

Không phải cứ credential xuất hiện trong image là đã có bằng chứng bị dùng trái phép. Nhưng nó **có thể** đã bị truy cập bởi bất kỳ principal có quyền pull trong khoảng thời gian phơi lộ. Điều tra:

- Cloud provider/secret manager audit logs.
- Database auth logs và network access.
- Registry push/pull events.
- Kubernetes API audit liên quan service account/kubeconfig.
- CI identity usage và deployment events.

Nếu không có logs đủ lâu, ghi rõ khoảng trống; không suy rằng “không thấy log” nghĩa không có truy cập.

### 22.4. Cần báo cáo gì, không nên báo cáo gì?

Nên ghi:

~~~text
Incident ID: <ticket>
Image index/manifest digest: <verified digest>
Layer/config/history location: <path or rule location>
Credential type: registry token
Credential owner: <team>
Exposure window: <time range>
Revocation status: confirmed / pending
Affected environments: <scope>
Remaining uncontrolled copies: <known or unknown>
~~~

Không ghi secret nguyên văn, raw private key, token URL đầy đủ hoặc database dump vào biên bản phổ thông. Nếu bằng chứng raw cần giữ phục vụ pháp lý/forensic, lưu theo cơ chế bảo quản và phân quyền chuyên biệt.

## 23. Kubernetes và runtime: đưa secret vào đúng lúc, không bake vào image

### 23.1. Runtime secret delivery khác build secret

Một image nên có thể được dùng ở dev/staging/production **mà không mang credential cố định của bất kỳ môi trường nào**. Workload nhận secret lúc chạy qua cơ chế phù hợp:

- Kubernetes Secret hoặc external secret provider/CSI driver.
- Cloud workload identity hoặc short-lived credentials.
- Vault/secret manager với authentication dựa trên workload identity.

Ví dụ Pod chỉ để minh họa **mount Secret đã tồn tại**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-reader-demo
  namespace: training
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.org/approved/app@sha256:REPLACE_WITH_VERIFIED_DIGEST
      command: ["/app"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: app-credential
          mountPath: /run/credentials
          readOnly: true
  volumes:
    - name: app-credential
      secret:
        secretName: app-credential
        defaultMode: 0400
~~~

**Đây là template, chưa thể áp dụng trực tiếp:** image digest là placeholder, Secret/namespace/app chưa được tạo, và `defaultMode: 0400` có thể không cấp quyền đọc cho UID 10001 nếu mounted file thuộc owner/group khác. Phải xác minh UID/GID, fsGroup/CSI semantics, mode, SELinux/LSM và quyền theo cluster thực tế; không nới thành world-readable chỉ để app chạy.

### 23.2. Kubernetes Secret cũng có rủi ro riêng

- Base64 trong YAML `data` **là encoding, không phải encryption**.
- Mã hóa Secret trong etcd cần được cấu hình theo chính sách cluster.
- RBAC phải hạn chế quyền `get/list/watch`, tránh cấp quyền rộng trong namespace.
- Secrets có thể bị lộ qua debug tools/logs, PodSpec/env hoặc application output nếu vận hành sai.
- Mounted Secret cũng là dữ liệu process có quyền đọc; container bị RCE có thể đọc được.
- Rotation có thể yêu cầu app reload/restart hoặc integration với provider; không mặc định mọi thay đổi cập nhật tức thì.

Nguyên tắc: cấp secret **sau khi image đã được xây và kiểm tra**, theo danh tính workload, quyền tối thiểu và vòng đời phù hợp.

### 23.3. Env injection tại runtime và image ENV không giống nhau

Nếu Kubernetes cấp secret làm environment variable khi start process, giá trị không nhất thiết được bake vào OCI image configuration gốc; nhưng người có quyền truy cập process/node, log hoặc debug phù hợp vẫn có thể thấy. Không dùng điều này để kết luận env injection luôn an toàn hơn mount file trong mọi trường hợp. Đánh giá quyền truy cập, lifecycle và hỗ trợ rotation theo threat model.

### 23.4. Runtime least privilege không sửa dữ liệu đã bake

`runAsNonRoot`, user namespaces, seccomp, AppArmor/SELinux, drop capabilities và read-only rootfs giảm tác động runtime, **không làm token trong image layer biến mất** đối với người được phép tải image. Cần cả **image security** và **runtime secret management**.

## 24. Giám sát và chỉ số vận hành secret leakage

### 24.1. Các tín hiệu có thể đo

| Tín hiệu | Nguồn | Diễn giải |
|---|---|---|
| Số lần policy chặn `ARG/ENV` chứa credential | Dockerfile policy/CI | Phản ánh phòng ngừa, không thay layer scan |
| Tỷ lệ images được layer-aware secret scan | CI/registry scanning | Độ phủ phát hiện ở artifact |
| Image digests chưa có scan hợp lệ | Registry inventory | Rủi ro chưa được kiểm tra |
| Lần quay vòng token sau phát hiện | Secret manager/incident logs | Tốc độ thu hồi quyền |
| Số digest bị quarantine còn đang chạy | Registry + cluster imageIDs | Rủi ro deploy còn tồn tại |
| Remote cache/CI artifact retention | Builder/CI metadata | Phạm vi bản sao cần quản trị |
| Registry pull anomalies | Registry audit logs | Tín hiệu truy cập bất thường, không tự chứng minh exfiltration |
| Workload đọc/gửi dữ liệu bất thường | Runtime/eBPF/network telemetry theo policy | Hỗ trợ điều tra secret bị lạm dụng |

### 24.2. Không đặt mục tiêu “0 findings” bằng cách tắt scanner

Một dashboard có thể đẹp vì:

- Scanner chỉ quét merged filesystem.
- Không scan builder image/caches.
- Các platform khác không được quét.
- Scanner database/rules bị cũ.
- Findings được suppress vô thời hạn.

Metrics cần ghi **phạm vi và độ mới của bằng chứng**. Không đo số image “đã scan” nếu không biết scan tương ứng với đúng digest đang chạy.

### 24.3. Quy trình kiểm tra định kỳ

1. Review build targets, ignore rules và secret delivery.
2. Rà soát quyền của CI/registry identity.
3. Kiểm tra remote cache, artifacts và retention.
4. Quét lại những digests còn được dùng khi rule/database cập nhật.
5. Xác minh ngoại lệ có owner, expiry và lý do hợp lệ.
6. Luyện tập revoke/quarantine/rollout bằng dữ liệu giả theo runbook.

## 25. Các ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
|---|---|
| “Xóa file ở Dockerfile cuối thì image sạch.” | Layer cũ có thể còn bytes; whiteout chỉ ẩn path ở rootfs cuối. |
| “Có `.dockerignore` là bí mật không thể lộ.” | Ignore chỉ ảnh hưởng context phù hợp, không bảo vệ metadata, RUN, remote fetch, cache cũ. |
| “`ARG` là biến tạm nên lưu token được.” | ARG không phải secret channel; có thể xuất hiện qua nhiều loại metadata/log tùy cách dùng. |
| “`ENV` chỉ tồn tại khi container chạy.” | ENV còn ở image config và có thể đọc mà không chạy container. |
| “Dùng multi-stage thì builder có thể chứa secret tùy ý.” | Builder cache/log/output vẫn có thể giữ hoặc phát tán bí mật. |
| “BuildKit secret mount chặn được script ác ý.” | Script có quyền đọc mount vẫn có thể copy/log/gửi secret. |
| “Không thấy secret trong `docker history` là an toàn.” | Bí mật có thể nằm trong layer, binary, cache hoặc config. |
| “Image được ký thì không chứa secret.” | Signature không phải kiểm tra nội dung secret. |
| “Image SBOM sạch nghĩa secret scan pass.” | SBOM khác mục đích, không liệt kê mọi credential. |
| “Rootless/người dùng non-root không thể tải layer.” | Người có quyền pull có thể phân tích artifact độc lập runtime privileges. |
| “Registry private nên token trong image vô hại.” | Nhiều principal vẫn có quyền pull/mirror/backup; token phải được quản trị riêng. |
| “Xóa tag đã thu hồi mọi bản copy.” | Digest, blobs, mirrors, caches, exported tar và host nodes có lifecycle khác. |
| “Token hết hạn rồi không cần điều tra.” | Cần xác minh hiệu lực trong exposure window và tác động có thể đã xảy ra. |
| “CI secret masking làm mọi log an toàn.” | Encodings/format/lệnh khác có thể làm masking thất bại. |
| “Runtime Kubernetes Secret chắc chắn được mã hóa vì trường `data` là Base64.” | Base64 không phải mã hóa; cần encryption at rest/RBAC và workload controls. |

## 26. Tình huống và câu hỏi ôn tập

### Tình huống 1 — COPY rồi RM

Dockerfile `COPY key.pem /root/key.pem` ở layer trước rồi `RUN rm /root/key.pem` ở layer sau. Container không còn file.

**Trả lời:** Không chấp nhận là đã thu hồi. Secret có thể ở blob của layer cũ; cần xác định key thật hay dữ liệu giả, đánh giá exposure, rotate/revoke và rebuild từ đầu vào sạch.

### Tình huống 2 — Mật khẩu trong ENV

Một service Dockerfile khai báo `ENV DB_PASSWORD=...`, không có file secret.

**Trả lời:** Giá trị có thể nằm trong image config và truy xuất qua inspect, không cần chạy container. Chuyển sang cấp secret runtime và xử lý credential cũ nếu đã phát hành.

### Tình huống 3 — ARG trong CI

CI che giá trị `--build-arg PACKAGE_TOKEN=...` trong logs, team nghĩ an toàn.

**Trả lời:** Không đủ; ARG không phải secret manager. Kiểm tra cách sử dụng, metadata/history/cache/provenance và dùng BuildKit secret mount hoặc identity phù hợp.

### Tình huống 4 — Secret mount đúng nhưng script sai

Build dùng `RUN --mount=type=secret`, nhưng script `cp` secret sang `/out/app/config` để debug.

**Trả lời:** Output có thể chứa secret và được copy sang final image. Phải sửa script, quét output/layers, rotate nếu có phơi lộ.

### Tình huống 5 — Chỉ scan final rootfs

Scanner báo không có secret. Người kiểm tra phát hiện Dockerfile từng copy rồi xóa file token.

**Trả lời:** Kiểm tra scanner có phân tích historical layers/whiteouts hay không; scan lại cả các blob liên quan và xem history/config.

### Tình huống 6 — Registry private

Một image chứa token được push tới registry chỉ nội bộ. DevOps cho rằng không ảnh hưởng.

**Trả lời:** Phải đánh giá principal được pull, CI, cluster nodes, mirrors/backups và revoke token theo rủi ro. Private không đồng nghĩa không ai có thể đọc.

### Tình huống 7 — Xóa tag bị ảnh hưởng

Sau khi delete tag, nhóm nói incident đã đóng.

**Trả lời:** Cần xác minh digest/manifests còn refs không, GC, mirrors, caches, hosts và credential rotation; xóa tag không xóa được mọi bản sao.

### Tình huống 8 — Builder cache có layer cũ

Image mới đã sạch, nhưng remote cache vẫn được chia sẻ cho nhiều team.

**Trả lời:** Có thể vẫn có intermediate layer chứa secret. Cần inventory/export scope, IAM, cleanup có kiểm soát, không prune host bừa.

### Tình huống 9 — Kubernetes Pod non-root

Pod có `runAsNonRoot: true`, `readOnlyRootFilesystem: true` và seccomp, nhưng image layer chứa cloud key.

**Trả lời:** Những kiểm soát runtime không xóa key khỏi artifact. Phải sửa build, rotate key và xử lý image cũ.

### Tình huống 10 — Token short-lived hết hạn

Image cũ có token hết hạn từ hôm trước.

**Trả lời:** Xác minh thời hạn và xem logs trong khoảng token còn hiệu lực, thu hồi nếu chưa; đánh giá liệu có dữ liệu được truy cập hoặc quyền khác liên quan.

### Tình huống 11 — Image multi-platform

Scanner chỉ kiểm tra bản `linux/amd64`, deployment có `linux/arm64`.

**Trả lời:** Chưa có bằng chứng cho `arm64`; cần kiểm tra index, child manifests và scan các platforms được phát hành.

### Tình huống 12 — Provenance có build parameters

Một attestation public chứa URL nội bộ và thông tin build riêng.

**Trả lời:** Review cấu hình provenance và phạm vi công bố, phân loại dữ liệu, hạn quyền đọc và tránh đưa secret qua build parameters.

### Câu hỏi tổng hợp

1. Một người có quyền pull image cần quyền root host mới đọc được layers không? **Không nhất thiết**; họ có thể dùng công cụ phân tích artifact đã tải.
2. Có thể suy số filesystem layers từ số dòng `docker history` không? **Không**; metadata steps có thể không tạo diff layer.
3. `.dockerignore` có dọn cache của lần build trước không? **Không**.
4. Secret mount có thể thay runtime secret delivery không? **Không**; đó là hai pha và trust boundaries khác nhau.
5. Vì sao phải ghi digest thay vì chỉ tag trong incident? **Tag có thể thay đổi**, còn digest xác định artifact được phân tích.
6. Vì sao ưu tiên rotate trước GC? **Vì bản copy đã bị tải không thể luôn thu hồi**, nhưng vô hiệu hóa quyền có thể giảm thiệt hại.

## 27. Checklist DevSecOps: ngăn credential đi vào image

### Trước build

- [ ] Source và lịch sử Git được quét theo chính sách; không commit token/private key.
- [ ] Context root được xác định; `.dockerignore` loại credential, dump, cache và file không cần.
- [ ] Tất cả Dockerfile-specific/named/remote contexts được review.
- [ ] `COPY` chọn lọc, tránh `COPY . .` không có kiểm chứng.
- [ ] Không hardcode secret trong `RUN`, URL, `ARG`, `ENV`, `LABEL`, `CMD`/`HEALTHCHECK`.
- [ ] CI credential có scope tối thiểu, duration ngắn, owner rõ.

### Trong build

- [ ] Secret được cấp qua build secret/SSH mount hoặc cơ chế được duyệt.
- [ ] Không echo/copy/gửi secret vào files, binaries, layers, logs hoặc network ngoài mục đích.
- [ ] Builder có identity, access, egress và cache policy phù hợp.
- [ ] Package managers không persist auth config hoặc verbose log nhạy cảm.
- [ ] Multi-stage chỉ copy output đã kiểm tra vào final image.
- [ ] Không export intermediate cache chứa dữ liệu không nên chia sẻ.

### Trước publish

- [ ] Quét final rootfs **và** historical layers theo khả năng/nhu cầu.
- [ ] Review image config/history/labels/entrypoints; không công khai raw secret output.
- [ ] Kiểm tra mọi platform manifests phát hành.
- [ ] SBOM/provenance/signature verification gắn đúng output digest.
- [ ] Gate chặn findings mức rủi ro không chấp nhận được.
- [ ] Registry pull/push có IAM hẹp và audit.

### Runtime

- [ ] Image không chứa credential riêng của dev/staging/production.
- [ ] Secret runtime được cấp theo workload identity/secret manager.
- [ ] Kubernetes Secrets có RBAC, encryption policy và vòng đời được quản lý.
- [ ] Pod/container không mount secrets hoặc socket không cần thiết.
- [ ] Non-root, capabilities/LSM/seccomp và read-only rootfs được áp phù hợp.
- [ ] Application không ghi lại secret ra logs, dumps, cache hoặc volume ngoài ý muốn.

### Ứng phó

- [ ] Có owner/risk classification cho từng secret.
- [ ] Có thủ tục rotate/revoke khẩn cấp, không chờ image cleanup.
- [ ] Có khả năng xác định image digest/tags/platforms/CI runs và deployments bị ảnh hưởng.
- [ ] Có policy quarantine digest và build/promotion pipeline sạch.
- [ ] Có inventory registry mirrors, caches, backups, developer endpoints.
- [ ] Lưu bằng chứng đã redacted và ghi rõ khoảng trống chưa xác minh được.
- [ ] Tổ chức test bằng **marker giả**, không dùng credential thật làm fixture.

## 28. Tài liệu tham khảo

Đối chiếu các tài liệu chính thức với Docker, BuildKit, registry và Kubernetes versions được triển khai:

1. [OCI Image Specification](https://github.com/opencontainers/image-spec) — manifests, image config, layers, whiteouts, digest và image indexes.
2. [Docker — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — `FROM`, `COPY`, `ARG`, `ENV`, `RUN` và build mounts.
3. [Docker — Build secrets](https://docs.docker.com/build/building/secrets/) — BuildKit secret mounts và SSH mounts.
4. [Docker — Build context](https://docs.docker.com/build/concepts/context/) — `.dockerignore` và nguồn input của builder.
5. [Docker — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/) — tách builder/final image.
6. [Docker — Build cache backends](https://docs.docker.com/build/cache/backends/) — cache local/remote và phạm vi export.
7. [Docker — Image history](https://docs.docker.com/reference/cli/docker/image/history/) — xem các bước trong image history.
8. [Docker — Image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — metadata và cấu hình image.
9. [Docker — Build attestations](https://docs.docker.com/build/metadata/attestations/) — SBOM và provenance metadata.
10. [Docker — Build best practices](https://docs.docker.com/build/building/best-practices/) — thiết kế image, cập nhật và giới hạn dữ liệu.
11. [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/) — cấp secrets runtime và các hạn chế.
12. [Kubernetes — Good practices for Kubernetes Secrets](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) — RBAC, encryption, quyền truy cập và vòng đời.
13. [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references/digests/pull policy.
14. [OWASP — Docker Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html) — các kiểm soát image và runtime.
15. [OpenSSF SLSA](https://slsa.dev/) — provenance và integrity trong chuỗi cung ứng.

## 29. Tổng kết: tránh để secret mang vòng đời của image

Rò rỉ bí mật qua image thường bắt nguồn từ một sai lầm thiết kế: **dùng artifact có thể phân phối rộng để chứa dữ liệu xác thực vốn phải được cấp có kiểm soát trong thời gian ngắn**. Một file bị xóa khỏi merged rootfs không có nghĩa bytes của nó đã bị xóa khỏi layer cũ; `ENV`, `LABEL` và history có thể giữ dữ liệu mà không cần có file; builder cache, CI logs, provenance và registry mirrors còn tạo các bản sao ngoài image đang chạy.

Năm điều phải nhớ:

1. **Không đưa credential thật vào Dockerfile, image metadata hoặc filesystem layers.** Dùng `.dockerignore`, selective `COPY` và secret scanning từ nguồn.
2. **Dùng secret mount/identity được giới hạn cho build.** Không dùng `ARG`/`ENV` làm kênh truyền secret; build script không được copy/log/exfiltrate dữ liệu.
3. **Quét đúng bề mặt.** Kiểm tra config/history, final filesystem, các historical layers, caches và platforms theo rủi ro; SBOM/CVE scan không thay thế secret scan.
4. **Cấp secret runtime theo workload identity.** Kubernetes Secret/secret manager/CSI phải có RBAC, permission, rotation và monitoring, không bake credential môi trường vào image.
5. **Nếu đã lộ, vô hiệu hóa quyền rồi xử lý bản sao.** Rotate/revoke, quarantine digest, rebuild sạch, rollout mới và kiểm kê registry, mirror, cache, backup; không hứa xóa sạch mọi bản copy.

Trong **DEVSECOPS_CONTAINER_SECURITY**, một image chỉ thực sự đáp ứng yêu cầu quản lý bí mật khi đội ngũ có thể giải thích **secret đến từ đâu, được cấp cho bước nào, không lưu lại ở artifact nào, ai có quyền đọc các artifact đó và sẽ thu hồi quyền thế nào nếu kiểm soát bị thất bại**.

