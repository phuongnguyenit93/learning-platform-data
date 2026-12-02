# Gắn metadata phiên bản và nhận diện image bằng digest

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt **Docker image repository**, **tag**, **image ID/config digest**, **image manifest digest**, **OCI image index digest**, **layer digest** và **Git commit SHA** mà không dùng các thuật ngữ này thay cho nhau.
- Hiểu vì sao `myapp:1.4.0` giúp con người chọn phiên bản nhưng **không đủ để khóa nội dung immutable** của image.
- Gắn các metadata theo quy ước OCI: `org.opencontainers.image.version`, `revision`, `source`, `created`, `title`, `description`, `licenses` và các trường thích hợp.
- Phân biệt **Docker image labels** trong config với **OCI annotations** trên image manifest/index/descriptor; biết cách inspect từng loại đúng chỗ.
- Sử dụng `docker buildx build --label`/`--annotation`, Dockerfile `LABEL`, `--metadata-file`, `docker image inspect` và `docker buildx imagetools inspect`.
- Thiết kế pipeline CI/CD lấy version và full commit SHA từ nguồn tin cậy, kiểm tra release tag/commit, build/test/push image và **ghi lại digest thực** sau khi publish.
- Gắn mối liên hệ **source commit → build invocation → registry artifact digest → environment/deployment** để audit, truy vết sự cố và rollback.
- Nhận diện cách multi-platform image tạo **index digest** và các **platform manifest digests** khác nhau, tránh lấy image ID local làm reference production.
- Triển khai bằng `repository@sha256:...` khi muốn khóa artifact và giải thích điều kiện chọn platform; đồng thời giữ tag để phục vụ truy xuất phiên bản.
- Hiểu rằng labels, annotations và digest **không tự chứng minh nguồn gốc đáng tin hay không có lỗ hổng**; cần thêm provenance, signature, SBOM, policy và việc xác minh.
- Hoàn thành lab Alpine chạy local không cần registry, lab publish tùy chọn vào registry thử nghiệm được cấp phép, rồi đọc chứng cứ theo cách không làm lộ token.
- Nhận diện lỗi phổ biến: tag bị ghi đè, digest khác giữa CI và runtime, metadata thiếu ở multi-platform index, registry rewrite, cache drift và deploy không dùng đúng artifact.

## 1. Vấn đề thực tế: tag giống nhau nhưng image không giống nhau

Giả sử pipeline chạy:

~~~text
Commit A -> image registry.example.org/team/api:release
Commit B -> image registry.example.org/team/api:release
~~~

Tag `release` chỉ là một **tên tham chiếu** trong repository. Registry có thể cập nhật tag đó để trỏ sang manifest hoặc index khác. Một container được tạo từ bản ở commit A vẫn có thể đang chạy trong production, trong khi CI vừa trỏ tag sang commit B.

Nếu dashboard chỉ ghi `image=api:release`, sẽ không đủ dữ liệu để trả lời:

- Production hiện đang chạy **bản nội dung nào**?
- Image có thực sự được build từ Git commit B không?
- Một CVE trong image A ảnh hưởng những deployment nào?
- Nên rollback về artifact nào?
- Phiên bản ARM64 và AMD64 có cùng một index hay không?

**Mẫu vận hành tốt:** Một release có **tag dễ đọc**, **metadata có cấu trúc**, và **digest thực của artifact đã publish**. Các mục đích khác nhau cần định danh khác nhau.

## 2. Bản đồ định danh từ source tới runtime

~~~mermaid
flowchart LR
    GIT["Git commit SHA<br/>source revision"] --> BUILD["CI build invocation<br/>Dockerfile + BuildKit"]
    BASE["Base image + deps"] --> BUILD
    BUILD --> CONF["Image config digest<br/>image ID + labels"]
    BUILD --> MANI["OCI image manifest<br/>digest cho platform"]
    CONF --> MANI
    MANI --> INDEX["OCI image index digest<br/>nếu multi-platform/attestations"]
    INDEX --> TAG["Repository:tag<br/>mutable reference"]
    MANI --> REG["Registry artifact by digest"]
    INDEX --> REG
    TAG --> REG
    REG --> DEPLOY["Deployment service/container"]
    DEPLOY --> RECORD["Release record<br/>digest + platform + revision"]
    GIT --> RECORD
~~~

Sơ đồ diễn giải quan hệ logic. Trong OCI, **manifest tham chiếu config và layers**, còn **index tham chiếu các manifests/descriptors**; tag ở registry trỏ tới một manifest hoặc index. Không phải mọi image đều có index; điều đó phụ thuộc số platform, attestations và cách exporter tạo artifact.

## 3. Sáu loại identity thường bị gọi chung là “digest”

| Loại | Ví dụ/hình thức | Nó định danh điều gì? |
| --- | --- | --- |
| **Git commit SHA** | `a1b2...`, full SHA từ VCS. | Một commit object; không tự định danh binary image. |
| **Tag** | `registry.example.org/team/api:1.4.0`. | Tên tra cứu trong registry; có thể bị trỏ lại. |
| **Image ID / config digest** | `sha256:...` từ `docker image inspect .Id`. | JSON image configuration object (platform-specific). |
| **Manifest digest** | `sha256:...` của OCI/Docker image manifest. | Manifest mô tả config descriptor và layer descriptors cho một image. |
| **Image index/manifest-list digest** | `sha256:...` của OCI image index. | Index trỏ tới manifests của các platform/attestations khác. |
| **Layer digest** | `sha256:...` của layer blob. | Một blob/layer nén mà manifest tham chiếu; không định danh toàn image. |

**Những giá trị này có thể cùng dùng `sha256:` nhưng KHÔNG thể dùng thay nhau.** Thuật toán hash giống nhau không làm đối tượng được hash trở thành một.

### Reference theo digest

~~~text
registry.example.org/team/api@sha256:ACTUAL_MANIFEST_OR_INDEX_DIGEST
~~~

`ACTUAL_MANIFEST_OR_INDEX_DIGEST` là placeholder để giải thích cú pháp, không phải hash hợp lệ. Digest phải lấy từ artifact trong registry hoặc metadata được Buildx/exporter trả về và xác minh lại.

## 4. Tag: nhãn để con người chọn release

Bạn thường gặp:

~~~text
team/api:1.4.0
team/api:1.4
team/api:main
team/api:sha-6f8a123
team/api:latest
~~~

| Kiểu tag | Lợi ích | Điểm dễ nhầm |
| --- | --- | --- |
| Semantic version (`1.4.0`) | Dễ ghi release notes và so sánh nghiệp vụ. | Registry vẫn có thể cho ghi đè tag, nếu policy không khóa. |
| Branch (`main`) | Dễ theo dõi bản build từ branch. | Thường đổi sau mỗi push. |
| Commit-derived (`sha-...`) | Dễ tương quan với source. | Short SHA có khả năng va chạm, và tag vẫn có thể bị ghi đè. |
| Moving alias (`stable`/`latest`) | Tiện cho thử nghiệm/cập nhật tự động. | Không đảm bảo chứa “mới nhất” hay “an toàn nhất” theo business policy. |
| Deployment environment (`prod`) | Dễ nhìn trạng thái mong muốn. | Chỉ là tên trỏ tới artifact, không phải lịch sử deployment. |

### Đừng đồng nhất tag với bản build

~~~bash
# Chỉ xem metadata local, không có nghĩa hỏi registry live.
docker image ls
docker image inspect --format '{{json .RepoTags}}' IMAGE_NAME
~~~

Một image ID có thể có nhiều tag. Ngược lại, tag có thể trỏ sang image/digest khác sau một lần publish. **Deploy bằng tag đơn lẻ là chấp nhận reference mutable**, trừ khi registry policy thực sự khóa/giữ được tính bất biến.

## 5. Một image có nhiều tags cùng lúc

Một artifact có thể được publish với:

~~~text
registry.example.org/team/api:1.4.0
registry.example.org/team/api:sha-a1b2c3d
registry.example.org/team/api:stable
~~~

Nếu các tag cùng resolve về **cùng digest ở cùng registry/repository**, chúng là các tên khác nhau của cùng top-level artifact tại thời điểm kiểm tra.

Điều cần xác minh:

1. Mỗi tag resolve về digest nào **sau push**?
2. Các tags có cùng platform/index layout không?
3. Pipeline có quyền overwrite tag không?
4. Registry có chính sách immutable tags cho SemVer release không?
5. Khi chạy rollback, record có lưu digest bất biến không?

**Không sinh digest từ tên tag bằng phép hash chuỗi tag.** Digest là hash của **nội dung OCI object** (manifest hoặc index), không phải hash của repository name hay Git SHA.

## 6. Digest: content addressing thay vì tên gợi nhớ

Trong OCI/distribution, digest là một *content address* cho một đối tượng có nội dung xác định. Ví dụ:

~~~text
repository:tag   -> registry resolve -> manifest/index digest
repository@digest -> registry lấy object có digest đó
~~~

Nếu registry trả object sai nội dung so với digest được yêu cầu, client phù hợp có thể phát hiện mismatch bằng digest verification.

### Digest bảo đảm gì và không bảo đảm gì?

| Điều có thể khẳng định | Điều KHÔNG thể suy ra |
| --- | --- |
| Artifact đã trả về có hash theo nội dung khớp digest được yêu cầu, nếu client xác minh đúng. | Artifact do tác giả đáng tin cậy build. |
| Tag hiện tại trỏ tới digest được tra tại thời điểm kiểm tra. | Tag sẽ giữ nguyên mãi. |
| Một manifest/index cụ thể không bị tráo mà vẫn giữ nguyên digest SHA-256, ngoài các giả định mật mã. | Artifact không có CVE, malware hoặc secrets. |
| Nếu pin digest thì yêu cầu đúng top-level object thay vì chỉ tag mutable. | Runtime platform, cấu hình ngoài image và dữ liệu môi trường đều cố định. |

**Digest = content identity, không tự là trust identity.** Nguồn gốc build cần provenance/signature và chính sách verifier riêng.

## 7. Image manifest, image config và layers liên hệ ra sao?

Một **single-platform OCI image manifest** được đơn giản hóa:

~~~json
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:CONFIG_DIGEST",
    "size": 1000
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:LAYER_DIGEST",
      "size": 2000
    }
  ]
}
~~~

**JSON chỉ minh họa cấu trúc**, các placeholder không hợp lệ để dùng làm artifact thực. Image config JSON chứa metadata runtime như `Env`, `Cmd`, `Entrypoint`, `Labels`, `User`, rootfs diff IDs và history. Manifest chứa descriptors của config và layer blobs.

Khi labels ở image config thay đổi, **config digest đổi**; vì manifest tham chiếu config digest mới nên **manifest digest cũng đổi**, ngay cả khi source code file chưa thay.

## 8. Multi-platform: image index digest và platform manifest digests

Một image có thể phát hành:

~~~text
repository:1.4.0
   |
   v
OCI image index digest: sha256:<INDEX>
   |-- linux/amd64 manifest digest sha256:<AMD64>
   |-- linux/arm64 manifest digest sha256:<ARM64>
   +-- descriptors/attestations theo exporter
~~~

Index là một top-level artifact trỏ tới những manifests phù hợp với platform. Khi deploy `repository@<INDEX-DIGEST>`, runtime có thể chọn platform manifest theo OS/architecture của node.

**Hai nguyên tắc:**

1. Cùng **index digest** không có nghĩa mọi node chạy cùng bytes của platform layer; ARM64 và AMD64 có thể có code/libraries khác nhau.
2. Muốn đối chiếu binary chính xác, lưu thêm **platform** và **manifest digest** được chọn cho workload/node.

### Lệnh xem index tại registry

~~~bash
docker buildx imagetools inspect registry.example.org/team/api:1.4.0
docker buildx imagetools inspect --raw registry.example.org/team/api:1.4.0
~~~

Phải thay hostname/repository bằng artifact bạn được phép đọc. `--raw` trả manifest hoặc index JSON gốc; nếu có image index, xem `manifests[].platform` và `manifests[].digest`. Với single-platform manifest, file JSON có `config` và `layers` thay vì `manifests`.

## 9. `docker image inspect .Id` không phải registry manifest digest

Trên image được build hoặc pull về local:

~~~bash
docker image inspect --format '{{.Id}}' IMAGE_NAME
docker image inspect --format '{{json .RepoDigests}}' IMAGE_NAME
~~~

| Field | Dùng để làm gì? | Cảnh báo |
| --- | --- | --- |
| `.Id` | Local image ID/config digest. | Không dùng thay cho registry manifest/index digest. |
| `.RepoTags` | Những tên tag gắn với image local. | Không chứng minh registry tag hiện tại còn trỏ cùng object. |
| `.RepoDigests` | Repository@digest references local Engine biết, thường từ pull/push. | Có thể rỗng/stale, không luôn đại diện top-level registry mới nhất. |

Một image chỉ build bằng `docker build -t ... .` và chưa publish thường có `.Id` nhưng có thể chưa có `.RepoDigests`. Không lấy `.Id` rồi tạo một reference `registry/repo@<Id>` và mong registry hiểu đó là manifest.

**Khi cần release digest**, lấy từ kết quả build/push có hỗ trợ hoặc registry **sau khi push**, rồi ghi kèm repository/platform/timestamp.

## 10. OCI metadata: vì sao cần thêm version và revision?

Digest trả lời **artifact nào**, nhưng không tự trả lời **được build từ commit nào**, **release version nào**, **source ở đâu**.

Image có thể mang metadata:

~~~text
org.opencontainers.image.title        = payment-api
org.opencontainers.image.version      = 1.4.0
org.opencontainers.image.revision     = <full-git-sha>
org.opencontainers.image.source       = https://git.example.org/team/payment-api
org.opencontainers.image.created      = 2026-11-30T02:30:00Z
org.opencontainers.image.description  = Internal payment API
org.opencontainers.image.licenses     = Apache-2.0
~~~

`licenses` ở đây chỉ là **ví dụ minh họa**, không phải xác nhận license của ứng dụng thật. Các khóa `org.opencontainers.image.*` là quy ước **OCI Image Specification**, dùng được làm annotations và thường được dùng như labels ở image config.

**Không chứa secret**, personal access token, private registry password, private SSH key, access key hoặc URL nhúng credential trong metadata: người có quyền pull/inspect image có thể đọc.

## 11. Các khóa OCI thường dùng và câu hỏi chúng trả lời

| Key | Nội dung | Cách dùng trong CI |
| --- | --- | --- |
| `org.opencontainers.image.title` | Tên ngắn của phần mềm/image. | Product/service identifier. |
| `org.opencontainers.image.description` | Mô tả image. | Dễ chọn đúng artifact. |
| `org.opencontainers.image.version` | Phiên bản phần mềm được đóng gói. | SemVer hoặc release ID, không phải digest. |
| `org.opencontainers.image.revision` | VCS revision identifier. | Full commit SHA của source đang build. |
| `org.opencontainers.image.source` | URL source code của build. | HTTPS Git URL không kèm credentials. |
| `org.opencontainers.image.created` | Thời điểm image được tạo, RFC 3339. | Build timestamp khi thực sự ghi metadata. |
| `org.opencontainers.image.url` | Thông tin sản phẩm. | Landing page/release page. |
| `org.opencontainers.image.documentation` | Tài liệu sử dụng. | Documentation URL đã được quản lý. |
| `org.opencontainers.image.vendor` | Đơn vị phát hành. | Tên nhóm/tổ chức, không phải token. |
| `org.opencontainers.image.licenses` | License expression theo SPDX. | Chỉ công bố khi được xác minh. |

**Version và revision giải hai bài toán khác nhau:** `version=1.4.0` phục vụ release semantics; `revision=40-hex-commit` phục vụ trace source. Một commit có thể tạo nhiều images (platform, build args, target, base, rebuild), nên **revision không phải image digest**.

Nguồn chuẩn: [OCI Image Spec — Annotations](https://specs.opencontainers.org/image-spec/annotations/).

## 12. OCI labels và annotations: giống nội dung, khác nơi gắn

Hai cơ chế thường bị gọi chung là metadata:

| Cơ chế | Nằm ở đâu? | Cách xem |
| --- | --- | --- |
| **Image config labels** | Map `config.Labels` bên trong image configuration; tham gia config digest. | `docker image inspect --format '{{json .Config.Labels}}' IMAGE`. |
| **OCI manifest annotations** | Trường `annotations` của manifest. | `docker buildx imagetools inspect --raw IMAGE`. |
| **OCI image index annotations** | Trường `annotations` ở root index. | `docker buildx imagetools inspect --raw IMAGE`. |
| **Descriptor annotations** | Trường `annotations` trên từng descriptor của index. | Đọc `manifests[]` trong raw index. |
| **Build provenance/SBOM attestations** | Đối tượng bằng chứng liên kết artifact, thường qua OCI index/referrers. | Công cụ attestations/verifier; không nhầm với labels. |

**Quan trọng:** Chạy `docker image inspect .Config.Labels` sẽ **không tự hiển thị annotations trên index**. Ngược lại, đọc index annotations không thay thế việc inspect labels bên trong từng platform image config.

### Một cùng tên khóa có thể tồn tại ở hai cấp

~~~text
Image config label:
  org.opencontainers.image.revision=a1b2...

OCI index annotation:
  org.opencontainers.image.revision=a1b2...
~~~

Chúng có thể chứa cùng giá trị, nhưng là **hai trường khác nhau** trong hai OCI objects. Pipeline nên kiểm chứng nhất quán khi tổ chức yêu cầu cả hai.

## 13. Thêm labels bằng Dockerfile `LABEL`

Dockerfile có thể khai báo metadata tĩnh:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

LABEL org.opencontainers.image.title="ci007-demo" \
      org.opencontainers.image.description="Demo metadata and digest" \
      org.opencontainers.image.vendor="Example Organization"

CMD ["sh", "-c", "echo ci007-demo"]
~~~

Metadata tĩnh tốt cho title/description/vendor khi chúng không thay theo mỗi commit. Với `revision` và `version`, đừng hardcode một Git SHA giả vào Dockerfile dùng chung nhiều releases.

### Metadata động qua `ARG`

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION
ARG VCS_REF
ARG BUILD_DATE
ARG SOURCE_URL

LABEL org.opencontainers.image.title="ci007-demo" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.created="$BUILD_DATE" \
      org.opencontainers.image.source="$SOURCE_URL"

CMD ["sh", "-c", "echo ci007-demo"]
~~~

Dockerfile frontend hỗ trợ **nội suy ARG trong LABEL** theo Dockerfile semantics. Tuy nhiên:

- CI phải **truyền các giá trị thật**; thiếu `ARG` có thể tạo label rỗng, dẫn tới sai inventory.
- `VCS_REF` lấy từ commit của source thực đang build, không đoán từ branch name.
- `BUILD_DATE` phải là timestamp hợp lệ RFC 3339.
- Tránh dùng `ARG` để truyền credentials; ARG/ENV có thể lộ trong image history/build metadata.

### Hai cách thêm labels

Bạn có thể đặt `LABEL` trong Dockerfile hoặc truyền `--label key=value` từ build CLI. Nguồn ưu tiên/override phải rõ trong pipeline; inspect image config cuối cùng thay vì suy từ Dockerfile.

## 14. Buildx `--label`: gắn metadata ngay trong CI

Ví dụ CLI **sử dụng giá trị giả ở cấp lab**, không phải deploy production:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --label org.opencontainers.image.version=0.1.0 \
  --label org.opencontainers.image.revision=local-demo \
  --label org.opencontainers.image.source=https://example.org/demo \
  --tag ci007-demo:0.1.0 \
  --load .
~~~

`--load` thường nạp single-platform build result vào local Docker image store. Sau khi thành công:

~~~bash
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
~~~

Trong production, `revision=local-demo` **không đạt tiêu chuẩn traceability**. Lab dùng giá trị này có chủ ý để không giả một Git SHA thật; pipeline phải thay bằng full commit ID xác thực.

## 15. Buildx `--annotation`: gắn metadata vào manifest/index

Khi build và **push** vào registry được cấp phép:

~~~bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag REGISTRY_HOST/team/api:1.4.0 \
  --label org.opencontainers.image.version=1.4.0 \
  --annotation "index:org.opencontainers.image.version=1.4.0" \
  --annotation "index,manifest:org.opencontainers.image.source=https://git.example.org/team/api" \
  --push .
~~~

**Không chạy nguyên xi:** `REGISTRY_HOST` là placeholder, cần registry permission và builder hỗ trợ multi-platform.

Buildx hỗ trợ các annotation scopes:

- `manifest:` — metadata trên từng manifest.
- `index:` — metadata trên root image index.
- `manifest-descriptor:` — metadata trên descriptors trong index.
- `index-descriptor:` — descriptor liên quan index trong OCI layout.
- Có thể dùng scope kết hợp như `index,manifest:KEY=VALUE`.

Theo Docker Docs, default `--annotation key=value` áp vào **manifest**, không mặc định index. Muốn top-level index annotation phải viết `index:...` và **build output thực sự phải có index**.

**Cảnh báo tương thích:** Docker exporter/`--load` và classic image store không hỗ trợ giữ annotations như OCI registry output trong mọi trường hợp. Với annotations ở cấp index, ưu tiên **push** rồi inspect registry; cần kiểm tra phiên bản Buildx/BuildKit và media type thực.

Nguồn: [Docker Docs — Annotations](https://docs.docker.com/build/metadata/annotations/).

## 16. `created` là timestamp của image, không phải commit timestamp

OCI `org.opencontainers.image.created` theo RFC 3339, ví dụ:

~~~text
2026-11-30T02:30:00Z
~~~

Nó mô tả thời điểm tạo image, không nên nhầm với:

- Thời điểm Git commit được tác giả tạo.
- Thời điểm CI job được queue.
- Thời điểm image được push vào registry.
- Thời điểm deployment bắt đầu.

### Reproducibility versus traceability

Nếu mỗi rebuild cùng source đều đặt `created=now`, image config thay đổi → config digest và thường manifest/index digest cũng khác. Do đó hai bản build từ cùng commit **không nhất thiết có digest giống nhau**.

Với reproducible builds, một số quy trình dùng timestamp chuẩn hóa (ví dụ `SOURCE_DATE_EPOCH`) và kiểm soát các nguồn nondeterminism khác. Tuy nhiên không nên **bịa thời điểm build** để giả artifact vừa được tạo hay dùng timestamp cố định làm bằng chứng mọi rebuild đều giống nhau.

Nên lưu **thời điểm pipeline build/publish thật** trong release record và metadata như phù hợp với chính sách deterministic build.

## 17. Đặt chuẩn version/revision cho repository

Một convention đơn giản:

~~~text
Product version:     1.4.0
Git revision:        full 40-char SHA (Git SHA-1 repo) hoặc object ID theo repo
Published tags:      1.4.0, sha-<short-sha>
Image source:        HTTPS repository URL không nhúng token
Build provenance:    CI run ID, builder, invocation, materials
Registry reference:  repository@sha256:<actual digest>
~~~

Không mặc định mọi Git repository luôn dùng SHA-1 40 ký tự trong tương lai: Git hỗ trợ các object formats khác nhau. Trong CI thực tế, lấy **full commit object ID** từ GitHub/Git và xác minh tương ứng với source checked out.

### Version có thể không phải SemVer

- App nội bộ có thể dùng date-based release.
- Infrastructure tool có thể dùng build number.
- Một monorepo có thể build nhiều services từ cùng commit nhưng **product versions khác nhau**.

**Phải chọn một contract nhất quán:** version là phiên bản của **software được đóng gói**, revision là nguồn code; digest là bản build đã publish.

## 18. Chuỗi traceability tối thiểu trong CI/CD

~~~text
Git repository + commit + trusted ref
   |
   v
Build ID / job run + Dockerfile + dependency/base inputs
   |
   v
Image labels/annotations: version, revision, source
   |
   v
Registry push -> actual top-level digest (+ platform manifests)
   |
   v
Release record: tag, digest, commit, run ID, signature/provenance
   |
   v
Deployment by digest -> env, service, owner, time
~~~

Nếu một mắt xích bị đứt, việc điều tra sẽ khó hơn:

- Chỉ có Git SHA: chưa biết chính xác image build từ commit đó có artifact digest nào.
- Chỉ có tag: chưa chắc một deployment cách đây một tháng vẫn được tag đó trỏ tới.
- Chỉ có digest: có artifact identity nhưng chưa có nguồn VCS/trust.
- Chỉ có label `revision`: người tạo image có thể tự khai bất kỳ giá trị nào.

**Traceability tốt là liên kết nhiều bằng chứng, không phải thay thế mọi trường bằng một chuỗi ID.**

## 19. Tên image trong CI: repository, registry và namespace

~~~text
REGISTRY/OWNER/REPOSITORY:TAG
REGISTRY/OWNER/REPOSITORY@sha256:DIGEST
~~~

Ví dụ:

~~~text
ghcr.io/example-org/payment-api:1.4.0
ghcr.io/example-org/payment-api@sha256:<actual-digest>
~~~

Docker Hub có thể sử dụng tên rút gọn khác khi registry/namespace bị lược. Trong pipeline, **dùng reference fully qualified** để giảm ambiguity giữa Docker Hub, GHCR, registry nội bộ và registry mirror.

Không hardcode registry namespace từ input PR của người lạ. Publish pipeline phải chọn **destination đã được allowlist** và credentials có quyền tối thiểu.

## 20. `buildx --metadata-file`: lấy digest trực tiếp từ kết quả build

Docker Buildx hỗ trợ:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag ci007-demo:0.1.0 \
  --metadata-file build-metadata.json \
  --load .
~~~

File được xuất dưới dạng JSON. Một kết quả **rút gọn** có thể:

~~~json
{
  "containerimage.config.digest": "sha256:ACTUAL_CONFIG_DIGEST",
  "containerimage.digest": "sha256:ACTUAL_EXPORTED_IMAGE_DIGEST",
  "containerimage.descriptor": {
    "mediaType": "application/vnd.oci.image.manifest.v1+json",
    "digest": "sha256:ACTUAL_EXPORTED_IMAGE_DIGEST"
  }
}
~~~

Đây là cấu trúc minh họa có placeholders; **field availability và object type phụ thuộc Buildx version/exporter/output**. Docker Docs có ví dụ `containerimage.digest`, `containerimage.config.digest` và `containerimage.descriptor`. Directory chứa metadata file phải tồn tại và ghi được.

### Không dùng một field theo tên mà bỏ qua ngữ cảnh

- `containerimage.config.digest` là **config object digest**.
- `containerimage.digest` là digest Buildx báo cho **image output descriptor** tại build tương ứng.
- `containerimage.descriptor.mediaType` cho biết là **manifest** hay **index**; đọc kèm trước khi viết thành record.
- Với `--push`, xác nhận digest thực **ở registry** và lưu repository, platform, tag association.
- Với `--load`, chưa có bảo đảm image đã publish; metadata từ local build **không phải tự động là digest hiện tồn tại tại registry**.

Không lấy build log line “exporting layers” hoặc `--iidfile` làm bằng chứng registry publish thành công.

## 21. Khi đã push, nên lấy và lưu digest thế nào?

Một ví dụ CLI trên môi trường CI **đã có quyền publish registry thử nghiệm**:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --tag REGISTRY_HOST/team/api:1.4.0 \
  --metadata-file publish-metadata.json \
  --push .
~~~

Sau khi lệnh **exit 0**, đọc:

~~~bash
jq -r '."containerimage.digest"' publish-metadata.json
jq -r '."containerimage.descriptor".mediaType' publish-metadata.json
docker buildx imagetools inspect REGISTRY_HOST/team/api:1.4.0
~~~

Giá trị cần ghi trong release record là digest thực được exporter/registry xác nhận, **không phải chuỗi hash do tự sinh**. Kiểm tra đúng registry/repository/platform, đặc biệt khi CI publish cùng một artifact sang nhiều registries.

Nếu `jq` chưa được cài, dùng parser JSON tin cậy của shell/CI platform, không cắt chuỗi bằng `grep -o` một cách dễ sai.

### Tại sao đọc lại registry?

Ngoài xác minh push, nó giúp phát hiện:

- Build/push đã thành công nhưng image đẩy nhầm repository.
- Tag hiện đã bị một pipeline khác cập nhật.
- Registry có image index/multi-platform không giống kỳ vọng.
- Credential có quyền push nhưng deployment cluster không có quyền pull.

**Bằng chứng release nên chứa digest, tag, registry, CI run ID và thời điểm** cùng kết quả verification.

## 22. `docker buildx imagetools inspect`: kiểm chứng registry artifact

~~~bash
docker buildx imagetools inspect REGISTRY_HOST/team/api:1.4.0

# Raw index/manifest JSON từ registry:
docker buildx imagetools inspect --raw REGISTRY_HOST/team/api:1.4.0

# Khi đã có digest thực:
docker buildx imagetools inspect \
  REGISTRY_HOST/team/api@sha256:ACTUAL_DIGEST
~~~

### Cách diễn giải JSON

| Nếu root có | Đối tượng có thể là | Trường cần xem |
| --- | --- | --- |
| `manifests[]` | OCI image index hoặc Docker manifest list. | `mediaType`, `manifests[].digest`, `platform`, `annotations`. |
| `config` và `layers[]` | OCI/Docker image manifest. | `config.digest`, `layers[].digest`, `annotations`. |
| `annotations` ở root index | Metadata index-level. | Xác minh version/source/revision được publish ở cấp đó. |
| `annotations` trong manifest | Metadata manifest-level. | Không nhầm với label của image config. |

Không dùng `docker manifest inspect` và `docker buildx imagetools inspect` thay thế bừa trong scripts: support platform/annotations/output fields phụ thuộc CLI version. Hãy chọn một CLI và có **JSON schema checks** cho pipeline.

## 23. Xuất image có metadata qua GitHub Actions

Docker duy trì các GitHub Actions cho metadata, registry login, Buildx setup và image build/push:

- **`docker/metadata-action`:** Sinh image tags, version và OCI labels/annotations từ GitHub event/Git metadata.
- **`docker/setup-buildx-action`:** Khởi tạo Buildx builder trên runner.
- **`docker/login-action`:** Xác thực với registry để push.
- **`docker/build-push-action`:** Build và push, trả **digest** và metadata output khi thành công.

**Không cần tự viết tất cả logic tách version/short SHA** nếu CI platform đã có action đáng tin phù hợp. Nhưng vẫn phải xác định nguồn tin cậy của event và permissions trước khi publish.

### Ví dụ workflow GitHub Actions cho repository tin cậy

Giả sử image chỉ là ứng dụng demo ở một repository do tổ chức quản lý. File sau **chỉ là mẫu để điều chỉnh**, không được tự động tạo hoặc chạy trong nhiệm vụ này:

~~~yaml
name: publish-image

on:
  push:
    branches: [main]
    tags: ["v*"]

permissions:
  contents: read
  packages: write

jobs:
  publish:
    runs-on: ubuntu-latest
    steps:
      - name: Set up Buildx
        uses: docker/setup-buildx-action@v4

      - name: Derive OCI tags and labels
        id: meta
        uses: docker/metadata-action@v6
        with:
          images: ghcr.io/example-org/ci007-demo
          tags: |
            type=ref,event=branch
            type=semver,pattern={{version}}
            type=sha,format=long
          labels: |
            org.opencontainers.image.title=ci007-demo
            org.opencontainers.image.source=${{ github.server_url }}/${{ github.repository }}
            org.opencontainers.image.revision=${{ github.sha }}

      - name: Login to GHCR
        uses: docker/login-action@v4
        with:
          registry: ghcr.io
          username: ${{ github.actor }}
          password: ${{ secrets.GITHUB_TOKEN }}

      - name: Build and publish image
        id: build
        uses: docker/build-push-action@v7
        with:
          platforms: linux/amd64
          push: true
          tags: ${{ steps.meta.outputs.tags }}
          labels: ${{ steps.meta.outputs.labels }}
          provenance: mode=min
          sbom: true

      - name: Record published digest
        env:
          IMAGE_REPO: ghcr.io/example-org/ci007-demo
          IMAGE_DIGEST: ${{ steps.build.outputs.digest }}
        run: |
          case "$IMAGE_DIGEST" in
            sha256:*) printf 'Published: %s@%s\n' "$IMAGE_REPO" "$IMAGE_DIGEST" ;;
            *) echo 'Missing image digest' >&2; exit 1 ;;
          esac
~~~

### Giới hạn của workflow mẫu

1. Phải thay `example-org/ci007-demo` bằng GHCR repository thuộc quyền sở hữu và cấu hình package write permissions.
2. Workflow trên **chỉ kích hoạt khi push vào main hoặc Git tag**, không cấu hình publish trực tiếp từ pull request không tin cậy.
3. Docker Actions được ghi theo **major versions hiện được Docker Docs sử dụng khi soạn bài**; production nên pin theo **full commit SHA** của actions đã duyệt, tự kiểm tra update/security advisory.
4. **Không khai báo `context`** trong mẫu: Build Push Action mặc định dùng **Git context theo workflow event**, nên không cần `actions/checkout`. Nếu có bước thay đổi/generated files trước build mà muốn bao gồm, phải checkout và khai báo `context: .` dưới dạng **path context**; nếu chỉ thêm `context: .` mà không checkout, builder có thể không tìm thấy các file project trên runner.
5. `sbom: true` và `provenance: mode=min` là metadata/attestations bổ sung; verify storage/registry/permissions nếu policy yêu cầu.
6. Job chưa có unit/integration tests, vulnerability/license gates, signing, release approval hay deploy; **không coi mẫu là pipeline production hoàn chỉnh**.
7. Việc in digest trong log **chưa lưu một release record bền vững**. CI cần ghi digest tới artifact/deployment manifest, hệ thống release hoặc output được các jobs tiếp theo tin cậy.

Nguồn: [Docker Docs — Manage tags and labels with GitHub Actions](https://docs.docker.com/build/ci/github-actions/manage-tags-labels/).

## 24. Metadata Action có thể tạo tag nào?

Trong workflow:

~~~yaml
tags: |
  type=ref,event=branch
  type=semver,pattern={{version}}
  type=sha,format=long
~~~

Ý nghĩa:

- Push branch `main` → tag `main`.
- Push Git tag SemVer như `v1.4.0` → tag version `1.4.0`, sau khi action parse hợp lệ.
- Mọi event phù hợp → tag dạng `sha-<full-sha>`.

Các tags thực được tạo còn phụ thuộc event, filters, priority và flavor của `metadata-action`. **Không đoán version output từ tên branch** nếu pipeline đang chạy trên tag, PR hoặc detached HEAD.

### Version label tự động

Docker Metadata Action có thể sinh `org.opencontainers.image.version` cùng các metadata labels chuẩn. Với nhiều tags, action dùng thứ tự priority để xác định giá trị version đại diện; nó **không nhất thiết chọn “bản lớn nhất”** theo cách con người suy đoán.

Trên releases cần SemVer chính thức, hãy xác minh `steps.meta.outputs.version`, `tags` và `labels` trước khi push, rồi so với Git tag đã được tạo từ source tin cậy.

### Không tự gắn `latest` cho mọi event

Action có `flavor.latest` logic, có thể tự thêm `latest` cho một số semver/ref tags. Điều này có thể trái release policy nếu bạn chỉ muốn `latest` trỏ bản GA đã duyệt. Nếu không muốn alias này, khai báo `flavor: latest=false` theo action docs.

**Tag giúp chọn release, digest giúp cố định artifact.**

## 25. Metadata Action và annotations: cần chọn đúng level

Metadata Action có output `annotations` ngoài `labels`. Trong Build Push Action:

~~~yaml
- name: Derive OCI metadata
  id: meta
  uses: docker/metadata-action@v6
  with:
    images: ghcr.io/example-org/ci007-demo
  env:
    DOCKER_METADATA_ANNOTATIONS_LEVELS: manifest,index

- name: Build/push
  uses: docker/build-push-action@v7
  with:
    push: true
    tags: ${{ steps.meta.outputs.tags }}
    labels: ${{ steps.meta.outputs.labels }}
    annotations: ${{ steps.meta.outputs.annotations }}
~~~

Đây là **snippet**, không phải workflow độc lập. `DOCKER_METADATA_ANNOTATIONS_LEVELS` mặc định tập trung `manifest`; để hiển thị trên **index**, có thể chọn `manifest,index`. Build phải tạo index khi dùng index-level annotations; với registry/exporter không hỗ trợ, build hoặc push có thể lỗi.

### Tại sao một số registry UI không hiện metadata?

- UI chỉ đọc annotations ở **image index**, còn CI chỉ gắn vào manifest.
- UI chỉ hiển thị image config labels.
- Registry/Buildx trả Docker manifest list thay vì OCI image index theo cấu hình.
- Attestation tạo thêm descriptors nhưng UI không hiểu layout.
- CI bỏ qua `annotations: ...` dù metadata action đã sinh output.

**Đừng tự sửa JSON manifest ở registry theo cách thủ công để “cho hiển thị”** mà không hiểu content addressing: thay đổi metadata sẽ làm digest của object đổi.

## 26. Nguồn Git revision: đừng gắn sai commit khi CI build

Một CI event có thể có các SHA khác nhau:

~~~text
Git commit được merge vào main
Git tag object / annotated tag
Pull request head SHA
Pull request merge SHA
Submodule commits
Build context Git ref
~~~

`org.opencontainers.image.revision` cần phản ánh **source thực được BuildKit dùng**, không chỉ một env variable tình cờ có tên SHA.

### Ba nguy cơ

1. Pipeline checkout commit A nhưng `GITHUB_SHA` trỏ commit B do build context hoặc rerun behavior.
2. Một job checkout branch mới nhất sau khi pipeline kích hoạt, khác commit được duyệt.
3. Build Push Action default Git context có thể lấy source ở event ref, **không bao gồm file bị chỉnh trước build trong job**.

### Thực hành tốt

- Dùng một nguồn bất biến cho source revision và build context.
- Khi dùng Git context, ghi rõ Git ref/resolution của BuildKit/Actions.
- Khi dùng path context, checkout đúng commit ID, không checkout branch floating để build release.
- Với annotated Git tags, xác định commit target, đừng dùng tag-object hash như source commit nếu policy yêu cầu commit.
- Lưu build input provenance hoặc source checksum để đối chiếu revision label.

**Không coi label `revision` do pipeline tự ghi là bằng chứng mật mã rằng binary đúng từ commit đó.** Xác minh provenance/signature bằng trust roots và policy riêng.

## 27. Build metadata so với provenance và SBOM

| Thành phần | Câu hỏi chính | Độ tin cậy/giới hạn |
| --- | --- | --- |
| Tag/version | Release này được gọi là gì? | Human-friendly, có thể mutable. |
| OCI labels/annotations | Artifact khai báo title/source/revision gì? | Self-declared metadata, chưa được xác minh. |
| Digest | Object nội dung nào được tham chiếu? | Content integrity khi client verify, không chứng minh builder identity. |
| Provenance attestation | Builder/source/materials/invocation tạo artifact ra sao? | Cần trust/signature verification và predicate đúng. |
| SBOM attestation | Các thành phần/phụ thuộc nào được ghi nhận? | Coverage và accuracy còn phụ thuộc scanner/scope. |
| Image signature | Ai/identity nào xác nhận artifact/attestation? | Phải verify issuer, identity, trust policy và digest. |
| Deployment inventory | Artifact nào thực chạy ở môi trường nào? | Cần thu thập và đối chiếu runtime, không chỉ CI record. |

Ví dụ, một attacker có thể build một image có label `org.opencontainers.image.revision=<commit-trusted>`. Label đó trông hợp lệ nhưng **không chứng minh image được build từ commit trusted**.

### Supply-chain assurance theo nhiều lớp

**Một release có thể được chấp nhận** khi:

1. Source commit/tag đã được review/phê duyệt.
2. CI builder identity, input source và artifact digest có provenance được verify.
3. Image được quét/đánh giá theo policy, SBOM được gắn đúng digest.
4. Signature/identity verification pass theo trust rules.
5. Deploy bằng digest đã được phê duyệt, không resolve lại mutable tag vào phút cuối.
6. Runtime inventory và SLO checks xác nhận workloads đang chạy đúng release.

Không yêu cầu mọi lab chạy ký số thật; **không được khẳng định digest đơn lẻ đã cung cấp các bước xác minh khác**.

## 28. GitHub Actions permissions và bảo vệ publish job

Khi pipeline push GHCR:

~~~yaml
permissions:
  contents: read
  packages: write
~~~

Đây là grant mẫu ở mức workflow/job cho quyền đọc repository và publish package. Hạn chế:

- **Không cho untrusted PR chạy publish job với secrets có quyền write**.
- Dùng `if`/branch/tag protection, environment approvals và tách PR validation khỏi release publish.
- Đừng dùng `pull_request_target` để build code không tin cậy với token write nếu chưa có isolation.
- Hạn chế quyền token, không lưu PAT dài hạn không cần thiết.
- Tránh print/export `GITHUB_TOKEN` hoặc cloud credentials trong Docker labels, build args, annotations, metadata JSON.
- GitHub Actions reusable actions nên được pin theo full commit SHA sau review, không chỉ major tag trong production.

### CI có quyền push không có nghĩa image an toàn

Bạn cần xét cả:

- Ai có quyền sửa workflow/Dockerfile?
- Ai có quyền tag/rewrite image ở registry?
- Ai có thể điều khiển runner/builder state và Docker socket?
- Registry package visibility (private/public) và image metadata disclosure.
- Build context có chứa secrets hoặc file từ nguồn không tin cậy không?
- Digest/tag được lưu ở release record có thể bị sửa bởi cùng một attacker không?

**Security boundary quan trọng:** build untrusted code trên privileged runner có quyền Docker daemon/registry là rủi ro supply-chain, không chỉ lỗi đặt tag.

## 29. Tại sao digest của cùng source có thể khác sau rebuild?

Đừng kết luận “digest khác = code đã bị sửa” trước khi kiểm tra các nguồn biến thiên.

| Nguồn biến thiên | Ví dụ |
| --- | --- |
| Base image tag thay đổi | `FROM alpine:3.21` resolve sang patch image mới. |
| Package repository | `apk add`/`pip install` chọn artifact khác theo thời điểm/index. |
| Build args/labels | `created=now`, `revision`, flags hoặc vendor metadata đổi. |
| Dockerfile/context | File timestamp, generated files, ignored files, build environment. |
| Platform | `linux/amd64` vs `linux/arm64`. |
| Compression/media types | Manifest/layer serialization hoặc exporter settings khác. |
| SBOM/provenance attestations | Index/descriptors thay đổi dù runtime filesystem tương đương. |
| Registry copy/repackage | Một số thao tác có thể thay manifest bytes/recompression/media types. |
| Build tools | Dockerfile frontend/BuildKit version, nondeterministic compiler/linker. |

**Không giả định cùng Git SHA sẽ luôn cho cùng digest.** Cần reproducibility controls, pinned materials, deterministic build settings và đối chiếu provenance khi muốn bảo đảm bit-for-bit.

### Phân loại khi điều tra

- **Tag trỏ digest mới** → có publish/re-tag hoặc registry behavior thay đổi.
- **Config digest thay** → labels/env/cmd/history/rootfs config có khác.
- **Layer digest thay** → filesystem layers hoặc compression/serialization khác.
- **Manifest digest thay nhưng layer/config refs giống** → manifest bytes, media type/annotations khác.
- **Index digest thay nhưng child manifests giống** → thứ tự/descriptors/annotations/attestations có thể thay.

Không tự so sánh `docker image inspect .Id` với top-level registry digest để kết luận registry corruption.

## 30. Có thể tái sử dụng digest giữa registries không?

Giả sử image được push lên:

~~~text
registry-a.example.org/team/api:1.4.0
registry-b.example.org/team/api:1.4.0
~~~

Nếu **top-level OCI object bytes giống nhau**, digest có thể giống nhau, dù tên registry/repo khác. Nhưng trong thực tế, công cụ copy/push/registry có thể:

- Tạo index/manifest mới.
- Thay media type hoặc compression.
- Thêm/bớt annotations/attestations.
- Không copy toàn bộ multi-platform descriptors.

Khi đó digest có thể **khác dù ứng dụng vẫn chạy như nhau**. Phải đọc lại digest **tại từng registry** và lưu đầy đủ reference của từng destination.

### Không suy từ một push sang nhiều push

Nếu CI dùng Docker build-push-action để push cùng lúc hai registry destinations, output digest phải được đối chiếu với những repositories thực được publish. Một record được phép ghi:

~~~yaml
# Minh họa release inventory nội bộ, không phải chuẩn OCI.
release: "1.4.0"
source_revision: "FULL_GIT_COMMIT_ID"
primary_registry_ref: "registry-a.example.org/team/api@sha256:ACTUAL_DIGEST_A"
mirror_registry_ref: "registry-b.example.org/team/api@sha256:ACTUAL_DIGEST_B"
verification: pending
~~~

**Không copy `ACTUAL_DIGEST_A` sang B** chỉ vì application version giống; phải xác minh artifact B độc lập.

## 31. Digest ở CI phải đi vào deployment manifest thế nào?

Một pipeline an toàn nên truyền **reference by digest** sang bước deploy:

~~~text
CI publish:
  image=registry.example.org/team/api:1.4.0
  digest=sha256:<REGISTRY_TOP_LEVEL_DIGEST>

Release artifact:
  image_ref=registry.example.org/team/api@sha256:<REGISTRY_TOP_LEVEL_DIGEST>

Deploy:
  dùng image_ref từ release artifact đã phê duyệt
~~~

### Ví dụ Compose

~~~yaml
services:
  api:
    image: "registry.example.org/team/api@sha256:ACTUAL_DIGEST"
    ports:
      - "127.0.0.1:18007:8080"
~~~

`ACTUAL_DIGEST` là placeholder. Cần thay bằng digest thật cùng ứng dụng đã được phê duyệt; port trong ví dụ chỉ bind loopback trên host cho lab/staging, ứng dụng phải nghe cổng 8080 nếu muốn chạy.

### Ví dụ Docker CLI

~~~bash
docker pull REGISTRY_HOST/team/api@sha256:ACTUAL_DIGEST
docker run --rm REGISTRY_HOST/team/api@sha256:ACTUAL_DIGEST
~~~

Không chạy nguyên xi; image thực có thể là server lâu dài cần ports/env/secrets/resources. Với multi-platform image index, pull theo top-level digest vẫn chọn child manifest theo platform phù hợp. Muốn biết bytes thực trên node, thu thêm chosen manifest/platform identity.

## 32. GitOps và tag drift: rollout có thể đổi ngoài ý muốn

Nếu manifest GitOps chứa:

~~~yaml
services:
  api:
    image: "registry.example.org/team/api:stable"
~~~

thì commit GitOps **không thay đổi** nhưng registry tag `stable` có thể bị push lại. Một rollout/re-pull/new node có thể lấy artifact mới mà người đọc repository không nhìn thấy sự thay đổi.

### Hướng giảm drift

- Ghi image by digest vào deployment manifest được review.
- Giữ tag version song song trong release record/UI cho người vận hành.
- Nếu có admission/policy engine, xác minh image registry/repo, digest và signer identity.
- Kiểm tra desired digest so với runtime-resolved digest trên từng environment.
- Khi cần đổi release, commit một thay đổi digest có mục đích và review.
- Với rollback, dùng **digest cũ còn tồn tại** chứ không dùng tag `previous` có thể mutable.

**Git commit của manifest và image digest là hai identity khác nhau.** Cần lưu cả hai cho audit.

## 33. CI chỉ được coi là publish thành công khi kiểm chứng gì?

| Bước | Bằng chứng nên có |
| --- | --- |
| Source | Trusted ref/commit SHA và workflow run ID. |
| Build/test | Tests chạy trên source/build context đúng phiên bản. |
| Tag generation | Tags được sinh hợp lệ, không trùng/không overwrite trái policy. |
| Metadata | OCI labels chứa version/revision/source đúng nguồn. |
| Publish | Buildx/exporter exit success, registry repository đúng. |
| Digest | Trả về hash hợp lệ và xác minh top-level artifact ở registry. |
| Multi-platform | Đúng platforms/manifests/index; không thiếu architecture yêu cầu. |
| Attestations | SBOM/provenance có thể truy xuất và verify khi policy yêu cầu. |
| Identity/trust | Artifact/signature verification pass theo trust roots. |
| Handoff | Release record chứa digest và environment deployment sử dụng đúng reference. |

**Một log “Pushing layers ... done” không đủ:** job có thể thất bại sau đó khi push manifest/index hoặc attestation; phải kiểm exit code và registry state.

## 34. Release record có cấu trúc

Một bản ghi nội bộ giúp nối Git, CI, artifact, runtime:

~~~yaml
# Ví dụ schema TÙY CHỈNH cho release inventory.
service: ci007-demo
release: "1.4.0"
source:
  repository: "https://git.example.org/team/ci007-demo"
  revision: "FULL_SOURCE_COMMIT_ID"
build:
  pipeline_run_id: "RUN_ID_FROM_CI"
  builder: "buildx-builder-id"
  recorded_at: "2026-11-30T04:00:00Z"
artifact:
  registry: "registry.example.org"
  repository: "team/ci007-demo"
  published_tag: "1.4.0"
  top_level_media_type: "application/vnd.oci.image.index.v1+json"
  index_digest: "sha256:ACTUAL_INDEX_DIGEST"
  platforms:
    linux/amd64: "sha256:ACTUAL_AMD64_MANIFEST_DIGEST"
    linux/arm64: "sha256:ACTUAL_ARM64_MANIFEST_DIGEST"
  signature_verification: "pending"
deployment:
  environment: staging
  owner: "team-app"
  desired_ref: "registry.example.org/team/ci007-demo@sha256:ACTUAL_INDEX_DIGEST"
~~~

Các `ACTUAL_*` và `FULL_SOURCE_COMMIT_ID` là placeholders. Chỉ lưu bản ghi thật sau khi lấy từ CI/registry/manifest. Thời điểm trong ví dụ là minh họa, không phải timestamp của một artifact đã tồn tại.

### Vì sao record bổ sung cần thiết?

OCI labels thường không chứa business owner, deployment environment hay CI approval. Một index có thể chứa nhiều platform manifests. **Release record nối thông tin quản trị với artifact digest**, không thay thế metadata trong image.

## 35. CI script Bash lấy metadata đầu vào thế nào?

Trong Git repository clone/checkout **đúng commit**:

~~~bash
set -eu
REVISION="$(git rev-parse HEAD)"
SOURCE_URL="https://git.example.org/team/api"
APP_VERSION="1.4.0"
BUILD_DATE="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

printf 'revision=%s\nversion=%s\ncreated=%s\n' \
  "$REVISION" "$APP_VERSION" "$BUILD_DATE"
~~~

### Kiểm tra đầu vào

- `git rev-parse HEAD` chỉ đúng khi working tree/checkout là source cần build.
- Kiểm tra working tree/commit lockfile policy trước build, không build từ thư mục bị sửa không kiểm soát.
- Nếu release tag được dùng, xác minh tag object và commit target là bản được approve.
- Không lấy `APP_VERSION` từ user-controlled input rồi dùng nguyên làm tag/registry path.
- Timestamp UTC có định dạng tương đương RFC 3339, nhưng nếu đang xây deterministic build thì cần chính sách timestamp riêng.

### Lệnh build minh họa

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg "APP_VERSION=$APP_VERSION" \
  --build-arg "VCS_REF=$REVISION" \
  --build-arg "BUILD_DATE=$BUILD_DATE" \
  --build-arg "SOURCE_URL=$SOURCE_URL" \
  --label "org.opencontainers.image.revision=$REVISION" \
  --tag "ci007-demo:$APP_VERSION" \
  --load .
~~~

Đây là ví dụ local; không push registry. Dữ liệu thật phải được verify bằng `docker image inspect` sau build. Nếu Dockerfile cũng khai báo labels, build-time metadata có thể override theo Dockerfile/build CLI semantics; **đọc output cuối** để xác nhận.

## 36. Vì sao dùng full SHA cho label nhưng short SHA cho tag?

Một Git full commit ID giúp định danh revision chính xác hơn và tương thích tooling trace history. Short SHA tiện nhìn, nhưng không đủ làm khóa chính toàn đời dự án (rủi ro va chạm tăng khi số commits lớn).

Quy ước mẫu:

~~~text
OCI revision label:  full Git commit object ID
Tag tiện đọc:        sha-<short-sha> hoặc sha-<full-sha>
Image digest:        content digest thực của artifact
Release version:     SemVer được phê duyệt
~~~

Không dùng tag `sha-...` để chứng minh image đã được build từ commit đó. Bất kỳ tác nhân có quyền push vào repo image có thể tạo tag và đặt OCI revision label giả. **Digest + verified provenance/signature** giúp nâng mức tin cậy khi policy yêu cầu.

## 37. Dockerfile metadata có thể làm thay đổi cache/digest ra sao?

Với Dockerfile:

~~~dockerfile
FROM alpine:3.21

ARG VCS_REF
LABEL org.opencontainers.image.revision="$VCS_REF"

RUN echo "hello image" > /hello.txt
CMD ["cat", "/hello.txt"]
~~~

Chỉ đổi `VCS_REF` có thể khiến BuildKit metadata/config thay đổi, kéo theo digest mới; tùy Dockerfile frontend/cache key, vị trí ARG/LABEL cũng có thể ảnh hưởng cache keys của các bước tiếp theo.

### Thứ tự Dockerfile

- Đặt các bước tải/cài dependencies ổn định trước khi đưa các ARG thay đổi thường xuyên vào những stage/layers không cần thiết, nếu giữ được semantics.
- Đừng “đẩy tất cả labels xuống cuối” theo phản xạ nếu output/metadata phải gắn đúng final stage; **LABEL nên được áp lên final image**.
- Dùng multi-stage build để tách build toolchain khỏi runtime; kiểm soát metadata ở **final stage**.
- Nếu chỉ có version/revision khác mà application bytes giống, vẫn có thể tạo **image config digest mới**, đó là đặc tính content addressing, không phải bug.

**Tối ưu cache không được đánh đổi việc ghi metadata giả hoặc làm mất traceability.**

## 38. Vì sao nên lưu cả OCI labels và artifact digest?

Một trường hợp phân biệt:

~~~text
Image A:
  version=1.4.0
  revision=commit-X
  digest=sha256:A

Image B:
  version=1.4.0
  revision=commit-X
  digest=sha256:B
~~~

Hai images đều **khai báo** cùng version và source revision nhưng có artifact bytes/manifest khác. Nguyên nhân có thể do base image, toolchain, timestamp, dependencies hoặc cố tình thay image.

Ngược lại:

~~~text
Image C:
  digest=sha256:C
  version field bị thiếu
~~~

Có digest là biết **cái gì**, nhưng người vận hành khó biết **bản này dùng để làm gì**. Do đó:

1. **Tags** hỗ trợ release UX.
2. **Labels/annotations** hỗ trợ tìm nguồn/version/owner.
3. **Digests** khóa content identity.
4. **Provenance/signatures** hỗ trợ xác thực nguồn build.
5. **Deployment records** nối release với environment thực.

Không dùng bất kỳ một trường nào thay thế mọi tầng khác.

## 39. Lab A — phạm vi và điều kiện an toàn

Mục tiêu lab là **tạo image Alpine nhỏ** với hai bộ labels phiên bản/revision khác nhau, xem local image IDs, kiểm chứng labels và giải thích vì sao vẫn **chưa có registry manifest digest**.

### Điều kiện

- Docker Engine/Buildx trên môi trường local/lab được phép, dùng **Linux container mode**.
- Có thể pull `alpine:3.21` hoặc base image đã cache.
- Có đủ disk cho một image nhỏ và build cache.
- Image tags `ci007-demo:0.1.0` và `ci007-demo:0.1.1` chưa thuộc công việc khác; nếu đã tồn tại thì chọn prefix mới.
- Không dùng Docker context production/remote Engine không được phép.
- Không push registry, không tạo named volumes, không mount host folders nhạy cảm hoặc Docker socket.
- Các ví dụ `docker buildx` dùng cú pháp Bash/Zsh/WSL; PowerShell có quy tắc nối dòng/quotes riêng.

### Preflight chỉ đọc

~~~bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
docker version
docker buildx version
docker image ls ci007-demo
~~~

**Không xóa image trùng tên** nếu không chắc nó thuộc lab do bạn tạo; chọn prefix riêng trước khi tiếp tục.

### Tạo thư mục lab riêng

~~~text
ci007-lab/
├── Dockerfile
└── .dockerignore
~~~

Người học tự tạo các file ở thư mục lab của mình. Trong workflow tạo nội dung bài học hiện tại, không tạo những file này trực tiếp trong module nguồn.

## 40. Lab B — Dockerfile metadata tĩnh và động

Tạo `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM alpine:3.21

ARG APP_VERSION=dev
ARG VCS_REF=unknown
ARG BUILD_DATE=1970-01-01T00:00:00Z
ARG SOURCE_URL=https://example.org/ci007-demo

LABEL org.opencontainers.image.title="ci007-demo" \
      org.opencontainers.image.description="Metadata and digest lab" \
      org.opencontainers.image.version="$APP_VERSION" \
      org.opencontainers.image.revision="$VCS_REF" \
      org.opencontainers.image.created="$BUILD_DATE" \
      org.opencontainers.image.source="$SOURCE_URL"

WORKDIR /app
RUN printf 'application=ci007-demo\n' > /app/version.txt
CMD ["cat", "/app/version.txt"]
~~~

Tạo `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
*.pem
*.key
secrets/
build-metadata*.json
output/
~~~

**Lưu ý về defaults:** `VCS_REF=unknown` và timestamp giả chỉ để lab tự chứa; production **phải cung cấp revision thật**, còn timestamp theo policy build. Không giữ defaults giả làm metadata release thật.

### Vì sao chỉ một Dockerfile nhỏ?

- `FROM alpine:3.21` có base image thật cần lấy từ registry khi chưa cache.
- `RUN printf` tạo một file nhỏ và không tải dependencies ngoài.
- `LABEL` chứa metadata bạn sẽ kiểm chứng.
- `CMD` in nội dung không nhạy cảm và exit 0.
- Không cần registry push để kiểm tra **image config labels**; nhưng lab local **không chứng minh digest registry**.

## 41. Lab C — build phiên bản A và inspect labels

Trong thư mục `ci007-lab`:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=0.1.0 \
  --build-arg VCS_REF=lab-revision-A \
  --build-arg BUILD_DATE=2026-11-30T00:00:00Z \
  --tag ci007-demo:0.1.0 \
  --metadata-file build-metadata-a.json \
  --load .
~~~

### Xem image

~~~bash
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
docker image inspect --format '{{json .RepoDigests}}' ci007-demo:0.1.0
docker run --rm ci007-demo:0.1.0
~~~

**Kỳ vọng:**

- Labels có `version=0.1.0`, `revision=lab-revision-A`, `created=2026-11-30T00:00:00Z`.
- `docker run` in `application=ci007-demo`.
- `.Id` trả local image ID/config digest.
- `.RepoDigests` có thể trống vì image chưa được publish/pull theo registry reference.

**Không kết luận** "lấy `.Id` thêm `@sha256:` là có thể pull image đó trên registry". Đây là khác biệt chính của bài.

### Đọc metadata Buildx

~~~bash
cat build-metadata-a.json
~~~

Nếu có `jq`:

~~~bash
jq -r '."containerimage.config.digest" // "not-reported"' build-metadata-a.json
jq -r '."containerimage.digest" // "not-reported"' build-metadata-a.json
jq -r '."containerimage.descriptor".mediaType // "not-reported"' build-metadata-a.json
~~~

Field có thể khác tùy Buildx/exporter; đừng ép lab PASS chỉ vì một field tùy chọn không xuất hiện. Hãy ghi tool version, output thật và loại descriptor.

## 42. Lab D — đổi revision, giữ cùng source và version

Build phiên bản B nhưng **giữ nguyên Dockerfile và code RUN/CMD**, đổi version/revision metadata:

~~~bash
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=0.1.1 \
  --build-arg VCS_REF=lab-revision-B \
  --build-arg BUILD_DATE=2026-11-30T00:00:00Z \
  --tag ci007-demo:0.1.1 \
  --metadata-file build-metadata-b.json \
  --load .
~~~

So sánh local IDs:

~~~bash
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
docker image inspect --format '{{.Id}}' ci007-demo:0.1.1

docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.1
~~~

### Điều gì nên xảy ra?

Theo cấu trúc OCI, khi `LABEL` trong config thay đổi, **config digest phải đổi** (giả sử hai exports/labels thật sự khác). Có thể các layer filesystem mang nội dung y hệt, nhưng image config mới vẫn khiến image ID khác.

**Không giả định hai file build-metadata ghi cùng manifest digest.** Build result metadata mô tả artifacts tạo từ các metadata khác nhau.

### Bảng kiểm chứng của người học

| Thuộc tính | Build A | Build B |
| --- | --- | --- |
| Tag | `0.1.0` | `0.1.1` |
| Label version | Theo inspect | Theo inspect |
| Label revision | `lab-revision-A` | `lab-revision-B` |
| Local image ID/config digest | Tự ghi | Tự ghi |
| File content từ `docker run` | Tự ghi | Tự ghi |
| Registry manifest digest? | **Chưa có push** | **Chưa có push** |

**Rút ra:** Metadata là một phần nội dung image. “Source code giống nhau” và “image digest giống nhau” không phải một mệnh đề.

## 43. Lab E — kiểm chứng metadata với PowerShell

Nếu bạn chạy Docker Desktop từ Windows PowerShell, có thể dùng một dòng thay vì Bash `\`:

~~~powershell
docker buildx build --platform linux/amd64 --build-arg APP_VERSION=0.1.0 --build-arg VCS_REF=lab-revision-A --build-arg BUILD_DATE=2026-11-30T00:00:00Z --tag ci007-demo:0.1.0 --metadata-file build-metadata-a.json --load .
docker image inspect --format '{{.Id}}' ci007-demo:0.1.0
docker image inspect --format '{{json .Config.Labels}}' ci007-demo:0.1.0
~~~

PowerShell đọc JSON metadata:

~~~powershell
$meta = Get-Content -LiteralPath .\build-metadata-a.json -Raw | ConvertFrom-Json
$meta.'containerimage.config.digest'
$meta.'containerimage.digest'
$meta.'containerimage.descriptor'.mediaType
~~~

Để đọc OCI labels riêng từ Docker CLI:

~~~powershell
docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.version"}}' ci007-demo:0.1.0
docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' ci007-demo:0.1.0
~~~

**Không dùng PowerShell `Get-FileHash Dockerfile` thay cho image digest.** File hash của Dockerfile định danh input file, không định danh OCI manifest/config của image đã build.

## 44. Lab F — làm rõ image ID và registry digest bằng một kiểm tra đọc-only

Khi chưa publish image lab, bạn vẫn có thể kiểm tra một **public image đã có sẵn trên registry** mà tổ chức cho phép truy cập, ví dụ:

~~~bash
docker buildx imagetools inspect alpine:3.21
docker buildx imagetools inspect --raw alpine:3.21
~~~

Đọc:

- `mediaType`: index/manifest list hay single-platform manifest.
- `manifests[].platform` nếu là index.
- `manifests[].digest` của từng platform.
- `annotations` nếu có.

Sau đó, với image `alpine:3.21` đã pull về local:

~~~bash
docker image inspect --format '{{.Id}}' alpine:3.21
docker image inspect --format '{{json .RepoDigests}}' alpine:3.21
~~~

**Đừng dự đoán rằng hai digest phải bằng nhau.** `.Id` là config digest của local platform-specific image, còn registry reference thường là manifest/index digest. Nếu local image chưa tồn tại, `docker image inspect` có thể báo not found và cần pull theo policy.

### Cảnh báo về tính thời điểm

Image tag `alpine:3.21` có thể đổi theo patch/security updates. Khi so sánh kết quả của hai ngày, ghi timestamp và digest thực; không dùng tag làm chứng cứ bản nào bạn đã pull.

## 45. Lab G — publish có điều kiện vào registry thử nghiệm

Phần này **tùy chọn**, chỉ thực hiện khi người học có registry/repository thử nghiệm được cấp quyền push, không dùng registry thật của tổ chức nếu chưa được ủy quyền.

### Trước khi publish

1. Xác nhận account/registry namespace/permission.
2. Đảm bảo Docker context là builder lab được phép.
3. Không chứa secrets/tokens trong Dockerfile, ARG, labels hoặc build metadata.
4. Lên tên repository/tag thử nghiệm không đụng release production.
5. Có kế hoạch registry retention/cleanup theo policy.

### Build và push

~~~bash
# Thay REGISTRY_HOST và tên repository bằng đích thuộc quyền kiểm soát.
docker buildx build \
  --platform linux/amd64 \
  --build-arg APP_VERSION=0.1.0 \
  --build-arg VCS_REF=lab-revision-A \
  --tag REGISTRY_HOST/lab/ci007-demo:0.1.0 \
  --label org.opencontainers.image.source=https://example.org/ci007-demo \
  --annotation "manifest:org.opencontainers.image.version=0.1.0" \
  --metadata-file publish-metadata.json \
  --push .
~~~

**Không chạy nguyên xi:** `REGISTRY_HOST` là placeholder. Với `manifest:` annotations, output cần cho phép manifest-level OCI metadata; nếu exporter/registry không hỗ trợ, phải kiểm tra error, không tự bỏ annotation mà tuyên bố requirement đã đạt.

### Verify artifact

~~~bash
docker buildx imagetools inspect REGISTRY_HOST/lab/ci007-demo:0.1.0
docker buildx imagetools inspect --raw REGISTRY_HOST/lab/ci007-demo:0.1.0

jq -r '."containerimage.digest"' publish-metadata.json
jq -r '."containerimage.descriptor".mediaType' publish-metadata.json
~~~

**Điều cần ghi:** Actual repository, published tag, top-level digest, media type, platform, labels/annotations observed và CI/local build ID. Nếu registry không truy xuất được artifact, **publish chưa được xác minh**.

### Nếu cần chạy đúng artifact vừa push

~~~bash
# Chỉ thay ACTUAL_DIGEST bằng giá trị đã xác minh, không dùng image ID.
docker pull REGISTRY_HOST/lab/ci007-demo@sha256:ACTUAL_DIGEST
docker run --rm REGISTRY_HOST/lab/ci007-demo@sha256:ACTUAL_DIGEST
~~~

Mẫu này chỉ dành cho image demo one-shot. Với production server, cần cấu hình ports, resources, secrets và kiểm soát networking đầy đủ.

## 46. Lab H — cleanup local an toàn

Đọc lại trước khi xóa:

~~~bash
docker image ls ci007-demo
docker image inspect --format '{{json .RepoTags}}' ci007-demo:0.1.0
docker image inspect --format '{{json .RepoTags}}' ci007-demo:0.1.1
~~~

Nếu **chính bạn tạo** các tags `ci007-demo:0.1.0` và `ci007-demo:0.1.1` cho lab, có thể xóa theo tên rõ ràng:

~~~bash
docker image rm ci007-demo:0.1.0 ci007-demo:0.1.1
~~~

**Không dùng** `docker image prune -a` hoặc `docker system prune --volumes`. Nếu image đang được container khác sử dụng, lệnh xóa có thể thất bại; không cưỡng bức xóa.

Những file `build-metadata-a.json`, `build-metadata-b.json` và Dockerfile nằm trong **thư mục lab do người học tạo**. Chỉ tự xóa khi xác minh đây là thư mục lab riêng, không chứa dữ liệu khác và không cần lưu lại bằng chứng.

Nếu đã publish lên registry thử nghiệm, **không giả định xóa local tags cũng xóa image trên registry**. Dọn tags/artifacts remote qua registry policy sau khi chắc chắn không có deployment/reference nào còn cần; giữ evidence digest trong report nếu cần.

## 47. Case study: tag `stable` bị ghi đè giữa kiểm thử và triển khai

### Bối cảnh

Pipeline A build/push image digest X vào tag `stable`, test pass. Trước khi production deploy, pipeline B push image digest Y vào **cùng tag**.

Production:

~~~text
Expected tested artifact: repository@sha256:X
Actual resolution of stable: repository@sha256:Y
~~~

`X` và `Y` ở đây chỉ là ký hiệu, không phải digest hợp lệ.

### Sai lầm

CI ghi “tested stable” nhưng deploy manifest vẫn chỉ ghi `repository:stable`. Bước deploy **resolve tag lại** và có thể lấy Y chưa được pipeline A phê duyệt.

### Cách khắc phục

1. Build/test/push rồi ghi **digest thực của X** vào release artifact.
2. Deploy bằng `repository@digest-X`, không resolve `stable` một lần nữa.
3. Dùng registry immutable tag policy cho releases bất biến khi có.
4. Giữ tags dễ đọc cho người vận hành nhưng dùng digest làm khóa chính.
5. Audit events khi tag bị đổi, xét CI concurrency/release approvals.

**Bài học:** Kiểm thử theo tag không gắn với digest không chống được race giữa các pipelines.

## 48. Case study: hai image cùng Git SHA nhưng digest khác

Nhóm build lại release `1.4.0` từ cùng Git commit một tuần sau. Image labels có cùng `version` và `revision`, nhưng digest mới không giống bản trước.

### Hướng điều tra

- So base image digests, dependency versions và package indexes.
- So Dockerfile frontend/BuildKit version/exporter/compression.
- So `created`/image config labels, `Entrypoint`/`Cmd`/`Env`.
- So OCI manifest/config/layer descriptors thay vì chỉ strings tags.
- Kiểm tra có index-level attestations/annotations mới không.
- So signed provenance/build record nếu có.

**Không lập tức kết luận attacker đã sửa artifact** chỉ vì digest khác. Nhưng cũng **không bỏ qua khác biệt**: một build không tái lập có thể do cập nhật dependency hoặc một thay đổi trái phép. Cần evidence.

### Hướng phòng ngừa

Pin base dependencies, build tools, kiểm soát timestamps, dependency resolution và test bit-for-bit reproducibility khi có yêu cầu.

## 49. Case study: CI ghi image ID vào deploy manifest

CI chạy:

~~~bash
docker build -t api:1.4.0 .
docker image inspect --format '{{.Id}}' api:1.4.0
~~~

Nó lấy local image ID `sha256:CONFIG_DIGEST` rồi viết:

~~~text
registry.example.org/team/api@sha256:CONFIG_DIGEST
~~~

Deployment pull thất bại hoặc không trỏ tới object đúng, vì registry thường yêu cầu **manifest/index digest** của artifact được publish, không phải config digest.

### Cách sửa

1. Buildx push trực tiếp, lấy `containerimage.digest` và media type.
2. Verify registry bằng `docker buildx imagetools inspect`.
3. Lưu `repository@sha256:ACTUAL_TOP_LEVEL_DIGEST`.
4. Ghi thêm platform child manifest digests khi cần đối chiếu node.
5. Không dùng `docker image inspect .Id` để điền registry digest.

**Bài học:** Cùng tiền tố `sha256:` chưa đủ để hai định danh có cùng semantics.

## 50. Case study: metadata có trong labels nhưng registry UI không hiển thị

Buildx command:

~~~bash
docker buildx build \
  --label org.opencontainers.image.version=1.4.0 \
  --tag REGISTRY_HOST/team/api:1.4.0 \
  --push .
~~~

Docker image config có label, nhưng registry UI lại chỉ xem **OCI index annotations**. UI không hiển thị version metadata ở đúng chỗ.

### Khắc phục

- Xác định registry UI đọc image **labels** hay **index/manifest annotations**.
- Inspect config labels bằng Docker image inspect sau pull tương ứng.
- Inspect registry raw manifest/index, xem `annotations` trên root/descriptor.
- Nếu cần index annotations, cấu hình Buildx `--annotation index:...` và xác minh output thực sự tạo index.
- Nếu dùng Metadata Action, thiết lập `DOCKER_METADATA_ANNOTATIONS_LEVELS` đúng theo consumer.
- Không thêm metadata bằng cách sửa index trực tiếp rồi kỳ vọng digest không đổi.

**Bài học:** Metadata đặt đúng **cấp OCI object** quan trọng không kém key/value đúng.

## 51. Case study: multi-platform index khác child manifest

Một image `api:2.0` được publish cho `linux/amd64` và `linux/arm64`. CI lưu **index digest**, nhưng đội kiểm tra trên node AMD64 ghi một **manifest digest** khác và cho rằng artifact bị tráo.

~~~text
Index digest:                 sha256:<INDEX>
  linux/amd64 manifest:       sha256:<AMD64>
  linux/arm64 manifest:       sha256:<ARM64>
~~~

Đây là ba **đối tượng khác nhau**, nên không yêu cầu chuỗi digest giống nhau. Docker/OCI runtime có thể chọn manifest phù hợp với platform.

### Khôi phục traceability

1. Xác minh index digest theo top-level registry reference.
2. Kiểm tra `manifests[].platform` và `manifests[].digest`.
3. Thu thập platform node, manifest được chọn và image config ID ở runtime.
4. Ghi lại trong deployment inventory: `index_digest`, `platform`, `platform_manifest_digest`.
5. Nếu child manifest không có trong index đã duyệt, đó mới là tín hiệu nghiêm trọng cần điều tra.

**Bài học:** So sánh digest chỉ có ý nghĩa khi đang so **cùng loại object** và cùng registry/artifact context.

## 52. Bảng troubleshooting metadata và image digests

| Triệu chứng | Nguyên nhân có thể | Bước kiểm tra/khắc phục |
| --- | --- | --- |
| CI có image tag nhưng `RepoDigests=[]` | Image mới build local, chưa push hoặc chưa có registry digest mapping. | Buildx push, verify registry, không lấy `.Id` làm digest. |
| `docker image inspect .Id` khác `imagetools inspect` | Config digest khác manifest/index digest. | So đúng OCI object type. |
| Publish metadata `containerimage.digest` thiếu | Buildx/exporter/version/operation không báo field. | Kiểm exit code, JSON fields và registry inspect; không bịa. |
| `buildx --metadata-file` thất bại | Directory chưa tồn tại hoặc không ghi được. | Tạo output directory được cấp phép trước build. |
| Build action trả digest nhưng registry không tìm thấy | Push nhầm repo/registry, permission hoặc artifact bị xóa. | Kiểm reference đầy đủ và registry auth/repository. |
| Deploy theo tag chạy image khác bản đã test | Tag bị ghi đè/race hoặc resolution đổi. | Pin digest thử nghiệm vào deployment manifest. |
| `version` OCI label rỗng | Build args/metadata action chưa truyền giá trị. | Inspect final labels, fail build/release gate. |
| `revision` label không khớp source | Wrong checkout/ref/build context; PR merge SHA khác head. | Xác minh commit build thật và provenance. |
| Registry UI thiếu version dù image labels có | UI đọc OCI index annotations. | Inspect both labels and annotations, chọn scopes đúng. |
| `--annotation index:... --load` lỗi | Exporter/local image store không tạo hoặc giữ index. | Push vào OCI registry nếu được phép và verify. |
| Annotations chỉ có ở child manifests | Default annotation scope là manifest. | Dùng `index:` hoặc `index,manifest:` khi output hỗ trợ. |
| Một digest khác sau khi gắn labels | Image config đổi → config/manifest hash đổi. | Xem labels và OCI descriptors, không coi là bug. |
| Cùng commit rebuild cho digest khác | Base, deps, timestamps, toolchain, compression. | So build inputs, config/layers/index và provenance. |
| AMD64/ARM64 có digest khác | Platform manifests là những đối tượng riêng. | So với đúng child descriptor của index. |
| Image index digest đổi, child manifests không đổi | Annotations/index descriptors/attestations khác. | Inspect raw index và media types. |
| CI copy image sang registry B cho digest khác A | Exporter/media type/OCI object thay đổi. | Verify từng registry, không copy hash theo cảm tính. |
| Deploy by digest trên ARM64 fail | Digest trỏ AMD64-only manifest hoặc index thiếu ARM64. | Xem platform matrix, dùng index có variant cần thiết. |
| GitOps manifest giữ tag `stable` và rollout lạ | Tag mutable, new node/re-pull. | Ghi `repository@digest` trong manifest. |
| Lệnh pull bằng `repo@sha256:<Id>` thất bại | Dùng config digest như manifest digest. | Lấy top-level registry digest thật. |
| GitHub Actions build không thấy Dockerfile | `context: .` là path context nhưng job chưa checkout. | Bỏ `context` để dùng Git context mặc định, hoặc checkout trước. |
| GitHub Actions build không thấy file vừa generate | Default Git context không chứa sửa đổi từ step trước. | Checkout + path context đúng, hoặc build inputs cố định. |
| Tag `latest` bị tạo không mong muốn | Metadata Action flavor latest auto. | Đặt `flavor.latest=false` theo release policy. |
| Tag trùng, pipeline A/B overwrite nhau | Concurrent publish/không khóa release tag. | CI concurrency/release approvals/immutable tags. |
| Metadata contains credential URL | Source URL hoặc labels lấy từ untrusted secret env. | Thu hồi token, xử lý incident, kiểm policy/redaction. |
| Có digest nhưng không biết source | Thiếu labels/provenance/release records. | Nối source revision, CI run, attestation và digest. |
| Digest đúng nhưng image độc hại | Digest không chứng minh signer/builder identity. | Signature/provenance verification và review/security policy. |

### Quy trình debug theo thứ tự

1. **Registry nào?** Repository đầy đủ, tag, digest, permissions.
2. **Object nào?** Config, manifest, index hay layer.
3. **Platform nào?** AMD64/ARM64/OS và child manifest.
4. **Source nào?** Git commit/ref, Dockerfile/build context, CI run.
5. **Metadata ở đâu?** Config labels hay manifest/index annotations.
6. **Đã publish chưa?** Buildx result, registry inspect, CI output.
7. **Đã deploy đúng chưa?** Desired reference by digest và runtime resolved artifact.
8. **Tin cậy bằng gì?** Provenance, signature, SBOM, policy và audit trail.

## 53. Runbook production: gắn metadata và cố định digest

### Giai đoạn chuẩn bị

| Bước | Bằng chứng phải có |
| --- | --- |
| 1. Chọn source | Commit/tag đã được review, approved branch. |
| 2. Chọn release version | Version contract nhất quán, tag chưa bị dùng sai. |
| 3. Chốt build inputs | Dockerfile, base images, dependency lockfiles, builder policy. |
| 4. Kiểm quyền registry | Repo namespace, publish/pull permissions, secret handling. |
| 5. Chốt OCI metadata schema | Version, revision, source, created, vendor/title khi phù hợp. |
| 6. Chốt policy attestations | SBOM/provenance/signature được sinh/verify ở tầng nào. |

### Giai đoạn build/publish

1. Checkout/fetch đúng source commit bằng một build context đã kiểm soát.
2. Chạy tests, static checks, build policy theo workload.
3. Sinh tags dễ đọc và labels/annotations hợp lệ theo OCI.
4. Build với BuildKit/Buildx; kiểm tra output metadata và no-secret policy.
5. Push image lên registry **được phép**, giữ bản release/candidate để rollback.
6. Lấy actual digest từ kết quả push/registry; ghi media type và platform manifests.
7. Đối chiếu source revision/version labels với build inputs; fail nếu rỗng/sai.
8. Khi có policy ký/chứng thực, verify provenance/signature/SBOM theo trust roots.

### Giai đoạn triển khai và hậu kiểm

1. Sinh deployment reference `repository@digest` từ record đã phê duyệt.
2. Deploy trên staging/canary rồi production theo release gate.
3. Inspect runtime identity/selected platform và so desired digest.
4. Theo dõi SLO, security advisories và dữ liệu nghiệp vụ.
5. Nếu rollback, lấy **digest của release cũ** (không chỉ `previous` mutable tag).
6. Lưu release record, deployment timeline, approvals và registry retention.

**Một digest được xác minh tại thời điểm build không chứng minh deployment sau đó dùng nó** nếu bước deploy vẫn chỉ tham chiếu tag. Handoff bằng digest là chốt quan trọng nhất giữa CI và CD.

## 54. Câu hỏi tự kiểm tra

**Câu 1.** `api:1.4.0` là content-addressed reference hay tên mutable?

*Gợi ý:* Tag là tên trỏ tới một manifest/index; không tự immutable nếu registry không áp policy.

**Câu 2.** `docker image inspect .Id` trả loại digest gì?

*Gợi ý:* Image config digest / local image ID.

**Câu 3.** Muốn kéo đúng OCI artifact đã publish từ registry, nên dùng reference nào?

*Gợi ý:* `repository@sha256:<actual top-level manifest/index digest>`.

**Câu 4.** Tại sao hai images cùng source commit có thể có digest khác?

*Gợi ý:* Build inputs, metadata timestamps, dependencies, platform, toolchain, compression hoặc attestations.

**Câu 5.** Version và revision labels giống nhau có chứng minh hai images là một artifact?

*Gợi ý:* Không; cần so artifact digest và provenance.

**Câu 6.** `org.opencontainers.image.version` và `org.opencontainers.image.revision` khác gì?

*Gợi ý:* Release version và source control revision.

**Câu 7.** OCI image config label có ở cùng nơi với OCI index annotation không?

*Gợi ý:* Không. Config JSON khác index/manifest JSON.

**Câu 8.** Chỉ dùng `--annotation key=value` của Buildx thì mặc định metadata nằm ở đâu?

*Gợi ý:* Manifest-level; cần `index:` nếu muốn index root.

**Câu 9.** Tại sao `--annotation index:... --load` có thể thất bại?

*Gợi ý:* Docker exporter/image store không tạo hoặc hỗ trợ image index phù hợp.

**Câu 10.** Git SHA có phải một OCI image digest không?

*Gợi ý:* Không; commit identity và artifact content identity khác nhau.

**Câu 11.** Multi-platform index digest có luôn bằng AMD64 manifest digest?

*Gợi ý:* Không. Index và platform manifest là hai objects.

**Câu 12.** `containerimage.config.digest` trong Buildx metadata có thể dùng làm `repo@digest` tại registry không?

*Gợi ý:* Không tự động; phải lấy published manifest/index digest.

**Câu 13.** `--metadata-file` khi build với `--load` có chứng minh image đã push không?

*Gợi ý:* Không. Local output khác registry publish.

**Câu 14.** Digest có tự chứng minh image được builder đáng tin tạo ra?

*Gợi ý:* Không. Cần verified provenance/signatures và trust policy.

**Câu 15.** Vì sao không đưa access token vào `org.opencontainers.image.source`?

*Gợi ý:* Labels/annotations có thể bị đọc bởi người pull/inspect image.

**Câu 16.** Metadata Action dùng `type=sha,format=long` để làm gì?

*Gợi ý:* Sinh tag có full Git SHA; tag vẫn không thay digest.

**Câu 17.** GitHub Build Push Action không có `context` thì lấy nguồn ở đâu?

*Gợi ý:* Git context của workflow event; cần checkout + path context nếu build file tạo ở step trước.

**Câu 18.** Tag `latest` có nhất thiết nghĩa “phiên bản mới nhất an toàn”?

*Gợi ý:* Không; đó chỉ là alias tùy người publish quản lý.

**Câu 19.** Muốn registry UI hiển thị metadata trên index cần làm gì?

*Gợi ý:* Thêm index-level annotation và verify registry/media type/output.

**Câu 20.** Vì sao cần ghi digest riêng cho registry mirror?

*Gợi ý:* Registry copy/export có thể tạo top-level OCI object khác bytes/media type.

**Câu 21.** Hai deployments dùng cùng top-level index digest có nhất thiết chạy cùng platform binary không?

*Gợi ý:* Không; index có thể chứa child manifests khác cho AMD64/ARM64.

**Câu 22.** Sau khi CI push thành công và test image X, vì sao deploy bằng `:stable` vẫn có rủi ro?

*Gợi ý:* Tag có thể bị pipeline khác ghi đè trước CD.

**Câu 23.** Một rebuild chỉ đổi `created` có thể đổi digest không?

*Gợi ý:* Có. Metadata ảnh hưởng config/manifest/index contents.

**Câu 24.** Release record tối thiểu nên nối những identity nào?

*Gợi ý:* Source revision, CI/build run, published repository/digest/media type/platform, deploy environment/owner.

## 55. Checklist gắn metadata và định danh image trong CI/CD

- [ ] CI xác minh source revision/ref đáng tin và build context thực.
- [ ] Version theo release policy rõ; không nhầm Git commit với product version.
- [ ] Full Git revision được ghi nhận và so với source đang build.
- [ ] Mọi images production có labels `version`, `revision`, `source` và title khi phù hợp.
- [ ] Timestamp `created` hợp lệ RFC 3339 hoặc có deterministic build policy rõ ràng.
- [ ] Không chứa credentials, secrets, private keys hoặc token trong labels/annotations.
- [ ] Có convention thống nhất cho tag SemVer, SHA và moving aliases.
- [ ] Registry áp tag immutability/retention cho releases khi được hỗ trợ.
- [ ] Đã phân biệt `.Id`/config digest với manifest/index digest.
- [ ] Buildx `--metadata-file` được đọc bằng JSON parser, không cắt log tùy tiện.
- [ ] Biết field `containerimage.digest` và `containerimage.config.digest` khác nhau.
- [ ] Sau push, xác minh digest tại repository registry thực.
- [ ] Có lưu media type của top-level descriptor khi cần.
- [ ] Multi-platform images có danh sách platforms/manifests được kiểm chứng.
- [ ] Nếu UI/tool cần index annotation, đã gắn và kiểm tra đúng scope.
- [ ] OCI labels đọc bằng image config; annotations đọc bằng raw manifest/index.
- [ ] Không nhầm metadata self-declared với verified provenance/signature.
- [ ] Có SBOM/provenance/signature verification theo security policy.
- [ ] Đã kiểm tra push/lấy image ở mọi registry đích; không giả định mirror digest giống.
- [ ] Publish credentials quyền tối thiểu, không được cấp cho untrusted PR build.
- [ ] GitHub Actions được pin phiên bản/commit SHA theo policy và kiểm workflow trigger.
- [ ] Có unit/integration/security gates, không coi workflow ví dụ là production-complete.
- [ ] Nếu dùng Build Push Action default Git context, hiểu source nào được fetch.
- [ ] Nếu dùng `context: .`, checkout trước và kiểm source/modified files.
- [ ] Không build/push trực tiếp từ workflow step kiểm thử source không tin cậy có token mạnh.
- [ ] Image được deploy bằng reference `repository@digest` đã phê duyệt.
- [ ] Có mapping digest → platform child manifest cho runtime inventory nếu cần.
- [ ] Release record lưu source commit, CI run ID, tags/digests, platform, owner, environment.
- [ ] Rollback lưu và dùng old digest; registry giữ artifact cũ trong cửa sổ rollback.
- [ ] CD so desired digest với artifact thực chạy trên nodes.
- [ ] Có monitor thay đổi mutable tags và CI concurrency/release approvals.
- [ ] Rebuild cùng source nhưng digest khác được điều tra bằng base/deps/config/attestations.
- [ ] Không cố sửa manifest annotations trực tiếp rồi giữ nguyên digest cũ.
- [ ] Lab local không tạo registry artifacts; lab publish cần phê duyệt và cleanup rõ.
- [ ] Không dùng `prune`/xóa images/volumes của người khác để dọn thử nghiệm.

## 56. Tổng kết

Trong CI/CD Docker, **tag, metadata và digest có nhiệm vụ bổ sung cho nhau**. Tag như `1.4.0` hoặc `sha-...` giúp con người lựa chọn bản phát hành, nhưng có thể đổi đích theo chính sách registry. OCI labels/annotations mô tả version, source, revision, created, vendor và tài liệu; chúng hỗ trợ audit nhưng **chỉ là những giá trị được khai báo**.

**Digest là định danh nội dung của OCI object**. Local image ID/config digest khác registry image manifest digest; với multi-platform image, **image index digest** khác từng child platform manifest digest. Khi muốn cố định artifact deploy, dùng reference `repository@sha256:<actual manifest or index digest>` lấy và verify từ registry, không dùng `docker image inspect .Id`.

Quy trình có thể lặp lại là: **xác minh source commit → sinh version/revision metadata → build/test → push → lấy registry digest thực → verify index/platform/labels/annotations → lưu release record → deploy bằng digest → giám sát và rollback theo digest**. Nếu cần assurance cao hơn, thêm verified build provenance, SBOM, chữ ký và policy.

**Không có một trường metadata duy nhất thay toàn bộ chuỗi tin cậy.** CI/CD tốt giữ được đường nối từ source đến đúng artifact đang chạy, vừa đủ dễ truy xuất cho con người, vừa khó bị thay artifact ngoài ý muốn.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker image annotations](https://docs.docker.com/build/metadata/annotations/): phân biệt labels/annotations, `--annotation`, index/manifest/descriptor levels và limitations.
- [Docker CLI — docker buildx build](https://docs.docker.com/reference/cli/docker/buildx/build/): `--label`, `--annotation`, `--metadata-file`, `--load`, `--push` và output/exporter behavior.
- [Docker CLI — docker buildx imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xem registry manifest/index digests và raw JSON.
- [Docker CLI — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/): image `Id`, `RepoTags`, `RepoDigests`, `Config.Labels`.
- [Docker Docs — Manage tags and labels with GitHub Actions](https://docs.docker.com/build/ci/github-actions/manage-tags-labels/): Docker Metadata Action, tag strategies, OCI labels/annotations và level selection.
- [Docker Docs — Build and push with GitHub Actions](https://docs.docker.com/build/ci/github-actions/): build context, login, Buildx setup và output.
- [Docker Metadata Action — README](https://github.com/docker/metadata-action): tags `type=sha`, `type=semver`, label/annotation outputs và flavor.
- [Docker Build Push Action — README](https://github.com/docker/build-push-action): digest output, context, build inputs và attestations.
- [OCI Image Spec — Annotations](https://specs.opencontainers.org/image-spec/annotations/): `org.opencontainers.image.*` metadata, string keys/values.
- [OCI Image Spec — Image Configuration](https://specs.opencontainers.org/image-spec/config/): image config JSON, labels, OS/arch và runtime metadata.
- [OCI Image Spec — Image Manifest](https://specs.opencontainers.org/image-spec/manifest/): config/layer descriptors, manifest media types và annotations.
- [OCI Image Spec — Image Index](https://specs.opencontainers.org/image-spec/image-index/): multi-platform manifests, platform descriptors và annotations.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec): registry API, tag/digest references và artifact distribution.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): content-addressed image references và khác biệt với mutable tags.
- [Docker Docs — Build provenance attestations](https://docs.docker.com/build/metadata/attestations/slsa-provenance/): bằng chứng build inputs và trust considerations.
- [Docker Docs — SBOM attestations](https://docs.docker.com/build/metadata/attestations/sbom/): kiểm kê thành phần liên kết image.
- [Docker Docs — Reproducible builds](https://docs.docker.com/build/ci/github-actions/reproducible-builds/): controls cho deterministic timestamps và reproducibility.
