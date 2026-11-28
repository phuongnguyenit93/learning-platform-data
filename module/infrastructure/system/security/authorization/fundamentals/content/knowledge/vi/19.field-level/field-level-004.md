# Sensitive field — Bảo vệ trường dữ liệu nhạy cảm bằng field-level authorization

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **sensitive field** trong tài nguyên và xác định rủi ro nếu dữ liệu nhạy cảm bị đọc, sửa, suy luận, tải xuống hoặc ghi log ngoài quyền.
2. Phân biệt **object-level authorization**, **function-level authorization** và **field-level authorization**; giải thích vì sao được phép đọc một object **không có nghĩa được đọc mọi field** của object đó.
3. Thiết kế quyền **đọc**, **xem một phần/masking**, **sửa** và **tiết lộ có kiểm soát** cho từng nhóm field dựa trên subject, action, resource, context, role, tenant và quan hệ sở hữu.
4. Enforce quyền field ở **server** với projection/DTO allowlist, validation đầu vào, truy vấn có điều kiện, transaction và các obligations; không dựa vào UI hoặc chỉ vào mã hóa dữ liệu.
5. Kiểm thử **excessive data exposure**, **mass assignment**, quyền chéo tenant, rò dữ liệu qua list/search/export/GraphQL/log/cache, lỗi PDP/PIP và TOCTOU theo nguyên tắc **deny by default**.

## 1. Sensitive field là gì?

**Sensitive field** là một trường dữ liệu mà việc đọc, thay đổi, tiết lộ hoặc suy luận giá trị của nó cần được kiểm soát chặt hơn các trường thông thường, do ảnh hưởng tới quyền riêng tư, tài chính, an toàn, bí mật kinh doanh, tính toàn vẹn nghiệp vụ hoặc nghĩa vụ pháp lý.

Ví dụ trong ứng dụng quản lý nhà cung cấp (*vendor*) nhiều tenant:

| Field | Ví dụ giá trị | Rủi ro |
| --- | --- | --- |
| `displayName` | “Công ty Sao Bắc” | Thường là thông tin nghiệp vụ ít nhạy cảm trong tenant |
| `contactEmail` | `contact@example.test` | Thông tin liên hệ; có thể là dữ liệu cá nhân |
| `taxId` | Mã số thuế định danh | Có thể nhạy cảm theo chủ thể và bối cảnh |
| `bankAccount` | Số tài khoản thanh toán đầy đủ | Lộ hoặc thay đổi có thể dẫn tới rủi ro tài chính |
| `bankAccountLast4` | Bốn ký tự cuối của tài khoản | Dữ liệu rút gọn, vẫn có thể là tín hiệu nhạy cảm |
| `riskNote` | Ghi chú thẩm định nội bộ | Bí mật nghiệp vụ, có thể gây hại nếu tiết lộ |
| `tenantId` | `T-A` | Trường ranh giới bảo mật, không được sửa tùy ý |
| `ownerId` | `user-minh` | Trường điều khiển quyền, rất nhạy cảm về **tính toàn vẹn** |
| `status` | `draft` / `active` | Có thể điều khiển luồng phê duyệt, không nên sửa qua PATCH chung |

**Nhạy cảm không chỉ là bí mật khi đọc.** `tenantId` hoặc `ownerId` có thể không phải bí mật trong mọi trường hợp, nhưng **việc cho client sửa** chúng có thể chuyển tài nguyên sang tenant khác hoặc tự chiếm ownership. Do đó, phải bảo vệ cả **confidentiality** (đọc) lẫn **integrity** (ghi).

### Field-level authorization nằm ở đâu?

Trong mô hình phân quyền của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`, quyết định dựa trên:

~~~text
subject  = ai đang yêu cầu? (đã xác thực, role/membership nào?)
action   = đang làm gì? (read, reveal, update, export...)
resource = object nào? (vendor V-101, tenant T-A, owner Minh?)
context  = hoàn cảnh nào? (mục đích dùng, step-up, case phê duyệt...)
field    = thuộc tính nào của resource? (bankAccount, contactEmail...)

Permit cho read vendor V-101 không tự thành Permit cho read bankAccount.
~~~

Ví dụ Minh là `editor` tại `T-A` và được đọc vendor `V-101`. Minh có thể nhận `displayName`; nhưng có thể **không được thấy `bankAccount` hoặc `riskNote`**, ngay cả khi cùng object, cùng tenant và cùng phiên đăng nhập.

## 2. Phân biệt các lớp phân quyền

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Người gọi là ai? | Session xác thực actor là Minh |
| **Function-level** | Có được gọi `vendor.read` hoặc `vendor.update` không? | Role `viewer`/`editor` có permission đọc vendor |
| **Object-level** | Có được tiếp cận `V-101` không? | Membership active tại tenant thật của vendor |
| **Field-level** | Có được đọc/sửa `bankAccount` của `V-101` không? | Chỉ finance trong phiên đã step-up và đủ mục đích |
| **Context/ABAC** | Hạn chế theo trạng thái/mục đích/thiết bị/thời điểm? | Tài khoản chỉ được reveal cho xử lý chi trả |
| **Enforcement** | Server thực sự gửi/ghi những trường nào? | JSON không chứa field bị Deny; PATCH từ chối field trái quyền |

**Được đọc một object không có nghĩa được đọc toàn bộ field.** Hơn nữa, có permission `vendor.update` cũng không đồng nghĩa được đổi `ownerId`, `tenantId`, `bankAccount` hoặc `status`.

**Role không phải quyết định cuối cùng:** một finance officer tại tenant `T-A` không có quyền xem tài khoản thanh toán của vendor tại `T-B`. Một auditor có quyền đọc `riskNote` có thể chỉ được đọc khi đã được phân công một case kiểm toán hợp lệ.

### Ba nguy cơ cần tách bạch

- **Excessive data exposure:** API trả field nhạy cảm dù màn hình không sử dụng hoặc user không được phép xem.
- **Mass assignment / over-posting:** API tự động ghi các key trong request body thành thuộc tính object mà user không được sửa.
- **Broken object/function-level authorization:** user đọc hoặc thay đổi một object/action không thuộc quyền, rồi từ đó tiếp cận field nhạy cảm.

Các lỗi có thể chồng lên nhau; sửa một lỗi không tự khắc phục những lỗi còn lại.

## 3. Phân loại field trước khi đặt policy

Không có bảng phân loại phù hợp cho mọi hệ thống. Nên dùng một taxonomy có chủ sở hữu và được phê duyệt, ví dụ:

| Mức minh họa | Đặc điểm | Biện pháp thường gặp |
| --- | --- | --- |
| **Internal/basic** | Thông tin cần cho hoạt động thông thường trong tenant | Read theo role + tenant + object scope |
| **Confidential** | Thông tin liên hệ hoặc dữ liệu cá nhân, nghiệp vụ giới hạn | Field-level permission, masking, hạn chế mục đích |
| **Restricted** | Số tài khoản đầy đủ, ghi chú đánh giá bí mật, thông tin ảnh hưởng lớn | Permission chuyên biệt, step-up, phê duyệt/justification, audit |
| **Integrity-critical** | Owner, tenant, role, trạng thái phê duyệt | API/command riêng, conditional update, kiểm tra privilege |

Một field có thể vừa **restricted về đọc** vừa **integrity-critical về ghi**. Ví dụ `bankAccount` cần bảo vệ cả khi tiết lộ và khi đổi số tài khoản thụ hưởng.

### Catalog field minh họa

| Field | Read cho role nào? | Write cho role nào? | Điều kiện quan trọng |
| --- | --- | --- | --- |
| `displayName` | Thành viên active có quyền đọc vendor | Editor là owner khi draft | Đúng tenant, object scope |
| `contactEmail` | Owner được phân quyền; finance theo nghiệp vụ | Editor là owner khi draft | Không ghi log email dư thừa |
| `taxId` | Finance phục vụ thẩm định được xác minh | Function `vendor.taxId.update` riêng | Mục đích/phiên bản tài liệu theo policy |
| `bankAccountLast4` | Finance cho kiểm tra chi trả | Server tạo từ metadata an toàn | Không coi bốn ký tự cuối là dữ liệu vô hại tuyệt đối |
| `bankAccount` đầy đủ | Function `vendor.bankAccount.reveal` riêng | `vendor.bankAccount.replace` riêng | Step-up, case hợp lệ, audit, chống replay |
| `riskNote` | Auditor có case được phân công | Function `vendor.riskNote.write` riêng | Không tự mở cho owner/editor |
| `ownerId` | Có thể chỉ hiển thị theo policy | `vendor.transferOwnership` | Không sửa qua `vendor.update` |
| `tenantId` | Phạm vi nội bộ cần cho enforcement | Quy trình migration có ủy quyền | Bất biến trong PATCH thông thường |

**Đây là policy giả định để học**, không phải mô hình bắt buộc của mọi công ty. Phân loại có thể phụ thuộc địa phương, lĩnh vực, loại chủ thể và hành vi sử dụng dữ liệu.

## 4. Permission theo field: read, reveal, mask và update

Một field cần được kiểm soát theo **action cụ thể**, không phải một cờ `canAccessSensitiveData` chung cho mọi thao tác.

~~~text
vendor.read                 -> đọc bản ghi với các field mặc định được phép
vendor.contactEmail.read    -> đọc email nếu policy yêu cầu quyền riêng
vendor.taxId.read           -> đọc mã số thuế trong mục đích cho phép
vendor.bankAccount.viewLast4 -> xem một phần được tạo ở server
vendor.bankAccount.reveal   -> tiết lộ đầy đủ sau điều kiện mạnh hơn
vendor.bankAccount.replace  -> thay tài khoản, command nghiệp vụ riêng
vendor.riskNote.read        -> xem ghi chú kiểm toán
vendor.riskNote.write       -> sửa ghi chú có ủy quyền
vendor.transferOwnership    -> thay owner, không phải field update thông thường
~~~

Không nhất thiết tạo permission riêng cho **mọi field**: có thể nhóm các field cùng mức bảo vệ bằng field set và một permission. Tuy nhiên, các field có hậu quả riêng (như số tài khoản hoặc role) nên được **tách action** để review và audit rõ.

### Masking không giống quyền đọc toàn bộ

Giả sử một user chỉ được thấy:

~~~json
{
  "id": "V-101",
  "displayName": "Công ty Sao Bắc",
  "bankAccountLast4": "1234"
}
~~~

Không được suy rằng người đó cũng có `vendor.bankAccount.reveal`. Việc hiển thị một phần là **projection/obligation độc lập**: server chỉ trả đúng dữ liệu có thể tiết lộ, không trả full number rồi nhờ browser che bằng dấu `*`.

Đặc biệt, cắt bốn ký tự cuối hoặc mask thủ công không đương nhiên là ẩn danh. Dữ liệu rút gọn vẫn có thể cho phép liên kết hồ sơ hoặc suy luận danh tính khi kết hợp nguồn khác. Độ mạnh của masking phải phù hợp mô hình đe dọa và quy định hiện hành.

### Read và write có thể cần người được cấp quyền khác nhau

Một finance reviewer có thể cần **xem một phần** số tài khoản để đối chiếu, nhưng không được **thay tài khoản**. Một nhóm payment operations có thể gửi yêu cầu thay, trong khi một reviewer độc lập phải xác nhận. Đây là trường hợp cần **separation of duties (SoD)**, không nên giải quyết bằng một permission `bankAccount.manage` quá rộng.

## 5. Policy theo subject – action – resource – field – context

Giả sử:

- Minh là editor active tại tenant `T-A` và là owner của vendor `V-101`;
- Lan là finance active tại `T-A`;
- Hòa là auditor active tại `T-A` và có một case kiểm toán hợp lệ;
- Hoa khác là editor tại `T-B`, không có membership ở `T-A`.

Policy minh họa:

~~~text
PERMIT vendor.read.field(displayName)
  IF authenticated(subject)
  AND activeMembership(subject, vendor.tenantId)
  AND roleGrants(subject, vendor.tenantId, vendor.read)

PERMIT vendor.read.field(contactEmail)
  IF điều kiện vendor.read nói trên
  AND (vendor.ownerId == subject.id OR financeRole(subject, vendor.tenantId))

PERMIT vendor.read.field(taxId)
  IF điều kiện vendor.read nói trên
  AND financeRole(subject, vendor.tenantId)
  AND verifiedPurpose(context, "vendor-compliance")
  AND validReviewCase(context, vendor)

PERMIT vendor.read.field(riskNote)
  IF điều kiện vendor.read nói trên
  AND auditorRole(subject, vendor.tenantId)
  AND validAssignedAuditCase(subject, vendor, context)

PERMIT vendor.bankAccount.reveal
  IF active finance role đúng tenant
  AND verifiedPurpose(context, "payout-verify")
  AND validReviewCase(context, vendor)
  AND freshStepUp(subject, context)
  AND các obligations bắt buộc được thực hiện

OTHERWISE: không tiết lộ field.
~~~

Các ràng buộc **authentication, membership active và tenant isolation** phải được áp cho **mọi** nhánh Permit. Không viết biểu thức OR khiến `auditorRole` bỏ qua tenant hoặc khiến user có `taxId` của vendor khác chỉ vì có role finance.

### Context có nguồn tin cậy

| Thuộc tính | Nguồn nên dùng | Không được tin |
| --- | --- | --- |
| `subject.id` | Session/token đã xác minh | `userId` trong request body |
| `membership.role/status` | Kho membership theo tenant | `role=finance` do client gửi |
| `vendor.tenantId/ownerId` | Database/resource repository | `tenantId`, `ownerId` do browser khai |
| `context.verifiedPurpose` | Quy trình nghiệp vụ server xác nhận theo hợp đồng | Header `X-Purpose: payout-verify` không kiểm chứng |
| `context.validReviewCase` | Case/workflow service với actor, object, tenant, hiệu lực | Chuỗi `caseId` bất kỳ do client gửi |
| `context.stepUpVerified` | Authentication service xác nhận challenge còn hạn | Checkbox “đã xác thực” trên UI |
| `fieldClassification` | Metadata/schema/catalog version đã review | Phân loại do caller tự đặt |

**Có reason/mục đích tự khai không đủ:** user có thể ghi “kiểm toán” vào form. Nếu chính sách yêu cầu một case được phê duyệt, hệ thống phải tra cứu case thật, đúng actor, đúng resource/tenant và còn hiệu lực.

## 6. Nghĩa vụ (obligations) và cách xử lý Deny

PDP có thể trả:

- **Permit** với tập field được phép và nghĩa vụ như `mask`, `audit`, `require-step-up`.
- **Deny** đối với một field.
- **NotApplicable** khi không có policy cho field/action.
- **Indeterminate** khi thiếu dữ liệu hoặc xảy ra lỗi đánh giá.

**PEP chỉ được trả field nếu nhận được Permit cuối cùng đáng tin cho field ấy và đáp ứng obligations.** Nếu policy yêu cầu masking, không được bỏ masking chỉ vì client biết tên field. Nếu policy yêu cầu audit trước khi reveal, thất bại ghi audit phải được xử lý theo hướng không tiết lộ.

### Hai kiểu thất bại cần phân biệt

| Tình huống | Hành vi đề xuất | Lý do |
| --- | --- | --- |
| User không có permission xem `riskNote` | Bỏ field trong view được phép hoặc từ chối reveal riêng | Đây là Deny theo policy |
| PIP không xác minh được role/case | Không trả `riskNote`/`bankAccount` | Không có căn cứ Permit đáng tin |
| PDP unavailable khi quyết định toàn response phụ thuộc policy | Chặn response hoặc dùng chế độ giảm quyền **được định nghĩa sẵn** | Không tự suy đoán các field được phép |
| Client yêu cầu reveal sau step-up thất bại | Không trả giá trị, có thể hướng dẫn challenge | Step-up chưa được đáp ứng |
| Obligation mask/audit chưa thực hiện | Không tiết lộ dữ liệu yêu cầu obligation | Permit chưa đủ điều kiện thực thi |
| Tài nguyên bị chuyển tenant hoặc quyền bị thu hồi | Tái đánh giá hoặc chặn theo chính sách độ mới | Không tái dùng quyết định stale |

Đối với endpoint bản ghi tổng hợp, có thể thiết kế **partial projection**: vẫn trả `displayName` nếu field đó có Permit riêng, đồng thời bỏ `taxId`/`riskNote` khi Deny. Tuy nhiên, nếu **không xác minh được membership/tenant căn bản**, không được dùng partial projection như lối tắt cho người chưa được xác thực hoặc resource ngoài quyền.

### “Ẩn” field và “gửi null” không hoàn toàn giống nhau

Hai payload:

~~~json
{ "displayName": "Công ty Sao Bắc" }
~~~

và:

~~~json
{ "displayName": "Công ty Sao Bắc", "riskNote": null }
~~~

có thể có ngữ nghĩa khác. Trả `null` có thể tiết lộ rằng một field nhạy cảm tồn tại nhưng không có giá trị, hoặc làm client hiểu sai “không có dữ liệu” với “không được xem”. Với dữ liệu bị Deny, một thiết kế phổ biến là **không đưa khóa đó vào response**; nếu API phải có schema cố định, cần quy ước biểu diễn riêng không tiết lộ chi tiết trái quyền và kiểm thử khả năng suy luận.

## 7. Luồng đọc field nhạy cảm tại server

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as API / PEP
    participant R as Resource DB
    participant I as Membership / Case PIP
    participant D as PDP
    C->>E: GET /vendors/V-101
    E->>E: Authenticate actor + map action
    E->>R: Resolve V-101 với tenant thật
    R-->>E: Metadata resource, field classification
    E->>I: Load role + purpose/case đáng tin
    I-->>E: Membership/context đã xác minh
    E->>D: Quyền xem object và từng field
    D-->>E: Final decisions + obligations
    alt Được đọc một số field
        E->>E: Build DTO allowlist, mask/audit
        E-->>C: Chỉ field được Permit
    else Không có Permit cho object
        E-->>C: 403/404/503 phù hợp, không tiết lộ
    end
~~~

Điểm quan trọng là **PEP xây dựng response từ tập field được cho phép**, thay vì serialize toàn bộ object rồi hy vọng UI không hiển thị trường nhạy cảm.

### Thiết kế an toàn: DTO/projection allowlist

~~~ts
// KHÔNG AN TOÀN: trả tất cả thuộc tính từ entity nội bộ.
function unsafeVendorResponse(entity: any) {
  return { ...entity };
}

// CŨNG KHÔNG ĐỦ: ẩn ở browser, dữ liệu vẫn có trong Network tab.
const vendor = await api.getVendor(id);
if (!canViewAccount) hideAccountInUi(vendor.bankAccount);
~~~

Response nên được tạo theo **schema bên ngoài có chủ đích**. Khi database thêm một field mới như `paymentToken`, field đó **không tự xuất hiện** trong API response.

## 8. TypeScript: field-level read policy và projection

Ví dụ dùng model vendor, role, tenant và context đã được xác minh. Các type và hàm là mẫu để học, không phải bộ thư viện sản xuất có sẵn.

~~~ts
type Role = "viewer" | "editor" | "finance" | "auditor";

type Actor = {
  id: string;
  authenticated: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
};

type Vendor = {
  id: string;
  tenantId: string;
  ownerId: string;
  status: "draft" | "active" | "archived";
  displayName: string;
  contactEmail: string | null;
  taxId: string | null;
  bankAccountCiphertext: string | null;
  bankAccountLast4: string | null;
  riskNote: string | null;
  version: number;
};

type ReadableField =
  | "displayName"
  | "contactEmail"
  | "taxId"
  | "bankAccountLast4"
  | "riskNote";

type VerifiedContext = {
  purpose: "general" | "vendor-compliance" | "payout-review" | "audit";
  validReviewCase: boolean;
  validAssignedAuditCase: boolean;
  stepUpVerified: boolean;
};

type ReadInput = {
  actor: Actor;
  membership: Membership | null;
  vendor: Vendor;
  context: VerifiedContext;
};

function activeInResourceTenant(input: ReadInput): boolean {
  const { actor, membership, vendor } = input;
  return actor.authenticated &&
    membership !== null &&
    membership.userId === actor.id &&
    membership.tenantId === vendor.tenantId &&
    membership.status === "active";
}

function canReadField(input: ReadInput, field: ReadableField): boolean {
  if (!activeInResourceTenant(input)) return false;
  const { actor, membership, vendor, context } = input;
  // TypeScript biết membership không null ở nhánh sau guard,
  // nhưng trong dự án có thể dùng explicit local guard riêng.
  const role = membership!.role;

  switch (field) {
    case "displayName":
      return true; // Policy ví dụ: thành viên active được đọc.
    case "contactEmail":
      return vendor.ownerId === actor.id || role === "finance";
    case "taxId":
      return role === "finance" &&
        context.purpose === "vendor-compliance" &&
        context.validReviewCase;
    case "bankAccountLast4":
      return role === "finance" &&
        context.purpose === "payout-review" &&
        context.validReviewCase;
    case "riskNote":
      return role === "auditor" &&
        context.purpose === "audit" &&
        context.validAssignedAuditCase;
  }
}

type VendorView = {
  id: string;
  displayName?: string;
  contactEmail?: string | null;
  taxId?: string | null;
  bankAccountLast4?: string | null;
  riskNote?: string | null;
};

function toAuthorizedVendorView(input: ReadInput): VendorView | null {
  if (!activeInResourceTenant(input)) return null;

  const { vendor } = input;
  const view: VendorView = { id: vendor.id };
  if (canReadField(input, "displayName")) {
    view.displayName = vendor.displayName;
  }
  if (canReadField(input, "contactEmail")) {
    view.contactEmail = vendor.contactEmail;
  }
  if (canReadField(input, "taxId")) {
    view.taxId = vendor.taxId;
  }
  if (canReadField(input, "bankAccountLast4")) {
    view.bankAccountLast4 = vendor.bankAccountLast4;
  }
  if (canReadField(input, "riskNote")) {
    view.riskNote = vendor.riskNote;
  }
  // Không bao giờ đưa bankAccountCiphertext vào JSON mặc định.
  return view;
}
~~~

### Vì sao code trên an toàn hơn spread object?

1. Mỗi field đưa vào payload đều được liệt kê rõ.
2. Các field không được Permit **không xuất hiện** như key.
3. `bankAccountCiphertext` không có đường đi vào response mặc định.
4. Khi data model thêm field mới, DTO **không tự mở rộng**.
5. Mỗi nhánh có thể gắn với một test chính sách độc lập.

**Giới hạn quan trọng:** code giả định actor, membership, vendor và context đã được **xác thực, nạp đúng tenant và validate runtime**. TypeScript type không phải ranh giới an ninh đối với JSON không đáng tin. Việc trả `id` cũng chỉ hợp lệ vì hàm đã kiểm tenant/membership; nếu chính sách object-level chặt hơn, phải kiểm object trước và chỉ trả ID khi được Permit.

Ngoài ra, role `finance` không tự có toàn bộ dữ liệu: `taxId` và `bankAccountLast4` còn yêu cầu **purpose/case** phù hợp. Điều kiện `validReviewCase` phải được PIP xác nhận đúng vendor/actor/tenant và còn hiệu lực, không được lấy từ cờ do client gửi.

### Kết quả mẫu cho cùng vendor

Giả sử `V-101` thuộc `T-A`, owner Minh, dữ liệu có đủ các trường. Cùng một nguồn record:

~~~json
{
  "id": "V-101",
  "displayName": "Công ty Sao Bắc",
  "contactEmail": "contact@example.test"
}
~~~

Đây có thể là view cho Minh là owner nhưng **không có** quyền đọc `taxId`, `bankAccountLast4` hay `riskNote`.

~~~json
{
  "id": "V-101",
  "displayName": "Công ty Sao Bắc",
  "contactEmail": "contact@example.test",
  "taxId": "TAX-DEMO-42"
}
~~~

Đây có thể là view cho finance với case thẩm định hợp lệ và purpose `vendor-compliance`. **Không được suy** rằng finance cũng được thấy `riskNote`; đó là một policy khác.

## 9. Full reveal: action riêng cho dữ liệu rất nhạy cảm

Đôi khi công việc đòi xem **số tài khoản thanh toán đầy đủ**. Không nên thêm trường này vào `GET /vendors/:id` chung và ẩn nó bằng CSS; nên có **command/reveal endpoint riêng** với điều kiện chặt.

~~~text
POST /vendors/V-101/bank-account/reveal
action = vendor.bankAccount.reveal

Yêu cầu:
  actor đã xác thực;
  finance role active tại tenant của vendor;
  case kiểm tra chi trả hợp lệ, gắn đúng vendor/actor/tenant;
  purpose đã được server xác minh là payout-verify;
  step-up còn hạn;
  chính sách audit/approval được đáp ứng;
  response không được cache công khai.
~~~

### Quy trình đề xuất

~~~mermaid
flowchart TD
    A["Yêu cầu reveal bankAccount"] --> B["Xác thực actor và session"]
    B --> C["Resolve vendor + tenant thật"]
    C --> D["PIP: finance role, case, purpose, step-up"]
    D --> E{"PDP final Permit?"}
    E -->|Không| F["Không giải mã/không tiết lộ; audit"]
    E -->|Có| G["Thực hiện obligations bắt buộc"]
    G --> H{"Obligations đạt?"}
    H -->|Không| F
    H -->|Có| I["Giải mã có kiểm soát, trả tối thiểu"]
    I --> J["No-store, audit execution, zeroize theo khả năng"]
~~~

**Giải mã chỉ nên diễn ra sau khi đã xác minh quyền tiết lộ**. Bằng chứng step-up cần đúng session/actor và còn thời hạn; dịch vụ quản lý khóa (KMS) nên chỉ cho workload được ủy quyền sử dụng khóa, với audit. Những kiểm soát này bổ sung field-level policy chứ không thay thế.

### Skeleton TypeScript cho reveal

~~~ts
async function revealBankAccount(request: Request, vendorId: string) {
  // Ví dụ giả định: auth/db/pip/pdp/audit/crypto/response
  // là các thành phần của hệ thống thật, không phải SDK mặc định.
  const actor = await requireAuthenticatedActor(request);
  const vendor = await db.findVendorById(vendorId);
  if (!vendor) return notFound();

  const membership = await db.findMembership(actor.id, vendor.tenantId);
  const verifiedContext = await pip.loadVerifiedRevealContext({
    actorId: actor.id,
    tenantId: vendor.tenantId,
    vendorId: vendor.id,
    sessionId: actor.sessionId
  });

  const decision = await pdp.evaluate({
    subjectId: actor.id,
    action: "vendor.bankAccount.reveal",
    resourceId: vendor.id,
    tenantId: vendor.tenantId,
    membership,
    context: verifiedContext
  });

  if (!isTrustedFinalPermit(decision, {
    subjectId: actor.id,
    action: "vendor.bankAccount.reveal",
    resourceId: vendor.id,
    tenantId: vendor.tenantId
  })) {
    return forbiddenOrUnavailable(decision);
  }

  // Ví dụ: audit là obligation bắt buộc trước tiết lộ.
  await auditMandatoryReveal({
    actorId: actor.id,
    vendorId: vendor.id,
    tenantId: vendor.tenantId,
    policyId: decision.policyId
  });

  // Chỉ adapter được ủy quyền có thể giải mã giá trị.
  const account = await cryptoService.decryptVendorAccount(vendor.id);
  return sensitiveJson(
    { bankAccount: account },
    { cacheControl: "no-store" }
  );
}
~~~

**Mẫu trên là sơ đồ luồng, không phải code production chạy độc lập.** Phải xử lý exception từ PIP/PDP/audit/crypto theo hướng **không tiết lộ khi thiếu Permit**, kiểm tra nguồn và scope quyết định, freshness, obligations và dữ liệu mã hóa. Phải xác định ranh giới transaction/thời điểm audit: ghi “đã yêu cầu reveal” chưa chắc chứng minh response đã đến client; khi lỗi transport không rõ trạng thái, cần log đủ để đối soát mà không ghi giá trị bí mật.

### HTTP cache, CDN và trình duyệt

Trả `Cache-Control: no-store` giúp hạn chế lưu cache bởi các thành phần tuân thủ, nhưng **không ngăn người đã được Permit chụp màn hình hoặc sao chép dữ liệu**. Với dữ liệu nhạy cảm nên rà soát thêm CDN, reverse proxy, logging APM, instrumentation, browser history và nội dung lỗi. Mã hóa TLS bảo vệ dữ liệu trên đường truyền, **không tự quyết định ai được xem**.

## 10. Field-level write: chặn mass assignment

Đọc trái quyền là một rủi ro, nhưng **ghi field trái quyền** cũng có thể phá vỡ logic ứng dụng.

Giả sử API cho editor sửa tên nhà cung cấp:

~~~json
{
  "displayName": "Tên mới",
  "ownerId": "user-attacker",
  "tenantId": "T-B",
  "bankAccount": "ACCOUNT-ATTACKER",
  "status": "active"
}
~~~

Nếu handler gọi `db.update({ data: request.body })`, user có thể đổi owner, tenant, thông tin thanh toán hoặc trạng thái dù chỉ được quyền sửa `displayName`. Đây là **mass assignment / over-posting**.

### Validation dựa trên allowlist

~~~ts
type VendorContentPatch = {
  displayName?: string;
  contactEmail?: string | null;
};

const ALLOWED_PATCH_KEYS = new Set([
  "displayName",
  "contactEmail"
]);

function validateVendorContentPatch(body: unknown): VendorContentPatch {
  if (typeof body !== "object" || body === null ||
      Array.isArray(body)) {
    throw new Error("INVALID_PATCH");
  }

  const data = body as Record<string, unknown>;
  const keys = Object.keys(data);
  if (keys.length === 0) throw new Error("EMPTY_PATCH");
  if (keys.some(key => !ALLOWED_PATCH_KEYS.has(key))) {
    // Từ chối field không được phép, không âm thầm ghi.
    throw new Error("UNSUPPORTED_FIELD");
  }

  const patch: VendorContentPatch = {};

  if (Object.prototype.hasOwnProperty.call(data, "displayName")) {
    if (typeof data.displayName !== "string" ||
        data.displayName.trim().length === 0 ||
        data.displayName.length > 200) {
      throw new Error("INVALID_DISPLAY_NAME");
    }
    patch.displayName = data.displayName.trim();
  }

  if (Object.prototype.hasOwnProperty.call(data, "contactEmail")) {
    const email = data.contactEmail;
    if (email !== null &&
        (typeof email !== "string" || email.length > 320)) {
      throw new Error("INVALID_CONTACT_EMAIL");
    }
    // Production cần validation email theo yêu cầu nghiệp vụ.
    patch.contactEmail = email as string | null;
  }

  return patch;
}
~~~

**Allowlist trường** và **quyền thực hiện action** là hai kiểm soát khác nhau. Đoạn validation ngăn chỉnh `ownerId` hoặc `bankAccount` qua endpoint patch chung, nhưng chưa xác minh actor là editor hay owner. Handler phải làm cả hai.

### Một handler PATCH có kiểm soát

~~~ts
async function patchVendor(request: Request, vendorId: string) {
  const actor = await requireAuthenticatedActor(request);
  const vendor = await db.findVendorById(vendorId);
  if (!vendor) return notFound();

  const membership = await db.findMembership(
    actor.id,
    vendor.tenantId // Lấy từ resource thật.
  );

  const canEdit = membership !== null &&
    membership.userId === actor.id &&
    membership.tenantId === vendor.tenantId &&
    membership.status === "active" &&
    membership.role === "editor" &&
    vendor.ownerId === actor.id &&
    vendor.status === "draft";

  if (!canEdit) return forbidden();

  const patch = validateVendorContentPatch(await request.json());
  const updated = await db.updateVendorContentIfAuthorized({
    id: vendor.id,
    verifiedTenantId: vendor.tenantId,
    actorId: actor.id,
    expectedVersion: vendor.version,
    patch
  });
  if (!updated) return conflictOrNotFound();

  // Không trả entity updated thô: DTO đọc vẫn kiểm field-level.
  return ok(await buildAuthorizedVendorView(actor, updated));
}
~~~

Ở đây các hàm `requireAuthenticatedActor`, `db`, `buildAuthorizedVendorView` và response là giao diện minh họa, cần implementation riêng. Code production phải xử lý lỗi PIP/database và audit bắt buộc theo hướng fail closed. Validation kiểu và quyền field-level riêng cho mỗi field vẫn cần thiết nếu về sau cho role khác sửa `contactEmail` nhưng không sửa `displayName`.

### PATCH với `undefined`, `null` và key vắng mặt

Phải định nghĩa ngữ nghĩa rõ:

- **Key vắng mặt:** giữ giá trị cũ.
- **`contactEmail: null`:** xóa email nếu policy và validation cho phép.
- **`displayName: null`:** từ chối nếu tên bắt buộc là string không rỗng.
- **Field bị cấm:** từ chối hoặc bỏ qua theo hợp đồng rõ ràng; không được ghi field đó.

Không tự chuyển mọi giá trị `undefined`/`null` thành giá trị mặc định rồi tạo side effect ngoài yêu cầu.

## 11. SQL: projection khi đọc và điều kiện khi ghi

### Không dùng SELECT * cho response nhạy cảm

~~~sql
-- CÓ RỦI RO nếu toàn bộ hàng được serialize thẳng ra response:
SELECT * FROM vendors WHERE id = :vendor_id;
~~~

Một truy vấn chỉ chọn metadata cần thiết an toàn hơn:

~~~sql
SELECT v.id, v.tenant_id, v.owner_id, v.status,
       v.display_name, v.version
FROM vendors AS v
JOIN tenant_memberships AS m
  ON m.tenant_id = v.tenant_id
 AND m.user_id = :authenticated_subject_id
 AND m.status = 'active'
WHERE v.id = :vendor_id
  AND v.tenant_id = :verified_tenant_id;
~~~

**Truy vấn có scope chưa đủ để cấp quyền field:** nó chỉ giới hạn hàng và lấy field nền. Đối với `contactEmail`, `taxId` hoặc `riskNote`, PEP/PDP phải kiểm tra quyền field tương ứng rồi mới quyết định truy xuất/serialize giá trị. Nếu API dùng một query nhiều field để đánh giá, không được gửi/raw log những field chưa được Permit.

### Conditional UPDATE chống TOCTOU

~~~sql
UPDATE vendors AS v
SET display_name = :validated_display_name,
    version = version + 1
WHERE v.id = :vendor_id
  AND v.tenant_id = :verified_tenant_id
  AND v.owner_id = :authenticated_actor_id
  AND v.status = 'draft'
  AND v.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.user_id = :authenticated_actor_id
      AND m.tenant_id = v.tenant_id
      AND m.role = 'editor'
      AND m.status = 'active'
  )
RETURNING v.id, v.version;
~~~

Câu lệnh minh họa chỉ sửa **`display_name`**. Nếu muốn sửa `contact_email`, phải thêm cột đó theo allowlist và policy, không thêm `owner_id`/`tenant_id`/`bank_account`. Nếu UPDATE trả **0 hàng**, không được báo đã sửa thành công.

**Race condition:** owner, status, membership hoặc chính sách field có thể đổi sau khi đánh giá nhưng trước khi commit. SQL với version và điều kiện giúp giảm TOCTOU; với thu hồi membership đồng thời cần xác định isolation/lock hoặc cơ chế nhất quán phù hợp. Quyết định Permit trước đó không phải giấy phép vĩnh viễn để ghi.

### DB-level protection là phòng thủ bổ sung

Có thể kết hợp:

- **Row-Level Security (RLS):** hạn chế hàng theo tenant/subject.
- **Column privilege / view:** chỉ cho một vai trò DB được SELECT những cột cần thiết.
- **Stored procedure hoặc command API:** thực hiện action nhạy cảm qua lối đi có kiểm soát.
- **Mã hóa theo cột:** giảm lộ dữ liệu khi backup/storage bị xem trái quyền.
- **Audit database:** hỗ trợ truy vết việc truy vấn/đổi trường nhạy cảm.

Những cơ chế này không tự hiểu toàn bộ **role nghiệp vụ, mục đích, case, step-up** và obligations ở ứng dụng. Đặc biệt, service account được quyền SELECT một cột trong DB **không có nghĩa mọi user gọi service đều có quyền xem cột ấy**.

## 12. Mã hóa, hashing, tokenization và masking khác field authorization

| Cơ chế | Bảo vệ gì? | Không thay thế được điều gì? |
| --- | --- | --- |
| **Encryption at rest** | Giảm rủi ro khi file/backup/storage bị lộ | API vẫn có thể giải mã rồi trả cho người không có quyền |
| **Encryption in transit (TLS)** | Bảo vệ kênh truyền khi thiết lập đúng | Không tự kiểm role/owner/field |
| **Hashing một chiều** | Phù hợp một số giá trị chỉ cần kiểm tra đối chiếu | Không dùng nếu nghiệp vụ phải khôi phục số tài khoản đầy đủ |
| **Tokenization** | Thay giá trị thật bằng token, hạn chế nơi lưu dữ liệu gốc | Dịch vụ giải token vẫn cần authorization |
| **Masking/redaction** | Giới hạn phần dữ liệu người nhận nhìn thấy | Không bảo vệ nếu server đã gửi full value xuống client |
| **Field-level authorization** | Quyết định ai được đọc/sửa field nào, khi nào | Không tự mã hóa khi lưu hoặc truyền |
| **Data minimization** | Giảm lượng dữ liệu thu thập/trả ra | Vẫn phải kiểm quyền với dữ liệu còn lại |

Vì thế, **“dữ liệu đã mã hóa” không phải lý do để bỏ qua field-level check**. Nếu endpoint decrypt và serialize giá trị, người dùng không có quyền vẫn có thể thấy plaintext.

### Key management và phân tách nhiệm vụ

Với field rất nhạy cảm, quyền dùng KMS/decrypt nên được giới hạn theo workload và operation. Mô hình hai lớp:

1. PEP/PDP xác nhận **quyền nghiệp vụ** đối với actor, action, field, resource và context.
2. Workload được ủy quyền mới có quyền **giải mã kỹ thuật** trong phạm vi tối thiểu để hoàn thành action.

Nếu kẻ tấn công lạm dụng một service account rộng quyền, lớp KMS/DB và audit giúp giảm tác động nhưng không cứu được một API cố ý trả giá trị cho caller trái quyền.

## 13. Rò field qua các đường không hiển nhiên

### 13.1. List, search, autocomplete và count

Một endpoint `GET /vendors` có thể không trả `taxId` trực tiếp nhưng hỗ trợ filter `?taxId=...` hoặc sort theo `riskNote`. Cách phản hồi có thể cho attacker **suy luận dữ liệu nhạy cảm**.

| Bề mặt | Cách rò có thể xảy ra | Kiểm soát |
| --- | --- | --- |
| Filter | Tìm vendor theo số tài khoản, suy ra tài khoản có tồn tại | Chỉ cho filter trên field được phép hoặc kênh tra cứu đặc biệt |
| Sort | Thứ tự kết quả làm lộ giá trị/rank của field nhạy cảm | Giới hạn sort key theo policy |
| Count/aggregate | Đếm bản ghi thỏa điều kiện sensitive | Scope kết quả và hạn chế aggregate |
| Error | Exception chứa giá trị field hoặc SQL params | Redact lỗi và log theo chính sách |
| Pagination | Đếm trước lọc làm lộ số bản ghi ngoài scope | Filter theo quyền trước count/page |
| Preview/search snippet | Trích đoạn chứa `riskNote` hoặc `taxId` | Áp field-level policy cho snippet |

Một filter chỉ nên xuất hiện trong truy vấn người dùng khi **người dùng có quyền dùng thông tin của field đó theo mục đích đã định**. Không được nghĩ “không trả field thì không thể lộ field”.

### 13.2. GraphQL và nested resolver

~~~graphql
query {
  vendor(id: "V-101") {
    id
    displayName
    bankAccount
    audit {
      riskNote
    }
  }
}
~~~

Nếu schema expose `bankAccount` hoặc `riskNote`, mỗi **field resolver** phải enforce quyền, không chỉ kiểm tra `vendor` ở root. GraphQL introspection hoặc tên field không nhất thiết là bí mật; nguy cơ là resolver trả giá trị vì cho rằng parent đã được Permit.

Một thiết kế có thể **không đưa field reveal cực nhạy cảm vào schema query chung**, thay bằng mutation/command chuyên biệt có step-up, audit và policy. Nếu dùng GraphQL directives như `@auth`, phải bảo đảm middleware áp dụng cho nested resolver, fragments, aliases và batch, không chỉ một đường code.

### 13.3. JSON serialization, ORM, GraphQL DataLoader

- Không trả entity ORM nguyên vẹn hoặc gọi `JSON.stringify(dbRecord)` trên object chứa secret.
- Không dùng `...record` rồi xóa một số field theo blacklist dễ bỏ sót field mới.
- Cache DataLoader hoặc object response theo **tenant/subject/field scope/policy version** khi dữ liệu phụ thuộc quyền; tránh cache object đã lộ full field rồi tái sử dụng cho viewer.
- Kiểm tra serializer tự động có thể thêm nested property hoặc metadata không mong muốn.

### 13.4. Export, CSV/PDF và background job

File báo cáo là **một đường xuất dữ liệu**. User có quyền đọc danh sách vendor chưa chắc được export `taxId`, `bankAccount` hoặc `riskNote`.

Đối với job export:

1. API kiểm function `vendor.export` và phạm vi object.
2. Manifest export có **danh sách cột được phép**, actor/effective subject, tenant, purpose, policy version và thời hạn.
3. Worker không dùng quyền kỹ thuật rộng để thêm cột; nếu cần tái đánh giá quyền khi chạy, làm rõ chính sách.
4. File lưu ở bucket/kho có ACL, TTL, ký URL ngắn hạn; endpoint tải file cũng kiểm quyền.
5. Header CSV/metadata, tên file, preview, logs và các bản sao tạm **không được chứa secret trái quyền**.

CSV formula injection là rủi ro riêng khi xuất dữ liệu do người dùng nhập; cần escape phù hợp, nhưng **escape CSV không thay thế authorization cột**.

### 13.5. Audit, telemetry, crash report và log

Log request/response body toàn phần có thể làm lộ dữ liệu ngay cả khi API response chuẩn đã được mask. Hãy dùng **structured audit**:

~~~json
{
  "event": "authorization.field_read",
  "requestId": "req-501",
  "actorId": "user-lan",
  "action": "vendor.bankAccount.reveal",
  "resourceId": "V-101",
  "tenantId": "T-A",
  "fieldId": "bankAccount",
  "decision": "Deny",
  "reasonCode": "STEP_UP_REQUIRED",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

Lưu **tên field và quyết định**, không lưu **giá trị bankAccount**. Với delegation/impersonation, cần ghi actor thực và effective subject riêng. Reason nội bộ như thiếu role/case không nhất thiết phải gửi ra client vì có thể lộ existence hoặc phân loại của tài nguyên.

## 14. Đổi quyền đọc một field theo thời gian

Quyền field-level có thể thay đổi khi:

- user chuyển role hoặc membership bị suspended;
- vendor đổi owner/tenant theo quy trình hợp lệ;
- case kiểm toán hoàn tất, purpose không còn hợp lệ;
- phiên step-up hết hạn;
- classification của field/resource được nâng cấp;
- policy version mới hạn chế khả năng reveal;
- một export job đang chạy hoặc signed URL đã phát hành.

**Permit cache phải có scope đúng**: actor, action, resource, tenant, field, context liên quan và policy version. Không dùng Permit đã cache cho `displayName` để đọc `bankAccount`. Với các action tiết lộ nhạy cảm, cân nhắc yêu cầu quyết định mới và không cache plaintext ở tầng phản hồi.

### Thay đổi schema phải được xem là thay đổi bảo mật

Khi developer thêm một field `bankRoutingNumber` vào entity, cần:

1. Phân loại và xác định data owner.
2. Quyết định field có nằm trong API nào không.
3. Gán policy read/write/mask/obligation.
4. Thêm test positive và negative.
5. Kiểm tra migration, cache, export, DataLoader và logging.
6. Chỉ triển khai khi **không có default exposure** qua serializer tự động.

Một catalog field được review giúp tránh việc thêm field mới làm mở rộng quyền của tất cả người dùng đang có permission `vendor.read`.

## 15. Ma trận kiểm thử field-level authorization

### Dữ liệu mẫu

- `V-101` thuộc `T-A`, owner Minh, status `draft`; có các field `displayName`, `contactEmail`, `taxId`, `bankAccountLast4`, `riskNote` và giá trị bank account mã hóa.
- Minh: editor active của `T-A`, owner `V-101`.
- Lan: finance active của `T-A`; có case `C-7` hợp lệ cho `V-101`.
- Hòa: auditor active của `T-A`; có audit case `A-3` được phân công.
- Bình: viewer active tại `T-A`.
- Hoa: finance active tại `T-B`, **không** có membership ở `T-A`.

| Request / context | Kết quả mong đợi | Điều phải chứng minh |
| --- | --- | --- |
| Bình đọc `V-101` | Chỉ các field được cấp, ví dụ `displayName` | Không có `taxId`/`riskNote`/full account trong JSON |
| Minh đọc `V-101` | `displayName`, `contactEmail` | Owner không tự xem mọi field |
| Lan đọc `taxId` với purpose compliance và case `C-7` | Permit | Case đúng actor/vendor/tenant và còn hạn |
| Lan đọc `taxId` với purpose general | Deny field | Role finance chưa đủ nếu thiếu mục đích |
| Lan xem `bankAccountLast4` trong payout-review hợp lệ | Permit dạng rút gọn | Không suy ra full reveal |
| Lan reveal `bankAccount` nhưng chưa step-up | Deny/challenge | Không giải mã hay gửi full value |
| Lan reveal với case, purpose, step-up hợp lệ | Có thể Permit | Obligations audit và chính sách cuối cùng |
| Hòa đọc `riskNote` với case `A-3` | Permit | Auditor có phân công hợp lệ |
| Hòa đọc `riskNote` khi case hết hạn | Deny field | Không dùng grant cũ |
| Minh đọc `riskNote` dù là owner | Deny field | Ownership không tự vượt policy auditor |
| Hoa ở `T-B` đọc field của `V-101` | Deny | Tenant isolation áp trước cả field |
| Bình gửi PATCH `bankAccount` | Deny và không cập nhật | Mass assignment không cho phép |
| Minh PATCH `displayName` khi vendor draft | Permit nếu các điều kiện ghi còn đúng | Chỉ field allowlist được cập nhật |
| Minh PATCH `ownerId` / `tenantId` | Từ chối | Không thay quan hệ quyền qua PATCH |
| PIP timeout khi kiểm case | Không tiết lộ field phụ thuộc case | Không có evidence đáng tin |
| PDP trả Permit cho field khác | Không dùng kết quả sai scope | Binding action/resource/field phải đúng |
| Policy đổi sau khi export job được tạo | Theo rule freshness đã định | Không xuất thêm field sau khi bị thu hồi |

### Unit test TypeScript với `node:test`

Giả định import các type và hàm ở mục 8 cùng policy test, ví dụ:

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const actor: Actor = { id: "minh", authenticated: true };
const editor: Membership = {
  userId: "minh",
  tenantId: "T-A",
  role: "editor",
  status: "active"
};
const vendor: Vendor = {
  id: "V-101",
  tenantId: "T-A",
  ownerId: "minh",
  status: "draft",
  displayName: "Công ty Sao Bắc",
  contactEmail: "contact@example.test",
  taxId: "TAX-DEMO-42",
  bankAccountCiphertext: "ENCRYPTED-DEMO-VALUE",
  bankAccountLast4: "1234",
  riskNote: "Internal audit review",
  version: 1
};
const basicContext: VerifiedContext = {
  purpose: "general",
  validReviewCase: false,
  validAssignedAuditCase: false,
  stepUpVerified: false
};

function view(
  overrides: Partial<ReadInput> = {}
): VendorView | null {
  return toAuthorizedVendorView({
    actor,
    membership: editor,
    vendor,
    context: basicContext,
    ...overrides
  });
}

test("editor owner chỉ thấy field được Permit", () => {
  const result = view();
  assert.deepEqual(Object.keys(result!).sort(),
    ["id", "displayName", "contactEmail"].sort());
  assert.equal("riskNote" in result!, false);
  assert.equal("bankAccountCiphertext" in result!, false);
});

test("role finance với purpose/case hợp lệ mới đọc taxId", () => {
  const result = view({
    membership: { ...editor, role: "finance" },
    context: {
      ...basicContext,
      purpose: "vendor-compliance",
      validReviewCase: true
    }
  });
  assert.equal(result?.taxId, "TAX-DEMO-42");
  assert.equal("bankAccountLast4" in result!, false);
  assert.equal("riskNote" in result!, false);
});

test("sai tenant hoặc membership suspended không có view", () => {
  assert.equal(view({
    membership: { ...editor, tenantId: "T-B" }
  }), null);
  assert.equal(view({
    membership: { ...editor, status: "suspended" }
  }), null);
});

test("auditor không có case không thấy riskNote", () => {
  const result = view({
    membership: { ...editor, role: "auditor" },
    context: { ...basicContext, purpose: "audit" }
  });
  assert.equal("riskNote" in result!, false);
});

test("PATCH từ chối field owner, bankAccount, tenant", () => {
  for (const key of ["ownerId", "bankAccount", "tenantId"]) {
    assert.throws(() =>
      validateVendorContentPatch({ [key]: "attacker-value" })
    );
  }
});
~~~

### Integration test cần kiểm những gì?

Unit test chỉ chứng minh policy/projection tại chỗ; cần test qua API/service thật:

1. **HTTP response body:** tìm cả tên key lẫn giá trị bí mật, không chỉ so mã 403/200.
2. **Database:** bản ghi không bị đổi field bị cấm khi PATCH lẫn field hợp lệ và field trái quyền.
3. **GraphQL:** resolver nested, alias/fragment không bypass quyền field.
4. **List/search/filter/count:** không trả hoặc suy ra field/đối tượng trái quyền.
5. **Cache/CDN/DataLoader:** request của finance không làm viewer nhìn thấy response đã mở rộng.
6. **Logs/traces/errors:** không chứa plaintext của field bị Deny hoặc giá trị nhạy cảm dư thừa.
7. **Exports/file:** manifest cột chỉ chứa field được cấp; URL tải kiểm quyền và hết hạn.
8. **Concurrency:** thu hồi role, case, owner hoặc đổi status giữa Permit và commit.
9. **Fault injection:** timeout PIP/PDP/KMS/audit, malformed decision, binding sai action/field.
10. **Serialization regression:** thêm field mới vào entity không làm nó xuất hiện tự động trong response.

**Bất biến kiểm thử:** Không có Permit cuối cùng đúng **actor + action + resource + tenant + field + context** thì **không đọc, không ghi và không tiết lộ** field đó qua bất kỳ đường nào.

## 16. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Được đọc vendor nghĩa là đọc mọi cột | Lộ `bankAccount`, `riskNote` | Policy từng field/field set |
| Chỉ ẩn field ở UI | Trình duyệt vẫn nhận plaintext | Projection ở server |
| Trả `{ ...entity }` cho API | Field mới tự lộ khi thêm schema | Response DTO allowlist |
| Dùng blacklist xóa `password` nhưng quên `taxId` | Bỏ sót field nhạy cảm | Default deny, phân loại và allowlist |
| Role finance ở tenant khác | Cross-tenant disclosure | Kiểm membership theo tenant resource |
| Owner được đọc mọi field | Bỏ qua giới hạn nghiệp vụ, compliance | Kết hợp owner với permission/ABAC |
| “Đã mã hóa trong DB” là đủ | API giải mã và trả trái quyền | Authorization trước decrypt/reveal |
| Client gửi `purpose=compliance` là được | Giả mạo mục đích | Xác minh case/purpose tại server |
| `canUpdateVendor` cho đổi cả owner | Mass assignment và privilege escalation | Allowlist field + action transfer riêng |
| Đọc field qua GraphQL nested không kiểm | Rò dữ liệu đường phụ | Resolver/PEP dùng policy chung |
| Cache response finance dùng cho viewer | Cross-user field leakage | Cache theo quyền/scope, hạn chế cache secret |
| Log toàn bộ request/response | Secret rò qua telemetry | Redaction và structured audit |
| Cho export `SELECT *` | Lộ hàng loạt cột | Column manifest và field-level policy |
| Mặc định Permit khi policy unknown/PIP lỗi | Fail-open | Explicit allow, fail closed |
| Chỉ test mã HTTP | Side effect hoặc body vẫn lộ | Kiểm DB, payload, log, queue, file |

## 17. Bài tập thiết kế chính sách sensitive field

Một ứng dụng nhân sự có:

- `employee.displayName`, `department`: thông tin cần hiển thị cho nhân viên cùng doanh nghiệp.
- `employee.personalEmail`, `homeAddress`: thông tin cá nhân cần hạn chế đọc.
- `employee.salary`: thông tin tài chính rất nhạy cảm.
- `employee.bankAccount`: tài khoản nhận lương, thay đổi cần quy trình kiểm soát.
- `employee.managerId`, `tenantId`: dữ liệu quan hệ có ảnh hưởng tới phân quyền.

Role:

- `employee`: xem hồ sơ của chính mình theo phạm vi chính sách.
- `manager`: xem dữ liệu công việc của thành viên báo cáo trực tiếp, **không tự xem salary**.
- `payroll_officer`: xử lý lương theo tenant và kỳ thanh toán hợp lệ.
- `hr_admin`: quản lý thông tin nhân sự được ủy quyền, không tự sửa bankAccount qua PATCH thông thường.

### Nhiệm vụ

1. Lập bảng field classification, action đọc/ghi và role có thể được xem xét cấp permission.
2. Định nghĩa rule `employee.salary.read` kết hợp role payroll, tenant, kỳ lương và mục đích nghiệp vụ.
3. Vì sao được đọc hồ sơ nhân viên không tự cho phép đọc `salary`?
4. Thiết kế endpoint đổi `bankAccount`: ai được đề xuất, ai xác nhận, cần step-up và audit gì?
5. Trình bày response an toàn khi manager gọi `GET /employees/:id` và không có quyền xem salary.
6. Viết ít nhất tám test âm, trong đó có khác tenant, manager không có quyền payroll, PIP timeout, mass assignment, list export và GraphQL nested field.

### Gợi ý giải pháp

**Policy tham khảo:**

~~~text
PERMIT employee.salary.read
  IF authenticated(subject)
  AND activeMembership(subject, employee.tenantId)
  AND roleGrants(subject, employee.tenantId, employee.salary.read)
  AND role(subject, employee.tenantId) == payroll_officer
  AND activePayrollPeriod(context, employee)
  AND verifiedPurpose(context, "payroll-processing")
  AND các nghĩa vụ audit/step-up theo policy đã đạt.

DEFAULT: không tiết lộ salary.
~~~

Đây chỉ là ví dụ; một sản phẩm có thể cho chính nhân viên đọc lương của họ qua **rule riêng**, không phải tự động cho mọi role employee. Manager có thể thấy `displayName` và `department` khi quan hệ team hợp lệ, nhưng response **không chứa khóa `salary`**, kể cả dạng `null` nếu hợp đồng chọn cách bỏ field khi Deny.

Đổi tài khoản nhận lương nên là action `employee.bankAccount.replace` với xác minh actor, owner/membership, ngân hàng đích, step-up, confirmation/approval khi cần, kiểm toán và bảo vệ chống giao dịch lặp. Không cho `PATCH /employees/:id` chung nhận `bankAccount`, `managerId` hoặc `tenantId`.

Test nên gồm:

- Manager cùng team nhưng không có `salary.read`: không thấy salary.
- Payroll officer có role ở `T-B` gọi hồ sơ `T-A`: Deny.
- Payroll officer thiếu kỳ lương/purpose hợp lệ: Deny.
- Payroll role bị suspended hoặc case hết hạn: Deny.
- Gửi body `salary` hoặc `bankAccount` qua PATCH chung: không cập nhật.
- GraphQL nested `employee.salary` không trả plaintext khi root `employee` được Permit.
- Export CSV không chứa salary khi permission export riêng không được cấp.
- PIP/PDP hoặc audit obligation lỗi: không tiết lộ salary.
- Cache chứa response payroll không dùng lại cho manager.
- Thêm field mới `salaryBonus` không tự xuất hiện trong API.

## 18. Checklist triển khai bảo vệ sensitive field

- [ ] Có danh mục field, phân loại rủi ro đọc/ghi và owner nghiệp vụ chịu trách nhiệm.
- [ ] Phân biệt function-level, object-level và field-level authorization; không suy quyền từ login hoặc role chung.
- [ ] Có permission/policy cụ thể cho read, mask, reveal, update và export nếu cần.
- [ ] Xác minh actor, role/membership ở tenant thật, owner và context bằng nguồn tin cậy.
- [ ] Field nhạy cảm không xuất hiện mặc định trong response khi chưa có Permit.
- [ ] DTO/projection ở server dùng allowlist; tránh `SELECT *` đưa thẳng ra JSON và object spread.
- [ ] PATCH/PUT/mutation dùng schema validation và allowlist trường, chống mass assignment.
- [ ] Trường integrity-critical (ownerId, tenantId, status, bankAccount) có action/command chuyên biệt.
- [ ] Reveal nhạy cảm kiểm step-up, purpose/case, obligations, audit và no-store phù hợp.
- [ ] Masking, mã hóa, tokenization và KMS không được nhầm với authorization.
- [ ] Áp quyền lên GraphQL/nested resolver, list/search/filter/count, export và background job.
- [ ] Không lộ field qua cache, log, exception, telemetry, signed URL hoặc file tạm.
- [ ] Xác định freshness/revocation của role, case, policy, cache và các job.
- [ ] Test sai role, sai tenant, sai owner, purpose thiếu, PDP/PIP lỗi, field mới và TOCTOU.
- [ ] Test cả **body/keys**, side effect database, queue, object storage, audit — không chỉ status code.
- [ ] Audit chỉ ghi metadata cần thiết, không lưu plaintext của field bị bảo vệ.

## 19. Ghi nhớ

**Sensitive field phải được bảo vệ theo quyền đọc và quyền ghi riêng**, ngay cả khi người dùng đã xác thực và được Permit trên object. Policy cần xét **subject – action – resource – field – context**, dựa vào role/RBAC, thuộc tính/ABAC, ownership và tenant từ nguồn tin cậy. PEP tại server phải **chỉ tạo DTO từ những field có Permit**, kiểm obligations như masking, step-up/audit, và từ chối mọi field không được phép trong mutation để chống mass assignment. Mã hóa và ẩn UI không thay thế authorization; list, search, GraphQL, export, cache và log cũng phải tuân thủ cùng ranh giới dữ liệu. Khi không có Permit cuối cùng hợp lệ hoặc việc đánh giá gặp lỗi, hệ thống phải **deny by default / fail closed**, bảo đảm **không có giá trị sensitive field nào bị lộ hoặc thay đổi trái quyền**.
