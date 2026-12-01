# Phân biệt tag tin cậy, digest cố định và bằng chứng nguồn gốc

## 1. Ba câu hỏi khác nhau khi chọn một Docker image

Khi triển khai ứng dụng bằng Docker, câu lệnh trông quen thuộc:

```bash
docker pull alpine:3.20
docker run --rm alpine:3.20 echo hello
```

nhưng bản thân chuỗi `alpine:3.20` chưa trả lời đầy đủ ba câu hỏi quan trọng về **an toàn chuỗi cung ứng phần mềm**:

1. **Đang chọn image nào?** Tag là tên/nhãn dễ đọc để tra cứu image, nhưng tag có thể được trỏ sang nội dung khác.
2. **Có cố định đúng nội dung đã chọn không?** Digest `sha256:...` định danh một đối tượng nội dung trong registry theo content hash, giúp tham chiếu ổn định tới manifest hoặc image index.
3. **Ai đã tạo và tạo bằng cách nào?** Chữ ký số, provenance attestation, build metadata và chính sách xác minh cung cấp **bằng chứng về người phát hành, nguồn mã và quá trình build**, nếu được phát hành và kiểm chứng đúng.

Ba câu hỏi không thể thay thế cho nhau. Một image có tag rất phổ biến vẫn có thể bị thay nội dung. Một digest cố định vẫn có thể định danh **đúng một image độc hại**. Một attestation được tạo nhưng không kiểm chứng chữ ký, subject và danh tính nguồn phát hành cũng không đủ làm bằng chứng đáng tin.

```mermaid
flowchart LR
    T["Tag: app:1.4"] -->|"Tra cứu trong registry"| M["Manifest / OCI image index"]
    M -->|"Nội dung được hash"| D["Digest: sha256:..."]
    D --> I["Image được triển khai"]
    B["CI builder + source commit"] --> P["Provenance attestation"]
    S["Identity / signing key"] --> V["Signature hoặc signed attestation"]
    P --> V
    V --> C["Verifier + policy"]
    D --> C
    C -->|"Xác minh subject, nguồn và builder"| A["Chấp nhận hoặc từ chối release"]
```

**Mục tiêu bài:** phân biệt tag, digest và bằng chứng nguồn gốc; hiểu manifest/image index và multi-platform; pin image trong Dockerfile/Compose; đọc `RepoDigests`; thực hành tag thay đổi mục tiêu; biết vai trò chữ ký, SBOM, SLSA/in-toto provenance và BuildKit/Buildx; thiết kế bước xác minh trong CI/CD trước khi deploy.

## 2. Image reference: repository, tag và digest

Một image reference thường có dạng:

```text
registry.example.com/team/payment-api:1.4.2
└────── registry ─────┘└─ repository ─┘ └tag┘
```

Nếu chỉ viết `alpine:3.20`, Docker áp dụng quy tắc registry và namespace mặc định theo CLI/Engine. Nếu không nêu tag, nhiều lệnh dùng tag mặc định `latest`; **`latest` chỉ là tên tag, không có nghĩa image mới nhất, được vá lỗi hoặc an toàn nhất**.

### 2.1. Tag là tên tham chiếu có thể thay đổi

Tag như `1.4.2`, `stable`, `production`, `latest`, `main` hoặc `release-2026-11` là một **mapping từ tên đến manifest/index** trong registry tại thời điểm tra cứu.

```text
Thời điểm A:
  registry/team/app:stable ─────► manifest A

Thời điểm B:
  registry/team/app:stable ─────► manifest B
```

Tag `stable` vẫn viết y hệt, nhưng nội dung được tải xuống có thể khác. Thậm chí tag giống phiên bản ngữ nghĩa `1.4.2` vẫn có thể bị cập nhật nếu registry/nhóm phát hành cho phép overwrite. Không nên suy luận “trông như version release” nghĩa là bất biến.

**Một số registry hỗ trợ chính sách tag immutability**, ngăn ghi đè tag trong phạm vi cấu hình. Đây là lớp quản trị hữu ích nhưng không thay đổi bản chất: tag là một tên tra cứu, không phải chữ ký số hay chứng minh nguồn mã. Policy immutability còn có thể khác theo repository, quyền và nhà cung cấp registry.

### 2.2. Tag “tin cậy” có nghĩa gì trong quản trị?

Một team có thể coi tag đáng tin khi:

- Image nằm trong **registry/repository đã được phê duyệt**, không phải tên gần giống từ nguồn lạ.
- Publisher có **quy trình phát hành được kiểm soát** và quyền push hạn chế.
- CI tạo tag từ release/commit được review, có audit log.
- Registry áp dụng tag immutability/retention phù hợp.
- Bản phát hành đã qua test, scan và kiểm chứng nguồn gốc.

Nhưng các điều kiện đó là **chính sách vận hành bên ngoài chuỗi tag**. Chúng làm tăng mức độ tin cậy, không biến tag thành định danh nội dung hoặc bằng chứng cryptographic.

### 2.3. Digest định danh đối tượng nội dung

Một reference có thể dùng digest:

```text
registry.example.com/team/payment-api@sha256:012345...(64 chữ số hex)
```

Digest `sha256:<hex>` là kết quả hash của đối tượng được định danh trong registry, thường là **image manifest** hoặc **multi-platform image index**. Tham chiếu digest giúp truy xuất đối tượng theo nội dung thay vì tra cứu một tag có thể thay đổi.

Trong triển khai:

```text
app:1.4.2                 → tham chiếu qua tag (có thể thay đổi)
app@sha256:<digest>       → tham chiếu theo nội dung đã hash
app:1.4.2@sha256:<digest> → gắn thêm tag dễ đọc; digest quyết định nội dung
```

Trong cú pháp kết hợp `tag@digest`, digest là ràng buộc nhận dạng nội dung khi pull theo reference. Tag giúp con người nhận biết release nhưng **không làm digest trở thành “dấu xác nhận tag đúng”**; cần kiểm tra riêng metadata release nếu muốn bảo đảm tag/commit đã được phê duyệt.

### 2.4. Digest không phải chữ ký

Digest là **content address**. SHA-256 giúp phát hiện một đối tượng có nội dung khác với hash đã ghi và liên kết các đối tượng qua content hash. Tuy nhiên digest **không nói ai là tác giả**:

- Người phát hành hợp lệ có thể tạo một image vô tình chứa lỗ hổng.
- Kẻ tấn công có thể tạo image độc hại, tính digest chính xác của chính image đó và đưa digest cho bạn.
- Một reference theo digest có thể tới đúng bytes mong muốn, nhưng chính những bytes đó chưa chắc được phê duyệt.

Vì vậy không được nói **“pin SHA-256 là đã xác thực nguồn phát hành”**. Nội dung cố định và nguồn gốc đáng tin là hai thuộc tính riêng.

## 3. OCI manifest, image index và những digest dễ nhầm

Docker/OCI image thường được biểu diễn bởi nhiều đối tượng có content hash.

```mermaid
flowchart TB
    R["Repository: api@sha256:INDEX"] --> X["OCI index / Docker manifest list"]
    X --> A["linux/amd64 manifest sha256:A"]
    X --> B["linux/arm64 manifest sha256:B"]
    A --> AC["Config digest sha256:C1"]
    A --> AL["Layer digests"]
    B --> BC["Config digest sha256:C2"]
    B --> BL["Layer digests"]
```

### 3.1. Image manifest digest

Manifest cho một image/platform thường tham chiếu:

- **Image config blob**: metadata cấu hình, environment, command, labels và thông tin rootfs.
- **Layer blobs**: các lớp filesystem được đóng gói/nén và định danh bằng digest.

Digest của manifest được tính từ **nội dung manifest**. Hai manifest có layers tương tự nhưng metadata/media type hoặc cách serialize khác nhau có thể có digest khác. Vì vậy **copy image qua registry rồi chuyển đổi manifest** có thể tạo digest mới, dù nội dung ứng dụng có vẻ giống.

### 3.2. Image index hoặc manifest list digest

Một tag multi-platform có thể trỏ tới một **OCI image index** (hoặc Docker manifest list), chứa nhiều manifest cho các nền tảng như `linux/amd64` và `linux/arm64`.

Khi pin **index digest**, bạn cố định **tập descriptor được index tham chiếu**. Docker Engine/runtime sau đó chọn manifest phù hợp theo nền tảng. Cùng một reference index có thể dẫn tới **bytes của binary và layers khác nhau trên amd64 và arm64**, nhưng cả hai manifest được ràng buộc qua index cố định.

Nếu cần bảo đảm kiểm thử chính xác binary một nền tảng, phải xác định:

1. Reference có pin index digest hay platform-specific manifest digest?
2. Nền tảng triển khai là `linux/amd64`, `linux/arm64` hay loại khác?
3. Policy nguồn gốc/chữ ký có bao phủ index và các manifests liên quan theo kiểu nào?
4. CI có chạy test cho từng nền tảng cần hỗ trợ không?

**Không đánh đồng “cùng một index digest” với “mọi kiến trúc chạy byte-identical binary”**.

### 3.3. Image ID không luôn là `RepoDigest`

Khi kiểm tra local image:

```bash
docker image inspect alpine:3.20 \
  --format 'ID={{.Id}}'

docker image inspect alpine:3.20 \
  --format 'RepoDigests={{json .RepoDigests}}'
```

`ID`/`.Id` trong Docker image store thường thể hiện **digest của image config** đối với một image đã resolve, còn `RepoDigests` là các tham chiếu `repository@sha256:...` mà local metadata đã biết. Chúng **không phải cùng một khái niệm**; đừng copy image ID rồi giả định nó luôn là manifest/index digest có thể dùng để pin registry reference.

`RepoDigests` có thể rỗng hoặc khác điều bạn kỳ vọng khi image được build local, load từ tar, retag hoặc tùy image store/Engine. Muốn tìm digest do **remote registry** cung cấp, có thể kiểm tra qua `docker buildx imagetools inspect` nếu Buildx có sẵn.

## 4. Thực hành A: một tag cục bộ có thể trỏ tới image khác

Lab nhỏ này minh họa **tính mutable của tag** mà không push hay sửa bất cứ tag nào trong registry. Chỉ sử dụng hai image public để tạo một alias **local** mang tên riêng.

Điều kiện:

- Docker Engine hoạt động, có thể pull image `alpine:3.20` và `busybox:1.36` nếu chưa có.
- Chọn tên local `supplychain-lab:current` và xác nhận nó chưa thuộc công việc khác.
- Thực hành trên máy học tập/Engine thử nghiệm; không dùng tên/tag của workload production.

### 4.1. Đọc hai image nguồn

```bash
docker context show
docker pull alpine:3.20
docker pull busybox:1.36

docker image inspect alpine:3.20 --format 'Alpine={{.Id}}'
docker image inspect busybox:1.36 --format 'BusyBox={{.Id}}'
```

Hai image có nội dung và image IDs khác nhau. Các tag nguồn từ registry có thể được cập nhật về sau; ở đây ta chỉ cần hai image đang tồn tại ở thời điểm lab.

### 4.2. Trỏ alias tới Alpine

```bash
# Chỉ chạy sau khi biết tên supplychain-lab:current không được dùng.
docker tag alpine:3.20 supplychain-lab:current
docker image inspect supplychain-lab:current \
  --format 'AliasID={{.Id}}'
```

Kỳ vọng: `AliasID` bằng image ID của `alpine:3.20` trong image store hiện tại. Lệnh `docker tag` **không build lại image**; nó đặt một tham chiếu tag khác cho image đã có.

### 4.3. Giữ nguyên tên tag, đổi image đích

```bash
docker tag busybox:1.36 supplychain-lab:current
docker image inspect supplychain-lab:current \
  --format 'AliasID={{.Id}}'
```

Lúc này `supplychain-lab:current` trỏ tới BusyBox thay vì Alpine, dù câu chữ của reference không đổi. Đây chính là ý tưởng quan trọng nhất về **tag**: chỉ có tên không đảm bảo bytes được chọn ở các thời điểm khác nhau.

Thí nghiệm thực hiện trên **local image tag store**, không sửa registry và không chứng minh một registry cụ thể cho phép overwrite. Nó mô phỏng đúng rủi ro đổi mapping tag mà người triển khai cần phòng tránh trong pipeline.

### 4.4. Dọn alias, không xóa image nguồn tùy tiện

```bash
docker image inspect supplychain-lab:current --format '{{.Id}}'

# Chỉ xóa tag alias của chính lab.
docker image rm supplychain-lab:current
```

Việc xóa tag có thể khiến image có thêm tên khác vẫn tồn tại; không chạy `docker image prune -a` hoặc `docker system prune` vì các lệnh đó có phạm vi lớn hơn bài tập.

## 5. Thực hành B: đọc và dùng digest thực của image

Khác với phần A, phần này cần **đọc digest từ remote registry/image metadata**, không tự bịa 64 chữ số hex.

### 5.1. Kiểm tra local `RepoDigests`

```bash
docker pull alpine:3.20
docker image inspect alpine:3.20 \
  --format '{{json .RepoDigests}}'
```

Kết quả có thể có tham chiếu dạng:

```text
["alpine@sha256:<64-hex-characters>"]
```

Chuỗi trên **chỉ minh họa định dạng**, không phải digest thật để sao chép. Giá trị cụ thể phải lấy từ metadata của image bạn vừa pull trên Engine đang dùng.

Nếu cần đọc digest từ remote registry, không phụ thuộc vào bản image local, có thể dùng:

```bash
docker buildx imagetools inspect alpine:3.20
```

Lệnh này yêu cầu plugin Buildx và quyền truy cập registry. Với image multi-platform, output thường có thông tin index digest và các manifests theo nền tảng. Tùy version, định dạng và các dòng hiển thị có thể khác nhau.

### 5.2. Pull lại bằng digest đã thu thập

Sau khi **sao chép đúng tham chiếu thực tế**, ví dụ từ `RepoDigests` hoặc registry descriptor:

```bash
# Thay CHUOI_DIGEST_BAN_DA_XAC_MINH bằng đúng 64 ký tự hex.
# Ví dụ là TEMPLATE, không chạy nguyên văn:
docker pull alpine@sha256:CHUOI_DIGEST_BAN_DA_XAC_MINH
docker image inspect \
  alpine@sha256:CHUOI_DIGEST_BAN_DA_XAC_MINH \
  --format 'ImageID={{.Id}}'
```

Trên máy có nhiều kiến trúc CPU hoặc nhiều image stores, phải hiểu digest lấy được thuộc **index hay manifest theo một platform**. Nếu image không chứa manifest tương ứng, runtime có thể báo không hỗ trợ platform hoặc không tìm được descriptor mong muốn.

**Giới hạn lab:** chỉ chứng minh cách tham chiếu một content digest. Nó **chưa chứng minh** ai phát hành Alpine, nguồn commit nào được dùng, build có được review không hoặc image không chứa mã độc.

## 6. Pin digest trong Dockerfile, Compose và lệnh chạy

### 6.1. Dockerfile `FROM`

Không pin:

```dockerfile
FROM python:3.13-alpine
```

Pin theo digest:

```dockerfile
# TEMPLATE: phải thay bằng digest thực của manifest/index đã được xác minh.
FROM python:3.13-alpine@sha256:<DIGEST_THUC_TE_64_HEX>

WORKDIR /app
COPY app.py /app/app.py
CMD ["python", "/app/app.py"]
```

Khi `FROM` chỉ theo tag, lần build khác có thể chọn base image đã được cập nhật. Khi pin digest, builder yêu cầu content reference cố định. Tag trong cú pháp `tag@digest` giúp người đọc hiểu phiên bản dự kiến nhưng **digest mới là định danh nội dung**.

Để nâng cấp base image, cần **chủ động cập nhật digest, chạy lại kiểm thử, vulnerability scan và verification**; không thể chỉ dựa vào việc registry thay tag rồi mong image pin digest tự nhận bản vá.

### 6.2. Docker Compose `image`

```yaml
services:
  api:
    image: registry.example.com/team/api@sha256:<DIGEST_THUC_TE_64_HEX>
    restart: unless-stopped
```

Đây là template; phải thay registry/repository/digest bằng giá trị thực và được phê duyệt. Trong production, có thể lưu image digest sau pipeline build trong deployment manifest, GitOps hoặc artifact release metadata.

**`docker compose config` chỉ kiểm tra cấu trúc và nội suy Compose**, không tự xác nhận signature/provenance hay nội dung digest đã được người phát hành hợp lệ phê duyệt. CI/CD phải có bước kiểm chứng độc lập.

### 6.3. Lệnh runtime

```bash
# TEMPLATE: thay reference bằng digest thật đã verify.
docker run --rm \
  registry.example.com/team/api@sha256:<DIGEST_THUC_TE_64_HEX>
```

Reference dạng digest giúp loại bỏ việc một tag bị đổi mục tiêu giữa các lần chạy, nhưng container vẫn có thể gặp lỗ hổng khi runtime hoặc chạy sai cấu hình, secret, capability và quyền mount.

### 6.4. Pin digest khác pin một platform

Dockerfile hoặc CLI có thể chỉ định platform:

```dockerfile
# Ví dụ định hướng, không phải Dockerfile áp dụng chung cho mọi build.
FROM --platform=linux/amd64 registry.example.com/team/api@sha256:<DIGEST_INDEX_THUC>
```

Tuy nhiên, hardcode `FROM --platform=linux/amd64` trong Dockerfile reusable thường **làm mất khả năng build multi-platform** và có thể bị các công cụ lint cảnh báo. Trong pipeline phát hành đa kiến trúc, thường nên chọn platform ở **lệnh build/deploy**, đồng thời ghi nhận digest index và các platform manifests tương ứng.

Khi đưa một image digest lên node khác kiến trúc, cần kiểm tra platform availability và compatibility. Digest index không khiến một binary amd64 chạy natively trên arm64.

## 7. Tag immutability và digest retention là hai vấn đề vận hành

Một registry có thể cấu hình:

- **Immutable tags:** giới hạn việc di chuyển tag sau khi tạo.
- **Retention/garbage collection:** quyết định giữ bao lâu những manifest, blobs và artifacts không còn tham chiếu.
- **Access control:** ai có quyền push, tag, delete hoặc thay đổi registry policy.

Giữ tag immutable giúp ngăn ghi đè tag theo policy, nhưng **không đồng nghĩa manifest và signatures/attestations chắc chắn được lưu giữ vô hạn**.

Một digest cố định cũng không bảo đảm registry sẽ **luôn phục vụ** nội dung đó. Khi manifest bị xóa hoặc garbage-collect, pull theo digest có thể thất bại, dù digest vẫn định danh đúng nội dung cũ. Vì vậy release production còn cần:

1. **Quy tắc retention** cho image manifests, index và referenced blobs.
2. Backup/mirror hoặc registry availability theo RTO/RPO của tổ chức.
3. Lưu metadata release và bằng chứng xác minh đi kèm.
4. Quy trình thu hồi và phản ứng khi một digest bị phát hiện không đáng tin.

Tóm lại, digest mang lại **content identity**, không tự giải quyết **availability**.

## 8. Bằng chứng nguồn gốc: cần biết “ai, từ đâu, build bằng gì”

Giả sử team nhận được reference:

```text
registry.example.com/payments/api@sha256:<DIGEST_DA_GHI_NHAN>
```

Digest giúp cố định một đối tượng trong registry. Nhưng làm sao biết đối tượng đó thực sự được tạo từ repository ứng dụng thanh toán, tại commit đã review, bằng workflow phát hành của tổ chức, chứ không phải một image được người lạ push vào repository?

Đó là bài toán **software provenance** — bằng chứng về **nguồn gốc và quá trình hình thành artifact**.

### 8.1. Provenance attestation là gì?

Một *attestation* là một phát biểu có cấu trúc về artifact, thường gồm:

- **Subject**: artifact nào đang được mô tả, thường gắn với digest của image/manifest.
- **Predicate type**: loại thông tin phát biểu, chẳng hạn build provenance theo định dạng liên quan SLSA.
- **Predicate**: nội dung khai báo về nguồn mã, builder, build workflow, đầu vào và môi trường thực hiện.
- **Danh tính người phát hành/builder và bằng chứng toàn vẹn**, nếu attestation được ký hoặc được liên kết với một cơ chế attested trust chain phù hợp.

Ví dụ **mang tính cấu trúc**, không phải file attestation thật:

```json
{
  "_type": "https://in-toto.io/Statement/v1",
  "subject": [
    {
      "name": "registry.example.com/payments/api",
      "digest": {
        "sha256": "DIGEST_DUOC_XAC_MINH"
      }
    }
  ],
  "predicateType": "https://slsa.dev/provenance/v1",
  "predicate": {
    "buildDefinition": {
      "buildType": "https://example.com/build-workflow",
      "externalParameters": {
        "repository": "https://example.com/org/payments-api",
        "revision": "COMMIT_DUOC_REVIEW"
      }
    },
    "runDetails": {
      "builder": {
        "id": "https://example.com/trusted-builder"
      }
    }
  }
}
```

Trên đây chỉ là **mô hình học tập rút gọn** để nhìn thấy `subject`, `predicateType` và thông tin nguồn/builder; không phải một attestation tuân thủ đầy đủ mọi yêu cầu của SLSA provenance v1, cũng không chứa chữ ký để verify. Trong attestation thực tế, field names, metadata, external parameters và resolved dependencies phải được diễn giải theo **đúng schema và build type**.

**Bài học:** attestation là một **claim có cấu trúc**. Nó trở thành bằng chứng đáng tin chỉ khi verifier kiểm tra được tính toàn vẹn, nguồn phát hành và các claim phù hợp với policy.

### 8.2. `in-toto`, SLSA và OCI artifact liên quan thế nào?

- **in-toto Statement** cung cấp khuôn dạng phổ biến để gắn một phát biểu có kiểu `predicateType` với `subject`.
- **SLSA build provenance** mô tả quá trình build, các đầu vào và builder theo schema/quy tắc tương ứng; mức assurance phụ thuộc cách build và bằng chứng được tạo, không chỉ sự hiện diện của JSON.
- **OCI artifact/attestation distribution** là cách lưu/phân phối metadata bên cạnh hoặc liên kết tới image qua registry và công cụ hỗ trợ.
- **Chữ ký số** hoặc cơ chế xác thực tương đương giúp gắn artifact/attestation với một danh tính hoặc khóa đáng tin theo trust policy.

Các khái niệm này có quan hệ nhưng **không phải đồng nghĩa**. Một file provenance JSON chưa ký có thể bị thay thế. Một chữ ký của kẻ tấn công trên provenance sai vẫn có thể verify toán học, nhưng **không đạt trust policy** của doanh nghiệp.

### 8.3. Cần kiểm chứng những thuộc tính nào?

| Câu hỏi của verifier | Thông tin/bằng chứng cần so sánh | Rủi ro nếu bỏ qua |
|---|---|---|
| Attestation thực sự gắn với image sẽ chạy? | Subject name và digest so với image digest/index/platform manifest được phép | Chấp nhận chứng cứ của image khác |
| Ai tạo và ký? | Public key hoặc certificate identity, issuer, trust root | Chấp nhận chữ ký của một người không được ủy quyền |
| Nguồn mã có đúng? | Repository URI, commit SHA, tag/ref theo policy | Build từ fork/branch lạ |
| Build workflow có đúng? | Workflow identity, builder ID, build type, parameters | Chấp nhận artifact tự build trên máy cá nhân |
| Input dependency có được kiểm soát? | Materials/resolved dependencies, lockfiles, base image digests | Build dùng nguồn phụ thuộc không được duyệt |
| Attestation có nhất quán về thời gian/chính sách? | Timestamp/release event, certificate validity/log evidence khi áp dụng | Dùng bằng chứng đã hết hiệu lực hoặc bị thu hồi theo policy |
| Image có được phê duyệt để deploy? | Scan, kiểm thử, policy admission, release approval | Artifact hợp lệ về nguồn gốc nhưng không đạt chất lượng/an toàn |

**Không chỉ kiểm tra chữ ký “valid=true”**. Danh tính ký phải nằm trong allowlist của tổ chức, subject phải bằng digest dự kiến, và những claim về repository/commit/builder phải tương thích với release được yêu cầu.

## 9. Chữ ký, provenance, SBOM và vulnerability scan khác nhau ở đâu?

| Cơ chế | Câu hỏi chính | Có chứng minh trực tiếp điều gì? | Không bảo đảm |
|---|---|---|---|
| **Tag** | Release được gọi bằng tên nào? | Alias/reference tại lúc tra cứu | Nội dung bất biến, nguồn phát hành |
| **Digest** | Chính xác manifest/index nào? | Content identity và kiểm tra thay đổi nội dung | Chủ sở hữu, chất lượng và tính an toàn |
| **Digital signature** | Ai/khóa nào đã ký claim hoặc artifact? | Tính toàn vẹn và xác thực theo khóa/danh tính được verify | Nguồn commit/build đúng nếu chữ ký không chứng minh điều đó |
| **Provenance attestation** | Artifact được build từ nguồn nào và bằng quy trình gì? | Các claim về nguồn, builder, workflow, materials được xác thực theo trust chain | Code không có bug hay dependency sạch |
| **SBOM** | Artifact chứa những thành phần/phụ thuộc nào? | Danh mục component theo phạm vi scanner và thời điểm tạo | Tất cả component đã được liệt kê, không có vulnerability |
| **Vulnerability scan** | Có CVE/malware/policy issue đã biết nào không? | Phát hiện dựa trên cơ sở dữ liệu và phương pháp scan tại thời điểm kiểm tra | Không có zero-day, không có hành vi độc hại |
| **Runtime controls** | Container được phép làm gì khi chạy? | Hạn chế quyền tác động lúc runtime | Image vốn có nguồn gốc hợp lệ |

### 9.1. Signature không phải provenance

Nếu một image được ký bằng khóa hợp lệ, verifier có thể kết luận image digest phù hợp với chữ ký dưới khóa được tin cậy. Nhưng nếu không có claim về source commit và builder, vẫn **không chứng minh image được build từ mã đã review theo quy trình mong muốn**.

### 9.2. Provenance không phải SBOM

Provenance có thể nói “builder X build từ commit Y và base image digest Z”. SBOM có thể liệt kê “image có package A, B, C”. Hai loại metadata bổ sung cho nhau:

- Provenance giúp trace quá trình hình thành artifact.
- SBOM giúp inventory phần mềm và hỗ trợ theo dõi lỗ hổng/license.

Một SBOM đẹp nhưng không liên kết đúng image digest có thể thuộc build khác. Một provenance đã verify nhưng chứa component có CVE nghiêm trọng vẫn có thể cần bị chặn deploy.

### 9.3. Verification và policy khác nhau

**Verification** trả lời câu hỏi “chữ ký, claim và ràng buộc mật mã có hợp lệ không?”. **Policy evaluation** trả lời “artifact này có được phép chạy trong môi trường này không?”.

Ví dụ một attestation được ký đúng bởi CI thử nghiệm nhưng policy production chỉ tin release workflow được phê duyệt. Verification kỹ thuật có thể thành công, **policy production vẫn phải từ chối**.

## 10. BuildKit/Buildx có thể phát hành provenance và SBOM như thế nào?

Docker Buildx hỗ trợ tạo build attestations với các tùy chọn phù hợp theo phiên bản Buildx, builder và exporter. Trong một pipeline build hướng registry, có thể cấu hình:

```bash
# TEMPLATE: chỉ thực hiện trong pipeline có registry, credentials
# và quyền publish được tổ chức cho phép.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --provenance=mode=max \
  --sbom=true \
  --tag registry.example.com/team/api:1.4.2 \
  --push \
  .
```

Giải thích:

1. `--platform` yêu cầu build cho các nền tảng được chỉ định; không tự bảo đảm test đã chạy trên cả hai kiến trúc.
2. `--provenance=mode=max` yêu cầu phát hành provenance chi tiết hơn mức tối thiểu theo khả năng BuildKit hiện tại.
3. `--sbom=true` yêu cầu tạo SBOM attestation nếu builder/scanner hỗ trợ.
4. `--tag` đặt tag cho kết quả publish.
5. `--push` xuất image và metadata phù hợp lên registry, thay vì chỉ nạp image vào image store local.

Đây là **ví dụ lệnh định hướng**, không chạy nguyên văn vì registry và repository chỉ là placeholder. Lệnh cần builder, registry hỗ trợ metadata/attestations và quyền push phù hợp.

### 10.1. Không đồng nghĩa `--provenance` tự ký bằng danh tính đáng tin

**Tạo provenance khác với ký và kiểm chứng provenance.** Việc BuildKit có thể tạo attestation không tự chứng minh rằng:

- CI builder là builder được tổ chức phê duyệt.
- Source repository/commit đã được review.
- Attestation đã được ký bởi identity nằm trong trust policy.
- Registry đã lưu và cho phép truy xuất attestation bằng cơ chế mà verifier hỗ trợ.

Muốn dùng provenance làm release gate, phải thiết kế **end-to-end trust chain**, gồm identity của builder, quyền truy cập workflow, cơ chế ký/phát hành, cách discovery và verifier policy.

### 10.2. `mode=max` có thể chứa metadata nhạy cảm

Provenance chi tiết có thể bộc lộ build arguments, source/build metadata hoặc thông tin khác tùy builder/phiên bản. **Không truyền secret qua `ARG` hoặc hardcode token vào Dockerfile**; dùng cơ chế BuildKit secrets/SSH mounts khi phù hợp và rà soát metadata trước khi publish.

`mode=min` và `mode=max` có mục tiêu cân bằng mức chi tiết khác nhau; chọn theo chính sách tổ chức thay vì mặc định mode max luôn phù hợp cho image public.

### 10.3. Exporter và registry có ảnh hưởng đến attestation

Attestations thường liên kết với output image khi dùng **registry-compatible exporter** và registry có khả năng lưu/phân phối artifacts tương ứng. Một đường dẫn như **build local rồi `docker save`/`load`** hoặc dùng image store không hỗ trợ metadata liên quan có thể **không bảo toàn đầy đủ attestations**.

Sau khi build/push, pipeline nên xác minh thật:

- Image digest từ registry là gì?
- Attestation/SBOM có được publish và truy xuất không?
- Subject trong attestation trỏ tới manifest/index nào?
- Chữ ký hoặc certificate identity có được verify đúng không?
- Tool mà production sử dụng có tìm/hiểu metadata đó không?

Không dùng output “Build successful” như bằng chứng các bước supply-chain verification đã hoàn tất.

### 10.4. Đọc descriptor từ registry

```bash
# TEMPLATE: dùng repository/tag thật sau khi publish.
docker buildx imagetools inspect registry.example.com/team/api:1.4.2
```

Output có thể liệt kê index, platform manifests và metadata phụ thuộc builder/registry. Khi cần xem JSON của manifest/index, công cụ hỗ trợ tham số `--raw`; nhưng **không phải mọi attestation được biểu diễn theo cùng một hình thức trong mọi registry**. Cần dùng verifier/OCI artifact discovery phù hợp để liên kết metadata với subject.

Đặc biệt, một số hình thức build attestation multi-platform có thể được biểu diễn qua descriptor với platform không chỉ định (`unknown/unknown`) để mang metadata; chúng **không phải một binary container mới cần deploy**. Phải hiểu loại descriptor trước khi kết luận index bị sai.

## 11. Ví dụ một quy trình release có thể audit

Giả sử tổ chức chuẩn bị phát hành `payment-api` phiên bản `1.4.2`. Một quy trình có thể:

```mermaid
flowchart TD
    A["Commit/release được review"] --> B["CI workflow được phê duyệt"]
    B --> C["Build image trên builder đáng tin"]
    C --> D["Push image, SBOM và provenance"]
    D --> E["Ghi nhận registry digest"]
    E --> F["Verify signature/attestation identity"]
    F --> G{"Subject, source, builder, policy đúng?"}
    G -->|"Không"| H["Reject / quarantine release"]
    G -->|"Có"| I["Scan, tests, approval"]
    I --> J{"Đạt quality/security gate?"}
    J -->|"Không"| H
    J -->|"Có"| K["Deploy repo@sha256:digest"]
    K --> L["Ghi audit: digest + provenance + policy"]
```

### 11.1. Bước 1 — Chốt nguồn mã

Release metadata nên ghi:

- URL repository/organization chính thức.
- Commit SHA đầy đủ của mã được build.
- Release tag/ref hoặc pull request đã được phê duyệt.
- Lockfiles, base image policy và nguồn dependency.
- CI workflow và builder identity được cho phép.

Không cho một người không được ủy quyền đổi pipeline build, source repository hoặc signing identity mà vẫn được release gate tin cậy.

### 11.2. Bước 2 — Build/push và chốt digest

CI build một lần cho các platform đã định, xuất image và attestations lên registry được quản lý. Sau publish, CI đọc digest **từ registry**, xác định đó là index hay per-platform manifest rồi lưu vào release metadata.

Không chốt digest bằng cách tự lấy `.Id` của image local rồi giả định nó là OCI manifest digest. Không dựa vào tag để deploy sau khi tag đã có thể di chuyển.

### 11.3. Bước 3 — Xác minh danh tính và subject

Verifier kiểm tra:

- Chữ ký cryptographic/certificate chain theo trust root.
- Identity người phát hành hoặc workflow có đúng allowlist.
- Digest subject bằng digest mà deploy sẽ dùng.
- Source repo và commit trong provenance khớp release.
- Builder/workflow/mode đạt policy của tổ chức.
- Bằng chứng còn hợp lệ và không bị từ chối bởi revocation/incident response policy khi áp dụng.

**Chỉ cần một bước bị bỏ qua có thể làm mối liên kết bị đứt.** Ví dụ signature gắn digest A mà Compose lại deploy digest B do tag được tra cứu lần nữa.

### 11.4. Bước 4 — Triển khai reference immutable

Manifest triển khai nên dùng dạng:

```yaml
services:
  payment-api:
    image: registry.example.com/payments/api@sha256:<DIGEST_INDEX_DA_VERIFY>
    restart: unless-stopped
```

Template không thể chạy nguyên văn; thay bằng digest thật. Nếu dùng multi-platform, ghi nhận platform test/policy và những manifest được index tham chiếu. Khi pull/run, runtime cần được cấu hình để **không âm thầm quay về tag không pin** nếu digest không tồn tại.

### 11.5. Bước 5 — Lưu evidence và phản ứng khi có sự cố

Release record nên chứa:

| Trường | Ví dụ/mục đích |
|---|---|
| Source commit | Khoanh vùng mã nguồn chính xác |
| OCI digest và platform | Khoanh vùng image thực tế |
| Signature verification result | Biết identity và key/cert policy đã dùng |
| Provenance verification result | Biết builder, source và subject |
| SBOM digest/location | Điều tra component khi có CVE mới |
| Scan/test results và thời điểm | Phân biệt image đã duyệt tại thời điểm nào |
| Release approval | Biết ai hoặc gate nào đã chấp nhận |
| Deployed digest tại mỗi environment | So sánh staging với production |

Nếu phát hiện compromise hoặc CVE mới, có thể tìm những môi trường đang chạy **đúng digest** và xác định artifacts cùng nguồn build. Khả năng trace này quan trọng hơn việc chỉ nhớ “đã deploy tag stable”.

## 12. Xác minh chữ ký và provenance: đừng tin output khi chưa có policy

Các hệ thống có thể dùng công cụ ký/kiểm chứng image và attestation như **Sigstore Cosign**, chính sách admission và hệ thống CI/CD riêng. Cú pháp chính xác phụ thuộc tool/version, kiểu khóa hay keyless OIDC và cách registry lưu artifacts.

### 12.1. Minh họa việc verify signature theo public key

```bash
# TEMPLATE MINH HỌA: yêu cầu cài cosign và file public key đã
# được cấp phát, kiểm tra fingerprint qua kênh tin cậy.
cosign verify \
  --key /trusted/keys/publisher.pub \
  registry.example.com/payments/api@sha256:<DIGEST_DA_VERIFY>
```

Đây không phải lệnh chạy được khi chưa có real key/digest. Ý nghĩa:

- Public key phải được **pin và phân phối theo kênh đáng tin**.
- Registry reference phải gắn với digest đã duyệt.
- Một chữ ký hợp lệ chỉ cho thấy artifact được ký bằng private key tương ứng, **không tự kiểm tra source repository/commit** nếu thiếu provenance/policy.

Nếu private key bị đánh cắp, signature vẫn có thể verify về mặt toán học; tổ chức cần quản lý khóa, rotation, thu hồi và phản ứng sự cố.

### 12.2. Minh họa policy keyless/certificate identity

Ở mô hình keyless, verifier có thể kiểm tra danh tính workflow và certificate OIDC issuer đã được policy cho phép. Với các phiên bản Cosign có hỗ trợ, ý tưởng lệnh có thể là:

```bash
# TEMPLATE; identity/issuer phải đúng với release workflow của bạn.
cosign verify \
  --certificate-identity \
  "https://github.com/ORG/REPO/.github/workflows/release.yml@refs/tags/v1.4.2" \
  --certificate-oidc-issuer \
  "https://token.actions.githubusercontent.com" \
  registry.example.com/payments/api@sha256:<DIGEST_DA_VERIFY>
```

**Không dùng wildcard rộng cho certificate identity** kiểu “bất kỳ GitHub workflow nào” nếu production chỉ cho một repository/release workflow. Phải kiểm tra chính sách CA, OIDC issuer, identity syntax và transparency/log evidence theo mô hình ký được triển khai thực tế.

### 12.3. Verify attestation cần thêm bước kiểm tra predicate

Đối với provenance, không đủ chỉ chạy một lệnh thấy “signature valid”. Cần:

1. Phát hiện các attestation gắn với **subject digest** dự kiến.
2. Verify chữ ký/identity của attestation theo trust root.
3. Parse in-toto Statement và `predicateType` đúng schema SLSA/loại phát biểu mong muốn.
4. So sánh `subject.digest`, source commit, repository, builder/workflow và dependency claims với release policy.
5. Reject nếu field thiếu, không khớp, không chứng minh được hoặc không đạt security gate.

Các lệnh `cosign verify-attestation`/mức predicate type và cách xuất JSON có thể khác theo phiên bản/cơ chế lưu OCI metadata, nên không thay thế bằng cách copy một snippet CLI chưa được thử trong môi trường thật. Thiết lập verifier có kiểm thử, output có cấu trúc và fail-closed cho production.

### 12.4. Docker CLI không mặc nhiên thực thi trust policy

`docker pull registry/image@sha256:...` kiểm tra và tải theo cơ chế registry/content addressing, nhưng **Docker Engine không mặc nhiên thực hiện toàn bộ policy về nguồn commit, chữ ký, SLSA provenance và SBOM**. Các bước ấy phải được kết nối vào CI/CD, admission controller hoặc hệ thống triển khai phù hợp.

Một pipeline làm:

```text
docker pull ...@sha256:...
docker compose up -d
```

chỉ pin và chạy image. **Không nên mô tả đó là “đã verify nguồn gốc”** nếu thực tế chưa có verifier kiểm tra danh tính và attestation.

## 13. Những tình huống rủi ro cần phân biệt

### 13.1. Tag được phép overwrite sau khi team đã kiểm thử

Giả sử CI kiểm thử `registry/team/api:stable` tại thời điểm A. Sau đó một user có quyền push trỏ `stable` sang image khác tại thời điểm B. Production chạy:

```bash
docker compose pull
docker compose up -d
```

Nếu Compose file chỉ dùng tag `stable`, môi trường có thể lấy **nội dung khác với bản CI đã kiểm thử**. Biện pháp: chốt image digest đã được kiểm thử, kiểm chứng bằng chứng nguồn gốc, rồi deploy đúng digest đó.

### 13.2. Digest cố định nhưng chứa lỗ hổng mới được công bố

Một bản release pin `@sha256:...` có thể có dependency chứa CVE được phát hiện vài tuần sau khi triển khai. Digest không thay đổi vì **image cũ vẫn là image cũ**.

Do đó cần:

- Theo dõi CVE theo **SBOM/digest** của image đã deploy.
- Đánh giá mức độ khai thác, bề mặt tấn công và biện pháp giảm thiểu.
- Tạo **image mới**, xác minh và phát hành **digest mới** khi cần cập nhật.
- Rollout và rollback theo release metadata; không cho một tag trôi nổi âm thầm đổi production.

Pin digest tăng khả năng tái hiện nhưng cần đi kèm **chu kỳ cập nhật bảo mật chủ động**.

### 13.3. Image có chữ ký hợp lệ nhưng từ builder không được duyệt

Giả sử một image được ký bằng khóa của môi trường dev. Chữ ký verify thành công, nhưng production policy chỉ cho builder/workflow của CI release và source repository chính thức.

Kết quả đúng: **từ chối deploy**, dù chữ ký hợp lệ. Chữ ký xác nhận điều mà khóa/danh tính thực sự ký; nó không tự cấp quyền phát hành production.

### 13.4. Provenance có subject A nhưng runtime deploy B

Attestation ghi `subject.digest=A`, còn manifest Compose dùng `B`. Chỉ vì hai image cùng tag `1.4.2` không có nghĩa A và B tương đương.

Kết quả đúng: **từ chối**, điều tra vì sao digest được đổi. Không “sửa” bằng cách bỏ kiểm tra subject hoặc cho phép một prefix digest ngắn.

### 13.5. Hai kiến trúc khác nhau dưới một index

Một OCI image index pin theo digest có thể chứa nhiều manifests. CI đã chạy test mạnh trên amd64 nhưng chưa thử arm64; production có node arm64.

Index digest vẫn cố định, nhưng **test coverage chưa bao trùm nền tảng được triển khai**. Policy nên xác định platforms được phép, các manifests được verify và bằng chứng test tương ứng.

### 13.6. Builder bị compromise hoặc workflow bị thay đổi

Provenance do một builder bị xâm nhập sinh ra có thể chứa các claim giả hoặc build từ dependency bị cấy mã. Một signer/attestor chỉ có ích nếu nguồn claim đáng tin.

Các lớp kiểm soát quan trọng:

- Bảo vệ repository và branch/tag, review thay đổi workflow.
- Giới hạn quyền CI runner và registry credentials.
- Dùng isolated/ephemeral build environments khi kiến trúc cho phép.
- Khóa dependencies, base image theo digest, kiểm soát network egress/caches.
- Dùng builder identity/trust root được policy phê duyệt.
- Giám sát sự kiện phát hành bất thường và quản lý revocation/incident response.

**Provenance có giá trị khi quá trình tạo bằng chứng được bảo vệ**, không phải chỉ vì có một file JSON đẹp.

### 13.7. Registry không còn giữ digest hoặc metadata đính kèm

Một artifact có digest đúng nhưng không pull được vì registry xóa manifest, thu hồi quyền, đổi policy hoặc gặp sự cố. Cũng có thể image còn nhưng attestations đã mất hoặc không được copy sang registry mirror.

Biện pháp: retention/mirroring cho **cả image lẫn metadata cần verify**, kiểm thử restore, quản lý artifact dependencies, và quyết định fail-closed/fallback có kiểm soát. **Không tự rơi về một tag chưa verify** chỉ để hệ thống khởi động.

## 14. Quy trình chẩn đoán khi image hoặc bằng chứng không khớp

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Hai máy chạy cùng tag nhưng image IDs khác nhau | Tag di chuyển, nền tảng khác, pull/cached state khác | Xem manifest/index digest, platform và registry tại mỗi thời điểm |
| CI test pass nhưng production dùng code khác | Deploy theo mutable tag sau test | Gắn build/test/release với digest duy nhất |
| `docker image inspect .Id` không bằng digest registry | Image ID/config digest khác manifest/index digest | Kiểm tra `RepoDigests` và `imagetools inspect` |
| `RepoDigests` rỗng | Image build/load/retag local hoặc store chưa có registry metadata | Kiểm tra digest ở remote registry sau push |
| Pull theo digest báo `manifest unknown` | Digest không có trong repository/registry được tra cứu, retention/xóa hoặc typo | Kiểm tra repository, digest, quyền và registry |
| Pull digest trên arm64 thất bại | Pin per-platform manifest amd64, hoặc index thiếu arm64 | Kiểm tra index/platform manifests |
| Tag immutable nhưng image vẫn không đáng tin | Immutability chỉ chặn ghi đè tag, không kiểm chứng publisher/build | Kiểm tra signature, provenance và release policy |
| Signature verify thất bại | Sai subject, signing key/cert, registry ref, format hoặc policy | Kiểm tra exact digest, key fingerprint, signer identity |
| Signature hợp lệ nhưng policy vẫn reject | Signer không được production tin cậy | So sánh allowlist danh tính và release workflow |
| Provenance tìm được nhưng source commit khác | Attestation thuộc build khác hoặc source không được duyệt | Kiểm tra subject/repository/commit và CI job |
| Provenance có nhưng chưa ký | Chỉ có claim, chưa chứng minh danh tính bên tạo | Thiết lập signed attestation và trust chain |
| `buildx imagetools inspect` có `unknown/unknown` | Metadata/attestation descriptors đi kèm index | Phân loại descriptor, không coi đó là platform ứng dụng |
| SBOM không có sau `docker load` | Đường export/store không giữ attestation metadata | Kiểm tra exporter/registry artifact support |
| Scan không phát hiện CVE nhưng app vẫn lỗi | Scanner có phạm vi và thời điểm nhận diện giới hạn | Test/runtime hardening, liên tục cập nhật vuln database |
| Buildx provenance quá chi tiết lộ metadata | `mode=max` chứa thông tin không phù hợp để public | Rà soát build args, secrets, policy và mode phù hợp |
| Digest giữ nguyên nhưng rollout lỗi | Cấu hình runtime, secret, platform, dependency hoặc storage khác | Kiểm tra Compose config, env, mounts, host và logs |
| Registry dùng mirror đổi digest sau copy | Manifest/media type/serialization bị chuyển đổi | Đối chiếu artifact sau copy, verify lại digest và attestations |
| Image được push nhưng attestation không tìm thấy | Builder/exporter/registry không hỗ trợ hoặc metadata chưa được publish | Xem build output, registry capabilities và discovery tool |
| Rollback bằng tag cũ cho ra bytes mới | Tag cũ có thể đã bị trỏ sang build khác | Rollback theo digest đã lưu và verify |

### 14.1. Bộ lệnh kiểm tra ở đúng phạm vi

```bash
# Xác định Docker Engine hiện tại.
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'

# Nếu đã pull image cụ thể:
docker image inspect alpine:3.20 \
  --format 'Id={{.Id}} RepoDigests={{json .RepoDigests}}'

# Nếu có Buildx và có kết nối registry:
docker buildx imagetools inspect alpine:3.20

# Khi dùng Compose file thực có khai báo image:
docker compose config
docker compose images
docker compose ps -a
```

Không so sánh `docker compose config` của một thư mục với image của project khác. Nếu chạy Compose với `-f`/`-p` hoặc Docker context khác, hãy dùng cùng tham số để tránh chẩn đoán nhầm.

### 14.2. Chẩn đoán theo lớp thay vì đoán từ tag

```mermaid
flowchart TD
    A["Image release bị nghi không đúng"] --> B{"Đúng registry/repository và context?"}
    B -->|"Không"| C["Sửa endpoint / access / project"]
    B -->|"Có"| D{"Digest thật được xác định?"}
    D -->|"Không"| E["Inspect manifest/index và RepoDigests"]
    D -->|"Có"| F{"Signature + attestation subject khớp?"}
    F -->|"Không"| G["Reject, điều tra provenance"]
    F -->|"Có"| H{"Signer, source, builder đúng policy?"}
    H -->|"Không"| G
    H -->|"Có"| I{"Scan/test/platform/policy đạt?"}
    I -->|"Không"| J["Block release và sửa nguồn"]
    I -->|"Có"| K["Deploy digest, ghi evidence"]
```

## 15. Một chính sách phát hành tối thiểu có thể kiểm tra

Một tổ chức có thể định nghĩa **policy cho production** theo các tiêu chí:

| Điều kiện | Quy tắc ví dụ | Hành động khi không đạt |
|---|---|---|
| Registry/repository | Chỉ image từ registry nội bộ và namespace được duyệt | Reject |
| Reference triển khai | Bắt buộc `repository@sha256:digest` | Reject tag-only |
| Platform | Chỉ platforms đã test | Reject unsupported platform |
| Signature identity | Khóa/certificate identity nằm trong allowlist | Reject |
| Provenance subject | Digest đúng image sẽ deploy | Reject |
| Source repository | URL chính thức và commit được review | Reject |
| Trusted builder | Builder/workflow được CI policy công nhận | Reject |
| Dependency controls | Base image/dependency policy đạt | Reject hoặc review có kiểm soát |
| SBOM/vuln scan | Có inventory và scan theo policy, ngưỡng rủi ro rõ ràng | Reject hoặc exception có thời hạn |
| Evidence retention | Lưu đủ digest, result và provenance để audit | Chưa deploy khi thiếu evidence cần thiết |

**Không phải mọi team đều cần cùng một policy**, nhưng phải chỉ ra rõ tiêu chí nào là bắt buộc, tiêu chí nào cho phép ngoại lệ và ai có quyền duyệt ngoại lệ.

### 15.1. Đừng thay thế fail-closed bằng fallback không kiểm chứng

Một anti-pattern:

```text
Verify provenance lỗi
    ↓
“Thử pull :latest cho dễ”
    ↓
Deploy image chưa được kiểm chứng
```

Nếu registry/provenance verifier tạm lỗi, giải pháp hợp lý có thể là **tạm dừng rollout**, dùng digest đã được verify trước đó nếu chính sách cho phép và lưu bản ghi sự cố. Không mặc định nới policy chỉ để pipeline chuyển màu xanh.

### 15.2. Rollback cũng phải pin và verify

Một rollback an toàn dựa trên:

- Digest đã từng được deploy/verify và vẫn có thể pull.
- Manifest/attestations gắn đúng digest đó.
- Tính tương thích schema/database và runtime config hiện tại.
- Kết quả kiểm tra bảo mật hiện tại: một bản cũ có thể đã bị phát hiện CVE hoặc bị thu hồi.

**“Version cũ” không đồng nghĩa “vẫn an toàn”.** Rollback phải là một release có kiểm soát, không phải đổi tag `stable` bằng tay rồi bỏ qua gate.

### 15.3. Tách quyền để giảm supply-chain tampering

Không nên cấp cùng một tài khoản quyền:

1. Sửa mã và thay CI release workflow không qua review.
2. Push vào repository production và ghi đè tags.
3. Ký mọi image bằng identity production.
4. Duyệt policy exception và deploy thẳng vào môi trường production.

Phân tách quyền, bảo vệ signing identity và giới hạn credential của CI runner giúp giảm rủi ro khi một tài khoản bị chiếm. Quyền quản trị registry và quyền đọc/ghi attestations cũng phải nằm trong mô hình đe dọa.

## 16. Checklist trước khi chấp nhận một image vào production

1. Ghi rõ **registry/repository đầy đủ**, không tin tên image gần giống.
2. Xác định tag chỉ là **alias mutable** trừ khi policy registry chứng minh giới hạn khác.
3. Lấy **digest từ registry** sau build/push, không nhầm image ID local với manifest/index digest.
4. Xác định digest thuộc OCI image index hay manifest một platform.
5. Nếu multi-platform, kiểm tra danh sách platforms, test coverage và manifests được tham chiếu.
6. Ghi release metadata: commit SHA, workflow, builder, output digest và timestamp.
7. Xác minh **signature identity** theo trust root/allowlist phù hợp.
8. Tìm và verify provenance attestation, không tin một file JSON chưa xác thực.
9. So sánh **subject digest** trong provenance với image digest sẽ deploy.
10. So sánh source repository/commit và builder với release policy.
11. Đánh giá SBOM, dependencies, vulnerability scan, license/policy theo thời điểm.
12. Bảo vệ CI/CD credentials, signing key hoặc keyless identity, build cache và registry permissions.
13. Đảm bảo attestations và image có **retention/discovery** phù hợp cho vận hành và audit.
14. Dùng `FROM ...@sha256:...` để pin base image trong build khi policy yêu cầu.
15. Dùng `image: repo@sha256:digest` trong Compose/deployment manifest thay vì tag-only.
16. Sau deploy, ghi lại **digest thực được chạy** và platform của môi trường.
17. Có quy trình cập nhật digest khi base image/CVE thay đổi, không “đóng băng” bỏ quên.
18. Chuẩn bị rollback theo digest được phê duyệt, kiểm tra tương thích dữ liệu.
19. Xác định hành vi khi verification thất bại: reject, alert, exception được duyệt, không fallback `latest`.
20. Duy trì runtime hardening: non-root, capabilities, secret isolation, network, resources và monitoring.

## 17. Câu hỏi tự kiểm tra

1. Tag `stable` khác digest ở đặc điểm quan trọng nào?
2. Vì sao tag dạng phiên bản `1.4.2` vẫn có thể không bất biến?
3. Registry tag immutability có thay thế chữ ký số và provenance không?
4. Pin `@sha256:...` có chứng minh image do đúng CI build không?
5. Một digest của image độc hại có hợp lệ theo SHA-256 không?
6. `docker image inspect .Id` khác `RepoDigests` như thế nào?
7. Vì sao `RepoDigests` có thể rỗng đối với image build local?
8. Khi pin multi-platform image index digest, mọi kiến trúc có cùng binary bytes không?
9. Vì sao CI nên test từng platform dù đã pin cùng index digest?
10. Tag `app:1.4.2@sha256:DIGEST` khác `app:1.4.2` về cơ chế chọn nội dung ra sao?
11. Vì sao một digest cũ có thể không pull được dù hash vẫn “đúng”?
12. `subject` trong in-toto attestation dùng để làm gì?
13. Provenance cần được kiểm tra những claim nào trước khi dùng trong release gate?
14. Vì sao signature hợp lệ của signer không được tin cậy vẫn phải bị từ chối?
15. Signature, provenance, SBOM và vulnerability scan giải quyết những câu hỏi khác nhau thế nào?
16. `docker buildx build --provenance=mode=max` có tự ký attestation bằng danh tính được production tin không?
17. Vì sao `mode=max` cần rà soát thông tin trước khi public?
18. Vì sao metadata provenance có thể không còn sau một luồng `docker save`/`load`?
19. `docker compose config` có tự xác minh image signature không?
20. Nếu attestation subject là digest A nhưng Compose deploy digest B, phải xử lý thế nào?
21. Một image đã pin digest có tự nhận bản vá CVE khi tag ở registry đổi không?
22. Vì sao rollback nên dùng digest đã ghi và đánh giá lại risk, không chỉ một tag `old-stable`?
23. Nếu registry có image nhưng thiếu attestation cần cho policy, có nên bỏ verify để deploy không?
24. Vì sao external OCI image digest không thay thế kiểm thử chức năng, cấu hình runtime và secret handling?
25. Những bằng chứng gì cần lưu để điều tra nhiều tháng sau khi một image bị phát hiện compromise?

### Gợi ý đối chiếu

- **Câu 1–5:** Tag là tên có thể đổi mapping; digest cố định nội dung nhưng không chứng minh tác giả. Một digest của mã độc vẫn là digest hợp lệ.
- **Câu 6–11:** Image ID/config digest khác manifest/index digest; multi-platform dùng manifests riêng; registry retention và availability khác content identity.
- **Câu 12–15:** Attestation gắn claim với subject; phải verify đúng identity, source, builder và predicate. Signature/SBOM/scan là các bằng chứng bổ sung, không thay thế nhau.
- **Câu 16–19:** Buildx có thể tạo metadata, không tự hoàn tất signing/trust policy; provenance chi tiết có thể lộ metadata; Compose config không phải verifier.
- **Câu 20–25:** Subject lệch thì reject; pin digest cần quy trình cập nhật bảo mật. Rollback, missing attestations và audit evidence đều phải theo policy, không tự bỏ gate.

**Kết luận:** **Tag** giúp con người và công cụ gọi một release bằng tên nhưng có thể đổi mục tiêu; **digest** ràng buộc nội dung manifest/index theo hash nhưng không chứng minh nguồn phát hành; **bằng chứng nguồn gốc** chỉ có ý nghĩa bảo mật khi được liên kết đúng subject digest và xác minh danh tính, source commit, builder cùng chính sách tin cậy. Khi kết hợp pin digest với signature/provenance verification, SBOM, scan, build controls và runtime hardening, pipeline Docker có thể tiến từ “pull image có vẻ đúng tên” sang **phát hành đúng artifact đã kiểm chứng và có khả năng truy vết khi xảy ra sự cố**.
