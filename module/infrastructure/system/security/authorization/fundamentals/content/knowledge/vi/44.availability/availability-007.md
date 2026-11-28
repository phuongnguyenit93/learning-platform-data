# Policy distribution: phân phối chính sách phân quyền sẵn sàng và an toàn

## 1. Policy distribution giải quyết vấn đề gì?

Trong một hệ thống có nhiều API, worker và tenant, chính sách phân quyền có thể được quản lý tập trung nhưng **quyết định cấp quyền lại được thực thi ở nhiều nơi**. `document-api` kiểm tra quyền đọc tài liệu, `billing-api` kiểm tra quyền duyệt hóa đơn, `export-worker` kiểm tra quyền xuất dữ liệu và các service nội bộ có thể dùng Policy Decision Point (PDP) riêng hoặc một PDP dùng chung. Khi nhóm bảo mật thay đổi chính sách, mọi thành phần liên quan phải nhận **đúng phiên bản**, hiểu đúng ngữ nghĩa và áp dụng nó ở thời điểm đã cam kết.

**Policy distribution** là quy trình đưa các **policy artifact đã được phê duyệt** cùng thông tin **phiên bản đang có hiệu lực** từ nơi quản lý chính sách đến những PDP/PEP thực thi, đồng thời kiểm soát tính toàn vẹn, độ mới, khả năng khôi phục và sự không nhất quán giữa các bản triển khai.

Ví dụ: trước 10:00, policy `documents.read@v7` cho phép owner đọc tài liệu `RESTRICTED` không cần MFA; bản `v8` yêu cầu MFA mức 2. Nếu `document-api` ở vùng A dùng `v8` nhưng `export-worker` ở vùng B vẫn dùng `v7`, cùng một tài liệu có thể bị chặn khi đọc trực tiếp nhưng lại bị xuất qua job nền. Đây vừa là vấn đề **availability/consistency**, vừa là lỗi **authorization enforcement** có thể dẫn đến truy cập vượt quyền.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, phân quyền dựa trên **subject + action + resource + context**. Phân phối policy đúng cách là điều kiện để RBAC, ABAC, quyền từng đối tượng và ranh giới tenant được đánh giá nhất quán tại server. Cần nhớ: **token/session xác thực hợp lệ không thay thế quyết định cấp quyền**, và một PDP có chính sách mới cũng không tự giúp endpoint an toàn nếu PEP không gọi PDP hoặc không thực thi `DENY`.

### Ba câu hỏi vận hành trọng tâm

1. **Đúng nội dung chưa?** Mỗi PDP có tải được artifact nguyên vẹn, đã duyệt, tương thích engine và thuộc phạm vi service/tenant của nó không?
2. **Đúng phiên bản có hiệu lực chưa?** PDP biết bản nào đang active ở môi trường/tenant của request và có cập nhật đủ nhanh khi quyền bị thu hồi không?
3. **Khi phân phối lỗi thì sao?** Hệ thống tiếp tục hoạt động với bản cũ trong giới hạn nào, khi nào bắt buộc fail closed và ai phát hiện service lệch phiên bản?

## 2. Kiến trúc: control plane, data plane và điểm thực thi quyền

Một thiết kế dễ kiểm soát tách **control plane** (soạn, phê duyệt, phát hành, kích hoạt chính sách) khỏi **data plane** (đánh giá quyền trong request thực tế).

```mermaid
flowchart LR
  subgraph CP[Control plane]
    A[Policy authors / reviewers] --> R[Policy registry / approval]
    R --> S[(Immutable artifact store)]
    R --> V[Activation registry + revision]
    V --> E[Change event / notification]
  end
  subgraph DP[Data plane: nhiều service / region]
    E -.-> F[Policy sync agent]
    V -->|Pull / reconcile| F
    S -->|Artifact + content hash| F
    F --> P[PDP local immutable snapshot]
    H[API / worker PEP] -->|Subject/action/resource/context| P
    P -->|ALLOW / DENY / ERROR| H
    H --> D[(Authorized data access)]
  end
```

| Thành phần | Trách nhiệm | Điều không nên tự ý làm |
|---|---|---|
| **Policy authoring/review** | Tạo rule, test, kiểm duyệt RBAC/ABAC, tenant và object semantics | Sửa trực tiếp artifact đã được publish trong production. |
| **Artifact store** | Lưu định nghĩa/bundle bất biến theo ID, version và hash | Đổi nội dung sau khi công bố nhưng giữ nguyên version. |
| **Activation registry** | Xác định version active theo environment, service, tenant hoặc rollout cohort | Tin version do client yêu cầu để quyết định quyền. |
| **Publisher/distributor** | Gửi tín hiệu có phiên bản, cung cấp artifact và theo dõi cập nhật | Coi một event gửi thành công là mọi PDP đã áp dụng thành công. |
| **Policy sync agent** | Tải, xác minh, biên dịch, kiểm tra tương thích, stage và activate snapshot | Kích hoạt bản chưa verify hoặc coi event chưa xác thực là lệnh cấp quyền. |
| **PDP** | Đánh giá policy đã active trên input được xác minh | Tự phát minh rule/default allow khi thiếu policy hoặc dependency. |
| **PEP** | Chặn `DENY`/`ERROR` trước hành động; ghi dấu policy version | Bỏ kiểm tra vì request nội bộ hoặc frontend đã ẩn chức năng. |

**Policy logic** khác với **dữ liệu quyền**: phiên bản rule `v8` có thể giữ nguyên trong khi user bị thu hồi vai trò, document đổi owner, ACL thay đổi hoặc tenant bị khóa. Hệ thống phải phân phối hoặc truy vấn **cả những thay đổi entitlement/resource** theo cơ chế phù hợp; chỉ đồng bộ policy bundle không giải quyết stale `ALLOW` do dữ liệu quyền cũ.

## 3. Những thứ phải phân phối và phiên bản hóa

Không nên gom tất cả vào một chuỗi `version` mơ hồ:

| Thông tin | Ý nghĩa | Ví dụ |
|---|---|---|
| `policy_id` | Danh tính logic của chính sách | `documents.read` |
| `policy_version` | Bản định nghĩa rule bất biến | `v8` |
| `bundle_hash` | Dấu băm nội dung canonical của một bộ chính sách/dependency | SHA-256 của bundle đã phát hành |
| `activation_revision` | Số revision tăng đơn điệu của thao tác chọn bản active | `184` rồi `185` |
| `scope` | Environment, service, tenant hoặc cohort nhận bản active | `production/document-api/tenant-A` |
| `policy_engine_version` | Phiên bản engine/runtime hiểu ngôn ngữ policy | `pdp-runtime-3` |
| `entitlement_version` | Phiên bản role/group membership của subject | `user-17@42` |
| `resource_authz_version` | Phiên bản owner/ACL/status của tài nguyên | `doc-42@12` |

**Publish khác activate:** artifact `v8` có thể đã được ký, lưu và phân phối tới mọi node nhưng chưa được dùng để quyết định. Chỉ khi activation record đáng tin cậy chỉ đến `v8` thì các request thuộc scope tương ứng mới dùng `v8`. Tách hai bước giúp chuẩn bị artifact, kiểm tra compatibility và chủ động canary trước khi thay đổi hành vi.

Một lần **rollback** về nội dung `v7` **không nên giảm** `activation_revision` từ `185` về `183`. Thay vào đó, phát hành activation revision mới `186` trỏ đến artifact `v7` đã được phê duyệt lại sau khi đánh giá rủi ro. Nhờ đó node cũ không thể ghi đè một quyết định activation mới bằng event trễ.

### Artifact phải được xem là bất biến

Một `policy_id + policy_version` phải luôn trỏ đến cùng nội dung đã review. Hash giúp phát hiện hỏng file hoặc tráo nội dung; **hash không tự chứng minh nguồn gốc** nếu bên tấn công cũng sửa được manifest chứa hash. Manifest và kênh lấy nội dung cần được bảo vệ bằng chữ ký/nguồn registry đáng tin hoặc cơ chế toàn vẹn tương đương.

## 4. Push, pull và hybrid distribution

| Mô hình | Cách triển khai | Ưu điểm | Điểm yếu/cần lưu ý |
|---|---|---|---|
| **Push event** | Registry phát thông báo tới subscriber khi activation đổi | Phát hiện thay đổi nhanh ở kết nối khỏe | Event có thể mất, trễ, trùng hoặc đến sai thứ tự; cần đồng bộ lại. |
| **Periodic pull** | Mỗi node hỏi registry revision hiện hành theo chu kỳ | Tự sửa trạng thái khi bỏ lỡ event, ít phụ thuộc broker | Có độ trễ theo chu kỳ, dễ tạo tải đồng thời nếu không jitter. |
| **Hybrid: push hint + pull reconcile** | Event báo có revision mới; node lấy manifest/artifact từ nguồn tin cậy, định kỳ kiểm tra | Cân bằng phát hiện nhanh và khả năng tự phục hồi | Phải thiết kế idempotency, revision, rate limit, timeout và quan sát. |
| **Central remote PDP** | PEP hỏi PDP qua mạng cho từng quyết định | Rule tập trung, dễ đồng bộ logic tại PDP cluster | Tăng round trip và phụ thuộc availability mạng/PDP; vẫn có vấn đề đồng bộ giữa PDP replicas. |
| **Embedded/local PDP** | Service dùng bản policy đã tải để đánh giá tại chỗ | Latency thấp, giảm phụ thuộc mạng trong đường request | Khó bảo đảm tức thì mọi replica đều dùng bản mới; cần freshness contract. |

Với kiến trúc nhiều vùng và yêu cầu latency thấp, một lựa chọn thường dùng là **local PDP + hybrid distribution**: event làm tín hiệu, registry là nguồn xác định active revision và sync agent định kỳ reconcile. Nhưng không có phương án chung tối ưu cho mọi hệ thống; quyền quản trị và thu hồi khẩn cấp có thể yêu cầu xác minh trực tuyến hoặc cơ chế dừng các thao tác nhạy cảm.

### Tại sao không thể chỉ dựa vào pub/sub?

Một node có thể offline khi event `v7 -> v8` được phát. Khi khởi động lại, nó cần đọc **desired state hiện hành** từ registry, chứ không dựa vào event cuối nó nhớ được. Tương tự, nếu node nhận `rev=185` rồi mới nhận `rev=184`, nó phải bỏ qua event cũ. Nếu broker giao at-least-once, việc nhận cùng event nhiều lần phải **idempotent**, không gây thay đổi ngược hoặc compile cùng artifact vô hạn.

Với event chỉ là tín hiệu, subscriber nên dùng revision/identity từ event để quyết định **có cần pull**; không tin nội dung policy tùy ý được nhúng trong message chưa xác minh. Poll định kỳ cần jitter, retry backoff và giới hạn concurrency để tránh thundering herd khi registry phục hồi.

## 5. Consistency và availability: chọn mức cam kết theo rủi ro

Độ sẵn sàng của policy không chỉ là “registry còn chạy hay không”; nó còn là **một request có đang dùng policy và quyền còn hợp lệ không**. Có ba mô hình vận hành thường gặp:

| Chế độ | Hành vi khi registry/distribution bị gián đoạn | Rủi ro / trường hợp phù hợp |
|---|---|---|
| **Strict freshness** | PEP/PDP chỉ cho phép nếu có bằng chứng phiên bản đang có hiệu lực đủ mới; không xác minh được thì chặn | Dùng cho thay quyền, duyệt thanh toán, export nhạy cảm, thu hồi bắt buộc có hiệu lực nhanh. |
| **Bounded stale / last-known-good** | Dùng snapshot đã verify trong một khoảng stale tối đa đã được chấp nhận; hết giới hạn thì chặn | Tăng availability nhưng có cửa sổ quyền cũ; chỉ phù hợp khi business chấp nhận rủi ro được định nghĩa rõ. |
| **Always use cached policy** | Tiếp tục dùng bản cuối vô thời hạn khi mất kết nối | Có nguy cơ tái sử dụng `ALLOW` bị thu hồi; không phù hợp với quyết định nhạy cảm. |

**Last-known-good (LKG)** chỉ có nghĩa “artifact cuối cùng đã được xác minh”, **không có nghĩa policy vẫn đang active hoặc an toàn**. Thậm chí bản LKG vẫn cho `ALLOW` khi một role, ACL hoặc policy đã bị thu hồi. Không dùng LKG như cách bỏ qua yêu cầu thu hồi khẩn cấp.

Nếu hệ thống yêu cầu **thu hồi quyền có hiệu lực ngay** hoặc trong thời gian rất ngắn, chỉ dựa trên event không đồng bộ, TTL hay lease dài là không đủ. Cần một trong các cơ chế đáp ứng ràng buộc cụ thể: **kiểm tra phiên bản/entitlement hiện hành ở nguồn nhất quán**, barrier đồng bộ có xác nhận của các PEP cần thiết, hoặc **tạm chặn** thao tác nhạy cảm khi chưa xác nhận các node đã cập nhật. Không thể đạt đồng thời offline availability vô hạn và bảo đảm mọi quyền vừa thu hồi có hiệu lực tức thì.

### Hợp đồng độ mới phải định nghĩa được

Thay vì tuyên bố “eventual consistency là đủ”, hãy ghi rõ:

- Policy change loại nào được stale? Ví dụ thay nhãn audit có thể khác với bỏ quyền duyệt hóa đơn.
- Sự kiện nào khởi đầu thời hạn? Thời điểm **activation commit**, nhận event, hay lúc node cuối cập nhật?
- Chỉ số mục tiêu là p95/p99 propagation lag, hay một giới hạn cứng cho mọi node liên quan?
- Sau khi hết thời hạn stale, PEP trả `ERROR`/`503` hay từ chối theo business contract nào?
- Kiểm soát cụ thể ra sao khi **mạng phân vùng** hoặc registry không truy cập được?

Một `maxStalenessMs = 30_000` chỉ là cam kết thực tế nếu hệ thống còn đo được tuổi của trạng thái đã xác minh, đồng hồ được quản lý phù hợp, và PEP thực sự chặn khi vượt ngưỡng. Nó **không** tự tạo bảo đảm thu hồi trong 30 giây nếu một số node không áp dụng guard hoặc thời điểm activation chưa được đồng bộ.

## 6. Lifecycle phân phối an toàn: prepare, activate, verify

```mermaid
sequenceDiagram
  participant O as Policy operator
  participant R as Registry / control plane
  participant S as Immutable artifact store
  participant N as PDP nodes / sync agents
  participant P as PEP requests
  O->>R: Publish + approve policy v8
  R->>S: Store signed/hashed immutable bundle
  R-->>N: Desired artifact v8 (prepare notification)
  N->>S: Download bundle by ID/hash
  N->>N: Verify scope, integrity, schema, engine compatibility
  N-->>R: Prepared / rejected + node identity
  O->>R: Activate v8 for selected scope
  R->>R: Commit monotonic activation revision
  R-->>N: Revision changed (notification)
  N->>R: Pull current signed manifest
  N->>N: Atomically swap active policy snapshot
  N-->>R: Applied revision + hash + readiness
  P->>N: Authorization decision request
  N-->>P: Decision + policy revision
```

**Prepare:** artifact được phân phối, verify/compile và stage trước khi kích hoạt; lỗi schema, signature, rule semantics hoặc compatibility được báo lại sớm. **Activate:** control plane ghi desired active revision một cách có kiểm soát và đồng nhất trong chính registry. **Verify:** quan sát PDP đã thực sự nạp, áp dụng đúng scope và phiên bản.

Một số hệ thống đòi hỏi **barrier/ack quorum** trước khi public traffic chuyển sang policy mới; số khác chấp nhận rollout dần theo tenant/cohort. Không được nhầm **atomic update của registry** với việc **mọi node trên thế giới chuyển cùng một thời điểm**. Nếu nghiệp vụ yêu cầu tính nguyên tử rộng hơn, cần cơ chế điều phối rõ ràng hoặc chặn các request rủi ro trong giai đoạn chuyển tiếp.

### Activation là thay đổi điều khiển, không phải dữ liệu request

`X-Policy-Version`, `?policy=v7` hoặc `tenantId` client tự gửi không được phép chọn chính sách cũ để né luật mới. Selector activation do server xác định từ environment, service, tenant đã xác minh và cohort do control plane quản lý. Phải kiểm tra quyền của operator tạo/sửa activation, có audit cho publication, approval, rollout và rollback.

## 7. Manifest và event mẫu

Một **activation manifest** minh họa cho `document-api` ở `tenant-A`:

```json
{
  "environment": "production",
  "service": "document-api",
  "tenant_id": "tenant-A",
  "policy_id": "documents.read",
  "policy_version": "v8",
  "bundle_id": "authz-documents-2026-11-v8",
  "bundle_sha256": "<sha256-hex-of-canonical-bundle>",
  "activation_revision": 185,
  "min_engine_version": "3.2",
  "issued_at": "2026-11-28T10:00:00Z",
  "valid_until": "2026-11-28T10:01:00Z",
  "signing_key_id": "policy-release-key-2",
  "signature": "<signature-over-canonical-manifest>"
}
```

Đây là **dữ liệu ví dụ**, hash/chữ ký chưa phải giá trị thực. Trong hệ thống triển khai, cần đặc tả rõ biểu diễn canonical dùng để ký, thuật toán chữ ký cho phép, nguồn khóa tin cậy, xử lý quay vòng khóa và thời gian hiệu lực. `valid_until` có thể được hiểu như **hạn dùng của bằng chứng activation**; nó không chứng minh không có thay đổi khẩn cấp trước hạn đó. Cam kết độ mới thực tế vẫn phải phụ thuộc mô hình consistency đã chọn.

Một event trong cơ chế *push-hint / pull-truth* nên nhỏ, không chứa policy tự khai:

```json
{
  "type": "PolicyActivationChanged",
  "event_id": "evt-5204",
  "scope": {
    "environment": "production",
    "service": "document-api",
    "tenant_id": "tenant-A"
  },
  "activation_revision": 185,
  "occurred_at": "2026-11-28T10:00:00Z"
}
```

Subscriber nhận event chỉ nên xác định rằng trạng thái có thể đã đổi, rồi **đọc manifest mới nhất từ registry đáng tin**. Đối với hàng trăm nghìn tenant, cần thiết kế scope/subscription đủ hẹp và tránh biến một thay đổi tenant nhỏ thành tải đồng bộ cho mọi PDP.

## 8. Ví dụ TypeScript: kiểm tra phiên bản, stage rồi mới swap

Đoạn mã sau mô tả **sync agent** có thể được kích hoạt khi nhận event hoặc theo lịch reconcile. Nó cố tình để các adapter `registry`, `artifacts`, `trustedVerifier`, `compiler` là giao diện; mục tiêu là làm rõ bất biến bảo mật, **không phải một thư viện production có thể chạy ngay**.

```ts
type Scope = { environment: string; service: string; tenantId: string };

type Manifest = {
  scope: Scope;
  policyId: string;
  policyVersion: string;
  bundleSha256: string;
  activationRevision: number;
  validUntilEpochMs: number;
  signature: string;
};

type CompiledPolicy = {
  evaluate(input: AuthzInput): "ALLOW" | "DENY" | "ERROR";
};

type ActiveSnapshot = {
  scopeKey: string;
  revision: number;
  version: string;
  hash: string;
  validUntilEpochMs: number;
  engine: CompiledPolicy;
};

function scopeKey(scope: Scope): string {
  return `${scope.environment}/${scope.service}/${scope.tenantId}`;
}

// Một process: cập nhật tham chiếu snapshot bằng phép gán đồng bộ.
// Với nhiều process/threads hoặc shared state cần cơ chế đồng bộ tương ứng.
const activeByScope = new Map<string, ActiveSnapshot>();

async function reconcileScope(scope: Scope): Promise<void> {
  const key = scopeKey(scope);

  // Fetch từ registry được cấu hình tin cậy, không theo URL client đưa.
  const signed = await registry.getCurrentSignedManifest(scope);
  const manifest: Manifest = await trustedVerifier.verifyManifest(signed);

  if (scopeKey(manifest.scope) !== key) {
    throw new Error("Manifest scope mismatch");
  }
  if (!Number.isSafeInteger(manifest.activationRevision) ||
      manifest.activationRevision < 0) {
    throw new Error("Invalid activation revision");
  }

  const current = activeByScope.get(key);
  if (current && manifest.activationRevision < current.revision) {
    return; // Bỏ dữ liệu cũ hoặc đến sai thứ tự.
  }
  if (current && manifest.activationRevision === current.revision) {
    if (current.hash !== manifest.bundleSha256 ||
        current.version !== manifest.policyVersion) {
      throw new Error("Same revision refers to different artifact");
    }
    // Cùng revision có thể mang bằng chứng freshness mới đã verify;
    // logic gia hạn lease phải được tách và kiểm tra chính sách của hệ thống.
    return;
  }

  if (Date.now() >= manifest.validUntilEpochMs) {
    throw new Error("Expired activation evidence");
  }

  // Artifact nhận về phải khớp hash trong manifest đã verify.
  const bytes: Uint8Array = await artifacts.downloadByHash(
    manifest.bundleSha256
  );
  await trustedVerifier.verifyArtifactHash(bytes, manifest.bundleSha256);

  // Compiler kiểm tra schema, rule limits, compatibility và policy semantics.
  const engine: CompiledPolicy = await compiler.compileVerifiedBundle({
    bytes,
    expectedPolicyId: manifest.policyId,
    expectedVersion: manifest.policyVersion
  });

  const staged: ActiveSnapshot = Object.freeze({
    scopeKey: key,
    revision: manifest.activationRevision,
    version: manifest.policyVersion,
    hash: manifest.bundleSha256,
    validUntilEpochMs: manifest.validUntilEpochMs,
    engine
  });

  // Đọc lại desired revision ngay trước khi swap để tránh kích hoạt
  // bản đã bị thay thế trong lúc tải/biên dịch mất nhiều thời gian.
  // Registry trả signed manifest; phải verify như lần đầu.
  const latest = await trustedVerifier.verifyManifest(
    await registry.getCurrentSignedManifest(scope)
  );
  if (scopeKey(latest.scope) !== key ||
      latest.activationRevision !== staged.revision ||
      latest.bundleSha256 !== staged.hash) {
    throw new Error("Activation changed during staging; retry reconcile");
  }

  // Cạnh tranh giữa hai lần reconcile của cùng scope phải được serialize/CAS.
  await perScopeLock.withLock(key, async () => {
    const nowActive = activeByScope.get(key);
    if (nowActive && nowActive.revision >= staged.revision) return;
    activeByScope.set(key, staged); // Swap trọn snapshot, không cập nhật nửa bundle.
  });

  await distributionAudit.recordApplied({
    scope: key,
    revision: staged.revision,
    version: staged.version,
    bundleHash: staged.hash
  });
}
```

Điểm chính: event chỉ là **hint**; manifest lấy từ registry, verify chữ ký/scope/revision; artifact verify hash, compile trước khi dùng; snapshot được thay **nguyên khối**; bản cũ/trùng bị bỏ qua; service ghi phiên bản thực sự áp dụng. Lần đọc lại desired revision giảm một loại race, nhưng **không thể bảo đảm registry không đổi ngay sau lần đọc ấy**. Muốn cam kết mạnh hơn phải dùng lease/epoch, subscriber barrier hoặc xác minh freshness tại đường request phù hợp.

**Giới hạn quan trọng của skeleton:** `Map` chỉ sống trong một process; không cung cấp đồng bộ giữa replicas, persistence chống rollback sau restart, bảo vệ khóa ký, kiểm soát clock skew, lease renewal, bounded concurrency, retry/backoff hay quản lý biến thể canary. `perScopeLock`, `trustedVerifier` và `compiler` cần triển khai và kiểm thử riêng. Khi process khởi động lại, phải lấy durable high-watermark hoặc desired state từ nguồn tin cậy trước khi đưa service vào readiness; không nhận một snapshot cũ trên ổ đĩa chỉ vì chữ ký còn hợp lệ.

### Đường request phải sử dụng snapshot theo hợp đồng freshness

```ts
async function authorizeDocumentRead(
  scope: Scope,
  input: AuthzInput,
  requireStrictFreshness: boolean
): Promise<"ALLOW" | "DENY" | "ERROR"> {
  const snapshot = activeByScope.get(scopeKey(scope));
  if (!snapshot) return "ERROR"; // PEP fail closed

  // Valid-until là hạn an toàn của bằng chứng activation cục bộ.
  if (Date.now() >= snapshot.validUntilEpochMs) return "ERROR";

  if (requireStrictFreshness) {
    // Dịch vụ tin cậy phải chứng minh current desired revision,
    // không chỉ đọc một local cache revision có thể stale.
    try {
      const currentRevision = await activationFreshnessGuard
        .getCurrentTrustedRevision(scope);
      if (currentRevision !== snapshot.revision) return "ERROR";
    } catch {
      return "ERROR";
    }
  }

  try {
    return snapshot.engine.evaluate(input);
  } catch {
    return "ERROR";
  }
}
```

PEP phải chặn cả `DENY` và `ERROR`, **không** coi `ERROR` là `ALLOW`. `activationFreshnessGuard` chỉ có thể đáp ứng strict freshness nếu kết quả của nó phản ánh nguồn authority đủ nhất quán theo yêu cầu; một cache replica không được bảo đảm độ mới **không** tạo ra strict guarantee. Ngay khi policy hiện hành, subject membership, resource owner, ACL, tenant và context cũng cần đủ mới; chúng thuộc phần *authorization data freshness* tách khỏi policy distribution.

## 9. Rollout canary, nhiều vùng và rollback có kiểm soát

Một lần deploy policy có thể tác động hàng chục service và hàng nghìn tenant. Quy trình triển khai nên chia thành các bước:

1. **Static validation và unit test:** kiểm tra cú pháp policy language, schema input, quyền RBAC/ABAC/object/tenant và default deny; so sánh decision matrix trước/sau.
2. **Publish artifact bất biến:** lưu bundle và hash; ghi provenance/reviewer/approval và compatibility với engine.
3. **Prepare trên các node đích:** tải/verify/compile policy, đánh dấu `PREPARED`, kiểm tra thiếu dependency trước khi kích hoạt.
4. **Shadow evaluation (nếu phù hợp):** chạy policy mới song song nhưng **không dùng kết quả shadow để cấp quyền**; so `ALLOW -> DENY` và `DENY -> ALLOW` với chính sách kỳ vọng.
5. **Canary scope nhỏ:** kích hoạt theo tenant/cohort/service được control plane chọn; ghi policy/activation revision vào decision log.
6. **Theo dõi và mở rộng:** kiểm tra node coverage, propagation lag, lỗi compile/verify, quyết định `DENY` bất thường, latency PDP và business impact.
7. **Kết thúc / rollback:** chỉ mở rộng khi thỏa tiêu chí và đã nhận xác nhận thực thi; rollback là một activation revision **mới**, có audit đầy đủ.

**Canary ngẫu nhiên theo từng request** có thể làm một workflow nhiều bước thấy các chính sách khác nhau. Thường nên gắn cohort ổn định theo tenant hoặc transaction (do server chọn), đồng thời xác định hành vi khi request chuyển service/vùng. Không cho client tự chọn cohort hoặc version để né chính sách.

Rollback **không mặc định an toàn**. Nếu `v8` khắc phục lỗ hổng của `v7`, chuyển lại `v7` có thể cấp quyền quá rộng. Có thể cần hotfix `v9` hoặc tạm dừng thao tác nhạy cảm thay vì rollback. Kiểm soát quyền của operator rollback và lưu reason/approval cũng quan trọng như khi activate.

## 10. Sự cố distribution và hành vi được kỳ vọng

| Sự cố | Rủi ro | Biện pháp/kỳ vọng |
|---|---|---|
| Broker mất event | Node không biết revision mới | Periodic pull reconcile, startup sync, metric version lag. |
| Event đến trễ hoặc trùng | Ghi đè bản mới bằng bản cũ hoặc compile lặp | Monotonic `activation_revision`, idempotent processing, compare version/hash. |
| Node offline khi revoke policy | Node tiếp tục cho `ALLOW` theo policy cũ | Freshness guard, bounded staleness theo rủi ro, chặn đường nhạy cảm khi không chứng minh được rev hiện hành. |
| Registry tạm thời unavailable | Node không tải được desired state | Retry/backoff, health/readiness và fail-closed với hoạt động cần strict freshness. |
| Artifact bị sửa hoặc tải dở | Engine nhận rule ngoài ý muốn hoặc lỗi parse | Verify chữ ký manifest, hash nội dung, schema và compile trước swap. |
| Artifact không tương thích runtime | PDP không đánh giá được / khác ngữ nghĩa | Engine compatibility gate, reject activation tại node, không fallback allow. |
| Nhiều instance chuyển phiên bản lệch nhau | Cùng request ra kết quả khác theo vùng | Ack coverage, stable cohort, routing/barrier hoặc tạm dừng hành động nhạy cảm cho tới convergence. |
| Rollback event có revision cũ | Node không biết rollback hoặc nhận rollback như downgrade | Rollback bằng revision mới trỏ về artifact đã được kiểm duyệt. |
| Cache quyết định còn `ALLOW` cũ | Bỏ qua policy/role/ACL thay đổi | Cache key version-aware, invalidate và re-evaluate lúc thực thi. |
| Database/entitlement store bị phân vùng | PDP có policy mới nhưng dữ liệu quyền cũ | Theo dõi dữ liệu quyền riêng, kiểm tra phiên bản hiện hành hoặc fail closed. |
| Kẻ tấn công giả policy event | Bắt PDP nạp rule mở quyền | Event chỉ hint, manifest signed/verified từ registry trusted, authn/authz cho control plane. |
| Clock lệch làm lease hết hạn sai | Từ chối nhầm hoặc chấp nhận bản stale | Nguồn thời gian quản lý, skew bound, lease semantics và test boundary. |

### Cold start và failover giữa các region

Node vừa khởi động **không nên sẵn sàng phục vụ quyền nhạy cảm** nếu chưa biết desired activation state và chưa verify artifact. Khi region chính lỗi, region dự phòng cần có artifact và manifest hợp lệ, nhưng **không được tự suy đoán** rằng bản cuối còn hiệu lực nếu có khả năng revoke vừa xảy ra. Chuyển vùng phải đi kèm consistency contract và định tuyến tới PDP đã bắt kịp revision, hoặc chặn hoạt động không thể xác minh.

## 11. Cache và dữ liệu authorization ngoài policy bundle

Policy `documents.read@v8` được phân phối đầy đủ nhưng subject mất role `viewer` lúc 10:05; nếu decision cache còn `ALLOW` từ 10:03, quyền vẫn có thể bị vi phạm. Vì thế cần quản lý hai nhóm dependency **riêng nhưng phối hợp**:

- **Logic dependency:** policy/bundle version, activation revision, combining algorithm và engine version.
- **Data dependency:** subject entitlement version, resource owner/ACL/status version, tenant membership, context MFA/session, attribute freshness.

Một cache key có thể mang:

```text
authz:{service}:{tenant}:{policy_id}:{policy_version}:{activation_revision}:
     {subject_id}:{entitlement_version}:{action}:{resource_id}:
     {resource_authz_version}:{context_fingerprint}
```

Key trên là **mẫu khái niệm**; cách dùng phải bảo đảm những version đến từ nguồn tin cậy đủ mới. Nếu chính các version bị cache stale, đổi cấu trúc key cũng không ngăn lỗi. Khi phát hành policy mới, có thể warm compiled bundle để giảm gián đoạn, nhưng không nên warm hàng loạt kết quả `ALLOW` dựa trên entitlement chưa xác minh.

Với **search, list, export**, mỗi đường dữ liệu phải dùng cùng semantic quyền cho từng object hoặc một query pushdown có thể chứng minh tương đương. Không dùng một `ALLOW` trên bản tài liệu để cấp quyền với cả thư mục hay toàn bộ tenant; cũng không dùng role `admin` của service worker thay quyền user mà worker đang đại diện.

## 12. Observability, audit và SLO phân phối policy

Việc biết control plane đã báo “publish thành công” **không đủ**. Hệ thống cần thấy mỗi node đang thực sự áp dụng bản gì, trong phạm vi nào, và tỷ lệ request bị ảnh hưởng ra sao.

| Metric / tín hiệu | Cách sử dụng |
|---|---|
| `policy_activation_revision_desired` | Revision mục tiêu từ registry cho scope đang quản lý. |
| `policy_activation_revision_applied` | Revision node thực sự đang dùng; không lấy từ event đã nhận. |
| `policy_distribution_lag_seconds` | Trễ từ thời điểm activation commit tới khi node áp dụng; đo p95/p99 và max phù hợp. |
| `policy_distribution_ack_coverage` | Tỷ lệ node đủ điều kiện trong phạm vi đã xác nhận bản mong muốn. |
| `policy_bundle_verify_failures_total` | Lỗi signature/hash/scope/schema/compatibility; cần cảnh báo. |
| `policy_reconcile_errors_total` | Lỗi pull/compile/registry hoặc retry kéo dài. |
| `policy_snapshot_age_seconds` | Tuổi của bằng chứng activation/snapshot ở request path. |
| `policy_evaluation_error_total` | PDP trả `ERROR` hoặc PEP fail closed khi không thể xác minh quyền. |
| `authz_decision_allow_deny_rate` | Phát hiện khác biệt quyết định sau rollout; phân tích cùng phân bố traffic. |
| `policy_shadow_diff_rate` | Tỷ lệ quyết định khác nhau giữa candidate và active policy khi shadow. |

Metric có label theo service, region, environment, policy family hoặc rollout cohort là hữu ích; tránh dùng `subject_id`, `resource_id` hoặc tenant ID có cardinality quá lớn làm label hàng loạt. Log chi tiết có thể lưu scope/tenant một cách kiểm soát quyền, hạn chế dữ liệu nhạy cảm và thời gian lưu.

### Audit của hai loại sự kiện

1. **Management/distribution audit:** ai tạo, duyệt, publish, activate hoặc rollback; artifact/hash, revision trước/sau, scope, thời điểm, lý do, node nhận và lỗi triển khai.
2. **Authorization decision audit:** request/trace ID, subject, action, resource, tenant, effect/reason, `policy_version`, `activation_revision`, điểm PEP/PDP và phiên bản dữ liệu quyền khi cần.

Ví dụ event không chứa credential:

```json
{
  "event_type": "POLICY_SNAPSHOT_APPLIED",
  "occurred_at": "2026-11-28T10:00:04Z",
  "service": "document-api",
  "region": "region-2",
  "scope": "production/document-api/tenant-A",
  "policy_id": "documents.read",
  "policy_version": "v8",
  "activation_revision": 185,
  "result": "APPLIED"
}
```

Không log raw access token, signing private key, toàn bộ policy input chứa dữ liệu nhạy cảm hoặc nội dung tài liệu. Bằng chứng audit phải giúp điều tra “node nào đã dùng bản nào” nhưng bản thân API xem log cũng phải có authorization theo tenant/role thích hợp.

## 13. Kiểm thử phân phối và khả năng chịu lỗi

Nên kiểm thử **policy unit test** cùng với **integration/chaos test của distribution**, vì evaluator đúng chưa chứng minh các node đang dùng evaluator đúng phiên bản. Các bài kiểm thử nên xác minh **hành vi quyết định và trạng thái data plane**, không chỉ kiểm tra callback nhận event.

| Ca kiểm thử | Kết quả phải xác minh |
|---|---|
| Publish `v8` nhưng chưa activate | Node có thể stage `v8`; request production vẫn dùng version active được chọn. |
| Activate `v8` cho tenant A, tenant B vẫn `v7` | Scope selection đúng; không lẫn quyền/decision/cache giữa tenant. |
| Event `rev=185` bị nhận hai lần | Idempotent; không compile/swap vô hạn, không thay kết quả. |
| Event `rev=184` đến sau `rev=185` | Bỏ event cũ; snapshot không downgrade. |
| Missing event hoặc node offline rồi reconnect | Periodic reconcile/boot sync cuối cùng đạt desired revision. |
| Manifest sai chữ ký hoặc scope | Từ chối nạp artifact; không thực hiện `ALLOW` từ rule chưa tin. |
| Artifact hash sai hoặc compile lỗi | Không swap nửa policy; trạng thái lỗi/metric được ghi. |
| Một PDP trong region dùng version cũ | Readiness/routing/barrier hoặc freshness guard bảo đảm chính sách có cam kết được tôn trọng. |
| Registry lỗi khi yêu cầu strict freshness | PEP fail closed, không cho phép hành động nhạy cảm. |
| Bounded stale hết hạn | Không tiếp tục `ALLOW` từ LKG quá hạn. |
| Rollback nội dung `v8 -> v7` qua revision mới | Node chấp nhận revision mới, audit lý do và test rủi ro mở quyền. |
| Role/ACL/owner bị thu hồi nhưng policy bundle không đổi | Không tái sử dụng cached `ALLOW` sai; kiểm tra entitlement/resource freshness. |
| Đồng thời update policy và resource | Không rò rỉ quyền qua TOCTOU; PEP/repository xử lý đúng consistency contract. |
| Engine cũ không hiểu policy mới | Reject chuẩn bị/kích hoạt, không nới quyền hoặc bỏ qua rule. |
| User thay header `X-Policy-Version` hoặc tenant ID | Không chọn được version/tenant tùy ý ở server. |
| Worker/job/export đang chạy khi activation đổi | Áp dụng quy tắc chốt version hoặc tái kiểm tra quyền đã định nghĩa; không bypass. |

Các tình huống trên nên được chạy trong môi trường test kiểm soát được **network delay, event ordering, clock, registry availability và deployment topology**. Kết quả được so với policy reference trên các trường hợp `ALLOW`/`DENY`, gồm RBAC, ABAC, object-level, tenant và default deny. Với những điều kiện cần chặn quyền tức thời, nên có test **emergency revoke** chứng minh node còn stale không thể hoàn tất thao tác trái quyền.

### Bài thực hành: khi một vùng chưa nhận bản mới

Hệ thống có hai vùng `region-A` và `region-B`. Cả hai đang dùng `documents.read@v5`. Tại 14:00, nhóm bảo mật kích hoạt `v6` để **cấm viewer đọc tài liệu `RESTRICTED` khi thiếu MFA**. Vùng A áp dụng `rev=206` ngay; vùng B mất kết nối registry và còn `rev=205`. User không có MFA thử đọc một tài liệu restricted qua region B lúc 14:01.

**Câu hỏi:** (1) Nếu `region-B` trả `ALLOW` bằng `v5`, rủi ro là gì? (2) Những cơ chế nào phải có để không vượt quá cam kết thu hồi? (3) Khi khôi phục kết nối, node cần làm gì nếu nhận event `rev=204`, rồi `rev=206`?

**Gợi ý lời giải:** Nếu policy `v6` cần có hiệu lực ngay, vùng B dùng `v5` và cho `ALLOW` là **lỗi bảo mật**; lỗi nằm ở đường thực thi không đáp ứng freshness contract, dù artifact `v5` từng hợp lệ. Để chặn, có thể yêu cầu xác minh revision hiện hành qua nguồn đáng tin, chặn thao tác nhạy cảm khi không chứng minh được độ mới hoặc điều phối activation barrier/routing tới vùng đã cập nhật. Nếu hệ thống chủ động chấp nhận bounded stale cho một loại thao tác ít nhạy cảm, cần giới hạn rõ và không tuyên bố revoke tức thì. Khi kết nối phục hồi, node pull desired manifest, verify, nạp snapshot mới và bỏ `rev=204`; `rev=206` được áp dụng nếu là desired revision hợp lệ, đúng scope/hash, không có revision mới hơn. Audit phải ghi lúc nào mỗi node thật sự dùng phiên bản nào.

## 14. Checklist trước khi vận hành policy distribution

1. **Control plane có nguồn sự thật:** policy artifact bất biến, manifest/hash/chữ ký tin cậy, registry xác định activation revision theo environment/service/tenant.
2. **Tách publish và activate:** stage và verify/compile trước khi đổi active; chỉ operator có quyền mới được kích hoạt/rollback.
3. **Phân phối có tự phục hồi:** event là hint, periodic pull reconcile, startup sync, retry/backoff, xử lý event mất/trễ/trùng và revision tăng đơn điệu.
4. **Áp dụng snapshot nguyên tử:** không dùng nửa bundle mới/nửa bundle cũ; kiểm tra engine compatibility và scope trước swap.
5. **Chọn consistency contract theo rủi ro:** strict freshness hoặc bounded stale có giới hạn; emergency revoke không phụ thuộc TTL hay last-known-good vô hạn.
6. **Đảm bảo enforcement trên server:** PEP chặn `DENY`/`ERROR`; mọi đường API, service, worker, search/export và data access dùng quyền phù hợp.
7. **Theo dõi cả dữ liệu quyền:** role, group, owner, ACL, tenant, context và cache cũng cần độ mới, version và invalidation thích hợp.
8. **Có observability và audit:** desired/applied revision, node coverage, distribution lag, verify/compile failures, policy decision reason/version.
9. **Thử failure modes trước production:** partition, cold start, rollback, mixed-version, stale cache, signature mismatch, cross-tenant, revoke, TOCTOU và fail closed.

**Policy distribution** là sự phối hợp giữa **độ sẵn sàng của hệ thống** và **tính đúng của quyết định phân quyền**. Phân phối nhanh chỉ có giá trị khi policy được xác minh, áp dụng đúng scope, phản ánh phiên bản đã có hiệu lực và không tiếp tục cấp quyền trái phép lúc thành phần phân phối gặp sự cố. Một thiết kế tốt mô tả rõ mức độ nhất quán cần đạt, đo được tình trạng của từng PDP/PEP, và luôn giữ cơ chế chặn ở phía server đối với các hành động mà quyền không thể xác minh chắc chắn.
