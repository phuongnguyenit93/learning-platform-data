# Kiến trúc registry và ranh giới tin cậy khi push, pull

> **Học phần:** `DEVSECOPS_CONTAINER_SECURITY` — Bảo mật container từ khâu thiết kế image, build, scan lỗ hổng, SBOM, phân phối qua registry đến chạy workload; kết hợp quản lý secrets, giới hạn đặc quyền Linux, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố.  
> **Chương:** Bảo vệ registry.  
> **Chủ đề:** Kiến trúc registry OCI/container image và **ranh giới tin cậy** khi push, pull, resolve tag, xác thực, phân quyền, kiểm chứng nội dung và đưa artifact tới môi trường thực thi.  
> **Phạm vi thực hành:** Phân tích luồng CI → registry → Kubernetes node, lập ma trận quyền, kiểm tra digest và chính sách phân phối. Mọi host `example.invalid`, image digest placeholder và identities trong bài là **giả lập**, không phải endpoint hoặc credential dùng được.

## 1. Mở đầu: image đã được pull thành công có đáng tin không?

Một nhóm phát triển xây dựng dịch vụ đặt hàng trên CI, đẩy image `registry.example.invalid/team/orders:stable` lên private registry. Deployment Kubernetes cũng sử dụng tag `stable`. Mọi thứ trông đúng: CI xanh, registry yêu cầu login, Pod kéo image thành công.

Một ngày sau, một job build thử nghiệm dùng lại quyền push quá rộng và gán tag `stable` cho một image chưa được kiểm tra. Pod mới khởi động bằng nội dung khác; hệ thống vẫn thấy “pull successful”. Scanner từng quét image cũ, còn chữ ký và SBOM được lưu theo một digest mà không ai so với image thực đang chạy.

Sự cố không nhất thiết đòi xâm nhập registry. Chỉ cần một **ranh giới quyền hoặc identity bị hiểu sai**:

- Quyền push vào repository không tương đương quyền phát hành bản được production tin cậy.
- Tag `stable` là tham chiếu có thể thay đổi nếu registry/policy cho phép.
- Login thành công chỉ cho biết caller được cấp thao tác trên repository theo authorization; nó không chứng minh artifact được build từ source đã review.
- Digest xác định nội dung, nhưng không tự chứng minh nội dung đến từ nhà phát hành đáng tin.
- Kubernetes kéo image là một thao tác của **node/container runtime**, không phải bằng chứng admission đã kiểm nguồn gốc.
- Một registry mirror/cache có thể nằm giữa node và upstream; đường truy cập vật lý có thể khác tên image trong PodSpec.
- Một image vừa được ký không tự an toàn nếu tổ chức không kiểm chữ ký, signer identity và policy ở đúng digest.

**Mục tiêu học:** hiểu registry như một dịch vụ phân phối content-addressable có nhiều mặt phẳng bảo mật, rồi xác định chính xác **ai tin ai, tin cái gì, qua bằng chứng nào và ở công đoạn nào**.

### 1.1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt OCI registry, repository, tag, manifest, index, layer blob và digest.
2. Vẽ luồng push/pull cùng actor: developer/CI, builder, auth service, registry, object store, mirror, admission controller, kubelet, CRI runtime và Pod.
3. Giải thích HTTP Registry API v2/OCI Distribution: `/v2/`, Bearer challenge, token scopes, upload blobs và tải manifests.
4. Nhận diện các ranh giới **identity, authorization, content integrity, provenance, network, runtime và organizational trust**.
5. Thiết kế push credential tách khỏi pull credential, publisher role tách khỏi builder và registry administrator.
6. Phân biệt TLS server authentication, repository authentication, image digest verification và signature/provenance verification.
7. Đánh giá rủi ro mutable tag, name confusion, cross-repo blob access, retention, mirror/cache và đa kiến trúc.
8. Diễn giải cách Kubernetes pull image và tác dụng/giới hạn của `imagePullSecrets`, ServiceAccount, admission và `imagePullPolicy`.
9. Thiết kế pipeline build → scan/SBOM → sign/attest → promote → deploy → verify theo digest.
10. Thực hiện các lab quan sát read-only, threat modeling, thiết kế ACL và xử lý tình huống registry/CI bị lạm dụng.

## 2. Registry giải quyết bài toán gì trong chuỗi cung ứng container?

Registry là điểm **lưu và phân phối** image/artifact. Trong hệ OCI phổ biến, ứng dụng tạo một image gồm metadata và filesystem content; image được đẩy lên repository; máy chạy có quyền và kết nối phù hợp sẽ tải các thành phần cần thiết để tạo container.

Registry có thể là dịch vụ công khai, nội bộ, managed cloud, self-hosted hoặc proxy/mirror. Những tính năng như scanning, tag immutability, signing enforcement, replication, quarantine và retention **không mặc nhiên có hoặc bật** trên mọi sản phẩm.

### 2.1. Tại sao registry là ranh giới bảo mật trọng yếu?

Registry nối nhiều trust domain:

- **Build domain:** chạy Dockerfile, install scripts và dependency resolution; có nguy cơ input không tin cậy.
- **Publishing domain:** có quyền ghi artifact/tag/metadata vào repository.
- **Registry storage domain:** duy trì blobs/manifests và phân quyền truy cập.
- **Promotion domain:** quyết định digest nào đủ điều kiện vào production.
- **Deployment domain:** Kubernetes admission/CI GitOps quyết định workload nào được triển khai.
- **Runtime domain:** node/container runtime pull image và thực thi workload.
- **Evidence domain:** scanner/SBOM, chữ ký, provenance, audit events và policy decisions.

Nếu mọi domain cùng chia sẻ một account có quyền admin, một build bị chiếm có thể ghi đè release và đồng thời xóa audit evidence.

### 2.2. Không nhầm registry với runtime

Registry không trực tiếp chạy process của ứng dụng. Một finding phát hiện trong registry catalog là dữ liệu về artifact lưu trữ; một workload đang chạy cần xác định **image digest** và cấu hình runtime thực tế. Registry có thể chứa image cũ không còn được deploy, trong khi node vẫn chạy cached image không còn hiện trong tag mới nhất.

## 3. Sơ đồ kiến trúc tổng thể: ba mặt phẳng và luồng dữ liệu

```mermaid
flowchart LR
    subgraph Build["Build và publishing"]
      Dev["Source repo / review"]
      CI["CI builder"]
      QA["Scan, SBOM, tests"]
      Sign["Signer / attestations"]
    end
    subgraph Dist["Distribution"]
      Auth["Auth/token service"]
      Reg["OCI registry API"]
      Obj["Blob/object storage"]
      Mirror["Mirror/cache optional"]
    end
    subgraph Run["Deployment & runtime"]
      Gate["Admission / policy"]
      Kube["Kubelet/CRI runtime"]
      App["Container workload"]
    end
    Dev --> CI --> QA --> Sign
    Sign -->|"Push manifest/blobs; scoped credential"| Reg
    Reg <-->|"Bearer challenge/token validation"| Auth
    Reg <--> Obj
    Reg <-->|"Sync/proxy theo policy"| Mirror
    QA -. "SBOM/scan evidence" .-> Gate
    Sign -. "Digest/signature/provenance" .-> Gate
    Gate -->|"PodSpec được nhận"| Kube
    Kube -->|"pull; node identity / pull credential"| Reg
    Kube -. "hoặc approved mirror" .-> Mirror
    Kube --> App
```

Sơ đồ mô tả các vai trò logic; triển khai thực tế có thể dùng chung API/auth service, managed object store, reverse proxy hoặc các thành phần khác. **Không giả định** network giữa tất cả thành phần đi trực tiếp; redirect, CDN, proxy và private endpoints có thể thay đổi đường mạng.

### 3.1. Control plane và data plane

- **Control plane của registry:** authentication, token issuance, policies, repository metadata, tags, ACL, retention, audit, administrative API.
- **Data plane:** blobs, manifest/index bytes, layer download/upload, object storage/CDN.
- **Control plane triển khai:** Kubernetes API, admission policy, CI/GitOps và approvals.
- **Data plane runtime:** node pulls layers, unpack vào snapshotter/content store và chạy container.

Một quyền “có thể đọc catalog” không nhất thiết tương đương “được pull mọi repository”; tùy thiết kế registry/auth API. Phân quyền cần áp đúng operation và resource, không chỉ kiểm có kết nối HTTPS.

## 4. Thành phần OCI image: cái gì thật sự được push?

Một OCI/Docker-compatible image thường gồm **manifest**, **config blob** và **filesystem layer blobs**. Image đa kiến trúc có thể thêm **image index/manifest list** trỏ tới từng platform image.

| Thành phần | Chứa gì? | Ý nghĩa an ninh |
|---|---|---|
| **Layer blob** | Filesystem changes, thường được nén | Có thể chứa application files, binaries, secret vô tình bị nhúng |
| **Image config** | Entrypoint, CMD, ENV, user, history và rootfs descriptors | Cần xem thông tin và permissions; image config có thể lộ metadata/secret |
| **Image manifest** | Descriptor tới config và layers của một image | Digest của manifest xác định JSON manifest bytes |
| **Image index** | Danh sách manifests theo platform/variant và descriptors | Phải xét multi-platform/subject cho signing và scanning |
| **Tag** | Tên tham chiếu trong repository tới manifest/index | Có thể bị di chuyển theo policy; không là content identity |
| **Digest** | Hash nội dung của blob/manifest/index | Kiểm tính toàn vẹn bytes; không tự chứng minh nhà xuất bản |

### 4.1. Ví dụ cấu trúc mô phỏng

```text
registry.example.invalid/platform/orders:release-2026-12
             └── tag resolves → index@sha256:<index-digest>
                                  ├── linux/amd64 → manifest@sha256:<amd64-digest>
                                  │                ├── config@sha256:<config>
                                  │                └── layers@sha256:<blob-...>
                                  └── linux/arm64 → manifest@sha256:<arm64-digest>
                                                   ├── config@sha256:<config>
                                                   └── layers@sha256:<blob-...>
```

Toàn bộ `<...>` chỉ là placeholder. Một build single-platform có thể tham chiếu trực tiếp manifest thay vì index.

### 4.2. Content-addressable không phải authorization

Nếu biết digest của layer không có nghĩa caller được phép tải layer đó. Registry phải kiểm repository scope và quyền truy cập theo API/implementation. Ngược lại, có quyền pull một repo không có nghĩa được đọc mọi private repository dùng chung object storage.

### 4.3. “Xóa file ở layer sau” vẫn có thể lộ secret

Một file credential được `COPY` hoặc tạo trong layer trước rồi `RUN rm` ở layer sau có thể vẫn nằm trong blob của layer cũ và được người có quyền pull image lấy. Không dùng Docker image để vận chuyển runtime secrets; nên cấp qua secret manager/CSI/Kubernetes theo policy và rotate nếu đã lộ.

## 5. Repository, namespace, tag và digest: bốn thứ dễ bị đánh đồng

Image reference điển hình:

```text
registry.example.invalid/team/orders:1.4.2
registry.example.invalid/team/orders@sha256:<verified-manifest-digest>
```

- **Registry hostname:** endpoint resolver/tổ chức phân phối.
- **Repository name:** `team/orders`; có thể dùng path để nhóm tài nguyên.
- **Tag:** `1.4.2`, `latest`, `stable` hoặc tên được tổ chức đặt.
- **Digest:** identity nội dung đã hash của manifest/index.

### 5.1. Namespace có tự tạo ranh giới phân quyền không?

Không thể giả định path `teamA/foo` và `teamB/bar` tự được cô lập chỉ vì tên khác nhau. Registry IAM/ACL phải thực sự enforce ai được `pull`, `push`, delete, retag, modify policy hay quản trị credentials.

### 5.2. Tag immutability

Một số registry hỗ trợ quy tắc không cho ghi đè tag trong repository/channel được chọn. Đó là **policy do platform phải bật và kiểm tra**, không thuộc tính phổ quát của mọi tag. Một tag đã khóa vẫn cần provenance của bytes mà tag trỏ tới và quyền kiểm soát ai tạo tag đầu tiên.

### 5.3. Digest pinning

`image@sha256:...` tránh tình trạng tag được chuyển sang nội dung khác giữa review và deploy. Tuy vậy, một image digest không xác nhận **ai đã build** hoặc **source commit nào được dùng**; cần signature/provenance và trusted publisher.

### 5.4. Multi-arch

Một tag có thể trỏ tới OCI index chứa nhiều platform images. Một Linux/AMD64 node và ARM64 node có thể tải **child manifests khác nhau**, cùng một top-level index digest.

Policy scanning/signing phải biết đang kiểm top-level index, từng child manifest hay cả hai. Một exception bảo mật cho package trên amd64 không tự áp cho arm64.

## 6. Một luồng push thực tế gồm các bước gì?

Từ góc nhìn logic, push không phải thao tác “upload một file tar đơn lẻ”:

1. CI/build client có image/config/layer descriptors cần phát hành.
2. Client kết nối registry endpoint qua TLS và khám phá `/v2/`.
3. Registry yêu cầu authentication/authorization nếu repository không công khai.
4. Client lấy hoặc trình bày credential/token có quyền phù hợp.
5. Client kiểm tra blobs đã tồn tại hay chưa; upload các blobs còn thiếu theo API.
6. Registry nhận/hoàn tất upload và xác minh digest theo giao thức/implementation.
7. Client push manifest/index tham chiếu đến các blobs hợp lệ.
8. Client có thể tạo/cập nhật tag theo ACL và policy.
9. Registry lưu metadata và blob data trong backend/storage có quyền riêng.
10. Publisher ghi lại digest, kèm scan/SBOM/signing evidence và release decision.

```mermaid
sequenceDiagram
    participant CI as CI Publisher
    participant Reg as Registry API
    participant Token as Auth/Token Service
    participant Store as Blob Storage
    CI->>Reg: GET /v2/ (TLS)
    Reg-->>CI: 401 WWW-Authenticate Bearer challenge
    CI->>Token: Get token for repository:team/orders:push,pull
    Token-->>CI: Short-lived scoped token
    CI->>Reg: HEAD blob (authorized)
    Reg-->>CI: Missing/existing blob
    CI->>Reg: POST/PATCH/PUT upload blob as required
    Reg->>Store: Store/deduplicate blob under policy
    CI->>Reg: PUT image manifest/index and update tag
    Reg-->>CI: Manifest digest / response
    Note over CI,Reg: Scan/approval/signature gates nằm trong pipeline/policy, không tự do HTTP push bảo đảm
```

### 6.1. Vì sao push thường cần cả `pull` và `push`?

Một số clients/workflows kiểm tra blob tồn tại (`HEAD`), import cache hoặc mount blobs nên có thể cần quyền đọc bên cạnh quyền ghi. Nhưng **không cấp wildcard admin** chỉ để tránh lỗi permission: xem scope thực tế mà registry/client yêu cầu.

### 6.2. Cross-repository blob mount

OCI Distribution/Docker Registry HTTP API có thể hỗ trợ mount blob đã tồn tại từ repository khác để giảm upload. Đây là một tình huống ACL phải được enforce đúng: caller không được dùng mount như đường vượt quyền đọc private blob. **Không giả định** mọi registry hỗ trợ mount hoặc có cùng mô hình permissions; cần test theo sản phẩm.

### 6.3. Registry không kiểm Dockerfile giúp bạn

Registry chấp nhận một image manifest hợp lệ theo giao thức không đồng nghĩa nó tự review Dockerfile, code dependencies, secrets trong layers hoặc lỗ hổng. Việc **cho phép publish** cần scan/approval và publisher trust bên ngoài transport protocol, hoặc policy riêng tích hợp với registry.

## 7. Một luồng pull thực tế gồm các bước gì?

Một máy/node nhận image reference cần:

1. Xác định registry và repository theo image reference, proxy/mirror config.
2. Xác thực registry endpoint, nhận challenge và token phù hợp.
3. Resolve tag sang manifest/index, hoặc yêu cầu đúng digest.
4. Chọn platform-specific manifest khi index có nhiều platforms.
5. Lấy config và layers theo digests, tận dụng content cache nếu phù hợp.
6. Xác minh integrity của content dựa trên descriptors/digests theo implementation.
7. Unpack thành snapshot/root filesystem, dùng config phù hợp để khởi chạy process.
8. Nếu có policy bổ sung, kiểm signature/attestation/SBOM/trust trước khi workload được phép chạy ở điểm enforce tương ứng.

```mermaid
sequenceDiagram
    participant Node as Kubelet/CRI
    participant Reg as Registry API
    participant Token as Auth Service
    participant CDN as Storage/CDN optional
    Node->>Reg: GET /v2/<repo>/manifests/<tag-or-digest>
    Reg-->>Node: Auth challenge if required
    Node->>Token: Request scoped pull token
    Token-->>Node: Token subject to auth policy
    Node->>Reg: GET manifest/index with pull token
    Reg-->>Node: Descriptors + digests
    Node->>Reg: GET layer blobs (if not cached)
    Reg-->>Node: Blob content or redirect to controlled storage
    Node->>CDN: Follow verified/authorized redirect if supplied
    CDN-->>Node: Blob bytes
    Node->>Node: Check digests, unpack and start via CRI
```

### 7.1. Pull là hành động của ai trên Kubernetes?

Kubelet trên node làm việc với CRI/container runtime để bảo đảm image có sẵn. **Pod application không nhất thiết nhận image pull token**; kubelet/runtime có thể dùng credential từ `imagePullSecrets`, node-level credential providers hoặc cơ chế cloud-specific được cấu hình.

Điều này khác với việc app container sử dụng secret để gọi API business. Không trộn image pull identity với runtime application identity.

### 7.2. Cache có ý nghĩa gì?

Blob đã có trong node content store có thể không phải tải lại. Cache giúp hiệu năng nhưng tạo điểm cần kiểm: tag resolution, pull policy, local bytes, credential/token validity và tính đồng nhất giữa các nodes.

Một Pod đang chạy image cũ có thể tiếp tục chạy sau khi tag trên registry đổi; **registry push mới không tự rolling restart mọi Pod**.

## 8. Registry HTTP API và thử phân biệt 401 với lỗi bảo mật

Docker Registry HTTP API V2/OCI Distribution thường dùng endpoint `/v2/` để nhận diện giao thức. Với registry có authentication, một request chưa có credential có thể nhận:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="https://auth.example.invalid/token",service="registry.example.invalid",scope="repository:team/orders:pull"
```

Đây là **ví dụ HTTP header minh họa**, không phải một endpoint đang hoạt động. Với các request khác nhau, scope có thể khác và không phải challenge nào cũng có đúng tất cả trường. Một public registry có thể cho phép request nhất định mà không cần auth.

### 8.1. Ý nghĩa của challenge

- **Realm:** địa chỉ token service mà client sẽ liên hệ theo cơ chế auth.
- **Service:** định danh service mà token dành cho nó.
- **Scope:** hành động trên repository, như `repository:team/orders:pull`.
- **Bearer token:** client trình token có scope và thời hạn mà registry chấp nhận.

Token service kiểm tra danh tính/ngữ cảnh và cấp token theo policy; registry kiểm token và authorization phù hợp với request.

### 8.2. TLS cần được bảo vệ ở cả hai đường

Ngay cả khi registry API được bảo vệ bằng HTTPS, client có thể liên hệ **token service** và có thể nhận **redirect đến blob storage/CDN**. Mọi endpoint trong luồng phải dùng xác thực TLS/CA phù hợp và được allowlist theo kiến trúc; không tắt certificate verification vì lỗi proxy.

### 8.3. Những mã HTTP nên hiểu

| Kết quả | Có thể có ý nghĩa gì? | Không nên suy |
|---|---|---|
| `401 Unauthorized` | Chưa auth, token sai/hết hạn hoặc challenge hợp lệ | Registry chắc chắn đang lỗi |
| `403 Forbidden` | Đã nhận diện nhưng hành động bị policy từ chối, tùy implementation | Chỉ cần thêm admin token |
| `404 Not Found` | Repo/tag/blob không tồn tại **hoặc** server che tài nguyên không có quyền | Bằng chứng không có artifact |
| `429 Too Many Requests` | Rate limiting/quota | Hệ thống bị xâm nhập |
| `5xx` | Lỗi registry/backend/proxy | Nên bypass TLS, dùng public registry khác ngay |

Các mã là **chỉ báo điều tra**, không đủ để xác định chính xác nguyên nhân nếu thiếu logs của token service, registry và client.

### 8.4. Ví dụ kiểm tra endpoint không cần secret

```bash
# Chỉ ví dụ; example.invalid không có dịch vụ thực.
# Một registry private có thể trả 401 + WWW-Authenticate: đó là bình thường.
curl --head --fail-with-body https://registry.example.invalid/v2/
```

`curl --fail-with-body` có thể trả exit code khác 0 với HTTP 401 và không phải mọi bản curl cũ đều hỗ trợ cờ này. Khi chỉ muốn xem headers, dùng cách kiểm tra phù hợp phiên bản công cụ và policies của tổ chức; không đặt token thật trong URL hoặc command logs.

## 9. Authentication khác authorization: ai đang làm gì?

**Authentication (AuthN):** chủ thể là ai hoặc có credential được issuer tin hay không?

**Authorization (AuthZ):** chủ thể đó được thực hiện thao tác nào với repository, tag, metadata, artifact hoặc administrative resource?

### 9.1. Ví dụ ma trận IAM

| Chủ thể | Pull | Push | Retag/promote | Delete | Admin |
|---|---:|---:|---:|---:|---:|
| Untrusted PR job | Repo public/mirror cho phép | Không | Không | Không | Không |
| Protected CI builder | Dependencies cần cho build | Staging/quarantine repo cụ thể | Không tự promote production | Không | Không |
| Publisher job | Đọc source artifacts cần | Release repo theo dự án | Có, theo approval và policy | Không theo mặc định | Không |
| Kubernetes runtime node | Chỉ pull image đã duyệt | Không | Không | Không | Không |
| Scanner | Pull artifacts cần scan | Không | Không | Không | Không |
| Retention/GC service | Theo tác vụ | Theo tác vụ | Có thể không | Có theo policy | Hạn quyền riêng |
| Registry admin | Theo quyền vận hành | Theo quyền vận hành | Theo change policy | Có giới hạn/2-person khi cần | Chỉ admin chuyên trách |

Đây là một **mẫu thiết kế**, không phải quyền mặc định của bất kỳ registry nào. Tùy sản phẩm, `push` có thể đi kèm quyền sửa tag, nên không thể triển khai bảng nếu sản phẩm không hỗ trợ mức phân quyền mong muốn; khi đó phải tách repositories/channels và gates ở pipeline.

### 9.2. Một account có quyền push rộng gây chuyện gì?

Nếu bất kỳ CI job nào cũng được push vào `production/orders`, job chưa review hoặc dependency độc hại có thể xuất image dưới tag release. Ngay cả khi ứng dụng dùng non-root, vấn đề đã xảy ra **trước runtime**: artifact được phép chạy không đúng nguồn.

### 9.3. Admin không phải deploy credential

Registry admin cần cho cấu hình IAM/replication/storage/policies, không nên xuất hiện trong Kubernetes `imagePullSecrets` hoặc CI build job. Tách break-glass, dùng phê duyệt và audit; thiết lập role cụ thể cho publisher và puller.

### 9.4. Repository path có thể bị nhầm tên

Các repository như `team/payments`, `teams/payments`, `team/payments-test` có thể gây nhầm. Admission policy nên dùng danh tính đầy đủ và digest, không chỉ suffix image name. Registry ACL và naming convention cũng giúp giảm typosquatting/namespace confusion.

## 10. Human credential, robot token và workload identity

Các nguồn xác thực thường gặp:

- Developer SSO/OIDC với quyền login cá nhân và auditing.
- **Robot/service account** dành cho CI hoặc mirroring, giới hạn repository và thời gian.
- Short-lived tokens được cấp sau OIDC federation cho protected publisher.
- Kubernetes `imagePullSecrets` hoặc node credential provider.
- Cloud managed registry IAM integration.
- Automation identity cho scanning, signing, replication và deletion.

### 10.1. Ưu tiên credential ngắn hạn

Nếu CI có thể trao đổi OIDC identity lấy short-lived registry credential với audience/subject/branch policy đúng, việc này giảm việc lưu password lâu dài. Nhưng **không tự bảo vệ** nếu mọi untrusted jobs được phép nhận cùng publisher role.

### 10.2. Tách push và pull

- **Push identity** có thể sửa distribution state, do đó rất nhạy cảm.
- **Pull identity** chủ yếu cho phép đọc artifacts; vẫn có rủi ro lộ source, private binaries hoặc embedded secrets.
- **Signer identity** xác nhận nguồn/phê duyệt theo signature policy; không phải đồng nghĩa publisher credential.
- **Promoter identity** có thể tạo tham chiếu release được production tin; nên tách builder khi threat model yêu cầu.

### 10.3. Scope nhỏ theo môi trường

Không dùng cùng một robot token có quyền `production/*` ở cả dev, staging, fork PR và production. Chia theo project/namespace, môi trường và hành động. Nếu provider không hỗ trợ fine-grained permissions, cân nhắc repository/tenant separation hoặc token broker.

## 11. TLS, CA, reverse proxy và ranh giới mạng

Mọi kết nối quan trọng nên được bảo vệ bằng TLS theo policy:

- Client → registry API.
- Client → token service.
- Registry → object storage/backend (nếu networked).
- Client → blob redirect/CDN hoặc cache.
- Registry replication → registry đích.
- CI signing/attestation → registry/evidence service.

### 11.1. HTTPS là điều kiện cần, chưa đủ

TLS xác minh server identity và bảo vệ kết nối. Nó **không** tự xác minh rằng manifest được build từ source đã review, package không có CVE hoặc maintainer account không bị chiếm.

### 11.2. Registry mirror có thể đổi trust endpoint

Một node nghĩ đang pull `registry.vendor.invalid/platform/base@sha256:...` nhưng registry config có thể chuyển requests qua mirror nội bộ. Cần biết:

- Mirror đang proxy từ nguồn upstream nào?
- TLS/CA cho mirror và upstream được xác minh ra sao?
- Chỉ mirror những repos nào?
- Cache có giữ immutable blobs đúng digest?
- Mirror có cho phép ghi/override nội dung hoặc tag mapping ngoài policy không?
- Gắn audit được request với node/job không?

### 11.3. Không tắt TLS để sửa lỗi build

Các cấu hình “insecure registries”, bỏ verify certificate hay chuyển sang plain HTTP có thể chấp nhận được trong môi trường lab cô lập theo chính sách đặc biệt, **không phải mẫu production**. Khi lỗi CA, cần kiểm trust store của đúng process: Docker client/daemon, containerd, buildkitd, registry mirror hoặc webhook.

### 11.4. Kiểm soát egress đến endpoint thật

Registry image pull có thể truy cập token realm, redirects tới storage/CDN và DNS. Allowlist chỉ hostname `registry.example.invalid` có thể làm pull lỗi nếu kiến trúc dùng endpoints khác. Mở rộng đúng endpoint đã được duyệt, không bật toàn Internet cho node chỉ vì gặp HTTP timeout.

## 12. Object storage, CDN, redirects và quyền truy cập blob

Nhiều registry không lưu mọi layer trực tiếp trong ứng dụng registry API mà dùng object storage/CDN. Registry có thể trả redirect với URL đã được ký/giới hạn thời gian tới blob.

### 12.1. Ranh giới phải giữ

- Registry kiểm AuthN/AuthZ và chỉ cấp đường download blob khi caller có quyền.
- Storage bucket không nên public toàn bộ chỉ vì registry có yêu cầu pull.
- URL ký tạm không nên có quyền quá rộng hoặc thời hạn quá dài.
- Query parameters chứa token/signature phải được bảo vệ trong logs, tracing, referer và support tickets.
- Đường redirect phải có TLS và host allowlist theo chính sách.
- Blob integrity được kiểm qua digest; nếu CDN trả bytes sai thì client đúng chuẩn phải phát hiện mismatch.

### 12.2. Tối ưu lưu trữ không có nghĩa share quyền đọc

Dedupe blob theo digest giúp tiết kiệm dung lượng giữa repositories; **authorization phải theo repository/resource scope**. Không để cross-repository mounting, blob existence probes hoặc URL reuse thành cách đọc package private không được phép.

### 12.3. Delete, garbage collection và retention

Xóa tag thường không đồng nghĩa layer data biến mất ngay. Một blob có thể được nhiều manifests/tags tham chiếu và GC/retention có semantics riêng theo registry vendor. Quy trình incident response phải hiểu:

- Xóa tag có thu hồi quyền tải theo digest không?
- Các manifests vẫn còn được tham chiếu ở đâu?
- Registry cache, replication và node content store còn copies không?
- Có legal hold/retention không?
- GC có chạy định kỳ hoặc cần thao tác có quyền?

Không tuyên bố secret/image bị lộ đã “xóa khỏi mọi nơi” chỉ vì thao tác delete tag thành công.

## 13. Chính sách tag và phiên bản phát hành

### 13.1. Nhóm tag nên được phân loại

| Loại | Ví dụ | Chính sách đề xuất |
|---|---|---|
| Dev/testing | `dev-<commit>` | TTL ngắn, quyền ghi giới hạn, không production deploy |
| Immutable build ref | `build-20261214-001` | Không ghi đè, trace về source commit/CI |
| Release version | `v2.4.1` | Signed/promotion, tag immutability nếu có |
| Moving channel | `stable`, `production` | Chỉ promoter được phép đổi, audit/approval |
| Floating default | `latest` | Không dùng làm sole identity cho prod |

Tag names là **convention**, không tự enforce. Áp ACL, registry retention và policy kiểm điều kiện đổi tag.

### 13.2. Tag replay/race

Nếu scan/sign tag `stable` tại T1 nhưng publisher khác cập nhật tag trước T2 deploy, admission/deploy có thể lấy image khác. Chặn bằng cách:

1. Resolve và lưu **digest** trước scan/sign.
2. Bind scan, SBOM, provenance, signature vào digest.
3. Promote và deploy theo digest.
4. Dùng tag chỉ như nhãn nhân sự đọc, không làm điều kiện duy nhất.
5. Kiểm runtime image identity và platform sau rollout.

### 13.3. Không đánh đồng digest pinning với patch automation

Pin digest tránh drift không kiểm soát, nhưng application vẫn cần quy trình **tạo digest mới khi có bản vá/CVE**, test, sign và promote. Digest cũ không tự cập nhật khi upstream release fixed image.

## 14. Registry là nơi lưu artifact, không tự là hệ thống tin cậy của publisher

Trong threat model bảo mật chuỗi cung ứng, cần hai câu hỏi khác nhau:

1. **Có quyền lấy/push artifact này không?** → Registry AuthN/AuthZ.
2. **Artifact này có đúng nguồn, đúng quá trình build và đủ điều kiện chạy không?** → Digest, signature, provenance, SBOM/scan và deployment policy.

Một private registry vẫn có thể chứa image bị compromise nếu publisher token bị lộ. Một public registry có thể chứa image được ký hợp lệ bởi nhà phát hành tin cậy. **Không suy mức tin cậy content chỉ từ registry “private” hay “public”.**

### 14.1. Trust policy cần ràng buộc gì?

- Registry/repository thuộc allowlist.
- Artifact digest hoặc định danh chính xác.
- Signer identity/key/certificate và trust root.
- CI workflow/source repo/branch/tag đã được bảo vệ.
- Build provenance và reproducibility evidence theo policy.
- SBOM/scan coverage/timestamp và policy về vulnerabilities.
- Approval/promotion record của release channel.
- Runtime properties hoặc Kubernetes admission requirements.

### 14.2. Chữ ký không thay vulnerability scan

Signature có thể chứng minh một publisher identity đã ký artifact theo trust policy, không chứng minh code không có lỗ hổng. Ngược lại, scan sạch không chứng minh publisher đáng tin hoặc không có backdoor chưa biết.

## 15. Chữ ký OCI artifact, provenance, SBOM và trust root

Các hệ sinh thái ký image có thể dùng công cụ như Sigstore/Cosign, Notation/Notary Project hoặc giải pháp vendor. OCI artifacts/referrers có thể dùng để gắn signatures, SBOM và attestations tới một **subject digest**; mức hỗ trợ API OCI referrers và fallback khác nhau theo registry/tool version.

### 15.1. Những thứ cần biết trước khi cho phép artifact chạy

| Evidence | Câu hỏi |
|---|---|
| **Digest** | Bytes được lấy có đúng artifact đã thẩm định? |
| **Signature** | Key/identity nào ký subject? Chữ ký hợp lệ? |
| **Signing identity policy** | Identity đó có được phép ký cho repository/workload này? |
| **Provenance attestation** | Source, builder, workflow và materials có đúng expected? |
| **SBOM** | Artifact chứa components nào theo coverage/tool hiện có? |
| **Vulnerability report/VEX** | Findings có ảnh hưởng thật không, được xử lý/ngoại lệ thế nào? |
| **Promotion approval** | Ai phê duyệt đưa digest này vào production? |
| **Deployment record** | Pod/node thực chạy digest hoặc platform child nào? |

### 15.2. Thứ tự logic khi phát hành

1. Build trong môi trường đủ tin cậy, từ source commit được bảo vệ.
2. Chốt image digest.
3. Scan artifact và tạo SBOM cho đúng digest/platform.
4. Áp policy/exception và functional tests.
5. Chỉ protected publisher/signer identity mới gắn signature/attestation theo trust rule.
6. Promote digest sang release repository/channel phù hợp.
7. Admission/GitOps verify digest, identity và policy.
8. Runtime audit xác minh digest thực đang chạy.

### 15.3. Sai lầm ký theo tag mutable

Nếu một lệnh sign ký `repo:stable`, công cụ có thể resolve tag sang digest tại thời điểm ký; người vận hành cần đảm bảo policy kiểm **chính digest đã ký**. Không tuyên bố một signature cho digest A cũng xác thực digest B chỉ vì cùng tag tại thời điểm khác.

### 15.4. Keyless và key-based signatures

- **Key-based:** quản lý private key, rotation, key custody, quyền signer và trust root.
- **Keyless/OIDC-based:** kiểm identity issuer, subject, workflow/branch, certificate trust và bằng chứng transparency nếu policy yêu cầu.

Cả hai có thể thất bại nếu trust policy cho phép **quá nhiều identities** ký production. Cần phân biệt “valid signature cryptographically” và “allowed signer for this service”.

## 16. Promotion giữa repositories và environments

Một thiết kế điển hình tách:

```text
quarantine / build-output → staging-approved → production-release
```

Không nhất thiết phải copy bytes nhiều lần nếu hệ registry dùng content-addressable storage, nhưng quyết định **quyền publish/tag/approve** phải tách được.

### 16.1. Vì sao cần promotion gate?

- Untrusted PR không được trực tiếp ghi production namespace.
- Scanner và reviewer có thời gian kiểm chứng digest.
- Signer có nguồn identity đã bảo vệ.
- Production deployment chỉ lấy từ release repo.
- Có audit release ID → digest → source commit → approver.

### 16.2. Promotion không mặc nhiên làm image sạch

Copy digest từ staging sang production giữ nguyên bytes; nó **không** sửa vulnerabilities trong image. Promotion là một quyết định cho phép phân phối artifact đã qua kiểm soát. Nếu scan evidence hết hạn hoặc có KEV mới, policy có thể yêu cầu re-evaluate.

### 16.3. Mirror và replication có thể thay đổi hình thức lưu trữ

Một số quy trình replication giữ manifest bytes/digest, một số transformation hoặc re-serialization tạo digest khác. Không tự giả định digest bất biến khi copy giữa công cụ/registry; phải ghi **source và destination digests** và kiểm mối quan hệ/trust mới khi có thay đổi bytes.

## 17. Từ registry tới Kubernetes: ai quyết định pull và chạy?

Kubernetes Deployment/PodSpec chứa image reference. Khi Pod được scheduler gán node:

1. Kubernetes API/admission xử lý tài nguyên theo policy đã cài.
2. Kubelet trên node xét PodSpec và `imagePullPolicy`.
3. Kubelet/CRI runtime dùng image reference và credential/config để resolve/pull.
4. Runtime xác nhận manifest/layers và unpack, áp runtime config.
5. Container chạy với ServiceAccount, namespace, UID/capabilities, mounts, seccomp và network policy phù hợp.
6. Controller quan sát health/rollout; image và policy có thể được đánh giá lại bằng hệ giám sát riêng.

```mermaid
flowchart TD
    Git["Deployment manifest"]
    API["Kubernetes API"]
    Admission{"Admission/policy"}
    Deny["Deny: thiếu trust/evidence"]
    Schedule["Schedule Pod to node"]
    Kubelet["Kubelet + CRI runtime"]
    Cred["imagePullSecret / node credential"]
    Registry["Approved OCI registry"]
    Cache["Node image cache"]
    Start["Container running"]
    Verify["Runtime digest inventory & reconciliation"]
    Git --> API --> Admission
    Admission -->|"Deny"| Deny
    Admission -->|"Allow"| Schedule --> Kubelet
    Cred --> Kubelet
    Kubelet --> Registry
    Registry --> Cache --> Kubelet --> Start --> Verify
```

### 17.1. Không có admission signature policy mặc định

Kubernetes cốt lõi không tự động verify Cosign/Notation signatures, provenance hoặc CVE thresholds cho mọi Pod. Tổ chức cần admission controller, policy engine hoặc deployment gate có tích hợp evidence/registry và cấu hình đúng.

### 17.2. Image pull có thể xảy ra sau admission

Một mutating/validating admission webhook có thể thẩm định reference tại thời điểm request, nhưng node pull **sau đó**. Nếu policy chỉ duyệt một tag mutable mà không khóa digest, có nguy cơ **time-of-check vs time-of-use**. Admission nên xét/ghi immutable digest khi có thể và enforcement cần phù hợp với threat model.

### 17.3. Existing Pods không tự bị đánh giá lại

Admission thường chạy lúc tạo/cập nhật tài nguyên phù hợp, không tự quét mọi Pod đang chạy khi registry tag đổi hoặc CVE mới xuất hiện. Cần **runtime reconciliation** và playbook để xác định digests cũ, orphan artifacts, exemptions hết hạn và live workloads.

## 18. `imagePullSecrets`, ServiceAccount và danh tính ứng dụng

### 18.1. `imagePullSecrets` có vai trò gì?

Kubernetes có thể sử dụng một Secret loại `kubernetes.io/dockerconfigjson` hoặc kiểu supported khác để cung cấp thông tin xác thực registry khi pull. Đây là credential phục vụ node/container runtime pull image, **không phải mặc định là token mà ứng dụng container dùng để truy cập registry**.

### 18.2. Namespace và quyền

`imagePullSecrets` trong Pod tham chiếu Secret thuộc **cùng namespace** theo Kubernetes semantics. Rủi ro phân quyền:

- Một actor có quyền tạo Pod trong namespace có thể có khả năng tham chiếu secret dùng pull, tùy các control bổ sung.
- Credential pull quá rộng có thể mở quyền xem private images của nhiều nhóm.
- Nếu dùng token registry admin làm pull secret, việc lộ quyền vận hành làm tăng đáng kể phạm vi ảnh hưởng.
- Secret phải được bảo vệ bằng RBAC, encryption at rest theo cấu hình, audit và kiểm soát Pod creation.

### 18.3. Kubernetes ServiceAccount ≠ registry account

Pod ServiceAccount là danh tính dùng cho Kubernetes API và tích hợp workload identity; registry credential có thể được cấu hình qua ServiceAccount imagePullSecrets hoặc node provider, **nhưng không đồng nhất về quyền**. Kẻ tấn công có ServiceAccount token không tự có push permission trừ khi có mapping IAM/registry policy dẫn tới quyền đó.

### 18.4. Ví dụ Pod fragment

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: registry-pull-demo
  namespace: training
spec:
  serviceAccountName: app-reader
  imagePullSecrets:
    - name: read-only-registry-credential
  containers:
    - name: app
      image: registry.example.invalid/team/orders@sha256:<approved-manifest-or-index-digest>
      securityContext:
        allowPrivilegeEscalation: false
        runAsNonRoot: true
```

Đây là **YAML minh họa**, không apply nguyên xi. Namespace, ServiceAccount, Secret, image digest và khả năng image chạy non-root cần tồn tại/được test. Manifest không chứng minh image đã ký, không xác định UID thực tế hay đủ cho tất cả Pod Security Standards; phải có policy và tests thích hợp.

## 19. `imagePullPolicy` và image cache: nghĩa chính xác

Kubernetes hỗ trợ các giá trị:

- `Always`: kubelet yêu cầu giải quyết image reference khi start container; có thể sử dụng layers đã cache nếu content khớp.
- `IfNotPresent`: dùng image local khi có, nếu không thì pull.
- `Never`: chỉ chạy khi image đã có local; nếu không thì thất bại.

Kubernetes có cơ chế defaulting theo image reference/tag khi giá trị không được đặt; giá trị default có thể được xác lập khi Pod template được tạo. **Không giả định đổi tag sau đó tự đổi `imagePullPolicy` hoặc sửa Pod đang chạy.**

### 19.1. `Always` không tự bảo đảm scan/signature verification

Nó không phải cơ chế xác thực publisher. Khi tag mutable, `Always` có thể resolve tới digest khác ở lần start mới; vì vậy cần digest pinning và policy trust, không chỉ `imagePullPolicy: Always`.

### 19.2. `IfNotPresent` có thể giữ stale content

Nếu image có sẵn trên node và tag giống nhau, runtime có thể dùng local content. Điều này hữu ích khi outage registry nhưng không phù hợp làm bảo đảm deploy latest patch theo tag. Deploy bằng **immutable digest mới** và xác minh node images.

### 19.3. `Never` không có nghĩa image an toàn

Nó có nghĩa không pull qua registry ở lần đó. Image local có thể không được ký hoặc không đúng policy nếu node cache bị nhiễm; cần quản lý node image store, admission/runtime verification và deployment inventory.

## 20. Push không phải publish: nguy cơ artifact chưa kiểm tra vào production

Một builder thường có khả năng tạo image và lưu output. Một publisher/promoter được bảo vệ mới nên có quyền đưa image vào nguồn production tin.

```mermaid
flowchart LR
    Repo["Protected source commit"]
    Build["Unprivileged builder"]
    Quarantine["Quarantine registry"]
    Gate{"Tests + scan + SBOM + provenance"}
    Review["Approval/policy"]
    Promote["Release publisher"]
    Release["Immutable release digest"]
    Node["Kubernetes node"]
    Repo --> Build --> Quarantine --> Gate
    Gate -->|"PASS"| Review --> Promote --> Release --> Node
    Gate -->|"FAIL"| Fix["Fix/contain; no release"]
```

### 20.1. Vì sao không cấp push vào production cho mọi CI?

Install scripts hoặc malicious PR code chạy ở build time có thể được thực thi trong job. Nếu job có production write token, ranh giới giữa **mã chưa được review** và **artifact production** đã bị xóa.

### 20.2. Tránh TOCTOU khi scan và push

Đặt tên tag `candidate` rồi scan, sau đó push một image khác vào cùng tag trước promotion làm mất ý nghĩa kiểm tra. Cần ghi digest, khóa/artifact promotion theo bytes, không chỉ theo text tag.

### 20.3. Build cache và remote cache là input khác

BuildKit remote cache import/export từ registry có thể làm output build chịu ảnh hưởng dữ liệu từ cache. Tách cache theo trust tier, hạn quyền ghi, xác thực cache source và không import untrusted cache vào protected release mà không kiểm chính sách. Cache registry không tự là content đã được phê duyệt cho runtime.

## 21. Threat model: các đường vượt ranh giới tin cậy phổ biến

| Tấn công hoặc lỗi | Ranh giới bị ảnh hưởng | Phòng vệ chính |
|---|---|---|
| Push token lộ trong CI | Job ↔ release repository | Short-lived scopes, tách roles, audit, revoke |
| Tag `stable` bị ghi đè | Publisher ↔ deployment identity | Immutable digest, protected tags/promoter |
| Fake registry/endpoint | Client ↔ registry network | TLS, CA trust, registry allowlist |
| Repo typosquatting | Image name ↔ publisher identity | Exact repository allowlist, signer policy |
| Token service bị cấu hình sai | Auth service ↔ registry | Audience/service/scope checks, token TTL |
| Public blob storage bucket | Registry auth ↔ object storage | Private bucket, signed short-lived URLs |
| Cache/mirror trỏ nhầm upstream | Internal cache ↔ source registry | Source pinning, digest, trust, audit |
| Image có secret trong layer | Artifact distribution ↔ secret boundary | BuildKit secrets, scanners, rotate credentials |
| Signed image không đúng signer | Signature math ↔ authorization | Allowed signer and source/workflow policy |
| Admission chỉ xét tag | Control plane ↔ node pull | Resolve/pin digest, verify subject identity |
| Multi-platform child chưa scan | OCI index ↔ platform manifests | Scan/verify coverage mọi platform |
| Node dùng old cached image | Registry state ↔ runtime state | Deployment digest checks, reconciliation |
| Broad registry admin credentials | User/job ↔ platform management | Admin role separation, MFA, break-glass |
| Artifact deletion gây outage | Retention ↔ availability | GC/retention review, immutable release records |
| Private package exposed by shared token | Namespace ACL ↔ organization | Per-repo pull scopes, secret lifecycle |

### 21.1. Yếu tố nào là một “trust boundary”?

Một ranh giới xuất hiện khi quyền, identity, issuer, network, data classification hoặc policy enforcement thay đổi. Ví dụ CI được phép tạo image **không mặc nhiên** được phép ký/approve production image; registry đã nhận manifest **không mặc nhiên** được phép chạy trong namespace production.

### 21.2. Không coi scanner là chứng thực nguồn

Scanner chỉ kiểm một tập findings/metadata theo coverage và database tại thời điểm đó. Nó không thể thay AuthN/AuthZ, publisher identity, attestations, registry integrity hoặc runtime admission.
## 22. Thiết kế kiến trúc registry tham chiếu cho DevSecOps

Một kiến trúc có thể chia rõ các kênh:

```text
Developer/source review
          |
          v
CI builder (không giữ release push token)
          |
          v
Build-output repository (write: builder, read: scanner)
          |
          v
Scanner + SBOM + provenance + policy
          |
          v
Publisher/promoter (protected identity + approval)
          |
          v
Production release repository (read: runtime node)
          |
          v
Kubernetes admission / GitOps + exact digest
          |
          v
Kubelet/CRI → verified image bytes → runtime policy
```

### 22.1. Các trust zones

| Zone | Được tin làm gì? | Điều không nên tin |
|---|---|---|
| Source control | Commit ID, review status sau kiểm policies | Bất kỳ nhánh/PR nào cũng được publish |
| Builder | Tạo image candidate | Tự quyết release, tự ký bằng key production |
| Artifact scanner | Sinh evidence theo coverage | Tự quyết business risk hoặc publisher identity |
| Registry | Lưu/serve OCI content theo digest và ACL | Chứng minh source chính danh hoặc scan sạch |
| Publisher | Gắn approval/signature và promote digest | Tự bypass independent checks |
| Admission | Thẩm định Pod và evidence theo policy | Tự cập nhật running Pods khi CVE mới |
| Node runtime | Kéo bytes/verify digest và chạy container | Đảm bảo package không vulnerable hoặc mọi path an toàn |
| Runtime monitoring | Quan sát actual digest/anomalies | Thay thế patch hoặc secret rotation |

### 22.2. Dùng nhiều registry hay một registry nhiều repositories?

Cả hai đều có thể hợp lý:

- **Một registry đa repo:** chi phí quản trị thấp, cần fine-grained ACL, protected repository policies và audit tốt.
- **Nhiều registry/tenant:** cô lập trust domains, thuận lợi compliance/region nhưng cần replication, secrets và quản trị nhiều nơi.
- **Managed registry:** thuận lợi IAM integration nhưng vẫn phải review tokens, region, retention, egress và service quotas.
- **Pull-through mirror:** giảm phụ thuộc upstream và tăng kiểm soát, nhưng cần quản trị source trust/cache/GC.

Không chọn “một registry nội bộ” rồi coi mọi artifact ở đó đều được phép chạy production.

### 22.3. Thiết kế kênh emergency

Trong incident, cần đường deploy digest đã được phê duyệt nhanh, không biến emergency thành bypass vĩnh viễn:

1. Chỉ identity được phân công emergency publisher có quyền timeboxed.
2. Ít nhất kiểm source/digest, kiểm CVE/mitigation theo mức sự cố.
3. Log người duyệt, lý do, phạm vi, expires.
4. Deploy theo digest và verify runtime.
5. Post-incident review, thu hồi quyền emergency và hoàn tất bằng chứng còn thiếu.

## 23. Push pipeline an toàn: từ source tới artifact được phép phát hành

### 23.1. Pipeline tối thiểu

1. **Source:** kiểm repo, protected branch/tag, code review, base image/dependencies.
2. **Build:** dùng builder/runner cô lập, quyền network/secret tối thiểu; pin image sources khi phù hợp.
3. **Output:** đưa candidate vào build-output/quarantine repo theo scoped credential.
4. **Inventory:** tạo SBOM và scan final digest/platform; ghi tool/database timestamp.
5. **Gate:** policy về CVE, license, misconfiguration và exception có expiry.
6. **Sign:** protected signer identity ký đúng digest, phát hành provenance/attestation phù hợp.
7. **Promote:** publisher được duyệt đưa artifact vào release channel, giữ bằng chứng source và destination digest.
8. **Deploy:** GitOps/CI tham chiếu digest, admission xác nhận signer và subject.
9. **Verify:** runtime inventory chứng minh nodes đang chạy digest/platform đã thẩm định.

### 23.2. Pseudocode của release gate

```yaml
# PSEUDOCODE: không phải cấu hình chạy trực tiếp của sản phẩm nào.
registry_release_policy:
  source:
    protected_branch_or_tag: true
    approved_repository: true
  builder:
    trusted_workflow_identity: true
    no_untrusted_pr_release_credentials: true
  artifact:
    require_exact_digest: true
    require_final_runtime_sbom: true
    scan_os_and_application_dependencies: true
    verify_all_required_platforms: true
    allow_only_approved_registries: true
  provenance:
    required: true
    allowed_builder_identities: ["protected-build-job"]
  signatures:
    required: true
    allowed_signer_identities: ["release-publisher"]
  risk:
    vulnerability_policy: enforce
    exceptions_require_approval_scope_expiry: true
  promotion:
    protected_role_only: true
    immutable_release_reference: true
  deployment:
    digest_only: true
    verify_running_image_identity: true
```

Các trường chỉ biểu đạt **yêu cầu kiểm soát**, không phải schema của Kubernetes, Sigstore, OPA hoặc một registry cụ thể. Triển khai phải dùng syntax/engine được hỗ trợ, có unit tests và fail mode đã phê duyệt.

### 23.3. Push vào staging chưa phải launch

Một candidate có thể cần được push trước scanning. Điều này hợp lý nếu quyền pull candidate bị giới hạn và production admission **không** cho phép repo đó. Điều quan trọng là tách **lưu artifact** và **phê duyệt artifact**.

### 23.4. Vulnerability database thay đổi sau release

Một image đã qua scan hôm qua có thể có CVE mới hôm nay. Registry không tự sửa bytes; cần rescanning/continuous assessment và khả năng xác định running digest để remediation. Không coi “signed once” là sự bảo đảm an toàn vĩnh viễn.

## 24. Pull pipeline an toàn: điều kiện cho một Pod chạy

### 24.1. Một policy thẩm định có thể kiểm

| Điều kiện | Chứng cứ / phép đối chiếu |
|---|---|
| Registry/repo allowlist | Host và repository reference |
| Immutable subject | Exact image digest/index digest |
| Publisher trust | Signature hợp lệ, signer identity đúng project |
| Build provenance | Workflow/commit/builder được phê duyệt |
| Risk gate | SBOM/CVE report cùng subject, exception chưa hết hạn |
| Runtime policy | Pod non-root, capabilities, readOnlyRootFilesystem, seccomp, mounts, network |
| Environment scope | Prod khác staging, namespace và service owner |
| Multiarch | Policy bao phủ child manifest được node chọn |
| Existing workloads | Controller/monitoring reconciling actual image identity |

### 24.2. Failure policy phải cân bằng availability

- Nếu signature verification hoặc evidence store không khả dụng, một số tổ chức chọn **fail closed** đối với new production releases; cần thiết kế HA/cache để không gây outage diện rộng.
- Nếu policy cho phép ngoại lệ cho dịch vụ khẩn cấp, phải có approver, expiry, audit và scope.
- Không biến lỗi thẩm định thành “allow all images” vĩnh viễn.
- Đừng tự động kill mọi Pod đang chạy khi registry outage hoặc key rotation; cần runbook theo mức rủi ro.

### 24.3. TOCTOU và image pull ở node

Nếu admission duyệt `repo:stable` nhưng kubelet resolve tag sau đó thành digest khác, có khoảng rủi ro. Một thiết kế tốt đóng băng subject digest sớm và ràng buộc decision với digest, kể cả trong canary/rollback.

### 24.4. Trust root bị compromise

Khi signer key hoặc OIDC identity policy bị lạm dụng, mọi artifact từng hợp lệ theo signer đó cần được xem lại. Chỉ thu hồi registry push token không đủ nếu attacker cũng có quyền tạo chữ ký hoặc can thiệp admission policy.

## 25. Image trust và runtime hardening là hai lớp bổ sung

Dù image đã ký và từ registry đúng, container vẫn có thể bị tấn công qua cấu hình runtime:

- Chạy root với capabilities không cần thiết.
- Mount hostPath hoặc Docker socket.
- Dùng privileged mode không có nhu cầu.
- ServiceAccount RBAC quá rộng.
- Network egress không giới hạn.
- Secrets được mount vào tất cả workloads.
- Không có seccomp/AppArmor/SELinux policy phù hợp.

**Ngược lại**, Pod Security Standards hoặc NetworkPolicy tốt không làm một image không rõ nguồn tự đáng tin. Trust chain cần kết hợp **artifact admission** với **runtime restrictions**.

### 25.1. Đặt điều kiện theo risk tier

Production internet-facing hoặc workload giữ dữ liệu nhạy cảm có thể cần signer policy chặt hơn, scan freshness ngắn hơn và runtime least privilege nghiêm hơn. Không dùng một ngoại lệ cho dev để vô hiệu hóa protection ở namespace prod.

### 25.2. Tách image pull credentials và app secrets

Credential pull thường được dùng bởi kubelet/runtime, còn app runtime secrets được cấp cho process khi chạy. Một token pull không nên có quyền gọi cloud admin APIs; một DB password không nên chứa trong image config/layers.

## 26. Credentials: cách login và nơi chúng bị lộ

### 26.1. Docker CLI login trong môi trường được phép

```bash
# MẪU: file /secure/runtime/registry-token phải được tạo bằng secret manager,
# được bảo vệ ACL và tự hủy theo lifecycle của CI runner.
docker login registry.example.invalid \
  --username "$ROBOT_USER" \
  --password-stdin < /secure/runtime/registry-token
```

Không chạy nguyên xi: host giả; `ROBOT_USER` và token file chỉ tồn tại theo cách quản lý credentials được duyệt. **Không** viết token value trực tiếp trong command, `docker login -p ...`, Git, issue hoặc CI logs.

Docker client credential store/config có thể lưu auth theo cấu hình. Ưu tiên credential helper/OS keychain hoặc secret store được tổ chức quản lý; không coi `~/.docker/config.json` là vô hại nếu chứa base64-encoded auth.

### 26.2. `docker logout` không tự revoke server credential

Logout thường xóa credential đã lưu ở phía client. Nếu token/robot account bị lộ, phải **revoke hoặc rotate tại issuer/registry** và xem sessions/tokens đã cấp theo semantics provider. Xóa file local không có nghĩa người đã đánh cắp token cũng mất quyền.

### 26.3. Quản lý robot token

- Scope pull hoặc push nhỏ theo repository.
- TTL ngắn; issuer rotate/revoke theo incident.
- Audit actor và originating job.
- Hạn khả năng tạo/xóa tags, modify ACL hoặc delete images.
- Không tái sử dụng qua dev/staging/production.
- Không cấp vào fork PR hoặc build scripts untrusted.
- Có owner và theo dõi token không còn sử dụng.

### 26.4. Key/signing identity cũng là secret

Signing keys, webhook credentials, replication tokens và storage backend keys cần được quản lý riêng. Credential của registry API không nhất thiết cho quyền truy cập object bucket, nhưng cấu hình sai IAM có thể tạo sự liên thông rủi ro.

## 27. Thực hành đọc metadata mà không pull image vào workload

Dưới đây là những lệnh **quan sát** có thể dùng trong lab/registry được phép, tùy công cụ đã cài và quyền hiện có.

### 27.1. Kiểm tag và platform manifests

```bash
# Registry và tag chỉ là placeholder.
docker buildx imagetools inspect \
  registry.example.invalid/team/orders:release-2026-12
```

Kết quả thực có thể cho thấy index/media type, child manifests và platform metadata. Lệnh không phải cơ chế verify signature; nó chỉ giúp xem references/digests theo quyền truy cập.

### 27.2. Phân biệt tag digest và runtime digest

```bash
# Docker CLI với quyền truy cập registry tương ứng:
docker manifest inspect \
  registry.example.invalid/team/orders:release-2026-12
```

Với multi-platform index, đầu ra có danh sách descriptors. Một node có thể chạy child manifest khác top-level index digest. Khi so với runtime `imageID`, cần normalise theo registry/runtime platform.

### 27.3. Tìm image trên Pod hiện hữu

```bash
# Read-only; chỉ namespace/label được cấp quyền.
kubectl -n training get pods -l app=orders -o wide

kubectl -n training get pods -l app=orders \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{.spec.containers[*].image}{"\t"}{.status.containerStatuses[*].imageID}{"\n"}{end}'
```

Một Pod có initContainers, sidecars hoặc ephemeral containers. Đoạn ví dụ chỉ in `containers` thông thường; audit thực tế phải liệt kê **mọi image được chạy**, và hiểu `imageID` có thể ở định dạng runtime-specific.

### 27.4. Đừng dùng `docker inspect image` để suy mọi manifest ở registry

Local Docker image store có thể chứa một platform cụ thể, trong khi registry tag tham chiếu index nhiều platforms. Chọn công cụ và đối tượng phù hợp khi cần báo cáo multi-platform.

## 28. SBOM, scan và attestations tại ranh giới registry

### 28.1. Gắn SBOM vào subject digest

SBOM nên mô tả artifact được phát hành theo khả năng tooling, bao gồm base/runtime packages, application libraries và components được copy/statically linked khi phát hiện được.

Một SBOM lưu theo source commit nhưng không có subject digest có thể gây nhầm khi CI rebuild với base image khác.

### 28.2. Scan final image, không chỉ Dockerfile

- Quét OS package metadata của final runtime image.
- Quét language packages, binaries và embedded dependencies theo tool coverage.
- Tách builder-stage vulnerabilities khỏi runtime image findings nhưng vẫn xem build supply-chain risk.
- Ghi scanner version/database timestamp.
- Xem vendor distro backport để tránh false positive.
- Phân biệt CVSS severity với exploit status, workload exposure và priority.
- Có VEX/risk exception đúng subject/expiry nếu áp dụng.

### 28.3. Attestations tự chúng không phải “đã duyệt”

Một người có quyền đẩy arbitrary JSON attestation không được tự tạo release approval. Policy phải kiểm issuer/signer identity, schema, subject digest, source/workflow và trust root. Nếu attestation không có chữ ký hoặc identity đáng tin, nó chỉ là dữ liệu chưa được chứng thực.

### 28.4. Phân biệt SBOM visibility với bí mật

SBOM/metadata có thể làm lộ private package names, artifact paths hoặc internal build topology. Không cần chứa secret value, nhưng vẫn nên có ACL/retention và tránh upload dữ liệu nội bộ lên public service nếu chưa được phê duyệt.

## 29. Mirrors, pull-through caches và offline/air-gapped environments

### 29.1. Tại sao dùng mirror?

- Giảm latency và băng thông upstream.
- Giảm phụ thuộc CDN/registry công khai khi scale.
- Tập trung logs và allowlist package/source.
- Có thể lưu digests đã được duyệt cho continuity.
- Hỗ trợ môi trường giới hạn Internet.

Mirror **không tự xác thực nguồn** nếu nó tự do đồng bộ mọi upstream hoặc cho phép cache poisoning.

### 29.2. Pull-through cache không tương đương promoted repository

Một cache có thể tự lấy artifact khi request; còn promoted repo đòi explicit approval của digest. Nếu production nodes được pull trực tiếp từ cache không có allowlist và release gate, một tag upstream bị thay có thể lan vào môi trường.

### 29.3. Air-gapped distribution

Một môi trường cô lập có thể dùng:

1. Online staging fetch từ nguồn approved.
2. Kiểm digest, signature, provenance và scan/SBOM.
3. Export artifacts kèm manifests/metadata bằng công cụ tương thích.
4. Chuyển qua kênh được kiểm soát, giữ integrity.
5. Import registry offline và ghi source/destination identities.
6. Kiểm lại signature/digest và run policy trong môi trường đích.
7. Lưu retention/rollback evidence.

Không cho rằng export/import bằng archive tự giữ nguyên manifest digest nếu công cụ biến đổi content/serialization. So digests thực tế và ràng buộc bằng chứng tương ứng.

### 29.4. Offline không có nghĩa miễn cập nhật bản vá

Một môi trường air-gapped có thể trở nên lỗi thời nếu không có lịch sync CVEs, image bases, key rotation và rescanning. Cần quy trình nhập artifact mới có owner, thời hạn và kế hoạch khẩn.

## 30. Replication, HA và disaster recovery

Registry có thể là dependency quan trọng của production khi node mới cần pull image.

### 30.1. Những câu hỏi thiết kế

- Có single point of failure ở API/auth/token service hay storage?
- Blob store, repository metadata/tag mappings và signature/referrer artifacts được replicate thế nào?
- Các replicas có cùng trust/IAM policy không?
- Có storage consistency/replication lag không?
- Nếu region A lỗi, node region B pull digest đã phê duyệt ở đâu?
- Token service endpoints/CA trust có còn hoạt động trong failover?
- DR plan có lưu artifact signatures/provenance và audit logs không?

### 30.2. Không nới quyền khi failover

Một lỗi pull do registry production ngừng hoạt động không phải lý do chấp nhận image từ registry bất kỳ hoặc tắt TLS. DR registry nên được duyệt từ trước, đồng bộ digests/tags theo policy và có credentials read-only phù hợp.

### 30.3. Cân nhắc cached images

Pods đang chạy có thể tiếp tục hoạt động trong registry outage, nhưng scale-out/new nodes có thể fail pull. **Caching không thay thế HA**; phải thử kịch bản node rỗng trong diễn tập DR.

### 30.4. Retention ảnh hưởng recovery

Xóa image cũ quá sớm có thể khiến rollback không có artifact hợp lệ. Giữ an toàn một tập known-good digests theo release policy; đồng thời xử lý artifacts bị compromise hoặc có secrets bị lộ bằng incident process, không dùng retention vô hạn làm mặc định.

## 31. Audit logs và các tín hiệu bất thường ở registry

Các event nên liên kết được với **actor, repository, action, digest/tag và thời điểm**.

| Event | Trường nên ghi | Cảnh báo gợi ý |
|---|---|---|
| Registry login/token issuance | Subject, role, scope, issuer, time, source metadata | Token của PR xin production push |
| Blob upload | Actor, repo, blob digest, job/build ID | Upload khác kênh approved |
| Manifest/tag update | Actor, repo, old/new digest, tag, time | Release tag bị di chuyển ngoài change |
| Pull | Actor/node/cluster, repo, digest, location | Pull private image từ môi trường lạ |
| Artifact delete | Actor, manifest/tag/digest, reason | Delete protected release |
| ACL/policy change | Admin identity, old/new, approval | Wildcard pull/push được bật |
| Replication event | Source/destination, digest, status | Missing signature/SBOM sidecar |
| Signature/provenance decision | Subject, signer ID, policy version | Unexpected signer hoặc verify failure |
| Admission decision | Namespace/workload, digest, allow/deny reason | Bypass release repository hoặc expired exception |
| Expiry/revocation | Token/key ID, issuer, result | Credential vẫn được dùng sau revoke |

### 31.1. Không ghi secret vào log

Bearer tokens, presigned object URLs, HTTP Authorization headers hoặc Docker config contents không nên xuất hiện trong logs. Cần redaction để vẫn có audit identity mà không giữ plaintext credentials.

### 31.2. Correlation cần các ID

Một investigation tốt nối được:

```text
source commit → CI run → candidate digest
              → scan/SBOM/provenance → signer identity
              → release digest/tag change → deployment ID
              → node pull → Pod UID/runtime imageID
```

Nếu không có chuỗi này, rất khó xác định ảnh hưởng sau khi tag bị sửa hoặc publisher token lộ.

### 31.3. Tách metric vận hành và security

Các metrics như 5xx/latency/throughput cho availability; alerts về push role, unexpected repo, signer mismatch, token audience, new image digest và unauthorized pulls cho security. Cần cả hai; một registry 100% uptime vẫn có thể bị lạm dụng.

## 32. Troubleshooting push/pull theo đúng tầng

| Triệu chứng | Nghi vấn | Cách kiểm tra an toàn |
|---|---|---|
| `401` khi gọi `/v2/` chưa login | Challenge hợp lệ | Đọc `WWW-Authenticate`, xác định realm/service |
| Login OK nhưng push `denied` | Token thiếu repo push scope | Kiểm role/repo/action, không cấp admin ngay |
| Pull `403` | Repo ACL/policy deny, token hết hạn | Token issuer logs, pull permissions |
| `manifest unknown` | Tag/digest không tồn tại hoặc khác repo | So full image reference, manifest/index |
| `blob unknown` | Storage/GC/replication metadata không nhất quán | Registry blob logs, backend health, cross-repo refs |
| `TLS unknown authority` | CA trust store sai | Kiểm client daemon/buildkitd/containerd, chain |
| `x509 hostname mismatch` | Endpoint/TLS certificate SAN sai | Sửa DNS/certificate, không tắt verify |
| Pull timeout | Network/proxy/CDN/redirect | Egress logs, DNS, endpoint inventory |
| `429` | Rate limit/quota | Điều chỉnh concurrency/cache/limits theo policy |
| `ImagePullBackOff` | Kubelet retry do auth/network/image vấn đề | Pod events + node/registry logs |
| Pod chạy digest khác tag đã scan | Tag mutable hoặc cache/pull policy | Resolve digest, compare platform child |
| Signature verify failure | Wrong signer/policy/subject/key rotation | Xem trust root và digest; không auto-allow |
| SBOM không khớp | Scan khác digest/platform | Recreate evidence với exact subject |
| Delete tag nhưng image còn pull được | Manifest/blob references, cache/replication | Kiểm registry semantics/GC/node caches |
| Registry outage chỉ ảnh hưởng new Pods | Node có image cached | Test new empty node và DR pull |

### 32.1. Thứ tự chẩn đoán 7 bước

1. Xác định actor/process: Docker client, CI builder, registry/token service, kubelet, containerd hay proxy.
2. Xác định request phase: auth, resolve tag, blob transfer, verify signature, admission hay runtime.
3. So hostname/repo/tag/digest với inventory được duyệt.
4. Kiểm TLS/CA và realm/scope/token expiry theo đúng lớp.
5. Kiểm registry/object store/redirect và cache availability.
6. Đọc audit evidence, không in tokens hay private artifacts.
7. Khắc phục đúng lớp, verify lại image digest và quyền tối thiểu.

### 32.2. Những cách “sửa nhanh” gây rủi ro

- Cho phép `--insecure`/HTTP registry không có lý do được duyệt.
- Thay toàn bộ robot tokens bằng registry admin.
- Vô hiệu hóa image signature verification/admission.
- Chuyển từ release repo sang public registry bất kỳ khi outage.
- Dùng tag `latest` thay digest đã được phê duyệt.
- Tắt logs/scan do pipeline chậm.
- Xóa cache/chạy GC không có kế hoạch recovery.

## 33. Case study A — CI push token bị lộ

**Bối cảnh:** Protected CI runner dùng static token có quyền push nhiều repositories. Một build script không đáng tin vô tình in token vào logs có người đọc rộng.

### 33.1. Attack path

1. Token có thể bị copy từ log.
2. Attacker có thể push manifest, upload blobs hoặc đổi tags trong phạm vi token.
3. Nếu production deploy theo tag, Pod mới có thể lấy image không được review.
4. Nếu token có delete permission, attacker có thể làm mất rollback artifacts.
5. Nếu cùng token cũng có quyền release signatures, độ tin cậy của publisher bị ảnh hưởng nặng hơn.

### 33.2. Ứng phó

- Xác định token ID, role, repo scopes, thời điểm lộ; không paste token.
- Revoke/rotate tại registry/issuer; kiểm active sessions/tokens theo provider.
- Freeze production tag changes nếu cần và bảo vệ logs.
- So tag history và digests trước/sau leak, audit push/delete events.
- Đối chiếu artifacts mới với signatures/provenance từ nguồn tin cậy.
- Tìm workloads đã kéo digest khác kỳ vọng; cô lập khi cần.
- Sửa CI secret injection/logging và chuyển sang short-lived identity với scope hẹp.
- Xem lại quyền publisher, signer và admission.
- Viết incident timeline và kiểm chứng recovery.

### 33.3. Bài học

Đổi token không tự hoàn tác image đã bị thay hoặc node đã pull. Cần **content audit + revocation + runtime reconciliation**.

## 34. Case study B — Tag mutable dẫn đến TOCTOU

**Bối cảnh:** Scanner kiểm `orders:stable` ở T1 và báo pass. Một publisher khác cập nhật `stable` từ digest A sang B lúc T2. Admission duyệt theo tên tag lúc T3, kubelet kéo B tại T4.

**Điểm đứt:** scan evidence ràng buộc digest A, còn node dùng B.

### 34.1. Thiết kế lại

1. Pipeline resolve tag sang digest A và lưu immutable subject.
2. Quét/ký/attest digest A.
3. Protected publisher chỉ promote A sau policy.
4. Deployment sử dụng `repo@sha256:<digest-A>`.
5. Admission verify signer/source/scan cùng A.
6. Runtime inventory xác minh node chạy A hoặc platform child thuộc A.
7. Tag `stable` chỉ là nhãn tiện ích, không phải khóa quyết định bảo mật.

**Bài học:** Tag là cơ chế đặt tên; digest là cơ chế nhận diện nội dung. Signatures và approval phải ràng buộc **chính nội dung**.

## 35. Case study C — Object storage public hoặc URL tải blob bị lộ

**Bối cảnh:** Registry yêu cầu authentication nhưng backend object storage được cấu hình public read, hoặc presigned URLs có thời hạn rất dài được ghi vào logs.

**Rủi ro:** Một người không có quyền registry pull vẫn có thể truy cập bytes của layers nếu biết URL phù hợp. Layer có thể chứa source nội bộ hoặc secrets nhúng sai.

### 35.1. Điều tra và giảm thiểu

- Kiểm private ACL của storage bucket/container/object prefixes.
- Xác nhận registry là nơi cấp quyền truy cập, không để CDN bypass AuthZ.
- Hạn presigned URL TTL, scope và logging/redaction.
- Kiểm cross-repo ACL và blob redirects.
- Nếu bytes đã lộ, đánh giá nội dung, rotate secrets và rebuild clean artifacts.
- Đánh giá backup/replication/CDN caches và retention.
- Re-test request không auth với object URL trên môi trường kiểm thử có quyền.

**Không thực hiện** scanning unauthorized buckets hoặc lấy private blobs ngoài phạm vi được cho phép.

## 36. Case study D — Registry mirror phân phối source chưa phê duyệt

**Bối cảnh:** Production nodes cấu hình pull-through mirror nội bộ. Mirror cho phép đồng bộ mọi upstream tags; một image từ namespace không đúng nhà phát hành trông gần giống image đã duyệt.

### 36.1. Điểm cần xác định

- Node dùng registry/mirror endpoint nào?
- Original registry/repository/digest là gì?
- Mirror có source allowlist, upstream auth và TLS không?
- Tag resolution được lưu lịch sử không?
- Signature/provenance có được verify theo original publisher identity không?
- Cache có thể bị job ít tin cậy ghi đè không?

### 36.2. Khắc phục

- Hạn mirror sources theo repository allowlist và provenance policy.
- Dùng approved digests; không chỉ tin vì artifact đã nằm trong mirror.
- Tách cache/replication jobs với promoter role.
- Lưu audit source→destination digest và sync timestamps.
- Hạn egress trực tiếp từ nodes tới upstream khác.
- Test attacker không thể viết artifact vào source cache/production mirror.

## 37. Case study E — Chữ ký hợp lệ nhưng sai publisher identity

**Bối cảnh:** Một image được ký hợp lệ bằng key của job thử nghiệm, trong khi policy production chỉ cho phép protected release workflow ký.

### 37.1. Sai lầm logic

“Signature valid” chỉ chứng minh chữ ký khớp với key/identity đã dùng. Nếu policy chấp nhận **mọi** signer được biết, một development key có thể được dùng để giả release.

### 37.2. Sửa policy

- Liên kết signer identity với exact repository và environment.
- Kiểm OIDC issuer/subject/audience/workflow/branch theo khả năng công cụ.
- Tách signing keys/tokens của test và release.
- Không để untrusted PR khởi chạy protected signer.
- Ghi approved builder/source provenance.
- Xác minh all required platforms theo subject policy.
- Dừng deploy khi identity không đạt policy, dù cryptographic signature hợp lệ.

## 38. Lab A — Vẽ trust boundaries của luồng push/pull

> **Môi trường:** bài lab trên giấy; không cần quyền cluster và không sử dụng secrets.

**Đề bài:** Một project dùng Git hosting, CI builder, internal registry, object storage, authentication service và Kubernetes. CI push vào `orders:stable`, node pull qua mirror.

### 38.1. Nhiệm vụ

1. Vẽ flow source→CI→registry→node→Pod.
2. Đánh dấu những điểm đổi identity/role.
3. Chỉ ra nơi AuthN, AuthZ, TLS, integrity, signature và admission được enforce.
4. Tách quyền builder, publisher, scanner, registry admin và node pull.
5. Chọn điểm lưu scan/SBOM/provenance evidence theo digest.
6. Chỉ ra những nơi tag có thể thay đổi hoặc cache giữ nội dung cũ.
7. Liệt kê ít nhất 3 luồng audit cần correlation.

### 38.2. Đáp án hướng dẫn

- Identity thay đổi ở source review→CI, CI→registry, publisher→release, admission→node, node→runtime.
- AuthN/AuthZ của registry không là image trust; cần signer/policy.
- Tag không ổn định khi repository không bật immutability.
- Node pull không do app container trực tiếp thực hiện.
- Audit dùng source commit/CI ID/image digest/token subject/Pod imageID.

## 39. Lab B — Quan sát Bearer challenge mà không gửi token

> **Môi trường:** Registry lab private được phép. Không cần cung cấp credentials thật trong output.

### 39.1. Các request quan sát

```bash
# Chỉ ví dụ, example.invalid là tên giả.
curl -i https://registry.example.invalid/v2/

curl -i -X HEAD \
  https://registry.example.invalid/v2/team/orders/manifests/release
```

Lệnh thứ hai yêu cầu registry hỗ trợ HEAD trên manifest path và có thể trả lỗi auth/404 tùy state. Trong bài lab thật, không nên dump headers/token trên channel không được bảo vệ.

### 39.2. Câu hỏi

- `401` có luôn là lỗi không?
- Header `WWW-Authenticate` chứa realm/service/scope có ý nghĩa gì?
- Token từ service A có dùng được cho repo B và operation push không?
- Nếu `403` xảy ra, có nên cấp token admin?
- Nếu registry trả redirect tới storage, cần kiểm điều gì?
- TLS chain của token realm có thể khác registry TLS chain không?

### 39.3. Đáp án

`401` là một phần bình thường của challenge/response khi chưa auth. Token nên bị giới hạn audience/service, resource và action. Không cấp admin để sửa scope sai; phải cấp đúng pull/push permission. Đường token/storage redirect vẫn cần TLS, auth/authorization và không log presigned URLs.

## 40. Lab C — Phân biệt tag và digest trong image đa nền tảng

**Chuẩn bị giả lập:**

```text
team/orders:release
    → index digest I
      → linux/amd64 manifest digest A
      → linux/arm64 manifest digest B

CI scanned: A only
Deployment PodSpec: team/orders@sha256:<I>
Nodes: both amd64 and arm64
```

### 40.1. Nhiệm vụ

- Cho biết một tag chỉ có một image binary duy nhất hay không.
- Chỉ ra vulnerability/scan coverage còn thiếu.
- Giải thích vì sao runtime imageID của arm64 có thể là B thay vì I.
- Chọn phương án signature: subject I, children A/B, attestations đủ policy?
- Nếu digest A bị vá nhưng B chưa vá, release được coi hoàn tất không?

### 40.2. Đáp án

Tag có thể trỏ index chứa nhiều platform manifests. Policy phải xác định coverage trên **cả A và B**; scanning A không chứng minh B an toàn. Tùy runtime, imageID có thể thể hiện child digest. Nếu platform B còn vulnerable, release multiarch chưa được xử lý đầy đủ.

## 41. Lab D — Thiết kế ACL và CI identity tối thiểu

Cho năm principals:

```text
untrusted-pr
protected-build
release-publisher
k8s-node-puller
registry-operator
```

Và các operations:

```text
pull from mirror
push to build-output
promote to release
pull release
delete protected release
manage registry IAM
```

### 41.1. Bài làm

Tạo ma trận who-can-do-what; chặn untrusted PR production push và registry admin. Xác định:

- Credentials OIDC short-lived hay robot token nào phù hợp.
- Quyền repository cụ thể của mỗi principal.
- Cách audit caller identity.
- Khoảng thời gian/rotation policy.
- Phương án phân tách khi registry không hỗ trợ ACL đủ chi tiết.

### 41.2. Đáp án mẫu tóm tắt

| Principal | Quyền chính | Điều không được |
|---|---|---|
| Untrusted PR | Đọc approved dependencies | Push release, sign production |
| Protected build | Push build-output đúng repo | Admin hoặc tự promote |
| Release publisher | Promote/push release từ approved digest | Bypass scan/approval |
| Node puller | Pull release repo cần dùng | Push, delete, admin |
| Registry operator | Quản lý platform theo change approvals | Dùng account admin cho application |

Để đủ an toàn còn cần hạn network, endpoint, repository namespace và audit. Không phải mọi product cho phép promote là một permission riêng; khi thiếu cần pipeline/repository separation.

## 42. Lab E — Quan sát Kubernetes pull identity và image identity

> **Môi trường:** Kubernetes training namespace, read-only RBAC. Không thực hiện `kubectl get secret -o yaml` hoặc in token values.

### 42.1. Câu hỏi thực hành

1. PodSpec có image reference theo tag hay digest?
2. `imagePullPolicy` là gì?
3. Có `imagePullSecrets` hay ServiceAccount được đặt?
4. Kubelet nào/CRI nào xử lý pull?
5. ImageID của container đang chạy là gì?
6. Pod có init/sidecars dùng image khác không?
7. Admission policy đã verify signer/digest theo cách nào?
8. Có thể chứng minh registry token pull không lộ cho app từ evidence hiện có không?

### 42.2. Ví dụ lệnh read-only

```bash
kubectl -n training get pods -o wide
kubectl -n training get pod registry-pull-demo \
  -o jsonpath='{.spec.imagePullSecrets}{"\n"}{.spec.serviceAccountName}{"\n"}'
kubectl -n training get pod registry-pull-demo \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.imageID}{"\n"}{end}'
```

Các lệnh chỉ hiển thị **tên tham chiếu** và image IDs, không in giá trị Secret. Một Pod có thể không tồn tại trong lab; thay bằng tên được cấp quyền. Nếu muốn chứng minh token không được mount vào app, phải kiểm Pod config/RBAC và runtime observations, không suy tuyệt đối từ tên `imagePullSecrets`.

### 42.3. Kết luận

`imagePullSecrets` phục vụ pull ở kubelet/runtime. Nó không đủ để kiểm tra signature/provenance; việc app có quyền đọc secret object hay không còn phụ thuộc RBAC và cách Pod được tạo.

## 43. Lab F — Thiết kế release gate theo digest

**Input giả định:**

```text
Candidate: registry.example.invalid/build/orders@sha256:<A>
Source commit: commit-42
Build identity: protected-build
Signature identity: release-publisher
SBOM subject: A
Scan subject: A
Release repository: registry.example.invalid/release/orders
```

### 43.1. Tám phép thử bắt buộc

1. Đúng source commit/branch được phê duyệt.
2. Build identity đúng trust tier.
3. SBOM và scan cùng subject digest A.
4. CVE policies và exception expiry được kiểm.
5. Signature verification đạt **allowed signer**.
6. Promotion giữ/ghi đích digest B, nếu B khác A phải giải thích.
7. Deployment tham chiếu chính release digest đã được kiểm.
8. Runtime inventory chứng minh nodes chạy đúng image/platform.

### 43.2. Failure injection

- Signature valid nhưng là signer `untrusted-pr` → **deny**.
- Scan report cho digest C, deploy A → **deny**.
- Tag `release` đổi giữa review và deploy → **pin digest, re-evaluate**.
- Referrer API không trả SBOM do registry không hỗ trợ → kiểm compatibility/fallback, **không kết luận SBOM không cần thiết**.
- Có Critical CVE nhưng exemption đã hết hạn → **block/escalate** theo policy.
- Một child manifest arm64 chưa scan → **không declare platform coverage complete**.

## 44. Lab G — Điều tra đổi tag trái phép và thu hồi quyền

**Tình huống giấy:** Monitoring thấy tag `release-2026-12` di chuyển từ digest A sang B ngoài change window. Registry logs có một robot token không nằm trong approved publisher set.

### 44.1. Nhiệm vụ

1. Ghi timestamp, actor, repo, old/new digests và affected environments.
2. Phong tỏa quyền ghi kênh release nếu cần.
3. Thu hồi/rotate robot token theo issuer.
4. Đối chiếu signer/provenance/scan của A và B.
5. Liệt kê node/cluster nào chạy A và B.
6. Quyết định rollback bằng **known-good digest**, không chỉ chuyển tag mù.
7. Đánh giá secrets trong images và CI logs có bị lộ không.
8. Giữ evidence và cập nhật policy để ngăn PR jobs đổi tags.

### 44.2. Đáp án cốt lõi

Xử lý cả **credential**, **distribution state** và **running workloads**. Xóa B hay retag A không tự thu hồi B khỏi node caches hoặc những deployment đã pin B; cần runtime reconciliation.

## 45. Lab H — Registry outage và pull khi scale-out

**Tình huống:** Registry chính và token service bị lỗi. 20 Pods đang chạy vẫn khỏe; autoscaler tạo 5 nodes mới nhưng Pod mới báo `ImagePullBackOff`.

### 45.1. Câu hỏi

- Vì sao Pod cũ vẫn chạy?
- Node mới có image cache không?
- Auth service hoặc blob store nào đang lỗi?
- Có approved DR registry/mirror không?
- Tại sao không được đổi sang public registry bất kỳ?
- Làm sao chứng minh DR mirror chứa đúng digest/signature?
- Sau restore nên audit gì?

### 45.2. Đáp án

Container đã chạy thường không cần registry để tiếp tục chạy; node mới phải pull/resolve image. Phục hồi qua HA/token service/approved DR mirror, đối chiếu digests/trust policy. Không bypass TLS/signature. Ghi timeline, missed pulls và khả năng phục hồi khi node cache trống.

## 46. Những ngộ nhận nguy hiểm

| Ngộ nhận | Hiểu đúng |
|---|---|
| “Private registry nên mọi image đáng tin.” | Private chỉ mô tả giới hạn truy cập, không chứng minh source/provenance |
| “Pull thành công nghĩa image an toàn.” | Pull chỉ nói client được cấp và nhận bytes theo giao thức |
| “Digest là chữ ký của nhà phát hành.” | Digest kiểm bytes, signature kiểm identity theo trust root |
| “Tag `stable` luôn bất biến.” | Tag có thể đổi nếu policy cho phép |
| “Ký image nghĩa không có CVE.” | Chữ ký không thay scanner hoặc code review |
| “Valid signature từ ai cũng được.” | Phải kiểm allowed signer/workflow/repository |
| “Registry admin token có thể làm imagePullSecret.” | Phải dùng read-only scoped pull identity |
| “Robot token từ CI không cần rotate.” | Cần TTL/scope, revoke/rotation và audit |
| “Kubernetes mặc định kiểm mọi chữ ký OCI.” | Cần policy engine/controller/integration phù hợp |
| “Admission đã cho qua thì tag không thể đổi.” | Tag mutable có TOCTOU trước node pull |
| “`imagePullPolicy: Always` luôn tải lại toàn bộ layers.” | Có thể reuse cached blobs |
| “`IfNotPresent` đảm bảo dùng latest patched tag.” | Có thể giữ local image cũ |
| “Delete tag đồng nghĩa mọi layer đã xóa.” | Manifests/digests/replicas/caches/GC có thể còn |
| “Object store được public vì API registry đã auth.” | Bypass được ranh giới đọc private blobs |
| “Một SBOM index bao phủ mọi platform.” | Phải xác nhận subject/child manifest coverage |
| “Không có CVE trong final image nghĩa builder không rủi ro.” | Build-stage/CI threat riêng |
| “Mirror nội bộ tự bảo vệ khỏi upstream compromise.” | Cần source allowlist, digest và signature verification |
| “Kubernetes ServiceAccount luôn là registry account.” | Khác identity; integration tùy nền tảng |
| “Một Pod cũ chạy tốt chứng minh registry HA tốt.” | Pod có thể dùng cache và không pull mới |
| “Đổi tag là rollback đầy đủ.” | Workload có thể đã pull old/new digest, cần kiểm runtime |

## 47. Checklist bảo vệ registry trước khi đưa production

### Registry và storage

- [ ] Endpoint, TLS/CA, DNS và token realm được phê duyệt.
- [ ] Object storage private, redirects/presigned URLs có TTL và scope thích hợp.
- [ ] Registry có logs về auth, push/pull, tag changes, delete và policy changes.
- [ ] Repository ACL và admin rights được tách rõ.
- [ ] Protected release tags hoặc digest promotion có cơ chế chống ghi đè.
- [ ] Retention/GC không xóa mất known-good rollback digests ngoài kế hoạch.
- [ ] Có HA/DR cho API, token service, blob store và metadata.
- [ ] Mirror/replication sources, CA và digest mappings được kiểm soát.

### Build và publish

- [ ] Untrusted PR không có release push/sign permissions.
- [ ] Builder chỉ ghi vào repository đúng vai trò.
- [ ] Signer/publisher có identity riêng, short-lived nếu hỗ trợ.
- [ ] Không nhúng registry token/secret vào Dockerfile/image layers/logs.
- [ ] Base/dependency sources và remote build cache được kiểm soát.
- [ ] Final runtime image digest đã được scan, SBOM và test.
- [ ] Provenance và signature gắn vào đúng artifact digest.
- [ ] Mỗi platform của multi-arch release được kiểm coverage.
- [ ] Exceptions/vulnerability policy có approval và expiry.

### Deployment và runtime

- [ ] Release manifest dùng exact digest theo chính sách.
- [ ] Kubernetes `imagePullSecrets` hoặc node credential có scope chỉ pull.
- [ ] Admission verify allowed registry, signer/provenance/subject đúng.
- [ ] Pod securityContext, capabilities, mounts, IAM, secrets và network phù hợp.
- [ ] Runtime inventory kiểm digests của app, init, sidecars và mọi node/region.
- [ ] Existing running Pods được re-evaluate khi CVE/trust/exception đổi.
- [ ] ImagePullBackOff và unauthorized pulls có alert/on-call owner.
- [ ] Có kế hoạch ứng phó khi tag bị đổi, token lộ, signer compromise và registry outage.

### Audit và conformance

- [ ] Mọi change có actor, source commit, CI run, old/new digests, approval.
- [ ] Logs không chứa bearer tokens, auth headers hoặc storage presigned URLs.
- [ ] Scanner/provenance evidence có retention và ACL.
- [ ] Token rotation/revocation và emergency access được diễn tập.
- [ ] Có phép thử negative cho untrusted push/pull, signature deny và expired exceptions.
- [ ] Có diễn tập new-node pull khi primary registry unavailable.
- [ ] Có rollback by digest và kiểm tra known-good artifact trước cutover.

## 48. Mẫu evidence record cho một lần phát hành/pull

```text
RELEASE-ID:
Repository: registry.example.invalid/release/orders
Artifact tag (optional human label):
Source commit / protected branch:
Build job ID + builder identity:
Candidate image digest + platform coverage:
Target release registry/repository:
Target index digest + child manifest digests:
Registry auth role (ID/scope, NOT token):
Publisher identity / approver:
Signature verification policy and result:
Provenance subject / CI workflow:
SBOM and scan report subject/datetime:
Vulnerability exception IDs and expiration:
Registry old/new tag mapping:
Upload/replication audit IDs:
Deployment namespace/workload/revision:
Admission policy version and decision:
Kubelet/CRI runtime image IDs on nodes:
ImagePullSecret/node pull role (ID, NOT value):
Rollback known-good digest:
Result: APPROVED / BLOCKED / INVESTIGATE
Evidence owner and retention:
```

Hồ sơ trên chỉ lưu metadata và ID, **không** lưu token/private key/secret value. Khi deploy nhiều architectures, cần giải thích mapping index digest ↔ selected child manifest digests thay vì coi khác chuỗi là lỗi.

## 49. Bộ câu hỏi tự đánh giá có đáp án

**Câu 1.** OCI image tag và digest có gì khác?  
**Đáp án:** Tag là tên tham chiếu có thể mutable; digest định danh bytes manifest/index theo hash.

**Câu 2.** Digest có chứng minh người build là protected release job không?  
**Đáp án:** Không. Cần signature/provenance và trust policy liên kết identity/commit/workflow.

**Câu 3.** Registry trả `401` khi gọi `/v2/` chưa auth có luôn là lỗi không?  
**Đáp án:** Không. Đó có thể là Bearer challenge bình thường.

**Câu 4.** Một Kubernetes Pod có quyền pull image nhờ `imagePullSecrets` nghĩa app process có push token?  
**Đáp án:** Không. Kubelet/runtime dùng pull credential; app identity/secrets khác, còn quyền tham chiếu Secret cần kiểm RBAC.

**Câu 5.** Vì sao không dùng registry admin token cho image pull?  
**Đáp án:** Quyền quá rộng, dễ tăng ảnh hưởng nếu bị lộ; chỉ cần scoped read-only pull.

**Câu 6.** Một tag release trỏ tới index digest có thể chứa bao nhiêu platform image?  
**Đáp án:** Nhiều; cần kiểm child manifests/scan coverage theo platforms.

**Câu 7.** Scan digest A nhưng deploy tag chuyển sang digest B có hợp lệ không?  
**Đáp án:** Không đủ bảo đảm; bind decision vào đúng digest đã scan và verify.

**Câu 8.** Mirror nội bộ có thay signer trust policy không?  
**Đáp án:** Không; mirror chỉ lưu/phục vụ bytes theo policy, vẫn cần xác thực nguồn và subject.

**Câu 9.** Delete tag có xóa ngay mọi copy của blob khỏi object storage và node?  
**Đáp án:** Không thể giả định; GC, replication và caches có lifecycle riêng.

**Câu 10.** Registry bị outage nhưng Pod vẫn chạy nghĩa registry không quan trọng?  
**Đáp án:** Không; new-node scale-out có thể cần pull và fail.

**Câu 11.** Docker CLI logout có revoke registry token bị đánh cắp không?  
**Đáp án:** Không; revoke/rotate tại issuer/registry.

**Câu 12.** Kubernetes admission mặc định kiểm Sigstore signatures không?  
**Đáp án:** Không, cần tích hợp policy/trust enforcement.

**Câu 13.** Scan “0 Critical” có chứng minh image không bị compromise không?  
**Đáp án:** Không; phụ thuộc scanner coverage/database, và malicious code chưa biết có thể tồn tại.

**Câu 14.** Có thể dùng cùng publisher identity cho untrusted PR và production sign không?  
**Đáp án:** Không nên; tách trust tiers, roles và approvals.

**Câu 15.** Push registry thành công có nghĩa production đã dùng digest mới?  
**Đáp án:** Không; phải promote, deploy và xác minh runtime image IDs/digests.

**Câu 16.** Object storage public có thể vượt AuthZ registry không?  
**Đáp án:** Có thể, nếu bytes được đọc trực tiếp mà không đi qua registry authorization; cần bảo vệ bucket/CDN.

## 50. Từ điển thuật ngữ

- **OCI:** Open Container Initiative — các specification cho image, distribution và runtime trong hệ sinh thái container.
- **Registry:** dịch vụ lưu và phân phối OCI images/artifacts.
- **Repository:** namespace/resource chứa manifests/tags/blobs theo mô hình phân quyền registry.
- **Tag:** reference đặt tên, có thể đổi nếu policy cho phép.
- **Digest:** content hash của một blob, manifest hoặc image index.
- **Image manifest:** tài liệu descriptor trỏ tới image config và layers.
- **Image index:** danh sách manifests theo platform/variant.
- **Layer/blob:** data content-addressable, có thể dùng chung hoặc cache.
- **Distribution API:** giao thức HTTP dùng để push/pull manifests và blobs.
- **Bearer challenge:** cơ chế HTTP yêu cầu client lấy/trình authorization token.
- **Token scope:** phạm vi tài nguyên/hành động mà token được phép thực hiện.
- **AuthN/AuthZ:** xác thực identity và kiểm quyền hành động.
- **Robot/service account:** account dành cho máy/automation với quyền chuyên biệt.
- **Publisher/promoter:** actor/role được phê duyệt phát hành artifact vào release channel.
- **Signed image:** artifact có signature gắn subject digest, cần verifier/policy tin đúng signer.
- **Attestation/provenance:** statement về quá trình tạo artifact, source, builder và materials.
- **SBOM:** Software Bill of Materials — danh mục thành phần artifact theo khả năng công cụ.
- **OCI referrers:** cơ chế tham chiếu OCI artifacts tới subject (ví dụ signature, SBOM) theo hỗ trợ của registry/tool.
- **Pull-through cache:** registry mirror tải/giữ content từ upstream khi cần.
- **Replication:** đồng bộ artifact/metadata giữa registry instances.
- **Tag immutability:** policy ngăn ghi đè tag theo khả năng sản phẩm.
- **Garbage collection:** dọn unreferenced blobs theo retention/storage semantics.
- **Admission policy:** quyết định cho/không cho Kubernetes resource ở điểm kiểm soát.
- **CRI:** Container Runtime Interface — giao diện kubelet làm việc với container runtime.
- **`imagePullSecrets`:** Kubernetes Secret references cung cấp credential cho image pulls.
- **`imagePullPolicy`:** điều kiện kubelet pull/đọc local images.
- **TOCTOU:** Time-of-Check to Time-of-Use — artifact có thể thay giữa thời điểm kiểm và dùng nếu tham chiếu mutable.
- **Trust root:** certificate/key/issuer/identity được policy dùng làm gốc xác minh.
- **Least privilege:** chỉ cấp đúng permission, scope và thời hạn cần thiết.
- **Defense in depth:** nhiều lớp kiểm soát từ build tới runtime.
- **Runtime reconciliation:** đối chiếu trạng thái thực đang chạy với release/security policy mới nhất.

## 51. Nguồn tham khảo kỹ thuật

Tài liệu chính thức để đối chiếu API và semantics theo **phiên bản registry, builder, Kubernetes và policy engine đang dùng**:

- OCI Image Specification: https://github.com/opencontainers/image-spec
- OCI Distribution Specification: https://github.com/opencontainers/distribution-spec
- OCI Artifact Specification (lịch sử và liên kết liên quan): https://github.com/opencontainers/artifacts
- Docker Registry HTTP API V2: https://distribution.github.io/distribution/spec/api/
- Docker Registry token authentication: https://docs.docker.com/reference/api/registry/auth/
- Docker CLI login và credential store: https://docs.docker.com/reference/cli/docker/login/
- Kubernetes Images và `imagePullPolicy`: https://kubernetes.io/docs/concepts/containers/images/
- Kubernetes private registry image pulls: https://kubernetes.io/docs/tasks/configure-pod-container/pull-image-private-registry/
- Kubernetes Admission controllers: https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/
- Kubernetes Secrets: https://kubernetes.io/docs/concepts/configuration/secret/
- Sigstore/Cosign documentation: https://docs.sigstore.dev/
- Notary Project / Notation: https://notaryproject.dev/
- ORAS OCI registry tooling: https://oras.land/
- SLSA supply chain provenance: https://slsa.dev/

Không suy rằng mọi tính năng referrers, tag immutability, authorization scope, registry deletion hoặc GC được hỗ trợ giống nhau. Cần test **đúng vendor/implementation/version** và xác minh lưu trữ thực. Các ví dụ dùng `example.invalid` chỉ phục vụ học tập, không gọi mạng thật.

## 52. Tổng kết: có quyền pull chưa đủ để có quyền tin

Registry là điểm giao của **quyền phát hành artifact**, **quyền tải nội dung**, **trust đối với nhà xuất bản** và **quyền chạy image trên node**. Một ranh giới bị bỏ qua có thể làm một image chưa được thẩm định trở thành workload production mặc dù tất cả API calls đều “thành công”.

Tám điều cần ghi nhớ:

1. **Hiểu đúng OCI objects:** tag có thể mutable; manifest/index/layers dùng digest để định danh content; multi-platform cần phân tích child manifests.
2. **Tách các actor:** builder, publisher, signer, scanner, registry admin và node puller có identities/permissions khác nhau.
3. **Push/pull qua nhiều ranh giới:** API/auth/token service, storage redirects, mirrors, CI admission và node runtime đều có policy riêng.
4. **AuthN/AuthZ không phải content trust:** được phép tải image không chứng minh image có nguồn gốc đúng hoặc đã vá CVE.
5. **Dùng digest làm khóa evidence:** SBOM, scan, provenance, signatures, promotion và deployment đều phải liên kết subject chính xác.
6. **Enforce signer và runtime policy:** chữ ký hợp lệ chưa đủ nếu signer không được phép ký repository; image đáng tin vẫn cần least privilege ở runtime.
7. **Bảo vệ distribution state:** hạn quyền push/tag/delete, giữ audit, TLS, secret rotation, retention và DR có kiểm chứng.
8. **Xác minh đến node:** release chỉ thực sự vận hành khi Pod/CRI dùng digest được phê duyệt và vẫn nằm trong phạm vi chính sách.

**Thông điệp cốt lõi:** Registry không chỉ là nơi “cất Docker image”. Nó là một **ranh giới bảo mật của chuỗi cung ứng**. Để bảo vệ đúng, đội DevSecOps phải kiểm soát **ai được push, ai được pull, bytes nào được phát hành, chữ ký và provenance được tin theo chính sách nào, và image nào thực sự chạy trên Kubernetes**.



