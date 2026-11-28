# Session privilege change — xử lý phiên khi quyền truy cập thay đổi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao một phiên đăng nhập hoặc access token còn hợp lệ không chứng minh người dùng vẫn có những quyền đã được cấp trước đó.
- Phân biệt **thay đổi quyền** (role, permission, tenant, ACL) với **thay đổi mức bảo đảm xác thực** (đăng nhập lại, xác thực đa yếu tố, step-up authentication).
- Thiết kế cách cập nhật quyền, làm mất hiệu lực phiên cũ và tái cấp session ID/token khi đặc quyền tăng hoặc giảm.
- Thực thi kiểm tra phân quyền ở phía server và kiểm thử các tình huống thu hồi quyền, thay đổi tenant, xử lý đồng thời và session fixation.

## 1. Session privilege change là gì?

**Session privilege change** là sự kiện tập hợp quyền hoặc mức đặc quyền áp dụng cho một phiên truy cập thay đổi trong lúc người dùng vẫn còn đăng nhập. Thay đổi có thể do người dùng thực hiện, quản trị viên thực hiện hoặc hệ thống tự động thực hiện.

Ví dụ:

- Nhân viên được cấp quyền duyệt chi, sau đó bị thu hồi quyền vì chuyển bộ phận.
- Người dùng bình thường được gán vai trò `admin` hoặc chuyển về vai trò `viewer`.
- Thành viên bị loại khỏi tenant `org-a` nhưng vẫn có tab trình duyệt và token cũ.
- Người dùng xác thực MFA để thực hiện giao dịch nhạy cảm, rồi thời gian hiệu lực của mức xác thực nâng cao kết thúc.
- Chủ sở hữu tài liệu thu hồi quyền chỉnh sửa của một cộng tác viên.

Khi xử lý các sự kiện này, cần tách biệt ba khái niệm:

| Khái niệm | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication (xác thực)** | Ai đang yêu cầu? | Session thuộc người dùng `u-17`, vừa hoàn thành MFA |
| **Authorization (phân quyền)** | Hiện tại chủ thể được làm gì với tài nguyên nào? | `u-17` được `invoice:approve` trong `org-a` nhưng không được duyệt hóa đơn do chính mình tạo |
| **Session/token lifecycle** | Bằng chứng đăng nhập còn hiệu lực không, có cần xoay vòng hoặc thu hồi không? | Session ID mới sau khi nâng mức đặc quyền, refresh token cũ bị hủy |

**Đăng nhập hợp lệ không đồng nghĩa được phép thực hiện mọi hành động.** Một session có thể còn hiệu lực trong khi quyền `invoice:approve` đã bị thu hồi. Ngược lại, việc gán vai trò mới không tự động chứng minh phiên hiện tại đã đạt mức xác thực cần thiết để sử dụng vai trò ấy.

## 2. Vì sao thay đổi đặc quyền tạo ra rủi ro?

Hãy xét một ứng dụng quản trị đơn hàng:

| Thời điểm | Diễn biến | Điều phải xảy ra |
| --- | --- | --- |
| 10:00 | Bình đăng nhập, có quyền `order:refund` trong tenant `shop-a` | Bình có thể hoàn tiền theo chính sách hiện hành |
| 10:05 | Quản trị viên thu hồi quyền `order:refund` của Bình | Nguồn quyền được cập nhật, mọi yêu cầu mới phải nhận quyền mới |
| 10:06 | Bình gửi yêu cầu hoàn tiền bằng cookie hoặc JWT đã phát lúc 10:00 | Server từ chối dù cookie/JWT chưa hết hạn |
| 10:10 | Bình truy cập trang lịch sử đơn hàng vẫn được phép đọc | Server chỉ cho phép những hành động hiện còn quyền |

Nếu backend kiểm tra `role` được nhúng trong JWT lúc 10:00 và bỏ qua nguồn quyền hiện tại, Bình có thể tiếp tục hoàn tiền cho đến khi token hết hạn. Nếu backend cache quyết định `ALLOW` hoặc phiên có chứa snapshot quyền cũ, vấn đề tương tự cũng xuất hiện.

Một sự kiện thay đổi đặc quyền có thể dẫn đến:

1. **Stale privileges:** phiên/token tiếp tục phản ánh quyền cũ sau khi bị thu hồi.
2. **Session fixation:** session ID có trước lúc đăng nhập hoặc nâng quyền tiếp tục được dùng sau khi đặc quyền tăng; người đã biết ID cũ có thể lợi dụng phiên đã được nâng quyền.
3. **Privilege escalation ngoài ý muốn:** quyền mới được dùng ngay mà không qua MFA, phê duyệt hoặc quy tắc tách nhiệm vụ.
4. **Cross-tenant access:** người dùng chuyển tenant nhưng token, cookie hoặc cache giữ ngữ cảnh tenant trước.
5. **Race condition:** thao tác nhạy cảm được kiểm tra trước khi thu hồi quyền, nhưng hoàn tất sau khi quyền đã đổi.

## 3. Phân loại các tình huống thay đổi quyền

Không phải mọi thay đổi đều yêu cầu cùng một cách xử lý phiên.

| Sự kiện | Mục tiêu | Cách xử lý thường phù hợp |
| --- | --- | --- |
| **Tăng quyền** (member → admin) | Ngăn chiếm dụng phiên cũ; bảo đảm có mức xác thực đủ mạnh | Step-up/re-authentication khi cần; tạo session ID mới; đánh giá quyền mới ở server; thu hồi phiên hoặc token cũ theo chính sách |
| **Giảm hoặc thu hồi quyền** (admin → viewer) | Chấm dứt quyền cũ theo độ trễ thu hồi đã cam kết | Cập nhật quyền trong nguồn tin cậy; làm mất hiệu lực quyền gắn với phiên/token cũ; kiểm tra lại trước thao tác nhạy cảm |
| **Khóa tài khoản, cưỡng bức đăng xuất** | Ngừng mọi truy cập | Thu hồi toàn bộ phiên và refresh token liên quan; chặn access token còn hạn bằng kiểm tra server/revocation nếu cần hiệu lực ngay |
| **Đổi tenant hoặc tư cách thành viên tenant** | Giữ cách ly dữ liệu theo tenant | Xác minh tenant mới, cập nhật ràng buộc phiên/phiên bản quyền; kiểm tra quyền theo tenant trong mọi request |
| **Thay đổi ACL/chủ sở hữu đối tượng** | Không để session cũ vượt qua quyền cấp đối tượng | Đánh giá lại quyền trên tài nguyên; vô hiệu hóa các kết quả phân quyền đã cache |
| **MFA vừa hoàn tất hoặc hết hiệu lực** | Yêu cầu mức bảo đảm xác thực đủ mạnh cho thao tác nhạy cảm | Ghi mức và thời điểm xác thực trên server, xoay vòng session ID khi nâng mức; từ chối khi step-up đã quá hạn |

**Phân biệt hai dòng thay đổi:** thay đổi vai trò/ACL thường do bộ phận quản lý quyền thực hiện; thay đổi mức xác thực xuất phát từ quá trình chứng minh danh tính. Một yêu cầu như chuyển tiền có thể đòi hỏi **cả quyền hiện tại lẫn MFA gần đây**.

## 4. Nguyên tắc xử lý an toàn

### 4.1. Server giữ nguồn quyền có thẩm quyền

Ứng dụng nên lưu quyền hiện tại ở nơi có thẩm quyền: cơ sở dữ liệu thành viên, role assignment, policy store, ACL hoặc dịch vụ phân quyền. Session và token có thể mang định danh và thông tin cần thiết để điều hướng, nhưng **không được mặc định xem claim quyền được phát từ trước là quyền hiện tại**.

Ví dụ, token chứa `{"roles":["admin"]}` vẫn có thể có chữ ký hợp lệ sau khi vai trò `admin` bị thu hồi. Chữ ký chứng minh token do bên phát hành đáng tin cậy tạo ra và chưa bị sửa; nó **không** chứng minh quyền bên trong chưa thay đổi.

Với thao tác nhạy cảm, điểm thực thi phải dựa trên quyết định phân quyền hiện hành, xét đủ:

- **Subject:** người dùng hoặc service account nào; còn hoạt động không.
- **Action:** thao tác cụ thể như `invoice:approve` hay `role:assign`.
- **Resource:** hóa đơn/tài khoản/tài liệu cụ thể, trạng thái và chủ sở hữu hiện tại.
- **Tenant:** tổ chức nào; chủ thể còn là thành viên của tenant đó không.
- **Context:** thời gian, mức xác thực, MFA, thiết bị, mức rủi ro và các điều kiện áp dụng.

Áp dụng nguyên tắc **deny by default** và kiểm tra trên server ở mỗi điểm thực thi quan trọng; việc frontend ẩn nút chỉ giúp trải nghiệm sử dụng.

### 4.2. Quản lý phiên bản quyền để nhận ra phiên lỗi thời

Một mẫu thiết kế hữu ích là duy trì **privilege version** hoặc **security epoch** ở nguồn dữ liệu tin cậy. Khi vai trò/tư cách thành viên thay đổi, tăng phiên bản tương ứng **trong cùng giao dịch với thay đổi quyền**.

~~~text
User u-17, tenant shop-a:
  database.membershipVersion = 42  (đã cập nhật khi thu hồi quyền)
  session.membershipVersion  = 41  (snapshot khi tạo phiên)

  Request nhạy cảm:
    41 != 42 → phiên có ngữ cảnh quyền cũ → từ chối hoặc yêu cầu làm mới
~~~

Một hệ thống nhiều tenant có thể dùng phiên bản **theo user–tenant**, kết hợp phiên bản chung cho khóa tài khoản và phiên bản chính sách hoặc ACL liên quan. Phiên bản chỉ có ích nếu cập nhật đúng mỗi khi yếu tố phân quyền liên quan đổi, và request đọc được phiên bản đủ mới. Dùng bản sao dữ liệu có độ trễ lớn để kiểm tra phiên bản sẽ làm mất tác dụng của cơ chế này.

Có hai hướng khi phát hiện phiên cũ:

1. **Yêu cầu tạo lại phiên:** từ chối request, thu hồi hoặc thay thế phiên, sau đó lấy lại quyền từ nguồn hiện tại và yêu cầu xác thực lại khi cần.
2. **Đánh giá quyền lại trực tiếp:** xác thực phiên vẫn hợp lệ, nhưng không dùng snapshot quyền cũ; lấy quyền hiện hành và đưa ra quyết định mới.

Chọn hướng nào phụ thuộc yêu cầu bảo mật và trải nghiệm sản phẩm. Trong cả hai trường hợp, không trả `ALLOW` bằng quyền cũ chỉ vì session chưa hết hạn.

### 4.3. Tạo session ID mới khi mức đặc quyền tăng

Sau đăng nhập, tái xác thực hoặc **tăng mức đặc quyền của phiên**, cần thay đổi session ID để chống session fixation. Với ứng dụng dùng cookie phiên, nên có thao tác tái tạo ID do server điều khiển:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as API server
    participant S as Session store
    participant P as Policy/identity store
    U->>A: Yêu cầu thao tác quản trị
    A->>P: Kiểm tra quyền và mức xác thực hiện tại
    P-->>A: Có quyền, yêu cầu MFA mới
    A->>U: Yêu cầu step-up MFA
    U->>A: Hoàn tất MFA
    A->>P: Xác minh MFA và quyền hiện hành
    P-->>A: Hợp lệ
    A->>S: Thu hồi ID cũ, tạo ID mới an toàn
    S-->>A: Session ID mới
    A-->>U: Set-Cookie ID mới; tiếp tục thao tác
~~~

Cần hiểu sự khác biệt giữa hai trường hợp:

- **Quản trị viên gán role mới cho người dùng khác:** phải cập nhật nguồn quyền, làm mất hiệu lực quyền cũ và buộc các phiên liên quan đánh giá lại. Không nên tự động nâng mọi phiên cũ thành phiên có mức xác thực cao.
- **Chính người dùng hoàn thành MFA và nâng mức xác thực của phiên:** thay session ID và cập nhật thông tin bảo đảm xác thực, chẳng hạn `auth_time`/`mfa_verified_at`, trong session store tin cậy.

Tạo ID mới chưa đủ nếu ID cũ vẫn dùng được: phải vô hiệu hóa hoặc thực hiện chuyển đổi phiên theo cách an toàn, có kiểm soát tình huống thao tác đồng thời. Cookie của phiên cần có `Secure`, `HttpOnly`, cấu hình `SameSite` phù hợp, giới hạn `Path`/`Domain` thích hợp; trạng thái thay đổi quyền cần được bảo vệ khỏi CSRF. Những cấu hình này hỗ trợ bảo vệ phiên nhưng không thay thế kiểm tra phân quyền.

### 4.4. Thu hồi quyền phải áp dụng tới mọi phiên liên quan

Một người dùng có thể đăng nhập trên nhiều trình duyệt, ứng dụng di động hoặc thiết bị. Khi thu hồi quyền cao hoặc khóa tài khoản, cần xác định phạm vi ảnh hưởng: chỉ phiên hiện tại, mọi phiên của user trong tenant, hay mọi phiên trên tất cả thiết bị.

Đừng chỉ xóa cookie trong trình duyệt đang dùng: cookie trên thiết bị khác và các refresh token đã phát vẫn có thể hoạt động. Cũng đừng chỉ gửi sự kiện “xóa cache” rồi coi thu hồi đã hoàn thành: một instance có thể chậm nhận sự kiện hoặc tạm mất kết nối.

Một quy trình có thể kết hợp:

1. Ghi thay đổi quyền và tăng phiên bản bảo mật trong nguồn dữ liệu tin cậy.
2. Cập nhật danh sách phiên/refresh token phải thu hồi hoặc đánh dấu phiên đã cũ.
3. Phát sự kiện làm mới cache và thay đổi UI qua outbox đáng tin cậy; sự kiện là cơ chế tăng tốc, **không phải hàng rào an toàn duy nhất**.
4. Bảo đảm các endpoint nhạy cảm kiểm tra phiên bản/quyền hiện tại, kể cả khi sự kiện đến muộn.
5. Lưu sự kiện kiểm toán cho hoạt động cấp/thu hồi quyền và hành vi từ chối sau thu hồi.

## 5. Session server-side, JWT và refresh token xử lý khác nhau ra sao?

| Cơ chế | Điều gì thay đổi khi quyền đổi? | Lưu ý triển khai |
| --- | --- | --- |
| **Server-side session** | Cập nhật, hủy hoặc tạo lại session trong store; có thể so sánh security epoch | Khả năng thu hồi nhanh phụ thuộc việc mọi máy chủ kiểm tra store/phiên bản nhất quán |
| **JWT access token tự chứa** | Claim được ký ở thời điểm phát hành **không tự đổi** khi role thay đổi | Với yêu cầu thu hồi ngay, cần tra cứu quyền/epoch, introspection hoặc danh sách thu hồi tại điểm thực thi; chỉ chờ `exp` là chưa đủ |
| **Refresh token** | Token có thể đổi lấy access token mới | Thu hồi hoặc xoay vòng refresh token đúng phạm vi; khi refresh phải kiểm tra tài khoản và quyền hiện tại |
| **Opaque access token + introspection** | Trạng thái được tra cứu trên authorization server | Có thể ngừng hiệu lực token nhanh nếu backend thực sự introspect và cơ chế kiểm tra đáp ứng yêu cầu nhất quán |

**Ví dụ:** JWT được phát lúc 09:00, hết hạn 09:15, trong claim có `scope: "invoice:approve"`. Vai trò bị thu hồi lúc 09:02. Nếu resource server chỉ kiểm tra chữ ký và `exp`, quyền cũ có thể còn được sử dụng gần 13 phút nữa. Access token thời hạn ngắn giúp **giảm giới hạn phơi nhiễm**, không tự bảo đảm thu hồi tức thời.

Một cách xử lý là kiểm tra `securityVersion` của token so với phiên bản hiện tại ở server. Trường hợp khác là truy vấn quyết định phân quyền mới ngay khi thực hiện hành động nhạy cảm. Cần tính đến chi phí tra cứu, cache, độ trễ cập nhật giữa các vùng và lỗi mạng khi thiết kế.

**Refresh token rotation** hạn chế tái sử dụng refresh token bị đánh cắp, nhưng không thay thế việc thu hồi các refresh token liên quan khi tài khoản bị khóa hoặc quyền bảo mật thay đổi. Khi thu hồi, phải xác định rõ token family/thiết bị nào chịu ảnh hưởng; chính sách thu hồi toàn bộ thường phù hợp khi nghi ngờ phiên bị chiếm đoạt.

## 6. Luồng triển khai mẫu

Giả sử người dùng có session server-side ràng buộc với một tenant đang hoạt động. Hai thao tác cần phối hợp:

**A. Thay đổi role:** cập nhật membership và tăng version bằng giao dịch đáng tin cậy.

**B. Xử lý request:** so sánh version của session và quyền hiện tại trước khi cho phép thao tác.

Mã TypeScript dưới đây là **pseudocode mô tả trách nhiệm của các thành phần**, không phải thư viện có thể chạy ngay:

~~~ts
type Session = {
  id: string;
  userId: string;
  tenantId: string;
  membershipVersion: number;  // Ghi khi tạo/làm mới phiên
  mfaVerifiedAt?: number;     // Do server ghi, đơn vị milliseconds
};

async function changeRoles(
  actorSession: Session,
  targetUserId: string,
  tenantId: string,
  newRoles: string[]
) {
  await db.transaction(async tx => {
    // Kiểm tra quyền của chính người thực hiện bằng dữ liệu hiện tại,
    // trong ngữ cảnh tenant và ràng buộc giao dịch phù hợp.
    const decision = await tx.policy.evaluateFresh({
      subjectId: actorSession.userId,
      action: "membership:update_roles",
      tenantId,
      resourceId: targetUserId
    });
    if (decision !== "ALLOW") throw new ForbiddenError();

    await tx.memberships.replaceRoles(targetUserId, tenantId, newRoles);
    // Bump version cùng giao dịch để request mới nhận ra quyền đã đổi.
    await tx.memberships.incrementSecurityVersion(targetUserId, tenantId);
    await tx.outbox.enqueue("membership.changed", {
      userId: targetUserId,
      tenantId
    });
  });
}

async function authorizeRequest(
  sessionId: string,
  action: string,
  resourceId: string
) {
  const session = await sessions.load(sessionId);
  if (!session) throw new UnauthorizedError();

  // Phải đọc phiên bản từ nguồn nhất quán đủ mạnh với cập nhật role.
  // Nếu không đọc được, từ chối request nhạy cảm thay vì cho qua.
  const currentVersion = await db.memberships.getSecurityVersionConsistent(
    session.userId,
    session.tenantId
  );
  if (session.membershipVersion !== currentVersion) {
    await sessions.revoke(session.id);
    throw new UnauthorizedError("SESSION_PRIVILEGES_CHANGED");
  }

  const decision = await policy.evaluateFresh({
    subjectId: session.userId,
    tenantId: session.tenantId,
    action,
    resourceId
  });
  if (decision !== "ALLOW") throw new ForbiddenError();

  return session;
}
~~~

Trong ứng dụng thật, cần chuẩn hóa lỗi và triển khai việc kiểm tra tài khoản bị khóa, hết hạn phiên, CSRF, mức MFA cần thiết, phiên bản policy/ACL, giới hạn role assignment và quyền cấp role. Kiểm tra phiên bản membership **không thể thay thế** các kiểm tra đó. Đặc biệt, nếu việc thay đổi role của actor diễn ra đồng thời với yêu cầu đổi role, cơ chế khóa/điều kiện giao dịch phải ngăn thao tác dùng quyền đã bị thu hồi.

Sau khi phát hiện session cũ, hệ thống có thể yêu cầu đăng nhập lại, hoặc cấp lại phiên theo quy trình được phê duyệt sau khi xác thực đúng người dùng và nạp quyền mới. Không nên âm thầm tạo một phiên có đặc quyền tăng cao chỉ vì cookie cũ còn hợp lệ.

### Yêu cầu MFA gần đây cho một thao tác nhạy cảm

Quyền `payment:approve` không đủ nếu chính sách đòi hỏi đã xác thực MFA trong 5 phút gần nhất:

~~~ts
function requireRecentMfa(session: Session, now = Date.now()): void {
  const verifiedAt = session.mfaVerifiedAt;
  const maxAgeMs = 5 * 60 * 1000; // Ví dụ chính sách, không phải hằng số chung

  if (
    verifiedAt === undefined ||
    verifiedAt > now ||
    now - verifiedAt > maxAgeMs
  ) {
    throw new StepUpRequiredError();
  }
}

// Khi MFA thành công, server ghi thời điểm xác minh và
// tái tạo session ID an toàn; client không được tự đặt mfaVerifiedAt.
~~~

Ngoài `requireRecentMfa`, endpoint vẫn phải kiểm tra role, tenant, tài nguyên và điều kiện nghiệp vụ (ví dụ người duyệt không phải người tạo). Việc “MFA còn mới” không tự cấp thêm quyền; nó chỉ thỏa mãn một điều kiện bảo đảm xác thực.

## 7. Quyền thay đổi khi có tác vụ đang chạy

Một vấn đề khó là **time-of-check to time-of-use (TOCTOU)**: server đã kiểm tra `ALLOW`, rồi quyền bị thu hồi trước khi thao tác thực sự hoàn tất.

Ví dụ: người dùng bấm “xuất toàn bộ dữ liệu” lúc 11:00, tác vụ được đưa vào hàng đợi; 11:01 quản trị viên thu hồi quyền, 11:10 worker mới bắt đầu xuất file. Nếu worker chỉ tin kết quả kiểm tra lúc 11:00 thì quyết định đã cũ.

Với tác vụ nhạy cảm bất đồng bộ, nên:

- Kiểm tra quyền khi nhận yêu cầu **và** ngay trước khi worker thực thi.
- Lưu danh tính người yêu cầu, tenant, hành động, tài nguyên và chính sách liên quan để đánh giá lại, nhưng không lưu một cờ `isAuthorized=true` như giấy phép vĩnh viễn.
- Xác định chính sách xử lý nếu quyền bị thu hồi giữa chừng: dừng tác vụ, hủy công việc chưa phát sinh hiệu ứng, hoặc dùng cơ chế ủy quyền có phạm vi, thời hạn, khả năng thu hồi được định nghĩa trước.
- Với thao tác cập nhật tiền, vai trò hoặc dữ liệu quan trọng, kết hợp kiểm tra quyền và cập nhật vào giao dịch hoặc cơ chế đồng bộ phù hợp để chặn thay đổi đồng thời.

Các kết nối kéo dài như WebSocket, subscription hoặc stream cũng phải có cơ chế đánh giá lại hoặc ngắt kết nối khi quyền thay đổi. Chỉ kiểm tra tại thời điểm kết nối ban đầu là chưa đủ cho dữ liệu nhạy cảm.

## 8. Những lỗi thiết kế thường gặp

| Lỗi | Vì sao nguy hiểm | Cách cải thiện |
| --- | --- | --- |
| Coi `role` trong JWT dài hạn luôn là quyền hiện tại | Thu hồi role không ảnh hưởng token cũ | Kiểm tra nguồn quyền/epoch hoặc introspection ở điểm nhạy cảm |
| Chỉ cập nhật role trong DB, không kiểm tra lại phiên đang sống | Session cũ tiếp tục thao tác bằng snapshot quyền | Version hóa và vô hiệu hóa/đánh giá lại phiên |
| Nâng role nhưng giữ nguyên session ID | Tăng tác động của session fixation | Regenerate session ID sau xác thực nâng mức |
| Đổi role trên một thiết bị và chỉ xóa cookie tại thiết bị đó | Thiết bị khác vẫn còn phiên | Thu hồi hoặc đánh dấu cũ các phiên chịu ảnh hưởng |
| Tin `tenantId`, `isAdmin` hoặc `mfaVerifiedAt` từ client | Client có thể tự khai tăng quyền | Đọc identity, membership, MFA và tenant từ server |
| Chỉ bảo vệ thao tác trong UI | API vẫn gọi trực tiếp được | Kiểm tra tại backend, sát điểm thực thi |
| Cache quyền đến khi token/session hết hạn | Tạo cửa sổ truy cập bằng quyền đã thu hồi | TTL theo rủi ro kết hợp version và invalidation |
| Khi policy store lỗi thì tiếp tục `ALLOW` theo cache cũ | Biến lỗi hạ tầng thành mở rộng quyền | Fail closed với hành động nhạy cảm; ghi log lỗi |
| Chỉ kiểm tra lúc xếp hàng job | Worker dùng quyết định đã cũ | Kiểm tra lại trước khi thực hiện tác động |

## 9. Kiểm thử và quan sát

Kiểm thử cần chứng minh rằng **quyền thay đổi trong khi session/token đang sống** được phản ánh đúng ở mọi điểm thực thi.

### Kịch bản kiểm thử tối thiểu

1. **Thu hồi admin:** đăng nhập với role admin, thực hiện một request hợp lệ, thu hồi role, gọi lại cùng cookie và access token; API quản trị phải từ chối theo mục tiêu độ trễ thu hồi.
2. **Cấp admin:** từ session quyền thấp, gán role admin rồi thử thao tác đặc quyền; nếu chính sách yêu cầu MFA/phiên mới, session cũ không được tự vượt qua điều kiện đó.
3. **Session fixation:** giữ bản sao session ID cũ, thực hiện đăng nhập hoặc step-up, thử sử dụng lại ID cũ; ID cũ không được truy cập phiên mới nâng quyền.
4. **Nhiều thiết bị:** đăng nhập song song trên web và mobile, sau đó khóa tài khoản; cả hai thiết bị và refresh token phải chịu chính sách thu hồi.
5. **Chuyển tenant:** tạo session cho `org-a`, gỡ membership khỏi `org-a`, đổi ngữ cảnh sang `org-b`; không lộ dữ liệu hoặc quyền giữa tenant.
6. **ACL thay đổi:** quyền xem tài liệu bị thu hồi nhưng session còn hạn; API đọc tài liệu phải đánh giá ACL mới.
7. **Sự cố phân tán:** thử trì hoãn sự kiện invalidation, lỗi cache và replica lag; thao tác nhạy cảm không được cấp phép bằng quyền đã thu hồi.
8. **Race condition:** chạy đồng thời yêu cầu cập nhật quyền và yêu cầu tác vụ nhạy cảm; hành vi phải đáp ứng quy tắc thứ tự/giao dịch đã định nghĩa.
9. **Tác vụ bất đồng bộ:** xếp hàng export, thu hồi quyền rồi mới chạy worker; worker phải áp dụng chính sách thời điểm thực thi.
10. **MFA hết hiệu lực:** có role phù hợp nhưng dấu xác thực nâng cao đã quá thời gian cho phép; API yêu cầu step-up.

### Vận hành và kiểm toán

Các sự kiện cần có dấu vết kiểm toán: ai đổi quyền của ai, tenant/tài nguyên bị ảnh hưởng, quyền trước/sau (mức cần thiết), thời điểm, phiên bản quyền và kết quả cấp/từ chối. Trên các request nhạy cảm, nên ghi nhận session/token identifier đã **băm hoặc rút gọn an toàn**, action, resource, decision và lý do từ chối; không ghi thẳng cookie, bearer token, refresh token hoặc mã OTP.

Nên đo **độ trễ thu hồi quyền** từ lúc thay đổi được xác nhận tới khi mọi điểm thực thi từ chối quyền cũ. Đây là chỉ số quan trọng hơn việc mọi sự kiện xóa cache đã được gửi thành công hay chưa.

## 10. Bài tập tình huống

Một hệ thống SaaS phát JWT access token có hạn 60 phút và refresh token có hạn 30 ngày. Claim của JWT chứa `role` và `tenantId`. Người quản trị thu hồi role `billing-admin` nhưng backend vẫn cấp quyền dựa trên claim JWT. Ngoài ra, khi nhân viên hoàn thành MFA để phê duyệt thanh toán, ứng dụng giữ nguyên session ID.

Hãy trả lời:

1. Người dùng có thể tiếp tục thanh toán trái phép trong khoảng thời gian nào nếu backend chỉ xác minh chữ ký và `exp`?
2. Muốn quyền thu hồi hiệu lực ngay ở API thanh toán, bạn sẽ thay đổi cách kiểm tra quyền như thế nào?
3. Refresh token và các phiên trên thiết bị khác cần xử lý ra sao?
4. Vì sao cần đổi session ID sau bước nâng mức xác thực?
5. Hãy nêu tối thiểu ba ca kiểm thử chứng minh thiết kế mới hoạt động.

**Gợi ý đối chiếu:** access token có thể còn sử dụng quyền cũ cho tới lúc hết hạn (tối đa gần 60 phút tính từ khi phát, tùy thời điểm thu hồi). Cần kiểm tra quyền/epoch hiện tại hoặc token introspection tại API nhạy cảm, có chính sách thu hồi refresh token và phiên liên quan, tạo session ID mới sau MFA, đồng thời kiểm thử thu hồi giữa phiên, nhiều thiết bị và tái sử dụng ID cũ.

## 11. Ghi nhớ

Một sự kiện thay đổi đặc quyền phải tác động đến **quyết định phân quyền tiếp theo**, kể cả khi phiên hoặc JWT chưa hết hạn. Khi đặc quyền tăng, cần kiểm soát mức xác thực và thay session ID phù hợp để phòng session fixation. Khi đặc quyền giảm, cần thu hồi hoặc đánh giá lại quyền cũ trên mọi điểm thực thi có liên quan.

Trong hệ thống phân tán, session rotation, phiên bản quyền, token revocation, policy evaluation và kiểm tra tại thời điểm thực thi phối hợp với nhau; không có một thao tác xóa cookie hoặc cập nhật claim đơn lẻ nào thay thế được toàn bộ cơ chế.
