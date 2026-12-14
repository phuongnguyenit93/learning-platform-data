# Tách image phát triển, thử nghiệm và sản xuất

Một registry container không chỉ là nơi lưu file image. Nó là **điểm giao giữa người viết mã, hệ thống build, kiểm thử và môi trường chạy ứng dụng**. Nếu mọi nhóm cùng đẩy image vào một repository, dùng chung tag `latest` và cùng một token có quyền `push`/`delete`, một image được tạo từ nhánh thử nghiệm có thể vô tình hoặc cố ý thay artifact mà hệ thống sản xuất tải về. Khi đó, vulnerability scanning, SBOM, chữ ký và chính sách Pod/Kubernetes rất khó giúp ích vì **không còn xác định được chính xác artifact nào đã được kiểm tra và phê duyệt**.

Bài thuộc chương **Bảo vệ registry** của module **DEVSECOPS_CONTAINER_SECURITY**. Phạm vi học phần hướng tới bảo mật container từ xây dựng image, quét lỗ hổng, SBOM và phân phối qua registry đến giới hạn đặc quyền Linux, secrets, policy Kubernetes, giám sát runtime và ứng phó sự cố. Trọng tâm bài này là **tách rõ image và quyền quản lý image cho phát triển (development), thử nghiệm (test/staging) và sản xuất (production)**, trong khi vẫn bảo đảm artifact được kiểm thử là artifact được triển khai.

> **Nguyên tắc thiết kế:** Phân tách **quyền và mức độ tin cậy** của từng môi trường; đừng lấy tên tag làm hàng rào bảo mật. Với luồng phát hành thông thường, hãy **build một release candidate có định danh digest, kiểm thử chính artifact đó, rồi promote artifact đã được xác minh**. Không cấp quyền ghi image sản xuất cho tác nhân chỉ được phép xây dựng hoặc thử nghiệm image phát triển.

Mọi địa chỉ `registry.example.test`, digest `sha256:<...>`, tên môi trường và outputs trong bài là **minh họa**, không phải registry thực. Chỉ chạy lệnh Docker/Kubernetes/registry trên lab hoặc hệ thống được cấp quyền, không dùng token production, không thay tag hoặc xóa repository của người khác. Những hướng dẫn dưới đây là thiết kế tham khảo, cần đối chiếu khả năng và chính sách của registry, CI provider và cluster cụ thể.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt image phục vụ developer, **release candidate được thử nghiệm** và image đã được phê duyệt triển khai; giải thích vì sao **tách quyền repository** quan trọng hơn chỉ đặt tên tag.
2. Thiết kế trust boundaries giữa fork/PR, nhánh phát triển, CI test, staging và production trong registry, builder, service accounts, signing và Kubernetes.
3. Hiểu khác nhau giữa image tag, immutable manifest digest, OCI multi-platform index, registry namespace, replication và artifact promotion.
4. Chọn mô hình **build once → test → verify → promote by digest** khi phù hợp, nhận biết lúc nào bắt buộc build biến thể runtime khác và cần kiểm thử lại.
5. Thiết lập ma trận quyền `pull`/`push`/`delete`/`promote`, short-lived CI credentials, protected release refs, audit và retention.
6. Gắn SBOM, vulnerability scan, signature và provenance đúng **subject artifact digest**, tránh nhầm image ở registry test với image ở production.
7. Sử dụng cấu hình runtime (ConfigMap, Secret, environment variables, workload identity) thay vì bake secret/endpoint môi trường vào image.
8. Kiểm tra luồng deploy bằng final digest, image pull policies, admission và runtime imageID trên Kubernetes; phát hiện rollback và promotion lệch artifact.
9. Thực hiện bài lab kiểm tra image refs/permissions, thiết kế policy phát hành, phân tích tình huống nhầm tag và soạn runbook ứng phó registry.

## 1. Ba môi trường không đồng nghĩa ba lần build tùy ý

### 1.1. Vai trò và mức độ tin cậy

| Môi trường/giai đoạn | Mục tiêu | Ai tạo artifact? | Dạng artifact phù hợp | Điều cần chống |
| --- | --- | --- | --- | --- |
| **Local development** | Thử code, debug, chạy test nhanh | Developer hoặc job dev | Image tạm, có thể có dev tooling | Không đưa debug image/credential vào production |
| **PR validation** | Kiểm tra thay đổi chưa được duyệt | CI chạy source PR, có thể từ fork | Ephemeral image/cache riêng PR | PR không có quyền ghi/push vào registry release |
| **Integration/CI test** | Kiểm thử integration, dependency và policy | CI với identity giới hạn | Candidate image được định danh rõ | Không tái dùng tag mutable không kiểm soát |
| **Staging/pre-production** | Kiểm chứng cấu hình gần production, UAT/canary | Release pipeline hoặc controller | **Chính release candidate digest** dự kiến deploy | Không “test một image, deploy image khác” |
| **Production** | Chạy workload thật | Protected release/admission workflow | Approved digest kèm attestations | Dev/PR không thể ghi đè artifact production |

Các ranh giới trên là **mức độ tin cậy**, không chỉ ba tên `dev`/`test`/`prod`. Một công ty có thể dùng ba registry servers khác nhau hoặc một registry server với repositories/projects tách và IAM nghiêm ngặt; mức cô lập thực sự phải được kiểm chứng, không suy từ URL.

### 1.2. Hai loại image dễ bị nhầm

**Image phục vụ developer** có thể chứa shell/debugger/hot reload/test helpers hoặc mã nguồn đã mount, được phép thay nhanh. Loại này **không nên tự động được promote thành runtime production**.

**Release-candidate image** được dựng từ source/commit đã đủ điều kiện, base image được kiểm chứng, dependencies được khóa, runtime tối giản theo chính sách; **cùng một artifact** nên đi qua integration test, staging và production, dù cấu hình môi trường khác nhau. Chúng ta tách **quyền quản lý** và **trạng thái phê duyệt** của artifact, không bắt buộc sản xuất phải là một build hoàn toàn khác với staging.

### 1.3. Tách bằng repository, project hay registry?

Ví dụ cấu trúc logic:

~~~text
registry.example.test/
  dev-team/orders-api/          # Developer/feature images, retention ngắn
  pr-builds/orders-api/         # Untrusted PR, nếu được phép lưu image
  candidates/orders-api/        # Candidate từ trusted CI, private
  approved/orders-api/          # Artifact đã qua gates, pull cho prod

registry.example.test/
  cache/orders-api/             # Build cache là tài sản riêng, không phải prod image
~~~

Trong thực tế, nhiều registry có namespace/project/repository hierarchy riêng; một số không hỗ trợ tên lồng nhiều cấp, bảo vệ tag theo regex hoặc copy artifact qua project bằng cách giống nhau. Vì vậy cây trên biểu diễn **trust zones**, không phải cam kết cú pháp dùng được cho mọi vendor.

**Tối thiểu nên tách:**

- Repository hoặc namespace của PR/dev khỏi vùng release/production.
- Chính sách ai được publish/promote và ai chỉ được pull ở từng vùng.
- Kênh cache từ artifact production, không nhầm `cache:main` thành final image.
- Credential lưu trữ/CI/cluster theo môi trường và nhiệm vụ.
- Audit, retention và khả năng thu hồi riêng cho dev/test/prod.

### 1.4. Tách vật lý và tách logic

| Cách tách | Lợi ích | Rủi ro/điều kiện cần |
| --- | --- | --- |
| Một registry, repositories riêng + IAM | Dễ quản lý, promotion cùng backend, giảm sao chép | Quản trị viên registry hoặc credential rộng vẫn là blast radius chung |
| Projects/namespaces có policy/retention khác | Phân quyền, quota, allowlist và audit theo project | Phải xác minh boundary thực, tránh inheritance cấp push quá rộng |
| Registries riêng cho dev và production | Giảm phạm vi lộ credentials/network/trust và dễ áp network policy | Cross-registry copy có thể đổi manifest digest; tốn vận hành và replication |
| Registry private với mirror/replication vùng | Gần cluster, hỗ trợ availability/air-gap | Replication lag, referrer/attestation propagation, drift và quyền mirror |

**Không có giải pháp luôn đúng**: hệ thống cần phân tích rủi ro, quyền tổ chức, topology cluster, yêu cầu tuân thủ, chi phí và khả năng duy trì trust chain.

## 2. Tên image, tag và digest: ba mức định danh

### 2.1. Anatomy của một image reference

~~~text
registry.example.test/approved/orders-api:1.8.3
└──────── registry ───────┘└ repository ┘└─ tag ┘

registry.example.test/approved/orders-api@sha256:<MANIFEST_DIGEST>
└──────── registry ───────┘└ repository ┘└─ immutable content digest ┘
~~~

Tag như `dev`, `staging`, `prod`, `latest` hoặc `1.8.3` là **tên tham chiếu** có thể được registry cấu hình cho phép di chuyển; nó không tự mang tính bất biến. Content digest nhận dạng byte nội dung của manifest/index theo thuật toán hash; nếu object đổi byte, digest sẽ đổi.

**Cẩn trọng:** digest cho biết object có nội dung nào, **không cho biết publisher có đáng tin**, dependency có CVE hay artifact đã được approve chưa. Cần kiểm tra signature/provenance, scan và release policy độc lập.

### 2.2. Sơ đồ sai: “thử tag staging, phát hành tag prod”

~~~mermaid
flowchart LR
    C1["CI build A"]
    TAG["Mutable tag staging"]
    TEST["Staging test PASS"]
    C2["CI build B hoặc retag sai"]
    PROD["Production tải prod tag"]
    C1 --> TAG --> TEST
    C2 --> PROD
~~~

Nếu `staging` trỏ tới image A lúc test nhưng `prod` trỏ tới image B, kết quả kiểm thử **không trực tiếp chứng minh chất lượng của B**. Thậm chí khi A và B cùng source commit, build khác thời điểm có thể nhận base/dependency/toolchain khác hoặc metadata khác.

### 2.3. Sơ đồ tốt: giữ định danh xuyên suốt

~~~mermaid
flowchart LR
    SRC["Protected commit"]
    BUILD["Trusted build"]
    D["Candidate digest D"]
    SCAN["SBOM, scan, test, ký/attest"]
    STG["Staging chạy D"]
    PROM["Approval/promotion D"]
    PROD["Production chạy D"]
    SRC --> BUILD --> D --> SCAN --> STG --> PROM --> PROD
~~~

Mô hình này giúp **ràng buộc chứng cứ kiểm thử với artifact cụ thể**. Nếu promotion copy byte-identical manifest trong cùng kiểu representation, digest có thể giữ nguyên; nếu copy giữa registry làm **rewrite manifest**, đổi media type, annotations, index hoặc mô tả platform, target digest có thể khác. Khi đó phải **verify mapping nguồn → đích**, bảo toàn hoặc tái phát hành attestations ký cho đúng subject và áp lại policy; không khẳng định digest luôn giống qua mọi công cụ.

### 2.4. OCI multi-platform: index và child manifests

Một tag có thể trỏ đến **OCI image index** (hoặc Docker manifest list) gồm nhiều child manifest cho `linux/amd64`, `linux/arm64`, v.v. Phải ghi rõ:

- Index digest của artifact đa nền tảng.
- Child manifest digest nào chạy trên kiến trúc node cụ thể.
- SBOM/scan/provenance/signature được tạo cho **index**, **child manifest**, hay cả hai.
- Release policy và admission verify đúng subject/platform.
- Khi replicate/promote, tập child manifests và referrers/attestations vẫn đầy đủ.

Không quét mỗi `amd64` rồi kết luận toàn bộ index `arm64` đã qua chính sách. Với registry mirror, một index tham chiếu child manifest không tồn tại ở đích có thể làm Pod pull lỗi dù tag vẫn resolve.

### 2.5. Tag bất biến và tag kênh phát hành

Một tổ chức có thể dùng cả hai:

- **Immutable release tag** như `1.8.3`, bị registry policy cấm overwrite sau publish.
- **Channel tag** như `staging` hay `stable` để con người nhận diện luồng phân phối, được phép di chuyển theo thủ tục.

**Kubernetes production nên triển khai bằng digest được approve**, hoặc cơ chế admission pin/digest-verification tương đương đã được kiểm chứng; không dựa chỉ vào tag kênh mutable. Bật tag immutability cho protected tags là kiểm soát bổ trợ hữu ích nhưng không thay chữ ký, digest và quyền publish.

## 3. Vì sao “build once, promote same artifact” quan trọng?

### 3.1. Đường tin cậy và bằng chứng

~~~mermaid
flowchart TD
    S["Source commit + dependency lockfiles"]
    B["Isolated trusted builder"]
    I["Immutable candidate image digest"]
    V["SBOM/CVE/secret scan + provenance"]
    T["Integration/staging tests trên candidate"]
    A{"Release gates + approval PASS?"}
    Q["Quarantine/block, khắc phục"]
    P["Promote verified artifact"]
    D["Production deploy approved digest"]
    R["Runtime inventory/monitoring"]
    S --> B --> I --> V --> T --> A
    A -->|Không| Q
    A -->|Có| P --> D --> R
~~~

**Build once** ở đây nghĩa là xây một artifact release-candidate có danh tính cố định, test chính artifact đó rồi promote; không đòi ép local dev tooling và production runtime thành một image duy nhất. Release candidates từ các commits khác nhau đương nhiên sẽ được build lại. Khi cần sửa CVE, tạo **digest mới** rồi thực hiện lại gates.

### 3.2. Vì sao rebuild riêng mỗi môi trường có thể gây drift?

Nếu mỗi môi trường chạy `docker build` một lần với source commit giống nhau:

- `FROM some-base:latest` có thể resolve digest khác.
- Package manager có thể tải phiên bản mới vì không lock dependency/snapshot.
- Các builder/frontend/compiler khác phiên bản hoặc platform.
- Build args/env làm output khác, nhất là khi đưa `ENVIRONMENT=prod` vào build.
- Cache/proxy/mirror hoặc timestamp có thể ảnh hưởng artifact.
- Script release có thể dùng context sai hoặc nhận PR changes.

Ngay cả **sau khi khóa dependencies**, build byte-for-byte reproducible vẫn là mục tiêu kỹ thuật riêng, không tự xảy ra. Promote artifact đã test giúp loại một lớp bất định giữa test và deploy.

### 3.3. Điều gì nên khác giữa môi trường?

**Thường không nên khác trong application runtime image:** business code, thư viện, binary, hệ điều hành base, phiên bản dependencies, executable entrypoint cho cùng một release.

**Nên được cấu hình ngoài image theo môi trường:** endpoint database/API, logging/metrics level, feature flags có kiểm soát, số replicas/resources, NetworkPolicy, Secrets, ServiceAccount/RBAC, certificate/trust store do platform quản lý, storage class, domain và ingress.

| Mục | Nếu bake vào image cho từng môi trường | Phương án thường tốt hơn |
| --- | --- | --- |
| Database URL | Tạo các digests khác và nguy cơ lộ thông tin | ConfigMap/Env/Secret reference theo sensitivity |
| API token/SSH key/password | Có thể bị lưu trong layer/image history/registry | Runtime Secret/workload identity hoặc build secret nếu chỉ cần trong build |
| Feature flags | Build lại và gây drift giữa staging/prod | Protected runtime config, kiểm soát thay đổi |
| Log verbosity | Dễ vô tình bật debug trên production | Config điều khiển và audit |
| Replicas/CPU/memory | Không thuộc image artifact | Kubernetes Deployment/Helm values |
| Debugger/shell | Tăng attack surface runtime production | Debug image/công cụ riêng được kiểm soát |
| TLS CA/certificates | Có phần có thể cần trong image, phần runtime thường cần rotate | Dùng trust bundle/version được quản lý; chứng minh chính sách và test |

Không phải mọi app đều hỗ trợ external configuration tốt: nếu bắt buộc compile-time feature khác cho từng environment, đó là **biến thể artifact khác**, phải scan/test/sign/approve độc lập và ghi rõ phạm vi.

### 3.4. Promotion là một hành động có quyền riêng

Một pipeline có thể build, scan và ký image ở repository ứng viên nhưng **không có quyền xuất bản production**. Promotion chỉ được thực hiện bởi release controller/service account có quyền hẹp, sau khi xác nhận:

1. Candidate digest là artifact trusted builder đã tạo.
2. Source commit/tag đạt branch/release protection.
3. SBOM, CVE scans, license/secrets checks và test results đạt policy với **cùng subject digest**.
4. Staging sử dụng chính candidate đó và kết quả kiểm thử tương ứng.
5. Approval/change ticket đáp ứng chính sách tổ chức.
6. Chữ ký/provenance và target registry representation được bảo toàn hoặc xác minh lại.
7. Audit record ghi **ai promote, từ đâu sang đâu, khi nào và digest nào**.

Không dùng “tạo tag `prod`” như bằng chứng approval; tag là một thao tác kỹ thuật, approval phải được kiểm chứng bởi cơ chế độc lập.

## 4. Ranh giới bảo mật từ pull request đến registry sản xuất

### 4.1. Các actor và trust tier

| Actor | Mức tin cậy điển hình | Quyền nên có |
| --- | --- | --- |
| Developer cá nhân | Chỉ image dev hoặc repo được giao | `pull` base và `push` dev namespace theo chính sách; không push prod |
| Fork/PR job | Untrusted source chưa review | Không giữ signing/prod secrets; cache/image ephemeral có quyền giới hạn |
| Protected CI builder | Trusted build workflow cho commit đã duyệt | `pull` base; `push` **candidate**; không tự promote prod nếu phân quyền tách |
| Security scanning service | Dịch vụ đánh giá artifact | `pull` candidate/final; write report theo policy, không sửa image |
| Release controller | Quyết định promote có kiểm soát | `read` candidate, `write` approved repo hoặc promotion API; audit |
| Staging deploy service | Deploy ứng viên vào pre-prod | `pull` candidate/approved theo quy trình; không publish |
| Production node/kubelet | Tải approved images | `pull` approved repo, **không có push/delete** |
| Registry administrator | Quản trị registry | Có quyền rộng, bắt buộc kiểm soát đặc biệt và audit |
| Incident responder | Xử lý compromise | Quyền emergency có thời hạn, break-glass audit và phê duyệt |

Quyền phải được xác minh theo **effective permissions**, gồm nhóm/role inheritance và token scope, không chỉ mô tả trong sơ đồ tổ chức.

### 4.2. Trust boundary không chỉ ở registry

~~~mermaid
flowchart LR
    PR["PR/fork untrusted"]
    PRCI["PR runner, no prod creds"]
    PRR["Ephemeral PR repo/cache"]
    SRC["Protected source"]
    TCI["Trusted CI builder"]
    CAND["Candidate repo"]
    GATE["Verifier + approval"]
    APP["Approved prod repo"]
    KUBE["Prod cluster pull-only"]
    PR --> PRCI --> PRR
    SRC --> TCI --> CAND --> GATE --> APP --> KUBE
    PRR -. "Không được promote trực tiếp" .-> APP
~~~

Ngay cả khi dev và prod repositories khác nhau, sự cô lập vẫn mất ý nghĩa nếu:

- PR job có registry token cho phép push `approved/*`.
- PR code có thể sửa trusted release workflow và đọc signing key.
- Self-hosted runner/BuildKit daemon được chia sẻ với production release và actor untrusted có quyền vào Docker socket.
- Một service account production có wildcard quyền mọi repository.
- Registry admin account được dùng làm `imagePullSecret` ở cluster.
- Chính sách admission chỉ nhìn tag tên `prod` chứ không xác minh signer/digest.

### 4.3. “Ai được thay đổi source” khác “ai được phát hành artifact”

Branch protection, code review và CI test giúp kiểm soát source, nhưng **quyền publish registry** vẫn phải bị giới hạn riêng. Ngược lại, một người có quyền push registry image không nhất thiết có quyền sửa source commit nhưng vẫn có thể thay tag/manifest nếu registry policy cho phép.

Một đường tin cậy cần ràng buộc ba chủ thể:

1. **Source authority:** commit nào được phép trở thành release candidate?
2. **Builder identity:** CI/builder nào được phép tạo ra artifact và provenance?
3. **Release authority:** principal nào được phép promote artifact sang vùng production?

Không nên hợp nhất cả ba trong một PAT/token dài hạn chia sẻ giữa developer, PR và CI.

## 5. Ma trận IAM/RBAC cho registry: ai được pull, push, xóa và promote?

### 5.1. Các hành động phải tách biệt

Các registry có tên quyền khác nhau, nhưng về mặt thiết kế nên tách:

- **Pull/read:** tải manifest, config, layers và metadata; có thể làm lộ code hoặc intermediate artifacts nếu repository chứa dữ liệu nội bộ.
- **Push/write:** đăng manifest/layer/tag mới, có thể thay artifact mà consumer của tag nhìn thấy.
- **Delete/retention change:** xóa tag/object hoặc đổi lifecycle; ảnh hưởng availability và khả năng forensic/rollback.
- **Tag mutation:** đổi tag đang trỏ tới digest nào; quyền này rất nhạy cảm với `stable`/`prod`.
- **Promotion/replication:** di chuyển hoặc sao chép artifact qua trust zone; cần quyết định phê duyệt riêng.
- **Manage IAM/policy/webhooks:** thay người được truy cập, registry endpoint và cơ chế bảo vệ; thường quan trọng không kém `push`.
- **Signature/attestation publication:** tạo/đăng bằng chứng gắn artifact; không mặc định mọi `push` đều có quyền tạo bằng chứng đáng tin.

Các hành động cụ thể có thể không phải là quyền nguyên tử trong mọi registry. Ví dụ API push/tag/delete có thể nằm dưới một role tổng hợp; hãy dùng **repository/project policy, trusted service identity và approval workflow** để đạt hiệu quả tương đương.

### 5.2. Mẫu ma trận quyền

| Principal | `dev/*` | `pr/*` | `candidates/*` | `approved/*` | Delete/Policy |
| --- | --- | --- | --- | --- | --- |
| Developer | Pull, push có phạm vi | Không nhất thiết | Pull giới hạn khi cần | Pull nếu được phép | Không có |
| Untrusted PR CI | Pull base/sanitized; không push dev của người khác | Push ephemeral per-PR nếu chính sách cho phép | **Không ghi** | **Không ghi**, thậm chí có thể không đọc | Không có |
| Trusted build CI | Pull | Không cần write | Push candidate phiên bản của build | **Không push** | Không có |
| Scanner/SBOM service | Pull khi cần | Pull nếu scan PR | Pull | Pull | Không có |
| Release promotion service | Pull khi cần | Không cần | Pull candidate đã approve | Push/promote theo subject đã phê duyệt | Không quản trị IAM |
| Staging runtime | Pull được phép | Không | Pull candidate hoặc approved | Pull nếu test bản đã phê duyệt | Không có |
| Production kubelet | Không | Không | Thường không | **Pull only** | Không có |
| Registry admin/break-glass | Theo quyền được quản lý | Theo quyền được quản lý | Theo quyền được quản lý | Quyền emergency có kiểm soát | Tách và audit |

Đây là **policy đề xuất**, không phải trạng thái một hệ thống cụ thể. Với registry có ACL theo project, việc gán wildcard `*` cho một robot account dùng cả PR và production có thể phá toàn bộ ma trận.

### 5.3. Service identity và token ngắn hạn

Ưu tiên dùng **OIDC/workload identity federation** hoặc cơ chế federation phù hợp để CI nhận credential registry **ngắn hạn, scope đúng job/repository**, thay vì đặt một password admin dài hạn trong secrets dùng chung.

Một thiết kế:

1. CI phát hành một identity assertion có audience/issuer phù hợp.
2. Identity provider/registry trao credential cho **trusted job cụ thể**, dựa trên repo, protected ref, environment và workflow identity.
3. PR jobs chưa tin cậy không đáp ứng điều kiện cấp token release.
4. Candidate builder chỉ có quyền push candidate repo.
5. Promotion controller là principal khác, chỉ có quyền write approved repo sau gates.
6. Token hết hạn và có audit; khi lộ hoặc workflow đổi có thể revoke/reset trust.

Không phải registry nào hỗ trợ federation trực tiếp. Nếu phải dùng robot token, giới hạn scope, expiry, lưu trong secret manager, rotate thường xuyên, hạn chế egress và kiểm tra log để không in token.

### 5.4. Production pull credential phải là quyền đọc

Production cluster cần tải image chứ không nên có quyền tạo hoặc xóa image trong registry. Vì vậy:

- `imagePullSecrets` nên chứa credential **chỉ pull** từ approved repo tương ứng.
- Không dùng registry admin password trong namespace Secret.
- Không tái sử dụng signing/push token làm pull secret.
- Mỗi namespace/team có quyền pull đúng repository được phép, theo mô hình platform.
- Khi có node/workload identity tích hợp registry, có thể tránh lưu static pull secret nhưng vẫn phải review phạm vi IAM.
- Kiểm tra rotation và hành vi khi credential hết hạn; tránh tạo outage pull trong rollout.

Quyền pull cũng không phải “vô hại”: một repository private chứa mã nguồn hoặc layer nhạy cảm vẫn có yêu cầu phân quyền đọc và audit.

### 5.5. Registry robot account không được thay quyền ứng dụng

Một Pod có `imagePullSecret` chỉ cần token để kubelet/CRI **tải image**. Ứng dụng bên trong container cần một identity riêng (ServiceAccount/cloud workload identity) nếu gọi API nghiệp vụ. Không đưa registry push credentials vào `ENV`/Secret mount của ứng dụng.

Khi attacker có code execution trong Pod, token cloud hoặc Secret mà Pod có thể đọc sẽ quyết định một phần hậu quả. Giảm quyền registry ở **build/deploy** và giảm quyền runtime ở **Pod/Kubernetes** là hai lớp phòng thủ bổ sung.

## 6. Quy ước repository, tag, digest và metadata theo môi trường

### 6.1. Đặt tên để truy vết, không để cấp quyền

Một quy ước minh họa:

~~~text
registry.example.test/dev/orders-api:branch-feature-a-<SHORT_SHA>
registry.example.test/pr/orders-api:pr-1842-<SHORT_SHA>
registry.example.test/candidates/orders-api:commit-<FULL_SHA>
registry.example.test/approved/orders-api:1.8.3
registry.example.test/approved/orders-api@sha256:<APPROVED_INDEX_DIGEST>
~~~

Ví dụ không đại diện cho syntax hoặc limit tag của mọi provider; ở nhiều registry tag không thể chứa một số ký tự. Quan trọng:

- **Commit SHA** giúp truy vết source, **không thay digest của image**.
- **Tag** là alias, có thể bị thay đổi nếu backend/policy cho phép.
- **Digest** là định danh content; cần verify publisher và approval trước khi deploy.
- **Release version** là thông tin semantic, không tự chứng minh artifact đã được test.
- **Environment name** gắn với quy trình và phân quyền, không phải chứng cứ an toàn.

### 6.2. Không dùng một tag `latest` cho toàn bộ vòng đời

Anti-pattern:

~~~text
Tất cả jobs đều push registry.example.test/orders:latest
Dev pull latest
Staging pull latest
Prod pull latest
=> Không rõ cùng lúc ba môi trường nhận digest nào.
~~~

Hậu quả có thể gồm:

- Staging đã PASS nhưng latest sau đó bị dev job overwrite.
- Prod node mới pull digest mới còn node cũ dùng cache/digest cũ.
- Rollback không có bản ghi digest đã được duyệt.
- Scanner results gắn nhầm tag theo thời điểm.
- Incident response không biết artifact nào đã được người dùng truy cập.

**Khắc phục:** tách repositories/IAM, triển khai bằng approved digest, immutable release metadata và audit lịch sử refs. Có thể giữ `latest` cho tiện local development, nhưng không dùng nó như bản sắc release.

### 6.3. Immutability và protected refs

Nếu registry hỗ trợ tag immutability:

1. Cấm overwrite release tag `1.8.3` và tags thuộc release namespace.
2. Chỉ release controller được đăng manifest mới sang protected project.
3. Cấm delete theo quyền mặc định; tách thao tác cleanup có approval.
4. Audit ai thử overwrite hoặc thay policy.
5. Khi cần sửa lỗi, tạo **version/digest mới**, không lén đổi nội dung của `1.8.3`.

Immutability của tag vẫn có giới hạn: admin có thể thay policy/xóa repository; signature/trust và registry governance vẫn cần thiết. Một digest có thể không còn pull được khi object bị xóa/retention làm mất, nên **availability và retention** là một phần của thiết kế release.

### 6.4. Labels và annotations không phải bằng chứng cryptographic

Image có thể mang labels như:

~~~dockerfile
# Chỉ là metadata minh họa, không chứa secrets.
LABEL org.opencontainers.image.source="https://git.example.test/team/orders-api"
LABEL org.opencontainers.image.revision="<FULL_COMMIT_SHA>"
LABEL org.opencontainers.image.version="1.8.3"
~~~

Labels hỗ trợ tra cứu nhưng **người build image có thể tự đặt bất kỳ giá trị nào**. Không coi một label “`approved=true`” là đủ để deploy. Cần trusted provenance/attestation được verify, policy signer và mối quan hệ tới đúng subject digest.

### 6.5. Một bản danh mục phát hành tối thiểu

| Trường | Ví dụ minh họa |
| --- | --- |
| Product/team | `orders-api` / nhóm Orders |
| Source commit | `<FULL_SHA>` từ protected source |
| Builder identity | Trusted workflow + run ID |
| Artifact source | `candidates/orders-api@sha256:<SOURCE_DIGEST>` |
| Target artifact | `approved/orders-api@sha256:<TARGET_DIGEST>` |
| Platform scope | Index + child manifests `amd64`/`arm64` |
| SBOM/scan | Subject digests, scanner DB timestamp, policies |
| Signature/provenance | Issuer/signer identity, policy result |
| Tests | Test run, staging imageID/digest, approval |
| Promotion | Promotion actor, timestamp, source→target digest mapping |
| Deployment | Environment/cluster, controller, running digests |
| Rollback target | Previous approved digest và điều kiện dùng |

Đừng copy secrets hoặc raw sensitive logs vào metadata. Lưu liên kết tới evidence trong hệ thống có phân quyền.

## 7. Pipeline an toàn từ developer image tới production artifact

### 7.1. Luồng CI/CD theo trust tier

~~~mermaid
flowchart TD
    DEV["Developer branch, local images"]
    PR["PR/fork checks: untrusted"]
    REVIEW["Protected merge + source review"]
    BUILD["Trusted builder + approved bases"]
    C["Candidate digest D"]
    V["SBOM, CVE/secret scan, provenance"]
    TEST["Integration/UAT/staging chạy D"]
    AP{"Approval gates PASS?"}
    NO["Block/quarantine/remediate"]
    PROM["Release controller promotes D"]
    PROD["Prod pulls approved digest"]
    OBS["Monitor runtime imageID + drift"]
    DEV --> PR --> REVIEW --> BUILD --> C --> V --> TEST --> AP
    AP -->|Không| NO
    AP -->|Có| PROM --> PROD --> OBS
~~~

Điều kiện an toàn:

- PR jobs không có secrets sản xuất hay quyền ký/push approved registry.
- Trusted builder chạy đúng source commit đã duyệt và pin base/dependencies theo policy.
- Candidate là một digest rõ ràng, có SBOM/scan/attestation riêng.
- Staging triển khai **candidate digest thực tế** và lưu bằng chứng từ kubelet/runtime.
- Release controller xác thực đủ policy trước khi promote.
- Production chỉ pull approved artifacts, admission từ chối image không được xác minh.
- Sau deploy tiếp tục re-scan theo advisory mới và phát hiện drift.

### 7.2. Build candidate có định danh rõ

Trong môi trường trusted CI, một lệnh `buildx` có thể tương tự:

~~~sh
# CHỈ MẪU: registry, tag, base refs và commit phải được CI đáng tin cung cấp.
# Không chạy với credentials hoặc registry production thật trong bài lab.
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --build-arg BASE_IMAGE="$APPROVED_BASE_DIGEST_REF" \
  --tag "registry.example.test/candidates/orders-api:commit-$GIT_SHA" \
  --provenance=true \
  --sbom=true \
  --push .
~~~

Đoạn trên phụ thuộc phiên bản Buildx/BuildKit, builder multi-platform và chức năng attestation. `--provenance`/`--sbom` có thể sinh attestations theo mức công cụ hỗ trợ, **không thay verify trusted publisher, vulnerability scanning hay release policy**. Phải kiểm tra attestation được lưu/tìm thấy và subject digest đúng, thay vì chỉ tin flag CLI.

Nếu build không deterministic, bản copy/promote của **đúng candidate** càng quan trọng. Không build lại production với tag base khác rồi tái sử dụng bằng chứng test của candidate cũ.

### 7.3. Kiểm tra candidate: đừng chỉ test tag

Một test job có thể nhận `CANDIDATE_DIGEST_REF` được trusted pipeline xuất ra, ví dụ:

~~~text
release manifest:
  source_commit: <FULL_SHA>
  candidate_ref: registry.example.test/candidates/orders-api@sha256:<DIGEST>
  target_platforms: [linux/amd64, linux/arm64]
  scan_subject: sha256:<DIGEST_OR_CHILD_SUBJECTS>
  test_subject: sha256:<DIGEST>
  policy_status: pending
~~~

Đây là **pseudo-YAML metadata**, không phải một format chính thức. Các records phải được tạo từ image registry/builder đáng tin, không từ input mà PR tự kiểm soát. Sau test, ghi artifact identity từ runtime thực và so sánh với digest được đề nghị.

### 7.4. Promotion có thể cùng registry hoặc cross-registry

**Cùng registry:** có thể dùng registry API/copy/promote để đưa manifest/layers từ candidate project sang approved project. Nếu tool bảo toàn bytes OCI manifest và index, digest có thể giữ nguyên; không mặc định copy lúc nào cũng byte-identical.

**Khác registry:** có thể sao chép qua tool hỗ trợ OCI, nhưng phải kiểm tra media types, index/platforms, layer availability, referrers/signatures/attestations và target digest. Một tool chuyển đổi manifest có thể làm đổi digest dù file trong layer không đổi.

Ví dụ thao tác kiểu công cụ registry copy chỉ nhằm mô tả ý định:

~~~text
source = registry.example.test/candidates/orders-api@sha256:<SOURCE_DIGEST>
target = registry.example.test/approved/orders-api:<IMMUTABLE_RELEASE_TAG>

promotion step:
  verify source digest + policy
  copy by digest through approved tool
  inspect target manifest/index and layers
  verify target digest, signatures/attestations, SBOM scope
  publish signed release decision
~~~

Không dùng lệnh tag/push thủ công từ laptop developer để vượt approval. Khi copy tạo target digest mới, **record mapping nguồn/đích và ký hoặc attest đúng subject mới**; không tuyên bố signature trên source digest tự động bao phủ một manifest target khác.

### 7.5. Approval và separation of duties

Nếu nguy cơ cao, người build artifact không nên một mình có quyền sửa policy, bỏ scan, ký rồi promote. Có thể tách:

- **Developer:** tạo PR và xem kết quả test.
- **Trusted CI:** tạo candidate và bằng chứng.
- **Security policy:** đánh giá vulnerability, provenance, license và exceptions.
- **Release approver/controller:** quyết định promote.
- **Production deploy controller:** chỉ triển khai digest đã được duyệt.

Không nhất thiết mỗi bước phải có một người bấm nút; **tự động hóa cũng có thể thực hiện separation of duties** nếu identity, quyền, policy và audit được tách.

### 7.6. Rollback là một release action, không phải đổi tag âm thầm

Khi bản mới gây lỗi:

1. Xác định previous **approved digest** (không đoán từ tag cũ).
2. Kiểm tra artifact còn trong registry và vẫn đạt chính sách an toàn hiện hành; một digest cũ có thể chứa CVE nghiêm trọng mới phát hiện.
3. Lấy approval rollback theo mức ảnh hưởng và rủi ro.
4. Deploy chính digest rollback đã ghi, quan sát health/canary.
5. Cập nhật release record, lý do và thời điểm.

Không ghi đè tag `1.8.3` để “quay ngược” sang bytes khác rồi làm mất lịch sử. Nếu dùng channel tag phục vụ con người, di chuyển nó phải có audit và không thay deployment digest.

## 8. Tách cấu hình môi trường khỏi nội dung image

### 8.1. Cấu hình runtime là một trục độc lập

Một artifact `orders-api@sha256:D` có thể chạy tại:

- **Staging:** database test, domain staging, secrets test, dữ liệu giả, quyền API hạn chế.
- **Production:** database production, domain thật, workload identity production và NetworkPolicy khác.

Image **giữ nguyên D** nhưng Kubernetes manifests/Secrets/ConfigMaps và cloud IAM được phân quyền theo environment. Thử nghiệm staging nên càng gần production về feature flags và topology càng tốt, nhưng **không dùng production credentials/dữ liệu thật** chỉ để tạo sự tương đồng.

### 8.2. Mẫu Deployment: cùng artifact, khác env config

~~~yaml
# MẪU: áp dụng cho mỗi namespace với ConfigMap/Secret riêng,
# không triển khai nguyên trạng khi digest còn placeholder.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: staging
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: registry.example.test/approved/orders-api@sha256:<APPROVED_DIGEST>
          imagePullPolicy: IfNotPresent
          env:
            - name: APP_ENV
              value: staging
            - name: DB_ENDPOINT
              valueFrom:
                configMapKeyRef:
                  name: orders-config
                  key: dbEndpoint
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db-secret
                  key: password
          securityContext:
            privileged: false
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          ports:
            - containerPort: 8080
~~~

Để triển khai production, đổi **namespace, ConfigMap/Secret references, ServiceAccount và các runtime settings** theo quy trình, còn **image digest phải đúng candidate được approve**. `IfNotPresent` với digest cho phép reuse local content nếu có; khi container được tạo bằng đúng digest, đó là một content reference. `Always` buộc kubelet cố resolve/pull theo semantics runtime nhưng không thay policy về origin/signature hay việc restart để cập nhật Pod. **Không dùng `imagePullPolicy: Always` như thay thế digest pinning.**

Lưu ý: ví dụ chưa bao gồm resource requests/limits, tmpfs hoặc volume cần nếu app thật phải ghi trên rootfs read-only. App production cũng cần test TLS/CA, identity, network permissions và credential rotation.

### 8.3. Không dùng build ARG/ENV để đưa secret production vào image

~~~dockerfile
# KHÔNG DÙNG với secret thật.
ARG DB_PASSWORD
ENV DB_PASSWORD=some-production-password
~~~

Build args và image env/config có thể xuất hiện trong history, metadata, output và logs. Dữ liệu được copy trong build layers có thể tồn tại ngay cả khi xóa ở bước sau. **Secret production phải được cấp cho runtime** qua cơ chế có kiểm soát (Secret store, workload identity, mounted credentials), không được bake vào image làm một “prod build”.

Nếu build cần truy cập private dependency, dùng BuildKit secret/SSH mounts phù hợp, credential read-only scope hẹp, và kiểm tra build script không in/copy secret vào layer/cache. Secret build **khác secret runtime**, không dùng một key production cho cả hai.

### 8.4. Đề phòng config drift dù image giống nhau

Cùng artifact không bảo đảm staging giống production:

| Điểm khác | Hậu quả có thể xảy ra | Biện pháp |
| --- | --- | --- |
| Feature flag staging khác prod | Code path chưa được test nhưng lại bật ở prod | Protected flags, test matrix, drift detection |
| DB engine/version/schema khác | Runtime lỗi hoặc permission không đúng | Compatibility tests, migration plan |
| Secrets/RBAC prod quyền rộng hơn | Blast radius sau exploit lớn hơn | Least privilege và security review theo environment |
| NetworkPolicy prod khác | Endpoint/egress phơi lộ khác | Policy-as-Code, admission và enforcement checks |
| Volumes/file ownership khác | Non-root app lỗi hoặc dữ liệu nhạy cảm lộ | Storage ACL/`fsGroup` validation |
| Certificate trust bundle khác | TLS handshake lỗi hoặc insecure fallback | CA lifecycle, không tắt certificate validation |
| Node CPU architecture khác | Image thiếu child manifest hoặc ABI mismatch | Test/scan các target platforms |

Tách image và cấu hình có nghĩa là **quản trị hai mặt độc lập**: artifact consistency và environment correctness. Cả hai phải có bằng chứng.

## 9. Kubernetes: triển khai đúng artifact và ngăn image chưa duyệt

### 9.1. Cần kiểm tra những lớp nào?

| Lớp | Bằng chứng | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| GitOps/manifest desired state | Image ref (ưu tiên digest), chart/overlay revision | Git ghi tag mutable, thực tế artifact trôi |
| Admission policy | Allowed registry, trusted signer, digest rule, exceptions | Một namespace có thể deploy image dev |
| Pod spec hiệu lực | Image ref sau Helm/Kustomize/mutating webhook | Manifest trong Git khác Pod được tạo |
| Kubelet/container runtime | Container imageID/digest thực | Nodes chạy artifact khác dự kiến |
| Registry authentication | `imagePullSecrets`/node identity với scope đúng | Pull lỗi hoặc credential lộ quyền push |
| Runtime security | UID, capabilities, seccomp, LSM, mounts, RBAC | Image đã duyệt nhưng quyền chạy quá rộng |
| Monitoring/inventory | Digest → namespace/Pod/node/workload owner | Không truy được blast radius khi có CVE |

Một image đã có chữ ký hợp lệ vẫn có thể bị sử dụng sai nếu Pod được cấp hostPath/runtime socket hoặc secrets quá rộng. Image registry security và runtime Pod security **bổ sung**, không thay nhau.

### 9.2. Namespace và imagePullSecrets

Một namespace production có thể được cấp quyền pull chỉ vùng approved:

~~~yaml
# MẪU: ServiceAccount cho workload production, pull Secret đã được tạo
# bởi platform qua quy trình quản trị, không chứa dữ liệu credential trong Git.
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
automountServiceAccountToken: false
imagePullSecrets:
  - name: approved-registry-pull
~~~

**Giới hạn:** Secret `approved-registry-pull` phải được platform provision có scope read-only và rotation; bản thân ServiceAccount không xác nhận token registry có quyền nào. `automountServiceAccountToken: false` liên quan token gọi Kubernetes API, **không tự thay** cơ chế kubelet dùng `imagePullSecrets`. Workload có thể cần ServiceAccount token cho chức năng hợp lệ, khi đó cấp riêng và giữ RBAC tối thiểu.

Nếu dùng node identity/credential provider thay pull Secret, phải review trust mapping tới repo/registry và đảm bảo production node không có push permission.

### 9.3. Image policy trong admission

Một policy sản xuất có thể yêu cầu:

1. Repository/image nguồn chỉ thuộc approved registry/project.
2. Image ref dùng digest và target platform phù hợp.
3. Signature/provenance được verify với **trusted builder/release identity**, issuer/subject đúng.
4. SBOM/scan/approval attestation phù hợp final digest, còn hiệu lực theo policy.
5. Không cho phép tag dev/PR, public image chưa verify, hoặc exception không có expiry.
6. Pod runtime thỏa baseline non-root, seccomp, capabilities và hostPath restrictions.

Tùy sản phẩm, admission có thể kiểm tra registry, cosign signatures, attestations và policy qua controller như Kyverno, Gatekeeper cùng các integrations, nhưng **không phải mọi controller hỗ trợ mọi loại OCI subject/referrer hay policy cùng semantics**. Phải kiểm tra version, failure behavior (`fail-open`/`fail-closed`), khả năng truy cập registry và test enforcement ở cluster.

**Không tự mặc định** tag `approved` có chữ “approved” là PASS: kiểm tra artifact digest và attestation subject thực.

### 9.4. Kiểm tra Pod đang chạy (read-only)

Trong namespace được ủy quyền:

~~~sh
# Chỉ quan sát metadata, không in Secrets và không làm thay đổi Deployment.
kubectl -n production get deployment orders-api \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Kiểm tra references và imageID do kubelet/container runtime báo.
kubectl -n production get pods -l app=orders-api \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image,IMAGEID:.status.containerStatuses[*].imageID'
~~~

Ý nghĩa:

- `spec.containers[*].image` là **desired reference** mà Pod yêu cầu.
- `status.containerStatuses[*].imageID` là dữ liệu từ kubelet/runtime, có thể biểu diễn URI/digest theo cách implement khác nhau.
- Với OCI index multi-platform, imageID có thể gắn child manifest; phải đối chiếu đúng nền tảng với index được duyệt.
- Nếu Pod chưa ready hoặc container chưa tạo, status/imageID có thể trống; đó không phải một artifact mới.

Không đưa raw output hoặc Secret values vào ticket công khai nếu chứa thông tin nhạy cảm. Khi có nhiều replicas/canary, kiểm tra **tất cả Pod liên quan**.

### 9.5. `imagePullPolicy` không thay bất biến của image

- `IfNotPresent` có thể dùng image local trong node khi reference được thỏa; với digest, runtime vẫn có identity ràng buộc nội dung.
- `Always` yêu cầu kiểm tra/pull theo semantics của kubelet/registry khi start container; **không tự động restart Pod** khi registry tag đổi.
- `Never` không pull và phụ thuộc image local; dùng thiếu kiểm soát có thể gây drift trong các môi trường quản trị node không đồng nhất.

Nếu manifest chỉ dùng tag mutable, `Always` có thể khiến các Pod được tạo tại hai thời điểm chạy hai digest khác nhau. Vì thế vẫn nên pin approved digest và verify running imageID.

### 9.6. GitOps và admission không tự hòa giải mọi drift

Một GitOps controller có thể liên tục reconcile manifest, nhưng:

- Nếu Git chứa tag mutable thì reconciliation không chứng minh artifact content cố định.
- Nếu Registry image bị xóa, Pod mới có thể pull fail dù Git không đổi.
- Nếu admission chỉ áp cho newly created Pods, Pod cũ có thể tồn tại từ trước policy.
- Nếu webhook fail-open, Pod có thể lọt qua khi verifier không kết nối được.
- Nếu Helm/Kustomize overlays cho production override image ref, review phải xem rendered manifest.

Nên lưu **rendered intended state + actual runtime evidence**, không chỉ source YAML.

## 10. Gắn SBOM, vulnerability scan, chữ ký và provenance vào artifact đúng môi trường

### 10.1. Bốn câu hỏi phải có câu trả lời khác nhau

| Kiểm chứng | Câu hỏi | Không tự chứng minh |
| --- | --- | --- |
| **SBOM** | Artifact chứa những components nào theo tool/scope? | Mọi components đều an toàn hoặc không có lỗ hổng |
| **Vulnerability scan** | Ở thời điểm T, DB/advisory tìm những CVE gì trong digest D? | D đã được release approve hoặc không có exploit path |
| **Signature** | Signer nào xác nhận bytes/subject digest nào? | Signer đáng tin nếu chưa verify identity/trust policy |
| **Provenance/attestation** | Source, builder và build materials nào được khai báo, theo format? | Mọi input/cache record đều được ghi đầy đủ; mọi kiểm thử đều PASS |

Để một artifact production đáng tin, phải xem **chứng cứ đúng subject digest**, signer/issuer thuộc trust policy, scan/test scope phù hợp platform và approval được tạo bởi trusted workflow.

### 10.2. Dùng chữ ký đúng mục đích

Ví dụ lệnh ký theo một workflow sử dụng cosign (chỉ dùng trên registry/artifact được phép):

~~~sh
# MẪU: signer phải là trusted release identity, không phải developer PR job.
# Không chạy khi chưa có identity, policy và subject digest thật.
cosign sign \
  "registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>"
~~~

Việc công cụ chấp nhận lệnh ký **không có nghĩa artifact đã qua scan/test**. Nếu policy của tổ chức ký candidate trước promote, cần xác định chữ ký có còn áp cho target digest hay không; nếu target manifest digest đổi phải **verify/re-sign/attest subject mới** theo workflow. Không mang private key sản xuất vào PR runner hay layer build.

### 10.3. Kiểm tra chữ ký và issuer

Khi dùng keyless signing/Sigstore hoặc key-based signing, bản xác minh phải đảm bảo **đúng trust root, issuer/identity hoặc public key được duyệt**, không chỉ thấy “có một chữ ký”:

~~~sh
# CÚ PHÁP MINH HỌA với keyless identity; thay policy values thực.
cosign verify \
  --certificate-identity "<APPROVED_WORKFLOW_IDENTITY>" \
  --certificate-oidc-issuer "<APPROVED_OIDC_ISSUER>" \
  "registry.example.test/approved/orders-api@sha256:<FINAL_DIGEST>"
~~~

Option và hành vi có thể thay theo phiên bản cosign và cách ký; policy cần đối chiếu tài liệu/version của tool trong tổ chức. Nếu sử dụng khóa tĩnh, verify theo public key/trust store đã duyệt; quản lý rotate/revoke. **Không dùng** `--insecure-ignore-tlog`, `--allow-insecure-registry` hoặc tắt verification như cách làm cho pipeline PASS.

### 10.4. Chứng cứ phải được tạo bởi workflow đáng tin

Một contributor có thể tự thêm file `scan-passed.json` vào repository. Điều đó không chứng minh scan đã chạy trên artifact hiện tại. Pipeline release nên:

1. Quét candidate digest bằng job/service được bảo vệ.
2. Lưu tool/version, DB timestamp, policy version, scope và pass/fail.
3. Liên kết report/attestation tới **exact digest/platform**.
4. Chặn policy bypass từ PR scripts hoặc tags do untrusted actor kiểm soát.
5. Verify evidence **ở promotion/admission**, không chỉ tại lúc build.
6. Re-scan những image đang chạy khi advisory mới xuất hiện, kể cả image không rebuild.

### 10.5. Có cần ký index hay từng platform?

Một release multi-platform có thể có:

- Signature của **OCI index digest** cho tập các manifests.
- Signature/attestations cho **một hoặc nhiều child manifest digests**.
- SBOM cho từng platform hoặc index với mô tả coverage.

Phương án nào cũng cần diễn đạt policy consumer/admission sẽ verify **subject nào** và có bao phủ platform thực chạy không. Không mặc định signature index sẽ được mọi công cụ verify như child signature, hoặc scan trên một child đủ thay cho cả index.

### 10.6. SBOM và signature khi copy qua registry

Registry có thể lưu OCI referrers/attestations dưới hình thức riêng, signature artifacts hoặc tags tương ứng theo công cụ. Khi sao chép image qua registry/project:

- Xác nhận target manifest/index digest có đổi không.
- Kiểm tra child manifests/layers đầy đủ.
- Kiểm tra signatures, attestations và SBOM có được sao chép cùng hay chưa.
- Nếu target digest khác, tạo/verify attestations cho đúng target subject; duy trì source→target mapping.
- Kiểm tra release/admission policy tại đích, không chỉ ở nguồn.

Chỉ thấy image chạy được không chứng minh provenance và SBOM đã đi theo image.

## 11. Replication, mirrors và nhiều vùng triển khai

### 11.1. Vì sao production có thể dùng registry khác?

Các tổ chức có thể cần registry gần từng cluster/region, bản sao cho air-gapped network, tối ưu hiệu năng hoặc phân tách môi trường theo pháp lý. Khi đó **replicate artifact không được hiểu là tự approve artifact**.

Một luồng an toàn:

~~~mermaid
flowchart LR
    C["Candidate D + evidence"]
    G["Release verification/approval"]
    P["Primary approved registry"]
    M["Mirror/replica target"]
    V["Verify target digest/platform/referrers"]
    K["Production cluster"]
    C --> G --> P --> M --> V --> K
~~~

Mỗi target mirror/registry có IAM, TLS, retention và availability riêng. **Lỗi replication** có thể làm target thiếu layer, signature hoặc index manifest; chưa thể xem là release PASS cho khu vực đó.

### 11.2. Sao chép theo digest, không dùng tag mutable như nguồn sự thật

Ví dụ thao tác kiểu `skopeo`/`crane`/registry API nên được quản lý bởi release automation:

~~~text
Input:
  approved_source_ref = repo@sha256:<SOURCE_DIGEST>
  target_repo = registry-target.example.test/approved/orders-api
  release_tag = 1.8.3

Steps:
  verify source signer/provenance/scan/test
  transfer exact approved manifest/index and child descriptors
  verify target content and target manifest/index digest
  ensure required signatures/SBOM/attestations available at target
  record source digest -> target digest mapping
  approve target for deployment with applicable policy
~~~

Không áp một lệnh `docker tag` + `docker push` phổ thông để giả định luôn sao chép mọi child manifest của index và artifacts referrers. Các công cụ có khả năng khác nhau; phải kiểm tra preservation behavior theo version và flags.

### 11.3. Registry mirror caching không phải kênh phát hành

Một pull-through cache/mirror có thể tăng tốc tải base/images. Nhưng:

- Mirror nên kiểm chứng upstream TLS/identity và policy.
- Nếu upstream tag mutable, mirror có thể phục vụ content stale hoặc khác khi cache expiry.
- Mirror không nhất thiết sao chép chữ ký/attestations như release registry.
- Production cần pin digest và verify trust để không chỉ dựa vào tính nguyên vẹn kết nối tới mirror.
- Build cache registry và OCI image mirror có semantics khác nhau; không nhầm cache record thành artifact đã approved.

### 11.4. Replication lag và consistency

Một failure mode:

1. Release controller approve D.
2. Replication tạo tag `1.8.3` ở vùng B nhưng child manifest `arm64` hoặc signature chưa đến.
3. Cụm production B triển khai và gặp `ImagePullBackOff` hoặc policy verification failure.

Giải pháp là có **target-side readiness gate**: kiểm tra manifest/index, expected platforms, blobs và evidence trước khi cập nhật deployment; không dùng “tag đã tồn tại” là bằng chứng mirror hoàn chỉnh.

### 11.5. Availability và trust có thể mâu thuẫn

Khi registry trusted không truy cập được:

- Có thể dùng mirror đã được phê duyệt và verify đúng digest/trust.
- Không tự chuyển sang public registry có tag tương tự chỉ để tránh outage.
- Cân nhắc pre-pull, cache hợp lệ trên node, registry HA và offline verification theo thiết kế.
- Nếu policy cần fail-closed, phải có phương án vận hành để không tạo outage kéo dài do verifier downtime.

Định nghĩa availability SLO, emergency access và cách phục hồi **trước** sự cố; không xóa signature requirement trong lúc khủng hoảng nếu còn đường phục hồi an toàn.

## 12. Build cache, artifacts thử nghiệm và nguồn image bên ngoài

### 12.1. Image dev không được thành đầu vào release vô tình

Một workflow xấu có thể:

~~~text
PR builds repo/dev/orders:latest
trusted release pipeline:
    FROM repo/dev/orders:latest
    COPY new binary...
    push repo/approved/orders:1.8.3
~~~

Khi đó PR có thể ảnh hưởng base của release nếu có quyền overwrite `dev:latest`. Đánh giá **mọi `FROM`/`COPY --from` external source** và remote dependency; pipeline protected phải chỉ dùng **base digests và artifacts từ trusted sources**.

### 12.2. Tách cache repo khỏi image repo

Registry có thể chứa:

~~~text
cache/orders-api:main-amd64
cache/orders-api:pr-1842
candidates/orders-api@sha256:<CANDIDATE_DIGEST>
approved/orders-api@sha256:<APPROVED_DIGEST>
~~~

Cache chứa intermediate build results, có thể khác final image và có dữ liệu trung gian. Không cho untrusted PR write cùng cache ref mà protected release import. Không để `mode=max` export source/secrets nội bộ ra repository rộng quyền đọc.

### 12.3. Cache integrity không phải release authorization

Content-addressing giúp nhận diện bytes nhưng không tự chứng minh ai tạo cache. Một attacker có quyền publish hoàn toàn có thể xuất object với hash hợp lệ. Vì thế:

- Protected builder có cache namespace và IAM riêng.
- Registry/cache secrets không được trao cho job PR.
- Release kiểm chứng source/materials/final digest độc lập cache hit.
- Build-from-scratch fallback tồn tại khi nguồn cache bị nghi ngờ.
- Scan/sign final artifact ngay cả khi gần như toàn bộ steps nhận `CACHED`.

### 12.4. Base images cũng cần tách và quản trị

Dev team có thể thử base images mới để đánh giá hiệu năng; release chỉ dùng base image/digest đã qua allowlist, publisher verification và vulnerability policy. Khi có CVE mới:

1. Chọn base digest có fix đáng tin.
2. Rebuild candidate từ approved source/lockfiles.
3. Scan/SBOM/test trên digest mới.
4. Promote version mới; không đổi bytes của một immutable release tag cũ.
5. Theo dõi những running Pods vẫn dùng base-derived final image cũ.

**Tách dev/prod image không có nghĩa ngừng cập nhật production**; mục tiêu là cập nhật có kiểm soát, có bằng chứng và rollback rõ.

### 12.5. Artifact test có thể là malicious hoặc stale dù source không đổi

Image ở `candidates/*` có thể do CI bị chiếm, dependency không pin, build args làm đổi output hoặc builder cache bị nhiễm. Vì vậy **candidate repository không mặc định đáng tin tuyệt đối**; chỉ những digests đã qua policy mới được promote.

Production repository cũng có thể chứa nhiều approved releases với các trạng thái vulnerability khác nhau. Dùng **approval metadata và re-scan hiện hành**, không mặc định “đã nằm trong approved repo” thì bất kỳ digest cũ nào cũng an toàn vĩnh viễn.

### 12.6. Ví dụ tách nguồn BuildKit cache khi build candidate

Khi trusted builder được phép sử dụng cache registry, cần tách nguồn/cache writer khỏi PR và khỏi production image repo:

~~~sh
# TEMPLATE CHỈ DÀNH CHO trusted CI, không chạy nguyên trạng.
# CI phải xác minh protected ref/source, base digest, builder identity và IAM.
docker buildx build \
  --cache-from type=registry,ref="$PROTECTED_MAIN_CACHE_REF" \
  --cache-to type=registry,ref="$PROTECTED_MAIN_CACHE_REF",mode=min \
  --tag "$CANDIDATE_IMAGE_REF" \
  --push .
~~~

`--cache-from` import cache; `--cache-to` export cache. Nếu `$PROTECTED_MAIN_CACHE_REF` được dùng chung cho cả import/export, chỉ các jobs trusted mới có quyền ghi và job concurrency/cache ref mutation phải được kiểm soát. Trong một số hệ thống nên dùng **cache ref riêng theo CI run/branch** rồi promote cache có điều kiện để tránh concurrent writers.

Với PR chưa tin cậy, có thể chạy **không import/export protected cache**, hoặc dùng namespace/cache read-only sanitized/per-PR theo policy. `mode=min` giảm phạm vi một số intermediate results nhưng không tự ngăn secrets lộ nếu Dockerfile đã bake chúng vào image/layers. Một cache hit không thay final SBOM, vulnerability scan, tests, signature/provenance và promotion gates.

## 13. Quét lỗ hổng và xử lý image theo từng môi trường

### 13.1. Không biến dev thành production chỉ bằng “scan không thấy Critical”

Một image dev có thể chứa debugger, shell, build tools, source code, test fixtures hoặc dependency snapshot. Dù vulnerability scanner không thấy Critical ở thời điểm quét, image này vẫn có thể:

- Chứa credentials/test data bị bake vào layers.
- Chạy service dưới root và mount writable filesystem không cần thiết.
- Có debug endpoint, framework dev server hoặc remote inspector.
- Được build từ source commit chưa review.
- Thiếu signature/provenance từ trusted release builder.
- Không được kiểm thử với production config, architecture hoặc security policy.

**Vulnerability scan là một gate, không phải toàn bộ promotion policy**. Image production cần qua nhiều lớp bằng chứng.

### 13.2. Phân loại findings theo artifact và deployment

| Tình huống | Cách xử lý |
| --- | --- |
| CVE chỉ có trong dev/debug image | Sửa/hạn chế trong trust tier dev theo policy; tuyệt đối không deploy debug image vào prod |
| CVE trong candidate runtime image | Triage với vendor advisory, fix availability, exploitability và policy trước approve |
| CVE mới ở approved image chưa deploy | Đánh giá có còn đủ điều kiện release không, có thể revoke approval |
| CVE mới trong digest production đang chạy | Map workload inventory, đánh giá exposure/impact, vá/mitigate và rollout digest mới |
| CVE nằm trong builder/compiler image | Xử lý build supply-chain/CI, không chỉ final runtime scan |
| CVE ở host kernel/runtime | Sửa node/container runtime theo plan; rebuild app image không tự vá kernel |
| False positive do distro backport | Ghi vendor advisory/build revision và exception hẹp có expiry; không tắt toàn bộ scanner |

Trong mọi trường hợp, **dùng digest và platform đúng**. Một OCI index có thể chứa package versions khác nhau theo architecture; scan trên `amd64` không tự bảo đảm `arm64` sạch.

### 13.3. Khi staging PASS nhưng scan production mới FAIL

Có thể xảy ra vì:

- Vulnerability database/advisory cập nhật sau thời điểm staging test.
- Registry copy thay manifest, scanner kiểm tra một artifact/platform khác.
- Production deployment dùng digest khác do tag drift hoặc rollout khác.
- Staging và production có môi trường/feature khác, làm risk assessment thay đổi dù byte image giống nhau.
- Admission policy và exception expiry được thay hoặc chặt hơn.

**Cách xử lý:** không sửa tag để đi vòng. Đối chiếu image digest và scanner DB timestamp; phân loại finding, có fix thì build candidate mới; nếu cần ngoại lệ thì có owner và thời hạn theo chính sách. Test và phê duyệt lại khi artifact thay đổi.

### 13.4. Chính sách “chặn có điều kiện” phải minh bạch

Một policy có thể chặn release khi:

- Có vulnerability thuộc danh mục đã ghi nhận khai thác, ảnh hưởng artifact và vượt risk threshold của tổ chức.
- Có finding nghiêm trọng reachable ở môi trường production mà chưa vá/mitigate.
- Không có SBOM hoặc scan/attestation đúng subject digest.
- Quét chỉ một platform trong khi workload deploy đa platform.
- Image có nguy cơ lộ secret hoặc chứa artifact build không mong muốn.
- Exception hết hạn hoặc không có người phê duyệt.

Không phải mọi CVE mức cao đều có cùng nguy cơ trong mọi cấu hình; nên kết hợp CVSS, EPSS, vendor advisories, threat intelligence và workload exposure. Nhưng **không cho PR tự tạo bằng chứng `not_affected`** để bỏ qua release gate.

## 14. Quản trị registry: retention, quota, immutability, audit và cleanup

### 14.1. Tại sao tách image còn giúp quản lý vòng đời?

Dev/PR images thường được thay liên tục; production image cần tồn tại đủ lâu cho rollout, forensic và rollback. Nếu áp cùng retention rule cho mọi repository:

- Dev images có thể chiếm storage vô hạn và gây quota/availability failure.
- Production digests có thể bị xóa trước khi hết thời gian rollout hoặc audit.
- Một artifact đang chạy vẫn dùng được trên node cũ, nhưng Pod mới không pull được do manifest/layer đã bị garbage collect.
- Chữ ký/SBOM có thể bị xóa hoặc mất liên kết khi cleanup artifact.

**Retention nên khác theo trust tier và nhu cầu sử dụng**, nhưng phải có inventory dependencies giữa objects.

### 14.2. Chính sách retention minh họa

| Vùng | Mục đích | Retention/lifecycle định hướng |
| --- | --- | --- |
| PR images | Validation ngắn hạn | TTL ngắn, per-PR cleanup sau khi closed/merged theo policy |
| Dev images | Developer iteration | TTL/quota và tags theo branch, cho phép cleanup tự phục vụ có giới hạn |
| Candidate images | Test và phê duyệt | Giữ tới khi quyết định release và đáp ứng audit window |
| Approved images | Production releases và rollback | Bảo vệ active/current/previous approved digests, retention dài hơn |
| Build cache | Tối ưu CI | TTL/GC riêng, không xem là nguồn release |
| SBOM/signatures/attestations | Audit và verify | Giữ phù hợp vòng đời artifact và yêu cầu pháp lý |

Không có một số ngày retention mặc định đúng cho mọi tổ chức. Chọn theo release cadence, RTO/RPO, rollback policy, data classification, compliance và chi phí.

### 14.3. Tag cleanup khác object deletion

Trong registry, xóa một tag có thể chỉ gỡ reference, hoặc theo backend có semantics khác đối với manifest và garbage collection. Một digest có thể được tham chiếu bởi nhiều tags hoặc OCI indexes; xóa nhầm object/layer có thể ảnh hưởng nhiều artifact.

Trước khi cleanup:

1. Kiểm tra digest còn được referenced trong production/staging/rollback inventory không.
2. Xác định OCI index/child manifests, signatures, SBOM/referrers liên quan.
3. Xác định behavior của API/vendor: xóa tag, manifest, repository hay garbage collection.
4. Bảo toàn forensic evidence nếu có incident hoặc legal hold.
5. Dùng dry-run/report trước khi thực sự xóa; tách người approve và người thực thi nếu rủi ro cao.
6. Sau cleanup, thử pull những digests cần giữ bằng job kiểm chứng có quyền.

Không dùng một script `delete all untagged` không kiểm tra liveness. Có những artifact chỉ được truy cập qua digest, không qua tag.

### 14.4. Audit trail quan trọng hơn tag naming

Một registry phục vụ production nên ghi được:

- Principal đã login/push/tag/delete/promote, với thời điểm và repository.
- Digest source và target trước/sau thay đổi.
- IAM/policy/retention config changes.
- Artifact/signature/attestation publication và verification failures khi có khả năng.
- Download/access events với mức chi tiết phù hợp privacy/performance.
- Replica/mirror sync events, checksum mismatches và lỗi unavailable.

Log chỉ có giá trị khi retention và quyền chỉnh sửa được kiểm soát. Không log raw registry passwords, tokens hoặc secret values. Cần đối chiếu logs từ CI, registry và Kubernetes để xác định artifact thực sự đã chạy.

### 14.5. Quota và availability

Một PR hoặc build sai có thể đẩy hàng nghìn layers/image tags vào registry, làm đầy storage và khiến production không pull được dù image production không bị thay. Có thể:

- Đặt quotas/rate limits ở dev/PR namespaces.
- Giới hạn token scope và concurrency của CI jobs.
- Tách storage/replication capacity theo mức quan trọng.
- Theo dõi push failures, storage usage, manifest count và 5xx/timeout.
- Thiết kế registry HA, mirror/pre-pull và emergency fallback **không giảm trust policy**.

DoS registry/availability là rủi ro bảo mật đáng quan tâm bên cạnh tag overwrite và mã độc trong image.

## 15. Tám kịch bản sự cố do không tách image đúng cách

Các tình huống dưới đây là **giả định có điều kiện**, không phải mô tả sự cố đang xảy ra ở một registry thật.

### 15.1. Kịch bản A — Dev overwrite tag `prod`

**Bối cảnh:** developer có quyền push tất cả repositories, registry dùng tag `orders-api:prod` mutable. Một lệnh pipeline dev vô tình publish binary chưa review lên tag đó.

**Hậu quả tiềm năng:** Pod mới hoặc deployment dùng tag có thể kéo image khác, tạo drift giữa replicas và đưa code chưa duyệt vào production.

**Điều tra:** registry audit, tag→digest timeline, actor, CI job, imageID trên Pod, admission state.

**Ngăn ngừa:** dev không có write approved repo, immutable release refs, digest-pinned deployment và signature/provenance admission.

### 15.2. Kịch bản B — PR được phát hành nhờ dùng chung robot token

**Bối cảnh:** fork PR chạy workflow có thể tiếp cận registry token cho release và signing service, hoặc trigger sai một workflow privileged có thể được PR điều khiển.

**Rủi ro:** mã PR chưa review có thể xuất bản candidate/approved image hoặc làm sai release decision nếu policy phụ thuộc vào dữ liệu mà PR ghi được.

**Kiểm soát:** phân tách workflow và credentials, OIDC conditions theo protected refs/identity, không ký kết quả untrusted PR, tách runner/cache state.

**Ghi chú:** không mặc định mọi PR provider đều cấp secret; phải xác minh **workflow effective permissions**, kể cả trigger và reusable workflows.

### 15.3. Kịch bản C — Test image A, prod chạy image B

**Bối cảnh:** staging build ở đầu ngày, production lại rebuild từ tag `runtime:latest` cuối ngày. Source commit giống nhau nhưng base khác.

**Rủi ro:** test evidence gắn A không khớp B; thư viện/CVE/config có thể khác, gây lỗi chức năng hoặc bảo mật.

**Kiểm soát:** build once candidate, test theo digest, promotion bằng approved artifact; nếu rebuild B, bắt buộc test/scan/sign/approve B riêng.

### 15.4. Kịch bản D — Cross-registry copy làm đổi digest, chữ ký không còn khớp

**Bối cảnh:** image đã ký ở registry A, công cụ copy sang B thay manifest media type/annotations; target digest khác. Release pipeline chỉ kiểm tra source signature.

**Rủi ro:** production admission không tìm thấy signature đúng target subject hoặc pipeline lầm tưởng chứng cứ source tự bao phủ target.

**Kiểm soát:** verify target manifest/index/platforms, copy/issue attestations và ký target digest theo policy, lưu mapping/audit.

### 15.5. Kịch bản E — Debug image có secrets và shell vào production

**Bối cảnh:** dev image chứa debugger, test endpoints, `.env` hoặc local configuration trong layer. Release job promote nhầm vì repository chỉ dựa trên tag `release-ready`.

**Rủi ro:** lộ credential, tăng attack surface, debug code/feature được bật ngoài ý muốn.

**Kiểm soát:** phân biệt dev runtime và production candidate, scanner/secret checks, `.dockerignore`, controlled builder, signature provenance, test final artifact và review source.

### 15.6. Kịch bản F — Prod pull secret có quyền push/delete

**Bối cảnh:** một Secret trong namespace production chứa registry admin password. Workload cần pull image nhưng account có quyền sửa và xóa repository.

**Rủi ro:** nếu Secret bị lộ hoặc account bị lạm dụng, registry production và nhiều workloads có thể bị ảnh hưởng.

**Kiểm soát:** pull-only identity, scope theo repo, rotation, hạn chế đọc Secret trong RBAC, audit registry, tách admin/promotion identity.

### 15.7. Kịch bản G — Retention xóa digest còn dùng để rollback

**Bối cảnh:** automation dọn “untagged manifests” khỏi approved repo. Một previous release chỉ được controller tham chiếu bằng digest; nó không còn tag sau khi chuyển channel.

**Rủi ro:** rollback hoặc scale-out/new Pod không pull được, kéo dài outage.

**Kiểm soát:** inventory active/rollback digests, retention protect manifests/referrers, dry-run cleanup, verify pull sau cleanup và backup/replication.

### 15.8. Kịch bản H — Image đã ký nhưng policy không kiểm issuer

**Bối cảnh:** admission chỉ yêu cầu tồn tại signature bất kỳ, không kiểm signer identity, trusted workflow, issuer hoặc subject provenance.

**Rủi ro:** người có khả năng ký artifact riêng có thể làm image chưa được duyệt trông như đã PASS.

**Kiểm soát:** enforce policy identity/issuer, signed attestations, image digest allowlist hoặc release approval decision gắn trusted subject; test negative cases.

### 15.9. Ưu tiên mức nghiêm trọng theo tác động

| Tình huống | Trọng tâm đánh giá | Hành động đầu tiên |
| --- | --- | --- |
| Untrusted PR có quyền publish production | Đường từ untrusted code → trusted artifact | Cô lập credential và chặn promotion |
| Production tag bị overwrite | Có Pod nào chạy digest không duyệt? | Bảo toàn audit, xác định running digests, chặn ref |
| Lộ prod registry push token | Có thể sửa image/ref/artifacts? | Revoke/rotate, khoanh vùng và điều tra |
| Lộ pull-only token | Có thể đọc private images/source/layers? | Thu hồi và đánh giá data access; không giả định không rủi ro |
| Registry mirror thiếu signature/index | Có pull failure hoặc policy bypass? | Dừng rollout target, verify manifests/evidence |
| Cleanup xóa artifact rollback | Ảnh hưởng recovery/availability? | Ngăn cleanup, phục hồi artifact đúng digest đã xác minh |
| Test/prod digest mismatch | Evidence không còn áp cho artifact chạy | Tạm dừng promotion, test/scan/sign đúng artifact |

Xếp ưu tiên phải dựa trên **artifact đang chạy, credentials, dữ liệu và khả năng attacker**. Một tag drift có thể là lỗi vận hành không ác ý nhưng vẫn cần kiểm soát và truy vết.

## 16. Chính sách phê duyệt và ngoại lệ theo môi trường

### 16.1. Không cho ngoại lệ của dev tự áp cho production

Ví dụ:

- Dev được phép dùng một base image mới để thử tính tương thích, nhưng production chỉ dùng source đã kiểm chứng.
- Dev có thể bật debug endpoint, nhưng production phải cấm hoặc quản lý ngoại lệ rõ.
- Scanner dev có thể chỉ đưa cảnh báo, trong khi release production phải chặn theo policy.
- Staging dùng cấu hình test secret khác production, nhưng cần đánh giá khác biệt ảnh hưởng exploitability.

Mọi exception phải có scope theo **artifact digest/platform, environment, finding/policy ID và thời hạn**.

### 16.2. Định nghĩa “approved”

“Approved image” nên có nghĩa là:

1. Source được phê duyệt theo quy trình.
2. Builder identity/provenance phù hợp.
3. Base/dependencies được resolve và kiểm soát.
4. Artifact digest/platform được ghi và test đúng đối tượng.
5. SBOM, vulnerability/secret/license checks và exceptions đáp ứng policy tại thời điểm review.
6. Signature và trusted release decision có thể verify.
7. Registry target có quyền/retention/audit phù hợp.
8. Target deployment/admission kiểm tra đúng digest và runtime policy.

Đó là **trạng thái có thời điểm và bằng chứng**, không phải thuộc tính vĩnh viễn của tag hay repository. Nếu phát hiện CVE đang bị khai thác ngoài thực tế, quyền deploy một digest cũ có thể phải bị thu hồi dù nó từng approved.

### 16.3. Risk acceptance và break-glass

Với yêu cầu khẩn cấp, tổ chức có thể cần tạm deploy một image chưa đáp ứng đầy đủ một gate. Chính sách cần quy định:

- Điều kiện kích hoạt emergency và người có quyền phê duyệt.
- Digest/source/scan findings nào được ngoại lệ, thời hạn rõ.
- Biện pháp bù (network isolation, RBAC, restricted capabilities, monitoring).
- Cách ghi audit vào hệ thống không cho người deploy tự xóa dấu vết.
- Kế hoạch hoàn tất verification và thay artifact khi khẩn cấp qua đi.
- Cách ngăn ngoại lệ được tái sử dụng tự động cho các versions khác.

Không tạo “đường tắt emergency” là một token prod admin dùng hàng ngày. Break-glass phải có quyền hạn, expiry và giám sát riêng.

## 17. Runbook khi nghi image không duyệt đã vào production

### 17.1. Nhận diện phạm vi

Khi registry báo tag thay đổi bất thường, admission phát hiện signature fail hoặc runtime inventory thấy digest lạ:

1. Ghi nhận alert, thời gian, registry/repository, tag/ref và **digest trước/sau**.
2. Xác định principal đã push/mutate/delete và các CI runs liên quan.
3. Thu thập source commit, build provenance, SBOM/scan và ký số của digests nghi vấn.
4. Xác định namespaces/clusters/nodes/Pods/Jobs đang sử dụng từng digest.
5. Kiểm tra deployment revisions, GitOps history, canaries và rollback refs.
6. Xác định secrets/registry tokens đã lộ hay policy/builder bị thay đổi không.

Không công bố “attacker đã chiếm toàn cluster” khi chỉ có một tag đổi; phân biệt **drift đã quan sát** và **giả thuyết về exploit/compromise**.

### 17.2. Bảo toàn bằng chứng, cô lập đường phát hành

- Bảo lưu registry audit logs, manifest digest, evidence references, CI workflow run và deployment state.
- Vô hiệu hóa token bị nghi lộ; cấp lại đúng scope cho trusted jobs.
- Chặn export/push/promote từ untrusted principal tới approved repository.
- Đặt hold với cleanup/garbage collection có thể xóa evidence.
- Tạm ngừng rollout/automation dùng tag mutable nghi vấn.
- Phối hợp SRE/security để không phá availability khi cô lập.

Đừng chỉ xóa tag ngay: có thể mất reference tới object cần forensic hoặc làm Pod mới pull fail. Một quyết định cách ly có kiểm soát cần biết artifact đang chạy và phương án khôi phục.

### 17.3. Khôi phục trusted artifact

1. Chọn last-known-good **approved digest** và xác minh trust + vulnerability policy hiện hành.
2. Đảm bảo artifact, child manifests, signatures/SBOM có thể pull từ registry/mirror đích.
3. Nếu cần, rebuild từ protected source trên trusted clean builder; scan/test/sign và promote thành digest mới.
4. Triển khai bằng digest rõ, dùng canary/rolling update hoặc cách ly node tùy tình huống.
5. Xác nhận mọi running Pods, Jobs và namespaces liên quan đã dùng artifact mong muốn.
6. Kiểm tra Secret exposure, registry credentials, cloud tokens và application data nếu có khả năng bị lạm dụng.
7. Theo dõi runtime behavior và alerts; đóng incident khi evidence đầy đủ.

**Rollback không tự là an toàn:** previous digest có thể mang CVE mới. Quyết định phải cân nhắc threat và availability hiện tại, kèm mitigation.

### 17.4. Khắc phục nguyên nhân gốc

| Root cause | Kiểm soát cần cải thiện |
| --- | --- |
| Token PR có quyền push approved repo | Tách identity, OIDC trust conditions, scoped IAM |
| Mutable production tag | Immutable release tags + digest deployments |
| Admission không verify issuer/subject | Enforce trusted signer/provenance policy, test negative cases |
| Test/prod rebuild khác nhau | Build once/promote same artifact, mapping digest |
| Cache untrusted ảnh hưởng release | Isolate builders/cache, verify dependencies/materials |
| Registry replication thiếu evidence | Target-side verification và referrer copy |
| Cleanup xóa artifact production | Inventory-based retention và protected deletion |
| Không biết Pod chạy digest nào | Runtime inventory và GitOps/admission reporting |

### 17.5. Điều kiện kết thúc incident

Chỉ đóng khi có chứng cứ:

- Untrusted publish path được chặn hoặc kiểm soát tạm thời có phê duyệt.
- Credentials liên quan đã được đánh giá, rotate/revoke khi cần.
- Artifact bị ảnh hưởng, final digests và runtime workloads đã được đối chiếu.
- Sản phẩm đang chạy đúng trusted digest/khôi phục có kiểm thử.
- Data/secret/host impacts đã được điều tra theo phạm vi.
- Registry policy, retention, CI và admission có kế hoạch fix/owner/retest.
- Bằng chứng còn đủ để đáp ứng audit và lessons learned.

## 18. Chẩn đoán các lỗi khi tách và promote image

### 18.1. Lỗi pull không phải lúc nào là lỗi quyền

`ImagePullBackOff` có thể đến từ credentials, manifest/layer thiếu, registry network, DNS/TLS, tag/digest sai, rate limits hoặc architecture mismatch. Không nên sửa bằng cách mở toàn registry public hoặc đưa admin token vào imagePullSecret.

| Triệu chứng | Giả thuyết cần kiểm | Hướng xử lý an toàn |
| --- | --- | --- |
| `401 Unauthorized` khi production pull | Pull identity chưa hợp lệ, hết hạn, audience hoặc token scope sai | Rotate/provision pull-only identity đúng repo và workload |
| `403 Forbidden` | IAM deny, project policy, repository allowlist | Kiểm tra effective policy và role; không cấp wildcard push |
| `manifest unknown`/`not found` | Digest/tag không tồn tại, đã bị xóa hoặc copy chưa xong | Kiểm tra manifest ở target, retention/replication và release record |
| `no matching manifest for linux/arm64` | Target index thiếu architecture hoặc replication thiếu child manifest | Build/replicate/verify đầy đủ platforms; không deploy sai architecture |
| `x509: certificate signed by unknown authority` | Registry TLS trust chain/CA thiếu hoặc proxy cấu hình sai | Cấp CA trust đúng bằng kênh quản trị; không tắt TLS verification |
| `429 Too Many Requests` | Rate limit/quotas hoặc auth policy | Giới hạn pull burst, mirror approved, capacity planning |
| Signature verification fail | Artifact subject sai, signer/issuer không khớp, referrer thiếu | Verify target digest, signer policy và referrer/attestation copying |
| Staging PASS nhưng prod binary khác | Rebuild/tag drift hoặc wrong platform | So sánh digest và CI build/source/materials; promote đúng artifact |
| `latest` trỏ image lạ | Mutable tag overwrite hoặc mirror cache stale | Audit tag history, IAM, runtime imageID và digest pinning |
| Prod Pod cũ chưa đổi version | Deployment không rollout, pin digest không đổi, rollout stuck | Kiểm tra desired template, controller và Pod statuses; không tin tag mới |
| Registry push bị từ chối | Robot account chỉ pull hoặc candidate namespace protected | Xác nhận pipeline đúng trust tier; không cấp push prod bừa |
| Rollback pull fail | Garbage collection xóa previous approved digest | Khôi phục artifact từ nguồn tin cậy, sửa retention references |
| Dev image được deploy nhưng signature hợp lệ | Policy chỉ kiểm “có chữ ký” mà không verify trusted issuer/release identity | Thắt verifier identity và release approval attestation |
| Repo dev/quota đầy | PR/branch tags và cache không được GC | Áp quota/retention riêng, không xóa prod digests |

### 18.2. Quy trình chẩn đoán có kiểm soát

1. Ghi môi trường và nguyên nhân lỗi **theo error cụ thể**, không đổi đồng loạt registry policy.
2. Xem desired image ref, Pod status và imageID (nếu có) từ API read-only.
3. Kiểm tra manifest/index và expected platform trong target registry.
4. Xác minh pull identity/IAM/TLS theo quyền đang có, không in password/token.
5. Đối chiếu registry audit và replication history.
6. Nếu admission fail, xem policy version, signer/issuer, subject digest và evidence freshness.
7. Nếu artifact sai, rollback/promote qua trusted workflow; không thao tác tag thủ công để che lỗi.
8. Ghi evidence, fix và regression test, đặc biệt với cả `amd64` và `arm64` nếu có.

### 18.3. Anti-pattern thường làm rủi ro tăng

~~~text
Không khuyến nghị:
  - Mở anonymous pull mọi private repositories để chữa 401.
  - Dùng admin registry password làm imagePullSecret.
  - Tắt chữ ký/admission nếu mirror chưa chuyển referrers.
  - Dùng --insecure-registry hoặc bỏ TLS validation như fix lâu dài.
  - Retag image dev thành prod mà không đối chiếu digest/source.
  - Build lại riêng production nhưng dùng scan/test report của staging digest.
  - Xóa toàn bộ untagged digests mà không có runtime/rollback inventory.
  - Cho phép PR workflow xuất bản approved repository để tăng tốc release.
~~~

Một lỗi vận hành là tín hiệu cần hiểu **đúng trust boundary**. Khắc phục an toàn nên mở đúng đường quyền tối thiểu hoặc hoàn thiện chứng cứ/artifact còn thiếu.

## 19. Chính sách hoạt động và chỉ số giám sát

### 19.1. Các chỉ số có ý nghĩa

| Chỉ số | Tại sao cần | Cần tránh diễn giải |
| --- | --- | --- |
| % production workloads pin digest | Đo tính ổn định image identity | Digest pin không chứng minh artifact trusted |
| % approved digests có signature hợp lệ theo policy | Đo xác minh publisher/identity | Một chữ ký bất kỳ không đủ |
| % approved digests có SBOM/scan/provenance đúng scope | Đo mức phủ evidence release | Scan cũ có thể bỏ qua advisory mới |
| % promotions có mapping source→target digest | Phát hiện copy/rewrite thiếu bằng chứng | Có mapping chưa bảo đảm target verify thành công |
| Số prod repo write principals | Đo bề mặt quyền publish | Số ít nhưng credential lộ vẫn là nguy cơ |
| Số untrusted push attempts vào approved repo | Tín hiệu IAM drift/abuse | Không đồng nghĩa đã compromise |
| Thời gian thu hồi credential registry bị lộ | Đo response | Cần cả xác định blast radius |
| Số signature/admission failures khi rollout | Cảnh báo artifact/policy mismatch | Có thể do availability, không phải tấn công |
| % mirror targets có index/platform/evidence đầy đủ | Đo sẵn sàng multi-region rollout | Tag tồn tại không đủ |
| Số active/rollback digests bị cleanup nhầm | Availability & audit gap | Không khuyến khích xóa để giảm count |
| % incident tickets map được running digests | Đo truy vết runtime | Cần inventory cả batch/ephemeral workloads |

### 19.2. Bảng phân công trách nhiệm

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Application team | Source code, dependency locks, chức năng và kiểm thử candidate |
| CI/build platform | Trusted builder, isolation, cache scopes, release provenance |
| Registry/platform owner | IAM, project/repo boundaries, retention, replication, audit và TLS |
| Security team | Trust policy signer, SBOM/CVE triage, exceptions, threat monitoring |
| Release owner/controller | Approval và promotion, source-target mapping, rollout |
| SRE/Kubernetes owner | Admission, imagePull identity, runtime inventory, availability/rollback |
| Incident response | Evidence preservation, token revoke, impact analysis và root cause |

Trong tổ chức nhỏ, một người có thể giữ nhiều vai trò, nhưng **identity/quyền kỹ thuật** vẫn nên tách ở những điểm rủi ro cao. Một tài khoản automation “super-admin” dùng cho mọi giai đoạn làm mất hiệu quả kiểm soát dù bảng vai trò có đủ.

### 19.3. Định nghĩa SLO và ranh giới ngoại lệ

Tùy hệ thống, có thể đưa các mục tiêu vận hành:

- Hạn xử lý CVE có fix theo exploitability/business severity.
- Tỷ lệ release image có provenance và SBOM đúng digest.
- Thời gian restore registry hoặc mirror được duyệt.
- Thời gian phát hiện một prod digest không có approval.
- Thời gian rotate token và khôi phục pull khi credential expired.
- Tỷ lệ drift giữa approved release inventory và Pod đang chạy.

Không dùng mục tiêu “zero CVE” để che các findings bằng suppression rộng. Nên phân biệt **fixed**, **not affected có evidence**, **mitigated** và **risk accepted có expiry**.

### 19.4. Đổi ownership hoặc hệ thống registry

Khi chuyển team, di chuyển repositories hoặc migration vendor:

1. Kiểm kê image/artifact digests, signatures, SBOM/attestations và child manifests.
2. Ghi current users/roles, robot accounts, token scopes và consumer clusters.
3. Thiết kế mapping trust policy mới, có least privilege ngay từ đầu.
4. Sao chép và verify artifacts + evidence, không dựa chỉ vào tag count.
5. Dự phòng rollback/mirror, kiểm tra TLS và identity federation.
6. Di chuyển từng workload theo digest đã approve, quan sát runtime/availability.
7. Thu hồi credentials cũ khi consumer đã chuyển, giữ audit theo retention.

Registry migration cũng là một **sự kiện thay đổi trust boundary**, không chỉ thao tác chuyển dữ liệu.

## 20. Bài thực hành A — Phân loại image references và quyền registry

### 20.1. Mục tiêu

Người học nhận diện những image refs thuộc dev, test/candidate và production, phát hiện tag mutable và kiểm tra artifact identity. Bài không cần quyền `push` hay `delete`: chỉ dùng dữ liệu giả định hoặc API `read` trên registry lab được cấp quyền.

### 20.2. Dataset giả định

| ID | Image ref | Trạng thái |
| --- | --- | --- |
| A | `registry.example.test/dev/orders-api:feature-x` | Dev branch, mutable tag |
| B | `registry.example.test/pr/orders-api:pr-215` | PR chưa review |
| C | `registry.example.test/candidates/orders-api@sha256:<D1>` | Candidate từ protected CI |
| D | `registry.example.test/approved/orders-api:1.8.3` | Immutable release tag theo registry policy |
| E | `registry.example.test/approved/orders-api@sha256:<D2>` | Approved image digest |
| F | `public.example.test/orders-api:latest` | Public reference chưa có trust evidence |
| G | `registry.example.test/cache/orders-api:main` | Build cache, không phải release image |

### 20.3. Nhiệm vụ

Với mỗi ref A–G:

1. Xếp trust tier và lý do **không chỉ dựa vào tên folder/tag**.
2. Những principal nào được quyền pull/push/delete?
3. Ref nào có thể dùng cho production sau khi verify và approval?
4. Nếu chỉ có tag, cần thông tin bổ sung gì để biết digest đã được test?
5. Nếu E có chữ ký, cần check issuer/identity/subject/trust root gì?
6. Nếu D là immutable tag, có thể deploy bằng tag đó không; tại sao vẫn nên pin digest?
7. Nếu C và E có digest khác, đó có chắc là sai không? Cần source-target mapping/manifest comparison nào?
8. Nếu F là image public, cần những kiểm chứng nào trước khi trust?

### 20.4. Bài quan sát read-only trong lab

Nếu người học được cấp quyền và registry lab có refs thật, có thể inspect:

~~~sh
# MẪU CHỈ ĐỌC; phải thay bằng ref thật được cấp.
docker buildx imagetools inspect \
  registry.example.test/candidates/orders-api:commit-<SHA>

docker buildx imagetools inspect \
  registry.example.test/approved/orders-api:1.8.3
~~~

Đối chiếu:

| Hạng mục | Candidate | Approved |
| --- | --- | --- |
| Tag/reference | ... | ... |
| Index/manifest digest | ... | ... |
| Available platforms | ... | ... |
| Subject trong SBOM/scan | ... | ... |
| Signer/trust policy | ... | ... |
| Promotion source/target mapping | ... | ... |

Đây chỉ là inspection; **không có quyền xem registry IAM từ lệnh `imagetools inspect`**, phải xin owner cung cấp role policy/audit record hoặc dùng read-only admin metadata theo quyền. Nếu registry không truy cập được, dùng bảng giả định và ghi rõ chưa verify; không tạo kết quả giả.

### 20.5. Đáp án định hướng

- A/B/G: không được mặc nhiên deploy production, vì là dev/PR/cache trust tier và có nguy cơ mutable/không đủ evidence.
- C: candidate có thể trở thành release **sau** verification, test và approval.
- D: tên tag/immutability hỗ trợ phát hành, nhưng cần resolve digest và kiểm signer/scan/provenance.
- E: chỉ phù hợp khi `D2` thực có trust evidence/policy PASS và target registry được phép.
- F: chưa đủ bằng chứng; source public hoặc chữ “latest” không tự tạo trust.

**Điểm mấu chốt:** `:prod` không có nghĩa production-approved, `@sha256` không tự có nghĩa secure và một repository `approved` vẫn cần governance.

## 21. Bài thực hành B — Thiết kế ma trận phân quyền cho ba trust tier

### 21.1. Bối cảnh

Một công ty có bốn principal:

- `dev-bot`: xây các nhánh của developer.
- `pr-ci`: chạy code từ PR, gồm forks.
- `release-ci`: xây candidate sau protected merge.
- `promotion-controller`: nhận release approval và xuất artifact vào approved repository.

Hiện `dev-bot` và `pr-ci` đang dùng một robot token có quyền `push` mọi repositories. Production nodes cũng dùng token này để `pull`. Đây là một **thiết kế giả định có lỗi**.

### 21.2. Nhiệm vụ

Hãy lập bảng:

| Principal | Read dev | Write dev/PR | Write candidate | Promote approved | Read approved | Delete/Policy |
| --- | --- | --- | --- | --- | --- | --- |
| `dev-bot` | ... | ... | ... | ... | ... | ... |
| `pr-ci` | ... | ... | ... | ... | ... | ... |
| `release-ci` | ... | ... | ... | ... | ... | ... |
| `promotion-controller` | ... | ... | ... | ... | ... | ... |
| Production kubelet identity | ... | ... | ... | ... | ... | ... |

Điều kiện phải thỏa:

1. Không principal PR/dev nào có write permission vào candidate/prod mà protected CI/release sử dụng.
2. Production nodes có đúng pull-only approved repo.
3. Promotion controller chỉ hoạt động sau gates và audit, không tự sửa source.
4. Quyền delete/retention/IAM thuộc vai trò bảo trì riêng với approval.
5. CI có credential ngắn hạn hoặc robot token scope hẹp với rotation.
6. Có cách revoke compromised token mà không phá ngay mọi pull nếu đã tách identities.

### 21.3. Đáp án gợi ý

| Principal | Quyền chính | Không được phép |
| --- | --- | --- |
| Developer bot | Pull base, push namespace dev được giao | Push approved/candidate protected |
| PR CI | Pull sanitized base, push ephemeral PR nếu cần | Signing/prod token, push release, sửa policy |
| Trusted release CI | Pull verified base, push candidate, publish evidence | Tự sửa approved repo ngoài promotion policy |
| Promotion controller | Read approved candidate, publish approved artifact với audit | Chạy code PR chưa review, quản trị IAM |
| Production kubelet | Pull approved artifacts | Push, retag, delete, manage IAM |
| Registry admin | Quản trị theo break-glass/change control | Dùng admin token làm credential hàng ngày cho mọi workload |

Không đủ khi chỉ “đổi tên token”: phải kiểm tra **effective registry IAM**, workflow triggers và runner privileges.

### 21.4. Câu hỏi nâng cao

- Nếu registry không có action `promote` riêng, làm sao tách quyền bằng protected job/controller?
- Nếu chỉ có một registry instance, có thể bảo đảm dev không ghi prod bằng project-level IAM không?
- Nếu scanner cần pull mọi candidate nhưng không cần write, role nào phù hợp?
- Nếu cluster có node identity truy cập registry, quyền pull cần hạn chế theo namespace hay node pool như thế nào?
- Nếu một signer private key nằm trong job build candidate, ai có thể khiến job ký artifact tùy ý?
- Nếu PR job có quyền sửa CI config, điều kiện OIDC nào ngăn nó nhận release token?

**Rubric:** đạt khi ma trận quyền phù hợp, có cơ chế enforcement/rotation/audit, và nhận diện được PR→release trust boundary.

## 22. Bài thực hành C — Xác minh release candidate và promotion đa registry

### 22.1. Bối cảnh

Team đã build một candidate đa nền tảng từ commit `C42`:

~~~text
Source candidate:
  registry.example.test/candidates/orders-api@sha256:<IDX_C>
  linux/amd64 child digest = sha256:<AMD_C>
  linux/arm64 child digest = sha256:<ARM_C>

Staging:
  test report T1: candidate index digest <IDX_C>
  security report S1: linux/amd64 checked
  security report S2: linux/arm64 pending

Target approved registry:
  prod-registry.example.test/approved/orders-api:1.8.3
  target index digest = sha256:<IDX_P>

Observation:
  <IDX_P> khác <IDX_C>
  copy tool cho biết đã chuyển đổi manifest representation
  target signatures/referrers chưa được kiểm tra
~~~

Các ký hiệu trên là dữ liệu **giả định**. Không có registry nào thực sự được truy cập trong bài.

### 22.2. Nhiệm vụ

Người học là reviewer trước khi promote. Trả lời:

1. Có thể phê duyệt ngay vì staging T1 PASS không?
2. Bản scan chỉ `amd64` đã đủ cho index có `arm64` chưa?
3. Vì sao `IDX_P` có thể khác `IDX_C` dù app binary code logic giống?
4. Những object nào ở target phải tồn tại để Pod `arm64` pull được?
5. Chữ ký ở source subject `IDX_C` có tự hợp lệ cho `IDX_P` không?
6. Nếu referrer/SBOM bị mất trong copy, cần làm gì để policy ở target PASS?
7. Các bước xác nhận production deploy imageID đúng artifact nào?
8. Nếu thiếu evidence và business yêu cầu release gấp, quy trình ngoại lệ ra sao?

### 22.3. Ma trận gate để điền

| Gate | Hiện có | Cần thêm | PASS/FAIL |
| --- | --- | --- | --- |
| Protected source + trusted builder | Commit `C42` có metadata | Verify signer/provenance | ... |
| Candidate index identity | `IDX_C` có sẵn | Inspect descriptors/architectures | ... |
| Target index identity | `IDX_P` khác `IDX_C` | Verify rewrite và source-target mapping | ... |
| Platform `amd64` | Scan S1 | Verify scope/digest/version | ... |
| Platform `arm64` | S2 pending | Hoàn tất scan/test cần thiết | ... |
| Staging test | T1 PASS trên `IDX_C` | Kiểm tra khác biệt representation và target behavior | ... |
| Signature/attestation | Source evidence có thể tồn tại | Verify subject `IDX_P`/target referrers | ... |
| Registry IAM/immutability | Chưa rõ | Kiểm tra protected writer, retention | ... |
| Production pull/admission | Chưa triển khai | Target-side verification và canary | ... |

### 22.4. Hướng dẫn giải

**Không phê duyệt ngay**: thiếu `arm64` scan và target-side signature/referrer verification. Digest khác có thể do manifest bytes/media type/annotations/index representation thay đổi; cần đối chiếu manifests/child descriptors, lưu mapping, verify target subject và phát hành attestations/chữ ký đúng target nếu cần. Một test ở source không thay thế mọi target-side verification khi target artifact representation khác. **Không coi “digest khác” luôn là mã độc**; đó là tín hiệu cần điều tra.

### 22.5. Kiểm tra read-only bằng công cụ hỗ trợ OCI

Khi tổ chức có hai registry **được cấp quyền** và tool phù hợp, các lệnh inspect-only có thể tương tự:

~~~sh
# Chỉ đọc, thay bằng registry refs hợp lệ được cấp quyền.
docker buildx imagetools inspect \
  registry.example.test/candidates/orders-api:1.8.3-rc1

docker buildx imagetools inspect \
  prod-registry.example.test/approved/orders-api:1.8.3
~~~

Các lệnh trên cho thông tin manifest/index/platform theo khả năng tool; **không kiểm registry IAM, attestation verification hoặc scanner policy một cách đầy đủ**. Dùng công cụ/systems đã được phê duyệt để kiểm chứng những thứ còn lại. Không thử `push`/`delete` trên production registry trong bài thực hành.

### 22.6. Điều kiện đạt bài C

- Nêu được lý do không đủ evidence.
- Gắn test/scan/signature vào đúng subject index/child/platform.
- Hiểu digest có thể đổi khi copy rewrite manifest.
- Đề xuất target-side verification và mapping.
- Không đưa PR/dev token vào promotion.
- Mô tả được running digest check sau deploy.

## 23. Bài thực hành D — Diễn tập sự cố tag drift và thu hồi quyền

### 23.1. Timeline mô phỏng

~~~text
09:00  Staging test PASS image digest D1 từ registry candidates.
09:25  Release ticket approve D1.
09:40  Audit log: tag orders-api:prod đổi từ D1 sang D2.
09:41  Writer: shared-ci-robot (token dùng ở cả PR và release).
09:50  Cluster production có 4 Pod: 2 báo imageID D1, 2 báo D2.
10:02  Scan service không tìm thấy signed provenance của D2.
10:15  Platform phát hiện D2 được tạo từ một PR chưa review.
~~~

Tất cả là dữ liệu giả định cho tabletop; không có yêu cầu tấn công registry hoặc chạy container.

### 23.2. Nhiệm vụ theo vai trò

Chia nhóm:

- **Incident lead:** quyết định severity, phạm vi và bảo toàn evidence.
- **Registry owner:** kiểm IAM, audit, ref history, token rotation và cleanup hold.
- **Release owner:** xác định approved D1, signer/scan/provenance, kế hoạch rollback/rollout.
- **Kubernetes owner:** mapping Pod imageIDs, controllers, canary và policy hiện hành.
- **Application owner:** đánh giá data/secret/API impact và test functionality.

Hãy soạn kế hoạch 30 phút đầu theo thứ tự ưu tiên **không gây thêm mất dữ liệu/availability**. Kế hoạch cần:

1. Chặn đường publish mới từ `shared-ci-robot` tới approved repository.
2. Thu thập logs/audit và giữ manifest/digest references trước cleanup.
3. Xác định có Pod nào đã chạy D2 và Pod nào vẫn D1.
4. Kiểm tra D1 có còn trusted và an toàn theo CVE policy hiện hành không.
5. Cô lập/rollout D2 khỏi production bằng hành động đã phê duyệt, monitor health.
6. Revoke/rotate shared token, tạo pull-only và scoped release identities khác nhau.
7. Cập nhật policy: prod digest pinning, immutable tags, trusted signer verification.
8. Kiểm tra khả năng credential/data compromise trước khi đóng incident.

### 23.3. Câu hỏi đánh giá

- Vì sao `2 Pod D1` và `2 Pod D2` có thể xuất hiện khi dùng mutable tag?
- Đổi tag `prod` về D1 có tự khiến Pod D2 restart không?
- Có nên xóa ngay D2 khỏi registry trước khi lấy forensic evidence không?
- Nếu D1 đã có một CVE mới, phương án khôi phục nào cân bằng availability và security?
- Làm cách nào để xác định D2 có chứa credential/source nhạy cảm?
- Các lớp nào phải đổi để tránh PR→production trust boundary tái xuất hiện?
- Sau incident, cần báo cáo những artifact digests và principal nào?

### 23.4. Đáp án định hướng

Một mutable tag có thể được resolve ở những thời điểm khác nhau, khiến Pod mới và Pod cũ chạy digests khác. Đổi tag **không tự restart** các Pod đang chạy. Cần dừng đường publish, bảo toàn evidence, xác minh artifact được approve, rồi rollout bằng digest có kiểm thử. Nếu D1 không còn đạt vulnerability policy, phải chọn digest/mitigation khác; không blind rollback. Tách registry token và release identity là bắt buộc để sửa nguyên nhân gốc, không chỉ đổi tên tag.

## 24. Pseudocode kiểm soát promotion và kiểm chứng production

Pseudocode dưới đây **không phải một CI config hoặc policy engine thực thi**. Nó mô tả trách nhiệm và các điều kiện cần kiểm tra trong workflow được bảo vệ:

~~~text
INPUT:
    candidate_ref, source_commit, build_run_id
    target_repo, target_platforms
    approved_base_digests, policy_version, environment=production

require source_commit is on a protected release source/ref
require builder_identity belongs to trusted build pool
require candidate_ref resolves to an immutable digest
require candidate artifact matches declared source/materials

for platform in target_platforms:
    require corresponding child manifest present
    require SBOM/scan scope includes this platform
    require vulnerability/secret/license policy PASS

require trusted signature/provenance verification for candidate subject
require staging test subject digest matches candidate
require approval / exception evidence valid and not expired
require PR/developer identities cannot publish target_repo

promotion_result = approved_release_controller.copy_by_digest(
    candidate_ref,
    target_repo
)

verify target manifest/index/child descriptors exist and are pullable
verify source-to-target digest mapping and artifact integrity
verify signatures, SBOM and required attestations at target
if target_digest != source_digest:
    require acceptable explanation for representation difference
    ensure target subject receives/has valid evidence and trusted signature

record release version, source/target digests, signer, audit identity, time
deploy target approved digest through protected deploy controller
require admission policy verifies trusted subject and runtime baseline

observe all relevant Pods and Jobs:
    compare desired image ref to runtime imageID/manifest
    verify platform and health/readiness
    detect any unapproved digest or lingering old version

enable continuous advisory re-scan, policy drift and registry audit monitoring
~~~

### 24.1. Fail closed nhưng phải có đường phục hồi

Nếu signer verification, SBOM hoặc registry không truy cập được, có thể block release/rollout mới theo mức risk policy. Tuy vậy cần chuẩn bị trước:

- Registry mirror trusted và evidence đã sao chép đầy đủ.
- Cache được phép trên node với pin digest nếu platform hỗ trợ.
- Bản last-known-good approved digest vẫn còn và có thể pull.
- Trusted emergency release workflow có phê duyệt/expiry, không trao global admin credentials.
- Monitoring phân biệt `artifact untrusted` với `verification service unavailable` để xử lý đúng.

**Đường phục hồi** không được là “cho phép pull image bất kỳ từ Internet khi registry lỗi”.

### 24.2. Kiểm tra drift sau deploy

Một controller hoặc scheduled audit nên đối chiếu:

~~~text
Approved release record:
  image D, platform set P, release version V, policy decision E

Desired Kubernetes state:
  deployment template image D, securityContext baseline B

Observed runtime:
  Pods/Jobs imageID per platform, node/cluster, status

Outcome:
  MATCH / MISMATCH / UNKNOWN
  with evidence, reason, owner, review time
~~~

Chỉ gắn `MATCH` khi các subject/artifact mappings hợp lệ. Nếu imageID hiển thị child manifest digest khác index digest, phải resolve mối quan hệ OCI đúng trước khi đánh dấu lệch.

## 25. Những ngộ nhận phổ biến khi tách image dev, test và production

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Chỉ cần đặt tag `dev`, `test` và `prod` là đã cô lập môi trường.” | Tag là reference; phải tách quyền write/pull, identity và approval boundaries. |
| “Mỗi môi trường nhất thiết cần build image khác nhau.” | Với release thông thường, dùng **cùng tested artifact digest** cho staging và prod, config ngoài image. |
| “Đã test cùng source commit nghĩa chắc chắn same image.” | Base/dependency/toolchain/build args/timestamp có thể khác giữa builds. |
| “Có `:prod` trong tên là image đã được phê duyệt.” | Tên tag không tự là signed approval, provenance hoặc policy result. |
| “Digest là hash nên có digest là an toàn.” | Digest ràng buộc bytes, không tự xác minh publisher, CVE hay đường build. |
| “Tag version `1.8.3` luôn immutable.” | Chỉ immutable khi registry policy/permissions thật sự enforce. |
| “Tag immutability đủ thay signature.” | Immutability ngăn một số overwrite nhưng không xác minh người build/artifact được duyệt. |
| “Staging chạy latest, prod chạy latest thì chắc giống nhau.” | Tag mutable có thể resolve khác theo thời điểm/node/mirror. |
| “`imagePullPolicy: Always` khiến Pod đang chạy tự động cập nhật.” | Pull policy áp khi container được start theo semantics kubelet, không tự tạo rollout. |
| “`imagePullPolicy: IfNotPresent` làm digest pinning vô hiệu.” | Digest vẫn ràng buộc content; policy ảnh hưởng hành vi pull/local cache, không đổi ý nghĩa digest. |
| “Production image phải chứa production database password.” | Runtime Secret/workload identity nên cung cấp credential ngoài image. |
| “Dùng `ARG` để truyền token là không lộ vì chỉ dùng lúc build.” | ARG/ENV/history/logs/layers có thể lộ, dùng secret mounts phù hợp và scope hẹp. |
| “Dev image có shell/debugger không sao nếu vulnerability scan PASS.” | Debug tooling/feature/source/credential tăng attack surface và có thể không được scanner phát hiện. |
| “Push quyền vào candidate repo đồng nghĩa được push production.” | Release promotion phải là quyền/identity khác với approval gate. |
| “PR CI có secret release cũng không sao nếu chỉ build image.” | PR code có thể chạy scripts và lạm dụng credentials; cần tách untrusted jobs. |
| “OIDC tự động an toàn bất kể trust conditions.” | Cần kiểm repo/ref/environment/workflow identity, audience và scope, không chỉ bật OIDC. |
| “Robot account dùng chung mọi môi trường dễ quản lý hơn và đủ an toàn.” | Shared broad token tạo blast radius và khó revoke theo trust tier. |
| “Production pull secret nên có admin quyền để tránh 403.” | Kubelet chỉ cần pull approved repo; admin token mở rộng hậu quả khi lộ. |
| “Image được ký thì không thể chứa code độc hại.” | Ký xác nhận signer/subject, không tự đảm bảo code hoặc quá trình build sạch. |
| “Signature bất kỳ có thể dùng cho admission.” | Phải verify trusted signer/issuer/subject và release decision đúng policy. |
| “SBOM của base image đủ thay SBOM final image.” | Final build có thể thêm dependency và artifacts; scan final digest/platform. |
| “Chữ ký index tự áp như nhau cho mọi child manifest trong mọi tool.” | Subject verification phụ thuộc signature scope và consumer policy. |
| “Copy image qua registry luôn giữ nguyên digest.” | Rewrite manifest/index/metadata có thể đổi digest; cần verify target và evidence. |
| “Copy tag đồng nghĩa mọi signature/SBOM đều được copy.” | Referrers/attestations có thể không được tool chuyển; kiểm tra target side. |
| “Mirror có tag `1.8.3` là đã hoàn tất replication.” | Cần xác nhận child manifests/layers và evidence cho target architectures. |
| “Một registry nội bộ là đủ, không cần IAM tách repos.” | Internal registry vẫn có quyền push/delete và nguy cơ lateral movement. |
| “Build cache cũng là approved image.” | Cache có intermediate results/data, không phải release artifact đã qua gates. |
| “PR được ghi cache chung với release vì hash sẽ ngăn mọi vấn đề.” | Content hash không thay publisher authorization hoặc builder isolation. |
| “Prod repo chỉ chứa image đã phê duyệt nên digest nào cũng dùng được mãi.” | Advisory, risk policy và approved state có thể thay đổi theo thời gian. |
| “Nếu tag bị đổi, mọi Pod hiện tại sẽ đổi image ngay.” | Existing containers không tự thay bytes; cần xem create/restart/rollout và imageID. |
| “Rollback là di chuyển tag `prod` về giá trị cũ.” | Rollback phải chọn previous approved digest, review CVE và triển khai có audit. |
| “Xóa các images untagged không gây hậu quả.” | Digest-only deployments, index/layers, rollback và referrers có thể phụ thuộc objects đó. |
| “Retention ở prod nên ngắn giống dev để tiết kiệm.” | Prod cần giữ active/rollback/forensic artifacts; cân nhắc availability/compliance. |
| “Admission signature PASS nghĩa Pod có runtime privilege tối thiểu.” | Supply-chain trust và Pod securityContext/capabilities/RBAC là hai kiểm soát riêng. |
| “Chỉ đọc một Deployment trong Git là biết Pod thực đang chạy gì.” | Helm overlays, mutations, rollouts và runtime imageID có thể khác. |
| “Registry downtime có thể giải quyết bằng cách tắt TLS/signature rồi pull public image.” | Cần mirror trusted và đường emergency có phê duyệt, không bỏ trust chain. |
| “Chỉ cần xóa image lạ là xong incident.” | Cần bảo toàn audit, kiểm running digests, credential/data impact và root cause. |

## 26. Câu hỏi ôn tập và trả lời gợi ý

**Câu 1. Vì sao không nên để developer và release pipeline có cùng quyền push production?**  
Vì source chưa review hoặc thao tác dev có thể thay artifact production khi registry cho ghi. Tách quyền giảm đường PR/dev → release và giúp audit/thu hồi theo trust tier.

**Câu 2. Có nhất thiết build image mới cho staging và production không?**  
Không. Với cùng chức năng/version, nên build một release candidate và kiểm thử/promote đúng digest; tách runtime configuration và credentials theo môi trường. Nếu binary build variants khác thì phải scan/test/approve riêng.

**Câu 3. Tag `prod` khác digest như thế nào?**  
Tag là alias có thể di chuyển khi policy cho phép. Digest nhận diện bytes của manifest/index theo hash; vẫn cần verify nguồn, signature, policy và release evidence.

**Câu 4. Nếu hai images có cùng tag nhưng ở hai registry khác nhau, chúng có chắc là cùng artifact?**  
Không. Phải resolve manifests/digests, platforms và source-target mapping. Registry copy có thể rewrite representation, vì vậy dùng evidence và target verification.

**Câu 5. Tại sao test image A, deploy image B từ cùng commit là rủi ro?**  
Dependencies/base/toolchain/build args hoặc timestamps có thể thay output; test trên A không trực tiếp chứng minh B. Cần test lại B hoặc promote artifact A đã test.

**Câu 6. Vì sao registry namespace riêng không đủ nếu dùng chung token admin?**  
Vì một principal có quyền ở tất cả namespaces có thể vượt qua ranh giới logic. Cần effective IAM, scoped credentials và isolation của builder/CI.

**Câu 7. PR job có nên được ký image bằng production signer?**  
Không mặc định. PR chạy untrusted code và không nên có signing identity/trusted release approval; chỉ protected workflows/identity được ký theo policy.

**Câu 8. OIDC federation giải quyết vấn đề gì?**  
Nó giúp cấp credential ngắn hạn theo identity của workflow nếu trust conditions chặt, giảm phụ thuộc static tokens. OIDC không tự tách quyền nếu điều kiện repo/ref/job sai.

**Câu 9. Production `imagePullSecret` cần quyền gì?**  
Chỉ pull/read approved repositories theo scope và rotation được quản lý; không cần push/delete/registry admin.

**Câu 10. Có thể dùng immutable tag thay digest trong Deployment không?**  
Tag immutable theo registry policy giảm overwrite, nhưng vẫn cần resolve/verify artifact, signer và subject. Pin approved digest làm identity rõ và dễ đối chiếu runtime hơn.

**Câu 11. `imagePullPolicy: Always` có ngăn tag drift không?**  
Không. Nó không biến mutable tag thành immutable và không tự restart Pod khi tag đổi. Dùng digest và GitOps/admission verification.

**Câu 12. Tại sao SBOM phải gắn final digest?**  
Vì final image có thể chứa dependency/build artifacts khác base hoặc candidate khác; bản SBOM cần nêu subject/platform được phân tích để release policy kiểm tra đúng đối tượng.

**Câu 13. Một chữ ký hợp lệ có tự đảm bảo image không có CVE không?**  
Không. Signature hỗ trợ xác thực signer và artifact subject; CVE scanning, SBOM, policy và runtime risk triage là kiểm soát khác.

**Câu 14. Vì sao phải verify issuer/identity khi dùng keyless signature?**  
Vì một chữ ký từ bất kỳ identity nào không tự là release authorization. Policy phải tin signer được phép tạo artifact hoặc approval tương ứng.

**Câu 15. Tại sao một OCI index cần kiểm tra nhiều platforms?**  
Các child manifests có bytes/packages khác nhau. Một scan `amd64` không tự bao phủ `arm64`.

**Câu 16. Có thể xảy ra digest khác sau copy sang registry khác không?**  
Có, nếu manifest/index representation bị rewrite; cần đối chiếu source→target, target platforms và referrers, ký/verify đúng target digest nếu cần.

**Câu 17. Nếu mirror phục vụ tag nhưng thiếu child manifest `arm64` thì sao?**  
Node `arm64` có thể pull lỗi. Promotion phải có gate kiểm manifests/layers/platforms hoàn chỉnh tại target.

**Câu 18. Vì sao `ConfigMap` và `Secret` nên tách khỏi image?**  
Để giữ artifact thống nhất giữa staging/prod, tránh bake secrets vào layers và cho phép rotate/configure theo môi trường có kiểm soát.

**Câu 19. `ENV DB_PASSWORD=...` trong Dockerfile có rủi ro gì?**  
Giá trị có thể hiện trong image config/history và phân phối tới mọi người có quyền pull. Cần runtime Secret/workload identity, không bake credential.

**Câu 20. Release controller khác trusted build CI thế nào?**  
Builder tạo candidate và evidence; controller kiểm approval/gates rồi promote sang approved repo bằng identity riêng. Tách quyền ngăn tự approve/publish từ untrusted path.

**Câu 21. Build cache có được dùng làm source image production không?**  
Không như approved artifact. Cache chứa intermediate build results và có trust boundary/visibility riêng; release cần verify final digest và source materials.

**Câu 22. Registry tag `1.8.3` đã immutable có cần giữ previous digest cho rollback không?**  
Có. Retention và inventory phải bảo đảm artifact, layers và evidence còn có thể pull; không chỉ giữ tag hiện tại.

**Câu 23. Vì sao không nên xóa mọi untagged manifests?**  
Vì artifact có thể được deploy bằng digest, tham chiếu bởi OCI index, rollback plan hoặc referrers/attestations; cần dependency inventory và retention policy.

**Câu 24. Phát hiện prod Pod chạy digest lạ, bước đầu là gì?**  
Bảo toàn audit/evidence, xác định desired vs actual image refs, registry tag timeline, actor và các workloads bị ảnh hưởng; chặn đường publish không tin cậy trước khi khôi phục bằng digest approved.

**Câu 25. Đổi tag `prod` về digest trước đó có làm Pod đang chạy D2 tự về D1?**  
Không. Pod/container hiện tại không tự đổi image bytes; cần deployment change/rollout có kiểm soát và xác minh imageID.

**Câu 26. Tại sao cần đối chiếu `spec.containers.image` với `status.containerStatuses.imageID`?**  
Spec là desired reference; status báo artifact thực từ kubelet/runtime theo định dạng implementation. Chúng có thể khác khi dùng tag hoặc OCI index/child manifest; cần mapping đúng.

**Câu 27. Admission kiểm registry prefix thôi đã đủ không?**  
Không. Repo approved có thể chứa nhiều digests và cả drift/exception; cần trusted signature/provenance, approval subject và runtime baseline theo policy.

**Câu 28. Nếu registry certificate lỗi, có nên tắt TLS verification không?**  
Không. Cần sửa trust chain/CA, endpoint và TLS configuration đúng; tắt verification làm tăng nguy cơ MITM hoặc giả mạo.

**Câu 29. Một registry private có cần bảo vệ quyền pull không?**  
Có. Pull có thể làm lộ code, dependency metadata, intermediate layers hoặc dữ liệu nội bộ; quyền đọc phải theo chính sách dữ liệu.

**Câu 30. Nếu image đã approved nhưng xuất hiện CVE đang được khai thác thì làm gì?**  
Tái đánh giá các running digests theo affected package/exploitability, có thể revoke deploy approval, hạn chế exposure, rebuild patch và rollout digest mới, giữ audit/ngoại lệ có hạn.

**Câu 31. Staging khác prod về network và token; test same image có đủ không?**  
Không hoàn toàn. Same artifact giải quyết drift của code/dependency, nhưng config/RBAC/network/Secret differences phải được test/review riêng.

**Câu 32. Có nên cấp quyền publish production cho scanner để nó cập nhật SBOM không?**  
Thông thường không cần. Scanner nên pull và ghi report/attestation theo scope được phê duyệt, không có quyền thay final image manifest.

**Câu 33. Vì sao phải xác định source-target digest mapping khi promotion?**  
Vì target manifest có thể được rewrite; evidence và admission phải hiểu artifact thực nào ở đích tương ứng source candidate và được ký/approve đúng subject.

**Câu 34. Điều kiện nào cho phép dùng image dev trong production tạm thời?**  
Không mặc định. Chỉ trong quy trình break-glass có đánh giá artifact, signer, secrets, quyền runtime, business impact, approval và expiry rõ; tốt hơn là tạo trusted candidate/release artifact.

**Câu 35. Tại sao không dùng registry admin token để khắc phục `ImagePullBackOff`?**  
Vì mở rộng bề mặt từ quyền đọc sang push/delete/IAM, làm một lỗi pull trở thành rủi ro chiếm registry. Chẩn đoán nguyên nhân và cấp pull-only identity đúng scope.

**Câu 36. Mục tiêu cuối cùng của phân tách image là gì?**  
Bảo đảm image từ source chưa đáng tin không vượt qua CI/release boundary, artifact production có thể truy vết và xác minh, và mỗi môi trường chỉ có quyền phù hợp; cùng lúc giữ build/release/rollback khả dụng.

## 27. Checklist production readiness: phân tách image và bảo vệ registry

### 27.1. Repository, danh tính và quyền

- [ ] **Trust zones:** đã có phân tách logic/vật lý rõ giữa dev, PR, candidate, approved và build cache.
- [ ] **Repository ownership:** mọi repo có owner, business purpose và data classification.
- [ ] **Effective IAM:** đã kiểm tra thực tế ai được pull/push/delete/tag/promote/manage policy; không dựa tên role.
- [ ] **PR isolation:** fork/PR jobs không có write access vào candidate/prod hoặc signing credentials.
- [ ] **Trusted builder:** chỉ nguồn đã được review và workflow được bảo vệ mới tạo release candidate.
- [ ] **Promotion identity:** khác build/PR identity, chỉ thực hiện theo signed policy/approval và có audit.
- [ ] **Production pull:** kubelet/node identity hoặc `imagePullSecret` chỉ có pull approved repo.
- [ ] **Credentials:** ưu tiên short-lived/OIDC scoped token; static robot tokens có rotation/expiry/revoke.
- [ ] **Registry administration:** có quyền break-glass tách biệt, MFA/SSO nếu hỗ trợ, audit và change approval.
- [ ] **Policy changes:** ai có thể tắt tag immutability, xóa logs hoặc thay retention được kiểm soát.
- [ ] **TLS/private endpoints:** registry, mirror và proxies dùng trust chain phù hợp; không tắt verify.

### 27.2. Artifact identity và quy trình build/promote

- [ ] **Base images:** được pin digest, verify publisher/provenance và scan theo chính sách.
- [ ] **Dependencies:** có lock/snapshot/hash phù hợp, giảm build drift.
- [ ] **Builder:** cô lập untrusted PR và protected release, không cấp Docker/CRI socket không cần.
- [ ] **Build once:** candidate được build một lần cho release, ghi final digest rõ.
- [ ] **Tag policy:** release tags immutable hoặc protected; không deploy chỉ bằng `latest`/`stable` mutable.
- [ ] **Multi-platform:** có inventory index + child manifests và scan/test target architectures.
- [ ] **Test binding:** integration/UAT/staging results gắn candidate digest thực, không chỉ source commit.
- [ ] **Promotion gate:** scan/SBOM/secret/license checks, provenance, test và approval đạt policy.
- [ ] **Source-target mapping:** nếu copy qua registry đổi manifest digest, đã ghi mapping và verify subject mới.
- [ ] **Evidence copying:** signatures, SBOM/referrers/attestations có sẵn tại target và đúng digest.
- [ ] **Approved repo:** chỉ release principal được publish, producer và consumer quyền tách.
- [ ] **Release record:** có commit, CI run, platform, source/target digest, signer, approver và thời điểm.
- [ ] **Rollback:** biết previous approved digest nào còn pull được; review risk trước khi dùng.

### 27.3. Tách config/runtime và Kubernetes

- [ ] **Same artifact:** staging và production dùng đúng candidate/approved runtime digest trong phạm vi mục tiêu.
- [ ] **Runtime config:** database endpoints, feature flags, domains, storage và telemetry được quản lý ngoài image.
- [ ] **Secrets:** không nằm trong image layers, `ARG`/`ENV`/logs, và được scope theo environment.
- [ ] **ServiceAccount/RBAC:** workload identity quyền tối thiểu, tách với registry pull/push identity.
- [ ] **Image references:** Deployment/Pod templates dùng approved digest hoặc cơ chế pinning/verify tương đương.
- [ ] **Admission:** enforce trusted registry, issuer/signer/subject, policy exception và runtime baseline.
- [ ] **Image pull:** credential/CA/replication hoạt động khi scale-out/rollout mới.
- [ ] **Security context:** non-root, capabilities, seccomp/LSM, readonly rootfs và volume permissions phù hợp.
- [ ] **Network:** NetworkPolicy/Ingress/egress và cloud IAM được đánh giá theo prod actual state.
- [ ] **Runtime evidence:** tất cả relevant Pods/Jobs có imageID/digest mong muốn, không còn lingering unapproved image.
- [ ] **Drift:** GitOps desired state, admission results và runtime inventory được đối chiếu.
- [ ] **Canary/rollback:** có test health, performance, logs, business behavior và decision record.

### 27.4. Registry vận hành, bảo mật và phục hồi

- [ ] **Audit:** logs push/pull/tag/delete/IAM/policy changes có retention và phân quyền.
- [ ] **Immutability:** production release tags/objects được bảo vệ theo khả năng registry.
- [ ] **Retention:** active/rollback/forensic digests và signatures/SBOM/referrers được giữ đủ lâu.
- [ ] **Cleanup:** có dry-run, inventory digest consumers và approval trước delete.
- [ ] **Quota:** PR/dev/cache không gây đầy storage cho production.
- [ ] **Replication:** target có đủ index/child/layers và evidence, không chỉ tag.
- [ ] **Availability:** có mirror trusted, backup/DR và phương án khi verification/registry unavailable.
- [ ] **CVE re-scan:** chạy lại với advisory mới trên deployed digests.
- [ ] **Alerts:** phát hiện prod repo writes lạ, unsigned image, tag drift, permission changes.
- [ ] **Incident response:** token revoke, evidence preservation, mapping running digests và trusted recovery sẵn sàng.
- [ ] **Exceptions:** có owner, phạm vi digest/environment, expiry và kiểm soát bù.
- [ ] **Review cadence:** kiểm tra định kỳ IAM, signer identities, builder configuration và runtime drift.

### 27.5. Mẫu phiếu phê duyệt trước khi promote

| Hạng mục | Câu hỏi kiểm chứng | PASS / FAIL / UNKNOWN |
| --- | --- | --- |
| Source authority | Commit thuộc protected source? Review/approval hợp lệ? | ... |
| Builder identity | Workflow/builder thuộc trusted pool và source materials khớp? | ... |
| Candidate | Image/index digest xác định rõ, không phải tag mutable? | ... |
| Platforms | Child manifests, SBOM/scan/test đủ target architectures? | ... |
| Vulnerability | Findings/CVE/VEX/exception được triage theo policy, có thời điểm? | ... |
| Secrets | Image/intermediate layers không mang credentials nhạy cảm theo kiểm tra hiện có? | ... |
| Signature | Subject + trusted signer/issuer/provenance được verify? | ... |
| Testing | Staging/CI chạy **đúng candidate digest** và có evidence? | ... |
| Promotion IAM | Chỉ release controller được write target, audit hoạt động? | ... |
| Target representation | Source-target digest mapping và manifest integrity đã verify? | ... |
| Referrers | Signatures, SBOM, attestations khả dụng tại registry đích? | ... |
| Cluster admission | Policy verify đúng target subject/digest và runtime constraints? | ... |
| Pull availability | Prod nodes có pull-only credential, TLS/registry/mirror đã kiểm? | ... |
| Rollback | Previous approved artifact và plan hợp lệ? | ... |
| Approval | Owner, approver, change ID, thời điểm và residual risk rõ? | ... |

**Không coi UNKNOWN là PASS**, đặc biệt với signer identity, digest mapping hoặc môi trường production. Khi thực tế có ngoại lệ, ghi owner và expiry; một nút “approve anyway” không có audit là đường phá trust boundary.

### 27.6. Mẫu hồ sơ release đầy đủ

~~~text
RELEASE ID:
Application / owner:
Environment: staging / production
Source repository + protected commit:
Trusted builder identity / CI run:
Base image digests + dependency locks:
Candidate reference + index digest:
Target platform child manifest digests:
SBOM IDs / subjects:
Vulnerability scan IDs / DB dates:
Secret/license/QA gates:
Signature/provenance issuer + policy:
Staging test result + running imageID:

Promotion:
  Source repo/digest:
  Target registry/repo/digest:
  Manifest/index equivalence evidence:
  Signature/attestation/referrer verification:
  Promotion actor, approval ID, time:

Production:
  Deployment manifests/revision:
  Admission policy result:
  Pull identity scope / registry availability:
  Actual runtime Pod/Job imageIDs:
  Health/performance/observability result:
  Previous approved rollback digest:

Risk:
  Remaining findings/exceptions:
  Owner/expiry/re-review conditions:
  Incident and credential rotation contacts:
~~~

Hồ sơ chỉ nên chứa **references và metadata cần thiết**; không đưa registry passwords, private signing keys, cloud tokens hoặc Secret values vào artifact.

## 28. Kết luận: tách môi trường bằng quyền, giữ release bằng định danh

**Tách image phát triển, thử nghiệm và sản xuất** không phải là tạo ba tag trông khác nhau cho cùng một repository. Đây là việc thiết lập **ranh giới tin cậy có thể kiểm tra**: developer và PR chỉ được build/publish trong phạm vi của họ; trusted CI tạo release candidate; scanner/tester kiểm tra đúng digest; release controller promote artifact đã qua gates; production cluster chỉ được pull và chạy artifact được phê duyệt.

Luồng thường đáng tin nhất là **protected source → trusted build → candidate digest → SBOM/CVE/secret scan + provenance/signature → test/staging trên cùng artifact → approval/promotion → production deploy bằng approved digest → giám sát actual runtime imageID**. Khi copy sang registry khác làm đổi manifest, phải verify target và gắn lại bằng chứng đúng subject. Đồng thời giữ config/Secrets/RBAC/NetworkPolicy theo môi trường ở runtime thay vì đóng gói credentials production vào image.

Trong DevSecOps container security, ranh giới này làm giảm khả năng một image dev chưa review được phát hành nhầm, tăng khả năng xử lý CVE/rollback và giúp điều tra sự cố bằng bằng chứng từ source, registry và Kubernetes. **Sự bảo vệ thực sự đến từ IAM, định danh bất biến, trusted evidence, kiểm tra runtime và kỷ luật vận hành — không đến từ tên `dev`, `test` hay `prod` trên một tag.**
