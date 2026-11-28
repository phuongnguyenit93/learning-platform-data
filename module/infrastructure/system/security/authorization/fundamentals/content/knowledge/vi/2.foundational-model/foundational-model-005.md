# Environment trong mô hình phân quyền

**Environment** (môi trường/ngữ cảnh môi trường) là tập hợp các điều kiện tại thời điểm một yêu cầu truy cập được đánh giá: **khi nào** yêu cầu xảy ra, phiên đăng nhập đang có mức bảo đảm nào, yêu cầu đi qua kênh mạng đáng tin cậy hay không, hệ thống có đang trong giai đoạn hạn chế thao tác hay không, v.v. Các điều kiện này có thể khiến hai yêu cầu của **cùng một người**, với **cùng một quyền** và **cùng một tài nguyên**, nhận kết quả cấp quyền khác nhau.

Đây là thành phần của **mô hình nền tảng** trong module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Khi học phân quyền theo **chủ thể (subject) – hành động (action) – tài nguyên (resource) – ngữ cảnh (context)**, Environment giúp trả lời phần “**trong hoàn cảnh nào** được phép thực hiện hành động?”. Nó đặc biệt hữu ích trong **ABAC** (Attribute-Based Access Control), thường kết hợp với **RBAC**, quyền theo đối tượng và ranh giới tenant. Bài học cũng kết nối quyết định với thực thi ở server, quản trị chính sách, kiểm toán và kiểm thử truy cập.

> **Lưu ý thuật ngữ:** Environment trong bài này **không phải** biến môi trường của hệ điều hành, file `.env`, môi trường `dev/staging/prod` hay bộ cấu hình triển khai. Đây là các **thuộc tính ngữ cảnh dùng khi ra quyết định authorization**. Cấu hình triển khai có thể là nguồn của một chính sách, nhưng không đồng nghĩa với dữ liệu Environment của từng yêu cầu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Định nghĩa Environment và đặt nó đúng vị trí trong mô hình `subject – action – resource – environment`.
2. Phân biệt thuộc tính của **chủ thể/tài nguyên** với **điều kiện môi trường**; nhận diện nguồn dữ liệu đáng tin cậy và thời hạn hiệu lực của mỗi điều kiện.
3. Đọc, viết và giải thích chính sách ABAC có điều kiện về thời gian, xác thực tăng cường, độ tin cậy của mạng và trạng thái vận hành.
4. Thực thi kiểm tra môi trường **phía server**, xử lý trường hợp thiếu dữ liệu theo hướng an toàn, ghi audit và kiểm thử điều kiện biên.

## 2. Environment nằm ở đâu trong quyết định cấp quyền?

Một cách mô hình hóa quyết định là:

```text
decision = evaluate(subject, action, resource, environment, policy)
decision ∈ {ALLOW, DENY}
```

| Thành phần | Câu hỏi | Ví dụ khi phê duyệt hóa đơn |
| --- | --- | --- |
| **Subject** | Ai đang thao tác? | Lan, tài khoản đang hoạt động, là người duyệt của tenant `T1` |
| **Action** | Muốn làm gì? | `invoice:approve` |
| **Resource** | Thao tác với đối tượng nào? | Hóa đơn `INV-17`, thuộc `T1`, trạng thái `pending`, do Minh tạo |
| **Environment** | Những điều kiện nào đang đúng **tại thời điểm yêu cầu**? | 10:30 theo giờ Việt Nam, trong ngày làm việc, phiên vừa xác thực MFA, kết nối được xác minh là mạng quản lý, hệ thống không đóng băng phê duyệt |
| **Policy** | Quy tắc nào quyết định cho phép/từ chối? | Đúng tenant, có permission duyệt, không tự duyệt, hóa đơn chờ duyệt; yêu cầu phải thỏa điều kiện môi trường |

Một permission như `invoice:approve` thường được cấp thông qua role `approver`. Nhưng permission chỉ cho biết **khả năng hành động được gán**. Một lượt phê duyệt có được thực hiện hay không còn phụ thuộc vào **đối tượng đang xét** và **điều kiện hiện tại**.

```mermaid
flowchart TD
    A[Client gửi yêu cầu] --> B[Server xác thực chủ thể]
    B --> C[Thu thập subject, action, resource]
    C --> D[Thu thập Environment tin cậy]
    D --> E[Đánh giá policy]
    E --> F{Quyết định}
    F -->|ALLOW| G[Server thực thi thao tác]
    F -->|DENY| H[Server từ chối]
    E --> I[Ghi thông tin quyết định để audit]
```

**Authentication** trả lời “đang là ai?”, **permission** mô tả quyền được cấp, còn **authorization** đánh giá **toàn bộ yêu cầu** rồi trả quyết định. Environment là **một nhóm đầu vào** cho authorization, không phải một cơ chế xác thực độc lập.

### Ranh giới giữa Environment và các nhóm thuộc tính khác

Không phải mọi dữ liệu xuất hiện trong điều kiện `if` đều nên gọi là Environment:

| Dữ liệu | Phân loại thông dụng | Lý do |
| --- | --- | --- |
| `subject.role = approver` | Thuộc tính **subject** | Mô tả vai trò của chủ thể |
| `subject.tenantId = T1` | Thuộc tính **subject** | Mô tả tenant mà chủ thể đang được xác nhận là thành viên |
| `invoice.tenantId = T1` | Thuộc tính **resource** | Mô tả tenant sở hữu hóa đơn |
| `invoice.status = pending` | Thuộc tính **resource** | Trạng thái của chính hóa đơn |
| `environment.currentTime` | **Environment** | Thời điểm đánh giá |
| `environment.networkAssurance` | **Environment** | Mức tin cậy của kênh truy cập hiện tại |
| `environment.sessionMfaVerifiedAt` | **Environment/ngữ cảnh phiên** | Thời điểm phiên hiện tại hoàn tất xác thực tăng cường |
| `environment.approvalFreeze` | **Environment/trạng thái vận hành** | Quy định tạm thời về khả năng thực hiện thao tác |

Cách chia có thể khác tùy thiết kế policy engine: có hệ thống xếp các thuộc tính của phiên vào subject, hoặc xếp trạng thái vận hành vào resource/policy. Điều quan trọng là **định nghĩa nhất quán, rõ nguồn cung cấp và mức độ tin cậy**, chứ không phụ thuộc tuyệt đối vào tên trường.

## 3. Những loại thuộc tính Environment thường gặp

| Nhóm | Ví dụ sử dụng trong policy | Nguồn dữ liệu phù hợp | Cần chú ý |
| --- | --- | --- | --- |
| **Thời gian** | Chỉ duyệt trong giờ làm việc; quyền tạm thời chưa hết hạn | Đồng hồ server được đồng bộ, hệ thống lịch đáng tin cậy | Múi giờ, giờ mùa hè, chênh lệch đồng hồ, mốc biên |
| **Kênh mạng** | Thao tác nhạy cảm chỉ qua kênh đã được xác minh | Reverse proxy/gateway cấu hình tin cậy, kết quả kiểm tra kết nối | `X-Forwarded-For` do client tự gửi có thể giả mạo nếu proxy cấu hình sai; IP riêng không đủ chứng minh người dùng an toàn |
| **Phiên/xác thực tăng cường** | Yêu cầu MFA mới xác minh trong 10 phút gần nhất | Session server hoặc claim từ IdP đã được xác minh | MFA đã bật trên tài khoản khác với MFA **đã hoàn tất cho phiên này**; kiểm tra thời hạn và khả năng bị thu hồi |
| **Trạng thái vận hành** | Tạm dừng duyệt khi hệ thống đang đóng kỳ kế toán hoặc xử lý sự cố | Dịch vụ/chính sách vận hành có quyền cập nhật | Phân biệt “không đóng băng” với “không đọc được trạng thái đóng băng” |
| **Mức rủi ro** | Giao dịch bất thường cần xác minh bổ sung | Bộ đánh giá rủi ro có kiểm soát, dữ liệu chống gian lận | Điểm rủi ro có độ trễ và sai số; cần giới hạn mức độ tin tưởng |
| **Thiết bị và vị trí** | Chỉ cho phép từ thiết bị quản lý hoặc yêu cầu xác minh lại khi vị trí bất thường | Attestation/MDM có xác minh; tín hiệu vị trí có đánh giá độ tin cậy | GPS/IP tự khai hoặc suy đoán địa lý dễ sai, khó dùng làm bằng chứng duy nhất |

**Environment thường thay đổi nhanh hơn permission.** Lan có thể giữ role `approver` trong nhiều tháng, nhưng phiên MFA chỉ có hiệu lực trong một khoảng thời gian ngắn; mạng truy cập hoặc trạng thái bảo trì cũng có thể đổi ngay trong một phiên.

Vì vậy, mô hình môi trường tốt cần trả lời ba câu hỏi cho **mỗi thuộc tính**: **ai cung cấp**, **được cập nhật khi nào** và **làm gì nếu thiếu hoặc không còn tin cậy**.

## 4. Tình huống thực tế: cùng permission, kết quả khác nhau

Giả sử công ty triển khai chính sách phê duyệt hóa đơn:

1. Người dùng phải đang hoạt động, có permission `invoice:approve` **trong tenant của hóa đơn**.
2. Hóa đơn phải ở trạng thái `pending`, và người duyệt **không phải người tạo** hóa đơn.
3. Chỉ duyệt từ **09:00 đến trước 18:00, thứ Hai–thứ Sáu**, theo múi giờ `Asia/Ho_Chi_Minh`.
4. Kênh mạng hiện tại phải được server xác định là `managed`.
5. Phiên phải hoàn tất xác thực MFA tăng cường **không quá 10 phút trước thời điểm duyệt**.
6. Trạng thái vận hành phải xác nhận rõ ràng rằng **không có lệnh đóng băng phê duyệt**.

Đây là **chính sách minh họa** để thấy cách Environment tham gia quyết định. Giờ làm việc, điều kiện mạng và thời hạn MFA cần được điều chỉnh theo nghiệp vụ và mô hình rủi ro của hệ thống thực tế.

| Yêu cầu của Lan (đều có permission `invoice:approve`) | Điều kiện khác nhau | Quyết định |
| --- | --- | --- |
| 10:30 thứ Ba, mạng quản lý, MFA cách 3 phút, không đóng băng, hóa đơn `pending` cùng tenant do Minh tạo | Đáp ứng tất cả | **ALLOW** |
| 20:30 thứ Ba, các yếu tố khác đạt | Ngoài giờ được duyệt | **DENY** |
| 10:30 thứ Ba, đang dùng mạng `external` | Mức tin cậy mạng không đạt | **DENY** |
| 10:30, mạng quản lý, MFA cách 20 phút | MFA đã quá thời hạn | **DENY** |
| 10:30, không xác định được trạng thái đóng băng | Thiếu dữ liệu bắt buộc | **DENY** |
| 10:30, mọi điều kiện môi trường đạt, nhưng hóa đơn thuộc `T2` | Sai ranh giới tenant (thuộc tính chủ thể/tài nguyên) | **DENY** |
| 10:30, mọi điều kiện môi trường đạt, nhưng hóa đơn do chính Lan tạo | Vi phạm tách biệt nhiệm vụ | **DENY** |

Ví dụ thể hiện chính xác vai trò của Environment: **permission vẫn giữ nguyên**, còn kết quả thay đổi theo thời gian, kênh truy cập, trạng thái phiên và vận hành. Đồng thời, Environment **không thay thế** các kiểm tra quyền theo đối tượng và tenant.

## 5. Viết policy kết hợp RBAC và ABAC

RBAC có thể gán permission `invoice:approve` cho role `approver` trong tenant. ABAC bổ sung điều kiện theo tài nguyên và Environment:

```text
ALLOW invoice:approve WHEN
    subject.active = true
    AND subject.hasPermission(invoice:approve, resource.tenantId)
    AND subject.tenantId = resource.tenantId
    AND resource.status = pending
    AND resource.createdBy != subject.id
    AND environment.localBusinessDay = true
    AND 09:00 <= environment.localTime < 18:00
    AND environment.networkAssurance = managed
    AND environment.mfaAgeMinutes BETWEEN 0 AND 10
    AND environment.approvalFreeze = false

OTHERWISE DENY
```

Trong policy này, các điều kiện kết hợp bằng phép **AND**: một điều kiện bắt buộc không đạt thì không cho phép. Nếu thuộc tính môi trường không có hoặc không được xác minh, giá trị cần được xử lý là **UNKNOWN** và thường dẫn đến **DENY** đối với thao tác nhạy cảm, thay vì mặc nhiên coi là trạng thái an toàn.

**Không nên biến mọi vấn đề thành role mới.** Tạo các role như `approver-office-hours`, `approver-mfa`, `approver-vpn` dễ làm số role tăng không kiểm soát và gây khó khi các điều kiện thay đổi. Dùng role/permission để quản lý **năng lực được cấp**, còn Environment để quản lý **điều kiện áp dụng tại thời điểm truy cập**.

## 6. Thực thi tại server bằng TypeScript

Ví dụ sau thể hiện hàm quyết định có thể kiểm thử độc lập. Giả định server đã xác minh `subject` từ phiên, đã tải `invoice` từ cơ sở dữ liệu và đã dựng `environment` từ **nguồn tin cậy**, không lấy nguyên vẹn các thuộc tính này từ body/header tùy ý của client.

```ts
type Subject = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: readonly string[];
};

type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: "pending" | "approved" | "rejected";
};

type Environment = {
  nowUtc: Date; // Server lấy từ đồng hồ tin cậy
  networkAssurance: "managed" | "external" | "unknown";
  mfaVerifiedAtUtc: Date | null; // Đã xác minh từ phiên/IdP
  approvalFreeze: boolean | null; // null = không xác định
};

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function withinApprovalHours(nowUtc: Date): boolean {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "Asia/Ho_Chi_Minh",
    weekday: "short",
    hour: "2-digit",
    hourCycle: "h23",
  }).formatToParts(nowUtc);

  const weekday = parts.find(p => p.type === "weekday")?.value;
  const hour = Number(parts.find(p => p.type === "hour")?.value);

  return weekday !== "Sat" && weekday !== "Sun" &&
    weekday !== undefined && Number.isInteger(hour) &&
    hour >= 9 && hour < 18;
}

function authorizeInvoiceApproval(
  subject: Subject | null,
  invoice: Invoice,
  env: Environment,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!subject || !subject.active) return deny("INVALID_SUBJECT");
  if (!subject.permissions.includes("invoice:approve")) {
    return deny("MISSING_PERMISSION");
  }
  if (subject.tenantId !== invoice.tenantId) return deny("TENANT_MISMATCH");
  if (invoice.status !== "pending") return deny("INVALID_STATUS");
  if (invoice.createdBy === subject.id) return deny("SELF_APPROVAL");

  const now = env.nowUtc.getTime();
  if (!Number.isFinite(now)) return deny("INVALID_TIME");
  if (!withinApprovalHours(env.nowUtc)) return deny("OUTSIDE_APPROVAL_HOURS");
  if (env.networkAssurance !== "managed") return deny("UNTRUSTED_NETWORK");

  if (!env.mfaVerifiedAtUtc) return deny("MFA_REQUIRED");
  const mfaAgeMs = now - env.mfaVerifiedAtUtc.getTime();
  if (!Number.isFinite(mfaAgeMs) || mfaAgeMs < 0 || mfaAgeMs > 10 * 60_000) {
    return deny("MFA_EXPIRED_OR_INVALID");
  }

  if (env.approvalFreeze !== false) return deny("APPROVAL_FROZEN_OR_UNKNOWN");
  return { effect: "ALLOW" };
}
```

Ví dụ sử dụng:

```ts
const lan: Subject = {
  id: "lan", tenantId: "T1", active: true,
  permissions: ["invoice:approve"],
};

const invoice: Invoice = {
  id: "INV-17", tenantId: "T1", createdBy: "minh", status: "pending",
};

const env: Environment = {
  nowUtc: new Date("2026-11-24T03:30:00Z"), // 10:30 tại Việt Nam, thứ Ba
  networkAssurance: "managed",
  mfaVerifiedAtUtc: new Date("2026-11-24T03:27:00Z"),
  approvalFreeze: false,
};

authorizeInvoiceApproval(lan, invoice, env);
// { effect: "ALLOW" }

authorizeInvoiceApproval(lan, invoice, {
  ...env,
  mfaVerifiedAtUtc: new Date("2026-11-24T03:00:00Z"),
});
// { effect: "DENY", reason: "MFA_EXPIRED_OR_INVALID" }
```

Ví dụ chủ động dùng múi giờ IANA `Asia/Ho_Chi_Minh` thay vì giả định mọi người dùng đều ở UTC. Phân tích theo **giờ địa phương của policy** vẫn dựa trên dấu thời gian UTC từ server; nếu hệ thống phục vụ nhiều khu vực, cần chọn múi giờ theo chính sách được quản lý chính thức. Khi cần kiểm tra từng phút/giây, ngày nghỉ lễ hoặc lịch làm việc đặc biệt, nên dùng dịch vụ lịch hoặc thư viện thời gian phù hợp; hàm trên chỉ hiện thực hóa chính sách minh họa theo giờ nguyên.

### Dựng Environment đúng chỗ

Trong xử lý API, dữ liệu Environment có thể được dựng theo một luồng như sau:

```text
1. Xác thực request -> principal từ token/session đã được xác minh.
2. Tải resource theo ID với giới hạn tenant từ principal.
3. Lấy thời gian hiện tại từ server.
4. Lấy mức tin cậy mạng từ gateway/proxy được cấu hình tin cậy.
5. Lấy thời điểm MFA gần nhất từ phiên/IdP đã kiểm chứng.
6. Lấy trạng thái đóng băng từ nguồn chính sách vận hành.
7. Gọi authorizeInvoiceApproval(...).
8. Nếu ALLOW, thực thi thao tác với bảo vệ giao dịch phù hợp;
   nếu DENY, từ chối và ghi audit.
```

Client có thể gửi yêu cầu và một số bằng chứng đã được ký/xác minh, nhưng **không được tự quyết định** `networkAssurance = managed`, `approvalFreeze = false`, hoặc `mfaVerifiedAtUtc = now`. Tương tự, không tin `tenantId` và `role` tự khai trong request. Nếu không truy vấn được dữ liệu quan trọng, điểm kiểm tra quyền nên trả **DENY** hoặc lỗi không cho thực thi tùy giao thức; không tự suy diễn là `false`, `trusted` hay “đã đủ MFA”.

**Lưu ý về tính đồng thời:** quyết định `ALLOW` có thể trở nên lỗi thời nếu hóa đơn bị duyệt bởi luồng khác, tài khoản bị thu hồi quyền hoặc chính sách đóng băng thay đổi trước khi ghi. Với thao tác ghi, nên dùng transaction, cập nhật có điều kiện `status = pending`, kiểm tra phiên bản và tái đánh giá các điều kiện bắt buộc ở ranh giới thực thi phù hợp. Việc tách hàm policy khỏi handler làm kiểm thử dễ hơn nhưng **không tự giải quyết** vấn đề race condition.

## 7. Độ tin cậy, tính mới và lỗi của thuộc tính môi trường

Một giá trị Environment chỉ có ích khi biết **nó có đúng, còn hiệu lực và được ai xác nhận**.

### 7.1. Không tin dữ liệu client tự khai

Ví dụ không an toàn:

```ts
// KHÔNG AN TOÀN: client tự khai các điều kiện cấp quyền.
const trusted = req.body.networkAssurance === "managed";
const inWorkingHours = req.body.localHour >= 9 && req.body.localHour < 18;
if (trusted && inWorkingHours) approveInvoice();
```

Kẻ gọi API có thể sửa body, giả IP hoặc gửi header thời gian tùy ý. Quyết định phải dựa trên **nguồn do server tin cậy và kiểm chứng**. Với reverse proxy, chỉ đọc header chuyển tiếp khi đường đi qua proxy tin cậy và cấu hình loại bỏ header giả do client đưa vào. **IP hoặc vị trí địa lý đơn lẻ không xác thực danh tính/thiết bị** và không nên là cơ sở duy nhất cho quyền quan trọng.

### 7.2. Xác định thời hạn hiệu lực và cách xử lý UNKNOWN

Một số nguyên tắc:

- **Thời gian:** đồng bộ đồng hồ server, lưu dấu thời gian chuẩn UTC, đánh giá trong múi giờ policy; kiểm thử đúng các mốc `09:00`, `18:00` và bước qua ngày.
- **MFA:** phân biệt MFA được cấu hình sẵn với MFA thực sự đã hoàn tất trong phiên; từ chối mốc thời gian tương lai hoặc ngoài cửa sổ hiệu lực, xử lý trường hợp phiên bị thu hồi.
- **Tín hiệu mạng/thiết bị:** gắn mức tin cậy với nguồn xác minh; có trạng thái `unknown`, không biến thông tin thiếu thành “tin cậy”.
- **Đóng băng/khẩn cấp:** nếu dịch vụ trạng thái không phản hồi, không được coi “chưa nhận thông báo” là “không có lệnh đóng băng”.
- **Bộ nhớ đệm:** chính sách phải quy định TTL, invalidation và các hành động cần kiểm tra lại theo thời điểm. Một kết quả authorization đã cache không mặc nhiên áp dụng cho lượt truy cập mới.

**Fail closed / deny by default** thích hợp cho các kiểm tra bảo mật bắt buộc. Trong một hệ thống lớn, thiếu dữ liệu cũng có thể trả về kết quả nội bộ **INDETERMINATE/ERROR** để phân biệt lỗi đánh giá với vi phạm chính sách; điều kiện quan trọng là **không thực thi hành động** khi chưa có quyết định cho phép hợp lệ.

### 7.3. Chính sách linh hoạt nhưng cần quản trị

Cửa sổ thời gian, thời hạn MFA và mức tin cậy mạng nên được mô tả thành policy có phiên bản, chủ thể sở hữu và quy trình thay đổi. Không nên sao chép các điều kiện khác nhau vào nhiều endpoint vì sẽ dẫn đến phân quyền không nhất quán. Đối với đường truy cập khẩn cấp (**break-glass**), nếu nghiệp vụ thực sự cần, phải xây dựng **chính sách riêng** với phạm vi hẹp, thời hạn ngắn, xác thực mạnh và audit/cảnh báo; không bỏ qua Environment bằng cách sửa dữ liệu đầu vào cho phù hợp.

## 8. Kiểm toán quyết định có Environment

Khi ghi nhận quyết định, nên lưu **đủ thông tin để giải thích** vì sao yêu cầu được phép hoặc từ chối, đồng thời tránh ghi bí mật phiên, token và dữ liệu cá nhân không cần thiết. Ví dụ:

```json
{
  "subjectId": "lan",
  "tenantId": "T1",
  "action": "invoice:approve",
  "resourceId": "INV-17",
  "decision": "DENY",
  "reason": "MFA_EXPIRED_OR_INVALID",
  "evaluatedAtUtc": "2026-11-24T03:30:00Z",
  "environmentSignals": {
    "networkAssurance": "managed",
    "mfaFresh": false,
    "approvalFreeze": false
  },
  "policyVersion": "invoice-approval-v2"
}
```

Trong môi trường sản xuất, event audit nên được tạo từ **đầu vào đã xác minh của server**, có kiểm soát quyền đọc và thời gian lưu trữ. Không phải mọi lần từ chối đều cần log đầy đủ thông tin nhạy cảm; log nên đáp ứng mục tiêu điều tra, phát hiện truy cập bất thường và tuân thủ chính sách bảo vệ dữ liệu.

## 9. Kiểm thử quyết định theo Environment

Để kiểm thử, cố định chủ thể `lan`, hóa đơn `INV-17` ở trạng thái `pending`, cùng tenant `T1`, do người khác tạo, và có permission `invoice:approve`. Thay đổi **một điều kiện** mỗi lần, rồi kiểm thử kết hợp các điều kiện:

| Ca kiểm thử | Điều kiện thay đổi | Kỳ vọng |
| --- | --- | --- |
| Đường đi được phép | 10:30 thứ Ba, `managed`, MFA cách 3 phút, không đóng băng | `ALLOW` |
| Trước giờ mở | 08:59 thứ Ba | `DENY` |
| Đúng giờ mở | 09:00 thứ Ba | `ALLOW` nếu các điều kiện khác đạt |
| Đúng giờ đóng | 18:00 thứ Ba | `DENY` |
| Cuối tuần | 10:30 Chủ nhật | `DENY` |
| Ngoài mạng được xác minh | `external` | `DENY` |
| Không biết trạng thái mạng | `unknown` | `DENY` |
| Chưa hoàn tất MFA | `mfaVerifiedAtUtc = null` | `DENY` |
| MFA vừa đủ hạn | MFA cách đúng 10 phút | `ALLOW` nếu các điều kiện khác đạt |
| MFA quá hạn | MFA cách 10 phút 1 giây | `DENY` |
| Timestamp MFA bất hợp lý | Thời điểm MFA ở tương lai so với server | `DENY` |
| Trạng thái đóng băng | `approvalFreeze = true` | `DENY` |
| Không lấy được trạng thái đóng băng | `approvalFreeze = null` | `DENY` |
| Quyền bị thu hồi | Không còn `invoice:approve` | `DENY` dù Environment đạt |
| Sai tenant hoặc tự duyệt | Tài nguyên ở tenant khác hoặc `createdBy = lan` | `DENY` dù Environment đạt |

Ngoài unit test hàm policy, **integration test** cần gọi endpoint thật để kiểm tra rằng mọi đường vào đều dựng Environment từ nguồn tin cậy. Hãy thử giả mạo header `X-Forwarded-For`, gửi `networkAssurance: "managed"` trong request body, sửa timestamp MFA từ client hoặc gọi API trực tiếp khi UI ẩn nút. Kỳ vọng server vẫn từ chối nếu điều kiện xác minh thực sự không đạt.

### Bài tập áp dụng

Lan có role `approver` ở `T1`. Lúc 10:00 thứ Ba, Lan có phiên MFA hợp lệ và dùng mạng quản lý, nhưng hệ thống đang đóng băng duyệt. Lúc 10:10, lệnh đóng băng được gỡ, nhưng MFA gần nhất của Lan đã cách 13 phút. Đến 10:11, Lan thực hiện MFA mới và gửi lại yêu cầu cho hóa đơn đang chờ duyệt do Minh tạo. Theo chính sách ở mục 4, hệ thống nên trả kết quả gì cho từng lượt?

**Đáp án:** Lượt 10:00 **DENY** do đóng băng; lượt 10:10 **DENY** do MFA quá hạn; lượt 10:11 **ALLOW** nếu các điều kiện khác vẫn đúng. Quyền `invoice:approve` không đổi trong cả ba lượt, nhưng **Environment thay đổi theo thời gian**.

## 10. Ghi nhớ

- **Environment** là các điều kiện **tại thời điểm yêu cầu**, như thời gian, trạng thái phiên, kênh kết nối, rủi ro và trạng thái vận hành.
- **Subject, action, resource, environment** cùng tham gia quyết định authorization theo policy. Environment không thay thế permission, quyền theo đối tượng hay ranh giới tenant.
- **RBAC** cấp bộ quyền nền; **ABAC** có thể áp điều kiện Environment để giới hạn khi nào quyền đó được thực hiện.
- Dữ liệu Environment dùng để cho phép truy cập phải được **server kiểm chứng**, có nguồn, độ tin cậy và thời hạn hiệu lực rõ ràng.
- Với điều kiện bảo mật bắt buộc, **UNKNOWN không được mặc nhiên xem là an toàn**. Hãy thực thi quyết định ở server, kiểm thử mốc thời gian và tín hiệu bị giả mạo, ghi audit phù hợp và quản lý phiên bản policy.
