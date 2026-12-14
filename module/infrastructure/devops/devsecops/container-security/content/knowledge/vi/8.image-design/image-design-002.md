# Phân biệt tag có thể thay đổi với digest định danh nội dung

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Thiết kế image  
> **Chủ đề:** Phân biệt tag có thể thay đổi với digest định danh nội dung  
>
> **Câu hỏi trọng tâm:** Một pipeline đã kiểm thử và quét `registry.example.com/team/api:1.8.0`. Vì sao việc triển khai lại chính chuỗi image đó vào tuần sau vẫn có thể chạy **nội dung khác**? Làm sao cố định artifact bằng `sha256` mà vẫn cập nhật CVE và hỗ trợ nhiều kiến trúc CPU?

## 1. Mục tiêu học tập

Trong quy trình build, phân phối và chạy container, một **image reference** giúp con người và công cụ tìm một artifact. Nhưng cần phân biệt **tên thuận tiện để tra cứu** với **định danh nội dung**. Image tag như `latest` hoặc `v1.8.0` là một tên có thể được chủ registry hoặc người có quyền push gắn lại sang nội dung mới. Trong khi đó, **digest** là giá trị băm của **bytes một đối tượng nội dung OCI/registry cụ thể**, nên khi nội dung đối tượng đổi, digest tương ứng cũng đổi.

Việc này ảnh hưởng trực tiếp đến tính lặp lại của deployment, rollback, tính toàn vẹn chuỗi cung ứng phần mềm, kết quả quét lỗ hổng, SBOM, chữ ký image và ứng phó sự cố. Cả hai dạng tham chiếu đều hữu ích; **dùng đúng vào đúng giai đoạn** quan trọng hơn khẩu hiệu “luôn dùng latest” hoặc “digest làm mọi thứ an toàn”.

Sau bài học, người học có thể:

1. Viết và đọc ba dạng image reference: **repository**, **repository:tag** và **repository@sha256:digest**.
2. Giải thích vì sao **tag là tham chiếu có thể thay đổi**, kể cả tag có tên `v1.8.0`, và vì sao `latest` không đảm bảo image mới nhất hoặc an toàn nhất.
3. Phân biệt **manifest digest**, **multi-platform index digest**, **image config digest/Image ID**, **compressed layer digest** và **DiffID**.
4. Trình bày chính xác cơ chế **content-addressability**, khả năng phát hiện nội dung khác và giới hạn của một giá trị SHA-256.
5. Kiểm tra tag/digest bằng Docker CLI và công cụ đọc registry mà không thay đổi image trên production.
6. Phân tích Dockerfile `FROM`, base-image pinning và tình huống build cùng source nhưng lấy base image khác.
7. Hiểu cách Kubernetes xử lý `image` theo tag/digest và vai trò của `imagePullPolicy`, cache cùng hành vi rollout.
8. Thiết kế chuỗi **build → test → scan/SBOM → sign/attest → promote → deploy → rollback** gắn đúng một artifact identity.
9. Hiểu **digest pinning không đồng nghĩa signature verification, nguồn gốc tin cậy, không có CVE hoặc khả năng được tải lại mãi mãi**.
10. Tạo được checklist kiểm soát tag drift và digest mismatch trong Docker, registry, Kubernetes, CI/CD.

Bài học thuộc module **DEVSECOPS_CONTAINER_SECURITY**: toàn bộ dòng xử lý image phải nối với thiết kế image ít đặc quyền, scanning/SBOM, registry security, secrets, Pod policy, runtime monitoring và incident response.

## 2. Một image reference có những phần nào?

### 2.1. Các dạng thông dụng

```text
<registry>/<namespace>/<repository>:<tag>
<registry>/<namespace>/<repository>@sha256:<digest>
<registry>/<namespace>/<repository>:<tag>@sha256:<digest>
```

Đây là **mẫu cú pháp**, không phải chuỗi chạy được. Ví dụ tên giả:

```text
registry.example.invalid/payments/api:v1.8.0
registry.example.invalid/payments/api@sha256:<64-hex-digits>
registry.example.invalid/payments/api:v1.8.0@sha256:<64-hex-digits>
```

Ý nghĩa của các thành phần:

| Thành phần | Vai trò | Có định danh nội dung không? |
|---|---|---|
| Registry hostname | Chỉ dịch vụ lưu trữ artifact | Không |
| Namespace/project | Phạm vi quản trị hoặc nhóm repository | Không |
| Repository | Tên một tập image/artifact | Không |
| Tag | Nhãn thuận tiện như `dev`, `v1.8.0`, `stable`, `latest` | **Không**; có thể thay đổi ánh xạ |
| `sha256:<hex>` | Băm SHA-256 của đối tượng được tham chiếu | **Có**, đối với đúng object/bytes |
| `@sha256:...` | Image reference bằng digest thay cho resolution qua tag | Giúp yêu cầu đối tượng đúng digest |

Khi cả **tag và digest** cùng xuất hiện trong một reference được runtime chấp nhận, digest là định danh nội dung quyết định artifact được lấy; tag có thể giữ vai trò gợi nhớ. Không nên nghĩ registry sẽ tự kiểm tra tag hiện tại trỏ đúng digest đó như một cơ chế khóa kép cho mọi công cụ.

### 2.2. Ví dụ registry phổ biến

```text
alpine:3.21
docker.io/library/alpine:3.21
ghcr.io/organization/backend:release-2026-12-14
registry.internal.example.invalid/core/api:prod
```

Một số công cụ mặc định registry/namespace nếu chúng không được ghi rõ. Để tránh nhập nhằng khi bàn về provenance và môi trường production, nên ghi **đường dẫn registry và repository đầy đủ** trong hồ sơ artifact.

**Chú ý:** `registry.example.invalid` là hostname tài liệu thuộc miền `.invalid`, không phải một registry thật. Không dùng nó làm nơi đăng nhập/push.

### 2.3. Nếu không ghi tag thì sao?

Trong nhiều quy trình Docker/Kubernetes, image reference thiếu tag được diễn giải tương đương tag `latest`. Đó là **quy ước tên**, không phải bảo đảm registry sẽ chọn bản phát hành mới nhất theo thời gian, version semantic hoặc patch status. Một repository có thể có tag `latest` lâu không được cập nhật, hoặc người vận hành có thể trỏ nó đến phiên bản bất kỳ.

## 3. Tag là ánh xạ tên, không phải hàm băm

### 3.1. Mô hình tag trỏ đến nội dung

Registry có thể duy trì một ánh xạ logic:

```text
Repository: payments/api
Tag:        v1.8.0
Trỏ tới:    manifest/index có digest D1
```

Nếu người có quyền cập nhật tag đó push lại hoặc thay đổi ánh xạ:

```text
Repository: payments/api
Tag:        v1.8.0
Trỏ tới:    manifest/index có digest D2
```

Chuỗi **`payments/api:v1.8.0` không đổi**, nhưng nội dung mà registry trả về có thể đổi từ D1 sang D2. D1 và D2 là ký hiệu cho hai digest khác nhau; không phải giá trị SHA-256 thật.

### 3.2. Sơ đồ dịch chuyển tag

```mermaid
flowchart TD
    T["Tag: payments/api:v1.8.0"] -->|"Thứ Hai"| M1["Manifest/index D1"]
    T -->|"Thứ Sáu: tag được gắn lại"| M2["Manifest/index D2"]
    M1 --> C1["Config/layers của build A"]
    M2 --> C2["Config/layers của build B"]
    P["Deployment chỉ ghi tag"] -. "Phụ thuộc lúc resolve và pull policy" .-> T
    F["Deployment ghi @sha256:D1"] -. "Yêu cầu đúng đối tượng D1" .-> M1
```

**Điểm mấu chốt:** tag là vị trí tra cứu có thể di chuyển; digest gắn với nội dung của đối tượng mà nó định danh. Đổi tag không làm bytes của D1 tự biến thành bytes của D2.

### 3.3. Tag theo phiên bản có luôn bất biến?

Không. Một tag có tên giống Semantic Version, chẳng hạn `1.8.0`, `1.8.0-build.42` hoặc `release-2026-12`, **vẫn là tag**. Việc nó có thể thay đổi hay không phụ thuộc chính sách registry, quyền push và quy trình phát hành.

Một số registry cung cấp chính sách **immutable tags** để không cho ghi đè tag đã tồn tại theo điều kiện cấu hình. Đây là một **kiểm soát ở registry**, không phải đặc tính bất biến tự nhiên của chuỗi tag.

### 3.4. Tag khác với commit Git, release và thời điểm build

| Giá trị | Nói lên điều gì? | Không nên suy ra điều gì? |
|---|---|---|
| `api:main` | Tên tag thường dùng cho nhánh main | Luôn là cùng artifact |
| `api:v1.8.0` | Nhãn phát hành do team quy ước | Tự động không cho retag |
| `api:git-a1b2c3d` | Tag có vẻ biểu diễn commit | Đúng source commit nếu chưa kiểm tra provenance |
| Git commit SHA | Định danh nội dung commit Git | Image được build chắc chắn từ commit đó |
| Image digest | Định danh bytes của image manifest/index cụ thể | Source hợp lệ hoặc không có malware/CVE |
| Signature/provenance | Có thể mang xác nhận của signer/builder nếu được verify | Tự bảo đảm ứng dụng không có lỗ hổng |

Tương quan giữa Git commit, build job, image tag và image digest cần được **ghi nhận và xác minh**, không lấy quy ước đặt tên làm chứng cứ duy nhất.

## 4. Digest là gì và vì sao gọi là content-addressed?

### 4.1. Băm nội dung thay cho tra cứu theo tên

Giá trị `sha256:...` là **cryptographic digest** của các bytes được chỉ định bởi một đối tượng OCI hoặc registry. Khi hai đối tượng có bytes khác nhau, trong điều kiện SHA-256 thông thường, digest của chúng hầu như chắc chắn khác nhau. Đây là cơ sở để client xác minh nội dung đã nhận không bị thay thế không khớp với digest đã yêu cầu.

Một digest thường có:

```text
sha256:<64 ký tự hexadecimal>
```

Ví dụ minh họa về hình thức:

```text
sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
```

Đây là chuỗi **giả để mô tả định dạng**, không phải digest hợp lệ của một image xác định. Không đưa nó vào production manifest.

### 4.2. Digest băm “cái gì”?

Với một image OCI, có nhiều đối tượng content-addressed:

- **Image manifest** có digest riêng.
- **Image index/manifest list** đa nền tảng có digest riêng.
- **Image configuration JSON** có digest riêng.
- **Layer blobs** có digest riêng.
- Một số lớp metadata/attestations/artifacts đi kèm cũng có digest riêng.

Khi nói “image digest”, cần xác định **đối tượng nào** đang được băm. Trong tham chiếu registry `repository@sha256:...`, digest thường là digest của **manifest hoặc image index** mà registry trả về, không phải mọi thứ đều dùng đúng giá trị `Image ID` của Docker.

### 4.3. Tính bất biến: đúng và chưa đủ

Nếu bạn giữ reference `repository@sha256:D1`, một registry tuân thủ content-addressability không thể thay bytes của đối tượng D1 bằng bytes khác mà vẫn giữ cùng SHA-256 hợp lệ.

Nhưng:

1. Registry vẫn có thể **xóa hoặc garbage-collect** đối tượng → pull bằng D1 thất bại.
2. Bạn vẫn có thể đã **pin nhầm một image độc hại** → digest ổn định nhưng không an toàn.
3. CVE của image D1 có thể được công bố **sau ngày pin** → digest không đổi, rủi ro thay đổi.
4. Digest không chứng minh **ai đã build/push** hoặc **source code/CI pipeline** đã được phê duyệt.
5. Một manifest đa nền tảng D1 có thể trỏ tới **binary khác nhau theo platform**, dù index D1 không đổi.
6. Copy/convert artifact giữa registries có thể làm **bytes biểu diễn thay đổi**, sinh digest mới.

Vì thế, digest là **nền tảng của tính toàn vẹn/nhận diện**, không phải một “chứng chỉ an toàn”.

## 5. Cấu trúc OCI: index, manifest, config và layers

### 5.1. Đường tham chiếu từ index tới layer

```mermaid
flowchart TD
    TAG["Repository:tag"] --> IDX["OCI image index / manifest list - digest I"]
    IDX -->|"linux/amd64"| A["Image manifest A - digest M-A"]
    IDX -->|"linux/arm64"| B["Image manifest B - digest M-B"]
    A --> CA["Image config A - digest C-A"]
    A --> LA["Compressed layer blobs A - digests L-A1, L-A2"]
    B --> CB["Image config B - digest C-B"]
    B --> LB["Compressed layer blobs B - digests L-B1, L-B2"]
```

Đây là **mô hình giả định multi-platform**. Một image single-platform có thể tham chiếu trực tiếp manifest mà **không cần image index**. Một index hiện đại có thể chứa thêm platform entries/attestations; không nên coi mọi mục trong index đều là một hệ điều hành/kiến trúc chạy được.

### 5.2. Bảng các digest dễ nhầm

| Khái niệm | Đối tượng được băm hoặc ánh xạ | Thường xem ở đâu? | Có dùng như registry image reference được không? |
|---|---|---|---|
| **Manifest digest** | Bytes của JSON image manifest (theo media type/serialization tương ứng) | Registry, `buildx imagetools inspect` | Có, khi registry có object đó |
| **Index digest** | Bytes JSON image index/manifest list | Registry multi-architecture, `imagetools inspect` | Có, runtime chọn child theo platform |
| **Config digest** | Bytes JSON image configuration | OCI manifest `config.digest` | Thường không dùng thay top-level manifest trong `FROM` |
| **Docker image ID** | Thường là content-addressable hash của image config | `docker image inspect ... --format '{{.Id}}'` | Không nên nhầm với registry manifest digest |
| **Compressed layer digest** | Bytes của layer blob được lưu/phân phối | Manifest `layers[].digest` | Không đại diện toàn bộ image |
| **DiffID** | Hash của nội dung layer **sau giải nén** | Image config `rootfs.diff_ids` | Không phải registry manifest digest |
| **Tag** | Tên được gắn tới manifest/index hiện tại | Registry/CLI | Có, nhưng có thể được trỏ lại |

Phân biệt layer digest và DiffID quan trọng vì cùng nội dung filesystem sau giải nén có thể được nén với cách khác nhau, tạo **compressed blob digest** khác.

### 5.3. Vì sao Docker image ID khác RepoDigests?

Docker Engine API mô tả trường `Id` của image là digest tính từ **image config**, trong khi `RepoDigests` chứa các digest tham chiếu repository gắn với **image manifests**.

Hai giá trị có thể cùng bắt đầu bằng `sha256:`, nhưng **không đại diện cùng đối tượng**. Sao chép `.Id` trong `docker image inspect` rồi ghép thành `registry/repo@sha256:<Id>` có thể không pull được vì registry kỳ vọng top-level manifest/index digest.

Cách đọc phân biệt:

```bash
docker image inspect alpine:3.21 --format '{{.Id}}'
docker image inspect alpine:3.21 --format '{{json .RepoDigests}}'
```

Cần pull image trước nếu cache trống. `RepoDigests` có thể rỗng hoặc không thể hiện top-level index giống bạn kỳ vọng đối với image build local, kiểu image store hay quá trình pull; không suy luận “không có digest” chỉ từ một trường.

### 5.4. Bytes quan trọng hơn “nội dung chức năng có vẻ giống”

Digest của manifest/index được tính trên **đúng bytes**. Các thay đổi như:

- Trật tự/serialization JSON của đối tượng.
- Manifest media type.
- Thứ tự hoặc thành phần descriptors.
- Layer compression/representation.
- Labels, annotations, image config hoặc timestamps.
- Thành phần index và attestation metadata trong cách build/push cụ thể.

...có thể tạo digest khác, dù ứng dụng trông như chạy cùng chức năng. Đừng coi “hai image cùng files bên trong” là chứng minh digest manifest phải giống nhau.

Ngược lại, cùng digest của cùng đối tượng cho thấy **bytes đối tượng đó trùng nhau**, nhưng không bảo đảm deployment trên hai node khác kiến trúc chạy **chính xác cùng binary**, nếu digest là image index.

## 6. Multi-platform image: một digest có thể chọn nhiều binary

### 6.1. Tại sao index xuất hiện?

Các hệ thống có thể chạy:

- `linux/amd64` trên x86-64.
- `linux/arm64` trên ARM64.
- Một số kiến trúc hoặc biến thể khác.

Một **image index** lưu danh sách descriptors trỏ tới manifests cho từng platform. Client pull bằng tag hoặc index digest, sau đó chọn manifest phù hợp với **OS/architecture/variant** của môi trường runtime.

Ví dụ mô hình:

```text
registry.example.invalid/team/api@sha256:<INDEX_DIGEST>
    ├── linux/amd64 → manifest sha256:<AMD64_DIGEST>
    └── linux/arm64 → manifest sha256:<ARM64_DIGEST>
```

**Kết luận chính xác:**

- Pin **index digest** khóa **tập manifests/platform descriptors** mà index trỏ tới.
- Hai node amd64 và arm64 có thể chạy **image manifests khác nhau** nhưng cùng thuộc index đã pin.
- Pin **manifest digest riêng một platform** khóa đối tượng manifest đó; có thể không chạy tương thích trên node architecture khác.
- `--platform` và cơ chế chọn platform cần được xác minh, không dùng nó để giả vờ binary của amd64 và arm64 giống nhau.

### 6.2. Kiểm tra từ registry, không chỉ từ local cache

Nếu có Docker Buildx plugin được cài và có quyền đọc registry:

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Kết quả có thể chứa:

- `Name` và top-level `Digest`.
- `MediaType` cho image index/list hoặc single-platform manifest.
- `Manifests` với OS, architecture và digest mỗi entry.
- Một số entry dạng attestation hay metadata không phải runnable platform.

`docker buildx imagetools inspect` đọc metadata **ở registry**; `docker image inspect` phản ánh image objects **local**. Hai công cụ trả những góc nhìn khác nhau; ghi rõ nguồn để tránh so nhầm.

### 6.3. Case heterogenous node pool

Giả sử một Deployment chạy trên hai loại node:

| Node | Platform | Pin trong Deployment | Artifact được chọn |
|---|---|---|---|
| node-a | `linux/amd64` | `api@sha256:<INDEX_DIGEST>` | Manifest amd64 trong index |
| node-b | `linux/arm64` | `api@sha256:<INDEX_DIGEST>` | Manifest arm64 trong index |

Nếu mỗi platform đều được build, scan, sign/attest đúng quy trình, index pinning giúp kiểm soát **tập artifact**. Nhưng nếu bạn chỉ scan amd64 child, **không được tuyên bố** arm64 child tự động đã được kiểm tra giống hệt.

## 7. Tag và digest ở registry: điều gì xảy ra khi pull?

### 7.1. Pull bằng tag

Về mặt logic, client:

1. Xác định registry và repository.
2. Yêu cầu resolve **tag** hiện tại thành manifest/index.
3. Lấy metadata và xác minh nội dung blobs tương ứng.
4. Chọn platform nếu là index.
5. Sử dụng cache hoặc tải layers/config chưa có.
6. Khởi chạy container từ image được resolve.

Nếu tag thay đổi giữa hai lần pull, client có thể nhận **digest khác**. Cơ chế cache, registry mirror, policy và thời gian pull ảnh hưởng image nào được dùng tại một thời điểm cụ thể.

### 7.2. Pull bằng digest

Với reference:

```text
docker.io/library/alpine@sha256:<REAL_DIGEST>
```

client yêu cầu đúng đối tượng có digest đã chỉ định, thay vì hỏi tag hiện trỏ tới gì. Nếu đối tượng còn tồn tại, có quyền truy cập và runtime hỗ trợ platform phù hợp, client có thể xác minh object được nhận khớp digest yêu cầu.

**Không có nghĩa** pull chắc chắn thành công: registry có thể đã xóa blobs, bị mất quyền, mất mạng, hoặc manifest/platform không phù hợp.

### 7.3. Tag race là gì?

Hai pipeline A và B cùng làm việc:

```mermaid
sequenceDiagram
    participant A as Pipeline A
    participant B as Pipeline B
    participant R as Registry
    participant D as Deployment
    A->>R: Push build A, gắn tag :staging -> D1
    A->>D: Test/approve :staging
    B->>R: Push build B, gắn lại :staging -> D2
    D->>R: Pull :staging khi deploy
    R-->>D: Trả D2
    Note over D: Artifact chạy không phải D1 đã kiểm thử
```

Race không đòi hacker; hai pipeline hợp lệ cũng có thể gây ra. Cách chặn là **test/scan/promote/deploy theo cùng digest đã ghi nhận**. Các tag vẫn có thể dùng cho UX, nhưng không thay identity của artifact được duyệt.

## 8. Tag mang ý nghĩa gì trong thiết kế release?

### 8.1. Bốn chiến lược tag thường gặp

| Chiến lược | Ví dụ | Ưu điểm | Nguy cơ |
|---|---|---|---|
| Moving environment tag | `:dev`, `:staging`, `:prod` | Dễ nhìn môi trường hiện tại | Dễ thay đổi, race và rollout không đồng nhất |
| Moving branch tag | `:main`, `:develop` | Thuận tiện kiểm thử liên tục | Không thể tái tạo chính xác về sau chỉ bằng tag |
| Version tag | `:v1.8.0` | Người đọc dễ tra release | Vẫn mutable nếu registry không enforce |
| Build/commit tag | `:build-1042`, `:git-abcdef1` | Gắn thông tin build | Chỉ là nhãn, có thể gắn nhầm/ghi đè |

**Thực hành tốt:** dùng **tag để tìm kiếm và trao đổi**, dùng **digest để ràng buộc artifact đã qua kiểm thử**. Khi cần bất biến ở tầng registry, kích hoạt tag immutability và quyền repository phù hợp nhưng vẫn lưu digest.

### 8.2. `latest` là tag, không phải chính sách cập nhật

`latest` không:

- Đảm bảo là phiên bản semantic lớn nhất.
- Đảm bảo có bản vá CVE mới nhất.
- Đảm bảo image đã được quét, ký hay phê duyệt.
- Tự nâng container đang chạy.
- Đảm bảo mọi node sẽ pull lại khi startup.
- Ngăn publisher thay nội dung tag.

Vì vậy production nên dùng version rõ ràng và/hoặc digest; để ngăn drift thật sự, **triển khai bằng digest** và kiểm tra artifact provenance.

### 8.3. Immutable tag có thay digest pinning được không?

Immutable tag được registry enforce có thể giúp tổ chức bảo đảm **một tag không bị gắn lại** trong phạm vi policy hiện tại. Nhưng:

- Scope và exceptions tùy registry/organization.
- Repository có thể bị di chuyển hoặc xóa.
- Policy có thể bị administrator thay đổi.
- Tên tag không mang digest trong manifest deployment.
- Một deployment chỉ ghi tag không tự chứng minh artifact đã được verify signature.

Cách thiết kế mạnh hơn là **tag immutability + digest pinning + signature/provenance verification + audit/retention**.

## 9. Docker CLI: đọc đúng thông tin cần thiết

### 9.1. Các lệnh quan sát cơ bản

Trên Docker Engine lab được phép, thực hiện:

```bash
docker version
docker pull alpine:3.21
docker image ls --digests alpine
docker image inspect alpine:3.21 --format '{{.Id}}'
docker image inspect alpine:3.21 --format '{{json .RepoTags}}'
docker image inspect alpine:3.21 --format '{{json .RepoDigests}}'
```

`docker pull` tải image vào cache local, nên chỉ thực hiện trên **máy lab** và registry được phép. Các lệnh `inspect` và `image ls` là read-only đối với metadata image có sẵn.

**Đọc kết quả đúng cách:**

- `.Id`: image config/content ID của image local.
- `.RepoTags`: các repository:tag local đang trỏ image.
- `.RepoDigests`: các repository@digest được ghi nhận gắn với image local.
- Cột `DIGEST` trong `docker image ls --digests`: hữu ích nhưng không thay phép kiểm tra media type/index ở registry.

Không suy ra rằng một tag đang nằm trong local image store hiện vẫn trỏ cùng digest ở registry. Chỉ sau một lần resolve từ registry, bạn mới có **góc nhìn registry tại thời điểm đó**.

### 9.2. Kiểm tra top-level digest từ registry

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Đây là lệnh đọc registry và có thể cần Buildx plugin. Hãy lưu:

- Thời gian truy vấn UTC.
- Registry/repository/tag.
- Top-level digest và media type.
- Platform manifests có liên quan.
- Runtime/Buildx version và identity của registry.

Nếu mạng/registry không truy cập được hoặc plugin không có, ghi nhận giới hạn; không bịa digest từ tên version.

### 9.3. Làm sao dùng digest thật?

Một quy trình trên lab:

```bash
# Bước 1: Docker báo digest thật khi pull.
docker pull alpine:3.21

# Bước 2: Đọc các repository digest đã ghi nhận.
docker image inspect alpine:3.21 --format '{{json .RepoDigests}}'

# Bước 3: Dùng digest thật của repository/object phù hợp để pull.
# docker pull docker.io/library/alpine@sha256:<REAL_DIGEST>
```

Dòng cuối được **comment cố ý** vì `<REAL_DIGEST>` chỉ là placeholder. Sao chép giá trị digest thực từ nguồn được xác minh, không lấy chuỗi ví dụ và không dùng `.Id` thay bừa.

### 9.4. Có nên dùng `docker pull repo:tag` nhiều lần để chống drift?

Pull lại tag giúp **cập nhật local reference theo trạng thái registry tại lần đó**, nhưng không giải quyết bản chất:

- Tag vẫn có thể đổi **sau khi pull**.
- Mỗi node/build pipeline có thể resolve ở thời điểm khác.
- Kết quả scan/testing hôm trước có thể áp cho digest cũ.
- Một rollout theo tag có thể không đồng bộ trong cluster.

Việc **pin và lưu digest đã qua kiểm thử** giúp tách lựa chọn artifact khỏi thời điểm deployment.

## 10. Dockerfile `FROM`: cố định base image đúng mục tiêu

### 10.1. `FROM` theo tag có thể tạo base-image drift

Dockerfile thường thấy:

```dockerfile
FROM python:3.13-slim
WORKDIR /app
COPY . .
CMD ["python", "main.py"]
```

Ngay cả khi source code không thay đổi, tag `python:3.13-slim` có thể được publisher cập nhật sang base image mới. Khi build lại và thực sự resolve base mới, kết quả có thể khác:

- Phiên bản package trong base image.
- Metadata/config của image.
- Những thư viện hệ thống và vulnerability status.
- Layer digests.
- Image manifest digest và image ID cuối cùng.

Việc base tag được cập nhật để vá lỗi **thường là điều tốt**, nhưng nếu build/release không ghi nhận nó thì quá trình kiểm thử và truy vết không lặp lại được.

### 10.2. Pin base bằng digest

Ví dụ cấu trúc:

```dockerfile
# DIGEST_PLACEHOLDER: thay bằng digest thực, đã xác minh.
FROM python:3.13-slim@sha256:<REAL_BASE_IMAGE_DIGEST>

WORKDIR /app
COPY --chown=10001:10001 . .
USER 10001:10001
CMD ["python", "main.py"]
```

Ví dụ chưa chạy được vì có placeholder. Trong Dockerfile được hỗ trợ, khi chỉ rõ `tag@digest`, **digest là ràng buộc nội dung**; tag là thông tin thuận tiện để người đọc biết nhóm base image. Cách này không có nghĩa “luôn lấy bản vá mới của Python”: ngược lại, pin sẽ **giữ artifact đã chọn** cho tới khi thay digest trong source/deployment.

Đây là tính năng cần thiết cho reproducibility của base dependency; đồng thời yêu cầu quy trình cập nhật digest có kiểm soát để không tích lũy CVE.

### 10.3. Multi-stage build cũng phải xem mọi nguồn image

```dockerfile
# Chỉ mô tả cấu trúc; thay placeholder bằng digest thực.
FROM golang:1.24@sha256:<BUILDER_DIGEST> AS builder
WORKDIR /src
COPY . .
RUN go build -o /out/server ./cmd/server

FROM alpine:3.21@sha256:<RUNTIME_DIGEST>
COPY --from=builder /out/server /usr/local/bin/server
USER 10001:10001
ENTRYPOINT ["/usr/local/bin/server"]
```

Trong pipeline thực tế, cần xem cả:

- **Builder stage base**: code build toolchain cũng là dependency supply chain.
- **Runtime stage base**: OS/libraries thực thi service.
- **`COPY --from=<external image>`** nếu có: đó cũng là image dependency cần kiểm soát.
- Packages được tải qua `RUN`: một Dockerfile có `FROM` pin nhưng vẫn tải các dependency/version thay đổi được thì build **chưa hoàn toàn reproducible**.
- Network/time/build args/toolchain: cũng có thể làm output đổi.

Đừng dùng tuyên bố “Dockerfile đã reproducible tuyệt đối” chỉ vì một dòng `FROM ...@sha256`.

### 10.4. Pin digest vs cập nhật security patches

Một anti-pattern:

1. Nhóm pin base image tại digest D1.
2. Publisher sửa một CVE trong base và đẩy digest D2.
3. Nhóm không cập nhật Dockerfile vì “digest phải bất biến”.
4. Ứng dụng tiếp tục build/run trên D1 có CVE đã có bản vá.

**Giải pháp:** duy trì **định danh bất biến cho mỗi release** nhưng tổ chức **quy trình cập nhật có kiểm soát**:

```mermaid
flowchart LR
    NEW["Base update / CVE advisory"] --> PR["PR thay digest base"]
    PR --> BUILD["Rebuild application image"]
    BUILD --> TEST["Functional tests + security scans"]
    TEST --> SIGN["Sign / attest release digest"]
    SIGN --> DEPLOY["Promote digest mới"]
    DEPLOY --> AUDIT["Ghi release record, theo dõi và rollback"]
```

Digest pinning giải quyết **tính ổn định khi triển khai một bản cụ thể**; update automation giải quyết **độ mới và remediation**. Cần cả hai.

## 11. Build reproducibility: digest không phải bản ghi toàn bộ nguyên nhân

### 11.1. Cùng source không bảo đảm cùng image digest

Hai lần build từ cùng Git commit có thể khác vì:

- Base tag đã di chuyển.
- Registry dependency hoặc package version thay đổi.
- Timestamp, file metadata, build args, labels hoặc toolchain outputs thay đổi.
- BuildKit/frontend/build tool version khác.
- Platform `amd64` vs `arm64` hoặc compiler flags khác.
- Artifact nén/manifest serialization khác.
- Build secrets, proxy, cache hoặc network inputs khác.

Vì thế, nếu hai build có digest khác, điều cần điều tra là **tại sao bytes artifact thay đổi**. Không tự kết luận bị tấn công.

### 11.2. Reproducible build, content digest và signed provenance khác nhau

| Khái niệm | Bảo đảm mong muốn | Cần kiểm chứng bổ sung |
|---|---|---|
| Digest pinning | Artifact được tham chiếu có cùng định danh nội dung | Có đúng registry/object/platform và còn khả dụng? |
| Reproducible build | Các nguồn đầu vào và quy trình xác định cho kết quả giống nhau | Toolchain, timestamps, build environment, dependencies |
| Source provenance | Artifact do nguồn/build workflow cụ thể tạo ra | Attestation, signer identity, trust policy |
| Vulnerability scan | Phát hiện lỗ hổng đã biết trong phạm vi scanner tại thời điểm scan | Scanner DB, platform, SBOM coverage, false positives |
| Signature verification | Artifact/attestation được một identity được tin cậy ký | Key/identity/issuer policy, revocation và artifact digest |
| Registry immutability | Registry hạn chế đổi tên tag/artifact theo policy | Scope, quyền admin, retention và audit |
| Runtime hardening | Workload bị giới hạn khi chạy | User, capabilities, seccomp, secrets, network, host kernel |

Mỗi lớp trả lời một câu hỏi khác nhau. Ký một digest độc hại bởi một khóa bị chiếm không khiến ứng dụng trở nên an toàn; cần bảo vệ và xác minh chính identity của signer.

## 12. Kubernetes: tag, digest và imagePullPolicy

### 12.1. Triển khai bằng tag

Ví dụ Pod spec rút gọn:

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api:v1.8.0
    imagePullPolicy: IfNotPresent
```

Đây là **đoạn minh họa**, không phải Pod đầy đủ. `IfNotPresent` yêu cầu kubelet/container runtime chỉ pull nếu image chưa hiện diện local theo chính sách tương ứng. Nếu cùng tag đã tồn tại trên node, lần khởi tạo có thể sử dụng image cache cũ trong khi node khác resolve tag mới.

Vì thế một Deployment có cùng `image: repo:tag` có thể vô tình chạy các artifact khác nhau nếu tag bị đổi và pull/cache khác nhau.

### 12.2. Ba giá trị imagePullPolicy

| Policy | Khi kubelet khởi tạo container | Có khóa image content không? |
|---|---|---|
| **`Always`** | Mỗi lần khởi tạo, kubelet yêu cầu runtime pull/resolve reference qua registry; các blobs đã cache có thể được tái sử dụng | **Không** nếu dùng tag mutable |
| **`IfNotPresent`** | Pull khi image chưa có local | **Không** nếu dùng tag mutable; node cache có thể khác |
| **`Never`** | Không fetch image; chỉ chạy nếu image local đáp ứng | **Không**; phụ thuộc nội dung đã được preload |

`Always` không bắt buộc download lại mọi layer: runtime có thể xác minh và dùng cache blobs đúng digest. Quan trọng hơn, **`Always` không làm tag trở thành immutable**. Nó có thể khiến lần khởi chạy khác resolve sang digest khác nếu tag đã đổi.

### 12.3. Giá trị mặc định cần hiểu đúng

Khi một Pod object được **tạo lần đầu** và field `imagePullPolicy` bị bỏ trống, Kubernetes mặc định tùy kiểu reference:

- Không ghi tag hoặc ghi `:latest` → thường `Always`.
- Tag khác `latest` → thường `IfNotPresent`.
- Image reference bằng digest → thường `IfNotPresent`.

Kubernetes tài liệu hóa rằng **field mặc định được gán lúc object ban đầu được tạo và không tự đổi chỉ vì tag/image reference sau đó thay đổi**. Khi đánh giá một workload cũ, đọc **Pod spec thực tế**, đừng suy ra pull policy chỉ từ image string hiện đang có.

### 12.4. Deploy bằng digest

Một Deployment tham khảo cho Linux workload ít đặc quyền:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
  namespace: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.invalid/team/api@sha256:<RELEASE_DIGEST>
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

**Lưu ý triển khai:**

- `<RELEASE_DIGEST>` phải được thay bằng **digest thật**. Manifest đang là template, không dùng trực tiếp.
- Namespace `payments` phải tồn tại; image registry và pull credentials cần được cấp đúng.
- Root filesystem readonly có thể yêu cầu volume tạm phù hợp với ứng dụng.
- SecurityContext làm giảm một số rủi ro runtime, **không thay** việc verify provenance/digest.
- Image digest có thể là index cho multi-platform node pool; hãy scan các child manifests liên quan.
- `IfNotPresent` với digest vẫn pin đúng object được yêu cầu khi nó có trong cache; không có nghĩa local image bất kỳ có tag tương tự sẽ được sử dụng.

### 12.5. Vì sao pin không làm Pod đang chạy tự restart?

Nếu registry tag bị di chuyển hoặc một CVE mới được công bố:

- **Pod đã chạy** không tự rebuild hoặc rollout theo thay đổi của registry.
- Với digest-pinned Deployment, đổi release cần **cập nhật PodTemplate image digest** hoặc thay đổi có chủ đích khác.
- Kubernetes controller tạo Pods mới theo spec mong đợi; phải xác minh node compatibility và trạng thái rollout.
- **`imagePullPolicy: Always`** không phải cơ chế tự cập nhật mọi container đã chạy.

Quy trình cập nhật cần kết hợp GitOps/CI change, rollout strategy, health checks và rollback.

## 13. Tính đồng nhất giữa các node: đừng chỉ so image tag

### 13.1. Tình huống node A/B không cùng image

Giả định:

1. Node A đã từng pull `api:prod` khi tag trỏ tới D1.
2. Registry tag `api:prod` được chuyển sang D2.
3. Node B chưa có image trong cache.
4. Deployment tạo thêm Pod với `imagePullPolicy: IfNotPresent`.

Có thể xảy ra:

| Pod | Node | Image reference trong spec | Image artifact thực |
|---|---|---|---|
| api-1 | Node A | `api:prod` | D1 còn cached |
| api-2 | Node B | `api:prod` | D2 được pull mới |

Cả hai Pod hiển thị cùng **tag string** nhưng artifact có thể khác. Sự cố tương thích schema/config giữa hai bản có thể bị chẩn đoán nhầm là lỗi network hoặc data race.

### 13.2. Đối chiếu theo content identity

Trong Kubernetes, có thể quan sát:

```bash
kubectl get pod -n payments -l app=api \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,IMAGEID:.status.containerStatuses[0].imageID'
```

Dòng này giả sử container cần xem là phần tử đầu tiên; nếu Pod có nhiều containers/init containers, phải chọn đúng container name khi phân tích. `imageID` phản ánh thông tin từ runtime, **cú pháp có thể khác** theo containerd/CRI-O/runtime, có thể tham chiếu digest hoặc runtime identifier. Đối chiếu với artifact đã release và platform; không mặc định `imageID` luôn bằng top-level registry **index digest**.

### 13.3. Quy tắc rollout tốt hơn

- Release manifest được sinh từ **digest đã qua kiểm thử**.
- Các replicas cùng Deployment nhận **cùng pinned top-level reference**.
- Chạy health/integration tests trên các **platforms** thực sự được deploy.
- Lưu release record có index digest và platform manifest digests.
- Quan sát runtime `imageID`/resolved identity để phát hiện drift hoặc policy bypass.
- Nếu cần rollback, chọn digest của release trước còn lưu và đã được approve.

## 14. CI/CD: ghi nhận digest ở đúng thời điểm

### 14.1. Pipeline dễ gặp race nếu chỉ truyền tag

Thiết kế yếu:

```text
CI Build -> push :staging
CI Test  -> test :staging
Security -> scan :staging
Deploy   -> deploy :staging
```

Mỗi bước resolve tag ở thời điểm khác nhau. Nếu pipeline song song ghi đè tag, các bước có thể làm việc trên **các artifact khác nhau** mà tên vẫn giống.

### 14.2. Pipeline dùng digest làm release identity

```mermaid
flowchart LR
    SRC["Source commit đã review"] --> BUILD["Build + push image"]
    BUILD --> DG["Ghi digest top-level từ kết quả push"]
    DG --> TEST["Test đúng digest"]
    DG --> SCAN["Scan/SBOM đúng digest và platform"]
    TEST --> GATE["Security/quality gate"]
    SCAN --> GATE
    GATE --> SIG["Sign/attest và verify identity policy"]
    SIG --> PROM["Promote đúng digest"]
    PROM --> DEP["Deploy image@sha256"]
    DEP --> OBS["Record + runtime verification"]
```

Giá trị digest được truyền qua các bước như **build artifact metadata**, không chỉ tra cứu tag tùy lúc. Khi quy trình sản xuất multi-platform image, xác định digest là **index** hay child manifest và kiểm tra toàn bộ platforms thuộc deployment scope.

### 14.3. Docker Buildx hỗ trợ xuất metadata

Ví dụ **mô tả pipeline** (không chạy tự động; các hostname và tên image là giả):

```bash
# Ví dụ cho CI runner đã được phép build/push registry.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --tag registry.example.invalid/team/api:build-1042 \
  --push \
  --metadata-file build-metadata.json \
  .

# Đọc trường metadata nếu phiên bản Buildx hỗ trợ.
jq -r '."containerimage.digest"' build-metadata.json
```

`--metadata-file` tạo **file metadata trong workspace của CI job**, không phải nội dung image; nên giữ file dưới artifact retention policy, không đưa raw secrets vào. Trường xuất digest và metadata schema cần đối chiếu Docker Buildx version.

**Điều quan trọng:** không lấy digest từ bước `docker pull repo:tag` xảy ra sau khi pipeline khác đã có cơ hội thay tag. Lý tưởng là lấy chính digest được xác nhận bởi build/push job và đối chiếu lại registry trong môi trường phát hành.

### 14.4. Release record nên chứa gì?

```yaml
release:
  service: payments-api
  source_commit: "<FULL_GIT_COMMIT>"
  build_run: "ci-1042"
  image_repository: "registry.example.invalid/team/api"
  image_digest: "sha256:<REAL_TOP_LEVEL_DIGEST>"
  image_media_type: "application/vnd.oci.image.index.v1+json"
  platforms:
    - linux/amd64
    - linux/arm64
  sbom_reference: "<SBOM_ARTIFACT_REF>"
  vulnerability_scan_reference: "<SCAN_REPORT_REF>"
  provenance_reference: "<ATTESTATION_REF>"
  approval_reference: "<CHANGE_OR_RELEASE_ID>"
  deployed_at_utc: "<TIMESTAMP>"
```

Đây là **mẫu tài liệu**; placeholder phải được thay bằng dữ liệu thật. Mỗi reference nên chỉ đến record có truy vết, kiểm soát truy cập và retention, không chép token hoặc private key vào file.

## 15. Pinning và verifying khác nhau như thế nào?

### 15.1. Ba câu hỏi bảo mật độc lập

1. **Integrity:** artifact có đúng bytes/digest đã được chọn không?
2. **Authenticity/provenance:** artifact có được xây dựng/phát hành bởi **danh tính và pipeline được tin cậy** không?
3. **Security posture:** artifact đã được quét, kiểm tra và có rủi ro CVE/chính sách nào ở **thời điểm này**?

Digest pinning trả lời mạnh câu hỏi (1). Chữ ký có trust policy, attestations và bảo vệ CI/registry phục vụ câu hỏi (2). Scanning, SBOM, policy, runtime hardening và patch process phục vụ câu hỏi (3).

### 15.2. Digest không phải chữ ký điện tử

Một attacker có thể tạo image độc hại và biết chính xác SHA-256 digest của nó. Việc biết digest không xác nhận người tạo là ai. Nếu deployment lấy digest này từ nguồn không tin cậy, nó vẫn đang pin image độc hại rất ổn định.

Khi dùng công cụ ký như Sigstore/Cosign hoặc hệ thống ký khác:

- Xác minh signature/attestation **gắn với đúng image digest**.
- Xác minh **identity/signer/issuer hoặc key** theo chính sách tin cậy.
- Xác minh build provenance/commit/workflow khi bắt buộc.
- Quản lý private signing keys hoặc keyless identity workflows đúng quy trình.
- Ngăn bypass: mọi đường deploy phải đi qua admission/verification policy.
- Kiểm thử failure mode khi signature thiếu, sai identity hoặc digest không trùng.

Đừng dừng ở câu “signature valid” nếu chưa biết **ai được phép ký artifact production**.

### 15.3. Digest cũng không phải một kết quả vulnerability scan

Một scanner report kiểu:

```text
Repository:   registry.example.invalid/team/api
Digest:       sha256:<D1>
Platform:     linux/amd64
Scanned at:   <UTC timestamp>
DB version:   <vulnerability database version>
Findings:     <severity and packages>
```

...chỉ nói về **artifact/platform và thời điểm scan**. Nếu registry tag được chuyển sang D2 mà deployment vẫn ghi tag, kết quả scan D1 **không chứng minh** D2 đã được kiểm tra.

Ngoài ra, một CVE mới có thể được công bố sau thời điểm scan D1. D1 vẫn cùng digest nhưng kết quả triage cần cập nhật. Vì vậy phải có **continuous vulnerability management**, không chỉ scan một lần rồi pin vô thời hạn.

### 15.4. SBOM phải gắn với đúng object/platform

Một image index có thể chứa:

- Manifest amd64 với packages/binaries A.
- Manifest arm64 với packages/binaries B.
- Attestation/referrer metadata bổ sung.

Một SBOM tạo từ child amd64 không tự bao phủ arm64. Báo cáo cần ghi rõ **SBOM target digest/platform** và policy coverage. Nếu platform artifacts được build độc lập, kiểm tra dependency và signatures cho từng scope thích hợp.

## 16. Registry security: tag immutability, quyền và retention

### 16.1. Những kiểm soát cần có

| Kiểm soát registry | Mục đích | Không thay thế được |
|---|---|---|
| Restricted push/tag permissions | Chỉ publisher được duyệt thay tag/artifact | Signature/provenance verification |
| Immutable tag rules | Ngăn retag trong scope policy | Pin digest và xử lý CVE |
| Audit push/tag/delete | Xác định actor và thay đổi registry | Endpoint security nếu log thiếu |
| Retention/garbage collection | Giữ artifact cần rollback và audit | Tính toàn vẹn artifact |
| Vulnerability scanning | Nhận diện CVE theo database/policy | Tính xác thực publisher |
| Signature/attestation storage | Lưu bằng chứng provenance | Xác minh signer tại deploy |
| Registry replication/mirroring | Tăng availability, hỗ trợ promotion | Bảo đảm digest giống nhau nếu có transforms |
| MFA/service account and short-lived tokens | Giảm quyền và rủi ro credential | Kiểm soát runtime Pod/host |

### 16.2. Digest bất biến nhưng artifact có thể không còn

Tag được xóa hoặc di chuyển không tự thay bytes của digest D1. Tuy nhiên, registry retention/garbage collection có thể xóa manifest/layers không còn được giữ theo policy.

Hậu quả:

- `docker pull repo@sha256:D1` thất bại.
- Cluster mới không thể khởi tạo release cũ.
- Disaster recovery/rollback không có artifact cần thiết.
- Signature/SBOM/attestation có thể mất hoặc không truy cập được nếu lưu không đồng bộ.

Vì vậy cần bảo đảm **release digests và những blobs liên quan được retention đủ thời gian**, hoặc có bản sao/artifact storage đáng tin phục vụ phục hồi.

### 16.3. Copy/mirror/promote image có thể làm digest thay đổi

Nếu công cụ copy giữ nguyên bytes và media types của đối tượng, digest tương ứng có thể được giữ nguyên. Nhưng nếu quá trình copy **chuyển đổi manifest media type, nén lại layer, thay index descriptors hoặc metadata**, bytes đối tượng thay đổi và digest có thể khác.

Không kết luận “copy từ registry A sang B thì digest chắc chắn đổi”, cũng không kết luận “tên image mới nhưng digest chắc chắn bằng”. Khi promotion qua registries:

1. Ghi digest nguồn được duyệt.
2. Copy bằng công cụ có tính năng bảo toàn nội dung khi phù hợp.
3. Quan sát digest/manifest/index đích.
4. Đối chiếu platform descriptors và nội dung cần thiết.
5. Verify chữ ký/provenance/attestations ở destination theo trust policy.
6. Cập nhật release reference sang **registry đích + digest đã verify** nếu digest thay đổi.
7. Ghi mapping source→destination trong release record.

Chỉ một tên tag `:prod` giống nhau trên hai registry **không chứng minh** nội dung giống nhau.

## 17. GitOps, Helm và admission: ai quyết định image cuối cùng?

### 17.1. GitOps lưu reference nào?

Trong repository triển khai, có thể lưu:

```yaml
image:
  repository: registry.example.invalid/team/api
  digest: "sha256:<REAL_RELEASE_DIGEST>"
  tag: "v1.8.0"
```

Đây là **values mẫu**, không phải Helm template chuẩn chung. Chart có thể hỗ trợ digest khác nhau; phải kiểm tra manifest được render thật và tránh tình huống values digest được ghi nhưng template vẫn tạo `repository:tag`.

**Câu hỏi review:** giá trị ở Git là digest, nhưng **final PodTemplate image** sau Helm/Kustomize/admission có còn `@sha256` không? Nếu không, policy pinning chưa thực sự có hiệu lực.

### 17.2. Admission policy có thể làm gì?

Một policy layer ở Kubernetes hoặc registry integration có thể:

- Từ chối image không dùng digest-pinned reference.
- Chỉ cho phép approved registries/repositories.
- Xác minh signature/attestation và signer identity.
- Ràng buộc image digest vào danh sách approved releases.
- Yêu cầu SBOM/scan kết quả phù hợp, tùy policy/hạ tầng.
- Ghi audit event nếu có image không đáp ứng.

Có thể tồn tại admission controller **mutate image tag thành digest**. Cần đánh giá nó resolve tag **lúc nào**, theo registry/credential nào, ghi lại digest nào, có race/replay không và kiểm soát fail-closed ra sao.

### 17.3. Quan sát manifest sau khi controller xử lý

Nếu có quyền đọc Kubernetes namespace lab:

```bash
kubectl get deployment api -n payments \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl get pods -n payments -l app=api -o wide
```

Với namespace hoặc tên app khác, thay theo tài sản thực được phép. Lệnh chỉ đọc spec; **không** dùng `kubectl set image` trên production trong bài thực hành nếu chưa được phê duyệt.

### 17.4. Khi build image multi-platform

Policy pinning top-level index digest là một bước; policy scanning/signing cũng phải bao phủ:

- Index digest.
- Child manifests cho architectures được triển khai.
- Provenance của các build jobs theo platform.
- Các platform không được phép trong cluster nếu chính sách yêu cầu.
- Retention của index cùng toàn bộ child manifests/blobs.

Đừng quên architecture-specific vulnerabilities hoặc dependencies khác nhau trong multi-stage/multi-platform builds.

## 18. Rollback, incident response và khả năng tái tạo

### 18.1. Rollback đúng là chọn lại artifact đã duyệt

Một rollback dựa trên tag:

```text
Revert image tag từ :v1.9.0 về :v1.8.0
```

...chỉ đáng tin nếu `v1.8.0` vẫn trỏ đúng artifact trước kia, registry giữ object và runtime sẽ pull/resolve đúng.

Rollback dựa trên digest rõ hơn:

```text
Current release → registry/repo@sha256:<D2>
Rollback        → registry/repo@sha256:<D1>
```

Phải bảo đảm D1 vẫn còn, platform phù hợp, cấu hình/DB schema có tương thích ngược và release cũ có thể **khởi động an toàn**, không chỉ pull được.

### 18.2. Nếu registry tag bị sửa trái phép

Chuỗi điều tra phù hợp:

1. Xác định tag nào, repository, registry và thời điểm mapping thay đổi.
2. Thu lịch sử registry audit: push, tag, delete, credential và principal.
3. Ghi nhận D1 trước thay đổi và D2 sau thay đổi từ nguồn logs/bằng chứng đáng tin.
4. Kiểm tra deployments nào dùng **tag** và có thể đã pull D2.
5. Kiểm tra deployments nào đã pin D1, trạng thái runtime imageID và node/platform.
6. Kiểm tra CI, signing keys, registry/service-account permissions có bị lạm dụng không.
7. Cô lập/thu hồi credentials bị ảnh hưởng theo IR runbook.
8. Restore artifact/retention từ nguồn tin cậy và triển khai lại digest đã verify.
9. Cập nhật alert tag mutation, policy và release promotion.

**Không** sửa nhãn `:prod` về D1 rồi kết luận mọi Pod đã trở về D1: cần kiểm tra rollout, Pod cache/pull policy và runtime identity.

### 18.3. Ba tính chất độc lập: identity, availability, security

```mermaid
flowchart TD
    D["Pinned digest"] --> I["Identity/Integrity: đúng đối tượng"]
    R["Registry retention + backups"] --> A["Availability: còn tải/khôi phục được"]
    V["Signing + provenance + scanning + policy"] --> S["Security/Trust: được chấp thuận và cập nhật"]
    I --> READY["Release có thể được đưa vào sản xuất"]
    A --> READY
    S --> READY
    READY --> RUN["Runtime hardening, monitoring và incident response"]
```

Đây là mô hình kiểm soát, không phải chứng minh rằng một artifact “không thể bị khai thác”. Khi cần khôi phục, cả **identity, availability và trust** đều phải được xem xét.

## 19. Các tình huống DevSecOps cần phân tích

### 19.1. Case A — Tag `prod` bị ghi đè trong lúc deploy

**Bối cảnh:** pipeline A scan D1, pipeline B gắn lại `:prod` sang D2, GitOps chỉ chứa tag.

**Vấn đề:** Pod mới có thể nhận D2, không phải D1 đã được kiểm tra. CI logs “scan pass” không chứng minh artifact được chạy.

**Thiết kế lại:** capture digest D1 ngay ở build/push, scan/sign/test/promote D1, GitOps tham chiếu `@sha256:D1`, hạn chế quyền retag và quan sát runtime digest.

### 19.2. Case B — Tag version bị republish để vá CVE

**Bối cảnh:** publisher thay base image dưới tag `3.21` để thêm bản vá. Dockerfile dùng `FROM alpine:3.21`.

**Vấn đề:** build mới có thể chọn base mới; điều này tốt cho patch nhưng làm thay đổi output trong cùng một “version tag”. Nếu release không ghi base digest, khó tái tạo hoặc chứng minh đã kiểm thử base nào.

**Thiết kế lại:** pin base digest trong mỗi release, có automation tạo PR cập nhật digest khi upstream vá lỗi, chạy tests/scans trước khi chấp thuận.

### 19.3. Case C — Một index, hai nền tảng

**Bối cảnh:** nhóm pin index I cho AMD64 và ARM64 nhưng chỉ kiểm tra binaries trên AMD64.

**Vấn đề:** I cố định danh sách descriptors, **không biến ARM64 binary thành AMD64 binary**. Có thể còn dependency khác trên ARM64.

**Thiết kế lại:** scan/attest/test cả hai child manifests, lưu platform digest mapping và xác nhận node pool platform scheduling.

### 19.4. Case D — Registry retention xóa release cũ

**Bối cảnh:** sản phẩm pin digest D1 và bảo lưu YAML, nhưng registry garbage collection xóa image sau một kỳ.

**Vấn đề:** digest không đổi về mặt identity; tuy nhiên pull và rollback thất bại vì object không còn.

**Thiết kế lại:** giữ artifact/child blobs/attestations theo lifecycle, thiết lập backup/replication hợp lệ, thử restore và ghi retention SLA.

### 19.5. Case E — Copy image sang registry nội bộ

**Bối cảnh:** image từ registry upstream có digest D1, tool mirror sang registry nội bộ chuyển đổi manifest format, sinh D2.

**Vấn đề:** copy có thể chứa chức năng tương đương nhưng digest không giống; việc replace D1 bằng D2 không thể coi là an toàn chỉ vì tên tag giống.

**Thiết kế lại:** kiểm tra source/destination manifest, signer/provenance, platform child digests và ghi mapping đã được duyệt.

### 19.6. Case F — Artifact có digest chính xác nhưng signer không tin cậy

**Bối cảnh:** attacker cung cấp digest của image do attacker push; pipeline thiếu verification, chỉ kiểm tra “có @sha256”.

**Vấn đề:** tham chiếu bất biến tới **đúng image độc hại**. Integrity với một giá trị tùy ý không đồng nghĩa trusted origin.

**Thiết kế lại:** registry allowlist, source/build provenance verification, signer identity policy, restricted CI credentials và security gate.

## 20. Bài thực hành 1 — Đọc tag, digest và Docker Image ID

### 20.1. Mục tiêu và điều kiện an toàn

Bài lab giúp phân biệt **image reference theo tag**, **registry digest** và **local image config ID**. Cần Docker CLI và Engine lab với quyền tải image public; không cần Docker socket mount vào container, không sửa daemon/registry và không push artifact.

Nếu không có quyền pull hoặc đang dùng Docker context production, chỉ đọc cấu trúc lệnh và phân tích đầu ra minh họa; **không đổi Docker context hoặc quyền host để buộc bài lab chạy**.

### 20.2. Bước 1 — Xác định engine đang kết nối

```bash
docker context show
docker version
```

Ghi lại client/server version và daemon host. Nếu Docker CLI kết nối remote Engine qua SSH, thao tác pull sẽ thay image cache **trên Engine server**, không phải nhất thiết trên workstation.

### 20.3. Bước 2 — Pull một tag rõ ràng

```bash
docker pull docker.io/library/alpine:3.21
```

Đọc dòng `Digest: sha256:...` do Docker hiển thị. Không sao chép digest của tài liệu cũ làm giá trị thực; publisher có thể cập nhật tag.

### 20.4. Bước 3 — Quan sát local metadata

```bash
docker image ls --digests alpine

docker image inspect docker.io/library/alpine:3.21 \
  --format 'ImageID={{.Id}}'

docker image inspect docker.io/library/alpine:3.21 \
  --format 'RepoTags={{json .RepoTags}}'

docker image inspect docker.io/library/alpine:3.21 \
  --format 'RepoDigests={{json .RepoDigests}}'
```

**Mẫu báo cáo:**

| Trường | Giá trị thực tế người học điền | Điều nó đại diện |
|---|---|---|
| Repository:tag | ... | Tên tham chiếu có thể bị thay đổi mapping ở registry |
| Digest từ `docker pull` | ... | Object digest được registry/runtime thông báo |
| `ImageID` | ... | Image config-based ID của image local |
| `RepoDigests` | ... | Registry/repository references và digest được lưu trong local metadata |
| Time UTC | ... | Lúc đã quan sát |
| Engine version/platform | ... | Đặt kết quả vào đúng bối cảnh |

**Câu hỏi:** nếu `ImageID` và repository digest không trùng, đó có phải bằng chứng image bị sửa trái phép không? **Không.** Hai trường có thể đại diện cho các đối tượng khác nhau; phải xác định object type trước khi so sánh.

### 20.5. Tiêu chí đạt

Người học giải thích được: “Tag giúp chọn image ở thời điểm resolve; digest định danh một manifest/index theo bytes; Docker Image ID thường đến từ image configuration, không nên dùng tùy tiện làm registry manifest digest.”

## 21. Bài thực hành 2 — Mô phỏng tag mutable ngay trên máy lab

### 21.1. Ý tưởng

Lệnh `docker tag` tạo/gắn một **local name:tag reference** cho image đã có. Nó **không push** tag lên registry. Ta sẽ cho một local tag `lesson-tag-demo:current` lần lượt chỉ tới hai image khác nhau để mô phỏng cơ chế “cùng tên, nội dung đổi” ở phạm vi local image store.

**Phạm vi an toàn:** chỉ dùng Docker Engine lab, tạo một tag demo mới. Trước tiên kiểm tra tag đó chưa được sử dụng để tránh ghi đè local reference của người khác. Không dùng `:prod` hoặc repository của ứng dụng thật.

### 21.2. Kiểm tra tên demo chưa tồn tại

```bash
docker image inspect lesson-tag-demo:current --format '{{.Id}}'
```

Nếu Docker báo không tìm thấy image, tên demo chưa được định nghĩa trong local store đang quan sát. Nếu có kết quả, **chọn tên demo khác**, không ghi đè.

### 21.3. Gán local tag cho image A

```bash
docker pull alpine:3.21
docker tag alpine:3.21 lesson-tag-demo:current

docker image inspect lesson-tag-demo:current \
  --format '{{.Id}}'
```

Ghi Image ID là **A-ID**.

### 21.4. Trỏ cùng tag local sang image B

```bash
docker pull busybox:1.36
docker tag busybox:1.36 lesson-tag-demo:current

docker image inspect lesson-tag-demo:current \
  --format '{{.Id}}'
```

Ghi Image ID là **B-ID**. Trong lab điển hình, A-ID khác B-ID vì hai image khác nhau; nếu không, kiểm tra engine/context/image state trước khi kết luận.

### 21.5. Điều vừa xảy ra

- Tag text `lesson-tag-demo:current` giữ nguyên.
- Local mapping từ tag tới image đổi từ Alpine sang BusyBox.
- Content ID của Alpine trước đó **không bị sửa nội dung**.
- Đây là **mô phỏng local name re-assignment**, không chứng minh đã đổi tag trên registry.
- Một deployment pull registry tag sẽ phụ thuộc registry resolution, không phụ thuộc local tag demo trên engine khác.

### 21.6. Dọn dẹp chỉ local tag demo

```bash
docker image rm lesson-tag-demo:current
```

Lệnh chỉ yêu cầu bỏ tên tag demo đã tạo. Không chạy `docker system prune` và không xóa image theo raw ID vì các image đó có thể được dùng trong lab khác.

**Câu hỏi tổng kết:** nếu CI scan A nhưng deploy chỉ dựa vào cùng một tag mà registry đã trỏ sang B, kết quả scan A có đủ làm bằng chứng an toàn cho B không? **Không.**

## 22. Bài thực hành 3 — Multi-platform index và platform manifests

### 22.1. Điều kiện

Docker CLI với Buildx plugin và quyền **đọc registry public**. Lệnh dưới đây không push/xóa image. Nếu Buildx không khả dụng, người học phân tích cấu trúc OCI từ mục 5–6 và không bịa đầu ra.

### 22.2. Truy vấn top-level artifact

```bash
docker buildx imagetools inspect docker.io/library/alpine:3.21
```

Hãy tìm:

1. `MediaType` của top-level object: manifest hay manifest list/index.
2. Top-level `Digest`.
3. Danh sách `Manifests` (nếu có).
4. Hai mục platform `linux/amd64` và `linux/arm64` nếu image hiện tại cung cấp.
5. Digest của từng platform manifest.
6. Những mục không phải runnable platform, nếu được hiển thị.

### 22.3. Mẫu phân tích

| Artifact | Media type / platform | Digest thực lấy được | Ý nghĩa |
|---|---|---|---|
| Top-level | Index hoặc single manifest | ... | Đối tượng image reference đầu tiên trỏ tới |
| Child A | `linux/amd64` | ... | Manifest cho x86-64 |
| Child B | `linux/arm64` | ... | Manifest cho ARM64 |
| Additional metadata | Attestation/unknown (nếu có) | ... | Không mặc nhiên là một runtime platform |

### 22.4. Câu hỏi

- Hai node khác architecture cùng pin top-level index digest có nhất thiết chạy cùng binary bytes không?
- Nếu một scanner chỉ kiểm tra child amd64, có thể xác nhận tất cả child arm64 đều sạch CVE không?
- Vì sao Docker local `.Id` có thể khác top-level registry index digest?
- Nếu CI chỉ lưu child digest amd64 nhưng cluster có arm64 nodes, nên đổi release design thế nào?

**Tiêu chí đạt:** vẽ được index → child manifests → config/layers và phân biệt các digests theo đúng object.

## 23. Bài thực hành 4 — Review Dockerfile có base image chưa pin

### 23.1. Đề bài

Một team đang dùng:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "server.js"]
```

Giả sử source Git và lockfile giữ nguyên nhưng tag base được publisher cập nhật. Team muốn biết tại sao output build digest mới khác release trước.

### 23.2. Yêu cầu người học

1. Xác định **base reference** chưa pin.
2. Nêu ba nguyên nhân có thể làm output khác dù source không đổi.
3. Đề xuất dạng `FROM ...@sha256:<DIGEST>`.
4. Giải thích vì sao vẫn cần bảo vệ npm dependency/package registry, lockfile và toolchain.
5. Đề xuất một workflow cập nhật digest có security scan, tests và review.
6. Phân biệt digest của **base image** với digest của **final application image**.

### 23.3. Đáp án gợi ý

Ví dụ cấu trúc sửa:

```dockerfile
# Không chạy nguyên văn: thay bằng digest thật của base được duyệt.
FROM node:22-alpine@sha256:<BASE_DIGEST>
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
CMD ["node", "server.js"]
```

- Pin `FROM` giúp ràng buộc base artifact theo digest.
- `npm ci` sử dụng lockfile và integrity metadata khi có, nhưng cần xét package registry, build environment, scripts và các yếu tố nondeterministic khác.
- Base image được cập nhật để vá lỗi cần một PR nâng digest, rebuild final image, test/scan/sign và lưu **final image digest**.
- Không triển khai bằng `node:22-alpine` từ registry public chỉ vì nó có cùng chữ `22`.

**Không nên làm:** dùng digest ví dụ giả làm release value rồi xem lỗi pull là “Docker có vấn đề”.

## 24. Bài thực hành 5 — Phân tích Kubernetes imagePullPolicy

### 24.1. Ba cấu hình để so sánh

**Mẫu A: tag mutable, cache cục bộ**

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api:prod
    imagePullPolicy: IfNotPresent
```

**Mẫu B: tag mutable, resolve mỗi lần start**

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api:prod
    imagePullPolicy: Always
```

**Mẫu C: digest-pinned**

```yaml
containers:
  - name: api
    image: registry.example.invalid/team/api@sha256:<RELEASE_DIGEST>
    imagePullPolicy: IfNotPresent
```

Tất cả chỉ là đoạn Pod spec mẫu, không deploy trực tiếp.

### 24.2. Bài toán thời gian

Giả sử tag `:prod` trỏ D1 vào thứ Hai và D2 vào thứ Sáu. Node A đã cache D1, Node B chưa có image.

| Mẫu | Điều có thể xảy ra | Kết luận |
|---|---|---|
| A | Node A dùng image cache D1, Node B pull D2 | Cùng tag nhưng Pod artifacts khác nhau |
| B | Khi start, runtime resolve tag hiện tại rồi dùng blobs/cache đúng digest; có thể chuyển D2 | Không pin content, chỉ tăng tần suất resolution |
| C | Runtime yêu cầu đúng D1 nếu release digest được chọn là D1 | Không bị tag movement đổi artifact, nhưng phải còn D1 |

**Câu hỏi quan trọng:** Mẫu B có làm **Pod hiện đang chạy** tự restart sau khi tag đổi không? **Không.** `Always` tác động tới quá trình launch/pull, không phải một hệ thống tự động phát hiện/push upgrade vào process đang chạy.

### 24.3. Kiểm tra read-only một cluster lab đã có quyền

```bash
kubectl get deployment api -n payments \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

kubectl get pods -n payments -l app=api \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,IMAGE:.spec.containers[0].image,IMAGEID:.status.containerStatuses[0].imageID'
```

Không phải cluster nào cũng có namespace `payments` hoặc Deployment `api`. Chỉ dùng ở lab có sẵn tài nguyên tương ứng, hoặc điều chỉnh tên khi được cấp quyền.

Ghi lại sự khác biệt giữa **spec image** và **runtime imageID**, kèm caveat về format của container runtime và multi-platform manifests. Đừng xóa/rollout Pods chỉ để thử hành vi cache trên production.

## 25. Bài thực hành 6 — Xây dựng release gate theo digest

### 25.1. Tình huống

Pipeline `payments-api` có ba jobs chạy song song:

- Job A build artifact D1, tạo scan report PASS cho D1.
- Job B push artifact D2 và thay tag `:staging`.
- Job C deploy manifest ghi `image: payments-api:staging`.

Không có dấu hiệu attacker; chỉ có một lỗ hổng **race condition vận hành**. Bạn cần sửa thiết kế, không chỉ thêm sleep hoặc retry.

### 25.2. Bảng yêu cầu của release gate

| Gate | Input bất biến cần đối chiếu | Điều phải chặn |
|---|---|---|
| Build/push | Source commit + build metadata + produced digest | Release không có digest rõ |
| Functional test | Chính digest sẽ deploy | Test D1 nhưng deploy D2 |
| Scan | Digest, media type và mọi platform áp dụng | Scan report khác artifact |
| SBOM | SBOM target digest/platform | SBOM của base hoặc child khác |
| Sign/provenance | Attestation gắn digest + trusted identity | Chữ ký sai signer/workflow |
| Registry promotion | Mapping source→destination digest | Đổi bytes không có review |
| GitOps/admission | Final PodTemplate image `@sha256` | Chỉ dùng mutable tag |
| Rollout | Runtime resolved image identity và health | Pod khác release hoặc failed readiness |
| Retention/rollback | D1 và required blobs/attestations còn tồn tại | Không có artifact để khôi phục |

### 25.3. Pseudocode chính sách (minh họa, không chạy)

```text
require release.image_repository in approved_registries
require release.image_digest != ""
require is_valid_sha256_digest(release.image_digest)
require scan.target_digest == release.image_digest
require tests.target_digest == release.image_digest
require verify_signature(release.image_digest, trusted_identity_policy)
require verify_provenance(release.image_digest, approved_builder_policy)
require coverage_for_all_deploy_platforms(release.image_digest)
require render_deployment_image_by_digest(release.image_repository, release.image_digest)
require retention_policy_keeps_release(release.image_digest)
```

Đây là **pseudocode học thuật**. Trong hệ thống thật, index/child digest mapping và loại attestations cần xử lý đúng định dạng OCI, không đơn giản so một trường string của mọi scanner.

### 25.4. Câu hỏi đánh giá

1. Vì sao kiểm tra `release.image_digest != ""` chưa đủ chứng minh an toàn?
2. Nếu scanner báo PASS D1, pipeline nên làm gì khi release metadata chuyển sang D2?
3. Nếu image multi-platform, cần bằng chứng gì cho ARM64?
4. Nếu registry đích đổi manifest bytes khi copy, nên lưu những digest nào?
5. Khi phải rollback, có đủ chỉ giữ YAML cũ không?
6. Vì sao signature verification phải có identity policy chứ không chỉ signature cryptographically valid?

**Tiêu chí đạt:** thiết kế kết nối artifact identity xuyên **mọi bước**, có cơ chế từ chối khi bằng chứng không khớp và có rollback/retention rõ.

## 26. Bộ quy tắc áp dụng trong dự án

### 26.1. Với developer

- Dùng tag có ý nghĩa để mô tả release/build nhưng không giả định nó immutable.
- Ghi digest **base image** đã dùng khi build release.
- Tránh `FROM :latest` hoặc dependency không khóa version nếu tính lặp lại quan trọng.
- Không nhúng credentials vào image layers, Dockerfile hoặc logs.
- Phối hợp nâng base digest khi có advisory và chạy regression tests.
- Hiểu rằng cùng code/tag nhưng build digest khác có thể do inputs/metadata khác.

### 26.2. Với CI/CD

- Capture image digest ngay từ output build/push đáng tin và lưu thành release metadata.
- Test, scan, SBOM và attest **đúng digest/platform**.
- Kiểm soát quyền push/tag, tách signer/deployer identities.
- Không dùng tag mutable làm khóa duy nhất giữa các pipeline jobs.
- Nếu có promotion qua registry, xác minh content integrity và ghi mapping digest.
- Luôn có đường rollback tới artifact còn khả dụng và được duyệt.

### 26.3. Với Platform/Kubernetes

- Render workload image dưới dạng `repository@sha256:...`.
- Xác minh PodTemplate được admit thực tế và runtime identity.
- Quản lý `imagePullPolicy` có chủ đích; không nhầm `Always` với content pinning.
- Đánh giá index/child manifests và architecture khác nhau.
- Bật admission/registry allowlist, signature/provenance verification theo risk policy.
- Theo dõi registry retention, image pull errors và drift giữa rollout Pods.
- Đừng gỡ bỏ least privilege, seccomp, capabilities/LSM hoặc network policy chỉ vì digest đã pin.

### 26.4. Với Security/Incident Response

- Đối chiếu báo cáo CVE/SBOM/signature theo digest và platform.
- Khi tag bị retag, xác định ai sửa và Pod nào thật sự resolve digest mới.
- Không coi một tag name là chứng cứ artifact đã chạy.
- Lưu log build/push/promotion, signer identity, image digest, runtime imageID cùng timestamp.
- Điều tra cả registry credentials, CI/build integrity, secrets và host runtime khi có compromise.

## 27. Những ngộ nhận thường gặp

| Nhận định sai hoặc thiếu | Diễn giải chính xác |
|---|---|
| “Tag `latest` luôn là bản mới và tốt nhất.” | Nó là một tag bình thường, do publisher quản lý ánh xạ. |
| “Tag `v1.8.0` mặc định immutable.” | Chỉ immutable khi registry/policy enforce. |
| “Có SHA-256 trong tên tag nghĩa là pin content.” | Tag string có chữ hash vẫn có thể bị đổi; cần reference `@sha256:...`. |
| “Tag và digest khác nhau chỉ ở cú pháp.” | Tag là tên; digest là định danh bytes của object. |
| “Mọi giá trị `sha256:` của image đều tương đương.” | Manifest/index/config/layer digests là các đối tượng khác nhau. |
| “Docker Image ID chính là registry index digest.” | Image ID thường là config digest; registry reference dùng top-level manifest/index digest. |
| “Same digest = same machine code trên mọi architecture.” | Một index digest có thể trỏ tới child manifests khác nhau theo platform. |
| “Pin digest sẽ tự cập nhật base khi có CVE.” | Không; phải chủ động thay digest theo release process. |
| “Có digest là biết image do ai ký.” | Không; cần signature/provenance verification và identity policy. |
| “Có digest là image không có CVE.” | Không; CVE status thay đổi theo thời gian và scanner scope. |
| “Một SBOM của amd64 bao phủ arm64.” | Không tự động; cần platform coverage đúng. |
| “`imagePullPolicy: Always` khóa một tag.” | Nó có thể resolve tag lại mỗi lần launch; tag vẫn mutable. |
| “`IfNotPresent` trên mọi node dùng cùng tag thì luôn giống image.” | Cache cũ/mới có thể dẫn đến artifact khác. |
| “Đổi registry tag sẽ tự cập nhật Pods đang chạy.” | Không; cần rollout/khởi tạo theo controller và policy. |
| “Giữ digest trong Git bảo đảm rollback luôn được.” | Registry có thể GC/delete artifact; cần retention/backup và compatibility. |
| “Copy sang registry khác luôn có cùng digest.” | Nếu object bytes được giữ thì có thể; nếu có transforms thì có thể khác. |
| “Copy sang registry khác luôn đổi digest.” | Không; content-preserving copy có thể giữ digest. |
| “Chỉ cần một scan PASS của tag là đủ cho production.” | Phải ràng buộc scan với digest/platform và deployment thật. |
| “Immutable tags thay thế hoàn toàn việc lưu digest.” | Tag policy và digest pinning là hai lớp riêng, nên phối hợp. |
| “Image scan xanh nghĩa kernel/container runtime đã an toàn.” | Host kernel/runtime và runtime privileges là các lớp khác. |
| “Pin image trong Dockerfile là pin luôn final image.” | Base digest chỉ là input; final image có digest riêng. |
| “Digest luôn tồn tại trên registry mãi mãi.” | Retention/garbage collection có thể xóa objects. |

## 28. Checklist tự đánh giá

Chỉ đánh dấu khi có thể giải thích bằng một **image reference hoặc bằng chứng thực tế**:

- [ ] Tôi phân biệt được repository, tag và digest.
- [ ] Tôi biết tag `latest` không tự mang nghĩa “mới nhất”.
- [ ] Tôi biết tag Semantic Version vẫn có thể bị ghi đè nếu registry không enforce immutability.
- [ ] Tôi viết đúng dạng `repository@sha256:<digest>`.
- [ ] Tôi mô tả được tính content-addressed của một object OCI.
- [ ] Tôi phân biệt index digest và manifest digest từng platform.
- [ ] Tôi phân biệt Docker Image ID/config digest với `RepoDigests`.
- [ ] Tôi phân biệt compressed layer digest với uncompressed DiffID.
- [ ] Tôi dùng Docker CLI đọc tag, digest và image ID trên lab.
- [ ] Tôi có thể giải thích một trường hợp tag trỏ D1 hôm nay và D2 ngày mai.
- [ ] Tôi biết `FROM ...@sha256` pin base nhưng không tự làm build reproducible hoàn toàn.
- [ ] Tôi biết cách cập nhật base digest khi có bản vá.
- [ ] Tôi hiểu mặc định và giới hạn của Kubernetes `imagePullPolicy`.
- [ ] Tôi biết `Always` không tự restart Pods đang chạy.
- [ ] Tôi kiểm tra được image reference trong PodTemplate và runtime resolved identity.
- [ ] Tôi thiết kế được CI pipeline test/scan/deploy cùng digest.
- [ ] Tôi biết ký và xác minh image phải gắn đúng digest cùng trust policy.
- [ ] Tôi không nhầm digest với nguồn gốc, chữ ký hay tình trạng CVE.
- [ ] Tôi biết quản lý registry immutability, push permissions và retention.
- [ ] Tôi hiểu registry mirror có thể giữ hoặc làm thay đổi digest tùy representation.
- [ ] Tôi biết cần scan/attest cả platforms được triển khai.
- [ ] Tôi biết cần giữ release artifact và blobs để rollback.
- [ ] Tôi phân biệt PASS của scanner với approval cho image thực tế.
- [ ] Tôi hoàn thành ít nhất ba bài lab với output hoặc bảng diễn giải.
- [ ] Tôi nối được image digest với secrets, Kubernetes policy, runtime monitoring và incident response.

## 29. Câu hỏi ôn tập với đáp án ngắn

1. **Tag là gì?** Tên có thể được gắn lại tới manifest/index khác trong một repository theo quyền/policy registry.
2. **Digest là gì?** Cryptographic hash của bytes một object OCI/registry cụ thể, thường là manifest hoặc image index khi dùng trong image reference.
3. **`:latest` có bất biến không?** Không; nó vẫn là tag.
4. **`v1.8.0` có bất biến theo chuẩn Semantic Version không?** Không tự động; phải có registry tag immutability policy.
5. **Image ID và RepoDigests có thể khác nhau vì sao?** Image ID thường tính từ config, còn registry digest tham chiếu manifest/index.
6. **Một index digest có chứa nhiều architectures không?** Có thể, nó tham chiếu nhiều manifests/platforms.
7. **Cùng index digest trên AMD64/ARM64 có chạy cùng binary không?** Không nhất thiết; runtime chọn child manifest phù hợp.
8. **Pin digest có tự chứng minh image do đội CI nội bộ build không?** Không; cần provenance/signature và trusted identity verification.
9. **Digest có giúp scan report gắn đúng artifact không?** Có, nếu report ghi đúng digest/platform và release gate so khớp.
10. **Scan D1 có chứng minh D2 an toàn không?** Không.
11. **`imagePullPolicy: Always` có làm tag bất biến không?** Không.
12. **`imagePullPolicy: IfNotPresent` có thể dùng cache cũ khi tag đổi không?** Có, tùy local image store/runtime.
13. **Kubernetes có tự cập nhật policy khi đổi tag sang latest không?** Không nhất thiết; defaulting được thiết lập khi object tạo ban đầu.
14. **Pin `FROM` có pin final image không?** Nó pin một input; final image được build có digest riêng.
15. **Cần làm gì khi base image có CVE mới?** Cập nhật sang digest base đã vá, rebuild, test/scan/sign và deploy final digest mới.
16. **Digest D1 có thể không pull được sau vài tháng không?** Có, nếu object bị xóa/GC hoặc registry không sẵn sàng.
17. **Copy artifact giữa registries có luôn giữ digest không?** Không; phụ thuộc bytes, media types và transforms.
18. **Trường nào nên đưa vào release record?** Repository, top-level digest, platform mapping, commit/build, scan/SBOM, provenance, approval, timestamp.
19. **Vì sao rollback bằng tag kém chắc chắn hơn digest?** Tag có thể đã trỏ sang artifact khác.
20. **Nên dùng tag vào việc gì?** Đặt tên dễ tìm, tương tác con người và mapping release; khi triển khai an toàn, dùng digest để ràng buộc content.
21. **Tại sao phải kiểm tra rendered manifest sau Helm/GitOps?** Một giá trị digest trong file nguồn có thể không được template đưa vào PodTemplate.
22. **Tại sao một chữ ký cryptographically valid chưa đủ?** Cần xác nhận signer identity/issuer và policy phát hành.
23. **Nếu tag bị thay trái phép, chỉ đưa tag về D1 đủ chưa?** Không; phải xác minh workloads thực tế, registry/CI compromise và rollout lại artifact tin cậy.
24. **Pin digest có thay seccomp và non-root không?** Không; identity artifact khác với quyền process runtime.
25. **Một image index được scan một child có đủ cho cluster nhiều CPU architecture không?** Không; cần kiểm tra những child manifests thực sự có thể chạy.

## 30. Nguồn tham khảo và tổng kết

Các nguồn có thẩm quyền để tự kiểm chứng, đặc biệt khi Docker, Kubernetes, OCI specification hoặc registry triển khai được nâng phiên bản:

- [OCI Image Manifest Specification](https://github.com/opencontainers/image-spec/blob/main/manifest.md) — cấu trúc manifest, config và layer descriptors.
- [OCI Image Index Specification](https://github.com/opencontainers/image-spec/blob/main/image-index.md) — manifest list/index và platform entries.
- [OCI Distribution Specification](https://github.com/opencontainers/distribution-spec) — cơ chế registry content distribution và references.
- [Docker Docs — Pull an image by digest](https://docs.docker.com/reference/cli/docker/image/pull/) — image tag và immutable digest references.
- [Docker Docs — List images and digests](https://docs.docker.com/reference/cli/docker/image/ls/) — `docker image ls --digests`.
- [Docker Docs — docker image inspect](https://docs.docker.com/reference/cli/docker/image/inspect/) — image metadata, `Id`, `RepoTags` và `RepoDigests`.
- [Docker Engine API ImageInspect schema](https://docs.docker.com/reference/api/engine/version/v1.57/schemas/ImageInspect/) — khác biệt của Image ID và registry manifest digests.
- [Docker Buildx — imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/) — đọc registry manifests, index và platforms.
- [Docker Buildx — build](https://docs.docker.com/reference/cli/docker/buildx/build/) — build, push và metadata-file output.
- [Docker Docs — Image digests](https://docs.docker.com/dhi/explore/security-concepts/digests/) — ý nghĩa digest và tính bất biến theo nội dung.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/) — cập nhật base, pin dependencies và thiết kế build.
- [Kubernetes — Images](https://kubernetes.io/docs/concepts/containers/images/) — image references, digest pinning, `imagePullPolicy` và trạng thái pull cache.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — PodTemplate/rollout/rollback semantics.
- [Kubernetes — Image pull policies](https://kubernetes.io/docs/concepts/containers/images/#image-pull-policy) — pull policy defaults và giới hạn.
- [Sigstore Cosign documentation](https://docs.sigstore.dev/cosign/verifying/verify/) — xác minh image signatures/identities theo policy.
- [SLSA framework](https://slsa.dev/) — provenance và bảo đảm supply-chain build.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final) — bảo vệ container xuyên suốt vòng đời.

**Kết luận:** **tag là tên có thể thay đổi, còn digest định danh bytes của một đối tượng nội dung cụ thể**. Tag tốt cho tìm kiếm và quản lý release, nhưng nếu muốn test/scan/sign và deploy **chính xác artifact đã duyệt**, hãy dùng `repository@sha256:<digest>` và lưu đủ context: registry, OCI media type, image index/child platforms, build metadata, provenance, SBOM/scan, retention và runtime identity. Digest pinning phải đi cùng quy trình nâng phiên bản có kiểm soát: **pin để ổn định một release, cập nhật digest để nhận bản vá, verify để bảo đảm nguồn gốc, và giám sát để chứng minh bản chạy thực tế**. Đây là nền tảng thiết kế image an toàn trong DEVSECOPS_CONTAINER_SECURITY.
