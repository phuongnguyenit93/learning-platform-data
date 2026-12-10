# Phân biệt quyết định về tính nguyên tử với cơ chế transaction của framework

## 1. Bài toán: “đã đăng ký” phải có nghĩa gì?

Một nền tảng học tập mở đợt `offering-9` với **một chỗ cuối cùng**. Hai người học gửi yêu cầu đăng ký đồng thời. Mỗi yêu cầu gồm ba thay đổi:

1. Giữ một chỗ của `CourseOffering`.
2. Tạo một `Enrollment` cho người học.
3. Ghi sự kiện `EnrollmentCreated` để hệ thống gửi email hậu giao dịch.

Nếu triển khai như sau, lỗi rất dễ bị che giấu:

~~~typescript
await offeringRepository.reserveSeat(offeringId);
await enrollmentRepository.insert(enrollment);
await emailGateway.sendWelcome(studentId);
return { kind: "created" };
~~~

Có ít nhất năm câu hỏi:

- Hai repository có thực sự dùng **cùng database transaction**?
- Nếu tạo Enrollment thất bại sau khi giữ ghế, chỗ đó được hoàn lại không?
- Nếu email đã gửi rồi transaction rollback, email có bị thu hồi không?
- Nếu hai người cùng thấy còn một chỗ, ai đảm bảo chỉ một yêu cầu thắng?
- Nếu database đã commit nhưng ứng dụng mất kết nối trước khi nhận phản hồi, retry có tạo trùng không?

**Quyết định về tính nguyên tử** là quyết định nghiệp vụ: *những kết quả nào phải cùng thành công hoặc cùng thất bại*. **Transaction của framework** là cơ chế kỹ thuật để thực hiện quyết định đó trong phạm vi hạ tầng có thể bảo đảm.

Annotation `@Transactional` không tự quyết định nghiệp vụ. Viết comment “phải nguyên tử” cũng không tự khiến database thực thi được cam kết.

Bài thuộc chương **Giao dịch** của module **Clean Architecture**. Mục tiêu là tách chính sách nghiệp vụ khỏi UI, cơ sở dữ liệu và framework theo **Dependency Rule**, giúp thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc mà không khóa chặt vào một công nghệ.

Sau bài, bạn có thể:

1. Mô tả atomicity bằng invariant và hậu điều kiện nghiệp vụ.
2. Chọn consistency boundary ở mức aggregate, use case và liên dịch vụ.
3. Thiết kế port `all-or-nothing` không phụ thuộc transaction manager.
4. Triển khai contract bằng DB transaction, constraint, lock và optimistic concurrency.
5. Phân biệt `flush`, `commit`, rollback, exception và bẫy proxy của framework.
6. Tách side effects với outbox, idempotency và workflow.
7. Kiểm chứng atomicity bằng unit, contract, integration và fault-injection tests.

Quy tắc đăng ký, sức chứa và các mã ID dưới đây là **giả định minh họa**, không phải chính sách mặc định của mọi hệ thống.

## 2. Atomicity là một cam kết kết quả, không phải một method

Một đặc tả nghiệp vụ có thể viết:

> Một yêu cầu **đăng ký thành công** phải đồng thời có đúng một Enrollment đã được commit và đúng một chỗ đã giữ. Nếu không thể bảo đảm cả hai, hệ thống không được trả `created`.

Đây là **hậu điều kiện**. Nó chưa chọn dùng `BEGIN/COMMIT`, `@Transactional`, một transactional gateway hay workflow nhiều bước.

| Điều phải đúng sau khi báo thành công | Đòi atomicity trong ví dụ? | Hợp đồng |
| --- | --- | --- |
| Enrollment mới tồn tại | Có | `created` chỉ sau commit |
| Reserved tăng đúng một và không vượt capacity | Có | Cùng consistency boundary |
| Không có hai Enrollment cho một student/offering | Có | Unique business key |
| Không có event cho transaction rollback | Có về tính đúng sự thật | Ghi outbox cùng transaction |
| Email đã đến hộp thư | Không bắt buộc | Workflow hậu commit/retry |
| Dashboard cập nhật số mới tức thời | Có thể không | Read projection eventual consistency |

Nếu doanh nghiệp nói “email gửi thành công mới tính là đăng ký thành công”, đó là **hợp đồng khác** và rất khó thực thi nguyên tử xuyên database và email provider. Phải làm rõ trạng thái trung gian và nghĩa “hoàn tất”, không chỉ thêm HTTP call gửi mail vào transaction.

**Câu hỏi nghiệp vụ:** Nếu B lỗi, A có được phép vẫn tồn tại?

**Câu hỏi kỹ thuật:** Thành phần nào có thể rollback A khi B lỗi, ở mức cô lập và độ bền nào?

Không trả lời câu hỏi thứ nhất chỉ bằng tên một annotation.

## 3. Atomicity, consistency, isolation và durability

ACID là bốn khái niệm liên quan nhưng không thay thế cho nhau:

| Tính chất | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Atomicity** | Một tập thay đổi cùng commit hoặc cùng rollback | Tạo Enrollment và giữ ghế |
| **Consistency** | Transaction giữ các invariant/constraint đã được định nghĩa | `0 ≤ reserved ≤ capacity` |
| **Isolation** | Các transaction đồng thời tương tác theo mức cô lập | Hai người không cùng được `created` cho chỗ cuối |
| **Durability** | Commit được xác nhận thì kết quả được lưu theo bảo đảm DB | Enrollment còn sau restart |

Một transaction nguyên tử **không tự khiến mọi quy tắc nghiệp vụ đúng**. Ví dụ nếu code không kiểm tra `reserved < capacity`, việc commit nguyên tử hai câu lệnh vẫn có thể đưa hệ thống sang trạng thái sai nếu constraint và isolation không đủ.

Tương tự, nếu sản phẩm cho phép đăng ký lại sau khi hủy, unique key vĩnh viễn trên `(student_id, offering_id)` có thể chống trùng **quá mức**. Framework không tự biết business key hợp lệ.

## 4. Chọn đơn vị nguyên tử bằng invariant

Trước khi viết SQL, hãy liệt kê các câu khẳng định phải đúng sau khi một thao tác được công bố hoàn tất.

| Quy tắc | Dữ liệu liên quan | Có chấp nhận sai tạm sau commit? |
| --- | --- | --- |
| Không vượt sức chứa | Offering.capacity/reserved | Không |
| Không có chỗ giữ mồ côi | Offering + Enrollment | Không trong ví dụ |
| Không tạo trùng | Các Enrollment cùng business key | Không |
| Chỉ phê duyệt Enrollment ở trạng thái cho phép | Một Enrollment | Không |
| Không phát `EnrollmentCreated` cho giao dịch rollback | Enrollment + outbox | Không |
| Email cập nhật | Dịch vụ thông báo | Có thể trễ |
| Dashboard phản ánh số đăng ký | Read model | Có thể trễ |

Ba loại consistency boundary phổ biến:

1. **Trong một aggregate:** `Enrollment.approveAt()` bảo vệ chuyển trạng thái; repository lưu với version.
2. **Xuyên hai aggregate cùng database:** giữ ghế + tạo Enrollment cần một transaction có guard hoặc transactional gateway.
3. **Xuyên nhiều dịch vụ/database:** một transaction cục bộ không đủ; cần đổi boundary hoặc workflow có trạng thái và compensation.

**Aggregate** là quyết định mô hình miền; **transaction** là cơ chế commit. DDD thường khuyên bắt đầu với transaction của một aggregate để giảm contention, nhưng không có luật cấm tuyệt đối một transaction chứa hai aggregate khi hậu điều kiện buộc phải như vậy.

## 5. Dependency Rule: yêu cầu nguyên tử nằm phía trong, cơ chế nằm phía ngoài

~~~mermaid
flowchart LR
    HTTP["REST/CLI Controller"] --> UC["PlaceEnrollment Use Case"]
    UC --> POLICY["CourseOffering Policy<br/>Domain"]
    UC --> PORT["EnrollmentPlacement Port"]
    AD["PostgresPlacementAdapter"] -.->|"implements"| PORT
    AD --> TX["DB Transaction<br/>Lock / SQL / Constraints"]
    TX --> DB[("PostgreSQL")]
    UC --> OUT["Application Result"]
    OUT --> PRES["Presenter"]
~~~

Chiều import:

- **Domain** nắm invariant, không import `TransactionManager`, `EntityManager` hoặc SQL.
- **Application** nắm use case, lời hứa nghiệp vụ và port.
- **Port** công bố hậu điều kiện, outcome, lỗi mà caller dựa vào.
- **Adapter** hiện thực bằng transaction, ORM/driver và DB constraints.
- **Composition root** chọn implementation và nối dependency.
- **Controller** map command/result, không tự quyết định “gộp transaction nào”.

**Ranh giới logic cần nguyên tử** là đòi hỏi application/domain. **Ranh giới vật lý transaction manager thực thi được** là năng lực hạ tầng. Chúng phải phù hợp; nếu không, cần sửa thiết kế, không che giấu bằng một interface.

## 6. Aggregate boundary khác transaction boundary

Ví dụ `CourseOffering` quản lý capacity và reserved; `Enrollment` quản lý trạng thái của một đăng ký.

~~~mermaid
flowchart TD
    UC["PlaceEnrollment"] --> Q{"Enrollment + ghế<br/>phải cùng commit?"}
    Q -->|"Không, có trạng thái chờ"| WF["PENDING_RESERVATION<br/>Workflow/event"]
    Q -->|"Có"| DB{"Cùng database<br/>và có transaction?"}
    DB -->|"Có"| AC["Transactional gateway<br/>hoặc Unit of Work"]
    DB -->|"Không"| DIST["Đổi consistency boundary<br/>hoặc saga/compensation"]
~~~

Mỗi aggregate có invariant riêng; một use case có thể cần nhiều aggregate. Một phương thức `save` của mỗi repository **tự commit** sẽ phá lời hứa atomicity ngay cả khi từng repository riêng lẻ đúng.

Ngược lại, ép toàn bộ hệ thống thành một aggregate khổng lồ để mọi thao tác cùng transaction có thể tạo contention và payload nặng. **Chọn kích thước aggregate theo invariant và vòng đời**, rồi chọn transaction mechanism theo consistency boundary thực tế.

## 7. Domain policy: quyết định giữ chỗ thuần dữ kiện

~~~typescript
// domain/offering-reservation.ts
export type OfferingStatus = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type OfferingFacts = Readonly<{
  status: OfferingStatus;
  capacity: number;
  reserved: number;
  closesAtMs: number;
}>;

export type ReservationDecision =
  | { kind: "allowed" }
  | {
      kind: "denied";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED" | "FULL";
    };

function nonnegativeInteger(raw: unknown): raw is number {
  return typeof raw === "number" &&
    Number.isSafeInteger(raw) &&
    raw >= 0;
}

export function evaluateReservation(
  facts: OfferingFacts,
  evaluatedAtMs: number
): ReservationDecision {
  if (
    !nonnegativeInteger(facts.capacity) ||
    !nonnegativeInteger(facts.reserved) ||
    facts.reserved > facts.capacity ||
    !nonnegativeInteger(facts.closesAtMs) ||
    !nonnegativeInteger(evaluatedAtMs)
  ) {
    throw new Error("INVALID_OFFERING_FACTS");
  }

  if (!["DRAFT", "PUBLISHED", "ARCHIVED"].includes(facts.status)) {
    throw new Error("INVALID_OFFERING_STATUS");
  }

  if (facts.status !== "PUBLISHED") {
    return { kind: "denied", reason: "NOT_PUBLISHED" };
  }

  // Quy ước minh họa: tại đúng deadline vẫn nhận.
  if (evaluatedAtMs > facts.closesAtMs) {
    return { kind: "denied", reason: "DEADLINE_PASSED" };
  }

  if (facts.reserved >= facts.capacity) {
    return { kind: "denied", reason: "FULL" };
  }

  return { kind: "allowed" };
}
~~~

Hàm không mở transaction, gọi `Date.now()` hoặc giành row lock. Domain chỉ nói **khi nào một snapshot hợp lệ có thể nhận đăng ký**.

Nhưng một phép kiểm tra trên snapshot chưa đủ ngăn race khi hai người cùng thấy chỗ cuối. Adapter phải **đọc và bảo vệ dữ liệu phù hợp trong lúc ghi**.

## 8. Port thể hiện hậu điều kiện all-or-nothing

~~~typescript
// application/ports/enrollment-placement.ts
export type PlaceEnrollmentInput = Readonly<{
  studentId: string;
  offeringId: string;
  proposedEnrollmentId: string;
  evaluatedAtMs: number;
}>;

export type PlaceEnrollmentOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "offering-not-found" }
  | {
      kind: "offering-unavailable";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED" | "FULL";
    };

export interface EnrollmentPlacement {
  /**
   * created: insert Enrollment + giữ đúng 1 ghế cùng commit.
   * already-enrolled: trả ID gốc, không cộng thêm reserved.
   * từ chối: không tạo Enrollment/không giữ chỗ.
   * lỗi kỹ thuật: không giả làm business result.
   * contract phải đúng dưới concurrent requests.
   */
  placeOnce(input: PlaceEnrollmentInput):
    Promise<PlaceEnrollmentOutcome>;
}
~~~

Contract này cho use case một thao tác **theo mục tiêu nghiệp vụ** thay vì buộc gọi hai phương thức `reserveSeat` rồi `insertEnrollment` có thể tự commit độc lập.

- `created` nghĩa là **đã commit**, không chỉ `INSERT` được đưa vào queue hoặc `flush` đã chạy.
- `already-enrolled` nghĩa là trả đúng Enrollment ID gốc, không giữ thêm chỗ.
- `offering-unavailable` nghĩa là không tạo bản ghi hay tăng counter.
- Timeout sau commit có thể cho **unknown commit outcome**, không được tự trả `offering-not-found`.
- Side effect email **không** thuộc atomic contract trừ khi nghiệp vụ xác định khác.

Port không nói database engine nào được chọn, nhưng mọi implementation phải giữ hậu điều kiện. Một adapter remote chỉ dùng `GET available` rồi `POST enroll` không tự tương đương nếu không có atomic/conditional primitive hoặc coordinator đủ tin cậy.

## 9. Use case không import transaction manager

~~~typescript
// application/use-cases/place-enrollment.ts
import type {
  EnrollmentPlacement,
  PlaceEnrollmentOutcome
} from "../ports/enrollment-placement";

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentIdSource {
  next(): string;
}

export type PlaceEnrollmentResult =
  | PlaceEnrollmentOutcome
  | { kind: "not-authorized" };

function validId(raw: unknown, prefix: string): raw is string {
  return typeof raw === "string" &&
    raw.startsWith(prefix) &&
    raw.length > prefix.length &&
    /^[a-z0-9-]+$/.test(raw);
}

export class PlaceEnrollment {
  constructor(
    private readonly placement: EnrollmentPlacement,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(input: {
    actorStudentId: string;
    studentId: string;
    offeringId: string;
  }): Promise<PlaceEnrollmentResult> {
    if (
      !validId(input.actorStudentId, "student-") ||
      !validId(input.studentId, "student-") ||
      !validId(input.offeringId, "offering-")
    ) {
      throw new Error("INVALID_COMMAND");
    }

    // Luồng tự đăng ký, không nhận thay người học khác.
    if (input.actorStudentId !== input.studentId) {
      return { kind: "not-authorized" };
    }

    return this.placement.placeOnce({
      studentId: input.studentId,
      offeringId: input.offeringId,
      proposedEnrollmentId: this.ids.next(),
      evaluatedAtMs: this.clock.nowMs()
    });
  }
}
~~~

Application chọn **mục tiêu**, kiểm actor và tiêm `Clock`/ID source để test deterministic. Nó không biết PostgreSQL, transaction manager hoặc HTTP.

Trong production, actor phải được xác thực ở inbound adapter, ID nên qua value object/validation runtime, có thể cần operation ID/idempotency key. Không lấy `actorStudentId` tự khai từ client rồi coi việc so chuỗi bằng nhau là authorization.

## 10. Consistency boundary cho adapter một database

Nếu Offering và Enrollment nằm chung PostgreSQL, adapter `placeOnce` cần:

1. Khóa hoặc cập nhật Offering có điều kiện chống tranh chấp chỗ.
2. Kiểm tra Enrollment theo business key để retry không tăng ghế lần nữa.
3. Đánh giá `evaluateReservation` trên facts vừa đọc và được bảo vệ.
4. Insert Enrollment mới dưới unique constraint.
5. Tăng reserved đúng một lần, kiểm row count và capacity.
6. Ghi outbox event nếu yêu cầu phát event bền vững.
7. Commit cả ba thay đổi hoặc rollback tất cả.

~~~text
[BEGIN]
    lock Offering
    check duplicate + policy
    INSERT Enrollment
    UPDATE Offering.reserved
    INSERT Outbox
[COMMIT]
    -> relay outbox -> broker -> email worker
~~~

Nếu `INSERT` chạy qua connection A auto-commit và `UPDATE` qua transaction connection B, một class tên `TransactionService` không biến chúng thành một atomic unit. **Mọi thao tác cần nguyên tử phải dùng cùng transaction thật**.

Không đưa HTTP gọi email vào transaction giữ row lock; HTTP side effect không rollback theo SQL và làm transaction kéo dài.

## 11. Database schema và thuật toán transaction

Schema minh họa:

~~~sql
CREATE TABLE course_offerings (
  offering_id TEXT PRIMARY KEY,
  publication_status TEXT NOT NULL
    CHECK (publication_status IN ('DRAFT', 'PUBLISHED', 'ARCHIVED')),
  capacity INTEGER NOT NULL CHECK (capacity >= 0),
  reserved INTEGER NOT NULL DEFAULT 0
    CHECK (reserved >= 0 AND reserved <= capacity),
  closes_at_ms BIGINT NOT NULL CHECK (closes_at_ms >= 0),
  version BIGINT NOT NULL DEFAULT 1 CHECK (version >= 1)
);

CREATE TABLE enrollments (
  enrollment_id TEXT PRIMARY KEY,
  offering_id TEXT NOT NULL
    REFERENCES course_offerings(offering_id),
  student_id TEXT NOT NULL,
  created_at_ms BIGINT NOT NULL,
  status TEXT NOT NULL DEFAULT 'PENDING',
  CONSTRAINT uq_student_offering UNIQUE (student_id, offering_id)
);

CREATE TABLE outbox_events (
  event_id TEXT PRIMARY KEY,
  aggregate_id TEXT NOT NULL,
  event_type TEXT NOT NULL,
  payload_json JSONB NOT NULL,
  created_at_ms BIGINT NOT NULL
);
~~~

Unique key ở trên dựa trên giả định một Enrollment cho mỗi student/offering trong vòng đời ví dụ. Nếu sản phẩm cho đăng ký lại sau hủy, business key cần điều chỉnh; transaction đúng kỹ thuật nhưng constraint sai **vẫn là sai nghiệp vụ**.

### Thuật toán ở mức pseudocode

~~~text
BEGIN TRANSACTION;

SELECT publication_status, capacity, reserved, closes_at_ms, version
FROM course_offerings
WHERE offering_id = :offeringId
FOR UPDATE;

-- Không có Offering -> ROLLBACK, offering-not-found.

SELECT enrollment_id
FROM enrollments
WHERE offering_id = :offeringId
  AND student_id = :studentId;

-- Đã có -> COMMIT, already-enrolled với ID cũ.
-- Không tăng counter, kể cả Offering vừa hết hạn.

-- evaluateReservation(facts, evaluatedAtMs)
-- denied -> ROLLBACK, offering-unavailable.

INSERT INTO enrollments (
  enrollment_id, offering_id, student_id, created_at_ms, status
)
VALUES (
  :enrollmentId, :offeringId, :studentId, :evaluatedAtMs, 'PENDING'
);

UPDATE course_offerings
SET reserved = reserved + 1,
    version = version + 1
WHERE offering_id = :offeringId
  AND reserved < capacity;

-- Phải kiểm tra rowCount = 1, nếu không ROLLBACK.

INSERT INTO outbox_events (...)
VALUES (...);

COMMIT;
-- Chỉ sau commit thành công mới được trả created.
~~~

Đây là **thuật toán** chứ không phải script SQL có thể chạy nguyên văn: các comment/`:namedParameters` và logic điều kiện phải được cài đặt trong adapter.

**Giới hạn cần biết:**

- `FOR UPDATE` khóa hàng Offering, không khóa mọi Enrollment liên quan. Mọi đường ghi phải cùng giữ invariant và unique constraint là hàng rào cuối.
- Nếu có luồng hủy đăng ký/nhả chỗ, nó cũng cần tuân thủ transaction/lock ordering.
- Deadlock hoặc serialization failure cần retry **cả transaction** với idempotency phù hợp.
- Khi commit thành công nhưng mất response, caller vẫn có thể retry; phải tìm bản gốc trước khi tăng reserved.

## 12. Isolation và concurrency: chỉ mở transaction chưa đủ

Giả sử capacity = 1, reserved = 0:

~~~text
T1: SELECT thấy còn 1 chỗ.
T2: SELECT cũng thấy còn 1 chỗ.
T1: INSERT Enrollment A; UPDATE reserved.
T2: INSERT Enrollment B; UPDATE reserved.
~~~

Nếu check capacity chỉ ở một SELECT không khóa và UPDATE không có guard, kết quả có thể sai tùy thuật toán/isolation/constraint. `READ COMMITTED` không tự chặn mọi check-then-act race.

| Cơ chế | Bảo vệ | Không tự giải quyết |
| --- | --- | --- |
| `SELECT ... FOR UPDATE` | Writer cùng khóa Offering được tuần tự hóa | Giữ lock lâu, deadlock, ngoài DB |
| `UPDATE ... WHERE reserved < capacity` | Kiểm tra và tăng counter atomically trên một hàng | Phải kiểm row count; kết hợp với INSERT |
| Optimistic version | Phát hiện update từ snapshot cũ | Cần retry/reload và thống nhất mọi write path |
| Unique constraint | Không trùng student/offering | Không tự chống oversell |
| Serializable isolation | Các lịch chạy phải tương thích mức bảo đảm của DB | Có thể abort, cần retry |
| Distributed lock | Hỗ trợ phối hợp trong một phạm vi | Không thay DB transaction/constraint khi lock mất |

Có thể dùng conditional UPDATE thay `FOR UPDATE` trong một thiết kế phù hợp; điều bắt buộc là **hậu điều kiện được test dưới concurrency**, không phải chọn đúng tên API.

Không hiểu “SERIALIZABLE” thành “mọi nghiệp vụ đều đúng và không thể lỗi”: DB còn có serialization failure; external API/email không nằm trong commit của DB.

## 13. Một persistence adapter thực thi contract bằng transaction

Ví dụ dưới dùng một interface database mỏng trong **infrastructure** để minh họa transaction client. Application/domain **không** phụ thuộc interface SQL này.

~~~typescript
// adapters/postgres/sql-support.ts
export type QueryResult<T> = Readonly<{
  rows: readonly T[];
  rowCount: number;
}>;

export interface SqlTransaction {
  query<T>(
    sql: string,
    parameters: readonly unknown[]
  ): Promise<QueryResult<T>>;
}

export interface SqlDatabase {
  /**
   * Callback hoàn tất -> COMMIT.
   * Callback throw -> ROLLBACK.
   * Promise chỉ resolve sau commit được driver xác nhận.
   */
  withTransaction<T>(
    work: (tx: SqlTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

**Quan trọng:** interface này chỉ là **hợp đồng yêu cầu adapter**; implementation thật phải sử dụng **một transaction connection** qua mọi `tx.query`, không tự commit từng statement và không trả Promise trước commit. Nếu `withTransaction` không đáp ứng semantics trên, mọi code phía trên đều có thể sai dù type-check vẫn qua.

### Đưa domain policy vào adapter mà không đảo chiều phụ thuộc

Trong mô hình gateway chuyên biệt, adapter gọi **hàm domain thuần** trên snapshot vừa lấy dưới lock. Đó là phụ thuộc từ **outer → inner**, phù hợp Dependency Rule. Domain không biết SQL.

~~~typescript
// adapters/postgres/postgres-enrollment-placement.ts
import {
  evaluateReservation,
  type OfferingFacts
} from "../../domain/offering-reservation";
import type {
  EnrollmentPlacement,
  PlaceEnrollmentInput,
  PlaceEnrollmentOutcome
} from "../../application/ports/enrollment-placement";
import type {
  SqlDatabase,
  SqlTransaction
} from "./sql-support";

type OfferingRow = Readonly<{
  publication_status: unknown;
  capacity: unknown;
  reserved: unknown;
  closes_at_ms: unknown;
}>;

type IdRow = Readonly<{ enrollment_id: unknown }>;

function dbInteger(raw: unknown): number {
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

function rowToFacts(row: OfferingRow): OfferingFacts {
  const status = row.publication_status;
  if (
    status !== "DRAFT" &&
    status !== "PUBLISHED" &&
    status !== "ARCHIVED"
  ) {
    throw new Error("INVALID_DB_OFFERING_STATUS");
  }
  return {
    status,
    capacity: dbInteger(row.capacity),
    reserved: dbInteger(row.reserved),
    closesAtMs: dbInteger(row.closes_at_ms)
  };
}

function requireId(raw: unknown): string {
  if (typeof raw !== "string" || raw.length === 0) {
    throw new Error("INVALID_DB_ID");
  }
  return raw;
}
~~~

Mapper ở đây phân biệt rõ **dữ liệu hỏng của DB** với một kết quả domain `FULL`. Không được chuyển enum lạ hoặc số ngoài vùng an toàn thành `offering-unavailable`, vì như vậy che lỗi dữ liệu.

### Thực thi phép ghi nguyên tử

~~~typescript
// adapters/postgres/postgres-enrollment-placement.ts (tiếp theo)
export class PostgresEnrollmentPlacement
  implements EnrollmentPlacement {

  constructor(private readonly db: SqlDatabase) {}

  async placeOnce(
    input: PlaceEnrollmentInput
  ): Promise<PlaceEnrollmentOutcome> {
    return this.db.withTransaction(async (tx) => {
      const found = await tx.query<OfferingRow>(
        "SELECT publication_status, capacity, reserved, closes_at_ms " +
        "FROM course_offerings WHERE offering_id = $1 FOR UPDATE",
        [input.offeringId]
      );

      if (!found.rows[0]) {
        return { kind: "offering-not-found" };
      }

      // Đọc lại business key trong cùng transaction sau row lock.
      const existing = await tx.query<IdRow>(
        "SELECT enrollment_id FROM enrollments " +
        "WHERE offering_id = $1 AND student_id = $2",
        [input.offeringId, input.studentId]
      );

      if (existing.rows[0]) {
        return {
          kind: "already-enrolled",
          enrollmentId: requireId(existing.rows[0].enrollment_id)
        };
      }

      const decision = evaluateReservation(
        rowToFacts(found.rows[0]),
        input.evaluatedAtMs
      );
      if (decision.kind === "denied") {
        return {
          kind: "offering-unavailable",
          reason: decision.reason
        };
      }

      // Một row INSERT vào cùng transaction.
      await tx.query(
        "INSERT INTO enrollments " +
        "(enrollment_id, offering_id, student_id, created_at_ms, status) " +
        "VALUES ($1, $2, $3, $4, 'PENDING')",
        [
          input.proposedEnrollmentId,
          input.offeringId,
          input.studentId,
          input.evaluatedAtMs
        ]
      );

      const update = await tx.query(
        "UPDATE course_offerings " +
        "SET reserved = reserved + 1, version = version + 1 " +
        "WHERE offering_id = $1 AND reserved < capacity",
        [input.offeringId]
      );

      if (update.rowCount !== 1) {
        // Thất bại hạ tầng/invariant: throw để rollback INSERT.
        throw new Error("RESERVATION_CONCURRENT_CONFLICT");
      }

      await tx.query(
        "INSERT INTO outbox_events " +
        "(event_id, aggregate_id, event_type, payload_json, created_at_ms) " +
        "VALUES ($1, $2, $3, $4::jsonb, $5)",
        [
          "evt-" + input.proposedEnrollmentId,
          input.proposedEnrollmentId,
          "EnrollmentCreated",
          JSON.stringify({
            enrollmentId: input.proposedEnrollmentId,
            studentId: input.studentId,
            offeringId: input.offeringId
          }),
          input.evaluatedAtMs
        ]
      );

      return {
        kind: "created",
        enrollmentId: input.proposedEnrollmentId
      };
    });
  }
}
~~~

`withTransaction` **commit trước khi trả từ `placeOnce`** theo hợp đồng. Trong callback, `return { kind: "created" }` chỉ là kết quả **dự kiến**; nếu commit sau callback thất bại, `withTransaction` phải reject chứ không trả `created`.

### Những phần một adapter production phải bổ sung

- Catch và phân loại deadlock/serialization/unique-violation theo **constraint cụ thể**, không coi mọi mã SQL là `already-enrolled`.
- Bảo đảm thứ tự khóa nhất quán cho tất cả đường ghi Enrollment/Offering, kể cả cancel/refund.
- Retry lại **toàn transaction** khi lỗi transient cho phép, không retry riêng lệnh cuối.
- Xử lý `unknown commit result` khi connection mất ngay lúc commit.
- Dùng operation ID ổn định hoặc business key để khôi phục an toàn.
- Nếu cần chặn collision giữa hai request có `proposedEnrollmentId` giống nhau nhưng business key khác, coi đó là lỗi sinh ID/integrity, không coi là duplicate nghiệp vụ.
- Nếu `evaluatedAtMs` chỉ là mốc đánh giá do application cung cấp, làm rõ nó có còn hợp lệ ở commit hay phải sử dụng thời gian DB.
- Xử lý outbox event ID với invariant rằng một Enrollment chỉ tạo đúng một event loại này, hoặc dùng nguồn ID riêng có constraint.

Code minh họa một implementation hợp đồng, **không phải một thư viện transaction có sẵn** và không tự bao phủ mọi failure mode của PostgreSQL.

## 14. Hai cách đặt transaction boundary trong kiến trúc

Có hai cách thường hợp lý và có thể cùng tồn tại ở những use case khác nhau.

### Cách A — Transactional gateway sở hữu nguyên tử

`EnrollmentPlacement.placeOnce` như phần trước:

- Use case gọi một port biểu diễn **một kết quả nghiệp vụ**.
- Adapter bên ngoài mở/commit transaction và hiện thực các SQL.
- Lõi không phải biết callback transaction.
- Tốt khi hành động xuyên aggregate có hậu điều kiện rõ và có một cơ chế nhất quán ở hạ tầng.

**Đánh đổi:** nếu lạm dụng gateway cho mọi logic, adapter có thể biến thành “use case thứ hai” chứa nhiều policy nghiệp vụ. Cần chỉ dùng mapper, domain functions và guard nhất quán theo một contract, không sao chép policy khác biệt.

### Cách B — Application sở hữu transaction scope qua port

Khi use case cần điều phối một số repository trong cùng DB và muốn kiểm soát rõ ranh giới giao dịch, có thể dùng **Unit of Work / TransactionRunner port**:

~~~typescript
// application/ports/enrollment-unit-of-work.ts
export interface OfferingTxRepository {
  loadForUpdate(id: string): Promise<OfferingFacts | null>;
  reserveOne(id: string): Promise<void>;
}

export interface EnrollmentTxRepository {
  findByBusinessKey(
    studentId: string,
    offeringId: string
  ): Promise<string | null>;

  insert(input: {
    enrollmentId: string;
    studentId: string;
    offeringId: string;
    createdAtMs: number;
  }): Promise<void>;
}

export type EnrollmentTransaction = Readonly<{
  offerings: OfferingTxRepository;
  enrollments: EnrollmentTxRepository;
  events: {
    recordCreated(input: {
      enrollmentId: string;
      studentId: string;
      offeringId: string;
    }): Promise<void>;
  };
}>;

export interface EnrollmentUnitOfWork {
  run<T>(
    work: (tx: EnrollmentTransaction) => Promise<T>
  ): Promise<T>;
}
~~~

Tất cả repositories trong callback **phải được ràng buộc vào cùng transaction connection**, không mỗi repository tự `BEGIN/COMMIT`. Unit of Work implementation ở hạ tầng, application chỉ biết giao diện.

### Không để use case truyền framework object

~~~typescript
// Phá Dependency Rule khi ở application:
async execute(
  manager: EntityManager,
  prismaTx: Prisma.TransactionClient
) {
  // ...
}
~~~

Nếu các kiểu `EntityManager` hoặc `Prisma.TransactionClient` đi vào application, implementation chi phối boundary. Port có thể có callback/unit-of-work thuần types như ví dụ, nhưng phải đo xem abstraction ấy có thật sự cần cho use case không.

### Một lời cảnh báo về context propagation

Nếu implementation `TransactionRunner` dùng thread-local, context-local hoặc async-local storage để truyền connection, cần chứng minh các lời gọi repository chạy **trong cùng context**. Gọi callback rồi “fire-and-forget” một Promise không await có thể thoát khỏi transaction; không được dùng work bất đồng bộ chạy sau callback để ghi cùng commit.

## 15. Framework decorator cho transaction: giữ annotation ở vòng ngoài

Trong hệ Spring, có thể tạo một **transactional decorator** là Spring-managed bean. Nó bao use case không phụ thuộc Spring, để controller chỉ thấy kết quả sau khi transaction boundary hoàn tất.

~~~java
// adapter/bootstrap/TransactionalApproveEnrollment.java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransactionalApproveEnrollment {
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

Các lớp `ApproveEnrollment`, `ApproveEnrollmentCommand` và `ApproveEnrollmentResult` trong snippet là **abstractions minh họa từ application**, không phải API có sẵn của Spring. Composition root nối use case, repository adapter và decorator.

**Điểm chính:** ở cấu hình Spring proxy thông dụng, transaction interceptor sẽ bắt đầu transaction khi gọi qua proxy, chạy method, commit trước khi lời gọi proxy trả kết quả thành công. Nếu commit thất bại sau khi `useCase.execute` trả về `approved`, caller **không được** nhận response thành công. Transaction exception phải được giải quyết tại boundary.

### Mô hình luồng thực thi

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant TX as Spring Proxy / Tx Interceptor
    participant U as Use Case
    participant R as Repository Adapter
    participant DB as Database
    C->>TX: execute(command)
    TX->>DB: BEGIN
    TX->>U: execute(command)
    U->>R: load / save
    R->>DB: SQL / flush
    R-->>U: Expected result
    U-->>TX: Approved (tentative)
    TX->>DB: COMMIT
    DB-->>TX: Commit success
    TX-->>C: Approved
~~~

Nếu commit throw, bước cuối **không** xảy ra như đã vẽ. Đây là khác biệt giữa “method use case trả result nội bộ” và “cả transaction được xác nhận”.

### Một số ràng buộc vận hành

- Repositories phải tham gia **cùng transaction manager/datasource**; nếu gọi tới database khác không tham gia cùng giao dịch, annotation không tạo atomicity xuyên chúng.
- Decorator không nên gửi email trong method đang giữ transaction.
- Nếu use case cần phân biệt business rejection, hãy tránh thực hiện ghi rồi trả một outcome từ chối mà không rollback.
- Với background worker/asynchronous call, phải kiểm tra transaction context được mở ở đúng thread/coroutine và kết thúc đúng phạm vi.

## 16. Spring @Transactional không đồng nghĩa “mọi method trong class đều atomic”

### Bẫy self-invocation

~~~java
@Service
public class EnrollmentJob {
    public void handle() {
        // Gọi trên chính this; thường không đi qua proxy Spring.
        this.applyOne();
    }

    @Transactional
    public void applyOne() {
        // Có thể không được mở transaction bởi annotation này
        // khi gọi từ handle() cùng instance.
    }
}
~~~

Với Spring ở **proxy mode**, tự gọi method trong cùng object không đi qua proxy interceptor; transaction annotation trên `applyOne` có thể không được áp dụng trong đường gọi đó. Dùng một bean decorator khác, gọi qua Spring proxy, hoặc transaction runner được thiết kế rõ ràng. Nếu dùng weaving thay vì proxy, semantics có thể khác; không khái quát mọi Spring deployment là giống nhau.

### Bẫy khác

| Tình huống | Vì sao nguy hiểm? | Hướng xử lý |
| --- | --- | --- |
| Method private được đánh dấu `@Transactional` | Proxy thông thường không intercept như kỳ vọng | Đặt boundary tại phương thức/bean được gọi qua proxy |
| Class được tạo bằng `new` ngoài container | Không phải managed proxy | Lắp dependency qua composition root/DI |
| Self-invocation trong cùng bean | Không đi qua proxy | Gọi qua bean/decorator khác |
| Công việc `@Async` chạy ở thread khác | Transaction thread-bound không tự lan | Mở transaction riêng cho công việc async |
| Method gọi HTTP API trong transaction | Giữ lock lâu; HTTP không rollback | Outbox/workflow, không bao remote call vào DB transaction |
| Nhiều datasource/transaction manager | Một annotation chỉ điều khiển phạm vi được cấu hình | Chọn boundary thật, không đoán cross-database atomicity |
| `readOnly = true` | Hint/tối ưu tùy DB/provider, không là quyền chống ghi tuyệt đối | Tách query/write và DB permissions |

Đừng kết luận một operation “đã có transaction” chỉ vì code nhìn thấy annotation. **Test runtime bằng transaction instrumentation, commit/rollback và dữ liệu đọc từ connection mới.**

## 17. Propagation: REQUIRES_NEW có thể phá atomicity đã quyết định

Một transaction hiện tại có thể gọi method transaction khác. Propagation của Spring quyết định cách các scope tương tác.

| Propagation | Ý nghĩa thông dụng | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| `REQUIRED` | Tham gia transaction hiện có hoặc tạo mới | Inner failure có thể đánh dấu rollback-only cho cả transaction |
| `REQUIRES_NEW` | Tạm dừng outer, mở transaction độc lập | Inner commit vẫn tồn tại nếu outer rollback |
| `MANDATORY` | Bắt buộc đã có transaction | Lỗi nếu gọi ngoài boundary |
| `SUPPORTS` | Dùng transaction nếu có, nếu không chạy không transaction | Atomicity khác nhau tùy caller |
| `NOT_SUPPORTED` | Chạy ngoài transaction hiện tại | Viết giữa workflow có thể tự commit |
| `NESTED` | Dùng savepoint khi transaction manager hỗ trợ | Không phải distributed nested transaction; có hạn chế hỗ trợ |

### Ví dụ phá hậu điều kiện

~~~java
@Transactional
public void placeEnrollment(Command command) {
    enrollmentRepository.insert(command);
    auditService.writeAuditRequiresNew(command); // Commit độc lập.
    reservationRepository.reserveOne(command);
    // Nếu reserveOne lỗi, transaction chính rollback,
    // audit đã commit trong REQUIRES_NEW vẫn tồn tại.
}
~~~

Nếu `audit` chỉ là log kỹ thuật có thể tồn tại dù nghiệp vụ thất bại, điều đó có thể đúng. Nếu `audit` mang nghĩa “Enrollment đã tạo thành công”, commit độc lập trước khi main transaction hoàn tất là sai.

**Một annotation không tốt hoặc xấu tự thân.** Sai hay đúng phụ thuộc **hậu điều kiện được công bố**. Khi nghiệp vụ cần một commit duy nhất, không dùng `REQUIRES_NEW` cho dữ kiện thuộc cùng atomic set.

### Rollback-only và UnexpectedRollbackException

Nếu một `REQUIRED` inner scope đánh dấu transaction rollback-only, outer method có thể bắt exception rồi trả “thành công”. Nhưng transaction manager sẽ không commit như mong muốn; Spring có thể ném `UnexpectedRollbackException` khi outer cố commit.

Không che lỗi bằng `catch` và giả định commit vẫn diễn ra. Lỗi xảy ra ở **boundary transaction**, có thể sau khi use case nội bộ đã tạo result.

## 18. Exception và rollback rules phải được hiểu rõ

Trong cấu hình Spring `@Transactional` thông dụng, rollback mặc định cho `RuntimeException` và `Error`; một **checked exception** có thể **không** dẫn tới rollback nếu không cấu hình rollback rule phù hợp.

~~~java
@Transactional(rollbackFor = Exception.class)
public void placeEnrollment(PlaceCommand command)
    throws EnrollmentPersistenceException {

    reserveSeat(command.offeringId());
    insertEnrollment(command);

    // Nếu ném checked EnrollmentPersistenceException,
    // rollbackFor bảo vệ transaction như đã định nghĩa.
}
~~~

Đoạn trên minh họa một checked exception do dự án tự định nghĩa; không có sẵn trong JDK/Spring.

### Không nuốt lỗi sau khi ghi một phần

~~~java
// Anti-pattern: exception bị nuốt, outer transaction có thể commit.
@Transactional
public PlacementResult place(PlaceCommand command) {
    insertEnrollment(command);

    try {
        reserveSeat(command.offeringId());
    } catch (Exception ignored) {
        return PlacementResult.rejected(); // Nguy hiểm.
    }

    return PlacementResult.created();
}
~~~

Nếu `reserveSeat` thất bại sau khi `insertEnrollment` đã được ORM ghi/định lịch, việc trả `rejected` mà không rollback có thể commit bản ghi mồ côi. Ngoài ra một số lỗi database có thể đã khiến transaction thành rollback-only, và thao tác tiếp tục trên persistence context đó không còn an toàn.

Cách phù hợp:

- Kiểm tra mọi **business rejection trước ghi** khi có thể.
- Nếu thất bại xuất hiện sau khi đã viết một phần của atomic set, **throw lỗi dẫn tới rollback** hoặc dùng Unit of Work có cơ chế abort rõ.
- Phân loại business conflict/technical failure sau khi rollback đã được thực hiện.
- Không gửi response `created` trước khi transaction manager xác nhận commit.

### Result union không tự rollback

Một use case dùng `return { kind: "conflict" }` thay vì throw hoàn toàn có thể đúng nếu **chưa có ghi nào**. Nhưng nếu đã ghi trước đó, transaction runner cần một cơ chế `abort` hoặc use case phải ném một lỗi được boundary chuyển về result **sau khi rollback**. Tránh hiểu “không throw” là “chắc không ghi”.

## 19. Flush, SQL execution và commit là ba mốc khác nhau

Đặc biệt với JPA/Hibernate, `persist`, setter và `save` thường thay đổi **persistence context**; SQL có thể phát sau đó khi flush hoặc sớm hơn do cơ chế tạo ID/provider. `flush` gửi đồng bộ thay đổi nhưng **chưa commit**.

~~~mermaid
sequenceDiagram
    participant U as Use Case
    participant ORM as ORM / Persistence Context
    participant DB as Database
    U->>ORM: change managed entity
    Note over ORM: Dirty / queued operations
    U->>ORM: flush or automatic flush
    ORM->>DB: INSERT / UPDATE / DELETE
    DB-->>ORM: SQL accepted in transaction
    U->>DB: COMMIT
    DB-->>U: Commit confirmed
~~~

Tùy flush mode, query, ID generation và driver, SQL có thể xuất hiện ở thời điểm khác. Không nói “mọi `save` thực thi SQL ngay” hoặc “không bao giờ có SQL trước `flush()`”.

| Mốc | Có thể kết luận | Chưa thể kết luận |
| --- | --- | --- |
| Domain method thành công | Invariant trên object đã được kiểm tra | DB đã đổi |
| Managed entity dirty | ORM thấy trạng thái mới cần đồng bộ | SQL đã chạy |
| `flush` thành công | SQL tương ứng đã được DB chấp nhận trong transaction | Commit chắc chắn thành công |
| Commit thành công | Atomic set được xác nhận theo DB transaction | Email/broker đã nhận |
| HTTP 201 đã gửi | Client có thể đã nhận “created” | Không tự là bằng chứng DB đã commit nếu controller gửi quá sớm |

Deferred constraints hoặc serialization failure có thể khiến **commit thất bại sau một lần flush thành công**. Vì vậy không publish event ngoài DB ở `@PostUpdate` hay ngay sau `flush` nếu event phải nói về một sự thật đã commit.

## 20. Optimistic concurrency và pessimistic locking

Đối với một aggregate có version, optimistic concurrency thường dùng:

~~~sql
UPDATE enrollments
SET status = 'ACTIVE',
    version = version + 1
WHERE enrollment_id = $1
  AND version = $2
  AND status = 'PENDING'
RETURNING enrollment_id, version;
~~~

Nếu hai quản trị viên cùng đọc version 4:

~~~text
T1: loaded PENDING version=4.
T2: loaded PENDING version=4.
T1: UPDATE ... WHERE version=4 -> saved, version=5.
T2: UPDATE ... WHERE version=4 -> 0 rows -> conflict.
~~~

**Use case phải tải lại và áp dụng domain guard** nếu muốn retry. Không chỉ nâng expectedVersion từ 4 thành 5 để vượt concurrency check.

Với reservation/capacity, row lock hoặc conditional update thường phù hợp. Những cơ chế này không tự giải quyết side effects ngoài DB; không dùng DB lock để cố “khóa” một HTTP API không tham gia cùng transaction.

### Lock ordering và throughput

Nếu workflow A khóa Offering rồi Enrollment còn workflow B khóa Enrollment rồi Offering, deadlock có thể xuất hiện. Chốt thứ tự khóa cho các writer, dùng timeout/retry thích hợp và giữ transaction ngắn.

Một Offering có nhiều request đồng thời có thể trở thành **hot row**. Đó là đánh đổi cần đo; những tối ưu như phân bucket sức chứa phải được test giữ invariant, không chấp nhận oversell để lấy throughput.

## 21. Idempotency và unknown commit outcome

Một failure khó nhất:

~~~text
T1: PlaceEnrollment tạo Enrollment + giữ ghế.
T2: DB COMMIT đã thực hiện thành công.
T3: Kết nối chết trước khi ứng dụng nhận ACK COMMIT.
T4: Client thấy timeout và retry.
~~~

Adapter **không có đủ thông tin** để kết luận transaction thất bại hay thành công nếu lỗi kết nối xảy ra quanh commit. Trả “chưa tạo” là có thể sai.

### Ba cơ chế dễ bị lẫn

| Cơ chế | Khóa | Bảo vệ |
| --- | --- | --- |
| Business uniqueness | `studentId + offeringId` | Không có hai Enrollment theo quy tắc minh họa |
| Operation idempotency | `operationId` + actor + payload fingerprint | Retry một command không lặp hiệu ứng/kết quả |
| Optimistic version | `aggregateId + version` | Không ghi đè snapshot đã cũ |

Khi retry, `placeOnce` cần **kiểm tra bản gốc theo business key trước khi tăng ghế**. Nếu hợp đồng yêu cầu trả **đúng kết quả của command ban đầu**, kể cả các command bị từ chối, cần một operation/result ledger bền vững.

### Idempotency không tự giải quyết email

Unique constraint có thể chặn Enrollment trùng, nhưng nếu code gửi email mỗi lần `already-enrolled`, người học vẫn nhận nhiều email. Với outbox, chỉ ghi event `EnrollmentCreated` trong transaction thực sự **tạo mới** và consumer dedupe theo event ID.

### Thận trọng với request ID do client tạo

Nếu cùng `operationId` được dùng với hai payload khác nhau, hệ thống phải phát hiện mismatch thay vì trả kết quả cũ một cách âm thầm. Operation key phải có scope theo actor/tenant phù hợp và thời gian lưu theo nghĩa vụ nghiệp vụ.

## 22. Transactional outbox nối hai hệ thống không có transaction chung

Giả sử `EnrollmentCreated` cần được gửi tới message broker sau khi đăng ký commit. Hai bước:

~~~typescript
await placement.placeOnce(command); // database commit
await broker.publish({ type: "EnrollmentCreated" });
~~~

không phải một transaction nguyên tử. Nếu process crash sau commit nhưng trước publish, sự kiện có thể mất. Nếu publish trước commit, sự kiện có thể nói về Enrollment chưa tồn tại vì rollback.

### Outbox: ghi dự định phát event cùng transaction

~~~mermaid
sequenceDiagram
    participant U as Use Case
    participant A as Placement Adapter
    participant DB as DB Transaction
    participant R as Outbox Relay
    participant B as Message Broker
    participant C as Event Consumer

    U->>A: placeOnce
    A->>DB: INSERT Enrollment + UPDATE seats + INSERT outbox
    DB-->>A: COMMIT
    A-->>U: created
    R->>DB: Load unpublished events
    R->>B: Publish EnrollmentCreated
    B-->>C: At-least-once delivery
    C->>C: Deduplicate eventId
~~~

**Outbox giữ tính đúng sự thật của event** vì nó chỉ được lưu khi cùng business transaction commit. Nó **không** tự bảo đảm broker hoặc consumer xử lý event chính xác một lần; relay có thể publish lặp và consumer phải idempotent.

### Những điều outbox phải công bố

- Khi một Enrollment đã tồn tại, request lặp không tạo event mới.
- `eventId` ổn định để dedupe.
- Relay có trạng thái phát/claim và xử lý retry, failure và delivery lặp.
- Consumer được phép xử lý bất đồng bộ; email không nằm trong atomic success contract của đăng ký.

Không phải lúc nào event cũng cần outbox: nếu thông báo không quan trọng và mất một event được chấp nhận, có thể chọn cơ chế đơn giản hơn. Quyết định ấy phải là **một đánh đổi đã được chấp thuận**, không là hậu quả tình cờ của framework.

## 23. Nhiều database và dịch vụ: @Transactional không tạo distributed atomicity

Giả sử SchedulingService giữ ghế trong database A, EnrollmentService tạo bản ghi trong database B. Code tại EnrollmentService:

~~~typescript
await schedulingApi.reserveSeat(offeringId);
await localEnrollmentRepository.insert(enrollment);
~~~

dù `localEnrollmentRepository` có transaction, thao tác `schedulingApi.reserveSeat` **không thuộc transaction local**. Nếu chèn Enrollment lỗi, SchedulingService có thể vẫn giữ ghế.

### Không tuyên bố atomicity xuyên HTTP

~~~mermaid
flowchart LR
    U["PlaceEnrollment"] --> S["SchedulingService<br/>DB A"]
    U --> E["EnrollmentService<br/>DB B"]
    S -.->|"không có local DB transaction chung"| E
~~~

Có các hướng xử lý:

1. **Đặt lại consistency boundary:** chuyển những dữ liệu cần commit cùng nhau về một dịch vụ/database có thể điều phối atomicity phù hợp.
2. **Saga/process manager:** mô hình hóa `PENDING_RESERVATION → CONFIRMED/REJECTED` và compensation.
3. **Thay hợp đồng thành eventual consistency:** API trả `accepted-for-processing` thay vì tuyên bố `created` ngay lập tức.
4. **Distributed transaction/XA/2PC:** chỉ khi hệ hạ tầng thật sự hỗ trợ và đội chấp nhận chi phí phức tạp/availability; không mặc định là giải pháp cho mọi microservices.

### Compensation không phải rollback

Khi một service đã giữ chỗ, sau đó việc tạo Enrollment lỗi, lệnh `releaseSeat` là một **tác dụng nghiệp vụ mới**, có thể thất bại và phải retry. Nó không có tính nguyên tử tự nhiên như SQL rollback. Thời gian giữa reserve và release là một trạng thái trung gian cần được thiết kế.

## 24. Workflow eventual consistency phải có trạng thái thật

Một workflow đặt chỗ phân tán có thể có các trạng thái:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING_RESERVATION: Request accepted
    PENDING_RESERVATION --> CONFIRMED: Seat reserved + enrollment recorded
    PENDING_RESERVATION --> REJECTED: No seat / invalid
    PENDING_RESERVATION --> RETRYING: Timeout / unknown outcome
    RETRYING --> PENDING_RESERVATION: Verify + retry idempotently
    CONFIRMED --> [*]
    REJECTED --> [*]
~~~

Hợp đồng lúc này có thể tách `accepted` khỏi `confirmed`, với operation ID và endpoint/notification theo dõi.

**Không được đổi adapter database transaction sang queue-based workflow nhưng vẫn trả `created` ngay sau khi enqueue** nếu trước đây `created` nghĩa đã commit Enrollment + ghế. Đó là vi phạm hậu điều kiện mà caller dựa vào.

### Phạm vi nhất quán phải được nói rõ

| Tình huống | Có một DB transaction đủ không? | Lựa chọn |
| --- | --- | --- |
| Một Enrollment aggregate trong một DB | Thường đủ với guard/version | Repository transaction |
| Enrollment + Offering cùng một DB | Có nếu transaction/constraint đúng | Transactional gateway/Unit of Work |
| DB + message broker | Không có local transaction chung | Outbox và idempotent relay |
| DB A + DB B độc lập | Không | Saga/restructure, hoặc distributed tx thật nếu hỗ trợ |
| DB + email API | Không | Hậu commit notification/compensation |
| DB + filesystem ngoài transaction | Không | Workflow/cleanup/idempotency |

## 25. Thời điểm áp dụng chính sách và độ dài transaction

Một mốc thời gian thường bị bỏ qua: request được gửi trước deadline nhưng xử lý sau deadline. Domain policy phải chọn rõ xét theo:

- **Thời điểm gửi command** đã được xác minh.
- **Thời điểm use case bắt đầu xử lý** qua `Clock`.
- **Thời điểm transaction bảo vệ và commit thay đổi**.

Trong ví dụ `PlaceEnrollment` truyền `evaluatedAtMs` từ application và adapter đánh giá theo đó. Nếu nghiệp vụ yêu cầu “chỗ phải được giữ **trước deadline tại commit**”, adapter cần kiểm lại theo một nguồn thời gian tin cậy trong transaction; không mặc định timestamp do client khai là sự thật.

### Transaction ngắn vừa đủ

Một transaction giữ row lock Offering trong lúc:

- gọi payment API chậm,
- tải file từ cloud storage,
- gửi email,
- hoặc chờ một queue worker,

có thể tăng lock contention, deadlock và timeout. Không mở transaction “bao toàn bộ request” chỉ để cảm thấy an toàn. Đặt các tác dụng không rollback được vào workflow/outbox, và giữ transaction trên dữ liệu **cần commit cùng nhau**.

**Quan điểm thực dụng:** quyết định atomicity là phần **cố định theo nghiệp vụ**; chi tiết timing, lock, isolation, retry và transaction propagation có thể thay đổi theo hạ tầng nhưng vẫn phải giữ cùng cam kết.

## 26. Viết quyết định tính nguyên tử thành một hợp đồng có thể review

Trước khi chọn framework annotation, hãy viết **decision record** ngắn cho use case. Ví dụ:

### ADR — Đăng ký đợt mở lớp

**Bối cảnh:** `Enrollment` và `CourseOffering` được lưu trong một PostgreSQL database. Một lượt đăng ký được nhận tương ứng với một ghế.

**Cam kết nghiệp vụ:**

- `created` chỉ xuất hiện khi Enrollment mới, một ghế mới và outbox event đã **commit cùng nhau**.
- `already-enrolled` trả Enrollment ID gốc, không giữ thêm ghế.
- `offering-unavailable` không tạo Enrollment, không thay counter.
- Đồng thời hai người tranh một chỗ chỉ một người được `created`.
- Lỗi hạ tầng hoặc kết quả commit chưa rõ **không được** chuyển thành từ chối nghiệp vụ chắc chắn.
- Email không thuộc bộ thay đổi nguyên tử; consumer sẽ xử lý event sau commit.

**Quyết định cơ chế:** một transaction của một database, khóa/cập nhật Offering có điều kiện, unique constraint trên business key, insert Enrollment và outbox trong cùng transaction.

**Giới hạn:** không có atomicity xuyên email/broker; nếu tách Offering sang database khác, phải xem xét lại boundary hoặc đổi workflow thành trạng thái chờ.

**Kiểm chứng:** contract tests trên port, integration tests với nhiều connection, rollback/fault-injection tests và đo SQL/commit.

### Hai bản hợp đồng trông giống nhau nhưng khác nghĩa

| Hợp đồng A | Hợp đồng B |
| --- | --- |
| `created` = transaction đã commit Enrollment + ghế | `accepted` = message đã được ghi nhận để xử lý |
| Retry trả ID gốc nếu đã tạo | Retry trả operation ID để theo dõi |
| Cần consistency mạnh | Có thể xử lý eventually |
| Một DB transaction có thể phù hợp | Workflow/queue và trạng thái bền |
| Caller có thể hiển thị “đã có chỗ” | Caller chỉ nên hiển thị “đang xử lý” |

Đổi từ A sang B **không phải chỉ là đổi adapter** nếu UI và quy trình đang dựa vào hậu điều kiện A. Đây là thay đổi hợp đồng nghiệp vụ, phải được thảo luận và test.

## 27. Domain unit tests: xác minh chính sách, không giả lập DB transaction

Hàm `evaluateReservation` có thể được kiểm tra thuần mà không chạy PostgreSQL hay Spring:

~~~typescript
// tests/domain/offering-reservation.test.ts
import { strict as assert } from "node:assert";
import { evaluateReservation } from
  "../../domain/offering-reservation";

const open = {
  status: "PUBLISHED" as const,
  capacity: 1,
  reserved: 0,
  closesAtMs: 2000
};

assert.deepEqual(
  evaluateReservation(open, 1000),
  { kind: "allowed" }
);

assert.deepEqual(
  evaluateReservation(
    { ...open, reserved: 1 }, 1000
  ),
  { kind: "denied", reason: "FULL" }
);

assert.deepEqual(
  evaluateReservation(open, 2001),
  { kind: "denied", reason: "DEADLINE_PASSED" }
);

assert.deepEqual(
  evaluateReservation(
    { ...open, status: "DRAFT" }, 1000
  ),
  { kind: "denied", reason: "NOT_PUBLISHED" }
);

assert.throws(() => evaluateReservation(
  { ...open, reserved: 2 }, 1000
));
~~~

Các test cần bổ sung: capacity bằng 0, reserved âm, timestamp sai, thời điểm đúng deadline, enum lạ, giá trị không phải số nguyên an toàn.

**Domain unit test chỉ chứng minh** logic đánh giá một snapshot. Nó **không thể** chứng minh hai request cùng đọc snapshot có được serialize đúng hay transaction có rollback.

## 28. Use case unit tests: bảo vệ điều phối và trust boundary

Dùng một fake port thực hiện contract qua các kết quả giả để kiểm tra `PlaceEnrollment` độc lập framework.

~~~typescript
// tests/application/place-enrollment.test.ts
import { strict as assert } from "node:assert";
import { PlaceEnrollment } from
  "../../application/use-cases/place-enrollment";
import type {
  EnrollmentPlacement
} from "../../application/ports/enrollment-placement";

let received: unknown = null;
let invoked = 0;

const placement: EnrollmentPlacement = {
  async placeOnce(input) {
    invoked += 1;
    received = input;
    return {
      kind: "created",
      enrollmentId: input.proposedEnrollmentId
    };
  }
};

const useCase = new PlaceEnrollment(
  placement,
  { nowMs: () => 1000 },
  { next: () => "enr-42" }
);

const allowed = await useCase.execute({
  actorStudentId: "student-7",
  studentId: "student-7",
  offeringId: "offering-9"
});

assert.deepEqual(allowed, {
  kind: "created",
  enrollmentId: "enr-42"
});
assert.deepEqual(received, {
  studentId: "student-7",
  offeringId: "offering-9",
  proposedEnrollmentId: "enr-42",
  evaluatedAtMs: 1000
});

const denied = await useCase.execute({
  actorStudentId: "student-7",
  studentId: "student-8",
  offeringId: "offering-9"
});

assert.deepEqual(denied, { kind: "not-authorized" });
assert.equal(invoked, 1);
~~~

Fake test chứng minh use case không gọi gateway khi actor/student khác nhau. Nhưng nếu HTTP controller lấy `actorStudentId` trực tiếp từ body, **cả hai ID có thể bị giả mạo**; test controller phải chứng minh actor đến từ middleware/session đã xác thực.

### Không dùng fake để “chứng minh transaction”

Fake `placeOnce` trả `created` không thực hiện commit. Vì vậy kết quả unit test chỉ chứng minh use case điều phối đúng qua một port có contract; phần bảo đảm atomicity thực tế được kiểm tra bằng **contract/integration tests** của adapter.

## 29. Shared contract suite cho mọi EnrollmentPlacement adapter

Một bộ **port contract tests** giúp mọi implementation giữ đúng semantics về kết quả, idempotency và state.

### Fixture cần có

~~~typescript
// tests/contracts/enrollment-placement.contract.ts
import { describe, it, beforeEach, afterEach } from "node:test";
import { strict as assert } from "node:assert";
import type {
  EnrollmentPlacement
} from "../../application/ports/enrollment-placement";

type Fixture = Readonly<{
  gateway: EnrollmentPlacement;

  seedOffering(input: {
    offeringId: string;
    status: "DRAFT" | "PUBLISHED" | "ARCHIVED";
    capacity: number;
    reserved: number;
    closesAtMs: number;
  }): Promise<void>;

  readState(offeringId: string): Promise<{
    reserved: number;
    enrollmentIds: readonly string[];
    outboxCount: number;
  }>;

  dispose(): Promise<void>;
}>;

export function placementContract(
  name: string,
  createFixture: () => Promise<Fixture>
): void {
  describe(name, () => {
    let fixture: Fixture;

    beforeEach(async () => {
      fixture = await createFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    // Các bài kiểm thử bên dưới thuộc describe này.
  });
}
~~~

Cần tạo `createFixture` cho in-memory adapter (nếu có) và PostgreSQL adapter. Mỗi test dùng database/schema sandbox độc lập, không chạy thao tác phá dữ liệu trên production.

### Tạo một Enrollment và retry

~~~typescript
it("created commit Enrollment và đúng một ghế", async () => {
  await fixture.seedOffering({
    offeringId: "offering-9",
    status: "PUBLISHED",
    capacity: 2,
    reserved: 0,
    closesAtMs: 2000
  });

  const first = await fixture.gateway.placeOnce({
    studentId: "student-7",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-42",
    evaluatedAtMs: 1000
  });

  assert.deepEqual(first, {
    kind: "created",
    enrollmentId: "enr-42"
  });

  const again = await fixture.gateway.placeOnce({
    studentId: "student-7",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-43",
    evaluatedAtMs: 3000 // Dù Offering đã hết hạn.
  });

  assert.deepEqual(again, {
    kind: "already-enrolled",
    enrollmentId: "enr-42"
  });

  const state = await fixture.readState("offering-9");
  assert.equal(state.reserved, 1);
  assert.deepEqual(state.enrollmentIds, ["enr-42"]);
  assert.equal(state.outboxCount, 1);
});
~~~

Test này bảo vệ điều kiện **business uniqueness**, không lặp counter và không tạo hai sự kiện cho cùng lượt.

### Từ chối do capacity

~~~typescript
it("offering full không để lại side effect", async () => {
  await fixture.seedOffering({
    offeringId: "offering-9",
    status: "PUBLISHED",
    capacity: 0,
    reserved: 0,
    closesAtMs: 2000
  });

  const result = await fixture.gateway.placeOnce({
    studentId: "student-8",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-50",
    evaluatedAtMs: 1000
  });

  assert.deepEqual(result, {
    kind: "offering-unavailable",
    reason: "FULL"
  });

  const state = await fixture.readState("offering-9");
  assert.equal(state.reserved, 0);
  assert.deepEqual(state.enrollmentIds, []);
  assert.equal(state.outboxCount, 0);
});
~~~

Cần bổ sung các tình huống Offering `DRAFT`, hết hạn, không tồn tại, cùng business key từ nhiều actor/trình điều khiển và primary-ID collision.

**Giải thích fixture:** dùng `capacity = 0, reserved = 0` để kiểm tra FULL mà không phải tạo một Enrollment giả hoặc tạo trạng thái counter thiếu bản ghi tương ứng. Để thử tình huống lớp có sức chứa lớn nhưng đã đầy, fixture nên seed cả các Enrollment đã commit tương ứng với counter. Bài kiểm thử trên chỉ xác nhận outcome FULL và không có tác dụng ghi của **yêu cầu mới**.

## 30. Integration test hai connection tranh chỗ cuối

Một in-memory fake có thể tuần tự hóa mọi thao tác trong một process. Muốn chứng minh database **giữ atomicity xuyên connection/process**, dùng PostgreSQL thật hoặc môi trường tương đương.

### Kịch bản

1. Seed Offering `capacity=1`, `reserved=0`.
2. Mở **hai connection độc lập**.
3. Cùng lúc gửi yêu cầu của hai student khác nhau.
4. Chờ cả hai giao dịch kết thúc.
5. Đọc database từ **connection mới**, kiểm invariant.

~~~typescript
// Pseudocode integration test (fixture DB phải triển khai thật).
const results = await Promise.all([
  gatewayOnConnectionA.placeOnce({
    studentId: "student-1",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-101",
    evaluatedAtMs: 1000
  }),
  gatewayOnConnectionB.placeOnce({
    studentId: "student-2",
    offeringId: "offering-9",
    proposedEnrollmentId: "enr-102",
    evaluatedAtMs: 1000
  })
]);

assert.equal(
  results.filter(r => r.kind === "created").length,
  1
);

// Kết quả còn lại theo hợp đồng ví dụ là FULL.
assert.equal(
  results.filter(
    r => r.kind === "offering-unavailable" &&
         r.reason === "FULL"
  ).length,
  1
);

// Verify bằng một DB connection tách biệt sau commit:
const state = await inspectCommittedState("offering-9");
assert.equal(state.reserved, 1);
assert.equal(state.enrollmentCount, 1);
assert.equal(state.outboxCount, 1);
~~~

Đây là pseudocode minh họa; `gatewayOnConnectionA`, `gatewayOnConnectionB` và `inspectCommittedState` phải được cài trong test fixture thật. Nếu adapter dưới test trả conflict/serialization error thay vì FULL khi có contention, contract phải quy định retry hoặc outcome rõ; không khẳng định mọi DB sẽ trả cùng mã mà không có retry policy.

### Một phép thử không đủ

`Promise.all` chỉ làm hai async calls có thể chồng lắp; nó **không chứng minh** chạy song song đúng thời điểm race. Test mạnh hơn dùng barrier/instrumentation ở nơi read/lock thích hợp để gây tranh chấp có kiểm soát, hoặc chạy stress test nhiều lượt có tính ngẫu nhiên. Dù thế, kiểm tra **committed DB state** vẫn là tiêu chí quan trọng nhất.

### Điều phải quan sát

- Một người thắng, một người không được ghi.
- `reserved <= capacity` sau commit.
- Mỗi Enrollment được tạo có một ghế.
- Business key unique.
- Outbox chỉ có event của Enrollment thực sự được tạo.
- Không có transaction treo, lock timeout không kiểm soát hoặc deadlock vô hạn.

## 31. Fault injection: rollback toàn bộ và unknown commit

### Trường hợp A — Lỗi sau khi INSERT Enrollment, trước UPDATE Offering

Cố ý ném lỗi trong transaction ở điểm sau INSERT, trước khi tăng counter:

~~~text
BEGIN;
LOCK Offering;
INSERT Enrollment;
THROW InjectedFailure;
ROLLBACK;
~~~

Khi transaction kết thúc, dùng connection khác kiểm tra:

~~~text
Enrollment mới       = không tồn tại
Offering.reserved    = không tăng
Outbox của Enrollment = không tồn tại
~~~

Nếu vẫn còn Enrollment, implementation có thể đã dùng **auto-commit/connection khác** hoặc nuốt lỗi khiến transaction commit một phần.

### Trường hợp B — Lỗi sau UPDATE Offering, trước INSERT outbox

~~~text
BEGIN;
INSERT Enrollment;
UPDATE Offering.reserved;
THROW InjectedFailure;
ROLLBACK;
~~~

Không được còn một Enrollment đã ghi, counter tăng hoặc event mồ côi. Nếu outbox là một phần hậu điều kiện, cả ba phải commit/rollback cùng nhau.

### Trường hợp C — SQL flush thành công, commit thất bại

Với JPA/Hibernate, có thể flush SQL rồi transaction thất bại ở commit do constraint deferred/serialization. Ứng dụng không được trả `created` chỉ vì `entityManager.flush()` đã return.

### Trường hợp D — Commit thành công nhưng phản hồi mất

1. Cho transaction commit thành công.
2. Giả lập connection drop trước khi caller nhận ACK.
3. Caller retry với cùng student/offering và operation ID nếu có.
4. Kiểm tra chỉ một Enrollment, một ghế và một outbox event.
5. Nếu caller cần kết quả gốc của command, dùng operation/result ledger để trả đúng lịch sử.

**Không được dùng lỗi timeout để suy đoán transaction chắc chắn đã rollback.**

### Thử một exception bị nuốt trong Spring

~~~java
@Transactional
public PlacementResult handle(Command command) {
    insertEnrollment(command);

    try {
        reserveSeat(command.offeringId());
    } catch (Exception ex) {
        // Sai: không có quyết định rollback đáng tin cậy.
        return PlacementResult.rejected();
    }

    return PlacementResult.created();
}
~~~

Test phải chứng minh trường hợp `reserveSeat` lỗi **không commit Enrollment**. Nếu code thực tế trả `rejected` và để transaction commit, nó đã vi phạm hậu điều kiện.

## 32. Kiểm thử transaction của Spring: annotation có chạy thật không?

Trong Spring, có nhiều lý do annotation không phát huy tác dụng: bean được `new` ngoài container, self-invocation không qua proxy, method private, transaction manager không đúng datasource, công việc async chạy ở thread khác.

### Integration test dùng commit/rollback thật

Kịch bản:

~~~java
// Pseudocode: dùng Spring application context,
// repository/database test được cô lập.

@Autowired TransactionalPlacementService service;
@Autowired JdbcTemplate jdbc;

@Test
void rollsBackAllWritesWhenSecondStepFails() {
    givenOfferingWithOneSeat();
    service.setFailurePointForTest("AFTER_ENROLLMENT_INSERT");

    assertThrows(
        InjectedPersistenceFailure.class,
        () -> service.place(
            new PlaceCommand("student-7", "offering-9")
        )
    );

    // Query bằng connection/transaction mới, không chỉ
    // nhìn managed entity trong persistence context cũ.
    assertEquals(0, countNewEnrollments());
    assertEquals(0, readReservedSeats());
    assertEquals(0, countOutboxEvents());
}
~~~

Đây là **sketch**, các helper/fixture không phải API Spring có sẵn; nên dùng fault injection dependency có kiểm soát thay vì đặt một flag mutable trên singleton production service. Test phải chạy qua **Spring proxy thực** và query dữ liệu đã commit bằng context độc lập.

### Cảnh báo về rollback test mặc định

Nhiều Spring test kiểu `@DataJpaTest` chạy trong transaction và tự rollback cuối test. Một test thấy dữ liệu bị rollback ở cấp test **chưa chứng minh method production có transaction boundary đúng**. Cần test gọi qua bean/proxy thật, kiểm tra commit thành công ở happy path và rollback đúng ở failure path bằng transaction/connection độc lập.

### Test propagation

Cố ý tạo tình huống `REQUIRES_NEW` ở một inner service và outer rollback:

- Nếu inner data được phép bền khi outer lỗi, test phải chứng minh nó vẫn tồn tại.
- Nếu business contract yêu cầu **cùng rollback**, test phải chứng minh inner dùng cùng scope; `REQUIRES_NEW` sẽ làm bài test này thất bại.

Test không chỉ xác nhận annotation hiện diện; phải xác nhận **kết quả ở DB** sau commit/rollback.

## 33. Kiến trúc và composition root: nơi đặt cơ chế

Đối với thiết kế gateway một database, composition root tạo use case với port được hiện thực bằng PostgreSQL:

~~~typescript
// bootstrap/build-enrollment-app.ts (phác họa)
import { PlaceEnrollment } from
  "../application/use-cases/place-enrollment";
import { PostgresEnrollmentPlacement } from
  "../adapters/postgres/postgres-enrollment-placement";
import type { SqlDatabase } from
  "../adapters/postgres/sql-support";

export function buildEnrollmentApp(
  db: SqlDatabase,
  clock: { nowMs(): number },
  idSource: { next(): string }
) {
  const placement = new PostgresEnrollmentPlacement(db);
  const placeEnrollment = new PlaceEnrollment(
    placement,
    clock,
    idSource
  );

  return { placeEnrollment };
}
~~~

Composition root biết cả adapter và use case, đúng trách nhiệm. Đối với Spring, bean configuration/proxy cũng là phần của composition root hoặc adapter/bootstrap.

### Cạnh phụ thuộc nên được kiểm tra

~~~text
domain           -> (không phụ thuộc framework)
application      -> domain + port interfaces
adapters/postgres -> application port + domain + DB library
bootstrap        -> application + adapter implementations
controller       -> application input port / use case
~~~

Những import cần chặn:

~~~typescript
// SAI khi ở application:
import { PrismaClient } from "@prisma/client";

// SAI khi ở domain:
import { TransactionManager } from "some-orm";

// SAI khi ở use case:
import { PostgresEnrollmentPlacement } from
  "../../adapters/postgres/postgres-enrollment-placement";
~~~

Một architecture test/import lint rule có thể phát hiện dependency đi ngược vòng. Nó không chứng minh DB atomicity, nhưng ngăn thay đổi framework làm domain/application phụ thuộc hạ tầng.

### Cùng contract, hai triển khai khác nhau

Một in-memory adapter rất hữu ích cho unit tests và demo, nhưng không tự bảo đảm nhất quán **xuyên nhiều process**. Đừng dùng nó thay PostgreSQL trong production chỉ vì cùng `implements EnrollmentPlacement`. Contract tests phải kiểm cả **bảo đảm vận hành mà nghiệp vụ cần**.

## 34. Anti-pattern: nhầm cơ chế transaction với quyết định nghiệp vụ

| Anti-pattern | Vấn đề | Cách sửa |
| --- | --- | --- |
| “Có `@Transactional` là chắc atomic” | Scope/connection/propagation có thể không đúng | Viết hậu điều kiện + integration test |
| Domain import `TransactionManager` | Sai Dependency Rule | Port/gateway/Unit of Work ở phía tiêu thụ |
| Use case gọi hai repository tự commit | Có thể ghi nửa chừng | Cùng transaction hoặc gateway nguyên tử |
| Gửi email trong DB transaction | HTTP không rollback; giữ lock lâu | Outbox và hậu commit worker |
| Trả `created` ngay sau `flush` | Commit vẫn có thể fail | Result chỉ sau transaction boundary thành công |
| Catch exception sau khi đã ghi rồi trả rejected | Outer có thể commit ghi một phần | Abort/rollback rồi map outcome |
| `REQUIRES_NEW` cho bước phải rollback cùng | Inner commit độc lập | Cùng transaction hoặc đổi hợp đồng |
| Self-invocation gọi method `@Transactional` | Không qua proxy ở Spring proxy mode | Transactional decorator/bean riêng |
| `@Async` và trông chờ transaction của caller | Transaction context có thể không lan thread | Transaction riêng tại worker |
| Đọc capacity ngoài lock rồi ghi | Race/oversell | Lock hoặc conditional update + constraint |
| Chỉ dùng unique constraint cho capacity | Unique không chống counter vượt | Capacity guard nguyên tử |
| Retry riêng lệnh INSERT sau deadlock | Có thể không cùng transaction | Retry cả unit có idempotency |
| Coi timeout sau commit là rollback | Tạo trùng hoặc báo sai | Unknown outcome + business/operation key |
| Dùng inbox/outbox rồi tuyên bố exactly-once | Broker/consumer vẫn redeliver | Idempotent consumers |
| Đổi DB gateway sang enqueue nhưng vẫn trả created | Thay đổi semantics success | Outcome accepted/pending rõ ràng |
| `readOnly=true` được coi là quyền cấm ghi tuyệt đối | Thường là hint/tối ưu | DB permissions, read-only boundary, test |
| Cố bao transaction local quanh HTTP service khác | Không tạo distributed atomicity | Saga/restructure/dependency contract |
| Unit test mock xanh nên cho rằng DB đúng | Không test locking/rollback | Integration/concurrency tests |
| Transaction quá rộng chứa mọi truy vấn/email | Lock contention, timeout | Chỉ giữ tập atomic tối thiểu |
| Không ghi rõ isolation và lock ordering | Deadlock, serialization/retry khó kiểm soát | ADR + đo/test |
| Không test rollback sau exception bị nuốt | Có thể commit nửa chừng | Fault injection qua proxy thật |

**Framework không phải kẻ thù.** `@Transactional`, `TransactionTemplate`, EntityManager và SQL transaction đều hữu ích. Vấn đề chỉ xảy ra khi đặt cơ chế thành **nguồn định nghĩa chính sách** mà không viết và kiểm chứng hợp đồng.

## 35. Quy trình refactor từ transaction annotation rải rác

Một hệ thống cũ có thể có nhiều `@Transactional`, mỗi repository tự gọi `save`, và controller điều phối thêm email. Thay vì di chuyển annotation tùy ý, hãy refactor theo trình tự:

1. **Viết lại hành động nghiệp vụ:** một người học đăng ký, được nhận đúng một chỗ, không trùng.
2. **Chốt outcome và invariant:** created, already-enrolled, full, not-found, technical failure, unknown commit.
3. **Khoanh vùng strong consistency:** Enrollment + counter + outbox có phải commit cùng nhau không?
4. **Xác nhận deployment/database topology:** một datasource, nhiều datasource hay HTTP service khác?
5. **Định nghĩa port theo mục tiêu:** `placeOnce` all-or-nothing hoặc Unit of Work có semantics rõ.
6. **Tách domain policy:** kiểm trạng thái Offering, deadline, capacity bằng domain object/hàm thuần.
7. **Giữ application độc lập ORM:** inject port và Clock/ID source; không import transaction manager.
8. **Đưa transaction thật vào adapter/decorator:** một connection, commit/rollback đúng.
9. **Bảo vệ concurrency:** unique constraint, lock/conditional update, version guard nếu cần.
10. **Xác định rollback rules:** checked/unchecked exception, catch/swallow, rollback-only, propagation.
11. **Rút ngắn transaction:** bỏ email/API call khỏi vùng giữ lock.
12. **Ghi outbox khi cần:** message được phát sau commit qua relay idempotent.
13. **Thiết kế retry/unknown result:** business key và operation ID rõ ràng.
14. **Tạo test từng tầng:** domain, use case, shared contract, database integration, concurrency và fault injection.
15. **Đo hành vi hiện tại và mới:** transaction boundaries, SQL, locks, deadlocks, rollback rate.
16. **Loại bỏ đường ghi cũ:** không để controller khác bypass cùng invariant.

Không nhất thiết tạo framework transaction abstraction cho mọi project nhỏ. Nếu một gateway đã diễn đạt atomicity và có implementation rõ, thêm một lớp `TransactionRunner` ở application chỉ để có nhiều interface có thể làm phức tạp không cần thiết.

## 36. Bài tập và lời giải gợi ý

### Bài 1 — Hai repository trong hai commit

Use case gọi `reserveSeat()` rồi `insertEnrollment()`, mỗi method có `@Transactional` riêng với `REQUIRES_NEW`. Bước hai fail. Có đáp ứng `created iff Enrollment + seat` không?

**Gợi ý:** Không. Bước một đã commit độc lập. Cần một transaction chung hoặc thay đổi workflow/hậu điều kiện.

### Bài 2 — Không có annotation nhưng atomic

Gateway dùng `db.withTransaction(...)`, trong callback update counter và insert Enrollment; Promise chỉ resolve sau commit. Có thể đạt atomicity không dù không có `@Transactional`?

**Gợi ý:** Có, nếu implementation thực sự sử dụng một DB transaction với constraint/locking và rollback, commit đúng. Annotation không bắt buộc.

### Bài 3 — Hai request tranh chỗ cuối

Capacity=1, hai request đồng thời cùng SELECT thấy reserved=0 rồi UPDATE không có guard. Vì sao mỗi method được bọc transaction vẫn có thể sai?

**Gợi ý:** Atomicity của từng request không tự bảo đảm isolation/guard đúng. Dùng row lock hoặc conditional update, test với nhiều connection.

### Bài 4 — Catch exception rồi trả rejected

Method đã insert Enrollment, sau đó reserveSeat ném checked exception; code catch rồi return `rejected`. Điều gì cần chứng minh?

**Gợi ý:** Toàn transaction phải rollback; nếu không, Enrollment mồ côi sẽ commit. Chọn abort/rollback rule rõ, không nuốt lỗi.

### Bài 5 — @Transactional self-invocation

Spring bean gọi `this.place()` từ method khác trong cùng class; `place()` có `@Transactional`. Có chắc proxy mở transaction không?

**Gợi ý:** Không trong proxy mode thông dụng. Đưa boundary vào bean/decorator được gọi qua proxy hoặc dùng cơ chế transaction phù hợp và test thực tế.

### Bài 6 — REQUIRES_NEW cho outbox

Main transaction tạo Enrollment, method outbox `REQUIRES_NEW` commit event trước; main transaction rollback.

**Gợi ý:** Event sai sự thật đã commit riêng. Ghi outbox trong cùng business transaction, relay chỉ sau commit.

### Bài 7 — Flush rồi email

Code gọi `entityManager.flush()` rồi gửi email, sau đó commit thất bại. Có rollback email không?

**Gợi ý:** Không. Flush không phải commit; dùng outbox/hậu giao dịch cho notification.

### Bài 8 — Không rõ kết quả commit

DB commit thành công nhưng driver mất kết nối trước ACK. Client retry.

**Gợi ý:** Không tự khẳng định thất bại. Tra theo business key/idempotency ledger để nhận đúng bản gốc, không giữ thêm ghế.

### Bài 9 — Đổi sang queue adapter

Adapter mới chỉ enqueue message nhưng vẫn trả `created`, trong khi API trước đây đảm bảo Enrollment đã có chỗ và commit.

**Gợi ý:** Đó là thay đổi contract. Nếu queue asynchronous, trả `accepted-for-processing` và công bố trạng thái pending/confirmed.

### Bài 10 — Transaction qua hai services

Spring transaction ở EnrollmentService gọi REST tới SchedulingService và ghi DB local. Có thể rollback reservation ở SchedulingService bằng local rollback không?

**Gợi ý:** Không. Cần thiết kế lại consistency boundary hoặc workflow/compensation; local transaction không quản lý remote DB.

### Bài 11 — Unit test fake luôn thành công

Test `PlaceEnrollment` với fake port trả `created` đều xanh. Nhóm tuyên bố “không bao giờ oversell”.

**Gợi ý:** Fake không kiểm DB isolation. Phải dùng integration test với hai connection và đọc committed state.

### Bài 12 — Contract tự mâu thuẫn

Business yêu cầu “đã đăng ký là có ghế chắc chắn”, nhưng architecture chỉ hỗ trợ delayed reservation qua queue. Giải quyết thế nào?

**Gợi ý:** Hoặc đổi topology/boundary để bảo đảm strong consistency, hoặc thỏa thuận lại contract với trạng thái chờ. Không che khác biệt bằng một annotation.

## 37. Checklist trước khi kết luận “transaction này đúng”

- **Atomicity là yêu cầu nào?** Tập dữ liệu nào phải commit/rollback cùng nhau?
- **Khi trả thành công, cam kết gì?** Đã commit hay chỉ enqueue/accepted?
- **Ranh giới aggregate và transaction?** Một root, nhiều roots hay nhiều dịch vụ?
- **Port có nói rõ semantics?** Created, duplicate, denied, conflict và technical failure?
- **Một DB/transaction thật?** Tất cả write paths dùng cùng connection/scope?
- **Isolation và guard đủ?** Lock, conditional update, unique constraint, version?
- **Có hot row/deadlock không?** Thứ tự khóa và timeout/retry được định nghĩa?
- **Domain độc lập framework?** Không import transaction manager/ORM trong domain?
- **Use case có bị đưa SQL vào không?** Ranh giới application/adapter đúng Dependency Rule?
- **Spring proxy đúng?** Không self-invocation/bean tạo thủ công/private method?
- **Propagation đúng?** Không dùng `REQUIRES_NEW` khi phải rollback chung?
- **Rollback rules đúng?** Checked exceptions, caught errors và rollback-only?
- **Flush khác commit?** Không trả success hoặc publish event trước commit?
- **Side effect ngoài DB?** Email, broker, HTTP API được tách thành workflow/outbox?
- **Unknown commit outcome?** Có idempotent retry/operation result recovery?
- **Business uniqueness đúng?** Business key phản ánh quy tắc đăng ký lại, hủy, tenant?
- **Clock semantics?** Deadline xét theo nguồn thời gian nào và tại thời điểm nào?
- **Distributed boundary?** Có lời hứa atomicity vượt năng lực local transaction không?
- **Test domain/application?** Policy và actor được bảo vệ độc lập hạ tầng?
- **Test DB thật?** Concurrent connections, rollback, commit, fault injection, side effects?
- **Contract test adapter?** Đổi cơ chế mà use case vẫn thấy cùng hậu điều kiện?
- **Operational readiness?** Metrics retry, deadlock, transaction duration, outbox backlog?

**Một quyết định transaction tốt được viết bằng cam kết có thể kiểm chứng, không chỉ bằng công nghệ đang được sử dụng.**

## 38. Tổng kết

**Quyết định về tính nguyên tử** trả lời câu hỏi: *những thay đổi nào cấu thành một kết quả nghiệp vụ duy nhất và phải thành công hoặc thất bại cùng nhau?* **Cơ chế transaction của framework** trả lời: *hạ tầng có thể bảo đảm cam kết đó bằng DB transaction, lock, isolation, rollback, commit và retry ra sao?*

Trong Clean Architecture, hãy:

1. Đặt **invariant, hậu điều kiện và nghĩa của outcome** ở domain/application.
2. Biểu diễn nhu cầu all-or-nothing bằng **port hoặc Unit of Work contract** độc lập SQL/ORM.
3. Hiện thực transaction thật ở adapter/decorator và nối qua composition root, tuân thủ **Dependency Rule**.
4. Kiểm tra **concurrency, uniqueness và rollback** bằng integration tests trên hạ tầng thực.
5. Tách các tác dụng không thể rollback cùng DB thành **outbox/workflow/idempotency**.
6. Khi hạ tầng không thể bảo đảm atomicity xuyên dịch vụ, **thay consistency boundary hoặc công bố hợp đồng eventual consistency**, không báo `created` sớm.

Framework là công cụ thực thi, **không phải nguồn chân lý cho chính sách nghiệp vụ**. Khi hai trách nhiệm được phân biệt, hệ thống có thể đổi database, ORM, transaction manager hoặc hình thức triển khai mà vẫn giữ những kết quả quan trọng nhất đối với người dùng.
