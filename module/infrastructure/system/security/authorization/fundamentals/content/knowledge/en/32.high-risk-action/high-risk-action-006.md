# Confirmation binding: gắn xác nhận với đúng hành động có rủi ro cao

Một hộp thoại “Bạn có chắc chắn?” không bảo đảm rằng hệ thống sẽ thực thi **đúng hành động người dùng vừa xem và đồng ý**. Trong khoảng thời gian từ khi hiển thị nội dung xác nhận đến khi xử lý lệnh, tham số có thể bị sửa, phiên đăng nhập có thể thay đổi, quyền có thể bị thu hồi hoặc cùng một yêu cầu có thể bị gửi lại. **Confirmation binding** là cơ chế liên kết một lượt xác nhận với **ý định thao tác cụ thể**, gồm ai thực hiện, trong tenant nào, hành động gì, tác động lên đối tượng nào, với tham số nào và trong thời hạn nào.

Bài thuộc chương **High-risk action** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**. Mục tiêu là áp dụng các khái niệm subject–action–resource–context, RBAC/ABAC, quyền theo đối tượng và tenant vào luồng xác nhận các thao tác nhạy cảm; thực thi quyền phía server, lưu dấu kiểm toán và kiểm thử khả năng vượt quyền.

## 1. Bài toán: xác nhận một việc nhưng thực thi một việc khác

Giả sử một nền tảng quản lý tổ chức cho phép chủ sở hữu tenant cấp vai trò **admin** cho thành viên khác. Đây là thao tác có thể mở rộng quyền truy cập trên phạm vi lớn.

Luồng thiếu an toàn có thể diễn ra như sau:

1. Giao diện hiển thị: “Cấp quyền admin cho **Bình** trong **Tổ chức A**?”
2. Người thao tác bấm **Xác nhận**.
3. Trình duyệt gửi yêu cầu cuối cùng kèm `targetUserId`, `tenantId`, `newRole` từ trạng thái đang giữ trên client.
4. Server chỉ kiểm tra `confirmed: true` rồi cập nhật cơ sở dữ liệu.

Nếu trạng thái client bị sửa từ `targetUserId=Binh` thành một tài khoản khác, từ `newRole=editor` thành `admin`, hoặc đổi tenant, server có thể thực thi một lệnh không tương ứng với nội dung đã hiển thị. Nếu xác nhận chỉ là một cờ boolean, cờ này cũng có thể được tái sử dụng cho một hành động khác.

Cần phân biệt bốn cơ chế liên quan:

| Cơ chế | Câu hỏi cần trả lời | Điều cơ chế đó **không** tự bảo đảm |
|---|---|---|
| **Authorization** | Chủ thể có quyền làm hành động này trên tài nguyên này ngay bây giờ không? | Người dùng đã chủ động xác nhận ý định |
| **Confirmation binding** | Lượt xác nhận này có đúng với ý định thao tác đã chốt không? | Chủ thể vẫn có quyền tại lúc thực thi |
| **Step-up authentication** | Người đang thực hiện đã chứng minh danh tính ở mức bảo đảm phù hợp chưa? | Bằng chứng xác thực đã được liên kết với *giao dịch cụ thể* |
| **Replay / idempotency control** | Cùng ý định có bị thực thi hai lần không? | Mọi tham số hoặc quyền đều hợp lệ |

Vì vậy, một lượt xác nhận hợp lệ **không thay thế** việc kiểm tra authorization. Khi thực thi vẫn phải đánh giá lại quyền RBAC/ABAC và trạng thái của bản ghi.

## 2. Các thành phần phải được liên kết

Hãy coi một yêu cầu xác nhận là một **pending intent** (ý định thao tác đang chờ). Server tạo ý định này sau khi đã xác thực người gọi và chuẩn hóa tham số. Một bản ghi chờ có thể gồm:

| Trường | Tác dụng |
|---|---|
| `confirmationId` | ID ngẫu nhiên, khó đoán, dùng để tham chiếu một lượt xác nhận duy nhất |
| `actorId` | Chủ thể đã tạo ý định, lấy từ phiên xác thực |
| `sessionBinding` | Dấu nhận diện phiên hoặc ngữ cảnh xác thực đã được server quản lý; hạn chế xác nhận từ phiên khác |
| `tenantId` | Ranh giới tenant đã xác minh |
| `action` | Động từ nghiệp vụ chính xác, chẳng hạn `membership.promote_to_admin` |
| `resourceId`, `targetId` | Đối tượng bị tác động và người nhận quyền |
| `payload` | Tham số nghiệp vụ bất biến, ví dụ `newRole=admin` |
| `expectedVersion` | Phiên bản bản ghi đích ở lúc chuẩn bị; phát hiện dữ liệu đã đổi |
| `expiresAt` | Thời điểm hết hiệu lực của xác nhận |
| `status`, `consumedAt` | Trạng thái `pending` / `consumed` / `expired` / `cancelled` |
| `intentDigest` (tùy chọn) | Dấu vân tay của ý định đã chuẩn hóa, phục vụ liên kết bằng chứng step-up và audit |

Cần liên kết các thành phần ở cả **thời điểm chuẩn bị** và **thời điểm thực thi**. Ví dụ, một xác nhận “cấp admin cho Bình tại tenant A” không được dùng để cấp admin cho An, cấp quyền trong tenant B, xóa tài khoản, hoặc đổi quyền của một bản ghi khác.

`confirmationId` không phải là credential cho phép vượt quyền. Kể cả khi người khác có được ID này, server vẫn phải xác minh actor, tenant, session, quyền và các điều kiện còn hiệu lực. Một ID khó đoán chỉ là một phần của phòng vệ.

### Nên cố định những gì?

- **Đối tượng:** ID tài nguyên đích và các quan hệ nghiệp vụ có ý nghĩa.
- **Hành động:** tên action, phương thức nghiệp vụ, cấp quyền hoặc mức độ tác động.
- **Giá trị:** các trường làm thay đổi kết quả, chẳng hạn vai trò mới, số tiền/người nhận khi chuyển khoản, danh sách bản ghi khi xóa hàng loạt.
- **Ngữ cảnh có liên quan:** tenant, actor, session, phương thức step-up, thời hạn.
- **Điều kiện thực thi:** version hoặc trạng thái mong đợi để từ chối một ý định đã cũ.

Không cần lưu toàn bộ HTTP request. Nên lưu **payload nghiệp vụ đã chuẩn hóa và được server kiểm tra**, bởi các khác biệt như thứ tự trường JSON, cách viết Unicode hoặc giá trị mặc định dễ làm việc băm request thô thiếu nhất quán. Nếu dùng digest, tính nó từ định dạng chuẩn đã định nghĩa rõ và vẫn lưu hoặc xác minh được nội dung gốc.

## 3. Luồng chuẩn bị → hiển thị → xác nhận → thực thi

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant S as Server
    participant D as Database

    U->>C: Chọn cấp admin cho thành viên
    C->>S: POST prepare (action + target)
    S->>D: Kiểm tra role, tenant, trạng thái
    S->>D: Lưu pending intent bất biến
    S-->>C: confirmationId + summary + expiresAt
    C-->>U: Hiển thị đúng summary của server
    U->>C: Xác nhận (và step-up nếu yêu cầu)
    C->>S: POST confirm (confirmationId + proof)
    S->>D: Khóa intent, kiểm tra session, TTL, proof
    S->>D: Kiểm tra lại quyền, version; cập nhật + consume
    D-->>S: Commit hoặc rollback
    S-->>C: Kết quả/biên nhận
~~~

**Giai đoạn prepare:**

1. Xác thực người gọi, xác định tenant và kiểm tra quyền ban đầu.
2. Kiểm tra dữ liệu đầu vào, xác minh người nhận/đối tượng thuộc đúng tenant.
3. Tạo bản ghi pending chứa action và payload **bất biến**; tạo ID ngẫu nhiên bằng bộ sinh ngẫu nhiên an toàn; đặt TTL ngắn, chẳng hạn 5 phút (giá trị tùy rủi ro sản phẩm).
4. Tạo **summary từ chính pending intent** để hiển thị: “Bạn sẽ cấp quyền Admin cho Bình (ID …) trong Tổ chức A”. Hệ thống nên hiển thị tên dễ hiểu và định danh đủ phân biệt hai đối tượng cùng tên.

**Giai đoạn confirm:**

1. Chỉ nhận `confirmationId` và bằng chứng xác nhận/step-up cần thiết. Không cho client thay role, target hay tenant của intent đang chờ.
2. Xác thực request và chống CSRF nếu dựa trên cookie phiên; kiểm tra actor, session, tenant, action, TTL và trạng thái chưa sử dụng.
3. Nếu thao tác yêu cầu step-up, kiểm tra bằng chứng hợp lệ **cho chính pending intent**.
4. Đọc lại dữ liệu và quyết định cấp quyền **ngay trước khi ghi**. Nếu quyền, trạng thái hoặc version thay đổi không còn thỏa điều kiện, từ chối và yêu cầu tạo ý định mới.
5. Thực hiện cập nhật, tiêu thụ intent một lần và ghi audit **trong cùng giao dịch** đối với các dữ liệu nội bộ có thể giao dịch cùng nhau.

Nếu người dùng thay đổi lựa chọn trên UI (chọn người khác, sửa vai trò, đổi tenant), phải **prepare lại** và hiển thị lại nội dung. Không dùng xác nhận cũ cho payload mới.

## 4. Ví dụ API: cấp quyền quản trị tenant

Ví dụ dưới đây dùng hai bước để cấp admin cho thành viên `u_binh` trong tenant `t_a`. Đường dẫn và cấu trúc là thiết kế minh họa, không phụ thuộc framework.

### Bước 1: chuẩn bị ý định

~~~http
POST /tenants/t_a/high-risk-actions/prepare
Content-Type: application/json

{
  "action": "membership.promote_to_admin",
  "targetUserId": "u_binh"
}
~~~

Server xác định `actorId` từ phiên, xác minh actor là **owner đang active** của tenant A và thành viên đích hợp lệ, rồi lưu intent có `targetUserId=u_binh`, `newRole=admin` và version hiện tại của thành viên. Vai trò `admin` được ràng buộc bởi **action đã khai báo ở server**; client không thể tùy ý nâng vai trò bằng cách thêm trường ngoài hợp đồng API.

~~~json
{
  "confirmationId": "ci_7nDqvU9r",
  "expiresAt": "2026-11-28T12:10:00Z",
  "summary": {
    "action": "Cấp quyền quản trị",
    "tenant": "Tổ chức A",
    "target": "Bình (u_binh)",
    "newRole": "admin"
  }
}
~~~

ID và thời điểm chỉ mang tính minh họa. Summary cần được render an toàn (escape dữ liệu người dùng) để tránh XSS. Trong thực tế, ID nên được tạo bằng bộ sinh số ngẫu nhiên mật mã, đủ entropy.

### Bước 2: xác nhận

~~~http
POST /tenants/t_a/high-risk-actions/confirm
Content-Type: application/json
X-CSRF-Token: <valid-token>

{
  "confirmationId": "ci_7nDqvU9r",
  "stepUpProof": "<proof-bound-to-this-intent>"
}
~~~

Server tải bản ghi pending theo `confirmationId`, lấy **target và role từ server storage**, rồi kiểm tra lại actor, session, tenant, action, version và điều kiện phân quyền. Không tin vào payload cấp quyền gửi lại từ client ở bước confirm.

Một trường `confirmed: true`, một checkbox được bật hoặc việc client gửi lại nguyên body cũ **không phải** bằng chứng ràng buộc ý định đủ an toàn.

## 5. Thiết kế lưu trữ và thực thi một lần

Có thể triển khai pending intent bằng một bảng dữ liệu:

~~~sql
CREATE TABLE pending_confirmations (
    id                 UUID PRIMARY KEY,
    actor_id           UUID NOT NULL,
    session_hash       BYTEA NOT NULL,
    tenant_id          UUID NOT NULL,
    action             TEXT NOT NULL,
    target_member_id   UUID NOT NULL,
    target_version     BIGINT NOT NULL,
    payload            JSONB NOT NULL,
    intent_digest      BYTEA NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    status             TEXT NOT NULL DEFAULT 'pending',
    consumed_at        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (status IN ('pending', 'consumed', 'expired', 'cancelled'))
);
~~~

Các kiểu UUID giả định hệ thống đang dùng UUID; nếu hệ thống dùng kiểu ID khác thì thay tương ứng. `session_hash` là giá trị ràng buộc phiên được tạo phía server, không nên ghi raw access token hay secret vào database hoặc audit. Cột `intent_digest` có thể dùng để liên kết challenge step-up với bản ghi; bản thân hash **không cấp quyền**.

Mã giả TypeScript sau làm rõ nơi bắt buộc kiểm tra. Các phương thức `tx.*` là **giao diện nghiệp vụ minh họa**, không phải API có sẵn của một ORM:

~~~typescript
type Principal = {
  userId: string;           // từ phiên đã xác thực
  tenantId: string;         // tenant hiện tại đã kiểm tra
  sessionBinding: string;  // định danh phiên do server quản lý
};

async function preparePromoteAdmin(
  db: Db,
  actor: Principal,
  targetUserId: string
) {
  const owner = await db.memberships.find(actor.tenantId, actor.userId);
  const target = await db.memberships.find(actor.tenantId, targetUserId);

  if (!owner || owner.status !== "active" || owner.role !== "owner") {
    throw new ForbiddenError();
  }
  if (!target || target.status !== "active" ||
      target.role === "admin" || target.role === "owner") {
    throw new InvalidTargetError();
  }

  const intent = await db.pendingConfirmations.insert({
    id: secureRandomId(),
    actorId: actor.userId,
    sessionHash: hashSessionBinding(actor.sessionBinding),
    tenantId: actor.tenantId,
    action: "membership.promote_to_admin",
    targetMemberId: target.userId,
    targetVersion: target.version,
    payload: { newRole: "admin" },
    expiresAt: addMinutes(clock.now(), 5),
    status: "pending"
  });

  return {
    confirmationId: intent.id,
    expiresAt: intent.expiresAt,
    summary: makeServerSideSummary(intent, target)
  };
}
~~~

Khi confirm, lấy intent, kiểm tra bảo đảm xác thực bước hai đã liên kết đúng `intentDigest` / `confirmationId`, rồi khóa và cập nhật dữ liệu trong transaction. Không tin vào role được nhúng trong session từ lâu nếu ứng dụng cho phép thu hồi quyền tức thời.

~~~typescript
async function confirmPromoteAdmin(
  db: Db,
  actor: Principal,
  confirmationId: string,
  stepUpProof: StepUpProof
) {
  // verifyIntentProof kiểm tra và ghi nhận bằng chứng theo đúng intent.
  // Phần tạo challenge/đối chiếu chữ ký triển khai riêng, không do client tự xác nhận.
  const verified = await verifyIntentProof(actor, confirmationId, stepUpProof);

  return db.transaction(async (tx) => {
    const intent = await tx.pendingConfirmations.lockById(confirmationId);
    // lockById tương ứng SELECT ... FOR UPDATE.

    if (!intent || intent.status !== "pending" ||
        intent.expiresAt <= clock.now()) {
      throw new InvalidConfirmationError();
    }

    if (intent.actorId !== actor.userId ||
        intent.tenantId !== actor.tenantId ||
        !constantTimeMatch(
          intent.sessionHash,
          hashSessionBinding(actor.sessionBinding)
        ) ||
        intent.action !== "membership.promote_to_admin") {
      throw new ForbiddenError();
    }

    // Bằng chứng step-up phải thuộc đúng ý định, chưa bị tiêu thụ,
    // có đủ độ mạnh và được kiểm tra một lần tại server.
    await tx.stepUpProofs.requireAndConsume({
      verified,
      actorId: actor.userId,
      confirmationId: intent.id,
      digest: digestCanonicalIntent(intent)
    });

    const owner = await tx.memberships.lock(
      intent.tenantId,
      intent.actorId
    );
    const target = await tx.memberships.lock(
      intent.tenantId,
      intent.targetMemberId
    );

    if (!owner || owner.status !== "active" || owner.role !== "owner" ||
        !target || target.status !== "active" ||
        target.role === "admin" || target.role === "owner" ||
        target.version !== intent.targetVersion) {
      throw new StaleOrUnauthorizedError();
    }

    // Cập nhật có kiểm tra version để tránh dùng snapshot cũ.
    const changed = await tx.memberships.promoteToAdminIfVersion(
      intent.tenantId,
      intent.targetMemberId,
      intent.targetVersion
    );
    if (changed !== 1) throw new StaleOrUnauthorizedError();

    await tx.pendingConfirmations.consume(intent.id);
    await tx.audit.insertAuthorizationEvent({
      actorId: actor.userId,
      tenantId: intent.tenantId,
      targetMemberId: intent.targetMemberId,
      action: intent.action,
      result: "success",
      confirmationId: intent.id
    });
    return { result: "success", confirmationId: intent.id };
  });
}
~~~

Trong hệ thống thật, **mọi** đường cập nhật role cần tuân thủ khóa/giao dịch và kiểm tra policy đồng nhất. Phương thức `promoteToAdminIfVersion` cần kiểm tra version trong điều kiện UPDATE, tăng version sau khi cập nhật, và không được chuyển `owner` thành `admin`. Các thành phần khác của chính sách (chẳng hạn giới hạn số owner, trạng thái tenant, policy version, phân quyền theo đối tượng) cũng cần được đánh giá lại. Nếu chính sách thay đổi sau prepare, nên từ chối intent cũ và buộc prepare lại.

**Vì sao dùng transaction và khóa hàng?** Hai request confirm gửi gần như đồng thời không được cùng thấy `pending` rồi cùng thực thi. Với `SELECT ... FOR UPDATE`, request thứ hai phải chờ request thứ nhất hoàn tất; sau đó nó thấy `consumed` và không cập nhật lần nữa. Điều kiện version bảo vệ thêm cho bản ghi đích trước cập nhật. Nếu transaction thất bại, cập nhật role và đánh dấu consumed đều rollback.

Nếu thao tác bao gồm tác dụng phụ ngoài database (gửi thông báo, gọi nhà cung cấp thanh toán, xóa tài nguyên cloud), không thể giả định transaction database tự rollback được tác vụ bên ngoài. Nên ghi **outbox event trong cùng transaction**, xử lý bên ngoài bằng consumer có idempotency key và cơ chế retry thích hợp.

## 6. Step-up phải liên kết với đúng giao dịch khi cần bảo đảm mạnh

Một số thao tác đòi hỏi xác thực bổ sung, chẳng hạn đổi chủ sở hữu, hạ mức bảo vệ dữ liệu, cấp role quyền lực cao, xoá toàn bộ tenant hoặc chuyển tiền.

**Chỉ kiểm tra “đã làm MFA trong 10 phút”** có thể đáp ứng một chính sách reauthentication theo phiên, nhưng chưa chứng minh rằng người dùng đã xác nhận **đúng nội dung giao dịch đang thực hiện**. Nếu sản phẩm yêu cầu *transaction-specific confirmation*, cần liên kết bằng chứng step-up với intent bất biến:

1. Server tạo challenge gắn với `confirmationId`, `intentDigest`, actor và phiên; challenge có TTL, chỉ sử dụng một lần.
2. Giao diện hiển thị nội dung mà server sẽ thực thi. Với thao tác nhạy cảm, cần xác nhận đúng các trường trọng yếu như người nhận, số tiền, tenant hoặc role.
3. Server kiểm tra proof/chữ ký/challenge theo phương thức xác thực được chọn, gắn kết quả với **chính intent** rồi đánh dấu proof đã sử dụng một lần.
4. Sau đó kiểm tra lại authorization và tình trạng tài nguyên trước khi commit.

Ví dụ, WebAuthn có thể chứng minh người dùng kiểm soát một authenticator và đã đáp ứng user verification khi được yêu cầu. Ứng dụng có thể lưu quan hệ giữa challenge WebAuthn và digest của intent phía server để kiểm tra sự liên kết. Tuy nhiên, **WebAuthn thông thường không tự bảo đảm authenticator đã hiển thị nội dung giao dịch**; nếu cần bằng chứng người dùng xem và duyệt chính các trường đó trên thiết bị tin cậy, phải thiết kế thêm quy trình hiển thị/ký giao dịch phù hợp.

SMS OTP hoặc TOTP chỉ được nhập lại trong phiên, không ràng buộc riêng với intent, cũng không tự trở thành bằng chứng đồng ý với mọi trường của giao dịch. Phân biệt rõ mức bảo đảm của từng thiết kế và mô hình đe dọa đã chọn.

## 7. Những trường hợp dễ làm đứt liên kết

| Sai sót | Rủi ro | Cách xử lý |
|---|---|---|
| Confirm gửi lại `targetId`, `newRole` và server dùng trực tiếp | Thay người nhận hoặc nâng quyền ngoài nội dung đã duyệt | Lưu payload ở server, confirm chỉ tra pending intent |
| Chỉ lưu `confirmed: true` theo user | Dùng xác nhận của thao tác này cho thao tác khác | Tạo confirmationId riêng cho mỗi ý định đã cố định |
| Intent không ràng buộc actor/session | Người khác dùng ID để xác nhận | Kiểm tra actor, tenant, sessionBinding, proof |
| Không có TTL hoặc cờ consumed | Xác nhận bị gửi lại, gửi muộn | Giới hạn thời gian và consume nguyên tử |
| UI tự dựng summary khác payload server | Người dùng thấy một việc, server làm việc khác | Summary tạo từ cùng bản ghi ý định bất biến |
| Check role tại prepare, không check khi confirm | Quyền bị thu hồi nhưng lệnh vẫn được thực thi | Tái kiểm tra RBAC/ABAC/tenant tại commit |
| Resource đổi sau khi prepare | Xử lý nhầm trạng thái hoặc giá trị mới | Kiểm tra version/trạng thái, từ chối stale intent |
| Step-up dùng chung cho mọi action | Proof của ý định A xác nhận ý định B | Gắn proof với action + intentDigest và chống replay |
| Chỉ xác nhận ở frontend | API bị gọi trực tiếp hoặc vượt qua JS | Bắt buộc kiểm tra ở server |
| Dùng signed token nhưng không theo dõi replay | Token hợp lệ bị dùng nhiều lần | Có trạng thái one-time/revocation hoặc kho lưu consumed |
| Batch chỉ ràng buộc số lượng, không ràng buộc tập đối tượng | Đổi các đối tượng bị tác động giữ nguyên count | Chốt danh sách ID/điều kiện chọn và version hoặc snapshot rõ ràng |

Với thao tác hàng loạt, cần xác định nghĩa của “đã chọn”: tập ID cụ thể hay một bộ lọc thay đổi theo thời gian. Nếu giao diện hiển thị 27 bản ghi đã chọn, việc server chạy lại một truy vấn động rồi xóa 31 bản ghi sau đó là **thay đổi ý định**, dù người dùng vẫn bấm nút xác nhận như cũ. Thiết kế cần đóng băng tập mục tiêu hoặc cảnh báo khi kết quả thay đổi và yêu cầu xác nhận lại.

Nếu chọn dùng **token tự chứa có chữ ký** thay cho pending intent trong database, token phải xác thực toàn vẹn tất cả trường ràng buộc, kiểm tra `aud`/`purpose`, actor, tenant, thời hạn và cách sử dụng một lần. Chữ ký **không tự giải quyết replay, thu hồi quyền hoặc trạng thái dữ liệu cũ**; hệ thống vẫn cần biện pháp server-side tương ứng.

## 8. Thiết kế phản hồi, kiểm toán và trải nghiệm người dùng

Giao diện xác nhận nên trình bày các thuộc tính tác động trực tiếp đến quyết định: **hành động, tài nguyên, người chịu tác động, tenant, giá trị mới, hậu quả và tính khó khôi phục**. Không dùng thông báo chung chung “Tiếp tục?” cho mọi thao tác. Nếu có tên trùng, nên có thêm ID hoặc email đã che phù hợp để phân biệt. Dữ liệu render phải được escape chống XSS.

Khi intent hết hạn hoặc dữ liệu đã đổi, trả phản hồi rõ ràng, ví dụ “Nội dung hoặc quyền truy cập đã thay đổi. Vui lòng kiểm tra và xác nhận lại.” Không âm thầm tạo một intent khác và tiếp tục xử lý bằng cú nhấp cũ.

Một quy ước API khả thi:

- **401 Unauthorized:** không có phiên xác thực hợp lệ.
- **403 Forbidden:** người gọi hiện không có quyền thao tác.
- **404 Not Found:** có thể dùng khi muốn che giấu sự tồn tại của một resource/intent không thuộc quyền người gọi.
- **409 Conflict:** dữ liệu hoặc version của tài nguyên đã thay đổi, cần tạo intent mới.
- **410 Gone** hoặc **409 Conflict:** intent đã hết hạn hoặc đã tiêu thụ; chọn quy ước nhất quán và tránh rò rỉ thông tin.
- **200/201/204:** hoàn thành; nếu nhận lại request sau khi phản hồi thành công bị mất, có thể trả biên nhận đã xử lý **cho đúng actor và intent**, không thực thi lại.

Audit cần lưu tối thiểu các trường thích hợp: `actorId`, `tenantId`, `action`, `targetId`, `confirmationId`, dấu vân tay ý định, thời điểm prepare/confirm, kết quả, lý do từ chối đã chuẩn hóa và correlation ID. **Không ghi raw OTP, WebAuthn secret, session token hoặc thông tin nhạy cảm không cần thiết**. Quyền xem audit và thời gian lưu cũng là thành phần của chính sách bảo mật.

Việc giảm số lượt xác nhận lặp lại là mục tiêu UX hợp lý, nhưng không nên bỏ liên kết đối với thao tác thực sự có rủi ro cao. Mức step-up, TTL và nội dung summary cần phù hợp với mức ảnh hưởng của action.

## 9. Ma trận kiểm thử confirmation binding

Kiểm thử trên API thực tế với ít nhất hai tenant, hai chủ thể, nhiều phiên và nhiều bản ghi đích. Không chỉ kiểm tra một hàm so sánh token trong unit test.

| Tình huống | Kỳ vọng |
|---|---|
| Owner tenant A chuẩn bị và xác nhận đúng target, cùng session, còn hạn | Thành công đúng một lần |
| Cùng confirmationId gửi hai lần liên tiếp | Chỉ một lần thay đổi dữ liệu |
| Hai request confirm đồng thời | Chỉ một giao dịch được ghi; request còn lại không lặp tác động |
| Attacker thay `targetUserId` hoặc `newRole` trong confirm | Không ảnh hưởng payload đã lưu; tốt hơn là reject field ngoài schema |
| Dùng ID xác nhận của tenant A trong tenant B | Từ chối |
| Người B lấy confirmationId của người A | Từ chối, không tiết lộ dữ liệu của A |
| Cùng actor nhưng session khác khi policy yêu cầu ràng buộc phiên | Từ chối |
| Confirmation đã quá hạn | Không thực thi, yêu cầu prepare lại |
| Owner bị thu hồi quyền sau prepare | Từ chối ở confirm |
| Thành viên đích đổi role/version sau prepare | Từ chối stale intent |
| Step-up proof tạo cho intent khác | Từ chối |
| Step-up proof đã được sử dụng | Từ chối |
| Thiếu CSRF token khi dùng cookie phiên | Từ chối request gây thay đổi |
| Xác nhận thành công nhưng client không nhận response | Retry không làm lặp tác động |
| Audit hoặc outbox trong transaction thất bại | Rollback nhất quán theo chính sách |
| Batch target thay đổi sau prepare | Không tác động lên tập mục tiêu ngoài phần đã xác nhận |

Ngoài trường hợp hợp lệ, cần có thử nghiệm fuzz dữ liệu đầu vào, nhiều action có cấu trúc payload gần giống nhau, chuyển user/tenant giữa các bước, tái sử dụng ID sau logout, thay đổi quyền trong khi confirm, và kiểm thử bằng đúng role database của ứng dụng (nếu dùng Row-Level Security).

## 10. Checklist triển khai

1. **Chuẩn hóa và đóng băng intent phía server** ngay tại prepare; tạo summary từ chính intent đó.
2. **Ràng buộc đủ subject–action–resource–context**: actor, tenant, session, action, target và toàn bộ tham số nghiệp vụ quan trọng.
3. **Đặt TTL và giới hạn sử dụng một lần**; tạo ID/challenge có độ ngẫu nhiên an toàn.
4. **Xác nhận lại authorization tại thời điểm thực thi**, bao gồm vai trò tenant, quyền đối tượng, trạng thái và version cần thiết.
5. **Gắn step-up proof với intent** nếu cần xác nhận riêng cho giao dịch; phân biệt khả năng xác thực danh tính và xác thực ý định.
6. **Khóa/consume/cập nhật nguyên tử**, thiết kế idempotency cho retry, dùng outbox cho hiệu ứng ngoài database.
7. **Chống CSRF, XSS, rò rỉ qua lỗi/log** và kiểm tra mọi trường hợp cross-user/cross-tenant/replay/race.
8. **Từ chối khi có thay đổi**, hiển thị thông tin mới và yêu cầu người dùng xác nhận lại.

### Tự kiểm tra

- Vì sao một hộp thoại có hai nút “Hủy” và “Đồng ý” chưa bảo đảm confirmation binding?
- Nếu người dùng đã hoàn tất MFA 5 phút trước, điều đó chứng minh được những gì và chưa chứng minh được những gì về yêu cầu cấp admin hiện tại?
- Khi actor bị mất quyền owner hoặc member đích đổi role sau khi chuẩn bị, server phải xử lý xác nhận cũ thế nào?
- Làm thế nào để bảo đảm hai request confirm đồng thời không dẫn đến hai lần chuyển tiền, cấp quyền hoặc xóa dữ liệu?
- Vì sao dùng chữ ký HMAC cho payload mà không theo dõi one-time state vẫn có thể dẫn tới replay?

**Điểm cần ghi nhớ:** một xác nhận đáng tin cậy phải chỉ đến **một ý định bất biến, còn hiệu lực, của đúng chủ thể và ngữ cảnh**, và được kiểm tra lại quyền trước khi thực thi. Ràng buộc này biến thao tác “người dùng vừa bấm Đồng ý” thành một quyết định có thể đối chiếu, kiểm toán và thực thi an toàn ngay cả khi client, quyền hoặc dữ liệu thay đổi giữa hai bước.
