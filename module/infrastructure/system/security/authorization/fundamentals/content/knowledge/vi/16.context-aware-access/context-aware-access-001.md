# Thời gian truy cập trong Context-aware Authorization

## 1. Thời gian có thể thay đổi quyết định cấp quyền như thế nào?

Trong **context-aware access**, hệ thống không chỉ hỏi “người dùng có vai trò gì?” mà còn hỏi **“yêu cầu đang xảy ra khi nào và điều kiện thời gian nào đang có hiệu lực?”**. Một người có role `report_exporter` có thể được phép xuất báo cáo trong giờ làm việc, nhưng không được xuất cùng báo cáo ngoài khung giờ; một tài khoản được cấp quyền tạm thời có thể được phép hôm nay nhưng không còn được phép sau khi hết hạn.

Ví dụ trong SaaS nhiều tenant:

> Người có role `report_exporter` đang hoạt động tại tenant của báo cáo chỉ được xuất báo cáo `internal` đã `published` vào **thứ Hai đến thứ Sáu, từ 09:00 (bao gồm) đến trước 18:00** theo múi giờ đã cấu hình của tenant, trừ ngày nghỉ nghiệp vụ; phiên phải được xác minh MFA đủ gần thời điểm thực hiện.

Ở đây, **thời gian truy cập** là một phần của **context (ngữ cảnh)**, được kết hợp với:

- **Subject:** ai đang yêu cầu, membership và role còn hiệu lực không?
- **Action:** `report:read` hay `report:export`?
- **Resource:** báo cáo thuộc tenant nào, trạng thái và phân loại dữ liệu là gì?
- **Context:** thời điểm đáng tin cậy, múi giờ, lịch làm việc, tuổi phiên MFA và những giới hạn khác.

Một lần authentication thành công không tự tạo quyền truy cập vĩnh viễn; token chưa hết hạn cũng không có nghĩa một grant tạm thời còn hiệu lực. Ngược lại, đúng giờ làm việc không thay thế kiểm tra role, tenant, ACL hay quyền theo đối tượng.

Trong module **SECURITY_AUTHORIZATION_FUNDAMENTALS**, thiết kế thời gian truy cập giúp thực hành **RBAC kết hợp ABAC**, phân biệt authentication với authorization, kiểm soát tenant/object ở server, quản lý policy, kiểm toán và kiểm thử lỗ hổng như BOLA/IDOR.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **khung giờ truy cập**, **thời hạn grant**, **thời gian hiệu lực token** và **tuổi MFA**.
2. Đặc tả chính xác một chính sách thời gian có múi giờ, ngày trong tuần, biên bắt đầu/kết thúc và ngoại lệ lịch.
3. Thu thập thời điểm từ nguồn đáng tin cậy, không cho client tự khai giờ để vượt quyền.
4. Kết hợp điều kiện thời gian với role, tenant, object, ABAC và **default deny/fail-closed** tại PEP.
5. Xử lý thời gian thay đổi giữa lúc kiểm tra và thực thi, job nền, cache, thay đổi giờ mùa hè và kiểm thử các thời điểm biên.

## 2. Các loại điều kiện thời gian thường gặp

Không phải yêu cầu nào nói tới “thời gian” cũng có cùng ý nghĩa. Cần phân biệt trước khi viết policy:

| Loại điều kiện | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Khung giờ trong ngày (time-of-day window)** | Bây giờ có nằm trong giờ được phép không? | 09:00–18:00 mỗi ngày làm việc của tenant |
| **Ngày trong tuần** | Hôm nay có nằm trong ngày được phép không? | Thứ Hai–thứ Sáu |
| **Lịch nghiệp vụ và ngày nghỉ** | Có ngoại lệ vào ngày nghỉ hoặc ngày bảo trì không? | Không được export trong ngày nghỉ do tenant cấu hình |
| **Khoảng hiệu lực tuyệt đối** | Grant có bắt đầu và chưa hết hạn không? | `validFromUtc <= now < validUntilUtc` |
| **Tuổi xác thực / step-up MFA** | Lần xác thực mạnh gần nhất còn đủ mới không? | MFA trong vòng 15 phút |
| **Session/token expiry** | Bằng chứng xác thực còn hợp lệ không? | Access token đã quá `exp` thì bị từ chối xác thực |
| **Tạm cấp đặc quyền** | Role nhạy cảm được cấp tới khi nào? | `support_admin@T1` hết hạn cuối ca trực |
| **Điều kiện theo giai đoạn workflow** | Quyền phụ thuộc thời điểm hoặc thời hạn nghiệp vụ không? | Không duyệt hóa đơn sau hạn khóa kỳ |
| **Thời điểm thực thi job** | Quyền còn hiệu lực khi worker bắt đầu thao tác không? | Job xuất báo cáo chạy muộn sau giờ cho phép |

Một hệ thống thường cần **kết hợp nhiều loại điều kiện**. Ví dụ, một grant bắt đầu ngày 10, hết hạn ngày 20 chỉ là điều kiện cần; trong khoảng đó, người dùng còn phải xuất dữ liệu vào giờ hợp lệ và đáp ứng MFA.

### Phân biệt authentication với authorization

| Kiểm tra | Thường thuộc bước nào? | Không được suy luận |
| --- | --- | --- |
| Token chưa hết hạn và chữ ký hợp lệ | Authentication/session validation | Chắc chắn có quyền export |
| Lần MFA mới đủ theo chính sách | Thuộc tính phiên/context phục vụ authorization | Có quyền trên mọi tài nguyên |
| Role binding chưa quá hạn | Entitlement/authorization | Quyền đó có thể dùng ở tenant khác |
| Yêu cầu nằm trong giờ cho phép | Context-aware authorization | Người gọi có role hợp lệ |
| Resource thuộc đúng tenant và được phép xuất | Object-level authorization | Có thể bỏ qua giờ hoặc MFA |

**Quyết định phải dựa trên tất cả điều kiện bắt buộc**, không dựa riêng một kiểm tra “đúng giờ”.

## 3. Từ yêu cầu nghiệp vụ mơ hồ đến policy kiểm thử được

Yêu cầu “chỉ cho nhân viên truy cập trong giờ hành chính” thiếu nhiều thông số:

1. Giờ hành chính của **tenant nào** và theo múi giờ nào?
2. Khung 09:00–18:00 có cho phép đúng 18:00 không?
3. Thứ Bảy, Chủ nhật, ngày lễ, lịch bảo trì và ca đêm được xử lý ra sao?
4. Mốc thời gian được đọc **khi request đến, khi PDP ra quyết định hay khi dữ liệu được xuất**?
5. Nếu thao tác đã bắt đầu lúc 17:59 nhưng hoàn thành sau 18:00, có được phát hành kết quả không?
6. Nếu không tải được lịch nghỉ hoặc cấu hình múi giờ, xử lý thế nào?
7. Có trường hợp hỗ trợ khẩn cấp hoặc cấp quyền tạm thời có kiểm soát không?

Một đặc tả rõ hơn:

```text
Policy ID: report-export-business-hours
Action: report:export
Subject: membership.active=true, role=report_exporter
Scope: membership.tenantId = resource.tenantId = verifiedActiveTenantId
Resource: classification=internal, status=published
Time source: clock của hạ tầng server được tin cậy
Time zone: IANA timeZone cấu hình cho tenant, không nhận từ request body
Schedule: Mon–Fri, 09:00 <= local time < 18:00
Holidays: không cho phép ngày được đánh dấu nghỉ trong calendar đã duyệt
MFA: có step-up hợp lệ, tuổi MFA <= 15 phút
Grant: validFromUtc <= now < validUntilUtc
Default: không thực thi khi không có PERMIT cuối hợp lệ
Errors: không thể xác minh thuộc tính bắt buộc => không thực thi
```

Đây là **đặc tả minh họa** cho nghiệp vụ xuất báo cáo, không phải quy định giờ làm việc chung cho mọi sản phẩm. Nếu tenant có ca đêm, ngày nghỉ khác hoặc việc xuất báo cáo kéo dài, phải điều chỉnh chính sách một cách rõ ràng.

## 4. Mô hình hóa thời gian: instant, local time và time zone

### Instant: thời điểm tuyệt đối

**Instant** là một thời điểm trên trục thời gian toàn cầu, thường lưu dưới dạng timestamp có UTC offset hoặc UTC chuẩn hóa, ví dụ:

```text
2026-11-28T08:15:00Z
```

Dùng instant để so sánh **bắt đầu/hết hạn grant, tuổi MFA, thời điểm ra quyết định và mốc audit**. Đừng so sánh chuỗi ngày giờ không có thông tin múi giờ như thể đó là những thời điểm tuyệt đối.

### Local time: giờ theo lịch của tenant

`09:00` là **giờ địa phương**, không đủ để xác định một instant nếu thiếu ngày và múi giờ. Tenant ở Hà Nội có thể dùng `Asia/Ho_Chi_Minh`; tenant ở New York có thể dùng `America/New_York`. Cùng một UTC instant có thể nằm trong giờ làm việc của tenant này nhưng không nằm trong giờ làm việc của tenant khác.

| Kiểu dữ kiện | Ví dụ | Dùng cho |
| --- | --- | --- |
| UTC instant | `2026-11-28T08:15:00Z` | So sánh hạn grant, session, audit |
| Local time | `09:00` | Định nghĩa cửa sổ giờ làm việc |
| Time zone identifier | `Asia/Ho_Chi_Minh` | Chuyển instant sang ngày/giờ địa phương |
| Local date | `2026-12-01` | Tra lịch nghỉ áp dụng cho tenant |
| Weekly schedule | `Mon–Fri` | Quy tắc ngày trong tuần theo địa phương |

Nên dùng **IANA time zone ID**, không cố định một UTC offset cho các vùng có thay đổi giờ mùa hè. Ví dụ `America/New_York` có offset thay đổi theo mùa; cấu hình cố định `UTC-05:00` không mô tả đúng mọi ngày trong năm.

### Biên khoảng thời gian: quy ước nửa mở

Nên biểu diễn khoảng hợp lệ bằng:

```text
start <= time < end
```

Với khung 09:00–18:00:

| Thời điểm địa phương | Kết quả thời gian |
| --- | --- |
| `08:59:59` | Ngoài khung |
| `09:00:00` | Trong khung |
| `12:00:00` | Trong khung |
| `17:59:59` | Trong khung |
| `18:00:00` | Ngoài khung |

Tương tự, một grant `[validFromUtc, validUntilUtc)` không còn hiệu lực **đúng tại** `validUntilUtc`. Quy ước nửa mở giảm mơ hồ khi nối hai ca trực hoặc hai phiên bản grant.

## 5. Các trường hợp thời gian dễ sai

### 5.1. Giờ mùa hè (DST)

Một vùng có DST có thể có giờ địa phương **không xuất hiện** khi đồng hồ nhảy tới, hoặc **xuất hiện hai lần** khi đồng hồ lùi. Nếu policy chỉ đánh giá một instant đã biết, thư viện time zone có thể chuyển instant đó thành local date/time tương ứng; tuy nhiên, nếu nghiệp vụ **lên lịch trước tại một local time mơ hồ**, phải có quy tắc giải quyết trường hợp thiếu/trùng thời điểm.

Không dùng phép cộng thủ công `UTC + 7h` cho mọi tenant. Không ghi lịch “09:00 giờ địa phương” rồi tự đổi sang UTC bằng offset cố định quanh năm.

### 5.2. Khung giờ qua nửa đêm

Một ca trực 22:00–06:00 trải qua **hai ngày địa phương**. Điều kiện `start <= now < end` chỉ phù hợp với khung **không vượt nửa đêm**. Nếu policy hỗ trợ ca đêm, cần xác định “ngày làm việc của ca” là ngày **bắt đầu** hay ngày hiện tại.

Ví dụ ca bắt đầu thứ Sáu 22:00 và kết thúc thứ Bảy 06:00: nếu chỉ cho phép ca bắt đầu vào thứ Hai–thứ Sáu, phần sau nửa đêm thứ Bảy vẫn có thể được phép theo chính sách đó. Điều này phải được ghi rõ, không suy ra từ một so sánh đơn giản của `weekday`.

### 5.3. Ngày nghỉ và lịch làm việc

Ngày nghỉ có thể khác nhau theo quốc gia, tenant, văn phòng hoặc nhóm người dùng. Với action nhạy cảm, cần chỉ rõ:

- Calendar ID, version và đơn vị sở hữu.
- Múi giờ dùng để xác định **ngày địa phương**.
- Quy tắc ngày nghỉ thay thế, nghỉ đột xuất, bảo trì.
- Xử lý khi calendar service không sẵn sàng hoặc thông tin quá cũ.

Một rule “thứ Hai–thứ Sáu” **không đồng nghĩa** “mọi ngày làm việc” nếu thiếu lịch nghỉ.

### 5.4. Đồng hồ lệch hoặc không đáng tin

Server clock có thể lệch với IdP, database hoặc PDP ở vùng khác. Với các policy nhạy cảm, cần đồng bộ đồng hồ, theo dõi độ lệch theo khả năng hạ tầng và định nghĩa ngưỡng chấp nhận. Không để client chọn `requestTime` hoặc gửi header “giờ hiện tại” làm bằng chứng cấp quyền.

Nếu không xác định được thời gian đáng tin cậy khi policy **bắt buộc phụ thuộc thời gian**, hệ thống phải **không thực thi action**, đồng thời ghi lỗi đánh giá. Chấp nhận sai số đồng hồ là quyết định bảo mật/nghiệp vụ được cấu hình, không phải lý do để mặc định cho phép.

## 6. Ví dụ RBAC + ABAC: export báo cáo trong giờ làm việc

Giả sử hệ thống có tenant `T1` (múi giờ `Asia/Ho_Chi_Minh`) và `T2` (múi giờ `America/New_York`), các role `viewer`, `analyst`, `report_exporter`. Báo cáo gồm `tenantId`, `ownerId`, `status`, `classification`, `version`.

**Các điều kiện chung**:

1. Subject có membership **đang hoạt động** trong tenant hiện hành đã được server xác minh.
2. Role tại tenant đó là `report_exporter`; không sử dụng role ở tenant khác.
3. Resource thực thuộc chính tenant đó, có `status=published` và `classification=internal`.
4. Quyền `report:export` còn hiệu lực trong khoảng grant tuyệt đối.
5. Thời điểm thực thi thuộc **khung 09:00–18:00, thứ Hai–thứ Sáu**, theo time zone của tenant.
6. Ngày địa phương không nằm trong calendar nghỉ đã được duyệt.
7. Phiên MFA gần nhất hợp lệ, không quá 15 phút trước thời điểm quyết định.
8. PEP chỉ cho phép export khi có quyết định `PERMIT` cuối hợp lệ; không có quyền mặc định khi thiếu policy hoặc dữ kiện.

### Ma trận quyết định

| Yêu cầu | Role/scope và resource | Context thời gian | Kết quả |
| --- | --- | --- | --- |
| Export hợp lệ | `report_exporter@T1`, báo cáo internal published tại T1 | Thứ Hai 10:00, không nghỉ, MFA mới | `PERMIT` |
| Đến trước giờ | Quyền/resource đều hợp lệ | Thứ Hai 08:59:59 | `DENY` |
| Đúng đầu khung | Quyền/resource đều hợp lệ | Thứ Hai 09:00:00 | `PERMIT` |
| Đúng hết khung | Quyền/resource đều hợp lệ | Thứ Hai 18:00:00 | `DENY` |
| Cuối tuần | Quyền/resource đều hợp lệ | Chủ nhật 11:00 | `DENY` |
| Ngày nghỉ | Quyền/resource đều hợp lệ | Ngày được calendar đánh dấu nghỉ | `DENY` |
| Grant hết hạn | Role từng hợp lệ | `now == grant.validUntilUtc` | `DENY` |
| MFA quá cũ | Role/resource/thời gian còn đúng | MFA cách 16 phút | `DENY` |
| Khác tenant | User có role tại T1, report thuộc T2 | Giờ hợp lệ của T1 | `DENY` |
| Calendar timeout | Quyền và thời gian còn lại có vẻ hợp lệ | Không biết hôm nay là ngày nghỉ hay không | Không thực thi; lỗi đánh giá |
| Client gửi giờ giả | User chưa trong giờ được phép | Payload tự ghi `localTime=10:00` | Không dùng giá trị đó để cấp quyền |

**Ý nghĩa:** thời gian chỉ là một điều kiện bổ sung. Dù đang đúng giờ, một `viewer` không tự trở thành `report_exporter`, và `report_exporter@T1` không được export báo cáo của `T2`.

## 7. Đặc tả policy time-aware bằng dữ liệu có phiên bản

Một policy quản trị được có thể tách **lịch** khỏi **điều kiện nghiệp vụ**:

```yaml
# Pseudocode minh họa, không phải định dạng chuẩn của một engine cụ thể.
policyId: report-export-business-hours
version: 3
action: report:export
defaultEffect: DENY

requiredSubject:
  membershipActive: true
  role: report_exporter
  scope: verified-active-tenant

requiredResource:
  tenantMatchesActive: true
  status: published
  classification: internal

timeConstraint:
  source: trusted-server-clock
  timeZone: tenant-approved-iana-zone
  weekdays: [Mon, Tue, Wed, Thu, Fri]
  startLocalTime: "09:00"
  endLocalTimeExclusive: "18:00"
  holidayCalendar: tenant-approved-calendar
  grantInterval: "[validFromUtc, validUntilUtc)"
  maxMfaAgeMinutes: 15

onMissingRequiredAttribute: DO_NOT_PERMIT
onEvaluationError: DO_NOT_PERMIT
```

Các trường trên dùng để **diễn giải yêu cầu**, không thay thế việc chuyển đổi chính xác sang ngôn ngữ policy engine. Một số engine hỗ trợ ABAC time conditions trực tiếp; số khác cần PIP chuẩn hóa lịch và thời điểm trước khi PDP đánh giá.

### Ai được sửa cấu hình?

**PAP (Policy Administration Point)** hoặc quy trình quản lý policy tương đương cần kiểm soát:

- Time zone và calendar thuộc phạm vi tenant nào, ai có quyền thay đổi?
- Ai được nới giờ export từ 18:00 lên 22:00?
- Sửa schedule có ảnh hưởng tới mọi role binding đang dùng policy không?
- Bản policy nào đang được PDP nạp và hiệu lực từ thời điểm nào?
- Có kiểm thử vùng DST, ngày nghỉ và điểm biên trước khi publish không?

Một thay đổi schedule có thể tạo nhiều quyết định **`DENY → PERMIT`** cùng lúc. Phải coi đó là thay đổi quyền, có diff, review, audit và kế hoạch rollback.

## 8. PEP, PDP, PIP và luồng thu thập thời gian

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant PEP as API / PEP
    participant PIP as PIP / thuộc tính
    participant PDP as PDP
    participant PAP as Kho policy đã phát hành
    User->>PEP: POST /reports/R8/export
    PEP->>PEP: Xác thực session và tenant
    PEP->>PIP: Lấy membership, report, MFA, calendar
    PIP-->>PEP: Thuộc tính với scope và nguồn tin cậy
    PEP->>PEP: Lấy thời điểm từ clock server tin cậy
    PEP->>PDP: Evaluate subject/action/resource/context
    PAP-->>PDP: Policy version đang có hiệu lực
    PDP-->>PEP: PERMIT / DENY / lỗi đánh giá
    alt PERMIT cuối hợp lệ
        PEP->>PEP: Kiểm tra điều kiện thực thi, phát hành export an toàn
    else Không PERMIT hoặc exception
        PEP->>PEP: Không xuất; ghi audit/metric phù hợp
    end
```

Sơ đồ là kiến trúc minh họa. PDP có thể tự hỏi PIP, còn PAP không cần tham gia mỗi request. Điều cốt lõi là **time source, timezone, calendar và policy version có provenance rõ ràng**.

### Thuộc tính cần được phân loại

| Dữ kiện | Nguồn có thẩm quyền | Nếu thiếu/không kiểm chứng được |
| --- | --- | --- |
| `subject.id` | Session/token đã xác thực tại server | Không tiếp tục, authentication thất bại |
| `membership.role`, `active`, `tenantId` | IAM hoặc membership store | Không cấp quyền; phân biệt `absent` với lỗi tải |
| `resource.status`, `classification`, `tenantId` | Database sở hữu báo cáo | Không cấp quyền trên resource không kiểm chứng được |
| `nowUtc` | Đồng hồ server được quản lý và giám sát | Không đánh giá rule thời gian theo hướng nới quyền |
| `tenantTimeZone` | Cấu hình tenant đã phê duyệt | Không dùng time zone từ header/body tự khai |
| `holidayCalendar` | Nguồn lịch có owner/version hợp lệ | Không coi calendar timeout là “không có ngày nghỉ” |
| `grant.validFromUtc`, `validUntilUtc` | Kho entitlement/grant | Không tự tạo khoảng vô hạn |
| `lastMfaAtUtc` | Phiên/IdP đã xác minh | Không dùng timestamp tự khai hoặc session cũ |
| `policyVersion` | Bản phát hành đã có hiệu lực | Không dùng policy draft để cấp quyền |

## 9. TypeScript: đánh giá một khung giờ theo time zone của tenant

Ví dụ sau tập trung vào **khung không qua nửa đêm**. Sử dụng `Intl.DateTimeFormat` với một **IANA time zone đã được xác minh** để chuyển một instant tuyệt đối thành ngày trong tuần và phút trong ngày địa phương. Không cộng offset thủ công.

```ts
type Weekday = "Mon" | "Tue" | "Wed" | "Thu" | "Fri" | "Sat" | "Sun";

type BusinessSchedule = {
  id: string;
  version: number;
  timeZone: string;          // Lấy từ cấu hình tenant đã phê duyệt.
  weekdays: readonly Weekday[];
  startMinute: number;      // 09:00 = 9 * 60 = 540.
  endMinuteExclusive: number; // 18:00 = 18 * 60 = 1080.
};

function readLocalClock(now: Date, timeZone: string) {
  if (!(now instanceof Date) || !Number.isFinite(now.getTime())) {
    throw new Error("invalid-trusted-clock");
  }
  if (typeof timeZone !== "string" || timeZone.length === 0) {
    throw new Error("missing-time-zone");
  }

  // Unknown IANA time zones throw RangeError: PEP phải xử lý fail-closed.
  const formatter = new Intl.DateTimeFormat("en-US", {
    timeZone,
    weekday: "short",
    hour: "2-digit",
    minute: "2-digit",
    hourCycle: "h23",
  });
  const parts = formatter.formatToParts(now);
  const part = (kind: string): string | undefined =>
    parts.find(p => p.type === kind)?.value;

  const weekday = part("weekday");
  const hour = Number(part("hour"));
  const minute = Number(part("minute"));
  const validDays: Weekday[] = [
    "Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun",
  ];
  if (
    !weekday || !validDays.includes(weekday as Weekday) ||
    !Number.isInteger(hour) || hour < 0 || hour > 23 ||
    !Number.isInteger(minute) || minute < 0 || minute > 59
  ) {
    throw new Error("invalid-local-clock-components");
  }
  return { weekday: weekday as Weekday, minuteOfDay: hour * 60 + minute };
}

function isWithinBusinessHours(
  trustedNow: Date,
  schedule: BusinessSchedule,
): boolean {
  if (
    !Number.isSafeInteger(schedule.version) ||
    schedule.version < 1 ||
    !Number.isInteger(schedule.startMinute) ||
    !Number.isInteger(schedule.endMinuteExclusive) ||
    schedule.startMinute < 0 ||
    schedule.endMinuteExclusive > 1440 ||
    schedule.startMinute >= schedule.endMinuteExclusive ||
    !Array.isArray(schedule.weekdays) ||
    schedule.weekdays.length === 0
  ) throw new Error("invalid-schedule");

  const local = readLocalClock(trustedNow, schedule.timeZone);
  return (
    schedule.weekdays.includes(local.weekday) &&
    local.minuteOfDay >= schedule.startMinute &&
    local.minuteOfDay < schedule.endMinuteExclusive
  );
}

const scheduleT1: BusinessSchedule = {
  id: "export-hours-T1",
  version: 3,
  timeZone: "Asia/Ho_Chi_Minh",
  weekdays: ["Mon", "Tue", "Wed", "Thu", "Fri"],
  startMinute: 9 * 60,
  endMinuteExclusive: 18 * 60,
};
```

**Giới hạn của ví dụ:** hàm xử lý khung cùng ngày, **chưa xử lý ca qua nửa đêm và holiday calendar**. Hai điều kiện này cần logic riêng tương ứng với đặc tả nghiệp vụ. Adapter tải schedule phải validate mọi trường, bao gồm IANA ID, ngày hợp lệ và nguồn dữ liệu; không được gán timezone mặc định tùy ý khi dữ liệu tenant bị thiếu.

Độ chính xác đến **phút** phù hợp với quy tắc 09:00–18:00: mọi instant ở phút 08:59 đều bị chặn, còn mọi instant bắt đầu phút 18:00 đều bị chặn. Nếu policy cần biên đến giây hoặc mili giây, biểu diễn schedule cũng phải tăng độ chính xác tương ứng.

## 10. TypeScript: kết hợp giờ, role, grant, MFA và resource

Đây là **mô hình policy thuần** trên dữ kiện mà server đã thu thập và kiểm tra. Các trường bắt buộc bị lỗi schema phải dẫn đến **lỗi đánh giá**, thay vì tạo ra một giá trị thuận lợi cho `PERMIT`.

```ts
type Membership = {
  tenantId: string;
  role: "viewer" | "analyst" | "report_exporter";
  active: boolean;
  validFromUtc: string;
  validUntilUtc: string;
};

type Report = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "archived";
  classification: "internal" | "restricted";
};

type ExportContext = {
  subjectId: string;
  action: "report:export";
  activeTenantId: string;
  membership: Membership | null;
  report: Report | null;
  trustedNow: Date;
  lastMfaAtUtc: string | null;
  isHoliday: boolean;     // Từ calendar PIP, KHÔNG từ client.
  schedule: BusinessSchedule;
};

type Decision =
  | { effect: "PERMIT"; reason: string }
  | { effect: "DENY"; reason: string };

function parseVerifiedUtc(value: string): number {
  if (
    typeof value !== "string" ||
    !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,3})?Z$/.test(value)
  ) throw new Error("invalid-utc-timestamp");
  const ms = Date.parse(value);
  if (
    !Number.isFinite(ms) ||
    new Date(ms).toISOString().slice(0, 19) !== value.slice(0, 19)
  ) throw new Error("invalid-utc-timestamp");
  return ms;
}

function evaluateExport(input: ExportContext): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const { membership: m, report: r } = input;
  if (!(input.trustedNow instanceof Date) ||
      !Number.isFinite(input.trustedNow.getTime())) {
    throw new Error("untrusted-clock");
  }
  if (typeof input.isHoliday !== "boolean") {
    throw new Error("calendar-data-unavailable");
  }
  if (!m || !r) return deny("membership-or-report-not-found");
  if (
    m.active !== true ||
    (m.role !== "viewer" && m.role !== "analyst" &&
     m.role !== "report_exporter") ||
    (r.status !== "draft" && r.status !== "published" &&
     r.status !== "archived") ||
    (r.classification !== "internal" &&
     r.classification !== "restricted")
  ) return deny("invalid-or-inactive-attributes");

  if (m.tenantId !== input.activeTenantId ||
      r.tenantId !== input.activeTenantId) {
    return deny("tenant-mismatch");
  }
  if (m.role !== "report_exporter" ||
      r.status !== "published" ||
      r.classification !== "internal") {
    return deny("role-or-resource-not-allowed");
  }

  const nowMs = input.trustedNow.getTime();
  const grantStart = parseVerifiedUtc(m.validFromUtc);
  const grantEnd = parseVerifiedUtc(m.validUntilUtc);
  if (grantStart >= grantEnd) throw new Error("invalid-grant-interval");
  if (nowMs < grantStart || nowMs >= grantEnd) {
    return deny("grant-outside-validity-period");
  }
  if (!isWithinBusinessHours(input.trustedNow, input.schedule)) {
    return deny("outside-business-hours");
  }
  if (input.isHoliday) return deny("holiday");

  // Không có MFA đã xác minh => chưa thể cấp quyền export.
  if (input.lastMfaAtUtc === null) return deny("mfa-required");
  const lastMfaMs = parseVerifiedUtc(input.lastMfaAtUtc);
  const ageMs = nowMs - lastMfaMs;
  if (ageMs < 0 || ageMs > 15 * 60 * 1000) {
    return deny("mfa-too-old-or-in-future");
  }
  return { effect: "PERMIT", reason: "export-within-approved-window" };
}
```

Ví dụ dùng **`DENY` cho dữ liệu xác định không thỏa chính sách** và **throw cho lỗi cấu hình/timestamp bắt buộc**, để tầng PEP báo lỗi đánh giá. Một engine có thể trả `INDETERMINATE`; trong cả hai thiết kế, PEP **không được thực thi khi thiếu `PERMIT` cuối hợp lệ**.

Các kiểu TypeScript chưa đủ để bảo vệ runtime. Nếu dữ liệu nhận về có `membership.active="true"`, `grantEnd` không phải UTC hoặc `isHoliday` không lấy được do PIP timeout, adapter phải phân loại lỗi chính xác; code không được tự thay bằng “active” hoặc “không nghỉ”.

## 11. PEP tại server: không dùng đồng hồ hoặc time zone client

API xuất báo cáo cần xác thực trước, lấy tenant từ một lựa chọn **đã được xác minh**, sau đó lấy membership, report, schedule và lịch nghỉ từ nguồn có thẩm quyền. Chỉ những dữ kiện đã chuẩn hóa mới được gửi cho PDP.

```ts
async function requestReportExport(request: Request, reportId: string) {
  const session = await requireAuthenticatedSession(request);
  const tenantId = await resolveVerifiedTenant(session, request);

  let decision: Decision;
  let report: Report | null;
  let evaluatedAt: Date;

  try {
    const data = await loadExportAuthorizationData({
      subjectId: session.userId,
      tenantId,
      reportId,
    });
    // Adapter phải phân biệt: dữ kiện không tồn tại và nguồn tải lỗi.
    // Schedule, holiday và MFA đều được kiểm chứng ở server.
    evaluatedAt = readTrustedServerInstant();
    report = data.report;
    decision = evaluateExport({
      subjectId: session.userId,
      action: "report:export",
      activeTenantId: tenantId,
      membership: data.membership,
      report,
      trustedNow: evaluatedAt,
      lastMfaAtUtc: await readVerifiedMfaInstant(session),
      isHoliday: data.isHolidayAt(evaluatedAt),
      schedule: data.tenantSchedule,
    });
  } catch (error) {
    await reportAuthorizationErrorBestEffort({
      action: "report:export",
      reportId,
      reasonCode: "time-or-attribute-evaluation-failed",
    });
    throw new ServiceUnavailableError();
  }

  await auditAuthorizationDecision({
    subjectId: session.userId,
    tenantId,
    reportId,
    policyVersion: "report-export-business-hours-v3",
    decision: decision.effect,
    reasonCode: decision.reason,
    evaluatedAt,
  });
  if (decision.effect !== "PERMIT" || !report) {
    throw new ForbiddenError();
  }

  // Trước khi phát hành file hoặc signed URL, cần kiểm tra lại mọi
  // điều kiện có thể đã đổi theo yêu cầu nghiệp vụ.
  return createAuthorizedExportWithFinalCheck({
    reportId: report.id,
    tenantId,
    actorId: session.userId,
    evaluatedAt,
  });
}
```

**Đây là pseudocode với các adapter giả định**, không phải API của một framework. `loadExportAuthorizationData` phải xác thực report ID/tenant và `data.isHolidayAt` phải dùng lịch đúng ngày địa phương của tenant. Nếu calendar service lỗi, không được trả `false` như thể chắc chắn không phải ngày nghỉ.

Các kiểm tra trước khi giao file phải phù hợp với thời điểm thực thi thực tế. Nếu quá trình xuất lâu, đừng chỉ dựa vào `evaluatedAt` cũ. Phải thiết kế rõ **có cho phép tiếp tục action đã bắt đầu đúng giờ hay phải kiểm tra lại tại thời điểm tạo/phát hành kết quả**.

## 12. Thời gian giữa quyết định và thực thi: TOCTOU

**TOCTOU (time-of-check to time-of-use)** xảy ra khi hệ thống xác định quyền tại một thời điểm nhưng resource, role hoặc điều kiện thời gian đã đổi trước khi action được thực hiện.

Giả sử request được PDP cho phép lúc **17:59:58** nhưng tác vụ xuất bắt đầu lúc **18:00:03**. Có ít nhất hai cách định nghĩa nghiệp vụ:

1. **Authorize-at-request:** action được chấp nhận nếu điều kiện đúng tại lúc tiếp nhận; phần còn lại được phép hoàn tất theo một capability/job đã cấp với thời hạn và phạm vi giới hạn.
2. **Authorize-at-use:** quyền phải còn đúng tại thời điểm thực sự đọc/xuất hoặc phát hành kết quả; nếu quá 18:00 phải dừng hoặc từ chối.

Không có một câu trả lời đúng cho mọi sản phẩm. **Yêu cầu phải quyết định trước**, đặc biệt khi action có thể xuất dữ liệu hoặc tạo tác động khó thu hồi. Ví dụ và bài tập trong bài ưu tiên **authorize-at-use** cho export dữ liệu nhạy cảm.

### Ràng buộc tại lúc ghi hoặc lúc xuất

Với một action cập nhật thuộc tính có hiệu lực thời gian, có thể dùng điều kiện cập nhật tại database để hạn chế race:

```sql
-- Ví dụ theo kiểu PostgreSQL; :verified_tenant_id do server xác minh.
-- DB clock phải đồng bộ/đáp ứng mô hình thời gian được chấp thuận.
UPDATE temporary_grants
SET last_used_at = CURRENT_TIMESTAMP
WHERE id = :grant_id
  AND tenant_id = :verified_tenant_id
  AND valid_from_utc <= CURRENT_TIMESTAMP
  AND CURRENT_TIMESTAMP < valid_until_utc
  AND active = TRUE
RETURNING id, tenant_id;
```

Câu SQL chỉ minh họa **ràng buộc khoảng grant lúc ghi**; nó **chưa kiểm tra role, MFA, resource hay local business hours**. Những điều kiện đó cần được thực thi ở nơi phù hợp và bảo đảm nhất quán với thời điểm commit. Nếu dùng nhiều clock (PDP, API, database), phải có chiến lược đồng bộ và sai số được phê duyệt.

Đối với export, signed URL, email đính kèm hoặc dữ liệu đã phát tán, không thể “rollback” nội dung mà người nhận đã tải. Vì vậy, **kiểm tra cuối trước khi công bố dữ liệu** quan trọng không kém kiểm tra lúc tạo request.

## 13. Job nền, ca trực và quyền tạm thời

Thời gian của job bất đồng bộ có thể khác rất xa thời gian người dùng bấm nút:

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant API as API / PEP
    participant Queue as Queue
    participant Worker as Worker / PEP
    participant PDP as PDP / PIP
    participant Store as Resource
    User->>API: Yêu cầu export lúc 17:58
    API->>PDP: Kiểm tra quyền tạo job
    PDP-->>API: PERMIT
    API->>Queue: Lưu job, actor, tenant, resource, action
    Queue->>Worker: Chạy job lúc 18:05
    Worker->>PDP: Tái kiểm tra context thời gian và grant
    alt Authorize-at-use và không còn PERMIT
        Worker->>Worker: Không công bố dữ liệu; log lý do
    else PERMIT còn hiệu lực
        Worker->>Store: Đọc/xuất đúng phạm vi
    end
```

**Chỉ mang theo `authorized=true` trong job payload là không đủ** nếu quyền phải được xác minh ở lúc chạy. Client và job producer có thể lỗi, còn grant có thể đã bị thu hồi. Có thể sử dụng *delegated capability* đã ký, có scope, expiry và cơ chế thu hồi phù hợp nếu nghiệp vụ cố ý cho phép hoàn tất sau giờ; khi đó phải mô tả đúng giới hạn, chứ không gọi một boolean tùy ý là bằng chứng.

### Ca trực qua nửa đêm

Với nhân viên trực hỗ trợ 22:00–06:00, cần định nghĩa rõ ca nào được phép bắt đầu vào ngày nào, ai duyệt ngoại lệ và lịch nghỉ áp dụng cho ngày bắt đầu hay từng ngày địa phương. Ví dụ cho phép ca bắt đầu thứ Sáu và kết thúc sáng thứ Bảy **không thể** viết thành `weekday in Mon..Fri && hour >= 22 || hour < 6` mà không có ngoặc/scope chính xác: biểu thức đó có thể cho phép 00:00–06:00 cả ngày không được dự kiến.

Khi cần loại quy tắc này, hãy mô hình hóa **ca trực như một đối tượng có `startInstant`/`endInstant` đã được duyệt**, rồi kiểm tra quan hệ của subject với ca trực đó, thay vì ghép các điều kiện giờ và ngày mơ hồ.

## 14. Cache, đồng hồ và lỗi phụ thuộc thời gian

Cache có thể cải thiện độ trễ nhưng **điều kiện thời gian tự hết hiệu lực ngay cả khi không có sự kiện thay đổi quyền**. Một `PERMIT` lúc 17:59 không còn đáng tin lúc 18:01 chỉ vì cache vẫn còn hạn kỹ thuật.

| Loại dữ liệu được cache | Rủi ro | Biện pháp thiết kế |
| --- | --- | --- |
| Role/membership | Quyền đã thu hồi vẫn có hiệu lực | TTL và invalidation theo scope tenant/subject |
| Grant có hạn | Cache tồn tại sau `validUntilUtc` | Thời hạn cache không vượt hạn grant |
| Decision `PERMIT` | Quyết định cũ dùng ngoài khung giờ | TTL không vượt ranh giới thời gian tiếp theo; tính lại với context mới |
| Lịch nghỉ | Ngày nghỉ đột xuất chưa được cập nhật | Calendar version, freshness và cơ chế làm mới |
| Time zone của tenant | Tenant đổi cấu hình hoặc version TZDB cập nhật | Version cấu hình, invalidation, kiểm thử khi thay đổi |
| MFA/session age | MFA đủ mới ở request trước nhưng đã quá hạn | Ràng buộc cache theo session, thời điểm MFA và max age |
| Policy version | PDP dùng bản schedule cũ | Pin version và triển khai atomic, theo dõi rollout |

Với time-sensitive decision, TTL tối đa nên bị giới hạn bởi **mốc hết hạn sớm nhất** giữa grant, cửa sổ giờ, MFA và những điều kiện biến đổi khác. Ví dụ chỉ còn 8 giây trước 18:00 thì không hợp lý cache `PERMIT` trong 5 phút.

### Khi dependency lỗi

| Sự cố | Ý nghĩa | Hành vi |
| --- | --- | --- |
| Role không đủ hoặc grant đã hết hạn được xác minh | Điều kiện không thỏa | `DENY` |
| Calendar provider timeout | Chưa biết có phải ngày nghỉ không | Không thực thi; lỗi đánh giá hoặc `INDETERMINATE` |
| Cấu hình time zone không hợp lệ | Không thể quy đổi thời gian đáng tin cậy | Không thực thi; cảnh báo cấu hình |
| Server clock lỗi hoặc vượt ngưỡng sai lệch | Không biết thời điểm đủ tin cậy | Không thực thi action phụ thuộc thời gian |
| JWT hợp lệ nhưng MFA timestamp sai kiểu | Không thể đánh giá thời hạn MFA | Không cấp quyền; lỗi dữ liệu |
| PDP không tải được policy version | Không có bộ quy tắc hợp lệ | Không thực thi; không dùng draft |
| `NOT_APPLICABLE` ở một rule | Rule đó không áp dụng | Xem các rule khác; cuối cùng không có `PERMIT` thì chặn |

**Fail-closed không đồng nghĩa luôn trả HTTP `403`.** Với quyền xác định không đủ có thể trả `403` hoặc `404` theo API. Khi không đánh giá được vì lỗi hệ thống, có thể trả `500`/`503`; trong mọi trường hợp **không thực thi action khi thiếu `PERMIT` cuối hợp lệ**.

## 15. Kiểm toán các quyết định phụ thuộc thời gian

Khi điều tra vì sao một request bị chặn hoặc được phép, chỉ ghi “outside-hours” là chưa đủ nếu không biết **policy, time zone và thời điểm được dùng**.

Một audit event nội bộ có thể bao gồm:

```json
{
  "event": "authorization.decision",
  "subjectId": "u17",
  "action": "report:export",
  "resourceId": "R8",
  "tenantId": "T1",
  "decision": "DENY",
  "reasonCode": "outside-business-hours",
  "evaluatedAtUtc": "2026-11-28T11:00:00Z",
  "timeZone": "Asia/Ho_Chi_Minh",
  "scheduleId": "export-hours-T1",
  "scheduleVersion": 3,
  "policyId": "report-export-business-hours",
  "policyVersion": 3
}
```

Trong ví dụ, 11:00 UTC tương ứng 18:00 ở `Asia/Ho_Chi_Minh` nên nằm **ngoài** khoảng `[09:00,18:00)`; ngày trên cũng có thể là ngày không thuộc lịch làm việc. Audit cần ghi lý do **đúng thứ tự kiểm tra và quy ước ứng dụng**, không tự suy ra nguyên nhân chỉ từ kết quả.

Không ghi raw token, bí mật MFA, nội dung báo cáo hoặc toàn bộ dữ kiện cá nhân vào audit. Với policy thời gian, có thể lưu thời điểm quyết định, thời điểm thực thi, version calendar và request correlation ID để xác minh sự khác nhau do TOCTOU. Bảo vệ log theo vai trò và tenant.

## 16. Ma trận kiểm thử thời gian truy cập

Kiểm thử phải kiểm tra **biên thời gian, nguồn dữ liệu, scope và side effect**, không chỉ một request giữa giờ. Cần dùng clock giả có kiểm soát (*fake clock*) trong unit test thay vì phụ thuộc giờ thật của máy chạy test.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Thứ Hai 08:59:59 theo múi giờ tenant | `DENY` vì ngoài giờ |
| T02 | Thứ Hai 09:00:00 | Giờ hợp lệ; còn phải thỏa role/resource/MFA |
| T03 | Thứ Hai 17:59:59 | Giờ hợp lệ |
| T04 | Thứ Hai 18:00:00 | `DENY` tại biên kết thúc |
| T05 | Thứ Bảy 10:00 | `DENY` theo lịch ngày làm việc |
| T06 | Ngày nghỉ tenant, giữa giờ | `DENY` |
| T07 | Calendar PIP timeout | Không thực thi; lỗi đánh giá |
| T08 | Time zone cấu hình không hợp lệ | Không thực thi; lỗi cấu hình |
| T09 | Client gửi `requestTime` giả hợp lệ | Không thay đổi trusted time của server |
| T10 | UTC instant như nhau, tenant ở hai múi giờ khác nhau | Kết quả theo đúng local schedule của mỗi tenant |
| T11 | Ngày chuyển DST: giờ địa phương không tồn tại | Không sinh instant sai từ local time mơ hồ |
| T12 | Ngày kết thúc DST: giờ địa phương lặp | Chính sách xử lý theo từng instant đúng quy tắc |
| T13 | Grant `now == validFromUtc` | Được xét tiếp vì bắt đầu bao gồm |
| T14 | Grant `now == validUntilUtc` | `DENY` vì kết thúc loại trừ |
| T15 | MFA vừa đúng ngưỡng 15 phút | Được xét tiếp nếu policy dùng giới hạn `<= 15 phút` |
| T16 | MFA cũ hơn 15 phút | `DENY` |
| T17 | MFA timestamp ở tương lai hoặc sai kiểu | Không tạo `PERMIT`; lỗi/deny đúng nguyên nhân |
| T18 | `viewer@T1` request export trong giờ | `DENY`: không có role |
| T19 | `report_exporter@T1` request báo cáo T2 | `DENY`: chéo tenant |
| T20 | Báo cáo `restricted`, đúng role và giờ | `DENY` theo chính sách export internal |
| T21 | Request được accept lúc 17:59, job chạy 18:05 | Tái kiểm tra theo **authorize-at-use**, không export |
| T22 | Cache `PERMIT` vượt qua 18:00 | Không được dùng decision hết hiệu lực |
| T23 | Policy đổi khung giờ 18:00 → 22:00 | Kiểm thử diff quyền `DENY → PERMIT`, review và version |
| T24 | PDP/PIP lỗi hoặc thiếu required attribute | Không thực thi, audit lỗi |

### Bất biến cần kiểm chứng

```text
Không có PERMIT cuối cùng hợp lệ
  => Không thực hiện action được bảo vệ.

Role đúng nhưng sai tenant/resource
  => Không được PERMIT chỉ vì thời điểm hợp lệ.

Giờ địa phương chưa vào khung hoặc đã tới thời điểm endExclusive
  => Không được thực thi action phụ thuộc khung giờ.

Grant đã hết hạn, MFA quá cũ hoặc lịch bắt buộc không tải được
  => Không được tạo PERMIT bằng fallback.

Sau khi quyền đã hết hiệu lực theo policy
  => Cache và job không được tự kéo dài quyền ngoài quy định.
```

Nên có integration test qua API, export/file gateway và job worker, kiểm tra **không có báo cáo/tệp nào được trả hoặc phát hành** khi quyết định bị từ chối. Với action ghi, đọc lại database để xác nhận không có thay đổi. Với thao tác bất đồng bộ, kiểm thử cả mốc enqueue và mốc execute.

## 17. Bài tập vận dụng: quyền truy cập hồ sơ trong ca trực

Một hệ thống hỗ trợ doanh nghiệp có tenant `A` và `B`. Người dùng có role `support_agent`, `support_lead`, `auditor`. Hồ sơ chứa `id`, `tenantId`, `assignedTo`, `classification`, `status`, `version`. Nghiệp vụ:

1. `support_agent` được xem hồ sơ `internal` được phân công cho mình trong **ca trực đã được duyệt**.
2. `support_lead` được xem hồ sơ `restricted` của tenant mình nếu phiên MFA còn hiệu lực trong vòng 10 phút.
3. Ca trực thông thường 09:00–18:00 thứ Hai–thứ Sáu theo múi giờ tenant; ca đêm 22:00–06:00 theo lịch đã duyệt riêng.
4. Quyền hỗ trợ khẩn cấp hết hạn theo instant UTC và cần audit sau sử dụng.
5. API danh sách, tải attachment và job export phải cùng tuân thủ điều kiện tenant/object/thời gian.

**Yêu cầu thực hành:**

1. Viết policy theo subject/action/resource/context. Phân biệt role của tenant và resource thật.
2. Chọn cách lưu ca trực như một grant có `startInstant`/`endInstant`, tránh lỗi ngày bắt đầu khi qua nửa đêm.
3. Xác định nguồn clock, time zone, MFA, lịch nghỉ, membership và dữ liệu phân công đáng tin cậy.
4. Viết quy ước biên `[start,end)` cho ca, grant tạm thời và tuổi MFA.
5. Mô tả khi PIP calendar/MFA timeout thì PDP/PEP xử lý thế nào.
6. Thiết kế cách xử lý khi job bắt đầu sau khi quyền của user đã hết hạn.
7. Lập ít nhất mười test, gồm DST, ca đêm, khác tenant, role sai, owner/assignee sai, MFA cũ, hết hạn grant và cache `PERMIT` cũ.
8. Nêu thông tin audit cần giữ để giải thích quyết định và phục vụ review thay đổi lịch.

**Gợi ý tự đối chiếu:** ca 22:00–06:00 cần xem **ca bắt đầu vào ngày nào**, không chỉ ngày hiện tại. Role `support_lead@A` không cấp quyền tại B. Hồ sơ `restricted` đòi đúng điều kiện MFA; giờ hợp lệ không thay thế kiểm tra object. Nếu công việc được xếp hàng trong giờ nhưng chạy ngoài giờ, cách xử lý phải theo mô hình hiệu lực đã định nghĩa, không tự cấp quyền thông qua cờ `authorized=true` trong payload.

## 18. Checklist thiết kế chính sách theo thời gian

- [ ] Mô tả rõ action nào chịu giới hạn thời gian và vì sao.
- [ ] Phân biệt thời hạn session/token, MFA, entitlement và khung giờ truy cập.
- [ ] Clock dùng để đánh giá đến từ server/hạ tầng được tin cậy, có giám sát sai lệch.
- [ ] Cấu hình time zone là IANA ID có nguồn xác minh; không tin header/body tự khai.
- [ ] Ngày trong tuần, khung giờ, biên bao gồm/loại trừ được viết rõ ràng.
- [ ] Có quy tắc ca qua nửa đêm, DST và lịch ngày nghỉ nếu nghiệp vụ cần.
- [ ] Grant có mốc bắt đầu/kết thúc UTC, không tự tạo hiệu lực vô thời hạn.
- [ ] MFA và session age được kiểm tra theo thời điểm đã xác minh, không dùng cờ giả.
- [ ] RBAC, tenant, owner/ACL, resource status được kiểm tra cùng với điều kiện thời gian.
- [ ] Có cơ chế xử lý `DENY`, thiếu thuộc tính, `INDETERMINATE` và exception theo hướng không cấp quyền.
- [ ] Quyết định chỉ thực thi tại PEP ở server, không ở frontend hoặc timestamp client.
- [ ] Đã xác định rõ **authorize-at-request** hay **authorize-at-use**, kể cả job và export.
- [ ] Cache `PERMIT` không được tồn tại vượt mốc hết hạn thời gian hoặc grant.
- [ ] Thay đổi lịch/zone/calendar được review, version hóa, kiểm thử và audit.
- [ ] Test có điểm biên, cuối tuần, ngày nghỉ, chéo tenant, lỗi dữ kiện, DST, TOCTOU và job chạy muộn.

## 19. Ghi nhớ

**Thời gian truy cập là một điều kiện ABAC thuộc context**, bổ sung cho role, quyền đối tượng và phạm vi tenant; nó **không thay thế** những kiểm tra đó. Muốn thiết kế đúng, cần phân biệt instant UTC với giờ địa phương, dùng IANA time zone, xác định chính xác biên `[start,end)`, ngày nghỉ, ca trực và tuổi MFA. PEP/PDP/PIP phải dựa vào clock và thuộc tính có nguồn tin cậy, xử lý lỗi theo hướng **không có `PERMIT` hợp lệ thì không thực thi**, kiểm soát TOCTOU, cache và job bất đồng bộ. Chính sách thời gian tốt là chính sách **có thể giải thích, kiểm toán, quản lý phiên bản và kiểm thử ở cả các thời điểm biên**.
