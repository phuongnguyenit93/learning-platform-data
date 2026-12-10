# Đặt kiểm tra quyền đối với tài nguyên tại nơi có đủ ngữ cảnh nghiệp vụ

## 1. Quyền truy cập phụ thuộc vào actor, hành động và tài nguyên

Một nền tảng học tập có học viên, giảng viên và nhân viên hỗ trợ. Cùng một Enrollment có thể được học viên xem nếu đó là đăng ký của họ, giảng viên xem nếu họ phụ trách khóa học, còn nhân viên chỉ được thao tác khi có quyền hỗ trợ phù hợp. Chỉ kiểm tra người gọi có role LEARNER hay STAFF là chưa đủ.

Một quyết định authorization đáng tin cậy cần ngữ cảnh:

- **Actor:** ai đang thực hiện, thuộc tenant nào, có vai trò/quyền gì?
- **Action:** muốn đọc, sửa, hủy, phê duyệt hay xuất dữ liệu?
- **Resource:** tài nguyên nào, thuộc tenant/chủ sở hữu/đơn vị nào, đang ở trạng thái gì?
- **Relationship:** actor là chủ sở hữu, người phụ trách, người được ủy quyền hay người ngoài?
- **Purpose/context:** thao tác thay mặt ai, qua kênh nào, vào thời điểm nào, theo ticket hoặc lý do nào nếu chính sách yêu cầu?

Trong **Clean Architecture**, inbound adapter xác thực credential và tạo actor context. Application Use Case tập hợp actor, action và resource facts rồi gọi authorization policy phù hợp. Domain bảo vệ invariant nghiệp vụ. Persistence adapter giới hạn truy vấn và cập nhật theo tenant/version như một lớp phòng vệ bổ sung. Điểm quyết định phải nằm tại nơi hiểu được **ý nghĩa nghiệp vụ của hành động và quan hệ với tài nguyên**, không chỉ nơi nhìn thấy HTTP request hoặc database row.

Ví dụ xuyên suốt: học viên xem Enrollment của mình; giảng viên xem Enrollment của khóa mình phụ trách; nhân viên hỗ trợ hủy Enrollment thay học viên khi có quyền chuyên biệt.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt authentication, coarse-grained authorization, resource-level authorization và business invariant.
2. Xác định ngữ cảnh cần thiết để quyết định quyền tại Use Case.
3. Thiết kế policy dựa trên role, attribute và relationship mà không đưa framework vào Domain.
4. Giới hạn dữ liệu theo tenant và quyền ngay trong repository/query.
5. Xử lý quyền thay mặt, quyền bị thu hồi và truy cập dữ liệu nhạy cảm.
6. Bảo vệ thao tác ghi trước TOCTOU và cập nhật đồng thời.
7. Kiểm thử ma trận quyền, tenant isolation, deny-by-default và audit.

## 2. Không đồng nhất role với quyền trên một resource

Các khái niệm sau trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Ai đang gọi? | Subject trong token đã được xác minh |
| Role | Actor thuộc nhóm nào? | LEARNER, INSTRUCTOR, SUPPORT |
| Permission | Actor được thực hiện loại hành động nào? | enrollment:cancel:any |
| Relationship | Actor có quan hệ gì với resource? | Học viên sở hữu Enrollment; giảng viên phụ trách Course |
| Attribute | Thuộc tính nào ảnh hưởng quyết định? | tenantId, trạng thái, mức phân loại dữ liệu |
| Business invariant | Trạng thái có cho phép chuyển đổi không? | Enrollment chưa hoàn tất và còn trong thời hạn hủy |

Role thường hữu ích cho quyền ở mức chức năng, nhưng không đủ để quyết định quyền trên từng object. Hai người đều có role LEARNER nhưng chỉ một người sở hữu một Enrollment cụ thể. Một giảng viên có thể xem đăng ký của khóa mình dạy nhưng không phải mọi khóa trong tenant.

### 2.1. RBAC, ABAC và ReBAC

- **RBAC (Role-Based Access Control):** quyết định dựa trên role/permission. Ví dụ SUPPORT có quyền mở màn hình hỗ trợ.
- **ABAC (Attribute-Based Access Control):** quyết định dựa trên thuộc tính actor, resource, action và môi trường. Ví dụ chỉ xem dữ liệu thuộc tenant đang hoạt động và không bị giới hạn bảo mật.
- **ReBAC (Relationship-Based Access Control):** quyết định dựa trên quan hệ giữa actor và resource. Ví dụ giảng viên được xem Enrollment nếu phụ trách Course chứa Enrollment đó.

Hệ thống thực tế thường kết hợp cả ba. Role có thể cho phép gọi chức năng; relationship và attributes quyết định quyền với object cụ thể; Domain tiếp tục kiểm tra trạng thái hợp lệ.

## 3. Đặt quyết định ở đúng ranh giới

Quy ước A → B trong sơ đồ là **mã nguồn A phụ thuộc vào B**.

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile / Partner"]
  AUTH["Inbound Adapter: xác minh credential"]
  ACTOR["Authenticated Actor"]
  UC["Application Use Case"]
  POLICY["Resource Authorization Policy"]
  FACTS["Resource facts / relationships"]
  DOMAIN["Domain invariant"]
  PORT["Repository / Authorization Port"]
  ADAPTER["Infrastructure Adapter"]
  DB["Database / Identity provider"]
  CLIENT --> AUTH
  AUTH --> ACTOR
  ACTOR --> UC
  UC --> POLICY
  UC --> DOMAIN
  UC --> PORT
  ADAPTER --> PORT
  ADAPTER --> DB
  FACTS --> POLICY
~~~

| Nơi | Trách nhiệm authorization phù hợp | Không nên làm |
| --- | --- | --- |
| Inbound adapter | Xác minh credential; chặn request thiếu scope/permission thô nếu contract cho phép | Tự quyết định quyền trên mọi Enrollment |
| Application Use Case | Tập hợp actor/action/resource facts; gọi policy; quyết định flow và audit | Đọc HTTP header hoặc gọi SQL trực tiếp |
| Authorization policy | Đánh giá role, attribute, relationship theo contract nghiệp vụ | Phụ thuộc Express, ORM hoặc token SDK |
| Domain Entity/Policy | Bảo vệ invariant và chuyển trạng thái hợp lệ | Kiểm tra JWT, session cookie hoặc HTTP role |
| Repository/DB adapter | Query theo tenant/scope; conditional write; giới hạn dữ liệu trả về | Là nơi duy nhất quyết định ý nghĩa quyền |
| Composition Root | Lắp policy/authorization port và implementation | Rải nhánh theo môi trường trong Use Case |

**Không có một lớp duy nhất đủ để bảo vệ mọi thứ.** Controller không có đủ dữ kiện về quan hệ và trạng thái resource; database không nên tự diễn giải toàn bộ ý nghĩa nghiệp vụ. Use Case là nơi điều phối, còn policy chuyên biệt có thể được đặt ở Application hoặc Domain tùy quyền đó có phải khái niệm cốt lõi của miền hay không.

## 4. Xây dựng authorization context

Context nên chứa đúng dữ liệu cần để ra quyết định, có nguồn gốc đáng tin và không mang theo object framework.

~~~ts
// src/application/security/authorization-context.ts
export type ActorContext = Readonly<{
  subjectId: string;
  tenantId: string;
  roles: readonly ("LEARNER" | "INSTRUCTOR" | "SUPPORT")[];
  permissions: readonly string[];
}>;

export type EnrollmentResourceFacts = Readonly<{
  enrollmentId: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
  instructorIds: readonly string[];
  classification: "NORMAL" | "RESTRICTED";
  version: number;
}>;

export type ResourceAction =
  | "enrollment:read"
  | "enrollment:cancel"
  | "enrollment:export";

export type AuthorizationContext = Readonly<{
  actor: ActorContext;
  action: ResourceAction;
  resource: EnrollmentResourceFacts;
  occurredAt: Date;
  purpose?: "SELF_SERVICE" | "TEACHING" | "SUPPORT_CASE";
}>;
~~~

ActorContext phải được tạo từ authentication boundary đã xác minh. Không lấy tenantId, roles hoặc permissions từ request body. Resource facts phải được lấy từ nguồn tin cậy theo phạm vi phù hợp; không dùng bản sao do client gửi để quyết định quyền.

Không nên nhồi toàn bộ JWT claims, HTTP request, database row hoặc dữ liệu cá nhân vào context. Chỉ truyền các facts cần cho policy, ưu tiên immutable value để quyết định dễ kiểm thử và audit.

## 5. Policy quyết định quyền trên đúng tài nguyên

Ví dụ một policy cho Enrollment:

~~~ts
// src/application/security/enrollment-access-policy.ts
import type {
  AuthorizationContext,
} from "./authorization-context";

export type AccessDecision =
  | { allowed: true; reason: "OWNER" | "ASSIGNED_INSTRUCTOR" | "SUPPORT_PERMISSION" }
  | { allowed: false; reason: "TENANT_MISMATCH" | "NO_RELATIONSHIP" | "INSUFFICIENT_PERMISSION" | "RESTRICTED_RESOURCE" };

export class EnrollmentAccessPolicy {
  decide(context: AuthorizationContext): AccessDecision {
    const { actor, action, resource } = context;

    if (actor.tenantId !== resource.tenantId) {
      return { allowed: false, reason: "TENANT_MISMATCH" };
    }

    const restrictedPermission = action === "enrollment:export"
      ? "enrollment:restricted:export"
      : "enrollment:restricted:read";
    if (
      resource.classification === "RESTRICTED" &&
      (action === "enrollment:read" || action === "enrollment:export") &&
      !actor.permissions.includes(restrictedPermission)
    ) {
      return { allowed: false, reason: "RESTRICTED_RESOURCE" };
    }

    if (
      actor.roles.includes("LEARNER") &&
      actor.subjectId === resource.learnerId &&
      (action === "enrollment:read" || action === "enrollment:cancel")
    ) {
      return { allowed: true, reason: "OWNER" };
    }

    if (
      actor.roles.includes("INSTRUCTOR") &&
      resource.instructorIds.includes(actor.subjectId) &&
      action === "enrollment:read"
    ) {
      return { allowed: true, reason: "ASSIGNED_INSTRUCTOR" };
    }

    if (actor.roles.includes("SUPPORT")) {
      if (actor.permissions.includes(action + ":any")) {
        return { allowed: true, reason: "SUPPORT_PERMISSION" };
      }
      return { allowed: false, reason: "INSUFFICIENT_PERMISSION" };
    }

    return { allowed: false, reason: "NO_RELATIONSHIP" };
  }
}
~~~

Đây là policy minh họa. Trong hệ thống thật cần xác định rõ role/permission semantics, actor có thể có nhiều role hay không, quyền nào cho phép đọc restricted resource, và quyền support có bị giới hạn theo ticket hay thời hạn không. Không tự động cấp quyền cao hơn chỉ vì actor có nhiều role.

### 5.1. Authorization khác business invariant

Policy ở trên trả lời **ai được thực hiện hành động trên resource**. Nó không quyết định Enrollment có thể chuyển trạng thái hay không.

Ví dụ:

- Học viên là chủ Enrollment nên được phép yêu cầu hủy.
- Nhưng nếu Enrollment đã hoàn tất hoặc đã quá hạn, Domain vẫn có thể từ chối chuyển trạng thái.
- Giảng viên có quyền đọc Enrollment không đồng nghĩa được quyền sửa điểm hoặc hủy đăng ký.

Giữ hai quyết định riêng giúp policy quyền truy cập không biến thành nơi chứa toàn bộ nghiệp vụ.

## 6. Use Case là nơi tập hợp đủ ngữ cảnh

Use Case biết hành động đang thực hiện, actor đã xác thực và có thể lấy resource facts qua port. Vì vậy nó là nơi phù hợp để phối hợp policy.

~~~ts
// src/application/view-enrollment.ts
import type {
  ActorContext, EnrollmentResourceFacts,
} from "./security/authorization-context";
import { EnrollmentAccessPolicy } from
  "./security/enrollment-access-policy";

export interface EnrollmentAccessReader {
  findFactsInTenant(
    enrollmentId: string,
    tenantId: string,
  ): Promise<EnrollmentResourceFacts | null>;
}

export interface EnrollmentViewReader {
  getView(input: {
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }): Promise<{
    enrollmentId: string;
    courseName: string;
    status: string;
  } | null>;
}

export class ResourceNotVisible extends Error {}

export class ViewEnrollment {
  constructor(
    private readonly accessReader: EnrollmentAccessReader,
    private readonly viewReader: EnrollmentViewReader,
    private readonly policy: EnrollmentAccessPolicy,
    private readonly clock: { now(): Date },
  ) {}

  async execute(input: {
    actor: ActorContext;
    enrollmentId: string;
  }) {
    const facts = await this.accessReader.findFactsInTenant(
      input.enrollmentId,
      input.actor.tenantId,
    );
    if (!facts) throw new ResourceNotVisible();

    const decision = this.policy.decide({
      actor: input.actor,
      action: "enrollment:read",
      resource: facts,
      occurredAt: this.clock.now(),
      purpose: input.actor.roles.includes("INSTRUCTOR")
        ? "TEACHING"
        : "SELF_SERVICE",
    });
    if (!decision.allowed) throw new ResourceNotVisible();

    const view = await this.viewReader.getView({
      enrollmentId: facts.enrollmentId,
      tenantId: facts.tenantId,
      expectedVersion: facts.version,
    });
    if (!view) throw new ResourceNotVisible();
    return view;
  }
}
~~~

Ví dụ dùng ResourceNotVisible để che giấu việc resource tồn tại với người không có quyền. Nếu sản phẩm cần phân biệt rõ “có resource nhưng bị cấm” với “không tồn tại”, có thể dùng lỗi khác và ánh xạ 403; đây là quyết định public contract và threat model.

EnrollmentViewReader.getView trong ví dụ phải truy vấn đồng thời theo enrollmentId, tenantId và expectedVersion; không được chỉ tìm bằng ID. Nếu không còn hàng khớp, adapter trả null để Use Case không công bố projection dựa trên facts cũ. Một lựa chọn khác là đọc facts và projection trong cùng transaction/snapshot. Với quan hệ giảng viên-course, schema nên bảo vệ tenant consistency bằng foreign key phù hợp hoặc adapter phải kiểm tra scope của quan hệ khi lấy facts.

Ví dụ điều kiện truy vấn của view adapter:

~~~ts
const row = await db.enrollment.findFirst({
  where: {
    id: input.enrollmentId,
    tenantId: input.tenantId,
    version: input.expectedVersion,
  },
  select: {
    id: true,
    course: { select: { name: true } },
    status: true,
  },
});
return row && {
  enrollmentId: row.id,
  courseName: row.course.name,
  status: row.status,
};
~~~

### 6.1. Vì sao không kiểm tra quyền chỉ trong controller?

Controller có thể biết token và route, nhưng thường không biết:

- Enrollment thuộc learner nào.
- Giảng viên nào được phân công cho Course.
- Resource có classification hạn chế không.
- Một thao tác support có ticket/ủy quyền còn hiệu lực không.
- Trạng thái hiện tại có ảnh hưởng đến quyền hoặc mục đích xử lý không.

Nếu mỗi controller tự tải dữ liệu và viết policy riêng, các giao diện web, CLI, GraphQL và message consumer dễ có quy tắc khác nhau. Đặt quyết định tại Use Case/policy dùng chung giúp mọi inbound adapter đi qua cùng một kiểm tra.

## 7. Query theo scope và chỉ tải dữ liệu cần thiết

Application policy cần facts đáng tin, nhưng repository cũng nên giới hạn dữ liệu theo tenant để giảm bề mặt truy cập.

~~~ts
// src/adapters/db/prisma-enrollment-access-reader.ts
export class PrismaEnrollmentAccessReader
  implements EnrollmentAccessReader {
  constructor(private readonly db: PrismaClient) {}

  async findFactsInTenant(
    enrollmentId: string,
    tenantId: string,
  ): Promise<EnrollmentResourceFacts | null> {
    const row = await this.db.enrollment.findFirst({
      where: { id: enrollmentId, tenantId },
      select: {
        id: true,
        tenantId: true,
        learnerId: true,
        courseId: true,
        classification: true,
        version: true,
        course: {
          select: {
            instructorAssignments: {
              select: { instructorId: true },
            },
          },
        },
      },
    });
    if (!row) return null;
    return {
      enrollmentId: row.id,
      tenantId: row.tenantId,
      learnerId: row.learnerId,
      courseId: row.courseId,
      classification: row.classification,
      version: row.version,
      instructorIds: row.course.instructorAssignments.map(
        (assignment) => assignment.instructorId,
      ),
    };
  }
}
~~~

PrismaClient và schema là chi tiết adapter. Projection chỉ lấy facts cần cho policy, không tải toàn bộ Enrollment hoặc dữ liệu nhạy cảm không liên quan.

### 7.1. Không chỉ dựa vào policy trong memory

Nếu query trước tiên lấy mọi Enrollment theo ID rồi mới lọc bằng policy, ứng dụng có thể vô tình log, cache hoặc truyền dữ liệu ngoài tenant qua các lớp khác trước khi từ chối. Query scoped giảm rủi ro này.

Tuy vậy, query scoped **không thay thế policy**. Ví dụ giảng viên và học viên cùng tenant vẫn có thể truy vấn được resource theo tenant; policy mới xác định relationship nào cho phép hành động nào.

### 7.2. Row-Level Security là lớp phòng vệ bổ sung

Database Row-Level Security (RLS) có thể buộc mọi query chỉ thấy hàng thuộc tenant/session context. Đây là defense in depth hữu ích, nhưng cần quản lý transaction/session context cẩn thận với connection pool và background worker. RLS không nên là nơi duy nhất lưu toàn bộ quy tắc nghiệp vụ như giảng viên phụ trách khóa nào hoặc nhân viên được xử lý ticket nào.

## 8. Quyền đọc, quyền ghi và dữ liệu nhạy cảm

Một actor được phép xem một resource không mặc nhiên được phép sửa hoặc export nó. Quyền nên được xác định theo **action cụ thể**:

| Actor/relationship | Read | Cancel | Export restricted |
| --- | --- | --- | --- |
| Học viên sở hữu Enrollment | Có | Có nếu Use Case/Domain cho phép | Không mặc định |
| Học viên khác cùng tenant | Không | Không | Không |
| Giảng viên phụ trách Course | Có theo scope giảng dạy | Không mặc định | Theo permission riêng |
| Nhân viên hỗ trợ có permission | Theo phạm vi hỗ trợ | Có thể, nếu policy cho phép | Chỉ khi có quyền chuyên biệt |

### 8.1. Field-level authorization

Đôi khi actor được xem Enrollment nhưng không được xem mọi field, ví dụ thông tin liên hệ hoặc dữ liệu hỗ trợ. Khi đó:

- Tách projection/read model theo capability hoặc actor scope.
- Presenter dùng allowlist field rõ ràng.
- Không tải field nhạy cảm nếu query không cần.
- Kiểm thử cả field-level disclosure, không chỉ status 200/403.

Không trả toàn bộ entity rồi dựa vào frontend ẩn một vài field. Client có thể đọc raw JSON từ network.

## 9. Quyền thay mặt và delegation

Nhân viên hỗ trợ có thể được phép thao tác thay học viên. Cần giữ riêng ba danh tính:

- **Actor:** nhân viên thực hiện hành động.
- **Subject:** học viên được thao tác thay mặt.
- **Resource owner:** chủ sở hữu resource.

Không giả mạo actor thành learner để policy owner pass. Thay vào đó, biểu diễn delegation:

~~~ts
export type DelegationContext = Readonly<{
  actorId: string;
  subjectId: string;
  tenantId: string;
  permission: "enrollment:cancel:on-behalf";
  supportCaseId: string;
  expiresAt: Date;
}>;
~~~

Use Case xác minh delegation qua Authorization Port hoặc policy được lắp ở Application. Cần kiểm tra tenant, permission, thời hạn, trạng thái ticket và resource scope. Audit phải ghi cả actor lẫn subject, cùng lý do nếu chính sách yêu cầu.

Một permission chung kiểu SUPPORT không đủ để cấp mọi quyền thay mặt. Delegation nên có **phạm vi và thời hạn tối thiểu cần thiết**.

## 10. Khi authorization phụ thuộc dịch vụ bên ngoài

Một hệ thống có thể dùng Policy Decision Point (PDP) hoặc authorization service tập trung. Application gọi qua port do phía trong định nghĩa:

~~~ts
export type AuthorizationRequest = Readonly<{
  actorId: string;
  tenantId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  relationshipFacts: Readonly<Record<string, string>>;
}>;

export type AuthorizationResponse =
  | { decision: "ALLOW"; policyVersion: string }
  | { decision: "DENY"; reasonCode: string; policyVersion: string };

export interface AuthorizationGateway {
  decide(input: AuthorizationRequest): Promise<AuthorizationResponse>;
}
~~~

Use Case có thể dùng gateway khi policy quá lớn, cần quản trị tập trung hoặc được chia sẻ giữa nhiều service. Không gọi SDK của PDP trực tiếp từ Domain Entity.

### 10.1. DENY khác với service unavailable

- **DENY:** policy engine đã đánh giá và từ chối.
- **UNAVAILABLE/TIMEOUT:** không thể có quyết định đáng tin.

Khi không xác minh được quyền, mặc định **fail closed**: không cho phép hành động. Tuy nhiên, nên báo dependency unavailable/503 ở giao diện phù hợp thay vì giả vờ rằng policy đã DENY; điều này giúp vận hành và retry đúng.

### 10.2. Cache quyền cần có giới hạn

Cache quyết định ALLOW có thể tạo cửa sổ truy cập sau khi quyền bị thu hồi. Nếu dùng cache:

- Xác định TTL theo mức nhạy cảm.
- Gắn tenant, actor, action, resource và policy version vào cache key.
- Có cơ chế invalidation hoặc epoch/version khi quyền đổi.
- Không cache quyết định cho resource nhạy cảm quá thời hạn chấp nhận.
- Không dùng cache lỗi hoặc timeout như một ALLOW.

Đừng cache một kết quả actor X can read resource Y chỉ theo role; resource relationship có thể khác nhau giữa từng object.

## 11. Bảo vệ thao tác ghi tại thời điểm commit

Quyết định quyền ở Use Case có thể trở nên cũ trước lúc ghi. Ví dụ, giảng viên vừa bị gỡ khỏi Course nhưng request cập nhật điểm vẫn đang chạy.

Các cách giảm TOCTOU tùy yêu cầu:

1. Thực hiện đọc facts, quyết định policy và ghi trong cùng transaction/consistent snapshot khi quan hệ nằm trong cùng database.
2. Dùng version/conditional update để không ghi nếu resource hoặc assignment đã thay đổi.
3. Với authorization service độc lập, truyền policy version/authorization epoch và xác định độ trễ thu hồi được chấp nhận.
4. Với thao tác đặc biệt nhạy cảm, có thể cần re-check quyền sát thời điểm commit hoặc lock phù hợp.

Ví dụ cập nhật có điều kiện:

~~~sql
UPDATE enrollments
SET status = 'CANCELLED',
    version = version + 1
WHERE id = :enrollment_id
  AND tenant_id = :tenant_id
  AND learner_id = :actor_id
  AND version = :expected_version
  AND status IN ('PENDING', 'CONFIRMED');
~~~

SQL trên là một **defense-in-depth** cho nhánh học viên tự hủy. Nó không thể đại diện cho mọi nhánh giảng viên/nhân viên; mỗi capability có thể cần query/command riêng với scope chính xác. Row count bằng 0 cần được diễn giải theo contract, không tự động khẳng định resource không tồn tại.

## 12. Audit và observability cho quyết định quyền

Với hành động nhạy cảm, audit event nên ghi:

- Actor ID và subject ID nếu thao tác thay mặt.
- Action, resource type và resource ID.
- Tenant/scope được đánh giá.
- Decision ALLOW/DENY và reason code đã chuẩn hóa.
- Policy version hoặc nguồn quyết định.
- Timestamp, correlation ID và client/service identity phù hợp.

Không ghi token, credential, toàn bộ resource snapshot hoặc dữ liệu cá nhân không cần thiết. Log deny không nên chứa nội dung khiến một người dùng khác biết resource ngoài quyền của họ tồn tại.

Metric hữu ích gồm số quyết định deny theo action/reason, authorization service latency/error, tỷ lệ cache hit, và số lần conditional write thất bại. Tránh dùng ID cá nhân làm metric label có cardinality cao.

## 13. Kiểm thử authorization theo ma trận

Không chỉ test một trường hợp owner được phép. Hãy kiểm thử các chiều actor, action, relationship, tenant và resource classification.

### 13.1. Unit test policy

~~~ts
import { describe, it, expect } from "vitest";

const policy = new EnrollmentAccessPolicy();
const resource: EnrollmentResourceFacts = {
  enrollmentId: "enr-1",
  tenantId: "school-1",
  learnerId: "learner-1",
  courseId: "course-1",
  instructorIds: ["teacher-1"],
  classification: "NORMAL",
  version: 3,
};

describe("EnrollmentAccessPolicy", () => {
  it("cho phép học viên đọc Enrollment của mình", () => {
    const decision = policy.decide({
      actor: {
        subjectId: "learner-1",
        tenantId: "school-1",
        roles: ["LEARNER"],
        permissions: [],
      },
      action: "enrollment:read",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision.allowed).toBe(true);
  });

  it("từ chối học viên khác cùng tenant", () => {
    const decision = policy.decide({
      actor: {
        subjectId: "learner-2",
        tenantId: "school-1",
        roles: ["LEARNER"],
        permissions: [],
      },
      action: "enrollment:read",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: false,
      reason: "NO_RELATIONSHIP",
    });
  });

  it("cho phép giảng viên phụ trách đọc, nhưng không tự cho phép hủy", () => {
    const actor = {
      subjectId: "teacher-1",
      tenantId: "school-1",
      roles: ["INSTRUCTOR"] as const,
      permissions: [],
    };
    const context = {
      actor,
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    };
    expect(policy.decide({
      ...context,
      action: "enrollment:read",
    }).allowed).toBe(true);
    expect(policy.decide({
      ...context,
      action: "enrollment:cancel",
    }).allowed).toBe(false);
  });

  it("từ chối khác tenant kể cả khi actor là owner theo subject ID", () => {
    const decision = policy.decide({
      actor: {
        subjectId: "learner-1",
        tenantId: "school-2",
        roles: ["LEARNER"],
        permissions: [],
      },
      action: "enrollment:read",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: false,
      reason: "TENANT_MISMATCH",
    });
  });

  it("yêu cầu permission riêng khi đọc dữ liệu restricted", () => {
    const restricted = { ...resource, classification: "RESTRICTED" as const };
    const actor = {
      subjectId: "learner-1",
      tenantId: "school-1",
      roles: ["LEARNER"] as const,
      permissions: [],
    };
    const decision = policy.decide({
      actor,
      action: "enrollment:read",
      resource: restricted,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: false,
      reason: "RESTRICTED_RESOURCE",
    });
  });

  it("chỉ cho support hủy khi có permission đúng action", () => {
    const actor = {
      subjectId: "support-1",
      tenantId: "school-1",
      roles: ["SUPPORT"] as const,
      permissions: ["enrollment:cancel:any"],
    };
    const decision = policy.decide({
      actor,
      action: "enrollment:cancel",
      resource,
      occurredAt: new Date("2026-12-10T00:00:00Z"),
    });
    expect(decision).toEqual({
      allowed: true,
      reason: "SUPPORT_PERMISSION",
    });
  });
});
~~~

### 13.2. Test Use Case không trả dữ liệu khi policy deny

~~~ts
import { vi, it, expect } from "vitest";

it("không gọi reader dữ liệu nhạy cảm sau khi policy từ chối", async () => {
  const viewReader = { getView: vi.fn() };
  const accessReader = {
    findFactsInTenant: async () => resource,
  };
  const useCase = new ViewEnrollment(
    accessReader,
    viewReader,
    policy,
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    actor: {
      subjectId: "learner-2",
      tenantId: "school-1",
      roles: ["LEARNER"],
      permissions: [],
    },
    enrollmentId: "enr-1",
  })).rejects.toBeInstanceOf(ResourceNotVisible);

  expect(viewReader.getView).not.toHaveBeenCalled();
});
~~~

Ví dụ dùng Vitest và các fixture ở phần trên; test kiểm tra Application không tải projection nhạy cảm sau khi policy deny. Trong dự án thật cần typed interfaces đầy đủ cho fake.

### 13.3. Integration/security tests

Với database test và inbound adapter thật, cần xác minh:

- Actor tenant A không thể đọc hoặc sửa resource tenant B.
- Học viên cùng tenant nhưng khác owner không thể truy cập.
- Giảng viên chỉ truy cập course được phân công.
- Permission restricted không bị bỏ qua qua endpoint export hoặc batch.
- Field nhạy cảm không xuất hiện trong response khi actor chỉ có quyền xem cơ bản.
- Query không tải dữ liệu ngoài tenant; RLS hoạt động nếu hệ thống dùng RLS.
- Quyền bị thu hồi và cập nhật đồng thời có hành vi đúng theo consistency contract.
- Message/CLI adapter cũng gọi cùng Application policy, không có đường tắt.

Kiểm thử cần xác nhận cả response, side effect, database state và audit event. Chỉ kiểm tra HTTP 403 chưa chứng minh dữ liệu không bị tải hoặc log sai trước khi từ chối.

## 14. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Chỉ kiểm tra role trong controller | Không bảo vệ object ownership/relationship | Policy nhận actor, action và resource facts tại Use Case |
| Tin tenantId/ownerId từ client | Truy cập chéo tenant | Lấy actor từ identity boundary; resource facts từ repository |
| Chỉ lọc trong frontend | API vẫn trả dữ liệu trái quyền | Authorization server-side và projection allowlist |
| Chỉ dựa vào database RLS | Không biểu diễn đủ relationship/business context | Use Case policy + RLS làm defense in depth |
| Policy nằm rải trong nhiều controller | Các giao diện cho kết quả khác nhau | Policy/application capability dùng chung |
| Cho phép mọi action vì actor là owner | Owner có thể vượt business permission | Quyết định theo action cụ thể |
| Quyền support không giới hạn | Privilege escalation và khó audit | Delegation có scope, expiry, ticket và audit |
| PDP timeout được coi là ALLOW | Fail open | Fail closed, phân biệt DENY với UNAVAILABLE |
| Cache ALLOW không có expiry/version | Quyền cũ tồn tại sau thu hồi | TTL, policy version và invalidation |
| Check quyền rồi ghi vô điều kiện | TOCTOU/lost update | Transaction, version và conditional write |
| Chỉ test happy path | Bỏ sót tenant/object disclosure | Ma trận quyền và integration/security tests |

## 15. Checklist review

- [ ] Actor được tạo từ credential đã xác minh; client không tự khai roles/permissions/tenant.
- [ ] Quyết định nêu rõ actor, action, resource và relationship/attributes cần thiết.
- [ ] Coarse permission ở adapter không thay object-level policy.
- [ ] Use Case tập hợp đủ ngữ cảnh và gọi policy dùng chung.
- [ ] Domain invariant được tách khỏi authorization decision.
- [ ] Repository query có tenant/scope và chỉ trả facts cần thiết.
- [ ] Read, write, export và admin action có quyền riêng phù hợp.
- [ ] Deny và authorization service unavailable được phân biệt; mặc định fail closed.
- [ ] Delegation giữ riêng actor/subject, có scope/expiry/audit.
- [ ] Field nhạy cảm chỉ được query/serialize khi có quyền.
- [ ] Ghi dữ liệu có transaction/version/conditional check khi cần.
- [ ] Cache authorization có TTL, scope key và policy version/invalidation.
- [ ] Audit ghi decision có cấu trúc mà không lộ secret/dữ liệu thừa.
- [ ] Unit tests bao phủ owner, non-owner, role, action, tenant và restricted data.
- [ ] Integration tests xác minh side effect, tenant isolation và truy cập qua mọi adapter.

## 16. Bài tập thực hành

Một hệ thống có ba endpoint: học viên xem Enrollment, giảng viên xuất danh sách lớp, nhân viên hỗ trợ hủy thay học viên. Hiện tại mỗi controller chỉ kiểm tra role rồi gọi repository theo ID.

**Yêu cầu:**

1. Liệt kê actor, action, resource facts và relationship cần có cho ba capability.
2. Thiết kế AuthorizationContext và policy dùng chung cho role, tenant, owner, instructor assignment và restricted data.
3. Chỉ ra phần nào thuộc authentication adapter, Application policy, Domain invariant và repository scope.
4. Thiết kế flow Use Case cho view/export/cancel; bảo đảm policy deny trước khi trả dữ liệu nhạy cảm.
5. Thiết kế delegation cho nhân viên hỗ trợ, giữ riêng actor và subject.
6. Nêu cách xử lý khi authorization service timeout hoặc quyền vừa bị thu hồi.
7. Thiết kế conditional write khi instructor assignment hoặc Enrollment version thay đổi đồng thời.
8. Viết unit test cho owner, non-owner, instructor, support và tenant mismatch.
9. Viết integration test xác nhận không có dữ liệu/side effect ngoài quyền và audit đầy đủ.
10. Đề xuất policy cache và cách tránh dùng quyết định ALLOW đã cũ.

**Gợi ý tự đánh giá:** một actor có role hợp lệ vẫn có thể không có quyền trên resource cụ thể. Policy phải dùng dữ liệu đáng tin, đúng tenant và đúng action. Khi policy không thể xác minh, hệ thống không được tự cho phép. Database scope và conditional write củng cố quyết định của Application nhưng không thay thế ngữ cảnh nghiệp vụ.

## 17. Tổng kết

**Đặt kiểm tra quyền tại nơi có đủ ngữ cảnh nghiệp vụ** nghĩa là Use Case phối hợp actor đã xác thực, hành động, resource facts, tenant và relationship trước khi thực hiện. Authorization policy có thể dùng RBAC, ABAC và ReBAC; Domain tiếp tục bảo vệ invariant; repository/database giới hạn dữ liệu và bảo vệ lần ghi trước concurrency.

Controller chỉ xác minh credential và áp dụng các gate thô phù hợp; nó không nên tự quyết định quyền trên object. Database RLS và query scoping là defense in depth, không thay thế policy hiểu ý nghĩa nghiệp vụ. Khi quyền thay mặt, dữ liệu nhạy cảm, policy service, cache và audit được thiết kế rõ, các giao diện khác nhau có thể dùng chung Use Case mà vẫn giữ **Dependency Rule** và ngăn truy cập trái phép.
