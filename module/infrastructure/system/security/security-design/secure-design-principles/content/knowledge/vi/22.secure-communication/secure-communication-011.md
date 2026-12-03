# Không coi private network là đủ tin cậy

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **private IP, VPC/VNet, VPN, subnet, cluster network và service discovery** chỉ cung cấp một số thuộc tính về kết nối, **không tự chứng minh caller đáng tin hoặc được phép sử dụng dữ liệu**.
2. Tách bạch **network reachability**, **transport protection**, **peer authentication**, **workload identity**, **end-user identity**, **authorization** và **data validation**.
3. Thiết kế giao tiếp service-to-service bằng TLS/mTLS hoặc cơ chế xác thực phù hợp, kết hợp **policy tại nơi nhận** theo action, resource, tenant, audience và thời gian.
4. Nhận diện các đường vượt ranh giới qua **SSRF, metadata endpoint, DNS, reverse proxy, forwarded headers, queue, cache, database, private endpoint, east–west traffic** và workload bị chiếm.
5. Triển khai phòng vệ nhiều lớp: network segmentation, ingress/egress restrictions, identity-based authorization, credential hẹp, audit, rotation và fail-secure behavior.
6. Viết negative tests và architecture decision để kiểm chứng rằng một component ở private network **không thể tự nhận quyền** chỉ nhờ vị trí mạng.

## 1. Tình huống: một request “nội bộ” đọc dữ liệu tenant khác

Một ứng dụng quản lý tài liệu nhiều tenant có mô hình:

```text
Internet → API Gateway → Documents API → Documents Database
                          ↑
                    PDF Preview Worker
                     (private subnet)
```

Documents API chỉ nhận traffic từ subnet nội bộ. Để giảm độ trễ, nhóm phát triển bỏ kiểm tra danh tính service ở endpoint:

```http
GET /internal/documents/doc-901?tenantId=tenant-B HTTP/1.1
Host: documents.internal.example.invalid
X-User-Id: admin
X-Role: superuser
```

Handler tin rằng **mọi request đến từ địa chỉ nội bộ đã đi qua Gateway**. Thực tế Preview Worker cũng có quyền kết nối đến endpoint này. Khi worker xử lý một file không đáng tin và bị thực thi mã từ xa (RCE), đối thủ dùng chính private network để gọi API và thay `tenantId`.

Kết quả: kết nối hợp lệ về mặt network, nhưng request **không có bằng chứng người dùng hoặc workload được phép đọc tài liệu đó**. Nếu service dùng DB credential quá rộng, đối thủ còn có thể vượt qua các đường ứng dụng khác.

**Bài học:** Private network có thể giảm số nơi kết nối được, nhưng không thay thế authentication, authorization hay data ownership.

> **Nguyên tắc thiết kế:** Mỗi lời gọi vượt trust boundary phải được đánh giá theo **danh tính đã xác minh, mục đích, hành động và tài nguyên**. “Đến từ IP nội bộ” không phải một role và không phải một grant.

## 2. “Private network” thật sự đảm bảo điều gì?

Một mạng được gọi là private thường áp dụng một hoặc nhiều cách kiểm soát như địa chỉ không được định tuyến công khai, routing table, firewall, security group, VPC/VNet, VPN hoặc kết nối nội bộ cloud. Những cơ chế đó có lợi ích rõ ràng: hạn chế reachability, thu hẹp bề mặt tấn công và giúp áp dụng policy tại lớp mạng.

Nhưng **khả năng kết nối không đồng nghĩa thẩm quyền**.

| Thuộc tính | Private network có thể giúp | Điều private network không tự bảo đảm |
| --- | --- | --- |
| **Reachability** | Chặn nhiều nguồn ngoài mạng truy cập endpoint | Mọi workload trong mạng đều có quyền nghiệp vụ |
| **Routing** | Hạn chế đường đi theo route/subnet | Route không bị đổi hoặc workload trong subnet không bị chiếm |
| **Ingress filtering** | Giảm số port, peer có thể kết nối | HTTP request từ peer được phép luôn có dữ liệu hợp lệ |
| **Egress filtering** | Hạn chế một số đích ra ngoài | Không có đường exfiltration qua đích đã được cho phép |
| **Kênh riêng** | Giảm tiếp xúc trực tiếp với Internet | Dữ liệu luôn mã hóa, không bị ghi log/proxy/sidecar |
| **Private DNS** | Giải tên dịch vụ trong vùng nội bộ | Tên được trả về luôn gắn với identity/authority đúng |
| **VPN** | Xác minh hoặc cho kết nối một device/network theo cấu hình | User/device đã kết nối có quyền đọc mọi tài nguyên |
| **Private endpoint** | Truy cập dịch vụ cloud qua đường mạng riêng theo provider | IAM/authorization của đích tự động đúng hoặc chỉ tồn tại một endpoint |

### 2.1. “Không public” không phải “chỉ có một caller”

Một database chỉ mở port trong VPC vẫn có thể bị mọi pod, job runner, build agent hoặc service bên trong gọi nếu network policy và DB access quá rộng. Những thành phần này có **trust level khác nhau** dù chia sẻ địa chỉ riêng.

Một IP cũng có thể gắn với nhiều đối tượng theo thời gian: VM được tái tạo, container thay đổi, NAT, proxy, load balancer hoặc pool node. IP allowlist hữu ích để hạn chế reachability, **không phải danh tính ổn định đủ cho quyết định quyền tài nguyên**.

### 2.2. Cùng mạng, khác chủ thể

Hệ thống có thể có:

- Web API phục vụ user từ Internet.
- Worker render PDF từ file upload có nguy cơ parser exploit.
- CI runner thực thi build scripts và dependencies.
- Data pipeline nhận dữ liệu đối tác.
- Monitoring agent và service mesh sidecars.
- Control plane dùng quyền thay đổi cấu hình.

Không nên đặt tất cả vào một nhóm “trusted internal”. Mỗi workload có **mục đích, dữ liệu và quyền tối thiểu** khác nhau.

### 2.3. Trust boundary không trùng hoàn toàn với subnet boundary

Hai module có thể cùng pod/process nhưng có nhiệm vụ khác nhau. Ngược lại, hai workload ở hai VPC kết nối qua private link vẫn có thể thiết lập danh tính và quyền được xác minh. Boundary cần được vẽ theo **người/quy trình sở hữu quyết định, danh tính, dữ liệu và hành động**, không chỉ theo CIDR.

## 3. Tách sáu khái niệm thường bị gộp làm một

| Lớp | Câu hỏi trả lời | Cơ chế ví dụ | Chưa chứng minh |
| --- | --- | --- | --- |
| **Network reachability** | Có kết nối được tới endpoint không? | Firewall, route, security group, NetworkPolicy | Caller là ai, được làm gì |
| **Transport protection** | Dữ liệu trên đoạn kênh được bảo vệ thế nào? | TLS, kênh IPsec được cấu hình đúng | Quyền tài nguyên bên trong payload |
| **Peer authentication** | Đầu kia của kết nối được xác thực là ai? | TLS server validation, mTLS client certificate | User cuối có quyền gì |
| **Workload identity** | Process/service/job nào đang gọi? | SPIFFE-like identity, cloud workload identity, service account token được xác minh | Scope dữ liệu của một job hay end user |
| **Application AuthN/AuthZ** | Chủ thể được thực hiện hành động trên resource nào? | Access token đúng audience, policy/ACL, job grant | Input an toàn cho mọi parser |
| **Input/output controls** | Dữ liệu đúng dạng, đúng mục đích và đúng người nhận? | Schema, size limits, DTO allowlist, encoding | Caller tự động có quyền chỉ vì dữ liệu hợp lệ |

**Mỗi lớp giải quyết một phần của mô hình đe dọa.** Không dùng network source, một header hoặc một câu “mTLS đã bật” để thay toàn bộ chuỗi kiểm soát.

### 3.1. Xác thực không phải phân quyền

Nếu Data API biết chắc caller là `preview-worker-prod`, nó chỉ biết **service nào đang gọi**. Muốn trả nội dung `doc-901` còn phải kiểm tra:

- Worker được phép thực hiện `document:read-for-preview` hay không?
- Request thuộc job nào, job có được tạo hợp lệ và còn hiệu lực?
- Tài liệu có thuộc tenant/resource trong grant không?
- Dữ liệu có phải loại được phép gửi sang Preview Worker không?
- Có bị thu hồi quyền hoặc đổi trạng thái kể từ lúc tạo job không?

Một peer certificate hợp lệ có thể cùng tồn tại với một **yêu cầu nghiệp vụ trái phép**.

### 3.2. Đã xác thực user vẫn phải kiểm tại service sở hữu dữ liệu

Gateway thường xác thực phiên user và rate limit. Documents API vẫn phải đánh giá **resource-level AuthZ**, nhất là khi service có nhiều entry point: Gateway, worker, queue handler, admin tooling và các service nội bộ khác.

“Gateway đã kiểm hết rồi” là giả định dễ hỏng khi một route mới được thêm hoặc một caller có đường gọi trực tiếp qua private network.

## 4. Threat model: giả sử một workload nội bộ đã bị chiếm

Không cần giả định đối thủ có quyền điều khiển toàn VPC. Chỉ cần **một component được phép vào mạng** bị lộ hoặc RCE, đối thủ có thể sử dụng network capability sẵn có của component đó.

### 4.1. Những entry point có thể bị lợi dụng

1. File parser/preview hoặc OCR worker xử lý nội dung người dùng tải lên.
2. Webhook receiver hoặc service tích hợp bên thứ ba có lỗi.
3. API có server-side request forgery (SSRF), cho fetch URL do user chỉ định.
4. CI runner thực thi dependency/install script ngoài ý muốn.
5. Một container có secret mount, credential hoặc runtime socket quá rộng.
6. Token workload hoặc session credential bị lộ qua log/trace.
7. Misconfigured proxy tin header `X-User-Id` từ nguồn không được bảo vệ.
8. VPN account hoặc thiết bị nội bộ bị chiếm.
9. Cấu hình firewall/NetworkPolicy trôi khỏi chính sách đã phê duyệt.

### 4.2. Lateral movement và blast radius

Một process bị RCE thường thử:

- Scan hoặc kết nối tới service nội bộ mà nó không cần trong nghiệp vụ.
- Gọi admin endpoint vốn chỉ được bảo vệ bằng “internal-only”.
- Dùng IAM role của workload hoặc metadata service để lấy credential.
- Đọc database/backup/object storage bằng shared credential.
- Dùng message broker để phát event giả hoặc subscribe topic nhạy cảm.
- Chuyển dữ liệu ra ngoài qua DNS/HTTPS hoặc qua một provider đích đã được allow.
- Thay IAM/policy/service discovery nếu runtime có quyền control plane.

**Một ranh giới mạnh là ranh giới mà dù đối thủ có quyền mạng của worker, Data API, IAM và storage vẫn từ chối yêu cầu ngoài nhiệm vụ.**

### 4.3. Ma trận tác động

| Thành phần bị chiếm | Quyền sẵn có cần kiểm tra | Lớp giới hạn độc lập mong muốn |
| --- | --- | --- |
| Preview Worker | Data API, object store, metadata/secret access | Grant theo job, IAM hẹp, egress restriction, sandbox |
| Notification Service | Email provider credential, user lookup | Gateway theo use case, quota, recipient policy |
| CI Runner | Build artifacts, cloud federation, deploy | Ràng buộc workflow/ref, tách build/deploy, IAM và audit |
| Internal API | DB role, queue publish, KMS | Per-resource AuthZ, DB scope, KMS key policy |
| VPN client | Reachability tới nhiều subnet | Identity user, device policy, resource authorization |
| Service mesh sidecar | mTLS keys/routing, traffic proxy | Control plane protection, identity policy, không chia sẻ đặc quyền |

Đừng coi **network segmentation là vô ích** vì nó chưa đủ. Nó giúp chặn nhiều đường lateral movement; chỉ cần bổ sung các lớp kiểm soát tại endpoint và dữ liệu.

## 5. Data flow đúng: phân định nơi bảo vệ giao tiếp

```mermaid
flowchart LR
    USER["Client bên ngoài<br/>không tin payload"]
    EDGE["Ingress Gateway<br/>TLS + AuthN sơ bộ"]
    DOC["Documents API<br/>AuthZ theo resource"]
    QUEUE["Broker<br/>producer/consumer ACL"]
    PREVIEW["Preview Worker<br/>identity riêng"]
    DATA["Scoped Data API<br/>verifies job grant"]
    DB[("Documents DB<br/>role giới hạn")]
    STORAGE["Object Storage<br/>prefix/object policy"]
    KMS["Key/Secret Service<br/>purpose + IAM"]
    AUDIT[("Audit<br/>ngoài quyền xóa của app")]

    USER -->|"Boundary A: Internet"| EDGE
    EDGE -->|"B: đã xác minh gateway identity"| DOC
    DOC -->|"C: event tối thiểu"| QUEUE
    QUEUE -->|"D: job reference"| PREVIEW
    PREVIEW -->|"E: mTLS/workload + job grant"| DATA
    DATA -->|"F: scoped query"| DB
    PREVIEW -->|"G: write scope theo job"| STORAGE
    DOC -->|"H: key operation theo policy"| KMS
    DOC -. "Decision/outcome tối thiểu" .-> AUDIT
    DATA -. "Access result" .-> AUDIT
```

Các cạnh có thể cùng nằm trong private VPC nhưng **không cùng một mức trust**. Queue xác minh producer/consumer ở cấp broker; Data API xác minh job và resource; database thực thi role/query scope; audit giữ lịch sử riêng.

### 5.1. Bảng policy cho từng cạnh

| Cạnh | Bằng chứng cần | Điểm kiểm tra | Đường bypass cần loại bỏ |
| --- | --- | --- | --- |
| Client → Gateway | TLS đúng server, user session/token | Gateway | Không tin `X-Role` tự khai |
| Gateway → Documents | Gateway peer identity + user context chống giả mạo | Documents | Chặn đường đi trực tiếp tin header client |
| Documents → Broker | Producer identity và quyền topic | Broker | Không publish toàn bộ entity/secret |
| Broker → Worker | Consumer identity + job validity | Worker/Job Service | Không tin `tenantId` trong message |
| Worker → Data API | Workload identity + grant đúng audience/job | Data API | Không có raw DB admin credential |
| Data API → DB | DB role hẹp + tenant/resource query | DB/repository | Không dùng DB superuser cho request thường |
| Worker → Storage | Object key/action trong job | Storage service/IAM | Không có bucket-wide access |
| API → KMS | Identity, key ID/purpose/action | KMS/Key Service | Không expose signing private key |

### 5.2. Hướng truyền dữ liệu cũng có boundary

**Ingress** quyết định ai vào service. **Egress** quyết định service có thể gửi dữ liệu tới đâu. Một service chỉ mở port nội bộ nhưng có egress Internet tự do và giữ PII/credential vẫn có thể làm lộ dữ liệu khi bị chiếm.

Khi kiểm soát egress, cần hạn chế **đích, protocol, port, workload, mục đích và payload** tùy độ nhạy cảm. IP allowlist thuần túy không luôn phù hợp với dịch vụ cloud có IP thay đổi hoặc proxy; dùng cơ chế endpoint/policy của nền tảng và kiểm tra danh tính bên nhận.

## 6. TLS cho kết nối nội bộ: private route không thay mã hóa và xác minh peer

Một private link có thể giảm exposure, nhưng không tự khẳng định dữ liệu không bị một thành phần trên đường đi quan sát hoặc thay đổi. Với dữ liệu nhạy cảm và service-to-service, cần đánh giá TLS theo threat model, kể cả traffic **east–west**.

### 6.1. TLS server authentication

Khi client gọi `https://documents.internal.example.invalid`, client cần xác minh:

- Chứng thư được cấp theo trust store/CA đã được phê duyệt.
- Certificate path/validity/usage phù hợp với TLS policy.
- **Hostname hoặc identity đích** khớp SAN/chứng thư theo profile.
- Thư viện TLS thực hiện đúng kiểm tra cryptographic và policy thuật toán.
- Giao thức không tự động tắt certificate verification để “gọi được IP nội bộ”.

Một chứng thư ký bởi CA được tin nhưng cấp cho **một host khác** không đủ. Một kết nối TCP thành công không chứng minh server đích đúng.

### 6.2. mTLS: xác thực thêm client workload

Trong mTLS, cả hai bên có thể trình và xác minh chứng thư. Điều này có thể làm rõ peer identity:

```text
Notification Service                  Document Data API
    |                                      |
    |----- TLS handshake + client cert --->|
    |<---- Server certificate -------------|
    |                                      |
    | TLS verifies peer/key/identity       |
    |      (theo trust policy)             |
    |                                      |
    |------ Request + scoped grant ------->|
    |                                      |
    |                    Policy checks:    |
    |                    workload ID       |
    |                    action + audience |
    |                    tenant + resource |
    |                    state + TTL       |
    |                                      |
    |<----- Minimal DTO or DENY -----------|
```

**mTLS chứng minh danh tính peer theo cách verifier cấu hình**, không tự chứng minh user cuối hoặc quyền đọc một document. Nếu tất cả workload dùng cùng một client certificate hay service identity, mTLS không còn phân biệt được workload bị chiếm với workload được phép.

### 6.3. Không xác thực chỉ bằng “certificate hợp lệ dưới một CA”

CA có thể phát hành chứng thư cho hàng trăm service. Data API phải quyết định **đúng workload nào** có quyền gọi `document:read-for-preview`, không chỉ `certificateSignedByInternalCA == true`.

Identity thường có các thuộc tính như service/workload ID, trust domain, namespace hoặc môi trường; policy ràng buộc chúng với **destination và action**. Không cho staging workload tự được chấp nhận ở production chỉ vì cả hai có trust anchor liên quan.

### 6.4. TLS termination là boundary, không phải biến mất của rủi ro

```text
Client --TLS--> Gateway --mTLS hoặc TLS--> Service --TLS--> DB
                   |
                TLS kết thúc
                và có plaintext
```

Gateway, sidecar, proxy hoặc load balancer có thể giải mã rồi mã hóa lại traffic. Ở mỗi điểm:

- Thành phần nào thấy plaintext và credential?
- Ai cấu hình chứng thư, policy, log và route?
- Service phía sau nhận bằng chứng caller đã xác minh bằng cách nào?
- Có đoạn network nào từ proxy tới service **không được bảo vệ** nhưng vượt trust boundary không?
- Proxy có được phép sửa hoặc tạo header identity không?

Không gọi một hệ thống “end-to-end encrypted” nếu có thành phần trung gian được phép giải mã nội dung rồi đưa sang nơi khác. Có thể bảo vệ từng hop đúng thiết kế nhưng phải mô tả **đúng ranh giới plaintext**.

### 6.5. Tắt kiểm chứng TLS là fail-open

Những workaround như `rejectUnauthorized: false`, `verify=False`, bỏ hostname validation hoặc mặc định tin mọi chứng thư nội bộ sẽ làm yếu vai trò TLS. Nếu certificate rotation gây lỗi, hãy sửa trust chain, SAN, clock, routing hoặc policy theo quy trình; không tạo ngoại lệ vô thời hạn.

## 7. Identity-based authorization tại service nhận

Sau khi xác thực peer, service cần quyết định **có chấp nhận hành động cụ thể** hay không.

### 7.1. Phân biệt caller workload và actor người dùng

| Thuộc tính | Nguồn đáng tin phù hợp | Cảnh báo |
| --- | --- | --- |
| `workloadId` | mTLS/client certificate hoặc workload token đã verify | Không đọc từ header bên ngoài |
| `actorId` | End-user token/session/ủy nhiệm đã verify | Không nhận từ JSON body hoặc query param |
| `tenantId` | Membership/grant/resource ownership được xác minh | Không tin tenant do caller tự đặt |
| `audience` | Access token/grant đúng API và profile | Không chấp nhận token của service khác |
| `action` | Endpoint và policy use case | Không để caller tự chọn `admin` |
| `resourceId` | Input đã validate rồi đối chiếu DB/ACL | ID đúng cú pháp chưa phải quyền |
| `jobId` | Job record/grant do issuer có thẩm quyền cấp | Job ID không phải bearer proof mặc định |

Một bên nhận thường cần kiểm **workload identity và end-user/job delegation** nếu thao tác xuất phát từ user. Không đưa full user session token qua mọi worker nếu có thể phát grant hẹp cho job cụ thể.

### 7.2. Ví dụ quyền bị bỏ sót

```ts
// KHÔNG AN TOÀN: bất kỳ caller nào trong subnet đều được truy vấn.
async function internalGetDocument(req: Request) {
  const tenantId = String(req.query.tenantId);
  const documentId = String(req.params.documentId);
  return documentsRepository.findAny({ tenantId, documentId });
}
```

Kể cả có NetworkPolicy chỉ cho một số pod kết nối, bất kỳ pod được cấp kết nối nào bị chiếm có thể **tự khai tenant** hoặc dùng identity của nó cho hành động chưa được phép.

### 7.3. Pattern có quyền được xác minh

```ts
// Pseudocode: VerifiedCaller và VerifiedJobGrant PHẢI được tạo từ
// middleware/issuer chuẩn đã xác minh cryptography, profile và policy.
type VerifiedCaller = {
  workloadId: string;
  environment: "prod" | "staging";
};

type VerifiedJobGrant = {
  grantId: string;
  jobId: string;
  audience: "documents-data-api-prod";
  subject: string;
  action: "document:read-for-preview";
  tenantId: string;
  documentId: string;
  expiresAtMs: number;
};

async function readForPreview(
  caller: VerifiedCaller,
  rawGrant: string,
  requestedDocumentId: string
): Promise<PreviewDocumentDto> {
  if (caller.environment !== "prod" ||
      caller.workloadId !== "pdf-preview-worker-prod") {
    throw new ForbiddenError();
  }

  const grant: VerifiedJobGrant =
    await trustedGrantVerifier.verify(rawGrant, {
      issuer: "approved-job-grant-service",
      audience: "documents-data-api-prod",
      tokenType: "preview-job-grant"
    });

  if (grant.subject !== caller.workloadId ||
      grant.action !== "document:read-for-preview" ||
      grant.documentId !== requestedDocumentId ||
      !grant.tenantId ||
      Date.now() >= grant.expiresAtMs) {
    throw new ForbiddenError();
  }

  // Revocation/job state phải được xác minh theo chính sách.
  const active = await jobPolicy.isActiveForWorker(
    grant.grantId, grant.jobId, caller.workloadId
  );
  if (!active) {
    throw new ForbiddenError();
  }

  // Repository ràng buộc scope và trạng thái lúc đọc.
  const doc = await scopedDocuments.readPreviewable({
    tenantId: grant.tenantId,
    documentId: grant.documentId
  });
  if (!doc) {
    throw new NotFoundOrForbiddenError();
  }
  return previewDtoMapper.allowlistedView(doc);
}
```

Đoạn mã mô tả trách nhiệm, **không phải một verifier hoàn chỉnh**. Phải dùng thư viện/giao thức phù hợp để xác minh key, signature, issuer, audience, token type, thời gian và chống nhầm loại token. Các type có tên `Verified...` không phải bảo đảm nếu được tạo từ input chưa xác minh.

### 7.4. Scoped query tại nơi giữ dữ liệu

```sql
SELECT document_id, title, content_for_preview
FROM documents
WHERE tenant_id = :verified_grant_tenant_id
  AND document_id = :verified_grant_document_id
  AND status = 'previewable'
LIMIT 1;
```

Nếu quyền đọc còn phụ thuộc ACL, owner, sensitivity label hoặc thời điểm thu hồi, phải đánh giá các điều kiện đó. **Tenant predicate cần thiết trong nhiều hệ thống nhưng không thay mọi policy tài nguyên.**

### 7.5. DB role và service account độc lập với application code

Query đúng scope giúp ngăn một số lỗi logic. Nhưng nếu Preview Worker có database admin credential, RCE có thể bỏ qua Data API. Dùng service account/DB role giới hạn, không mount secret hoặc IAM quyền cao vào worker chỉ cần gọi `read-for-preview`.

Nếu modules cùng process và chia sẻ credential DB rộng, một interface TypeScript đẹp không tự tạo **isolation độc lập trước RCE**. Nên phân biệt phòng lỗi code và phòng thủ khi component đã bị chiếm.

## 8. Gateway, reverse proxy và forwarded headers

Một lỗi phổ biến là Gateway xác thực user rồi đặt `X-User-Id`/`X-Tenant-Id`, còn service phía sau nhận mọi header như bằng chứng vì “chỉ có Gateway gọi được”.

### 8.1. Header giả mạo từ client

```http
GET /internal/documents/doc-901 HTTP/1.1
Host: documents.internal.example.invalid
X-User-Id: system-admin
X-Tenant-Id: tenant-B
X-Role: owner
X-Forwarded-For: 10.0.0.1
```

Các header trên **chỉ là chuỗi** trừ khi được xử lý theo cơ chế nguồn tin cậy cụ thể. Caller có thể tự gửi chúng từ Internet hoặc từ workload nội bộ bị chiếm. `X-Forwarded-For` và “IP trông nội bộ” không là bằng chứng AuthZ.

### 8.2. Khi dùng identity headers hợp lệ

Có thể cho Gateway đưa identity context đã được xác minh sang backend nếu:

1. Gateway **loại bỏ/ghi đè** các identity headers do client gửi.
2. Backend chỉ nhận đường giao tiếp từ các proxy/gateway được xác thực và áp dụng policy mạng.
3. Không có ingress hoặc route khác cho phép caller tự đặt header rồi tới backend.
4. Nếu qua nhiều proxy, có cấu hình trusted hops/forwarded chain được kiểm thử.
5. Backend vẫn kiểm **action, resource, tenant** của request, không coi identity đã xác minh là quyền vô hạn.
6. Context cần chống giả mạo khi đi qua boundary thích hợp; token/claims ký bởi issuer được tin có thể là một phương án.
7. Ghi audit actor từ nguồn đã verify, không chỉ log header client tự khai.

Nếu có đường gọi service trực tiếp từ worker, backend phải có cách xác minh workload/grant của worker; không được tin header như Gateway.

### 8.3. Gateway không thay thế bảo vệ endpoint

Khi thay topology (service mesh, load balancer mới, blue/green deployment), một đường mới có thể bỏ qua Gateway. Tests nên thử **direct service request** từ identity không được phép và xác nhận bị từ chối, kể cả khi source IP nằm trong VPC.

## 9. Network segmentation: ít đường đi hơn, nhưng không thay AuthZ

Firewall, cloud security group, Kubernetes NetworkPolicy, subnet ACL và service mesh routing là các công cụ **giảm reachability**. Chúng giúp một worker bị chiếm khó kết nối tới database, secret manager hoặc Admin API không thuộc nhiệm vụ.

### 9.1. Policy theo vai trò workload

Ví dụ Documents API có thể cần:

- Ingress từ Gateway đã được duyệt trên port ứng dụng.
- Egress đến Data API, broker và một vài service theo hợp đồng.
- DNS resolution theo cấu hình cluster.
- Không cần kết nối trực tiếp tới IAM admin API, metadata endpoint, backup storage hoặc Internet mở rộng.

Trong khi đó, PDF Preview Worker cần Data API, Job Service và object storage có scope; nó **không cần gọi Admin API hoặc đọc backup**.

| Workload | Ingress cần | Egress cần | Cấm theo nhiệm vụ |
| --- | --- | --- | --- |
| Gateway | Client qua entry point đã bảo vệ | Public API đã duyệt | DB, KMS admin, backup |
| Documents API | Gateway/service caller có policy | Scoped DB/Data API, broker, key operation cần thiết | Control-plane IAM admin không cần thiết |
| Preview Worker | Job/broker hoặc luồng điều phối đã duyệt | Job/Data API, output store | DB admin, signing key raw, unrestricted egress |
| Notifications | Event/Job Service có quyền | Notification Data API, approved provider gateway | Documents DB, admin control plane |
| Analytics | Dataset/event projection được duyệt | Analytics store | Raw Documents DB theo mặc định |
| CI build | Source/dependency/artifact repo được duyệt | Artifact publish theo role build | Production DB secret/IAM modify |

### 9.2. Kubernetes NetworkPolicy minh họa

Ví dụ sau chọn **Documents API** trong namespace `documents` và chỉ cho **Gateway pod** từ namespace `edge` kết nối đến port 8443. Egress chỉ tới `data-api` cùng namespace trên port 8443 và DNS của cluster. Phải điều chỉnh selectors, namespace labels, port và DNS cho môi trường thực.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: documents-api-minimal-connectivity
  namespace: documents
spec:
  podSelector:
    matchLabels:
      app: documents-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8443
  egress:
    - to:
        - podSelector:
            matchLabels:
              app: data-api
      ports:
        - protocol: TCP
          port: 8443
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
```

**Giới hạn của ví dụ:**

- Policy có hiệu lực khi **CNI/network policy implementation hỗ trợ và cưỡng chế**. Không kết luận an toàn chỉ vì YAML đã apply.
- DNS labels và traffic path khác nhau tùy cluster; với NodeLocal DNSCache hoặc DNS qua cơ chế khác có thể cần rule phù hợp.
- Rule này không cấp egress tới broker/KMS/provider; nếu ứng dụng thực sự cần, bổ sung **đích/port tối thiểu được duyệt** thay vì mở mọi thứ.
- Kubernetes NetworkPolicy truyền thống chủ yếu diễn tả network peer/port, **không xác minh HTTP action, URL path, user, tenant, TLS certificate hay token audience**.
- Đánh giá các đường đặc biệt như node/hostNetwork, egress gateway và cách thực thi policy của CNI; không tự giả định mọi traffic tới node hoặc metadata đều bị chặn như traffic pod-to-pod.
- Policy chọn các pod trong namespace; nó không tự chặn workload ngoài tập được chọn hoặc những đường trực tiếp ngoài cluster.

### 9.3. Chỉ port 443 không phải mọi HTTPS đều được phép

Một rule egress cho `0.0.0.0/0:443` có thể được mô tả “chỉ HTTPS”, nhưng nếu worker bị RCE, nó vẫn có thể kết nối tới máy chủ ngoài trên port 443 và gửi dữ liệu.

Khi cần kiểm soát đích ở mức tên miền/URL/provider, cân nhắc egress gateway hoặc cơ chế cloud/CNI hỗ trợ FQDN/identity/policy, đồng thời kiểm tra DNS, redirects, SNI/hostname và proxy. Đừng suy luận lọc port là **lọc nội dung hoặc mục đích**.

### 9.4. Cần test kết nối bị chặn và được phép

- Gateway hợp lệ gọi Documents API qua TLS thành công.
- Pod không được phép trong cùng cluster gọi Documents API bị chặn ở network **hoặc** AuthN/AuthZ.
- Preview Worker thử mở connection tới Admin API/DB admin endpoint thất bại theo policy đã duyệt.
- Documents API vẫn resolve DNS và truy cập Data API cần thiết.
- Policy rollout không tự tạo lỗi khiến đội vận hành tắt toàn bộ kiểm soát.

Một network deny là bằng chứng tốt cho một đường; **endpoint vẫn phải từ chối request trái quyền nếu connection hợp lệ hoặc có đường khác**.

## 10. Private endpoint, peering và VPN: boundary vẫn còn

Cloud private endpoint/PrivateLink, VPC peering, dedicated interconnect và VPN có thể cho phép truy cập dịch vụ qua mạng riêng. Chúng không tự trao quyền dữ liệu hoặc xác nhận **ứng dụng nào** được phép thực hiện operation.

### 10.1. Ba lớp của một cloud private endpoint

1. **Network path:** route, endpoint, security group, DNS và gateway cho phép kết nối từ đâu?
2. **Service identity:** client xác thực **đúng service đích** bằng TLS, endpoint identity hoặc cơ chế provider?
3. **IAM/data authorization:** principal nào có quyền gọi API, sử dụng key, đọc bucket/object hoặc truy vấn database?

Một ứng dụng kết nối được tới object storage private endpoint vẫn phải bị từ chối `GetObject` nếu IAM/resource policy không cấp quyền. Nếu bucket cho phép mọi role trong account đọc dữ liệu, private endpoint không tự khắc phục được.

### 10.2. Peering không tạo một “đại trust domain”

Hai VPC/VNet được kết nối có thể thuộc hai nhóm, môi trường hoặc tổ chức khác nhau. Đừng coi tất cả địa chỉ ở network đã peering như cùng một danh tính.

Cần xác định:

- Route nào được phép qua peering?
- Source/destination và policy mạng trên cả hai phía?
- TLS peer identity và workload principal được kiểm tra ở đâu?
- Cloud IAM/cross-account role có điều kiện audience/external identity phù hợp không?
- Có thể lan truyền reachability đến mạng thứ ba ngoài dự kiến không?
- Nếu network connection còn hoạt động sau khi hợp đồng/hợp tác kết thúc, cách thu hồi thế nào?

### 10.3. VPN là điểm vào, không phải toàn quyền

VPN có thể xác thực người dùng hoặc thiết bị và cấp IP nội bộ. Sau khi kết nối:

- User vẫn cần quyền vào ứng dụng, repo, database cụ thể.
- Thiết bị có thể bị nhiễm mã độc sau khi xác thực VPN.
- Người dùng từ cùng dải IP không nên tự động nhận role admin.
- Tài khoản rời tổ chức cần bị thu hồi ở identity và tài nguyên, không chỉ xóa cấu hình VPN.

**Private connectivity giảm phơi lộ**, còn resource server phải bảo vệ tài sản ở lớp quyền ứng dụng.

## 11. DNS và service discovery: tìm thấy tên không chứng minh authority

Một tên như `payments.internal` hoặc `db.svc.cluster.local` là **đầu vào cho việc tìm endpoint**, không phải bằng chứng endpoint đáng tin.

### 11.1. Các cách thất bại

- Bản ghi DNS sai, stale hoặc bị thay đổi bởi người có quyền cấu hình.
- Service name trỏ tới pod mới chưa được cấp identity đúng.
- DNS search path khiến client resolve một tên không đúng mong đợi.
- Container dùng cấu hình DNS tùy chỉnh, bypass resolver/policy dự kiến.
- TLS client tắt hostname verification để gọi IP được resolve.
- Service discovery trả endpoint thuộc môi trường staging khi caller đang ở production.
- Internal name bị dùng làm điều kiện AuthZ kiểu `host.endsWith(".internal")`.

### 11.2. Kiểm chứng ở lớp kết nối

Quy trình hợp lý:

1. Service tìm endpoint qua discovery được cấu hình từ nguồn tin cậy.
2. Client thiết lập **kênh được bảo vệ** tới endpoint.
3. Xác minh **tên/identity của server** theo trust policy, không chỉ tin IP trả về.
4. Chỉ gửi credential có audience phù hợp với đích đã xác thực.
5. Bên nhận vẫn xác thực caller và phân quyền resource/action.
6. Khi đổi endpoint/route, đo drift và thử các trường hợp sai identity.

Một mạng có DNS nội bộ và TLS đúng vẫn phải bảo vệ chống **confused deputy** khi service bị yêu cầu gọi endpoint ngoài mục đích.

## 12. SSRF và metadata endpoints: đi vòng qua private network

**Server-Side Request Forgery (SSRF)** xuất hiện khi một service có quyền kết nối mạng thực hiện request tới đích do input ít tin cậy điều khiển. Đối thủ không cần kết nối trực tiếp vào private network; họ có thể lợi dụng server **đang ở trong private network** làm trung gian.

### 12.1. Ví dụ fetch URL tùy ý

```ts
// Phản ví dụ: attacker kiểm soát destination.
async function importFromUrl(inputUrl: string) {
  const response = await httpClient.get(inputUrl);
  return documentParser.parse(response.body);
}
```

Nếu server có quyền network tới admin endpoint, database HTTP gateway hoặc metadata service, một URL do client gửi có thể dẫn đến tài nguyên mà client ngoài Internet không thể tự gọi.

### 12.2. Điểm cần kiểm tra

| Phần | Rủi ro | Biện pháp có thể dùng |
| --- | --- | --- |
| Scheme | `file:` hoặc protocol không mong đợi | Chỉ cho scheme được duyệt |
| Hostname | Đích bị thay thành service nội bộ | Allowlist đích theo mục đích, egress gateway |
| DNS | DNS rebinding hoặc kết quả thay đổi giữa validate và connect | Kiểm tra địa chỉ cuối thực sự kết nối, policy tại egress |
| IP | Loopback, private/link-local/metadata IPv4 hoặc IPv6 | Kiểm soát network/IP cả hai họ địa chỉ theo policy |
| Port | Gọi port quản trị thay vì provider API | Allowlist port/service |
| Redirect | URL bên ngoài redirect vào đích cấm | Tắt redirect hoặc kiểm tra **mọi hop** |
| Credential/header | Token dành cho host A bị gửi sang host B | Chỉ gắn credential sau xác minh đúng audience/đích |
| Response | Tệp lớn, nén bom hoặc parser độc hại | Size/time limits, sandbox và content validation |
| Proxy | HTTP proxy dùng routing khác với phép kiểm | Policy tại connection/egress thực tế |

Không dùng so sánh đơn giản như `url.startsWith("https://trusted.example")` vì cách parse hostname, user info, encoding, redirect và DNS có thể làm kết quả khác dự kiến.

### 12.3. Cloud metadata endpoint không phải dữ liệu công khai

Nhiều môi trường cung cấp instance/workload metadata qua endpoint đặc biệt; một số endpoint hoặc flow có thể cung cấp thông tin danh tính/credential tùy nền tảng và cấu hình. Cần:

- Không cho service không cần thiết gọi metadata endpoint.
- Dùng cơ chế bảo vệ metadata **được provider hỗ trợ** và cập nhật theo môi trường; không giả định một quy tắc IP áp dụng cho mọi cloud.
- Giới hạn IAM role gắn với instance/workload; credential bị lấy từ metadata phải có quyền tối thiểu.
- Thiết kế egress/network/isolation để SSRF khó tiếp cận endpoints nội bộ.
- Không cho một fetcher tự do nhận URL rồi gửi kết quả tới user.

Chỉ đổi metadata endpoint sang phiên bản có token hoặc hạn chế hop **không thay** việc sửa SSRF và giới hạn quyền cloud role.

### 12.4. Dùng resource ID thay URL khi có thể

Thay vì nhận `sourceUrl` tùy ý, Document Service có thể nhận `uploadId` hoặc `documentId` đã được phân quyền, rồi dùng object key **do server sinh** để đọc storage đã duyệt.

Worker không cần egress Internet hoặc quyền metadata service. Với use case bắt buộc lấy URL từ bên ngoài, tách fetcher quyền hẹp/sandbox và giới hạn destination/output theo hợp đồng.

## 13. Egress và phòng ngừa exfiltration

Nếu một workload bị chiếm có thể đọc dữ liệu nhạy cảm hợp lệ và gửi outbound HTTPS tùy ý, private network chỉ giảm **đường inbound**, không chặn toàn bộ nguy cơ mất dữ liệu.

### 13.1. Tách egress theo nhiệm vụ

```mermaid
flowchart LR
    PREVIEW["Preview Worker<br/>không cần Internet"]
    DATA["Scoped Data API"]
    OBJ["Approved Output Store"]
    GATE["Controlled Egress Gateway<br/>identity + destination policy"]
    PROVIDER["Approved Provider"]
    ATTACK["Đích ngoài chưa duyệt"]

    PREVIEW -->|"job grant"| DATA
    PREVIEW -->|"write đúng object"| OBJ
    GATE -->|"approved payload"| PROVIDER
    PREVIEW -. "DENY" .-> ATTACK
    PREVIEW -. "Không cần direct provider access" .-> GATE
```

Đây là sơ đồ mục tiêu, không phải lời khẳng định chỉ cần vẽ đường DENY là network đã chặn được. Cần enforcement bằng IAM/egress policy/route/proxy thực tế và negative tests.

### 13.2. Không có egress tùy ý vẫn có đường lộ

Một worker có thể gửi dữ liệu qua:

- Provider được allow, nhưng endpoint/recipient hoặc payload bị điều khiển.
- Queue/event topic mà nhiều consumer đọc được.
- Log/trace agent gửi telemetry ra ngoài.
- Object store có quyền ghi vào bucket/public object.
- DNS requests hoặc protocol được cho phép nhưng sử dụng sai mục đích.
- Internal service có quyền egress rộng hơn, trở thành **confused deputy**.

Vì vậy phải kiểm cả **recipient authorization, payload allowlist, destination, quota và audit**. Network deny là một lớp, không thay application-level egress controls.

### 13.3. Egress gateway cũng là nơi chứa quyền

Một egress proxy có thể có credential/provider API key, quyền route hoặc visibility plaintext. Nó phải được giới hạn:

1. Caller identity được xác minh.
2. Chỉ các method/operation được duyệt, không biến thành open proxy.
3. Destination theo nguồn tin cậy; quản lý redirect/DNS/IP.
4. Payload theo schema/use case, bỏ thông tin dư.
5. Quota, timeout, retry/idempotency và logging không chứa bí mật.
6. Runtime workload không tự sửa policy proxy hoặc danh sách đích.

Nếu proxy chỉ kiểm hostname nhưng cho caller chọn payload và URL path bất kỳ, nó có thể chưa đủ ngăn lộ dữ liệu qua một provider có endpoint upload tùy ý.

## 14. Service mesh: identity và policy không được “auto an toàn”

Service mesh có thể giúp mTLS, chứng thư workload, traffic policy và telemetry giữa các service. Nhưng **triển khai mesh không mặc định giải quyết authorization** nếu cấu hình cho phép mọi workload kết nối/gọi mọi method.

### 14.1. Câu hỏi khi dùng mesh

- Traffic nào thực sự **đi qua proxy** và được mesh bảo vệ? Có direct pod IP/hostNetwork/bypass không?
- mTLS đang ở mode nào: bắt buộc hay cho plaintext fallback?
- Chứng thư workload được phát theo identity gì; namespace/service account có khớp không?
- Peer policy có giới hạn đúng workloads, actions và routes không?
- Authorization policy dùng service identity, JWT claims hay kết hợp?
- Service data owner có tự kiểm resource-level AuthZ không?
- Khi sidecar không chạy, Pod hoặc service có fail-open không?
- Ai có quyền đổi mesh policy/control plane và phát chứng thư?
- Có bảo vệ plaintext/log/trace tại proxy không?

### 14.2. Lỗi thường gặp

Một mesh triển khai mTLS toàn cluster nhưng tất cả service trong trust domain được phép gọi `/admin/*`. Kết nối có thể được xác thực chính xác, song **cấp quyền vẫn quá rộng**.

Một lỗi khác là bảo vệ traffic tới Pod qua sidecar nhưng có route bypass nơi endpoint gốc không kiểm caller; khi cấu hình mesh thay đổi, ranh giới biến mất.

Thiết kế nên **không phụ thuộc duy nhất** vào một proxy nếu dữ liệu nhạy cảm có thể được truy cập qua đường khác; Data API kiểm resource/grant tại nơi nhận vẫn cần thiết.

### 14.3. Certificate automation có nghĩa là phải quản lý authority

Tự động cấp/xoay chứng thư là tốt, nhưng còn cần bảo vệ **issuer, registration/attestation của workload, trust domain và policy phát certificate**. Nếu một workload có thể đăng ký identity của Admin API, nó có thể đạt peer authentication bằng danh tính không thuộc mình.

**Không coi một chứng thư hợp lệ dưới CA nội bộ là bằng chứng mọi quyền.** Chứng thư giúp xác thực danh tính trong giới hạn chính sách; quyền nghiệp vụ do endpoint quyết định.

## 15. Queue và async communication cũng có trust boundary

Một message đi qua broker trong private subnet không phải lệnh có thẩm quyền chỉ vì nguồn địa chỉ là nội bộ. Message có thể được publish bởi nhiều producer, gửi lại, replay, sửa payload ở code khác hoặc tiêu thụ ở thời điểm quyền đã thay đổi.

### 15.1. Broker ACL khác quyền của job

Broker có thể xác minh identity của producer `document-api-prod`, cho publish topic `preview.requested`. Điều đó **không chứng minh** một message cụ thể đề nghị xem `doc-901` là job hợp lệ.

```json
{
  "eventType": "document.preview.requested.v1",
  "eventId": "evt-2001",
  "jobId": "job-901"
}
```

Consumer nên dùng `jobId` làm **tham chiếu** và xin thông tin job từ nguồn có thẩm quyền bằng workload identity riêng, rồi kiểm tenant, resource, action, expiry và status. Một job ID tự khai **không phải token quyền**.

### 15.2. Nguy cơ khi coi queue là “hệ thống nội bộ”

| Tình huống | Vấn đề | Kiểm soát cần có |
| --- | --- | --- |
| Consumer mới được subscribe mọi topic | Nhận dữ liệu không cần | Topic ACL, schema/payload tối thiểu |
| Producer staging được publish production | Giả event production | Identity/env separation, broker policy |
| Message mang `role: admin` | Worker tự tin quyền tự khai | Job/actor grant validation ở consumer |
| Message được replay | Xuất lại tài liệu hoặc trùng side effect | TTL/job state, idempotency, event ID |
| DLQ lưu toàn bộ payload | Copy dữ liệu nhạy cảm ra kho khác | Redaction, ACL, retention, audit |
| Producer dùng shared secret chung | Không truy vết producer nào gửi | Per-workload credential/identity |
| Broker unavailable | Consumer tự dùng DB admin để “chạy tạm” | Bounded retry/outbox, không fail-open |

### 15.3. Consumer thực thi complete mediation

Một message có schema đúng và producer được xác thực vẫn có thể yêu cầu tài nguyên đã bị thu hồi. Consumer cần kiểm **trạng thái hiện tại** hoặc chính sách snapshot/ủy nhiệm đã được phê duyệt trước khi đọc dữ liệu.

Không gửi full user access token qua queue nếu job không cần giữ nó. Nếu dùng delegated token/grant, token phải có audience, resource, scope, expiry và cách thu hồi phù hợp. Bảo vệ queue không thay data authorization.

## 16. Database, cache và object storage trong mạng riêng

Một database đặt trong private subnet **không tự an toàn** nếu nhiều workload dùng chung account có quyền đọc hoặc sửa mọi dữ liệu.

### 16.1. Shared DB credential làm mất ranh giới

```text
Notification Service ---+
Preview Worker ---------+---- DB_USER=app_shared ----> Documents DB
Analytics ---------------+       SELECT all tenants
Document API ------------+       UPDATE all documents
```

Ngay cả khi firewall chỉ cho các service nội bộ kết nối, mọi process nắm `app_shared` có cùng năng lực ở DB. Một Notification Service bị RCE có thể trở thành đường đọc toàn bộ hợp đồng; Source IP “nội bộ” không giảm phạm vi SQL mà account được phép.

Hướng tốt hơn:

- **Data owner API** kiểm action/resource/tenant cho consumer.
- DB account của Document Service có quyền cần thiết, không mặc định superuser.
- Nếu cần workload truy vấn DB trực tiếp, cấp **role/schema/view riêng**, giới hạn truy vấn và audit phù hợp.
- **Row-Level Security** có thể bổ sung nếu DB hỗ trợ, với lưu ý bypass roles, connection context và cách thiết lập tenant context.
- Không để token/DB password trong queue hoặc HTTP response; kiểm soát secret mounts.

### 16.2. RLS vẫn có giả định cần kiểm tra

Nếu connection pool dùng một DB role có thể tự đặt `tenant_id` tùy ý và chạy SQL không bị giới hạn, một process bị RCE có thể đổi tenant context. Bảo vệ mạnh hơn có thể cần data service thực thi quyền độc lập, role theo tenant hoặc thiết kế dùng các phép kiểm soát DB phù hợp.

**RLS không thay thế threat model về credential và context.** Hãy thử truy vấn trái tenant bằng chính identity/DB role thực tế, không chỉ đọc câu SQL mẫu.

### 16.3. Cache ở private subnet vẫn có thể phục vụ sai người

Cache key `document:<id>` không đủ nếu ID hoặc ACL phụ thuộc tenant/user. Một kết quả được phép cho user A có thể được trả cho user B nếu cache chia sẻ không phân quyền.

```ts
// Phản ví dụ: cache không chứa phạm vi quyền.
const unsafeCacheKey = "document:" + documentId;

// Giảm nhầm tenant, nhưng vẫn cần xử lý ACL theo user.
const scopedCacheKey =
  "tenant:" + verifiedPrincipal.tenantId +
  ":document:" + documentId;
```

Trong hệ thống nhiều ACL, phải kiểm quyền tại nơi phát response hoặc dùng cache segmentation/policy version/invalidation phù hợp. Một cache “nội bộ” không có nghĩa mọi consumer của cache đều cùng quyền.

### 16.4. Object storage private không thay object authorization

Một bucket chỉ có private endpoint vẫn có thể lộ dữ liệu nếu worker có quyền `GetObject` trên mọi prefix hoặc có thể tạo signed URL cho object của tenant khác.

Storage owner phải kiểm **object key/path do server cấp, action, workload identity, job grant, thời hạn và quyền recipient**. Một signed URL là bearer capability, không nên log/forward rộng. Nếu revoke user permission, phải biết signed URL tồn tại bao lâu và có cần gateway recheck hay không.

## 17. Identity và token đi qua nhiều hop

Chuỗi điển hình:

```text
User → Gateway → Documents API → Job Service → Worker → Data API
```

Một lỗi thiết kế là chuyển tiếp nguyên access token của user qua mọi service, hoặc cho service trung gian tự tạo header `X-User-Id` và tin rằng các hop phía sau sẽ tự suy ra quyền.

### 17.1. Bằng chứng theo từng hop

| Hop | Xác thực cái gì? | Phân quyền cái gì? |
| --- | --- | --- |
| User → Gateway | User session/access token đúng client/API | Được gọi entry point |
| Gateway → Documents | Gateway/forwarded context đã verify | Resource-level policy tại Documents |
| Documents → Job Service | Documents workload identity + actor context | Được tạo job cho đúng resource |
| Job Service → Worker | Workload nhận job/lease | Job đang hợp lệ, loại công việc được phép |
| Worker → Data API | Worker identity + delegated job grant | Action, tenant, document, expiry, revocation |
| Data API → DB | DB role/access policy | Query scope và dữ liệu phù hợp |

**Không dùng một token duy nhất cho mọi audience** nếu những service có quyền khác nhau. Access token đúng issuer nhưng dành cho Documents API không tự hợp lệ tại Admin API.

### 17.2. Không nhầm ID token với access token

Trong OIDC, ID token phục vụ client nhận bằng chứng về phiên xác thực, không tự là token cho mọi resource server. API cần **loại token và profile xác minh đúng use case**, issuer, audience, signature/key và các ràng buộc thời gian/quyền phù hợp.

Một token được ký đúng nhưng có `aud=web-client` hoặc `aud=other-api` phải bị từ chối khi dùng ở Data API nếu policy yêu cầu audience khác.

### 17.3. Delegation thay cho “chạy dưới quyền admin”

Thay vì worker nhận credential admin của Document Service, Job Service có thể cấp **grant hẹp**: `subject=pdf-preview-worker-prod`, `aud=document-data-api-prod`, `action=read-for-preview`, `resource=tenant-A/doc-901`, `expiresAt`, `jobId`.

Verifier ở Data API phải kiểm grant theo **nguồn đáng tin và trạng thái**. Không tin một JSON object tự khai có cùng field; phải có bằng chứng xác thực và policy issuer.

### 17.4. Truy vết actor và executor

Audit nên phân biệt:

- **Actor**: user/process khởi tạo yêu cầu.
- **Executor**: workload thực thi trên hệ thống.
- **Issuer**: bên cấp grant hoặc credential.
- **Resource/action**: tài liệu và tác vụ.
- **Decision/outcome**: được cấp quyền hay từ chối, thao tác thành công hay thất bại.

Nếu mọi request DB đều ghi `user=app_shared`, tổ chức có thể thiếu thông tin về actor cuối. Truy vết không yêu cầu đưa raw user token vào log; ghi các định danh đã xác minh và correlation có kiểm soát.

## 18. Certificate, credential và quyền cần vòng đời

Giao tiếp bảo mật cần vận hành lâu dài: tự động xoay khóa/chứng thư, cập nhật policy, thu hồi workload và xử lý sự cố khi issuer bị chiếm.

### 18.1. Những thay đổi có thể làm yếu boundary

| Thay đổi | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Root/intermediate CA mới | Tin thêm workload ngoài dự kiến | Review trust anchor, constraints, identity mapping |
| Service đổi tên/namespace | Policy mới cho phép cả identity cũ và mới vô hạn | Migration, deprecate, test chặn identity cũ |
| Certificate hết hạn | Mất kết nối và đội vận hành tắt verify | Rotation có kế hoạch, alert expiry |
| Workload token lộ | Đối thủ dùng quyền service | Credential TTL hẹp, revoke, audit, blast-radius limits |
| Issuer JWKS đổi khóa | Token mới không xác minh được nếu cache cũ | Refresh có kiểm soát, không chấp nhận unknown key vô điều kiện |
| Role/IAM bị mở rộng | Consumer có quyền DB/KMS/metadata mới | Policy-as-code, review, drift detection |
| Proxy/mesh policy đổi | Xuất hiện đường plaintext hoặc bypass | Test traffic thật và staged rollout |
| User/job bị thu hồi | Token/grant còn hạn có thể tiếp tục | Revocation semantics, TTL và resource recheck |

### 18.2. Rotation khác thu hồi

- **Rotation** thay khóa/chứng thư/credential theo kế hoạch, có thể có thời gian overlap.
- **Revocation** làm credential không còn được verifier/resource server chấp nhận.
- **Trust removal** bỏ issuer/CA/role khỏi quan hệ tin cậy, có thể ảnh hưởng nhiều service.

Xóa secret khỏi vault không bảo đảm bản sao bị lấy trộm ngừng hoạt động nếu đích vẫn chấp nhận credential cũ. Thu hồi cần được thực hiện **ở nơi quyết định quyền**.

### 18.3. Quản lý TLS khi service bị lỗi

Khi chứng thư không hợp lệ hoặc hostname mismatch, hệ thống không nên:

```ts
// Phản ví dụ: tắt kiểm tra certificate để vượt outage.
const unsafeTlsOptions = {
  rejectUnauthorized: false
};
```

Hãy phân loại lỗi chain/SAN/time/key/trust store, sửa issuer/registration/rotation hoặc rollback cấu hình đúng quy trình. Hành vi fail-secure cần được test trong staging để không có áp lực “tắt bảo mật cho chạy”.

### 18.4. Quyền sửa policy khác quyền dùng service

Runtime workload thường không cần quyền:

- Thêm issuer/root CA vào trust store.
- Gắn role `admin` cho service account.
- Tắt mTLS/NetworkPolicy.
- Đổi KMS key policy hoặc xuất private key.
- Xóa audit logs hoặc sửa retention.

Quyền quản trị control plane phải được tách theo **separation of duties**, với phê duyệt/audit phù hợp. Nếu worker bị RCE có thể sửa policy bảo vệ chính nó, các ranh giới sẽ mất hiệu lực.

## 19. Fail securely khi network, identity hoặc policy lỗi

| Lỗi | Hành vi bảo vệ | Phản ví dụ fail-open |
| --- | --- | --- |
| TLS certificate không hợp lệ | Không thiết lập kết nối tới peer chưa xác minh | Tắt certificate verification |
| Service identity không xác minh được | Không cấp dữ liệu hoặc hành động nhạy cảm | Cho phép vì IP private |
| Token sai audience hoặc hết hạn | Từ chối theo profile/token policy | Bỏ kiểm audience ở internal API |
| Job grant/policy timeout | Không cấp quyền đọc mới thiếu chứng cứ | Chạy với `admin` hoặc tin `tenantId` payload |
| NetworkPolicy quá chặt | Điều chỉnh policy với review, phục hồi connectivity cần thiết | Mở tất cả ingress/egress vô thời hạn |
| DNS/service discovery lỗi | Retry giới hạn hoặc lỗi rõ | Tự động gọi host/IP khác không được xác thực |
| Metadata/service credential lỗi | Từ chối hoặc xử lý fallback đã được duyệt | Dùng hardcoded cloud root key |
| Broker unavailable | Dùng outbox/bounded retry nếu thiết kế hỗ trợ | Gửi raw document qua endpoint không có AuthZ |
| Data API không sẵn sàng | Trả lỗi hoặc trì hoãn job | Preview Worker đọc DB trực tiếp bằng admin key |
| Audit bắt buộc unavailable | Theo policy: từ chối thao tác đặc biệt hoặc log bền vững dự phòng đã duyệt | Khẳng định đã có audit trong khi chưa ghi được |
| Cache stale | Kiểm lại quyền hoặc không phát response nhạy cảm | Trả bản cache global cho mọi user |
| Egress gateway lỗi | Không chuyển sang direct arbitrary Internet egress | Mở `0.0.0.0/0` và bỏ destination controls |

**Fail securely không có nghĩa mọi tính năng phải ngừng.** Những hoạt động public hoặc không phụ thuộc ranh giới đang lỗi có thể tiếp tục. Nhưng khi một quyết định yêu cầu bằng chứng quyền, thiếu bằng chứng **không được biến thành ALLOW**.

### 19.1. Availability và retry vẫn cần thiết

Có thể dùng timeout, exponential backoff, circuit breaker, health checks và idempotency. Tuy nhiên:

- Không retry AuthZ denial bằng credential quản trị.
- Không retry vô hạn làm cạn worker/DB.
- Không log raw user data để chẩn đoán mọi lần retry.
- Không đồng nhất `timeout` với `permission granted`.
- Khi policy service fallback sang cache, phải có TTL, key/scope, invalidation và mức stale được phê duyệt.

### 19.2. Không mở quyền để “giảm latency”

Một đội có thể bỏ kiểm tra resource-level authorization vì mỗi request nội bộ làm tăng độ trễ. Thay vì vậy, cân nhắc **index/query có scope, policy cache ngắn hạn có kiểm soát, job grant đủ cụ thể, batching theo quyền và việc đặt policy enforcement gần dữ liệu**.

Hiệu năng là yêu cầu chính đáng, nhưng không hợp lệ để thay kiểm soát tài nguyên bằng “mọi request đến từ VPC đều tin được”.

## 20. Observability cho giao tiếp và ranh giới tin cậy

Giám sát cần giúp phát hiện **đường kết nối trái nhiệm vụ, quyền bị từ chối và trust drift**, không biến logs thành kho credential hoặc dữ liệu nhạy cảm.

### 20.1. Những tín hiệu đáng theo dõi

| Tín hiệu | Điều gợi ý |
| --- | --- |
| Workload cố gọi endpoint không thuộc allowlist | Lateral movement, lỗi cấu hình hoặc dependency mới |
| mTLS peer identity mismatch | Chứng thư sai, giả mạo hoặc sai trust domain |
| Token sai issuer/audience/type | Nhầm token, replay hoặc cố nâng quyền |
| Nhiều AuthZ deny cho resource/tenant khác | Dò tài nguyên, lạm dụng job hoặc bug |
| Worker yêu cầu grant cho quá nhiều document | Quyền bị lạm dụng hoặc scope job quá rộng |
| Egress tới host mới hoặc volume bất thường | Có thể exfiltration hoặc tích hợp chưa review |
| DNS lookup bất thường từ worker | Cần điều tra SSRF/exfiltration hoặc cấu hình |
| NetworkPolicy/IAM bị nới | Drift khỏi trust baseline |
| Retry/error spike khi cert rotation | Trục trặc vận hành có nguy cơ dẫn đến fail-open |
| Admin API được caller chưa từng thấy gọi | Có thể là thay đổi quyền hoặc lateral movement |

### 20.2. Audit không ghi raw secret

```json
{
  "event": "data_api.authorization",
  "requestId": "req-123",
  "actorId": "verified-actor-if-present",
  "workloadId": "pdf-preview-worker-prod",
  "action": "document:read-for-preview",
  "tenantId": "tenant-A",
  "resourceId": "doc-901",
  "decision": "DENY",
  "reason": "GRANT_SCOPE_MISMATCH"
}
```

Metadata này vẫn cần được bảo vệ và có thể nhạy cảm; tùy chính sách cần giới hạn field, retention, masking và quyền đọc. Không log access token, private key, signed URL hoặc raw document body trong trace span để “điều tra thuận tiện”.

### 20.3. Ghi đúng người thực thi và quyết định

Một proxy có thể log request đến nhưng **không biết quyền trên document**. Data API có thể log decision nhưng không biết user khởi tạo nếu delegation không được truyền/ghi đúng. Thiết kế audit phải nối actor, workload, grant, action, resource và outcome mà không tin correlation ID do client tự khai như bằng chứng quyền.

### 20.4. Trust drift cần kiểm theo trạng thái thực

So sánh:

1. **Approved baseline**: danh sách caller, port, issuer, audience, mTLS identity và AuthZ policy.
2. **Desired configuration**: manifest, IaC, mesh policy, DB roles và service identity.
3. **Actual configuration**: những đường gọi/permission thật sự có hiệu lực trong production.

Một file NetworkPolicy đúng trong repository không chứng minh CNI đã enforce hoặc mọi workload đã nhận policy. Một IAM manifest được review không chứng minh một key cũ đã bị thu hồi. **Kết hợp config inspection và request tests thực tế** trong phạm vi được phép.

## 21. Kiểm thử: caller cùng private network vẫn phải bị từ chối khi trái quyền

Kiểm thử đúng cần xác minh **hai lớp độc lập**:

1. Những đường network không cần thiết không kết nối được.
2. Những request **có kết nối hợp lệ** nhưng thiếu danh tính, audience, grant hoặc quyền tài nguyên vẫn bị endpoint từ chối.

Chỉ test Gateway từ Internet không đủ. Hãy test từ một pod/workload có quyền network **thực tế tương đương** với Preview Worker bị chiếm trong môi trường thử nghiệm được ủy quyền.

### 21.1. Ma trận negative tests

| Kiểm thử | Thao tác thử trong môi trường được phép | Kết quả mong đợi |
| --- | --- | --- |
| **Source IP** | Request từ private IP nhưng không có identity | Endpoint từ chối request riêng tư |
| **Header spoofing** | Gửi `X-User-Id: admin`/`X-Tenant-Id` trực tiếp | Không được dùng làm bằng chứng quyền |
| **Gateway bypass** | Gọi backend trực tiếp không qua Gateway bằng workload không có quyền | Network hoặc AuthN/AuthZ từ chối |
| **mTLS client** | Workload sai identity trình cert hợp lệ dưới CA chung | Policy từ chối action/resource |
| **TLS server** | Chứng thư server sai SAN/hostname dù CA hợp lệ | TLS client không tiếp tục request |
| **TLS downgrade** | Kết nối plaintext đến route chỉ cho TLS | Route từ chối |
| **Token issuer** | Token từ staging gửi Data API production | Bị từ chối |
| **Token audience** | Token `aud=documents-api` gửi Admin API | Bị từ chối |
| **Token type** | ID token dùng như access token | Bị từ chối theo profile resource server |
| **Tenant scope** | Worker tenant A yêu cầu `doc-B` thuộc tenant B | Data API/DB không trả dữ liệu |
| **Wrong action** | Grant `preview:read` dùng để xóa/sửa document | Bị từ chối |
| **Expired job** | Worker dùng grant đã hết hạn/job bị hủy | Bị từ chối tại nơi nhận |
| **Replay** | Gửi cùng message nhiều lần | Không tạo bản xuất hoặc side effect trái chính sách |
| **Broker ACL** | Producer lạ publish topic nhạy cảm | Broker từ chối |
| **DB direct bypass** | Preview Worker thử kết nối/read Documents DB trực tiếp | Network/DB role từ chối |
| **Storage scope** | Worker ghi/đọc ngoài output prefix hoặc job | Object policy từ chối |
| **KMS/secret** | Worker gọi `GetSecretValue` hoặc key admin operation | IAM/Key Service từ chối |
| **Private endpoint** | Principal không có IAM permission gọi API cloud qua private endpoint | Service từ chối |
| **DNS redirect** | Fetched URL redirect tới private/admin endpoint | Fetcher/egress policy ngăn truy cập |
| **Metadata SSRF** | Fetched URL hướng tới metadata service | Network/fetcher kiểm soát đích và không phát credential |
| **Unexpected egress** | Worker gửi request tới host ngoài chưa duyệt trên port 443 | Egress policy từ chối |
| **Proxy hop** | Client tự gắn `X-Forwarded-For` và identity headers | Backend không nhận đó là identity đã verify |
| **Mesh bypass** | Thử đường kết nối không qua sidecar/proxy nếu topology cho phép | Vẫn bị bảo vệ ở endpoint/network theo policy |
| **Certificate rotation** | Dùng cert đã bị loại khỏi trust hợp lệ | Bị từ chối sau thời hạn policy |
| **Policy outage** | Job Policy Service không phản hồi | Không tự tạo quyết định `ALLOW` |
| **Audit tampering** | App runtime thử sửa/xóa audit event của mình | Audit store/IAM từ chối |
| **Trust drift** | Triển khai workload có egress/role mới chưa được duyệt | CI/admission/giám sát phát hiện |

### 21.2. Positive tests giữ nghiệp vụ hoạt động

Một hệ thống cấm hết mọi kết nối sẽ có nhiều negative tests xanh nhưng không phục vụ nhu cầu thực. Cần xác minh:

1. Gateway đúng identity gọi Documents API qua TLS, có user grant hợp lệ và nhận dữ liệu đúng quyền.
2. Preview Worker production có certificate/workload identity và job grant hợp lệ đọc được đúng `doc-901`, không cần DB admin credential.
3. Broker nhận event từ producer đúng ACL, worker xử lý một lần theo idempotency.
4. Documents API có thể gọi Data API và KMS đúng key/action; NetworkPolicy không chặn DNS cần thiết.
5. Certificate/role rotation theo kế hoạch không khiến hệ thống tự động tắt xác minh hoặc mất khả dụng ngoài cửa sổ được duyệt.
6. Egress gateway gửi yêu cầu provider đúng destination và payload tối thiểu; đích trái quyền bị chặn.

### 21.3. Tạo test chứng minh AuthZ ở nơi nhận

Ví dụ pseudocode TypeScript:

```ts
describe("Documents Data API boundary", () => {
  it("rejects private-network caller without job grant", async () => {
    const response = await testClientAs("preview-worker-prod")
      .get("/internal/preview/doc-901")
      .withoutJobGrant();

    expect(response.status).toBe(403);
    expect(response.body).not.toHaveProperty("content");
  });

  it("rejects cross-tenant resource despite valid mTLS", async () => {
    const grant = await fixtureGrant({
      tenantId: "tenant-A",
      documentId: "doc-901"
    });

    const response = await testClientAs("preview-worker-prod")
      .get("/internal/preview/doc-902")
      .withVerifiedFixtureGrant(grant);

    expect(response.status).toBe(403);
    expect(response.body).not.toHaveProperty("content");
  });
});
```

Đoạn mã chỉ diễn giải ý định test, chưa phải bộ test có thể chạy độc lập. Trong triển khai thật, phải cấp danh tính và grant qua **test issuer/mTLS setup có kiểm soát**, để không nhầm mock `VerifiedCaller` với việc AuthN đang hoạt động ở endpoint.

### 21.4. Test ở nơi thực thi, không chỉ mock

- **Unit test:** parser, mapping claim, policy logic, DTO và failure modes.
- **Integration test:** AuthN/mTLS middleware, service route, real DB role, broker ACL, IAM/storage policy trong sandbox.
- **End-to-end test:** User → Gateway → Document API → Queue → Worker → Data API → Object Store.
- **Runtime identity test:** Dùng workload identity thật hoặc identity test được ràng buộc chính sách tương đương để thử quyền được cấp/không cấp.
- **Drift test:** So sánh desired configuration với policy đang có hiệu lực và thử kết nối trái nhiệm vụ sau deploy.

Nếu chỉ mock `policy.canRead()` trả `false`, còn handler khác vẫn gọi DB trực tiếp, bộ test chưa bảo vệ được boundary.

### 21.5. Mutation tests có ý nghĩa

Trong môi trường thử nghiệm có quyền, tạm:

1. Bỏ kiểm tra token `aud` trong verifier.
2. Bỏ điều kiện `tenant_id` của repository.
3. Nới NetworkPolicy cho Preview Worker gọi Admin API.
4. Cho endpoint nhận raw `X-User-Id` từ client.
5. Bỏ kiểm tra `grant.documentId` khi đọc Data API.
6. Cho egress HTTPS tới host không được duyệt.

Ở mỗi thay đổi, **test hoặc policy gate phải phát hiện**. Nếu tất cả vẫn xanh, chưa có bằng chứng kiểm soát đúng điều kiện cần thiết.

Không thực hiện thử quét hoặc khai thác trên môi trường không được ủy quyền; dùng sandbox và dữ liệu synthetic cho các bài kiểm thử xâm phạm.

## 22. Quy trình review một đường giao tiếp mới

Trước khi thêm API call, queue subscription, network route, private endpoint hoặc VPC peering, nên trả lời:

1. **Purpose:** caller cần làm gì, trên dữ liệu/tài nguyên nào?
2. **Identity:** user, workload và endpoint được xác minh bằng cơ chế gì?
3. **Audience:** credential/grant có dành cho chính resource server này không?
4. **Authority:** Ai được cấp quyền hành động, ai có thể ủy nhiệm và giới hạn ủy nhiệm?
5. **Reachability:** Những source nào có thể mở kết nối; network policy có quá rộng không?
6. **Transport:** Kết nối TLS/mTLS được xác minh ở hop nào, nơi nào thấy plaintext?
7. **Endpoint AuthZ:** Caller được phép dùng action/resource/tenant nào? Điều kiện ở đâu?
8. **Data:** Payload có trường dư/secret, cần DTO, schema, size/quota hoặc replay control không?
9. **Egress:** Workload có thể gọi những đích nào khác nếu bị chiếm?
10. **Failure:** Khi DNS/PKI/IdP/Policy Service lỗi, có đường fallback mở quyền không?
11. **Lifecycle:** Cert/token/key/route được xoay và thu hồi ra sao?
12. **Audit:** Có thể truy actor, workload, job, resource, decision và kết quả mà không log token không?
13. **Drift:** Ai sửa policy, có gate/alert để biết đường mới được mở ngoài phê duyệt không?
14. **Evidence:** Negative tests, positive tests và runtime permission tests đã đạt?

### 22.1. Mẫu trust edge được review

```yaml
# Mẫu mô tả chính sách, KHÔNG phải định dạng cho một sản phẩm cụ thể.
communicationEdge:
  caller: pdf-preview-worker-prod
  destination: documents-data-api-prod
  purpose: read-approved-document-for-preview
  transport:
    requireTLS: true
    requireMutualAuthentication: true
  authorization:
    requiredAction: document:read-for-preview
    requireJobGrant: true
    grantAudience: documents-data-api-prod
    bindToTenantAndDocument: true
  network:
    allowedDestinationPort: 8443
    denyUnapprovedEgress: true
  data:
    allowedOutput: preview-document-dto
    noRawDBCredential: true
  failure:
    denyIfGrantUnverifiable: true
  audit:
    recordCallerAndJob: true
    neverLogToken: true
  owners:
    - documents-team
    - platform-security
```

Tệp này chỉ diễn đạt **ý định thiết kế**. Không coi YAML trên là một enforcement policy thực. Phải cụ thể hóa thành service authentication, AuthZ tại Data API, IAM, network/firewall, broker policy và kiểm thử tương ứng.

### 22.2. Phân biệt quyền tạo kết nối và quyền dùng dữ liệu

Một approver có thể đồng ý “Preview Worker được kết nối Data API trên port 8443” nhưng không đồng ý “Preview Worker được đọc mọi document”. Đó là **hai phê duyệt khác nhau** cần được phản ánh trong policy và test.

Nếu một team xin cho phép kết nối mới mà không nêu mục đích, tenant/resource và cách xác thực, review còn thiếu dữ liệu để đánh giá rủi ro.

## 23. Migration từ private-network allowlist sang bảo mật theo identity

Hệ thống lâu năm có thể phụ thuộc vào IP allowlist, shared service accounts và internal-only endpoints. Không cần thay mọi thứ trong một lần lớn, nhưng phải tránh giai đoạn chuyển tiếp tạo quyền rộng hơn.

### 23.1. Các giai đoạn

**Bước 1 — Inventory reachability.** Vẽ network graph: VPC, VPN, routes, firewall/security groups, Kubernetes namespaces, ingress/egress, mesh và private endpoints. Ghi rõ service nào thực sự kết nối nhau.

**Bước 2 — Vẽ trust graph.** Với từng cạnh, xác định caller identity, destination identity, user/delegation, token audience, resource AuthZ và owner.

**Bước 3 — Lập credential inventory.** Kiểm tra shared DB passwords, client certificates, signing keys, KMS roles, service accounts và secret mounts. Không cần đọc raw secret để biết danh mục, quyền và nơi sử dụng.

**Bước 4 — Ưu tiên đường có blast radius cao.** Ví dụ Preview Worker, file parser, CI runner hoặc Analytics có quyền DB/admin rộng; giảm quyền runtime trước khi thêm tính năng.

**Bước 5 — Bổ sung AuthN/AuthZ tại nơi nhận.** Thiết lập mTLS/workload identity hoặc token verifier phù hợp; yêu cầu grant theo action/tenant/resource; chặn header spoofing.

**Bước 6 — Chia quyền và thu hẹp network.** Tách DB role, broker ACL, workload service account và egress; chỉ mở port/đích cần, không dùng global allowlist theo toàn VPC.

**Bước 7 — Chuyển consumer.** Thay kết nối trực tiếp tới DB/admin bằng public owner API/job grants. Version contract; kiểm thử positive/negative paths trước rollout.

**Bước 8 — Xóa đường legacy.** Thu hồi shared credential, gỡ route bypass, tắt endpoint tin IP, áp dụng mTLS strict mode nơi phù hợp; không giữ exception vô hạn.

**Bước 9 — Kiểm chứng sau deploy.** Test actual IAM, mTLS, audience, network deny, service route và data/tenant policy bằng danh tính thực.

**Bước 10 — Vận hành và ứng cứu.** Theo dõi trust drift, certificate rotation, egress anomalies, policy failures, grant revocation và xử lý khi một workload bị chiếm.

### 23.2. Ưu tiên theo rủi ro

| Hạng mục | Mức ưu tiên gợi ý | Lý do |
| --- | --- | --- |
| Worker nhận file untrusted có DB admin | Rất cao | Một RCE có thể đọc dữ liệu rộng |
| Internal Admin API tin IP/subnet | Rất cao | Bất kỳ workload có reachability có thể gọi quyền cao |
| Gateway có header spoofing | Rất cao | Trộn danh tính client với principal đã xác thực |
| Egress Internet rộng từ PII worker | Cao | Dễ chuyển dữ liệu ra ngoài khi bị chiếm |
| Broker topic chứa full entity | Cao | Nhiều consumer/replay có thể nhận dữ liệu nhạy cảm |
| Internal TLS có cert rotation thủ công | Theo độ nhạy cảm/rủi ro | Outage dễ dẫn tới tắt xác minh |
| Một API internal chỉ trả thông tin công khai | Thường thấp hơn | Vẫn cần giới hạn abuse, nhưng ít tác động dữ liệu hơn |

Đây là **đánh giá mẫu**, không phải một mức rủi ro cố định. Xem loại dữ liệu, số tenant, quyền, đường vào và khả năng bị khai thác của hệ thống cụ thể.

### 23.3. Phương án fallback khi migration chưa hoàn tất

Nếu consumer chưa hỗ trợ mTLS hoặc grant mới, không nên cho nó tiếp tục dùng shared admin credential vô thời hạn. Tùy tình huống:

- Giới hạn nguồn kết nối và action qua gateway đã kiểm identity.
- Cấp service credential hẹp và có expiry trong giai đoạn chuyển tiếp.
- Tạo adapter tương thích, nhưng vẫn thực thi resource-level AuthZ.
- Ghi owner, deadline, monitoring và negative tests cho ngoại lệ.
- Dừng operation nhạy cảm nếu không thể cung cấp bằng chứng quyền.

**Không bật chung `allowAnyInternalCaller` để “đỡ mất thời gian di trú”.** Một ngoại lệ rộng có thể tồn tại lâu hơn toàn bộ kế hoạch.

## 24. Bài thực hành: PDF Worker trong private subnet bị chiếm

### 24.1. Kiến trúc hiện tại

```text
                      Internet
                         |
                    API Gateway
                         |
                 Documents API (VPC)
                  |              |
             Documents DB      Queue
                  ^              |
                  |              v
                  +--------- PDF Worker (private subnet)
                               |      |
                               |      +--> Object Storage
                               +----------> Public Internet 443

Các điều kiện hiện tại:
  1. Documents API /internal/* chỉ lọc source IP trong 10.0.0.0/8.
  2. Gateway forward X-User-Id/X-Tenant-Id nhưng không strip đầu vào.
  3. PDF Worker có service account dùng chung với Documents API.
  4. Shared DB role có SELECT/UPDATE mọi tenant.
  5. Service mesh bật mTLS nhưng mọi workload cert hợp lệ đều
     được gọi cả /internal/* và /admin/*.
  6. Worker xử lý URL/file user nhập bằng parser có nhiều dependency.
  7. Worker có egress tới 0.0.0.0/0 trên port 443.
  8. Queue payload gồm tenantId, documentId, role, outputPath.
  9. Signed URL có TTL 7 ngày, được ghi vào tracing.
 10. CI runner có quyền thay NetworkPolicy và đọc production secrets.
 11. Khi token/JWKS không xác minh được, API cho phép vì 'private IP'.
 12. Audit chỉ ghi source IP và database username=app_shared.
```

### 24.2. Nhiệm vụ

1. **Vẽ trust boundaries** và nêu ít nhất tám quan hệ được hệ thống tin sai hoặc tin quá rộng.
2. **Phân biệt network và identity:** chứng minh vì sao worker có private IP hoặc mTLS cert chưa được quyền xem tenant B.
3. **Thiết kế API mới:** chọn identity, token audience, job grant, resource/tenant scope và nơi thực thi quyền.
4. **Ngăn header spoofing:** xử lý Gateway, direct route và trusted proxies.
5. **Thiết kế network restrictions:** ingress/egress cho Worker, Documents API, DB, Key Service và Admin API.
6. **Chặn SSRF:** giới hạn URL/source, DNS, redirect, metadata endpoint và egress; ưu tiên resource ID.
7. **Tách credential:** bỏ shared DB role, cloud secrets, CI role và quyền sửa policy của runtime.
8. **Giảm sharing:** event/queue không mang raw entity, worker lấy dữ liệu theo job và tạo output object có TTL.
9. **Fail securely:** xác định phản ứng khi TLS, JWKS, Job Policy, DNS, broker hoặc object store lỗi.
10. **Test:** ít nhất mười negative tests và năm positive tests với identity/trust policy thật.
11. **Blast radius:** giả định Worker RCE, mô tả dữ liệu nào kẻ tấn công còn có thể truy cập và điểm kiểm soát độc lập nào giới hạn.
12. **Ghi ADR:** nêu lựa chọn, phương án thay thế, đánh đổi availability/latency và tiêu chí chấp nhận.

### 24.3. Gợi ý lời giải

**Các lỗi:** tin IP private; header identity không được strip; DB user chung; worker identity dùng chung; mesh mTLS không kèm AuthZ; URL/SSRF; egress 443 tùy ý; queue role/tenant tự khai; signed URL dài và log; CI có production secrets/policy edit; fail-open khi JWKS lỗi; audit không xác định actor.

**Luồng mục tiêu:** Gateway xác thực user, loại header giả, chuyển context đáng tin. Documents API kiểm quyền tạo job rồi chỉ enqueue job ID. Worker xác thực bằng identity của riêng nó, xin job grant hẹp. Data API kiểm scope/tenant/resource ở nơi nhận và DB query. Worker chỉ có quyền ghi đúng output object; private signing key do Key Service quản lý; egress hạn chế và SSRF defense-in-depth.

**Kiểm thử:** Workload nội bộ không có grant không đọc document; token sai audience hoặc issuer bị từ chối; gateway-bypass bị từ chối; staging cert không làm caller prod; worker không kết nối DB/admin/metadata/external host trái quyền; DLQ/log không chứa token; job replay không nhân đôi export; mTLS/identity/Cert rotation hoạt động với luồng hợp lệ.

**Rủi ro còn lại:** Worker bị RCE khi đang chạy **một job hợp lệ** vẫn có thể thấy dữ liệu của job đó và làm sai đầu ra trong phạm vi quyền được cấp; cần sandbox, quota, giám sát output, hạn chế mạng và revocation. Một issuer hoặc Job Service bị chiếm là điểm tập trung thẩm quyền, cần hardening và audit/approval độc lập.

## 25. Architecture Decision Record (ADR) mẫu

```text
ADR-094: Không dùng vị trí private network làm bằng chứng quyền

Bối cảnh:
- SaaS nhiều tenant dùng Gateway, Document API, Worker, queue, DB và KMS.
- Các service đặt trong VPC/private subnet, nhưng có danh tính,
  nhiệm vụ và mức độ tiếp xúc input không đáng tin khác nhau.
- Legacy internal endpoint chỉ dựa trên source IP hoặc một mTLS CA
  chung; một workload bị RCE có thể gọi API và đọc dữ liệu ngoài job.
- Worker/CI có shared DB/secret credential và egress quá rộng.

Quyết định:
- Private IP, VPC/VPN, service discovery và allowlist là lớp giảm
  reachability, không phải AuthN/AuthZ cho tài nguyên.
- Giao tiếp service-to-service cần TLS có server identity verification
  và xác thực workload phù hợp (mTLS hoặc token đã verify).
- Backend chỉ chấp nhận forwarded identity context từ gateway có
  kênh xác thực; gateway strip/overwrite input headers; không có
  direct path tin các header do client tự khai.
- Mỗi service nhận kiểm audience, subject, action, tenant, resource,
  trạng thái, TTL/revocation và delegation theo use case.
- Documents là data owner; worker chỉ dùng job grant/resource-scoped API,
  không có shared DB admin credential.
- Broker xác minh producer/consumer và gửi event tối thiểu; job ID
  không được xem như bằng chứng quyền.
- Network segmentation hạn chế ingress/egress theo workload,
  protocol và destination; CNI/mesh/cloud policy phải được kiểm chứng.
- URL fetcher/parser được cô lập, chống SSRF qua URL/DNS/redirect/IP,
  không có metadata access hoặc arbitrary Internet egress.
- KMS/secret/storage policy tách theo identity, purpose và object;
  runtime không sửa IAM hoặc security policy bảo vệ chính nó.
- Chứng thư/issuer, token và role có lifecycle rotation/revocation,
  được giám sát drift, không fail-open khi verifier không khả dụng.
- Security audit ghi actor, workload, job, resource, decision/outcome,
  không ghi token/private key/full document.

Phương án cân nhắc:
- Giữ IP allowlist và chỉ mở firewall private subnet.
- Bật mesh mTLS toàn hệ thống nhưng không có application-level AuthZ.
- Chuyển mọi request sang một shared proxy/admin credential.
- Kết hợp segmentation, peer identity và per-resource authorization.

Lý do:
- Một thành phần private network có thể bị chiếm và di chuyển ngang.
- TLS chứng minh kênh/peer theo policy, không tự chứng minh quyền user.
- Data owner cần kiểm scope bất kể request đến từ đường nào.
- Hạn chế network và credential độc lập giảm blast radius khi RCE.

Đánh đổi:
- Thêm cert/identity lifecycle, AuthZ checks, job grants và policy code.
- Có chi phí latency, vận hành PKI/JWKS, xử lý revoke và drift.
- Network restrictions phải hỗ trợ DNS, availability và recovery.
- Nên tránh ràng buộc quá chặt bằng IP/pod identity không ổn định.

Kiểm thử chấp nhận:
- Internal IP và certificate từ workload trái quyền không đọc tài liệu.
- Token sai issuer/audience/type/TTL bị endpoint từ chối.
- Preview Worker không có direct DB/admin/KMS/metadata access.
- Sai tenant/resource/job bị chặn tại Data API và nơi lưu.
- Egress chỉ tới các đích được duyệt; SSRF/redirect bị chặn.
- Header giả mạo không vượt được Gateway/trust boundary.
- Broker/queue/replay và storage object quyền hẹp hoạt động đúng.
- Policy/cert/JWKS outage không khiến hệ thống fail-open.
- Positive paths cho user, worker, notifications và rotation vẫn chạy.
- Actual IAM/CNI/mesh/DB policies khớp baseline sau deploy.

Rủi ro còn lại:
- Worker bị chiếm vẫn có thể lạm dụng dữ liệu/job được cấp trong TTL.
- Issuer, Job Service, KMS và policy control plane là điểm tập trung
  thẩm quyền cần hardening, audit và phản ứng sự cố độc lập.
- Dữ liệu đã rời boundary có thể tồn tại ở logs, provider hoặc device;
  cần data minimization, retention và revocation theo thiết kế.
```

## 26. Checklist bảo mật giao tiếp trước triển khai

- [ ] Đã xác định tài sản nhạy cảm, luồng dữ liệu và trust boundaries theo identity/quyền, không chỉ subnet.
- [ ] Đã lập danh sách workloads, caller, destinations, action, tenant/resource và owner cho từng cạnh.
- [ ] Không endpoint nào coi source IP/private subnet/VPN như bằng chứng admin hoặc quyền tài liệu.
- [ ] Network segmentation giảm reachability của worker/parser/CI đến DB, Admin API, secret và metadata ngoài nhiệm vụ.
- [ ] Kubernetes NetworkPolicy/cloud firewall được **cưỡng chế thực tế**, không chỉ tồn tại dưới dạng manifest.
- [ ] Đã kiểm ingress/egress, cả port 443, proxy, DNS, route, mesh bypass và node/host paths theo nền tảng.
- [ ] TLS server certificate chain, SAN/hostname, validity, usage và policy được verifier kiểm đúng.
- [ ] Không có `rejectUnauthorized: false` hoặc cấu hình bỏ hostname verification ngoài ngoại lệ được đánh giá và loại bỏ.
- [ ] Service-to-service xác thực caller bằng mTLS hoặc workload token đúng profile, không chỉ CA chung.
- [ ] Có tách workload identity theo service/environment, không dùng shared service account ngoài nhiệm vụ.
- [ ] Backend không tin `X-User-Id`, `X-Tenant-Id`, `X-Role` hoặc `X-Forwarded-For` từ client.
- [ ] Gateway/proxy strip/overwrite identity headers và backend giới hạn trusted hops/channel.
- [ ] Direct backend routes và worker calls vẫn phải qua AuthN/AuthZ đúng tại nơi nhận.
- [ ] Token verifier kiểm issuer, audience, token type, key/signature, thời gian và scope theo use case.
- [ ] Không dùng OIDC ID token như access token cho mọi resource API.
- [ ] End-user identity và workload identity được phân biệt; job grant không cho phép nâng quyền.
- [ ] Mọi data operation kiểm action, tenant, resource, trạng thái, TTL/revocation ở service owner.
- [ ] Repository/DB role được giới hạn; không dùng shared admin credential cho service thường.
- [ ] Broker producer/consumer ACL được tách; message không chứa raw credential, không tự tạo quyền.
- [ ] Cache, search, object storage, signed URL và output data áp dụng resource-level policy phù hợp.
- [ ] Worker nhận URL/file không đáng tin có SSRF controls: scheme, host, DNS, redirect, IP, port, size và timeout.
- [ ] Metadata/cloud credential endpoints được giới hạn theo workload và khả năng provider.
- [ ] Egress giới hạn approved destinations, caller, payload, quota, logs; không chỉ “port 443”.
- [ ] Provider endpoint và trust context được cấu hình từ nguồn đáng tin, không do client tùy ý chỉ định.
- [ ] Mesh mTLS/authorization policy có điểm cưỡng chế và đường bypass được test; không coi mesh là AuthZ tài nguyên.
- [ ] TLS termination points và các vùng plaintext/log/trace đều được kiểm kê.
- [ ] Credential/certificate/issuer/role được rotation/revocation với owner, alert và phương án khôi phục.
- [ ] Runtime không sửa IAM, NetworkPolicy, key policy, trust store hoặc xóa audit ngoài quyền.
- [ ] Khi DNS/IdP/JWKS/Job Service/TLS/KMS lỗi, không mở quyền mới bằng fail-open.
- [ ] Retry/idempotency/circuit breaker không gây side effects trùng hoặc vượt policy.
- [ ] Audit gắn actor, executor workload, job/grant, action/resource, decision/outcome theo nguồn đã verify.
- [ ] Logs/traces/metrics/DLQ không ghi raw token, private key, bearer link hoặc body nhạy cảm dư.
- [ ] Negative tests bao phủ source IP private, header spoofing, sai issuer/audience, mTLS identity, tenant, grant và metadata SSRF.
- [ ] Positive tests chứng minh luồng hợp lệ vẫn hoạt động với các giới hạn mới.
- [ ] Đã test DB/IAM/broker/NetworkPolicy bằng identity thực, không chỉ mock helper.
- [ ] Có mutation test hoặc diễn tập có kiểm soát khi nới policy để chứng minh test/gate phát hiện.
- [ ] Đã đối chiếu approved baseline, desired config và actual permissions sau deploy.
- [ ] ADR ghi phương án, đánh đổi, rủi ro còn lại, owner và lộ trình loại legacy exceptions.

## 27. Câu hỏi tự đánh giá

1. Private network giúp kiểm soát thuộc tính nào của kết nối, và không bảo đảm điều gì?
2. Vì sao một service có IP thuộc private subnet vẫn có thể là nguồn request không đáng tin?
3. Network reachability khác transport security, peer authentication và resource authorization ở điểm nào?
4. Một kết nối mTLS thành công chứng minh được điều gì về workload, và chưa chứng minh gì về user/job?
5. Vì sao certificate hợp lệ dưới CA chung chưa đủ cho `/admin/*`?
6. JWT đúng chữ ký nhưng sai `audience` hoặc sai token type có thể bị lạm dụng thế nào?
7. Vì sao Gateway xác thực user không có nghĩa Documents API được bỏ resource-level AuthZ?
8. Header `X-User-Id` chỉ đáng tin trong những điều kiện nào?
9. Nếu có đường gọi backend trực tiếp không qua Gateway, thiết kế cần làm gì?
10. Một NetworkPolicy chọn port 8443 có kiểm được HTTP path, tenant hoặc token không?
11. Vì sao rule egress `0.0.0.0/0:443` vẫn mở nhiều nguy cơ exfiltration?
12. Private endpoint tới cloud object storage có cho mọi workload quyền đọc object không?
13. DNS nội bộ trả đúng địa chỉ có chứng minh service identity/permission không?
14. SSRF có thể lợi dụng một workload trong VPC để truy cập metadata hoặc admin service ra sao?
15. Tại sao cần kiểm redirects, DNS rebinding, IPv4/IPv6 và endpoint thực khi fetch URL?
16. Một message từ queue nội bộ có chứng minh user được phép export tài liệu không?
17. Job ID và signed grant khác nhau thế nào? Cả hai vẫn cần những điều kiện nào ở Data API?
18. Preview Worker có shared DB admin credential thì ranh giới bảo mật nào có thể bị bypass?
19. Cache nội bộ có thể trả dữ liệu của user/tenant khác bằng cách nào?
20. Service mesh mTLS toàn cluster nhưng mọi workload được gọi mọi endpoint có rủi ro gì?
21. TLS termination tại Gateway có ảnh hưởng gì đến việc bảo vệ hop từ Gateway tới backend?
22. Khi certificate hết hạn, tại sao tắt verifier là một phương án fail-open nguy hiểm?
23. Nếu policy service không phản hồi, làm sao bảo đảm không mở quyền ngoài ý muốn?
24. Tại sao việc tách actor và executor trong audit quan trọng với async worker?
25. Test nào chứng minh private IP không tự tạo quyền? Test nào chứng minh network segmentation thật sự có tác dụng?
26. Khi migration từ IP allowlist sang mTLS/grant, cần xử lý shared credentials và legacy endpoint theo thứ tự nào?
27. Sau khi worker bị RCE nhưng đã tách quyền, những dữ liệu và hành động nào vẫn nằm trong blast radius?
28. Tại sao actual permission tests sau deploy cần thiết dù mọi manifest đều đã qua review?

**Ghi nhớ:** **Không coi private network là đủ tin cậy** không phải từ chối giá trị của VPC, VPN hay firewall; đó là tránh biến **vị trí mạng thành quyền truy cập**. Private network giảm nơi có thể kết nối, TLS/mTLS xác minh kênh và peer theo policy, nhưng **service nhận vẫn phải xác minh workload/user/grant và phân quyền theo action, tenant, resource và thời gian**. Hãy giới hạn network ingress/egress, không tin header tự khai, chặn SSRF/lateral movement, tách credential, kiểm tra nơi lưu dữ liệu và không fail-open khi identity/policy lỗi. Khi có negative tests với workload identity thực và kiểm chứng trạng thái triển khai, một component trong subnet nội bộ bị chiếm sẽ khó biến reachability của mình thành quyền quản trị hoặc quyền đọc dữ liệu toàn hệ thống.
