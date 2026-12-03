# Encapsulation trong secure design

Một nền tảng thanh toán có đối tượng Payment chứa các trường amount, status và approvedBy. Để tái sử dụng dễ dàng, nhóm phát triển cho phép controller, worker và plugin sửa trực tiếp các trường đó. Controller kiểm tra quyền trước khi đánh dấu APPROVED, nhưng một event consumer lại đặt status = APPROVED từ payload, còn công cụ hỗ trợ khách hàng có thể cập nhật amount sau khi đã duyệt. Khi một đường đi bị bỏ kiểm soát, hệ thống có thể hoàn tiền vượt mức hoặc thực hiện một giao dịch chưa được phê duyệt.

Vấn đề ở đây không chỉ là thiếu một lệnh kiểm tra. **Trạng thái và thao tác nhạy cảm đã bị phơi lộ cho quá nhiều thành phần**, trong khi những điều kiện nghiệp vụ cần được giữ đúng lại nằm rải rác bên ngoài. Đó là loại rủi ro mà **encapsulation (đóng gói)** có thể giúp giảm: gom dữ liệu và các thao tác trên dữ liệu vào một ranh giới có hợp đồng rõ; không cho mã bên ngoài tùy tiện sửa trạng thái nội bộ hay dùng những năng lực đặc quyền ngoài mục đích.

Trong **secure design**, encapsulation không chỉ là dùng từ khóa private. Nó là cách **kiểm soát bề mặt tương tác** với tài sản bảo vệ: trạng thái, quyền, khóa, kết nối, nghiệp vụ, dữ liệu tenant và các side effect. Mục tiêu là khiến đường sử dụng hợp lệ đi qua kiểm soát phù hợp, trong khi đường thao tác nguy hiểm không xuất hiện hoặc bị giới hạn chặt chẽ.

Bài **“Encapsulation trong secure design”** thuộc chương **Encapsulation** của mô-đun **Secure Design Principles** tập trung vào nguyên lý, thiết kế giao diện và các bài kiểm chứng thực tế. Nội dung liên hệ với **least privilege**, **secure defaults**, **complete mediation**, **defense in depth**, **fail secure**, **isolation**, nhận diện ranh giới tin cậy, giảm bề mặt tấn công và review quyết định kiến trúc trước khi triển khai.

## 1. Encapsulation là gì?

**Encapsulation** là nguyên tắc tổ chức phần mềm sao cho **trạng thái và chi tiết triển khai được quản lý bởi một thành phần**, còn các bên khác tương tác thông qua **giao diện được định nghĩa trước**. Thành phần giữ quyền quyết định khi nào trạng thái được đọc hoặc thay đổi và những điều kiện nào phải đúng.

Ví dụ một đối tượng giao dịch:

- **Trạng thái nội bộ:** số tiền, loại tiền, người sở hữu, version, trạng thái duyệt, lịch sử chuyển trạng thái.
- **Giao diện công khai:** requestApproval(), approve(), execute(), cancel(), getSummary().
- **Bất biến:** không thể execute khi chưa APPROVED; không thể đổi amount sau khi APPROVED nếu chưa đi qua quy trình hủy hoặc duyệt lại.
- **Chi tiết bị giấu:** cách lưu trạng thái, cấu trúc bảng, token của cổng thanh toán, cách đồng bộ ledger.

Caller không nên chỉnh transaction.status hoặc transaction.amount một cách tự do nếu hành động đó có thể phá bất biến.

### 1.1. Hai thành phần không thể tách rời

1. **Ẩn và giới hạn quyền truy cập trạng thái nội bộ.** Không cho thành phần bên ngoài nắm trực tiếp con trỏ, DB client hoặc mutable collection có khả năng sửa tùy ý.
2. **Chỉ cung cấp những operation có ngữ nghĩa đúng.** Thay vì setStatus("PAID"), cung cấp confirmVerifiedSettlement() với điều kiện về nguồn bằng chứng, phiên bản và nghiệp vụ.

**Đóng gói không có nghĩa không bao giờ trả dữ liệu.** Nó có nghĩa dữ liệu được trả hoặc chỉnh sửa trong **phạm vi và hình thức được phê duyệt**: snapshot chỉ đọc, view có lọc trường, capability giới hạn hoặc thao tác có kiểm tra.

### 1.2. Một ví dụ đơn giản

~~~typescript
// Mơ hồ: mọi caller được sửa trạng thái mà không giữ invariant.
type MutablePayment = {
  id: string;
  amountMinor: number;
  status: "PENDING" | "APPROVED" | "EXECUTED";
  approvedBy?: string;
};

payment.status = "EXECUTED";
payment.amountMinor = 9000000;

// Định hướng tốt hơn: operation công khai có điều kiện.
// payment.executeApproved(verifiedExecutionContext)
~~~

Hình thức thứ hai không tự bảo đảm an toàn; **implementation của executeApproved phải thực sự ràng buộc quyền, trạng thái, version và side effect**. Giá trị của encapsulation là gom đường kiểm soát vào nơi phù hợp để các caller khó vô tình bỏ qua.

## 2. Tại sao encapsulation có ý nghĩa bảo mật?

Một hệ thống có thể đúng ở từng luồng chính nhưng sai khi có thêm luồng phụ. Khi trạng thái hoặc capability được phơi lộ rộng, số nơi có thể làm sai tăng lên:

| Trạng thái/năng lực bị mở | Ai có thể làm sai | Hậu quả |
|---|---|---|
| User roles là một object có thể sửa trực tiếp. | Controller khác, import job, plugin hoặc debug tool. | Tự tăng role, gỡ giới hạn truy cập. |
| Payment.amount/status public mutable. | Webhook consumer, admin UI, task khôi phục. | Sửa giao dịch sau duyệt, execute không đúng số tiền. |
| Admin DB client được truyền cho nhiều module. | Một module bị chiếm hoặc sai query. | Đọc/sửa dữ liệu nhiều tenant. |
| KMS signer nhận payload và keyId tùy ý. | Caller ít quyền dùng signer như confused deputy. | Tạo chữ ký cho nghiệp vụ ngoài quyền. |
| Shared cache trả mutable object của tenant khác. | Nhiều request/process cùng chỉnh reference. | Rò dữ liệu hoặc trạng thái xuyên user. |
| Config/security policy được lấy và sửa bằng reference. | Một component khác sửa timeout, role hay allowlist. | Vô hiệu bảo vệ hoặc mở quyền ngầm. |
| Secret tồn tại trong object/log được truyền rộng. | Worker, plugin, middleware không liên quan. | Lộ credential và mở rộng blast radius. |
| Event payload chứa approved=true được tin trực tiếp. | Producer bị lỗi/chiếm, DLQ replay. | Consumer đặc quyền thực hiện action trái quyền. |

Encapsulation giúp thiết kế **một cửa kiểm soát rõ** trước thay đổi trạng thái hoặc sử dụng năng lực đặc quyền. Nó cũng làm rõ ai sở hữu dữ liệu, ai có quyền thay đổi và điều gì xảy ra khi một request thất bại.

### 2.1. Đóng gói hỗ trợ kiểm thử bất biến

Nếu có 18 hàm rải rác thay payment.status, cần kiểm tra đủ 18 đường. Nếu mọi chuyển trạng thái hợp lệ buộc đi qua domain operation có điều kiện, nhóm có thể viết **bộ test tập trung**, kết hợp kiểm thử toàn hệ thống để tìm đường bypass.

### 2.2. Đóng gói giảm blast radius có điều kiện

Tách secret ký khỏi mọi controller và chỉ cho một signing service sử dụng theo transaction đã phê duyệt có thể giảm tác động khi một controller bị lỗi. Tuy nhiên, nếu controller được quyền gửi bất kỳ payload nào đến signing service, ranh giới vẫn yếu. **Giới hạn giao diện phải đi cùng giới hạn quyền runtime và kiểm tra nghiệp vụ**.

## 3. Encapsulation khác abstraction, modularity và isolation như thế nào?

Những khái niệm này bổ trợ nhưng không thay thế nhau:

| Nguyên tắc | Câu hỏi chủ đạo | Ví dụ |
|---|---|---|
| **Abstraction** | API này đại diện cho năng lực gì và bảo đảm điều gì? | approveRefund(refundId) thay vì updateAnyField(). |
| **Encapsulation** | Ai sở hữu trạng thái/capability và qua đường nào được thao tác? | Chỉ RefundService được chuyển trạng thái và gọi payment provider. |
| **Modularity** | Ranh giới trách nhiệm giữa các thành phần được tổ chức ra sao? | Refund, ledger và notification là các module riêng. |
| **Layering** | Lớp nào phụ thuộc/làm việc với lớp nào? | API → authorization/domain → repository → storage. |
| **Isolation** | Lỗi hoặc xâm nhập ở một runtime có thể ảnh hưởng phần khác tới đâu? | Plugin chạy trong sandbox với identity và tài nguyên giới hạn. |
| **Least privilege** | Một principal có chính xác những quyền nào? | Refund worker không được đọc secret của report service. |

Một lớp có private field nhưng được nạp vào cùng process với code không đáng tin **không phải sandbox an ninh**. Một process tách biệt nhưng có cùng DB superuser cũng **không có giới hạn quyền dữ liệu đủ mạnh**.

### 3.1. Không đồng nhất kỹ thuật OOP với ranh giới an ninh

Trong các ngôn ngữ lập trình, private/protected thường hỗ trợ **tổ chức và kiểm soát truy cập trong chương trình**. Đặc tính thực thi thay đổi theo ngôn ngữ/runtime: ví dụ TypeScript private chủ yếu là giới hạn khi kiểm tra kiểu, còn JavaScript private fields dùng cú pháp # có kiểm soát truy cập ở runtime. Dù vậy, mã tùy ý đã chạy trong cùng process hoặc quyền OS phù hợp có thể có nhiều đường khác tới secret và dữ liệu.

**Kết luận quan trọng:** access modifier giúp giảm sai sót code, nhưng muốn chống actor ác ý đã có quyền thực thi mã thì cần ranh giới runtime/IAM/process/OS hoặc service phù hợp.

## 4. Bảo vệ bất biến thay vì chỉ giấu field

**Invariant (bất biến)** là tính chất phải đúng ở mọi trạng thái hợp lệ của hệ thống, kể cả khi gặp lỗi, retry và cạnh tranh.

Ví dụ với nghiệp vụ hoàn tiền:

1. Refund luôn thuộc đúng payment và tenant.
2. Số tiền refund phải dương, không vượt số còn được phép hoàn.
3. Refund không thể EXECUTED nếu chưa được phê duyệt theo policy.
4. Mỗi operation ID không được tạo thêm một side effect độc lập khi bị retry.
5. Khi đã execute, không được âm thầm sửa amount hoặc beneficiary.
6. Chỉ đúng danh tính/workload được phê duyệt mới gọi cổng thanh toán.
7. Audit phải đủ liên kết requester, approval, executor và kết quả theo chính sách.

Với trạng thái public mutable, mỗi caller phải nhớ và thực hiện đủ bảy điều kiện. Với encapsulation tốt, **tập operation có quyền đổi state bị thu hẹp** và kiểm soát nằm gần side effect.

### 4.1. Viết operation theo chuyển trạng thái

Thay vì expose setRefundStatus(value), có thể định nghĩa requestRefund(), approveRefund(), executeApprovedRefund(), recordProviderSettlement() và cancelRefund(). Mỗi hàm chỉ nhận và trả các loại dữ liệu cần thiết; những chuyển trạng thái không hợp lệ sẽ bị từ chối.

### 4.2. Bất biến cấp object và cấp hệ thống

Object có thể giữ tính hợp lệ của **một refund**; nhưng giới hạn tổng số tiền đã hoàn cho payment phải xét **nhiều refund cạnh tranh**, có thể cần transaction/row lock/constraint trong database. Một class được đóng gói tốt **không tự làm concurrency hoặc distributed transaction an toàn**. Cần xác định đúng tầng thực thi cho từng bất biến.

## 5. Encapsulate state ở mức đối tượng

Một object giữ nội bộ dữ liệu nhạy cảm nên tránh trả ra **mutable reference** cho caller.

### 5.1. Anti-pattern: getter trả thẳng collection

~~~typescript
class RoleAssignments {
  private roles: string[] = ["reader"];

  getRoles(): string[] {
    return this.roles; // Caller nhận chính array nội bộ.
  }

  hasRole(role: string): boolean {
    return this.roles.includes(role);
  }
}

const assignments = new RoleAssignments();
assignments.getRoles().push("admin");
console.log(assignments.hasRole("admin")); // true: bỏ qua operation cấp role.
~~~

Từ khóa private không ngăn caller sửa nội dung array khi getter trả cùng reference. Vấn đề tương tự với object lồng nhau, Map, Set, buffer, cache entry hoặc entity do ORM quản lý.

### 5.2. Trả snapshot và cung cấp operation hợp lệ

~~~typescript
class RoleAssignments {
  #roles = new Set<string>(["reader"]);

  listRoles(): readonly string[] {
    return Object.freeze([...this.#roles]);
  }

  hasRole(role: string): boolean {
    return this.#roles.has(role);
  }

  // Không để caller tự cấp admin bằng method tùy ý.
  // Việc cấp role đi qua một service có authorization và audit.
  applyApprovedGrant(grant: VerifiedRoleGrant): void {
    if (grant.targetId !== thisOwnerId(this)) {
      throw new Error("GRANT_TARGET_MISMATCH");
    }
    this.#roles.add(grant.role);
  }
}
~~~

**Ví dụ minh họa, chưa phải code production.** VerifiedRoleGrant phải được tạo ở ranh giới tin cậy và gắn với action/target/tenant/quyền cấp; nếu caller có thể tự tạo grant hoặc thao tác trực tiếp với storage bên dưới, method này vẫn có đường bypass. Object.freeze ở đây chỉ đóng băng **array trả về**, không tự deep-freeze mọi object lồng nhau.

### 5.3. Tài sản có thể bị lộ qua serialization

Một entity nội bộ có trường secretHash, mfaRecoveryCode, paymentToken, internalNotes hoặc roleFlags không nên được trả thẳng bằng JSON serialization. Dùng **response DTO/view theo purpose** và allowlist field. “Private” trong TypeScript không bảo đảm mọi property runtime sẽ bị loại khi serialize; phải kiểm tra thực tế cách object được tạo và biến đổi.

## 6. Ngăn mass assignment bằng đóng gói operation

**Mass assignment** xuất hiện khi code dùng payload từ client để cập nhật entity hoặc model mà không giới hạn field được phép. Ví dụ API cho user đổi tên nhưng lại chấp nhận isAdmin, tenantId, balance hoặc approvalStatus.

### 6.1. Cách viết nguy hiểm

~~~typescript
// KHÔNG AN TOÀN: payload có thể chứa trường đặc quyền.
async function updateProfile(req: HttpRequest) {
  await userRepository.update(req.params.userId, req.body);
}
~~~

Một request có thể gửi:

~~~json
{
  "displayName": "An",
  "isAdmin": true,
  "tenantId": "tenant-b",
  "verifiedEmail": true
}
~~~

Nếu ORM hoặc repository gán trực tiếp mọi field, caller có thể sửa thuộc tính mà API không định cho phép.

### 6.2. Tách command có kiểu và operation nghiệp vụ

~~~typescript
const editProfileSchema = schema.object({
  displayName: schema.string().min(1).max(120),
  locale: schema.enum(["vi", "en"])
}).strict();

async function editOwnProfile(
  principal: VerifiedPrincipal,
  userId: string,
  raw: unknown
) {
  const change = editProfileSchema.parse(raw);
  const user = await userRepository.findById(userId);
  if (!user) return { status: 404 };

  const decision = await policy.evaluate({
    subjectId: principal.userId,
    action: "user.editProfile",
    resourceId: user.id,
    resourceTenantId: user.tenantId
  });

  if (decision !== "ALLOW") return { status: 403 };

  await userRepository.updateAllowedProfileFields(user.id, {
    displayName: change.displayName,
    locale: change.locale
  });
  return { status: 204 };
}
~~~

Schema được dùng như mô hình minh họa; API thật phải xác minh principal, xử lý lỗi policy an toàn, giới hạn concurrency và bảo đảm repository không tự cập nhật field ngoài danh sách. **Không đưa entity từ ORM trực tiếp cho client sửa rồi save lại nguyên bản** nếu entity chứa trạng thái đặc quyền.

### 6.3. Phân biệt field chỉnh sửa được với field do server làm chủ

Một trường có trong response không có nghĩa caller được cập nhật trường đó. Ví dụ verifiedEmail có thể hiển thị trên profile nhưng chỉ được thay đổi sau luồng xác minh email; balance chỉ thay đổi qua ledger; tenantId có thể do tổ chức quản lý, không phải input của edit profile.

## 7. Encapsulation của quyền và principal

Một lớp nghiệp vụ có thể có phương thức đổi trạng thái rõ, nhưng nếu ai cũng gọi được nó, chưa đủ bảo mật. **Encapsulation có hiệu lực khi đường gọi được gắn với danh tính và quyền thật**.

### 7.1. Không tin context do client tự khai

~~~typescript
// KHÔNG AN TOÀN: caller tự khẳng định đã được duyệt.
approvePayment({
  paymentId: request.body.paymentId,
  approvedBy: request.body.approvedBy,
  isAdmin: request.body.isAdmin
});
~~~

approvedBy và isAdmin trong body là dữ liệu không tin cậy. API phải xây principal từ session/token đã xác thực và xác minh người gọi có quyền approve đối với payment cụ thể.

### 7.2. Phân biệt kiểm tra quyền với giữ invariant

- **Authorization:** principal này có quyền approve payment này không?
- **Domain invariant:** payment này có ở trạng thái PENDING, amount hợp lệ, đủ điều kiện phê duyệt không?
- **Enforcement:** không lưu APPROVED hoặc phát event nếu thiếu một trong các điều kiện.
- **Data-plane boundary:** database role, RLS, constraint hoặc IAM giúp giới hạn nếu application code bị lỗi.

Một phương thức approve() tốt không chỉ kiểm tra status. Nó phải được **gọi qua đường có authorization**, hoặc tự nhận một capability/grant được tạo và xác minh an toàn, và bảo đảm update đúng đối tượng/ngữ cảnh.

### 7.3. Tránh kiểm tra một lần ở ngoài rồi trao quyền rộng

Nếu controller xác thực xong và đưa raw adminDb cho worker, mọi logic sau đó có thể thao tác ngoài scope dù object domain có API rõ. Đóng gói quyền tài nguyên trong repository/service hẹp và giới hạn credential runtime để không chỉ dựa vào một middleware.

## 8. Ví dụ xuyên suốt 1: đóng gói chuyển trạng thái hoàn tiền

Giả sử SaaS nhiều tenant có quy trình:

PENDING → APPROVED → EXECUTING → SETTLED, hoặc REJECTED/CANCELLED theo điều kiện. Mỗi yêu cầu chứa paymentId, tenantId, amountMinor, currency, requesterId và version.

### 8.1. Thiết kế yếu

~~~typescript
// Anti-pattern: object bị sửa từ nhiều entry point.
type RefundRecord = {
  id: string;
  tenantId: string;
  amountMinor: number;
  currency: string;
  status: string;
  approvedBy?: string;
};

async function webhookConsumer(event: any) {
  const refund = await adminDb.refunds.findById(event.refundId);
  refund.status = event.status;        // Tin payload.
  refund.amountMinor = event.amount;  // Có thể sửa sau duyệt.
  await adminDb.refunds.save(refund);
}

async function execute(refund: RefundRecord) {
  await paymentProvider.refund(refund.amountMinor, refund.currency);
}
~~~

Những đường vào khác nhau có thể sửa amount/status. Webhook có chữ ký hợp lệ chưa chứng minh amount từ payload phù hợp payment đã được phê duyệt; execute() không xác nhận trạng thái và policy trước khi có side effect.

### 8.2. Domain operation với state transition giới hạn

~~~typescript
type RefundState =
  | "PENDING" | "APPROVED" | "EXECUTING"
  | "SETTLED" | "REJECTED" | "CANCELLED";

type ApprovedRefundGrant = {
  refundId: string;
  tenantId: string;
  approvedAmountMinor: number;
  expectedVersion: number;
  approvedBy: string;
};

class Refund {
  #state: RefundState;
  #version: number;

  constructor(
    readonly id: string,
    readonly tenantId: string,
    readonly amountMinor: number,
    readonly currency: string,
    state: RefundState,
    version: number
  ) {
    if (!Number.isSafeInteger(amountMinor) || amountMinor <= 0) {
      throw new Error("INVALID_AMOUNT");
    }
    this.#state = state;
    this.#version = version;
  }

  approve(grant: ApprovedRefundGrant): void {
    if (grant.refundId !== this.id || grant.tenantId !== this.tenantId ||
        grant.approvedAmountMinor !== this.amountMinor ||
        grant.expectedVersion !== this.#version ||
        this.#state !== "PENDING") {
      throw new Error("APPROVAL_CONFLICT");
    }
    this.#state = "APPROVED";
    this.#version++;
  }

  snapshot() {
    return Object.freeze({
      id: this.id,
      tenantId: this.tenantId,
      amountMinor: this.amountMinor,
      currency: this.currency,
      state: this.#state,
      version: this.#version
    });
  }
}
~~~

**Đây là ví dụ về encapsulation ở mức đối tượng, không phải giải pháp hoàn chỉnh.** ApprovedRefundGrant phải được sinh từ nguồn server có thẩm quyền sau khi xác minh actor, quyền phê duyệt và policy nghiệp vụ; TypeScript object tự tạo không phải bằng chứng authorization. Class không tự bảo đảm tính nguyên tử khi nhiều tiến trình cùng cập nhật DB, không thực hiện được xử lý payment provider hoặc idempotency.

### 8.3. Application service phải giữ boundary nghiệp vụ

~~~mermaid
sequenceDiagram
    participant U as Approver tenant A
    participant API as Refund API / PEP
    participant POL as Authorization PDP
    participant DB as Refund repository / transaction
    participant OUT as Outbox
    participant W as Refund worker
    participant PAY as Payment provider
    U->>API: POST approve refund R-42
    API->>DB: Load trusted refund state/version
    API->>POL: authorize requester, action, resource, amount
    POL-->>API: ALLOW or DENY
    alt ALLOW and valid state
      API->>DB: Conditional transition PENDING to APPROVED
      DB->>OUT: Approved event in same transaction
      OUT-->>W: Deliver approved jobId
      W->>DB: Verify state/version and reserve operation
      W->>PAY: Idempotent refund request
      PAY-->>W: Provider result
      W->>DB: Record outcome/reconcile
    else Not authorized or conflict
      API-->>U: Deny or conflict, no approval side effect
    end
~~~

Các kiểm soát bổ trợ:

- API kiểm tra **requester và resource**, không lấy approved=true từ body.
- Repository cập nhật có điều kiện bằng version/state và giới hạn DB role.
- Outbox bảo đảm thông báo về trạng thái được ghi cùng transaction nội bộ theo thiết kế.
- Worker xác minh nguồn job, trạng thái và quyền kỹ thuật theo chức năng; không dùng message làm quyết định quyền duy nhất.
- Provider call dùng idempotency/operation ID và cần đối soát khi timeout; không giả định transaction DB bao trùm provider.
- Audit liên kết người yêu cầu, người duyệt, worker và kết quả.

### 8.4. Vì sao không chỉ dùng setter có điều kiện?

Một setter private tốt chưa đủ nếu batch import hoặc migration sửa bảng DB trực tiếp. Một process khác có credential UPDATE mọi trạng thái cũng có thể bỏ qua class. **Điểm thực thi bất biến cần được chọn theo ranh giới thật:** method ở domain, transaction/service, DB constraint, IAM và phân quyền ở đường vào.

## 9. Encapsulation ở repository và data access

Repository có thể giấu SQL nhưng vẫn phải tránh biến thành đường đọc/sửa không giới hạn.

### 9.1. Hai giao diện rất khác nhau

~~~typescript
// Nhiều năng lực nguy hiểm được cho caller thông qua một interface.
interface GenericRepository {
  runSql(sql: string): Promise<unknown>;
  updateAny(table: string, id: string, patch: unknown): Promise<void>;
  getAnyObject(key: string): Promise<Uint8Array>;
}

// Giao diện hẹp có ý nghĩa nghiệp vụ và phạm vi dữ liệu rõ.
interface ReportReader {
  readApprovedReport(
    scope: VerifiedReportScope
  ): Promise<ReadonlyArray<ApprovedReportRow>>;
}
~~~

Giới hạn giao diện chỉ hữu ích nếu **VerifiedReportScope thực sự được xác minh** và ReportReader có quyền truy cập đúng nhu cầu. Nếu caller có thể tự tạo scope được chấp nhận hoặc dùng raw DB client từ dependency container, nó vẫn có đường bypass.

### 9.2. Scope có thẩm quyền

Scope có thể bao gồm tenantId, reportId, allowedFields, resourceVersion, expiresAt và jobId. Nguồn scope phải là policy/registry đã xác thực, không phải giá trị do client tự điền. Một chữ ký hay opaque token chỉ hỗ trợ nếu hợp đồng xét **issuer, audience, action, resource, hạn và thu hồi**.

### 9.3. DB role và RLS là lớp phòng vệ bổ sung

Một ReportReader được encapsulate tốt nhưng chạy bằng DB superuser có thể bị lạm dụng khi service bị chiếm. Sử dụng read-only role, view, row-level security hoặc tách data plane theo tenant khi phù hợp. RLS cần đánh giá quyền bypass và cách truyền context; không coi nó tự giải quyết phân quyền nghiệp vụ ở API.

## 10. Encapsulation của secret và capability đặc quyền

**Secret** có thể là API token, password, private key, KMS credential hoặc token của provider. Một thiết kế nguy hiểm thường phát tán secret cho nhiều component “để tiện dùng”.

### 10.1. Anti-pattern: trả raw secret

~~~typescript
class PaymentConnector {
  constructor(private secretStore: SecretStore) {}

  async getProviderToken(): Promise<string> {
    return this.secretStore.get("payment-api-token");
  }
}

// Caller có thể log, lưu trữ, truyền token sang plugin hoặc endpoint khác.
const token = await connector.getProviderToken();
~~~

Ngay cả khi PaymentConnector được đánh dấu là một module riêng, getter này đã trao **khả năng sử dụng token** cho bất kỳ caller nào được gọi method.

### 10.2. Giấu secret và phơi lộ operation hẹp

~~~typescript
class PaymentConnector {
  constructor(
    private readonly secretStore: SecretStore,
    private readonly client: RestrictedPaymentClient
  ) {}

  async submitApprovedRefund(
    approved: VerifiedRefundExecution
  ): Promise<ProviderOutcome> {
    // VerifiedRefundExecution phải do workflow có thẩm quyền sinh ra.
    // Token không rời connector dưới dạng kết quả trả về.
    const token = await this.secretStore.get("payment-api-token");
    return this.client.refund({
      token,
      paymentId: approved.paymentId,
      amountMinor: approved.amountMinor,
      currency: approved.currency,
      idempotencyKey: approved.operationId
    });
  }
}
~~~

**Giới hạn:** caller có thể vẫn lợi dụng connector nếu tự tạo VerifiedRefundExecution hoặc method không đối chiếu nguồn approval. Ngoài ra, code chạy trong cùng process với quyền đọc secret store có thể bypass class. Với mã ít tin cậy, nên tách connector thành service có danh tính riêng, xác thực caller, authorization và egress/IAM kiểm soát.

### 10.3. KMS và quyền Sign

Giữ private key trong KMS/HSM có thể tránh export key, nhưng **Sign là một capability có tác động bảo mật**. Nếu expose sign(keyId, arbitraryPayload) cho caller ít quyền, họ có thể tạo chữ ký hợp lệ ngoài nghiệp vụ. Hợp đồng mạnh hơn là signApprovedPayment(paymentId) và kiểm tra nội dung, loại giao dịch, trạng thái, version, key và chủ thể.

## 11. Encapsulation của configuration và security policy

Một security policy object được dùng chung có thể trở thành **mutable global state**. Ví dụ một plugin có quyền gọi config.get() rồi nhận trực tiếp object chứa allowedOrigins, requireMfa, tenantLimits và signingKeyAliases. Nếu object đó được truyền bằng reference và có thể sửa, plugin có thể làm yếu kiểm soát cho toàn hệ thống.

Các hướng giảm rủi ro:

- Chỉ trả **view đọc** cần thiết cho component.
- Không đưa policy admin API hoặc mutable object chứa secret cho caller thông thường.
- Giới hạn quyền sửa theo scope; phân tách policy author, reviewer và deployer.
- Dùng immutable configuration snapshot/version có nguồn gốc và kiểm tra cập nhật.
- Không cho caller tắt authorization hoặc audit bằng flag tự chọn.
- Định nghĩa hành vi khi policy thiếu/sai schema/khác version.

### 11.1. Không nhầm readonly trong kiểu dữ liệu với immutable runtime

TypeScript readonly giúp kiểm tra thao tác ở compile time; dữ liệu bên dưới vẫn có thể là object thay đổi ở runtime, qua alias hoặc trong JavaScript bên ngoài. Nếu cần snapshot bất biến, phải chọn cơ chế tạo bản sao/đóng băng phù hợp và **chú ý dữ liệu lồng nhau**. Dù vậy, chống kẻ tấn công có quyền chạy mã trong process cần các kiểm soát mạnh hơn cả immutable object.

### 11.2. Policy administration là năng lực đặc quyền

Một user không có quyền đọc dữ liệu có thể sửa policy để cho phép đọc. Vì vậy, đóng gói policy không chỉ giấu config mà phải **kiểm soát quyền cấp/sửa/quản lý chính sách** và audit mọi thay đổi liên quan.

## 12. Encapsulation qua API, DTO và serialization

Ranh giới API thường chuyển object nội bộ thành JSON hoặc protobuf. Cần phân biệt **domain entity** với **representation công khai**.

### 12.1. Tránh trả toàn bộ entity

Một user entity có thể có passwordHash, mfaRecoveryCodes, apiTokens, internalFlags, roles, auditNotes, tenantId và deletedAt. Nếu controller trả object được lấy từ ORM, serializer có thể đưa ra trường nội bộ ngoài ý muốn, đặc biệt khi schema DB thêm field mới.

Cách an toàn hơn là **allowlist view**:

~~~typescript
type PublicUserView = {
  id: string;
  displayName: string;
  avatarUrl: string | null;
};

function toPublicUserView(user: UserRecord): PublicUserView {
  return {
    id: user.id,
    displayName: user.displayName,
    avatarUrl: user.avatarUrl
  };
}
~~~

Trong thực tế cần kiểm tra role/tenant trước cả việc lấy/trả view, và bảo vệ dữ liệu trong log/error. DTO không tự thực hiện authorization, nhưng **giới hạn dữ liệu có thể bị lộ do serialization**.

### 12.2. Phân biệt write DTO và read DTO

Một field người dùng được phép xem chưa chắc được phép sửa. Update DTO chỉ chứa field có thể thay đổi qua operation đó. Role, accountBalance, providerVerificationStatus và tenant ownership phải có **workflow riêng** thay vì để update(anyPatch) ghi trực tiếp.

### 12.3. Versioning là một phần của hợp đồng

Khi API public thay đổi, không vô tình expose field nội bộ mới hoặc bỏ qua field mask cho client cũ. Với version mới, review **phạm vi dữ liệu, bảo đảm bảo mật, xử lý lỗi và đường tương thích**. Một endpoint cũ bị quên authorization vẫn là đường bypass.

## 13. Encapsulation ở service boundaries và microservices

Đóng gói có thể tồn tại ở mức module hoặc toàn service. Một payment service có thể giữ trạng thái payment và không cho service khác update bảng trực tiếp. Nhưng điều này chỉ đúng nếu:

- Payment service sở hữu giao diện cập nhật.
- Các service khác không có DB credential có quyền sửa trực tiếp payment data.
- Endpoint nhận request xác thực **workload identity** và phân quyền action/resource.
- Event/queue không trở thành đường “update status từ bất kỳ producer nào”.
- Policy quản trị và deployment không thể bị thay từ quyền của service ít tin cậy.
- Có audit, version/state guard và xử lý lỗi phân tán.

### 13.1. Shared database làm suy yếu ownership như thế nào?

Hai service có thể có codebase và API riêng nhưng cùng dùng một credential DB admin. Khi đó service ít tin cậy vẫn có thể sửa bảng của service nhạy cảm mà không gọi API chính thức. **Ranh giới package/service về mặt tổ chức không tương đương ranh giới quyền của database**.

### 13.2. Không cần tách mọi domain object thành microservice

Microservice có chi phí mạng, triển khai, consistency và vận hành. Một modular monolith có encapsulation tốt, DB role hợp lý, giao diện rõ và luồng side effect được kiểm soát có thể an toàn hơn một hệ microservices dùng chung secret toàn quyền. **Chọn ranh giới theo tài sản và threat model**, không theo xu hướng kiến trúc.

## 14. Encapsulation trong queue và workflow bất đồng bộ

Queue đưa dữ liệu qua một ranh giới thời gian và đôi khi là ranh giới đặc quyền. Event do producer phát có thể tới consumer bằng một identity khác, thậm chí mạnh hơn.

### 14.1. Đừng cho payload tự quyết định quyền

~~~json
{
  "eventType": "RefundApproved",
  "refundId": "refund-42",
  "tenantId": "tenant-b",
  "amountMinor": 5000000,
  "approved": true
}
~~~

Một consumer không nên biến payload thành lệnh update trạng thái/hoàn tiền mà không kiểm tra. Event có thể bị giả, replay, trùng, sai thứ tự hoặc cũ so với dữ liệu có thẩm quyền.

### 14.2. Encapsulate chuyển trạng thái ở consumer

Consumer nên nhận event tối thiểu như jobId/refundId, đối chiếu bản ghi có thẩm quyền và gọi **operation nghiệp vụ** có kiểm tra trạng thái/version. Một luồng hợp lý:

1. Xác thực identity của producer/kênh và quyền publish.
2. Validate event type, schema, kích thước và version.
3. Đọc job/refund server-side; xác minh tenant, resource, trạng thái.
4. Kiểm tra policy áp dụng tại thời điểm thực thi.
5. Reserve logical operation bằng cơ chế idempotency phù hợp.
6. Chuyển trạng thái có điều kiện trong DB/transaction.
7. Gọi downstream bằng identity và capability giới hạn.
8. Ghi outcome/audit; retry, DLQ và đối soát theo nguyên nhân lỗi.

**Encapsulation của transition làm ít đường có thể thay đổi state**, nhưng không thay các lớp kiểm tra nguồn, quyền và tính nguyên tử.

### 14.3. Recovery và đường phụ

Scheduler, DLQ replay, support tool hoặc script sửa lỗi thường được phép chạm dữ liệu nhạy cảm. Nếu chúng trực tiếp update status bỏ qua domain logic, mọi cam kết encapsulation ở API chính bị phá. Đường override cần authorization, audit và scope rõ, không phải tham số bypass=true mà ai cũng gửi được.

## 15. Concurrency và transaction: giới hạn của đóng gói in-memory

Một class có thể ngăn setStatus sai khi chạy đơn luồng. Nhưng khi có hai tiến trình xử lý song song, cả hai có thể đọc cùng version rồi tạo side effect trước khi cập nhật DB.

### 15.1. Lost update và TOCTOU

Tình huống:

1. Worker A đọc Refund PENDING version 3.
2. Worker B đọc Refund PENDING version 3.
3. Cả hai đều gọi approve() và thấy trạng thái hợp lệ tại object riêng.
4. Cả hai cùng ghi hoặc gọi provider, dẫn tới tác động trùng.

Encapsulation ở memory **không giải quyết việc đồng thời giữa các process**. Cần DB transaction/conditional update/unique constraints/idempotency theo đặc tính hệ thống.

### 15.2. Ví dụ chuyển trạng thái có điều kiện

~~~sql
-- Mã minh họa; quyền approver đã được xác minh ở tầng nghiệp vụ.
UPDATE refund_requests
SET status = 'APPROVED',
    version = version + 1,
    approved_by = :verified_approver_id
WHERE id = :refund_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING'
  AND version = :expected_version;

-- Nếu số dòng cập nhật khác 1: không tự xem là thành công.
~~~

Câu SQL chỉ bảo vệ một phần trạng thái. Nó không tự chứng minh approver có quyền, payment còn hạn mức hoàn tiền, hoặc một external provider call là idempotent.

### 15.3. Kết quả downstream không xác định

Nếu payment provider đã xử lý nhưng kết nối mất trước khi hệ thống nhận response, retry ngay có thể gây tác động trùng. Hợp đồng của operation cần mô tả trạng thái **UNKNOWN_OUTCOME**, cách đối soát và idempotency key ổn định. Không nên có API executeRefund(): boolean ngầm hứa mọi lỗi nghĩa là chưa có giao dịch.

## 16. Encapsulation và kiểm soát mutable shared state

Một số lỗ hổng xảy ra không phải do API cho sửa state trực tiếp mà do **reference được chia sẻ** giữa request hoặc tenant:

- Singleton giữ currentTenant/currentRole và bị request sau đọc nhầm.
- Cache lưu object mutable, một caller sửa metadata làm người khác nhận kết quả mới.
- Connection pool giữ session context của tenant A khi cấp lại cho B.
- Middleware gắn principal vào object dùng lại giữa các request.
- Config runtime hoặc allowlist được truyền qua nhiều plugin có quyền sửa.
- Buffer chứa secret được tái sử dụng mà không quản lý dữ liệu nhạy cảm đúng cách.

### 16.1. Nguyên tắc thiết kế

Ưu tiên state **theo request/invocation** với ownership rõ, snapshot khi đi qua boundary, tránh global mutable context và reset tài nguyên dùng chung theo hợp đồng. Kiểm thử xen kẽ A/B, đồng thời, lỗi giữa chừng và tái sử dụng connection.

### 16.2. Ví dụ connection pool

~~~text
Request A: lấy connection 7, đặt tenant_context=A, query.
Sau lỗi: connection được trả về pool mà không reset session state.
Request B: lấy connection 7, nhánh code quên đặt tenant_context.
Query của B vô tình chạy dưới context A.

Điều kiện thực tế phụ thuộc DB/driver/pool/RLS và cách đặt context.
Phải dùng transaction-scoped context hoặc reset/retire connection phù hợp,
và kiểm tra bằng các bài test xen kẽ tenant.
~~~

Một repository có getter private không giải quyết được lỗi này vì **ranh giới cần kiểm soát nằm ở database session dùng chung**.

## 17. Plugin và extension: mã không tin cậy cần ranh giới mạnh hơn

Một plugin có thể được tổ chức thành class/module riêng, nhưng nếu chạy cùng process với host và có quyền filesystem, network hoặc secret như host, nó có thể bỏ qua interface đã cung cấp.

### 17.1. Capability API là một cách đóng gói host

Thay vì đưa DB client hoặc secret store cho plugin, host cung cấp operation hẹp:

- document.read(handleOfSelectedDocument).
- output.write(handleOfCurrentJob, bytes).
- notification.sendApprovedTemplate(templateId, recipientScope).
- provider.callApprovedOperation(partnerId, reference).

Mỗi operation phải xác minh **plugin identity, installation, invocation, action, resource, tenant, TTL, trạng thái quyền và quota** từ nguồn đáng tin. Plugin không tự khai isAdmin hoặc tenant trong payload.

### 17.2. Process/VM isolation bổ trợ, không thay quyền

Sandbox, container, WASM hay VM có các mức cô lập thực thi khác nhau. Nếu plugin vẫn giữ token đọc toàn bộ bucket, nó có thể sử dụng token đó trong phạm vi còn hiệu lực. Ngược lại, broker giới hạn dữ liệu tốt nhưng plugin không có hạn CPU/memory có thể làm host mất khả dụng. Thiết kế cần kết hợp **capability encapsulation, runtime isolation, least privilege và resource quota**.

## 18. Secure defaults và fail secure trong encapsulated API

Một abstraction cần lựa chọn mặc định khi caller không cung cấp đủ thông tin hoặc dependency thất bại.

| Tình huống | Mặc định nguy hiểm | Hướng an toàn |
|---|---|---|
| Không gửi tenantId. | Sử dụng allTenants. | Lấy tenant từ principal đã xác minh hoặc từ chối. |
| Không chỉ định action. | Mặc định admin/write. | Chọn action từ operation server, không từ input tự do. |
| Policy timeout. | Catch error rồi ALLOW. | Không thực hiện action nhạy cảm khi chưa có quyết định hợp lệ. |
| Không tìm được owner metadata. | Cho phép nếu user đã đăng nhập. | Từ chối/lỗi kiểm soát; không suy quyền từ dữ liệu thiếu. |
| Không có encryption key. | Ghi plaintext tạm. | Fail secure hoặc chọn cơ chế đã được duyệt theo policy. |
| Không có job ID cho retry. | Sinh ID mới mỗi lần. | Bảo toàn logical operation ID hoặc không retry mù. |
| Không hỗ trợ output masking. | Trả toàn bộ record. | Không thực thi response vượt obligation bắt buộc. |
| Không xác minh được webhook. | Coi provider đáng tin vì URL nội bộ. | Chặn side effect và xử lý lỗi theo giao thức. |
| Không có quota plugin. | Chạy không giới hạn. | Dùng hạn mức an toàn, không chuyển thành unlimited. |

### 18.1. Error type là một phần của API contract

Một hàm nhạy cảm nên phân biệt, khi phù hợp:

- DENIED / NOT_FOUND theo chính sách che tồn tại.
- UNAUTHENTICATED.
- INVALID_INPUT.
- CONFLICT hoặc STALE_VERSION.
- DEPENDENCY_UNAVAILABLE / POLICY_INDETERMINATE.
- UNKNOWN_OUTCOME cho side effect bên ngoài.

Không để caller bắt mọi exception rồi giả định thao tác chưa xảy ra. **Đối với tác vụ có side effect, kết quả “không biết” là một trạng thái thật cần được xử lý**.

## 19. Case study xuyên suốt 2: DocumentAccess trong SaaS nhiều tenant

Một nền tảng tài liệu cho tenant A và B hỗ trợ upload, preview, export, share và download. User tenant A được đọc A-17 nhưng không được đọc B-93.

### 19.1. Kiến trúc chưa đóng gói an toàn

~~~mermaid
flowchart LR
    U["User A"]
    API["Controller/API"]
    ANY["Generic DocumentRepository"]
    DB[("Multi-tenant DB")]
    ST[("Shared object storage")]
    WORK["Export worker"]
    PLUGIN["Document plugin"]
    U --> API
    API -->|"findAny, updateAny"| ANY
    WORK -->|"admin DB access"| ANY
    PLUGIN -->|"raw storage client"| ST
    ANY --> DB
    API --> ST
    WORK --> ST
~~~

Những rủi ro chính:

- Generic repository cho phép truy cập bất kỳ ID hoặc update mọi field.
- Worker đọc bằng role rộng và không cần đi qua API authorization.
- Plugin được cấp trực tiếp object storage client.
- File export và URL tải có thể không theo quyền user.
- Sửa share/owner/status có thể là update patch từ client.
- Trạng thái và quyền nằm rải rác trong controller, worker và script hỗ trợ.

### 19.2. Thiết kế có ownership và capability rõ

~~~mermaid
flowchart TD
    U["User tenant A"]
    API["Document API: authn + PEP"]
    DOC["DocumentAccess service: ownership + invariant"]
    POL["Policy decision + trusted attributes"]
    DB[("DB scoped role / RLS khi phù hợp")]
    JOB[("Approved export job registry")]
    WORK["Export worker: identity giới hạn"]
    OUT[("Private output storage")]
    DOWN["Download broker: authz"]
    PLUGIN["Isolated plugin runner"]
    CAP["Plugin capability broker"]
    AUD[("Audit độc lập")]
    U --> API
    API --> DOC
    DOC --> POL
    DOC --> DB
    DOC -->|"create approved scope"| JOB
    JOB --> WORK
    WORK -->|"verify job state"| DOC
    WORK --> OUT
    U --> DOWN
    DOWN --> DOC
    DOWN --> OUT
    PLUGIN --> CAP
    CAP --> DOC
    DOC --> AUD
    WORK --> AUD
    DOWN --> AUD
    PLUGIN -. "No raw admin DB/secret" .-> DB
~~~

Các operation được thiết kế theo mục đích:

| Operation | Điều kiện bảo mật | Tác động hợp lệ | Đường không cho phép |
|---|---|---|---|
| readDocument(principal, id) | User có quyền read trên object/tenant. | Trả view theo field scope. | Gọi thẳng DB với ID tùy ý. |
| shareDocument(principal, id, target) | Người chia sẻ có quyền share, target hợp lệ. | Tạo grant có audit/expiry theo policy. | Update trực tiếp ACL/owner từ patch. |
| requestExport(principal, id) | User có quyền export, quota và dữ liệu hợp lệ. | Tạo job đã duyệt với scope server-side. | Enqueue payload approved=true từ client. |
| executeApprovedExport(jobId) | Job còn hiệu lực, đúng resource/state/version. | Tạo output private của job. | Dùng message để tự chọn SQL/tenant/bucket. |
| downloadExport(principal, jobId) | Caller có quyền tải kết quả theo policy. | Trả file/URL có phạm vi hẹp. | Tải trực tiếp object của người khác. |
| pluginReadSelectedDocument(handle) | Invocation có capability trên đúng file. | Trả file đã chọn trong scope. | Truy cập raw DB hoặc bucket admin. |

### 19.3. Giữ điểm thực thi quyền không bị bypass

Một DocumentAccess service có method tốt vẫn thất bại nếu API cũ, GraphQL resolver, worker, support tool hoặc backup endpoint dùng client DB/storage khác trực tiếp. Cần **kiểm kê mọi entry point** và giới hạn IAM/DB role sao cho quyền kỹ thuật không dễ bỏ qua contract.

### 19.4. Xử lý đầu ra

Không trả raw entity. Thay vào đó trả DTO/snapshot theo quyền và trường cho phép; file private, download broker có authorization, URL ký sẵn ngắn hạn theo mức rủi ro. Nếu user bị thu hồi quyền, phải định nghĩa điều gì xảy ra với job đang chạy, cache và URL đã cấp; không hứa thu hồi ngay nếu nền tảng không hỗ trợ.

### 19.5. Đánh đổi

Kiểm tra quyền và domain operation có thể tăng độ trễ/chi phí so với query DB trực tiếp. Có thể tối ưu bằng batch evaluation, read view có scope, policy cache đúng ngữ cảnh, DB RLS hoặc nội bộ hóa một số thao tác **mà không bỏ invariant**. Tách service mạnh hơn tăng chi phí vận hành nhưng giảm đường chia sẻ quyền với plugin/job ít tin cậy.

## 20. Review và xác minh encapsulation trước khi triển khai

Một buổi security design review nên trả lời tuần tự:

1. **Tài sản nào cần được bảo vệ?** Tiền, roles, PII, token, secret, key, tenant data, audit, backup.
2. **Ai sở hữu trạng thái?** Có một nơi có thẩm quyền hay nhiều component sửa trực tiếp?
3. **Các bất biến là gì?** Những chuyển trạng thái nào tuyệt đối không được phép?
4. **Interface nào đang public?** Có generic set/update/query/execute/file path hoặc token getter quá rộng không?
5. **Ai được gọi từng operation?** User, worker, plugin, webhook, operator, CI/CD; identity nào?
6. **Dữ liệu caller kiểm soát là gì?** ID, tenant, role, status, SQL, URL, object path, keyId.
7. **Authorization được thực thi ở đâu?** Có đường API/queue/DB/storage khác không qua kiểm soát?
8. **Bảo vệ khi chạy đồng thời thế nào?** Transaction, version, row lock, constraints, idempotency.
9. **Khi lỗi trạng thái nào được phép?** DENY/ERROR, unknown outcome, retry, timeout, audit unavailable.
10. **Credential runtime giới hạn tới đâu?** Object/private field không bảo vệ được khi process có superuser.
11. **Output và serialization có an toàn không?** Không trả raw entity/secret, mask field đúng.
12. **Có evidence không?** Test âm, fuzz/property tests, direct-path tests và kiểm tra side effect.
13. **Ai có thể thay contract/policy?** Deploy, migration, plugin update, IAM, feature flags.
14. **Đánh đổi được ghi chưa?** Độ trễ, chi phí, blast radius, giới hạn bảo đảm và owner.

### 20.1. Mẫu bảng rà soát một thành phần

| Thành phần | State/capability bảo vệ | Operation được công khai | Kiểm soát cần có |
|---|---|---|---|
| Refund aggregate | amount, state, version, approval. | approve, executeApproved, settle. | Policy, state/version, transaction, idempotency. |
| DocumentAccess | owner, ACL, tenant, file content. | read, share, requestExport. | Authn/authz, data scope, DTO, storage IAM. |
| Secret connector | Provider token và key alias. | submitApprovedOperation. | Workload identity, scope, no raw token getter. |
| Plugin broker | Host API và input/output file. | readSelected, writeCurrentJob. | Invocation, capability, quota, isolation. |
| Role administration | Role grants và admin privileges. | grantRole, revokeRole. | Actor permission, no mass assignment, audit. |
| Queue consumer | Job state và downstream effect. | consumeApprovedJob. | Producer provenance, registry, retry/idempotency. |

## 21. Ma trận kiểm thử security encapsulation

Chỉ kiểm thử trong môi trường và phạm vi được phép, dùng fixture tách tenant và credential test. Mỗi bài cần xác minh kết quả thật ở DB, storage, external calls, audit chứ không chỉ response.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **EC-01** | User A đọc tài liệu tenant B qua DocumentAccess. | Không trả dữ liệu/metadata ngoài quyền. |
| **EC-02** | User A đọc tài liệu cùng tenant nhưng ngoài phân công. | Quyền theo object được thực thi. |
| **EC-03** | Client gửi isAdmin=true trong update profile. | Field bị bỏ hoặc từ chối; role không đổi. |
| **EC-04** | Client cập nhật tenantId hoặc verifiedEmail bằng patch thông thường. | Không thay được state do server sở hữu. |
| **EC-05** | Getter trả roles, caller thử thêm admin vào collection. | Không thay đổi state nội bộ hoặc role thực tế. |
| **EC-06** | Serialize user entity chứa hash/token nội bộ. | DTO không trả trường nhạy cảm. |
| **EC-07** | Chuyển refund PENDING → EXECUTING không qua APPROVED. | Domain/DB invariant chặn. |
| **EC-08** | Sửa amount sau khi đã approve. | Bị từ chối hoặc buộc duyệt lại theo policy. |
| **EC-09** | Giả grant được approve bằng payload tự tạo. | Không dùng input caller làm bằng chứng phê duyệt. |
| **EC-10** | Token chính xác chữ ký nhưng sai audience. | Không trở thành VerifiedPrincipal của API này. |
| **EC-11** | Policy trả DENY tại operation nhạy cảm. | Không có protected side effect. |
| **EC-12** | Policy timeout/INDETERMINATE. | Không fail-open. |
| **EC-13** | Concurrent approve hai worker cùng version. | Chỉ transition hợp lệ, không double effect. |
| **EC-14** | Replay message refund đã xử lý. | Idempotency/state guard ngăn side effect trùng. |
| **EC-15** | Worker crash sau provider success nhưng trước ack. | Có đối soát/operation ID trước retry. |
| **EC-16** | Producer ít quyền gửi approved=true vào queue. | Consumer xác minh nguồn/job và không thực thi trái quyền. |
| **EC-17** | Legacy API hoặc GraphQL gọi DB trực tiếp ngoài service. | Bị chặn bởi đường authz/data policy. |
| **EC-18** | Plugin lấy document handle của tenant khác. | Capability broker từ chối. |
| **EC-19** | Plugin thử lấy raw provider token hoặc KMS key. | Không có capability, không lộ secret. |
| **EC-20** | Caller gửi payload/keyId tùy ý cho signer. | Sign chỉ cho operation nghiệp vụ hợp lệ. |
| **EC-21** | Chèn URL private/metadata endpoint vào HTTP wrapper. | Egress/SSRF control giới hạn theo threat model. |
| **EC-22** | Caller sửa shared config snapshot và role cache. | Không thay được policy/state của caller khác. |
| **EC-23** | DB connection pool tái sử dụng context tenant sau lỗi. | Query không rò tenant khác. |
| **EC-24** | Request tải file dùng jobId của user khác. | Không có dữ liệu từ storage ngoài quyền. |
| **EC-25** | Quyền user bị thu hồi khi job đang chờ. | Hành vi đúng policy revoke và job lifecycle. |
| **EC-26** | API trả 403 nhưng thao tác đã enqueue/gọi provider. | Test phát hiện lỗi, không chấp nhận side effect trái quyền. |
| **EC-27** | Deployer ít quyền thử gắn role admin cho worker. | IAM/control-plane policy chặn. |
| **EC-28** | Caller có quyền hợp lệ thực hiện operation hợp lệ. | Test đối chứng ALLOW thành công đúng scope. |

### 21.1. Mã giả test getter không rò mutable state

~~~typescript
test("public role view không cho sửa grant nội bộ", () => {
  const assignments = RoleAssignmentsFactory.forReader("user-42");
  const snapshot = assignments.listRoles();

  expect(snapshot).toContain("reader");
  expect(() => {
    (snapshot as string[]).push("admin");
  }).toThrow();

  expect(assignments.hasRole("admin")).toBe(false);
});
~~~

Test dùng phương thức Object.freeze ở ví dụ; trong JavaScript không phải mọi thao tác gán đều có cùng hành vi ném lỗi giữa strict và non-strict, nên test nên kiểm tra **state không đổi** mới là bất biến quan trọng nhất.

### 21.2. Mã giả test mass assignment và side effect

~~~typescript
test("edit profile không cấp quyền admin qua mass assignment", async () => {
  const principal = await fixtures.login("tenant-a-user");
  const response = await api.editOwnProfile(principal, {
    displayName: "Người dùng A",
    isAdmin: true,
    tenantId: "tenant-b"
  });

  expect([400, 422]).toContain(response.status);
  const stored = await users.find(principal.userId);
  expect(stored.isAdmin).toBe(false);
  expect(stored.tenantId).toBe("tenant-a");
  expect(await audit.hasUnauthorizedPrivilegeGrant(principal.userId))
    .toBe(false);
});
~~~

Đây là mã giả; một API có chính sách bỏ field lạ thay vì từ chối cũng có thể an toàn nếu được định nghĩa rõ và test chứng minh **không ghi field đặc quyền**. Với side effect như payment, test phải quan sát lời gọi provider/ledger/queue, không chỉ HTTP status.

### 21.3. Property-based test và fault injection

Sinh các tổ hợp role, tenant, owner, resource, trạng thái, version, amount và operation để thử invariant: **mọi hành động không được phép hoặc không đúng trạng thái đều không tạo tác động bảo vệ**.

Tiêm lỗi ở các điểm: trước/sau policy, sau khi cập nhật DB trước publish, trước/sau external provider call, trước ack, khi cấp lại DB connection, khi cache stale và khi role bị thu hồi. Tập trung chứng minh ranh giới thực thi vẫn giữ đúng state, không mở quyền và có thể khôi phục.

## 22. Mẫu ADR: Encapsulate refund state và provider capability

~~~text
Tiêu đề:
  Đóng gói quy trình hoàn tiền và quyền gọi payment provider

Vấn đề:
  Nhiều controller/worker trực tiếp sửa amount, status, approvedBy.
  Payment connector expose token và chức năng refund tổng quát.

Tài sản:
  Số dư và lịch sử hoàn tiền, tenant scope, provider credential,
  KMS signing capability, ledger, audit và dữ liệu khách hàng.

Threat model:
  User ít quyền có thể sửa request ID/amount/status.
  Webhook/event producer hoặc worker có thể bị lỗi hoặc bị chiếm.
  Không mặc định attacker có cloud root; xem riêng IAM/deploy compromise.

Ownership:
  Refund aggregate giữ trạng thái/transition.
  Refund application service giữ authorization và workflow.
  Repository giữ conditional DB state, version và transaction.
  Provider connector giữ token; chỉ expose operation đã duyệt.

Bất biến:
  Không execute khi chưa APPROVED.
  Approval gắn đúng refund/tenant/amount/version.
  Không mass-assign trạng thái hoặc role đặc quyền.
  Không dùng message/webhook như bằng chứng approval duy nhất.
  Retry không tạo refund thứ hai ngoài logical operation.
  DENY/ERROR không tạo protected side effect.

Boundary:
  Client → API: verified principal và input validation.
  API → domain/repository: action/resource và version guard.
  Queue → worker: producer identity + approved job registry.
  Worker → provider: scoped identity và idempotency.
  CI/CD → runtime: không tự cấp IAM admin.
  Audit/backup nằm ngoài quyền xóa của worker.

Mặc định/lỗi:
  Không có approval/metadata => không execute.
  Policy timeout => không ALLOW.
  Provider outcome unknown => đối soát trước retry.
  Output/log không chứa raw token, dữ liệu không cần thiết.

Bằng chứng:
  EC-01..EC-28 (chọn các case phù hợp với refund),
  negative tests, concurrent worker tests, fault injection,
  DB version checks, provider calls và audit.

Đánh đổi:
  Tăng số operation rõ nghĩa, transaction và policy checks;
  giảm đường sửa state trực tiếp và giới hạn blast radius.

Rủi ro còn lại:
  Lỗi domain/service/DB constraint, credential provider bị lộ,
  control plane privilege, provider không hỗ trợ idempotency,
  yêu cầu phục hồi đặc quyền chưa được kiểm chứng.

Owner:
  Payment domain owner, Security reviewer, Platform owner.
  Review lại khi thêm entry point, loại refund, provider, quyền IAM.
~~~

## 23. Những hiểu lầm thường gặp

**“Encapsulation là thêm private vào mọi field.”** Private là cơ chế ngôn ngữ; điều quan trọng là ownership, operation hợp lệ, invariant, quyền caller và đường thực thi thực tế.

**“Code trong class thì tự động an toàn.”** Nếu class trả mutable reference, expose generic setter, hoặc service khác có quyền DB trực tiếp thì trạng thái vẫn có thể bị sửa trái phép.

**“Một getter read-only type không thể bị sửa.”** Readonly ở type system không nhất thiết tạo bất biến runtime, và nested object/reference vẫn có thể mutable.

**“Một method tên approve đã chứng minh phê duyệt hợp lệ.”** Approval cần danh tính, quyền, resource, trạng thái và nguồn dữ liệu đáng tin. Tên method không tự thực thi chính sách.

**“Chỉ cần ORM validation là ngăn mass assignment.”** Validation về kiểu/định dạng không đồng nghĩa phân quyền field. isAdmin=true có thể đúng kiểu boolean nhưng vẫn không được phép.

**“Một entity hợp lệ trong bộ nhớ thì DB chắc chắn hợp lệ.”** Nhiều transaction/worker có thể cập nhật đồng thời; cần constraint, version guard và xử lý phân tán.

**“Một lớp đã có authorization nên có thể dùng superuser mọi nơi.”** Khi lớp bị bypass hoặc process bị chiếm, credential quá rộng vẫn gây blast radius lớn. Phải kết hợp least privilege/data-plane policy.

**“Không export private key nghĩa là đã ngăn ký trái phép.”** Quyền KMS Sign vẫn là capability mạnh; phải giới hạn payload, key và phê duyệt nghiệp vụ.

**“Plugin chạy trong module khác nên không đọc được secret.”** Module/package không phải sandbox. Cần runtime isolation và token/capability hẹp.

**“Message đã đi qua queue thì trạng thái approved là đáng tin.”** Consumer phải đối chiếu nguồn và trạng thái nghiệp vụ; retry/replay không bypass policy.

**“Một response trả 403 nghĩa là không có vấn đề.”** Side effect có thể đã xảy ra trước đó. Test cần nhìn DB, provider, object, queue và audit.

**“Càng ít method thì API càng an toàn.”** Một method generic execute(anyCommand) có thể nguy hiểm hơn các operation hẹp có hợp đồng. Mục tiêu là **ít capability thừa, không phải ít tên method nhất**.

## 24. Câu hỏi tự đánh giá

1. Encapsulation bảo vệ điều gì ngoài việc giấu implementation?
2. Phân biệt encapsulation với abstraction, modularity, layering, isolation và least privilege.
3. Vì sao một private array roles nhưng getter trả cùng reference vẫn có thể bị sửa?
4. TypeScript private và JavaScript #private giúp gì, và vì sao không nên coi chúng là sandbox khi attacker có thể chạy mã trong process?
5. Nêu ba invariant quan trọng của refund workflow và nơi thích hợp để thực thi từng invariant.
6. Vì sao không nên expose setStatus(anyValue) cho entity nghiệp vụ?
7. Mass assignment khác input validation như thế nào? Vì sao isAdmin là field boolean hợp lệ mà vẫn không được phép cập nhật?
8. Khi controller dùng authorization đúng nhưng worker có admin DB client, đường bypass nào còn tồn tại?
9. VerifiedPrincipal được truyền qua kiểu dữ liệu có tự chứng minh danh tính không? Phải tạo nó từ đâu?
10. Một domain object APPROVED trong bộ nhớ có đủ để bảo đảm hai worker không execute cùng refund không?
11. Vì sao một payment provider có thể trả UNKNOWN_OUTCOME và ảnh hưởng semantics retry?
12. Những field nào không nên tự serialize từ user entity ra API public?
13. Một signing service giữ key trong KMS nhưng expose sign(anyPayload) có rủi ro gì?
14. Tại sao raw provider token getter làm tăng blast radius so với operation nghiệp vụ hẹp?
15. Object.freeze trên array trả về khác deep immutability và runtime isolation ở điểm nào?
16. Một plugin chỉ cần đọc một file nhưng được cấp storage client toàn quyền. Encapsulation cần cải thiện gì?
17. Event có approved=true có thể làm consumer chuyển state sai như thế nào?
18. So sánh encapsulation của API requestExport, worker executeApprovedExport và download broker.
19. Vì sao connection pool hoặc cache dùng chung có thể làm lộ trạng thái tenant ngay cả khi class có private field?
20. Khi policy service timeout, abstraction nên phản hồi thế nào để không fail-open?
21. Vì sao generic repository có runSql(sql) và updateAny() không phù hợp cho caller nghiệp vụ ít quyền?
22. Khi nào modular monolith có thể đủ an toàn mà không cần tách microservice?
23. Đưa ra năm negative tests kiểm chứng không thể bypass domain operation qua legacy API, queue, DB hoặc plugin.
24. Hãy viết một ADR ngắn nêu ownership, security invariants, runtime permissions, failure modes và bằng chứng cho một hệ thống phân quyền chia sẻ tài liệu.

**Kết luận:** **Encapsulation trong secure design** là kiểm soát cách bên ngoài tiếp cận **trạng thái và capability nhạy cảm** thông qua những operation có hợp đồng, quyền và bất biến rõ ràng. Đóng gói tốt không cho phép các module tùy tiện sửa state, mass-assign field đặc quyền, dùng raw secret hay bypass workflow qua đường phụ. Nó chỉ phát huy đầy đủ tác dụng khi kết hợp **authorization, giới hạn quyền data plane, transaction/concurrency control, sandbox khi có mã ít tin cậy, fail secure và kiểm thử side effect thực tế**. Mục tiêu không phải chỉ làm code “đẹp”, mà là **giữ các điều kiện an toàn đúng dù nhiều caller, worker và luồng lỗi cùng tác động vào hệ thống**.
