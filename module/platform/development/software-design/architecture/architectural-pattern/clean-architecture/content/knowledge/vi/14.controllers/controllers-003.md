# Đưa danh tính tác nhân và ngữ cảnh cần thiết vào hợp đồng ứng dụng

## 1. Vấn đề: use case cần biết ai đang yêu cầu hành động

Một học viên gửi yêu cầu đăng ký khóa học. HTTP controller nhận request, middleware xác thực token và hệ thống lấy được danh tính người dùng. Khi gọi use case, ứng dụng cần biết **ai đang thực hiện hành động**, **hành động tác động đến ai**, **trong tenant nào** và có ngữ cảnh nào thực sự ảnh hưởng đến quyết định.

Nếu controller truyền nguyên đối tượng `Request`, `Session` hoặc JWT vào use case, chính sách ứng dụng sẽ phụ thuộc tầng ngoài. Nếu controller chỉ truyền `courseId` mà bỏ qua danh tính người gọi, use case có thể không kiểm tra được quyền sở hữu, quyền đại diện hoặc ranh giới tenant.

Bài này tập trung vào việc đưa **danh tính tác nhân (actor identity)** và **ngữ cảnh cần thiết (execution context)** vào hợp đồng ứng dụng theo cách rõ ràng, tối thiểu và đáng tin cậy.

Bài thuộc chương **Controller** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Module áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

Sau bài này, người học có thể:

1. Phân biệt **actor**, **target/subject**, **authenticated principal**, **tenant** và **execution metadata**.
2. Thiết kế hợp đồng command/query nhận danh tính đã xác thực mà không phụ thuộc HTTP framework.
3. Phân biệt xác thực danh tính với kiểm tra quyền thực hiện hành động trên tài nguyên cụ thể.
4. Xử lý đúng thao tác tự thực hiện và thao tác thay mặt người khác.
5. Đưa tenant, thời gian, idempotency và metadata vào đúng hợp đồng khi nghiệp vụ thực sự cần.
6. Giữ nguyên danh tính người thực hiện để phục vụ audit, kể cả khi hành động do quản trị viên hoặc service thực hiện.
7. Kiểm thử chống giả mạo danh tính, truy cập chéo tenant, thiếu quyền và lỗi truyền ngữ cảnh.

> **Nguyên tắc chính:** Controller chuyển một danh tính đã được xác thực thành dữ liệu đầu vào trung lập. Use case vẫn chịu trách nhiệm kiểm tra quyền và quy tắc thuộc ứng dụng. `ActorContext` không phải bản sao của JWT hay toàn bộ HTTP request.

## 2. Phân biệt các khái niệm trước khi thiết kế contract

Những từ như user, actor, principal, subject và context thường bị dùng lẫn nhau. Cần thống nhất ý nghĩa trước khi đặt field.

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Actor** | Ai khởi tạo hoặc thực hiện hành động? | Học viên, nhân viên hỗ trợ, service account |
| **Target / Subject** | Hành động tác động đến ai hoặc đối tượng nào? | Học viên được ghi danh, enrollment được hủy |
| **Authenticated principal** | Hệ thống xác thực được danh tính nào từ credential? | `learner-42` trong token đã xác minh |
| **Tenant** | Hành động thuộc phạm vi tổ chức/khách hàng nào? | `tenant-school-a` |
| **Authorization** | Actor có quyền làm hành động này trên target/resource không? | Nhân viên được ghi danh hộ học viên thuộc trường mình |
| **Execution metadata** | Thông tin kỹ thuật hoặc vận hành nào giúp xử lý request? | Correlation ID, request ID, idempotency key |
| **Business context** | Dữ kiện nào làm thay đổi ý nghĩa quyết định nghiệp vụ? | Thời điểm hiệu lực, múi giờ đã chọn, loại giao dịch |

### 2.1. Actor và target không nhất thiết là một người

Trong thao tác tự đăng ký:

- Actor: `learner-42`.
- Target learner: `learner-42`.
- Course: `clean-101`.

Trong thao tác nhân viên hỗ trợ đăng ký hộ:

- Actor: `staff-17`.
- Target learner: `learner-42`.
- Course: `clean-101`.

Nếu chỉ truyền một trường `learnerId`, hệ thống có thể nhầm người khởi tạo với người chịu tác động. Điều đó làm sai kiểm tra quyền, audit và báo cáo.

Một hợp đồng rõ ràng giữ hai danh tính riêng: `actorId` và `targetLearnerId`. Khi thao tác tự thực hiện, target có thể được suy ra từ actor theo chính sách use case; khi thao tác thay mặt, target phải được chỉ rõ và được kiểm tra quyền.

### 2.2. Authentication khác authorization

- **Authentication (xác thực):** credential có hợp lệ và đại diện cho principal nào?
- **Authorization (ủy quyền):** principal đó có thể thực hiện hành động cụ thể trên tài nguyên cụ thể không?

Middleware xác thực token thành công chỉ chứng minh danh tính theo cơ chế xác thực. Nó không tự chứng minh người đó được hủy mọi enrollment, xem mọi hồ sơ hoặc thao tác trong mọi tenant.

Ví dụ, một nhân viên có role `STAFF` không mặc nhiên được thay đổi mọi enrollment. Quyền có thể phụ thuộc tenant, khóa học, quan hệ hỗ trợ, trạng thái yêu cầu và chính sách hiện hành.

### 2.3. Actor identity không phải access token

JWT, session cookie, API key và OAuth token là **credential** dùng để xác thực. `ActorContext` chỉ mang những dữ kiện đã được xác minh mà use case cần.

Không truyền vào application:

- Raw bearer token hoặc cookie.
- Header `Authorization`.
- Toàn bộ claims không liên quan.
- Framework `Request`, `Session` hoặc `SecurityContext`.
- Secret, refresh token hoặc credential của provider.

Khi use case cần biết actor nào, truyền định danh ổn định và phạm vi cần thiết; không bắt domain/application tự giải mã JWT.

## 3. Từ credential đến ActorContext: trách nhiệm của inbound adapter

Một HTTP request có thể đi qua chuỗi:

1. HTTP server nhận bytes, headers, cookies và body.
2. Authentication middleware kiểm tra chữ ký/credential, issuer, audience, thời hạn và quy tắc xác thực của hệ thống.
3. Middleware tạo một **trusted principal** nội bộ.
4. Controller kiểm tra transport input, lấy actor và ánh xạ thành command/query DTO.
5. Application use case kiểm tra authorization và quy tắc nghiệp vụ.

```mermaid
sequenceDiagram
    autonumber
    actor User as Học viên
    participant HTTP as HTTP Server
    participant Auth as Authentication Middleware
    participant Controller as Controller
    participant UC as Application Use Case
    participant Policy as Authorization / Domain Policy

    User->>HTTP: Request + credential
    HTTP->>Auth: Xác minh credential
    Auth-->>HTTP: Trusted Principal
    HTTP->>Controller: Request + principal
    Controller->>Controller: Parse input, map ActorContext
    Controller->>UC: execute(command)
    UC->>Policy: Kiểm tra quyền và điều kiện
    Policy-->>UC: Decision
    UC-->>Controller: Application result
    Controller-->>User: HTTP response
```

Sơ đồ mô tả **luồng runtime**. Về mã nguồn, controller import input contract của application; application không import HTTP middleware, JWT library hoặc framework security.

### 3.1. Trusted principal là sản phẩm của authentication adapter

Một kiểu nội bộ minh họa:

```ts
// adapters/http/security/AuthenticatedPrincipal.ts
export type AuthenticatedPrincipal = Readonly<{
  subjectId: string;
  tenantId: string;
  actorKind: "LEARNER" | "STAFF" | "SERVICE";
}>;

// Middleware chỉ tạo kiểu này sau khi credential đã được xác minh.
```

Kiểu trên **không phải dữ liệu do client tự khai báo**. Middleware phải tạo nó từ credential đã xác thực và nguồn tenant đáng tin cậy. Nếu token chứa `tenantId`, hệ thống vẫn cần xác minh claim đó được phát hành bởi issuer tin cậy và phù hợp với resource đang truy cập.

Trong ứng dụng thật, có thể dùng một kiểu `Principal` của framework tại middleware. Nhưng nên chuyển sang kiểu trung lập ở ranh giới controller/use case, thay vì đưa framework principal xuyên suốt các tầng.

### 3.2. Controller không tự tạo danh tính từ body

Không làm như sau:

```ts
// SAI: client có thể giả mạo learnerId.
const command = {
  learnerId: req.body.learnerId,
  courseId: req.params.courseId
};

await registerForCourse.execute(command);
```

Client có thể gửi `learnerId` của người khác. Controller phải lấy actor từ principal đã xác thực:

```ts
// ĐÚNG: actor lấy từ principal được middleware xác minh.
const command = {
  actor: {
    actorId: principal.subjectId,
    tenantId: principal.tenantId,
    actorKind: principal.actorKind
  },
  courseId: parsedCourseId
};

await registerForCourse.execute(command);
```

Nếu API cho phép nhân viên ghi danh hộ, `targetLearnerId` là một field riêng có contract rõ ràng; không ghi đè `actorId` bằng target.

## 4. Đưa actor vào hợp đồng ứng dụng

Hợp đồng application cần diễn đạt ý định nghiệp vụ và danh tính có liên quan. Không cần đưa toàn bộ request context vào mọi command.

### 4.1. ActorContext nhỏ và trung lập

```ts
// application/contracts/ActorContext.ts
export type ActorKind = "LEARNER" | "STAFF" | "SERVICE";

export type ActorContext = Readonly<{
  actorId: string;
  tenantId: string;
  actorKind: ActorKind;
}>;
```

Ba field này có ý nghĩa trực tiếp:

- `actorId`: ai đang khởi tạo hành động.
- `tenantId`: phạm vi tổ chức của hành động.
- `actorKind`: loại principal để áp dụng chính sách phù hợp.

Không đưa `roles: string[]` vào chỉ vì token có nhiều role. Nếu use case cần role/permission cụ thể, hãy xác định rõ quyền nào được dùng, nguồn nào đáng tin và thời điểm kiểm tra. Role claim có thể cũ hoặc quá rộng so với quyền trên một resource.

### 4.2. Command giữ actor và target riêng

```ts
// application/commands/RegisterForCourse.ts
import type { ActorContext } from "../contracts/ActorContext";

export type RegisterForCourseCommand = Readonly<{
  actor: ActorContext;
  courseId: string;

  // Không có targetLearnerId nghĩa là đăng ký cho chính actor,
  // nếu actor thuộc loại LEARNER.
  targetLearnerId?: string;
}>;

export type RegisterForCourseResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "forbidden" }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>;

export interface RegisterForCourseInput {
  execute(command: RegisterForCourseCommand):
    Promise<RegisterForCourseResult>;
}
```

Command không có HTTP status, `Request`, JWT, ORM model hoặc connection. Nó biểu diễn **ai yêu cầu đăng ký**, **đăng ký khóa nào**, và nếu có thì **đăng ký cho học viên nào**.

Không bắt buộc mọi application contract phải lồng `actor` vào object. Một số codebase truyền actor như tham số riêng hoặc dùng command envelope. Điều quan trọng là danh tính có kiểu rõ, được truyền tường minh và không phụ thuộc framework.

### 4.3. Khi nào target có thể được suy ra?

Đối với thao tác “học viên đăng ký cho chính mình”, nếu actor là `LEARNER` và command không có `targetLearnerId`, use case có thể dùng `actor.actorId`.

Đối với `STAFF` hoặc `SERVICE`, không nên tự suy ra target từ `actorId`, vì actor có thể không phải là một learner. Use case yêu cầu target tường minh và kiểm tra quyền đại diện.

Quy tắc này giúp tránh trường hợp nhân viên hỗ trợ vô tình đăng ký cho chính tài khoản nhân viên hoặc service account bị coi là học viên.

## 5. Authorization phải được kiểm tra ở đúng tầng

Controller có thể chặn request không có credential hoặc thiếu scope tổng quát. Nhưng kiểm tra **quyền trên tài nguyên cụ thể** phải được bảo đảm ở application/use case hoặc một policy được use case gọi.

Ví dụ:

- Học viên chỉ được đăng ký cho chính mình.
- Nhân viên chỉ được đăng ký hộ học viên thuộc tenant được phân công.
- Service account chỉ được thao tác trong phạm vi integration được cấp.
- Học viên không được truy cập enrollment thuộc tenant khác dù đoán được ID.

### 5.1. Output port cho quyền đại diện

Nếu quyền thay mặt được lưu trong hệ thống hoặc do một dịch vụ phân quyền cung cấp, application có thể khai báo port:

```ts
// application/ports/EnrollmentAuthorization.ts
import type { ActorContext } from "../contracts/ActorContext";

export interface EnrollmentAuthorization {
  canRegisterForLearner(input: Readonly<{
    actor: ActorContext;
    targetLearnerId: string;
    courseId: string;
  }>): Promise<boolean>;
}
```

Port này thuộc phía application vì use case cần khả năng kiểm tra quyền. Adapter có thể truy vấn permission store hoặc gọi một authorization service. Contract trả kết quả trung lập, không trả `AxiosResponse`, SQL row hay HTTP 403.

Nếu quyền là quy tắc thuần, ổn định và có đủ dữ kiện trong domain, có thể dùng policy thuần thay cho port. Nếu quyền phụ thuộc dữ liệu thay đổi hoặc hệ thống bên ngoài, port phù hợp hơn.

### 5.2. Không dựa hoàn toàn vào role trong token

Một token có thể ghi `role = STAFF`, nhưng điều đó không chứng minh nhân viên có quyền đăng ký cho mọi learner. Quyền tài nguyên thường cần thêm:

- Tenant/resource scope.
- Quan hệ giữa nhân viên và học viên.
- Loại thao tác được phép.
- Trạng thái hiện tại của đối tượng.
- Thời hạn hoặc phiên bản của quyền.

Nếu permission bị thu hồi trong khi request đang xử lý, cần quyết định mức nhất quán. Với thao tác nhạy cảm, có thể cần kiểm tra quyền trong cùng transaction/snapshot với thao tác ghi hoặc dùng một grant/version có thời hạn rõ. Không giả định một lần check trước transaction luôn bảo đảm quyền vẫn còn hiệu lực khi commit.

## 6. Self-service và delegated action: không trộn actor với target

### 6.1. Thao tác tự thực hiện

```ts
const selfServiceCommand: RegisterForCourseCommand = {
  actor: {
    actorId: "learner-42",
    tenantId: "school-a",
    actorKind: "LEARNER"
  },
  courseId: "clean-101"
  // targetLearnerId được bỏ qua: target là learner-42.
};
```

Use case suy ra target `learner-42` theo loại actor. Client không được chọn target bằng cách thay một field body.

### 6.2. Nhân viên thao tác thay mặt

```ts
const delegatedCommand: RegisterForCourseCommand = {
  actor: {
    actorId: "staff-17",
    tenantId: "school-a",
    actorKind: "STAFF"
  },
  courseId: "clean-101",
  targetLearnerId: "learner-42"
};
```

Trong trường hợp này:

- Actor là `staff-17`.
- Target learner là `learner-42`.
- Tenant là `school-a`.
- Use case phải kiểm tra nhân viên có quyền thao tác cho học viên này.
- Audit phải lưu người thực hiện là `staff-17` và người chịu tác động là `learner-42`.

Không viết:

```ts
// SAI: làm mất danh tính người thật sự thực hiện hành động.
const command = {
  learnerId: "learner-42"
};
```

Nếu chỉ lưu target như actor, audit sẽ ghi nhầm rằng học viên tự đăng ký. Điều này có thể làm sai điều tra sự cố, đối soát, hỗ trợ khách hàng và trách nhiệm pháp lý.

### 6.3. Service account và hành động nền

Một message consumer hoặc job có thể thực hiện hành động thay mặt quy trình tự động. Actor khi đó là một service principal, ví dụ `enrollment-sync-service`, không phải một người dùng tưởng tượng.

Nếu cần lưu người khởi tạo ban đầu của workflow, giữ một trường attribution riêng như `initiatedByActorId` hoặc thông tin nguồn sự kiện đã xác minh. Không giả mạo `actorId` thành người dùng chỉ để log trông đẹp.

## 7. Tenant context là một phần của hợp đồng khi hệ thống đa tenant

Trong ứng dụng đa tenant, `tenantId` ảnh hưởng đến **phạm vi dữ liệu** và có thể ảnh hưởng chính sách. Vì vậy, nó không nên bị bỏ qua hoặc chỉ lấy từ query string.

### 7.1. Nguồn tenant phải đáng tin

Tenant có thể được xác định từ:

- Principal đã xác thực, nếu identity provider cấp claim tenant đáng tin.
- Tenant membership đã được kiểm tra từ session/authorization store.
- Một trusted service context đối với service-to-service call.

Không tự tin vào `tenantId` trong body hoặc header tùy ý. Nếu sản phẩm cho phép người dùng chọn tenant đang làm việc, lựa chọn đó cần được xác minh với membership hiện hành trước khi tạo `ActorContext`.

### 7.2. Scope tenant phải đi đến nơi đọc và ghi

```ts
// application/ports/RegistrationTransaction.ts
export interface RegistrationSession {
  loadFacts(input: Readonly<{
    tenantId: string;
    learnerId: string;
    courseId: string;
  }>): Promise<RegistrationFacts | null>;

  insertActive(input: Readonly<{
    tenantId: string;
    actorId: string;
    learnerId: string;
    courseId: string;
    enrollmentId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}
```

`tenantId` không chỉ nằm trong command rồi bị bỏ quên. Adapter phải sử dụng nó trong mọi truy vấn cần scope tenant, ví dụ:

```sql
SELECT ...
FROM courses
WHERE tenant_id = $1
  AND course_id = $2;
```

Tương tự, thao tác insert/update phải gắn đúng tenant và kiểm tra quan hệ giữa learner với course trong tenant đó. Database row-level security, composite foreign key hoặc constraint phù hợp có thể là **lớp phòng vệ bổ sung**, nhưng không thay thế authorization của ứng dụng.

### 7.3. Không tiết lộ dữ liệu tenant khác

Khi một course ID không tồn tại trong tenant hiện tại hoặc tồn tại ở tenant khác, hệ thống có thể trả cùng một outcome `course_not_found` để tránh dò tìm resource giữa tenant. Quyết định dùng 404 hay 403 là hợp đồng bảo mật của sản phẩm; quan trọng là nhất quán và không trả dữ liệu ngoài phạm vi.

## 8. Application use case: hợp đồng tường minh, kiểm tra quyền và giữ audit

Ví dụ sau ghép actor context, target, authorization port và transaction boundary. Domain policy chỉ xử lý điều kiện ghi danh; application quyết định ai có quyền yêu cầu hành động.

### 8.1. Domain policy không cần biết HTTP principal

```ts
// domain/RegistrationPolicy.ts
export type RegistrationFacts = Readonly<{
  existingActiveEnrollmentId: string | null;
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_unavailable" }
  | { kind: "course_full" }
  | { kind: "allowed" };

export class RegistrationPolicy {
  evaluate(
    facts: RegistrationFacts,
    nowEpochMs: number
  ): RegistrationDecision {
    if (!Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity ||
        !Number.isSafeInteger(nowEpochMs)) {
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (facts.existingActiveEnrollmentId !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveEnrollmentId
      };
    }

    if (!facts.published ||
        !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "course_unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "course_full" };
    }

    return { kind: "allowed" };
  }
}
```

Policy không nhận `ActorContext` nếu actor không làm thay đổi quy tắc sức chứa/điều kiện khóa học. Nó cũng không import authentication middleware. Quyền thực hiện hành động được use case kiểm tra trước khi gọi policy.

### 8.2. Output ports do application sở hữu

```ts
// application/ports/RegistrationPorts.ts
import type { ActorContext } from "../contracts/ActorContext";
import type { RegistrationFacts } from "../../domain/RegistrationPolicy";

export interface EnrollmentAuthorization {
  canRegisterForLearner(input: Readonly<{
    actor: ActorContext;
    targetLearnerId: string;
    courseId: string;
  }>): Promise<boolean>;
}

export interface RegistrationSession {
  loadFacts(input: Readonly<{
    tenantId: string;
    learnerId: string;
    courseId: string;
  }>): Promise<RegistrationFacts | null>;

  insertActive(input: Readonly<{
    tenantId: string;
    actorId: string;
    learnerId: string;
    courseId: string;
    enrollmentId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationTransaction {
  withCourseScope<T>(
    input: Readonly<{ tenantId: string; courseId: string }>,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdSource {
  generate(): string;
}
```

Port thể hiện các khả năng use case cần, không đưa transaction handle hoặc DB driver vào phía trong. `withCourseScope()` phải có hợp đồng consistency rõ: đọc facts và ghi enrollment được bảo vệ trong cùng transaction/khóa phù hợp, và chỉ resolve sau khi commit thành công.

### 8.3. Use case giải quyết actor và target

```ts
// application/usecases/RegisterForCourse.ts
import type { ActorContext } from "../contracts/ActorContext";
import type {
  RegisterForCourseCommand,
  RegisterForCourseInput,
  RegisterForCourseResult
} from "../commands/RegisterForCourse";
import type {
  Clock,
  EnrollmentAuthorization,
  EnrollmentIdSource,
  RegistrationTransaction
} from "../ports/RegistrationPorts";
import { RegistrationPolicy } from "../../domain/RegistrationPolicy";

export class RegisterForCourse implements RegisterForCourseInput {
  constructor(
    private readonly authorization: EnrollmentAuthorization,
    private readonly transactions: RegistrationTransaction,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    command: RegisterForCourseCommand
  ): Promise<RegisterForCourseResult> {
    const actor: ActorContext = command.actor;

    if (!actor.actorId.trim() ||
        !actor.tenantId.trim() ||
        !command.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    const targetLearnerId =
      command.targetLearnerId ??
      (actor.actorKind === "LEARNER" ? actor.actorId : "");

    if (!targetLearnerId.trim()) {
      return { kind: "forbidden" };
    }

    if (actor.actorKind === "LEARNER") {
      if (targetLearnerId !== actor.actorId) {
        return { kind: "forbidden" };
      }
    } else {
      if (!command.targetLearnerId) {
        return { kind: "forbidden" };
      }
      const allowed = await this.authorization.canRegisterForLearner({
        actor,
        targetLearnerId,
        courseId: command.courseId
      });
      if (!allowed) return { kind: "forbidden" };
    }

    return this.transactions.withCourseScope(
      { tenantId: actor.tenantId, courseId: command.courseId },
      async (session): Promise<RegisterForCourseResult> => {
        const facts = await session.loadFacts({
          tenantId: actor.tenantId,
          learnerId: targetLearnerId,
          courseId: command.courseId
        });

        if (facts === null) {
          return { kind: "course_not_found" };
        }

        const nowEpochMs = this.clock.nowEpochMs();
        const decision = this.policy.evaluate(facts, nowEpochMs);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "course_unavailable":
          case "course_full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.generate();
            await session.insertActive({
              tenantId: actor.tenantId,
              actorId: actor.actorId,
              learnerId: targetLearnerId,
              courseId: command.courseId,
              enrollmentId,
              registeredAtEpochMs: nowEpochMs
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

Use case trên giữ bốn ý nghĩa riêng:

- `actor.actorId`: người thực hiện hành động, dùng cho authorization và audit.
- `targetLearnerId`: học viên nhận lượt đăng ký.
- `actor.tenantId`: phạm vi đọc/ghi.
- `courseId`: tài nguyên mà hành động tác động.

**Lưu ý production:** nếu quyền đại diện nằm trong cùng database và có thể bị thu hồi đồng thời, cần cân nhắc kiểm tra quyền trong cùng transaction/snapshot với ghi danh. Ví dụ gọi authorization port trước transaction giúp code dễ đọc nhưng có thể tạo khoảng thời gian giữa kiểm tra quyền và commit. Hợp đồng consistency của permission phải được xác định theo rủi ro thực tế.

## 9. Execution context: chỉ thêm thông tin thật sự cần thiết

Không phải mọi metadata đều nên nằm trong `ActorContext`. Nên phân nhóm theo ý nghĩa:

| Thông tin | Nhóm | Có nên truyền vào use case? |
| --- | --- | --- |
| Actor ID | Danh tính | Có nếu quyết định/audit cần biết ai yêu cầu |
| Tenant ID | Phạm vi nghiệp vụ/quyền | Có khi dữ liệu hoặc policy bị giới hạn tenant |
| Actor kind | Danh tính/loại principal | Có nếu quy tắc phân biệt learner, staff, service |
| Target learner ID | Đối tượng chịu tác động | Có khi thao tác có thể thực hiện thay mặt |
| Idempotency key | Ngữ nghĩa command/retry | Có khi lặp command phải trả cùng kết quả hoặc tránh side effect trùng |
| Correlation ID | Theo dõi kỹ thuật | Thường thuộc telemetry/logging context; chỉ truyền tường minh nếu use case/outbox cần tương quan |
| IP address/User-Agent | Metadata request | Thường ở audit/security adapter, không phải domain command |
| Locale | Trình bày/ngôn ngữ | Chỉ cần nếu use case tạo nội dung đã bản địa hóa |
| Time zone | Ngữ nghĩa thời gian nếu dùng lịch địa phương | Chỉ truyền khi quy tắc thật sự phụ thuộc múi giờ người dùng |
| Raw JWT/session | Credential | Không truyền vào application/domain |
| HTTP method/path | Transport | Chỉ controller cần |

### 9.1. Idempotency key có thể là một phần hợp đồng command

Nếu retry sau timeout có thể tạo hành động lặp, command có thể chứa một key:

```ts
export type RegisterForCourseCommand = Readonly<{
  actor: ActorContext;
  courseId: string;
  targetLearnerId?: string;
  idempotencyKey?: string;
}>;
```

Khi có key, application cần output port lưu/tra cứu kết quả idempotency theo phạm vi thích hợp, ví dụ actor + tenant + operation + key. Key không thay thế authorization, uniqueness hoặc transaction. Cùng một key với payload khác phải được xử lý theo contract rõ, thường là từ chối conflict.

Không truyền idempotency key chỉ vì mọi request đều có `X-Request-Id`. **Request ID và idempotency key có mục đích khác nhau**: request ID giúp trace một lần gọi; idempotency key nhận diện một ý định có thể được retry.

### 9.2. Correlation ID thường không thuộc domain command

Correlation ID hữu ích để nối log giữa HTTP, use case, database adapter và message consumer. Có thể được gắn vào telemetry context ở inbound boundary hoặc được truyền qua một abstraction logging/tracing do application sở hữu khi thật sự cần.

Không để domain policy quyết định kết quả đăng ký dựa trên correlation ID. Nó không phải dữ kiện nghiệp vụ. Nếu outbox event cần mang correlation ID để truy vết, application có thể thêm vào event metadata tách biệt với payload domain.

### 9.3. Locale và time zone cần có lý do nghiệp vụ

Nếu use case chỉ trả một result code và HTTP presenter dịch thông báo, locale thuộc presenter. Nếu quy tắc “ngày cuối cùng đăng ký” dựa trên múi giờ mà người học đã chọn và sản phẩm đã quy định, time zone có thể là business context. Phải truyền một timezone đã validate, không truyền cả `Request` để use case tự đọc header `Accept-Language`.

## 10. Controller tạo ActorContext như thế nào?

Controller là inbound adapter. Nhiệm vụ của nó là map dữ liệu đã xác thực và transport input sang application contract.

### 10.1. Principal và request là hai nguồn khác nhau

```ts
// adapters/http/RegisterCourseController.ts
type HttpRequest = Readonly<{
  params: { courseId?: unknown };
  body?: unknown;
  principal?: AuthenticatedPrincipal;
}>;

type HttpResponse = {
  status(code: number): { json(body: unknown): void };
};

function parseCourseId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return /^[a-z0-9][a-z0-9-]{1,63}$/.test(normalized)
    ? normalized
    : null;
}
```

Controller không tự xác minh chữ ký token trong ví dụ; middleware đã làm việc đó và gắn principal. Nếu principal vắng mặt, request chưa được xác thực.

### 10.2. Mapping request sang command

```ts
export function makeRegisterCourseController(
  useCase: RegisterForCourseInput
) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    const principal = req.principal;

    if (!principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const courseId = parseCourseId(req.params.courseId);
    if (!courseId) {
      res.status(400).json({ error: "INVALID_COURSE_ID" });
      return;
    }

    const command: RegisterForCourseCommand = {
      actor: {
        actorId: principal.subjectId,
        tenantId: principal.tenantId,
        actorKind: principal.actorKind
      },
      courseId
    };

    try {
      const result = await useCase.execute(command);

      switch (result.kind) {
        case "created":
          res.status(201).json({
            outcome: "created",
            enrollment_id: result.enrollmentId
          });
          return;
        case "already_registered":
          res.status(200).json({
            outcome: "already_registered",
            enrollment_id: result.enrollmentId
          });
          return;
        case "forbidden":
          res.status(403).json({ error: "FORBIDDEN" });
          return;
        case "course_not_found":
          res.status(404).json({ error: "COURSE_NOT_FOUND" });
          return;
        case "course_unavailable":
        case "course_full":
          res.status(409).json({ error: result.kind });
          return;
      }
    } catch {
      // Error handler production phân loại lỗi và ghi log an toàn.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

Ví dụ ánh xạ outcome sang HTTP là quyết định của adapter. Một sản phẩm có thể chọn 404 thay 403 để không tiết lộ tài nguyên; cần nhất quán với threat model và contract API.

**Không lấy actor từ body.** Nếu body chứa `actorId`, `tenantId`, `actorKind` hoặc `role`, controller phải bỏ qua hoặc từ chối theo schema. Không spread `req.body` vào command.

### 10.3. Vì sao không truyền toàn bộ principal?

Một principal có thể chứa hàng chục claim: role, scope, token ID, issuer, audience, auth method, session metadata và thông tin provider. Nếu use case chỉ cần actor ID, tenant và loại actor, chỉ map ba giá trị đó.

Nếu một use case cần permission cụ thể, bổ sung **một hợp đồng permission rõ nghĩa** hoặc output port kiểm tra quyền. Không biến `ActorContext` thành túi dữ liệu tổng hợp mọi claim có thể xuất hiện trong tương lai.

## 11. Cùng một hợp đồng cho nhiều inbound adapter

Use case không chỉ được gọi từ HTTP. CLI, message consumer và scheduled job cũng có thể tạo cùng một application command, nhưng mỗi nguồn phải thiết lập actor context theo cách đáng tin.

### 11.1. CLI

```ts
// adapters/cli/register-course.ts
export async function runRegisterCommand(
  args: Readonly<{ courseId: string; operatorId: string; tenantId: string }>,
  useCase: RegisterForCourseInput
): Promise<void> {
  const command: RegisterForCourseCommand = {
    actor: {
      actorId: args.operatorId,
      tenantId: args.tenantId,
      actorKind: "STAFF"
    },
    courseId: args.courseId,
    targetLearnerId: "learner-42"
  };

  const result = await useCase.execute(command);
  // CLI trình bày result thành output terminal.
}
```

Đây là ví dụ giản lược: CLI production phải xác thực operator/service identity và xác minh tenant membership. Không xem giá trị `operatorId` do một file args tùy ý cung cấp là danh tính đáng tin.

### 11.2. Message consumer

```json
{
  "eventId": "evt-501",
  "eventType": "EnrollmentRequested",
  "tenantId": "school-a",
  "requestedBy": {
    "actorId": "staff-17",
    "actorKind": "STAFF"
  },
  "targetLearnerId": "learner-42",
  "courseId": "clean-101"
}
```

Consumer có thể map event đã xác minh nguồn sang command. Tuy nhiên, `requestedBy` trong payload là **attribution từ message producer**, không tự động là principal hiện tại của consumer. Consumer cần xác minh message provenance, schema và quyền được phép xử lý event; service đang chạy có thể được ghi nhận riêng là actor thực thi nếu đó là ngữ nghĩa audit của hệ thống.

Một mô hình audit có thể giữ:

- `initiatedByActorId`: người khởi tạo ban đầu.
- `executedByServiceId`: service consumer thực hiện.
- `targetLearnerId`: người chịu tác động.
- `tenantId`: phạm vi dữ liệu.

Không ép tất cả các vai trò vào một `actorId` duy nhất nếu sản phẩm cần truy vết chuỗi ủy quyền.

### 11.3. Scheduled job

Job hệ thống không có user đang đăng nhập. Actor có thể là `course-registration-scheduler` với `actorKind = SERVICE`. Nếu job đang tiếp tục một yêu cầu trước đó, attribution của người khởi tạo được giữ ở metadata riêng và phải đến từ nguồn event đáng tin.

### 11.4. Cùng use case không có nghĩa cùng quyền

HTTP controller, CLI và message consumer có thể gọi cùng input port nhưng không được mặc định có quyền giống nhau. Mỗi inbound adapter phải tạo context phù hợp; use case vẫn áp dụng authorization chung, và các capability đặc thù có thể có policy riêng.

## 12. Ghi audit: giữ người thực hiện, người chịu tác động và tenant

Một thao tác thay mặt nếu chỉ lưu `learnerId` sẽ làm mất thông tin ai đã thực hiện. Một thao tác đa tenant nếu chỉ lưu `courseId` có thể gây khó khăn khi truy vết hoặc đối soát.

Một record audit tối thiểu có thể gồm:

```ts
export type EnrollmentAuditData = Readonly<{
  tenantId: string;
  actorId: string;
  actorKind: "LEARNER" | "STAFF" | "SERVICE";
  targetLearnerId: string;
  courseId: string;
  action: "ENROLLMENT_CREATED";
  occurredAtEpochMs: number;
}>;
```

Không phải mọi audit đều phải là một bảng riêng; có thể ghi cùng transaction, domain event hoặc audit service tùy yêu cầu. Điều quan trọng là **không làm mất actor ban đầu khi chuyển qua nhiều tầng**.

### 12.1. Không nhầm audit với log kỹ thuật

| Audit nghiệp vụ | Log/trace kỹ thuật |
| --- | --- |
| Ai đã thực hiện hành động? | Request đi qua service nào? |
| Hành động nào đã được chấp nhận? | Handler mất bao lâu? |
| Đối tượng nào bị tác động? | SQL query nào bị chậm? |
| Trong tenant nào? | Correlation ID nào liên kết spans? |
| Thời điểm nghiệp vụ nào? | Timestamp xử lý và retry nào? |

Có thể liên kết hai hệ bằng correlation ID, nhưng không dùng log thay cho audit có bảo đảm lưu trữ. Ngược lại, không nhét toàn bộ HTTP headers vào audit record chỉ vì có sẵn.

## 13. Authorization và tenant isolation trong output adapter

Use case truyền tenant/actor vào output port, nhưng adapter phải hiện thực đúng contract. Một lỗi `WHERE` thiếu tenant có thể làm lộ dữ liệu dù controller đã lấy principal chính xác.

### 13.1. Truy vấn có scope

```sql
SELECT course_id, published, registration_open, starts_at, capacity
FROM courses
WHERE tenant_id = $1
  AND course_id = $2
FOR UPDATE;
```

Adapter chỉ trả snapshot trong tenant đã yêu cầu. Khi ghi:

```sql
INSERT INTO enrollments
  (tenant_id, id, learner_id, course_id, created_by_actor_id, status)
VALUES
  ($1, $2, $3, $4, $5, 'ACTIVE');
```

Database constraints nên bảo đảm các liên kết quan trọng không thể nối nhầm tenant. Có thể dùng composite foreign keys, unique constraints hoặc row-level security nếu phù hợp kiến trúc DB.

### 13.2. Không chỉ dựa vào controller

Controller bảo đảm actor đến từ principal tin cậy; use case bảo đảm quyền nghiệp vụ; output adapter bảo đảm mọi query/update tuân theo scope và consistency contract. Đây là **phòng vệ nhiều lớp**, không phải lặp lại cùng một phép kiểm tra vô nghĩa.

### 13.3. Quyền có thể thay đổi

Nếu nhân viên bị thu hồi quyền đúng lúc đang thao tác, quyết định xử lý cần rõ:

- Với hành động rủi ro thấp, authorization check trước transaction có thể đáp ứng yêu cầu.
- Với hành động nhạy cảm, permission version/lock hoặc kiểm tra trong cùng transaction/snapshot có thể cần thiết.
- Nếu permission service ngoài có độ trễ, phải xác định thời hạn grant và chính sách khi service không sẵn sàng.

Không dùng kết quả cache cũ vô thời hạn để cấp quyền. Và không tự đổi lỗi permission service thành “không có course” nếu hai tình huống cần xử lý khác nhau.

## 14. Context và sự thay đổi theo thời gian

Danh tính thường ổn định trong một request; một số context có thể thay đổi giữa lúc nhận và lúc commit.

Ví dụ:

- Tenant membership có thể bị thu hồi.
- Staff permission có thể bị thay đổi.
- Course registration window có thể đóng.
- Hạng membership có thể thay đổi.
- Múi giờ hoặc locale có thể thay đổi trong hồ sơ người dùng.

Vì vậy, cần phân biệt **snapshot của actor** và **facts của resource**:

- Actor context từ principal cho biết ai đã xác thực tại thời điểm request.
- Resource facts được tải trong phạm vi consistency cần thiết.
- Permission có thể cần revalidation tùy rủi ro.
- Clock được lấy qua port và thời điểm áp dụng được định nghĩa rõ.

Không đưa mọi giá trị vào token rồi coi chúng là chân lý bất biến trong cả phiên. Token xác minh được vẫn có thể chứa claims cũ.

### 14.1. Time zone là context khi quy tắc thực sự phụ thuộc nó

Nếu điều kiện chỉ là `now < startsAt` và cả hai là instant UTC, không cần timezone của người dùng trong command. Nếu chính sách là “đăng ký đến 23:59 ngày hôm trước theo múi giờ campus”, timezone campus là **business context** cần được tải từ nguồn tin cậy hoặc truyền qua hợp đồng có xác minh.

Không lấy timezone từ header bất kỳ nếu nó làm thay đổi quyền lợi người dùng mà không có chính sách rõ.

## 15. Những anti-pattern khi truyền ActorContext

| Anti-pattern | Rủi ro | Cách thiết kế tốt hơn |
| --- | --- | --- |
| Lấy `actorId` từ request body | Giả mạo danh tính | Lấy từ trusted principal |
| Truyền nguyên `Request` vào use case | Application phụ thuộc framework | Map sang command/query DTO |
| Truyền toàn bộ JWT vào domain | Rò credential và coupling auth | Chỉ truyền actor ID/tenant/kind cần thiết |
| Dùng một `userId` cho cả actor và target | Mất danh tính người thực hiện | Tách `actorId` và `targetLearnerId` |
| Tin `role=ADMIN` là quyền trên mọi resource | Bỏ qua scope/tenant/ownership | Authorization theo hành động và resource |
| Lấy `tenantId` từ query string rồi tin ngay | Truy cập chéo tenant | Xác minh membership và scope từ principal |
| Controller tự quyết định quyền thay mặt | Các kênh khác có thể bỏ qua | Application use case kiểm tra authorization |
| Gửi cả `roles`, `scopes`, `claims` vào mọi command | Context quá rộng, khó version | Chọn dữ kiện cụ thể mà use case cần |
| Dùng correlation ID làm idempotency key | Nhầm trace với retry semantics | Dùng key riêng cho một ý định command |
| Gán service account thành user khởi tạo | Audit sai | Giữ actor thực thi và initiator riêng |
| Dùng token claim cũ làm permission mãi mãi | Quyền đã thu hồi vẫn có thể được dùng | Revalidate/version/expiry theo rủi ro |
| Bỏ tenant ở repository vì “controller đã check” | Query/update có thể chạm tenant khác | Tenant scope nằm trong port và adapter |
| Dùng global mutable request context trong domain | Khó test, rò giữa concurrent requests | Truyền context tường minh hoặc abstraction an toàn |
| Gộp permission service timeout thành forbidden | Che lỗi hạ tầng và gây hiểu sai | Tách deny quyết định với authorization unavailable |

## 16. Kiểm thử: chứng minh actor/context được truyền đúng và không bị giả mạo

Cần test ở nhiều tầng vì mỗi tầng bảo vệ một điều khác nhau.

### 16.1. Unit test controller: actor phải đến từ principal

Dùng fake input port ghi lại command mà controller gọi:

```ts
const received: RegisterForCourseCommand[] = [];

const fakeUseCase: RegisterForCourseInput = {
  execute: async (command) => {
    received.push(command);
    return { kind: "created", enrollmentId: "enr-100" };
  }
};

// Request giả lập:
// principal.subjectId = "learner-42"
// principal.tenantId = "school-a"
// params.courseId = "clean-101"
// body = { actorId: "attacker", tenantId: "school-b" }

// Sau khi gọi controller, cần assert:
console.assert(received.length === 1);
console.assert(received[0].actor.actorId === "learner-42");
console.assert(received[0].actor.tenantId === "school-a");
console.assert(received[0].courseId === "clean-101");
```

Test này chứng minh controller map từ principal thay vì body. Nó không chứng minh authentication middleware xác minh token thật; điều đó cần integration test riêng với middleware và test key/issuer/expiry phù hợp.

### 16.2. Unit test use case: self và delegated action

Các trường hợp quan trọng:

| Actor | Target | Quyền đại diện | Kỳ vọng |
| --- | --- | --- | --- |
| LEARNER `learner-42` | Bỏ trống | Không cần | Ghi danh cho `learner-42` |
| LEARNER `learner-42` | `learner-99` | Không được áp dụng | `forbidden`, không ghi |
| STAFF `staff-17` | `learner-42` | Có | Cho phép tiếp tục policy và transaction |
| STAFF `staff-17` | `learner-42` | Không | `forbidden`, không ghi |
| SERVICE `sync-worker` | `learner-42` | Có grant | Cho phép theo policy service |
| Actor tenant A | Target/resource tenant B | Không có cross-tenant grant | Không tiết lộ resource, không ghi |

Test cần assert không chỉ result mà còn **port nào đã được gọi**. Ví dụ authorization bị từ chối thì transaction insert không được gọi.

### 16.3. Unit test use case: tenant và audit attribution

Fake transaction có thể ghi lại input:

```ts
const writes: Array<{
  tenantId: string;
  actorId: string;
  learnerId: string;
}> = [];

const fakeSession: RegistrationSession = {
  loadFacts: async ({ tenantId, learnerId, courseId }) => {
    // Fake có thể assert scope đầu vào theo test case.
    return {
      existingActiveEnrollmentId: null,
      published: true,
      registrationOpen: true,
      startsAtEpochMs: 200,
      capacity: 10,
      activeCount: 9
    };
  },
  insertActive: async (record) => {
    writes.push({
      tenantId: record.tenantId,
      actorId: record.actorId,
      learnerId: record.learnerId
    });
  }
};

// Khi STAFF staff-17 đăng ký hộ learner-42 trong school-a,
// assert record giữ actorId=staff-17, learnerId=learner-42,
// tenantId=school-a.
```

Không được assert `actorId === learnerId` trong mọi trường hợp. Điều đó sẽ làm test vô tình hợp thức hóa lỗi mất attribution.

### 16.4. Integration test output adapter

- Truy vấn khóa học luôn lọc `tenant_id`.
- Ghi enrollment không thể liên kết learner và course thuộc hai tenant khác nhau.
- Permission revocation tuân theo consistency contract đã chọn.
- Transaction commit lỗi không tạo enrollment thành công.
- Hai request đồng thời không vượt `capacity`.
- Audit lưu đúng actor, target và tenant.
- Resource ở tenant khác không bị lộ qua thông báo lỗi hoặc response khác biệt ngoài contract.

### 16.5. Architecture tests

Quy tắc import ví dụ:

```text
domain/**       không import application/**, adapters/**,
                HTTP framework, JWT library hoặc ORM
application/**  có thể import domain/** và contracts/ports của mình;
                không import adapters/**, HTTP/SQL/auth SDK
adapters/**     import application contracts/ports để gọi/implement
bootstrap/**    được phép biết implementation để wiring
```

`import type` vẫn là phụ thuộc mã nguồn. Kiểm tra alias, barrel export và generated types để tránh framework đi vòng qua một package trung gian.

## 17. Khi nào nên dùng ActorContext và khi nào không?

Không phải mọi hàm domain đều cần actor.

| Thành phần | Có cần ActorContext? | Lý do |
| --- | --- | --- |
| HTTP controller | Có principal để map | Nguồn xác thực và transport |
| Application command cần authorization/audit | Thường có | Cần biết ai yêu cầu và trong tenant nào |
| Query dữ liệu cá nhân | Có actor/scope | Cần kiểm soát resource ownership |
| Pure pricing function | Thường không | Chỉ cần giá, loại tiền và dữ kiện ưu đãi |
| Entity `Money` | Không | Không có ý nghĩa ai đã gọi phép cộng |
| Entity `Enrollment.cancel()` | Có thể không | Nếu chỉ kiểm tra state transition; authorization có thể ở use case |
| Audit/outbox workflow | Thường có attribution | Cần lưu người khởi tạo và target |
| CLI/queue/job adapter | Có context phù hợp | Có thể là staff/service principal, không giả lập user |
| Public catalog query | Tùy policy | Nếu dữ liệu công khai và không cá nhân hóa, actor có thể không cần |

Đưa actor vào mọi hàm tạo ra coupling và khiến domain khó tái sử dụng. Chỉ truyền actor đến nơi **quyền, tenant, attribution hoặc quyết định nghiệp vụ thực sự cần**.

## 18. Bài tập thực hành

### Bài 1 — Phân biệt actor và target

Một nhân viên hỗ trợ hủy enrollment cho học viên. Hãy xác định:

- Actor ID.
- Target learner ID.
- Enrollment ID.
- Tenant ID.
- Thông tin audit tối thiểu.

Giải thích vì sao chỉ lưu learner ID là không đủ để biết ai đã thực hiện thao tác.

### Bài 2 — Sửa hợp đồng bị giả mạo

Một command hiện tại là:

```ts
type CancelEnrollmentCommand = {
  userId: string;
  enrollmentId: string;
  isAdmin: boolean;
};
```

Client có thể gửi `isAdmin: true`. Hãy thiết kế lại với `ActorContext`, target/resource ID và một output port authorization nếu cần. Nêu field nào do principal đã xác thực cung cấp.

### Bài 3 — Tenant isolation

Một ứng dụng có hai trường học. Người dùng tenant A đoán được ID enrollment của tenant B. Thiết kế input contract và repository port sao cho tenant A không đọc/hủy được enrollment đó. Nêu các lớp phòng vệ ở use case, SQL và database constraint.

### Bài 4 — Delegation và audit

Service account thực hiện một workflow bắt đầu từ yêu cầu của nhân viên `staff-17`. Hãy thiết kế context giữ được cả service thực thi và người khởi tạo. Phân biệt `actorId`, `initiatedByActorId` và `targetLearnerId`.

### Bài 5 — Phân biệt metadata

Một request có `X-Request-Id`, `Idempotency-Key`, `Accept-Language`, `X-Time-Zone` và bearer token. Phân loại từng giá trị vào transport, execution metadata, business context hoặc credential. Chỉ ra giá trị nào có thể đi vào command và điều kiện để làm vậy.

### Bài 6 — Quyền thay đổi trong lúc xử lý

Nhân viên được phép ghi danh hộ tại thời điểm controller xác thực, nhưng quyền bị thu hồi trước khi transaction commit. Đề xuất một consistency contract phù hợp cho use case rủi ro cao. Vì sao kiểm tra role một lần ở middleware chưa đủ?

### Bài 7 — Viết test chống giả mạo

Tạo fake input port, gửi request body chứa `actorId` và `tenantId` giả, nhưng principal hợp lệ thuộc tenant A. Assert command nhận được chỉ chứa actor/tenant từ principal và course ID đã parse. Assert không có trường body nhạy cảm đi xuyên boundary.

### Bài 8 — Nhiều inbound adapters

Cùng use case được gọi từ HTTP, CLI và queue consumer. Viết ví dụ `ActorContext` cho từng nguồn; nêu cách xác minh service identity và giữ attribution gốc của event. Tại sao queue payload không tự động là trusted principal?

### Câu hỏi tự kiểm tra

1. **Actor có luôn là target không?** Không; thao tác thay mặt có actor và target riêng.
2. **Authentication thành công có đồng nghĩa authorization thành công?** Không; quyền còn phụ thuộc hành động, tài nguyên và phạm vi.
3. **Use case có nên nhận raw JWT không?** Không; nhận danh tính/context đã xác minh theo contract trung lập.
4. **Tenant ID có thể lấy tùy ý từ body không?** Không; phải xác minh membership và scope từ nguồn đáng tin.
5. **Controller có được kiểm tra authentication không?** Có, nhưng authorization trên tài nguyên vẫn cần được bảo vệ trong application/policy phù hợp.
6. **Service account có thể là actor không?** Có; không giả mạo nó thành người dùng.
7. **Correlation ID có phải idempotency key không?** Không; hai metadata phục vụ mục tiêu khác nhau.
8. **Mọi domain method có cần actor không?** Không; chỉ truyền đến nơi cần quyền, tenant hoặc attribution.
9. **Role claim có đủ để truy cập mọi resource?** Không; cần scope và resource-level authorization.
10. **Audit có nên chỉ lưu target learner ID?** Không nếu cần biết người khởi tạo và người thực hiện.

## 19. Checklist review hợp đồng ứng dụng

- **Actor rõ ràng?** Có ID ổn định và loại principal phù hợp.
- **Target tách biệt?** Thao tác thay mặt không ghi đè actor bằng target.
- **Nguồn danh tính đáng tin?** Principal được tạo sau authentication; body/query không tự khai actor.
- **Tenant có scope?** Dữ liệu đọc/ghi và authorization đều mang tenant cần thiết.
- **Authorization đúng tầng?** Controller xử lý authentication/transport; use case kiểm tra quyền theo hành động và resource.
- **Không rò credential/framework?** Không truyền raw JWT, Request, Session, ORM model hoặc security context.
- **Context tối thiểu?** Không biến command thành túi mọi claims và headers.
- **Business context phân biệt technical metadata?** Time zone/locale/idempotency chỉ có khi contract cần; correlation ID thường thuộc telemetry.
- **Audit giữ attribution?** Actor, target, tenant và thời điểm được ghi đúng.
- **Permission freshness rõ?** Có consistency strategy khi quyền có thể thay đổi giữa check và commit.
- **Adapters khác tạo context đúng?** HTTP, CLI, consumer và scheduler không giả lập một principal sai.
- **Kiểm thử đủ?** Spoofed body, self/delegated, cross-tenant, permission denied, audit và import boundaries.
- **Dependency Rule được giữ?** Application contract trung lập, adapter phụ thuộc vào phía trong, composition root lắp ghép.

**Kết luận:** Đưa danh tính tác nhân và ngữ cảnh vào hợp đồng ứng dụng giúp use case biết **ai đang yêu cầu**, **hành động tác động đến ai** và **trong phạm vi nào**. Controller lấy principal từ nguồn đã xác thực rồi ánh xạ thành `ActorContext` tối thiểu; application kiểm tra authorization, tenant và quy tắc nghiệp vụ; output adapter bảo vệ dữ liệu và giao dịch. Giữ riêng actor, target và metadata giúp hệ thống tránh giả mạo danh tính, truy cập chéo tenant, audit sai và phụ thuộc HTTP/framework, đồng thời duy trì **Dependency Rule** của Clean Architecture.
