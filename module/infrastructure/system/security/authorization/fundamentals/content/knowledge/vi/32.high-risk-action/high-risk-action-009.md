# Replay prevention: Ngăn phát lại yêu cầu trong hành động rủi ro cao

## 1. Bối cảnh và mục tiêu

Trong chương **High-risk action** thuộc module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, *replay prevention* là tập hợp biện pháp bảo đảm một yêu cầu, bằng chứng xác thực hoặc quyết định cấp quyền dành cho **một lần thực thi** không bị tái sử dụng để gây ra hành động ngoài ý định.

Giả sử Alice có quyền thay đổi tài khoản ngân hàng của nhà cung cấp. Hệ thống yêu cầu Alice xác thực bằng passkey trước khi xác nhận thay đổi. Nếu kẻ tấn công thu được một yêu cầu hợp lệ và gửi lại nhiều lần, hoặc Alice vô tình nhấn nút hai lần, hệ thống phải kiểm soát được **một ý định nghiệp vụ có thể dẫn đến bao nhiêu lần thực thi**. Với giao dịch chuyển tiền, lặp yêu cầu có thể gây chuyển tiền nhiều lần; với thao tác cấp đặc quyền, phát lại sau khi quyền bị thu hồi có thể gây thay đổi trái chính sách.

Bài học gắn với các nền tảng phân quyền: **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**; phân biệt xác thực với quyết định cấp quyền; thực thi tại server, kiểm tra quyền trên đối tượng/tenant, kiểm toán và kiểm thử tình huống truy cập sai.

Sau bài này, người học có thể:

1. Nhận diện replay ở API, token, proof xác thực, challenge, job nền và webhook.
2. Phân biệt replay độc hại, retry hợp lệ, idempotency và exactly-once.
3. Thiết kế nonce/challenge có thời hạn, ràng buộc với đúng giao dịch, chỉ được tiêu thụ một lần.
4. Kết hợp kiểm tra authorization hiện hành với cơ chế chống replay **nguyên tử** ở server.
5. Xử lý cạnh tranh, timeout, retry, mất kết nối và tác động qua nhiều hệ thống.
6. Kiểm thử thay đổi payload, tenant, subject, resource và lần dùng lại.

## 2. Replay là gì, vì sao chữ ký hợp lệ vẫn chưa đủ?

**Replay attack** xảy ra khi một thông điệp hoặc bằng chứng từng hợp lệ được gửi lại để server chấp nhận hoặc thực thi thêm lần nữa. Thông điệp có thể bị lấy từ log bị lộ, thành phần trung gian bị kiểm soát, trình duyệt bị xâm nhập, hàng đợi thông điệp, hoặc một cơ chế xác thực triển khai sai.

Ví dụ:

~~~http
POST /api/tenants/t-a/payouts
Authorization: Bearer <access-token>
Idempotency-Key: payout-intent-402
Content-Type: application/json

{
  "beneficiaryId": "vendor-42",
  "amount": 10000000,
  "currency": "VND"
}
~~~

Nếu backend chỉ kiểm tra access token hợp lệ rồi thực hiện chuyển tiền **mỗi khi nhận POST**, việc gửi lại cùng nội dung có thể tạo nhiều giao dịch. TLS giúp bảo vệ khi truyền nhưng không tự giải quyết việc một request hợp lệ được gửi lại bởi client, hệ thống trung gian hoặc người đã chiếm được thông tin xác thực.

Tương tự, chữ ký số hoặc MAC chỉ chứng minh thông điệp không bị sửa và có khả năng xuất phát từ bên giữ khóa. **Một thông điệp đã ký hợp lệ vẫn có thể bị phát lại** nếu hệ thống không kiểm tra thời điểm, phạm vi sử dụng hoặc trạng thái đã tiêu thụ.

| Tầng | Thứ bị phát lại | Hậu quả minh họa |
| --- | --- | --- |
| **HTTP/API** | POST đổi thông tin, cấp quyền hoặc chuyển tiền | Tạo nhiều hiệu ứng từ một ý định |
| **Authentication** | Mã xác minh, challenge response, token dạng bearer | Dùng lại bằng chứng để vượt bước xác minh |
| **Step-up authorization** | Proof xác thực mạnh, phê duyệt giao dịch cũ | Thực thi hành động khác hoặc sau khi điều kiện đã đổi |
| **Business command** | Lệnh xóa, export, chuyển khoản, đổi người nhận | Lặp thao tác tốn kém hoặc khó hoàn tác |
| **Message queue / job** | Thông điệp được phát lại do retry hoặc redelivery | Worker tạo hiệu ứng trùng |
| **Webhook** | Cùng một event đối tác gửi nhiều lần | Ghi nhận thanh toán hoặc cấp quyền hai lần |
| **Service-to-service** | Request nội bộ có chữ ký nhưng thiếu chống replay | Dịch vụ thực thi thêm lệnh |

Việc một người **được cấp quyền ở lần đầu** không có nghĩa các lần gửi lại về sau vẫn được phép. Replay có thể xảy ra sau khi quyền của người dùng bị thu hồi, chính sách thay đổi hoặc tài nguyên chuyển sang trạng thái không cho phép hành động đó.

## 3. Replay prevention khác gì idempotency và retry?

| Khái niệm | Câu hỏi | Cơ chế thường dùng |
| --- | --- | --- |
| **Replay prevention** | Bằng chứng/yêu cầu dùng một lần có bị sử dụng lại ngoài phạm vi được phép không? | Chặn proof đã dùng, quá hạn, sai chủ thể hoặc sai giao dịch |
| **Idempotency** | Khi client gửi lại **cùng một ý định** do mất kết nối, có thể tránh tạo tác động trùng không? | Khóa idempotency và lưu trạng thái/kết quả ý định |
| **Retry** | Phục hồi thế nào khi request tạm thất bại hoặc không biết kết quả? | Thử lại có kiểm soát, dùng cùng identity của ý định |

Ví dụ: Alice thực sự muốn chuyển **một** khoản 10 triệu đồng. Server đã tạo giao dịch nhưng phản hồi mạng bị mất. Client retry với **cùng idempotency key**. Hành vi phù hợp là server trả về trạng thái/kết quả **của giao dịch trước**, không chuyển tiền lần hai.

Ngược lại, một người lạ thu được challenge dùng một lần rồi sử dụng cho hành động khác phải bị từ chối; không được coi đây là retry hợp lệ.

**Idempotency không thay thế authorization.** Khi truy vấn lại kết quả cũ bằng idempotency key, server vẫn kiểm tra requester/tenant phù hợp, tránh người khác xem kết quả hoặc suy ra thông tin. Nếu người dùng đã mất quyền, chính sách có thể chỉ cho phép xem trạng thái tối thiểu hoặc từ chối truy xuất chi tiết.

**Exactly-once** khó bảo đảm xuyên nhiều hệ thống. Trong phạm vi một database transaction, có thể bảo đảm cập nhật một lần bằng ràng buộc duy nhất và transaction. Khi gọi nhà cung cấp thanh toán hoặc hệ thống ngoài, cần thêm cơ chế idempotency, outbox/inbox và đối soát. Không nên tuyên bố có exactly-once trên toàn mạng chỉ vì đã dùng nonce.

## 4. Threat model cho hành động rủi ro cao

Trước khi thiết kế giải pháp, cần xác định **đối tượng cần bảo vệ** và **ranh giới tin cậy**.

**Đối tượng có thể bị phát lại** gồm access token/session cookie, OTP, WebAuthn assertion, proof xác thực mạnh, mã recovery, lệnh nghiệp vụ có chữ ký, phê duyệt của người quản lý, message ID và webhook event ID.

**Đường phát lại** gồm request bị ghi log, trình duyệt bị xâm nhập, proxy cấu hình sai, người dùng bấm hai lần, hai tab cùng thực thi, retry sau timeout, redelivery của hàng đợi và dịch vụ nội bộ bỏ qua kiểm tra.

Các bất biến bảo mật cần xác lập:

1. Bằng chứng một lần chỉ gắn với **một subject, tenant, action, resource và ý định giao dịch**.
2. Bằng chứng phải còn hiệu lực tại lúc dùng: chưa bị thu hồi, chưa quá hạn, chưa tiêu thụ.
3. Nhiều request đồng thời vẫn chỉ có **tối đa một request** chuyển thành công trạng thái chưa dùng sang đã dùng.
4. Quyền nền tảng được kiểm tra lại tại điểm thực thi; challenge hợp lệ **không tạo ra quyền**.
5. Mỗi ý định nghiệp vụ có danh tính ổn định, giúp retry không gây tác động trùng.
6. Khi không thể xác minh trạng thái chống replay, hành động rủi ro cao phải **fail closed**.

## 5. Các lớp phòng chống replay

| Cơ chế | Công dụng | Giới hạn cần nhớ |
| --- | --- | --- |
| **Nonce/challenge ngẫu nhiên** | Phân biệt từng lần xác minh | Chỉ ngẫu nhiên chưa đủ; phải kiểm tra đã dùng |
| **TTL / timestamp** | Giới hạn khoảng thời gian có thể dùng | Trong cửa sổ thời gian vẫn replay được nếu thiếu trạng thái |
| **Chữ ký/MAC** | Bảo vệ tính toàn vẹn và nguồn phát thông điệp | Chữ ký hợp lệ có thể được dùng lại |
| **Transaction binding** | Gắn proof với action, tài nguyên, chi tiết thay đổi | Cần chuẩn hóa payload và so khớp phía server |
| **Single-use state** | Chặn challenge/proof được tiêu thụ quá một lần | Kiểm tra và chuyển trạng thái phải nguyên tử |
| **Idempotency key** | Giữ cùng kết quả của một ý định khi retry | Gắn actor/tenant/action/payload và kiểm tra quyền |
| **Version/CAS lock** | Chặn dùng phê duyệt cho đối tượng đã đổi | Không tự ngăn tạo nhiều đối tượng mới từ POST |
| **Audit và rate limit** | Phát hiện, điều tra và giảm thử lặp bất thường | Không thay thế kiểm tra cho từng request |

### Nonce và challenge một lần

Nonce (number used once) là giá trị khó đoán, tạo từ nguồn ngẫu nhiên mật mã đủ mạnh. Với challenge ngẫu nhiên, 128 bit trở lên thường là mức thực hành hợp lý; cách chọn phụ thuộc giao thức và threat model. Server cần lưu trạng thái **chưa dùng/đã dùng**, hạn sử dụng và ngữ cảnh gắn kết.

**Nonce không tự single-use** nếu backend chỉ ký nó rồi chấp nhận chữ ký mà không theo dõi tiêu thụ. Một token ký chứa thời hạn và action giúp giới hạn phạm vi, nhưng muốn bảo đảm dùng một lần thường phải có **trạng thái dùng một lần** hoặc cơ chế tương đương có tính nhất quán rõ ràng.

### Idempotency key

Client có thể tạo UUID ngẫu nhiên cho mỗi **ý định mới**; khi retry đúng ý định đó thì giữ nguyên key. Server lưu quan hệ giữa tenant, actor/caller, action hoặc endpoint, key, fingerprint payload được chuẩn hóa, trạng thái và kết quả. Nếu **cùng key, payload khác** thì trả conflict, không thay đổi ý định đã ghi.

Nên đặt giới hạn thời gian lưu idempotency record phù hợp với vòng đời và hậu quả nghiệp vụ. Việc bản ghi hết hạn **không phải giấy phép** để client tự gửi lại lệnh ngoài ý định; với tiền hoặc tài nguyên không thể hoàn tác, cần identity giao dịch bền vững hơn cửa sổ retry ngắn.

## 6. Gắn bằng chứng với một giao dịch cụ thể

Giả sử người dùng muốn đổi tài khoản nhận tiền của **V42** trong tenant **T-A**. Challenge cần liên kết với:

~~~text
actorId         = alice
tenantId        = T-A
sessionId       = session-7
action          = payee:change-bank-account
resourceId      = V42
resourceVersion = 12
newBankCode     = BANK-A
newAccount      = tài khoản đích đã được chuẩn hóa, lưu bảo mật
policyVersion   = policy-2026-11
expiresAt       = thời điểm hết hạn do server quyết định
~~~

Client xác nhận các chi tiết thay đổi có ý nghĩa; server lưu payload đã chuẩn hóa hoặc tham chiếu tới payload được bảo vệ. **Transaction digest** có thể tính như sau:

~~~text
digest = HMAC(serverSecret, canonicalEncode({
  tenantId, actorId, sessionId, action,
  resourceId, resourceVersion,
  newBankCode, newAccount
}))
~~~

HMAC giúp hạn chế việc một hash thường của dữ liệu dễ đoán tiết lộ nội dung khi digest bị lộ. Digest **không thay thế mã hóa** dữ liệu nhạy cảm cần lưu. Canonicalization phải nhất quán ở server: quy định kiểu số, thứ tự field, Unicode, đơn vị tiền tệ và định dạng dữ liệu tương đương; không nối chuỗi tùy tiện dễ tạo biểu diễn mơ hồ.

Nếu người dùng xác nhận tài khoản **Y** nhưng request commit đổi sang **Z**, digest không khớp và server từ chối. Nếu V42 đã đổi version, phải đánh giá lại; phê duyệt cho phiên bản cũ không tự có hiệu lực với phiên bản mới.

### Bằng chứng step-up authentication

Kết quả xác thực lại phải được dịch vụ tin cậy xác nhận, gắn với challenge, user/session và thời điểm. Với WebAuthn/passkey, server kiểm tra challenge mong đợi cùng các điều kiện giao thức như origin, RP ID, chữ ký và xác minh người dùng theo policy. Assertion cho challenge A không được dùng lại cho challenge B.

OTP hoặc mã dự phòng cũng cần chống dùng lại. Với TOTP, cần xem xét không chấp nhận lại cùng mã trong cùng bước thời gian cho mục đích single-use; đồng thời giới hạn số lần thử. Giới hạn thời gian của TOTP **không đủ để ngăn mọi replay**.

Client gửi cờ **mfaPassed: true** không phải bằng chứng đáng tin. Nếu policy yêu cầu xác nhận chi tiết giao dịch, một proof chung “đã xác thực gần đây” cũng không đủ trừ khi có cơ chế ràng buộc với giao dịch theo thiết kế.

## 7. Vòng đời challenge

Một mô hình trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Tạo challenge
    PENDING --> VERIFIED: Xác minh đúng proof
    PENDING --> EXPIRED: Quá hạn
    PENDING --> CANCELLED: Hủy hoặc mất quyền
    VERIFIED --> CONSUMED: Commit nguyên tử
    VERIFIED --> EXPIRED: Hết hạn trước commit
    VERIFIED --> CANCELLED: Policy hoặc resource thay đổi
    CONSUMED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

Nếu xác minh và thực thi trong một operation, có thể chuyển thẳng **PENDING → CONSUMED**. Nếu cần phê duyệt, có thể thêm **WAITING_APPROVAL / APPROVED**. Điều quan trọng là không có đường từ **CONSUMED** quay về **VERIFIED** để dùng lại proof.

Server cần kiểm tra:

1. Chủ thể của đúng tenant/phiên có quyền đối với request này.
2. Challenge chưa hết hạn, chưa hủy, chưa tiêu thụ, đúng action/resource.
3. Proof có phương thức, độ mới và ngữ cảnh mà policy yêu cầu.
4. Payload và resourceVersion trùng nội dung đã xác nhận.
5. Những phê duyệt bắt buộc còn hợp lệ và đáp ứng phân tách nhiệm vụ.
6. Quyền nền tảng và ràng buộc tenant/đối tượng vẫn hợp lệ lúc thực thi.
7. Chuyển trạng thái tiêu thụ và tác động nằm trong cùng đơn vị nhất quán.

Khi challenge hết hạn, tạo **challenge mới** sau khi kiểm tra lại quyền; không tự kéo dài hạn của challenge cũ hoặc đưa trạng thái CONSUMED về trạng thái dùng được.

## 8. Thực thi nguyên tử, chống hai request đồng thời

Mẫu sau **không an toàn**:

~~~typescript
const challenge = await db.challenges.findById(challengeId);
if (challenge.status === "VERIFIED") {
  await performSensitiveAction();
  await db.challenges.updateStatus(challengeId, "CONSUMED");
}
~~~

Hai request có thể cùng đọc trạng thái VERIFIED trước khi có request nào ghi CONSUMED, rồi cùng thực hiện hành động. Đây là **race condition**. Lưu trạng thái chỉ trong bộ nhớ của mỗi instance cũng không đảm bảo tính nguyên tử xuyên các server.

### 8.1. Conditional update (compare-and-set)

Ví dụ PostgreSQL cho thao tác claim một challenge:

~~~sql
UPDATE authorization_challenges
SET status = 'CONSUMED',
    consumed_at = now()
WHERE challenge_id = $1
  AND tenant_id = $2
  AND actor_id = $3
  AND action = $4
  AND resource_id = $5
  AND status = 'VERIFIED'
  AND expires_at > now()
RETURNING challenge_id, resource_version, transaction_digest;
~~~

Nếu **RETURNING** không có dòng nào thì **không được thực thi**. Điều kiện actor, tenant, action, resource và nội dung giao dịch phải được xác minh đầy đủ từ dữ liệu tin cậy; câu SQL chỉ minh họa một phần, **không phải toàn bộ quyết định authorization**.

Phải đặt việc tiêu thụ challenge và hiệu ứng **trong cùng transaction** nếu cùng nằm trong database. Nếu UPDATE trả về một dòng nhưng nghiệp vụ thất bại và transaction rollback, trạng thái tiêu thụ cũng rollback. Nếu chỉ CAS trước rồi gọi dịch vụ ngoài mà không theo dõi, có thể gặp tình huống “đã dùng” nhưng không biết hành động thành công hay chưa.

### 8.2. Khóa dữ liệu khi thực thi

Ví dụ một luồng trong database transaction:

~~~sql
BEGIN;

SELECT request_id, tenant_id, actor_id, action, resource_id,
       resource_version, transaction_digest, status, expires_at
FROM authorization_requests
WHERE request_id = $1
FOR UPDATE;

-- Service kiểm tra tenant/actor/proof/policy/approval/TTL
-- và transaction digest từ payload lưu ở server.

SELECT id, tenant_id, version
FROM payees
WHERE id = $2 AND tenant_id = $3
FOR UPDATE;

-- Kiểm tra resource version và quyền hiện hành.
UPDATE payees
SET bank_account_encrypted = $4,
    version = version + 1
WHERE id = $2
  AND tenant_id = $3
  AND version = $5;

-- Phải cập nhật đúng 1 dòng, nếu không thì ROLLBACK.
UPDATE authorization_requests
SET status = 'CONSUMED', consumed_at = now()
WHERE request_id = $1
  AND status = 'VERIFIED'
  AND expires_at > now();

-- Phải cập nhật đúng 1 dòng; ghi audit/outbox cùng transaction.
COMMIT;
~~~

Những comment trong ví dụ là các bước **bắt buộc do service kiểm soát**, không phải chức năng tự động của SQL. Nếu bất kỳ điều kiện nào thất bại, service **ROLLBACK**. Cần thống nhất thứ tự khóa để giảm deadlock và bảo đảm mọi đường thực thi (API, worker, admin tool) cùng bảo vệ bất biến single-use.

Đặt kiểm tra quyền có thể thay đổi trong cùng ranh giới nhất quán với commit, hoặc dùng version/lock phù hợp. Chỉ kiểm tra ở đầu request rồi đợi lâu trước khi ghi vẫn có cửa sổ **TOCTOU (time-of-check to time-of-use)**.

### 8.3. Unique constraint cho ý định nghiệp vụ

~~~sql
CREATE UNIQUE INDEX uq_business_intent
ON business_intents (tenant_id, actor_id, operation, idempotency_key);
~~~

Khi hai request cùng key đến đồng thời, chỉ một bản ghi ý định được tạo. Vẫn phải **so sánh request fingerprint** và quản lý trạng thái in-progress/completed; nếu không, một ý định khác có thể bị coi nhầm là retry hợp lệ.

## 9. Mẫu API với authorization và idempotency

~~~http
POST /api/tenants/t-a/privileged-operations
Authorization: Bearer <access-token>
Idempotency-Key: 0d8b1f7e-5e3c-42f4-99b1-8d2e0b89c47a
Content-Type: application/json

{
  "action": "payee:change-bank-account",
  "resourceId": "vendor-42",
  "newBankAccount": "..."
}
~~~

Ở server, thực hiện các bước:

1. Xác thực phiên; lấy **actorId** và **tenantId** từ thông tin đã xác thực. Không tin tenant khai trong body nếu chưa kiểm tra quyền chuyển tenant.
2. Tải resource theo tenant, kiểm tra RBAC/ABAC, ACL và quyền theo đối tượng.
3. Chuẩn hóa action/payload rồi tính fingerprint; kiểm tra định dạng key.
4. Tra hoặc tạo idempotency record theo **(tenantId, actorId, action, key)** bằng thao tác nguyên tử.
5. Nếu key đã có và fingerprint khác → **409 Conflict** hoặc mã tương đương.
6. Nếu key đã có và đúng ý định → trả trạng thái/kết quả được phép thấy; **không tạo lại action/challenge** tùy tiện.
7. Nếu ý định mới có rủi ro cao → tạo challenge/approval với phạm vi cụ thể và TTL.
8. Khi commit → kiểm tra lại quyền, proof, nội dung/version; tiêu thụ một lần và thực thi nghiệp vụ.
9. Lưu trạng thái cuối và tham chiếu kết quả để phục vụ retry an toàn.

### TypeScript mô tả quy trình commit

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type CommitResult = {
  kind: "PROCESSING";
  operationId: string;
};

async function commitHighRiskOperation(
  principal: Principal,
  requestId: string,
  proofHandle: string
): Promise<CommitResult> {
  // Proof phải được xác minh ở dịch vụ tin cậy, liên kết với
  // request và session. Handle không tự chứng minh điều gì.
  const proof = await stepUpService.verifyProofHandle({
    principal, requestId, proofHandle
  });
  if (!proof) throw new Error("STEP_UP_REQUIRED");

  return database.transaction(async (tx) => {
    const request = await tx.requests.findForUpdate(requestId);
    if (!request) throw new Error("NOT_FOUND");

    if (
      request.tenantId !== principal.tenantId ||
      request.actorId !== principal.userId ||
      request.sessionId !== principal.sessionId
    ) throw new Error("FORBIDDEN");

    if (
      request.status !== "VERIFIED" ||
      request.expiresAt <= tx.now()
    ) throw new Error("EXPIRED_OR_ALREADY_USED");

    await stepUpService.assertProofBoundToRequest(
      proof, request, tx.now()
    );
    await approvals.assertRequirementsSatisfied(tx, request);

    const resource = await tx.resources.findForUpdate(
      request.resourceId,
      principal.tenantId
    );
    if (!resource) throw new Error("NOT_FOUND");
    if (resource.version !== request.resourceVersion) {
      throw new Error("RESOURCE_CHANGED");
    }

    // Payload được lưu ở server khi tạo challenge; client
    // không thể đổi số tiền hoặc người nhận lúc commit.
    const command = await decryptStoredCommand(request);
    if (digestCanonicalCommand(principal, resource, command) !==
        request.commandDigest) {
      throw new Error("COMMAND_MISMATCH");
    }

    await policy.assertCanExecute({
      subject: principal,
      action: request.action,
      resource,
      command,
      evidence: proof,
      request
    });

    // Các thao tác sau phải commit cùng nhau.
    const changed = await tx.requests.consumeIfVerified(request.id);
    if (!changed) throw new Error("ALREADY_USED");

    const operation = await tx.operations.createFromIntent(request);
    await tx.outbox.insertOnce({
      operationId: operation.id,
      eventType: "EXECUTE_HIGH_RISK_ACTION",
      payload: buildRestrictedCommand(command, request)
    });
    await tx.audit.recordAuthorizedCommit(principal, request);

    return { kind: "PROCESSING", operationId: operation.id };
  });
}
~~~

Các hàm trong ví dụ là **giao diện minh họa**, chưa phải implementation hoàn chỉnh. **findForUpdate**, **consumeIfVerified** và **insertOnce** phải được hiện thực bằng transaction, khóa/ràng buộc trong database. **assertProofBoundToRequest** phải kiểm tra bằng chứng còn hiệu lực, đủ mức xác thực, cùng user/tenant/session/action/resource/payload theo chính sách. Nếu chỉ cập nhật một bảng nội bộ, có thể áp dụng thay đổi trực tiếp trong transaction; nếu phải gọi hệ thống ngoài thì dùng outbox và khử trùng lặp ở phần sau.

Idempotency không làm phát sinh quyền. Người gọi lại để xem kết quả vẫn phải được xác thực, kiểm tra tenant/đối tượng và mức độ thông tin mà họ được phép nhận.

## 10. Replay qua background jobs, queues và webhook

HTTP request có thể được xử lý một lần nhưng **worker vẫn nhận thông điệp nhiều lần**. Nhiều message broker cung cấp mô hình at-least-once: worker crash sau khi xử lý nhưng trước acknowledge thì message có thể được gửi lại.

### Inbox/outbox và operation ID

~~~mermaid
flowchart LR
    A[API commit với proof hợp lệ] --> B[DB transaction]
    B --> C[Intent + Consumed + Outbox]
    C --> D[Outbox publisher]
    D --> E[Message broker]
    E --> F[Worker]
    F --> G{Operation ID đã xử lý?}
    G -- Có --> H[Trả trạng thái cũ và acknowledge]
    G -- Chưa --> I[Claim operation và thực hiện]
    I --> J[Ghi kết quả và acknowledge]
~~~

- **Transactional outbox:** ghi thông điệp cần gửi trong cùng transaction với ý định và việc tiêu thụ proof, giảm nguy cơ commit DB xong nhưng quên phát message.
- **Inbox/deduplication:** consumer lưu message/operation ID và kết quả theo ràng buộc duy nhất; redelivery không tạo hiệu ứng mới trong phạm vi được bảo đảm.
- **Provider idempotency:** nếu gọi API thanh toán hoặc dịch vụ khác, truyền idempotency key do nhà cung cấp hỗ trợ và lưu correlation ID; không giả định bên ngoài có exactly-once.
- **Reconciliation:** khi timeout ở ranh giới hệ thống ngoài, truy vấn trạng thái theo operation ID hoặc đối soát trước khi retry. Nếu provider không hỗ trợ idempotency/tra cứu trạng thái, cần quy trình phục hồi an toàn riêng.

Không đánh dấu job **COMPLETED** chỉ vì đã gửi request ra mạng. Nên phân biệt **PENDING, PROCESSING, SUCCEEDED, FAILED** và **UNKNOWN_OUTCOME** để tránh biến lệnh chưa biết kết quả thành lệnh mới.

### Replay webhook

Đối tác có thể gửi cùng event nhiều lần. Server nên:

1. Xác minh chữ ký/webhook secret và nguồn phát theo giao thức đối tác.
2. Kiểm tra timestamp trong cửa sổ hợp lý, có xét lệch đồng hồ.
3. Khử trùng lặp bằng event ID từ bên phát trong **phạm vi đối tác**, với unique constraint/transaction.
4. Chuyển trạng thái nghiệp vụ có điều kiện; ví dụ đơn hàng **PENDING → PAID** tối đa một lần, không cấp quyền/cộng tiền lại.
5. Ghi audit và trả mã phản hồi thích hợp để tránh vòng redelivery không cần thiết.

Nếu webhook không có event ID đáng tin cậy, cần chọn fingerprint phù hợp với semantics của sự kiện; hash toàn body có thể không xác định đúng “cùng một sự kiện” khi timestamp hoặc thứ tự field thay đổi.

## 11. Những lỗi triển khai phổ biến

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| **Token có chữ ký nhưng không lưu trạng thái đã dùng** | Proof hợp lệ bị sử dụng lại trước khi hết hạn | Single-use state, gắn challenge và tiêu thụ nguyên tử |
| **Kiểm tra used=false rồi mới ghi used=true** | Hai request đồng thời đều qua kiểm tra | CAS/lock/transaction ở storage đáng tin cậy |
| **Nonce không gắn actor/tenant/action/resource** | Đem proof sang chủ thể hoặc thao tác khác | Ràng buộc danh tính và giao dịch ở mọi bước |
| **Chỉ kiểm tra timestamp** | Replay trong cửa sổ hợp lệ | Theo dõi nonce/message ID và TTL |
| **Idempotency key chỉ lưu ở một process** | Retry qua instance khác tạo hiệu ứng mới | Kho dùng chung, unique constraint và chính sách tồn tại |
| **Cùng key nhưng payload khác vẫn chấp nhận** | Tráo giao dịch trong cùng key | So sánh fingerprint đã chuẩn hóa; conflict |
| **Proof dùng cho lệnh mới** | Vượt bước xác nhận giao dịch | Transaction binding, version, action scope |
| **Không kiểm tra lại quyền ở commit** | Dùng proof cũ sau khi quyền bị thu hồi | Tái đánh giá RBAC/ABAC/ACL và tenant |
| **Retry API ngoài sau timeout** | Lặp chuyển tiền hoặc gửi lệnh | Provider idempotency và đối soát |
| **Worker bỏ qua policy vì dùng service account** | Job phát lại dưới quyền rộng | Gắn intent, authorization context và policy |
| **Log chứa token/proof** | Lộ bí mật có thể bị replay | Redaction và kiểm soát truy cập log |

### Vì sao Redis SET NX chưa giải quyết toàn bộ?

Redis có thể claim nonce một lần bằng thao tác nguyên tử như **SET key value NX EX ...** với TTL. Tuy nhiên, thao tác này chỉ có hiệu lực theo semantics và cấu hình Redis; **nó không tự giao dịch cùng database nghiệp vụ hoặc API ngoài**. Ghi key xong rồi process crash trước khi commit có thể làm mất khả năng thực hiện; ghi nghiệp vụ trước rồi mới claim key có nguy cơ thực thi trùng.

Với hành động rủi ro cao, nên có **nguồn trạng thái giao dịch nhất quán**, thường là database transaction với unique constraint/row lock. Nếu phân tán qua nhiều hệ thống, cần outbox/inbox và chiến lược phục hồi rõ ràng. Redis phù hợp khi mô hình lỗi và mức bảo đảm thực tế đã được đánh giá.

## 12. Kiểm thử replay prevention

Kiểm thử cần thực hiện ở **API, database và worker**, với các request đồng thời thực sự. Chỉ bấm nút trên UI hoặc gửi một request đơn lẻ chưa đủ phát hiện race condition.

| Kiểm thử | Kỳ vọng |
| --- | --- |
| Cùng challenge cho hai lệnh khác payload | Lệnh thứ hai bị từ chối |
| Proof hợp lệ cho action/resource khác | Bị từ chối |
| Proof của user A/tenant A dùng cho B | Bị từ chối |
| Challenge sau CONSUMED | Không tạo tác động thêm |
| Challenge sau TTL hoặc CANCELLED | Bị từ chối |
| Hai commit song song cùng requestId | Chỉ một commit tạo tác động |
| Retry cùng idempotency key và payload | Trả trạng thái/kết quả phù hợp, không tạo lệnh mới |
| Cùng key nhưng đổi amount/resource | Conflict |
| Người khác đoán được idempotency key | Không truy cập được dữ liệu do thiếu quyền/tenant |
| ResourceVersion đổi sau khi xác minh | Commit bị từ chối hoặc phải xác nhận lại |
| Thu hồi quyền sau khi cấp challenge | Commit bị từ chối |
| Hai worker nhận cùng operation ID | Không thực thi tác động trùng |
| Crash sau gửi lệnh ngoài trước ack | Phục hồi qua trạng thái/idempotency, không gửi lại mù |
| Webhook có chữ ký đúng gửi lại | Chỉ cập nhật nghiệp vụ một lần |
| Policy/nonce store không hoạt động | Hành động rủi ro cao dừng an toàn; có audit |

### Integration test về cạnh tranh

~~~typescript
// Mã minh họa: chạy trên service và database test thật.
it("commits a high-risk intent at most once", async () => {
  const intent = await fixture.createVerifiedPayeeChange({
    tenantId: "tenant-a",
    actorId: "alice",
    resourceId: "vendor-42"
  });

  const attempts = await Promise.allSettled(
    Array.from({ length: 10 }, () =>
      api.commitAs("alice", intent.requestId, intent.proofHandle)
    )
  );

  const payee = await fixture.loadPayee("vendor-42");
  const mutations = await fixture.countEffectiveChanges(intent.id);

  expect(mutations).toBe(1);
  expect(payee.version).toBe(intent.originalVersion + 1);
  expect(attempts.length).toBe(10);
});
~~~

Điểm cốt lõi là **tác động thực tế được ghi đúng một lần**. Tùy hợp đồng API, request lặp có thể nhận lỗi “đã xử lý” hoặc trạng thái thành công cũ mà không thực thi lại; không cần bắt mọi retry nhận HTTP 4xx. Kiểm chứng test thật sự tạo áp lực đồng thời và dùng cùng kho trạng thái như production.

## 13. Bài tập tình huống: đổi người nhận thanh toán

Hệ thống có hai tenant **T-A** và **T-B**. Alice (Finance Editor của T-A) được phép đề xuất thay đổi tài khoản của **Vendor-42**. Bob là Finance Approver của T-A. Carol là quản trị viên T-B, không có quyền trên T-A.

Alice tạo yêu cầu **R500** đổi tài khoản nhận tiền từ X sang Y. Server kiểm tra quyền đối tượng, tạo challenge **C500** có TTL năm phút và digest gắn với giao dịch. Alice hoàn thành step-up bằng passkey; Bob phê duyệt R500. Request commit tạo operation ID **OP500** với idempotency key **K500**.

Xét từng trường hợp:

1. Alice gửi hai commit đồng thời của R500 vì bấm xác nhận hai lần.
2. Carol biết C500 và gửi yêu cầu commit từ tenant T-B.
3. Alice muốn đổi tài khoản sang Z nhưng dùng lại C500/R500.
4. Quyền sửa Vendor-42 của Alice bị thu hồi sau khi Bob duyệt.
5. Worker nhận lại OP500 vì crash trước khi acknowledge.
6. Client timeout sau khi OP500 thành công rồi retry với K500.
7. Client dùng K500 nhưng gửi tài khoản khác.
8. C500 hết hạn nhưng Bob vừa hoàn tất phê duyệt.

**Đáp án và giải thích:**

1. Transaction/unique constraint chỉ cho **một lần thực thi**; lần khác trả trạng thái cũ hoặc lỗi an toàn.
2. **DENY** vì khác tenant/chủ thể, thiếu quyền trên request. Biết ID không phải quyền.
3. **DENY** vì transaction binding không khớp; phải lập yêu cầu/challenge mới sau kiểm tra quyền.
4. **DENY tại commit** khi tái đánh giá quyền. Step-up và phê duyệt cũ không khôi phục quyền.
5. Worker khử trùng lặp theo OP500 và đối soát trạng thái, không tạo tác động lần hai.
6. Server tìm K500 trong đúng actor/tenant/action và trả trạng thái/kết quả hợp lệ sau kiểm tra quyền, không thực hiện lệnh mới.
7. **Conflict** vì cùng key nhưng fingerprint payload khác.
8. **DENY** vì challenge đã hết hạn; cần bằng chứng còn hiệu lực theo chính sách.

## 14. Checklist áp dụng vào sản phẩm

- [ ] Phân loại thao tác rủi ro cao và ý định nghiệp vụ cần được thực thi tối đa một lần.
- [ ] Kiểm tra subject, tenant, action, resource, RBAC/ABAC/ACL trước khi tạo challenge và trước commit.
- [ ] Nonce/challenge ngẫu nhiên đủ mạnh, có TTL, trạng thái single-use và xác minh phương thức.
- [ ] Proof gắn với đúng chủ thể, phiên, hành động, tài nguyên, phiên bản và nội dung.
- [ ] Không coi timestamp, chữ ký hoặc MFA thành công là bằng chứng đủ chống replay.
- [ ] Tiêu thụ challenge và tác động database có transaction, CAS/lock hoặc unique constraint.
- [ ] Idempotency key có scope, fingerprint và trạng thái bền vững; cùng key/khác payload bị từ chối.
- [ ] Quyền và policy được kiểm tra lại khi thực thi; thay đổi dữ liệu/phê duyệt có version.
- [ ] Job và webhook có operation/event ID, deduplication, retry an toàn và đối soát kết quả không rõ.
- [ ] Tác động ra hệ thống ngoài có idempotency hoặc quy trình xử lý UNKNOWN_OUTCOME.
- [ ] Audit/cảnh báo replay không ghi token, proof, OTP hay dữ liệu nhạy cảm thừa.
- [ ] Kiểm thử concurrency, lỗi mạng, crash, cross-tenant, đổi payload, thu hồi quyền và hết hạn.

**Ghi nhớ:** Chống replay bảo đảm **một bằng chứng chỉ mở khóa đúng hành động được phép trong đúng ngữ cảnh, và một ý định nghiệp vụ không gây tác động trùng khi gửi lại**. Quyết định authorization, transaction binding, trạng thái single-use và idempotency phải phối hợp tại các ranh giới tin cậy. Một nonce, chữ ký hay nút xác nhận riêng lẻ không giải quyết đầy đủ mọi tình huống phát lại.
