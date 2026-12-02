# Environment attribute — Thuộc tính môi trường trong ABAC

Trong học phần **SECURITY_AUTHORIZATION_FUNDAMENTALS**, hệ thống quyết định phân quyền dựa trên **chủ thể (subject), hành động (action), tài nguyên (resource) và ngữ cảnh (context)**, chứ không chỉ dựa trên việc người dùng đã đăng nhập. **ABAC (Attribute-Based Access Control)** mở rộng cách đánh giá bằng các thuộc tính được xác minh của chủ thể, tài nguyên, hành động và **môi trường thực hiện yêu cầu**.

**Environment attribute** (thuộc tính môi trường) mô tả *điều kiện xung quanh một yêu cầu tại thời điểm đánh giá*: thời gian, vùng mạng, trạng thái thiết bị, bối cảnh phiên xác thực, vị trí được xác minh ở mức phù hợp, tín hiệu rủi ro hoặc tình trạng vận hành của hệ thống. Cùng một người dùng, cùng một action và cùng một resource có thể nhận kết quả phân quyền **khác nhau** khi môi trường thay đổi.

Ví dụ: nhân viên có role `approver` được quyền xem hóa đơn mọi lúc, nhưng chỉ được **duyệt** hóa đơn khi đang trong khung giờ đã định, xác thực tăng cường còn hiệu lực và thiết bị thỏa yêu cầu bảo mật. Đăng nhập thành công hoặc có role approver **chưa đủ** để cho phép action `invoice:approve`.

> **Nguyên tắc:** thuộc tính môi trường chỉ là **bằng chứng bổ sung** cho một quyết định. Nó không tự biến một subject không có quyền thành subject có quyền; và một điều kiện môi trường không xác minh được thì không được tự suy diễn là an toàn.

## 1. Phân biệt environment attribute với ba nhóm thuộc tính còn lại

Một request phân quyền minh họa:

```text
Subject:
  id = usr_42
  tenantRole = approver
  accountStatus = active

Action:
  invoice:approve

Resource:
  id = inv_204
  tenantId = org_a
  amountMinor = 5000000
  status = submitted

Environment:
  serverTime = 2026-11-28T02:15:00Z
  businessWindowOpen = true
  deviceCompliant = true
  mfaVerifiedAt = 2026-11-28T02:13:00Z
  riskLevel = low
```

| Nhóm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Subject attribute** | Người hoặc service đang gọi có đặc điểm, assignment nào? | `subject.id`, `role@tenant`, `clearance`, `accountStatus` |
| **Action attribute** | Thao tác yêu cầu là gì và có nhạy cảm không? | `invoice:approve`, `document:read`, `export:sensitivity` |
| **Resource attribute** | Đối tượng thực tế có thuộc tính và phạm vi nào? | `tenantId`, `ownerId`, `classification`, `state`, `amountMinor` |
| **Environment attribute** | Điều kiện đang áp dụng **lúc yêu cầu xảy ra** là gì? | `serverTime`, `deviceCompliant`, `networkZone`, `riskLevel` |

Ranh giới phân loại có thể phụ thuộc **cách sản phẩm mô hình hóa**. Ví dụ thông tin MFA vừa có thể được mô tả là thuộc tính phiên xác thực của principal, vừa được đưa vào **ngữ cảnh yêu cầu** để PDP kiểm tra. Điều quan trọng không phải đặt tên nhóm nào, mà là xác định **nguồn dữ liệu, thời điểm hiệu lực và policy sử dụng**.

### Không nhầm lẫn context với dữ liệu do client tự khai

Client có thể gửi một header như `X-Device-Trusted: true` hoặc `X-Office-Network: yes`; đây **không** phải environment attribute đáng tin. Chỉ khi server xác minh bằng chứng qua hạ tầng thích hợp, nó mới có thể biến tín hiệu đầu vào thành thuộc tính đủ tin cậy cho authorization.

## 2. Tại sao ABAC cần thuộc tính môi trường?

RBAC thường trả lời “role này có quyền gọi action nào?”. Với các nghiệp vụ nhạy cảm, **môi trường** giúp thu hẹp quyền theo điều kiện hiện tại:

- **Giới hạn thời gian:** chỉ cho duyệt lệnh vào ca trực hoặc trong cửa sổ bảo trì được phê duyệt.
- **Yêu cầu xác thực nâng mức:** role quản trị đã hợp lệ, nhưng thay cấu hình an ninh cần MFA/step-up mới.
- **Giới hạn thiết bị:** xem dữ liệu thường có thể từ thiết bị cá nhân, còn xuất dữ liệu nhạy cảm yêu cầu thiết bị đã quản lý.
- **Giới hạn mạng theo nguy cơ:** một số chức năng vận hành chỉ từ đường kết nối đã xác minh, không dựa vào IP client tự gửi.
- **Đánh giá rủi ro:** tín hiệu phát hiện phiên bất thường có thể dẫn tới yêu cầu xác thực thêm hoặc từ chối tạm thời theo policy.
- **Trạng thái vận hành:** thao tác thay đổi cấu hình có thể bị hạn chế khi hệ thống đang ở trạng thái ứng cứu sự cố.

**Environment attribute không thay thế quyền gốc.** Ví dụ kết nối từ VPN nội bộ, đang trong giờ làm việc và thiết bị compliant vẫn **không cho phép** một `viewer` duyệt hóa đơn hoặc một admin ở tenant A truy cập tài nguyên tenant B.

### Hai quyết định có thể khác nhau

```text
Request A: usr_42 -> invoice:approve -> inv_204
  role = approver@org_a, tenant hợp lệ
  businessWindowOpen = true
  deviceCompliant = true
  stepUpMfaAge = 2 phút
  => Có thể Permit nếu các điều kiện khác đều thỏa

Request B: usr_42 -> invoice:approve -> inv_204
  role = approver@org_a, tenant hợp lệ
  businessWindowOpen = false
  deviceCompliant = true
  stepUpMfaAge = 2 phút
  => Deny theo chính sách giờ làm việc minh họa
```

Không được lấy kết quả `Permit` của request A rồi tái sử dụng cho request B chỉ vì subject, action và resource giống nhau.

## 3. Danh mục environment attribute và nguồn tin cậy

| Thuộc tính | Ví dụ giá trị | Nguồn xác minh thích hợp | Điểm cần cảnh giác |
| --- | --- | --- | --- |
| **Thời gian** | `serverTime=...` | Đồng hồ server được đồng bộ | Không tin thời gian trình duyệt, sai timezone/DST |
| **Khung giờ nghiệp vụ** | `businessWindowOpen=true` | Service/policy lịch làm việc, timezone tenant đã cấu hình đáng tin | Ngày nghỉ, ca đêm, thay đổi lịch và cutoff |
| **Vùng mạng** | `networkZone=corp` | Gateway/ingress có xác thực, cấu hình trusted proxy, hạ tầng mạng | IP spoof, forwarded headers, NAT, proxy, VPN |
| **Tình trạng thiết bị** | `deviceCompliant=true` | MDM/EDR/attestation hoặc broker xác minh phù hợp | Bản tin cũ, thiết bị bị thu hồi, device ID giả |
| **Mức xác thực phiên** | `mfaVerifiedAt`, `assuranceLevel` | IdP/session server đã xác minh claim đúng issuer/audience | MFA cũ, claim tự gửi hoặc token sai mục đích |
| **Vị trí** | Quốc gia/vùng hoặc một khu vực cho phép | Nguồn định vị và độ tin cậy được đánh giá | IP geolocation là ước lượng; VPN/di động gây sai |
| **Rủi ro phiên** | `riskLevel=low` | Risk engine có nguồn sự kiện và phiên bản mô hình | False positive/negative, dữ liệu trễ |
| **Trạng thái vận hành** | `changeFreeze=true` | Config/service quản trị có kiểm soát | Flag do caller tự khai, cache cũ |
| **Kênh truy cập** | `accessChannel=admin-console` | Gateway/ứng dụng xác nhận luồng, credential scope | Header tự khai, dùng kênh làm “quyền” thay vì context |

Không cần dùng tất cả thuộc tính trên cho mọi action. Càng nhiều điều kiện động càng tăng độ phức tạp, độ trễ và nguy cơ false deny. Hãy chọn những thuộc tính **có khả năng giảm rủi ro thực sự** và định nghĩa nguồn dữ liệu của chúng trước khi đưa vào policy.

## 4. Thuộc tính thời gian: giờ server, timezone và ranh giới

Điều kiện “chỉ cho phép từ 09:00 đến 18:00” dễ bị triển khai sai nếu không xác định:

1. **Timezone nào?** Theo tenant, chi nhánh, người dùng hay UTC?
2. **Ngày nào?** Ngày làm việc, cuối tuần, ngày nghỉ, ca đêm?
3. **Quy tắc biên?** 09:00 có tính; 18:00 có tính hay không? Nên định nghĩa rõ `[09:00, 18:00)`.
4. **Giờ đổi do DST?** Một số vùng có giờ mùa hè; không cộng offset UTC cố định.
5. **Lịch được phê duyệt từ đâu?** Không lấy `timezone` và `workingHours` từ input client làm quyền.
6. **Một request dài vượt biên giờ?** Kiểm tra lúc bắt đầu, lúc commit hoặc tại từng giai đoạn theo độ nhạy cảm.

Ví dụ, để không viết logic timezone rời rạc trong mỗi endpoint, một dịch vụ lịch đã kiểm soát có thể trả:

```json
{
  "businessWindowOpen": true,
  "policyTimezone": "Asia/Ho_Chi_Minh",
  "calendarRevision": "calendar-org-a-v12",
  "evaluatedAt": "2026-11-28T02:15:00Z",
  "nextBoundaryAt": "2026-11-28T11:00:00Z"
}
```

Đây là **dữ liệu minh họa**, không phải kết quả lịch thực tế. Trường `nextBoundaryAt` đặc biệt hữu ích cho cache: một `Permit` dựa vào giờ làm việc **không được** có TTL vượt qua thời điểm điều kiện có thể đổi, trừ khi policy có một cơ chế tái xác minh tương đương.

### Không trộn giờ client với giờ server

```ts
// SAI: thời điểm người dùng gửi lên có thể tự ý thay đổi.
const hour = new Date(request.body.clientTime).getHours();
if (hour >= 9 && hour < 18) allowApprove();

// ĐÚNG VỀ HƯỚNG THIẾT KẾ:
// server clock + lịch tenant đã xác minh -> businessWindowOpen
const window = await trustedBusinessCalendar.evaluate({
  tenantId: resource.tenantId,
  evaluatedAtMs: Date.now()
});
// Bước tiếp theo vẫn cần kiểm tra role, resource, action, context.
```

Ngay cả với đồng hồ server, nên có cơ chế theo dõi lệch giờ giữa các node. Khi chính sách có ranh giới chặt, phải quyết định cách xử lý khi đồng hồ không đủ tin cậy thay vì mặc định cấp quyền.

## 5. Thuộc tính mạng: địa chỉ IP, trusted proxy và “mạng nội bộ”

`clientIp` có thể được sử dụng như một **tín hiệu** của policy, nhưng không phải giấy chứng nhận danh tính hay quyền.

**Một tình huống dễ sai:**

```ts
// SAI nếu API truy cập trực tiếp hoặc proxy không kiểm soát header.
const clientIp = request.headers["x-forwarded-for"];
if (String(clientIp).startsWith("10.")) {
  return "Permit";
}
```

Caller có thể tự gửi `X-Forwarded-For` khi hạ tầng không cấu hình tin cậy hoặc một hop ở giữa không xóa/ghi lại header đúng cách. Dải IP private cũng không chứng minh người dùng ở “văn phòng” trong mọi kiến trúc. NAT, reverse proxy, CDN, IPv6, VPN và service mesh đều làm thay đổi cách nhìn địa chỉ.

### Cách tạo network attribute đáng tin hơn

- Xác định các hop proxy/ingress **được phép tin**, cấu hình proxy chỉ chấp nhận hoặc ghi lại forwarded headers theo quy tắc rõ ràng.
- Ở gateway, xác minh kết nối/identity giữa các thành phần khi phù hợp (ví dụ mTLS đối với workload), rồi chuẩn hóa metadata có nguồn gốc.
- Tạo `networkZone` hoặc `accessPath` từ dữ liệu đã xác minh; không để ứng dụng nhận raw string từ client và gọi đó là “trusted”.
- Trên mỗi đường gọi HTTP, gRPC, job hoặc nội bộ, có quy tắc kiểm tra tương đương; không đặt niềm tin vào tên route hoặc origin CORS.
- Với yêu cầu độ tin cậy cao, kết hợp mạng với **identity, device posture, permission và bối cảnh phiên**, không dùng kết nối VPN như giấy phép truy cập tất cả.

Một thuộc tính `networkZone="corp"` có thể giúp **thu hẹp** quyền đối với thao tác bảo trì, nhưng nếu actor không có `system:deploy` hoặc tenant scope đúng thì kết quả vẫn là `Deny`.

## 6. Thiết bị, vị trí, phiên và rủi ro: ý nghĩa cùng giới hạn

### Device posture

`deviceCompliant` có thể dựa trên chính sách MDM/EDR: thiết bị có đăng ký, được mã hóa, có cấu hình tối thiểu, không bị thu hồi và báo cáo đủ mới. PDP cần biết **ai phát hành**, **thiết bị nào gắn với phiên** và **bằng chứng còn hiệu lực tới lúc nào**.

Một cờ `deviceCompliant=true` trong cookie tự sửa hoặc body JSON là không có giá trị bảo mật. Trường hợp thiết bị không báo cáo trạng thái phải được xử lý thành **thiếu/không sẵn sàng**, không tự suy đoán compliant.

### Vị trí

Địa chỉ IP suy ra địa lý chỉ là một **ước lượng**; VPN, mạng di động, proxy và lỗi cơ sở dữ liệu có thể khiến vị trí sai. Một yêu cầu tại nhà không nhất thiết là tấn công; không nên biến vị trí ước lượng thành bằng chứng tuyệt đối về nơi ở hay danh tính của người dùng. Với quyết định quan trọng, xác định độ tin cậy tối thiểu, các kênh thay thế và tác động tới quyền riêng tư.

### Assurance và step-up

`mfaVerifiedAt` cho biết thời điểm MFA/step-up được **server hoặc IdP đáng tin chứng nhận**. Khi yêu cầu action đặc quyền, policy có thể quy định MFA không quá 5 phút — đây chỉ là **ví dụ học thuật**, không phải chuẩn cho mọi ứng dụng. Cần kiểm tra đúng phiên/principal, phương thức hợp lệ, thời điểm server và khả năng token đã bị thu hồi.

MFA hợp lệ **không tạo ra** permission `member:grant-admin` cho một `viewer`; nó chỉ đáp ứng một điều kiện bổ sung khi subject đã có quyền phù hợp.

### Risk score

Một risk engine có thể dùng tốc độ truy cập, tín hiệu bất thường của phiên, thông tin xác thực và dấu hiệu thiết bị để đưa ra `low/medium/high`. Nếu policy chỉ cho xuất dữ liệu khi `riskLevel=low`, cả `high` lẫn `unknown` đều không được âm thầm biến thành `low`.

Rủi ro là tín hiệu **có sai số** và có thể thay đổi nhanh; cần kiểm thử false positive, tác động tới người dùng và luồng xác minh lại/khôi phục quyền phù hợp. Tránh lưu quá nhiều dữ liệu nhạy cảm chỉ để giải thích một risk score.

## 7. Xây dựng “attribute contract” cho môi trường

Một **attribute contract** xác định thuộc tính nào cần cho từng action, giá trị hợp lệ, nguồn tin cậy và độ tươi. Ví dụ:

| Action | Environment bắt buộc trong chính sách minh họa | Khi thiếu/không tin cậy |
| --- | --- | --- |
| `document:read-summary` | Có thể chỉ cần ngữ cảnh phiên server đã xác thực | Không tự thêm yêu cầu device/risk nếu policy không dùng |
| `document:export` | Device compliant, MFA mới, risk level thích hợp | Không `Permit` nếu không xác minh được trường bắt buộc |
| `invoice:approve` | Giờ nghiệp vụ hợp lệ, MFA mới, device compliant, risk low | Không `Permit`; có thể `Indeterminate` nếu PIP lỗi |
| `member:grant-admin` | Step-up, thời hạn phê duyệt, kênh/quy trình được kiểm soát | Không `Permit`; không mặc định dùng role để bỏ qua |
| `system:deploy` | Thời điểm change window, môi trường đích, tình trạng change freeze | Không `Permit` khi điều kiện vận hành bắt buộc không đáp ứng |

Hợp đồng nên xác định ít nhất:

- **Tên/kiểu/miền giá trị**: `businessWindowOpen: boolean`, `riskLevel: low|medium|high`; không chấp nhận chuỗi `"true"` như boolean.
- **Nguồn/provenance**: server clock, IdP, MDM, risk engine, gateway được phép tin; xử lý trường hợp nguồn tranh chấp.
- **Độ tươi/expiry**: `observedAt`, `validUntil` hoặc revision; quyết định sẽ hết hạn khi bằng chứng hết hạn.
- **Phạm vi gắn kết**: chủ thể, phiên, thiết bị, tenant, action và resource nào mà kết quả có ý nghĩa.
- **Lỗi**: thiếu, sai kiểu, quá hạn, PIP timeout và trạng thái chưa xác định được mô hình hóa ra sao.
- **Phiên bản contract/policy**: đảm bảo thay đổi schema không khiến hệ thống bỏ qua kiểm tra.

### Missing khác false, 0 và lỗi nguồn

| Dữ liệu | Ý nghĩa đúng |
| --- | --- |
| `{kind:"ok", value:false}` cho `deviceCompliant` | Có bằng chứng thiết bị **không** compliant ⇒ `Deny` |
| `{kind:"missing"}` | Không có dữ liệu cần thiết ⇒ không được giả định `true` |
| `{kind:"invalid"}` | Sai kiểu/giá trị ⇒ không dùng cho cấp quyền |
| `{kind:"unavailable"}` | Nguồn dữ liệu lỗi ⇒ không cấp quyền khi trường đó bắt buộc |
| `riskScore=0` có schema hợp lệ | Giá trị điểm bằng 0, **không** phải “không có score” |

Đừng dùng `if (!riskScore)` để kết luận score thiếu: `0` có thể là giá trị hợp lệ. Đừng dùng `deviceCompliant ?? true` hoặc `riskLevel ?? "low"` để “giữ hệ thống hoạt động” — đây là lỗi **fail-open**.

## 8. Thiết kế luồng PEP – PDP – PIP cho environment attribute

```mermaid
sequenceDiagram
    participant C as Client
    participant E as PEP / API
    participant I as PIP môi trường
    participant D as PDP
    participant R as Repository / DB
    C->>E: POST /invoices/{id}/approve
    E->>E: Xác thực actor, parse action
    E->>R: Tải invoice và tenant thật
    R-->>E: Invoice + version
    E->>I: Lấy business window, MFA, device, risk
    I-->>E: Facts đã xác minh + provenance + độ tươi
    E->>D: Subject + action + resource + context
    D-->>E: Permit/Deny/Indeterminate + policy version
    alt Permit và guard hợp lệ
      E->>R: Ghi với transaction/guard
      R-->>E: COMMITTED hoặc CONFLICT
      E-->>C: Response theo kết quả thực thi
    else Không Permit
      E-->>C: Không thực thi, lỗi an toàn
    end
```

Trong hệ thống thật, các thành phần có thể cùng nằm trong một service. Điểm cốt lõi là PEP chỉ cho hành động xảy ra sau một `Permit` đáng tin; PIP cung cấp dữ liệu **được xác minh** và PDP có logic rõ ràng cho các thuộc tính vắng mặt hoặc quá hạn.

**Không chuyển việc xác minh sang frontend.** UI có thể cảnh báo “hãy xác thực lại MFA” hoặc “thiết bị không đủ điều kiện”, nhưng gọi API trực tiếp vẫn phải qua PEP ở server.

## 9. Ví dụ TypeScript: chính sách duyệt hóa đơn có environment attribute

Ta thiết kế **chính sách ví dụ**, không phải quy định áp dụng cho mọi sản phẩm:

1. Principal đã xác thực, tài khoản `active`, role `approver` hiệu lực trong **tenant thật** của invoice.
2. Invoice có trạng thái `submitted`, không do actor tạo, số tiền `amountMinor` không vượt `approvalLimitMinor` của actor.
3. `businessWindowOpen=true` từ lịch nghiệp vụ đáng tin.
4. `deviceCompliant=true` từ nguồn posture đáng tin.
5. `riskLevel="low"` từ risk engine đủ mới.
6. `mfaVerifiedAtMs` được xác minh, không ở tương lai và cách thời điểm server **ít hơn 5 phút**.
7. Khi thuộc tính môi trường cần thiết thiếu/invalid/unavailable/quá cũ, kết quả là `Indeterminate`; PEP **không thực thi**. Khi thuộc tính đầy đủ nhưng điều kiện sai, trả `Deny`.

Chú ý: action được kiểm tra là `invoice:approve`; quyền đọc invoice hoặc vai trò ở tenant khác không thể thay thế.

### Kiểu dữ liệu: mô hình hóa trạng thái của bằng chứng

```ts
type Fact<T> =
  | { kind: "ok"; value: T; observedAtMs: number; source: string }
  | { kind: "missing" }
  | { kind: "invalid" }
  | { kind: "unavailable" };

type Principal = {
  id: string;
  accountStatus: "active" | "disabled";
  tenantId: string;
  role: "viewer" | "approver";
  approvalLimitMinor: number;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "submitted" | "approved" | "cancelled";
  createdBy: string;
  amountMinor: number;
  authzVersion: number;
};

type Environment = {
  businessWindowOpen: Fact<boolean>;
  deviceCompliant: Fact<boolean>;
  riskLevel: Fact<"low" | "medium" | "high">;
  mfaVerifiedAtMs: Fact<number>;
};

type Decision =
  | { effect: "Permit"; reason: "CONDITIONS_MET" }
  | { effect: "Deny"; reason: "BUSINESS_RULE_OR_CONTEXT_DENIED" }
  | { effect: "Indeterminate"; reason: "ENV_ATTRIBUTE_UNAVAILABLE" };

const MAX_SIGNAL_AGE_MS = 30 * 1000; // ví dụ: 30 giây
const MAX_MFA_AGE_MS = 5 * 60 * 1000; // ví dụ: 5 phút

function knownFresh<T>(
  fact: Fact<T>,
  nowMs: number,
  maxAgeMs: number
): fact is { kind: "ok"; value: T; observedAtMs: number; source: string } {
  return (
    fact.kind === "ok" &&
    Number.isFinite(fact.observedAtMs) &&
    fact.observedAtMs <= nowMs &&
    nowMs - fact.observedAtMs < maxAgeMs &&
    fact.source.length > 0
  );
}
```

Kiểu `Fact<T>` phân biệt **đã xác minh giá trị** với **thiếu/sai/không tải được**. Dữ liệu `kind:"ok"` phải được **parser và nguồn tin cậy ở server** xác minh trước khi gọi hàm policy; TypeScript tự nó không chống được payload giả hoặc dữ liệu JS sai kiểu lúc runtime.

### Hàm quyết định

```ts
function decideApproval(
  principal: Principal,
  invoice: Invoice,
  env: Environment,
  nowMs: number
): Decision {
  // Các thuộc tính subject/resource đã được parser server xác minh.
  if (
    principal.accountStatus !== "active" ||
    principal.role !== "approver" ||
    principal.tenantId !== invoice.tenantId ||
    invoice.status !== "submitted" ||
    invoice.createdBy === principal.id ||
    invoice.amountMinor < 0 ||
    invoice.amountMinor > principal.approvalLimitMinor
  ) {
    return {
      effect: "Deny",
      reason: "BUSINESS_RULE_OR_CONTEXT_DENIED"
    };
  }

  // Các signal động phải đủ mới và có nguồn xác minh.
  if (
    !knownFresh(env.businessWindowOpen, nowMs, MAX_SIGNAL_AGE_MS) ||
    !knownFresh(env.deviceCompliant, nowMs, MAX_SIGNAL_AGE_MS) ||
    !knownFresh(env.riskLevel, nowMs, MAX_SIGNAL_AGE_MS) ||
    !knownFresh(env.mfaVerifiedAtMs, nowMs, MAX_SIGNAL_AGE_MS)
  ) {
    return {
      effect: "Indeterminate",
      reason: "ENV_ATTRIBUTE_UNAVAILABLE"
    };
  }

  if (
    !env.businessWindowOpen.value ||
    !env.deviceCompliant.value ||
    env.riskLevel.value !== "low"
  ) {
    return {
      effect: "Deny",
      reason: "BUSINESS_RULE_OR_CONTEXT_DENIED"
    };
  }

  const mfaAt = env.mfaVerifiedAtMs.value;
  if (!Number.isFinite(mfaAt) || mfaAt > nowMs) {
    return {
      effect: "Indeterminate",
      reason: "ENV_ATTRIBUTE_UNAVAILABLE"
    };
  }
  if (nowMs - mfaAt >= MAX_MFA_AGE_MS) {
    return {
      effect: "Deny",
      reason: "BUSINESS_RULE_OR_CONTEXT_DENIED"
    };
  }

  return { effect: "Permit", reason: "CONDITIONS_MET" };
}
```

**Chi tiết quan trọng:** Có hai đồng hồ khác nhau cần phân biệt. `observedAtMs` là thời điểm PIP lấy/xác minh **fact**; `mfaVerifiedAtMs.value` là thời điểm diễn ra **MFA**. Một bản ghi MFA có thể vừa được PIP tải nhưng bản thân lần xác thực đã quá 5 phút. Code kiểm tra **cả độ tươi của fact lẫn tuổi của bằng chứng MFA**.

Các giả định an toàn để ví dụ có ý nghĩa:

- `Principal`, `Invoice` và mỗi `Fact.kind="ok"` là **dữ liệu server đã xác minh**, bao gồm tính hợp lệ của enum, số tiền, hạn mức và thời gian. Không được đưa trực tiếp request body vào hàm.
- `source` không phải chuỗi client muốn điền gì cũng được; lớp thu thập phải kiểm tra nguồn được phép cho **từng loại attribute**, chữ ký/phiên/binding khi cần.
- `businessWindowOpen` phải được tính theo timezone/lịch được phê duyệt và không được giữ kết quả `true` sau ranh giới của cửa sổ thời gian, dù timestamp lấy fact còn mới.
- Một rủi ro/tín hiệu an ninh có thể thay đổi nhanh hơn 30 giây. Giá trị TTL minh họa cần điều chỉnh theo chính sách và cam kết thu hồi thực tế.
- Tình huống có rule `Deny` độc lập (ví dụ role không phải approver) có thể trả `Deny` ngay cả khi môi trường không tải được. Nhưng **không được Permit** khi thiếu bất kỳ thuộc tính bắt buộc nào của nhánh cho phép.

### Tích hợp tại PEP server

```ts
// Pseudocode: service, repository, transaction do ứng dụng triển khai.
const actor = await authenticateRequest(request);
if (!actor) return reply.status(401).send({ error: "UNAUTHENTICATED" });

const invoice = await invoices.loadById(request.params.invoiceId);
if (!invoice) return reply.status(404).send({ error: "NOT_FOUND" });

const principal = await principals.loadTenantScope(actor.id, invoice.tenantId);
if (!principal) {
  return reply.status(403).send({ error: "ACCESS_DENIED" });
}

// PIP trả facts đã validate/provenance; không nhận cờ do client tự khai.
let env: Environment;
try {
  env = await environmentPip.loadTrustedFacts({
    actorId: principal.id,
    tenantId: invoice.tenantId,
    sessionId: actor.sessionId,
    action: "invoice:approve"
  });
} catch {
  await auditEnvironmentPipFailure(principal.id, invoice.id);
  // Không dùng mặc định true hoặc Permit cũ khi nguồn môi trường lỗi.
  return reply.status(503).send({ error: "ACCESS_NOT_GRANTED" });
}

const decision = decideApproval(principal, invoice, env, Date.now());
await auditAuthorizationDecision({
  actorId: principal.id,
  action: "invoice:approve",
  resourceId: invoice.id,
  tenantId: invoice.tenantId,
  effect: decision.effect,
  reason: decision.reason
});

if (decision.effect !== "Permit") {
  // Indeterminate không thành Permit. Public response không lộ rule/PII.
  return reply.status(
    decision.effect === "Indeterminate" ? 503 : 403
  ).send({ error: "ACCESS_NOT_GRANTED" });
}

const result = await invoices.approveWithGuards({
  actorId: principal.id,
  invoiceId: invoice.id,
  tenantId: invoice.tenantId,
  expectedAuthzVersion: invoice.authzVersion
});
if (!result.committed) {
  return reply.status(409).send({ error: "STATE_CHANGED" });
}
return reply.status(200).send({ data: { id: invoice.id, status: "approved" } });
```

Đây là **giả mã kiến trúc**, không phải TypeScript chạy độc lập. `environmentPip.loadTrustedFacts` phải xử lý lỗi nguồn thành trạng thái không đủ bằng chứng, không được trả object mang `kind:"ok"` giả. `approveWithGuards` phải bảo đảm các điều kiện bảo mật còn đúng **tại bước ghi**; chỉ kiểm tra version của invoice không đủ nếu role, thiết bị hoặc session bị thu hồi đồng thời.

Nếu hành động rủi ro cao cần bảo đảm chặt, hãy thiết kế **transaction/locking/version** cho tài nguyên và quyền, hoặc áp dụng cơ chế xác minh lại ngay trước commit. Khi không thể giữ môi trường đồng nhất trong toàn bộ transaction, sản phẩm phải xác định giới hạn độ trễ và hậu quả được chấp nhận.

## 10. Quy tắc policy: kết hợp role, resource và environment

Thực tế, policy có thể diễn đạt:

```text
PERMIT invoice:approve IF
    subject.accountStatus == active
    AND subject.role@invoice.tenantId == approver
    AND invoice.status == submitted
    AND subject.id != invoice.createdBy
    AND invoice.amountMinor <= subject.approvalLimitMinor
    AND env.businessWindowOpen == true
    AND env.deviceCompliant == true
    AND env.riskLevel == low
    AND (env.now - env.mfaVerifiedAt) < 5 minutes
ELSE do not Permit
```

Đây là **pseudo-policy**, không phải ngôn ngữ của một PDP cụ thể. Khi sử dụng một policy engine thật, phải biết engine đó xử lý `undefined`, null, lỗi hàm, `NotApplicable`, `Indeterminate` và thuật toán gộp rule ra sao.

### Environment là điều kiện bổ sung, không phải lối tắt

Sai:

```ts
if (environment.networkZone === "corp") {
  return "Permit"; // Bỏ qua actor, action, tenant và resource
}
```

Đúng về mặt nguyên tắc:

```text
Permit = có quyền đúng action
         AND có quyền trên resource thật
         AND tenant/relationship hợp lệ
         AND environment thỏa policy
         AND không có rule Deny ưu tiên cao hơn
```

Không giả định mọi rule trong một hệ thống đều dùng phép `AND` đơn giản; có thể có chính sách phê duyệt khẩn cấp hoặc role đặc biệt được định nghĩa tường minh. Nhưng mọi ngoại lệ phải có **scope, người phê duyệt, thời hạn và kiểm toán**, không phát sinh do một attribute thiếu.

## 11. Environment biến động, cache và thu hồi quyền

Quyết định ABAC có thể đúng tại thời điểm `t0` nhưng sai tại `t1`:

- Khung giờ kết thúc.
- MFA quá 5 phút.
- Thiết bị mất trạng thái compliant.
- Risk engine nâng mức rủi ro phiên.
- User rời tenant, role bị thu hồi hoặc resource đổi owner/tenant.
- Chính sách hoặc lịch vận hành chuyển sang `changeFreeze`.

Vì vậy, **decision cache key** không thể chỉ gồm `subjectId:action:resourceId` nếu quyết định còn phụ thuộc môi trường. Cần một chiến lược phản ánh context/policy và độ tươi; ví dụ key gồm tenant, subject, action, resource, policy version, revision quyền và một phiên bản có ý nghĩa của môi trường. Không phải mọi attribute động đều nên đưa nguyên văn vào key (tránh PII và bùng nổ cardinality).

### TTL phải bị chặn bởi thời hạn yếu tố ngắn nhất

Với quyết định `Permit` dựa vào MFA, giờ nghiệp vụ, device posture và role, thời hạn có hiệu lực an toàn không được vượt qua:

```text
validUntil = min(
  policyCacheDeadline,
  membershipOrGrantExpiry,
  mfaVerifiedAt + allowedMfaAge,
  businessWindowNextBoundary,
  devicePostureExpiry,
  riskEvidenceExpiry
)
```

Đây là **công thức khái niệm**; nếu nguồn không cung cấp expiry đáng tin hoặc cần thu hồi tức thời, hệ thống có thể phải tái đánh giá trực tiếp, dùng version/invalidation hoặc không cache `Permit` cho action đó.

**Không dùng một bản `Permit` cũ khi PIP gặp lỗi** chỉ vì thời hạn cache ứng dụng chưa hết, nếu không chứng minh được nó vẫn đáp ứng giới hạn thu hồi và ngữ cảnh. `Deny` cũng cần được cache có kiểm soát để không giữ từ chối quá lâu sau khi user được cấp quyền hợp lệ.

### TOCTOU và tác vụ nền

Giả sử enqueue export vào giờ làm việc nhưng worker chạy sau giờ. `202 Accepted` không tự chứng minh **job được phép xuất lúc chạy**. Policy phải quy định quyền kiểm tra ở giai đoạn enqueue, execute, status và download; hoặc sử dụng capability có phạm vi và thời hạn rõ ràng. Không dùng context của một request cũ để cho hành động nhạy cảm tiếp diễn vô hạn.

Với request dài hoặc streaming, phải thiết kế chính sách khi posture/session thay đổi giữa chừng. Byte đã gửi không thể thu hồi; yêu cầu nhạy cảm có thể cần tái kiểm tra theo từng đoạn hoặc tách thành tài nguyên ít rủi ro hơn.

## 12. Bảo mật dữ liệu, quyền riêng tư và khả năng quan sát

Environment attribute dễ chứa thông tin nhạy cảm: địa chỉ IP, vị trí, thiết bị và lịch sử hành vi. Thu thập chỉ những tín hiệu cần cho policy; không giữ dữ liệu chi tiết hơn mục đích phân quyền.

### Bằng chứng kiểm toán nên có gì?

Một audit event có thể lưu:

```json
{
  "requestId": "req_204",
  "actorId": "usr_42",
  "action": "invoice:approve",
  "resourceId": "inv_204",
  "tenantId": "org_a",
  "decisionEffect": "Deny",
  "reasonCode": "BUSINESS_WINDOW_CLOSED",
  "policyVersion": "invoice-approve-v6",
  "environmentEvidence": {
    "businessCalendarRevision": "calendar-org-a-v12",
    "devicePostureVerified": true,
    "mfaAgeBucket": "under-5-min"
  }
}
```

Đây là sự kiện **minh họa**. Log ở server cần có quyền truy cập giới hạn theo vai trò/tenant, thời hạn lưu theo chính sách và khả năng truy vết thay đổi policy. Không ghi access token, OTP, secret, toàn bộ lịch sử vị trí hoặc payload riêng tư chỉ để giải thích một `Deny`.

**Response công khai không nên trả tất cả chi tiết môi trường.** Một lỗi `403` có thể trả `ACCESS_DENIED` cùng request ID; thông báo “cần xác thực lại” có thể được cung cấp khi policy cho phép mà không làm lộ tài nguyên. Đừng mặc định tiết lộ `riskScore`, địa chỉ IP đã đánh giá, nhóm ACL hoặc lý do nội bộ nếu caller không có quyền biết.

### Tính minh bạch và trải nghiệm người dùng

Chính sách dựa vào vị trí/thiết bị có thể gây từ chối sai, đặc biệt với người làm việc từ xa hoặc công cụ hỗ trợ tiếp cận. Nên có luồng hỗ trợ rõ ràng: đăng nhập lại, đăng ký thiết bị, xác minh theo cách khác hoặc yêu cầu cấp quyền theo quy trình được phê duyệt. **Không giải quyết sự cố bằng cách bỏ qua kiểm tra môi trường** hoặc cấp quyền quản trị rộng.

## 13. Các lỗi phổ biến

| Lỗi | Biểu hiện | Cách phòng ngừa |
| --- | --- | --- |
| **Tin thời gian client** | User sửa `clientTime` để vào giờ hợp lệ | Dùng giờ server và lịch tin cậy |
| **Tin X-Forwarded-For tùy ý** | Caller giả IP nội bộ | Cấu hình trusted proxy/gateway; chuẩn hóa IP |
| **Tin device header/cookie** | `X-Device-Compliant:true` tạo quyền | Verify MDM/attestation gắn đúng phiên/thiết bị |
| **Nhầm authentication với authorization** | MFA hợp lệ ⇒ cho thao tác admin | Role/action/resource/tenant vẫn phải được kiểm tra |
| **Thiếu attribute thành true** | `deviceCompliant ?? true` | Missing/invalid/unavailable ⇒ không `Permit` |
| **Nhầm 0 với missing** | `if (!riskScore)` | Kiểm tra kiểu và sự hiện diện riêng |
| **Timezone sai** | Dùng offset UTC cố định cho mọi tenant | Chính sách timezone và lịch đã định, xử lý DST |
| **Cache context thiếu** | `Permit` ban sáng dùng cho ca đêm | Chặn TTL, phiên bản context, revalidation |
| **Thiếu phạm vi tenant** | Dùng business window của tenant A cho B | Tenant từ resource thật, chính sách theo tenant |
| **Dựa vào vị trí như bằng chứng tuyệt đối** | IP geo được coi là chính xác 100% | Đánh giá độ tin cậy, privacy và điều kiện phụ |
| **Risk signal cũ** | User bị đánh dấu high risk nhưng cache vẫn low | Định nghĩa freshness, revocation và expiry |
| **PDP lỗi thành success** | `catch(() => true)` | Fail closed, không biến lỗi thành `Permit` |
| **Enforce chỉ trên UI** | Ẩn nút ngoài giờ nhưng API vẫn cho chạy | PEP ở server trên mọi đường gọi |
| **Lưu raw telemetry quá mức** | Log đầy IP, device ID, vị trí, token | Minimize/aggregate/redact và kiểm soát truy cập audit |

## 14. Ma trận kiểm thử Environment attribute

Kiểm thử phải thay đổi **một thuộc tính tại một thời điểm**, giữ nguyên subject, action và resource khi có thể:

| Tình huống | Kỳ vọng |
| --- | --- |
| Approver đúng tenant, invoice submitted, mọi môi trường hợp lệ | `Permit` theo chính sách ví dụ |
| Cùng actor nhưng ngoài business window | `Deny` |
| `businessWindowOpen=false` có nguồn tin cậy | `Deny`, không coi như missing |
| `businessWindowOpen` vắng mặt/`null` | Không `Permit`; báo thiếu thuộc tính bắt buộc |
| Service lịch timeout hoặc lịch tenant không tải được | `Indeterminate`/không cấp quyền |
| Đúng giờ theo client nhưng ngoài giờ theo server | Không dùng giá trị client để cấp quyền |
| Request ở sát mốc đóng cửa sổ | Quy tắc biên và revalidation/commit đúng chính sách |
| Tenant đổi timezone hoặc có ngày nghỉ mới | Cache/policy phản ánh revision và lịch mới |
| User gửi `X-Forwarded-For` giả IP văn phòng | Không coi header chưa xác minh là network attribute tin cậy |
| User kết nối VPN nhưng không có role approver | `Deny` |
| `deviceCompliant=false` | `Deny` |
| Device posture missing, stale hoặc mất nguồn MDM | Không `Permit` |
| Device claim không gắn với phiên/principal hiện tại | Không dùng để cấp quyền |
| MFA vừa được xác minh và đúng phiên | Có thể qua điều kiện MFA |
| MFA đã quá 5 phút | `Deny` cho action yêu cầu fresh MFA |
| MFA timestamp ở tương lai hoặc sai kiểu | Không `Permit` |
| Risk level `high`, role hợp lệ | `Deny` theo policy ví dụ |
| Risk level thiếu/PIP lỗi | Không `Permit` |
| `riskScore=0` với schema hợp lệ | Không đánh đồng với missing |
| Approver tenant A yêu cầu invoice tenant B | `Deny` dù môi trường hợp lệ |
| Invoice không `submitted` hoặc do actor tạo | `Deny` dù môi trường hợp lệ |
| Role bị thu hồi sau khi có `Permit` cache | Không tiếp tục cấp quyền ngoài độ trễ thu hồi cho phép |
| Quyền hoặc posture đổi giữa quyết định và commit | Guard/tái kiểm tra ngăn thao tác trái quyền |
| Job được enqueue trong giờ nhưng chạy ngoài giờ | Policy thời điểm thực thi được áp dụng đúng |
| API REST, GraphQL, RPC hoặc worker cùng action | Mọi đường thực thi có kiểm tra tương đương |
| Audit và response khi môi trường không hợp lệ | Audit đủ lý do nội bộ, response không lộ telemetry nhạy cảm |

### Bài tập tình huống

**Tình huống A.** Một user có role `viewer`, kết nối từ IP văn phòng và thiết bị compliant. API `invoice:approve` chỉ kiểm tra `networkZone="corp"`. Có an toàn không?

**Trả lời:** Không. Điều kiện mạng không thay cho permission; user vẫn cần role/action phù hợp, quyền trên invoice và tenant thực tế, cùng các điều kiện policy khác.

**Tình huống B.** Client gửi `clientTime` nằm trong giờ làm việc; server đang ở ngoài giờ. Tin giá trị nào?

**Trả lời:** Tin thời điểm server đáng tin và lịch đã được phê duyệt. Thời gian client chỉ có thể là thông tin hiển thị hoặc gợi ý, không phải căn cứ cấp quyền.

**Tình huống C.** MFA được xác nhận cách đây 10 phút, nhưng PIP vừa trả record MFA cách đây 1 giây. Có được tính là “MFA dưới 5 phút” không?

**Trả lời:** Không. `observedAt` của bản ghi mới không làm thay đổi `mfaVerifiedAt` của sự kiện xác thực. Phải xét thời gian MFA thực xảy ra.

**Tình huống D.** Risk engine timeout; developer dùng `riskLevel ?? "low"` để cho phép duyệt. Sai ở đâu?

**Trả lời:** Đây là fail-open. Khi `riskLevel` là thuộc tính bắt buộc và không thể xác minh, PEP không được thực thi. Có thể trả lỗi phụ thuộc và ghi audit phù hợp.

**Tình huống E.** Một quyết định `Permit` được cache trong 30 phút dù cửa sổ cho phép kết thúc sau 2 phút. Điều gì xảy ra?

**Trả lời:** Cache có thể cho tiếp tục action ngoài giờ. Phải giới hạn TTL trước ranh giới điều kiện, dùng revision/invalidation hoặc tái đánh giá theo độ nhạy cảm.

**Tình huống F.** Client gửi `X-Device-Compliant: true`, trong khi nguồn MDM báo thiết bị không compliant. Nên đánh giá theo nguồn nào?

**Trả lời:** Chỉ dùng chứng cứ posture đã xác minh qua nguồn tin cậy và được gắn với đúng session/device; header client không có thẩm quyền.

## 15. Checklist áp dụng

- [ ] Environment attribute có **mục đích cụ thể** và action nào phụ thuộc chúng được mô tả rõ?
- [ ] Timezone, lịch, giờ server và quy tắc biên được xác định, không tin thời gian client?
- [ ] Network/IP được chuẩn hóa qua trusted proxy/gateway, không tin forwarded header tùy ý?
- [ ] Device posture và MFA được xác minh từ nguồn đáng tin, gắn đúng phiên và có expiry?
- [ ] Risk signal có version, độ tươi và xử lý sai số phù hợp?
- [ ] Có schema validation và phân biệt `false`/`0` với missing/invalid/unavailable?
- [ ] PEP chỉ thực thi khi có `Permit` trên **subject–action–resource–context** hợp lệ?
- [ ] Role, ACL, tenant và resource vẫn được kiểm tra độc lập với điều kiện môi trường?
- [ ] Decision cache xét các thuộc tính động, phiên bản chính sách và thời hạn ngắn nhất?
- [ ] Transaction, streaming và background job có chính sách đối với context thay đổi?
- [ ] Audit lưu nguồn/phiên bản/lý do tối thiểu mà không ghi token hoặc telemetry quá mức?
- [ ] Negative test có giờ biên, sai timezone, giả header, MFA stale, device/risk missing và cross-tenant?

## 16. Kết luận

**Environment attribute làm cho ABAC phản ánh ngữ cảnh thực tế tại thời điểm yêu cầu**: khung giờ, đường kết nối, tình trạng thiết bị, mức xác thực và tín hiệu rủi ro. Đây là công cụ **thu hẹp và điều kiện hóa quyền**, không phải cách thay thế xác thực principal, role, ACL hoặc kiểm tra resource/tenant ở server.

Muốn dùng thuộc tính môi trường an toàn, cần xác định **nguồn tin cậy, giá trị hợp lệ, độ tươi, giới hạn phạm vi và ngữ nghĩa khi thiếu dữ liệu**; đặt policy minh bạch ở PDP, enforce tại PEP, không để `Permit` cache vượt thời hạn môi trường và kiểm thử cả lúc điều kiện chuyển trạng thái. Khi kết hợp với RBAC, quyền theo đối tượng và tenant, auditing và fail-closed, những thuộc tính này giúp giảm nguy cơ truy cập trái phép mà không biến các header hay tín hiệu không đáng tin thành “quyền” mới.
