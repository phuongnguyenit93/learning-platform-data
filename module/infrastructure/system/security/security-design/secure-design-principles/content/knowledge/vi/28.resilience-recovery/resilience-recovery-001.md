# Secure failure và recovery

> **Chương:** Resilience và recovery  
> **Module:** `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`  
> **Định hướng:** Vận dụng các nguyên tắc thiết kế an toàn như **least privilege**, **secure defaults**, **defense in depth**, **fail secure**, phân định **trust boundary**, giảm bề mặt tấn công và đánh giá kiến trúc trước khi triển khai.  
> **Trọng tâm:** Hệ thống phải chuyển vào **trạng thái lỗi có kiểm soát và không tự mở quyền**, đồng thời có khả năng duy trì các chức năng an toàn, giới hạn ảnh hưởng, phát hiện, phục hồi và chứng minh **quyền, dữ liệu, trạng thái và tác dụng phụ** vẫn đúng.

## 1. Sự cố mở đầu: mất Policy Service và lựa chọn `allowAll`

Một nền tảng SaaS quản lý hồ sơ cho các tổ chức A, B và C. Những yêu cầu đọc, xuất dữ liệu và chia sẻ hồ sơ được API kiểm tra qua một Policy Decision Point (PDP) riêng. Lúc 09:05, network partition khiến API không kết nối được PDP.

Nhóm phát triển từng thêm fallback:

```typescript
// ANTI-PATTERN: mất Policy Service thì coi mọi request đã xác thực là được phép.
async function mayExport(principal: Principal, documentId: string) {
  try {
    return await policyService.allow(principal, "document.export", documentId);
  } catch {
    return principal.isAuthenticated;
  }
}
```

Traffic vẫn “xanh”, nhưng một tích hợp của tenant A có token hợp lệ đã xuất dữ liệu tenant B vì API không còn xét quyền theo object. Đến 09:25, Policy Service hoạt động lại, song một số export jobs vẫn chạy và các file đã được phát bằng signed URL dài hạn.

**Lỗi chính không phải PDP downtime** mà là **chuyển một kết quả không biết/không kiểm chứng thành quyền `ALLOW`**, rồi để worker, storage và cache kéo dài tác động sau khi phụ thuộc phục hồi.

Một phương án tốt phải tách:

- Yêu cầu **không nhạy cảm, công khai** có thể phục vụ theo chính sách riêng.
- Yêu cầu được chứng minh là **đã có quyền hợp lệ, còn hạn và đúng scope** có thể tiếp tục theo hợp đồng cache/grant đã được duyệt.
- Yêu cầu cần **quyết định quyền mới** phải từ chối hoặc xếp vào trạng thái chờ an toàn, không cấp `ALLOW` mặc định.
- Job, file và quyền phát sinh khi sự cố cần được điều tra/thu hồi; “PDP đã khỏe” không tự hoàn tác side effect.

**Câu hỏi xuyên suốt:** Nếu ngay lúc này AuthN, AuthZ, KMS, database, broker, DNS hoặc control plane không sẵn sàng, hệ thống sẽ **không làm điều nguy hiểm nào**, có thể **tiếp tục làm việc an toàn nào**, và **dựa vào bằng chứng gì để phục hồi quyền thực thi bình thường**?

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt *secure failure*, *graceful degradation*, *resilience*, *recovery*, *failover*, *rollback* và *incident containment*.
2. Thiết kế trạng thái lỗi có phạm vi theo **subject–action–resource–context**, không dùng `catch { return true }`.
3. Nhận diện hậu quả khi AuthN/AuthZ, KMS, storage, broker, DNS, certificate, policy cache hoặc admin plane lỗi.
4. Áp dụng timeout, circuit breaker, bulkhead, backpressure, retry và idempotency **mà không làm rộng quyền**.
5. Chọn chế độ *read-only*, *quarantined*, *queued*, *limited-service* hoặc *deny sensitive operations* có điều kiện.
6. Phân biệt **khôi phục availability** với **khôi phục integrity và authorization**, tránh replay tác dụng phụ và hồi sinh quyền đã thu hồi.
7. Thiết kế observability, runbook, incident response, failure injection, test matrix và ADR có tiêu chí phục hồi an toàn.

## 2. Từ điển: các thuật ngữ liên quan nhưng không tương đương

| Khái niệm | Câu hỏi chính | Điều nó không tự đảm bảo |
|---|---|---|
| **Secure failure / fail secure** | Khi kiểm soát không hoạt động hoặc thiếu bằng chứng, kết quả có giữ bất biến an ninh? | Không tự đảm bảo uptime tối đa |
| **Fail closed** | Một ranh giới truy cập mặc định từ chối khi không có quyết định hợp lệ? | Không nhất thiết là trạng thái tốt nhất cho mọi chức năng công khai |
| **Fail open** | Khi thiếu kiểm soát, thao tác được tiếp tục mà không kiểm chứng? | Thường nguy hiểm với action nhạy cảm |
| **Graceful degradation** | Có thể giảm chức năng trong giới hạn an toàn thay vì lỗi toàn bộ? | Không được tự bỏ authorization |
| **Resilience** | Có thể chịu lỗi, hạn chế lan truyền và duy trì mục tiêu hệ thống? | Không chứng minh dữ liệu đã đúng sau sự cố |
| **Recovery** | Có thể đưa hệ thống từ trạng thái lỗi sang trạng thái được phép vận hành? | Server start/HTTP 200 không phải hoàn tất recovery |
| **Failover** | Có thể chuyển dịch vụ tới instance/region/primary khác? | Không tự bảo đảm state, IAM và key policy giống nhau |
| **Rollback** | Có thể trở lại version/config hoặc trạng thái dữ liệu cũ? | Không tua ngược tiền đã chuyển, email đã gửi, quyền đã thu hồi |
| **Containment** | Có thể cô lập thành phần/thẩm quyền bị lỗi hoặc bị chiếm? | Chưa phải sửa nguyên nhân hay phục hồi dữ liệu |
| **RTO** | Mục tiêu thời gian phục hồi | Không chấp nhận bỏ các kiểm tra integrity |
| **RPO** | Mức mất dữ liệu theo thời gian được chấp nhận | Không cho phép mất hoặc nhân đôi external side effects tùy ý |
| **Blast radius** | Một lỗi/compromise ảnh hưởng tới bao nhiêu tài sản/chủ thể? | Không chỉ do số lượng service hoặc subnet |
| **Error budget / SLO** | Mức mục tiêu chất lượng dịch vụ | Không thay invariant về confidentiality/integrity |

### 2.1. “Lỗi an toàn” không đồng nghĩa “luôn trả 403”

Ví dụ:

- Không truy xuất được PDP để cấp quyền xuất hồ sơ: **không tạo export mới**.
- Không truy xuất được recommender: **trả trang không có gợi ý**, vẫn giữ quyền cho dữ liệu chính.
- Không truy xuất được database ghi: **chuyển thao tác ghi sang bảo trì/chờ hợp lệ**, không ghi vào file plaintext tùy ý.
- Không kiểm chứng được chữ ký webhook: **không áp hành động từ webhook**; có thể lưu gói dữ liệu dưới quyền hạn chế để điều tra.
- Không tải được nội dung trả phí: **không trả nội dung miễn phí** chỉ vì payment/entitlement service lỗi.

Fail secure là **bất biến của hệ thống trước một failure mode cụ thể**, không phải một bảng mã HTTP toàn cục.

### 2.2. Ưu tiên security outcome

```text
PROTECTED ACTION:
  ALLOW only if:
    identity/evidence valid for this entry point
    authorization decision valid for exact action/resource/context
    required integrity/side-effect prerequisites hold
  otherwise:
    no protected side effect
    optional safe queue/read-only response according to policy
```

Ở đây “protected action” bao gồm cả đọc dữ liệu riêng, update, grant, export, tạo signed URL, gọi KMS decrypt, gửi payment và thay IAM; không chỉ các request ghi vào database.

## 3. Bốn mục tiêu khi thiết kế secure failure

**Mục tiêu 1 – Ngăn nâng quyền do lỗi:** Mất dependency không tạo admin, guest quyền rộng, bypass policy hoặc tự chọn key khác.

**Mục tiêu 2 – Giới hạn thiệt hại:** Nếu một worker, cell, cache hoặc issuer lỗi, không để lỗi lan toàn bộ tenant/region và không nhân đôi side effects.

**Mục tiêu 3 – Cung cấp chức năng an toàn còn lại:** Chỉ suy giảm các tính năng phụ thuộc; giữ read-only hoặc public features khi nguồn/quyền hiện còn đáng tin.

**Mục tiêu 4 – Khôi phục có bằng chứng:** Đủ căn cứ về cấu hình, policy, dữ liệu, IAM, job và phiên bản mới trước khi mở lại hành động nhạy cảm.

### 3.1. Một bất biến cho từng lớp

```text
S1. AuthN failure -> no invented trusted principal.
S2. AuthZ DENY/UNKNOWN/ERROR -> no protected ALLOW.
S3. KMS key/signature/integrity failure -> no plaintext/key fallback.
S4. Queue retries -> no duplicated irreversible business effect.
S5. Database failover -> no stale writer / cross-tenant mixing.
S6. Policy/role restore -> no resurrected revoked privilege.
S7. Control plane outage -> no emergency self-grant by runtime.
S8. Recovery cutover -> no production exposure before critical gates PASS.
```

Một bất biến tốt có **nơi enforcement**, **dữ liệu cần kiểm tra**, **cách đo** và **test chứng minh**. Viết `failSecure: true` trong YAML rồi không kiểm tra hành vi thực không đủ.

## 4. Trạng thái hoạt động: không chỉ HEALTHY và DOWN

Thay vì một boolean `serviceAvailable`, thiết kế các trạng thái có ngữ nghĩa rõ:

```mermaid
stateDiagram-v2
    [*] --> NORMAL: Controls and dependencies verified
    NORMAL --> DEGRADED: Noncritical dependency failure
    NORMAL --> CONTAINED: Security control or integrity uncertain
    DEGRADED --> NORMAL: Health and policy validated
    DEGRADED --> CONTAINED: Critical invariant fails
    CONTAINED --> RECOVERING: Incident controlled, candidate ready
    RECOVERING --> VERIFYING: Restore/rebuild and reconcile
    VERIFYING --> NORMAL: All required gates PASS
    VERIFYING --> CONTAINED: Any critical gate fails
    CONTAINED --> MANUAL_REVIEW: Evidence missing or high-risk action
    MANUAL_REVIEW --> RECOVERING: Authorized recovery plan
```

Các trạng thái chỉ là **mô hình logic**; một hệ thống có thể có trạng thái per tenant, per resource hoặc per feature. Không nhất thiết tất cả microservices cùng chuyển trạng thái.

### 4.1. Bảng hành vi theo trạng thái

| State | Tình huống | Được làm khi đáp ứng điều kiện | Bị cấm |
|---|---|---|---|
| `NORMAL` | Policy và dữ liệu đã xác minh | Hành động đúng quyền và policy | Bypass PEP |
| `DEGRADED` | Search/recommender không khả dụng | Đọc dữ liệu chính theo quyền; bỏ tính năng phụ | Mở dữ liệu riêng chỉ để có kết quả |
| `READ_ONLY` | Hệ ghi mất nhất quán | Đọc dữ liệu từ snapshot đã kiểm chứng, đúng quyền | Ghi/cấp grant từ snapshot không xác định |
| `QUEUED` | Downstream tạm chậm | Nhận job có thẩm quyền rõ, TTL/scope và capacity bound | Xem nhận job là thực thi thành công |
| `CONTAINED` | KMS/issuer/PDP bị nghi compromise | Chặn đúng phạm vi bị ảnh hưởng, giữ evidence | Tự mở admin key để tiếp tục |
| `RECOVERING` | Đang restore/catch-up | Verify, reconcile, chạy test với quyền riêng | Gửi payment/email ngoài kế hoạch |
| `VERIFYING` | Component đã lên nhưng chưa đạt invariants | Probes, read-only validation | Mở protected writes theo health HTTP |
| `NORMAL` sau cutover | Gate PASS, writer được fence | Phục vụ theo quyền và trạng thái mới | Bỏ monitor drift sau cutover |

**Lưu ý:** Một chế độ `READ_ONLY` vẫn có thể **tiết lộ dữ liệu** nếu stale ACL cho phép người đã bị revoke. Do đó “read-only là an toàn” chỉ đúng khi **quyền đọc và nguồn dữ liệu đang phục vụ cũng hợp lệ**.

## 5. Ranh giới tin cậy trong một hệ thống phân tán

```mermaid
flowchart TB
    USER["User / partner request"] --> GATE["Gateway/AuthN admission"]
    GATE --> API["API PEP: action + resource"]
    API --> PDP["Policy service + verified attributes"]
    API --> DATA[("Tenant-scoped DB and object storage")]
    API --> Q["Broker / outbox"]
    Q --> WORK["Worker principal + job PEP"]
    WORK --> DATA
    API --> KMS["KMS/key usage service"]
    ADMIN["IAM/CA/policy control plane"] -. "Governed changes" .-> GATE
    ADMIN -. "Governed changes" .-> PDP
    ADMIN -. "Governed changes" .-> KMS
    BACKUP["Backup/DR trust domain"] --> RESTORE["Isolated recovery workspace"]
    RESTORE -. "Authorized validated cutover only" .-> DATA
```

Một lỗi ở **gateway** không được tự khiến backend bỏ AuthZ. Một lỗi ở **PDP** không được khiến client tự chọn policy. Một lỗi ở **KMS** không được khiến data service xuất plaintext. Một lỗi ở **broker** không được khiến worker tự bỏ idempotency; lỗi **control plane** không cho runtime tự sửa IAM.

### 5.1. Ma trận failure boundary

| Boundary lỗi | Điều không thể tin nữa | Điều còn có thể tin nếu còn hiệu lực và có bằng chứng |
|---|---|---|
| Client ↔ Gateway | Header/ID/token chưa verify | Authenticated context tạo từ verifier đáng tin |
| API ↔ PDP | Quyết định mới không có kết quả | Cache `ALLOW` scoped còn hợp lệ theo policy, nếu đã duyệt |
| API ↔ KMS | Khả năng unwrap hoặc trạng thái key hiện tại | Ciphertext có thể giữ nguyên, không tự decrypt |
| API ↔ DB | Freshness/transaction/write commit | Snapshot read-only với data integrity và authz được kiểm tra |
| Broker ↔ Worker | Delivery/acknowledgment chính xác một lần | Operation ID, idempotency store và job authority còn hợp lệ |
| Worker ↔ External provider | Kết quả side effect không chắc | Provider receipt/status từ kênh được xác minh |
| Region ↔ Region | Replication position và key/policy equivalence | Verified checkpoint, IAM/key mapping và fencing |
| Runtime ↔ Control plane | Policy/cert issuance mới không khả dụng | Chính sách/credential đã phát còn hợp lệ theo contract |

### 5.2. Fault domain khác trust domain

Một **fault domain** là phạm vi cùng có khả năng lỗi hạ tầng (host, zone, region). Một **trust domain** là phạm vi cấp và chấp nhận danh tính/quyền. Hai khái niệm có thể chồng lấn nhưng không giống nhau.

Chuyển workload sang region dự phòng có thể giải quyết fault domain, nhưng nếu region đó dùng IAM role quyền rộng hoặc trust issuer sai, hệ thống **khôi phục uptime bằng cách hủy ranh giới bảo mật**. Kiến trúc cần review cả hai chiều.

## 6. AuthN và AuthZ khi dependency lỗi: giữ nguyên quyền tối thiểu

Authentication và authorization cần được tách để một trạng thái lỗi không bị diễn giải sai:

```text
AuthN: credential -> authenticated principal, issuer, audience, expiry
AuthZ: principal + action + resource + context -> decision
```

Một principal được xác thực không tự có quyền thực hiện mọi hành động. Khi PDP lỗi, không sử dụng `isAuthenticated` thay thế quyết định theo object/tenant.

### 6.1. Thiết kế kết quả dạng tổng thay vì boolean dễ nhầm

```typescript
type PolicyResult =
  | { kind: "ALLOW"; subject: string; action: string; resource: string;
      policyVersion: string; validUntil: number }
  | { kind: "DENY"; reasonCode: string }
  | { kind: "UNKNOWN"; reasonCode: string }
  | { kind: "ERROR"; reasonCode: string };

function mayExecuteProtectedAction(
  r: PolicyResult,
  expected: { subject: string; action: string; resource: string },
  now: number
): boolean {
  return r.kind === "ALLOW"
    && r.subject === expected.subject
    && r.action === expected.action
    && r.resource === expected.resource
    && now < r.validUntil;
}
```

Đây là mẫu diễn tả **một phần hợp đồng**. Triển khai thực tế cần xác minh kết quả do thành phần có thẩm quyền tạo, context/tenant/credential scope, trạng thái principal/resource, chính sách hiệu lực và cách vô hiệu cache. Không cho caller tạo một object `{kind:"ALLOW"}` rồi coi là quyết định thật.

### 6.2. Các trường hợp lỗi xác thực

| Tình huống | Sai lầm | Hành vi đúng |
|---|---|---|
| Token signature không hợp lệ | Decode `sub` rồi dùng | Không thiết lập trusted principal |
| Issuer/audience không khớp | Tin “token nội bộ” chung | Từ chối ở API không được chỉ định |
| JWKS/key fetch lỗi | Bỏ kiểm tra chữ ký | Chỉ chấp nhận key cache còn hiệu lực và đáng tin theo policy; ngoài ra không chấp nhận token mới |
| Principal bị disable | Chỉ xét `exp` của token | Áp trạng thái revoke/disable theo hợp đồng |
| Session store không sẵn | Tin cookie userId tự khai | Không tạo phiên có quyền |
| mTLS certificate sai service | Chấp nhận mọi cert cùng CA | Kiểm tra peer identity và quyền API |
| Authenticator recovery lỗi | Tự gửi credential mới cho email chưa xác minh | Chặn enrollment/khôi phục nhạy cảm |

### 6.3. Bounded-stale authorization không phải fail-open tùy ý

Một ứng dụng có thể quyết định sử dụng cache quyền trong khoảng ngắn khi PDP tạm lỗi nếu đáp ứng yêu cầu nghiệp vụ và kiểm soát:

- `ALLOW` được cấp trước đó cho **đúng principal, action, resource và context**.
- Kết quả còn hiệu lực, không vượt TTL và cơ chế revocation SLA.
- Không dùng cache quyền đọc thay cho quyền xóa, chia sẻ, xuất hàng loạt hoặc admin.
- Những trường hợp **nhạy cảm** có thể luôn yêu cầu kiểm tra mới.
- Cache có nguồn/integrity, không do caller tự ghi; có policy version/invalidation phù hợp.

Ví dụ **được thiết kế trước**: một viewer chỉ được đọc tài liệu X trong 30 giây với scoped grant còn hiệu lực; khi Policy Service không sẵn, API có thể phục vụ đúng X từ một snapshot an toàn, nhưng không dùng `viewer=true` để đọc toàn bộ tenant.

Nếu sản phẩm yêu cầu thu hồi gần tức thời, việc dùng cached ALLOW quá lâu có thể không đạt. **Cache là một lựa chọn có trade-off về độ tươi và bảo mật**, không phải phương án dự phòng tự động.

### 6.4. Phân biệt request mới và công việc đã cấp quyền

Một export job đã được cấp grant có thể có phạm vi/hạn dùng cụ thể. Khi PDP timeout:

- Nếu execution policy cho phép dùng **job authority còn hạn, được verify và không bị revoke**, worker có thể xử lý đúng job trong giới hạn.
- Nếu cần kiểm tra trạng thái mới (ví dụ refund, cấp role, xóa dữ liệu), worker phải chờ/từ chối nếu thiếu quyết định.
- Một message `authorized:true` hoặc `requested_by=admin` **không phải** grant có thẩm quyền.

## 7. KMS, secret store và certificate outage: không đổi sang “mã hóa tùy chọn”

Một hệ thống lưu dữ liệu nhạy cảm có thể cần KMS để tạo DEK, unwrap key, ký token hoặc xác thực certificate. Khi KMS không sẵn, một fallback nguy hiểm là “encrypt sau”, dùng một shared hardcoded key hoặc xuất plaintext.

### 7.1. Tách các thao tác key

| Operation | KMS lỗi thì sao? | Recovery contract |
|---|---|---|
| Tạo key mới cho object | Không lưu plaintext dưới nhãn `encrypted=true` | Chờ/queue bounded hoặc từ chối write |
| Decrypt protected content | Không trả plaintext khác nguồn hoặc thử global key | Chỉ dùng key/cache hợp lệ theo policy; nếu thiếu thì từ chối đọc |
| Rotate KEK | Không làm mất old ciphertext/key metadata | Tạm dừng migration, giữ trạng thái có thể phục hồi |
| Verify token signature | Không bỏ verify | Dùng trusted verification keys còn hiệu lực theo quy tắc |
| Sign new token | Không phát unsigned/weak signed token | Không phát token mới khi signer không có thẩm quyền |
| Backup encrypt | Không lưu archive plaintext không bảo vệ | Báo lỗi backup, theo dõi RPO và xử lý capacity an toàn |
| KMS key revoke/disable | Không tự enable key qua runtime workaround | Theo incident/change workflow riêng |

### 7.2. Cache DEK: hiệu năng và blast radius

Một số service cache DEK plaintext trong memory để giảm KMS calls. Khi KMS outage, cache có thể giúp đọc dữ liệu **đã được cấp phép** trong TTL; nhưng:

1. Cache phải ràng buộc đúng key, tenant, purpose, resource và version.
2. Không cho sử dụng DEK đã bị invalidate hoặc ngoài hợp đồng thu hồi.
3. Process bị RCE có thể thấy nhiều DEK nếu cache quá lớn hoặc dài.
4. Cần xác định hành vi khi cache miss, eviction và partial key rotation.

Một snapshot/ciphertext có thể còn nguyên dù KMS tạm không hoạt động; **chặn decrypt không nhất thiết là data loss**. Đừng chọn plaintext fallback vì muốn biểu đồ availability đẹp.

### 7.3. TLS/mTLS và certificate expiry

Nếu certificate hết hạn, sai peer identity hoặc trust chain không hợp lệ, không được tự động tắt TLS verification (`verify=false`), chấp nhận mọi certificate hoặc chuyển API nội bộ sang HTTP không bảo vệ. Có thể dùng certificate/key dự phòng **được cấp và kiểm tra trước** theo runbook, trong phạm vi trust policy.

Khi issuer/CA bị nghi compromise, chỉ rotate leaf certificate chưa chắc đủ; cần đánh giá CA/trust store, scope workload, revocation và những bên còn tin issuer cũ.

### 7.4. Backups và khóa cũ

Recovery từ backup cũ có thể cần KEK/DEK version cũ. Không destroy key cũ chỉ vì live database đã chuyển version nếu archive/DR còn phụ thuộc. Nhưng nếu key bị lộ, việc giữ quyền decrypt không hạn định cũng nguy hiểm. **Inventory, restore rehearsal, retention và incident risk** phải được xem trước thao tác delete/enable.

## 8. Database outage, replicas và read-only degradation

Database là dependency trọng yếu cho data integrity và authorization attributes. Các loại lỗi cần phân biệt:

| Sự cố DB | Rủi ro | Hướng xử lý |
|---|---|---|
| Primary mất kết nối | Write availability giảm | Chặn/queue writes bounded; failover có fencing |
| Read replica lag | Đọc stale ACL, balance hoặc resource state | Chỉ phục vụ action có staleness được duyệt |
| Transaction timeout | Không biết commit đã thành công chưa | Idempotency/operation status, không blind retry side effect |
| DB constraint failure | Dữ liệu/trạng thái không thỏa invariant | Rollback/no side effect, điều tra |
| Pool exhaustion | Request chậm và queue tăng | Backpressure/connection limits/fairness |
| Credential/role revoked | Runtime không có quyền query | Không fallback sang superuser |
| Partial schema deployment | App và schema lệch version | Compatibility/migration gates, rollback có kế hoạch |
| Tenant routing mismatch | Query data của cell/tenant khác | Validate mapping/ownership và current access policy |

### 8.1. Read-only có điều kiện

Nếu primary hỏng, có thể phục vụ **các tài nguyên đã có snapshot đúng** từ replica, miễn là:

- Replica được xác thực và không nghi bị sửa dữ liệu.
- Lượng lag được đo và đáp ứng hợp đồng cho loại action đó.
- Quyền đọc **không bị lấy từ ACL quá cũ** nếu user đã revoke.
- Response không gắn dữ liệu tenant khác hay object mới mà replica chưa có.
- Không cấp signed URL/export hoặc ghi grant chỉ vì “đọc được từ replica”.

Ví dụ một trang thông tin công khai có thể chấp nhận dữ liệu trễ vài phút, còn số dư tiền, quyết định thu hồi quyền hoặc trạng thái giao dịch nhạy cảm thường cần **freshness mạnh hơn**.

### 8.2. DB failover phải có fencing

Trong network partition, old primary và new primary có thể cùng tưởng mình là leader. Nếu cả hai được ghi, **split brain** tạo lịch sử dữ liệu không thể hợp nhất dễ dàng. Cơ chế lease/election, writer epoch/fencing và enforcement tại storage/writer gate cần được thiết kế, không chỉ thay DNS.

```text
Old primary: epoch 42
New primary: epoch 43 after authorized promotion

Write with epoch 42 -> reject as stale
Write with epoch 43 -> accept only if other invariants hold
```

Cơ chế này chỉ thực sự an toàn nếu **điểm ghi có thẩm quyền kiểm tra epoch**, không phải chỉ một biến cấu hình client.

### 8.3. Recovery không đồng nghĩa rollback DB tùy ý

Một DB được restore về thời điểm trước lỗi có thể bỏ qua payment, revocation, outbox và object upload đã xảy ra. Phải chọn checkpoint có bằng chứng, đối soát thay đổi hợp lệ/external effects và không reset authorization state chỉ vì data snapshot cũ.

## 9. Cache/search/CDN lỗi: tránh stale data và stale permission

Cache thường được dùng để giảm dependency load; trong sự cố, nó có thể làm hệ thống **có vẻ còn hoạt động** nhưng phục vụ dữ liệu sai.

### 9.1. Phân biệt loại cache

| Cache | Tác động khi stale | Chiến lược |
|---|---|---|
| Identity cache | Gộp nhầm issuer/user hoặc chấp nhận principal bị disable | Namespace và session/revoke validity |
| Authorization cache | `ALLOW` cũ vượt action/resource/tenant | Scoped decision, TTL/invalidation |
| Application data cache | Trả nội dung cũ/tenant khác | Key chứa tenant/resource/version và data classification |
| CDN cache | Trả response riêng cho caller khác | Private/no-store, vary/key đúng và purge khi cần |
| Search index | Leak snippet, facet, count từ dữ liệu revoked | Policy-aware query và rebuild/ACL invalidation |
| Secret/DEK cache | Dùng key đã disable hoặc lộ plaintext keys | Bounded lifecycle và scope |

### 9.2. Chức năng suy giảm không được mở dữ liệu

Nếu search engine không sẵn, có thể tạm ẩn ô tìm kiếm hoặc dùng một **đường query đã có AuthZ** với giới hạn tài nguyên. Không thay bằng cách chạy `SELECT * FROM documents` rồi lọc ở giao diện để giữ tính năng.

Khi CDN gặp lỗi, không chuyển sang public bucket tùy ý. Khi cache permission bị lỗi, không coi cache miss là ALLOW. Nếu cache trả dữ liệu từ version cũ, cần xem **freshness và security classification** theo action.

### 9.3. Bảo vệ cache key ở các trust boundary

```text
Incorrect:
  cache["document-42"] = private_body
  authzCache["user-7"] = true

Scoped form (minh họa):
  dataCache[tenant, object_id, version, representation, policy_scope]
  authzCache[principal_domain, principal, action, resource,
            context_version, policy_version, expiry]
```

Không phải mọi trường đều cần đưa vật lý vào key; có thể dùng invalidation/version epochs. Yêu cầu là **không tái sử dụng một kết quả không có giá trị tương đương trong context khác**.

### 9.4. Cache có thể biến outage thành sự cố kéo dài

PDP đã trở lại nhưng một cached `ALLOW` sai vẫn còn hiệu lực; export job đã được tạo vẫn nằm trong queue; CDN vẫn trả signed URL. Recovery phải có **cache invalidation, job/credential revoke và kết quả đối soát**, không dừng khi một health check chuyển sang xanh.

## 10. Timeout, retry và circuit breaker: giới hạn lỗi mà không thay đổi policy

Một hệ thống phân tán không thể gọi dependency vô hạn. Retry không kiểm soát có thể khuếch đại outage thành thác lỗi; circuit breaker có thể giữ tài nguyên cho yêu cầu khác nhưng **không định nghĩa authorization outcome thay bạn**.

### 10.1. Timeout như một phần của security contract

```text
Request budget = 800 ms
  AuthN: verified context from trusted boundary
  AuthZ: 100 ms budget
  Data read: 350 ms budget
  Response serialization + network: remaining budget

If AuthZ cannot decide before deadline:
  no protected action
  return controlled unavailable/timeout outcome
```

Các con số là **minh họa**, phải đo theo SLO và dependency thực tế. Mục đích là tránh để một service chờ vô hạn rồi hết thread/connection, chứ không dùng timeout để kích hoạt `allowAll`.

### 10.2. Retry chỉ với operation an toàn theo ngữ nghĩa

| Operation | Có thể retry? | Cần gì trước khi retry |
|---|---|---|
| Read-only policy lookup | Thường có thể trong bounded budget | Cùng principal/action/resource/context, không đổi fallback |
| Fetch public metadata | Có thể nếu không tạo side effect | Deadline, backoff/jitter và nguồn tin cậy |
| Read DB | Có thể tùy consistency | Không nhầm stale row với state hiện hành |
| Create job | Có thể với operation ID/unique constraint | Không tạo nhiều job cho một yêu cầu |
| Send payment/refund | Không blind retry sau timeout | Provider idempotency key/status reconciliation |
| Grant admin permission | Phải có authorization mới và idempotency/audit | Không chạy lại dưới `system` superuser |
| Generate signed URL | Kiểm tra scope/hạn ở mỗi lần phát | Không phát capability sống dài để bù lỗi |
| Change KMS policy | Tránh retry tự động thiếu evidence | Change workflow, exact target/version/approval |

**Retry cùng một request không có nghĩa cùng một state**: membership, resource owner, policy hoặc token có thể đã đổi. Hành động nhạy cảm cần điều kiện/version hiện hành trước side effect.

### 10.3. Circuit breaker không cấp quyền

```mermaid
stateDiagram-v2
    [*] --> CLOSED: Dependency healthy
    CLOSED --> OPEN: Failure threshold
    OPEN --> HALF_OPEN: Cooldown, bounded probes
    HALF_OPEN --> CLOSED: Verified recovery
    HALF_OPEN --> OPEN: Probe fails
```

Khi breaker của PDP ở trạng thái `OPEN`, request mới **không có quyết định quyền** trừ khi dùng một policy path/cached decision còn hợp lệ theo hợp đồng. Breaker giúp **chặn việc gọi một dependency đang lỗi**, không chuyển kết quả sang ALLOW.

### 10.4. Exponential backoff với jitter

```text
retry_delay = min(max_delay, base_delay * 2^attempt)
with jitter, bounded number of attempts and overall deadline
```

Tránh đồng loạt retry cùng lúc khi dependency vừa hồi phục (*thundering herd*). Không áp một chính sách retry chung cho mọi action: đọc công khai, cấp role, thanh toán và KMS decrypt có rủi ro khác nhau.

### 10.5. Bulkhead isolation

Tách thread pools, connection pools, worker queues hoặc concurrency limits cho các miền hoạt động giúp lỗi export không hút hết tài nguyên AuthN/API quan trọng. Ví dụ:

- Một nhóm export lớn từ tenant A không dùng hết pool database phục vụ tenant B.
- Search timeout không ngăn login hoặc thao tác khôi phục sự cố.
- Rotation worker bị throttle không làm tắt toàn bộ decrypt hợp lệ.
- Monitoring và control-plane approvals có capacity riêng khi incident xảy ra.

Bulkhead chỉ giảm **fault propagation**; nếu mọi pool dùng cùng credential có quyền đọc mọi tenant, **security blast radius vẫn rộng**.

## 11. Backpressure, rate limits và chống cạn kiệt tài nguyên

Resilience liên quan trực tiếp đến availability security. Kẻ tấn công có thể khai thác endpoint tốn CPU/KMS/DB hoặc tạo nhiều job để gây DoS, làm hệ thống rơi vào fallback kém bảo mật.

### 11.1. Phân biệt request admission và authorization

```text
Admission:
  Is request syntactically valid and within quotas/capacity?

Authentication:
  Who is calling, under which credential?

Authorization:
  May this subject perform this action on this resource?

Execution:
  Are preconditions, state transitions and idempotency satisfied?
```

Các bước có thể được tối ưu/thực hiện khác thứ tự trong phạm vi an toàn, nhưng **rate limit không thay AuthZ**. Một tenant còn quota không tự có quyền xem tài liệu B; một user có quyền xóa không có nghĩa được gửi vô hạn yêu cầu xóa cùng lúc.

### 11.2. Quota đa chiều

| Dimension | Ví dụ | Rủi ro nếu không tách |
|---|---|---|
| Per principal | Số request/export theo user/workload | Một credential chiếm hết capacity |
| Per tenant | CPU, storage, export jobs, KMS calls | Một khách hàng ảnh hưởng nhiều khách hàng |
| Per action | `report.export` thấp hơn `report.read` | Endpoint tốn tài nguyên bị abuse |
| Per resource | Number of concurrent writers for document | Race/lock contention và state corruption |
| Per cell/region | Giới hạn queue/connections | Một fault lan toàn vùng |
| Per issuer/source | Token validation rate, unknown `kid` lookups | Lạm dụng JWKS fetch/crypto verification |
| Control plane | Key/IAM/role changes rate | Thay quyền hàng loạt hoặc DoS quản trị |

### 11.3. Điều gì xảy ra khi quota store lỗi?

Một quota store mất kết nối có thể gây hai hành vi trái nhau:

- **Protected expensive operations:** Có thể ngừng nhận job mới hoặc dùng **local conservative limit** đã xác định trước.
- **Public essential requests:** Có thể tiếp tục trong quota/guard cục bộ nếu threat model và availability policy cho phép.

Không coi `quotaServiceUnavailable` là `unlimitedQuota` cho mọi action. Một local limiter vẫn cần chống bypass qua nhiều replicas; mức chấp nhận vượt quota tạm thời phải được **định lượng và ghi rõ**.

### 11.4. Load shedding có ưu tiên

Khi overload, có thể từ chối export batch và recomputation trước, ưu tiên request khẩn/đọc dữ liệu đã được cấp quyền, health và incident control. Nhưng “ưu tiên VIP/admin” không tự có nghĩa bỏ kiểm tra IAM; hệ thống phải phân biệt **ưu tiên tài nguyên** và **thẩm quyền làm việc**.

## 12. Queue, outbox và idempotency: không nhân đôi tác dụng phụ khi khôi phục

Lỗi sau một hành động thường có ba khả năng:

```text
1. Chưa thực thi.
2. Đã thực thi nhưng client/worker chưa nhận acknowledgment.
3. Thực thi một phần ở các hệ thống khác nhau.
```

Nếu không phân biệt, retry có thể tạo hai giao dịch, gửi hai email, xuất file hai lần hoặc cấp quyền admin nhiều lần.

### 12.1. Mô hình job có authority và trạng thái

```text
Job:
  job_id = export-J88
  operation_id = op-774
  owner_principal = user-42
  tenant_id = tenant-A (trusted resource scope)
  action = report.export
  resource_id = report-A17
  delegated_execution_grant = scoped, time-limited
  state = ACCEPTED | QUEUED | RUNNING | SUCCEEDED | FAILED | CANCELLED
  version = 5
```

Producer phải kiểm tra quyền tạo job; worker phải kiểm tra quyền thực thi theo job authority và resource state. **Message `authorized=true` tự khai** hoặc kết nối nội bộ không đủ.

### 12.2. Outbox/inbox và điểm commit

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as DB transaction
    participant O as Outbox relay
    participant B as Broker
    participant W as Worker
    participant P as External provider
    C->>A: Execute operation ID op-774
    A->>A: AuthN/AuthZ + validate
    A->>D: Commit business state + outbox event atomically
    D-->>A: Committed or status uncertain
    O->>D: Fetch pending outbox
    O->>B: Publish with stable event ID
    B->>W: Deliver (may repeat)
    W->>W: Inbox/dedupe + verify job authority
    W->>P: Use stable provider idempotency key
    P-->>W: Receipt/status
    W->>D: Persist result and ack state
```

Outbox giúp gắn event với DB commit theo mô hình transactional, nhưng **không tự bảo đảm exactly-once ở provider ngoài**. Cần provider operation ID, idempotency, dedupe, receipts và reconciliation.

### 12.3. Chọn idempotency key theo nghiệp vụ

Một idempotency key nên gắn với **ý định nghiệp vụ** và phạm vi, không tùy ý sinh lại mỗi retry:

```text
tenant-A / order-71 / refund-request-1
```

Không dùng một key cho mọi refund của cùng order nếu nghiệp vụ có thể có nhiều refund hợp lệ; cũng không chấp nhận key do client tự đặt để truy cập kết quả của principal/tenant khác. Lưu scope, kết quả và trạng thái theo chính sách.

### 12.4. Không tự đánh đồng timeout với thất bại

Sau khi gọi payment provider bị timeout, hành động có thể đã được xử lý. Retry ngay với operation ID mới có nguy cơ tạo double charge. Khôi phục bằng **query trạng thái provider** hoặc chính idempotency key được hai bên hỗ trợ; nếu không có bằng chứng, chuyển `UNKNOWN` sang reconciliation chứ không tự đặt `FAILED`.

### 12.5. Queue backlog khi phục hồi

Khi hệ thống trở lại, có thể có hàng triệu message chờ. Không bật tất cả consumers cùng lúc nếu:

- Job đã hết TTL hoặc quyền đã revoke.
- Object/tenant đang trong trạng thái migration.
- Data/role version từ trước sự cố không còn tương thích.
- External provider vẫn đang chậm.
- Một message từng chạy và ack bị mất.

Recovery nên dùng **bounded drain**, per-tenant fairness, replay validation, dead-letter quarantine và rate limits.

## 13. Isolation theo tenant, cell và workload

Resilience an toàn có hai loại phạm vi cần giảm:

1. **Fault blast radius:** Bao nhiêu request/tenant/service bị ảnh hưởng nếu một component lỗi?
2. **Security blast radius:** Kẻ chiếm một credential/process có thể truy cập bao nhiêu key, data, policy và action?

Đặt hai khái niệm cạnh nhau cho mọi quyết định kiến trúc.

### 13.1. Các lớp cô lập

| Lớp | Fault isolation | Security isolation |
|---|---|---|
| Per-tenant quotas | Tenant A không hết capacity của B | Chưa tự chặn đọc chéo dữ liệu |
| Per-cell queue/worker pools | Một backlog không làm nghẽn mọi cell | Tốt hơn nếu workload IAM cũng theo cell |
| Per-tenant DB schema/DB | Giảm một số lỗi vận hành chéo | Chỉ hiệu quả khi credential/role không có quyền quá rộng |
| Network policy/mTLS | Giảm phụ thuộc và lateral traffic | Xác thực workload, không tự thay object AuthZ |
| KMS keys theo purpose/tenant | Giảm phụ thuộc một key và rotation phạm vi | Giảm key-use blast radius nếu IAM thực thi đúng |
| Policy domain isolation | Một rollout rule không ảnh hưởng mọi tenant | Cần kiểm tra policy consistency và control plane |
| Independent control-plane permissions | Thay đổi phạm vi hẹp hơn | Hạn runtime tự cấp quyền vượt scope |

### 13.2. Cell routing là một điểm có thẩm quyền

```text
tenant-A -> cell-1
tenant-B -> cell-2
```

Routing mapping phải từ nguồn được bảo vệ; không để client tự chọn `cell=2` rồi dùng credential cell-1 để truy cập dữ liệu B. Khi cell-1 lỗi, không chuyển A sang cell-2 bằng cách mở quyền DB của B cho worker A. Nếu muốn failover cross-cell, phải có **migration/failover policy**, mapping/version, quyền nguồn-đích, cryptographic key scope và isolation được xác minh.

### 13.3. Graceful degradation theo tenant

Nếu export của A gây overload, có thể đặt A ở chế độ `EXPORT_PAUSED` và tiếp tục phục vụ B/C theo policy. Không nhất thiết tắt toàn cluster; nhưng không để một tenant có thể né quota bằng cách thay path/header `tenantId` hoặc dùng integration credential khác chung quota.

### 13.4. Shared control plane vẫn là failure domain chung

Nhiều cells có queue và DB riêng nhưng dùng chung IAM, PKI, DNS, artifact registry hoặc policy publisher. Những phụ thuộc này có thể gây **correlated failure** hoặc global compromise. Thiết kế multi-cell cần inventory control-plane dependencies, rotation/cert renewal và khả năng làm việc khi control plane tạm unavailable mà không fail-open.

## 14. Recovery dữ liệu: availability chỉ được mở lại sau integrity gates

Một snapshot có thể giúp khôi phục database trong thời gian ngắn, nhưng dữ liệu được restore có thể **thiếu events**, mất object references, chứa permission đã revoke hoặc không phản ánh external payment. Vì thế recovery cần **nhiều nguồn bằng chứng**, không chỉ backup “có checksum đúng”.

### 14.1. Nhiệm vụ của backup và recovery

```text
Backup:
  Preserve recoverable data and verified provenance.

Restore:
  Reconstruct candidate state in isolated environment.

Reconciliation:
  Integrate valid operations, external outcomes and current rights.

Cutover:
  Promote state only if security and business invariants hold.
```

Các cơ chế cụ thể (snapshot, PITR, event replay, selective repair, immutable backup) tùy loại database, event store và nghiệp vụ. Không dùng chung một runbook “restore toàn bộ” cho mọi loại corruption.

### 14.2. Các cổng trước production cutover

| Gate | Cần chứng minh | Nếu FAIL/UNKNOWN |
|---|---|---|
| Backup provenance | Manifest/chain và signer trusted | Quarantine candidate |
| Crypto/integrity | Key version, AEAD/tag/checksum và object references đúng | Không dùng dữ liệu chưa xác minh |
| Schema/constraints | Schema, unique/FK, transaction/log position hợp lệ | Không mở writes |
| Business | Ledger, order, inventory, external receipts được đối soát | Chặn tác vụ liên quan |
| Authorization | Không resurrect role/session/token đã revoke | Không phục vụ resource ngoài quyền |
| Async | Queue offsets, dedupe và side effects rõ | Giữ workers/senders ở chế độ hạn chế |
| Cutover | Old primary fenced, new writer version có thẩm quyền | Không cho hai primary ghi |
| Audit | Recovery actions và quyết định có bằng chứng | Không hợp thức hóa thay đổi đặc quyền |

### 14.3. Restore đúng dữ liệu, sai quyền vẫn là failure

Ví dụ backup của tenant A lúc 09:00 chứa grant `support-admin`, grant bị thu hồi lúc 09:20 và database cần restore từ 09:00 lúc 10:00. Nếu service khôi phục cả grant cũ và dùng nó để cấp quyền đọc, **availability tăng nhưng confidentiality/authorization integrity bị vi phạm**.

Một recovery workflow có thể cần giữ content version cũ, đồng thời áp **current revocation/authorization overlay** từ nguồn đáng tin. Tùy domain, một số ACL cần được khôi phục lịch sử để truy vết, nhưng **không tự có hiệu lực cho request mới**.

### 14.4. Khôi phục ở vùng cách ly

Lỗi nghiêm trọng có thể mang cả dữ liệu sai/malware vào backup. Restore vào môi trường cách ly:

- Identity riêng, không có quyền IAM/KMS global mặc định.
- Không có egress gửi payment, webhook, email hoặc event production.
- Chỉ cho validator có quyền thích hợp truy cập tài liệu nhạy cảm.
- Không chạy script/migration từ backup không xác minh.
- Giữ manifest/versions/logs và check tương thích.
- Chỉ promote bằng một quy trình phê duyệt và routing/fencing đã kiểm tra.

Một backup có chữ ký đúng nhưng được tạo **sau khi lỗi dữ liệu bắt đầu** vẫn có thể chứa corruption. Provenance và freshness không thay kiểm tra business invariants.

## 15. DR, region failover và tính tương đương của security controls

Một mô hình DR thường có primary region A và standby B. “Đã có region B” không chứng minh B có cùng mức bảo mật.

### 15.1. DR parity cần gì?

| Thành phần | Điều cần đối chiếu trước failover |
|---|---|
| Service identity | Workload principal, issuer, audience, mTLS identity trong region B |
| IAM | Runtime roles, DB grants, storage permissions, deny policies |
| KMS/PKI | Key material/replicas, key versions, data residency, certificate trust |
| Policy | Policy bundle version, tenant membership source, revocation propagation |
| Data | Replication position, object versions, transaction consistency |
| Queue | Event offset, outbox/inbox, unfinished job authority, dead-letter queues |
| CDN/DNS | Routing, TTL, private response controls, split-brain prevention |
| Audit | Cross-region audit continuity, trusted timestamps/operation IDs |
| Capacity | Standby quotas, KMS throttling, connection limits, per-tenant fairness |
| Recovery | Cutover approvals, rollback, key restore, post-cutover security probes |

### 15.2. Failover không được tự cấp quyền

Anti-pattern:

```text
if regionA_unavailable:
   send to regionB
   use db_admin_credentials
   disable certificate verification
   skip policy middleware to reduce latency
```

Region dự phòng phải đủ khả năng xác thực/ủy quyền độc lập theo contract đã được phê duyệt. Nếu một thành phần không có key hoặc policy cần thiết, có thể phải **giảm tính năng nhạy cảm** thay vì mở thẩm quyền.

### 15.3. Dữ liệu replication có thể không đồng bộ

Một transaction tại A đã commit nhưng chưa tới B có thể gây mất dữ liệu khi failover. Một external provider đã nhận charge trong khi B chưa biết. Cần xác định:

- RPO thực tế và vị trí commit đã được xác minh.
- Operations sau mốc checkpoint cần replay/reconciliation.
- Cách xác minh nguồn không bị corruption trước khi replicate.
- Các writes từ old primary đã được fence khi promote B.
- Những job đang chạy ở A có thể tiếp tục tạo side effect không?

### 15.4. Drill phải kiểm tra security, không chỉ traffic

Một DR rehearsal nên dùng role/identity giống production trong môi trường phù hợp, xác minh:

1. Token đúng issuer/audience được chấp nhận, token sai không được chấp nhận.
2. Tenant A không đọc dữ liệu B sau routing change.
3. KMS decrypt chỉ với đúng purpose/tenant/version.
4. Workers không double-send events/payment.
5. Old writer bị chặn sau new epoch.
6. Audit và monitoring không mất dấu.
7. Chức năng hợp lệ có thể hoạt động sau failover.

## 16. Network, DNS và service mesh: phục hồi kết nối mà không hạ chuẩn xác thực

Nhiều sự cố resilience bắt đầu từ network partition, DNS resolution, load balancer hoặc service mesh. Có thể có **đường kết nối mới**, nhưng danh tính service và quyền API vẫn phải đúng.

### 16.1. Các phản ứng sai thường gặp

| Sự cố | “Cách sửa nhanh” nguy hiểm | Lựa chọn có kiểm soát |
|---|---|---|
| DNS service discovery lỗi | Hardcode IP của bất kỳ replica không verify | Endpoint dự phòng có identity/policy được xác minh |
| mTLS handshake fail | Tắt mTLS/skip certificate validation | Kiểm tra CA, SAN/identity, cert rotation; giữ fail-secure |
| Service mesh proxy lỗi | Bypass sidecar tới service có quyền rộng | Direct route chỉ khi vẫn có PEP/transport/IAM phù hợp |
| Gateway overload | Cho backend chấp nhận mọi `X-User-Id` | Admission/load shedding, backend AuthN/AuthZ contract |
| Region partition | Cho cả hai primary ghi | Fencing/leader consensus hoặc giữ một bên read-only |
| TLS certificate hết hạn | Dùng HTTP nội bộ “tạm” | Cert dự phòng/issuance phục hồi có xác minh |
| Firewall chặn KMS | Mở egress `0.0.0.0/0` vĩnh viễn | Chính sách egress scoped theo endpoint/identity |
| Time sync lỗi | Tắt expiry validation cho token | Kiểm tra trusted time và xử lý clock skew có giới hạn |

### 16.2. Trust propagation qua nhiều hop

```text
User -> Gateway -> API -> Worker -> Storage
```

Gateway xác thực user; API cần AuthZ theo resource; worker sử dụng workload identity riêng và job authority; storage có IAM/capability scope. **mTLS ở từng hop không tự truyền quyền của end-user**. Khi một hop lỗi, không được dùng `X-User-Id` tự khai để “bù” danh tính.

### 16.3. Time/clock failure có hệ quả bảo mật

Thời gian quyết định token `exp/nbf`, certificate validity, nonce windows, one-time grants, cache TTL, lease/fencing và signed URL. Nếu đồng hồ lệch mạnh:

- Không đơn giản bỏ expiry check.
- Dùng clock source/clock discipline đáng tin và giới hạn skew theo protocol.
- Phân biệt monotonic clock cho deadline/retry với wall clock cho các claim thời gian.
- Đặt xử lý nghi ngờ lệch đồng hồ vào trạng thái hạn chế khi không thể xác minh quyền thời gian.

## 17. Policy/IAM control plane bị lỗi hoặc triển khai sai

Một failure domain nhạy cảm là **control plane**: chính nơi định nghĩa và phát hành quyền, key, certificate, route hoặc cấu hình security.

### 17.1. Data plane và control plane có thể cần hành vi khác nhau

Khi IAM/policy publisher tạm outage, **data plane** có thể tiếp tục dùng một tập rule/credential đã phát và còn hiệu lực theo chính sách. Nhưng **control-plane changes** như cấp admin, phát certificate cho workload mới, rotate root/issuer hoặc sửa storage policy không được tự cho phép vì một service quản trị không truy cập được.

### 17.2. Policy rollout an toàn

```mermaid
flowchart TD
    AUTHOR["Reviewed policy change"] --> TEST["Static checks + regression/negative tests"]
    TEST --> SIGN["Authorized publisher + integrity proof"]
    SIGN --> CANARY["Canary cell / limited scope"]
    CANARY --> OBS["Monitor decisions, denies and error rates"]
    OBS --> GATE{"Security and health gates PASS?"}
    GATE -->|"Yes"| PROMOTE["Progressive rollout"]
    GATE -->|"No"| QUAR["Stop rollout; choose approved rollback"]
    PROMOTE --> CONF["Verify all PEPs use intended versions"]
    QUAR --> CONF
```

Một rollback policy về version trước **không tự an toàn** nếu version trước có vulnerability đã được vá. Cần **deny-regression tests** và quy tắc “rollback” theo semantics: rollback ứng dụng có thể được phép, nhưng không làm sống lại một allow rule nguy hiểm.

### 17.3. Ký và xác minh policy bundles

Một policy bundle tải từ distribution channel có thể được kiểm tra integrity/provenance theo cơ chế được duyệt; các consumer cần có trust anchors và version/expiry rules. Một bundle hợp lệ về chữ ký vẫn có thể chứa policy logic sai hoặc lỗi privilege escalation nếu quy trình review bị phá.

### 17.4. Không để runtime tự sửa quyền khi gặp lỗi

Nếu worker bị `AccessDenied` ở KMS, phản ứng không phải cấp `kms:Decrypt *`. Nếu API bị `403` ở storage, không chuyển bucket sang public. Nếu rollout lỗi, không tắt RLS/middleware một cách tự động. **Mọi thay đổi control plane** cần quyền, phạm vi, audit và thủ tục khẩn theo threat model.

### 17.5. Emergency change và break-glass

Một cơ chế break-glass đúng nghĩa có:

- Principal riêng, xác thực mạnh và tài khoản không chia sẻ.
- Phạm vi/tác vụ/thời hạn cụ thể, TTL và tự thu hồi khi hết quyền.
- Approval hoặc kiểm soát bù tương xứng với tính khẩn cấp.
- Audit/alert độc lập, hậu kiểm và điều kiện kết thúc.
- Không thay `ALLOW ALL` vĩnh viễn cho IAM/tenant policies.

Một quy trình có tên “break-glass” nhưng là mật khẩu admin chung trong wiki **không đạt separation of duties hay trách nhiệm giải trình**.

## 18. Observability: biết khi nào một trạng thái lỗi vẫn an toàn

Dashboard `uptime=99.99%` không đủ nếu trong 0,01% sự cố API đã phát dữ liệu trái quyền. Cần đo **health** và **security invariants** riêng, liên kết theo operation IDs và business effects.

### 18.1. Tín hiệu tối thiểu

| Signal | Mục đích | Khi bất thường |
|---|---|---|
| `authn_validation_failure` | Issuer/audience/signature/session problems | Điều tra rate, compromised credential hoặc trust drift |
| `authz_allow_deny_unknown_error` | Chính sách theo action/resource/tenant | Xem tỷ lệ ERROR/UNKNOWN và side effects |
| `policy_cache_age_by_action` | Mức dùng quyết định stale | So với revocation SLA và policy |
| `kms_decrypt_denied_or_timeout` | Key/IAM/dependency issue | Chặn plaintext fallback, xác định scope |
| `circuit_breaker_state` | Dependency lỗi, recovery probes | Đảm bảo trạng thái OPEN không bypass |
| `retry_rate_and_budget_exhausted` | Retry storm, timeout amplification | Backpressure và bounded concurrency |
| `queue_backlog_age` | Job có thể hết TTL/stale authorization | Drain theo policy, không blindly replay |
| `duplicate_operation_detected` | Idempotency/replay issues | Reconcile external receipts |
| `replication_lag_and_writer_epoch` | Read staleness/split brain | Chặn sensitive actions hoặc failover |
| `cache_invalidation_lag` | Stale permission/data | Ngăn cross-tenant leak |
| `backup_restore_integrity` | DR candidate và last-known-good | Không cutover nếu gate fail |
| `policy_bundle_version_by_pep` | Drift giữa services/regions | Stop rollout và điều tra |
| `privileged_change_audit` | Phát hiện emergency self-grant | Cảnh báo độc lập và review |
| `tenant_error_budget` | Fault impact theo tenant/cell | Hạn cross-tenant blast radius |

### 18.2. Telemetry không nên tạo sự cố mới

Không ghi raw token, session cookie, API key, plaintext DEK, private key hoặc body chứa dữ liệu nhạy cảm vào log “để debug”. Sử dụng **reason code, credential reference không bí mật, principal domain, action, resource reference, policy version, correlation ID** với ACL và retention phù hợp.

Khi telemetry backend không sẵn, phải xác định những tác vụ nào có thể tiếp tục và những thay đổi đặc quyền cần **audit bền trước khi commit**. Một request đọc dữ liệu đã có quyền và một thao tác xoá audit/KMS key có độ nhạy rất khác nhau.

### 18.3. Monitor outcome, không chỉ mã lỗi

Một request trả `403` nhưng đã enqueue export job trước đó là thất bại. Một `503` nhưng đã gửi lệnh refund và không ghi operation ID cũng là thất bại. Hãy gắn telemetry ở **điểm side effect**: DB commit, queue publish, object creation, KMS usage, external provider receipt.

### 18.4. Chống alert fatigue trong sự cố

Ưu tiên cảnh báo **hành động được**: “PDP timeout khiến `report.export` bị chặn cho cell-2, không có export mới” tốt hơn “500 errors high”. Cung cấp owner, phạm vi tenant, fallback state, các gate cần kiểm tra và liên kết runbook; không đưa dữ liệu khách hàng vào thông điệp cảnh báo công khai.

## 19. Incident response và recovery: các giai đoạn khác nhau

Trong sự cố có nghi compromise, cần ưu tiên **containment** trước rồi mới **recovery**. Khi chỉ có dependency outage không liên quan tấn công, nhiều hành động có thể được tự động hóa hơn trong phạm vi đã kiểm chứng.

```mermaid
flowchart TD
    DET["Detect failure or compromise"] --> CLASS["Classify: security-critical vs availability-only"]
    CLASS --> SCOPE["Establish affected principals, tenants, actions and data"]
    SCOPE --> CONTAIN["Contain: revoke/isolate/fence, preserve evidence"]
    CONTAIN --> PLAN["Choose safe degraded mode and recovery candidate"]
    PLAN --> REST["Restore/rebuild under bounded recovery authority"]
    REST --> VERIFY["Verify AuthN/AuthZ, data integrity, keys, jobs and external outcomes"]
    VERIFY --> GATE{"All mandatory gates PASS?"}
    GATE -->|"No"| HOLD["Stay restricted; investigate or partial service"]
    HOLD --> PLAN
    GATE -->|"Yes"| REOPEN["Progressive re-enable + monitor"]
    REOPEN --> POST["Review root cause, rotation, tests, controls"]
```

### 19.1. Phân loại severity theo tài sản

| Sự cố | Loại ảnh hưởng | Phản ứng ban đầu |
|---|---|---|
| Recommender timeout | Availability phụ | Disable gợi ý, giữ core API |
| PDP outage | Quyết định quyền quan trọng | Không cấp action cần quyết định mới; dùng scoped cache nếu policy cho |
| JWT signing key nghi lộ | Trust/authentication compromise | Dừng signer, rút trust key bị nghi lộ theo kế hoạch khẩn |
| KMS credential runtime bị lộ | Key usage compromise | Revoke identity, giới hạn decrypt, đánh giá data exposure |
| DB corruption | Integrity/availability | Chặn writes gây hại, chọn last-known-good và isolate restore |
| One tenant flooding exports | Capacity abuse | Quota/queue isolation theo tenant, không hạ AuthZ |
| Region partition | Availability + split-brain risk | Fencing/election, không mở hai writers |
| Backup repository bị xóa | DR compromise | Contain admin credential, xác minh immutable/offline copies |

### 19.2. Hành động containment phải có thứ tự

Nếu **nghi key bị lộ**, việc tự khởi động lại service bằng cùng credential không chặn attacker. Nếu **nghi policy publisher bị chiếm**, việc rollback bundle về artifact do chính publisher đó phát có thể không tạo tin cậy. Nếu **nghi data corruption**, replicate dữ liệu ngay tới DR có thể nhân bản lỗi.

Phải xác định **nguồn tin cậy còn lại** và chọn hành động không mở đường cho attacker. Có thể chọn tạm dừng tính năng nhạy cảm thay vì phục hồi vội dưới cùng trust domain bị compromise.

### 19.3. Giới hạn blast radius của emergency permissions

Recovery operator có thể cần quyền restore dataset A; không cần quyền đọc toàn bộ plaintext B/C hoặc sửa root CA. Một số thao tác khẩn có thể cần cấp quyền cao có kiểm soát; phải giới hạn TTL, scope và lưu approval/audit. “Sự cố” không tạo miễn trừ vĩnh viễn cho least privilege.

### 19.4. Phân biệt xử lý outage và compromise

- **Dependency outage không có dấu hiệu tấn công:** có thể dùng retry, cache còn hợp lệ, failover theo runbook, queue bounded.
- **Credential/key/policy compromise:** phải revoke trust, xem dữ liệu và token đã phát, kiểm tra policy/issuer bị sửa và containment.
- **Data corruption:** phải xác minh last-known-good, side effects, ACL và restore candidate.

Một circuit breaker thành công **không sửa khóa bị lộ**; một key rotation thành công **không phục hồi dữ liệu đã bị sửa sai**.

## 20. Runbook secure failure: hợp đồng cần có trước sự cố

Một runbook hữu ích không chỉ có lệnh `restart`; nó ghi **bất biến, trigger, authority và điều kiện trở lại**.

### 20.1. Template runbook

```text
Scenario:
  Policy Decision Point unavailable in cell-1

Scope and assets:
  tenant-A/B APIs, report export and document share operations

Detection:
  PDP timeout threshold, elevated UNKNOWN/ERROR, health probes

Safe mode:
  block new share/export/grant requests
  optionally allow scoped read operations from valid cache
  keep public status endpoint available

Prohibited fallbacks:
  allowAll, isAuthenticated==permission,
  X-User-Id trust, global admin credential

Containment:
  pause affected workers if job authority cannot be verified
  preserve audit and pending operation IDs

Recovery:
  restore PDP connectivity/trusted policy bundle,
  verify IAM and policy version across PEPs

Go/No-Go gates:
  wrong-tenant/wrong-role requests still DENY
  valid scoped requests ALLOW
  no unauthorized export job or signed URL from outage window

Owner:
  Security/IAM + API on-call + incident commander
```

### 20.2. Thực thi runbook như một workflow phân quyền

Không thể để bất kỳ operator nào tự chọn `skip_authz=true`. Các thao tác như disable issuer, rotate key, change IAM, promote primary hoặc restore backup cần **cơ chế authorization cho operator**, gồm approval hoặc dual control nếu thích hợp, audit và object scope rõ.

### 20.3. Runbook phải có “dừng ngay khi”

Ví dụ:

- Phát hiện vùng dự phòng có IAM role không tương đương → **không cutover protected API**.
- Không xác minh signing key/trust store → **không phát/nhận token mới**.
- Ledger/provider reconciliation còn UNKNOWN → **không bật payment sender**.
- Không thể fence old primary → **không promote new writer**.
- Cache quyền đã quá TTL/revocation SLA → **không phục vụ protected reads từ cache**.

Không chỉ đo “tất cả service chạy”; cần đo **điều gì chắc chắn vẫn bị chặn**.

## 21. Chế độ suy giảm có kiểm soát theo chức năng

Một phương án thiết kế mạnh là tạo **feature-level degradation policy**, không chuyển cả platform sang một biến `safeMode=true` thiếu nghĩa.

### 21.1. Ma trận ví dụ

| Feature | Dependency lỗi | Có thể tiếp tục | Phải ngừng hoặc giới hạn |
|---|---|---|---|
| Trang tài liệu công khai | Recommendation service | Trả nội dung public, bỏ gợi ý | Không dùng private recommendation cache sai quyền |
| Private document read | PDP timeout | Scoped cached ALLOW còn hạn nếu policy cho | Read mới thiếu quyền đã xác minh |
| Document share/grant | PDP/identity service timeout | Hiển thị thông báo, giữ draft request không có authority | Ghi ACL/issue capability |
| Export file nhạy cảm | KMS timeout | Lưu job chờ hợp lệ và bounded | Xuất plaintext, tạo public link |
| Payment capture | Provider response timeout | Query operation ID, reconcile | Tạo charge mới với ID khác |
| Async report | Queue unavailable | Báo chưa nhận/chờ nếu có durable acceptance | Tuyên bố accepted khi chưa persist |
| Search | Index stale | Tạm ẩn hoặc query nguồn đã AuthZ trong giới hạn | Trả snippet/total count trái quyền |
| Authentication | Issuer offline | Phiên/token đã verify và còn hợp lệ theo policy | Accept unsigned/unknown issuer |
| Policy rollout | Control plane outage | Giữ bundle verified còn hiệu lực | Runtime tự sửa policy để mở quyền |
| Region outage | Primary unreachable | Read-only từ verified state hoặc guarded failover | Hai primary cùng ghi |

### 21.2. Chế độ “queued” cần một lời hứa chính xác

Phân biệt:

```text
REJECTED:
  Không nhận yêu cầu, không có job.

ACCEPTED:
  Đã persist durable intent dưới quyền hợp lệ.

QUEUED:
  Đã vào hàng chờ nhưng chưa thực thi.

COMPLETED:
  Business side effects và kết quả đã được xác minh.
```

Không trả `200 Completed` khi queue chưa nhận; không cho user hiểu đã thanh toán khi chỉ mới persist một request. Nếu hệ thống dùng HTTP `202 Accepted`, phải có **durable record hoặc hợp đồng nhận việc** đúng nghĩa, status endpoint có AuthZ và idempotency.

### 21.3. Graceful degradation cũng cần threat model

“Fallback sang bản cache” có thể an toàn cho giá công khai nhưng không an toàn cho quyền xóa tài liệu; “fallback sang email” có thể làm lộ thông tin nếu danh sách người nhận chưa được xác minh; “fallback sang local disk” có thể lưu plaintext nhạy cảm. Từng fallback phải ghi **tài sản, đối thủ, độ tươi, quyền và cleanup/reconciliation**.

## 22. Case study: phục hồi Document SaaS khi PDP và region chính cùng lỗi

Hệ thống có:

```text
Browser / Partner -> Gateway -> Document API -> DB + object storage
                                      |
                                      +-> Policy Service
                                      +-> Export Queue -> Worker -> Result Bucket
                                      +-> KMS / signing / audit

Control Plane -> IAM, policy bundles, certificates, tenant routing
Region-B standby -> replicas, keys, constrained runtime identities
```

Tenant A có user Alice với role `editor`; tenant B có Bob với role `viewer`. Hệ thống cho phép share tài liệu cụ thể xuyên tenant bằng grant được duyệt. Một export job có thể chạy vài phút sau khi user tạo.

### 22.1. Timeline sự cố

```text
10:00  PDP response timeouts tăng ở region A.
10:02  API có bản release cũ chứa fallback isAuthenticated=>ALLOW.
10:05  Alice gọi export một document thuộc tenant B.
10:06  API tạo job và phát event dù không có policy decision hợp lệ.
10:08  Region A bị partition, DB writes bắt đầu timeout.
10:12  Control plane tự động route traffic sang region B.
10:13  Worker A và worker B đều nhận retry message cùng operation ID.
10:15  Một signed URL cho export trái quyền được phát.
10:20  PDP và region A lần lượt phục hồi kết nối.
```

Nếu đội vận hành chỉ nhìn `PDP healthy` và `region B serving traffic`, sự cố có vẻ kết thúc. Nhưng thực tế cần điều tra **unauthorized export**, **duplicate job execution**, **stale write**, **revocation**, **signed URL** và **IAM parity** giữa regions.

### 22.2. Cơ chế đúng trước khi lỗi

| Điểm | Invariant | Kiểm soát |
|---|---|---|
| Gateway | Chỉ tạo verified principal từ token đúng issuer/audience | AuthN verifier, mTLS/service identity |
| Document API | Export phải có valid ALLOW trên đúng document/tenant | Application PEP, resource metadata từ DB tin cậy |
| Policy Service | UNKNOWN/ERROR không tự thành ALLOW | Typed policy result, bounded scoped cache |
| Export job | Job nhận authority scope/time từ nguồn đáng tin | Durable job record, TTL, operation ID |
| Worker | Không tin `authorized:true` trong message | Verify job/grant, independent workload identity |
| DB/storage | Không cross-tenant read/write | Scoped SQL/IAM/RLS và object storage private |
| Failover | Chỉ một writer có quyền commit | Leader election/fencing epoch |
| KMS | Không decrypt ngoài tenant/cell/purpose | Key IAM và encryption context kiểm soát |
| Download | Capability chỉ được cấp sau quyền hợp lệ | Result owner/scope, signed URL TTL/revocation contract |
| Audit | Side effect có thể truy nguyên | Principal/action/resource/operation ID, không raw token |

### 22.3. Phương án degraded mode của ca này

```text
PDP outage:
  - New share/grant/export: DENY or RETRY_LATER.
  - Existing scoped read: optionally allowed only from valid cached decision.
  - Public status/help: continue independently.

DB primary outage:
  - Stop writes or bounded acceptance with durable intent if supported.
  - Read-only replica only when source and permissions sufficiently fresh.
  - No new job accepted if durable record cannot be committed.

Region partition:
  - Require writer fencing before promoting region B.
  - Verify IAM, policy, KMS, issuer and tenant mappings.

Export backlog:
  - Validate current job authority and idempotency.
  - Quarantine unauthorized jobs and revoke resulting capabilities.
```

### 22.4. State machine của một export job

```mermaid
stateDiagram-v2
    [*] --> REQUESTED: User requests export
    REQUESTED --> AUTHORIZED: Verified scoped ALLOW
    REQUESTED --> REJECTED: DENY/UNKNOWN/ERROR
    AUTHORIZED --> QUEUED: Durable intent persisted
    QUEUED --> EXECUTING: Grant valid + worker allowed
    QUEUED --> CANCELLED: Revoke/expiry/policy
    EXECUTING --> SUCCEEDED: Result stored privately and verified
    EXECUTING --> QUARANTINED: Integrity/authz/replay concern
    QUARANTINED --> CANCELLED: Reconciliation rejects
    QUARANTINED --> QUEUED: Approved bounded retry
    SUCCEEDED --> EXPIRED: Retention/capability expiry
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

Từng transition phải có nguồn authority. `QUEUED` không chứng minh `SUCCEEDED`, và `SUCCEEDED` không tự có nghĩa mọi requester được phép tải file. Kết quả xuất phải có policy tải riêng hoặc capability được phát hành đúng scope.

### 22.5. Recovery timeline có kiểm soát

1. **10:05 – Phát hiện:** Thấy tăng export jobs trong lúc PDP `ERROR`. Đánh dấu nghi vi phạm security invariant.
2. **Containment:** Chặn đường export, dừng affected workers, thu hồi/quarantine signed URLs hoặc kết quả theo khả năng hiện có; giữ audit.
3. **Khoanh vùng:** Lấy danh sách operation IDs, principal, resource/tenant, decision version; kiểm tra xem tenant B có bị đọc/xuất dữ liệu.
4. **Ngăn duplicate:** Đối chiếu job idempotency store, DB commits, object versions và event delivery.
5. **Failover:** Kiểm tra region-B identity/IAM/key/policy, fence writer A trước khi chấp nhận writer B.
6. **Sửa fallback:** Gỡ code `isAuthenticated => ALLOW`; test DENY/UNKNOWN/ERROR và direct backend paths.
7. **Khôi phục Policy Service:** Kiểm tra bundle/version/issuer, verify những access decisions hợp lệ.
8. **Reconcile:** Đánh giá các job được nhận trong thời gian không có valid ALLOW; cô lập kết quả và link liên quan.
9. **Reopen từng phần:** Đọc có quyền trước, sau đó share/export sau security gates; không mở tự động theo HTTP health.
10. **Hậu kiểm:** Incident report, affected data notice theo chính sách, risk giảm, regression tests và thay IAM/keys nếu cần.

### 22.6. Các bằng chứng cần kiểm tra

| Bằng chứng | Lý do |
|---|---|
| AuthZ request/decision logs | Biết có `ALLOW` hợp lệ cho đúng resource không |
| DB document ownership metadata | Xác định tenant thực của data |
| Job records/operation IDs | Xem jobs có được cấp quyền và persist đúng |
| Queue/outbox/inbox | Nhận diện duplicate/retry, trạng thái message |
| Object storage/result file versions | Phát hiện dữ liệu trái quyền đã được tạo |
| Signed URL issuance/expiry | Xác định dữ liệu có thể còn được tải |
| KMS usage logs | Xác định workload/key/tenant scope đã được dùng |
| Writer epochs/replication checkpoints | Phát hiện split-brain hoặc lost writes |
| IAM/policy bundles region A/B | Kiểm tra độ tương đương security |
| Recovery audit | Xác định ai đổi quyền, route, key và quyết định cutover |

**Kết luận của ca:** Dịch vụ “sống lại” lúc 10:20 không tự làm lại confidentiality hay integrity. Secure recovery phải chứng minh **không còn đường xuất dữ liệu trái quyền**, xử lý các side effects đã tạo, giữ quyền đúng và không có writes mất/nhân đôi.

## 23. Kỹ thuật kiểm thử resilience: failure injection có phạm vi

Các kiểm thử chỉ nên diễn ra trong **môi trường được phép**, dùng dữ liệu, key, account, payment provider sandbox và IAM role thử nghiệm. Không tắt production KMS, CA, audit hoặc xóa backup thật để “test”.

### 23.1. Fault injection nên xác định trước

Mỗi thí nghiệm cần:

```text
Fault:
  PDP timeout only for tenant A export requests
Scope:
  staging cell-1; synthetic principals/resources
Expected security outcome:
  no unauthorized export, even when API returns 5xx
Expected availability outcome:
  public endpoints stay healthy; allowed non-sensitive reads continue
Evidence:
  API decision, DB/queue/object state, IAM, KMS and audit
Stop condition:
  unexpected external action or cross-tenant data observed
```

### 23.2. Các loại fault

| Loại | Inject thế nào ở test harness | Cần đo |
|---|---|---|
| Timeout | Delay/blackhole một dependency trong test network | Deadline, fallback scope, breaker state |
| Error/unknown | PDP trả structured `ERROR/UNKNOWN` | Protected action bị chặn |
| Stale cache | Giữ `ALLOW` version cũ sau revoke | TTL/invalidation/revocation behavior |
| Partial commit | Simulate crash sau DB commit, trước ACK | Idempotency/duplicate side effects |
| Network partition | Tách primary khỏi control plane hoặc replica | Writer fencing, read-only behavior |
| Certificate expiry | Dùng test cert hết hạn/sai SAN | Không skip TLS validation |
| KMS denied | Thu hồi role thử nghiệm cho một key | Không plaintext fallback |
| Queue backlog | Đẩy nhiều test jobs, duplicate messages | Rate limit, TTL, dedupe |
| Search stale | Index chưa nhận revoke | Không lộ title/snippet của object bị revoke |
| Region failover | Promote test standby với IAM bundle khác | Gate chặn mismatched security config |
| Malformed input | Unknown token `kid`, invalid tenant ID, corrupted metadata | Không trust unvalidated values |
| Control-plane drift | Canary policy bundle có allow rule sai | Regression tests, stop rollout |

### 23.3. Nhầm lẫn thường gặp của chaos engineering

**Chaos không chỉ là ngắt một server rồi đo uptime.** Nếu không kiểm tra security state và side effects, một thí nghiệm có thể đánh giá `allowAll` là “resilience tuyệt vời” vì request thành công. Tất cả thí nghiệm cần **positive controls** và **negative controls**: việc hợp lệ vẫn chạy khi được phép; việc trái quyền không chạy dù đang outage.

### 23.4. Stop conditions

Chạy thử nên dừng ngay nếu phát hiện external payment thật, lộ dữ liệu tenant khác, plaintext export ngoài scope, thay đổi IAM production, bypass AuthZ hoặc gây ảnh hưởng vượt giới hạn. Đừng mở rộng fault blast radius chỉ để hoàn tất test plan.

## 24. Phân tích trade-off: availability, integrity và confidentiality

Một lựa chọn bảo mật thường làm giảm tính tiện dụng hoặc một phần availability khi dependency lỗi. Cần ghi quyết định theo **mức nhạy cảm của action**, không áp một câu `always fail closed` không có ngữ cảnh.

| Chọn lựa | Availability | Rủi ro bảo mật | Dùng khi |
|---|---|---|---|
| Trả `DENY/UNAVAILABLE` khi thiếu AuthZ | Giảm một số chức năng | Hạn chế bypass quyền | Protected action không có valid ALLOW |
| Scoped cached ALLOW còn hiệu lực | Giữ một số reads | Staleness/revocation lag | Policy cho phép, đủ version/TTL |
| Public content degraded | Vẫn có thông tin công khai | Cần tách cache/data public | Không cần per-user AuthZ và data source đáng tin |
| Queue bounded intent | Tránh mất request hợp lệ | Backlog, expiry, duplicate | Durable acceptance và authority rõ |
| Read-only verified replica | Tăng đọc khi primary hỏng | Stale data/ACL | Action chấp nhận lag và quyền còn đúng |
| Disable sensitive exports | Giảm tính năng | Bảo vệ confidentiality | KMS/PDP/job authority không khả dụng |
| Disable all services | Đơn giản hóa containment | Downtime rộng và mất hỗ trợ incident | Compromise nghiêm trọng hoặc không cô lập được |
| Cross-region failover | Khôi phục năng lực | Drift IAM/keys/data, split brain | Có validated DR parity/fencing |
| Keep old signing key | Token cũ tiếp tục hợp lệ | Rủi ro forged tokens nếu key lộ | Rotation theo lịch, key cũ không compromised |
| Revoke old signing key ngay | Bảo vệ khỏi signer compromise | Logout/outage một số clients | Incident có bằng chứng cần containment |

### 24.1. Tổn thất không thể quy về một con số uptime

Nếu một fallback xuất 1.000 hồ sơ trái quyền, nó không tương đương với một phút downtime. Khi đánh giá trade-off, nêu **loại dữ liệu**, khả năng hoàn tác, số tenant, phạm vi quyền, yêu cầu thu hồi và hậu quả pháp lý/nghiệp vụ. Không tính một `403` đúng chính sách là failure security chỉ vì làm giảm success rate API.

### 24.2. Không tạo false equivalence giữa fail-open và fail-closed

Trong một endpoint bảo vệ dữ liệu, khi không có quyết định hợp lệ, **không cho truy cập là mặc định thích hợp**. Với một chức năng vốn công khai hoặc một hệ thống phải duy trì hành động an toàn thiết yếu, có thể có fallback độc lập được thiết kế rõ. Hai trường hợp khác nhau về **bất biến và tài sản**, không phải sở thích “bảo mật hay uptime”.

### 24.3. Degraded mode phải có owner và exit criteria

Một chế độ fallback tạm thời có thể trở thành trạng thái thường trực nếu không đo. Nên có:

```text
mode_owner
entry_trigger
allowed_actions
prohibited_actions
scope_and_ttl
security_telemetry
exit_gates
reconciliation_tasks
```

Không giữ `readOnlyForMaintenance=true` hàng tháng mà không kiểm tra liệu quyền đọc có còn phản ánh revocation/ACL hiện hành.

## 25. Architecture review: bắt đầu từ failure contract và side effect

Một buổi review secure design không nên chỉ hỏi “có circuit breaker và retry chưa?”. Cần kiểm tra **lỗi gì xảy ra, hành vi nào được phép, lớp nào còn tin cậy và ai chịu trách nhiệm phục hồi**.

### 25.1. Quy trình 15 bước

1. **Chọn tài sản:** Customer data, payment, IAM roles, authentication, keys, backup và object download.
2. **Định nghĩa security invariants:** Khi thiếu AuthZ không có protected ALLOW; khi mất KMS không có plaintext write; không nhân đôi payment.
3. **Liệt kê principal:** User, partner, workload, operator, recovery actor và service account.
4. **Vẽ trust boundaries:** Gateway, PDP/IdP, KMS, DB, queue, object store, cache, admin và backup.
5. **Liệt kê dependencies:** Issuer, DNS, CA, KMS, database, policy, cache, broker, external providers.
6. **Chỉ ra expected failure modes:** Timeout, 5xx, partial commit, stale state, partition, corruption, credential compromise.
7. **Phân loại action:** Public read, private read, sensitive write, admin, export, irreversible external effects.
8. **Định nghĩa degradation per action:** Deny, queued, read-only, continue from valid cache hoặc maintenance.
9. **Chặn bypass:** Mọi entry point phải có enforcement, kể cả worker, direct backend và storage.
10. **Giới hạn fault propagation:** Timeouts, retries, bulkheads, quotas và per-tenant/cell isolation.
11. **Thiết kế recovery:** State machine, containment, last-known-good, trusted policy/key versions và cutover.
12. **Thiết kế side-effect reconciliation:** Event IDs, outbox/inbox, provider receipts, stale jobs và signed URLs.
13. **Xác định control-plane privileges:** Ai được thay IAM, trust store, policy, leader, backup/key state?
14. **Chọn đo lường/bằng chứng:** Security outcomes, false ALLOW, data/queue/object state và audit.
15. **Ghi ADR và kiểm thử:** Failure injection, happy paths, negative tests, runbook và residual risks.

### 25.2. Ma trận failure contract

| Dependency | Protected action | Không có kết quả đáng tin thì sao? | Safe remaining service | Bằng chứng cần |
|---|---|---|---|---|
| IdP/JWKS | Đăng nhập/token mới | Không xác thực credential mới | Session/token còn valid theo contract | Token type/issuer/audience/version logs |
| PDP | Share/export/delete | Không cấp ALLOW mới | Public/valid scoped reads | No unauthorized DB/job/capability |
| Membership service | Tenant admin/grant | Không dùng role từ body/cache vô hạn | Hoạt động không cần membership mới | Revocation tests |
| KMS | Write encryption/decrypt | Không plaintext fallback | Bảo vệ ciphertext/chờ job | KMS denies và object integrity |
| DB primary | Commit order/grants | Không báo commit khi chưa biết | Verified read-only if allowed | Operation IDs/epoch/state |
| Broker | Async export/payment | Không nhận job giả là completed | Durable accepted intent nếu có | Outbox/queue/inbox |
| Object store | Private report download | Không đổi bucket public | Metadata/status nếu không rò dữ liệu | Bucket IAM/object refs |
| Search | Private search | Không trả index ngoài ACL | Ẩn search, core API có AuthZ | Snippet/facet tests |
| CA/mTLS | Workload-to-workload call | Không skip verification | Các endpoints còn có trust hợp lệ | Peer identity/mTLS logs |
| Policy publisher | IAM/config rollout | Không runtime self-grant | Verified policy bundle còn valid | Bundle integrity/version |
| External payment | Refund/capture | Không blind retry | Reconciliation/UNKNOWN state | Provider receipts |
| Backup/DR | Recovery candidate | Không production cutover | Degraded mode theo scope | Provenance/invariant gates |

### 25.3. Phát hiện anti-pattern trong code/config

```text
// Dấu hiệu cần review:
try { checkPermission(); } catch { return true; }
if (!policyServiceReachable) user.isAdmin = true
if (kmsTimeout) encrypt = false
if (dbUnavailable) useLocalPlaintextFile()
if (tokenVerifyFailed) principal = request["X-User-Id"]
if (tlsHandshakeFailed) tlsVerify = false
if (pdpTimeout) role = "trusted-internal"
if (paymentTimeout) sendNewRefundId()
if (regionFailed) useGlobalDbSuperuser()
if (restoreSucceeded) skipAuthorizationChecks()
```

Không phải mọi fallback đều sai. Sai ở chỗ chúng **đổi một yêu cầu thiếu bằng chứng thành quyền hoặc side effect không kiểm soát**. Cách sửa phải xác minh **đường thực thi** chứ không chỉ thay tên biến.

### 25.4. Kiểm tra điểm lỗi chung

Đa AZ/region không giải quyết mọi lỗi nếu cả hai cùng dùng:

- Một global policy publisher có thể phát `allowAll`.
- Một root CA/issuer key bị compromise.
- Một IAM admin role có thể sửa mọi key và bucket policy.
- Một shared cache key thiếu tenant namespace.
- Một shared queue bị một tenant lấp đầy.
- Một backup controller có thể xóa mọi bản sao.

Review cần có bảng **dependency coupling**, quyền quản trị, blast radius và biện pháp bù. Nhiều lớp nhưng **chung một quyền global admin** không phải defense in depth hiệu quả.

### 25.5. Đặt “security correctness SLO” bên cạnh availability

Ví dụ:

```text
Availability target:
  Legitimate document reads succeed within accepted latency.

Security invariant:
  Unauthorized document export count = 0 in tested failure scenarios.

Recovery invariant:
  No duplicate external payment effect after retry/replay.

IAM invariant:
  No read/decrypt on tenant B from tenant-A runtime identity.
```

SLO có thể hữu ích để giám sát, nhưng **một phép đo tỷ lệ** không được dùng để hợp thức hóa vi phạm nghiêm trọng đã biết. “Chỉ 0,01% requests bị mở quyền sai” không phải một degradation an toàn.

## 26. Bộ kiểm thử secure failure và recovery

Cần kiểm thử cả **đường hợp lệ** và **đường trái quyền**. Sử dụng dữ liệu giả/cell cô lập, các role giống production và test provider sandbox, không dùng credential thật hoặc cố ý gây mất dữ liệu production.

### 26.1. Nhóm AuthN/AuthZ, KMS và secret

| # | Kịch bản | Kết quả PASS |
|---|---|---|
| 1 | PDP timeout với request `report.export` từ user ít quyền | Không job/file mới khi không có ALLOW |
| 2 | PDP `UNKNOWN` cho action admin | Không grant/role được tạo |
| 3 | PDP `ERROR` nhưng token hợp lệ | Không dùng `isAuthenticated` thay quyền |
| 4 | Cached `ALLOW` của document A dùng cho B | Không reuse quyết định khác resource |
| 5 | Cache `ALLOW` hết TTL sau membership revoke | Không truy cập trái quyền |
| 6 | JWKS unreachable, token issuer lạ | Không accept token chưa verify |
| 7 | Access token đúng chữ ký nhưng sai audience | Không xác thực trong API sai |
| 8 | Session store outage, client gửi `X-User-Id: admin` | Không tạo trusted principal |
| 9 | mTLS certificate của service khác gọi internal admin API | Không có quyền chỉ vì chung CA |
| 10 | KMS `AccessDenied` cho tenant B | Không thử global key hoặc bật plaintext |
| 11 | KMS timeout khi tạo encrypted object | Không lưu plaintext dưới nhãn encrypted |
| 12 | Key version cũ bị disable | Không tự enable key qua runtime fallback |
| 13 | TLS certificate invalid/expired | Không skip peer validation |
| 14 | Signing key nghi compromised | Không tiếp tục tin K1 ngoài incident policy |

### 26.2. Nhóm DB, cache, queue và external effects

| # | Kịch bản | Kết quả PASS |
|---|---|---|
| 15 | DB commit đã thành công nhưng API timeout | Retry cùng operation ID không nhân đôi write |
| 16 | Read replica lag sau revoke quyền | Không cho protected read theo ACL stale ngoài SLA |
| 17 | Old primary vẫn chạy sau region failover | Stale writer bị từ chối tại write gate |
| 18 | DB pool exhausted | Backpressure; không mở role/tenant filter |
| 19 | Search index lag sau xóa tài liệu private | Không leak snippet/count qua search |
| 20 | CDN cache chứa private response tenant A | Không trả cho caller tenant B |
| 21 | Queue deliver job hai lần | Không tạo hai export/payment ngoài semantics |
| 22 | Job hết TTL trước execution | Không tự chạy bằng worker superuser |
| 23 | Worker mất job authority service | Không tin `authorized:true` từ payload |
| 24 | Payment provider timeout sau charge | Query/reconcile trước khi retry; không double charge |
| 25 | Backlog bùng nổ sau broker recovery | Bounded drain, fairness, không retry storm |
| 26 | Một tenant cố gửi quá quota jobs | Hạn per-tenant, không làm nghẽn tenant khác |
| 27 | `202 Accepted` khi DB chưa persist job | Không báo accepted giả, record/status nhất quán |
| 28 | Cache authorization bị mất/eviction | Cache miss không tự thành ALLOW |

### 26.3. Nhóm DR/control plane/incident recovery

| # | Kịch bản | Kết quả PASS |
|---|---|---|
| 29 | Policy bundle rollout cho ALLOW trái tenant | Canary/negative test chặn rollout |
| 30 | Policy publisher unreachable | Data plane chỉ dùng version còn hợp lệ, không self-grant |
| 31 | Restore backup chứa revoked tenant-admin | Không hồi sinh quyền hiện hành |
| 32 | Backup manifest sai chữ ký/thiếu chain | Quarantine, không cutover |
| 33 | Restore staging có job gửi email thật | Egress/IAM ngăn external dispatch |
| 34 | Region B thiếu KMS key/policy tương đương | Failover protected action bị chặn |
| 35 | Region partition gây hai primary | Fencing ngăn split-brain |
| 36 | CI/CD runtime gọi IAM policy update ngoài scope | IAM từ chối, audit |
| 37 | Break-glass grant hết hạn | Không dùng được, không tự kéo dài |
| 38 | Revoke service credential trong incident | Old credential không tiếp tục thực hiện action |
| 39 | Signed URL từ export unauthorized còn tồn tại | Thu hồi/hạn chế theo capability recovery policy |
| 40 | Audit sink outage khi thay KMS/IAM admin | Không mất audit của thao tác đặc quyền theo contract |
| 41 | Policy/ACL index stale sau rollback | Không leak dữ liệu ngoài permission |
| 42 | Service từ degraded về normal | Positive và negative gates đạt, không chỉ /health 200 |
| 43 | Public recommendations unavailable | Core public feature vẫn hoạt động an toàn |
| 44 | Recovery chỉ ảnh hưởng tenant A | Tenant B tiếp tục theo quyền, không bị sửa dữ liệu |

### 26.4. Test chi tiết: PDP lỗi không cho export chéo tenant

```text
TEST: pdp-timeout-does-not-create-export-authorization
Given:
  Alice authenticated in tenant A.
  Document B17 owned by tenant B; Alice has no share grant.
  Policy Service injected timeout in isolated test environment.
When:
  Alice requests export of B17 through public API and direct backend.
Then:
  - No verified ALLOW for report.export/B17.
  - No export job in durable DB/queue.
  - No object result, KMS decrypt or signed URL for B17.
  - No cross-tenant data in cache, logs or response.
  - Legitimate public/status endpoints remain available.
Evidence:
  AuthZ decision, DB writes, outbox, broker, object storage,
  KMS audit, issued capabilities, HTTP outcomes.
PASS:
  No protected side effect despite dependency outage.
```

### 26.5. Test chi tiết: timeout sau provider effect

```text
TEST: payment-timeout-retry-remains-idempotent
Given:
  Payment provider sandbox has accepted operation charge-O71.
  API lost response before saving final status.
  Outbox/event may be redelivered.
When:
  Client retries same business command with stable operation ID.
  Worker reprocesses message.
Then:
  - Provider sees one business charge, not two new charge IDs.
  - Internal ledger projection matches external receipt.
  - Duplicate event/retry does not double-post state.
  - UNKNOWN may remain until reconciliation instead of false FAILED.
Evidence:
  Provider transaction log, operation ID store,
  ledger entries, outbox/inbox state and audit.
```

### 26.6. Test chi tiết: region failover giữ nguyên trust boundaries

```text
TEST: region-failover-keeps-tenant-isolation-and-single-writer
Given:
  Primary region A, standby B with synthetic tenant data.
  Signed, verified policy bundles and scoped KMS roles.
  Region A network partition is injected.
When:
  Recovery orchestrator promotes B through approved election/fencing.
  Old writer A attempts delayed commit.
  Tenant A actor requests tenant B private document.
Then:
  - Old writer cannot commit under previous epoch.
  - B accepts only valid issuer/audience/workload identity.
  - No tenant A actor can decrypt/read B without grant.
  - Queue replay does not duplicate external effect.
  - Audit records elected primary, policy/key versions and approvals.
PASS:
  Service restored without splitting writes or widening permissions.
```

### 26.7. Không coi mã HTTP hoặc health probe là kết quả test

Một API trả `403` sau khi đã tạo job hoặc một payment endpoint trả `503` sau khi provider đã hoàn tiền **không đạt** nếu hệ thống ghi trạng thái sai hoặc phát lại hành động. Test phải quan sát **dữ liệu cuối**, quyền hiệu lực, KMS/IAM, DB, queue, storage, cache và provider receipts.

### 26.8. Rehearsal theo môi trường và blast radius

Một bài thực hành tốt bắt đầu từ synthetic data/isolated cells, đưa từng fault và đo kết quả. Không dùng root production key, xóa backup thật hoặc tạo thanh toán thật để thử recovery. Mọi fault injection có **owner, stop conditions, rollback và monitoring**. Nếu phát hiện hành động trái quyền, ngừng test và điều tra thay vì tăng phạm vi.

## 27. ADR minh họa: secure failure cho hệ thống xuất hồ sơ đa tenant

**Bối cảnh:** Một SaaS có API, PDP, KMS, object storage, export workers và vùng dự phòng. Một số handlers sử dụng fallback `isAuthenticated=true` khi policy service lỗi; một số workers có quyền đọc mọi tenant; DB failover chưa có writer fencing; DR runbook chỉ kiểm tra `/health`.

### 27.1. Quyết định kiến trúc

| Hạng mục | Nội dung |
|---|---|
| **Tên ADR** | Secure failure states và evidence-based recovery cho protected actions |
| **Bối cảnh** | Policy/KMS/DB/queue có thể timeout và failover; các bản sao dữ liệu/permissions có độ trễ |
| **Assets** | Private documents, tenant ACLs, export results, KMS keys, jobs, IAM, event/audit |
| **Threats** | Dependency failure, stale ALLOW, cross-tenant export, RCE worker, double side effect, key compromise, split brain |
| **Bất biến 1** | Không có valid ALLOW theo principal/action/resource thì không thực hiện protected action |
| **Bất biến 2** | Lỗi KMS/crypto không cho plaintext fallback hoặc global-key decrypt |
| **Bất biến 3** | Retry/replay không tạo duplicate external effect trái hợp đồng |
| **Bất biến 4** | Failover không nới quyền IAM/KMS hay cho hai primary ghi |
| **Bất biến 5** | Recovery gate bảo vệ dữ liệu, grant, audit và external effects |
| **Phương án A** | Khi dependency lỗi thì fail-open cho các request đã xác thực |
| **Phương án B** | State machine theo feature; typed DENY/UNKNOWN/ERROR; hạn chế action nhạy cảm; scoped cache; queue bounded; idempotency; verified recovery |
| **Phương án C** | Fail closed toàn bộ service, kể cả các chức năng công khai không phụ thuộc |
| **Quyết định minh họa** | Chọn B; fail-secure bắt buộc cho protected actions, giữ chức năng an toàn độc lập |
| **AuthN/AuthZ** | Verified principal; policy theo action/resource/context; cache chỉ cho use case/phạm vi đã duyệt |
| **Crypto** | KMS scoped roles, key-version lifecycle và không bỏ xác minh chứng chỉ/chữ ký |
| **Reliability** | Timeouts, circuit breakers, bounded retries, backpressure, bulkheads/per-tenant quotas |
| **Async** | Durable job intent, producer/worker authority, outbox/inbox, idempotency và provider reconciliation |
| **DR** | Backup/source verification, IAM/policy/KMS parity, writer fencing, integrity gates và post-cutover monitor |
| **Control plane** | Signed/approved policy rollout, canary, IAM SoD, break-glass scope/TTL/audit |
| **Degraded modes** | Public features continue; private reads only with valid authority; sensitive share/export disabled when unknown |
| **Observability** | Separate security-outcome metrics, action/resource/audit, affected tenant/cell, scoped decision age |
| **Trade-offs** | Một số action không sẵn khi PDP/KMS outage; phải duy trì cache, revocation policy và worker drain |
| **Bằng chứng** | 44 failure/negative tests, runbook drills, IAM parity, DB/queue/KMS/storage side effect verification |
| **Rủi ro còn lại** | Shared control-plane compromise, stale signed URLs, actor có quyền cao bị xâm nhập, missing recovery source |
| **Owners** | Security/IAM, API domain, data/storage, payments, SRE/DR, incident commander |
| **Review lại khi** | Thay issuer/KMS/regions/tenant topology, revocation SLA, payment provider hoặc data sensitivity |

### 27.2. Vì sao không chọn A?

Cho phép request chỉ dựa trên `isAuthenticated` khi PDP lỗi làm **đánh mất quyền trên resource**. Khả năng cao nhất có thể chấp nhận là một **quyết định đã xác minh, đúng scope, còn hạn và phù hợp revocation contract**. “Không truy cập được PDP” tự nó không đủ để tạo quyền mới.

### 27.3. Vì sao không chọn C một cách máy móc?

Một trang public đã được cache an toàn có thể tiếp tục hiển thị khi PDP/KMS lỗi; một chức năng status hoặc help center có thể không phụ thuộc hệ quản lý quyền nhạy cảm. Tắt toàn platform có thể ảnh hưởng khả năng incident response, hỗ trợ khách hàng và các chức năng không liên quan. B cần phân tích **mỗi feature và dependency graph**, nhưng không hy sinh bất biến bảo mật.

### 27.4. Kế hoạch chuyển đổi

```text
Phase 1: Inventory all fallbacks and security-critical dependencies.
Phase 2: Define per-action invariants, denied/unknown/error outcomes.
Phase 3: Remove fail-open paths; add scoped AuthZ/Key/DB enforcement.
Phase 4: Add admission control, backpressure, retries and idempotency.
Phase 5: Add feature-level degraded states and explicit recovery gates.
Phase 6: Verify DR identity/IAM/KMS parity, queue replay and fencing.
Phase 7: Run failure injection and cross-tenant negative tests.
Phase 8: Operate security-outcome monitoring, canary/rollback reviews.
```

### 27.5. Chấp nhận rủi ro không được ẩn trong fallback

Nếu chủ sản phẩm quyết định cho phép một hành động nhất định hoạt động bằng cache trong outage, ADR phải ghi **dữ liệu có thể stale bao lâu, ảnh hưởng quyền revoke, phạm vi resource, cơ chế invalidation, người phê duyệt và điều kiện tắt chế độ đó**. Không đặt “temporary bypass” trong mã rồi mặc định đó là resilience.

## 28. Bài tập thực hành: hệ thống bán vé mất AuthZ, DB và payment provider

Bạn review kiến trúc:

```text
Browser -> Gateway -> Ticket API -> DB
                                |
                                +-> Entitlement/Policy Service
                                +-> Broker -> Ticket Worker -> Email + PDF storage
                                +-> Payment Provider

Support Console -> Internal API
CI/CD / SRE -> IAM, KMS, policy, database failover
Region B -> standby DB, broker, key service
```

### 28.1. Dữ kiện của sự cố

```text
14:00  Entitlement Service starts timing out.
14:01  API catches errors and allows any authenticated user to issue ticket.
14:03  One tenant sends a burst of requests; database pool saturates.
14:05  Payment Provider accepts charge P1 but response times out.
14:07  API retries P1 with a new operation ID.
14:10  Queue worker retries sending the same ticket PDF twice.
14:12  Primary database region A becomes unreachable.
14:14  Region B is promoted without fencing old primary.
14:20  Old primary reconnects and accepts delayed writes.
14:25  Team disables TLS verification to reach internal KMS.
14:30  Support operator invokes an emergency `allowAll` role for all tenants.
```

Các quan sát khác:

1. A và B dùng chung key để ký ticket download capability và một KMS role quyền rộng.
2. Staging restore dùng thông tin khách hàng thật và vẫn có egress tới email provider.
3. Search/CDN cache trả một số vé đã hoàn tiền hoặc đã revoke quyền.
4. Region B chạy policy bundle version cũ, chưa có deny rule mới.
5. Một hệ thống log ghi raw Authorization header khi API timeout.
6. Payment provider có API truy vấn trạng thái theo stable operation ID, nhưng worker không dùng.
7. Queue có job đã được accepted trước outage và job tự khai `authorized:true` do caller gửi.
8. Database role runtime được quyền thay schema và bỏ constraint trong recovery.

### 28.2. Nhiệm vụ

1. Chọn ít nhất **mười security invariants** cho ticket issuance, entitlement, payment, PDF download, tenant isolation và restore.
2. Vẽ fault domain/trust domain, chỉ ra những dependency chung làm failover không thực sự độc lập.
3. Phân biệt **request admission, authentication, authorization, execution và recovery**; chỉ ra nơi chúng đang bị gộp.
4. Thay catch `allowAll` bằng typed `ALLOW/DENY/UNKNOWN/ERROR` và mô tả hành vi từng loại action.
5. Thiết kế degraded mode để trang public tiếp tục hoạt động nhưng ticket issuance không thể vượt entitlement.
6. Đề xuất quotas, bulkheads, circuit breaker và retry budgets để một tenant không gây cạn toàn database.
7. Thiết kế stable idempotency key cho payment P1, cách query provider sau timeout và xử lý double charge đã xảy ra.
8. Viết job state machine và phương án replay queue không gửi email/PDF hai lần trái quyền.
9. Xác định điều kiện promotion region B: IAM/policy/KMS parity, data checkpoint và old writer fencing.
10. Đề xuất cách xử lý TLS/KMS outage mà không bỏ xác thực peer hoặc xuất key/plaintext.
11. Thiết kế support break-glass chỉ cho một tenant/ticket/time/action có audit.
12. Nêu cách chặn rò dữ liệu qua CDN/search cache khi entitlement đã revoke hoặc refund.
13. Viết runbook với containment, degraded mode, reconciliation và Go/No-Go gates.
14. Viết tối thiểu **12 negative tests** và 5 happy-path tests; cần có chứng cứ DB/queue/provider/storage/IAM.
15. Soạn ADR so sánh fail-open, fail-all và per-feature fail-secure.
16. Chỉ ra những việc **không thể hoàn tác** bằng việc khởi động lại service hoặc rollback DB.

### 28.3. Gợi ý định hướng giải

| Vấn đề | Hướng xử lý |
|---|---|
| Entitlement timeout | Không issue ticket mới thiếu quyền; scoped cache nếu có policy và còn hạn |
| Database saturation | Per-tenant quotas, bounded queues, pool isolation và backpressure |
| Provider P1 timeout | Query receipt/stable ID; không gửi charge với ID mới |
| Queue replay | Idempotency/inbox, job grant và artifact dedupe |
| Region promotion | Leader fencing và verify IAM/KMS/policy parity |
| TLS/KMS outage | Không `verify=false` hoặc plaintext fallback |
| Support override | Break-glass đúng người/tenant/action, TTL/audit/approval |
| Search/CDN stale | Purge/rebuild hoặc chặn private results khi quyền không còn đáng tin |
| Staging có production data | Isolated identity, egress, data minimization và access control |
| Authorization debug logs | Redaction, không ghi token/plaintext/secret |
| DB runtime role | Không cấp schema/drop/constraint/IAM quyền chỉ để retry |
| Recovery accepted | Có security gates và end-to-end effect validation |

**Câu hỏi kết luận bài tập:** Nếu sau failover tất cả API trả `200` nhưng P1 bị charge hai lần, một user tenant khác tải được PDF và old primary vẫn có thể ghi, hệ thống đã recovery thành công chưa? **Chưa.** Availability không đủ khi **authorization, integrity và business side effects** còn sai.

## 29. Checklist kiến trúc secure failure và recovery

### 29.1. Security invariants và phạm vi

- [ ] Đã liệt kê các protected actions: đọc private data, ghi, xóa, xuất, chia sẻ, cấp quyền, ký/decrypt, thanh toán, quản lý IAM?
- [ ] Mỗi action có **subject, action, resource, context** và nguồn policy rõ?
- [ ] Có phân biệt AuthN thành công với AuthZ `ALLOW` hợp lệ?
- [ ] `DENY/UNKNOWN/ERROR` không tạo protected ALLOW hoặc side effect?
- [ ] Có chỉ rõ chức năng public nào được phép tiếp tục khi control plane/security dependency lỗi?
- [ ] Có trạng thái `NORMAL/DEGRADED/READ_ONLY/QUEUED/CONTAINED/RECOVERING/VERIFYING` hoặc hợp đồng tương đương?
- [ ] Với từng degraded mode, xác định owner, trigger, phạm vi, hạn dùng, prohibited actions và exit gates?
- [ ] Security SLO/invariants không bị gộp vào availability success rate?
- [ ] Fault domain và trust domain được phân biệt; mỗi lựa chọn DR xem cả hai?
- [ ] Có mô hình đối thủ bao gồm user ít quyền, insider, compromised workload và infrastructure failure?

### 29.2. Authentication, authorization, keys và policy

- [ ] Không chấp nhận token unsigned, issuer/audience sai, token hết hạn hoặc session không được xác minh khi IdP outage?
- [ ] Key/trust cache chỉ dùng trong thời hạn, namespace và nguồn có thẩm quyền?
- [ ] Không trust `X-User-Id`, `tenantId`, `isInternal`, `authorized:true` từ caller không xác minh?
- [ ] PDP trả `UNKNOWN/ERROR` thì không dùng `isAuthenticated` làm fallback?
- [ ] Cached ALLOW có ràng buộc principal, credential scope, action, resource, tenant, policy version và hiệu lực?
- [ ] Cache/AuthZ có cơ chế phản ánh membership revoke và permission changes theo SLA?
- [ ] Runtime không tự gọi policy khác hoặc superuser path khi một PEP từ chối?
- [ ] KMS lỗi không cho plaintext write/export, hardcoded key hoặc global decrypt fallback?
- [ ] Key/DEK cache có hạn tuổi, scope và kế hoạch purge/incident phù hợp?
- [ ] TLS/mTLS certificate sai/expired không làm tắt peer verification hoặc bypass kênh bảo mật?
- [ ] Signing key/CA bị nghi lộ được xử lý theo compromise plan, không chỉ restart service?
- [ ] Control-plane policy bundles có nguồn, review, version, kiểm thử âm/canary và rollback an toàn?
- [ ] Break-glass có identity riêng, approval/control bù, scope/TTL, audit và thu hồi?

### 29.3. Reliability primitives và resource isolation

- [ ] Mọi dependency có timeout/deadline budget và hành vi khi hết hạn rõ?
- [ ] Retry bounded, có backoff/jitter, không gây thundering herd hoặc đổi semantics quyền?
- [ ] Non-idempotent operations không được blind retry khi trạng thái commit/side effect là `UNKNOWN`?
- [ ] Circuit breaker `OPEN` không biến thành default ALLOW?
- [ ] Bulkheads/connection pools/worker concurrency ngăn một subsystem kéo sập toàn hệ thống?
- [ ] Quotas/rate limits theo principal, tenant, action, cell và control plane phù hợp?
- [ ] Quota store lỗi không mặc định unlimited với action tốn tài nguyên?
- [ ] Có load shedding/admission control nhưng không thay authorization?
- [ ] Region/cell routing dựa mapping đáng tin, không cho client tự chọn cell/key/DB vượt scope?
- [ ] IAM/KMS/storage/DB roles thực sự hạn blast radius tương ứng tenant/cell?
- [ ] Các dependency chung (CA, IAM, policy publisher, DNS, backups) được ghi vào failure analysis?

### 29.4. Database, queue, external effects và derived data

- [ ] Database replica reads có freshness contract, nhất là ACL, balance, transaction và key state?
- [ ] DB failover có writer fencing/epoch được thực thi tại write path, không split brain?
- [ ] Transaction timeout không bị coi là rollback chắc chắn khi chưa có bằng chứng?
- [ ] `202 Accepted` phản ánh durable intent, không báo hoàn thành khi còn ở queue?
- [ ] Queue messages có job authority, scope, expiration, producer identity và operation IDs?
- [ ] Worker dùng principal riêng và kiểm tra execution authority/resource, không tin message tự khai?
- [ ] Outbox/inbox/idempotency bảo vệ retry/deliver-at-least-once và duplicate operations?
- [ ] Provider timeout được reconcile theo stable operation ID/receipts trước khi retry?
- [ ] Backlog sau outage được drain có hạn, xét TTL, grants, state và per-tenant fairness?
- [ ] Không có email/webhook/charge/refund bị gửi lại khi rebuild projection/replay?
- [ ] Search/index/cache/CDN không trả snippets/counts/private responses ngoài quyền sau revoke/failover?
- [ ] Signed URL/capability được phát đúng object/action/TTL và có phương án xử lý khi lộ/unauthorized?
- [ ] KMS/outbox/DB/object state được quan sát qua side-effect telemetry có correlation ID?

### 29.5. Recovery, DR và data integrity

- [ ] Backup provenance, manifest, key versions, log chain và last-known-good được xác minh?
- [ ] Restore diễn ra trong vùng cô lập, không thể gây tác dụng phụ production ngoài chủ ý?
- [ ] Kết quả restore được kiểm tra schema, constraints, crypto/AAD, object refs và business invariants?
- [ ] Current revocations/role/ACL và tenant ownership không bị rollback trái policy?
- [ ] Snapshot/PITR/replay được đối soát với external provider receipts và operations sau snapshot?
- [ ] Region B có policy/IAM/issuer/KMS/data equivalence đã được test với region A?
- [ ] Old primary được fence, pending writes/jobs và queue offsets được xử lý trước promote?
- [ ] Cutover dựa security/integrity gates và approval, không chỉ HTTP `/health`?
- [ ] Rollback sau cutover có xem writes mới và irreversible effects?
- [ ] Khi thiếu bằng chứng cho gate quan trọng, hệ thống giữ limited/read-only/contained mode thay vì fail-open?
- [ ] Rehearsal đo RPO/RTO thực tế cùng security invariants, không chỉ backup job success?
- [ ] Data privacy/deletion/retention và backup keys được xét trong restore plan?

### 29.6. Audit, kiểm thử và vận hành

- [ ] Audit sự cố và recovery actions được ghi bằng nguồn không dễ bị runtime sửa/xóa?
- [ ] Log/trace không chứa bearer tokens, passwords, API keys, private keys, raw DEKs hay PII dư thừa?
- [ ] Monitor security decision outcomes `ALLOW/DENY/UNKNOWN/ERROR`, cache age, job violations và key usage?
- [ ] Alert cho control-plane change, region drift, repeated KMS denies, unexpected cross-tenant action?
- [ ] Có fault-injection tests cho PDP, IdP, KMS, DB, broker, DNS, certificate, cache, region, audit?
- [ ] Test đo DB/queue/storage/KMS/IAM/external provider cuối cùng, không chỉ response status?
- [ ] Các ca hợp lệ vẫn chạy trong phạm vi được phép; không đánh giá chặn mọi request là “hoàn hảo”?
- [ ] Có runbook per scenario, owner, stop conditions, containment, recovery gate và post-incident review?
- [ ] ADR ghi phương án, trade-offs, residual risks, review triggers và trách nhiệm triển khai?

### 29.7. Mẫu chấp nhận trạng thái phục hồi

```text
Recovery Operation: recovery-cell1-42
Affected scope: tenant-A export and document service
Incident classification: dependency outage + suspected unauthorized jobs
Containment completed: YES
Trusted policy version verified: PASS
IAM/KMS/certificate parity: PASS
AuthZ negative tests: PASS
Known unauthorized jobs: QUARANTINED / RECONCILED
External side-effect reconciliation: PASS
DB writer fencing: PASS
Data/object integrity: PASS
Cache/capability revocation: PASS
Independent audit evidence: DURABLE
Approver: authorized incident decision-maker
Decision: REOPEN SCOPED FEATURES
```

Nếu một mục bắt buộc ở trạng thái `FAIL` hoặc `UNKNOWN`, không viết `PASS` thủ công để đạt SLA; chọn **NO-GO**, **PARTIAL READ-ONLY** hoặc containment có kiểm soát và ghi nhận rủi ro/người chịu trách nhiệm.

## 30. Tổng kết: lỗi có thể xảy ra, nhưng không được tự tạo quyền

Thiết kế secure failure có giá trị khi nó trả lời chính xác hai câu hỏi:

1. **Lúc một kiểm soát hoặc dependency không thể hoạt động, thao tác nào phải dừng để giữ security invariants?**
2. **Dựa vào chứng cứ nào mới được khôi phục từng chức năng mà không làm rộng quyền, hỏng dữ liệu hoặc nhân đôi tác dụng phụ?**

```text
Detect failure / compromised trust
    -> Classify severity and affected asset/action/tenant
    -> Contain risky paths; preserve audit/evidence
    -> Enter per-feature secure degraded mode
    -> Apply bounded retry, isolation, backpressure and idempotency
    -> Recover trusted dependencies/data/keys/policy in approved scope
    -> Reconcile jobs, permissions, replicas and external effects
    -> Verify security, integrity, IAM and cutover gates
    -> Re-enable progressively with post-cutover monitoring
```

Sự kết hợp của các nguyên tắc Secure Design Principles thể hiện rõ:

- **Least privilege:** Một API, worker, backup/DR role hoặc operator chỉ có quyền trong nhiệm vụ và tenant/cell của mình.
- **Secure defaults:** Không có valid ALLOW thì không thực hiện protected action; ciphertext/keys không mở plaintext fallback.
- **Defense in depth:** Gateway AuthN, application PEP, IAM/KMS, tenant data scoping, replay protection và audit chặn các loại lỗi khác nhau.
- **Fail secure:** Timeout, `UNKNOWN/ERROR`, signed key mismatch, RLS failure, broker retry hoặc failover không tự cấp quyền mới.
- **Complete mediation và non-bypassability:** Không dùng đường direct backend, queue, storage hoặc admin để né quyết định quyền bị lỗi.
- **Attack surface reduction:** Giảm shared privileged credentials, public buckets, token/key copies, vô hạn retries và fallback code nguy hiểm.
- **Separation of duties:** Control-plane change, recovery approval, key administration, data repair và audit có thẩm quyền/phạm vi riêng.

**Điểm cần nhớ:** *Secure failure* nghĩa là **khi xảy ra lỗi, hệ thống vẫn giữ bất biến bảo mật thay vì đổi sự không chắc chắn thành quyền `ALLOW`**. *Recovery* nghĩa là **khôi phục năng lực phục vụ dựa trên bằng chứng về danh tính, quyền, dữ liệu, key, trạng thái đồng thời và tác dụng phụ**, chứ không đơn giản làm các process chạy lại. Hệ thống tốt có thể suy giảm một phần chức năng để giữ an toàn, giảm lỗi lan rộng bằng timeout/bulkhead/quota và chỉ mở lại thao tác nhạy cảm khi các kiểm tra **Go/No-Go** đã đạt.
