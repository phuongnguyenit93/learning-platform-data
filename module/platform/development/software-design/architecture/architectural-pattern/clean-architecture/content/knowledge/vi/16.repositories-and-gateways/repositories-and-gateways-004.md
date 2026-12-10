# Chọn ranh giới repository theo aggregate và yêu cầu nhất quán

## 1. Vấn đề: nhiều bảng không đồng nghĩa nhiều repository

Một nền tảng học tập mở các đợt lớp học (`CourseOffering`) với số chỗ giới hạn. Người học gửi đăng ký (`Enrollment`), quản trị viên phê duyệt, hệ thống có thể thông báo sau khi đăng ký thành công.

Giả sử một đợt có sức chứa 30. Hai người cùng tranh chỗ cuối cùng. Nếu ứng dụng gọi `save(enrollment)` ở một repository và `decrementSeats(offering)` ở repository khác, hệ thống có thể tạo đăng ký nhưng không còn chỗ, hoặc giữ chỗ mà không có đăng ký khi một bước lỗi. Đặt cả hai method trong `GenericRepository` cũng không tự giải quyết được tính nguyên tử.

Trong **Clean Architecture**, cần chọn ranh giới repository theo **aggregate và những điều phải nhất quán sau khi commit**, thay vì mặc định mỗi bảng có một repository. Khi một hành động phải bảo vệ invariant xuyên nhiều aggregate, ta cần một **ranh giới giao dịch** hoặc **gateway theo mục tiêu** diễn đạt rõ bảo đảm nghiệp vụ.

Bài thuộc chương **Repository và Gateway**. Trong module Clean Architecture, người học tách chính sách nghiệp vụ khỏi UI, database và framework theo **Dependency Rule**, thiết kế entity, use case, port, adapter, composition root và kiểm thử phụ thuộc.

Sau bài, người học có thể:

1. Phân biệt entity, aggregate, aggregate root, repository, gateway và transaction.
2. Tìm aggregate boundary từ invariant và vòng đời, không từ schema.
3. Thiết kế port repository hẹp cho một aggregate root.
4. Nhận ra ranh giới nhất quán xuyên aggregate và chọn transaction/Unit of Work/gateway phù hợp.
5. Đảm bảo unique constraint, version check, concurrency và rollback thông qua adapter.
6. Biết khi nào cần outbox, saga hoặc workflow eventual consistency.
7. Tách write repository khỏi read projection mà không phá domain policy.
8. Dùng contract/integration tests để chứng minh bảo đảm thay vì chỉ kiểm tra `implements`.

**Lưu ý:** quy tắc đăng ký, sức chứa và trạng thái ở đây là giả định minh họa. Thiết kế thật phải xác nhận chính sách với người sở hữu nghiệp vụ.

## 2. Thuật ngữ và trách nhiệm

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Entity** | Danh tính và vòng đời của đối tượng là gì? | `Enrollment` có `PENDING`, `ACTIVE` |
| **Value Object** | Giá trị nào hợp lệ và bằng nhau theo nội dung? | `StudentId`, `OfferingId`, `Capacity` |
| **Aggregate** | Các invariant nào phải được bảo vệ như một đơn vị nhất quán? | `CourseOffering` và counter giữ chỗ |
| **Aggregate root** | Thành phần nào cho phép thay đổi aggregate? | `CourseOffering.reserveOne()` |
| **Repository** | Làm sao tải/lưu aggregate root qua hợp đồng độc lập database? | `EnrollmentRepository` |
| **Gateway** | Use case cần khả năng bên ngoài nào? | `SeatPlacementGateway`, `PaymentGateway` |
| **Unit of Work** | Những thay đổi nào cần một commit/rollback chung? | Phối hợp tạo Enrollment và giữ chỗ |
| **Adapter** | Cơ chế lưu trữ/remote cụ thể là gì? | PostgreSQL, in-memory, API |
| **Composition root** | Ai lắp implementation vào port? | `buildApplication()` |

Repository thường là **một loại outbound gateway chuyên về vòng đời aggregate**. Không phải mọi gateway đều là repository: một `EmailGateway.send(...)` hoặc `PaymentGateway.authorize(...)` không nhất thiết tải một aggregate root trong domain của hệ thống.

Một aggregate có thể chỉ có **một entity**, hoặc có root và nhiều entity/value object con. Aggregate không đồng nghĩa một bảng: một root có thể được lưu ở nhiều bảng; một bảng cũng có thể chứa dữ liệu cho nhiều aggregate.

## 3. Dependency Rule: đặt interface ở phía tiêu thụ

~~~mermaid
flowchart LR
    CTRL["Controller / CLI Adapter"] --> UC["ApproveEnrollment Use Case"]
    UC --> ENTITY["Enrollment Aggregate"]
    UC --> PORT["EnrollmentRepository Port"]
    PG["PostgresEnrollmentRepository"] -.->|"implements"| PORT
    PG --> DB[("PostgreSQL")]
    UC --> OUT["Application Result"]
    OUT --> PRES["Presenter"]
~~~

Hướng phụ thuộc mã nguồn phải **đi vào trong**:

- Application import `EnrollmentRepository` interface và entity miền.
- Persistence adapter import interface đó để hiện thực.
- Domain không import Prisma, SQL driver, API hoặc HTTP controller.
- Composition root import class use case và các adapter để lắp dependency.

Dữ liệu từ database trả về cho use case không khiến use case phải phụ thuộc class database. Adapter chuyển **row/ORM model** sang entity/value object qua factory của domain rồi trả về qua port.

**Không đặt interface repository trong package hạ tầng nếu điều đó buộc application import package hạ tầng.** Cùng tên `IRepository` nhưng sai chiều import vẫn vi phạm Dependency Rule.

## 4. Tìm ranh giới bằng invariant

Trước khi viết repository, hãy lập danh sách những câu khẳng định phải đúng ở thời điểm một thao tác được công bố thành công.

| Chính sách / invariant | Dữ kiện cần | Phạm vi nhất quán |
| --- | --- | --- |
| Chỉ Enrollment `PENDING` được phê duyệt sang `ACTIVE` | Một Enrollment | Một Enrollment aggregate |
| Một student chỉ có một Enrollment cho một offering theo chính sách | Nhiều Enrollment cùng business key | Unique constraint/coordination giữa các bản |
| Counter giữ chỗ không vượt capacity | Offering và counter | CourseOffering aggregate |
| Tạo Enrollment phải đi cùng giữ một chỗ | Enrollment + Offering | Xuyên hai aggregate |
| Không nhận đăng ký sau hạn | Offering và thời gian | Domain policy; cần chốt thời điểm hiệu lực |
| Email sau khi ghi thành công | Enrollment đã commit, event | Có thể eventually consistent |
| Dashboard hiển thị số người đã đăng ký | Read projection | Có thể eventual consistency nếu nghiệp vụ cho phép |

Đặt câu hỏi:

> Nếu process crash ngay sau khi báo “đã đăng ký”, điều gì tuyệt đối không được sai và điều gì có thể hoàn thành sau?

Nếu sai lệch không được phép tồn tại **sau commit**, đó là **strong consistency requirement**. Nếu thông tin có thể cập nhật trễ mà không phá chính sách, có thể dùng event/queue để đồng bộ.

**Không phải mọi quy tắc liên quan nhiều đối tượng đều phải nằm trong một aggregate khổng lồ.** Ta có thể giữ hai aggregate độc lập và thực thi một lệnh nguyên tử xuyên chúng nếu cùng consistency boundary hạ tầng.

## 5. Chọn aggregate root theo vòng đời và hành vi

Trong ví dụ:

- `Enrollment` có ID riêng, trạng thái riêng và hành vi phê duyệt/hủy.
- `CourseOffering` có ID, capacity, lịch đăng ký, publication state và counter giữ chỗ.

Hai đối tượng có lý do thay đổi khác nhau. Một Enrollment cần được phê duyệt mà không phải tải toàn bộ các đăng ký còn lại; Offering có thể được tăng sức chứa mà không sửa từng Enrollment.

**Hai aggregate roots độc lập** có thể là một điểm xuất phát hợp lý. Nhưng khi tạo Enrollment mới, invariant **một Enrollment được nhận phải có một chỗ đã giữ** đòi hỏi một cơ chế transaction/gateway chung.

### Cẩn thận với aggregate quá lớn

Nếu một `CourseOffering` chứa hàng chục nghìn `Enrollment` con và mỗi lần phê duyệt phải tải/lưu cả collection, có thể gây:

- Xung đột phiên bản giữa những thay đổi độc lập.
- N+1, payload lớn, lock contention và throughput thấp.
- Đường ghi quá rộng, khó xác định ai sở hữu state transition.
- Người đọc phải hiểu một aggregate bao trùm mọi thứ.

Ngược lại, tách thành quá nhiều aggregate nhỏ mà không có coordinator có thể phá tính nguyên tử. **Quy mô aggregate phải phục vụ invariant và khả năng thay đổi**, không chạy theo số entity hay số bảng.

## 6. Aggregate boundary khác transaction boundary

Một heuristic DDD thường dùng là **thay đổi một aggregate trong một transaction** để giảm contention. Đây là điểm khởi đầu hữu ích, **không phải lệnh cấm mọi transaction có nhiều aggregate**.

| Hành động | Đơn vị miền | Ranh giới hoàn tất phù hợp |
| --- | --- | --- |
| Phê duyệt một Enrollment | Enrollment | Repository và version-check trên một aggregate |
| Giữ chỗ và tạo Enrollment, cùng database | Offering + Enrollment | Transactional gateway hoặc Unit of Work |
| Giữ chỗ ở service A, tạo Enrollment ở service B | Hai service, dữ liệu khác boundary | Workflow/saga/compensation hoặc thiết kế lại |
| Gửi email khi đăng ký thành công | Notification | Outbox và xử lý eventual |
| Lấy danh sách đăng ký để hiển thị | Read model | Query projection, không buộc tải aggregate |

**Transaction là cơ chế thực thi; aggregate là quyết định mô hình miền.** Có thể một transaction ghi nhiều bảng của cùng aggregate. Cũng có thể cần một transaction duy nhất cho hậu điều kiện xuyên hai aggregate nếu database và độ tranh chấp cho phép.

Nếu hai service chỉ cung cấp REST riêng, một transaction SQL của service A không bảo đảm atomicity ở service B. Khi đó cần **đổi mô hình trạng thái hoặc boundary nhất quán**, không tự gọi lần lượt hai API rồi nhận là “đã commit cùng nhau”.

## 7. Anti-pattern: repository cho từng bảng rồi tự ghép

Một thiết kế dễ rơi vào bẫy:

~~~text
CourseTableRepository
OfferingTableRepository
EnrollmentTableRepository
SeatCounterTableRepository
StatusHistoryTableRepository
~~~

Và code:

~~~typescript
// Anti-pattern: hai lần ghi có thể commit độc lập.
await enrollmentRows.insert(data);
await seatCounterRows.increment(offeringId);
return { kind: "created" };
~~~

Nếu bước cuối lỗi, Enrollment có thể tồn tại mà không giữ chỗ. Đổi thứ tự cũng không an toàn: counter tăng rồi insert lỗi thì có chỗ bị giữ mồ côi.

Cách sửa không phải chỉ di chuyển hai method vào một class `MegaRepository`. Phải **xác định hậu điều kiện và ranh giới commit**; repository cho aggregate riêng hoặc gateway chuyên biệt phải có contract phù hợp.

## 8. Domain entity: bảo vệ chuyển trạng thái trước khi lưu

Mô hình `Enrollment` tối giản chỉ có `PENDING` và `ACTIVE`. Để dễ kiểm tra việc ghi đồng thời, entity được thiết kế bất biến: phê duyệt trả một instance mới.

~~~typescript
// domain/enrollment.ts
export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  offeringId: string;
  status: "PENDING" | "ACTIVE";
  createdAtMs: number;
  approvedAtMs: number | null;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}

function record(value: unknown):
  value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null && !Array.isArray(value);
}

function validTime(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 8_640_000_000_000_000;
}

function validId(value: unknown, prefix: string): value is string {
  if (typeof value !== "string" || !value.startsWith(prefix)) {
    return false;
  }
  const suffix = value.slice(prefix.length);
  return suffix.length <= 48 &&
    /^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(suffix);
}

export class Enrollment {
  private constructor(
    private readonly snapshot: EnrollmentSnapshot
  ) {
    Object.freeze(this.snapshot);
    Object.freeze(this);
  }

  static create(input: {
    id: string;
    studentId: string;
    offeringId: string;
    createdAtMs: number;
  }): Enrollment {
    return Enrollment.restore({
      ...input,
      status: "PENDING",
      approvedAtMs: null
    });
  }

  static restore(raw: unknown): Enrollment {
    if (!record(raw)) {
      throw new EnrollmentRuleError("INVALID_SNAPSHOT");
    }

    if (
      !validId(raw.id, "enr-") ||
      !validId(raw.studentId, "student-") ||
      !validId(raw.offeringId, "offering-")
    ) {
      throw new EnrollmentRuleError("INVALID_IDENTIFIER");
    }

    if (!validTime(raw.createdAtMs)) {
      throw new EnrollmentRuleError("INVALID_CREATED_AT");
    }

    if (raw.status === "PENDING") {
      if (raw.approvedAtMs !== null) {
        throw new EnrollmentRuleError("INVALID_PENDING_STATE");
      }

      return new Enrollment({
        id: raw.id,
        studentId: raw.studentId,
        offeringId: raw.offeringId,
        status: "PENDING",
        createdAtMs: raw.createdAtMs,
        approvedAtMs: null
      });
    }

    if (raw.status === "ACTIVE") {
      if (
        !validTime(raw.approvedAtMs) ||
        raw.approvedAtMs < raw.createdAtMs
      ) {
        throw new EnrollmentRuleError("INVALID_ACTIVE_STATE");
      }

      return new Enrollment({
        id: raw.id,
        studentId: raw.studentId,
        offeringId: raw.offeringId,
        status: "ACTIVE",
        createdAtMs: raw.createdAtMs,
        approvedAtMs: raw.approvedAtMs
      });
    }

    throw new EnrollmentRuleError("UNKNOWN_STATUS");
  }

  get id(): string { return this.snapshot.id; }
  get studentId(): string { return this.snapshot.studentId; }
  get offeringId(): string { return this.snapshot.offeringId; }
  get status(): "PENDING" | "ACTIVE" {
    return this.snapshot.status;
  }

  approveAt(nowMs: number): Enrollment {
    if (this.snapshot.status !== "PENDING") {
      throw new EnrollmentRuleError("APPROVAL_NOT_ALLOWED");
    }

    return Enrollment.restore({
      ...this.snapshot,
      status: "ACTIVE",
      approvedAtMs: nowMs
    });
  }

  toSnapshot(): EnrollmentSnapshot {
    return { ...this.snapshot };
  }
}
~~~

Vì sao factory/restore quan trọng?

- `ACTIVE` không được thiếu `approvedAtMs` hoặc có thời điểm trước lúc tạo.
- Không có setter công khai cho trạng thái.
- `approveAt()` kiểm tra invariant và trả entity mới, không âm thầm sửa object trong repository.
- `restore(raw: unknown)` kiểm tra dữ liệu từ database ở runtime; `as Enrollment` chỉ là ép kiểu.
- `toSnapshot()` là dữ liệu thuần, không phải record ORM.

Trong ví dụ, `version` không nằm trong entity vì được dùng như **metadata kỹ thuật để kiểm soát ghi**. Nếu version là một phần của domain policy thì có thể cần mô hình khác, nhưng không nhét vào domain chỉ vì ORM có cột version.

## 9. Hợp đồng repository quanh aggregate root

~~~typescript
// application/ports/enrollment-repository.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type SaveEnrollmentOutcome =
  | { kind: "saved"; loaded: LoadedEnrollment }
  | { kind: "conflict" };

export interface EnrollmentRepository {
  load(id: string): Promise<LoadedEnrollment | null>;

  saveIfVersionMatches(input: {
    updated: Enrollment;
    expectedVersion: number;
  }): Promise<SaveEnrollmentOutcome>;
}
~~~

**Hợp đồng:** `load` trả một aggregate đã qua kiểm tra invariant và metadata version; `null` chỉ có nghĩa không tồn tại ID. `saveIfVersionMatches` phải kiểm tra version **nguyên tử**; nếu không khớp thì không sửa trạng thái. Nếu ghi thành công, trả aggregate đã commit với version mới.

Ở đây `conflict` cũng bao gồm row biến mất sau khi đã tải, theo quy ước của port. Nếu ứng dụng cần phân biệt `not-found-after-load` với `stale-version`, có thể mở rộng outcome **tường minh** nhưng adapter phải hỗ trợ ngữ nghĩa đúng khi có race.

**Không nên** trả `boolean` cho cả tình huống không tồn tại, conflict, DB timeout và lỗi data corruption. Những tình huống ấy có ý nghĩa và cách khôi phục khác nhau.

Cũng không nhất thiết repository cần `deleteAll`, `findAll`, `executeRawSql` hoặc `transaction` chỉ vì library ORM có những method ấy. **Port là nhu cầu phía trong**, không phải bản sao API của library.

## 10. Use case phê duyệt: điều phối mà không gọi SQL

~~~typescript
// application/use-cases/approve-enrollment.ts
import { EnrollmentRuleError } from "../../domain/enrollment";
import type {
  EnrollmentRepository
} from "../ports/enrollment-repository";

export interface ApproverAccess {
  canApprove(actorId: string, offeringId: string): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}

export type ApproveEnrollmentResult =
  | { kind: "approved"; enrollmentId: string; version: number }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    actorId: string;
    enrollmentId: string;
  }): Promise<ApproveEnrollmentResult> {
    if (!input.actorId.trim() || !input.enrollmentId.trim()) {
      throw new Error("INVALID_COMMAND");
    }

    const loaded = await this.enrollments.load(input.enrollmentId);
    if (!loaded) return { kind: "not-found" };

    const allowed = await this.access.canApprove(
      input.actorId,
      loaded.entity.offeringId
    );
    if (!allowed) return { kind: "not-authorized" };

    let approved;
    try {
      approved = loaded.entity.approveAt(this.clock.nowMs());
    } catch (error) {
      if (
        error instanceof EnrollmentRuleError &&
        error.code === "APPROVAL_NOT_ALLOWED"
      ) {
        return { kind: "invalid-transition" };
      }
      throw error;
    }

    const saved = await this.enrollments.saveIfVersionMatches({
      updated: approved,
      expectedVersion: loaded.version
    });

    if (saved.kind === "conflict") {
      return { kind: "conflict" };
    }

    return {
      kind: "approved",
      enrollmentId: saved.loaded.entity.id,
      version: saved.loaded.version
    };
  }
}
~~~

Application kiểm tra quyền thông qua `ApproverAccess`, gọi domain transition rồi lưu với optimistic concurrency. REST controller có thể map `conflict` thành HTTP 409; CLI có thể in thông báo; repository không biết HTTP.

Nếu một kênh không được phép tiết lộ ID có tồn tại, use case/presenter cần có quy ước phù hợp về việc trả `not-found` hay `not-authorized`. Repository tự nó không quyết định chính sách tiết lộ dữ liệu.

## 11. Cài đặt PostgreSQL repository phải giữ đúng semantics

### 11.1. Schema chỉ là một phần cơ chế phòng thủ

~~~sql
CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  student_id TEXT NOT NULL,
  offering_id TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('PENDING', 'ACTIVE')),
  created_at_ms BIGINT NOT NULL CHECK (created_at_ms >= 0),
  approved_at_ms BIGINT NULL,
  version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1),

  CONSTRAINT uq_student_offering UNIQUE (student_id, offering_id),
  CONSTRAINT ck_status_time CHECK (
    (status = 'PENDING' AND approved_at_ms IS NULL)
    OR
    (status = 'ACTIVE'
     AND approved_at_ms IS NOT NULL
     AND approved_at_ms >= created_at_ms)
  )
);
~~~

Unique constraint này chỉ đúng **nếu sản phẩm không cho đăng ký lại cùng offering sau hủy**. Nếu có các lượt học/đợt học lặp, business key có thể cần `attemptId` hoặc `offeringId` với semantics khác. Không chọn constraint chỉ vì bảng hiện có hai foreign key.

### 11.2. Mapper row → aggregate

~~~typescript
// adapters/postgres/enrollment-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type {
  LoadedEnrollment
} from "../../application/ports/enrollment-repository";

export type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  student_id: unknown;
  offering_id: unknown;
  status: unknown;
  created_at_ms: unknown;
  approved_at_ms: unknown;
  version: unknown;
}>;

function safeDbInteger(raw: unknown): number {
  const converted =
    typeof raw === "string" && /^[0-9]+$/.test(raw)
      ? Number(raw)
      : raw;

  if (
    typeof converted !== "number" ||
    !Number.isSafeInteger(converted) ||
    converted < 0
  ) {
    throw new Error("INVALID_DB_INTEGER");
  }

  return converted;
}

export function rowToLoaded(row: EnrollmentRow): LoadedEnrollment {
  return {
    entity: Enrollment.restore({
      id: row.enrollment_id,
      studentId: row.student_id,
      offeringId: row.offering_id,
      status: row.status,
      createdAtMs: safeDbInteger(row.created_at_ms),
      approvedAtMs: row.approved_at_ms === null
        ? null
        : safeDbInteger(row.approved_at_ms)
    }),
    version: safeDbInteger(row.version)
  };
}
~~~

PostgreSQL drivers có thể trả `BIGINT` dưới dạng string để tránh mất độ chính xác của JavaScript number. Adapter chuẩn hóa nhưng **không được tự thay giá trị dữ liệu hỏng bằng default hợp lệ**. Domain constructor/restore chịu trách nhiệm chặn trạng thái vô nghĩa.

### 11.3. Conditional update bảo vệ version và status

~~~sql
UPDATE enrollments
SET
  status = 'ACTIVE',
  approved_at_ms = $3::bigint,
  version = version + 1
WHERE enrollment_id = $1
  AND version = $2::bigint
  AND status = 'PENDING'
  AND approved_at_ms IS NULL
  AND $3::bigint >= created_at_ms
RETURNING
  enrollment_id, student_id, offering_id, status,
  created_at_ms, approved_at_ms, version;
~~~

Adapter truyền ID, version đã đọc và thời điểm từ entity đã qua `approveAt`. `UPDATE ... WHERE version = expected` giúp kiểm tra và ghi **nguyên tử trên hàng**. Nếu không có row trả về, adapter trả `conflict` theo hợp đồng; không tự sửa version để vượt concurrency guard.

Đoạn SQL chỉ minh họa **nhánh phê duyệt `PENDING → ACTIVE`**. Nếu repository có thể lưu nhiều loại transition khác, adapter cần implementation phù hợp hoặc một port chuyên biệt khác; không giả vờ câu SQL phê duyệt là một `save` tổng quát cho mọi trạng thái.

### 11.4. Không gộp lỗi hạ tầng thành business result

Driver timeout sau commit khiến adapter có thể **chưa biết chắc giao dịch đã thành công chưa**. Không trả tùy tiện `saved`, `conflict` hoặc `not-found`. Cần phân loại lỗi kỹ thuật và cơ chế xác minh/idempotency theo hợp đồng, không để mã lỗi SQL lọt vào domain.

### 11.5. Optimistic concurrency minh họa

~~~text
T1: A tải Enrollment PENDING version=4.
T2: B tải Enrollment PENDING version=4.
T3: A áp dụng approveAt(), UPDATE version=4 -> saved version=5.
T4: B áp dụng approveAt(), UPDATE version=4 -> 0 row, conflict.
~~~

Khi retry, phải **tải lại aggregate và kiểm lại domain rule**, không chỉ thay `expectedVersion = 5`. Trạng thái mới có thể đã `ACTIVE`, khi đó phê duyệt lại không còn hợp lệ.

Với contention cao hoặc các cập nhật nhiều hàng phụ thuộc nhau, `SELECT ... FOR UPDATE` có thể phù hợp hơn optimistic locking. Nhưng khóa kéo dài tăng nguy cơ chờ/deadlock; không nên giữ khóa trong lúc gọi API từ xa. Đây là **quyết định của adapter dựa trên yêu cầu nhất quán**, không làm đổi ý nghĩa của use case.

## 12. Cross-aggregate invariant: đặt chỗ và tạo Enrollment

Yêu cầu mới:

> Một lượt đăng ký được xác nhận thành công chỉ khi đã giữ được một chỗ; số ghế giữ không vượt capacity; không giữ chỗ mồ côi khi tạo Enrollment thất bại.

Nếu `CourseOffering` và `Enrollment` là hai aggregate, thao tác này đi qua **hai ranh giới vòng đời** nhưng phải có **một hậu điều kiện tổng thể**.

~~~typescript
// SAI nếu mỗi method tự commit trong transaction độc lập.
await offeringRepository.reserveOne(offeringId);
await enrollmentRepository.insert(enrollment);
return { kind: "created" };
~~~

Nếu `reserveOne` đã commit rồi `insert` thất bại, số ghế đã giữ tăng mà không có đăng ký. Đổi thứ tự insert trước cũng lỗi: có thể tạo đăng ký rồi `reserveOne` phát hiện hết chỗ.

Điểm sai **không phải** vì có hai repository. Sai vì một use case đã công bố `created` mà không có một cơ chế bảo vệ hậu điều kiện xuyên hai aggregate.

### Sơ đồ lựa chọn ranh giới nhất quán

~~~mermaid
flowchart TD
    REQ["Lệnh tạo Enrollment + giữ chỗ"] --> ATOMIC{"Hai thay đổi bắt buộc<br/>commit cùng nhau?"}
    ATOMIC -->|"Không"| ASYNC["Tách trạng thái / workflow<br/>eventual consistency"]
    ATOMIC -->|"Có"| SAME{"Cùng database<br/>có transaction phù hợp?"}
    SAME -->|"Có"| TX["Transactional gateway / Unit of Work"]
    SAME -->|"Không"| SAGA["Thiết kế lại consistency boundary<br/>hoặc saga, reservation, compensation"]
    TX --> RULES["Unique constraint + seat guard<br/>+ commit nguyên tử"]
~~~

Không tự coi saga là transaction phân tán nguyên tử. Saga có thể cho tồn tại những trạng thái trung gian và cần định nghĩa cách bù trừ, retry và quan sát tiến độ.

## 13. CourseOffering aggregate bảo vệ sức chứa

Một aggregate `CourseOffering` có thể sở hữu dữ kiện `capacity`, `reserved`, trạng thái công bố và deadline. Để tránh tạo trạng thái vô nghĩa, mọi dữ kiện đi qua factory.

~~~typescript
// domain/course-offering.ts
export type OfferingSnapshot = Readonly<{
  id: string;
  status: "DRAFT" | "PUBLISHED" | "ARCHIVED";
  capacity: number;
  reserved: number;
  registrationClosesAtMs: number;
}>;

export type ReservationDecision =
  | { kind: "allowed" }
  | {
      kind: "denied";
      reason:
        | "NOT_PUBLISHED"
        | "DEADLINE_PASSED"
        | "FULL";
    };

export class OfferingRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "OfferingRuleError";
  }
}

export class CourseOffering {
  private constructor(
    private readonly snapshot: OfferingSnapshot
  ) {
    Object.freeze(this.snapshot);
    Object.freeze(this);
  }

  static restore(raw: OfferingSnapshot): CourseOffering {
    if (!/^offering-[a-z0-9-]{1,40}$/.test(raw.id)) {
      throw new OfferingRuleError("INVALID_OFFERING_ID");
    }
    if (!["DRAFT", "PUBLISHED", "ARCHIVED"]
          .includes(raw.status)) {
      throw new OfferingRuleError("INVALID_OFFERING_STATUS");
    }
    if (
      !Number.isSafeInteger(raw.capacity) ||
      raw.capacity < 0 ||
      !Number.isSafeInteger(raw.reserved) ||
      raw.reserved < 0 ||
      raw.reserved > raw.capacity
    ) {
      throw new OfferingRuleError("INVALID_CAPACITY");
    }
    if (
      !Number.isSafeInteger(raw.registrationClosesAtMs) ||
      raw.registrationClosesAtMs < 0
    ) {
      throw new OfferingRuleError("INVALID_DEADLINE");
    }
    return new CourseOffering({ ...raw });
  }

  get id(): string { return this.snapshot.id; }

  assessReservationAt(nowMs: number): ReservationDecision {
    if (!Number.isSafeInteger(nowMs) || nowMs < 0) {
      throw new OfferingRuleError("INVALID_TIME");
    }
    if (this.snapshot.status !== "PUBLISHED") {
      return { kind: "denied", reason: "NOT_PUBLISHED" };
    }
    if (nowMs > this.snapshot.registrationClosesAtMs) {
      return { kind: "denied", reason: "DEADLINE_PASSED" };
    }
    if (this.snapshot.reserved >= this.snapshot.capacity) {
      return { kind: "denied", reason: "FULL" };
    }
    return { kind: "allowed" };
  }

  reserveAt(nowMs: number): CourseOffering {
    const decision = this.assessReservationAt(nowMs);
    if (decision.kind !== "allowed") {
      throw new OfferingRuleError(decision.reason);
    }
    return CourseOffering.restore({
      ...this.snapshot,
      reserved: this.snapshot.reserved + 1
    });
  }

  toSnapshot(): OfferingSnapshot {
    return { ...this.snapshot };
  }
}
~~~

Đây là ví dụ **root bảo vệ invariant nội tại** `0 <= reserved <= capacity`. Mọi phép tăng `reserved` đi qua hành vi `reserveAt`, không được tùy ý gán `reserved = 31` từ HTTP hoặc mapper.

**Giới hạn quan trọng:** `CourseOffering.restore(raw: OfferingSnapshot)` dùng TypeScript type tĩnh và kiểm tra runtime cho các thuộc tính chính, nhưng adapter phải parse `unknown` trước khi truyền vào. Một object giả thiếu trường có thể vẫn len qua nếu bị ép kiểu `as OfferingSnapshot`. Với production, nên nhận `unknown` và xác minh shape tương tự `Enrollment.restore`, hoặc dùng schema decoder tại adapter với factory domain kiểm invariant.

### Counter có cần là domain state?

Counter có thể được quản lý như một trường của Offering root. Trong hệ thống sức chứa lớn, nó có thể được bảo vệ bằng **conditional SQL update** mà không tải toàn bộ lịch sử Enrollment. Sự tối ưu đó chấp nhận được nếu bảo toàn cùng invariant và bảo đảm nhất quán.

Nếu sức chứa phụ thuộc nhiều loại ghế, ưu tiên, quota tổ chức hoặc waitlist, mô hình aggregate và policy cần được xây dựng lại, không tự thêm vài câu `if` vào persistence adapter.

## 14. Port đặc biệt cho lệnh xuyên aggregate

Một use case yêu cầu hành động **giữ chỗ và tạo Enrollment như một kết quả duy nhất** có thể dùng một gateway theo mục tiêu.

~~~typescript
// application/ports/enrollment-placement.ts
export type PlaceEnrollmentInput = Readonly<{
  enrollmentId: string;      // ID mới nếu tạo; bỏ qua nếu đã tồn tại.
  studentId: string;
  offeringId: string;
  expectedOfferingVersion: number;
  evaluatedAtMs: number;
}>;

export type PlaceEnrollmentOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "offering-not-found" }
  | { kind: "offering-unavailable"; reason: string }
  | { kind: "offering-full" }
  | { kind: "offering-changed" };

export interface EnrollmentPlacementGateway {
  findExisting(
    studentId: string,
    offeringId: string
  ): Promise<{ enrollmentId: string } | null>;

  /**
   * created: insert Enrollment + tăng reserved cùng một commit.
   * already-enrolled: không giữ thêm ghế, trả bản gốc.
   * các kết quả từ chối: không thay đổi storage.
   * lỗi hạ tầng: không chuyển thành kết quả nghiệp vụ giả.
   */
  placeOnce(input: PlaceEnrollmentInput):
    Promise<PlaceEnrollmentOutcome>;
}
~~~

Port này **không buộc application import SQL transaction hoặc ORM**. Adapter có thể làm việc với hai repository implementation trong một transaction hoặc chạy SQL chuyên biệt, nhưng trách nhiệm của nó là bảo đảm `placeOnce`.

**Tại sao không đặt tên `EnrollmentRepository.save()`?** Vì hành động này có hậu điều kiện trên cả Offering lẫn Enrollment. Một tên cụ thể như `placeOnce` khiến người đọc thấy rõ contract nguyên tử và lý do tồn tại của gateway.

### Ranh giới lựa chọn

- **Repository** thích hợp khi use case cần tải/lưu một aggregate root với invariant của aggregate đó.
- **Purpose-built gateway** phù hợp khi use case cần một bảo đảm ngoại vi chuyên biệt, đặc biệt khi một thao tác phải phối hợp nhiều tài nguyên.
- **Unit of Work** phù hợp khi application cần tự điều phối nhiều repository trong một transaction và phạm vi transaction là một khả năng được hạ tầng hỗ trợ thật.

Chúng không phải ba “cấp độ kiến trúc” bắt buộc; hãy chọn abstraction nhỏ nhất diễn đạt đúng cam kết nghiệp vụ.

## 15. Adapter giữ chỗ nguyên tử trong cùng PostgreSQL database

Một chiến lược hợp lý khi Offering và Enrollment cùng PostgreSQL là **khóa hàng Offering rồi kiểm tra và ghi trong một transaction**. SQL sau là pseudocode logic kết hợp các thao tác; không phải script thực thi nguyên văn.

~~~text
BEGIN TRANSACTION

1. SELECT offering_id, status, capacity, reserved,
          registration_closes_at_ms, version
   FROM course_offerings
   WHERE offering_id = :offeringId
   FOR UPDATE;
   Nếu không có: ROLLBACK -> offering-not-found.

2. SELECT enrollment_id
   FROM enrollments
   WHERE student_id = :studentId
     AND offering_id = :offeringId;
   Nếu có: COMMIT -> already-enrolled (không tăng ghế).

3. Tạo CourseOffering từ row đang được khóa,
   gọi domain assessReservationAt(evaluatedAtMs).
   Nếu closed: ROLLBACK -> offering-unavailable.
   Nếu full: ROLLBACK -> offering-full.

4. So version Offering đã khóa với expectedOfferingVersion.
   Nếu khác: ROLLBACK -> offering-changed.

5. INSERT INTO enrollments (..., status='PENDING', ...).
   UNIQUE(student_id, offering_id) vẫn bảo vệ chống trùng
   khi có luồng khác không tuân thủ cùng lock order.

6. UPDATE course_offerings
   SET reserved = reserved + 1,
       version = version + 1
   WHERE offering_id = :offeringId
     AND reserved < capacity;
   Bảo đảm đúng một row được cập nhật, nếu không ROLLBACK.

7. INSERT INTO outbox (...) nếu hệ thống cần phát event đáng tin cậy.

COMMIT
RETURN created + enrollment_id
~~~

Đối với tất cả các caller mới tuân thủ thứ tự khóa Offering trước khi kiểm tra/truy cập Enrollment, transaction trên **một Offering** được tuần tự hóa. Constraint bảo vệ dữ liệu nếu có luồng insert khác; adapter phải phân loại đúng lỗi và không giữ thêm ghế khi đã có bản ghi.

**Không chỉ cần có `BEGIN/COMMIT`.** Phải thiết kế mức cô lập, thứ tự lấy khóa, constraint, timeout và việc chuyển lỗi. Khi xảy ra deadlock/serialization failure, một số transaction có thể cần retry toàn bộ với cùng idempotency semantics, không chỉ retry lệnh cuối.

### Nếu vừa full vừa version thay đổi?

Trong pseudocode trên, ta xét trạng thái/ghế trước version. Đó là lựa chọn **thứ tự ưu tiên kết quả**, cần được công bố trong contract. Nếu sản phẩm yêu cầu mọi snapshot cũ trả `offering-changed` trước khi phân loại `full`, đảo thứ tự kiểm tra.

Thứ tự này ảnh hưởng UX/retry, không được để memory adapter và PostgreSQL adapter trả outcome khác nhau một cách ngầm định.

### Chú ý thời gian tại commit

`evaluatedAtMs` là thời điểm use case đã đánh giá. Nếu policy yêu cầu “chỗ phải được giữ **trước deadline tính theo thời điểm commit**”, adapter cần thêm kiểm tra với thời điểm tin cậy lúc ghi. Không được mặc nhiên coi check cách commit vài giây là cùng một sự thật. Một giải pháp có thể truyền **acceptedAt** do hệ thống tạo và được xác minh; giải pháp khác là chốt thời gian từ DB trong transaction. Hợp đồng phải chọn một.

## 16. Use case PlaceEnrollment: điều phối và tôn trọng hợp đồng

Một cách thiết kế ứng dụng là cho use case đọc Offering qua port để đánh giá sớm, rồi yêu cầu gateway thực thi cuối cùng. Gateway **vẫn kiểm tra lại trong transaction** để ngăn dữ liệu stale.

~~~typescript
// application/use-cases/place-enrollment.ts
import { CourseOffering } from "../../domain/course-offering";
import type {
  EnrollmentPlacementGateway,
  PlaceEnrollmentOutcome
} from "../ports/enrollment-placement";

export interface OfferingReader {
  load(id: string): Promise<{
    offering: CourseOffering;
    version: number;
  } | null>;
}

export interface IdSource {
  nextEnrollmentId(): string;
}

export interface ReservationClock {
  nowMs(): number;
}

export type PlaceEnrollmentResult =
  | PlaceEnrollmentOutcome
  | { kind: "not-authorized" };

export class PlaceEnrollment {
  constructor(
    private readonly offerings: OfferingReader,
    private readonly placements: EnrollmentPlacementGateway,
    private readonly ids: IdSource,
    private readonly clock: ReservationClock
  ) {}

  async execute(input: {
    actorStudentId: string;
    studentId: string;
    offeringId: string;
  }): Promise<PlaceEnrollmentResult> {
    if (
      !/^student-[a-z0-9-]{1,40}$/.test(input.actorStudentId) ||
      !/^student-[a-z0-9-]{1,40}$/.test(input.studentId) ||
      !/^offering-[a-z0-9-]{1,40}$/.test(input.offeringId)
    ) {
      throw new Error("INVALID_COMMAND");
    }

    if (input.actorStudentId !== input.studentId) {
      return { kind: "not-authorized" };
    }

    // Xử lý retry sau commit trước khi đánh giá điều kiện tạo mới.
    const existing = await this.placements.findExisting(
      input.studentId, input.offeringId
    );
    if (existing) {
      return {
        kind: "already-enrolled",
        enrollmentId: existing.enrollmentId
      };
    }

    const loaded = await this.offerings.load(input.offeringId);
    if (!loaded) return { kind: "offering-not-found" };

    const evaluatedAtMs = this.clock.nowMs();
    const policy = loaded.offering.assessReservationAt(evaluatedAtMs);

    if (policy.kind === "denied") {
      if (policy.reason === "FULL") {
        return { kind: "offering-full" };
      }
      return {
        kind: "offering-unavailable",
        reason: policy.reason
      };
    }

    return this.placements.placeOnce({
      enrollmentId: this.ids.nextEnrollmentId(),
      studentId: input.studentId,
      offeringId: input.offeringId,
      expectedOfferingVersion: loaded.version,
      evaluatedAtMs
    });
  }
}
~~~

Mã trên minh họa một luồng application. Để tránh trùng logic kiểm tra ID ở nhiều use case, hệ thống thực tế nên dùng `StudentId`/`OfferingId` value objects được tạo bằng factory. `IdSource` phải sinh ID đúng invariant của entity.

**Điều quan trọng:** hai request có thể đều thấy `findExisting = null`. Gateway `placeOnce` phải kiểm tra duplicate **bên trong transaction**; check ngoài transaction chỉ là tối ưu đường đọc hoặc cải thiện semantics retry, không phải lớp chống trùng cuối.

Nếu thời gian/độ tranh chấp cao, pattern “đọc trước + kiểm tra trong transaction” có thể gây thêm round-trip và conflict. Có thể để gateway tự thực hiện toàn bộ nghiệp vụ ghi nguyên tử nhưng vẫn tái sử dụng domain policy đúng một nơi. **Hợp đồng mới là điều bắt buộc; cấu trúc số lần đọc có thể tối ưu theo hạ tầng.**

## 17. Unit of Work: lựa chọn thay transactional gateway

Một cách khác là cấp một **ranh giới transaction ở phía application** để use case phối hợp nhiều repository đã được gắn vào cùng transaction.

~~~typescript
// application/ports/enrollment-unit-of-work.ts
import type { CourseOffering } from "../../domain/course-offering";
import type { Enrollment } from "../../domain/enrollment";

export interface TransactionalOfferingRepository {
  loadForUpdate(id: string): Promise<{
    offering: CourseOffering;
    version: number;
  } | null>;

  save(offering: CourseOffering, expectedVersion: number):
    Promise<void>;
}

export interface TransactionalEnrollmentRepository {
  findByBusinessKey(studentId: string, offeringId: string):
    Promise<Enrollment | null>;

  insert(enrollment: Enrollment): Promise<void>;
}

export interface EnrollmentTx {
  offerings: TransactionalOfferingRepository;
  enrollments: TransactionalEnrollmentRepository;
}

export interface EnrollmentUnitOfWork {
  run<T>(work: (tx: EnrollmentTx) => Promise<T>): Promise<T>;
}
~~~

Use case có thể gọi `uow.run(async tx => { ... })` để khóa Offering, kiểm tra domain, ghi Enrollment, lưu Offering, rồi commit. **Implementation của Unit of Work** phải bảo đảm mọi repository trong callback dùng **cùng một database transaction**, rollback khi callback ném lỗi và không cho connection thoát khỏi thời gian transaction.

### Khi nào phù hợp?

- Ứng dụng cần phối hợp nhiều aggregate trong cùng DB với transaction thật.
- Có nhiều workflow cần cùng semantics transaction và đội phát triển đã có quy ước rõ ràng.
- Muốn application sở hữu thứ tự các thay đổi, nhưng không biết ORM/driver cụ thể.

### Những rủi ro

- Callback có thể bị dùng để gọi HTTP API từ xa trong lúc đang giữ DB lock.
- Port dễ biến thành một generic transaction script khiến application phải biết quá nhiều về SQL row/locking.
- Trong hệ thống nhiều database/service, interface `run` không tự cung cấp distributed transaction.
- Caller cần biết cách phân loại lỗi, khi nào rollback, khi nào trả business rejection.

**Không có lựa chọn luôn thắng:** với một invariant chuyên biệt “giữ chỗ + tạo đăng ký”, gateway `placeOnce` thường diễn đạt contract chặt hơn. Với nhiều workflow transactional trong một database, Unit of Work có thể giảm lặp cơ chế.

## 18. Khi hai aggregate ở hai dịch vụ khác nhau

Giả sử CourseOffering được quản lý bởi `SchedulingService` còn Enrollment bởi `EnrollmentService`. Hai service có database riêng. Đoạn code:

~~~typescript
await schedulingApi.reserveSeat(offeringId);
await enrollmentDb.insert(enrollment);
~~~

**không** có transaction nguyên tử toàn cục chỉ vì hai lời gọi đều trả Promise. Nếu sau reserve, ghi Enrollment lỗi, hệ thống có trạng thái tạm chưa nhất quán.

### Mô hình workflow có trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_RESERVATION: Nhận yêu cầu
    PENDING_RESERVATION --> CONFIRMED: Đặt chỗ thành công + ghi đủ dữ kiện
    PENDING_RESERVATION --> REJECTED: Hết chỗ / không hợp lệ
    PENDING_RESERVATION --> RETRYING: Timeout hoặc chưa biết kết quả
    RETRYING --> PENDING_RESERVATION: Xác minh và retry
    CONFIRMED --> [*]
    REJECTED --> [*]
~~~

Thay vì trả “đã đăng ký” ngay sau khi service A nhận lệnh, có thể trả **accepted-for-processing** hoặc **pending reservation**, cho phép người học theo dõi tiến độ.

Một **saga/process manager** có thể:

1. Ghi nhận yêu cầu với operation ID.
2. Yêu cầu giữ chỗ ở SchedulingService.
3. Khi giữ chỗ được xác nhận, tạo Enrollment và ghi nhận trạng thái thành công.
4. Nếu bước sau thất bại, thực hiện compensation có điều kiện hoặc tiếp tục retry.
5. Phát trạng thái terminal và xử lý message giao lặp.

### Compensation không phải rollback tức thì

Nếu giải phóng ghế bù trừ sau lỗi, việc bù trừ cũng có thể lỗi và cần retry. Ngoài ra một số tác dụng phụ như email đã gửi hoặc thanh toán đã hoàn tất không thể “undo” bằng cách xóa record. Phải thiết kế hậu quả nghiệp vụ, trạng thái trung gian và giám sát.

Nếu nghiệp vụ **không thể chấp nhận** bất kỳ giai đoạn chưa nhất quán, có thể cần thay đổi boundary triển khai để các thành phần thuộc một hệ thống giao dịch chung, thay vì cố xây saga rồi tuyên bố strong consistency.

## 19. Outbox và event hậu commit

Một khi Enrollment đã được tạo/giữ chỗ thành công, hệ thống có thể phát `EnrollmentPlaced` để cập nhật dashboard hoặc gửi email.

**Không nên** ghi database xong rồi publish message mà không có cơ chế khôi phục. Nếu process crash giữa hai bước, business record đã có nhưng không phát event.

~~~mermaid
sequenceDiagram
    participant UC as PlaceEnrollment
    participant DB as Database Transaction
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Consumer as Notification Consumer

    UC->>DB: placeOnce
    DB->>DB: Lock + reserve + insert Enrollment + outbox
    DB-->>UC: Commit, created
    Relay->>DB: Đọc outbox chưa phát
    Relay->>Broker: Publish EnrollmentPlaced
    Broker-->>Consumer: Delivery có thể lặp
    Consumer->>Consumer: Dedupe theo eventId
    Consumer->>Consumer: Gửi thông báo
~~~

- Event được ghi trong **cùng transaction** với trạng thái nghiệp vụ nếu yêu cầu đáng tin cậy.
- Relay có thể publish lại khi mất ACK từ broker.
- Consumer phải idempotent theo event ID hoặc một cơ chế tương đương.
- Result `created` có nghĩa trạng thái đã commit; không mặc nhiên email đã gửi.

**Outbox không tự cho exactly-once toàn hệ thống.** Nó giảm khả năng mất event giữa database commit và publish; vẫn cần xử lý giao lặp ở consumer.

## 20. Uniqueness, idempotency và concurrency là ba cam kết khác nhau

| Khái niệm | Khóa thường dùng | Giải quyết vấn đề |
| --- | --- | --- |
| **Business uniqueness** | `studentId + offeringId` | Không tạo hai Enrollment không hợp lệ |
| **Request idempotency** | `operationId`, actor, payload fingerprint | Retry của cùng lệnh không tạo side effect lặp |
| **Optimistic concurrency** | `aggregateId + version` | Phát hiện cập nhật từ snapshot cũ |
| **Outbox event dedupe** | `eventId` | Không xử lý nhiều lần cùng sự kiện |
| **Seat capacity guard** | Offering row/counter + transaction | Không vượt sức chứa khi cạnh tranh chỗ |

Nếu sản phẩm cho đăng ký lại sau khi hủy, business uniqueness phải phản ánh **lượt học/đợt học còn hiệu lực**, không tự dùng cặp student/offering vĩnh viễn.

Một unique index trên Enrollment **không bảo vệ** counter sức chứa; một check `reserved < capacity` không bảo vệ duplicate Enrollment; một version check trên Offering **không đảm bảo** idempotent email. Các công cụ bảo vệ các invariant khác nhau.

### Trường hợp request timeout sau commit

~~~text
T1: placeOnce đã commit Enrollment + seat.
T2: Network mất kết nối trước khi app nhận result.
T3: Caller retry cùng command.
T4: Gateway phát hiện business key đã tồn tại.
T5: Trả already-enrolled với ID cũ, không tăng reserved.
~~~

Nếu caller cần biết **kết quả gốc của chính operation**, kể cả operation bị từ chối, phải có result ledger theo operation ID. Business key chỉ giúp phát hiện đối tượng đã được tạo, không lưu toàn bộ lịch sử kết quả của command.

## 21. Isolation level, khóa và throughput

Không có một isolation level “đúng cho mọi repository”. Hãy xác định những anomaly nào sẽ làm vi phạm invariant:

| Kỹ thuật | Hỗ trợ gì | Điều không thể tự giải quyết |
| --- | --- | --- |
| Unique constraint | Chống business key trùng | Sức chứa/quyền phê duyệt |
| Conditional update | Version/seat guard trên hàng | Cross-service atomicity |
| `SELECT ... FOR UPDATE` | Tuần tự hóa thao tác trên hàng được khóa | API ngoài DB; lock nhiều hàng không có thứ tự |
| Serializable isolation | Giúp phát hiện một số lịch thực thi không thể tuần tự hóa | Không loại bỏ nhu cầu retry transaction |
| Optimistic version | Phát hiện lost update trên aggregate | Side effect đã gửi ra ngoài |
| Transactional outbox | Không mất dự định phát event sau commit | Message consumer xử lý trùng |
| Saga/compensation | Phối hợp quy trình đa hệ thống | Strong atomicity tức thì |

Một hàng Offering bị khóa trong mọi lượt đăng ký có thể trở thành **hot row**. Đó là đánh đổi giữa tính đúng đắn và throughput. Có thể cân nhắc phân mảnh quota/seat buckets hoặc kỹ thuật đặt chỗ khác, nhưng khi thay representation phải giữ các hậu điều kiện.

### Giảm thời gian giữ transaction

- Không gửi email hoặc gọi HTTP payment provider trong khi đang giữ lock trừ khi có mô hình đặc biệt và đã chấp nhận rủi ro.
- Đọc và validate dữ kiện có thể làm trước, nhưng **điều kiện thiết yếu phải được bảo vệ lại trong transaction**.
- Thống nhất thứ tự khóa giữa các workflow để giảm deadlock.
- Có retry policy cho serialization failure/deadlock, kèm idempotency.

**Tối ưu trước hết phải giữ đúng semantics.** Một adapter nhanh hơn nhưng đôi khi cho đăng ký vượt sức chứa không thay thế được adapter cũ.

## 22. Cây quyết định chọn repository, gateway hay workflow

~~~mermaid
flowchart TD
    START["Use case cần đọc/ghi dữ liệu"] --> Q1{"Chỉ đọc để hiển thị?"}
    Q1 -->|"Có"| READ["Query port / read projection"]
    Q1 -->|"Không"| Q2{"Thay đổi invariant của một aggregate?"}
    Q2 -->|"Có"| REPO["Repository theo aggregate root<br/>+ version / transaction phù hợp"]
    Q2 -->|"Không"| Q3{"Cần hậu điều kiện nguyên tử<br/>xuyên nhiều aggregate?"}
    Q3 -->|"Không"| FLOW["Nhiều use case/event<br/>với kết quả và trạng thái rõ"]
    Q3 -->|"Có"| Q4{"Cùng consistency boundary<br/>có transaction thật?"}
    Q4 -->|"Có"| TX["Transactional gateway<br/>hoặc Unit of Work"]
    Q4 -->|"Không"| SAGA["Thiết kế lại boundary<br/>hoặc workflow trạng thái/compensation"]
~~~

Cây quyết định chỉ là heuristic. Một lệnh phức tạp vẫn có thể cần cả repository, query port, domain service và outbox. Điều quan trọng là **mỗi abstraction phải thể hiện một cam kết có thể được kiểm chứng**, không phải tạo thêm một lớp vì muốn đủ pattern.

### Kiểm tra lại thiết kế bằng ba câu

1. Một use case có thể hoàn tất mục tiêu của mình bằng port mà không biết SQL/ORM không?
2. Mọi invariant cần strong consistency có được bảo vệ khi hai request chạy đồng thời không?
3. Có thể đổi adapter mà vẫn trả cùng outcome và giữ cùng hậu điều kiện không?

Nếu bất kỳ câu nào “không”, cần xem xét lại ranh giới repository/gateway trước khi thêm interface mới.

## 23. Đọc danh sách: query port không nhất thiết khôi phục aggregate

Một dashboard cần hiển thị 50 đợt học, tên khóa, số chỗ còn lại và số người đăng ký. Nếu chỉ đọc để trình bày, không nhất thiết tải 50 `CourseOffering` entities rồi kéo toàn bộ Enrollment liên quan.

Có thể định nghĩa **read projection**:

~~~typescript
// application/queries/offering-list.ts
export type OfferingListItem = Readonly<{
  offeringId: string;
  title: string;
  capacity: number;
  reserved: number;
  remainingSeats: number;
}>;

export interface OfferingListQuery {
  listVisibleTo(actorId: string):
    Promise<readonly OfferingListItem[]>;
}
~~~

Adapter có thể dùng SQL projection để lấy các trường cần thiết. Đây là một **query port riêng**, không phải repository của một aggregate đang thay đổi trạng thái.

~~~sql
SELECT
  o.offering_id,
  o.title,
  o.capacity,
  o.reserved,
  o.capacity - o.reserved AS remaining_seats
FROM course_offerings o
WHERE o.is_visible = TRUE
ORDER BY o.offering_id;
~~~

**Lưu ý:** SQL trên là ví dụ hình dạng query, chưa có kiểm tra quyền theo actor. Trong hệ thống thật, `listVisibleTo` phải thực thi **chính sách xem** phù hợp. Một query projection bỏ qua aggregate **không được** bỏ qua authorization.

### Tránh N+1 không phải lý do phá aggregate invariant

Các vấn đề như N+1 query, nhiều JOIN hoặc payload lớn cần tối ưu bằng projection, batch loading, cache hoặc SQL query trong **read adapter**. Không nên để nhu cầu hiển thị dữ liệu khiến command use case bắt đầu viết trực tiếp vào projection và vượt qua entity guard.

### Độ mới của read model là một phần hợp đồng

Nếu dashboard cho phép dữ liệu trễ 10 giây, một read replica hoặc materialized view có thể phù hợp. Nếu màn hình dùng `remainingSeats` để ra quyết định **đặt chỗ chắc chắn**, dữ liệu trễ không thể thay thế kiểm tra authoritative tại bước commit.

**Query result là thông tin để hiển thị, không phải giấy bảo đảm còn ghế.**

## 24. Test domain: không cần database để chứng minh invariant

Domain unit tests nên kiểm tra những quy tắc **thuần** và các chuyển đổi trạng thái.

~~~typescript
// tests/domain/enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";

const pending = Enrollment.create({
  id: "enr-42",
  studentId: "student-7",
  offeringId: "offering-9",
  createdAtMs: 1000
});

assert.equal(pending.status, "PENDING");

const approved = pending.approveAt(2000);

assert.equal(pending.status, "PENDING"); // Entity cũ bất biến.
assert.equal(approved.status, "ACTIVE");
assert.equal(approved.toSnapshot().approvedAtMs, 2000);

assert.throws(() => approved.approveAt(2100));
assert.throws(() => pending.approveAt(500));
assert.throws(() => Enrollment.restore({
  id: "enr-42",
  studentId: "student-7",
  offeringId: "offering-9",
  createdAtMs: 1000,
  status: "ACTIVE",
  approvedAtMs: null
}));
~~~

Test này chứng minh entity không chấp nhận trạng thái sai. Nó không thể chứng minh một SQL UPDATE giữ version đúng; việc đó thuộc integration test.

### Test capacity trong CourseOffering

~~~typescript
// tests/domain/course-offering.test.ts
import { strict as assert } from "node:assert";
import { CourseOffering } from "../../domain/course-offering";

const offering = CourseOffering.restore({
  id: "offering-9",
  status: "PUBLISHED",
  capacity: 1,
  reserved: 0,
  registrationClosesAtMs: 5000
});

assert.deepEqual(
  offering.assessReservationAt(1000),
  { kind: "allowed" }
);

const reserved = offering.reserveAt(1000);

assert.equal(offering.toSnapshot().reserved, 0);
assert.equal(reserved.toSnapshot().reserved, 1);
assert.deepEqual(
  reserved.assessReservationAt(1001),
  { kind: "denied", reason: "FULL" }
);
assert.throws(() => reserved.reserveAt(1001));
~~~

Test nên bổ sung: Offering `DRAFT`, hạn đã qua, `reserved > capacity` khi restore, timestamp sai, capacity bằng 0 và thời điểm đúng deadline.

Các test đó độc lập với database, nghĩa là bất kể adapter PostgreSQL hay API, **quy tắc miền chỉ có một nơi**.

## 25. Test use case ApproveEnrollment với fake repository

~~~typescript
// tests/application/approve-enrollment.test.ts
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import { ApproveEnrollment } from
  "../../application/use-cases/approve-enrollment";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";

let current = Enrollment.create({
  id: "enr-42",
  studentId: "student-7",
  offeringId: "offering-9",
  createdAtMs: 1000
});

let version = 4;
let saves = 0;

const repository: EnrollmentRepository = {
  async load(id) {
    return id === "enr-42"
      ? { entity: current, version }
      : null;
  },

  async saveIfVersionMatches(input) {
    saves += 1;
    if (input.expectedVersion !== version) {
      return { kind: "conflict" };
    }

    current = input.updated;
    version += 1;

    return {
      kind: "saved",
      loaded: { entity: current, version }
    };
  }
};

const approve = new ApproveEnrollment(
  repository,
  {
    async canApprove(actorId, offeringId) {
      return actorId === "manager-1" &&
        offeringId === "offering-9";
    }
  },
  { nowMs: () => 2000 }
);

const result = await approve.execute({
  actorId: "manager-1",
  enrollmentId: "enr-42"
});

assert.deepEqual(result, {
  kind: "approved",
  enrollmentId: "enr-42",
  version: 5
});

assert.equal(current.status, "ACTIVE");
assert.equal(saves, 1);
~~~

Fake repository giúp chứng minh **use case điều phối và trả kết quả đúng**. Test riêng nên kiểm tra actor không có quyền khiến `saveIfVersionMatches` không được gọi; trạng thái `ACTIVE` trả `invalid-transition`; repository trả `conflict` được chuyển đúng.

**Không kết luận** rằng database thật chống lost update chỉ vì fake test xanh. Fake cho phép giả lập behavior, nhưng không tự chứng minh việc ghi nguyên tử dưới concurrency.

## 26. Contract tests cho adapter repository

Khi đổi PostgreSQL adapter sang một implementation khác, caller vẫn phải thấy cùng semantics của `EnrollmentRepository`.

### Các tình huống dùng chung

| Contract | Kỳ vọng |
| --- | --- |
| `load` với ID không tồn tại | `null` |
| `load` sau create fixture | Entity hợp lệ và version đúng |
| `saveIfVersionMatches` với version hiện tại | `saved`, version tăng đúng một lần |
| Ghi với version cũ | `conflict`, không đổi trạng thái |
| Ghi trạng thái không hợp lệ | Bị chặn theo contract/domain, không lưu row hỏng |
| Hai request ghi cùng version | Chỉ một được chấp nhận |
| Row sai enum/timestamp | Adapter báo lỗi dữ liệu, không tạo entity sai |
| DB timeout | Lỗi hạ tầng, không bị gộp thành `not-found` |
| Caller nhận entity rồi tạo instance khác | Không sửa storage nếu không gọi save |

### Một fixture cho nhiều adapter

~~~typescript
// tests/contracts/enrollment-repository.contract.ts
import { describe, it, beforeEach, afterEach } from "node:test";
import { strict as assert } from "node:assert";
import type {
  EnrollmentRepository
} from "../../application/ports/enrollment-repository";
import { Enrollment } from "../../domain/enrollment";

type RepositoryFixture = Readonly<{
  repository: EnrollmentRepository;
  seed: (entity: Enrollment, version: number) => Promise<void>;
  dispose: () => Promise<void>;
}>;

export function repositoryContract(
  name: string,
  createFixture: () => Promise<RepositoryFixture>
) {
  describe(name, () => {
    let fixture: RepositoryFixture;

    beforeEach(async () => {
      fixture = await createFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    it("load không thấy ID trả null", async () => {
      assert.equal(
        await fixture.repository.load("enr-missing"),
        null
      );
    });

    it("version cũ không được ghi đè", async () => {
      const pending = Enrollment.create({
        id: "enr-701",
        studentId: "student-7",
        offeringId: "offering-9",
        createdAtMs: 1000
      });

      await fixture.seed(pending, 3);

      const next = pending.approveAt(2000);
      const first = await fixture.repository.saveIfVersionMatches({
        updated: next,
        expectedVersion: 3
      });

      assert.equal(first.kind, "saved");

      const stale = await fixture.repository.saveIfVersionMatches({
        updated: next,
        expectedVersion: 3
      });

      assert.deepEqual(stale, { kind: "conflict" });

      const loaded = await fixture.repository.load("enr-701");
      assert.equal(loaded?.version, 4);
      assert.equal(loaded?.entity.status, "ACTIVE");
    });
  });
}
~~~

Đây là **bộ kiểm thử mẫu**, còn `createFixture` và `seed` cần implementation tương ứng cho adapter. Fixture PostgreSQL phải tạo dữ liệu trong test schema/database được cô lập và cleanup an toàn; không chạy thao tác hủy/xóa trên production.

Một in-memory fake có thể vượt qua contract về return/result trên một process, nhưng không tự có tính bền qua restart hoặc đồng bộ nhiều process. Khi port yêu cầu các bảo đảm đó, cần integration/concurrency test ngoài fixture đơn giản.

## 27. Integration test cho gateway đặt chỗ nguyên tử

Với `EnrollmentPlacementGateway`, cần kiểm tra cả **bản ghi Enrollment lẫn counter Offering** sau khi giao dịch hoàn tất. Đây là nơi các bug khó xuất hiện:

### 27.1. Hai người cùng tranh chỗ cuối

Thiết lập Offering có `capacity = 1` và `reserved = 0`, rồi dùng hai connection độc lập:

~~~typescript
// Pseudocode test; database fixture phải được triển khai thật.
const results = await Promise.all([
  gatewayA.placeOnce({
    enrollmentId: "enr-81",
    studentId: "student-1",
    offeringId: "offering-9",
    expectedOfferingVersion: 4,
    evaluatedAtMs: 1000
  }),
  gatewayB.placeOnce({
    enrollmentId: "enr-82",
    studentId: "student-2",
    offeringId: "offering-9",
    expectedOfferingVersion: 4,
    evaluatedAtMs: 1000
  })
]);

const createdCount = results.filter(
  r => r.kind === "created"
).length;

assert.equal(createdCount, 1);

// Kiểm tra bằng query độc lập sau khi cả hai request kết thúc.
// assert.equal(await countEnrollmentsForOffering(...), 1);
// assert.equal(await readReservedCount(...), 1);
~~~

Request còn lại có thể nhận `offering-full` hoặc `offering-changed` tùy **thứ tự ưu tiên outcome đã được chọn** trong contract. Nó không được trả `created` khi capacity là một.

### 27.2. Hai lần cùng student/offering

Hai request dùng cùng business key nhưng khác enrollment ID:

~~~text
A: student-1 / offering-9 / enr-91
B: student-1 / offering-9 / enr-92
~~~

Kỳ vọng: một `created`, một `already-enrolled`; cả hai biết cùng Enrollment ID gốc, counter chỉ tăng **một lần**. Nếu adapter trả `offering-full` cho request lặp sau commit, cần kiểm tra lại thứ tự nhận biết bản ghi đã có theo contract.

### 27.3. Fault injection sau INSERT, trước UPDATE

Trong một transaction thử nghiệm, gây lỗi sau khi INSERT Enrollment nhưng trước khi cập nhật Offering hoặc ghi outbox.

Kỳ vọng: transaction rollback, **không có Enrollment, counter không tăng và không có outbox event**. Nếu một trong ba vẫn tồn tại, gateway chưa thực hiện đúng hậu điều kiện nguyên tử.

### 27.4. Những trường hợp khác

~~~text
[ ] Offering không tồn tại -> không tạo Enrollment.
[ ] Offering DRAFT/ARCHIVED -> không tạo Enrollment.
[ ] Deadline đã qua theo thời điểm hiệu lực -> không tạo.
[ ] Capacity đầy -> không tạo, reserved không đổi.
[ ] Version thay đổi -> outcome theo contract, không commit theo snapshot cũ.
[ ] Trùng primary ID khác business key -> phân loại integrity error đúng.
[ ] Deadlock / serialization failure -> retry cả transaction theo chính sách.
[ ] Connection đứt sau commit -> retry an toàn bằng business key/operation key.
[ ] Adapter khác cùng port -> chạy lại cùng contract suite.
~~~

**Chỉ compiler xác nhận `implements EnrollmentPlacementGateway` là chưa đủ.** Các bảo đảm này cần kiểm thử với database, isolation level và cách triển khai thực tế.

## 28. Anti-pattern và hướng chỉnh sửa

| Anti-pattern | Vì sao có vấn đề? | Hướng cải thiện |
| --- | --- | --- |
| Repository cho mọi bảng rồi use case tự ghép SQL | Bỏ rơi aggregate invariant và atomicity | Repository theo aggregate, gateway transaction cho cross-aggregate |
| `GenericRepository<T>.save(any)` | Không diễn đạt outcome/version/business key | Port hẹp với semantics rõ |
| Entity import Prisma/ORM | Vi phạm Dependency Rule | Mapper trong persistence adapter |
| Use case mở raw SQL transaction | Hạ tầng chi phối application | Unit of Work hoặc transactional gateway |
| Repository trả database row | Lộ schema, dữ liệu sai có thể đi vào miền | `restore` entity từ adapter |
| `load` trả null khi DB timeout | Sai nghĩa “không tồn tại” | Phân loại lỗi hạ tầng |
| `save` trả boolean cho mọi kết quả | Không phân biệt conflict và lỗi | Result union hoặc error hierarchy |
| Không dùng expected version | Lost update dưới concurrency | Conditional update/optimistic lock |
| Domain có setter `status` công khai | Bỏ qua state guard | Domain method chuyển trạng thái |
| Giữ chỗ rồi tạo Enrollment với hai commit | Ghế mồ côi khi một bước lỗi | Một transaction hoặc workflow bù trừ có trạng thái |
| GET rồi POST từ remote API không điều kiện | Race giữa các request | Conditional create/idempotency/coordinator |
| Dùng unique index để bảo vệ capacity | Unique không chặn oversell | Atomic seat guard + business key |
| Dùng counter ở cache làm nguồn thật | Có thể stale, double spend | Consistency boundary đáng tin cậy |
| Coi outbox là bảo đảm exactly-once email | Message vẫn có thể giao lặp | Consumer dedupe theo event ID |
| Chỉ dựa vào in-memory test cho concurrency | Không đại diện nhiều process | Integration test nhiều connection/process |
| Query màn hình tải mọi aggregate rồi JOIN | N+1, payload và contention | Read projection/query port |
| Dùng read projection để ghi status | Vượt domain guard và transaction | Command use case qua aggregate |
| Port chứa `Prisma.TransactionClient` | Khó thay database | Unit of Work interface độc lập hạ tầng |
| Lưu toàn bộ ORM graph cùng lúc | Aggregate bị điều khiển bởi schema | Chỉ lưu entity liên quan theo contract |
| Khai báo `atomic` trong comment nhưng adapter ghi hai commit | Hậu điều kiện không được thực hiện | Contract/integration test và DB transaction |

**Đánh đổi có chủ đích** khác anti-pattern. Một ứng dụng CRUD nhỏ có thể dùng repository đơn giản khi không có invariant phức tạp. Không cần tạo hàng chục interface trừ khi chúng bảo vệ một boundary thật sự.

## 29. Quy trình refactor từ CRUD repository sang ranh giới đúng

1. **Thu thập kịch bản sử dụng.** Xác định hành động: tạo đăng ký, phê duyệt, hủy, giữ chỗ, hiển thị danh sách.
2. **Liệt kê invariant.** Trạng thái, uniqueness, capacity, deadline, phân quyền và side effect.
3. **Chọn aggregate roots.** Nhóm trạng thái cần giữ nhất quán dưới một public API của root.
4. **Ghi rõ transaction boundary.** Một aggregate, nhiều aggregate cùng DB hay đa dịch vụ?
5. **Tạo domain factory/method.** Dữ liệu sai bị chặn khi tạo/khôi phục/chuyển trạng thái.
6. **Định nghĩa port phía application.** `EnrollmentRepository` cho vòng đời Enrollment; `EnrollmentPlacementGateway` cho giữ chỗ nguyên tử.
7. **Tách mapper persistence.** Row/ORM → entity; entity → values; version metadata tách khi phù hợp.
8. **Cài đặt adapter theo contract.** Unique constraint, version check, lock/transaction và outcome rõ.
9. **Viết use case dùng port.** Không có SQL, ORM hoặc HTTP types.
10. **Tạo test cho domain/use case/adapter.** Cùng suite cho mọi implementation khi thay adapter.
11. **Kiểm tra cạnh tranh thực.** Parallel requests, deadlocks, rollback và unknown commit.
12. **Nếu qua nhiều service, mô hình hóa workflow.** Đừng giữ lời hứa atomic mà hạ tầng không thực hiện được.
13. **Tách read query khỏi write aggregate khi cần.** Không dùng projection để bypass guard.
14. **Giữ đường API cũ trong lúc chuyển đổi.** Inbound controller có thể map request cũ sang use case mới.
15. **Đo và quan sát.** Latency, lock contention, retry, conflict rate, DLQ và dữ liệu bất nhất.
16. **Loại bỏ đường ghi cũ.** Không để controller khác vẫn cập nhật trực tiếp counter/status ngoài guard.

Refactor tốt có thể tăng số file nhưng giảm số **đường ghi có thể làm sai invariant**. Kết quả cần đo là thay đổi chính sách an toàn và tránh bug nhất quán, không phải số lớp “Repository” được tạo.

## 30. Tình huống thực hành

### Tình huống A — Một bảng, hai aggregate?

Trong một ứng dụng, Offering và Enrollment được lưu cùng bảng denormalized. Có nhất thiết chúng là một aggregate?

**Gợi ý:** Không. Schema không quyết định aggregate. Xem hành vi, vòng đời và invariant cần bảo vệ tại commit. Adapter có thể ánh xạ cùng một bảng thành hai domain roots nếu phù hợp.

### Tình huống B — Nhiều bảng, một aggregate?

Enrollment chứa lịch sử phê duyệt và một collection chứng cứ mà mọi phép cập nhật phải qua guard. Có thể lưu ở ba bảng nhưng chỉ có một repository không?

**Gợi ý:** Có, nếu chúng thực sự thuộc một aggregate boundary, được sửa thông qua root và lưu nhất quán theo contract.

### Tình huống C — Không có version

Quản trị viên A và B cùng tải `PENDING`; cả hai ghi `ACTIVE` và đều nhận thành công.

**Gợi ý:** Thêm expected version/conditional update; sau conflict cần tải lại và đánh giá lại policy, không chỉ đổi số version.

### Tình huống D — Ghế bị giữ mồ côi

`OfferingRepository.reserve` đã commit; `EnrollmentRepository.insert` thất bại.

**Gợi ý:** Nếu hai aggregate cùng database và hậu điều kiện bắt buộc nguyên tử, dùng transaction chung/gateway. Nếu hai dịch vụ khác nhau, thiết kế trạng thái chờ và compensation đáng tin cậy.

### Tình huống E — Service đặt chỗ không hỗ trợ conditional update

Đội muốn bọc REST API chỉ có GET và POST bằng một interface `EnrollmentPlacementGateway` có `placeOnce`.

**Gợi ý:** Interface giống nhau không tạo atomicity. Cần provider hỗ trợ conditional create/idempotency, một coordinator có khả năng nhất quán, hoặc đổi hợp đồng/workflow.

### Tình huống F — Dashboard chậm

Trang danh sách cần 100 Offering, chỉ hiển thị tên và số ghế, nhưng repository tải toàn bộ Enrollment aggregate cho từng Offering.

**Gợi ý:** Tạo query projection riêng, không bắt buộc materialize root cho read-only display. Giữ phân quyền và nêu rõ độ mới dữ liệu.

### Tình huống G — Retry sau deadline

Đăng ký đã commit trước deadline nhưng response mất. Retry đến sau deadline.

**Gợi ý:** Nếu chính sách là một đăng ký duy nhất cho cặp student/offering, nên tìm lại bản gốc trước khi đánh giá điều kiện tạo mới. Nếu cần chính xác result của từng operation ID, dùng result ledger.

### Tình huống H — Unique key không đúng

Sản phẩm cho phép người học đăng ký nhiều kỳ của cùng khóa, nhưng DB có `UNIQUE(student_id, course_id)`.

**Gợi ý:** Cần xác định entity identity và business key theo kỳ/đợt mở lớp, có thể là `offeringId` hoặc `attemptId`; không giữ constraint sai chính sách.

### Tình huống I — Cache stale hiển thị còn chỗ

Read model hiển thị “còn 1 chỗ”, hai người cùng nhấn đăng ký. Cả hai đều cần được tạo Enrollment?

**Gợi ý:** Không. Read model chỉ gợi ý. Transaction authoritative tại gateway phải cấp được nhiều nhất một chỗ; request còn lại nhận full/conflict theo contract.

### Tình huống J — Outbox phát event trùng

Relay publish `EnrollmentPlaced` hai lần sau một lần tạo mới.

**Gợi ý:** Đây là tính chất có thể xảy ra của delivery; consumer cần dedupe `eventId`. Đừng gửi email ngay trong repository rồi hy vọng không trùng.

### Tình huống K — Repository do infrastructure sở hữu

Application import `infrastructure/GenericRepository` để gọi các method CRUD. Có phải Dependency Rule được giữ chỉ vì đây là interface?

**Gợi ý:** Không. Hướng import vẫn đi từ vòng trong ra vòng ngoài. Đặt hợp đồng ở phía tiêu thụ và để adapter hiện thực.

### Tình huống L — Transaction qua nhiều service

Developer mở transaction tại EnrollmentService rồi gọi SchedulingService qua HTTP, sau đó commit local DB; họ cho rằng tất cả đã nguyên tử.

**Gợi ý:** Transaction local không bao trùm service khác. Cần thay đổi boundary hoặc workflow có trạng thái/compensation và timeout/idempotency.

## 31. Checklist thiết kế repository theo aggregate và consistency

Trước khi duyệt một thay đổi kiến trúc, hãy xác nhận:

- **Aggregate:** root là gì, invariant nào thuộc root?
- **Vòng đời:** có thể thay đổi Enrollment mà không tải toàn bộ Offering/Enrollment list?
- **Business key:** uniqueness có nghĩa gì, có trường hợp đăng ký lại?
- **Transaction:** hậu điều kiện nào phải commit cùng nhau?
- **Cross-aggregate:** có cần transactional gateway/Unit of Work hay đã tách bằng event?
- **Distributed:** nếu khác service, có mô hình trạng thái/compensation rõ chưa?
- **Port owner:** interface nằm ở application/domain phía tiêu thụ?
- **Dependency Rule:** không có ORM/SQL/HTTP framework ở domain/application?
- **Factory/restore:** row từ DB có được kiểm tra runtime trước khi thành entity?
- **Optimistic version:** khi update stale có trả conflict, không sửa storage?
- **Locking:** thứ tự khóa, isolation level, deadlock và retry có được thiết kế?
- **Capacity:** không oversell ngay cả khi request chạy đồng thời?
- **Idempotency:** duplicate operation, business uniqueness và event dedupe có bị nhầm?
- **Thời gian:** điều kiện mở đăng ký có hiệu lực tại thời điểm nào?
- **Error taxonomy:** timeout không bị hiểu thành không tồn tại hoặc hết chỗ?
- **Outbox:** sự kiện hậu commit có được ghi tin cậy và consumer dedupe?
- **Read model:** query đã tách khỏi command khi cần, vẫn bảo vệ quyền?
- **Test:** có domain/unit/contract/integration/concurrency/fault injection đúng phạm vi?
- **Composition root:** adapter được chọn ở bootstrap, không ở use case?
- **Migration:** thay database có chiến lược dữ liệu, backfill và rollback?

Checklist không phải lý do tạo interface cho mọi phép đổi kiểu. **Ranh giới đúng khi nó diễn đạt và bảo vệ một invariant hoặc một hợp đồng ứng dụng quan trọng**, không chỉ vì sơ đồ có nhiều hộp.

## 32. Tổng kết

**Ranh giới repository nên xuất phát từ aggregate root và những invariant cần được bảo vệ, chứ không từ tên bảng hoặc API ORM.** Một repository phù hợp cho phép use case tải/lưu aggregate hợp lệ mà không biết công nghệ lưu trữ, với hợp đồng rõ về không tồn tại, conflict và version.

Khi một hành động đòi **hậu điều kiện nguyên tử xuyên nhiều aggregate**, phải xác định ranh giới giao dịch thực tế: gateway theo mục tiêu hoặc Unit of Work nếu cùng database; workflow có trạng thái, outbox và bù trừ nếu không thể có một transaction chung. Không được dùng hai lệnh save độc lập rồi tuyên bố tạo đăng ký và giữ chỗ đã thành công như một đơn vị.

Tách **read projection** khỏi command repository khi cần hiệu năng; giữ domain guard khi ghi; kiểm chứng uniqueness, capacity, optimistic concurrency và rollback bằng integration tests thật. **Dependency Rule** bảo đảm database, framework và giao thức có thể thay đổi mà không làm thay đổi chính sách nghiệp vụ một cách ngầm định.

Mục tiêu cuối cùng không phải “càng nhiều repository càng tốt”, mà là **mỗi use case có một hợp đồng dữ liệu và nhất quán đủ rõ để thực hiện đúng dưới lỗi, retry và concurrency**, đồng thời hệ thống vẫn dễ mở rộng và tái cấu trúc.
