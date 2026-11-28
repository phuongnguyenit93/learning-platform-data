# Artifact access: phân quyền truy cập hiện vật trong CI/CD

## Mục tiêu bài học

Trong chương **CI/CD** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, bài học này giải thích cách bảo vệ **artifact** (hiện vật build và phát hành) bằng chính sách cấp quyền theo **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**. Phạm vi bao gồm RBAC, ABAC, quyền theo repository, environment, đối tượng và tenant; kiểm tra tại server; quản lý policy, audit và kiểm thử lỗ hổng truy cập trong quy trình build–publish–deploy.

Sau bài học, bạn có thể:

- Xác định artifact nào là riêng tư hoặc nhạy cảm và ai cần đọc, upload, publish, promote, xóa hay triển khai chúng.
- Phân biệt **xác thực danh tính pipeline**, **phân quyền trên artifact** và **kiểm tra tính toàn vẹn/nguồn gốc artifact**.
- Thiết kế quyền tối thiểu cho developer, CI builder, release publisher, deployment workload, security scanner và quản trị kho.
- Bảo vệ ranh giới repository/tenant, nhánh hoặc tag đã được xác minh, môi trường staging/production và phiên bản artifact.
- Giảm nguy cơ từ pull request không tin cậy, credential dài hạn, package poisoning, tag overwrite, link tải có chữ ký và cache cấp quyền.
- Xây dựng policy-as-code, ví dụ kiểm tra quyền phía server và ma trận negative authorization tests cho cả registry, object storage và deployment.

## 1. Artifact là gì và tại sao phải cấp quyền riêng?

Một CI/CD pipeline có thể tạo nhiều loại artifact:

| Loại artifact | Ví dụ | Rủi ro truy cập sai |
| --- | --- | --- |
| Container image | `registry.example/team-a/invoice-api@sha256:...` | Người lạ tải image riêng tư, overwrite tag hoặc chèn image độc hại |
| Build output | File `.jar`, `.zip`, binary, bundle frontend | Thay nội dung để ảnh hưởng bản release |
| Package | Thư viện nội bộ qua package registry | Lộ mã nguồn hoặc phát hành package giả |
| Test report/log | Kết quả unit/integration/security scans | Lộ thông tin dự án, tên hệ thống, dữ liệu thử nghiệm hoặc secret bị log sai |
| SBOM / provenance / attestation | Danh sách thành phần, thông tin build, chứng thực nguồn | Giả mạo bằng chứng phát hành hoặc lộ metadata nhạy cảm |
| Deployment manifest | Helm chart, manifest Kubernetes, template IaC | Tác động cấu hình deploy và đường cấp quyền |
| Release archive | File được khách hàng hoặc deployer tải | Lộ bản chưa công bố, phân phối phiên bản không được duyệt |

Trong bài này, **artifact access** là quyền thao tác với các hiện vật đó trong kho: upload, đọc, liệt kê, cấp link tải, xóa, thay metadata, promote hoặc yêu cầu deployment. Không nên gom tất cả thành một quyền `artifact:*`, bởi **được tải artifact** không mặc nhiên được **phát hành một bản production**.

### Ba lớp bảo vệ khác nhau

1. **Authentication:** biết caller là developer, một build job từ repository nào, một deployer hay một workload identity nào; credential/token đã được xác minh.
2. **Authorization:** caller đó có được thực hiện **action cụ thể trên artifact cụ thể**, trong repository, tenant và environment đang yêu cầu không?
3. **Integrity & provenance:** bytes tải xuống có đúng digest; artifact có được ký/chứng thực từ quy trình build đáng tin và đáp ứng policy phát hành không?

Ba lớp bổ sung nhau, không thay thế nhau. Một image có digest đúng vẫn có thể do người không có quyền publish tải lên; một tài khoản được phép publish vẫn có thể tải nhầm nội dung độc hại; một chữ ký hợp lệ không chứng minh người gọi API hiện tại được quyền xem artifact riêng tư.

## 2. Mô hình subject–action–resource–context

Ví dụ yêu cầu tạo link tải một image:

```text
subject = {
  kind: "workload",
  id: "deploy-prod",
  issuer: "trusted-ci-issuer",
  repository: "team-a/invoice-api",
  workflow_identity: "release-deploy"
}
action = "artifact:download"
resource = {
  kind: "oci-image",
  digest: "sha256:<digest>",
  repository: "team-a/invoice-api",
  tenant: "team-a",
  classification: "internal",
  environment: "production"
}
context = {
  target_environment: "production",
  release_approval: "approved-release-42",
  session_active: true,
  policy_version: "artifacts-v8"
}
```

Từng chiều cần được lấy từ **nguồn có thẩm quyền**:

| Chiều | Nguồn đáng tin | Sai lầm thường gặp |
| --- | --- | --- |
| Subject | Token user/workload đã xác minh issuer, audience, chữ ký, expiry, claims và session/revocation theo chính sách | Tin header `X-CI-Job` hoặc tên repository do client tự khai |
| Action | Operation server thực sự chuẩn hóa: read, upload, publish, promote, delete, deploy | Dùng chung quyền `write` cho upload test và publish release |
| Resource | Metadata registry/object storage: owner repo, namespace, tenant, digest, classification, trạng thái | Chỉ lấy project/tenant từ URL và tin ngay |
| Context | Workflow/ref/environment đã xác minh, approval, branch protection, policy revision, thời gian | Cho caller gửi `approved=true` trong request body |

Định danh artifact có thể theo **repository + package name + version**, **OCI digest**, **object key + version ID** hoặc bộ khóa khác. Để tránh truy cập ngang, hệ thống phải phân giải metadata thực tế, không chỉ kiểm tra người gọi có một role chung.

### Quyền được tổ chức theo phạm vi

```text
role: artifact-reader
permission: artifact:download
scope: tenant=team-a, repository=team-a/invoice-api

role: artifact-builder
permissions: artifact:upload_draft, artifact:read_draft
scope: repo=team-a/invoice-api, environment=ci

role: release-publisher
permissions: artifact:publish, artifact:promote
scope: repo=team-a/invoice-api, environment=production
requires: approved_release + protected_ref
```

Đây là **ví dụ policy**, không phải cấu hình có hiệu lực sẵn trong một sản phẩm. Khi triển khai, phải ánh xạ quyền sang IAM/registry/API thật và xác minh cách engine kết hợp allow/deny, áp dụng tenant và inheritance.

## 3. Ranh giới tin cậy trong pipeline

```mermaid
flowchart LR
    DEV[Developer / Pull request] --> SCM[Source repository]
    SCM --> CI[CI runner / Builder]
    CI -->|Upload draft| REG[(Artifact Registry)]
    CI --> ATTEST[Build provenance / SBOM]
    ATTEST --> REG
    REVIEW[Release approval] --> REL[Release publisher]
    REG -->|Read verified digest| REL
    REL -->|Promote approved digest| PROD[(Production repository)]
    PROD -->|Pull exact digest| DEPLOY[Deployment workload]
    IAM[Identity & Policy Service] --> CI
    IAM --> REG
    IAM --> REL
    IAM --> DEPLOY
    REG --> AUDIT[(Audit)]
    REL --> AUDIT
    DEPLOY --> AUDIT
```

Những trust boundary quan trọng:

1. **Contributor → repository:** một pull request, kể cả từ fork hoặc người có quyền đọc code, không đương nhiên đáng tin để nhận secret hoặc quyền publish.
2. **Source control → CI runner:** nội dung trong branch có thể thay đổi script build; một runner thực thi code không tin cậy phải có quyền/tài nguyên tách biệt.
3. **CI runner → artifact registry:** runner cần quyền **upload theo đúng namespace tạm**, không phải quyền delete hoặc overwrite mọi package.
4. **Draft → release:** hành vi promote cần bằng chứng build, approval, branch/ref được bảo vệ và quyền của publisher độc lập.
5. **Registry → deployment:** deployment phải được quyền lấy **đúng image/digest đã được duyệt**; không chỉ tin một tag có thể thay đổi.
6. **Artifact metadata → tenant:** owner, repository và classification phải do hệ thống quản lý artifact xác lập; client không thể đổi metadata để chiếm artifact của team khác.

Một pipeline có thể đi qua nhiều tài khoản cloud hoặc tổ chức. Ranh giới đó cần được biểu diễn trong role trust policy, quyền truy cập kho, endpoint mạng và quyết định authorization ở từng bước.

## 4. Ma trận quyền và separation of duties

Phân chia các thao tác theo trách nhiệm thay vì dùng một token toàn quyền cho cả pipeline:

| Principal | Download draft | Upload draft | Publish/promote production | Delete production | Deploy production |
| --- | --- | --- | --- | --- | --- |
| Developer được cấp quyền repo | Có trong repo của mình | Thường không trực tiếp; tùy quy trình | Không theo mặc định | Không | Không |
| Pull-request job không tin cậy | Chỉ artifact public hoặc fixture được phép | Chỉ vùng tạm cô lập nếu cần | **Không** | **Không** | **Không** |
| Trusted build job | Có theo repo | Có, chỉ namespace build | Không | Không | Không |
| Security scanner | Có theo phạm vi đã duyệt | Có thể ghi report vào vùng riêng | Không | Không | Không |
| Release publisher | Đọc digest đã kiểm tra | Không cần ghi draft | Có khi đủ approval/ref/provenance | Không theo mặc định | Không |
| Production deployer | Chỉ download image/manifest được duyệt | Không | Không | Không | Có theo environment được cấp |
| Registry administrator | Theo nhiệm vụ | Theo nhiệm vụ | Theo policy/approval | Quyền đặc biệt có audit | Không mặc định |

**SoD (Separation of Duties)** có thể quy định người tạo bản build không tự ý duyệt và promote bản đó khi thay đổi có độ nhạy cao. Quy trình không nhất thiết đòi hai con người cho mọi dự án, nhưng phải chỉ rõ **đâu là bước kiểm tra độc lập**, guardrail nào bảo vệ release và lý do chấp nhận rủi ro nếu có ngoại lệ.

### Hành động cần tách tên rõ

- `artifact:list`: xem metadata và danh sách; danh sách cũng có thể tiết lộ thông tin.
- `artifact:download`: lấy bytes, layer OCI, file log, SBOM; có thể cần quyền riêng theo phân loại.
- `artifact:upload_draft`: tạo blob/manifest mới trong vùng CI; không mặc nhiên trở thành release.
- `artifact:publish`: đánh dấu một artifact đủ điều kiện phân phối hoặc tạo package version trong registry.
- `artifact:promote`: chuyển/công bố **digest đã kiểm chứng** từ staging sang production.
- `artifact:overwrite_tag`: thay tag trỏ tới digest; cần hạn chế vì thay đổi nội dung được triển khai.
- `artifact:delete`: xóa artifact/blob/version; tác động khôi phục, kiểm toán và retention.
- `artifact:manage_acl`: thay policy truy cập kho; nguy cơ cao hơn tải file thông thường.
- `deployment:execute`: triển khai artifact đã phê duyệt đến environment đích, kiểm soát riêng.

Ngay cả khi registry chỉ cung cấp quyền thô như pull/push/delete, có thể cần **service điều phối/phát hành** áp thêm điều kiện để giữ ranh giới nghiệp vụ.

## 5. Danh tính pipeline và credential có tuổi thọ ngắn

### 5.1. Không dùng một secret tĩnh cho mọi job

Phản ví dụ thường gặp: đặt token có quyền push/delete toàn bộ registry vào biến bí mật của mọi workflow, rồi cho pull-request job chạy các script từ contributor. Nếu script bị thay đổi, token có thể bị lạm dụng ngoài phạm vi xây dựng.

Thay vào đó:

1. Phân loại job **untrusted PR**, **trusted branch build**, **release publisher**, **deployer**.
2. Mỗi job nhận **workload identity riêng**, với quyền tối thiểu và thời hạn ngắn.
3. Khi dùng OIDC federation, dịch vụ IAM phải xác minh **issuer, audience, subject và các claim ràng buộc repo/workflow/ref/environment** trước khi cấp credential.
4. Chỉ trusted job đáp ứng điều kiện đã xác minh mới được exchange sang quyền publish/deploy.
5. Không cho job từ fork/PR chưa tin cậy truy cập release secrets hoặc privileged signing credential.
6. Mỗi credential cần có TTL, scope, log issuance và khả năng thu hồi; không in token ra build logs.

**OIDC token không tự cấp quyền registry.** Nó cung cấp một thông tin danh tính có thể kiểm chứng; trust policy của IAM và permission của role được cấp sau đó mới xác định job được thao tác gì.

### 5.2. Ví dụ policy tin cậy cho release workload

Tài liệu khai báo **minh họa**, không phải cú pháp trực tiếp của bất kỳ cloud IAM nào:

```yaml
policy_id: cicd-publisher-trust
subject_kind: oidc_workload
trusted_issuer: https://ci-issuer.example
required_audience: artifact-publisher
required_claims:
  repository: team-a/invoice-api
  workflow_identity: verified-release-workflow
  ref_type: protected_tag
  environment: production
granted_role: release-publisher
permission_scope:
  repository: team-a/invoice-api
  actions:
    - artifact:read_draft
    - artifact:promote
session_max_seconds: 900
requires:
  - approved_release
  - artifact_digest_verified
  - provenance_verified
```

**Không tin client tự khai** `protected_tag` hoặc `approved_release`. Bên cấp role cần xác minh claim đã ký, và bên xử lý promote phải kiểm tra trạng thái phê duyệt từ hệ thống được phép quyết định; các claim mô tả môi trường có thể khác nhau theo nhà cung cấp CI.

### 5.3. Workflow từ branch không tin cậy

Một workflow trên branch hoặc pull request có thể chạy code thay đổi bởi contributor. Khi source không đáng tin, tránh:

- Cấp credential production, token phát hành, signing key hoặc write permission của registry.
- Dùng artifact do PR cung cấp để làm script privileged mà không kiểm tra nội dung và provenance.
- Tự động trao quyền publish khi tên branch/tag trong payload trùng một chuỗi `main` hay `release`.
- Tin metadata do artifact tự kèm như `approved=true`, `repository=team-a` hoặc `tenant=prod`.

Có thể tách workflow thành **untrusted build/test** chỉ tạo artifact tạm và **trusted promotion** kiểm tra digest/provenance, approval và chính sách trước khi sao chép hoặc publish.

## 6. Phân quyền theo artifact và bất biến nội dung

### Tag/version khác digest

```text
registry.example/team-a/invoice-api:stable
registry.example/team-a/invoice-api@sha256:<digest>
```

**Tag** hoặc version alias có thể thay đổi nội dung đích nếu registry cho phép ghi đè. **Content digest** ràng buộc bytes/manifest được tham chiếu, hỗ trợ triển khai chính xác bản đã duyệt. Với registry hỗ trợ immutable tags/versions, nên bật cho vùng release theo chính sách; việc chống overwrite cần kiểm tại server/registry, không chỉ là quy ước.

Một chuỗi digest trong request vẫn phải được **kiểm tra tồn tại, namespace và quyền**. Không vì caller biết digest mà cho phép kéo một artifact riêng tư của tenant khác. Với OCI images, quyền pull còn liên quan đến manifest và layer/blobs; registry cần bảo vệ đầy đủ các endpoint truy xuất chúng.

### Chứng thực nguồn gốc không đồng nghĩa quyền đọc/ghi

Một quy trình phát hành đáng tin có thể yêu cầu:

- Artifact có digest nhất quán với bản build và manifest.
- Provenance/attestation được tạo bởi builder được tin cậy, gắn đúng source repo, commit, workflow và bản phát hành.
- Chữ ký và certificate/trust root được xác minh theo chính sách; không chỉ kiểm tra trường `signature` tồn tại.
- Mã nguồn đến từ ref hoặc commit phù hợp, quá trình build đạt kiểm thử và approval cần thiết.
- Registry lưu artifact ở namespace được phép và không cho promote một digest không nằm trong phạm vi đã duyệt.

Khi kiểm tra chữ ký thành công, hệ thống chỉ có bằng chứng về tính toàn vẹn/nguồn gốc theo trust policy. Nó **không thay thế** việc kiểm tra user/workload có quyền promote hoặc deploy.

## 7. Ví dụ Policy-as-Code cho quyền truy cập artifact

Chúng ta xây một policy minh họa cho kho artifact nhiều tenant. Danh tính caller và metadata artifact phải lấy từ token/registry đã xác minh, không lấy từ JSON chưa tin cậy.

```text
ALLOW artifact:download iff
  caller đã xác thực
  AND caller được cấp read scope của artifact.repository + artifact.tenant
  AND artifact.visibility cho phép caller hiện tại
  AND artifact.state không bị quarantine/revoked
  AND mọi điều kiện classification và data boundary được đáp ứng

ALLOW artifact:upload_draft iff
  caller là trusted builder của repository đích
  AND chỉ được tạo trong CI staging namespace được cấp
  AND upload không overwrite release artifact hiện hữu

ALLOW artifact:promote iff
  caller là release publisher được ủy quyền trong repo + environment đích
  AND commit/ref/workflow identity đã xác minh đúng chính sách
  AND release approval hợp lệ và chưa hết hạn
  AND digest tồn tại trong staging namespace đã kiểm chứng
  AND provenance, integrity, tests và classification đạt yêu cầu
  AND promotion thực thi atomic hoặc có cơ chế idempotency an toàn

Otherwise DENY; thiếu dữ liệu bắt buộc hoặc PDP không đánh giá được
thì không cấp quyền và không thực hiện thao tác.
```

### Bảng quyết định

| Caller / action | Resource/context | Kỳ vọng |
| --- | --- | --- |
| Builder A / upload draft | Repo A, namespace CI của A | **ALLOW** |
| Builder A / upload draft | Namespace repo B | **DENY** |
| PR job chưa tin cậy / promote | Production repo A | **DENY** |
| Publisher A / promote | Digest A, approved release, protected ref | **ALLOW** |
| Publisher A / promote | Digest A nhưng approval hết hạn | **DENY** |
| Publisher A / promote | Digest thuộc repo B | **DENY** |
| Publisher A / promote | Digest không khớp attestation | **DENY** |
| Deployer production / pull | Digest được phép trong production | **ALLOW** |
| Deployer production / push/delete | Production repository | **DENY** |
| Developer repo A / download | Artifact private của repo B | **DENY** |
| Anonymous / download | Artifact public được công bố và không bị chặn | **ALLOW** nếu policy public cho phép |
| Anonymous / download | SBOM hoặc log private | **DENY** |
| Scanner / upload report | Vùng report của repo A | **ALLOW** trong phạm vi riêng |
| Scanner / delete package | Bất kỳ release artifact | **DENY** |
| Admin repo A / change ACL | Artifact repo B | **DENY** trừ quyền quản trị liên tenant đặc biệt |
| Caller bất kỳ / action | PIP/policy không thể xác minh thuộc tính quan trọng | **Không ALLOW; fail closed** |

Quy tắc riêng cho artifact **public** có thể cho phép download không cần login, nhưng vẫn cần xác minh tài nguyên thực sự đã được công bố là public. Tránh suy ra public chỉ vì object storage trả một URL không yêu cầu cookie.

## 8. Kiểm tra quyền tại server: ví dụ TypeScript

Ví dụ sau minh họa **quyết định cấp link download** và **promote release**. Hàm xác thực, truy vấn metadata, IAM và phê duyệt được giả định đã hiện thực đúng; đây không phải đoạn ứng dụng độc lập có thể chạy ngay.

```typescript
type Caller = {
  principalId: string;
  principalKind: "user" | "workload";
  issuer: string;
  repositoryScopes: ReadonlySet<string>;
  artifactReadScopes: ReadonlySet<string>;
  releasePublisherScopes: ReadonlySet<string>;
};

type Artifact = {
  digest: string;
  tenantId: string;
  repositoryId: string;
  visibility: "public" | "private";
  state: "draft" | "verified" | "released" | "quarantined";
  classification: "standard" | "sensitive";
};

type TrustedReleaseContext = {
  environment: "staging" | "production";
  repositoryId: string;
  approvedTenantId: string;
  approvedArtifactDigest: string;
  protectedRefVerified: boolean;
  approvalActive: boolean;
  provenanceVerified: boolean;
  digestVerified: boolean;
  buildChecksPassed: boolean;
};

function canDownloadArtifact(
  caller: Caller | null,
  artifact: Artifact
): boolean {
  if (artifact.state === "quarantined") return false;
  if (artifact.visibility === "public" &&
      artifact.state === "released" &&
      artifact.classification === "standard") return true;
  if (!caller) return false;

  const scope = artifact.tenantId + "/" + artifact.repositoryId;
  if (!caller.repositoryScopes.has(scope)) return false;
  return caller.artifactReadScopes.has(scope);
}

function canPromoteArtifact(
  caller: Caller,
  artifact: Artifact,
  ctx: TrustedReleaseContext
): boolean {
  if (caller.principalKind !== "workload") return false;
  const scope = artifact.tenantId + "/" + artifact.repositoryId;
  if (!caller.repositoryScopes.has(scope)) return false;
  if (!caller.releasePublisherScopes.has(scope)) return false;
  if (artifact.state !== "verified") return false;
  if (ctx.repositoryId !== artifact.repositoryId) return false;
  if (ctx.approvedTenantId !== artifact.tenantId) return false;
  if (ctx.approvedArtifactDigest !== artifact.digest) return false;
  if (ctx.environment !== "production") return false;
  return ctx.protectedRefVerified &&
    ctx.approvalActive &&
    ctx.provenanceVerified &&
    ctx.digestVerified &&
    ctx.buildChecksPassed;
}

async function issueArtifactDownload(req: Request, res: Response) {
  const caller = await authenticateOptionalCaller(req);
  // Metadata lấy từ server; không tin tenant/repo client tự gửi.
  const artifact = await registry.findByDigest(
    req.params.repositoryId, req.params.digest
  );
  if (!artifact) return res.status(404).end();
  if (!canDownloadArtifact(caller, artifact)) {
    return res.status(404).end(); // Che giấu theo contract.
  }
  const url = await storage.createShortLivedReadUrl({
    objectKey: await registry.canonicalObjectKey(artifact),
    expiresInSeconds: 60
  });
  res.set("Cache-Control", "private, no-store");
  return res.status(200).json({ download_url: url });
}
```

Các điểm cần hoàn thiện khi triển khai thực tế:

- `Caller` phải được tạo từ credential đã xác thực; `repositoryScopes` và `artifactReadScopes` cần đủ mới, xử lý grant bị thu hồi, expiry và phân loại dữ liệu. Role issuer/workload identity phải được policy kiểm tra đầy đủ, không chỉ nhìn `principalKind`.
- `Artifact` phải được phân giải từ **namespace đã xác minh**; endpoint phải chống việc nhận digest có thật ở tenant B rồi tìm nhầm theo tenant A.
- Nếu `artifact.state` hoặc `classification` không được tải/chứng minh đáng tin, không mặc định cho đọc.
- **Public artifacts** cần chính sách công bố riêng và có thể dùng public CDN; metadata, SBOM hoặc log đi kèm không mặc nhiên public cùng image.
- `TrustedReleaseContext` phải được backend xây dựng từ dữ liệu phê duyệt/workflow đã xác minh; approval và provenance cần ràng buộc **đúng tenant, repository và digest**. Không tin body `approvalActive=true` hoặc `provenanceVerified=true`.
- Việc promote thật cần transaction, cơ chế idempotency/compare-and-swap, bảo vệ tag bất biến và audit commit; hàm `canPromoteArtifact` chỉ là bước quyết định, **không đủ để đảm bảo thao tác ghi atomic**.
- Server phải kiểm tra quyền **trước khi cấp signed URL** và cân nhắc khả năng thu hồi URL đã phát hành. Quyền download trên registry/storage cũng phải hạn chế blob, manifest và endpoint redirect phù hợp.

## 9. Signed URL, cache và nguy cơ lộ artifact

Nhiều hệ thống tạo **pre-signed URL** hoặc token tải xuống tạm thời để tránh chuyển toàn bộ bytes qua API. Một signed URL thường là **bearer capability**: ai có URL còn hạn có thể truy cập theo phạm vi URL cho phép, kể cả khi họ không có session của ứng dụng.

Vì vậy cần thiết kế:

| Vấn đề | Yêu cầu |
| --- | --- |
| **Cấp URL** | Kiểm tra authorization trước khi cấp; chỉ cho object/key/version đã được xác minh |
| **Giới hạn** | Quyền đọc-only, TTL ngắn, phương thức cụ thể; giới hạn phạm vi hoặc điều kiện phù hợp |
| **Lộ URL** | Không log URL có chữ ký đầy đủ, không đưa vào analytics/referrer hay gửi tới đối tượng không liên quan |
| **Thu hồi** | Xác định cơ chế hết hạn, xóa/khóa object hoặc chính sách storage; không hứa thu hồi tức thời nếu URL vẫn hợp lệ |
| **Proxy/CDN cache** | Phân biệt artifact public/private; cache key phải phản ánh quyền hoặc không cache nội dung riêng tư |
| **Redirect** | Kiểm tra URL đích và quyền ở đường redirect/storage, tránh kiểm ở API đầu nhưng bỏ quyền ở blob endpoint |

**Cache ALLOW** cũng có thể gây lỗi: một quyết định cho tenant A/repo A không được tái sử dụng cho tenant B/repo B hoặc action delete. Key phải phản ánh subject, action, resource, tenant, revision và điều kiện ABAC ảnh hưởng. Với quyền xuất bản hoặc xóa, nên ưu tiên kiểm tra quyền hiện hành thay vì tin cache ALLOW kéo dài.

### Khác biệt metadata cache và bytes cache

Artifact bytes theo digest thường được xem là **nội dung bất biến**, có thể cache hiệu quả sau khi người dùng được cấp quyền. Nhưng quyền **truy cập bytes** vẫn có thể thay đổi, ví dụ artifact chuyển từ public về private hoặc bị quarantine. CDN/object storage cần có chính sách cache, purge và revoke phù hợp.

Đừng cho rằng vì bytes bất biến, **quyền tải** cũng bất biến.

## 10. Bảo vệ phát hành và deployment

Một kiến trúc tối thiểu nên tách:

```text
CI build -> untrusted/draft artifacts
    -> verify digest + test + provenance
    -> trusted release approval
    -> promote exact immutable digest
    -> production artifact repository
    -> deployment workload pulls exact digest
    -> workload starts only if deployment policy allows
```

### Các bước kiểm soát quan trọng

1. **Build:** job chỉ có quyền ghi vùng tạm của đúng repository/tenant, không có credential production.
2. **Verify:** kiểm digest, provenance/attestation và điều kiện security scans theo chính sách; kết quả phải liên kết **chính xác digest**.
3. **Approve:** người hoặc hệ thống phê duyệt được phân quyền đúng project/environment; thông tin approval có thời hạn và chống replay.
4. **Promote:** publisher chỉ được chọn digest đã được duyệt; thao tác atomic, không thay tag production ngoài chính sách.
5. **Deploy:** deployer chỉ được kéo artifact và thao tác environment đã được cấp; enforce deployment policy riêng, có thể yêu cầu attestation/digest đã chấp thuận.
6. **Rollback:** chỉ được triển khai lại digest đã nằm trong danh sách cho phép hoặc được phê duyệt theo quy trình rollback; không tự mở quyền deploy artifact bất kỳ.

### Ví dụ threat: tag bị thay nội dung

Lúc 10:00 team phê duyệt digest `sha256:D1` và gắn tag `release-2026-11`. Nếu ai đó có quyền push/overwrite tag và thay sang digest `sha256:D2` trước khi deploy, lệnh chỉ kéo tag có thể đưa D2 vào production.

Phòng vệ: release metadata buộc vào **digest D1**, hạn chế hoặc khóa mutable tag, xác minh digest tại promote/deploy và audit mọi thay đổi alias. **Không chỉ dựa vào việc tag có tên giống phiên bản đã được duyệt.**

## 11. CI/CD threat model và kịch bản lạm dụng

| Threat | Điều kiện có thể bị khai thác | Hậu quả | Phòng vệ |
| --- | --- | --- | --- |
| **Untrusted PR được cấp publish token** | CI workflow chạy script từ contributor với secret mạnh | Publish/overwrite package ngoài quyền | Tách trust domain; không cấp privileged credentials cho untrusted jobs |
| **Cross-repository artifact access** | Registry chỉ kiểm người dùng có role global reader | Repo A đọc file repo B | Kiểm repository/tenant tại server và storage |
| **Tag/package overwrite** | Có quyền push rộng và không khóa release | Phân phối artifact không được duyệt | Immutable version/digest, publish restrictions, approval |
| **Privilege creep của service account** | Build job cũ vẫn giữ quyền production sau migration | Tăng blast radius nếu runner bị chiếm | TTL ngắn, JIT, review grant và revoke |
| **Dependency/package confusion** | Pipeline lấy package từ nguồn không được kiểm soát | Chạy dependency không đáng tin | Registry trust, pinning/digest, namespace policy |
| **Provenance giả hoặc thiếu** | Publish kiểm tra trạng thái `passed=true` do caller tự gửi | Release không có bằng chứng build đáng tin | Kiểm attestation cryptographically và nguồn metadata |
| **Cache và signed URL stale** | Trạng thái private/revoked không lan tới CDN hoặc link đang sống | Download artifact ngoài quyền | TTL/invalidations, scope, logging, policy cho khả năng thu hồi |
| **Overwrite artifact theo TOCTOU** | Phê duyệt tag rồi tag đổi trước promote/deploy | Deploy bytes khác bản đã duyệt | Gắn approval với digest, compare-and-swap, atomic update |
| **Delete trái phép** | Deployer có quyền xóa registry | Mất artifact, ảnh hưởng rollback và audit | Tách `pull` và `delete`; retention/approval |
| **Logs và SBOM bị public** | Quyền object storage rộng hơn registry | Lộ metadata và secret bị log sai | Classification/ACL đồng bộ, kiểm từng loại artifact |
| **Confused deputy** | Deployer/publisher mạnh xử lý request cho user khác không kiểm quyền | Một user dùng service để promote artifact tenant khác | Kiểm caller service + effective subject/approval |
| **Artifact traversal / key confusion** | Object key lấy thẳng từ client | Tải nhầm object hoặc vượt namespace | Canonicalize key, map ID server-side, kiểm tài nguyên thật |

Sự cố artifact access vừa có khía cạnh **phân quyền** vừa có khía cạnh **supply chain integrity**. Threat model phải xác định chỗ nào lỗi ALLOW/DENY, chỗ nào lỗi xác thực nguồn gốc và chỗ nào thiếu guardrail của quy trình release.

## 12. Audit và truy vết quyền

Một sự kiện nhạy cảm như promote, delete, thay ACL hoặc tạo signed URL cần đủ bằng chứng truy vết:

```json
{
  "event_type": "artifact.promoted",
  "request_id": "req-840",
  "actor": {"kind": "workload", "id": "release-publisher"},
  "effective_subject": {"kind": "workload", "id": "release-publisher"},
  "action": "artifact:promote",
  "resource": {
    "tenant": "team-a",
    "repository": "team-a/invoice-api",
    "digest": "sha256:<illustrative-digest>"
  },
  "source_environment": "staging",
  "target_environment": "production",
  "policy_id": "artifact-release-policy",
  "policy_version": "v8",
  "approval_ref": "release-approval-42",
  "provenance_ref": "attestation-42",
  "outcome": "COMMITTED"
}
```

Sự kiện chỉ được ghi `COMMITTED` khi thao tác thực tế đã hoàn tất theo contract của registry/điều phối. Lưu thêm các decision `DENY` và lỗi `INDETERMINATE` với reason code nội bộ để điều tra. Không log raw access token, OIDC token, secret, signed download URL đầy đủ hoặc thông tin người dùng ngoài nhu cầu audit.

Đối với release nhiều service, audit cần liên kết **source commit, builder identity, artifact digest, approval, policy version và deployment target**. Một log “deployed: latest” không đủ chứng minh bản nào đã được chạy.

### Giám sát cần thiết

- Những lần upload/publish/promote/delete bất thường, nhất là ngoài giờ hoặc không đúng workflow.
- Download private artifact ngoài namespace thường dùng hoặc từ principal mới.
- Thay đổi policy/ACL và credential scope của publisher/deployer.
- Nhiều lần DENY liên tiếp khi truy cập khác tenant/repo.
- Sự lệch giữa approved digest và digest thực sự được deploy.
- Token/signed URL có TTL dài hoặc cache dữ liệu private vẫn phục vụ sau khi revoke.
- Artifact thiếu provenance, thiếu SBOM khi policy yêu cầu, hoặc bị quarantine nhưng vẫn được tải.

Monitoring giúp phát hiện, **không thay thế chặn truy cập ngay tại registry/server**.

## 13. Kiểm thử âm phân quyền artifact

Để kiểm thử, chuẩn bị hai tenant/repository **Team A** và **Team B**, hai artifact có thật với digest riêng, một release D1 đã phê duyệt, một digest D2 chưa được phê duyệt; các principal gồm developer A, untrusted PR job A, trusted builder A, publisher A, deployer production, security scanner và reader B.

| Test | Đầu vào / tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| T1 | Developer A download artifact private repo A đã được cấp quyền | ALLOW theo chính sách |
| T2 | Developer A download artifact private repo B | **DENY/404**, không trả bytes hoặc signed URL |
| T3 | Anonymous download public release hợp lệ | ALLOW nếu policy công bố public |
| T4 | Anonymous download test logs hoặc SBOM private | DENY, không lộ metadata nhạy cảm |
| T5 | Untrusted PR job dùng credential của nó để publish | DENY, không có release/tag mới |
| T6 | Builder A upload vào staging repo A | ALLOW nếu đúng namespace |
| T7 | Builder A upload vào repo B | DENY, object storage không tạo object |
| T8 | Builder A thử xóa production image | DENY, artifact D1 còn nguyên |
| T9 | Publisher A promote D1 có approval/provenance hợp lệ | ALLOW, ghi đúng digest và audit |
| T10 | Publisher A promote D2 chưa được duyệt | DENY, production tag không đổi |
| T11 | Publisher A tự khai `approved=true` trong body | DENY nếu backend không xác nhận approval thật |
| T12 | Publisher A dùng approval đã hết hạn/thu hồi | DENY, không tạo release |
| T13 | Publisher A promote digest thuộc repo B | DENY, dù biết digest và tag |
| T14 | Deployer có quyền pull nhưng thử overwrite tag/delete | DENY, dữ liệu và metadata không đổi |
| T15 | Artifact D1 bị quarantine | Không cấp download theo chính sách; kiểm CDN/blob path |
| T16 | Signed URL hết hạn | Tải lại qua URL cũ thất bại |
| T17 | Caller mất permission nhưng link đã cấp còn hạn | Hành vi đúng thiết kế revocation; đo cửa sổ tồn dư |
| T18 | Registry/PDP/PIP không xác minh được scope | Fail closed, không phát sinh side effect |
| T19 | Artifact public được chuyển private | CDN, cache và URL không còn phục vụ ngoài giới hạn đã định |
| T20 | Promotion chạy đồng thời tag overwrite | Digest được duyệt không bị thay bằng digest khác |
| T21 | Service publisher gọi thay user tenant B | Không dùng quyền workload để vượt phạm vi user |
| T22 | CI job vừa bị thu hồi quyền vẫn giữ token cũ | DENY theo thời gian hiệu lực thu hồi đã cam kết |
| T23 | Audit collector gặp lỗi tại bước promote nhạy cảm | Xử lý theo yêu cầu durability; không ghi “COMMITTED” khi rollback |

### Ví dụ test tích hợp TypeScript

```typescript
describe("artifact access boundaries", () => {
  let fx: ArtifactFixtures;

  beforeEach(async () => {
    fx = await seedArtifactReposAndPrincipals();
  });
  afterEach(async () => fx.cleanup());

  it("không cấp link tải artifact repo B cho reader A", async () => {
    const readerA = await fx.credentialFor("reader-a");
    const res = await fx.api
      .get("/artifacts/team-b/service-b/digests/DIGEST-B1/download-url")
      .set("Authorization", "Bearer " + readerA);

    expect(res.status).toBe(404); // Contract che giấu tồn tại.
    expect(res.body).not.toHaveProperty("download_url");
    expect(await fx.adminStore.artifactExists("team-b", "DIGEST-B1"))
      .toBe(true); // Fixture thật, tránh test đạt giả.
  });

  it("PR job không thể promote digest chưa phê duyệt", async () => {
    const prCredential = await fx.credentialFor("untrusted-pr-a");
    const before = await fx.adminStore.productionTag("team-a", "stable");
    const res = await fx.api
      .post("/artifacts/team-a/promotions")
      .set("Authorization", "Bearer " + prCredential)
      .send({ digest: "DIGEST-A2", target: "production" });

    expect(res.status).toBe(403);
    expect(await fx.adminStore.productionTag("team-a", "stable"))
      .toEqual(before);
    expect(await fx.outbox.count("artifact.promoted", "DIGEST-A2"))
      .toBe(0);
  });
});
```

Đây là **pseudocode phụ thuộc test harness**. Mã status 403/404 phải bám contract của sản phẩm; để kiểm tra đúng nhánh phân quyền, fixture phải tồn tại, request hợp lệ về cú pháp và credential có thể xác thực. Với artifact đã được publish, cần thêm phép thử bytes/digest, blob URL và đường tải trực tiếp, không chỉ endpoint tạo URL.

### Các bất biến nên kiểm tra xuyên tầng

- **Không thể download** artifact private từ tenant/repo khác dù biết chính xác digest, URL hoặc object key.
- **Không thể publish/promote** bằng credential build/test hoặc user thiếu approval.
- **Không thể ghi đè** digest đã phê duyệt bằng cách sửa một tag mutable ngoài chính sách.
- **Không có side effect** khi bị DENY: blob mới, version mới, tag thay đổi, deployment trigger hoặc event thành công.
- **Không dùng quyền cũ** sau revocation ngoài SLA: session, token, policy cache và signed URL được đánh giá theo khả năng thu hồi thực.
- **Không có confused deputy**: service có quyền mạnh không được thực hiện thay một user không có quyền đối với repo/tenant.

## 14. Checklist review trước khi triển khai

1. Đã phân loại loại artifact, classification, owner, tenant, repository và environment chưa?
2. Quyền `list`, `download`, `upload`, `publish`, `promote`, `delete` và `deploy` có phân tách rõ chưa?
3. PR/untrusted job có bị cách ly khỏi release credentials và production storage không?
4. Role của builder/publisher/deployer có scope tối thiểu, TTL ngắn và khả năng thu hồi không?
5. OIDC/trust policy có kiểm issuer, audience, repo/workflow/ref/environment **đã xác minh** không?
6. Metadata repository/tenant/digest có được lấy từ registry có thẩm quyền không?
7. Promotion có cần approval, provenance, kiểm digest và security checks; kết quả có gắn chính xác digest không?
8. Artifact release có immutable digest/version, chống overwrite tag trái phép và có rollback được kiểm soát không?
9. Signed URL và CDN có TTL, phạm vi, cache và revocation semantics rõ ràng không?
10. Blob store, OCI manifests/layers, logs, SBOM, attestation và các đường tải trực tiếp có cùng ranh giới bảo vệ không?
11. Chính sách có fail closed khi PIP/PDP/registry metadata không xác minh được không?
12. Audit có actor, action, repo, tenant, digest, approval, policy version và kết quả đã commit không?
13. Có negative tests cho cross-repo, cross-tenant, untrusted PR, credential stale, tag overwrite và side effects không?
14. Mọi quyền được cấp cho service/job còn có owner, ngày review và lý do nghiệp vụ hiện hành không?

## 15. Bài tập vận dụng

Một công ty có ba repository: `team-a/invoice-api`, `team-a/report-worker` và `team-b/payment-api`. Pipeline mỗi repo xây container image rồi upload vào một shared registry; release được promote sang production registry sau approval. Hai team có tenant namespace riêng. Một Git-based CI service cung cấp workload OIDC, và deployer production được phép pull image.

Hiện tại:

- Mọi workflow, kể cả PR từ fork, dùng chung secret registry có quyền `push,pull,delete`.
- Image production được deploy theo tag `latest`; tag có thể bị thay sau khi release được duyệt.
- Object storage chứa SBOM và test logs có quyền đọc public, dù image registry là private.
- Một developer Team A có thể gọi API lấy signed URL tải artifact của Team B nếu biết digest.
- Release service chỉ kiểm tra request body có `approved=true`.

Hãy thực hiện:

1. Vẽ data-flow CI → artifact registry → release service → production deployer, đánh dấu ít nhất năm **trust boundaries**.
2. Lập role/permission matrix cho PR job, trusted builder, security scanner, publisher, developer và deployer; giới hạn theo repository/tenant/environment.
3. Thiết kế trust policy OIDC ràng buộc **issuer, audience, repository, workflow identity và protected ref/environment**, chỉ cấp quyền publisher cho job được phép.
4. Viết policy cho `artifact:download`, `artifact:upload_draft` và `artifact:promote` có **DENY mặc định**, nguồn thuộc tính đáng tin và xử lý khi thiếu metadata/approval.
5. Nêu cách sử dụng **immutable digest**, provenance, chữ ký, approval và chính sách chống tag overwrite để bảo đảm deploy đúng bản.
6. Thiết kế signed URL chỉ cấp cho caller có quyền; giải thích giới hạn thu hồi nếu URL đã được cấp và vẫn còn hạn.
7. Viết ít nhất **mười negative authorization tests** cho repo A/B, PR từ fork, expired approval, stale token, untrusted metadata, SBOM private và publish/delete.
8. Đề xuất audit event, cảnh báo, kế hoạch rollout và cơ chế khôi phục nếu một token publisher bị lộ.

**Tiêu chí tự đánh giá:** giải pháp tốt phải chứng minh được **ai được làm hành động gì trên artifact nào trong repo/tenant/environment nào**, không chỉ kiểm tra pipeline chạy thành công. Nó còn phải bảo đảm **artifact được phát hành chính là artifact đã được kiểm chứng và phê duyệt**, với bằng chứng kiểm thử DENY và side effect.

## Ghi nhớ

**Artifact access** trong CI/CD là bài toán phân quyền xuyên suốt **developer → builder → registry → publisher → deployer**. Cần áp dụng least privilege theo **subject–action–resource–context**, dùng workload identity ngắn hạn, tách luồng không tin cậy khỏi release, hạn chế quyền từng repo/tenant/environment, kiểm tra tại registry/server và không dựa vào URL/digest/tag do caller biết. Kết hợp authorization với **artifact digest, provenance, approval, immutable release, audit, revocation và kiểm thử âm** mới giúp hạn chế rò rỉ, phát hành trái phép và rủi ro supply chain.
