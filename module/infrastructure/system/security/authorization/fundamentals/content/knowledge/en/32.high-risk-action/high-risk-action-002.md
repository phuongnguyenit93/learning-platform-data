# Step-up authorization: Tăng mức bảo đảm trước hành động rủi ro cao

## 1. Vì sao cần step-up authorization?

Một người dùng có thể được phép thực hiện một loại thao tác nhưng **chưa nên được thực thi ngay** trong mọi tình huống. Chẳng hạn, nhân viên tài chính được phân quyền sửa thông tin nhà cung cấp; tuy nhiên, khi thay đổi tài khoản ngân hàng nhận tiền, hệ thống cần kiểm tra bổ sung trước khi ghi thay đổi. Tương tự, quản trị viên có thể quản lý người dùng hằng ngày, nhưng hành động cấp quyền quản trị cao nhất hoặc tắt nhật ký kiểm toán cần mức bảo đảm cao hơn.

Trong chương **High-risk action** của module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, *step-up authorization* là cơ chế yêu cầu thêm một hoặc nhiều điều kiện trước khi cho phép hành động có rủi ro cao. Điều kiện có thể là xác thực lại bằng yếu tố mạnh hơn, xác nhận giao dịch cụ thể, phê duyệt của người có thẩm quyền khác, hoặc quyền nâng tạm thời được cấp theo chính sách.

Mục tiêu là ra quyết định theo đủ **chủ thể (subject), hành động (action), tài nguyên (resource), ngữ cảnh (context)**, kết hợp quyền vai trò (RBAC), thuộc tính (ABAC), quyền trên đối tượng và ranh giới tenant. Cả quyết định lẫn việc chặn thực thi phải nằm ở phía server.

Sau bài này, người học có thể:

1. Phân biệt **step-up authentication** và **step-up authorization**.
2. Xác định hành động nào cần tăng mức bảo đảm, dựa trên rủi ro và chính sách.
3. Thiết kế luồng yêu cầu, thử thách, xác nhận và thực thi gắn với **một hành động cụ thể**.
4. Kết hợp MFA, xác thực lại, phê duyệt hai người và quyền tạm thời mà không tạo lối tắt phân quyền.
5. Bảo vệ luồng trước replay, TOCTOU, IDOR/BOLA, lạm dụng phiên, thay đổi payload và truy cập chéo tenant.
6. Ghi audit và xây dựng kiểm thử cả trường hợp được phép lẫn bị từ chối.

## 2. Phân biệt ba khái niệm dễ nhầm

| Cơ chế | Câu hỏi cốt lõi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai đang đăng nhập? | Kiểm tra phiên, access token hoặc phiên đăng nhập hợp lệ |
| **Step-up authentication** | Danh tính được xác minh với mức bảo đảm đủ cao, đủ gần thời điểm thao tác chưa? | Yêu cầu passkey/WebAuthn trước khi đổi tài khoản ngân hàng |
| **Authorization** | Chủ thể này có được làm hành động đó trên tài nguyên này trong ngữ cảnh hiện tại không? | Kiểm tra quyền sửa nhà cung cấp thuộc tenant và bộ phận của người dùng |
| **Step-up authorization** | Đối với hành động đã qua kiểm tra quyền cơ bản, cần thêm bằng chứng/điều kiện nào để cho phép thực thi? | Đòi xác thực mạnh và phê duyệt độc lập cho thay đổi có giá trị cao |

**Step-up authentication là một cách đáp ứng yêu cầu của step-up authorization, không thay thế quyết định phân quyền.** Người dùng nhập mã OTP thành công không tự động có quyền xóa dữ liệu của tenant khác. Người không có quyền nền tảng phải bị từ chối trước; không đưa họ qua MFA rồi cấp quyền vì MFA thành công.

Step-up authorization cũng không nhất thiết là **tăng role vĩnh viễn**. Với nhiều thao tác, quyền hiện có vẫn giữ nguyên; server chỉ cho phép giao dịch sau khi điều kiện bổ sung được thỏa. Nếu hệ thống cấp quyền đặc quyền tạm thời (just-in-time elevation), cần coi quyền đó là một tài nguyên có phạm vi, thời hạn và kiểm toán riêng.

### Ví dụ đối chiếu

- **Thông thường:** Alice có quyền xem cấu hình hệ thống của tenant A, nên được xem cấu hình mà không cần thao tác bổ sung.
- **Nhạy cảm:** Alice có quyền đề xuất đổi khóa API sản xuất. Hệ thống yêu cầu passkey vừa xác minh và quyền thực thi thay đổi.
- **Cực kỳ nhạy cảm:** Alice yêu cầu tắt một cơ chế bảo vệ. Chính sách yêu cầu xác thực mạnh, người phê duyệt độc lập và giới hạn thời gian thực thi.
- **Không có quyền:** Bob thuộc tenant B tìm thấy ID tài nguyên tenant A. Bob bị từ chối ngay cả khi có thể hoàn thành mọi yếu tố xác thực của chính mình.

## 3. Khi nào cần yêu cầu step-up?

Nên phân loại dựa trên **tác động của hành động và ngữ cảnh thực tế** thay vì yêu cầu step-up trên mọi nút bấm:

| Hành động | Rủi ro đặc trưng | Điều kiện step-up có thể áp dụng |
| --- | --- | --- |
| Đổi mật khẩu, email đăng nhập, phương thức MFA | Chiếm tài khoản, khóa chủ tài khoản | Xác thực lại mạnh; thông báo thay đổi |
| Tạo hoặc tiết lộ khóa API, token đặc quyền | Rò rỉ quyền truy cập có thể tái sử dụng | Xác thực lại, phạm vi khóa tối thiểu, audit |
| Nâng role thành admin, sửa policy authorization | Leo thang đặc quyền | Xác thực mạnh, phê duyệt độc lập hoặc cơ chế JIT |
| Export dữ liệu cá nhân hàng loạt | Thất thoát dữ liệu | Quyền export riêng, xác thực lại, giới hạn khối lượng |
| Xóa dữ liệu sản xuất, tắt bảo vệ hoặc audit | Mất dữ liệu, phá khả năng điều tra | Xác thực mạnh, xác nhận nội dung, phê duyệt |
| Đổi tài khoản nhận tiền, chuyển khoản lớn | Chuyển tiền sai người | Xác thực mạnh gắn với chi tiết giao dịch; có thể cần hai người phê duyệt |
| Truy cập dữ liệu bí mật hoặc nhạy cảm | Lộ bí mật kinh doanh | Mức bảo đảm cao, mục đích hợp lệ, giới hạn phiên |

Các điều kiện trên là **ví dụ chính sách**, không phải mức bắt buộc áp dụng cho mọi tổ chức. Cần xây dựng threat model và quy tắc theo mức độ nhạy cảm, yêu cầu pháp lý, loại người dùng và khả năng bảo vệ của phương thức xác thực.

### Thuộc tính rủi ro theo ngữ cảnh

Một policy có thể xem xét:

- **Subject:** role, nhóm, quyền trên đối tượng, tenant, mức bảo đảm danh tính hiện tại, trạng thái nhân viên.
- **Action:** xem, sửa, xóa, xuất, chia sẻ, chuyển quyền, cấp đặc quyền.
- **Resource:** đối tượng cụ thể, tenant sở hữu, mức phân loại dữ liệu, trạng thái, phiên bản, quy mô ảnh hưởng.
- **Context:** số tiền, số bản ghi, thời điểm, độ mới của lần xác thực, loại thiết bị, tín hiệu bất thường, thay đổi người thụ hưởng, vùng mạng.
- **Risk signals:** phiên đăng nhập mới, thay đổi bất thường, thiết bị chưa tin cậy, số lần thử liên tiếp; tín hiệu không chắc chắn phải được xử lý theo chính sách rõ ràng.

IP address, device fingerprint và vị trí địa lý chỉ nên là **tín hiệu phụ**, vì có thể thay đổi hoặc bị giả mạo. Không dùng chúng làm bằng chứng duy nhất để bỏ qua bước xác thực mạnh.

## 4. Mô hình quyết định theo chính sách

Thay vì trả về mỗi giá trị Boolean, policy engine có thể trả về một quyết định kèm **nghĩa vụ thực thi (obligations)**:

| Decision | Ý nghĩa | Xử lý của server |
| --- | --- | --- |
| **DENY** | Chủ thể không đủ quyền nền tảng, vượt tenant/scope, hoặc bị policy cấm | Từ chối; không cấp challenge nhằm “mở khóa” quyền |
| **ALLOW** | Đủ quyền và ngữ cảnh không đòi xác nhận bổ sung | Thực thi với kiểm tra dữ liệu và tính nhất quán thông thường |
| **REQUIRE_STEP_UP** | Có quyền nền tảng nhưng cần bằng chứng xác thực bổ sung | Tạo challenge liên kết đúng hành động |
| **REQUIRE_APPROVAL** | Có quyền khởi tạo nhưng cần người phê duyệt khác | Tạo yêu cầu chờ phê duyệt; kiểm tra quyền của người duyệt |
| **REQUIRE_STEP_UP_AND_APPROVAL** | Cần cả xác thực mạnh và phê duyệt | Chỉ thực thi khi mọi điều kiện độc lập đều đạt |

Đây là cách biểu diễn minh họa. Khi triển khai, nên chuẩn hóa mã trạng thái, lý do và nghĩa vụ, đồng thời xác định rõ chính sách nào có quyền đưa ra kết quả cuối cùng.

**Nguyên tắc ưu tiên:** mọi điều kiện cấm bắt buộc (tenant khác, quyền nền tảng thiếu, tài nguyên bị khóa) phải dẫn tới **DENY**; bằng chứng xác thực hoặc sự đồng ý của người khác không được biến DENY thành ALLOW trái chính sách.

### Ví dụ chính sách cho thay đổi người thụ hưởng

Giả sử Alice là Finance Editor của tenant T-A:

1. Nếu tài khoản nhà cung cấp không thuộc T-A → **DENY**.
2. Nếu Alice không có quyền cập nhật đối tượng nhà cung cấp cụ thể → **DENY**.
3. Nếu chỉ sửa nhãn nội bộ không nhạy cảm → có thể **ALLOW**.
4. Nếu đổi số tài khoản nhận tiền → **REQUIRE_STEP_UP** với xác thực mạnh, vừa thực hiện.
5. Nếu đồng thời thay đổi tài khoản nhận tiền của nhà cung cấp có giá trị giao dịch vượt ngưỡng nội bộ → **REQUIRE_STEP_UP_AND_APPROVAL**.
6. Nếu Alice tự đóng vai người phê duyệt trong quy trình bắt buộc tách nhiệm vụ → **DENY** thao tác phê duyệt đó.

Trong trường hợp có nhiều chính sách áp dụng, phải hợp nhất theo nguyên tắc không bỏ sót nghĩa vụ bắt buộc. Một policy nói ALLOW không được vô tình ghi đè nghĩa vụ step-up của policy nhạy cảm hơn.

## 5. Luồng xử lý từ yêu cầu tới thực thi

~~~mermaid
flowchart TD
    A[Nhận yêu cầu hành động rủi ro cao] --> B[Xác thực phiên và lấy principal đáng tin cậy]
    B --> C[Tải resource theo tenant và kiểm tra quyền nền tảng]
    C --> D{Kết quả policy?}
    D -- DENY --> X[Từ chối và ghi audit]
    D -- ALLOW --> I[Kiểm tra điều kiện tại thời điểm ghi]
    D -- Cần step-up --> E[Tạo challenge gắn với giao dịch]
    E --> F[Người dùng xác minh bằng phương thức được yêu cầu]
    F --> G{Bằng chứng hợp lệ?}
    G -- Không --> X
    G -- Có --> H{Có cần phê duyệt độc lập?}
    H -- Có --> P[Xác minh người phê duyệt và quyết định]
    P --> I
    H -- Không --> I
    I --> J{Quyền, dữ liệu và nghĩa vụ còn hợp lệ?}
    J -- Không --> X
    J -- Có --> K[Tiêu thụ challenge một lần và thực thi atomically]
    K --> L[Ghi audit và trả kết quả]
~~~

Đây là hai lần kiểm tra có mục đích khác nhau:

- **Khi nhận yêu cầu:** ngăn người thiếu quyền bắt đầu luồng và xác định cần bổ sung bằng chứng nào.
- **Ngay trước lúc thực thi:** đảm bảo người dùng chưa bị thu hồi quyền, đối tượng chưa thay đổi, điều kiện rủi ro chưa tăng và challenge vẫn gắn đúng giao dịch.

Việc kiểm tra lần đầu không đủ vì giữa hai thời điểm có thể xảy ra **time-of-check to time-of-use (TOCTOU)**: quyền bị thu hồi, người nhận tiền bị đổi, tài nguyên chuyển trạng thái, hoặc policy được cập nhật.

## 6. Challenge phải ràng buộc với hành động cụ thể

Một challenge tốt trả lời câu hỏi: **ai xác nhận điều gì, trên tài nguyên nào, vào lúc nào và để thực hiện chính xác thao tác nào?**

Các dữ liệu nên lưu **ở server**:

| Trường | Ý nghĩa |
| --- | --- |
| challengeId ngẫu nhiên, khó đoán | Tham chiếu nội bộ cho lần xác minh |
| actorId, tenantId, sessionId | Người yêu cầu và ngữ cảnh phiên đáng tin cậy |
| action, resourceType, resourceId | Hành động và đối tượng được xác nhận |
| resourceVersion | Phát hiện đối tượng bị sửa giữa lúc tạo challenge và thực thi |
| transactionDigest | Dấu vân tay của nội dung giao dịch đã chuẩn hóa |
| requiredAssurance | Phương thức hoặc mức bảo đảm được policy yêu cầu |
| policyVersion / requirements | Chính sách và nghĩa vụ lúc tạo yêu cầu |
| createdAt, expiresAt, status | Thời hạn và trạng thái Pending/Verified/Consumed/Expired |
| approvalRequirement, approvalState | Quy tắc phê duyệt, người được phép phê duyệt nếu cần |

**Transaction binding** đặc biệt quan trọng với hành động thay đổi đích nhận tiền hoặc chuyển quyền. Nếu người dùng xác nhận “đổi tài khoản sang A”, bằng chứng đó không thể được tái sử dụng để “đổi tài khoản sang B”.

Một transactionDigest có thể được tính từ nội dung **chuẩn hóa ở server**, chẳng hạn:

~~~text
tenantId = T-A
actorId = alice
action = payee:change-bank-account
resourceId = vendor-421
resourceVersion = 8
newBankAccount = tài khoản đích đã được chuẩn hóa
newBankCode = mã ngân hàng đã được chuẩn hóa
~~~

Tạo digest bằng thuật toán băm mật mã phù hợp với dữ liệu được chuẩn hóa một cách xác định. Khi các trường có cấu trúc dễ đoán hoặc nhạy cảm, nên dùng HMAC với khóa phía server thay vì dùng hash thường làm định danh công khai. Không đưa số tài khoản, secret, OTP, access token hoặc nội dung nhạy cảm vào URL hay log.

Một challenge thông thường cần **TTL ngắn** (ví dụ năm phút theo chính sách), **chỉ dùng một lần**, gắn với chủ thể/phiên và một hành động đã được định danh. Thời hạn này chỉ là ví dụ cấu hình, không phải chuẩn bắt buộc cho mọi tình huống.

### Xác minh lại gần thời điểm thao tác

Kết quả xác minh phải được server hoặc hệ thống xác thực tin cậy chứng nhận, có thời điểm thực hiện, phương thức và thông tin đủ để kiểm tra việc liên kết với challenge. Không tin một cờ client gửi kiểu **mfaPassed: true**. Cũng không chỉ nhìn việc người dùng đăng nhập từ nhiều giờ trước rồi coi đó là step-up cho mọi thao tác về sau.

Với rủi ro cao, nên ưu tiên phương thức chống phishing như WebAuthn/passkey với xác minh chủ thể; phương thức OTP có thể vẫn được dùng trong một số chính sách nhưng có hạn chế trước phishing và tấn công chuyển tiếp mã. Tùy loại hành động, xác thực mạnh có thể cần kết hợp xác nhận rõ **chi tiết giao dịch** cho người dùng.

## 7. Thiết kế API step-up

Ví dụ API đổi tài khoản ngân hàng nhà cung cấp:

| API | Vai trò |
| --- | --- |
| **POST /api/payees/:id/bank-account-change-requests** | Kiểm tra quyền nền tảng; tạo yêu cầu và challenge nếu cần |
| **POST /api/step-up/challenges/:id/verify** | Chuyển dữ liệu xác minh cho dịch vụ đáng tin cậy kiểm tra và ghi trạng thái |
| **POST /api/payee-change-requests/:id/approvals** | Người phê duyệt độc lập xác nhận hoặc từ chối giao dịch cụ thể |
| **POST /api/payee-change-requests/:id/commit** | Kiểm tra lại quyền, trạng thái và bằng chứng; thực thi một lần |

Các endpoint trên chỉ là ví dụ cấu trúc API. Tất cả đều phải xác thực ở server, kiểm tra tenant và quyền trên **đúng request ID, payee ID hoặc challenge ID**. Client không được tự cung cấp actorId, tenantId, role hoặc loại phương thức xác minh mà server phải chấp nhận.

### Mẫu xử lý TypeScript (minh họa)

~~~typescript
type Principal = {
  userId: string;
  tenantId: string;
  sessionId: string;
};

type Command = {
  payeeId: string;
  newAccount: string;
  bankCode: string;
};

type Decision =
  | { kind: "DENY"; reasonCode: string }
  | { kind: "ALLOW" }
  | {
      kind: "REQUIRE_STEP_UP";
      assurance: "PHISHING_RESISTANT";
      approvalRequired: boolean;
    };

// request.authContext được tạo sau khi middleware xác thực
// server-side, không được lấy principal trực tiếp từ request body.
async function initiateBankChange(
  principal: Principal,
  input: Command
) {
  const payee = await payeeRepo.findByIdAndTenant(
    input.payeeId,
    principal.tenantId
  );
  if (!payee) throw new Error("NOT_FOUND");

  const command = normalizeAndValidateBankChange(input);
  const decision: Decision = await policy.evaluate({
    subject: principal,
    action: "payee:change-bank-account",
    resource: payee,
    context: { command }
  });

  if (decision.kind === "DENY") {
    throw new Error("FORBIDDEN");
  }

  if (decision.kind === "ALLOW") {
    // Chỉ dùng khi policy thực sự cho phép hành động này
    // thực thi ngay; applyWithRecheck tự tái kiểm tra quyền.
    return payeeService.applyWithRecheck(
      principal,
      payee,
      command
    );
  }

  return changeRequestRepo.create({
    actorId: principal.userId,
    tenantId: principal.tenantId,
    sessionId: principal.sessionId,
    resourceId: payee.id,
    resourceVersion: payee.version,
    action: "payee:change-bank-account",
    commandEncrypted: encryptForStorage(command),
    commandDigest: hmacCanonical(command, payee, principal),
    requiredAssurance: decision.assurance,
    approvalRequired: decision.approvalRequired,
    status: "PENDING",
    expiresAt: serverNowPlusMinutes(5)
  });
}

async function commitBankChange(
  principal: Principal,
  requestId: string,
  proofHandle: string
) {
  // Bằng chứng được xác minh bởi dịch vụ step-up ở server.
  // Phải gắn với requestId, phiên và nội dung giao dịch.
  const verifiedProof = await stepUpVerifier.verifyHandle({
    proofHandle,
    principal,
    requestId
  });
  if (!verifiedProof) throw new Error("STEP_UP_REQUIRED");

  // Helper này phải khóa và kiểm tra trạng thái trong transaction.
  return changeRequestRepo.consumeAndApplyAtomically(
    requestId,
    async (tx, changeRequest) => {
      assertSameActorTenantAndSession(changeRequest, principal);
      assertPendingAndNotExpired(changeRequest);
      assertProofMatchesRequest(verifiedProof, changeRequest);
      await assertIndependentApprovalIfRequired(
        tx,
        changeRequest
      );

      const payee = await tx.payees.findForUpdate(
        changeRequest.resourceId,
        principal.tenantId
      );
      assertResourceVersion(payee, changeRequest.resourceVersion);
      assertSameDigest(
        changeRequest,
        decryptForExecution(changeRequest.commandEncrypted),
        payee,
        principal
      );

      // Đánh giá lại theo quyền và policy mới nhất.
      await policy.assertCanCommitWithEvidence({
        subject: principal,
        resource: payee,
        action: changeRequest.action,
        request: changeRequest,
        proof: verifiedProof,
        transaction: tx
      });

      await tx.payees.applyBankChange(changeRequest);
      await tx.changeRequests.markConsumed(requestId);
      await tx.audit.appendBankChangeEvent(changeRequest);
      return { status: "COMPLETED" };
    }
  );
}
~~~

Trong đoạn mã, các hàm như **stepUpVerifier.verifyHandle**, **consumeAndApplyAtomically**, **assertIndependentApprovalIfRequired** và **policy.assertCanCommitWithEvidence** là giao diện khái niệm; phải triển khai đầy đủ trước khi dùng trong sản phẩm. Hệ thống thực tế cần kiểm tra proof chưa bị dùng cho giao dịch khác, yêu cầu xác thực đủ mạnh, chưa hết hạn, không bị thu hồi, và độ mới phù hợp với chính sách hiện hành.

Một lần ghi phải **tiêu thụ challenge và thay đổi dữ liệu một cách nguyên tử**, có kiểm soát cạnh tranh. Nếu tác động tới hệ thống ngoài database (gửi tiền, gọi đối tác), cần dùng idempotency key và cách ghi sự kiện/outbox phù hợp để tránh thực thi hai lần khi retry; không thể dựa vào một database transaction đơn lẻ để hoàn tác một lệnh đã gửi ra ngoài.

## 8. Step-up bằng xác thực, phê duyệt và quyền tạm thời

### 8.1. Xác thực bổ sung

Khi một phiên có rủi ro hoặc xác thực ban đầu chưa đủ mới, chính sách yêu cầu người dùng xác thực lại bằng phương thức phù hợp. Bằng chứng từ authentication provider cần thể hiện **chủ thể**, **phương thức**, **thời điểm** và mối liên hệ với giao dịch nếu cần.

Ví dụ: chức năng xem báo cáo có thể được dùng sau khi đăng nhập bình thường; khi xuất dữ liệu hàng loạt, server yêu cầu xác thực mạnh gần thời điểm xuất và tiếp tục kiểm tra quyền export trên dataset.

### 8.2. Phê duyệt độc lập (four-eyes / maker-checker)

Đối với thao tác có tác động lớn, chính sách có thể yêu cầu:

1. Người **khởi tạo** có quyền đề xuất thay đổi.
2. Người **phê duyệt** có quyền duyệt đúng loại tài nguyên, tenant và ngưỡng rủi ro.
3. Hai vai trò phải độc lập theo policy; một người không được tự duyệt yêu cầu mình tạo nếu quy định tách nhiệm vụ.
4. Phê duyệt phải gắn với nội dung, phiên bản và phạm vi giao dịch đã trình duyệt.
5. Sau khi sửa nội dung giao dịch, phê duyệt cũ không còn hợp lệ; phải đánh giá và duyệt lại.

Phê duyệt không được coi là “chuyển quyền của người phê duyệt sang người đề xuất”. Khi thực thi, hệ thống vẫn kiểm tra quyền của người đề xuất và phạm vi dữ liệu như bình thường. Trường hợp người duyệt mất quyền trước lúc phê duyệt hoặc lúc thực thi cần xử lý theo chính sách hiện hành.

### 8.3. Quyền nâng tạm thời (Just-in-time elevation)

Một số môi trường cần cấp quyền trong thời gian ngắn để xử lý sự cố hoặc vận hành. Grant tạm thời nên có:

- Chủ thể cụ thể, tenant và tài nguyên/nhóm tài nguyên cụ thể.
- Tập hành động tối thiểu, lý do nghiệp vụ, thời điểm bắt đầu/kết thúc.
- Điều kiện step-up và/hoặc phê duyệt trước khi kích hoạt.
- Tính năng thu hồi, hết hạn và ghi audit; không biến thành role vĩnh viễn.

**Step-up không tự tạo ra quyền mới.** Nếu chính sách hỗ trợ JIT, việc tạo grant tạm thời phải là một quyết định có thẩm quyền độc lập. Bằng chứng MFA chỉ chứng minh danh tính tốt hơn, không đủ để tự cấp đặc quyền.

## 9. Những lỗi triển khai dễ dẫn đến bypass

| Lỗ hổng | Kịch bản bị lợi dụng | Cách phòng tránh |
| --- | --- | --- |
| **MFA thành công = quyền hợp lệ** | Bob xác thực mạnh rồi sửa đối tượng tenant khác | Kiểm tra RBAC/ABAC, quyền đối tượng và tenant trước/sau step-up |
| **Chỉ bảo vệ ở UI** | Ẩn nút nhưng API commit vẫn gọi trực tiếp | Enforcement ở server cho mọi endpoint và job |
| **Challenge không gắn payload** | Xác nhận tài khoản A nhưng request cuối đổi sang B | Ràng buộc digest, resource version và action |
| **Replay challenge** | Gửi cùng proof hai lần để thực thi lặp | Proof một lần, tiêu thụ atomically, idempotency |
| **TOCTOU** | Quyền bị thu hồi sau lúc tạo challenge | Tái kiểm tra ngay trước khi ghi |
| **Phê duyệt giả mạo** | Client gửi approved: true hoặc approverId | Lấy trạng thái phê duyệt từ kho tin cậy; kiểm tra người duyệt |
| **Self-approval** | Một người vừa lập vừa duyệt giao dịch | Chính sách tách nhiệm vụ ở server |
| **Bỏ qua challenge khi retry** | Job nền chạy lại với service account rộng | Duy trì đầy đủ ràng buộc quyền, giao dịch và nghĩa vụ |
| **Session substitution** | Challenge của phiên A dùng trong phiên B | Gắn chủ thể/phiên/tenant; xác định rõ chính sách đổi phiên |
| **IDOR/BOLA** | Thay challengeId hoặc requestId bằng của người khác | Kiểm tra ownership/ACL từng lần truy cập |
| **Recovery yếu hơn chính sách** | Vượt qua passkey bằng email link dễ chiếm | Quy trình phục hồi có bảo đảm tương xứng và audit |
| **Không giới hạn thử sai** | Đoán mã hoặc spam phê duyệt liên tiếp | Giới hạn thử, kiểm soát tốc độ, lockout phù hợp và giám sát |

Đặc biệt lưu ý: **reauthentication**, **consent** và **approval** là ba loại bằng chứng khác nhau. Việc người dùng nhập lại mật khẩu không chứng minh họ đã hiểu số tiền, người thụ hưởng hoặc chính sách. Phê duyệt từ người khác không khắc phục việc thiếu quyền nền tảng của người khởi tạo.

### Chống thay đổi nội dung giữa hai bước

Ví dụ:

~~~text
T1: Alice yêu cầu đổi tài khoản nhận tiền sang 123-456.
T2: Server tạo challenge cho đúng tài khoản 123-456.
T3: Alice hoàn thành xác minh.
T4: Kẻ tấn công đổi request body sang 999-000 khi gọi commit.
T5: Server so sánh payload đã lưu/digest và version tài nguyên.
T6: Nội dung khác nhau -> từ chối và yêu cầu quy trình mới.
~~~

Ở API commit, tốt nhất chỉ nhận **requestId và bằng chứng xác minh**; dữ liệu nghiệp vụ đã được chuẩn hóa và lưu an toàn ở server khi tạo yêu cầu. Nếu cho phép client gửi lại payload, vẫn phải xác thực tuyệt đối rằng payload trùng với nội dung đã được xác nhận.

## 10. Xử lý lỗi, trải nghiệm và vận hành

Step-up cần dễ hiểu để người dùng biết họ đang xác nhận thao tác nào. Màn hình xác minh nên hiển thị nội dung có ý nghĩa: tên tài nguyên, loại thao tác, thay đổi quan trọng và hậu quả. Tránh hiển thị tất cả thông tin nhạy cảm cho người chưa qua kiểm tra quyền.

Những tình huống cần có hợp đồng xử lý cụ thể:

| Trạng thái | Hành vi hợp lý |
| --- | --- |
| Chưa đăng nhập hoặc phiên hết hạn | Yêu cầu đăng nhập lại |
| Không đủ quyền trên tài nguyên | Từ chối, không tạo challenge tăng quyền |
| Có quyền nhưng thiếu step-up | Trả mã nghiệp vụ yêu cầu xác minh; hướng dẫn bước tiếp theo |
| Challenge hết hạn/đã dùng | Từ chối; tạo yêu cầu mới sau khi kiểm tra quyền |
| Giao dịch thay đổi sau khi xác minh | Hủy bằng chứng hiện tại, yêu cầu xem và xác nhận lại |
| Thiếu phê duyệt | Giữ trạng thái chờ, không thực thi |
| Phương thức xác minh không sẵn sàng | Từ chối thực thi hành động nhạy cảm hoặc dùng phương án dự phòng được phê duyệt |
| Policy service không phản hồi | Fail closed; ghi lỗi và hỗ trợ thử lại có kiểm soát |

Mã HTTP có thể là **401** cho yêu cầu xác thực, **403** khi không có quyền, **409** khi phiên bản tài nguyên xung đột. Một số hệ thống dùng mã ứng dụng riêng như **STEP_UP_REQUIRED** trong response của endpoint. Cần tài liệu hóa thống nhất để client không tự suy diễn rằng mã 200 từ endpoint verify là quyền thực thi mọi thao tác.

Không nên dùng thông báo lỗi tiết lộ report, đối tượng hoặc tenant không thuộc quyền người dùng. Khi cần, có thể trả 404 cho đối tượng không được phép nhận biết, trong khi audit phía server vẫn ghi lý do chính xác.

### Audit và quan sát

Đối với mỗi quyết định quan trọng, lưu các trường phù hợp:

- Actor ID, tenant ID, session/correlation ID; người duyệt nếu có.
- Action, resource ID, requestId/challengeId, mã quyết định và lý do.
- Nghĩa vụ step-up, phương thức/mức bảo đảm đã xác minh, thời điểm.
- Thời gian tạo/hoàn thành/hết hạn, trạng thái phê duyệt, lần thử bị từ chối.
- Phiên bản policy, phiên bản tài nguyên, kết quả commit và idempotency key.

Audit phải có kiểm soát truy cập và cơ chế chống sửa/xóa không phù hợp. Không ghi OTP, mật khẩu, private key, raw auth token hoặc số tài khoản đầy đủ. Có thể theo dõi tỉ lệ challenge thất bại, bị hủy, bị dùng lại, bị từ chối do quyền đổi, cũng như tần suất yêu cầu rủi ro cao bất thường.

## 11. Tình huống thực hành: sửa tài khoản nhà cung cấp

Hệ thống nhiều tenant có những thành phần:

| Thành phần | Dữ liệu ban đầu |
| --- | --- |
| Tenant T-A | Có nhà cung cấp V42, tài khoản nhận tiền ban đầu X |
| Alice | Finance Editor của T-A, được sửa V42 nhưng không được tự phê duyệt |
| Bob | Finance Approver của T-A, có quyền duyệt thay đổi của V42 |
| Carol | Admin của T-B, không có quyền đối với T-A |
| Policy | Đổi tài khoản nhận tiền cần passkey gần thời điểm thay đổi; nếu rủi ro cao phải có người khác phê duyệt |

Alice gửi yêu cầu đổi tài khoản của V42 từ X sang Y. Server kiểm tra tenant, quyền trên V42 và tạo request R100 với digest của chi tiết thay đổi; hệ thống hiển thị thông tin đủ để Alice nhận diện giao dịch và yêu cầu passkey. Sau khi Alice xác minh, Bob xem đúng yêu cầu R100 và duyệt. Server kiểm tra lại quyền, trạng thái V42 và nội dung đã phê duyệt trước khi cập nhật.

**Hãy xác định quyết định của server** trong những tình huống:

1. Alice hoàn thành passkey nhưng không có phê duyệt bắt buộc.
2. Bob duyệt R100; Alice sau đó thay tài khoản Y thành Z mà vẫn dùng R100.
3. Carol biết requestId R100 và gửi yêu cầu commit.
4. Alice bị thu hồi quyền sửa V42 trong lúc Bob đang duyệt.
5. Bob thử phê duyệt yêu cầu do chính Bob khởi tạo.
6. Alice gửi cùng yêu cầu commit hai lần do mạng chập chờn.
7. V42 được một quản trị viên khác chỉnh sửa sau khi tạo R100.

**Đáp án phân tích:**

1. **Chờ phê duyệt / không thực thi** vì chưa thỏa nghĩa vụ bắt buộc.
2. **Từ chối** vì dữ liệu giao dịch không trùng nội dung đã xác minh và duyệt.
3. **Từ chối** vì khác tenant/subject và thiếu quyền trên request, dù biết ID.
4. **Từ chối commit** khi tái kiểm tra quyền hiện hành; phê duyệt không phục hồi quyền đã bị thu hồi.
5. **Từ chối phê duyệt** nếu chính sách yêu cầu maker và checker độc lập.
6. **Chỉ thực thi một lần**; lần lặp nhận trạng thái idempotent an toàn hoặc bị từ chối vì challenge đã tiêu thụ.
7. **Phát hiện phiên bản tài nguyên khác**, đánh giá lại và yêu cầu quy trình mới nếu nội dung quan trọng đã thay đổi.

### Ma trận kiểm thử cần có

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| Người dùng không có quyền nền tảng gọi initiate | Deny, không cấp challenge |
| Người dùng thuộc tenant khác gọi initiate/verify/approve/commit | Deny mọi điểm truy cập |
| Người có quyền nhưng chưa step-up gọi commit | Không thực thi |
| Proof sai phương thức, sai chủ thể, sai phiên hoặc quá hạn | Deny |
| Proof hợp lệ nhưng áp dụng lên action/resource khác | Deny |
| Payload hoặc resourceVersion thay đổi | Deny hoặc bắt đầu lại |
| Bằng chứng và approval hợp lệ nhưng quyền mới bị thu hồi | Deny |
| Người lập tự phê duyệt khi bị cấm | Deny |
| Hai yêu cầu commit chạy đồng thời | Chỉ một thay đổi có hiệu lực |
| Retry job hoặc gọi lại endpoint sau hoàn thành | Không thực thi trùng |
| Policy service bị lỗi | Fail closed |
| Hành động hợp lệ đủ quyền và nghĩa vụ | Thực thi đúng một lần, có audit |

Các kiểm thử quan trọng phải chạy ở **API và tầng lưu trữ**; chỉ kiểm tra việc giao diện ẩn hoặc hiện nút xác minh không đủ chứng minh enforcement. Cần tạo dữ liệu thử có ít nhất hai tenant và nhiều phiên người dùng để bắt lỗi IDOR/BOLA và nhầm lẫn ngữ cảnh.

## 12. Checklist triển khai step-up authorization

- [ ] Phân loại hành động rủi ro theo tài nguyên và tác động thực tế.
- [ ] Kiểm tra authentication, tenant, RBAC/ABAC và quyền theo đối tượng trước khi tạo challenge.
- [ ] Chính sách phân biệt rõ ALLOW, DENY và các nghĩa vụ step-up/approval.
- [ ] Chọn phương thức xác minh phù hợp với mức rủi ro; bằng chứng do server kiểm tra.
- [ ] Gắn challenge với chủ thể, phiên, hành động, đối tượng, phiên bản và nội dung giao dịch.
- [ ] Có hạn dùng, giới hạn thử và cơ chế tiêu thụ một lần; xử lý retry và cạnh tranh.
- [ ] Mọi lần thực thi đều tái kiểm tra quyền và ngữ cảnh hiện hành trước thao tác.
- [ ] Phê duyệt độc lập xác minh đúng người, đúng quyền và đúng phiên bản giao dịch.
- [ ] Không cấp quyền vĩnh viễn chỉ vì hoàn thành MFA; JIT elevation có phạm vi và TTL riêng.
- [ ] Frontend, API, background worker và dịch vụ nội bộ đều tôn trọng các nghĩa vụ chính sách.
- [ ] Audit đủ để truy vết quyết định nhưng không ghi bí mật hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Kiểm thử truy cập chéo tenant, sửa payload, replay, concurrent requests, thu hồi quyền và lỗi hệ thống.

**Ghi nhớ:** Step-up authorization chỉ có ý nghĩa khi **quyền nền tảng đã được xác định đúng**, điều kiện bổ sung **gắn với giao dịch cần bảo vệ**, và backend **kiểm tra lại rồi thực thi an toàn**. Xác thực mạnh, phê duyệt và quyền tạm thời có vai trò khác nhau; mỗi cơ chế phải được áp dụng theo chính sách cụ thể của hành động rủi ro cao.
