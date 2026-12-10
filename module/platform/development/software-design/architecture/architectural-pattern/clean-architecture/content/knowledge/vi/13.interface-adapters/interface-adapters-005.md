# Thiết kế adapter có thể thay thế mà vẫn giữ nguyên hợp đồng port

## 1. Đổi adapter mà không phải viết lại nghiệp vụ

Một hệ thống học tập ban đầu lưu đăng ký khóa học trong bộ nhớ để phát triển nhanh. Khi triển khai, đội ngũ chuyển sang PostgreSQL; sau đó một số chức năng có thể phải lấy dữ liệu từ dịch vụ nội bộ qua HTTP. Nếu mỗi lần đổi nguồn dữ liệu đều phải sửa `SubmitEnrollment`, `ApproveEnrollment` và các quy tắc miền, kiến trúc đã để hạ tầng chi phối chính sách nghiệp vụ.

Trong **Clean Architecture**, use case nói điều nó **cần** thông qua một **port**; adapter thực hiện nhu cầu đó bằng cơ chế cụ thể. Tuy nhiên, tạo hai class cùng `implements EnrollmentStore` chưa đủ để khẳng định chúng thay thế được nhau. Chúng còn phải giữ:

- Cùng **ngữ nghĩa** của từng thao tác và giá trị trả về.
- Cùng quy tắc **không tạo trùng** khi nhiều yêu cầu đồng thời.
- Cùng cách diễn đạt **không tìm thấy** và **xung đột phiên bản**.
- Cùng cam kết về trạng thái đã lưu, dữ liệu hợp lệ và giới hạn mutation.
- Cùng **tiền điều kiện**, **hậu điều kiện** và những lỗi mà caller được quyền dựa vào.
- Cùng ranh giới về **tính nhất quán** cần thiết cho nghiệp vụ, dù cơ chế bên dưới khác nhau.

Bài này thuộc chương **Interface Adapter** của module Clean Architecture: tách chính sách nghiệp vụ khỏi giao diện, database và framework theo **Dependency Rule**. Trọng tâm không phải cách tạo thật nhiều interface, mà là **thiết kế một port rõ ràng và kiểm chứng các adapter thực hiện đúng cùng hợp đồng**.

Sau bài học, người học có thể:

1. Phân biệt inbound adapter, outbound adapter, port và composition root.
2. Viết hợp đồng port bằng ngôn ngữ nghiệp vụ thay vì sao chép API của ORM/SDK.
3. Phân tích khả năng thay thế về hành vi theo tinh thần **Liskov Substitution Principle (LSP)**.
4. Thiết kế hai implementation in-memory và PostgreSQL cho cùng một port.
5. Sử dụng bộ **contract tests** chung để phát hiện vi phạm hành vi.
6. Nhận diện nơi cần transaction, unique constraint, optimistic locking và idempotency.
7. Xử lý DTO, mapping, lỗi hạ tầng và observability mà không kéo framework vào domain.
8. Tái cấu trúc một lớp phụ thuộc database thành các adapter thay thế được.

Các chính sách ví dụ về đăng ký khóa học trong bài là **giả định để học**, cần xác minh với nghiệp vụ thực tế trước khi đưa vào sản phẩm.

## 2. Port và adapter: ranh giới thay vì một lớp trừu tượng hình thức

**Port** là một hợp đồng mà vùng bên trong sở hữu để tương tác qua ranh giới kiến trúc. **Adapter** là thành phần ở vòng ngoài hiểu giao thức/hạ tầng thực tế và chuyển nó sang/ra hợp đồng đó.

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Inbound adapter"] --> UC["ApproveEnrollment<br/>Use case"]
    CLI["CLI Adapter"] --> UC
    UC --> DOMAIN["Enrollment<br/>Domain entity"]
    UC --> PORT["EnrollmentStore<br/>Outbound port"]
    MEM["InMemoryEnrollmentStore"] -.->|"implements"| PORT
    PG["PostgresEnrollmentStore"] -.->|"implements"| PORT
    PG --> DB[("PostgreSQL")]
    MEM --> RAM[("In-memory Map")]
~~~

Sơ đồ có hai ý khác nhau:

- **Luồng gọi ở runtime:** controller gọi use case; use case gọi port; implementation được chọn chạy công việc.
- **Chiều phụ thuộc mã nguồn:** application import **interface port**, adapter import **interface và domain types** để hiện thực. Use case không import class PostgreSQL.

Adapter không phải nơi mặc định chứa **quy tắc nghiệp vụ mới**. Nó có thể kiểm tra dữ liệu để giữ hợp đồng, nhưng không được tự quyết định những chính sách khác với miền.

### Hai loại adapter thường gặp

| Loại | Chức năng | Ví dụ |
| --- | --- | --- |
| **Inbound / driving adapter** | Chuyển một tác nhân bên ngoài thành lời gọi use case | REST controller, CLI command, GraphQL resolver, queue consumer |
| **Outbound / driven adapter** | Hiện thực khả năng mà use case yêu cầu qua port | PostgreSQL repository, HTTP client, email gateway, clock provider |

Một ứng dụng có thể đổi HTTP controller sang CLI trong khi giữ nguyên input command/result. Nó cũng có thể đổi persistence adapter trong khi giữ nguyên outbound port. Hai hướng thay thế này độc lập nhưng cùng dựa trên **hợp đồng có nghĩa**.

## 3. “Thay thế được” phải hiểu về hành vi, không chỉ chữ ký

Hai implementation đều khai báo:

~~~typescript
interface EnrollmentStore {
  findById(id: string): Promise<LoadedEnrollment | null>;
  createOnce(entity: Enrollment): Promise<CreateOutcome>;
  approveIfVersionMatches(
    input: ApproveEnrollmentWrite
  ): Promise<ApproveOutcome>;
}
~~~

TypeScript có thể xác nhận sự tương thích về **kiểu phương thức**. Nhưng compiler không chứng minh được:

- `createOnce` có thực sự chống trùng trong hai request đồng thời không?
- `already-exists` có trả lại bản ghi trước đó hay một bản ghi được tạo lén?
- `approveIfVersionMatches` có kiểm tra phiên bản một cách nguyên tử không?
- `findById` có trả entity đã qua kiểm tra invariant hay object ORM chưa xác minh?
- Lỗi timeout có bị adapter trả thành `not-found` không?
- Một lời gọi ghi thất bại có để lại trạng thái cập nhật một phần không?

Theo tinh thần **LSP**, caller có thể dùng implementation khác mà không phải viết lại giả định đúng đắn của nó. Điều đó đòi hỏi không làm chặt thêm tiền điều kiện bất ngờ, không làm yếu hậu điều kiện và không đổi ý nghĩa lỗi một cách ngầm định.

### Ba mức tương thích

| Mức | Câu hỏi | Công cụ kiểm chứng |
| --- | --- | --- |
| **Hình dạng** | Cùng method, tham số và kiểu trả về? | Compiler, interface |
| **Hành vi** | Cùng outcome và invariant khi nhận cùng tình huống? | Contract tests, unit tests |
| **Bảo đảm vận hành** | Đúng khi nhiều request, timeout, retry và hỏng hạ tầng? | Integration, concurrency, fault-injection tests |

Một adapter in-memory có thể tương đương về hành vi trong **một process**, nhưng không tự có độ bền qua restart hay tính nguyên tử xuyên nhiều process. Nếu port đòi các bảo đảm đó, hoặc phải mở rộng implementation cho đủ, hoặc phải ghi rõ **giới hạn môi trường** và không dùng adapter ấy cho production.

## 4. Xuất phát từ nghiệp vụ để định nghĩa hợp đồng

Trong ví dụ đăng ký khóa học, giả sử chính sách đã được xác nhận:

- Một cặp `studentId + courseId` chỉ được có **một** đăng ký trong vòng đời hiện tại.
- Đăng ký mới có trạng thái `PENDING`.
- Chỉ trạng thái `PENDING` mới được phê duyệt sang `ACTIVE`.
- Bản đăng ký có ID riêng, không đổi qua các lần cập nhật.
- Khi nhiều actor cùng cập nhật, chỉ một thay đổi trên cùng phiên bản được chấp nhận.
- Đăng ký không bị xóa vật lý trong phạm vi ví dụ, giúp giải thích rõ trường hợp tạo trùng.

**Đây là chính sách minh họa**, không phải quy tắc luôn đúng. Nếu sản phẩm cho đăng ký lại nhiều kỳ, business key phải có `offeringId`/`attemptId` hoặc một tiêu chí duy nhất khác. Nếu có xóa vật lý, `createOnce` và hợp đồng tìm lại sau conflict cần xét thêm race condition của thao tác xóa.

### Bảng hợp đồng cần giữ khi thay adapter

| Thao tác | Tiền điều kiện | Hậu điều kiện thành công | Kết quả khi không đạt |
| --- | --- | --- | --- |
| `findById(id)` | ID có nghĩa theo domain | Trả snapshot domain hợp lệ cùng version | `null` khi không tồn tại |
| `createOnce(entity)` | Entity đã hợp lệ, trạng thái ban đầu `PENDING` | Tạo đúng **một** đăng ký cho business key, version bắt đầu từ 1 | `already-exists` trả bản ghi hiện có |
| `approveIfVersionMatches` | Dữ liệu phê duyệt đã qua domain guard | Nếu trạng thái đang `PENDING` và version khớp: chuyển `ACTIVE`, version tăng một lần | `not-found` nếu mất ID; `conflict` nếu version/trạng thái không phù hợp |
| Mọi thao tác | Input thuộc phạm vi hợp đồng | Không tạo entity sai invariant, không lưu dữ liệu nửa chừng | Lỗi hạ tầng được phân loại riêng, không giả làm kết quả nghiệp vụ |

Cần công bố thêm:

- Kết quả `already-exists` **không** cập nhật ID hoặc thời điểm đăng ký trước đó.
- `conflict` **không** làm thay đổi bản ghi.
- Một lần phê duyệt thành công trả version mới, tăng đúng một đơn vị.
- `findById` trả dữ liệu độc lập với object mutable của adapter: caller không có quyền sửa trực tiếp storage.
- Các lỗi kỹ thuật ngoài kết quả dự kiến được truyền/chuẩn hóa theo hợp đồng riêng, **không** biến thành một outcome nghiệp vụ sai.

Đó là những cam kết mà contract tests sẽ kiểm tra.

## 5. Domain entity làm lõi chung cho các adapter

Trước khi định nghĩa port, cần một entity có invariant độc lập với database. Mô hình rút gọn dùng hai trạng thái `PENDING` và `ACTIVE`. Entity cung cấp factory khởi tạo, khôi phục và hành vi phê duyệt trả instance mới.

### 5.1. Kiểu snapshot và validation runtime

~~~typescript
// domain/enrollment.ts
export type EnrollmentStatus = "PENDING" | "ACTIVE";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  status: EnrollmentStatus;
  submittedAtMs: number;
  activatedAtMs: number | null;
}>;

export class EnrollmentRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "EnrollmentRuleError";
  }
}

function record(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function validTime(value: unknown): value is number {
  return typeof value === "number" &&
    Number.isSafeInteger(value) &&
    value >= 0 &&
    value <= 8_640_000_000_000_000;
}

function requiredId(
  value: unknown,
  pattern: RegExp,
  code: string
): string {
  if (typeof value !== "string" || !pattern.test(value)) {
    throw new EnrollmentRuleError(code);
  }
  return value;
}
~~~

Dữ liệu từ JSON, ORM hoặc message phải được xem là `unknown` cho đến khi xác minh. Ép kiểu `as EnrollmentSnapshot` **không** thực hiện validation runtime.

### 5.2. Entity bảo vệ khởi tạo và chuyển trạng thái

~~~typescript
// domain/enrollment.ts (tiếp theo)
export class Enrollment {
  readonly #data: EnrollmentSnapshot;

  private constructor(data: EnrollmentSnapshot) {
    // Mọi thành phần đều là primitive; clone nông an toàn ở đây.
    this.#data = Object.freeze({ ...data });
    Object.freeze(this);
  }

  static submit(input: {
    id: string;
    studentId: string;
    courseId: string;
    submittedAtMs: number;
  }): Enrollment {
    return Enrollment.restore({
      ...input,
      status: "PENDING",
      activatedAtMs: null
    });
  }

  static restore(raw: unknown): Enrollment {
    if (!record(raw)) {
      throw new EnrollmentRuleError("INVALID_SNAPSHOT");
    }

    const id = requiredId(
      raw.id, /^enr-[a-z0-9]{1,32}$/, "INVALID_ENROLLMENT_ID"
    );
    const studentId = requiredId(
      raw.studentId, /^student-[a-z0-9]{1,32}$/, "INVALID_STUDENT_ID"
    );
    const courseId = requiredId(
      raw.courseId, /^course-[a-z0-9]{1,32}$/, "INVALID_COURSE_ID"
    );

    if (!validTime(raw.submittedAtMs)) {
      throw new EnrollmentRuleError("INVALID_SUBMITTED_AT");
    }

    if (raw.status === "PENDING") {
      if (raw.activatedAtMs !== null) {
        throw new EnrollmentRuleError("INVALID_PENDING_STATE");
      }

      return new Enrollment({
        id, studentId, courseId,
        status: "PENDING",
        submittedAtMs: raw.submittedAtMs,
        activatedAtMs: null
      });
    }

    if (raw.status === "ACTIVE") {
      if (
        !validTime(raw.activatedAtMs) ||
        raw.activatedAtMs < raw.submittedAtMs
      ) {
        throw new EnrollmentRuleError("INVALID_ACTIVE_STATE");
      }

      return new Enrollment({
        id, studentId, courseId,
        status: "ACTIVE",
        submittedAtMs: raw.submittedAtMs,
        activatedAtMs: raw.activatedAtMs
      });
    }

    throw new EnrollmentRuleError("UNKNOWN_ENROLLMENT_STATUS");
  }

  get id(): string { return this.#data.id; }
  get studentId(): string { return this.#data.studentId; }
  get courseId(): string { return this.#data.courseId; }
  get status(): EnrollmentStatus { return this.#data.status; }

  toSnapshot(): EnrollmentSnapshot {
    return { ...this.#data };
  }

  approveAt(activatedAtMs: number): Enrollment {
    if (this.#data.status !== "PENDING") {
      throw new EnrollmentRuleError("APPROVAL_NOT_ALLOWED");
    }

    return Enrollment.restore({
      ...this.#data,
      status: "ACTIVE",
      activatedAtMs
    });
  }
}
~~~

**Những điều entity bảo đảm:** không tồn tại `ACTIVE` thiếu thời điểm phê duyệt; `PENDING` không có thời điểm phê duyệt; không có cách chuyển `ACTIVE → ACTIVE` thông qua `approveAt`; object cũ không đổi sau phép chuyển.

Entity không biết `version` của database, unique index hay framework. Version là **metadata phục vụ kiểm soát ghi** tại repository boundary. Nó không cần trở thành trường domain nếu không mang ý nghĩa nghiệp vụ độc lập.

## 6. Định nghĩa port bằng nghĩa nghiệp vụ và kết quả rõ ràng

### 6.1. Application sở hữu port

~~~typescript
// application/ports/enrollment-store.ts
import type { Enrollment } from "../../domain/enrollment";

export type LoadedEnrollment = Readonly<{
  entity: Enrollment;
  version: number;
}>;

export type CreateOutcome =
  | { kind: "created"; loaded: LoadedEnrollment }
  | { kind: "already-exists"; loaded: LoadedEnrollment };

export type ApproveEnrollmentWrite = Readonly<{
  enrollmentId: string;
  expectedVersion: number;
  activatedAtMs: number;
}>;

export type ApproveOutcome =
  | { kind: "approved"; loaded: LoadedEnrollment }
  | { kind: "not-found" }
  | { kind: "conflict" };

export interface EnrollmentStore {
  findById(enrollmentId: string): Promise<LoadedEnrollment | null>;

  createOnce(entity: Enrollment): Promise<CreateOutcome>;

  approveIfVersionMatches(
    input: ApproveEnrollmentWrite
  ): Promise<ApproveOutcome>;
}
~~~

**Vì sao không `save(entity: any): Promise<boolean>`?** Vì kiểu như vậy không nói liệu ghi đã thật sự tạo mới, có bản ghi trùng hay có xung đột. Hợp đồng `createOnce` và `approveIfVersionMatches` biểu diễn trực tiếp những cam kết use case cần.

Trong module thực tế có thể dùng các value object cho ID và một kiểu domain outcome khác. Ở đây giữ string ID để tập trung vào việc thay adapter; invariant ID vẫn do factory entity kiểm tra.

### 6.2. Những điều kiện cần ghi trong tài liệu port

| Hợp đồng | Quy tắc |
| --- | --- |
| **Business key** | Mỗi cặp `studentId + courseId` tồn tại tối đa một đăng ký trong toàn bộ vòng đời ví dụ. |
| **Version** | Bắt đầu từ 1; tăng một đơn vị khi cập nhật thành công; không tăng khi bị từ chối. |
| **Đọc** | `findById` trả entity đã qua `restore`, không trả row/ORM object. |
| **Tạo** | `createOnce` chỉ nhận entity `PENDING`, trả ID thực tế của bản đã tạo hoặc đã tồn tại. |
| **Phê duyệt** | Input được tạo từ một transition domain hợp lệ; adapter kiểm tra version/trạng thái nguyên tử. |
| **Not found** | Chỉ có nghĩa không tồn tại ID, không đồng nghĩa timeout hoặc mất kết nối. |
| **Conflict** | Có ID nhưng không thể áp dụng cập nhật theo version/trạng thái đã kỳ vọng. |
| **Tác dụng khi lỗi** | Nếu từ chối dự kiến, storage không bị sửa. Nếu lỗi hạ tầng và chưa rõ commit, không tự khẳng định thất bại. |

Các quy tắc này nên xuất hiện trong tài liệu port hoặc test chung, không chỉ trong comment của một adapter cụ thể.

## 7. Use case phụ thuộc port, không phụ thuộc adapter

Một use case phê duyệt đăng ký cần đọc entity, xác minh quyền, yêu cầu entity chuyển trạng thái và lưu bằng optimistic concurrency.

~~~typescript
// application/use-cases/approve-enrollment.ts
import {
  Enrollment,
  EnrollmentRuleError
} from "../../domain/enrollment";
import type {
  EnrollmentStore
} from "../ports/enrollment-store";

export interface ApproverAccess {
  canApprove(actorId: string, courseId: string): Promise<boolean>;
}

export interface Clock {
  nowMs(): number;
}

export type ApproveEnrollmentResult =
  | { kind: "approved"; enrollmentId: string }
  | { kind: "not-found" }
  | { kind: "not-authorized" }
  | { kind: "invalid-transition" }
  | { kind: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly store: EnrollmentStore,
    private readonly access: ApproverAccess,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    actorId: string;
    enrollmentId: string;
  }): Promise<ApproveEnrollmentResult> {
    if (!input.actorId.trim() || !input.enrollmentId.trim()) {
      throw new EnrollmentRuleError("INVALID_COMMAND");
    }

    const loaded = await this.store.findById(input.enrollmentId);
    if (!loaded) return { kind: "not-found" };

    if (!await this.access.canApprove(
      input.actorId, loaded.entity.courseId
    )) {
      return { kind: "not-authorized" };
    }

    let approved: Enrollment;
    try {
      approved = loaded.entity.approveAt(this.clock.nowMs());
    } catch (error) {
      if (
        error instanceof EnrollmentRuleError &&
        error.code === "APPROVAL_NOT_ALLOWED"
      ) {
        return { kind: "invalid-transition" };
      }
      throw error; // Không nuốt lỗi khác thành từ chối nghiệp vụ.
    }

    const next = approved.toSnapshot();
    if (next.activatedAtMs === null) {
      throw new Error("INTERNAL_INVARIANT_VIOLATION");
    }

    const saved = await this.store.approveIfVersionMatches({
      enrollmentId: approved.id,
      expectedVersion: loaded.version,
      activatedAtMs: next.activatedAtMs
    });

    switch (saved.kind) {
      case "approved":
        return { kind: "approved", enrollmentId: saved.loaded.entity.id };
      case "not-found":
        return { kind: "not-found" };
      case "conflict":
        return { kind: "conflict" };
    }
  }
}
~~~

`ApproveEnrollment` không biết PostgreSQL, memory Map hoặc HTTP. Để chuyển implementation, composition root chỉ cần cung cấp một object tuân thủ `EnrollmentStore`.

**Điều quan trọng:** use case gọi `entity.approveAt` để xác minh rule miền trước, nhưng adapter **vẫn phải kiểm tra nguyên tử** tại thời điểm ghi. Nếu chỉ kiểm tra trong bộ nhớ rồi update SQL không có version, hai tác nhân có thể cùng nhận thành công dựa trên trạng thái cũ.

## 8. Adapter thứ nhất: InMemoryEnrollmentStore

Một adapter bộ nhớ rất hữu ích cho test, demo hoặc ứng dụng single-process. Hãy làm nó **tuân thủ chính xác hợp đồng trong phạm vi mà nó có thể bảo đảm**.

### 8.1. Cấu trúc lưu

~~~typescript
// adapters/memory/in-memory-enrollment-store.ts
import {
  Enrollment,
  EnrollmentSnapshot
} from "../../domain/enrollment";
import type {
  EnrollmentStore,
  LoadedEnrollment,
  CreateOutcome,
  ApproveOutcome,
  ApproveEnrollmentWrite
} from "../../application/ports/enrollment-store";

type Stored = Readonly<{
  snapshot: EnrollmentSnapshot;
  version: number;
}>;

export class InMemoryEnrollmentStore implements EnrollmentStore {
  private readonly records = new Map<string, Stored>();
  private readonly byBusinessKey = new Map<string, string>();

  private key(studentId: string, courseId: string): string {
    // JSON.stringify(tuple) tránh lỗi nối chuỗi với dấu phân cách.
    return JSON.stringify([studentId, courseId]);
  }

  private loaded(stored: Stored): LoadedEnrollment {
    return {
      entity: Enrollment.restore(stored.snapshot),
      version: stored.version
    };
  }

  async findById(enrollmentId: string):
    Promise<LoadedEnrollment | null> {
    const stored = this.records.get(enrollmentId);
    return stored ? this.loaded(stored) : null;
  }

  // createOnce và approveIfVersionMatches ở các phần sau.
}
~~~

`records` được key bằng ID; `byBusinessKey` cho phép tìm đăng ký đã tồn tại theo người học và khóa học. Phải giữ hai map đồng bộ khi tạo. Trong ví dụ **không có lệnh xóa** để giảm phạm vi bài; nếu thêm xóa, phải cập nhật cả hai cấu trúc nhất quán.

### 8.2. Tạo một lần và trả bản ghi đang tồn tại

~~~typescript
// Bên trong class InMemoryEnrollmentStore
async createOnce(entity: Enrollment): Promise<CreateOutcome> {
  if (entity.status !== "PENDING") {
    throw new Error("CREATE_REQUIRES_PENDING");
  }

  const snapshot = entity.toSnapshot();
  const key = this.key(snapshot.studentId, snapshot.courseId);
  const existingId = this.byBusinessKey.get(key);

  if (existingId !== undefined) {
    const old = this.records.get(existingId);
    if (!old) {
      throw new Error("BROKEN_MEMORY_INDEX");
    }
    return { kind: "already-exists", loaded: this.loaded(old) };
  }

  if (this.records.has(snapshot.id)) {
    // Trùng primary ID nhưng không trùng business key:
    // đây là lỗi sinh ID / dữ liệu, không phải already-exists.
    throw new Error("DUPLICATE_ENROLLMENT_ID");
  }

  const stored: Stored = {
    snapshot: { ...snapshot },
    version: 1
  };

  // Không có await giữa kiểm tra và hai thao tác map.
  this.records.set(snapshot.id, stored);
  this.byBusinessKey.set(key, snapshot.id);

  return { kind: "created", loaded: this.loaded(stored) };
}
~~~

Điểm cần quan sát:

- `already-exists` **không tạo object mới ở storage**, không đổi version hoặc timestamp cũ.
- Trùng ID chính khi business key khác là lỗi riêng, không được tráo thành `already-exists`.
- Không sửa entity caller hoặc trả trực tiếp tham chiếu tới object mutable của map.
- Các thao tác check/set đồng bộ trong cùng luồng sự kiện JavaScript; không có `await` ở giữa.

Cách này tránh interleaving trong **một instance Map của một process Node.js**. Nó **không** giữ uniqueness giữa hai process, hai container hoặc sau restart. Vì vậy adapter này phù hợp dev/test nhưng **không phải replacement production** khi hợp đồng yêu cầu tính duy nhất trên toàn hệ thống phân tán.

### 8.3. Phê duyệt với version và guard

~~~typescript
// Bên trong class InMemoryEnrollmentStore
async approveIfVersionMatches(
  input: ApproveEnrollmentWrite
): Promise<ApproveOutcome> {
  const old = this.records.get(input.enrollmentId);
  if (!old) return { kind: "not-found" };

  if (
    old.version !== input.expectedVersion ||
    old.snapshot.status !== "PENDING"
  ) {
    return { kind: "conflict" };
  }

  // Dùng domain để xác thực transition, không gán status tùy ý.
  const next = Enrollment.restore(old.snapshot)
    .approveAt(input.activatedAtMs);

  const stored: Stored = {
    snapshot: next.toSnapshot(),
    version: old.version + 1
  };

  this.records.set(input.enrollmentId, stored);
  return { kind: "approved", loaded: this.loaded(stored) };
}
~~~

Nếu hai lời gọi cùng dùng `expectedVersion = 1`, lời đầu chuyển sang `ACTIVE`, version 2; lời sau trả `conflict`. Không có trạng thái `ACTIVE` nhưng thiếu `activatedAtMs`.

Điều này có cùng hành vi dự kiến như adapter PostgreSQL ở phạm vi single-process. Trong một ứng dụng thực tế, có thể thêm mutex hoặc cấu trúc transaction in-memory khi thao tác trở nên bất đồng bộ, nhưng **không được giả định** hai câu lệnh map ở nhiều process tạo ra transaction toàn cục.

## 9. Adapter thứ hai: PostgreSQL cần giữ nguyên semantics

### 9.1. Schema hỗ trợ hợp đồng port

Một schema minh họa có thể là:

~~~sql
CREATE TABLE enrollments (
  enrollment_id   TEXT PRIMARY KEY,
  student_id      TEXT NOT NULL,
  course_id       TEXT NOT NULL,
  status          TEXT NOT NULL
    CHECK (status IN ('PENDING', 'ACTIVE')),
  submitted_at_ms BIGINT NOT NULL
    CHECK (submitted_at_ms >= 0),
  activated_at_ms BIGINT NULL,
  version         BIGINT NOT NULL DEFAULT 1
    CHECK (version >= 1),

  CONSTRAINT uq_enrollment_student_course
    UNIQUE (student_id, course_id),

  CONSTRAINT ck_enrollment_state CHECK (
    (status = 'PENDING' AND activated_at_ms IS NULL)
    OR
    (status = 'ACTIVE'
      AND activated_at_ms IS NOT NULL
      AND activated_at_ms >= submitted_at_ms)
  )
);
~~~

Ba bảo đảm quan trọng:

- `UNIQUE (student_id, course_id)` ngăn hai đăng ký trùng business key dù hai request chạy ở nhiều process.
- `CHECK` giữ snapshot có cấu trúc trạng thái hợp lệ ở lớp storage.
- `version` hỗ trợ optimistic concurrency.

Đây là **phòng thủ bổ sung**, không thay entity. Database không tự hiểu mọi quy tắc miền như quyền phê duyệt hoặc khóa học đã công bố.

### 9.2. Chuẩn hóa row ở adapter, không ở use case

PostgreSQL driver thường trả giá trị `BIGINT` thành **string** để không làm mất độ chính xác của JavaScript number. Adapter phải parse an toàn trước khi tạo domain entity.

~~~typescript
// adapters/postgres/enrollment-row-mapper.ts
import { Enrollment } from "../../domain/enrollment";
import type {
  LoadedEnrollment
} from "../../application/ports/enrollment-store";

export type EnrollmentRow = Readonly<{
  enrollment_id: unknown;
  student_id: unknown;
  course_id: unknown;
  status: unknown;
  submitted_at_ms: unknown;
  activated_at_ms: unknown;
  version: unknown;
}>;

function safeInteger(raw: unknown): number {
  const n =
    typeof raw === "string" && /^[0-9]+$/.test(raw)
      ? Number(raw)
      : raw;

  if (typeof n !== "number" || !Number.isSafeInteger(n) || n < 0) {
    throw new Error("INVALID_DB_INTEGER");
  }

  return n;
}

export function rowToLoaded(row: EnrollmentRow): LoadedEnrollment {
  return {
    entity: Enrollment.restore({
      id: row.enrollment_id,
      studentId: row.student_id,
      courseId: row.course_id,
      status: row.status,
      submittedAtMs: safeInteger(row.submitted_at_ms),
      activatedAtMs: row.activated_at_ms === null
        ? null
        : safeInteger(row.activated_at_ms)
    }),
    version: safeInteger(row.version)
  };
}
~~~

Nếu row chứa status lạ hoặc timestamp sai, `Enrollment.restore` từ chối; adapter không nên tự gán lại `PENDING` để “cứu” dữ liệu sai. Đó là vấn đề dữ liệu/migration cần xử lý có kiểm soát.

Vì version thuộc port metadata, mapper trả `{ entity, version }` chứ không sửa entity để nhét số version vào model miền.

## 10. Cài đặt PostgreSQL adapter theo port

Ví dụ sau dùng một **database gateway mỏng** để không phụ thuộc vào tên một thư viện PostgreSQL cụ thể trong bài. Gateway ở vòng adapter; application và domain không import nó.

~~~typescript
// adapters/postgres/postgres-enrollment-store.ts
import type {
  EnrollmentStore,
  LoadedEnrollment,
  CreateOutcome,
  ApproveOutcome,
  ApproveEnrollmentWrite
} from "../../application/ports/enrollment-store";
import { Enrollment } from "../../domain/enrollment";
import {
  EnrollmentRow,
  rowToLoaded
} from "./enrollment-row-mapper";

export interface SqlConnection {
  query<T>(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rows: T[]; rowCount: number }>;
}

const COLUMNS = [
  "enrollment_id", "student_id", "course_id",
  "status", "submitted_at_ms", "activated_at_ms", "version"
].join(", ");

export class PostgresEnrollmentStore implements EnrollmentStore {
  constructor(private readonly db: SqlConnection) {}

  async findById(id: string): Promise<LoadedEnrollment | null> {
    const result = await this.db.query<EnrollmentRow>(
      "SELECT " + COLUMNS +
      " FROM enrollments WHERE enrollment_id = $1",
      [id]
    );

    return result.rows[0] ? rowToLoaded(result.rows[0]) : null;
  }

  // createOnce và approveIfVersionMatches bên dưới.
}
~~~

`COLUMNS` là biến chỉ thuộc adapter, không nằm trong application contract. `SqlConnection` không phải một port nghiệp vụ: nó là abstraction kỹ thuật **bên trong adapter** để hỗ trợ việc kiểm thử và đổi driver nếu cần.

### 10.1. `createOnce` dùng uniqueness ở database

~~~typescript
// Bên trong class PostgresEnrollmentStore
async createOnce(entity: Enrollment): Promise<CreateOutcome> {
  if (entity.status !== "PENDING") {
    throw new Error("CREATE_REQUIRES_PENDING");
  }

  const s = entity.toSnapshot();

  const inserted = await this.db.query<EnrollmentRow>(
    "INSERT INTO enrollments " +
    "(enrollment_id, student_id, course_id, status, " +
    "submitted_at_ms, activated_at_ms, version) " +
    "VALUES ($1, $2, $3, 'PENDING', $4, NULL, 1) " +
    "ON CONFLICT (student_id, course_id) DO NOTHING " +
    "RETURNING " + COLUMNS,
    [s.id, s.studentId, s.courseId, s.submittedAtMs]
  );

  if (inserted.rows[0]) {
    return {
      kind: "created",
      loaded: rowToLoaded(inserted.rows[0])
    };
  }

  const existing = await this.db.query<EnrollmentRow>(
    "SELECT " + COLUMNS +
    " FROM enrollments WHERE student_id = $1 AND course_id = $2",
    [s.studentId, s.courseId]
  );

  if (!existing.rows[0]) {
    // Nếu chính sách cho xóa hoặc transaction bị thay đổi,
    // cần chiến lược retry/đọc lại được xác định rõ.
    throw new Error("CONCURRENT_ROW_DISAPPEARED");
  }

  return {
    kind: "already-exists",
    loaded: rowToLoaded(existing.rows[0])
  };
}
~~~

Trong giả định **không xóa bản ghi**, dưới PostgreSQL `READ COMMITTED`, thao tác insert với unique constraint bảo đảm chỉ một insert thắng cho business key. Nếu một transaction khác đang chèn cùng key chưa commit, PostgreSQL xử lý xung đột theo quy tắc uniqueness; câu `SELECT` ở lệnh sau sẽ thấy bản ghi đã commit phù hợp.

Nếu hệ thống hỗ trợ xóa, partition hay chính sách nhiều kỳ học, phải thiết kế lại semantics và xử lý race tương ứng. Không được coi đoạn code trên là một công thức chung mọi hệ thống.

**Lưu ý khác:** trùng `enrollment_id` nhưng khác business key có thể gây lỗi primary key; không được ánh xạ bừa lỗi đó thành `already-exists`. Cần xem đó là lỗi tạo ID hoặc một lỗi kỹ thuật được phân loại theo chính sách.

### 10.2. `approveIfVersionMatches` dùng cập nhật có điều kiện

~~~typescript
// Bên trong class PostgresEnrollmentStore
async approveIfVersionMatches(
  input: ApproveEnrollmentWrite
): Promise<ApproveOutcome> {
  const updated = await this.db.query<EnrollmentRow>(
    "UPDATE enrollments " +
    "SET status = 'ACTIVE', " +
    "activated_at_ms = $3, version = version + 1 " +
    "WHERE enrollment_id = $1 " +
    "AND version = $2 " +
    "AND status = 'PENDING' " +
    "AND $3 >= submitted_at_ms " +
    "RETURNING " + COLUMNS,
    [
      input.enrollmentId,
      input.expectedVersion,
      input.activatedAtMs
    ]
  );

  if (updated.rows[0]) {
    return {
      kind: "approved",
      loaded: rowToLoaded(updated.rows[0])
    };
  }

  const found = await this.db.query<{ enrollment_id: string }>(
    "SELECT enrollment_id FROM enrollments WHERE enrollment_id = $1",
    [input.enrollmentId]
  );

  return found.rows[0]
    ? { kind: "conflict" }
    : { kind: "not-found" };
}
~~~

`UPDATE ... WHERE version = expectedVersion` là phép kiểm tra và ghi **nguyên tử trên một row**. Guard `status = 'PENDING'` ngăn một lệnh phê duyệt lặp với phiên bản mới tự động được chấp nhận.

Hợp đồng của port giả định input đến từ **một transition domain đã hợp lệ**, nên `activatedAtMs` thỏa quan hệ thời gian với bản mà use case đã tải. Nếu caller vi phạm tiền điều kiện này, cần định nghĩa lỗi lập trình/validation riêng, không giả định mọi input số bất kỳ đều được chuẩn hóa thành `conflict`.

**Về SQL:** trong triển khai thật, có thể thêm ép kiểu `$3::bigint` để tránh mơ hồ kiểu tham số ở một số driver hoặc cách tạo query. Mọi dữ liệu phải được truyền qua tham số ràng buộc, không nội suy trực tiếp từ client vào SQL string.

### 10.3. Vì sao PostgreSQL và memory dùng cùng result?

Use case chỉ thấy:

~~~typescript
const result = await store.approveIfVersionMatches({
  enrollmentId: "enr-42",
  expectedVersion: 1,
  activatedAtMs: 2000
});

if (result.kind === "approved") {
  // Dùng entity và version mới.
} else if (result.kind === "conflict") {
  // Có bản ghi, nhưng dữ kiện đã cũ hoặc trạng thái không còn phù hợp.
} else {
  // Không tìm thấy ID.
}
~~~

Use case không phải viết:

~~~typescript
if (driver === "postgres") {
  // kiểm tra số rowCount
} else {
  // kiểm tra Map.has(...)
}
~~~

Nếu xuất hiện nhánh phụ thuộc implementation trong use case, đó là dấu hiệu adapter chưa giữ trọn hợp đồng hoặc hợp đồng đang thiếu điều kiện quan trọng.

## 11. Kiểm thử tương đương về hành vi bằng contract suite

Một adapter không đáng tin chỉ vì nó biên dịch. Ta cần **cùng một tập tình huống** chạy trên từng implementation.

### 11.1. Contract tests khác unit tests thế nào?

- **Unit test của adapter:** kiểm tra mapper, câu lệnh SQL, xử lý giá trị từ driver.
- **Contract test của port:** kiểm tra mọi implementation có **cùng hành vi công khai**.
- **Use case unit test:** kiểm tra application điều phối đúng khi gọi port, thường dùng fake/mock.
- **Integration test:** kiểm tra database, transaction, unique index hoặc HTTP provider thực tế.
- **Architecture test:** ngăn use case/domain import adapter và framework.

Contract suite nên được viết **trước hoặc cùng lúc** với adapter thứ hai, thay vì chờ lỗi xuất hiện sau khi đổi database.

### 11.2. Tạo fixture độc lập cho từng implementation

~~~typescript
// tests/contracts/enrollment-store.contract.ts
import { describe, it, beforeEach, afterEach } from "node:test";
import { strict as assert } from "node:assert";
import { Enrollment } from "../../domain/enrollment";
import type {
  EnrollmentStore
} from "../../application/ports/enrollment-store";

export type StoreFixture = Readonly<{
  store: EnrollmentStore;
  dispose: () => Promise<void>;
}>;

export function enrollmentStoreContract(
  label: string,
  newFixture: () => Promise<StoreFixture>
): void {
  describe(label, () => {
    let fixture: StoreFixture;

    beforeEach(async () => {
      fixture = await newFixture();
    });

    afterEach(async () => {
      await fixture.dispose();
    });

    // Các test tiếp theo nằm trong describe ở đây.
  });
}
~~~

Mỗi test dùng một fixture mới, không giữ dữ liệu từ test trước. Với PostgreSQL, fixture phải sử dụng schema/test database được cô lập hoặc ID namespace riêng **và dọn dẹp an toàn**. Không chạy bài thử destructive trên database production.

### 11.3. Contract: tìm ID không tồn tại

~~~typescript
it("findById trả null khi không có ID", async () => {
  const found = await fixture.store.findById("enr-missing");
  assert.equal(found, null);
});
~~~

Không cho adapter PostgreSQL trả object `{ rows: [] }` còn memory trả `null`. Lớp chuyển đổi representation phải diễn ra trong adapter.

### 11.4. Contract: tạo mới, đọc lại và phát hiện trùng

~~~typescript
it("tạo một lần và trả bản gốc khi đăng ký trùng", async () => {
  const first = Enrollment.submit({
    id: "enr-101",
    studentId: "student-1",
    courseId: "course-1",
    submittedAtMs: 1000
  });

  const created = await fixture.store.createOnce(first);
  assert.equal(created.kind, "created");
  assert.equal(created.loaded.version, 1);
  assert.deepEqual(
    created.loaded.entity.toSnapshot(),
    first.toSnapshot()
  );

  const second = Enrollment.submit({
    id: "enr-102",
    studentId: "student-1",
    courseId: "course-1",
    submittedAtMs: 1500
  });

  const duplicate = await fixture.store.createOnce(second);
  assert.equal(duplicate.kind, "already-exists");
  assert.equal(duplicate.loaded.entity.id, "enr-101");
  assert.equal(duplicate.loaded.version, 1);
  assert.equal(
    duplicate.loaded.entity.toSnapshot().submittedAtMs,
    1000
  );

  const notInserted = await fixture.store.findById("enr-102");
  assert.equal(notInserted, null);
});
~~~

Đây là phần cốt lõi của **ngữ nghĩa tương đương**: adapter trả ID và timestamp của bản trước đó, không âm thầm sửa dữ liệu vì request đến sau.

### 11.5. Contract: phê duyệt và xung đột version

~~~typescript
it("chỉ một approval được commit trên một version", async () => {
  const created = await fixture.store.createOnce(
    Enrollment.submit({
      id: "enr-201",
      studentId: "student-2",
      courseId: "course-2",
      submittedAtMs: 1000
    })
  );

  const expectedVersion = created.loaded.version;

  const approved = await fixture.store.approveIfVersionMatches({
    enrollmentId: "enr-201",
    expectedVersion,
    activatedAtMs: 2000
  });

  assert.equal(approved.kind, "approved");
  if (approved.kind !== "approved") return;

  assert.equal(approved.loaded.entity.status, "ACTIVE");
  assert.equal(approved.loaded.version, expectedVersion + 1);

  const stale = await fixture.store.approveIfVersionMatches({
    enrollmentId: "enr-201",
    expectedVersion,
    activatedAtMs: 2100
  });

  assert.deepEqual(stale, { kind: "conflict" });

  const reread = await fixture.store.findById("enr-201");
  assert.equal(reread?.version, expectedVersion + 1);
  assert.equal(reread?.entity.toSnapshot().activatedAtMs, 2000);
});
~~~

Lời gọi stale không được làm thay đổi timestamp, status hay version. Nếu một adapter PostgreSQL dùng `UPDATE ... WHERE id = $1` mà không so version, test này sẽ bắt lỗi.

### 11.6. Contract: hai request cùng tạo

~~~typescript
it("hai createOnce đồng thời không tạo hai đăng ký", async () => {
  const a = Enrollment.submit({
    id: "enr-301",
    studentId: "student-3",
    courseId: "course-3",
    submittedAtMs: 1000
  });

  const b = Enrollment.submit({
    id: "enr-302",
    studentId: "student-3",
    courseId: "course-3",
    submittedAtMs: 1001
  });

  const results = await Promise.all([
    fixture.store.createOnce(a),
    fixture.store.createOnce(b)
  ]);

  assert.equal(
    results.filter(x => x.kind === "created").length,
    1
  );
  assert.equal(
    results.filter(x => x.kind === "already-exists").length,
    1
  );
  assert.equal(
    results[0].loaded.entity.id,
    results[1].loaded.entity.id
  );
});
~~~

Trong test in-memory, hai lời gọi dùng cùng instance Map. Trong test PostgreSQL, nên mở rộng thành **hai adapter/connection độc lập** cùng một database để kiểm tra thực tế tình huống nhiều request/process. `Promise.all` một mình không chứng minh tính đúng khi chạy trên nhiều server.

### 11.7. Gắn contract suite vào các adapter

~~~typescript
// tests/in-memory-store.contract.test.ts
enrollmentStoreContract("InMemoryEnrollmentStore", async () => ({
  store: new InMemoryEnrollmentStore(),
  dispose: async () => {}
}));

// tests/postgres-store.contract.test.ts (phác họa fixture)
// enrollmentStoreContract("PostgresEnrollmentStore", async () => {
//   const sandbox = await newIsolatedTestDatabase();
//   return {
//     store: new PostgresEnrollmentStore(sandbox.client),
//     dispose: () => sandbox.closeAndClean()
//   };
// });
~~~

Các hàm tạo isolated test database chỉ là **minh họa trách nhiệm fixture**, không phải implementation có sẵn. Nếu chạy suite với SQL thật, cần cấu hình test độc lập và phương pháp cleanup rõ.

**Một contract suite mạnh** là nơi hợp đồng được cụ thể hóa. Khi đội thay adapter, CI có thể chạy lại cùng bộ tình huống mà không sửa use case.

## 12. Contract không chỉ là kết quả thành công

Để thật sự thay thế được, cần kiểm tra cả đường sai và các ràng buộc khó hơn.

| Tình huống | Hành vi hợp đồng |
| --- | --- |
| `findById` trên ID không tồn tại | `null` |
| Tạo lần đầu | `created`, version 1 |
| Tạo lại cùng business key với ID khác | `already-exists`, trả ID/giá trị gốc |
| Trùng primary ID với business key khác | Lỗi sinh ID/vi phạm dữ liệu, không phải `already-exists` |
| Phê duyệt ID không có | `not-found` |
| Phê duyệt với version sai | `conflict`, dữ liệu không đổi |
| Phê duyệt lần hai khi status đã `ACTIVE` | `conflict`, dù dùng version hiện tại |
| Version tăng khi phê duyệt thành công | Tăng đúng một lần |
| Row DB có trạng thái lạ | Adapter từ chối khôi phục, không tạo entity sai |
| Lấy bản ghi rồi sửa dữ liệu trả về | Storage không bị sửa ngoài port |
| Database timeout | Không tự trả `not-found` hay `already-exists` |
| Tạo đồng thời trên nhiều connection | Chỉ một bản đăng ký theo business key |

Không phải mọi dòng đều là unit test của một interface. Một số yêu cầu triển khai thật và fault injection; nhưng **toàn bộ phải được hiểu như phần của hợp đồng**, không phải việc ngoài lề có thể bỏ qua khi đổi adapter.

## 13. Khi adapter mới không thể đáp ứng port cũ

Giả sử thay PostgreSQL bằng một dịch vụ đăng ký bên thứ ba chỉ có API:

~~~text
GET /enrollments?studentId=...&courseId=...
POST /enrollments
PATCH /enrollments/{id}
~~~

Dịch vụ không hỗ trợ unique constraint, conditional update, ETag hay idempotency key. Adapter có thể dễ dàng viết:

~~~text
createOnce:
  GET xem đã tồn tại chưa
  nếu chưa: POST tạo mới
~~~

Nhưng hai request đồng thời đều có thể GET thấy chưa có rồi cùng POST. **Chữ ký giống port, semantics sai**. Không được tuyên bố adapter này thay thế PostgreSQL chỉ vì code biên dịch.

### Ba hướng xử lý có trách nhiệm

1. **Tìm khả năng tương đương thực sự** ở provider: conditional create, idempotency token, compare-and-set, ETag/If-Match, hoặc transactional endpoint.
2. **Bọc thêm một coordinator có trạng thái đáng tin cậy** do hệ thống kiểm soát để bảo vệ uniqueness/version, với thiết kế và test cho concurrency/race.
3. **Thay đổi hợp đồng ứng dụng một cách tường minh** nếu nghiệp vụ chấp nhận eventual consistency, chấp nhận trạng thái `PENDING_CONFIRMATION` hoặc workflow bù trừ.

Không nên âm thầm yếu hóa `registerOnce` thành “cố gắng tạo không trùng trong trường hợp bình thường”. Điều đó vi phạm mong đợi của use case và có thể gây lỗi dữ liệu nghiêm trọng.

### Anti-corruption layer cũng có giới hạn

Adapter có thể chuyển thuật ngữ provider `learner_key`, `offering_ref` thành `studentId`, `courseId`. Nhưng **mapping tên trường không tạo ra transaction** mà provider thiếu. Anti-corruption layer bảo vệ ý nghĩa và giảm coupling; nó không thần kỳ cung cấp các bảo đảm không thể triển khai.

## 14. Inbound adapter cũng phải giữ cùng hợp đồng input

Khả năng thay thế không chỉ áp dụng cho persistence. REST controller, CLI hoặc message consumer có thể cùng yêu cầu một use case.

### 14.1. Input port

~~~typescript
// application/ports/approve-enrollment-input.ts
export type ApproveEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

export interface ApproveEnrollmentInputPort {
  execute(
    input: ApproveEnrollmentCommand
  ): Promise<ApproveEnrollmentResult>;
}
~~~

`ApproveEnrollmentResult` là union của use case ở phần trước, không phải `Express.Response`.

### 14.2. HTTP adapter

~~~typescript
// adapters/http/approve-enrollment-controller.ts
type AuthenticatedRequest = Readonly<{
  params: Record<string, unknown>;
  authenticatedActorId: string | null;
}>;

type HttpResponse = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

export async function approveEnrollmentHttp(
  req: AuthenticatedRequest,
  port: ApproveEnrollmentInputPort
): Promise<HttpResponse> {
  if (!req.authenticatedActorId) {
    return { status: 401, body: { code: "UNAUTHENTICATED" } };
  }

  const enrollmentId = req.params.enrollmentId;
  if (typeof enrollmentId !== "string" || !enrollmentId.trim()) {
    return { status: 400, body: { code: "INVALID_ENROLLMENT_ID" } };
  }

  const result = await port.execute({
    actorId: req.authenticatedActorId,
    enrollmentId
  });

  switch (result.kind) {
    case "approved":
      return {
        status: 200,
        body: { enrollmentId: result.enrollmentId, status: "active" }
      };
    case "not-found":
      return { status: 404, body: { code: "NOT_FOUND" } };
    case "not-authorized":
      return { status: 403, body: { code: "FORBIDDEN" } };
    case "invalid-transition":
      return { status: 409, body: { code: "INVALID_TRANSITION" } };
    case "conflict":
      return { status: 409, body: { code: "VERSION_CONFLICT" } };
  }
}
~~~

Các mã HTTP chỉ thuộc **adapter**, không phải domain. Adapter này giả định `authenticatedActorId` được tạo bởi middleware xác thực đáng tin cậy; không được lấy tùy ý từ body của client.

### 14.3. CLI adapter

~~~typescript
// adapters/cli/approve-enrollment-command.ts
export async function approveEnrollmentCli(
  input: {
    authenticatedActorId: string;
    enrollmentId: string;
  },
  port: ApproveEnrollmentInputPort
): Promise<string> {
  const result = await port.execute({
    actorId: input.authenticatedActorId,
    enrollmentId: input.enrollmentId
  });

  switch (result.kind) {
    case "approved": return "Đã phê duyệt " + result.enrollmentId;
    case "not-found": return "Không tìm thấy đăng ký";
    case "not-authorized": return "Không có quyền phê duyệt";
    case "invalid-transition": return "Trạng thái không cho phép";
    case "conflict": return "Dữ liệu thay đổi, vui lòng thử lại";
  }
}
~~~

Cùng một use case vẫn thực thi chính sách; chỉ **cách parse input và trình bày output** đổi. CLI cũng phải có cơ chế xác thực actor, không vì “chạy nội bộ” mà được bỏ qua kiểm tra quyền.

### Bẫy về thông điệp bất đồng bộ

Một message consumer có thể nhận event trùng hoặc đến không đúng thứ tự. Nếu nó gọi use case vốn được thiết kế cho HTTP mà không xác định retry/idempotency, việc đổi inbound adapter có thể gây tác dụng phụ lặp. **Thay kênh kích hoạt không làm thay đổi nghĩa command**, nhưng cần xử lý các bảo đảm riêng của kênh ở adapter và application contract khi cần.

## 15. Composition root là nơi chọn adapter

Không nên nhúng switch driver vào use case:

~~~typescript
// Anti-pattern
class ApproveEnrollment {
  async execute(command: Command) {
    if (process.env.STORAGE === "postgres") {
      const store = new PostgresEnrollmentStore(...);
      // ...
    } else {
      const store = new InMemoryEnrollmentStore();
      // ...
    }
  }
}
~~~

Cách này làm use case phụ thuộc môi trường, biết class cụ thể và khó kiểm thử. Việc lựa chọn implementation thuộc **composition root/bootstrap**, nơi được phép import cả phần trong và phần ngoài.

~~~typescript
// bootstrap/composition-root.ts (phác họa)
import { ApproveEnrollment } from "../application/use-cases/approve-enrollment";
import type { EnrollmentStore } from "../application/ports/enrollment-store";
import { InMemoryEnrollmentStore } from "../adapters/memory/in-memory-enrollment-store";
import { PostgresEnrollmentStore } from "../adapters/postgres/postgres-enrollment-store";

function buildEnrollmentStore(settings: Settings): EnrollmentStore {
  if (settings.storage === "memory") {
    return new InMemoryEnrollmentStore();
  }

  return new PostgresEnrollmentStore(
    createSqlConnection(settings.database)
  );
}

export function buildApplication(settings: Settings) {
  const store = buildEnrollmentStore(settings);

  const approve = new ApproveEnrollment(
    store,
    createApproverAccess(settings),
    createClock()
  );

  return {
    approveEnrollment: approve
  };
}
~~~

`Settings`, `createSqlConnection`, `createApproverAccess` và `createClock` là các cấu phần bootstrap phải được hiện thực trong dự án thật; đoạn code minh họa **địa điểm lắp ghép**, không phải một chương trình chạy độc lập.

### Composition root không phải nơi viết chính sách

Nó được phép chọn:

- Adapter memory cho unit/demo.
- Adapter PostgreSQL cho môi trường production.
- Clock giả cố định cho test.
- HTTP inbound adapter hoặc CLI entry point.

Nhưng không nên chứa quy tắc “quản lý có thể phê duyệt khi khóa học đã mở đủ 7 ngày”. Chính sách đó thuộc domain/application, bất kể adapter nào đang được nối.

### Đổi adapter không có nghĩa hot-swap tùy ý

Một thay đổi database có thể cần migration, backfill, chuyển traffic, kiểm tra dữ liệu và kế hoạch rollback. **Hợp đồng ổn định chỉ giúp giữ phần mã nghiệp vụ**, không tự giải quyết vận hành dữ liệu hoặc downtime.

## 16. Contract của lỗi phải độc lập với driver

PostgreSQL, REST client và Map có lỗi khác nhau. Nếu application bắt các lỗi như `23505`, `ECONNRESET` hoặc `AxiosError` để đưa ra quyết định nghiệp vụ, ranh giới đang rò rỉ.

### 16.1. Phân loại ba nhóm

| Nhóm | Ví dụ | Cách biểu diễn |
| --- | --- | --- |
| **Kết quả nghiệp vụ dự kiến** | `already-exists`, `conflict`, `not-found` | Discriminated union do port công bố |
| **Vi phạm input/hợp đồng** | ID sai, entity chưa hợp lệ, input time không đúng tiền điều kiện | Domain/application error hoặc lỗi programmer theo quy ước |
| **Lỗi hạ tầng** | Timeout, mất kết nối, deadlock, provider 503 | Adapter error được chuẩn hóa ở ranh giới hoặc lỗi được truyền tới chính sách retry |

Có thể định nghĩa một lỗi kỹ thuật chung nếu use case cần phân biệt:

~~~typescript
// application/ports/port-failure.ts
export type PortFailureKind =
  | "TEMPORARILY_UNAVAILABLE"
  | "UNKNOWN_COMMIT_RESULT"
  | "PERMANENT_FAILURE";

export class PortFailure extends Error {
  constructor(
    public readonly kind: PortFailureKind,
    options?: ErrorOptions
  ) {
    super(kind, options);
    this.name = "PortFailure";
  }
}
~~~

Đoạn trên không bắt buộc mọi dự án đều dùng exception. Có thể dùng `Result<T, PortFailure>` hoặc error hierarchy khác. Quan trọng là phần trong **không phải biết mã lỗi riêng của PostgreSQL** và không mất thông tin cần thiết để retry an toàn.

### 16.2. Không đồng nhất timeout với thất bại ghi

Nếu database commit thành công rồi connection đứt trước khi trả kết quả, adapter có thể **không biết chắc** bản ghi đã tồn tại hay chưa. Trả `conflict` hoặc `not-found` trong trường hợp này là một kết luận không có căn cứ.

Use case cần chính sách retry và cách xác minh trạng thái:

- Dùng business key để tìm lại bản ghi khi hợp đồng cho phép.
- Dùng idempotency key cho thao tác cần tránh side effect lặp.
- Với thao tác phê duyệt, tải lại version/state và đánh giá lại.
- Khi kết quả chưa xác định, trả một trạng thái lỗi thích hợp thay vì khẳng định thành công.

### 16.3. Cẩn thận khi map lỗi uniqueness

Nếu SQL báo unique violation:

- Trùng `(student_id, course_id)` theo business key đã biết có thể tương ứng `already-exists` nếu adapter tìm lại bản ghi.
- Trùng `enrollment_id` với một business key khác là lỗi sinh ID hoặc vi phạm integrity, **không phải** kết quả “đã đăng ký”.

Không nên biến **mọi** unique violation thành một kết quả nghiệp vụ duy nhất chỉ vì đều có mã SQL `23505`.

## 17. Transaction và atomicity là một phần của hợp đồng

**Port không phải transaction**. Interface chỉ mô tả điều use case yêu cầu; adapter phải thực sự triển khai bảo đảm.

### 17.1. Uniqueness trong một process và nhiều process

- In-memory Map một process: check/set đồng bộ có thể tránh interleaving trong instance đó.
- PostgreSQL: unique constraint thực thi trên các connection/process dùng cùng database.
- Một REST provider không có conditional create: GET rồi POST có thể tạo trùng.
- Cache phân tán: khóa tạm thời không nhất thiết thay thế unique constraint bền vững, đặc biệt khi timeout hoặc split-brain.

### 17.2. Version check và lost update

~~~text
Version 1, trạng thái PENDING.
Request A tải version 1, phê duyệt.
Request B tải version 1, cũng cố thay trạng thái.
A: UPDATE ... WHERE version = 1 -> thành công, version 2.
B: UPDATE ... WHERE version = 1 -> 0 row -> conflict.
~~~

Nếu adapter B dùng `UPDATE ... WHERE id = ?` mà không kiểm tra version, cả A và B có thể trả thành công dù một kết quả đã ghi đè kết quả kia. Đó là vi phạm **hậu điều kiện của port**, không chỉ là “chi tiết triển khai”.

### 17.3. Kiểm tra nhiều bảng hoặc dịch vụ

Giả sử đăng ký chỉ được tạo nếu còn ghế. Một adapter chỉ bảo vệ uniqueness nhưng không bảo vệ sức chứa khi hai request đồng thời vẫn sai chính sách.

Port có thể cần mở rộng thành `reserveSeatAndEnroll` với hậu điều kiện nguyên tử nếu Course và Enrollment nằm cùng boundary nhất quán. Nếu ghế ở một dịch vụ khác, cần workflow/compensation hoặc một mô hình trạng thái mới, không nên đánh tráo transaction bằng nhiều lời gọi REST.

**Kết luận:** khả năng thay thế phải được đánh giá tại **mức bảo đảm mà nghiệp vụ thực sự yêu cầu**, không chỉ ở kiểu input/output.

## 18. Retry, idempotency và version phải được quy định từ trước

Ba khái niệm liên quan nhưng không giống nhau:

| Khái niệm | Mục đích | Ví dụ |
| --- | --- | --- |
| **Business uniqueness** | Ngăn hai đối tượng vi phạm khóa nghiệp vụ | Một cặp student/course chỉ có một Enrollment |
| **Request idempotency** | Gửi lại cùng yêu cầu không tạo tác dụng phụ lặp | Cùng idempotency key nhận lại kết quả của lần đầu |
| **Optimistic version** | Phát hiện thay đổi trên snapshot đã tải | Chỉ UPDATE khi version còn khớp |

Một adapter có unique constraint không tự bảo đảm mọi side effect idempotent. Ví dụ đăng ký bị gửi lại có thể không tạo bản ghi thứ hai, nhưng vẫn gửi thêm email nếu adapter phát thông báo trước khi biết kết quả `already-exists`.

Nếu port phải phát domain event, nên xác định:

- Event được ghi khi **tạo mới** hay cả khi gặp trùng?
- Có lưu event trong cùng transaction với aggregate không?
- Nếu relay gửi lặp, consumer xử lý idempotency bằng khóa nào?
- Outcome `created` có nghĩa **đã commit** hay chỉ **đã enqueue**?

Không thay cách hiểu outcome khi chuyển từ database trực tiếp sang queue-based adapter. Nếu chỉ đảm bảo chấp nhận xử lý sau, kết quả phải diễn đạt điều đó, ví dụ `accepted-for-processing`.

## 19. Mapping: adapter chuyển representation, không tạo chính sách mới

Adapter PostgreSQL hiểu tên cột, kiểu `BIGINT` và cấu trúc SQL. Adapter HTTP hiểu JSON, mã status, header và error schema. Domain hiểu `Enrollment`, giá trị hợp lệ và chuyển trạng thái.

### Vị trí trách nhiệm

| Phép chuyển | Đặt ở đâu? | Vì sao? |
| --- | --- | --- |
| JSON body → command | HTTP inbound adapter | Thuộc giao thức |
| Identity đã xác thực → actor | HTTP/CLI inbound adapter | Thuộc trust boundary |
| Command → entity/value object | Application + domain factory | Thuộc hành vi miền |
| ORM row → entity | Persistence adapter gọi `restore` | Domain không biết ORM |
| Entity → SQL values | Persistence adapter | Domain không biết schema |
| Application result → HTTP response | Presenter/HTTP adapter | Domain không biết status code |
| Application result → CLI text | CLI adapter | Kênh khác, cùng ý nghĩa |
| Domain event → integration message | Message adapter | Giữ schema/version của broker ở vòng ngoài |

### 19.1. Không serialize entity trực tiếp

Một entity có private fields, invariant và hành vi; `JSON.stringify(entity)` không phải hợp đồng public ổn định. Presenter nên chọn dữ kiện cần thiết từ application result, còn persistence mapper dùng snapshot được xác minh.

### 19.2. Không dùng database row làm application DTO

Nếu application phải đọc `row.student_id`, `row.version_col` hoặc `row.metadata_jsonb`, nó đã bị phụ thuộc vào representation của adapter. Adapter nên trả `LoadedEnrollment` với entity hợp lệ và version theo hợp đồng.

### 19.3. Null, thiếu trường và enum lạ

Adapter phải phân biệt:

- `NULL` có nghĩa nghiệp vụ, như `activatedAtMs = null` khi đang chờ.
- Field bị thiếu do query không select đủ cột.
- Enum lạ do dữ liệu cũ hoặc migration thất bại.
- Timestamp sai đơn vị (seconds so với milliseconds).

Không nên “sửa” bằng mặc định giả rồi trao entity có vẻ hợp lệ cho application. Nếu cần hỗ trợ schema cũ, hãy xây migration hoặc compatibility mapper có chính sách rõ.

## 20. Đánh đổi hiệu năng mà không phá contract

Hai adapter không phải cho cùng latency, số query hoặc cách tổ chức cache. Thay thế về **ngữ nghĩa** không đòi thuật toán/hiệu năng giống nhau hoàn toàn.

Tuy nhiên, các yếu tố vận hành vẫn ảnh hưởng mục tiêu:

- **Timeout:** `findById` chậm bao lâu được chấp nhận?
- **Độ mới dữ liệu:** có cho đọc từ replica chậm không khi use case cần version mới nhất?
- **Consistency:** cache stale có làm `createOnce` hoặc `approveIfVersionMatches` đưa ra kết quả sai không?
- **Pagination:** một port `list...` có định nghĩa thứ tự ổn định, cursor và snapshot không?
- **Backpressure:** adapter có kiểm soát kết nối và số request song song không?
- **Availability:** nếu dữ liệu tạm không đọc được, lỗi là `unavailable` hay `not-found`?

Một adapter cache có thể trả bản ghi stale cho **màn hình xem trước** nếu hợp đồng cho phép eventual consistency; cùng cache ấy có thể không phù hợp cho **command phê duyệt** cần version chính xác.

Vì vậy, hãy công bố **mức nhất quán và độ trễ chấp nhận được** ở contract hoặc SLO tương ứng. Không ẩn những khác biệt làm thay đổi kết quả nghiệp vụ sau lời hứa “có thể thay thế”.

## 21. Bảo mật và quan sát hệ thống vẫn phải giữ ranh giới

### 21.1. Bảo mật

Inbound adapter chịu trách nhiệm nhận identity từ token/session đã xác minh. Use case chịu trách nhiệm authorization cho hành động; outbound adapter thực thi quyền hạ tầng tối thiểu để đọc/ghi dữ liệu.

Nếu đổi REST sang CLI, không được bỏ `actorId` và bypass `ApproverAccess` chỉ vì CLI chạy trong mạng nội bộ. Nếu đổi PostgreSQL sang external API, không được đưa secret/credential vào domain entity hoặc output DTO.

Trường hợp adapter trả nhiều thông tin hơn hợp đồng cũng nguy hiểm: nó có thể để lộ trường kiểm toán, internal token hoặc PII. Chỉ trả dữ liệu mà port/use case thực sự cần.

### 21.2. Observability

Adapter có thể thêm:

- Log thời gian query và kết quả kỹ thuật.
- Metric latency/error rate, retry count và connection pool.
- Trace span cho HTTP/SQL.
- Correlation ID theo yêu cầu điều tra.

Nhưng không để domain phụ thuộc trực tiếp logger hoặc tracing SDK. Nếu cần correlation ID, hãy xác định nơi nó thuộc **application context** hoặc hạ tầng telemetry, tránh biến input command nghiệp vụ thành một object context chứa mọi dependency.

### 21.3. Chính sách lỗi thống nhất

Khi đổi driver, mã lỗi có thể khác nhưng caller nên nhìn thấy cùng loại kết quả: `created`, `already-exists`, `conflict`, `not-found`, hoặc một lỗi hạ tầng được phân loại. Metric có thể ghi lỗi thực tế bên dưới mà không làm lộ driver-specific error cho domain.

## 22. Một chiến lược kiểm thử nhiều tầng

~~~mermaid
flowchart TD
    A["Unit tests<br/>Entity + domain policy"] --> B["Use case tests<br/>Fake port"]
    B --> C["Shared port contract tests<br/>Memory & PostgreSQL"]
    C --> D["Adapter integration tests<br/>DB thật, parallel connections"]
    D --> E["HTTP / CLI integration tests"]
    E --> F["Architecture tests<br/>Dependency Rule"]
~~~

Sơ đồ biểu diễn các lớp kiểm thử bổ trợ nhau, không bắt buộc một thứ tự chạy duy nhất.

| Loại test | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| Domain unit | Invariant, guard và phép chuyển | SQL transaction |
| Use case + fake port | Điều phối, authorization, nhánh result | Adapter thật tuân thủ port |
| Port contract shared suite | Hai implementation có cùng outcome trong tình huống kiểm thử | Tất cả lỗi ngoài kịch bản |
| PostgreSQL integration | Unique index, transaction, mapping DB, version check | UI mapping đúng |
| HTTP/CLI integration | Request → command → result → response | Tất cả trường hợp concurrency |
| Fault injection | Timeout, retry, unknown commit result | Mọi failure mode ngoài dự kiến |
| Architecture test | Không có import từ lõi ra adapter | Tính nguyên tử ở runtime |

### 22.1. Architecture test cho chiều phụ thuộc

Những import sau là dấu hiệu cần chặn:

~~~typescript
// Sai trong application:
import { PostgresEnrollmentStore } from "../../adapters/postgres/...";

// Sai trong domain:
import { PrismaClient } from "@prisma/client";
~~~

Các import sau phù hợp:

~~~typescript
// Application:
import type { EnrollmentStore } from "../ports/enrollment-store";

// Adapter:
import type { EnrollmentStore } from
  "../../application/ports/enrollment-store";
~~~

Một import graph/lint rule có thể ngăn **domain/application → adapters/framework**, dù cấu trúc thư mục thực tế khác ví dụ.

### 22.2. Contract test nên chạy cả khi đổi version library

Khi nâng PostgreSQL driver, ORM hoặc SDK của external API, mapping timestamp, xử lý `BIGINT`, error code và transaction semantics có thể thay đổi. Chạy lại **contract suite** và integration tests giúp phát hiện khác biệt mà use case unit tests không thấy.

## 23. Anti-pattern thường gặp

| Anti-pattern | Vì sao không thay thế được? | Cách cải thiện |
| --- | --- | --- |
| Use case `new PostgresRepository()` | Lõi import implementation | Inject port qua composition root |
| Port nhận `Prisma.Model` | Bị buộc vào schema ORM | Dùng domain entity/application data |
| Port trả `AxiosResponse` | Caller phải hiểu SDK/giao thức | Trả outcome có nghĩa miền |
| `save(any): boolean` | Không nói trùng/xung đột/commit | Hợp đồng hẹp, discriminated union |
| Memory adapter cho tạo trùng khi concurrency | Không giữ semantics | Kiểm tra và cập nhật nguyên tử trong phạm vi phù hợp |
| REST adapter GET rồi POST không có điều kiện | Race condition giữa các request | Provider conditional create/idempotency hoặc đổi workflow |
| Bỏ version check khi chuyển DB | Lost update | Conditional update + integration test |
| Coi mọi unique violation là `already-exists` | Lẫn business key với primary ID | Phân loại constraint và tìm bản ghi đúng |
| Coi timeout là `not-found` | Biến sự cố hệ thống thành sự thật nghiệp vụ sai | Error taxonomy / unknown outcome |
| Adapter tự đổi `PENDING → ACTIVE` khi load | Giấu policy trong mapping | Domain transition, restore strict |
| Hai adapter dùng khác đơn vị thời gian | Cùng input nhưng ra kết quả khác | Quy ước milliseconds/UTC trong contract |
| InMemory trả object mutable nội bộ | Caller phá trạng thái qua getter | Clone/immutable domain entity |
| Fake chỉ trả happy path | Use case bỏ sót xung đột | Test negative cases, shared contract suite |
| Adapter quá tổng quát chứa mọi API | Port chịu ảnh hưởng mọi thay đổi provider | Thiết kế theo nhu cầu từng use case |
| Adapter chỉ đúng trên một connection | Production đa process sai | Concurrency integration tests, DB constraints |
| Chọn adapter bằng `if` trong use case | Kéo cấu hình/hạ tầng vào application | Composition root |
| Dùng chung một interface khi semantics thực tế khác | “Tương thích kiểu” che vi phạm hành vi | Tách port hoặc mô hình hóa giới hạn rõ |
| SQL kết hợp business rule bất đồng nhất với domain | Hai nơi ra quyết định khác nhau | DB bảo vệ invariant cơ bản; domain giữ policy có nghĩa |
| Kết quả `created` khi chỉ mới enqueue | Hậu điều kiện bị nói quá | Outcome `accepted/queued` khi phù hợp |

## 24. Quy trình refactor từ lớp phụ thuộc hạ tầng

Một hệ thống cũ có thể viết:

~~~typescript
class EnrollmentService {
  constructor(private readonly prisma: PrismaClient) {}

  async approve(id: string) {
    const row = await this.prisma.enrollment.findUnique({ where: { id } });
    if (!row) return false;

    await this.prisma.enrollment.update({
      where: { id },
      data: { status: "ACTIVE" }
    });

    return true;
  }
}
~~~

Lỗi thiết kế:

- Application gọi ORM trực tiếp.
- Không có domain guard: `ACTIVE` có thể bị phê duyệt lần nữa.
- Không có version check: có thể ghi đè trạng thái đồng thời.
- `boolean` làm mất ý nghĩa lỗi, conflict và missing.
- Không có contract để thay bằng in-memory hoặc REST adapter.

### Refactor từng bước

1. **Mô tả hành vi đã và cần được bảo đảm.** Ghi rõ trạng thái nguồn, kết quả và concurrency thay vì copy nguyên CRUD.
2. **Tạo entity/value object bảo vệ invariant.** Đưa chuyển `PENDING → ACTIVE` vào domain.
3. **Định nghĩa port phía application.** `findById` và `approveIfVersionMatches` nói đúng nhu cầu.
4. **Viết use case theo port.** Độc lập với database và framework.
5. **Đưa mapping row ↔ entity vào adapter persistence.**
6. **Implement adapter cũ theo port**, bổ sung conditional update và constraint cần thiết.
7. **Tạo shared contract suite** cho outcome, version, duplicate và trạng thái bị cấm.
8. **Viết in-memory adapter** chạy cùng suite để xác minh hợp đồng có thể hiện thực độc lập.
9. **Lắp qua composition root**, không có nhánh driver trong use case.
10. **Chạy integration/concurrency tests trên database thật.**
11. **Chuyển dần entry point** sang use case mới, giữ API/public behavior phù hợp.
12. **Xóa đường ORM trực tiếp cũ** khi đã xác nhận không còn bypass domain guard.

Một adapter ít code hơn không nhất thiết tốt hơn. Điều quan trọng là **trách nhiệm được đặt đúng nơi và hậu điều kiện được giữ nguyên**.

## 25. Bài tập vận dụng

### Bài tập 1 — Cùng interface, khác semantics

Hai class đều hiện thực `createOnce`. A dùng unique constraint; B làm `find → insert` bằng hai HTTP call không điều kiện. Có thể gọi B là replacement hoàn toàn của A không?

**Gợi ý:** Không khi có concurrency. Chữ ký bằng nhau nhưng hậu điều kiện uniqueness không được bảo vệ.

### Bài tập 2 — Version bị bỏ quên

Adapter mới có `approveIfVersionMatches` nhưng câu SQL chỉ dùng `WHERE enrollment_id = $1`. Điều gì xảy ra khi hai quản trị viên cùng tải version 3?

**Gợi ý:** Cả hai có thể thành công hoặc ghi đè; vi phạm conflict semantics. Thêm version và state guard trong điều kiện cập nhật.

### Bài tập 3 — Trả row ORM thay entity

`PostgresEnrollmentStore.findById` trả `Prisma.Enrollment` với `status_code = "P"`, còn memory trả `Enrollment` với `status = "PENDING"`.

**Gợi ý:** Adapter PostgreSQL phải ánh xạ và khôi phục thành domain entity, không buộc use case biết mã trạng thái DB.

### Bài tập 4 — Trùng business key và primary ID

Hai request có `enrollmentId` khác nhau nhưng cùng `studentId/courseId`. Request thứ hai nên nhận gì? Nếu hai ID trùng nhưng người học khác thì sao?

**Gợi ý:** Trường hợp đầu `already-exists` và trả bản gốc. Trường hợp sau là lỗi collision/vi phạm dữ liệu, không phải đăng ký đã có cho người học đó.

### Bài tập 5 — Lỗi timeout sau commit

Adapter ghi xong nhưng mất kết nối trước khi trả response; caller retry. Có thể trả ngay `not-found` không?

**Gợi ý:** Không. Kết quả commit có thể chưa rõ; tìm lại bằng khóa nghiệp vụ/idempotency hoặc áp dụng chiến lược xác minh phù hợp.

### Bài tập 6 — Test chung cho hai adapter

Viết một contract test mà cả in-memory và PostgreSQL phải vượt qua để chứng minh `already-exists` không làm thay đổi `submittedAtMs`.

**Gợi ý:** Tạo lần đầu lúc 1000, tạo lại với ID khác lúc 2000, so ID/time/version của bản trả và `findById`.

### Bài tập 7 — Thêm provider HTTP

Dịch vụ thứ ba chỉ hỗ trợ eventual consistency, chưa có ETag hay atomic create. Đội ngũ muốn gắn nó vào `EnrollmentStore` cho production.

**Gợi ý:** Xác minh có thể cung cấp các semantics còn thiếu không; nếu không, thiết kế port/workflow có trạng thái chờ hoặc đổi yêu cầu nghiệp vụ tường minh.

### Bài tập 8 — Đổi input adapter

REST controller và CLI cùng gọi `ApproveEnrollment`. Có nên dùng HTTP 403 trong use case để CLI dễ biết lỗi không?

**Gợi ý:** Không. Use case trả `not-authorized`; HTTP map sang 403, CLI map sang thông báo/exit code thích hợp.

### Bài tập 9 — Memory adapter và production

Một service chạy ba container Node.js, mỗi container có `InMemoryEnrollmentStore` riêng. Hệ thống có giữ được quy tắc “một đăng ký duy nhất” không?

**Gợi ý:** Không, vì state không chia sẻ. Dùng persistence/coordinator có bảo đảm xuyên process hoặc giới hạn môi trường được công bố; đừng gọi memory là replacement production.

### Bài tập 10 — Định nghĩa “đã tạo”

Adapter mới chuyển ghi đăng ký sang queue và trả `created` ngay khi publish message. Điều gì sai?

**Gợi ý:** `created` trong hợp đồng nghĩa đã commit bản ghi. Queue accepted chưa có nghĩa worker xử lý; cần đổi semantics thành `accepted-for-processing` nếu nghiệp vụ cho phép.

## 26. Checklist review khả năng thay thế adapter

Trước khi chuyển từ adapter A sang B, kiểm tra:

- **Port sở hữu bởi vùng trong?** Application/domain không import implementation?
- **Tên thao tác theo nghiệp vụ?** Không sao chép `findUnique`, `query`, `post` của SDK?
- **Tiền điều kiện giống nhau?** Adapter mới có đòi thêm dữ kiện hoặc quyền ngầm?
- **Hậu điều kiện giống nhau?** Created, already-exists, approved, conflict có nghĩa đồng nhất?
- **Không tồn tại khác lỗi hệ thống?** Timeout không bị chuyển thành null?
- **Entity hợp lệ?** Dữ liệu readback đi qua factory/restore domain?
- **Business key đúng?** Cùng chính sách uniqueness, không nhầm với primary key?
- **Version đúng?** Kiểm tra nguyên tử, tăng đúng một lần, không làm đổi dữ liệu khi conflict?
- **Concurrency đúng?** Test với nhiều connection/process phù hợp môi trường?
- **Transaction đúng?** Những bước buộc phải thành công cùng nhau đã được bảo vệ?
- **Idempotency rõ?** Retry không làm lặp bản ghi/event hoặc báo thành công giả?
- **Thời gian/đơn vị nhất quán?** Không nhầm milliseconds/seconds, timezone, số nguyên 64-bit?
- **DTO tách biệt?** Không để ORM/HTTP type lọt vào port?
- **Lỗi được chuẩn hóa?** Domain/application không biết driver-specific errors?
- **Bảo mật?** Không bỏ xác thực/phân quyền khi thay inbound adapter; không lộ secret/PII?
- **Observability?** Có metric/log cho lỗi và latency mà không đưa SDK vào domain?
- **Contract suite chung?** Cùng test chạy cho mọi implementation?
- **Integration test thật?** Unique index, version, transaction đã được xác minh với hạ tầng?
- **Composition root đúng?** Chọn implementation ở bootstrap, không ở use case?
- **Kế hoạch migration/rollback?** Đổi database có kiểm tra dữ liệu và môi trường triển khai?

Không cần tạo interface cho mọi helper nhỏ. **Tạo port khi cần ổn định một ranh giới và khi có một hợp đồng thật sự có ý nghĩa đối với phần trong.**

## 27. Tổng kết

**Adapter có thể thay thế khi use case không thể phân biệt chúng về những cam kết nghiệp vụ mà port đã công bố.** Cùng chữ ký `implements` chỉ là điểm khởi đầu; còn phải giữ outcome, invariant, dữ liệu khôi phục, version, uniqueness, lỗi và độ nhất quán trong bối cảnh hoạt động thực.

Trong Clean Architecture:

- **Domain** nắm chính sách và trạng thái hợp lệ.
- **Use case** điều phối một mục tiêu, gọi port bằng ngôn ngữ nghiệp vụ.
- **Port** mô tả khả năng và bảo đảm mà phần trong cần.
- **Adapter** ánh xạ representation và thực thi các bảo đảm đó bằng database, HTTP, queue hoặc công nghệ phù hợp.
- **Composition root** chọn và nối adapter cụ thể mà không chuyển lựa chọn đó vào use case.
- **Contract tests và integration tests** xác minh việc thay implementation có giữ nguyên hành vi hay không.

Mục tiêu không phải xóa bỏ mọi khác biệt công nghệ, mà là **không để sự khác biệt ấy làm thay đổi chính sách nghiệp vụ một cách ngầm định**. Khi một adapter không thể đáp ứng hậu điều kiện quan trọng, hãy cải thiện cơ chế hoặc điều chỉnh hợp đồng minh bạch, thay vì che giấu vi phạm sau một interface giống hệt.
