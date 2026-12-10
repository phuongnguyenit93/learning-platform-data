# Xem framework, driver, ORM và SDK như cơ chế hỗ trợ ứng dụng

## 1. Một ứng dụng nghiệp vụ không nên đổi bản chất khi đổi công cụ

Một nền tảng học tập có tính năng **phê duyệt đăng ký khóa học**. Quản trị viên xác thực danh tính, kiểm tra quyền, phê duyệt một `Enrollment` còn chờ, lưu kết quả và gửi thông báo sau khi thay đổi đã được commit.

Nhóm phát triển ban đầu dùng framework HTTP, ORM và dịch vụ gửi thông báo của một nhà cung cấp. Sau này họ muốn:

- Đổi framework HTTP hoặc thêm CLI/message consumer.
- Chuyển từ ORM sang truy vấn SQL trực tiếp.
- Đổi hệ quản trị cơ sở dữ liệu, hoặc thay driver kết nối.
- Thay SDK gửi email, thậm chí thêm kênh push notification.
- Chạy use case trong unit test mà không khởi động web server, database hoặc cloud account.

Nếu `ApproveEnrollment` gọi trực tiếp `req`/`res` của web framework, nhận ORM entity, tạo SDK client và tự chạy transaction, mỗi thay đổi công cụ có thể buộc sửa **chính sách nghiệp vụ**. Đó là dấu hiệu framework/hạ tầng đã trở thành trung tâm kiến trúc.

Trong **Clean Architecture**, framework, driver, ORM và SDK là **cơ chế hỗ trợ**: những công cụ thực hiện giao tiếp, lưu trữ, điều phối vòng đời process hoặc kết nối hệ thống bên ngoài. Chúng quan trọng với vận hành, nhưng **không được là nguồn định nghĩa luật nghiệp vụ**.

Bài thuộc chương **Framework và hạ tầng**, trong module kiến trúc phần mềm Clean Architecture. Mục tiêu của module là áp dụng **Dependency Rule** để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt vai trò của framework, library, driver, ORM và SDK.
2. Giải thích vì sao **runtime gọi vào trong** không có nghĩa **source code phụ thuộc ra ngoài**.
3. Đặt hợp đồng use case, repository/gateway, authentication và notification ở phía sở hữu nhu cầu.
4. Ánh xạ request/ORM result/SDK response thành các kiểu dữ liệu của ứng dụng.
5. Lắp framework, driver, ORM và SDK tại composition root.
6. Kiểm soát transaction, lỗi hạ tầng, retry và event hậu commit mà không đưa SDK vào domain.
7. Viết unit test, adapter contract test, architecture test và integration test.
8. Chọn abstraction có giá trị thực, không biến Clean Architecture thành một hệ thống wrapper máy móc.

Các ID, trạng thái và quy tắc phê duyệt trong ví dụ là **giả định giảng dạy**, không mặc nhiên là chính sách của mọi nền tảng học tập.

## 2. Framework, driver, ORM và SDK khác nhau ở đâu?

| Thuật ngữ | Vai trò điển hình | Ví dụ loại công cụ | Phạm vi nên xuất hiện |
| --- | --- | --- | --- |
| **Framework** | Điều khiển vòng đời và gọi mã ứng dụng theo cơ chế của nó | Framework HTTP, DI container, job scheduler | Bootstrap, inbound adapter, framework-specific decorator |
| **Library** | Tập hàm/kiểu được mã ứng dụng chủ động gọi | Parser, validator, date formatter | Nơi phù hợp theo mức độ ổn định và ý nghĩa |
| **Driver** | Kết nối/giao tiếp trực tiếp với hệ DB hoặc giao thức | PostgreSQL driver, JDBC driver | Persistence/infrastructure adapter |
| **ORM** | Ánh xạ object–relational, identity map, change tracking, query APIs | JPA/Hibernate, Prisma, TypeORM | Persistence adapter, không mặc định là domain |
| **SDK** | API client/tiện ích cho dịch vụ của nhà cung cấp | Cloud storage SDK, payment/email client | Outbound adapter |
| **Application port** | Hợp đồng do use case cần, theo ngôn ngữ ứng dụng | `EnrollmentRepository`, `NotificationGateway` | Application/domain tùy ownership |
| **Adapter** | Hiện thực/chuyển đổi giữa port và công nghệ | HTTP controller, SQL adapter, email adapter | Interface Adapters / Infrastructure |
| **Composition root** | Tạo object, cấu hình và ghép dependency | Server bootstrap, worker bootstrap | Vòng ngoài |

Những thuật ngữ này **không phải phân loại tuyệt đối**. Một SDK cũng có thể chứa framework; một ORM có thể tự sở hữu connection pooling; framework web có thể tích hợp DI và transaction management. Điều cần xác định là **kiểu dữ liệu và quyền điều khiển của công cụ đã vượt qua ranh giới nào**.

Ví dụ, việc ứng dụng dùng một thư viện toán học ổn định trong domain không nhất thiết vi phạm nguyên tắc. Vấn đề nghiêm trọng hơn là domain phụ thuộc vào **lifecycle, network error, ORM entity, transaction semantics hoặc API của một nhà cung cấp** để thực hiện luật nghiệp vụ.

## 3. Framework là công cụ gọi mã của ta, không phải người thiết kế nghiệp vụ

Một khác biệt hữu ích giữa framework và library là **inversion of control**:

- Với library, code thường gọi hàm: `normalize(input)`, `parse(value)`.
- Với framework, code đăng ký callback, decorator hoặc handler để **framework gọi lại** tại thời điểm nhận HTTP request, broker message, cron trigger, transaction event.

Ví dụ framework HTTP điều phối:

~~~text
HTTP Server
   -> Framework Router
   -> Authentication Middleware
   -> Controller Handler
   -> ApproveEnrollment Use Case
   -> Application Result
   -> HTTP Presenter
~~~

Framework quyết định cách khởi động server, resolve route, cấu hình middleware và serialize HTTP response. Nó **không tự quyết định** ai được phép phê duyệt, Enrollment nào hợp lệ hoặc có được phê duyệt lần hai hay không.

### Hai loại “đảo ngược” không được nhầm

**Inversion of control ở runtime:** framework gọi controller qua callback.

**Dependency inversion trong cấu trúc mã:** adapter biết use case/port, còn use case không biết implementation của adapter. Hai cơ chế liên quan nhưng **không đồng nhất**.

Framework có thể gọi vào controller từ bên ngoài, trong khi source code bên trong vẫn **không import framework**.

## 4. Dependency Rule: phụ thuộc mã nguồn phải hướng vào trong

~~~mermaid
flowchart LR
    subgraph OUT["Vòng ngoài: Framework / Drivers / SDK"]
      WEB["HTTP framework"]
      WORKER["Message SDK"]
      DB["Database driver / ORM"]
      MAIL["Email SDK"]
    end
    subgraph AD["Interface Adapters"]
      CTRL["HTTP Controller"]
      CONSUMER["Message Consumer"]
      SQLAD["Enrollment Persistence Adapter"]
      ACCESSAD["Authorization Adapter"]
      EMAILAD["Notification Adapter"]
    end
    subgraph APP["Application"]
      UC["ApproveEnrollment"]
      NOTIUC["SendApprovalNotification"]
      PORT["EnrollmentRepository Port"]
      AUTH["ApproverAccess Port"]
      NOTIF["NotificationGateway Port"]
    end
    DOM["Enrollment Domain Aggregate"]
    WEB --> CTRL
    WORKER --> CONSUMER
    CTRL --> UC
    CONSUMER --> UC
    UC --> DOM
    UC --> PORT
    UC --> AUTH
    NOTIUC --> NOTIF
    DB --> SQLAD
    MAIL --> EMAILAD
    SQLAD -.->|"implements"| PORT
    ACCESSAD -.->|"implements"| AUTH
    EMAILAD -.->|"implements"| NOTIF
~~~

Sơ đồ mô tả quan hệ cấu trúc: adapter phân quyền hiện thực `ApproverAccess`, còn adapter gửi email hiện thực `NotificationGateway` cho **use case thông báo riêng**. Không nối email adapter vào port phân quyền hoặc gọi SDK gửi email trực tiếp từ `ApproveEnrollment`. Các nét đứt thể hiện adapter hiện thực interface được ứng dụng sở hữu, không đảo chiều phụ thuộc của core.

### Quy tắc cho phép

~~~text
adapters/http          -> application/use-cases + application/contracts
adapters/messaging     -> application/contracts
adapters/postgres      -> application/ports + domain
adapters/notification  -> application/ports
application            -> domain + application ports
bootstrap              -> application + adapter implementations
domain                 -> pure language/runtime concepts
~~~

### Các phụ thuộc cần tránh

~~~text
domain                 -> Spring / Express / NestJS
domain                 -> Prisma / Hibernate / PostgreSQL driver
application/use-cases  -> HTTP Request / response object
application/use-cases  -> Email provider SDK / cloud client
application            -> infrastructure concrete repository
application/ports      -> ORM model / external SDK response
~~~

**Điều cốt lõi:** dữ liệu và lời gọi runtime có thể đi theo hai hướng, nhưng **source dependency** của các vòng trong không hướng ra ngoài. Nếu `ApproveEnrollment` import lớp `PrismaClient`, việc thay ORM buộc sửa use case ngay cả khi chính sách phê duyệt không thay đổi.

## 5. Tại sao phải bảo vệ chính sách khỏi chi tiết dễ thay đổi?

Hãy liệt kê các lý do khiến phần mềm thay đổi:

| Nguồn thay đổi | Ví dụ | Nên ảnh hưởng tới |
| --- | --- | --- |
| **Nghiệp vụ** | Đăng ký chỉ được phê duyệt một lần | Domain entity, use case, test chính sách |
| **Giao thức vào** | REST chuyển sang GraphQL hoặc thêm CLI | Inbound adapter và presenter |
| **Schema lưu trữ** | Tách bảng, đổi kiểu JSONB | Persistence adapter, mapper/migration |
| **ORM/driver** | Đổi query API, connection handling | Persistence adapter/composition root |
| **Nhà cung cấp** | Email SDK đổi, webhook có format khác | Outbound adapter |
| **Triển khai/vận hành** | Đổi secrets, timeout, broker endpoint | Bootstrap/config/operations |
| **Kiểm thử** | Dùng in-memory fake thay DB để test use case | Test fake/contract |
| **Kỹ thuật cross-cutting** | Logging, tracing, metric backend | Middleware/decorator/telemetry adapter |

Mục tiêu không phải **không bao giờ sửa các vòng trong**. Nếu nghiệp vụ thật sự đổi, chính sách phải đổi và có test mới. Mục tiêu là **thay đổi công cụ không vô tình làm thay đổi nghiệp vụ**.

Một bằng chứng kiến trúc tốt: đổi web framework mà không cần sửa `Enrollment.approve()` và `ApproveEnrollment.execute()`. Nếu chuyển database khiến phải cập nhật hành vi `approve()`, cần kiểm tra xem policy đã bị chôn trong SQL/ORM lifecycle hay chưa.

## 6. Ví dụ xuyên suốt: phê duyệt đăng ký khóa học

Giả sử các quy tắc đơn giản:

- Enrollment có ID, Course ID, Student ID và trạng thái `PENDING` hoặc `APPROVED`.
- Chỉ từ `PENDING` mới được chuyển thành `APPROVED`.
- Actor phải có quyền phê duyệt Enrollment thuộc khóa tương ứng.
- Hai request đồng thời không được cùng phê duyệt từ snapshot cũ.
- Chỉ phát sự kiện `EnrollmentApproved` cho một transition đã commit.
- HTTP status, CLI output và broker ACK không thuộc domain.

Dòng chảy mong muốn:

~~~mermaid
sequenceDiagram
    participant A as HTTP/CLI/Consumer Adapter
    participant U as ApproveEnrollment
    participant R as EnrollmentRepository Port
    participant P as ApproverAccess Port
    participant D as Enrollment Domain
    A->>U: execute(actorId, enrollmentId)
    U->>R: load(enrollmentId)
    R-->>U: aggregate + version
    U->>P: canApprove(actorId, courseId)
    P-->>U: allowed / denied
    U->>D: approveAt(now)
    D-->>U: updated aggregate
    U->>R: saveApprovedIfVersionMatches
    R-->>U: saved / conflict
    U-->>A: application result
~~~

**Cảnh báo security:** adapter phải xác minh danh tính actor trước khi gọi use case. Nhưng use case vẫn phải thực thi **authorization cho hành động**; không phó thác toàn bộ quyền nghiệp vụ cho một HTTP middleware vì một ngày sau use case có thể được gọi từ CLI hoặc message consumer.

## 7. Domain entity không biết framework và ORM

Dùng TypeScript thuần để mô hình hóa một `Enrollment`. Ở đây entity được tạo bất biến: thay đổi trả instance mới để test và version management dễ quan sát.

~~~typescript
// domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "APPROVED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  courseId: string;
  studentId: string;
  status: EnrollmentStatus;
  approvedAtMs: number | null;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}

function validId(raw: unknown, prefix: string): raw is string {
  return typeof raw === "string" &&
    new RegExp("^" + prefix + "[a-z0-9]+(?:-[a-z0-9]+)*$")
      .test(raw);
}

export class Enrollment {
  private constructor(
    private readonly state: EnrollmentSnapshot
  ) {
    Object.freeze(this.state);
    Object.freeze(this);
  }

  static restore(raw: EnrollmentSnapshot): Enrollment {
    if (
      !validId(raw.id, "enr-") ||
      !validId(raw.courseId, "course-") ||
      !validId(raw.studentId, "student-")
    ) {
      throw new EnrollmentRuleError("INVALID_ID");
    }
    if (
      raw.status !== "PENDING" &&
      raw.status !== "APPROVED"
    ) {
      throw new EnrollmentRuleError("INVALID_STATUS");
    }
    if (raw.status === "PENDING" && raw.approvedAtMs !== null) {
      throw new EnrollmentRuleError("INVALID_PENDING_STATE");
    }
    if (
      raw.status === "APPROVED" &&
      (typeof raw.approvedAtMs !== "number" ||
        !Number.isSafeInteger(raw.approvedAtMs) ||
        raw.approvedAtMs < 0)
    ) {
      throw new EnrollmentRuleError("INVALID_APPROVED_STATE");
    }
    return new Enrollment({ ...raw });
  }

  get id(): string { return this.state.id; }
  get courseId(): string { return this.state.courseId; }
  get status(): EnrollmentStatus { return this.state.status; }

  approveAt(nowMs: number): Enrollment {
    if (this.state.status !== "PENDING") {
      throw new EnrollmentRuleError("ALREADY_APPROVED");
    }
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new EnrollmentRuleError("INVALID_TIME");
    }
    return Enrollment.restore({
      ...this.state,
      status: "APPROVED",
      approvedAtMs: nowMs
    });
  }

  toSnapshot(): EnrollmentSnapshot {
    return { ...this.state };
  }
}
~~~

Chính sách của domain:

- Không có setter `status` công khai.
- Không cho khôi phục `PENDING` nhưng có `approvedAtMs`.
- Không cho `APPROVED` nếu thiếu thời điểm hợp lệ.
- Không cho phê duyệt lần hai.
- Không có `@Entity`, `Prisma.Enrollment`, `EntityManager`, `HTTPError` hoặc SDK.

**Giới hạn của ví dụ:** `restore` khai báo parameter tĩnh `EnrollmentSnapshot` nhưng kiểm tra runtime một số invariant. Trong production, dữ liệu từ database/API nên được parse từ `unknown` tại adapter và/hoặc domain factory nhận `unknown` có kiểm tra shape toàn diện. TypeScript cast `as EnrollmentSnapshot` **không** thay thế runtime validation.

## 8. Hợp đồng ứng dụng mô tả nhu cầu, không mô tả công nghệ

Repository port:

~~~typescript
// application/ports/enrollment-repository.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type SaveApprovedOutcome =
  | { kind: "saved"; enrollmentId: string; version: number }
  | { kind: "conflict" };

export interface EnrollmentRepository {
  load(id: string): Promise<LoadedEnrollment | null>;

  /**
   * If saved:
   * - persist approved state only when version matches;
   * - increment version atomically;
   * - record EnrollmentApproved event in same DB transaction.
   * Conflict means no state/event change.
   * Technical errors must not masquerade as not-found.
   */
  saveApprovedIfVersionMatches(input: {
    updated: Enrollment;
    expectedVersion: number;
  }): Promise<SaveApprovedOutcome>;
}
~~~

Authorization port:

~~~typescript
// application/ports/approver-access.ts
export interface ApproverAccess {
  canApprove(input: {
    actorId: string;
    courseId: string;
  }): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}
~~~

**Vì sao hợp đồng ghi nhắc đến outbox?** Vì yêu cầu phát event đáng tin cậy là một cam kết của application. Adapter có thể dùng outbox trong cùng database transaction, nhưng application **không biết schema outbox hoặc broker SDK**.

Port không trả `Prisma.EnrollmentGetPayload`, `QueryResult<Row>`, `HttpResponse` hoặc `SendEmailResponse`. Nó trả những kết quả mà use case cần suy luận.

Một repository chỉ để gọi `create()`/`findAll()`/`update()` với cùng signature như ORM dễ trở thành **wrapper không có ý nghĩa**. Interface có ích khi mô tả điều kiện version, idempotency, invariant và outcome mà use case dựa vào.

## 9. Use case nhận port và domain, không nhận SDK client

~~~typescript
// application/use-cases/approve-enrollment.ts
import { EnrollmentRuleError } from
  "../../domain/enrollment";
import type {
  EnrollmentRepository
} from "../ports/enrollment-repository";
import type {
  ApproverAccess, Clock
} from "../ports/approver-access";

export type ApproveEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

export type ApproveEnrollmentResult =
  | { kind: "approved"; enrollmentId: string; version: number }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly approvers: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(
    input: ApproveEnrollmentCommand
  ): Promise<ApproveEnrollmentResult> {
    if (
      !input.actorId.trim() ||
      !input.enrollmentId.trim()
    ) {
      throw new Error("INVALID_COMMAND");
    }

    const loaded = await this.enrollments.load(input.enrollmentId);
    if (!loaded) {
      return { kind: "not-found" };
    }

    const allowed = await this.approvers.canApprove({
      actorId: input.actorId,
      courseId: loaded.entity.courseId
    });
    if (!allowed) {
      return { kind: "not-authorized" };
    }

    let approved;
    try {
      approved = loaded.entity.approveAt(
        this.clock.nowMs()
      );
    } catch (error) {
      if (
        error instanceof EnrollmentRuleError &&
        error.code === "ALREADY_APPROVED"
      ) {
        return { kind: "invalid-transition" };
      }
      throw error;
    }

    const persisted =
      await this.enrollments.saveApprovedIfVersionMatches({
        updated: approved,
        expectedVersion: loaded.version
      });

    return persisted.kind === "saved"
      ? {
          kind: "approved",
          enrollmentId: persisted.enrollmentId,
          version: persisted.version
        }
      : { kind: "conflict" };
  }
}
~~~

Trong class này:

- Không có loại `Request`, `Response`, `PrismaClient` hay provider SDK.
- Không có câu SQL hoặc annotation `@Transactional`.
- Kết quả được mô hình hóa bằng **discriminated union** theo ý nghĩa ứng dụng.
- Việc kiểm quyền nằm trong use case, không bị giới hạn bởi HTTP middleware.
- Lỗi SQL/connection là lỗi hạ tầng, không âm thầm biến thành `not-found`.

**Chú ý:** việc repository kiểm version và ghi event cùng transaction là **yêu cầu thiết kế**, không được bảo đảm chỉ nhờ TypeScript interface. Cần contract/integration tests của implementation.

## 10. Phân biệt inbound adapter với use case

Inbound adapter biến hình dạng dữ liệu **của kênh vào** thành command và chuyển application result sang giao thức. Ví dụ:

| Kênh | Input thô | Actor tin cậy từ đâu? | Output riêng |
| --- | --- | --- | --- |
| HTTP | Route params, JSON, headers | Middleware/session/JWT đã verify | HTTP status + JSON |
| CLI | Arguments/flags | CLI login/credential đã verify | Exit code + stdout/stderr |
| Message consumer | Payload + delivery metadata | Verified producer + actor binding | Outcome + ACK/retry/DLQ |
| Scheduled job | Job definition + scheduler metadata | Service identity/policy | Job status/telemetry |

Nếu CLI và HTTP cùng kích hoạt **một mục tiêu phê duyệt có cùng quyền**, chúng có thể gọi cùng `ApproveEnrollment.execute`. Nếu job tự động phê duyệt không có actor người dùng và cần policy khác, không giả mạo `actorId` để buộc dùng chung use case.

**Tái sử dụng một use case không có nghĩa mọi kênh phải có cùng cách xác thực hoặc cách xử lý lỗi kỹ thuật.**

## 11. HTTP controller: chuyển giao thức thành command

Adapter HTTP có thể tránh phụ thuộc trực tiếp vào kiểu Express để dễ unit test mapper; framework binding sẽ nằm ở lớp mỏng bên ngoài.

~~~typescript
// adapters/http/approve-controller.ts
import type {
  ApproveEnrollment,
  ApproveEnrollmentResult
} from "../../application/use-cases/approve-enrollment";

export type HttpRequestData = Readonly<{
  enrollmentIdParam: unknown;
  authenticatedActorId: string | null;
}>;

export type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function present(result: ApproveEnrollmentResult): HttpReply {
  switch (result.kind) {
    case "approved":
      return {
        status: 200,
        body: {
          outcome: "approved",
          enrollmentId: result.enrollmentId,
          version: result.version
        }
      };
    case "not-found":
      return { status: 404, body: { code: "NOT_FOUND" } };
    case "not-authorized":
      return { status: 403, body: { code: "FORBIDDEN" } };
    case "invalid-transition":
      return { status: 409, body: { code: "INVALID_TRANSITION" } };
    case "conflict":
      return { status: 409, body: { code: "STALE_VERSION" } };
  }
}

export async function postApproveEnrollment(
  raw: HttpRequestData,
  useCase: Pick<ApproveEnrollment, "execute">
): Promise<HttpReply> {
  if (!raw.authenticatedActorId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }
  if (
    typeof raw.enrollmentIdParam !== "string" ||
    !/^enr-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(
      raw.enrollmentIdParam
    )
  ) {
    return {
      status: 400,
      body: { code: "INVALID_ID" }
    };
  }

  return present(await useCase.execute({
    actorId: raw.authenticatedActorId,
    enrollmentId: raw.enrollmentIdParam
  }));
}
~~~

HTTP status là quyết định của presenter/API contract, **không phải domain rule**. Framework handler sẽ lấy route param, lấy actor **từ middleware đã xác minh**, gọi controller function rồi ghi status/body.

Một adapter production còn cần global error handler cho lỗi hạ tầng, timeout và tracing. Không đưa lỗi raw driver, stack trace hoặc database constraint name vào response công khai.

## 12. Framework binding cực mỏng: ví dụ Express

Một framework thực tế có router API và middleware riêng. Mã dưới minh họa chỗ **framework được phép xuất hiện**:

~~~typescript
// adapters/http/express-bindings.ts (illustrative)
import { Router } from "express";
import type { ApproveEnrollment } from
  "../../application/use-cases/approve-enrollment";
import { postApproveEnrollment } from
  "./approve-controller";

export function approvalRouter(
  useCase: ApproveEnrollment
): Router {
  const router = Router();

  // Yêu cầu middleware auth chạy trước router này.
  router.post("/:enrollmentId/approve", async (req, res, next) => {
    try {
      const actor = res.locals.authenticatedActorId;
      const reply = await postApproveEnrollment({
        enrollmentIdParam: req.params.enrollmentId,
        authenticatedActorId:
          typeof actor === "string" ? actor : null
      }, useCase);

      res.status(reply.status).json(reply.body);
    } catch (error) {
      next(error);
    }
  });

  return router;
}
~~~

Ví dụ dùng API thông dụng của Express, **không gắn với một phiên bản package cụ thể**. `res.locals.authenticatedActorId` phải được middleware verify credentials thiết lập; không được lấy từ header `X-User-Id` tự khai rồi coi là tin cậy. Cấu hình router/middleware và error handler phải được kiểm thử integration.

Khi đổi Express sang một HTTP framework khác, phần phải thay là **framework binding**, không phải `Enrollment.approveAt`, `ApproveEnrollment.execute` hoặc repository contract.

### Framework annotation/decorator không xấu tự thân

Một controller NestJS hoặc Java/Spring dùng `@Controller`, `@PostMapping`, `@Injectable` **ở vòng ngoài** là hợp lý. Điểm sai là bắt domain entity hoặc application policy phụ thuộc những decorator framework chỉ để controller hoạt động.

## 13. Driver và ORM nằm ở persistence adapter

**Driver** thực hiện giao tiếp thấp với DB: tạo connection, gửi SQL/parameters, trả rows và lỗi driver.

**ORM** thêm ánh xạ và lifecycle: object model, identity map, tracking, relation loading, migrations hoặc API query tùy công cụ.

Hai lựa chọn này phục vụ **cùng yêu cầu ứng dụng** nhưng có cách hiện thực khác nhau:

~~~text
ApproveEnrollment
       |
       v
EnrollmentRepository port
       |
       +-- Postgres SQL adapter -> driver -> PostgreSQL
       |
       +-- ORM adapter -> ORM -> DB driver -> PostgreSQL
       |
       +-- Test fake -> in-memory state
~~~

Application không được biết implementation nào đang được ghép. Nhưng **khả năng thay adapter không chỉ là biên dịch thành công**: SQL và ORM adapter phải giữ cùng semantics về version check, domain restore, outbox, transaction và lỗi hạ tầng.

### Một quy tắc thiết kế

Đừng vội tạo interface `GenericDbClient` rồi cho use case gọi `query(sql)`. Đó chỉ là **đổi tên cơ chế SQL** nhưng vẫn khiến application biết schema/query. Port nên mô tả **điều cần làm theo nghiệp vụ**, không mô tả ngôn ngữ của driver.

## 14. SQL schema và mapping: cơ sở dữ liệu không định nghĩa domain

Schema minh họa cho `Enrollment` và outbox:

~~~sql
CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  course_id TEXT NOT NULL,
  student_id TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('PENDING', 'APPROVED')),
  approved_at_ms BIGINT,
  version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),
  CONSTRAINT ck_approval_state CHECK (
    (status = 'PENDING' AND approved_at_ms IS NULL)
    OR
    (status = 'APPROVED' AND approved_at_ms IS NOT NULL
      AND approved_at_ms >= 0)
  )
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  aggregate_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  created_at_ms BIGINT NOT NULL
);
~~~

Schema là **một lớp bảo vệ dữ liệu**. Nó không biết ai có quyền phê duyệt hoặc quy tắc mới như “quản trị viên không phê duyệt đăng ký của chính mình”. Các chính sách đó thuộc domain/application.

**Lưu ý:** dùng `BIGINT` cho epoch milliseconds là lựa chọn kỹ thuật minh họa. Driver có thể trả giá trị lớn dưới dạng string để tránh mất độ chính xác trong JavaScript. Adapter phải kiểm tra và chuyển đổi an toàn; không ép raw row thành domain entity bằng `as Enrollment` rồi bỏ qua validation.

## 15. Adapter SQL: khôi phục domain aggregate từ row

Một PostgreSQL adapter cần biết driver/SQL, nhưng `EnrollmentRepository` ở application thì không. Mã sau dùng một SQL client abstraction **được định nghĩa bên trong vùng adapter**, chỉ để biểu diễn cách truy vấn; không giả định đó là một API thật của thư viện nào.

~~~typescript
// adapters/postgres/sql-client.ts
export type QueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number;
}>;

export interface SqlConnection {
  query<T>(
    statement: string,
    parameters: readonly unknown[]
  ): Promise<QueryResult<T>>;
}

export interface SqlDatabase extends SqlConnection {
  /**
   * Một connection duy nhất trong callback.
   * Resolve chỉ sau COMMIT thành công;
   * reject nếu callback throw hoặc COMMIT fail.
   */
  transaction<T>(
    callback: (tx: SqlConnection) => Promise<T>
  ): Promise<T>;
}
~~~

**Không** đưa `SqlDatabase` này vào application. Nó là hợp đồng nội bộ giúp SQL adapter có thể được lắp với driver cụ thể trong infrastructure.

Mapper phải kiểm tra dữ liệu từ DB:

~~~typescript
// adapters/postgres/enrollment-row-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type {
  LoadedEnrollment
} from "../../application/ports/enrollment-repository";

export type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  course_id: unknown;
  student_id: unknown;
  status: unknown;
  approved_at_ms: unknown;
  version: unknown;
}>;

function safeInteger(raw: unknown): number {
  const value =
    typeof raw === "string" && /^[0-9]+$/.test(raw)
      ? Number(raw)
      : raw;

  if (
    typeof value !== "number" ||
    !Number.isSafeInteger(value) ||
    value < 0
  ) {
    throw new Error("INVALID_DB_INTEGER");
  }
  return value;
}

function dbId(raw: unknown): string {
  if (typeof raw !== "string" || raw.length === 0) {
    throw new Error("INVALID_DB_ID");
  }
  return raw;
}

export function rowToLoaded(
  row: EnrollmentRow
): LoadedEnrollment {
  const status = row.status;
  if (status !== "PENDING" && status !== "APPROVED") {
    throw new Error("INVALID_DB_STATUS");
  }

  const entity = Enrollment.restore({
    id: dbId(row.enrollment_id),
    courseId: dbId(row.course_id),
    studentId: dbId(row.student_id),
    status,
    approvedAtMs: row.approved_at_ms === null
      ? null
      : safeInteger(row.approved_at_ms)
  });

  const version = safeInteger(row.version);
  if (version < 1) {
    throw new Error("INVALID_DB_VERSION");
  }

  return { entity, version };
}
~~~

Dữ liệu không hợp lệ trong DB phải là **lỗi chất lượng dữ liệu/hạ tầng**, không tự biến thành `null` (không tìm thấy) hoặc ép về `PENDING` để tiếp tục xử lý. Mapping là nơi nhận biết khác biệt giữa schema vật lý và invariant miền.

Khi đổi ORM hoặc driver, mapper có thể cần thay đổi; **factory và policy của `Enrollment` không cần**.

## 16. Adapter SQL: kiểm version và ghi outbox trong một commit

Một implementation của `EnrollmentRepository` dùng SQL cho phép chứng minh hai yêu cầu quan trọng:

- Chỉ một lệnh phê duyệt từ snapshot `PENDING`/version cũ được commit.
- Khi đã phê duyệt, outbox event `EnrollmentApproved` được ghi trong **cùng transaction**.

~~~typescript
// adapters/postgres/postgres-enrollment-repository.ts
import type {
  EnrollmentRepository,
  LoadedEnrollment,
  SaveApprovedOutcome
} from "../../application/ports/enrollment-repository";
import type { SqlDatabase } from "./sql-client";
import {
  rowToLoaded,
  type EnrollmentRow
} from "./enrollment-row-mapper";

export class PostgresEnrollmentRepository
  implements EnrollmentRepository {

  constructor(private readonly db: SqlDatabase) {}

  async load(id: string): Promise<LoadedEnrollment | null> {
    const found = await this.db.query<EnrollmentRow>(
      "SELECT enrollment_id, course_id, student_id, " +
      "status, approved_at_ms, version " +
      "FROM enrollments WHERE enrollment_id = $1",
      [id]
    );

    return found.rows[0]
      ? rowToLoaded(found.rows[0])
      : null;
  }

  async saveApprovedIfVersionMatches(input: {
    updated: import("../../domain/enrollment").Enrollment;
    expectedVersion: number;
  }): Promise<SaveApprovedOutcome> {
    const state = input.updated.toSnapshot();

    if (
      state.status !== "APPROVED" ||
      state.approvedAtMs === null
    ) {
      throw new Error("APPROVED_STATE_REQUIRED");
    }

    return this.db.transaction(async tx => {
      const updated = await tx.query<EnrollmentRow>(
        "UPDATE enrollments SET status = 'APPROVED', " +
        "approved_at_ms = $3, version = version + 1 " +
        "WHERE enrollment_id = $1 AND version = $2 " +
        "AND status = 'PENDING' " +
        "RETURNING enrollment_id, course_id, student_id, " +
        "status, approved_at_ms, version",
        [state.id, input.expectedVersion, state.approvedAtMs]
      );

      if (updated.rowCount !== 1) {
        // Không ghi event cho stale state/version.
        return { kind: "conflict" };
      }

      const saved = rowToLoaded(updated.rows[0]);

      await tx.query(
        "INSERT INTO outbox_events " +
        "(event_id, aggregate_id, event_type, " +
        "payload_json, created_at_ms) " +
        "VALUES ($1, $2, $3, $4::jsonb, $5)",
        [
          "evt-approval-" + state.id,
          state.id,
          "EnrollmentApproved",
          JSON.stringify({
            enrollmentId: state.id,
            courseId: state.courseId,
            studentId: state.studentId
          }),
          state.approvedAtMs
        ]
      );

      return {
        kind: "saved",
        enrollmentId: state.id,
        version: saved.version
      };
    });
  }
}
~~~

Mã này là ví dụ có thể đọc nhất quán với các kiểu trước, nhưng vẫn đòi **SqlDatabase.transaction implementation thật**, error mapping, connection pooling, retry policy và contract/integration tests. ID `evt-approval-<enrollmentId>` giả định **một sự kiện phê duyệt trên mỗi Enrollment**; nếu miền cho phép phê duyệt nhiều lần theo chu kỳ khác nhau, event ID phải có thêm attempt/transition ID.

### Ba lớp bảo vệ khác nhau

1. **Domain:** `approveAt()` ngăn transition không hợp lệ.
2. **Database adapter:** `WHERE status = 'PENDING' AND version = expected` ngăn snapshot cũ ghi đè.
3. **Transaction:** UPDATE và INSERT outbox hoặc cùng commit, hoặc cùng rollback.

Tối ưu vận hành không được bỏ qua các lớp bảo vệ ấy. Một ORM adapter thay thế phải giữ các hậu điều kiện, dù dùng dirty checking, explicit update hay Unit of Work.

### Không biến SQL driver error thành kết quả nghiệp vụ bừa bãi

- `0 row updated` là `conflict` theo contract này.
- Mất kết nối là lỗi kỹ thuật, **không** trả `not-found`.
- Constraint name cụ thể có thể được phân loại ở adapter; không lộ raw SQL lỗi ra HTTP.
- Nếu connection chết ngay lúc commit, có thể chưa biết transaction đã commit chưa; **không suy đoán** bằng cách trả `conflict` tùy ý.

## 17. Đổi SQL driver sang ORM: giữ hợp đồng, đổi cơ chế

ORM có thể giúp giảm code mapping, query và lifecycle; nhưng không nên ép application dùng kiểu `Prisma.Enrollment` hoặc JPA `EntityManager`.

Một ORM adapter cần thực hiện:

~~~text
EnrollmentRepository.load(id)
    -> ORM findUnique / query
    -> verify raw data and hydrate Enrollment aggregate
    -> return { entity, version }

EnrollmentRepository.saveApprovedIfVersionMatches(...)
    -> ORM transaction
    -> conditional update (status + expectedVersion)
    -> insert outbox event in same transaction
    -> map saved/conflict or raise technical error
~~~

**Không phải mọi ORM đều có cùng API**: Prisma, Hibernate, Sequelize và TypeORM khác nhau về transaction clients, dirty checking, entity lifecycle và concurrency controls. Hợp đồng ở application giữ nguyên; adapter phải chọn đúng API/transaction semantics mà ORM cụ thể hỗ trợ.

### Cẩn thận với ORM entities đi xuyên ranh giới

~~~typescript
// SAI khi ở application:
async execute(record: PrismaEnrollment): Promise<void> {
  record.status = "APPROVED";
  await prisma.enrollment.update(/* ... */);
}
~~~

Rủi ro: domain policy bị biến thành các phép gán cột; đổi ORM buộc sửa use case; test phải fake provider. Tệ hơn, một ORM có thể tự flush/cascade các thay đổi không mong muốn.

### Mapping tách vật lý khỏi ý nghĩa

- DB có cột `approved_at_ms`; domain dùng `approvedAtMs`.
- DB có enum/string đặc thù; domain dùng trạng thái được validate.
- DB có `version` phục vụ concurrency; domain không nhất thiết phải biết metadata đó.
- DB có foreign keys, joins và normalized tables; application chỉ cần aggregate và result.

**ORM có thể là công cụ rất tốt**, miễn nó không quyết định business invariants bằng side effects ngầm mà không có test.

## 18. ORM lifecycle, cascade và lazy loading là chuyện của adapter

Ví dụ JPA/Hibernate có **managed/detached entities**, dirty checking, flush, cascade và lazy loading. Những cơ chế đó không nằm trong hợp đồng domain `Enrollment.approveAt()`.

- Thay đổi một **managed JPA entity** có thể dẫn tới UPDATE ở flush, dù không gọi `save` tường minh.
- `CascadeType.REMOVE` có thể lan xóa từ parent sang child, nếu mapping khai báo.
- `orphanRemoval` có thể xóa child khi bị bỏ khỏi association.
- `FetchType.LAZY` có thể gây N+1 hoặc lỗi khi persistence context đã đóng.
- `flush` gửi SQL trong transaction **không đồng nghĩa commit**.

### Anti-pattern ORM điều khiển nghiệp vụ

~~~java
// SAI về ranh giới nếu xuất hiện trong domain/use case.
@Entity
class Enrollment {
    @ManyToOne(cascade = CascadeType.REMOVE)
    Student student; // Xóa enrollment có thể xóa Student.
}
~~~

Enrollment thường **không sở hữu vòng đời** của Student. Cascade REMOVE từ Enrollment sang Student có thể xóa dữ liệu người học ngoài ý định.

Một adapter JPA có thể tách `EnrollmentRow`/`StudentRow` và chỉ lưu một domain `Enrollment` phù hợp. Nếu dự án cố ý dùng cùng một model domain/JPA, đó là đánh đổi chấp nhận được ở hệ thống đơn giản, nhưng phải thừa nhận **sự phụ thuộc framework và nguy cơ lifecycle semantics lan vào domain**.

## 19. Transaction manager: framework giúp thực thi, không chọn hậu điều kiện

Một use case có thể yêu cầu `saveApprovedIfVersionMatches` commit cả trạng thái và outbox. Có hai cách phổ biến:

- **Transaction bên trong gateway:** như `PostgresEnrollmentRepository` ở trên; một thao tác của port nắm một atomic set.
- **Transaction decorator/Unit of Work:** application use case gọi các port cần chung một boundary; bootstrap/adapters mở một transaction thật bao quanh các lời gọi.

Trong Java/Spring, có thể dùng một **transactional decorator ở vòng ngoài**:

~~~java
// adapters/bootstrap/TransactionalApproveEnrollment.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public final class TransactionalApproveEnrollment {
    private final ApproveEnrollment useCase;

    public TransactionalApproveEnrollment(ApproveEnrollment useCase) {
        this.useCase = useCase;
    }

    @Transactional
    public ApproveEnrollmentResult execute(
        ApproveEnrollmentCommand command
    ) {
        return useCase.execute(command);
    }
}
~~~

Đây là **phác họa Spring/Java** dùng application classes cùng tên nhưng được hiện thực bằng Java; không import trực tiếp TypeScript classes ở ví dụ trước. Trong một dự án Java thực, domain/application phải có các type tương ứng.

### Các bẫy khi lầm tưởng transaction annotation là hợp đồng

| Tình huống | Hệ quả có thể xảy ra |
| --- | --- |
| Spring `@Transactional` trên method được gọi nội bộ qua `this` | Proxy-mode thường không intercept self-invocation |
| `REQUIRES_NEW` trong bước phải rollback chung | Inner commit có thể tồn tại khi outer rollback |
| Catch exception sau khi đã ghi rồi return rejected | Outer transaction có thể commit một phần nếu không abort |
| Gửi email bên trong transaction | Email không rollback; giữ lock lâu |
| `flush` thành công rồi phát event | Commit sau đó vẫn có thể fail |
| Hai datasource không cùng transaction manager | Một annotation không tạo atomicity xuyên DB |
| Checked exception dưới rollback rule mặc định | Spring có thể không rollback nếu không cấu hình |

Framework hỗ trợ mechanism mạnh, nhưng **quyết định những thay đổi nào buộc rollback chung vẫn phải được định nghĩa bởi nghiệp vụ**.

## 20. SDK bên ngoài: dịch phản hồi nhà cung cấp thành result của ứng dụng

Giả sử sau khi Enrollment được phê duyệt, hệ thống cần gửi email. Use case phê duyệt **không nên** gọi trực tiếp provider SDK trong DB transaction. Một handler hậu commit đọc event từ broker/outbox rồi gọi một `NotificationGateway`.

~~~typescript
// application/ports/notification-gateway.ts
export type NotificationCommand = Readonly<{
  eventId: string;
  recipientStudentId: string;
  courseId: string;
  template: "ENROLLMENT_APPROVED";
}>;

export type NotificationOutcome =
  | { kind: "accepted"; providerReference: string }
  | { kind: "permanent-rejection"; code: string };

export interface NotificationGateway {
  submit(
    command: NotificationCommand
  ): Promise<NotificationOutcome>;
}
~~~

**Vì sao dùng từ `accepted` thay vì `delivered`?** Nhiều provider chỉ xác nhận **đã tiếp nhận yêu cầu gửi**, không bảo đảm người nhận đã nhận trong inbox. Contract không được hứa mạnh hơn điều external API bảo đảm.

### Adapter đổi giữa SDK và port

~~~typescript
// adapters/notification/provider-notification-adapter.ts
import type {
  NotificationGateway,
  NotificationCommand,
  NotificationOutcome
} from "../../application/ports/notification-gateway";

// Interface sau tượng trưng một SDK cụ thể ở vùng adapter,
// không phải API của một nhà cung cấp có thật.
export interface EmailSdkClient {
  enqueue(input: {
    externalId: string;
    to: string;
    templateId: string;
    variables: Record<string, string>;
  }): Promise<{
    id: string;
    status: "QUEUED" | "REJECTED";
    rejectionCode?: string;
  }>;
}

export interface StudentContactReader {
  emailAddressFor(studentId: string): Promise<string | null>;
}

export class ProviderNotificationAdapter
  implements NotificationGateway {

  constructor(
    private readonly sdk: EmailSdkClient,
    private readonly contacts: StudentContactReader
  ) {}

  async submit(
    command: NotificationCommand
  ): Promise<NotificationOutcome> {
    const email =
      await this.contacts.emailAddressFor(
        command.recipientStudentId
      );

    if (!email) {
      return {
        kind: "permanent-rejection",
        code: "NO_CONTACT"
      };
    }

    const result = await this.sdk.enqueue({
      externalId: command.eventId,
      to: email,
      templateId: "enrollment-approved-v1",
      variables: { courseId: command.courseId }
    });

    if (result.status === "REJECTED") {
      return {
        kind: "permanent-rejection",
        code: result.rejectionCode ?? "PROVIDER_REJECTED"
      };
    }

    return {
      kind: "accepted",
      providerReference: result.id
    };
  }
}
~~~

Đây là adapter minh họa; `EmailSdkClient` được mô hình hóa như một cổng riêng **bên trong adapter**, không phản ánh API thật của bất kỳ nhà cung cấp nào. Khi tích hợp SDK thực, phần translator nằm ở adapter/SDK binding. Đừng đặt tên credential, SDK error classes hoặc field `templateId` của provider vào application port nếu nghiệp vụ không cần chúng.

### Không nhầm đổi provider với đổi nghiệp vụ

Nếu provider A có field `QUEUED` và provider B trả HTTP 202, cả hai có thể được ánh xạ thành `accepted` nếu chúng có cùng semantics. Nhưng nếu provider B chỉ ghi nhận “request đã nhận” chưa đảm bảo enqueue, phải điều chỉnh adapter và hợp đồng cho đúng; **không** tự tuyên bố kết quả tương đương để có một interface đẹp.

## 21. Xác thực và phân quyền: hai trách nhiệm khác nhau

- **Authentication:** kiểm tra người gọi là ai qua JWT, session, mTLS, CLI credential hoặc signed message.
- **Authorization:** kiểm tra actor có được thực hiện hành động trên đối tượng đó không.

Inbound adapter thường dùng middleware/SDK để xác minh credential và tạo **trusted actor context**. Application `ApproverAccess.canApprove(actorId, courseId)` kiểm tra chính sách quyền phê duyệt của actor đối với Course.

### Nguy cơ khi phụ thuộc middleware

Nếu use case giả định “chỉ HTTP controller gọi đến nên middleware đã kiểm quyền”, CLI hoặc message handler mới có thể bỏ qua luật. **Bảo vệ quyền nghiệp vụ ở use case**, đồng thời không bỏ xác thực danh tính ở mỗi kênh vào.

### SDK xác thực cũng là adapter concern

- JWT parser/identity SDK có thể nằm trong inbound auth adapter.
- Application có thể nhận `AuthenticatedActor` hoặc `ActorContext` đã được xác nhận theo hợp đồng.
- Domain không nhận raw bearer token, HTTP header hoặc identity-provider-specific claim tree.
- Nếu cần kiểm tra dynamic permissions, use case gọi `ApproverAccess` port; implementation có thể dùng database hoặc external authorization SDK.

**Không tin** trường `actorId` tự khai trong request/message nếu chưa được xác thực. Đổi identity provider phải không khiến `Enrollment.approveAt()` biết định dạng token.

## 22. SDK cloud storage, search và payment: cùng một nguyên tắc

Một hệ thống học tập còn có thể dùng:

| Nhu cầu ứng dụng | Port theo mục tiêu | SDK/driver được che trong adapter |
| --- | --- | --- |
| Lưu tài liệu khóa học | `CourseMaterialStore.saveArtifact` | Object storage SDK |
| Tạo liên kết tải tạm | `MaterialAccess.issueDownload` | Signed URL API |
| Thu học phí | `PaymentGateway.authorize` | Payment provider SDK |
| Tra cứu nội dung | `CourseSearch.searchPublished` | Search engine SDK |
| Gửi thông báo | `NotificationGateway.submit` | Email/push SDK |
| Lấy giờ hệ thống | `Clock.nowMs` | Runtime clock |
| Tạo ID | `IdSource.next` | UUID/ULID library |
| Ghi telemetry | `Telemetry.record` hoặc decorator | OpenTelemetry/vendor SDK |

**Không tạo một interface cho mọi hàm của SDK.** Một port tốt nói “cấp quyền tải tài liệu trong 15 phút” hoặc “ủy quyền thanh toán một số tiền” nếu đó là nhu cầu nghiệp vụ, thay vì sao chép `s3.putObject`/`stripe.paymentIntents.create` vào application.

### Ví dụ đường dẫn lưu file

Không cho domain trả object storage key cố định theo layout của vendor. Có thể dùng value object `MaterialId` và metadata `StoredMaterialRef` độc lập provider. Adapter chịu trách nhiệm bucket/key, encryption, ACL, signed URL, expiration và mapping lỗi.

Nếu ứng dụng thật sự cần một capability chỉ provider A có, đừng che giấu điều đó bằng interface giả vờ portable; ghi nhận **vendor-specific contract** và chi phí migration. Sự độc lập cần phải **đúng sự thật**, không phải chỉ đổi tên kiểu dữ liệu.

## 23. Error taxonomy: framework exception không phải business result

Một lỗi có thể xảy ra ở các tầng khác nhau:

| Tình huống | Ý nghĩa | Kết quả đúng |
| --- | --- | --- |
| Enrollment đang `APPROVED` | Domain từ chối state transition | `invalid-transition` |
| Actor không có quyền phê duyệt | Authorization | `not-authorized` |
| Enrollment ID không tồn tại | Application lookup | `not-found` |
| Version thay đổi | Concurrency | `conflict` |
| Database timeout | Hạ tầng không khả dụng tạm thời | Technical failure, retry policy |
| Database commit chưa rõ | Có thể đã ghi hoặc chưa ghi | Idempotency/reconciliation |
| Email provider rate limit | SDK dependency throttling | Backoff/retry trong notification worker |
| Email bị từ chối vĩnh viễn | Provider/business contact issue | Permanent rejection + observability |
| HTTP body sai shape | Inbound validation | HTTP 400 hoặc CLI input error |
| Broker giao trùng | Delivery semantics | Idempotent processing và ACK đúng |

Một taxonomy tối thiểu cho outbound port failures:

~~~typescript
// application/errors/dependency-failure.ts
export class DependencyFailure extends Error {
  constructor(
    public readonly kind:
      | "TEMPORARY_UNAVAILABLE"
      | "UNKNOWN_COMMIT_RESULT"
      | "PERMANENT_DEPENDENCY_FAILURE"
  ) {
    super(kind);
    this.name = "DependencyFailure";
  }
}
~~~

Adapter chuyển driver/SDK errors sang dạng ứng dụng **có nghĩa**, nhưng không nên bắt mọi exception rồi ném `TEMPORARY_UNAVAILABLE`. Một bug mapping null hoặc invariant DB bị vi phạm có thể cần alert/khắc phục, không phải retry vô hạn.

Không đưa error class của Stripe/Postgres/Prisma/Express vào domain. Người dùng HTTP cũng không cần biết vendor error codes; presenter trả mã API an toàn.

## 24. Retry, timeout và circuit breaker ở đâu?

Không phải mọi retry đều giống nhau:

- **HTTP inbound retry:** client có thể gửi lại khi timeout.
- **Database transient retry:** adapter/transaction decorator có thể retry một transaction bị serialization failure nếu operation idempotent.
- **SDK HTTP retry:** thư viện có thể tự retry 429/5xx.
- **Broker redelivery:** consumer có thể nhận lại cùng message.
- **Workflow retry:** process manager tiếp tục một bước đã biết trạng thái.

Nếu cả SDK, adapter, use case và controller cùng retry 3 lần, tổng số yêu cầu thực tế có thể tăng theo cấp số nhân. **Chọn một chủ thể điều phối retry chính**, xác định retry budget, timeout, backoff, jitter và idempotency key.

### Trong application cần biết điều gì?

Application có thể cần phân biệt kết quả cuối cùng và khả năng retry dựa trên semantics nghiệp vụ. Nó **không cần biết** `AxiosError`, `ECONNRESET`, provider status 429 hoặc cấu hình connection pool.

### Một ví dụ an toàn

Gửi thông báo dựa trên `eventId` cố định; nếu worker retry sau khi provider đã nhận request nhưng phản hồi bị mất, adapter dùng idempotency key của provider **nếu được hỗ trợ**, hoặc giữ một ledger riêng theo delivery semantics. Không tự khẳng định exactly-once email chỉ vì đã thêm một port.

## 25. Event, broker SDK và use case không nên bị buộc chung vòng đời

Một **command message** yêu cầu ứng dụng thực hiện hành động; **domain event** ghi nhận một sự thật đã xảy ra.

~~~json
{
  "messageType": "ApproveEnrollmentRequested",
  "messageId": "msg-10",
  "actorId": "manager-1",
  "enrollmentId": "enr-42"
}
~~~

~~~json
{
  "eventType": "EnrollmentApproved",
  "eventId": "evt-approval-enr-42",
  "enrollmentId": "enr-42"
}
~~~

**Không** nhận `EnrollmentApproved` rồi gọi `ApproveEnrollment.execute` để “tái sử dụng code” — như vậy là cố phê duyệt lại một hành động đã diễn ra. Event consumer có thể gọi một use case khác như `SendApprovalNotification` hoặc cập nhật read projection.

Message SDK cung cấp receive/ack/retry/offset commit; consumer adapter chuyển payload đã xác minh thành application command. Use case không nhận `BrokerDelivery`.

### Thứ tự ACK và kết quả

Một delivery chỉ nên được ACK khi đã **giải quyết** thông điệp theo hợp đồng, có thể là business success hoặc rejection terminal đã được ghi nhận. ACK không đồng nghĩa phê duyệt thành công. Nếu DB commit rồi ACK bị mất, message có thể được giao lại, vì vậy command handler phải có **idempotency/duplicate-result semantics** thích hợp.

**Đặc biệt:** ví dụ use case hiện tại trả `invalid-transition` nếu Enrollment đã `APPROVED`. Đối với command consumer muốn **bảo đảm outcome gốc khi redelivery**, cần inbox/result ledger hoặc policy ghi nhận đúng duplicate command, không tự hiểu mọi `invalid-transition` là delivery success tương đương. Đó là một vấn đề contract, không phải lý do cho use case phụ thuộc SDK.

## 26. Logging, tracing và metrics: quan sát mà không làm bẩn domain

Một implementation ngoài có thể thêm logging/tracing/metrics qua decorator:

~~~typescript
// adapters/observability/observed-approver.ts
import type {
  ApproveEnrollment,
  ApproveEnrollmentCommand,
  ApproveEnrollmentResult
} from "../../application/use-cases/approve-enrollment";

export interface AppMetrics {
  recordOperation(input: {
    operation: string;
    outcome: string;
    durationMs: number;
  }): void;
}

export class ObservedApprover {
  constructor(
    private readonly inner: Pick<ApproveEnrollment, "execute">,
    private readonly metrics: AppMetrics,
    private readonly nowMs: () => number
  ) {}

  async execute(
    command: ApproveEnrollmentCommand
  ): Promise<ApproveEnrollmentResult> {
    const started = this.nowMs();
    try {
      const result = await this.inner.execute(command);
      this.metrics.recordOperation({
        operation: "ApproveEnrollment",
        outcome: result.kind,
        durationMs: this.nowMs() - started
      });
      return result;
    } catch (error) {
      this.metrics.recordOperation({
        operation: "ApproveEnrollment",
        outcome: "technical-error",
        durationMs: this.nowMs() - started
      });
      throw error;
    }
  }
}
~~~

Decorator có thể sử dụng vendor telemetry SDK **ở vòng ngoài**. Không nên để `Enrollment.approveAt()` gọi `Sentry.captureException` hoặc phải import OpenTelemetry SDK chỉ để thực hiện state transition.

### Lưu ý an toàn dữ liệu

Không log bearer token, mật khẩu, access key, nội dung email hoặc toàn bộ object người học. Trace/span IDs và correlation IDs có thể được đưa qua request context/adapter; nếu application thật sự cần auditing có nghĩa nghiệp vụ, hãy mô hình hóa **audit event/policy** riêng chứ không nhầm với debug log.

## 27. Cấu hình và secrets thuộc composition root/hạ tầng

Framework giúp đọc environment variables, config files và secret managers. Domain không nên có:

~~~typescript
// SAI trong domain/usecase:
const database = process.env.DATABASE_URL;
const mailKey = process.env.EMAIL_API_KEY;
const client = new ExternalEmailSdk(mailKey);
~~~

Thay vào đó:

- Bootstrap đọc và validate cấu hình.
- Tạo driver/ORM client hoặc SDK theo cấu hình.
- Tạo persistence/notification adapters.
- Inject adapters vào use case/ports.
- Đảm bảo secrets không bị gửi vào domain result hoặc log.

### Config contract ở bootstrap

~~~typescript
// bootstrap/runtime-config.ts
export type RuntimeConfig = Readonly<{
  databaseUrl: string;
  httpPort: number;
  emailApiKey: string;
  emailEndpoint: string;
}>;

export function validateRuntimeConfig(
  raw: Record<string, string | undefined>
): RuntimeConfig {
  const url = raw.DATABASE_URL;
  const key = raw.EMAIL_API_KEY;
  const endpoint = raw.EMAIL_ENDPOINT;
  const port = Number(raw.HTTP_PORT ?? "8080");

  if (!url || !key || !endpoint ||
      !Number.isInteger(port) || port < 1 || port > 65535) {
    throw new Error("INVALID_RUNTIME_CONFIGURATION");
  }

  return {
    databaseUrl: url,
    emailApiKey: key,
    emailEndpoint: endpoint,
    httpPort: port
  };
}
~~~

Đây là validation tối thiểu, chưa kiểm scheme URL, TLS, credential scope hoặc cấu hình theo môi trường. Không cần chuyển các giá trị này thành port của domain nếu chúng chỉ phục vụ xây dựng adapter.

**Thiết kế security:** tách secrets khỏi config công khai, rotate credentials, dùng least-privilege account và ghi audit thay đổi cấu hình ở lớp vận hành. Clean Architecture hỗ trợ việc đổi cơ chế, **không tự động bảo đảm security**.

## 28. Composition root lắp ứng dụng với hạ tầng cụ thể

Sau khi domain và application chỉ biết ports, **ai chọn adapter thật**? Composition root ở vòng ngoài.

~~~typescript
// bootstrap/build-approval-application.ts
import { ApproveEnrollment } from
  "../application/use-cases/approve-enrollment";
import type {
  ApproverAccess,
  Clock
} from "../application/ports/approver-access";
import { PostgresEnrollmentRepository } from
  "../adapters/postgres/postgres-enrollment-repository";
import type { SqlDatabase } from
  "../adapters/postgres/sql-client";
import { ObservedApprover } from
  "../adapters/observability/observed-approver";
import type { AppMetrics } from
  "../adapters/observability/observed-approver";

export type ApprovalDependencies = Readonly<{
  database: SqlDatabase;
  approvers: ApproverAccess;
  clock: Clock;
  metrics: AppMetrics;
}>;

export function buildApprovalApplication(
  deps: ApprovalDependencies
) {
  const enrollments =
    new PostgresEnrollmentRepository(deps.database);

  const approveEnrollment = new ApproveEnrollment(
    enrollments,
    deps.approvers,
    deps.clock
  );

  const observed = new ObservedApprover(
    approveEnrollment,
    deps.metrics,
    () => deps.clock.nowMs()
  );

  return { approveEnrollment: observed };
}
~~~

Wiring này tách:

- **Decision:** cần `EnrollmentRepository`, `ApproverAccess`, `Clock`.
- **Selection:** dùng `PostgresEnrollmentRepository` và implementation authorizer cụ thể.
- **Cross-cutting:** đo metric qua decorator.
- **Lifecycle:** tạo/dừng connection pool và SDK client ở bootstrap, không ở domain.

`SqlDatabase`, `ApproverAccess` và `AppMetrics` cần implementation/cấu hình thật trước khi chạy. Đây là **composition root mẫu**, không phải server hoàn chỉnh.

### Cấu hình nhiều entry points

~~~text
Web deployment
  -> bootstrap SQL connection + auth middleware
  -> buildApprovalApplication
  -> approvalRouter / HTTP presenter

CLI deployment
  -> bootstrap SQL connection + CLI identity
  -> buildApprovalApplication
  -> CLI formatter

Worker deployment
  -> bootstrap DB connection + message verifier
  -> buildApprovalApplication
  -> message consumer / ACK policy

Notification worker
  -> bootstrap event consumer + EmailSdkClient
  -> ProviderNotificationAdapter
  -> notification command handler
~~~

Ba process không cần chia sẻ cùng **instance trong RAM**. Chúng có thể sử dụng cùng class/application contract, mỗi process tự cấu hình dependency theo deployment boundary.

### Có cần DI framework không?

Không bắt buộc. Composition root có thể tạo object bằng `new`, factory function hoặc DI container. Container giúp quản lý scope và wiring khi hệ thống lớn; **nó không phải điều kiện để Clean Architecture đúng**.

Một DI container cấu hình sai vẫn có thể inject SDK trực tiếp vào domain; vì vậy không lấy việc “có dependency injection” làm bằng chứng Dependency Rule đã được giữ.

## 29. CLI và message consumer có thể dùng lại use case mà không biết HTTP framework

Một CLI handler có thể gọi cùng `approveEnrollment.execute`, chỉ khác cách parse args và trình bày result:

~~~typescript
// adapters/cli/approve-command.ts
import type {
  ApproveEnrollmentCommand,
  ApproveEnrollmentResult
} from "../../application/use-cases/approve-enrollment";

export type ApprovalExecutor = Readonly<{
  execute(command: ApproveEnrollmentCommand):
    Promise<ApproveEnrollmentResult>;
}>;

export type CliResult = Readonly<{
  exitCode: number;
  stdout: string;
  stderr: string;
}>;

export async function runApproveCommand(
  args: readonly string[],
  actorIdFromVerifiedSession: string | null,
  executor: ApprovalExecutor
): Promise<CliResult> {
  if (!actorIdFromVerifiedSession) {
    return {
      exitCode: 3,
      stdout: "",
      stderr: "Chưa xác thực người dùng"
    };
  }
  if (
    args.length !== 2 ||
    args[0] !== "--enrollment" ||
    !/^enr-[a-z0-9]+(?:-[a-z0-9]+)*$/.test(args[1] ?? "")
  ) {
    return {
      exitCode: 2,
      stdout: "",
      stderr: "Cách dùng: approve --enrollment enr-42"
    };
  }

  const result = await executor.execute({
    actorId: actorIdFromVerifiedSession,
    enrollmentId: args[1]
  });

  if (result.kind === "approved") {
    return {
      exitCode: 0,
      stdout: "Đã phê duyệt " + result.enrollmentId,
      stderr: ""
    };
  }

  return {
    exitCode: result.kind === "not-authorized" ? 3 : 4,
    stdout: "",
    stderr: "Không thể phê duyệt: " + result.kind
  };
}
~~~

`process.argv`, `process.exitCode` và terminal IO chỉ cần ở CLI entrypoint, không phải use case. Các exit codes là **quy ước CLI minh họa**, không phải business policy.

### Message consumer có trách nhiệm khác

Message SDK có delivery/offset/ACK, còn application có result:

~~~text
Raw broker delivery
  -> verify producer and actor binding
  -> decode + validate command schema
  -> ApproveEnrollment.execute
  -> map application result to terminal outcome / retry
  -> persist outcome if contract requires
  -> ACK/commit offset only after handling is durable
~~~

Broker giao lặp có thể khiến lần xử lý sau nhận `invalid-transition` vì Enrollment đã được phê duyệt ở lần đầu. **Không tự coi đó là thành công của chính message** khi chưa có idempotency/result ledger chứng minh. Inbox lưu `messageId`/payload fingerprint và kết quả terminal nếu producer cần nhận lại đúng outcome gốc.

Việc thêm message SDK là một thay đổi ở adapter/worker, không có lý do khiến `Enrollment.approveAt()` nhập các kiểu `DeliveryTag` hoặc `KafkaMessage`.

## 30. Unit test domain thuần: không mở framework hoặc database

Một lợi thế thực tế là **domain tests độc lập công nghệ**. Chúng phản ánh luật nghiệp vụ thay vì cách ORM lưu entity.

~~~typescript
// tests/domain/enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";

const pending = Enrollment.restore({
  id: "enr-42",
  courseId: "course-9",
  studentId: "student-7",
  status: "PENDING",
  approvedAtMs: null
});

const approved = pending.approveAt(2000);

assert.equal(pending.status, "PENDING");
assert.equal(approved.status, "APPROVED");
assert.equal(approved.toSnapshot().approvedAtMs, 2000);

assert.throws(() => approved.approveAt(2100));
assert.throws(() => Enrollment.restore({
  id: "enr-43",
  courseId: "course-9",
  studentId: "student-7",
  status: "APPROVED",
  approvedAtMs: null
}));
~~~

Test này không cần Express, Prisma, PostgreSQL, Spring, SMTP hay Internet. Nếu thay framework, **các test domain không cần sửa** trừ khi chính sách thật sự đổi.

Để chặt hơn, cần thử ID sai, thời gian âm/không nguyên, trạng thái bất hợp lệ và hành vi khi restore dữ liệu runtime lỗi. Dữ liệu test nên bám contract domain chứ không hardcode schema SQL.

## 31. Use case unit test: port fake không phải SDK mock

Use case cần `EnrollmentRepository` và `ApproverAccess`. Unit test inject fake trực tiếp.

~~~typescript
// tests/application/approve-enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import { ApproveEnrollment } from
  "../../application/use-cases/approve-enrollment";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";

const calls: string[] = [];

const entity = Enrollment.restore({
  id: "enr-42",
  courseId: "course-9",
  studentId: "student-7",
  status: "PENDING",
  approvedAtMs: null
});

const repository: EnrollmentRepository = {
  async load(id) {
    calls.push("load:" + id);
    return { entity, version: 4 };
  },
  async saveApprovedIfVersionMatches(input) {
    calls.push("save:" + input.expectedVersion);
    assert.equal(input.updated.status, "APPROVED");
    assert.equal(input.updated.toSnapshot().approvedAtMs, 2000);
    return {
      kind: "saved",
      enrollmentId: "enr-42",
      version: 5
    };
  }
};

const useCase = new ApproveEnrollment(
  repository,
  {
    async canApprove(input) {
      calls.push("authorize:" + input.actorId);
      return input.actorId === "manager-1" &&
        input.courseId === "course-9";
    }
  },
  { nowMs: () => 2000 }
);

const result = await useCase.execute({
  actorId: "manager-1",
  enrollmentId: "enr-42"
});

assert.deepEqual(result, {
  kind: "approved",
  enrollmentId: "enr-42",
  version: 5
});
assert.deepEqual(calls, [
  "load:enr-42",
  "authorize:manager-1",
  "save:4"
]);
~~~

**Đọc được từ test này:** use case điều phối đúng, gọi guard, không dùng direct SDK. **Chưa chứng minh:** PostgreSQL thực sự cập nhật version nguyên tử, outbox commit cùng transition hoặc connection timeout được xử lý đúng. Cần integration/contract tests khác.

### Một test bảo vệ authorization

~~~typescript
let writes = 0;

const deniedCase = new ApproveEnrollment(
  {
    async load() { return { entity, version: 4 }; },
    async saveApprovedIfVersionMatches() {
      writes += 1;
      throw new Error("MUST_NOT_WRITE");
    }
  },
  {
    async canApprove() { return false; }
  },
  { nowMs: () => 2000 }
);

assert.deepEqual(
  await deniedCase.execute({
    actorId: "student-7",
    enrollmentId: "enr-42"
  }),
  { kind: "not-authorized" }
);
assert.equal(writes, 0);
~~~

Nếu quyền chỉ được kiểm ở REST controller, test use case này có thể không tồn tại; đó là dấu hiệu boundary yếu.

## 32. Adapter contract test: mọi implementation phải giữ cùng lời hứa

Hai adapter có thể cùng `implements EnrollmentRepository` ở TypeScript nhưng có behavior khác nhau. Hãy viết một bộ contract tests để kiểm:

| Contract | Kỳ vọng với mọi implementation |
| --- | --- |
| `load(nonexistent)` | `null`, không ném lỗi vô cớ |
| `load(existing)` | Domain entity hợp lệ, version đúng |
| `save...` khi expected version khớp | State `APPROVED` commit, version tăng |
| Save từ snapshot version cũ | `conflict` và không thay state |
| Save khi entity không `APPROVED` | Không ghi; trả lỗi hợp đồng |
| DB/data corruption | Báo lỗi, không tạo entity sai |
| Driver/ORM unavailable | Technical error, không giả làm `not-found` |
| Ghi trạng thái nhưng outbox INSERT lỗi | Cả hai rollback |
| Retry request đã commit | Không thêm event phê duyệt lần hai |

### Fixture contract test (khung minh họa)

~~~typescript
// tests/contracts/enrollment-repository.contract.ts
import { describe, it, beforeEach, afterEach }
  from "node:test";
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";

type Fixture = Readonly<{
  repository: EnrollmentRepository;
  seed: (enrollment: Enrollment, version: number) => Promise<void>;
  getCommitted: (id: string) => Promise<{
    status: string;
    version: number;
    outboxCount: number;
  } | null>;
  dispose: () => Promise<void>;
}>;

export function enrollmentRepositoryContract(
  name: string,
  createFixture: () => Promise<Fixture>
) {
  describe(name, () => {
    let fixture: Fixture;

    beforeEach(async () => {
      fixture = await createFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    it("stale version không được ghi", async () => {
      const pending = Enrollment.restore({
        id: "enr-42",
        courseId: "course-9",
        studentId: "student-7",
        status: "PENDING",
        approvedAtMs: null
      });
      await fixture.seed(pending, 4);

      const approved = pending.approveAt(2000);
      const result = await fixture.repository
        .saveApprovedIfVersionMatches({
          updated: approved,
          expectedVersion: 3
        });

      assert.deepEqual(result, { kind: "conflict" });
      assert.deepEqual(
        await fixture.getCommitted("enr-42"),
        { status: "PENDING", version: 4, outboxCount: 0 }
      );
    });
  });
}
~~~

Code này là **khung contract tests**, chưa cung cấp các fixture tạo database hoặc test fake. Mỗi adapter có fixture riêng để seed dữ liệu và cleanup. Đối với hạ tầng thật, test phải đọc committed state bằng connection/transaction độc lập.

**Không được** coi fake in-memory là bằng chứng consistency xuyên nhiều process. Fake kiểm thử contract ở mức logic một process; driver/ORM adapter cần integration/concurrency tests với database thật.

## 33. Integration test persistence: transaction và ORM behavior không được giả định

Một SQL/ORM adapter có thể sai dù type-check và fake tests xanh. Những trường hợp phải kiểm chứng trên hạ tầng:

~~~text
[ ] Load row -> Domain factory chặn dữ liệu không hợp lệ.
[ ] APPROVED state + outbox event commit trong cùng transaction.
[ ] Outbox INSERT lỗi -> UPDATE Enrollment rollback.
[ ] Two approvals same version -> chỉ một commit.
[ ] Stale version -> conflict, không ghi event.
[ ] Deferred constraint/commit failure -> không trả saved.
[ ] Connection failure around COMMIT -> có reconciliation/idempotency.
[ ] ORM-managed child updates -> root version phù hợp contract.
[ ] Cascade / orphan removal không xóa ngoài nghiệp vụ.
[ ] Không có N+1 nghiêm trọng trong query projection.
[ ] Driver trả BIGINT string -> mapper không mất chính xác.
[ ] Pool/transaction connection được đóng/trả lại sau failure.
~~~

### Concurrency test với hai connection

~~~typescript
// Pseudocode integration test.
const [a, b] = await Promise.all([
  repoOnConnectionA.saveApprovedIfVersionMatches({
    updated: approvedA,
    expectedVersion: 4
  }),
  repoOnConnectionB.saveApprovedIfVersionMatches({
    updated: approvedB,
    expectedVersion: 4
  })
]);

assert.equal(
  [a, b].filter(x => x.kind === "saved").length,
  1
);
assert.equal(
  [a, b].filter(x => x.kind === "conflict").length,
  1
);

// Đọc DB từ connection mới:
// status APPROVED, version 5, đúng 1 outbox event.
~~~

Các biến `repoOnConnectionA`, `repoOnConnectionB`, `approvedA`, `approvedB` phải được tạo trong fixture thực. Trong database thật, concurrency test cần chạy **cùng thời điểm có kiểm soát** để bắt race; `Promise.all` không tự bảo đảm đạt mọi interleaving. Fault injection và nhiều lần chạy có thể bổ sung độ tin cậy.

### ORM không chỉ là wrapper SQL

Nếu đổi từ SQL sang ORM, còn phải kiểm:

- ORM lazy loading/query performance.
- Dirty checking và thời điểm flush/commit.
- Mapping enum/Date/decimal/BigInt.
- Cascade DELETE, unique constraint, transaction isolation.
- Version guard và optimistic locking.
- Outbox event không được ghi trong transaction độc lập.

**Nguyên tắc thay thế:** adapter mới phải giữ semantic contract, không phải cố sinh đúng cùng các câu SQL.

## 34. Adapter tests cho HTTP, CLI và SDK

Các adapter khác nhau nên có **test chuyên biệt cho mapping**.

### HTTP mapper test

~~~typescript
// tests/adapters/http-controller.test.ts
import { strict as assert } from "node:assert";
import { postApproveEnrollment } from
  "../../adapters/http/approve-controller";

let received: unknown = null;

const reply = await postApproveEnrollment(
  {
    enrollmentIdParam: "enr-42",
    authenticatedActorId: "manager-1"
  },
  {
    async execute(command) {
      received = command;
      return {
        kind: "approved",
        enrollmentId: "enr-42",
        version: 5
      };
    }
  }
);

assert.deepEqual(received, {
  actorId: "manager-1",
  enrollmentId: "enr-42"
});
assert.deepEqual(reply, {
  status: 200,
  body: {
    outcome: "approved",
    enrollmentId: "enr-42",
    version: 5
  }
});
~~~

Test bổ sung: thiếu actor → 401 không gọi use case, ID sai → 400, `not-authorized` → 403, `conflict` → 409, lỗi DB → xử lý bởi global error handler.

**Đừng** test Express router bằng một mock chỉ bảo rằng `res.status` đã được gọi mà bỏ qua việc middleware xác thực có được chạy **trước** route hay không. Router integration test cần chứng minh thứ tự middleware/handler, body parser và error handler đúng.

### Notification SDK adapter test

~~~typescript
// tests/adapters/notification-adapter.test.ts
import { strict as assert } from "node:assert";
import { ProviderNotificationAdapter } from
  "../../adapters/notification/provider-notification-adapter";

let providerCall: unknown = null;

const notifier = new ProviderNotificationAdapter(
  {
    async enqueue(input) {
      providerCall = input;
      return { id: "provider-job-1", status: "QUEUED" };
    }
  },
  {
    async emailAddressFor() {
      return "student@example.test";
    }
  }
);

const outcome = await notifier.submit({
  eventId: "evt-approval-enr-42",
  recipientStudentId: "student-7",
  courseId: "course-9",
  template: "ENROLLMENT_APPROVED"
});

assert.deepEqual(outcome, {
  kind: "accepted",
  providerReference: "provider-job-1"
});
assert.deepEqual(providerCall, {
  externalId: "evt-approval-enr-42",
  to: "student@example.test",
  templateId: "enrollment-approved-v1",
  variables: { courseId: "course-9" }
});
~~~

Test này xác nhận **mapping** giữa application notification contract và SDK adapter. Nó không chứng minh email thật đã được gửi hoặc provider hỗ trợ idempotency key. Điều đó cần contract/integration test với sandbox của provider hoặc test giả lập lỗi phù hợp; tránh gọi người dùng thật từ test.

## 35. Architecture tests chặn phụ thuộc sai hướng

Code review dễ bỏ sót một import mới như `import { PrismaClient } from "@prisma/client"` trong application. Có thể dùng import-boundary lint/architecture testing.

### Quy tắc cần giữ

~~~text
domain/**
    MUST NOT import application/**
    MUST NOT import adapters/**, infrastructure/**, bootstrap/**
    MUST NOT import web framework / ORM / database driver / vendor SDK

application/**
    MAY import domain/**
    MUST NOT import adapters/**, infrastructure/**, bootstrap/**
    MUST NOT import HTTP Request, ORM models or provider SDK types

adapters/**
    MAY import application/**, domain/**
    MUST implement port contracts

bootstrap/**
    MAY import all layers to assemble dependencies
~~~

Một cấu hình ESLint-style minh họa ý tưởng (syntax chi tiết phụ thuộc phiên bản/cấu hình lint của dự án):

~~~json
{
  "rules": {
    "no-restricted-imports": [
      "error",
      {
        "patterns": [
          {
            "group": [
              "**/adapters/**",
              "**/infrastructure/**",
              "**/bootstrap/**",
              "@prisma/client",
              "express"
            ],
            "message": "Không import hạ tầng vào domain/application"
          }
        ]
      }
    ]
  }
}
~~~

Cấu hình kiểu này chỉ được áp dụng cho **domain/application folders**, không được áp dụng y hệt cho adapter/bootstrap (vì adapter cần import SDK/driver). Mã config là **phác họa**, chưa đủ xây một ESLint setup hoàn chỉnh.

### Đừng chỉ kiểm tra tên thư mục

Một file đặt ở `domain` nhưng chứa `@Entity` hoặc direct SQL vẫn có thể sai dù không dùng import path điển hình. Architecture tests nên kết hợp với code review, dependency graph và integration tests.

**Đúng cấu trúc import không tự bảo đảm behavior.** Một repository SQL có thể giữ Dependency Rule nhưng vẫn làm mất outbox khi commit hai lần. Cần kiểm tra cả **structure và contract**.

## 36. Chiến lược thay framework/ORM/SDK mà không viết lại nghiệp vụ

Ví dụ nhóm muốn chuyển từ HTTP framework A sang B và từ một notification provider sang provider khác.

### Bước 1 — Chốt hợp đồng hiện tại

Ghi rõ:

- Command của `ApproveEnrollment` và application result.
- Quy tắc authorization và transition.
- Transaction/outbox semantics của `EnrollmentRepository`.
- HTTP contract: status, request schema, response shape.
- Notification semantics: `accepted` có nghĩa gì; idempotency và retry.

### Bước 2 — Tách ranh giới nếu code còn đan xen

Nếu `ApproveEnrollment` đang nhận `req`, hãy tách `ApproveEnrollmentCommand`. Nếu domain nhận ORM entity, tạo factory/mapper để khôi phục entity thuần. Nếu service gọi provider SDK trực tiếp, tạo `NotificationGateway` theo mục tiêu của application.

Không bắt đầu bằng việc viết một framework mới; **tách chính sách trước** để biết thứ gì cần giữ.

### Bước 3 — Viết test cho hành vi ổn định

- Domain transitions.
- Use case authorization/conflict.
- Repository transaction and outbox.
- HTTP contract.
- Notification mapping/idempotency.

### Bước 4 — Xây adapter mới song song

Không thay mọi thứ cùng lúc. Có thể:

- Dùng hai HTTP bindings cùng gọi một input port.
- Xây ORM adapter mới chạy contract suite bên cạnh SQL adapter cũ.
- Dùng provider notification mới trong sandbox, so sánh outcome.
- Đổi composition root theo environment/feature flag khi đã đủ điều kiện.

### Bước 5 — Chạy integration và fault tests

Kiểm database isolation, transaction rollback, event outbox, timeout, type mapping, error taxonomy và security. Đặc biệt **không** coi “unit tests xanh” là bằng chứng provider mới có semantics giống provider cũ.

### Bước 6 — Cắt chuyển và gỡ phụ thuộc cũ

Theo dõi latency, error rate, lock contention, queue backlog và behavior khác biệt. Sau khi adapter mới vận hành đúng, loại đường ghi cũ để tránh hai luồng bypass invariant.

### Không phải mọi thay đổi đều được che hoàn toàn

Nếu đổi DB làm mất một capability quan trọng như giao dịch nguyên tử/unique constraint, hoặc provider mới không hỗ trợ idempotency, **hợp đồng có thể cần đổi**, không thể giải quyết chỉ bằng interface. Khi đó phải đánh giá lại mục tiêu nghiệp vụ và consistency boundary.

## 37. Không phải mọi thư viện đều cần một port

Đây là chỗ dễ “quá tay” với Clean Architecture. Một số thư viện ổn định, thuần tính toán có thể được gọi trực tiếp mà không ảnh hưởng chính sách hoặc khả năng test.

| Dependency | Có nên tạo port? | Lý do |
| --- | --- | --- |
| Formatter thuần chuẩn hóa số tiền | Không nhất thiết | Không I/O, không external lifecycle |
| Thư viện tính toán hình học | Không nhất thiết | Pure function, dễ thay nếu ít coupling |
| Clock lấy thời điểm hiện tại | Thường nên với use case phụ thuộc thời gian | Test deterministic và business semantics |
| Random ID generator | Thường nên | Test và identity semantics |
| PostgreSQL driver | Không đưa vào application | Hạ tầng ngoài, nên qua repository/gateway |
| HTTP request framework type | Không đưa vào domain | Gắn transport protocol |
| SDK gửi email | Có nếu ứng dụng cần capability gửi | API/vendor/timeout/error bên ngoài |
| SDK telemetry | Có thể dùng decorator ở vòng ngoài | Tránh truyền vendor SDK qua domain |
| Parser JSON tiêu chuẩn ở HTTP adapter | Không cần port cho từng hàm parser | Thuộc chi tiết inbound |
| Regex validation cho value object | Không nhất thiết | Quy tắc định dạng miền có thể nằm trực tiếp trong factory |

### Nguyên tắc quyết định

Hãy hỏi:

1. **Ai sở hữu ý nghĩa của operation?** Nếu thuộc ứng dụng, hợp đồng nên gọi theo ngôn ngữ ứng dụng.
2. **Dependency có I/O, lifecycle hoặc lỗi bên ngoài không?** Nếu có, adapter thường có ích.
3. **Có rủi ro semantics khác khi thay implementation không?** Nếu có, cần contract và test.
4. **Có muốn test policy mà không gọi dependency không?** Nếu có, inject một port.
5. **Wrapper có thêm nghĩa gì ngoài đổi tên method?** Nếu không, cân nhắc bỏ abstraction.

Mục tiêu không phải “không import package ngoài ở bất kỳ đâu”, mà là **hạn chế công nghệ thay đổi dễ dàng chi phối những quy tắc cần ổn định**.

## 38. Anti-pattern: khi công cụ trở thành nguồn chính sách

| Anti-pattern | Hệ quả | Cách sửa |
| --- | --- | --- |
| Domain entity chứa `Express.Request` | Domain phụ thuộc HTTP | Command DTO ở inbound adapter |
| Application khởi tạo `PrismaClient` | Thay ORM phải sửa use case | Repository port + persistence adapter |
| Domain nhận entity ORM managed | Cascade/dirty checking chi phối hành vi | Mapper/aggregate thuần hoặc đánh đổi có ý thức |
| Use case gọi email SDK sau `flush` | Event trước commit, email không rollback | Transactional outbox |
| ORM model được trả trực tiếp ra API | Lộ schema/proxy/PII | Response DTO/presenter |
| `GenericRepository<T>` sao chép API ORM | Abstraction không có nghĩa | Port diễn đạt nghiệp vụ/version/outcome |
| Chỉ thay tên SDK response bằng type alias | Lộ provider semantics vào application | Translator + application result |
| Dùng vendor error codes trong domain | Business policy phụ thuộc lỗi ngoại vi | Error taxonomy phù hợp |
| Bật `CascadeType.ALL` ở mọi quan hệ | Có thể xóa shared entity | Chọn lifecycle theo aggregate ownership |
| Authentication middleware được coi là toàn bộ authorization | Kênh mới có thể bỏ qua quyền | Use case guard + trusted actor context |
| Broker ACK trước DB commit | Có thể mất công việc | ACK sau khi xử lý bền, idempotency |
| Controller và CLI mỗi nơi một SQL | Chính sách lệch | Cùng use case/port |
| `@Transactional` trong domain | Framework lifecycle chi phối core | Transaction decorator/gateway |
| Bảo rằng mọi adapter “tương đương” vì implement interface | Runtime contract có thể khác | Contract/integration/fault tests |
| ORM exception bị bắt và trả `not-found` | Che lỗi DB | Phân loại lỗi kỹ thuật |
| Retry ở SDK, adapter, controller vô giới hạn | Request amplification | Retry budget và một coordinator chính |
| Framework tạo singleton chứa request-local state | Rò state giữa người dùng | Scope đúng, stateless use case khi có thể |
| Secrets hardcode trong domain | Rò credential, khó rotate | Config/secret manager ở bootstrap |
| Khởi tạo SDK client trong mọi request | Pool/socket churn | Lifecycle management ở composition root |
| Tạo interface cho mọi hàm utility | Boilerplate cản hiểu nghiệp vụ | Chỉ abstract boundary có ý nghĩa |
| Migration bỏ qua DB transaction semantics | Mất atomicity dù API không đổi | Review capability, integration tests |
| Chỉ kiểm import graph mà bỏ test DB | Cấu trúc đúng nhưng dữ liệu sai | Structure + behavior tests |

Một dự án có thể cố ý chấp nhận một số coupling để tối ưu chi phí. Điều cần làm là **ghi nhận rủi ro và nơi có thể thay đổi**, không giả vờ mọi phụ thuộc framework đều vô hại hoặc mọi adapter đều có thể thay thế 100%.

## 39. Bài tập vận dụng có gợi ý

### Bài 1 — Spring annotation trong entity

Một nhóm đặt `@Transactional` và `@Autowired` trong entity `Enrollment` để gọi repository khi phê duyệt.

**Gợi ý:** Entity đang phụ thuộc lifecycle DI/transaction và I/O. Chuyển thao tác lưu ra repository/gateway, giữ `approveAt` là domain behavior.

### Bài 2 — Thay Express bằng Fastify

`ApproveEnrollment` nhận `Express.Request` và trả `Express.Response`. Nhóm đổi framework phải sửa use case.

**Gợi ý:** Tạo command/result ở application; Express/Fastify bindings chỉ parse request, xác minh actor và present result.

### Bài 3 — Đổi Prisma sang SQL driver

Repository port hiện trả `Prisma.Enrollment` và expose `findUnique`.

**Gợi ý:** Port chưa thuộc ngôn ngữ application. Trả aggregate/version, chuyển ORM record trong adapter, giữ contract về save/conflict/outbox.

### Bài 4 — Nhầm accepted với delivered

Email provider trả 202 hoặc `QUEUED`. Code thông báo “đã gửi đến người học”.

**Gợi ý:** Đó là provider acceptance, không nhất thiết delivery. Dùng `accepted` và xử lý delivery confirmation nếu nghiệp vụ thật sự cần.

### Bài 5 — Business logic trong HTTP middleware

Middleware chặn actor không phải manager nhưng CLI phê duyệt được tất cả Enrollment.

**Gợi ý:** Authentication ở từng kênh, authorization use case/port, tránh chỉ giữ policy trong HTTP.

### Bài 6 — Database transaction không kéo theo broker

Adapter commit Enrollment rồi gọi broker.publish; khi process crash, event bị mất.

**Gợi ý:** Transactional outbox ghi trong cùng DB transaction; relay publish idempotently sau commit.

### Bài 7 — Test chỉ mock SDK

Unit test fake `EmailSdkClient.enqueue` trả `QUEUED` và kết luận email đã được giao đúng một lần.

**Gợi ý:** Test chỉ chứng minh mapping; semantics delivery/idempotency cần integration/contract và consumer dedupe.

### Bài 8 — Nhầm port với wrapper

Một interface `IDatabase` định nghĩa `query(sql: string)` rồi use case truyền SQL vào.

**Gợi ý:** Interface chỉ đổi tên driver, chưa đảo phụ thuộc ý nghĩa. Dùng `EnrollmentRepository.saveApprovedIfVersionMatches` hoặc port theo mục tiêu.

### Bài 9 — Thay database mất transaction nguyên tử

Adapter mới dùng dịch vụ từ xa chỉ hỗ trợ hai API ghi độc lập, nhưng application cần `saveApprovedIfVersionMatches` commit state và outbox cùng lúc.

**Gợi ý:** Không thể tự tuyên bố tương đương. Cần coordinator/workflow, đổi consistency boundary hoặc chọn hạ tầng đáp ứng contract.

### Bài 10 — SDK timeout sau khi nhận lệnh

Worker gửi thông báo, provider có thể đã enqueue nhưng response mất.

**Gợi ý:** Dùng event ID/operation key và cơ chế dedupe/ledger theo khả năng provider. Không retry vô điều kiện dẫn đến spam.

### Bài 11 — Domain sử dụng utility library

Domain dùng một thư viện tính số học thuần ổn định. Có bắt buộc tạo port mới cho từng hàm không?

**Gợi ý:** Không. Xem library có I/O/lifecycle/volatile semantics hay làm rò dependency ra ngoài không. Abstraction cần có giá trị thực.

### Bài 12 — Architecture tests đã xanh nhưng double-approval

Import graph không có lỗi, nhưng hai request từ snapshot version 4 cùng commit khi ORM adapter bỏ predicate version.

**Gợi ý:** Dependency Rule được giữ về cấu trúc nhưng contract chưa được bảo vệ. Thêm concurrency/integration tests của adapter.

### Bài 13 — ORM lazy loading lọt vào presenter

Controller serialize một JPA entity sau khi transaction đóng, gây lazy load exception hoặc lộ quan hệ riêng tư.

**Gợi ý:** Mapper thành application response DTO/view model trong boundary có kiểm soát; không trả ORM graph ra UI.

### Bài 14 — DI singleton và request context

Một singleton use case lưu `currentActorId` trong field mutable và hai HTTP requests chạy đồng thời.

**Gợi ý:** Truyền actor qua command bất biến; use case stateless theo request, tránh rò/ghi đè danh tính giữa các request.

## 40. Checklist review trước khi tích hợp một framework/driver/ORM/SDK mới

- **Mục đích:** Nhu cầu thực sự của use case là gì, có hợp đồng ứng dụng nào?
- **Ownership:** Domain/application hay công nghệ ngoài định nghĩa kết quả thành công?
- **Imports:** Domain/application có import SDK/ORM/framework types không?
- **Framework callback:** Route, decorator, middleware có ở inbound/bootstrap adapter?
- **DTO:** Request/message đã được parse runtime và chuyển sang command thích hợp?
- **Identity:** Actor đến từ nguồn đã xác minh, không từ header/body tự khai?
- **Authorization:** Policy quan trọng có nằm trong use case/domain, dùng chung qua các kênh?
- **Repository:** Port có mô tả aggregate, version và kết quả thay vì API ORM?
- **Mapping:** DB row/ORM object có được validate trước khi trở thành domain aggregate?
- **Transaction:** Save + outbox có commit nguyên tử theo contract?
- **Concurrency:** SQL/ORM adapter có guard version và tests hai request đồng thời?
- **SDK semantics:** `accepted`, `sent`, `delivered` có được phân biệt?
- **Error mapping:** Connection timeout, provider throttle và business rejection không bị trộn?
- **Retry:** Có giới hạn, backoff và idempotency? Có retry nhân đôi giữa các tầng?
- **Delivery:** Broker ACK/offset commit phù hợp với xử lý đã bền?
- **Observability:** Log/metrics/tracing không xâm nhập domain hoặc tiết lộ PII/secrets?
- **Config:** Secrets, pool size, endpoints, feature flags được quản lý ở bootstrap?
- **Lifecycle:** Driver/SDK clients được tạo, dùng và đóng ở scope phù hợp?
- **Performance:** ORM query N+1, lazy loading, connection pool và hot path đã được đo?
- **Contract tests:** Adapter mới có giữ cùng result/side effects không?
- **Integration tests:** Database, auth middleware, provider sandbox và outbox đã được kiểm chứng?
- **Architecture tests:** Có quy tắc chặn imports ngược hoặc framework types lọt vào core?
- **Migration:** Đã chuẩn bị rollback/feature flag và theo dõi regression khi đổi công nghệ?
- **Trade-off:** Abstraction mới có mang ý nghĩa hay chỉ là wrapper vì hình thức?

**Một adapter được coi là tốt khi nó bảo vệ đúng hợp đồng mà application dựa vào, không phải khi nó giấu được mọi dấu vết của vendor khỏi toàn bộ repository.**

## 41. Tổng kết

Framework, driver, ORM và SDK là các **cơ chế hỗ trợ** giúp ứng dụng nhận request, truy cập database, gửi message, gọi dịch vụ ngoài và vận hành. Chúng không kém quan trọng; nhưng **vai trò của chúng không phải quyết định luật nghiệp vụ**.

Trong Clean Architecture:

1. **Domain** giữ invariant và hành vi của entity/value object.
2. **Application** giữ mục tiêu use case, authorization và hợp đồng các port.
3. **Inbound adapters** dịch HTTP/CLI/message thành command và kết quả theo giao thức.
4. **Outbound adapters** dịch repository/gateway contracts thành SQL/ORM/SDK operations.
5. **Composition root** chọn implementation và điều phối lifecycle/config.
6. **Contract, integration và architecture tests** bảo vệ cả semantics lẫn chiều phụ thuộc.

Đổi Express, Spring, Prisma, PostgreSQL driver, cloud SDK hay provider email **không tự động phải thay đổi `Enrollment.approveAt()` và `ApproveEnrollment.execute()`**, nếu hợp đồng của ứng dụng vẫn được tôn trọng. Khi công nghệ mới **không thể** thực hiện cùng transaction, idempotency hoặc delivery semantics, phải ghi nhận sự khác biệt và thiết kế lại boundary hoặc hợp đồng, không che giấu bằng một interface giả.

**Nguyên tắc ghi nhớ:** *Ứng dụng dùng framework để giải quyết bài toán nghiệp vụ; không định nghĩa bài toán nghiệp vụ theo những gì framework tình cờ làm được.*
