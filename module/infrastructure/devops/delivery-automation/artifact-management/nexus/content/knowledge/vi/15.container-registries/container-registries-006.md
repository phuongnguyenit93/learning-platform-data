# Phân biệt tag thay đổi được với digest định danh nội dung

> **Chương:** Container  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Docker/OCI image reference, tag, digest, manifest, image index đa kiến trúc và vận hành container registry trên Sonatype Nexus Repository. Tên repository, hostname và digest trong ví dụ là giả định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể phân biệt tag và digest; giải thích quan hệ giữa manifest, config, layers và image index; nhận diện rủi ro khi tag bị ghi đè; lấy digest từ registry; pin digest trong triển khai; chọn digest đúng cho image đa kiến trúc; và thiết kế CI/CD, rollback, retention an toàn.

**Nguyên tắc:** tag là tên tham chiếu thuận tiện; digest là định danh content-addressed của một object registry. Production nên giữ tag để tra cứu và digest để chỉ rõ nội dung đã duyệt.

## 2. Tag là tham chiếu, digest định danh nội dung

### 2.1. Tag

Image reference mẫu:

```text
registry.example.com/team/billing-api:1.4.2
```

Registry host là registry.example.com, image path là team/billing-api, tag là 1.4.2.

Tag là nhãn do publisher gán cho manifest hoặc image index. Tùy policy registry và quyền publisher, tag có thể được cập nhật để trỏ tới manifest khác. Những tên như latest, stable, 1.4 hay 1.4.2 không tự bất biến chỉ vì trông giống release version.

| Tag | Ý định | Rủi ro |
|---|---|---|
| latest | Bản mới nhất theo quy ước | Có thể đổi thường xuyên |
| main / develop | Build từ nhánh | Mỗi build có thể cập nhật |
| 1.4 | Dòng minor release | Có thể trỏ sang patch khác |
| 1.4.2 | Version cụ thể | Vẫn mutable nếu registry cho phép |
| sha-a1b2c3d | Liên hệ commit | Tag có thể bị ghi lại |

Tag là convention, không phải bằng chứng nội dung.

### 2.2. Digest

Digest là hash của bytes thuộc một object, thường là manifest hoặc image index. Nếu bytes object thay đổi, digest của object đó thay đổi. OCI Distribution Specification hỗ trợ truy cập manifest bằng tag hoặc digest.

```text
registry.example.com/team/billing-api@sha256:FULL_DIGEST
```

Trong lệnh thật phải dùng đầy đủ digest do registry trả về, không dùng chuỗi rút gọn.

| Thuộc tính | Tag | Digest |
|---|---|---|
| Ví dụ | billing-api:1.4.2 | billing-api@sha256:... |
| Bản chất | Nhãn tham chiếu | Hash của object |
| Có thể đổi nội dung được tham chiếu? | Có, nếu policy cho phép | Cùng digest xác định cùng bytes theo hash algorithm |
| Dễ đọc | Cao | Thấp |
| Hợp ghi release label | Có | Cần thêm image/tag |
| Hợp pin production | Không nên dùng một mình | Có |

Digest không đảm bảo object còn tồn tại trong registry hoặc có chữ ký/provenance đáng tin. Retention, authorization và security policy vẫn phải được quản lý.

### 2.3. Rủi ro khi deploy bằng tag

Giả sử QA pull billing-api:1.4.2 khi tag trỏ digest A. Một pipeline sau đó push lại tag đó với digest B. Nếu registry cho phép overwrite, production pull cùng tag có thể nhận digest B.

```mermaid
sequenceDiagram
  participant A as CI build A
  participant R as Nexus registry
  participant Q as QA
  participant B as CI build B
  participant P as Production
  A->>R: Push tag 1.4.2 -> digest A
  Q->>R: Pull tag 1.4.2
  R-->>Q: Manifest A
  B->>R: Push lại tag 1.4.2 -> digest B
  Note over R: Tag có thể trỏ sang B nếu được redeploy
  P->>R: Pull tag 1.4.2
  R-->>P: Manifest B
```

QA và production dùng cùng tag nhưng có thể chạy bytes khác nhau. SBOM, scan report, signature và rollback record của A có thể không mô tả B.

**Tag version không tự immutable.** Kiểm tra write/deployment policy của Nexus, quyền publisher và hành vi thật trong lab. Kết hợp tag policy ngăn overwrite, service account quyền tối thiểu, audit và digest pinning.

## 3. Cấu trúc OCI/Docker image

Image thông thường có manifest, config và layers. Manifest chứa descriptor tham chiếu config và từng layer theo digest.

```mermaid
flowchart TD
  T["Tag 1.4.2"] --> M["Image manifest"]
  M --> C["Config digest"]
  M --> L1["Layer digest A"]
  M --> L2["Layer digest B"]
```

Với image đa kiến trúc, tag có thể tham chiếu OCI image index hoặc Docker manifest list, chứa manifest con theo platform.

```mermaid
flowchart TD
  TAG["billing-api:1.4.2"] --> IDX["Index / manifest list digest"]
  IDX --> AMD["linux/amd64 manifest digest"]
  IDX --> ARM["linux/arm64 manifest digest"]
  AMD --> A["amd64 config + layers"]
  ARM --> B["arm64 config + layers"]
```

| Object | Ý nghĩa | Digest xác định |
|---|---|---|
| Image index / manifest list | Danh sách manifest theo platform | Bytes của index/list |
| Image manifest | Descriptor của config và layers | Bytes của manifest |
| Config blob | OS, architecture, command, environment, history | Bytes của config |
| Layer blob | Lớp filesystem | Bytes của layer |

**Không phải mọi digest đều cùng cấp.** Index digest khác child manifest digest. Nếu pin digest amd64 nhưng workload chạy arm64, runtime có thể không tìm được manifest phù hợp.

| Tình huống | Digest nên lưu |
|---|---|
| Một release chạy nhiều architecture | Index digest |
| Node pool amd64 cố định | Manifest digest amd64 nếu platform bị ràng buộc |
| Node pool arm64 cố định | Manifest digest arm64 |
| QA đa nền tảng | Index digest và test từng child manifest |
| SBOM riêng từng platform | Child digest và quan hệ tới index |
| Rollback đa kiến trúc | Index digest cũ còn được lưu |

Layer, config, manifest hoặc danh sách platform thay đổi sẽ tạo digest tương ứng khác. Chỉ đổi nhãn tag không làm digest cũ thay đổi.

## 4. Build once, verify once, deploy by digest

```mermaid
flowchart TD
  SRC["Source commit + pinned inputs"] --> BUILD["Build image once"]
  BUILD --> PUSH["Push candidate to Nexus hosted"]
  PUSH --> RESOLVE["Resolve tag to digest"]
  RESOLVE --> VERIFY["Test, scan, SBOM, provenance"]
  VERIFY --> APPROVE{"Approve exact digest?"}
  APPROVE -->|No| HOLD["Hold / reject"]
  APPROVE -->|Yes| RECORD["Release record: tag + digest"]
  RECORD --> PROMOTE["Expose same content"]
  PROMOTE --> DEPLOY["Deploy by digest"]
  DEPLOY --> RUNTIME["Verify runtime identity"]
```

1. **Build once:** build từ commit và inputs đã pin.
2. **Push candidate:** upload image tới Docker/OCI hosted.
3. **Resolve digest:** đọc digest registry trả về.
4. **Verify:** test, scan, SBOM, provenance, signature theo policy.
5. **Approve:** duyệt đúng digest, không chỉ tên tag.
6. **Promote same content:** đưa cùng artifact đến endpoint production theo workflow được hỗ trợ.
7. **Deploy by digest:** deployment tham chiếu digest đã duyệt.
8. **Runtime verify:** kiểm tra image identity thực tế và platform.

### 4.1. Pin base image và build inputs

Ví dụ Dockerfile:

```dockerfile
FROM node:22-alpine@sha256:BASE_IMAGE_DIGEST
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build
```

BASE_IMAGE_DIGEST phải thay bằng digest thật đã kiểm chứng. Pin base image, lockfile, builder/toolchain và source commit hỗ trợ build lặp lại. Không dựa vào tag mutable node:22-alpine khi cần kiểm soát chính xác inputs.

Ví dụ gắn source revision:

```bash
docker build \
  --label org.opencontainers.image.revision=FULL_GIT_SHA \
  --label org.opencontainers.image.version=1.4.2 \
  -t nexus.example/docker-incoming/team/billing-api:1.4.2 .
```

Thay FULL_GIT_SHA bằng commit thật. Label chỉ là metadata, không thay chữ ký hoặc attestation.

### 4.2. Push và lấy digest

Push vào Nexus hosted theo routing đã cấu hình:

```bash
docker push nexus.example/docker-incoming/team/billing-api:1.4.2
```

Dùng Buildx inspect:

```bash
docker buildx imagetools inspect \
  nexus.example/docker-incoming/team/billing-api:1.4.2
```

Output có thể hiển thị MediaType, Digest và platform manifests. Ghi digest đầy đủ, source commit, CI run ID, base image digest và SBOM/provenance liên quan.

Skopeo cũng có thể inspect:

```bash
skopeo inspect \
  docker://nexus.example/docker-incoming/team/billing-api:1.4.2

skopeo inspect --raw \
  docker://nexus.example/docker-incoming/team/billing-api:1.4.2
```

Không nhầm local image ID hoặc config digest với registry manifest/index digest.

### 4.3. Deploy bằng digest

```bash
docker pull \
  nexus.example/docker-prod/team/billing-api@sha256:FULL_DIGEST
```

Thay FULL_DIGEST bằng giá trị thật. Kubernetes Pod template cũng có thể tham chiếu registry/path@sha256:... Cấp credentials qua imagePullSecret hoặc credential provider; không ghi user/password trong manifest.

## 5. Multi-architecture bằng Buildx

```bash
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag nexus.example/docker-incoming/team/billing-api:1.4.2 \
  --push .
```

Registry có thể lưu index/manifest list tại tag và child manifests theo platform. Kiểm tra:

```bash
docker buildx imagetools inspect \
  nexus.example/docker-incoming/team/billing-api:1.4.2
```

Xác minh platform list đủ linux/amd64 và linux/arm64. Khi release, lưu index digest và child digest quan trọng; test từng platform. CD đa kiến trúc thường pin index digest để runtime tự chọn child manifest.

## 6. Docker/OCI repository trong Nexus

### 6.1. Hosted, proxy và group

| Type | Mục đích |
|---|---|
| Docker/OCI hosted | Lưu image do tổ chức push |
| Docker/OCI proxy | Cache image từ Docker Hub/upstream |
| Docker/OCI group | Endpoint đọc kết hợp hosted/proxy member |

Ví dụ: docker-hosted lưu image nội bộ; docker-hub-proxy lấy image public; docker-group cho consumer pull. Member order có thể ảnh hưởng nguồn image cùng tên/tag. Dùng namespace team, giới hạn quyền push và kiểm tra nguồn image.

### 6.2. Chọn Docker routing

| Routing | Image reference | Ghi chú |
|---|---|---|
| Path-based | nexus.example/docker-hosted/team/api:1.4.2 | Có từ Nexus 3.83.0; tên repo nằm trong path |
| Subdomain | docker-hosted.nexus.example/team/api:1.4.2 | Self-hosted; cần DNS/TLS và entitlement thích hợp |
| Port connector | nexus.example:18443/team/api:1.4.2 | Cấu hình connector/port |
| Reverse proxy | Theo mapping reverse proxy | Phải forward đúng Registry API |

Sonatype hướng dẫn chỉ dùng một routing method tại một thời điểm. Path-based routing **không thêm /repository/** vào image reference; đây là khác biệt với URL Maven/Raw thông thường.

Ví dụ path-based:

```bash
docker login nexus.example
docker pull nexus.example/docker-group/library/alpine:3.20
docker tag local-billing-api:1.4.2 nexus.example/docker-hosted/team/billing-api:1.4.2
docker push nexus.example/docker-hosted/team/billing-api:1.4.2
```

Với port connector, dùng host:port cho login và pull/push. Không trộn path-based với port/subdomain routing.

### 6.3. Authentication và TLS

Self-hosted Nexus có thể cần bật **Docker Bearer Token Realm** trong Security → Realms. Xác minh auth flow theo phiên bản. Login dùng registry host/port hoặc subdomain:

```bash
docker login nexus.example
```

Docker lưu credentials hoặc credential-helper reference trong cấu hình người dùng, thường là ~/.docker/config.json. Không commit file này, không in token trong CI log. Dùng HTTPS với certificate/CA được client tin cậy. Không dùng insecure registry như giải pháp lâu dài; sửa certificate chain.

## 7. Registry API và xác minh digest

OCI Distribution Specification dùng endpoint:

```http
GET /v2/<name>/manifests/<tag-or-digest>
```

Manifest được truy cập bằng tag hoặc digest. Client gửi header Accept phù hợp với Docker/OCI media types; registry trả manifest và digest header nếu hỗ trợ.

Khi xác minh:
1. Ghi repository và tag.
2. Ghi media type của object được trả về.
3. Đọc digest từ registry.
4. Khi cần, tính hash trên đúng bytes manifest.
5. Không hash file tar của docker save rồi gọi đó là registry manifest digest.
6. Không so index digest với child manifest digest như hai giá trị phải bằng nhau.

Media type negotiation có thể ảnh hưởng representation được trả về; ghi loại manifest đã inspect.

## 8. Immutable tag policy và quyền

Digest pinning không loại bỏ nhu cầu quản trị tag:

- Quy định tag release theo SemVer; candidate dùng build number hoặc commit.
- Chặn overwrite/redeploy nếu repository policy hỗ trợ.
- Publisher role chỉ push đúng hosted.
- Consumer role chỉ read qua group/production endpoint.
- Hạn chế edit/delete và administrator.
- Audit thay đổi tag, member order, write policy.
- Thử push trùng tag trong lab bằng publisher account.
- Lưu release record đối chiếu tag-digest.

Tag immutability là policy registry/process; digest identity là thuộc tính object. Dùng cả hai và deploy bằng digest.

## 9. Rollback

Ví dụ:

```text
billing-api:1.4.2 -> sha256:AAA...
billing-api:1.4.3 -> sha256:BBB...
```

Nếu 1.4.3 gây lỗi, rollback về digest A còn được lưu; không giả định tag 1.4.2 vẫn trỏ đúng A.

1. Lấy digest từ release record.
2. Kiểm tra manifest còn trong Nexus.
3. Xác minh platform tương thích node pool.
4. Deploy bằng digest cũ.
5. Kiểm tra runtime image identity.
6. Ghi deployment và incident record.
7. Phát hành bản sửa bằng version mới, không thay bytes dưới tag release cũ.

Cleanup policy cần giữ image hiện hành, bản trước cần rollback và artifacts phục vụ audit. Digest không pull được nếu manifest hoặc blob đã bị xóa.

## 10. CI/CD, SBOM và provenance

Scan, SBOM, signature cần gắn với digest được release. Nếu scan theo tag rồi tag bị đổi, report có thể mô tả image khác.

Mẫu release record:

```text
Nexus version / edition / routing: __________________________
Hosted repository / consumer group: ________________________
Registry image path: _______________________________________
Release tag: _______________________________________________
Index/manifest digest: _____________________________________
Platform manifest digests: _________________________________
Source commit / CI build ID: _______________________________
Base image digest / builder version: _______________________
SBOM / signature / attestation reference: __________________
Scan and test result: ______________________________________
Publisher account / upload timestamp: ______________________
Approval identity / timestamp: _____________________________
Production endpoint: _______________________________________
Deployment image reference (digest): _______________________
Runtime image identity / platform: _________________________
Rollback digest / retention date: __________________________
```

Chữ ký/attestation cần được kiểm chứng theo trust root, signer identity và subject digest. Một file SBOM tồn tại chưa đủ chứng minh nội dung đáng tin.

Ví dụ Kubernetes pin digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      containers:
        - name: billing-api
          image: nexus.example/docker-prod/team/billing-api@sha256:FULL_DIGEST
          ports:
            - containerPort: 8080
```

Thay FULL_DIGEST bằng digest thật. Với index digest, runtime chọn child manifest phù hợp. Sau deploy, kiểm tra Pod image reference và runtime image identity; runtime có thể hiển thị config/image ID khác index digest, nên cần đối chiếu semantics.

## 11. Chẩn đoán lỗi tag và digest

| Triệu chứng | Nguyên nhân | Kiểm tra |
|---|---|---|
| QA và prod cùng tag nhưng khác content | Tag overwrite hoặc build inputs khác | Inspect tag theo thời gian, so digest/CI run |
| Pull digest 404 | Sai digest/repository/host hoặc cleanup đã xóa | Release record, hosted/group, retention |
| Tag đổi digest sau promotion | Promotion rebuild/copy hoặc tag bị cập nhật | So digest trước/sau, yêu cầu cùng content |
| amd64 chạy, arm64 lỗi | Index thiếu arm64 hoặc child manifest lỗi | Buildx inspect, descriptors |
| Runtime identity khác index digest | Runtime chọn child manifest/config digest | Kiểm tra index/child/platform |
| Pull tag cũ vẫn dùng image local | Daemon cache | Kiểm tra image ID và test bằng digest |
| Pull 401/403 | Realm/token/read privilege/login host sai | Docker login, Realm, role |
| Push 401/403 | Publisher auth hoặc add privilege thiếu | Credential và hosted target |
| Push tag cũ không bị chặn | Write policy cho phép overwrite/account quá rộng | Policy và principal |
| Timeout | TLS, port, reverse proxy, network, blob store | Connector, cert, firewall, server logs |
| Sai path | Lẫn path-based với /repository/ hoặc port mode | Routing và image reference |
| Digest cũ pull lỗi sau cleanup | Manifest/blob bị xóa | Retention, Trash/backup |

### Cây quyết định nhanh

```mermaid
flowchart TD
  A["Image sai / pull lỗi"] --> B{"Dùng tag hay digest?"}
  B -->|Tag| C["Inspect tag -> manifest/index digest"]
  B -->|Digest| D["Kiểm tra digest, repo, retention"]
  C --> E{"Trùng release record?"}
  E -->|Có| F["Kiểm tra platform/runtime"]
  E -->|Không| G["Điều tra overwrite/promotion/build inputs"]
  D --> H{"Manifest còn trong Nexus?"}
  H -->|Không| I["Retention / restore"]
  H -->|Có| J["Auth, TLS, routing, platform"]
```

Không xóa cache hoặc đổi tag để che lỗi. Ghi digest kỳ vọng, digest registry trả về, image reference deploy, account và runtime platform trước khi sửa.

## 12. Lab: chứng minh tag mutable, digest định danh content

Thực hiện trên Nexus lab với hosted repository và account thử nghiệm; không ghi đè tag production.

### Phần A — push bản đầu

1. Build image đơn giản, tag tag-digest-lab:1.0.0.
2. Push vào Docker hosted lab.
3. Inspect tag bằng Buildx, ghi digest A.
4. Pull theo tag và digest A.
5. Ghi image metadata và digest.

### Phần B — thử cập nhật cùng tag

1. Thay nội dung app hoặc build arg để image khác.
2. Build và thử push cùng tag 1.0.0 trên lab.
3. Nếu registry cho phép redeploy, inspect lại tag và ghi digest B.
4. Nếu policy chặn, lưu response; đó là kết quả test immutable tag.
5. Thử pull digest A nếu manifest còn.

Kết luận: tag có thể di chuyển nếu policy cho phép; digest A vẫn chỉ tới object cũ khi registry còn lưu.

### Phần C — đa kiến trúc

1. Build/push linux/amd64 và linux/arm64.
2. Inspect index, ghi index/child digests.
3. Pull trên runner mỗi platform nếu có.
4. Ghi test theo architecture.
5. Lưu release record.

### Phần D — deploy và rollback

1. Tạo release record gồm tag, digest, commit, SBOM và scan.
2. Cập nhật Deployment lab dùng digest đầy đủ.
3. Kiểm tra runtime identity.
4. Rollback về digest cũ còn lưu.
5. So sánh với deployment chỉ dùng tag mutable.

## 13. Bảng bàn giao

```text
Nexus version / edition / routing: __________________________
Hosted repository / consumer group: ________________________
Registry image path: _______________________________________
Release tag: _______________________________________________
Index/manifest digest: _____________________________________
Platform manifest digests: _________________________________
Source commit / CI build ID: _______________________________
Base image digest / builder: _______________________________
SBOM / signature / attestation: ____________________________
Scan/test result: __________________________________________
Publisher account / timestamp: _____________________________
Approval identity / timestamp: _____________________________
Deployment reference (digest): _____________________________
Runtime image identity / platform: _________________________
Rollback digest / retention date: __________________________
Owner / next review: ________________________________________
```

## 14. Câu hỏi tự kiểm tra

1. Vì sao billing-api:1.4.2 không tự bảo đảm image bất biến?
2. Digest khác local image ID ở đâu? Digest nào tham chiếu manifest registry?
3. Tag đổi content nhưng digest cũ không đổi như thế nào?
4. Manifest chứa những descriptor nào?
5. Image index khác manifest đơn platform ra sao?
6. QA amd64 có đủ chứng minh image chạy tốt trên arm64 không?
7. Khi deploy đa kiến trúc, nên pin index hay child digest lúc nào?
8. Vì sao SBOM/scan report phải gắn digest?
9. Build once/promote same content có lợi gì so với build lại ở QA và prod?
10. Tại sao pin base image bằng digest hỗ trợ reproducibility?
11. Lấy digest tag từ Nexus bằng Buildx hoặc Skopeo thế nào?
12. Push trùng tag bị chặn chứng minh gì? Có thay pin digest không?
13. Vì sao cleanup cần giữ digest cũ cho rollback?
14. Path-based routing khác port connector ở image reference thế nào?
15. Vì sao path-based không dùng /repository/docker-hosted/?
16. Runtime image identity khác index digest: kiểm tra gì?
17. Release record cần trường nào để audit/rollback?
18. Tag production bị thay ngoài ý muốn: chứng minh và khôi phục bytes đúng ra sao?

## 15. Tài liệu chính thức

1. [Open Containers Initiative — Distribution Specification](https://specs.opencontainers.org/distribution-spec/) — registry API, tag/digest, manifest, blobs và referrers.
2. [Open Containers Initiative — Image Specification](https://github.com/opencontainers/image-spec) — manifest, config, layers, descriptors và image index.
3. [Docker — Prove where your container image came from](https://docs.docker.com/learn/content/prove-where-your-image-came-from/) — tag, digest và inspect digest đa kiến trúc.
4. [Docker — Multi-platform images](https://docs.docker.com/build/building/multi-platform/) — Buildx và image đa platform.
5. [Docker — Pull an image by digest](https://docs.docker.com/reference/cli/docker/image/pull/) — cú pháp pull.
6. [Sonatype — Docker Registry](https://help.sonatype.com/en/docker-registry.html) — hosted/proxy/group, routing và manifest lists.
7. [Sonatype — Configure OCI Repository](https://help.sonatype.com/en/configure-oci-repository.html) — path-based/subdomain/port routing và authentication.
8. [Sonatype — Pulling Images](https://help.sonatype.com/en/pulling-images.html) và [Pushing Images](https://help.sonatype.com/en/pushing-images.html) — cú pháp client và connector.
9. [Sonatype — Docker Authentication](https://help.sonatype.com/en/docker-authentication.html) — login, credentials và Bearer Token Realm.
10. [Sonatype — Cleanup Policies](https://help.sonatype.com/en/cleanup-policies.html) — retention và tác động container images.

> **Tiêu chí hoàn thành:** release record lưu tag và digest; test, scan, SBOM, provenance và approval cùng tham chiếu đúng content; multi-architecture được xác minh theo platform; production deploy/rollback theo digest còn được lưu; Nexus routing, authentication và permission được kiểm thử.
