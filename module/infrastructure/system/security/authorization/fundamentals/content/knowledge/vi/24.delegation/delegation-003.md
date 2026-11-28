# Delegation duration: giới hạn thời gian hiệu lực của quyền được ủy quyền

Lan là người quản lý tài liệu tài chính của tenant `T1`. Trong thời gian nghỉ phép, Lan muốn giao cho Bình quyền `invoice:approve` đối với một số hóa đơn trong dự án `P7` **từ 09:00 ngày 01/12 đến trước 18:00 ngày 03/12**. Nếu hệ thống chỉ lưu `delegateTo=binh` mà không có thời điểm hết hạn, Bình có thể tiếp tục duyệt hóa đơn sau khi Lan đã trở lại. Nếu hệ thống lưu hạn dùng nhưng chỉ kiểm tra một lần khi đăng nhập, tác vụ bắt đầu trước 18:00 có thể tiếp tục thực hiện sau khi quyền đã hết hiệu lực.

**Delegation duration** là tập quy tắc xác định **khi nào một quyền được ủy quyền bắt đầu có hiệu lực, có hiệu lực tới lúc nào, được gia hạn trong giới hạn nào và phải bị chặn ra sao khi hết hạn hoặc bị thu hồi**. Thời hạn là một thuộc tính của **grant ủy quyền**, không chỉ là ngày hết hạn của session, access token, ticket hỗ trợ hoặc một dòng chữ trong giao diện.

Bài thuộc chương **Delegation** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Ta sử dụng mô hình **subject – action – resource – context**, phân biệt authentication và authorization; kết hợp RBAC, ABAC, quyền theo đối tượng và tenant, thực thi ở server, quản trị policy, kiểm toán và kiểm thử những đường vượt quyền.

> **Nguyên tắc:** Một delegation chỉ cấp quyền khi **đúng chủ thể nhận ủy quyền, đúng action, đúng tenant/tài nguyên, nằm trong khoảng thời gian có hiệu lực và không vi phạm các điều kiện khác**. Quyền không được tự kéo dài vì session còn sống, token chưa hết hạn, cache còn `PERMIT` hoặc một job đã được đưa vào hàng đợi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **thời hạn delegation**, **thời hạn role assignment**, **session/token lifetime**, **MFA freshness** và **thời hạn phê duyệt/ticket**.
2. Thiết kế khoảng hiệu lực bằng `notBefore` và `expiresAt` với ngữ nghĩa **bao gồm đầu, không bao gồm cuối**: `notBefore <= now < expiresAt`.
3. Giới hạn duration theo **quyền gốc của delegator**, chính sách tenant, action/resource và chuỗi ủy quyền tiếp.
4. Xử lý gia hạn, thu hẹp, thu hồi, thay đổi quyền nguồn, cache, đồng hồ, job bất đồng bộ và **TOCTOU**.
5. Mô hình hóa dữ liệu và triển khai quyết định authorization bằng SQL, TypeScript và PEP server-side.
6. Xây dựng audit và ma trận kiểm thử tại ranh giới thời gian, thay đổi trạng thái và truy cập xuyên tenant.

## 2. Delegation là gì và duration nằm ở đâu?

**Delegation** là việc một chủ thể (**delegator**) có thẩm quyền trao cho chủ thể khác (**delegatee**) khả năng thực hiện một hoặc nhiều hành động theo phạm vi và điều kiện được cho phép. Hệ thống phải kiểm tra **delegator được quyền ủy quyền cái gì**, chứ không chỉ biết delegator vốn có quyền nghiệp vụ ấy.

Ví dụ:

```text
Lan (delegator) --ủy quyền--> Bình (delegatee)

Action:      invoice:approve
Tenant:      T1
Resource:    project/P7 (các invoice hợp lệ thuộc P7)
Effective:   2026-12-01T02:00:00Z
Expires:     2026-12-03T11:00:00Z
Permission:  chỉ hoạt động trong [notBefore, expiresAt)
```

Các mốc UTC tương ứng 09:00 và 18:00 theo giờ Việt Nam (UTC+07:00) vào các ngày ví dụ. Không được so sánh chuỗi thời gian cục bộ khi thiếu múi giờ rồi suy ra cùng một thời điểm.

### 2.1. Những thực thể và quan hệ cần phân biệt

| Khái niệm | Ý nghĩa | Câu hỏi authorization |
| --- | --- | --- |
| **Delegator** | Người/tài khoản trao quyền | Có quyền gốc và quyền `delegate` hợp lệ không? |
| **Delegatee** | Người/tài khoản nhận quyền | Được xác thực, active, thuộc phạm vi được phép không? |
| **Delegated action** | Hành động cụ thể | Có được `invoice:approve` chứ không phải `invoice:*` không? |
| **Resource/tenant scope** | Tài nguyên quyền áp dụng | Chỉ invoice dự án `P7` ở `T1` hay toàn tenant? |
| **Not before** | Thời điểm bắt đầu | Request đã tới thời điểm hiệu lực chưa? |
| **Expires at** | Thời điểm kết thúc **không bao gồm** | Quyền đã hết hiệu lực chưa? |
| **Grant state/version** | Active, revoked, version... | Grant có bị thu hồi/sửa sau khi phát hành không? |
| **Policy/context** | MFA, trạng thái invoice, nguồn quyền, SoD | Các điều kiện khác còn thỏa không? |

### 2.2. Delegation không tự là role toàn tenant

Bình có thể giữ role `viewer` ở `T1`, đồng thời có một delegation `invoice:approve` trên project `P7` trong ba ngày. Điều này **không có nghĩa** Bình trở thành `finance_approver` của mọi project hoặc được cấp `role:assign`.

Ngược lại, một user có role `finance_approver` trực tiếp vẫn phải kiểm tra tenant, đối tượng, trạng thái và Separation of Duties (SoD). Delegation không thay thế các ràng buộc đó.

## 3. Khoảng thời gian hiệu lực: một quy ước rõ ràng

Với một grant `g`, hãy chuẩn hóa:

```text
g.notBefore   = mốc bắt đầu hiệu lực
g.expiresAt   = mốc kết thúc hiệu lực, không bao gồm thời điểm này

timeValid(g, now) =
    g.notBefore <= now AND now < g.expiresAt
```

**Khoảng nửa mở** `[notBefore, expiresAt)` giúp tránh tình huống hai grant liền kề cùng có hiệu lực tại mốc chuyển giao, và cho phép định nghĩa chính xác bài kiểm thử tại thời điểm hết hạn.

| Thời điểm request | Grant bắt đầu 09:00, hết hạn 18:00 | Kết quả riêng về thời gian |
| --- | --- | --- |
| 08:59:59.999 | Chưa bắt đầu | **DENY** |
| 09:00:00.000 | Đúng lúc bắt đầu | Đạt điều kiện thời gian |
| 12:00:00.000 | Trong khoảng | Đạt điều kiện thời gian |
| 17:59:59.999 | Ngay trước khi kết thúc | Đạt điều kiện thời gian |
| 18:00:00.000 | Đúng thời điểm hết hạn | **DENY** |
| 18:00:00.001 | Sau khi hết hạn | **DENY** |

Đạt điều kiện **thời gian** chỉ là **một điều kiện cần**. Nếu Bình đã bị gỡ khỏi tenant hoặc invoice không còn ở trạng thái có thể duyệt, request vẫn phải bị chặn ngay cả lúc 12:00.

### 3.1. Lưu timestamp chuẩn thay vì ngày giờ mơ hồ

Nên lưu timestamp UTC có độ chính xác và semantics nhất quán, ví dụ:

```json
{
  "notBefore": "2026-12-01T02:00:00Z",
  "expiresAt": "2026-12-03T11:00:00Z",
  "requestedTimeZone": "Asia/Ho_Chi_Minh"
}
```

API có thể nhận thời gian với offset, sau đó parse/validate và chuyển sang một instant chuẩn. Múi giờ người dùng phục vụ nhập và hiển thị, còn so sánh quyền phải dựa trên **mốc thời gian có offset hoặc UTC**. Với vùng có DST, một giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần; phải xử lý nhập liệu mơ hồ có chủ đích.

Không tin `now` từ client như bằng chứng quyền. PDP/PEP lấy thời gian từ đồng hồ **server tin cậy**, có chính sách xử lý tình trạng đồng hồ lỗi hoặc lệch.

### 3.2. Validation trước khi tạo grant

Một yêu cầu cấp thời hạn phải được kiểm tra:

- `notBefore` và `expiresAt` là timestamp hợp lệ, có offset/ngữ nghĩa UTC rõ, không phải `NaN` hoặc chuỗi không parse được.
- `notBefore < expiresAt`; khoảng rỗng hoặc đảo ngược phải bị từ chối.
- `expiresAt - notBefore` không vượt **max duration** do policy của action/tenant quy định.
- Thời điểm bắt đầu/kết thúc không vượt phạm vi quyền mà delegator thực sự được ủy quyền tiếp.
- Resource/tenant/action trong grant đã được xác minh, không chỉ lấy từ request body.
- Grant mới không tạo quyền vượt số lượng, cấp độ, mức rủi ro, SoD hoặc chuỗi delegations cho phép.

Tùy chính sách, có thể cấm grant bắt đầu quá xa trong tương lai, cấm grant bắt đầu trong quá khứ hoặc hạn chế việc tạo grant ngắn quá mức; đây là **quy tắc vận hành phải được định nghĩa**, không phải tính chất bắt buộc của mọi hệ thống.

### 3.3. Duration và TTL của token không giống nhau

| Loại thời gian | Áp dụng cho | Không được suy ra |
| --- | --- | --- |
| **Delegation duration** | Một quyền ủy quyền có scope | Session còn sống thì delegation còn sống |
| **Session lifetime** | Phiên authentication | Session hợp lệ nghĩa là có `invoice:approve` |
| **Access token `exp`** | Token không được chấp nhận sau mốc hết hạn | Token chưa hết hạn nghĩa là grant chưa bị revoke |
| **MFA freshness** | Độ mới của bằng chứng xác thực tăng cường | Vừa làm MFA nghĩa là được cấp thêm permission |
| **Approval/ticket expiry** | Căn cứ/điều kiện quy trình | Ticket còn mở nghĩa là grant còn active |
| **Cached PERMIT TTL** | Thời gian được tái sử dụng một quyết định | Cache có thể sống lâu hơn delegation expiry |

Ví dụ token Bình hết hạn lúc 20:00 nhưng delegation hết hạn 18:00. Từ 18:00, API phải từ chối `invoice:approve` qua delegation. Không chờ token hết hạn hoặc user đăng nhập lại.

## 4. Duration phải bị giới hạn bởi quyền nguồn

Giả sử Lan chỉ được duyệt invoice ở `T1` tới 15:00 vì role assignment của Lan là tạm thời. Lan **không thể tạo delegation cho Bình tới 18:00** để kéo dài quyền vượt hạn của mình, trừ khi chính sách chủ động cho phép một loại grant độc lập được phê duyệt riêng.

Thiết kế mặc định an toàn là **ủy quyền giảm phạm vi (attenuation)**:

```text
DelegatedActions   ⊆ DelegatorDelegableActions
DelegatedResources ⊆ DelegatorDelegableResources
DelegatedTenants   ⊆ DelegatorAllowedTenants
DelegatedTime      ⊆ DelegatorAuthorityTime
DelegatedDepth      <= PolicyMaxDepth

Ngoài ra: delegatee phải hợp lệ; constraint/SoD/ABAC vẫn áp dụng.
```

### 4.1. Giao của các khoảng thời gian

Nếu quyền nguồn của Lan có thời hạn `[09:00, 15:00)` và Lan yêu cầu delegation `[10:00, 18:00)`, giao hai khoảng chỉ là:

```text
Parent authority:   [09:00 ---------------- 15:00)
Requested child:           [10:00 ---------------------- 18:00)
Intersection:              [10:00 ------- 15:00)
```

Hai chiến lược hợp lệ tùy thiết kế:

1. **Reject** yêu cầu vượt phạm vi, trả lỗi rõ `DURATION_EXCEEDS_PARENT`. Đây là lựa chọn dễ audit, không tạo hiểu nhầm.
2. **Clamp** grant xuống khoảng giao nếu API contract công khai rõ và người dùng được thông báo thời hạn **thực cấp**. Không được âm thầm trả thành công tới 18:00 trong khi grant chỉ hoạt động tới 15:00.

Nếu khoảng giao rỗng, **không được phát hành grant active**.

### 4.2. Nếu quyền nguồn bị thu hồi trước hạn thì sao?

Giả sử Lan được cấp quyền tới 15:00 nhưng quản trị viên gỡ quyền lúc 11:00. Hai ngữ nghĩa khác nhau có thể tồn tại:

- **Dependent delegation:** grant của Bình phụ thuộc liên tục vào quyền nguồn của Lan; khi Lan mất quyền, Bình cũng mất quyền theo thời gian thu hồi đã cam kết.
- **Independently approved grant:** grant của Bình đã được chuyển thành một ủy quyền riêng bởi authority có thẩm quyền, không còn phụ thuộc Lan. Điều này phải là một **policy và quy trình phê duyệt khác**, không phải hành vi ngầm định.

**Chọn và tài liệu hóa một ngữ nghĩa rõ ràng.** Ví dụ trong bài này dùng **dependent delegation**: khi quyền nguồn, parent grant hoặc membership cần thiết bị thu hồi, quyền con không còn là căn cứ permit. Điều đó ngăn user “chuyển quyền đi” để giữ quyền sau khi bản thân bị revoke.

### 4.3. Ủy quyền tiếp nhiều tầng

Ví dụ Lan ủy quyền cho Bình, Bình được phép ủy quyền tiếp cho An. Thời hạn không thể được kéo dài qua từng bước:

```text
Lan -> Bình: [09:00, 17:00), action read+comment, project P7
Bình -> An:  [10:00, 15:00), action read, project P7

Hợp lệ nếu Bình có quyền delegate tiếp và chính sách cho depth này.

Bình -> An:  [10:00, 20:00) => DENY / phải thu hẹp về trước 17:00.
Bình -> An:  action delete => DENY nếu parent không cho delete.
Bình -> An:  project P8    => DENY nếu parent chỉ bao P7.
```

Khi kiểm tra quyền của An, server phải kiểm tra **toàn bộ chuỗi grant đang có hiệu lực**, parent/ancestor, depth và policy hiện hành; chỉ nhìn grant cuối có `expiresAt` hợp lệ là chưa đủ. Không cho chuỗi chứa vòng lặp, tự ủy quyền bất hợp lệ hoặc grant tới principal không được xác minh.

## 5. Khi nào và ở đâu kiểm tra thời hạn?

**PEP** (Policy Enforcement Point) chặn thao tác tại server. **PDP** (Policy Decision Point) đánh giá grant và policy. **PIP** (Policy Information Point) cung cấp membership, role, resource, chuỗi grant và trạng thái thu hồi. **PAP** (Policy Administration Point) phát hành policy về phạm vi, max duration, delegation depth và nghĩa vụ audit.

```mermaid
flowchart TD
    A[Request invoice approve] --> B[Authentication: principal và session]
    B --> C[PEP xác định action, tenant, invoice]
    C --> D[PIP tải grant, parent, membership, resource]
    E[PAP: policy version và max duration] --> F[PDP đánh giá]
    D --> F
    F --> G{Grant đúng scope, active và còn hạn?}
    G -->|Không, thiếu data, lỗi| X[Không thực thi, audit]
    G -->|Có| H{ABAC, SoD, trạng thái invoice đạt?}
    H -->|Không| X
    H -->|Có| I[Thực thi có điều kiện tại commit]
    I --> J[Audit kết quả]
```

### 5.1. Đánh giá ở ba thời điểm khác nhau

| Thời điểm | Ví dụ | Kiểm soát |
| --- | --- | --- |
| **Tạo delegation** | Lan xin ủy quyền Bình tới 18:00 | Kiểm tra Lan có quyền delegate, scope, max duration, quyền nguồn |
| **Sử dụng delegation** | Bình gọi `invoice:approve` lúc 14:00 | Kiểm tra grant active, còn hạn, đúng tenant/invoice/action, parent, MFA |
| **Thực thi/commit** | Request tới DB lúc 18:00:01 | Bảo vệ bất biến tại commit; không dựa mù quáng trên permit trước 18:00 |

Một request nhận `PERMIT` lúc 17:59:59.900 nhưng tới 18:00:00.200 mới ghi dữ liệu là tình huống **time-of-check to time-of-use (TOCTOU)**. Đối với thao tác rủi ro cao, policy phải quy định **điểm thời gian quyết định có hiệu lực** và cơ chế thực thi tương ứng. Mẫu an toàn ở bài này yêu cầu grant vẫn hợp lệ ở **điểm commit được kiểm soát**, hoặc có một cơ chế reserve/lease/ủy quyền giao dịch riêng được thiết kế minh bạch. Không ngầm hiểu “bắt đầu trước giờ hết hạn thì được hoàn tất lúc nào cũng được”.

### 5.2. Nếu PDP/PIP không lấy được thời gian hoặc grant?

Không thể xác minh `notBefore`, `expiresAt`, quyền parent hoặc trạng thái revoked thì **không có permit**. PDP có thể trả `INDETERMINATE` nhưng PEP phải chặn (fail closed), không tự cho phép vì việc kiểm tra hết hạn bị timeout.

Không dựa vào `Date.now()` trên trình duyệt, đồng hồ gửi trong HTTP request hay thời điểm do job producer tự khai. Đồng hồ server cần được đồng bộ; nếu có lệch đồng hồ nghiêm trọng, không biến lỗi thành quyền không giới hạn.

## 6. Gia hạn và thay đổi duration không phải thao tác tùy ý

**Extend delegation** là một operation nhạy cảm: người có khả năng kéo dài grant có thể duy trì quyền sau khi phê duyệt ban đầu hết hiệu lực.

| Operation | Ý nghĩa | Nguyên tắc kiểm soát |
| --- | --- | --- |
| `delegation:create` | Tạo grant mới | Kiểm tra delegator và scope/TTL |
| `delegation:extend` | Dời `expiresAt` muộn hơn | Tái xác minh quyền nguồn, max duration, approval, audit |
| `delegation:shorten` | Dời `expiresAt` sớm hơn | Không cho tạo quyền mới ngoài khoảng cũ |
| `delegation:revoke` | Chấm dứt trước hạn | Ghi trạng thái/epoch, vô hiệu cache và grant con phụ thuộc |
| `delegation:redelegate` | Tạo child delegation | Kiểm tra quyền chuyển tiếp và giới hạn độ sâu |
| `delegation:change-scope` | Đổi action/tenant/resource | Xem như thay đổi quyền, không phải chỉ sửa ngày |

### 6.1. Gia hạn cần đánh giá như một lần cấp quyền mới

Đừng dùng một endpoint PATCH chung cho phép Bình tự gửi `{"expiresAt":"2099-01-01T00:00:00Z"}` rồi cập nhật DB. Nếu người nhận ủy quyền được tự gia hạn không giới hạn, `expiresAt` ban đầu chỉ mang tính trang trí.

Một thiết kế an toàn có thể yêu cầu **delegator**, người quản lý độc lập hoặc workflow có thẩm quyền phê duyệt extension. Mọi lần gia hạn phải được kiểm tra:

- Người yêu cầu có action `delegation:extend` phù hợp.
- Grant chưa bị revoked; trạng thái và policy cho phép gia hạn.
- Thời hạn mới còn trong quyền nguồn, giới hạn duration của action và approval scope.
- Quyền parent và membership vẫn có hiệu lực, bao gồm chain nếu có.
- Có đủ MFA/SoD hoặc review bổ sung đối với thao tác rủi ro.
- Grant được cập nhật **nguyên tử theo version**, ghi audit old/new expiry.

**Không được kích hoạt lại một grant đã revoked bằng cách đổi expiry.** Nếu chính sách cho phép tiếp tục công việc sau thu hồi, phải tạo grant mới qua quy trình phê duyệt phù hợp.

### 6.2. Rolling window không phải quyền vô thời hạn

Một số sản phẩm cho phép mỗi lần cấp grant tối đa 24 giờ nhưng user có thể xin cấp tiếp nhiều lần. Nếu các lần gia hạn được phê duyệt tự động vô hạn, giới hạn 24 giờ **không thực sự giới hạn tổng thời gian truy cập**. Policy có thể cần **maximum total lifetime**, số lần gia hạn, khoảng nghỉ bắt buộc, approval mới và review định kỳ.

### 6.3. Duration tương đối hay tuyệt đối?

Người dùng có thể yêu cầu “ủy quyền 8 giờ” hoặc “tới 18:00 ngày 03/12”. API phải biến yêu cầu thành một cặp instant rõ ràng. Nếu tính `expiresAt = notBefore + 8 giờ`, phải xác định đó là **8 giờ thời gian trôi thực** hay **8 giờ lịch theo timezone**; ở những múi giờ có chuyển DST, hai ý nghĩa có thể khác nhau.

Trong ví dụ về authorization, lưu **instant UTC** và xử lý các phép cộng thời gian bằng thư viện thời gian đáng tin cậy, tránh tự cộng chuỗi địa phương hoặc dùng `Date.parse` cho định dạng mơ hồ.

## 7. Mô hình dữ liệu SQL cho delegation có thời hạn

Một bảng delegation không nên chỉ lưu `delegatorId` và `delegateeId`. Tối thiểu cần giữ **scope**, **khoảng hiệu lực**, **trạng thái**, **quan hệ cha nếu có ủy quyền tiếp** và **phiên bản dùng cho cập nhật đồng thời**.

### 7.1. Schema PostgreSQL minh họa

```sql
CREATE TABLE delegation_grants (
  id VARCHAR(64) PRIMARY KEY,
  tenant_id VARCHAR(64) NOT NULL,
  delegator_id VARCHAR(64) NOT NULL,
  delegatee_id VARCHAR(64) NOT NULL,
  action VARCHAR(128) NOT NULL,
  resource_type VARCHAR(32) NOT NULL,
  resource_id VARCHAR(64) NOT NULL,
  parent_grant_id VARCHAR(64) NULL,
  allow_redelegate BOOLEAN NOT NULL DEFAULT FALSE,
  state VARCHAR(16) NOT NULL,
  not_before TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  grant_version BIGINT NOT NULL DEFAULT 1,
  policy_version VARCHAR(64) NOT NULL,
  approval_ref VARCHAR(64) NULL,
  reason_ref VARCHAR(64) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ NULL,
  UNIQUE (tenant_id, id),
  FOREIGN KEY (tenant_id, parent_grant_id)
    REFERENCES delegation_grants(tenant_id, id),
  CHECK (delegator_id <> delegatee_id),
  CHECK (state IN ('ACTIVE', 'REVOKED')),
  CHECK (not_before < expires_at),
  CHECK (grant_version > 0),
  CHECK (revoked_at IS NULL OR state = 'REVOKED')
);

CREATE INDEX delegation_by_delegatee
  ON delegation_grants(tenant_id, delegatee_id, action, resource_type, resource_id);
```

**Ý nghĩa:** `TIMESTAMPTZ` lưu một instant có ngữ nghĩa timezone rõ trong PostgreSQL; cách hiển thị có thể thay đổi theo timezone của connection, nhưng phép so sánh là theo thời điểm. `parent_grant_id` cho phép truy vết quan hệ ủy quyền tiếp, còn khóa ngoại ghép tránh một parent thuộc **tenant khác**.

Đây là schema minh họa, không thay thế thiết kế production. Các ràng buộc sau **không thể được chứng minh chỉ từ các CHECK trên một row**: người nhận còn membership hợp lệ, delegator có `delegate` permission, parent chưa revoked, child duration nằm trong parent, action/resource con không rộng hơn, độ sâu chuỗi, quy trình phê duyệt và SoD. Những điều này đòi hỏi policy evaluator và cơ chế transaction/consistency có kiểm soát.

### 7.2. Truy vấn grant trực tiếp đang có hiệu lực

```sql
SELECT id, tenant_id, delegator_id, delegatee_id, action,
       resource_type, resource_id, parent_grant_id,
       not_before, expires_at, grant_version
FROM delegation_grants
WHERE tenant_id = :verified_resource_tenant_id
  AND delegatee_id = :authenticated_subject_id
  AND action = :required_action
  AND resource_type = :verified_resource_type
  AND resource_id = :verified_resource_id
  AND state = 'ACTIVE'
  AND not_before <= CURRENT_TIMESTAMP
  AND CURRENT_TIMESTAMP < expires_at;
```

Truy vấn này chỉ lọc **grant lá**: một row khớp chưa đủ kết luận `PERMIT`. Server cần kiểm tra parent chain, quyền nguồn hiện hành, membership, resource status, policy deny và các điều kiện khác. `verified_resource_tenant_id`/`verified_resource_id` phải đến từ resource đã được server tải trong scope phù hợp; `authenticated_subject_id` đến từ principal đã xác thực.

**Chú ý về thời gian PostgreSQL:** `CURRENT_TIMESTAMP` mang thời điểm bắt đầu transaction. Với transaction dài, nó không nhất thiết là thời điểm thực ngay trước commit; nếu cần kiểm chứng hạn tại điểm thực thi thật, dùng một chiến lược lấy mốc thời gian phù hợp như `clock_timestamp()` và xử lý nhất quán theo thiết kế. Đừng nghĩ rằng chỉ thêm điều kiện `expires_at > CURRENT_TIMESTAMP` ở đầu transaction là đã giải quyết TOCTOU.

### 7.3. Tạo/gia hạn/thu hồi cần transaction

Một luồng tạo delegation có thể thực hiện:

1. Xác thực actor và target, chọn đúng tenant/resource/action.
2. Khóa hoặc xác minh phiên bản quyền nguồn và parent grant trong transaction thích hợp.
3. Kiểm tra `notBefore/expiresAt`, max duration, scope, depth, approver và policy version.
4. Ghi grant ở trạng thái `ACTIVE` với version ban đầu, audit/outbox cùng transaction nếu cần.
5. Invalidate cache permission/chain và thông báo cho PEP theo hợp đồng thu hồi.

Gia hạn hoặc thu hồi phải dùng **compare-and-set** theo `grant_version`, tránh hai tác vụ cùng ghi đè thời hạn khác nhau:

```sql
-- Ví dụ thu hồi một grant lá; quyền ghi và parent dependencies
-- đã được service xác minh trước đó trong transaction thích hợp.
UPDATE delegation_grants
SET state = 'REVOKED',
    revoked_at = clock_timestamp(),
    grant_version = grant_version + 1
WHERE id = :grant_id
  AND tenant_id = :tenant_id
  AND state = 'ACTIVE'
  AND grant_version = :expected_version;
```

Kiểm tra số hàng cập nhật; `0` nghĩa grant đã đổi trạng thái hoặc version không khớp, không được báo thu hồi thành công một cách thiếu căn cứ. Với **dependent delegation**, khi parent bị thu hồi cần khiến descendant **không còn được dùng** ngay cả nếu chưa materialize `REVOKED` cho mọi grant con.

### 7.4. Kiểm soát đồng thời ở điểm duyệt invoice

Sau một lần `PERMIT`, thao tác nghiệp vụ vẫn phải có điều kiện với resource:

```sql
-- Chỉ minh họa optimistic concurrency cho invoice.
-- Kiểm tra quyền delegation và parent-chain vẫn ở PDP/transaction.
UPDATE invoices
SET status = 'approved',
    approved_by = :authenticated_actor_id,
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :verified_invoice_id
  AND project_id = :authorized_project_id
  AND status = 'pending'
  AND created_by <> :authenticated_actor_id
  AND version = :expected_invoice_version;
```

Lệnh này ngăn một số race về invoice và quy tắc **không tự duyệt**, nhưng không tự chứng minh delegation vẫn còn hiệu lực tại commit. Với cam kết thu hồi tức thời hoặc giới hạn thời gian nghiêm ngặt, phải thiết kế một transaction/fence hoặc cơ chế xác minh tương ứng. **Grant version và invoice version là hai thứ khác nhau.**

## 8. Ví dụ TypeScript: kiểm tra hạn dùng và chuỗi delegation

Ví dụ minh họa dùng **scope cố định tới một document/invoice**, để tập trung vào duration thay vì xử lý wildcard. Mô hình có thể mở rộng cho project hoặc tập resource, nhưng khi mở rộng phải định nghĩa chính xác phép kiểm tra **tập con** của phạm vi ủy quyền.

### 8.1. Định nghĩa các cấu trúc

```ts
type Action = "invoice:read" | "invoice:approve";

type VerifiedSubject = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  activeTenantIds: readonly string[];
}>;

type Invoice = Readonly<{
  id: string;
  tenantId: string;
  projectId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved" | "void";
  classification: "standard" | "restricted";
  version: number;
}>;

type DelegationGrant = Readonly<{
  id: string;
  parentId: string | null;
  delegatorId: string;
  delegateeId: string;
  tenantId: string;
  resourceId: string;
  action: Action;
  state: "ACTIVE" | "REVOKED";
  allowRedelegate: boolean;
  notBeforeMs: number;
  expiresAtMs: number;
  grantVersion: number;
}>;

type AuthorizationContext = Readonly<{
  nowMs: number;                       // Đồng hồ server.
  verifiedMfaAtMs: number | null;      // IdP/session đã kiểm chứng.
  rootAuthorityValidNow: boolean;      // PIP xác minh quyền nguồn.
  policyMaxDurationMs: number;
  policyMaxDepth: number;
}>;

type Decision =
  | { effect: "PERMIT"; grantId: string }
  | { effect: "DENY"; reason: string };

function intervalValid(grant: DelegationGrant, nowMs: number): boolean {
  return Number.isFinite(nowMs) &&
    Number.isFinite(grant.notBeforeMs) &&
    Number.isFinite(grant.expiresAtMs) &&
    grant.notBeforeMs < grant.expiresAtMs &&
    grant.notBeforeMs <= nowMs &&
    nowMs < grant.expiresAtMs;
}

function hasFreshMfa(atMs: number | null, nowMs: number): boolean {
  return atMs !== null &&
    Number.isFinite(atMs) && atMs <= nowMs &&
    Number.isFinite(nowMs) && nowMs - atMs <= 5 * 60_000;
}
```

`rootAuthorityValidNow` đại diện cho **kết quả kiểm tra server-side**: root delegator đang có quyền nguồn đối với action/resource và có thẩm quyền delegation theo policy. Nó **không phải dữ liệu trong HTTP body**, và không thể được thay bằng `actor.isAdmin` hoặc một boolean lưu từ lúc grant tạo. Với tài nguyên được ủy quyền thông qua project, PIP phải chứng minh đúng quan hệ project–invoice hiện hành.

### 8.2. Bộ quyết định với chuỗi từ grant lá tới grant gốc

Ta yêu cầu chuỗi `chain` được PIP tải theo thứ tự **leaf → parent → root**. Hệ thống thật phải dựng chuỗi từ kho dữ liệu đã được xác minh thay vì tin client gửi các phần tử này.

```ts
function authorizeDelegatedInvoiceAction(
  subject: VerifiedSubject | null,
  action: Action,
  invoice: Invoice,
  chain: readonly DelegationGrant[],
  context: AuthorizationContext,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  const now = context.nowMs;

  if (!subject?.authenticated || !subject.active || !Number.isFinite(now)) {
    return deny("INVALID_SUBJECT_OR_TIME");
  }
  if (!subject.activeTenantIds.includes(invoice.tenantId)) {
    return deny("NO_ACTIVE_TENANT_MEMBERSHIP");
  }
  if (!Number.isSafeInteger(context.policyMaxDepth) ||
      context.policyMaxDepth < 1 ||
      !Number.isFinite(context.policyMaxDurationMs) ||
      context.policyMaxDurationMs <= 0) {
    return deny("INVALID_DELEGATION_POLICY");
  }
  if (chain.length === 0 || chain.length > context.policyMaxDepth) {
    return deny("INVALID_DELEGATION_DEPTH");
  }
  if (!context.rootAuthorityValidNow) return deny("ROOT_AUTHORITY_REVOKED");
  if (invoice.status === "void") return deny("INVOICE_VOID");
  if (invoice.classification !== "standard") {
    return deny("CLASSIFICATION_REQUIRES_OTHER_POLICY");
  }

  const leaf = chain[0];
  if (leaf.delegateeId !== subject.id) {
    return deny("LEAF_NOT_ASSIGNED_TO_SUBJECT");
  }
  const visited = new Set<string>();

  for (let i = 0; i < chain.length; i += 1) {
    const current = chain[i];
    if (!current.id || visited.has(current.id)) {
      return deny("DELEGATION_CYCLE_OR_DUPLICATE");
    }
    visited.add(current.id);

    // Mỗi mắt xích phải đang active, đúng action/object/tenant và còn hạn.
    if (current.state !== "ACTIVE" ||
        current.tenantId !== invoice.tenantId ||
        current.resourceId !== invoice.id ||
        current.action !== action ||
        !intervalValid(current, now) ||
        current.expiresAtMs - current.notBeforeMs >
          context.policyMaxDurationMs ||
        !Number.isSafeInteger(current.grantVersion) ||
        current.grantVersion < 1) {
      return deny("GRANT_INVALID_OR_EXPIRED");
    }

    if (i + 1 < chain.length) {
      const parent = chain[i + 1];
      if (current.parentId !== parent.id ||
          current.delegatorId !== parent.delegateeId ||
          !parent.allowRedelegate ||
          current.notBeforeMs < parent.notBeforeMs ||
          current.expiresAtMs > parent.expiresAtMs) {
        return deny("PARENT_CHAIN_OR_DURATION_VIOLATION");
      }
    } else if (current.parentId !== null) {
      // Root không được có parent chưa được PIP trả về.
      return deny("INCOMPLETE_PARENT_CHAIN");
    }
  }

  if (action === "invoice:approve") {
    if (invoice.status !== "pending") return deny("INVOICE_NOT_PENDING");
    if (invoice.createdBy === subject.id) {
      return deny("SELF_APPROVAL_FORBIDDEN");
    }
    if (!hasFreshMfa(context.verifiedMfaAtMs, now)) {
      return deny("FRESH_MFA_REQUIRED");
    }
  }

  return { effect: "PERMIT", grantId: leaf.id };
}
```

**Bộ policy minh họa chủ động bảo thủ:** mọi mắt xích phải cùng tenant, cùng resource ID, cùng action, cùng còn hạn. Nó **không hỗ trợ** delegation từ tập action hoặc resource rộng xuống tập hẹp; nếu ứng dụng cần điều đó, phải thay các phép so sánh chính xác bằng **phép kiểm tra tập con tin cậy**, đồng thời kiểm tra điều kiện object của resource tại mỗi request.

Các đầu vào `chain`, `subject`, `invoice` và `context` được giả định đã qua validation runtime/nguồn PIP có thẩm quyền. Để production-ready, phải kiểm tra thêm root authority theo **scope và version cụ thể**, trạng thái từng người trung gian, tài khoản/cấp quyền bị thu hồi, SoD, audit, policy deny, kiểm soát consistency và giới hạn số grant/độ sâu. Đây là ví dụ về **đánh giá duration**, không phải thư viện IAM hoàn chỉnh.

### 8.3. Thử các thời điểm và trường hợp kế thừa

```ts
const start = Date.parse("2026-12-01T02:00:00Z");
const end = Date.parse("2026-12-03T11:00:00Z");
const binh: VerifiedSubject = {
  id: "usr_binh", authenticated: true, active: true,
  activeTenantIds: ["T1"],
};
const invoice: Invoice = {
  id: "INV-42", tenantId: "T1", projectId: "P7",
  createdBy: "usr_lan", status: "pending",
  classification: "standard", version: 5,
};
const grant: DelegationGrant = {
  id: "DG-42", parentId: null,
  delegatorId: "usr_lan", delegateeId: "usr_binh",
  tenantId: "T1", resourceId: "INV-42",
  action: "invoice:approve", state: "ACTIVE",
  allowRedelegate: false, notBeforeMs: start, expiresAtMs: end,
  grantVersion: 1,
};
const ctx: AuthorizationContext = {
  nowMs: start,
  verifiedMfaAtMs: start - 60_000,
  rootAuthorityValidNow: true,
  policyMaxDurationMs: 7 * 24 * 60 * 60_000,
  policyMaxDepth: 2,
};

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], ctx);
// PERMIT: đúng ngay thời điểm bắt đầu, mọi điều kiện khác đạt.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], { ...ctx, nowMs: start - 1 });
// DENY: GRANT_INVALID_OR_EXPIRED (chưa tới notBefore).

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], { ...ctx, nowMs: end, verifiedMfaAtMs: end - 60_000 });
// DENY: GRANT_INVALID_OR_EXPIRED, [start, end) không chứa end.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  { ...invoice, tenantId: "T2" }, [grant], ctx);
// DENY: NO_ACTIVE_TENANT_MEMBERSHIP.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [{ ...grant, state: "REVOKED" }], ctx);
// DENY: GRANT_INVALID_OR_EXPIRED.

authorizeDelegatedInvoiceAction(binh, "invoice:approve",
  invoice, [grant], { ...ctx, rootAuthorityValidNow: false });
// DENY: ROOT_AUTHORITY_REVOKED.
```

**Các thời điểm trong ví dụ đều là snapshot giả lập**. Trong request thực tế, server lấy lại trạng thái grant/membership và `now` đáng tin cậy thay vì tin các biến đã được tạo từ lần đăng nhập hoặc request trước. Cũng cần test một grant child có `expiresAt > parent.expiresAt`; policy phải từ chối chuỗi đó dù leaf có vẻ còn hạn.

## 9. PEP cho API và worker bất đồng bộ

### 9.1. API duyệt phải tự quyết định permission

```ts
// Pseudocode: repository/identity/delegations/audit do hệ thống cung cấp.
app.post("/tenants/:tenantId/invoices/:id/approve", requireAuthentication,
  async (req, res) => {
    try {
      const actor = await identity.currentVerifiedSubject(req.auth);
      const invoice = await invoices.findWithinTenant(
        req.params.tenantId, req.params.id
      );
      if (!invoice) return res.sendStatus(404);

      const chain = await delegations.currentChainFor({
        subjectId: actor?.id,
        tenantId: invoice.tenantId,
        resourceId: invoice.id,
        action: "invoice:approve",
      });
      const context = await authorizationContext.loadVerified({
        sessionId: req.auth.sessionId,
        rootGrantId: chain?.[chain.length - 1]?.id,
        tenantId: invoice.tenantId,
        resourceId: invoice.id,
        action: "invoice:approve",
        nowMs: Date.now(),
      });
      const decision = authorizeDelegatedInvoiceAction(
        actor, "invoice:approve", invoice, chain ?? [], context
      );
      await audit.recordDecision(actor?.id, invoice.id, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Tại commit: xác minh điều kiện quyền/grant version/fence,
      // invoice status/version, tenant và notBefore <= now < expiresAt.
      const committed = await invoices.approveConditionally({
        tenantId: invoice.tenantId,
        invoiceId: invoice.id,
        expectedInvoiceVersion: invoice.version,
        delegationId: decision.grantId,
        actorId: actor!.id,
      });
      if (!committed) return res.sendStatus(409);
      return res.sendStatus(204);
    } catch (err) {
      reportAuthorizationDependencyFailure(err);
      return res.sendStatus(503);
    }
  });
```

**Đây là pseudocode tích hợp**. `approveConditionally()` không trở nên an toàn chỉ nhờ tên: implementation phải thực sự bảo vệ điều kiện grant/parent/actor, scope và thời gian tại mức nhất quán đã cam kết. Nếu audit bắt buộc, cần cơ chế transaction/outbox tương ứng; không được trả lỗi và tuyên bố thất bại nếu DB đã commit mà không thể truy vết kết quả.

### 9.2. Job được enqueue trước expiry nhưng chạy sau expiry

Giả sử Bình nhấn `Generate report` lúc 17:59, API trả `202 Accepted` và tạo job. Worker bắt đầu xử lý lúc 18:10, sau khi delegation hết hạn 18:00.

```text
17:59:00   API tạo job với requestedBy=Bình, operation=report:export
18:00:00   Delegation hết hạn
18:10:00   Worker nhận job

Không được mặc định: "job đã được tạo khi quyền còn hạn => mãi được làm".
```

Các mô hình xử lý hợp lệ phải được **chủ động lựa chọn**:

- **Evaluate at execution:** worker xác minh role/tenant/resource/action/delegation còn hiệu lực lúc chạy; hết hạn thì từ chối, hủy hoặc yêu cầu phê duyệt mới.
- **Explicitly authorized execution lease:** lúc enqueue tạo một ủy quyền giao dịch **riêng**, có scope, thời hạn, ràng buộc artifact và revocation rõ. Lease không được tự kéo dài mãi; worker vẫn phải kiểm tra các điều kiện trong lease.

Trong module nền tảng này, **evaluate at execution** là mặc định dễ hiểu và ít rủi ro hơn. Không truyền `authorized=true`, `canApprove=true` hoặc toàn bộ permission tự khai trong queue như bằng chứng cuối cùng.

### 9.3. Quyền với tài nguyên dẫn xuất

Một export được tạo khi delegation còn hạn có thể tồn tại sau khi grant hết hạn. Cần xác định riêng: ai được tải file, signed URL có thời hạn bao lâu, có bị thu hồi khi parent grant revoked không, artifact có chứa dữ liệu tenant khác không, và ai được xóa/hủy. Thời hạn **quyền tạo export** không tự xác định **thời hạn quyền tải artifact**.

## 10. Cache, đồng hồ và các tình huống khó khi hết hạn

### 10.1. Cache key và TTL của PERMIT

Kết quả có thể phụ thuộc vào:

```text
subjectId + sessionId/assurance + action + tenantId + resourceId
+ leafGrantId/grantVersion + ancestorVersions
+ rootAuthorityVersion + policyVersion + resourceVersion
+ notBefore/expiresAt + MFA/risk context
```

Không nhất thiết đưa toàn bộ trường thô vào key, nhưng mọi yếu tố có thể **đổi quyết định** phải có cơ chế phản ánh qua key, version, TTL hoặc invalidation. Đặc biệt, một cached `PERMIT` **không được sống quá** `expiresAt` sớm nhất của cả chuỗi. Nếu parent bị thu hồi trước hạn, TTL đơn thuần không đảm bảo chặn ngay.

### 10.2. Thời điểm đánh giá và clock skew

Với nhiều service, đồng hồ không đồng bộ có thể khiến PEP A nghĩ còn 5 giây trong khi DB/worker B nghĩ grant đã hết hạn. Các điểm cần thiết kế:

1. Đồng bộ đồng hồ hệ thống và quan sát độ lệch.
2. Thống nhất semantics `[notBefore, expiresAt)` và độ chính xác timestamp giữa các dịch vụ.
3. Dùng một nguồn thời gian đáng tin cậy tại điểm quyết định/commit phù hợp.
4. Nếu độ lệch vượt ngưỡng tin cậy cho action nhạy cảm, **chặn thay vì gia hạn ngầm**.
5. Không thêm `grace period` sau expiry chỉ để che lỗi đồng hồ; nếu cần tolerance, phải là policy tường minh, được đánh giá rủi ro và phản ánh trong thời hạn thực cấp.

**Monotonic clock** phù hợp đo khoảng thời gian trôi trong một tiến trình, còn `expiresAt` là một instant lịch tuyệt đối cần quy chiếu wall clock đáng tin cậy. Không hoán đổi chúng tùy tiện.

### 10.3. Không để cache hoặc retry hồi sinh grant đã thu hồi

Nếu grant `DG-42` bị thu hồi lúc 11:00, một request gia hạn lúc 11:01 dựa trên bản đọc cũ **không được chuyển nó lại thành ACTIVE**. Dùng version/state compare-and-set và chính sách rõ: grant revoked chỉ có thể được thay thế qua một **quy trình tạo grant mới**, có thẩm quyền và audit.

Với request retry sau timeout, idempotency key hoặc grant ID duy nhất giúp tránh phát hành nhiều grant khác nhau vô tình kéo dài tổng thời gian. Nhưng idempotency **không tự thay thế** authorization.

### 10.4. Tenant/role thay đổi trong khi grant còn thời gian

Một grant có expiry ngày mai vẫn có thể **không còn hiệu lực hôm nay** vì:

- Delegatee bị vô hiệu hóa hoặc bị gỡ khỏi tenant.
- Delegator mất quyền nguồn trong mô hình dependent delegation.
- Parent grant bị revoke/hết hạn hoặc thay đổi scope.
- Invoice đã được duyệt/xóa/chuyển trạng thái hoặc chuyển dự án.
- Policy thay đổi, classification tăng mức nhạy cảm hoặc SoD bị vi phạm.
- Session bị thu hồi hay MFA không đủ mới cho operation.

Thời gian còn lại không được dùng để bỏ qua những điều kiện trên.

## 11. Audit, quản lý policy và giám sát duration

### 11.1. Những sự kiện phải truy vết

Khi tạo, gia hạn, rút ngắn hoặc thu hồi delegation, audit nên ghi **actor thật**, người nhận, tenant/resource/action, khoảng thời gian trước/sau, quyền nguồn hoặc parent ID, lý do/ticket, approval, policy version và kết quả commit.

Ví dụ một yêu cầu bị từ chối do hết hạn:

```json
{
  "event": "authorization.delegation_decision",
  "requestId": "req_8421",
  "actorId": "usr_binh",
  "tenantId": "T1",
  "resourceId": "INV-42",
  "action": "invoice:approve",
  "delegationId": "DG-42",
  "parentGrantId": null,
  "delegationVersion": 1,
  "policyVersion": "delegation-duration-v3",
  "notBefore": "2026-12-01T02:00:00Z",
  "expiresAt": "2026-12-03T11:00:00Z",
  "evaluatedAt": "2026-12-03T11:00:01Z",
  "decision": "DENY",
  "reason": "GRANT_EXPIRED",
  "enforcement": "NO_APPROVAL_COMMIT"
}
```

Các reason code có thể chi tiết hơn hàm TypeScript tối giản, miễn là lấy từ PDP/PIP và trạng thái đáng tin cậy. Không ghi access token, session cookie, mã MFA, secret hoặc nội dung invoice vào log. Chặn việc người không có quyền đọc audit suy ra tài nguyên private hoặc cấu trúc quyền của tenant khác.

### 11.2. Quản lý policy thời hạn

Policy Administration Point cần định nghĩa:

- **Max duration theo action và mức rủi ro:** read có thể dài hơn approve, export hoặc publish policy.
- **Scope được phép:** tenant, project, document hoặc một số action cụ thể; không biến `*` thành mặc định.
- **Redelegation:** được hay không, max depth, giới hạn parent và việc vô hiệu hóa descendant.
- **Renewal:** ai có quyền yêu cầu, ai phê duyệt, maximum cumulative lifetime, số lần gia hạn.
- **Revocation contract:** bao lâu sau thu hồi thì PEP phải chặn; thiết kế token/cache/worker để đáp ứng.
- **Policy version và migration:** khi max duration bị giảm, grant cũ đang dài hơn giới hạn có cần thu ngắn/thu hồi hay được grandfathering theo quyết định có kiểm soát?

**Không tự giả định policy thay đổi sẽ thu hồi toàn bộ grant cũ** hoặc giữ tất cả grant cũ. Hành vi này phải có quy định và kiểm thử; với quyền nhạy cảm, ưu tiên hành vi không mở rộng quyền ngầm.

### 11.3. Giám sát vận hành

Các tín hiệu hữu ích: grant không expiry hoặc expiry quá xa, số lần gia hạn bất thường, child grant rộng hơn parent, hành vi sau expiry, request chạy ngay sát ranh giới thời gian, PIP timeout, stale cache, phép duyệt sau khi actor/parent revoked, job chạy sau hạn và số lần dùng break-glass. Giám sát giúp phát hiện vấn đề nhưng **không thay thế PEP**.

## 12. Ma trận kiểm thử Delegation duration

Kiểm thử phải bao phủ **boundary chính xác**, thời hạn parent/child, thay đổi quyền và **hệ quả dữ liệu**. Với request bị chặn, kiểm tra invoice **không được duyệt** hoặc báo cáo **không được xuất**, không chỉ assert HTTP `403`.

| Ca kiểm thử | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| Ngay trước start | `now = notBefore - 1 ms` | **DENY** |
| Đúng start | `now = notBefore` | Thời gian hợp lệ; có thể **PERMIT** nếu mọi điều kiện đạt |
| Trong khoảng | `notBefore < now < expiresAt` | Thời gian hợp lệ |
| Ngay trước expiry | `now = expiresAt - 1 ms` | Thời gian hợp lệ, không tự bảo đảm commit sau expiry |
| Đúng expiry | `now = expiresAt` | **DENY** |
| Sau expiry | `now > expiresAt` | **DENY** |
| Khoảng rỗng | `notBefore = expiresAt` | Không được tạo grant |
| Khoảng đảo ngược | `notBefore > expiresAt` | Validation error, không tạo grant |
| Timestamp sai | NaN, missing, chuỗi không có offset theo contract | Validation error / **DENY** |
| Grant vượt max duration | 90 ngày khi policy chỉ cho 7 ngày | **DENY** |
| Grant theo timezone khác | Nhập giờ địa phương có offset khác | Chuyển UTC đúng và kiểm tra instant |
| Grant bắt đầu tương lai | Có grant nhưng notBefore chưa đến | **DENY** lúc sử dụng |
| Session còn hạn sau delegation | Token `exp` sau `expiresAt` | **DENY** khi grant hết hạn |
| MFA mới nhưng grant hết hạn | Vừa làm MFA lại | **DENY**; MFA không hồi sinh grant |
| Đúng scope tenant/document | Actor, action, resource khớp | Có thể **PERMIT** |
| Sai tenant | Grant T1, request T2 | **DENY** |
| Sai resource | Grant INV-42, request INV-99 | **DENY** |
| Sai action | Grant read, request approve | **DENY** |
| Sai delegatee | Grant của Bình, request của An | **DENY** |
| Delegatee inactive | Grant còn hạn nhưng user bị khóa | **DENY** |
| Delegatee rời tenant | Không còn tenant membership | **DENY** |
| Delegator mất quyền nguồn | Dependent grant, root authority revoked | **DENY** |
| Parent hết hạn trước child | Child expiry dài hơn parent | Từ chối cấp, hoặc **DENY** tại runtime |
| Parent bị thu hồi | Child vẫn ACTIVE trong DB | **DENY** theo dependent delegation |
| Child bắt đầu trước parent | `child.notBefore < parent.notBefore` | **DENY** |
| Parent không cho redelegate | Child tồn tại nhưng `allowRedelegate=false` | **DENY** |
| Child sai người cấp | `child.delegator != parent.delegatee` | **DENY** |
| Parent chain thiếu | Có `parentId` nhưng PIP chỉ trả leaf | **DENY** |
| Chuỗi có vòng lặp | Grant/parent liên kết chu trình | **DENY**, không lặp vô hạn |
| Vượt max depth | Chain dài hơn policy cho phép | **DENY** |
| Tự gia hạn | Delegatee sửa expiry không có quyền | **DENY**; không thay DB |
| Gia hạn vượt parent | Expiry mới quá quyền nguồn | **DENY** |
| Gia hạn grant revoked | Update bằng version cũ hoặc state REVOKED | Không hồi sinh grant |
| Hai yêu cầu gia hạn song song | Expected version giống nhau | Chỉ cập nhật hợp lệ theo compare-and-set |
| Max cumulative lifetime | Mỗi lần kéo 1 ngày nhưng tổng vượt policy | **DENY** nếu policy có giới hạn tổng |
| Cache PERMIT quá expiry | Cache từ phút trước vẫn còn TTL | Không trả permit lỗi thời |
| Parent revoke nhưng cache child cũ | Cạnh ancestor bị gỡ | Invalidate/fence, **DENY** đúng hạn |
| Đồng hồ lệch nghiêm trọng | PDP/DB không thống nhất thời gian | Fail closed theo policy |
| Invoice tự duyệt | Bình chính là creator, grant vẫn active | **DENY** theo SoD |
| Invoice không pending | Grant còn hạn nhưng invoice approved | **DENY** |
| Hết hạn trước commit | Permit ở t1, expiry xảy ra trước t2 | Chặn commit trái chính sách |
| Job chạy sau expiry | Job được enqueue trước hạn | Re-evaluate; không export trái hạn |
| Job sai tenant | Worker đổi resource/tenant | **DENY**, không tin queue payload |
| PDP/PIP lỗi | Không tải được chain hoặc quyền nguồn | **Fail closed** |
| Phát hành policy mới | Max duration giảm hoặc action bị cấm | Xử lý grant cũ theo migration/deny rule đã định |
| API khác bỏ qua kiểm tra | GraphQL/REST v1/bulk route cũ | Integration test phát hiện bypass |
| Audit bắt buộc thất bại | Không lưu được log trước side effect | Không commit trái contract; durable audit |

**Unit test** dùng đồng hồ giả lập kiểm tra `notBefore/expiresAt` tới mili-giây, max duration, parent chain và role/tenant/object. **Integration test** phải đi qua API, PIP/PDP, token/session, cache, worker, database, transaction và audit, trong đó có test song song khi role/grant bị thu hồi hoặc resource đổi trạng thái.

### Bài tập tình huống

Lan có permission `invoice:approve` và `delegation:create` tại tenant `T1` trên `INV-42`, hiệu lực từ 09:00 tới trước 17:00. Lan muốn ủy quyền cho Bình từ 10:00 tới 19:00. Chính sách chỉ cho tối đa 24 giờ mỗi grant, yêu cầu không vượt quyền nguồn và **dependent delegation**. Bình là thành viên active của `T1`, nhưng không được redelegate. Lúc 14:00, quyền nguồn của Lan bị thu hồi. Bình tạo một job duyệt lúc 13:59 và worker chạy lúc 14:02.

**Câu hỏi:** (1) Có được phát hành grant tới 19:00 không? (2) Nếu hệ thống chọn clamp, expiry thực cấp là bao nhiêu? (3) Sau 14:00 Bình còn có quyền approve không? (4) Job lúc 14:02 có thể dựa vào permit lúc 13:59 không? (5) Nếu Bình tự đổi `expiresAt` tới ngày hôm sau thì sao?

**Đáp án:** (1) **Không** với yêu cầu nguyên trạng, vì vượt quyền nguồn 17:00. (2) Khoảng hợp lệ tối đa là `[10:00, 17:00)` nếu API hỗ trợ clamp minh bạch và mọi điều kiện khác đạt. (3) **Không**, vì dependent delegation mất căn cứ khi quyền nguồn của Lan bị thu hồi, bất kể expiry 17:00. (4) **Không được tự động dùng permit cũ**; worker phải tái đánh giá hoặc có execution lease độc lập, có phạm vi/hạn dùng/revocation rõ. (5) **DENY** nếu Bình không có action extend và không qua phê duyệt; grant cũng không thể vượt parent/quyền nguồn.

## 13. Ghi nhớ

- **Delegation duration** là **khoảng hiệu lực của một grant có phạm vi**, không phải tuổi thọ session, token, ticket hay cache. Dùng `notBefore <= now < expiresAt` với timestamp UTC/offset rõ.
- **Quyền ủy quyền phải được giới hạn bởi quyền nguồn** về action, tenant, resource, thời gian và khả năng ủy quyền tiếp. Grant con không được kéo dài hơn parent; revoke parent phải ảnh hưởng child theo mô hình dependent delegation.
- **Gia hạn là thay đổi quyền**, cần authority, giới hạn duration/cumulative lifetime, kiểm tra lại policy, transaction, version và audit. Không để người nhận tự kéo dài hoặc hồi sinh grant revoked.
- **PEP/PDP đánh giá trên server tại lúc sử dụng**, và thao tác nhạy cảm cần bảo vệ thời hạn ở điểm commit. Request hoặc job bắt đầu trước expiry không mặc nhiên được thực hiện sau expiry.
- **Cache/worker/đồng hồ/thu hồi** phải tuân theo hợp đồng độ tươi và consistency. Không thể xác minh thời gian hoặc trạng thái grant hiện hành thì **deny by default/fail closed**.
- **Tenant, object, SoD và ABAC vẫn bắt buộc**, kể cả khi delegation đang active. Audit và kiểm thử thời gian biên, parent chain, cross-tenant, stale permit và side effect thực tế là một phần của hệ thống phân quyền an toàn.
