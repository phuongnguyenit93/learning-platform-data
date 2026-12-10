# Tránh generic repository quá rộng và tránh sao chép toàn bộ API của ORM

**Repository** giúp Use Case truy cập và lưu các đối tượng miền mà không cần biết SQL, ORM hay cách bố trí bảng. Nhưng không phải cứ tạo một interface có tên `IRepository<T>` là đã đạt được Dependency Inversion. Nếu interface đó chứa toàn bộ `where`, `include`, `orderBy`, `transaction` và `executeRaw` của ORM, phần lõi vẫn phải hiểu ngôn ngữ của công nghệ lưu trữ, chỉ là công nghệ ấy đã được đổi tên.

Bài này giải thích hai mùi thiết kế liên quan nhau:

1. **Generic Repository quá rộng:** một hợp đồng CRUD “dùng cho mọi Entity” phình thành hàng chục phương thức hoặc tùy chọn mà hầu hết Use Case không cần.
2. **ORM API leakage:** một Repository sao chép gần như nguyên vẹn API của Prisma, TypeORM, Hibernate, Entity Framework hoặc query builder khác; thay database/ORM vẫn buộc phải sửa Application.

Điểm đến không phải “cấm generic” mà là **thiết kế abstraction phù hợp với nhu cầu và bất biến nghiệp vụ**. Với lệnh thay đổi trạng thái, Repository thường xoay quanh **Aggregate Root**; với truy vấn danh sách hoặc báo cáo, một **read/query port** trả projection có thể hợp lý hơn. SQL/ORM, mapper, transaction kỹ thuật và tối ưu truy vấn vẫn nằm tại adapter.

Bài thuộc chương **Repository và Gateway**, trong module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu module, người học áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc nhằm tái cấu trúc hệ thống dễ thay đổi hơn.

**Mục tiêu học tập:** phát hiện abstraction quá tổng quát, nhận biết dấu hiệu sao chép ORM, thiết kế port hẹp theo Use Case, giữ invariant của Aggregate, tách nhu cầu đọc/ghi, xác định nơi triển khai transaction và kiểm thử cả hợp đồng lẫn hướng phụ thuộc.

## 1. Một interface “trừu tượng” vẫn có thể làm lộ ORM

Xét một hệ thống đào tạo có các Use Case: công bố khóa học, đổi tiêu đề, hủy ghi danh, duyệt bài học và hiển thị danh sách khóa học.

Nhóm phát triển muốn tránh import ORM trực tiếp nên tạo:

~~~typescript
// PHẢN VÍ DỤ: không phải port tốt cho application.
interface UniversalRepository<T> {
  findMany(options: {
    where?: unknown;
    include?: unknown;
    orderBy?: unknown;
    skip?: number;
    take?: number;
  }): Promise<T[]>;

  findFirst(options: unknown): Promise<T | null>;
  create(data: Partial<T>): Promise<T>;
  update(where: unknown, data: Partial<T>): Promise<T>;
  upsert(options: unknown): Promise<T>;
  deleteMany(where: unknown): Promise<number>;
  executeRaw(sql: string, params: unknown[]): Promise<unknown>;
  transaction<R>(work: (tx: unknown) => Promise<R>): Promise<R>;
}
~~~

Đây là một lớp mang tên “Repository”, nhưng Use Case vẫn phải tự xây `where/include/orderBy`, quyết định khi nào dùng `skip/take`, truyền `Partial<T>` và hiểu khái niệm giao dịch của ORM.

**Hậu quả:** khi ORM đổi cú pháp filter hoặc eager-loading, nhiều Use Case phải sửa. Khi Aggregate có quy tắc không được đổi trạng thái tùy ý, `update(where, Partial<T>)` tạo một lối đi vòng qua Domain Entity.

Abstraction chỉ có giá trị khi nó **che đi chi tiết không thuộc trách nhiệm của bên sử dụng**, đồng thời giữ lại những bảo đảm mà bên sử dụng thực sự cần.

## 2. Phân biệt ba vấn đề: generic, CRUD và ORM leakage

Ba hiện tượng này thường đi cùng nhau nhưng không hoàn toàn giống nhau.

| Hiện tượng | Ý nghĩa | Có luôn sai không? |
| --- | --- | --- |
| **Generic repository** | Dùng generic type để biểu diễn thao tác chung với nhiều loại đối tượng | Không; có thể hợp lý nếu contract hẹp và thật sự dùng chung ngữ nghĩa |
| **CRUD repository** | Định nghĩa các thao tác tạo/đọc/sửa/xóa | Không; phù hợp với một số ứng dụng dữ liệu đơn giản |
| **Sao chép ORM API** | Đưa truy vấn, lazy loading, transaction token hoặc kiểu ORM vào port của lõi | Thường là dấu hiệu sai ranh giới trong Clean Architecture |
| **Repository theo Aggregate** | Tập trung vào truy cập và lưu Aggregate Root với invariant/concurrency rõ | Thường hữu ích cho miền có hành vi |
| **Query/read port** | Trả DTO/projection theo mục tiêu đọc cụ thể | Hợp lý khi không cần nạp đầy đủ Aggregate |

Một `Repository<T>` chỉ gồm `getById(id)` và `save(entity)` có thể đủ cho một ứng dụng nhỏ. Vấn đề xuất hiện khi cố ép **mọi loại truy vấn và mọi thay đổi nghiệp vụ** vào cùng một bộ phương thức, hoặc khi kiểu dữ liệu tầng ngoài xuyên qua interface.

### Generic không tự tạo tính tái sử dụng có ý nghĩa

Hai Repository cùng có hàm `findById()` chưa chắc có cùng hợp đồng. Ví dụ:

- `CourseRepository.findById()` cần khôi phục đầy đủ Course Aggregate và version để kiểm tra điều kiện publish.
- `EnrollmentRepository.findById()` có thể phải giới hạn theo người học sở hữu và trạng thái.
- `PaymentRepository.findById()` có thể có quy tắc bảo mật, dữ liệu nhạy cảm, consistency và cách phục hồi lỗi khác.

Nếu generic abstraction che mất các khác biệt đó, việc “dùng lại mã” có thể làm giảm tính đúng đắn. **Tái sử dụng tốt là tái sử dụng ngữ nghĩa phù hợp**, không đơn thuần dùng chung tên phương thức.

## 3. Cách sao chép toàn bộ ORM API làm phụ thuộc bị đảo ngược giả

Xem một interface định nghĩa trong `application/ports` nhưng tham số lại dùng type của Prisma:

~~~typescript
// PHẢN VÍ DỤ: application import kiểu thuộc ORM.
import type { Prisma } from "@prisma/client";

export interface CourseRepository {
  findMany(
    args: Prisma.CourseFindManyArgs
  ): Promise<Prisma.CourseGetPayload<Prisma.CourseDefaultArgs>[]>;

  update(
    args: Prisma.CourseUpdateArgs
  ): Promise<unknown>;
}
~~~

Dù implementation được inject qua constructor, **mã nguồn application vẫn phụ thuộc vào package ORM**. Thay một decorator, schema relation hoặc enum kỹ thuật có thể tác động trực tiếp đến Use Case.

Một dạng khác không import ORM type nhưng vẫn sao chép ý tưởng:

~~~typescript
// VẪN ĐÁNG NGỜ: không import Prisma nhưng mô phỏng API của nó.
interface CourseRepository {
  findMany(args: {
    select?: Record<string, boolean>;
    include?: Record<string, boolean>;
    where?: Record<string, unknown>;
    orderBy?: Record<string, "asc" | "desc">;
  }): Promise<unknown[]>;
}
~~~

Tên kiểu đã được đổi nhưng consumer vẫn phải **xây câu truy vấn theo cách của ORM**. Đây là *semantic leakage*: sự phụ thuộc về khái niệm vẫn tồn tại dù không có import trực tiếp.

**Phép thử:** nếu thay Prisma bằng SQL thuần, MongoDB hoặc một service ngoài mà phải sửa rất nhiều `where/include` trong Use Case, port chưa cách ly công nghệ hiệu quả.

## 4. Dependency Rule: ai được phép biết model và API nào?

~~~mermaid
flowchart TB
    UI["HTTP / CLI Controller"] --> UC["Use Case"]
    UC --> ENT["Course Aggregate<br/>Domain"]
    UC --> PORT["CourseRepository port<br/>Application"]
    UC --> READ["CourseCatalogReader port<br/>Application"]
    SQL["SQL / ORM Adapter"] --> PORT
    SQL --> ENT
    QUERY["Catalog Query Adapter"] --> READ
    ROOT["Composition Root"] --> UC
    ROOT --> SQL
    ROOT --> QUERY
~~~

Mũi tên biểu diễn **phụ thuộc mã nguồn**. Khi Use Case gọi `CourseRepository.save()`, implementation có thể chạy SQL ở runtime; việc này không có nghĩa Use Case được phép import `PrismaClient`.

Phân vai:

- **Domain:** giữ Entity, Value Object, invariant và hành vi như `Course.publish()`.
- **Application:** giữ Use Case và các port theo nhu cầu (ví dụ `findOwnedById`, `saveIfVersionMatches`).
- **Persistence adapter:** biết bảng, ORM, schema, transaction kỹ thuật và mapper row ↔ Aggregate.
- **Read adapter:** tối ưu projection và truy vấn danh sách theo contract đọc.
- **Composition root:** khởi tạo adapter, truyền implementation vào Use Case.
- **HTTP adapter:** chuyển request thành input, output thành response; không sửa Course trực tiếp.

Không bắt buộc mọi Repository interface phải nằm trong thư mục application. Có mô hình DDD đặt Repository abstraction gần Aggregate trong domain. Điều quan trọng là **interface thuộc phía chính sách sử dụng nó và không chứa kiểu công nghệ của adapter**.

## 5. Bắt đầu từ Use Case thay vì từ bảng database

Trước khi thiết kế interface, hãy mô tả **công việc người dùng muốn hoàn thành**.

Ví dụ hai mục tiêu:

**Use Case A — Công bố khóa học do người quản trị sở hữu.**

- Nhận `courseId` và `actorId` đã xác thực.
- Tải Course với toàn bộ dữ liệu cần kiểm tra readiness.
- Entity bảo đảm Course đang DRAFT và đã có ít nhất một bài học.
- Lưu trạng thái mới, tránh ghi đè nếu phiên bản đã thay đổi.

**Use Case B — Khám phá khóa học đã công bố.**

- Nhận từ khóa, category, giới hạn kết quả và cursor.
- Trả danh sách card: ID, tên, trình độ, không cần nạp toàn bộ Lesson.
- Phân trang ổn định và không trả khóa học chưa được công bố.

Hai Use Case này đều nói về “Course”, nhưng **không nên có cùng nhu cầu dữ liệu và consistency**.

| Mục tiêu | Dữ liệu cần | Port hợp lý |
| --- | --- | --- |
| Công bố khóa học | Course Aggregate, version, lưu có điều kiện | `CourseRepository` |
| Danh sách khóa học | Projection cho thẻ, bộ lọc theo nghĩa sản phẩm | `CourseCatalogReader` |
| Thống kê doanh thu | Aggregate số liệu theo kỳ | `RevenueReportReader` |
| Lịch sử duyệt nội dung | Sự kiện/snapshot đánh giá | `CourseReviewHistoryReader` hoặc port phù hợp |

**Không cần chuyển cả bốn mục tiêu thành bốn method `findMany({ where, include })` của một generic Repository.** Tên và contract nên thể hiện nhu cầu ứng dụng.

## 6. Thiết kế Repository cho Aggregate Root

Trong ví dụ, Course là **Aggregate Root** quản lý trạng thái công bố và danh sách lesson ID. Use Case muốn thay đổi trạng thái phải đi qua hành vi của Course.

Port hẹp:

~~~typescript
// application/ports/CourseRepository.ts
import { Course } from "../../domain/Course";

export type LoadedCourse = Readonly<{
  course: Course;
  version: number;
}>;

export type SaveCourseResult = "SAVED" | "VERSION_CONFLICT";

export interface CourseRepository {
  findOwnedById(
    courseId: string,
    ownerId: string
  ): Promise<LoadedCourse | null>;

  saveIfVersionMatches(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseResult>;
}
~~~

Lý do có từng phương thức:

- `findOwnedById()` thể hiện **phạm vi truy cập có chủ sở hữu**: Use Case có thể trả kết quả không tiết lộ việc Course của người khác có tồn tại hay không.
- Trả `Course` thay vì row giúp Use Case gọi hành vi miền.
- Trả `version` để bảo vệ concurrency khi save.
- `saveIfVersionMatches()` nêu một **bảo đảm cần thiết**, không phải API của transaction manager.

Port không có `include`, `where`, `orderBy`, `prismaTransaction` hay `updateMany`. Đây không phải hạn chế tùy tiện: Use Case không cần biết các khái niệm đó để đạt mục tiêu.

### Quyền truy cập còn cần chính sách phía trong

Điều kiện `ownerId` trong port không thay thế authorization. Use Case phải quyết định **actor có quyền thực hiện hành động nào**, từ nguồn danh tính đáng tin cậy; adapter bảo đảm không lấy/lưu nhầm tài nguyên qua điều kiện truy vấn.

Ví dụ cho phép quản trị viên hệ thống công bố khóa học của người khác sẽ đòi **một chính sách phân quyền rõ**, không chỉ thay `ownerId` thành `"*"` trong input.

## 7. Entity Course tự bảo vệ việc công bố

~~~typescript
// domain/Course.ts
export type CourseStatus = "DRAFT" | "PUBLISHED";

export type CourseSnapshot = Readonly<{
  id: string;
  ownerId: string;
  title: string;
  status: CourseStatus;
  lessonIds: readonly string[];
}>;

export type PublicationReadiness =
  | "READY"
  | "ALREADY_PUBLISHED"
  | "NO_LESSONS";

export class Course {
  #status: CourseStatus;
  readonly #lessonIds: readonly string[];

  constructor(
    readonly id: string,
    readonly ownerId: string,
    readonly title: string,
    status: CourseStatus,
    lessonIds: readonly string[]
  ) {
    if (![id, ownerId, title].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      throw new Error("INVALID_COURSE_DATA");
    }

    if (status !== "DRAFT" && status !== "PUBLISHED") {
      throw new Error("INVALID_COURSE_STATUS");
    }

    if (lessonIds.some(id => !id.trim()) ||
        new Set(lessonIds).size !== lessonIds.length ||
        (status === "PUBLISHED" && lessonIds.length === 0)) {
      throw new Error("INVALID_COURSE_LESSONS");
    }

    this.#status = status;
    this.#lessonIds = Object.freeze([...lessonIds]);
  }

  publicationReadiness(): PublicationReadiness {
    if (this.#status !== "DRAFT") return "ALREADY_PUBLISHED";
    if (this.#lessonIds.length === 0) return "NO_LESSONS";
    return "READY";
  }

  publish(): void {
    if (this.publicationReadiness() !== "READY") {
      throw new Error("COURSE_NOT_READY_TO_PUBLISH");
    }
    this.#status = "PUBLISHED";
  }

  snapshot(): CourseSnapshot {
    return Object.freeze({
      id: this.id,
      ownerId: this.ownerId,
      title: this.title,
      status: this.#status,
      lessonIds: Object.freeze([...this.#lessonIds])
    });
  }
}
~~~

Điểm cần quan sát:

- `Course.publish()` là hành vi miền, không phải `repository.update({status:"PUBLISHED"})`.
- Danh sách lesson được sao chép và đóng băng để không bị sửa qua alias.
- Constructor bảo vệ trạng thái đã khôi phục; bản ghi database không hợp lệ không thể vô tư đi qua.
- Các cột `publication_state`, `version` hoặc chi tiết ORM không xuất hiện trong Domain.
- Snapshot là dữ liệu miền có thể đọc, không phải row để lưu trực tiếp theo schema.

**Giới hạn ví dụ:** một hệ thống thật có thể cần trạng thái khóa học phong phú hơn, kiểm duyệt trước công bố, domain events và lesson data đầy đủ. Việc mở rộng chính sách đó không làm cho `Course` cần import ORM.

## 8. Use Case dùng đúng hai phương thức mà nó cần

~~~typescript
// application/PublishCourse.ts
import { CourseRepository } from "./ports/CourseRepository";

export type PublishCourseInput = Readonly<{
  courseId: string;
  actorId: string;
}>;

export type PublishCourseResult =
  | Readonly<{ kind: "PUBLISHED"; courseId: string }>
  | Readonly<{
      kind: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "NOT_FOUND_OR_FORBIDDEN"
        | "ALREADY_PUBLISHED"
        | "NO_LESSONS"
        | "VERSION_CONFLICT";
    }>;

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(
    input: PublishCourseInput
  ): Promise<PublishCourseResult> {
    if (![input.courseId, input.actorId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    const loaded = await this.courses.findOwnedById(
      input.courseId,
      input.actorId
    );

    if (!loaded) {
      return { kind: "REJECTED", reason: "NOT_FOUND_OR_FORBIDDEN" };
    }

    const readiness = loaded.course.publicationReadiness();

    if (readiness === "ALREADY_PUBLISHED") {
      return { kind: "REJECTED", reason: "ALREADY_PUBLISHED" };
    }

    if (readiness === "NO_LESSONS") {
      return { kind: "REJECTED", reason: "NO_LESSONS" };
    }

    // Không ghi trực tiếp status bằng một Partial<Course>.
    loaded.course.publish();

    const saved = await this.courses.saveIfVersionMatches(
      loaded.course,
      loaded.version
    );

    if (saved === "VERSION_CONFLICT") {
      return { kind: "REJECTED", reason: "VERSION_CONFLICT" };
    }

    return { kind: "PUBLISHED", courseId: loaded.course.id };
  }
}
~~~

Use Case này không chứa một câu `where`, `include` hoặc `transaction.$queryRaw` nào. Người đọc thấy rõ thứ tự: **kiểm tra input → lấy Aggregate đúng phạm vi → hỏi domain → đổi trạng thái qua hành vi miền → yêu cầu save có version**.

Một lời gọi `saveIfVersionMatches()` có thể thất bại vì lỗi hạ tầng, timeout hoặc không biết commit đã thành công chưa. Những lỗi đó **không** nên được chuyển vô điều kiện thành `VERSION_CONFLICT`. Đây là ví dụ nền về contract; nếu API cần retry an toàn sau mất kết nối, phải có thêm idempotency/tra cứu kết quả theo yêu cầu.

### Authorization trong ví dụ

Mã giả định `actorId` đến từ principal đã xác thực và chỉ chủ sở hữu được công bố. Nếu nghiệp vụ có vai trò biên tập viên/quản trị viên, Use Case phải dùng policy phân quyền phù hợp; không thể chỉ cho client truyền bất kỳ `actorId` nào.

## 9. Persistence adapter biết ORM hoặc SQL, Domain thì không

Repository implementation là nơi được phép biết **schema, SQL, ORM API và Domain Model**, bởi nó nằm ở vòng ngoài.

Một interface DB ở adapter có thể tự dùng generic để giảm lặp kỹ thuật:

~~~typescript
// adapters/persistence/SqlExecutor.ts
export interface SqlExecutor {
  oneOrNone<T>(
    statement: string,
    parameters: readonly unknown[]
  ): Promise<T | null>;

  execute(
    statement: string,
    parameters: readonly unknown[]
  ): Promise<{ rowCount: number }>;
}
~~~

**Đây là generic ở lớp kỹ thuật**, không bị inject trực tiếp vào Use Case. SQL adapter sử dụng nó để hiện thực một port có ý nghĩa miền. Nếu sau này chuyển query runner, phần thay đổi chủ yếu nằm tại adapter.

### Mapper: row → Aggregate

~~~typescript
// adapters/persistence/courseRowMapper.ts
import { Course, CourseStatus } from "../../domain/Course";

export type CourseRow = Readonly<{
  course_id: string;
  owner_id: string;
  title: string;
  publication_state: string;
  lesson_ids: unknown;
  version: number;
}>;

export class InvalidCourseRow extends Error {
  constructor() {
    super("INVALID_PERSISTED_COURSE");
  }
}

function toDomainStatus(value: string): CourseStatus {
  switch (value) {
    case "draft": return "DRAFT";
    case "published": return "PUBLISHED";
    default: throw new InvalidCourseRow();
  }
}

export function toCourse(row: CourseRow): Course {
  if (!Number.isSafeInteger(row.version) || row.version < 0 ||
      typeof row.course_id !== "string" ||
      typeof row.owner_id !== "string" ||
      typeof row.title !== "string" ||
      typeof row.publication_state !== "string" ||
      !Array.isArray(row.lesson_ids) ||
      !row.lesson_ids.every(id => typeof id === "string")) {
    throw new InvalidCourseRow();
  }

  return new Course(
    row.course_id,
    row.owner_id,
    row.title,
    toDomainStatus(row.publication_state),
    row.lesson_ids
  );
}

function assertNever(_status: never): never {
  throw new Error("UNMAPPED_COURSE_STATUS");
}

export function toStoredStatus(
  status: CourseStatus
): "draft" | "published" {
  switch (status) {
    case "DRAFT": return "draft";
    case "PUBLISHED": return "published";
    default: return assertNever(status);
  }
}
~~~

Nếu SQL driver trả JSONB dưới dạng chuỗi thay vì array, adapter phải decode theo hợp đồng thật. Khai báo `oneOrNone<CourseRow>()` không tự kiểm chứng kiểu dữ liệu runtime; một dự án có nguy cơ lệch schema nên dùng decoder từ `unknown` hoặc validator tại adapter.

**Điều cần giữ:** Domain Entity không biết `publication_state`, `lesson_ids`, `rowCount` hay cách DB lưu JSONB. Mapper quyết định cách dữ liệu lưu trữ được chuyển sang mô hình miền.

## 10. Hiện thực Repository với version check và query có tham số

~~~typescript
// adapters/persistence/SqlCourseRepository.ts
import {
  CourseRepository,
  LoadedCourse,
  SaveCourseResult
} from "../../application/ports/CourseRepository";
import { Course } from "../../domain/Course";
import { SqlExecutor } from "./SqlExecutor";
import {
  CourseRow, toCourse, toStoredStatus
} from "./courseRowMapper";

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly sql: SqlExecutor) {}

  async findOwnedById(
    courseId: string,
    ownerId: string
  ): Promise<LoadedCourse | null> {
    const row = await this.sql.oneOrNone<CourseRow>(
      "SELECT course_id, owner_id, title, publication_state, " +
      "lesson_ids, version " +
      "FROM courses " +
      "WHERE course_id = $1 AND owner_id = $2",
      [courseId, ownerId]
    );

    if (!row) return null;

    return {
      course: toCourse(row),
      version: row.version
    };
  }

  async saveIfVersionMatches(
    course: Course,
    expectedVersion: number
  ): Promise<SaveCourseResult> {
    const value = course.snapshot();

    const write = await this.sql.execute(
      "UPDATE courses " +
      "SET publication_state = $3, version = version + 1 " +
      "WHERE course_id = $1 AND owner_id = $2 " +
      "AND version = $4",
      [
        value.id,
        value.ownerId,
        toStoredStatus(value.status),
        expectedVersion
      ]
    );

    return write.rowCount === 1
      ? "SAVED"
      : "VERSION_CONFLICT";
  }
}
~~~

Đây là SQL minh họa giả định schema có `courses(course_id, owner_id, title, publication_state, lesson_ids, version)`, driver hỗ trợ placeholder `$1` và `rowCount`. SQL dùng tham số thay vì nội suy dữ liệu người dùng.

**Bảo đảm của phương thức save trong ví dụ:** cập nhật trạng thái và version chỉ khi `course_id + owner_id + expectedVersion` khớp. Nếu một request khác đã thay version, kết quả là conflict. Nếu bản ghi bị xóa giữa lúc đọc và ghi, kết quả cũng bị quy về conflict theo contract này; muốn phân biệt nên thay contract một cách có chủ đích.

### Vì sao SQL adapter có thể “rộng” hơn port?

Adapter có thể dùng Query Builder, batch operation, lock, transaction, logging và retry nội bộ để thực hiện hợp đồng. **Nó là nơi phù hợp để hiểu công nghệ.** Không cần giấu ORM hoàn toàn trong toàn dự án; chỉ cần ngăn API của nó lan vào tầng chính sách.

### Vấn đề transaction và aggregate nhiều bảng

Nếu Course Aggregate có Lesson ở bảng riêng và khi công bố cần ghi thêm một outbox event, adapter hoặc một `CoursePublicationCommitter` có thể cần transaction nguyên tử. Ví dụ này chỉ UPDATE Course status; không ngầm chứng minh lưu aggregate nhiều bảng là nguyên tử.

Khi không thể cung cấp bảo đảm ghi theo contract, phải thay thiết kế port hoặc implementation, không trả “SAVED” chỉ vì một trong nhiều câu SQL thành công.

## 11. Query/read port: không bắt mọi màn hình nạp Aggregate

Danh sách khóa học đã công bố là một **mục tiêu đọc**. Nó không cần khôi phục `Course` cùng toàn bộ Lesson chỉ để vẽ 20 thẻ khóa học.

Một port phù hợp:

~~~typescript
// application/queries/CourseCatalogReader.ts
export type PublishedCourseQuery = Readonly<{
  keyword?: string;
  categoryId?: string;
  limit: number;
  cursor?: string;
}>;

export type CourseCard = Readonly<{
  courseId: string;
  title: string;
  level: "BASIC" | "INTERMEDIATE" | "ADVANCED";
}>;

export type CourseCardPage = Readonly<{
  items: ReadonlyArray<CourseCard>;
  nextCursor: string | null;
}>;

export interface CourseCatalogReader {
  listPublished(
    query: PublishedCourseQuery
  ): Promise<CourseCardPage>;
}
~~~

Port diễn đạt **tìm khóa học đã công bố theo từ khóa và category**, không nói về `Prisma.CourseWhereInput`, `include: { lessons:true }` hoặc cú pháp SQL.

`CourseCard` là read projection: nó **không có phương thức `publish()`** và không được đem vào Use Case ghi để sửa trạng thái. Các bất biến ghi vẫn thuộc Course Aggregate.

### “Tách đọc và ghi” không bắt buộc kiến trúc CQRS phức tạp

Một database duy nhất vẫn có thể cấp dữ liệu cho cả `CourseRepository` và `CourseCatalogReader`. Tách port chỉ để **trách nhiệm và yêu cầu dữ liệu khác nhau không làm phình interface**.

Nếu dự án nhỏ chỉ cần một vài truy vấn đơn giản, không bắt buộc tạo một hệ thống CQRS có event bus hoặc read database riêng. Đừng thay một generic repository lớn bằng hàng trăm lớp trống không có lý do thay đổi độc lập.

## 12. Đặt bộ lọc, sắp xếp và phân trang ở mức ngôn ngữ sản phẩm

Một cám dỗ phổ biến là đưa toàn bộ filter của ORM ra công khai:

~~~typescript
// PHẢN VÍ DỤ: UI và Use Case phải học cú pháp ORM.
await courseRepository.findMany({
  where: {
    publication_state: "published",
    OR: [{ title: { contains: keyword } }]
  },
  include: { lessons: true },
  orderBy: [{ published_at: "desc" }, { course_id: "desc" }]
});
~~~

Tốt hơn, Use Case gọi:

~~~typescript
const page = await courseCatalog.listPublished({
  keyword: normalizedKeyword,
  categoryId,
  limit: 20,
  cursor
});
~~~

Cách chuyển từ `PublishedCourseQuery` sang SQL/ORM query thuộc read adapter. Adapter có thể thay cách search (full text, indexing, trigram, search service) mà port vẫn giữ nghĩa “tìm khóa học đã công bố”.

### Giới hạn bộ lọc để tránh port “vạn năng”

Thay vì:

~~~typescript
interface Filter {
  field: string;
  operator: string;
  value: unknown;
}

interface GenericSearch {
  search(filters: Filter[], include: string[], sort: unknown): Promise<unknown[]>;
}
~~~

hãy dùng các thuộc tính thực sự được sản phẩm hỗ trợ: `keyword`, `categoryId`, `level`, `limit`. Một filter tự do với tên cột và operator có thể gây lộ schema, lỗi truy vấn, chi phí bất ngờ hoặc vấn đề bảo mật.

**Cần linh hoạt đến đâu thì thiết kế đúng mức đó.** Một ứng dụng tìm kiếm nâng cao có thể cần DSL truy vấn riêng; nếu có, DSL phải được sở hữu bằng ngôn ngữ sản phẩm và giới hạn thao tác, không chỉ sao chép `where` của ORM.

### Cursor và thứ tự kết quả

- Dùng sort key ổn định (ví dụ `publishedAt DESC, courseId DESC`), có tie-breaker.
- Cursor nên là opaque token theo contract; consumer không cần biết giá trị cột nội bộ.
- Adapter có trách nhiệm parse/validate và map cursor vào điều kiện truy vấn.
- `limit` nên có giới hạn hợp lý; không cho client tùy ý yêu cầu hàng triệu bản ghi.
- Khi dữ liệu cập nhật đồng thời, cần hiểu pagination có thể trùng/bỏ qua bản ghi; snapshot consistency nếu là yêu cầu bắt buộc phải được thiết kế rõ.

Không mặc định `skip/take` hay offset pagination của ORM là hợp đồng ứng dụng. Offset có thể đủ trong trường hợp nhỏ; cursor/keyset có thể phù hợp hơn với tập dữ liệu lớn hoặc thay đổi nhanh.

## 13. Vấn đề “include relation” và ranh giới Aggregate

Một generic repository thường có tùy chọn:

~~~typescript
// PHẢN VÍ DỤ: phía trong quyết định eager-load quan hệ ORM.
const course = await repo.findById(id, {
  include: {
    lessons: true,
    owner: true,
    enrollments: {
      include: { payments: true }
    }
  }
});
~~~

Nếu Use Case phải biết quan hệ và tên bảng để bảo đảm Course hợp lệ, abstraction đã rò rỉ.

Thay vào đó, Repository contract nên xác định **một Course Aggregate đầy đủ cho hành vi mà nó hỗ trợ**. Adapter có thể chọn join, nhiều query trong transaction, eager loading hoặc snapshot, nhưng kết quả phải đáp ứng bất biến.

Tuy nhiên, **không phải mọi đối tượng liên quan là thành phần của cùng Aggregate**:

- Lesson có thể là Entity con trong Course Aggregate, nếu Course chịu trách nhiệm các invariant liên quan.
- Enrollment của từng học viên có thể là Aggregate khác, chỉ liên kết qua Course ID.
- Payment thường có vòng đời và quy tắc nhất quán riêng, không cần luôn tải trong Course.

Không thiết kế Aggregate bằng cách đi theo toàn bộ foreign key graph. Điều đó tạo aggregate quá lớn và repository nặng.

### N+1 queries không phải lý do để lộ ORM API

Nếu adapter tải từng Lesson riêng và phát sinh N+1, giải pháp có thể là **tối ưu implementation** hoặc bổ sung một **port batch/projection có nghĩa**. Không cần trả `includeRelations: string[]` cho mọi Use Case.

Đọc một Aggregate hợp lệ, đọc danh sách thẻ khóa học và đọc báo cáo tổng hợp là **ba trường hợp khác**; để chúng dùng contract riêng có thể làm hiệu năng dễ tối ưu hơn.

## 14. Cấm cập nhật `Partial<Entity>` mà bỏ qua hành vi miền

Một trong những API nguy hiểm nhất của generic repository trong miền có invariant là:

~~~typescript
// PHẢN VÍ DỤ
await genericRepo.update(courseId, {
  status: "PUBLISHED"
});
~~~

Nếu Domain quy định “Course chỉ publish khi có bài học”, đoạn này có thể thay trực tiếp cột trạng thái mà không gọi `Course.publish()`.

Một dạng tinh vi hơn:

~~~typescript
// PHẢN VÍ DỤ: request body được áp vào Entity.
const data = request.body as Partial<Course>;
await repository.update(input.courseId, data);
~~~

Rủi ro gồm:

- **Mass assignment:** client tự đổi `ownerId`, `status` hoặc các field nội bộ.
- **Bypass invariant:** không đi qua method có tên của Aggregate.
- **Lost update:** ghi đè field không liên quan bằng snapshot cũ.
- **Kết quả khó kiểm chứng:** Use Case không thể diễn đạt rõ chuyển trạng thái nào đã xảy ra.

Với Use Case có nghiệp vụ, ưu tiên:

~~~typescript
const loaded = await courses.findOwnedById(courseId, actorId);
if (!loaded) return { kind: "REJECTED", reason: "NOT_FOUND_OR_FORBIDDEN" };

loaded.course.publish();

const result = await courses.saveIfVersionMatches(
  loaded.course,
  loaded.version
);
~~~

**Ngoại lệ có chủ đích:** thao tác batch kỹ thuật như migration, maintenance hoặc bulk import có thể chạy SQL set-based trực tiếp trong infrastructure theo chính sách vận hành phù hợp. Đó không có nghĩa mọi Use Case thông thường được phép bỏ qua Entity để thao tác với các cột tùy ý.

## 15. Xử lý lỗi theo contract, không theo exception của ORM

Use Case cần biết **ý nghĩa** của kết quả, không cần biết tên exception ORM.

| Trường hợp | Nghĩa với Use Case | Không nên rò ra |
| --- | --- | --- |
| Không tìm thấy Course trong phạm vi actor | `null` / `NOT_FOUND_OR_FORBIDDEN` | `P2025`, SQL `NO_DATA_FOUND` |
| Version thay đổi khi save | `VERSION_CONFLICT` | Driver-specific row lock exception |
| Course không đủ Lesson | `NO_LESSONS` từ Domain | Constraint/message ORM |
| Database không kết nối được | Lỗi hạ tầng/transient cần xử lý ở boundary | Connection string, stack trace nhạy cảm |
| Timeout sau khi gửi commit | **Kết quả có thể chưa xác định** | Không được tự tuyên bố “chưa lưu” |
| Row persisted sai invariant | Lỗi dữ liệu/contract persistence | Không giả thành Course trống hợp lệ |

**Không** viết:

~~~typescript
// PHẢN VÍ DỤ: gộp lỗi kết nối và not found.
try {
  return await orm.course.findUnique({ where: { id } });
} catch {
  return null;
}
~~~

Lỗi “không thể truy cập dữ liệu” không đồng nghĩa “đối tượng không tồn tại”. Một adapter tốt phân biệt không tìm thấy, conflict, lỗi chuyển đổi dữ liệu và lỗi kỹ thuật.

Không nên cho port trả nguyên ORM exception hoặc một union lỗi dài theo tên code của provider. Khi Use Case thật sự cần quyết định retry hoặc conflict, hãy định nghĩa kết quả có **ngữ nghĩa ổn định** và chuyển đổi trong adapter.

## 16. Unit of Work và transaction: tránh lộ `Prisma.TransactionClient`

Một anti-pattern phổ biến:

~~~typescript
// PHẢN VÍ DỤ: Use Case biết cách tạo ORM transaction.
await prisma.$transaction(async tx => {
  const row = await tx.course.findUnique(/* ... */);
  await tx.course.update(/* ... */);
  await tx.outboxEvent.create(/* ... */);
});
~~~

Nếu logic giao dịch này nằm trực tiếp trong Use Case, mã chính sách bị buộc biết ORM, schema và cách tạo transaction.

Có nhiều cách thiết kế hợp lý tùy mục tiêu:

**Lựa chọn A — Repository tự đảm bảo transaction trong phạm vi Aggregate.** Nếu chỉ một Course cần được cập nhật, Repository implementation có thể commit nguyên tử các bảng của Course.

**Lựa chọn B — Port một thao tác nghiệp vụ nguyên tử.** Nếu công bố Course phải ghi event outbox cùng một transaction, define contract:

~~~typescript
// application/ports/CoursePublicationCommitter.ts
import { Course } from "../../domain/Course";

export type CoursePublishedEvent = Readonly<{
  eventId: string;
  courseId: string;
  occurredAtEpochMs: number;
}>;

export interface CoursePublicationCommitter {
  commitPublishedCourse(
    course: Course,
    expectedVersion: number,
    event: CoursePublishedEvent
  ): Promise<"SAVED" | "VERSION_CONFLICT">;
}
~~~

Adapter hiện thực **UPDATE Course + INSERT Outbox** trong một transaction; Use Case chỉ yêu cầu năng lực nguyên tử. Ví dụ này là một **thiết kế thay thế/tiến hóa** so với port `saveIfVersionMatches()`, không nhất thiết phải dùng đồng thời cả hai.

**Lựa chọn C — Unit of Work abstraction.** Khi nhiều Aggregate hoặc thao tác cần một ranh giới giao dịch rõ ràng, có thể đặt Unit of Work interface ở Application. Nhưng không nên sao chép toàn bộ API transaction của ORM vào nó.

### Không đưa HTTP provider vào SQL transaction một cách vô thức

Transaction database không thể rollback email hoặc khoản thanh toán đã xảy ra ở provider bên ngoài. Nếu Use Case liên quan Gateway có side effect, cần outbox, idempotency, saga/compensation hoặc mô hình trạng thái thích hợp; Repository generic không giải quyết vấn đề phân tán này.

## 17. Khi nào generic repository vẫn hợp lý?

**Không có quy tắc cấm generic.** Generic hữu ích nếu trừu tượng nhỏ thực sự bảo vệ được một nhu cầu chung:

~~~typescript
// Ví dụ kỹ thuật dùng BÊN TRONG persistence adapter.
interface RowStore<Row, Key> {
  load(key: Key): Promise<Row | null>;
  write(key: Key, row: Row): Promise<void>;
}
~~~

Nếu `RowStore` chỉ được dùng trong infrastructure, nó có thể giúp chia sẻ code truy xuất, log, batching hoặc định dạng thông dụng mà **không kéo API này vào Application**.

Một interface phía trong dùng chung cũng có thể hợp lý trong miền CRUD đơn giản:

~~~typescript
interface ReadOnlyRepository<Entity, Id> {
  findById(id: Id): Promise<Entity | null>;
}
~~~

Nhưng cần tự hỏi:

- Các Entity có cùng cơ chế identity và quyền truy cập không?
- Trả nguyên Entity có đảm bảo dữ liệu hợp lệ theo Aggregate không?
- Truy vấn này có cùng consistency requirement không?
- Có cần hạn chế theo actor/tenant hoặc trạng thái?
- Khi mỗi Repository đòi một method khác, generic base có đang trở thành một lớp giả tạo?

**Hạn chế nguy hiểm nhất** không nằm ở dấu `<T>`; nó nằm ở việc abstraction yêu cầu Use Case biết *cách truy vấn/lưu* thay vì *mục tiêu muốn đạt*.

### Generic bên ngoài và port đặc thù bên trong có thể cùng tồn tại

~~~mermaid
flowchart LR
    UC["PublishCourse Use Case"] --> P["CourseRepository port<br/>theo ngữ nghĩa miền"]
    A["SqlCourseRepository adapter"] --> P
    A --> G["Generic SQL helper<br/>nội bộ adapter"]
    G --> DB[("Database")]
~~~

Đây thường là sự cân bằng tốt: **tái sử dụng kỹ thuật ở adapter**, **hợp đồng chuyên biệt ở ranh giới chính sách**.

## 18. Gateway cũng không nên sao chép toàn bộ API của SDK

Bài tập trung Repository, nhưng cùng mùi thiết kế xảy ra với Gateway.

~~~typescript
// PHẢN VÍ DỤ: Gateway chỉ đổi tên HTTP client.
interface PaymentGateway {
  request(
    method: "GET" | "POST",
    url: string,
    body?: unknown
  ): Promise<ProviderResponse>;
}
~~~

Use Case vẫn biết route, payload và trạng thái provider. Một Gateway tốt thường nêu thao tác có ý nghĩa như:

~~~typescript
type CaptureOutcome =
  | Readonly<{ kind: "CAPTURED"; reference: string }>
  | Readonly<{ kind: "DECLINED"; reason: string }>
  | Readonly<{ kind: "PENDING"; reference: string }>;

interface PaymentCaptureGateway {
  capture(input: Readonly<{
    paymentId: string;
    idempotencyKey: string;
    amountMinor: number;
    currency: "VND" | "USD";
  }>): Promise<CaptureOutcome>;
}
~~~

Adapter chuyển kết quả provider thành `CaptureOutcome`, không đưa SDK response vào Application. Với lỗi timeout không biết đã capture chưa, contract/workflow phải xử lý kết quả không xác định và retry an toàn; không gộp timeout thành DECLINED.

**Repository là abstraction truy cập đối tượng miền; Gateway là cổng tương tác theo năng lực bên ngoài.** Cả hai đều nên hướng theo nhu cầu consumer thay vì sao chép API của công cụ triển khai.

## 19. Kiểm thử Use Case bằng fake Repository nhỏ

Một port hẹp giúp kiểm thử nhanh, dễ hiểu và không cần chạy PostgreSQL/ORM.

### Fixture

~~~typescript
// tests/PublishCourse.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course } from "../domain/Course";
import { PublishCourse } from "../application/PublishCourse";
import {
  CourseRepository, SaveCourseResult
} from "../application/ports/CourseRepository";

function fixture(
  course: Course | null,
  saveOutcome: SaveCourseResult = "SAVED"
) {
  const calls: string[] = [];

  const repository: CourseRepository = {
    findOwnedById: async () => {
      calls.push("find");
      return course ? { course, version: 11 } : null;
    },
    saveIfVersionMatches: async () => {
      calls.push("save");
      return saveOutcome;
    }
  };

  return {
    useCase: new PublishCourse(repository),
    calls
  };
}
~~~

### Kiểm tra đầu vào: không được gọi port

~~~typescript
test("input rỗng không truy cập repository", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course);

  const result = await useCase.execute({
    courseId: "",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "INVALID_INPUT"
  });
  assert.deepEqual(calls, []);
});
~~~

### Course không đủ điều kiện: không save

~~~typescript
test("khóa học chưa có bài thì không ghi", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", []
  );
  const { useCase, calls } = fixture(course);

  const result = await useCase.execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "NO_LESSONS"
  });
  assert.deepEqual(calls, ["find"]);
  assert.equal(course.snapshot().status, "DRAFT");
});
~~~

### Thành công: Entity đổi trạng thái trước khi save

~~~typescript
test("đúng điều kiện mới lưu Course đã publish", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course);

  const result = await useCase.execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "PUBLISHED",
    courseId: "course-1"
  });
  assert.deepEqual(calls, ["find", "save"]);
  assert.equal(course.snapshot().status, "PUBLISHED");
});
~~~

### Version conflict: không báo công bố thành công

~~~typescript
test("xung đột version được trả rõ", async () => {
  const course = new Course(
    "course-1", "owner-1", "Clean Architecture",
    "DRAFT", ["lesson-1"]
  );
  const { useCase, calls } = fixture(course, "VERSION_CONFLICT");

  const result = await useCase.execute({
    courseId: "course-1",
    actorId: "owner-1"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "VERSION_CONFLICT"
  });
  assert.deepEqual(calls, ["find", "save"]);
});
~~~

**Giới hạn của fake test:** object `Course` đã mutate trong bộ nhớ trước khi fake save trả conflict; điều đó không chứng minh database đã thay đổi. Sau conflict phải bỏ snapshot cũ, tải lại Aggregate nếu muốn tiếp tục. Fake test chứng minh **Use Case gọi đúng port và xử lý outcome**, không chứng minh SQL adapter thực sự chống lost update.

## 20. Contract test cho Repository và integration test với database

Các bảo đảm quan trọng nhất của Repository nằm ở implementation: khôi phục Aggregate hợp lệ, lưu đúng phạm vi và concurrency.

Một contract test (mã TypeScript minh họa):

~~~typescript
// tests/contracts/CourseRepositoryContract.ts
import assert from "node:assert/strict";
import { CourseRepository } from "../../application/ports/CourseRepository";

export async function verifyPublishVersionContract(
  repository: CourseRepository,
  seededCourseId: string,
  ownerId: string
): Promise<void> {
  const first = await repository.findOwnedById(seededCourseId, ownerId);
  const second = await repository.findOwnedById(seededCourseId, ownerId);

  assert.ok(first);
  assert.ok(second);

  first.course.publish();
  assert.equal(
    await repository.saveIfVersionMatches(first.course, first.version),
    "SAVED"
  );

  second.course.publish();
  assert.equal(
    await repository.saveIfVersionMatches(second.course, second.version),
    "VERSION_CONFLICT"
  );
}
~~~

**Tiền điều kiện:** test data seed Course đang DRAFT, có ít nhất một Lesson, không bị tiến trình khác sửa, mỗi lần `findOwnedById` phải khôi phục một Aggregate riêng. Chạy với database cô lập và dọn dữ liệu sau test. Dùng thêm concurrency test thực sự thay vì chỉ thực hiện hai save tuần tự.

### Những bài integration test cần thiết

| Bài kiểm thử | Kết quả kỳ vọng |
| --- | --- |
| Row hợp lệ → Course | Trạng thái, owner, lesson và version được khôi phục đúng |
| Row sai enum/lesson duplicate | Adapter báo lỗi contract; không tạo Entity sai |
| Hai request cùng expectedVersion | Không thể cả hai ghi thành công trên cùng version |
| Actor không phải owner | Không đọc/lưu Course của người khác |
| Database mất kết nối | Không giả thành null/NOT_FOUND |
| Aggregate trải nhiều bảng | Commit/rollback tất cả thay đổi thuộc Aggregate |
| Thay schema cột | Adapter mapper/SQL đổi, Use Case không đổi nếu nghĩa giữ nguyên |
| List card có bộ lọc | Không trả Course DRAFT, pagination/sort đúng contract |
| Row bị xóa giữa load và save | Outcome phù hợp contract, không báo SAVED |

Một test unit chỉ mock `sql.execute()` trả `rowCount=1` **không chứng minh** transaction thực tế đúng. Kiểm chứng với DB thật đặc biệt quan trọng cho concurrency, unique constraints và isolation.

## 21. Architecture test: chặn ORM leak ở mức import

Một port sạch trên giấy có thể bị phá bởi một import mới trong refactor. Nên có quy tắc kiểm tra phụ thuộc:

~~~text
domain/
  ALLOW: domain/
  FORBID: application/, adapters/, orm/, http/, main/

application/
  ALLOW: application/, domain/
  FORBID: adapters/, orm/, prisma/, http/, main/

adapters/persistence/
  ALLOW: application/, domain/, ORM, SQL helper

adapters/http/
  ALLOW: application/, HTTP framework

main/
  ALLOW: application/, domain/, adapters/, framework
~~~

Ví dụ các hành vi cần chặn:

~~~typescript
// Những import KHÔNG NÊN xuất hiện trong domain/application:
import { PrismaClient } from "@prisma/client";
import { EntityManager } from "typeorm";
import { Request } from "express";
import { SqlCourseRepository } from "../adapters/persistence/SqlCourseRepository";
~~~

Có thể dùng dependency-cruiser, ESLint import restriction, ArchUnit hoặc công cụ kiểm tra dependency thích hợp với ngôn ngữ.

**Kiểm tra import chưa đủ:** ngay cả interface không import ORM vẫn có thể mô phỏng nguyên cú pháp `where/include`. Vì vậy cần review **ngữ nghĩa hợp đồng**, không chỉ dependency graph.

## 22. Refactor một generic repository đang phình to

Không cần thay tất cả mọi thứ trong một lần. Lộ trình có thể tiến hành theo Use Case rủi ro cao nhất.

**Bước 1 — Liệt kê những phương thức mà các Use Case thật sự gọi.** Tìm `findMany({ include... })`, `update({ data: Partial<T> })`, `rawQuery()`, `transaction(tx =>...)` đang xuất hiện trong application.

**Bước 2 — Phân loại mục tiêu.** Đâu là thay đổi Aggregate cần invariant? Đâu là projection đọc? Đâu là báo cáo? Đâu là workflow nhiều hệ thống?

**Bước 3 — Định nghĩa một port hẹp theo nhu cầu.** Ví dụ `CourseRepository.findOwnedById()` và `saveIfVersionMatches()` cho PublishCourse. Không đưa tất cả query option của ORM sang port mới.

**Bước 4 — Chuyển quy tắc trạng thái vào Entity.** Ví dụ `Course.publish()` thay thế `repository.update(id, {status:"PUBLISHED"})`.

**Bước 5 — Cho adapter cũ hiện thực port mới.** Adapter có thể tiếp tục dùng generic repository hoặc ORM nội bộ; **Use Case không còn biết API của nó**. Đây là cách giảm rủi ro migration.

**Bước 6 — Tách read/query port.** Thẻ khóa học, lọc, phân trang và báo cáo không buộc nạp Aggregate.

**Bước 7 — Thêm kiểm thử hành vi và contract.** Fake test cho Use Case, integration test cho version/transaction, architecture test cho import.

**Bước 8 — Di chuyển dần các caller khác.** Chỉ xóa API generic ở phía trong khi các luồng cần thiết đã chuyển và tương thích được xác nhận.

~~~mermaid
flowchart TD
    OLD["UniversalRepository<T><br/>where/include/update/transaction/raw"]
      --> INVENTORY["Đọc nhu cầu thực của Use Case"]
    INVENTORY --> WRITE["CourseRepository<br/>Aggregate + version"]
    INVENTORY --> READ["CourseCatalogReader<br/>Projection + filter"]
    WRITE --> ADAPTER["Persistence adapter<br/>có thể dùng generic helper nội bộ"]
    READ --> ADAPTER
    ADAPTER --> ORM["ORM / SQL"]
    WRITE --> TEST["Unit + contract + architecture tests"]
    READ --> TEST
~~~

Trọng tâm refactor là **đổi chiều sở hữu và ngữ nghĩa của hợp đồng**, không chỉ đổi tên thư mục hoặc chuyển mọi method sang những class con của cùng generic base.

## 23. Đánh giá khi nào cần thêm phương thức Repository

Một checklist ra quyết định:

1. **Use Case nào cần nó?** Nêu được mục tiêu người dùng cụ thể.
2. **Đó là hành vi truy cập Aggregate hay projection đọc?** Nếu projection, cân nhắc read port.
3. **Tại sao Entity/Value Object không tự bảo vệ được invariant sau khi truy xuất?** Nếu caller đang sửa row trực tiếp, xem lại mô hình miền.
4. **Tên method phản ánh ngôn ngữ nghiệp vụ hay ORM?** `findOwnedById` rõ hơn `findFirst({where})` trong ví dụ này.
5. **Kết quả và lỗi có đủ nghĩa?** Phân biệt null, conflict và lỗi kỹ thuật.
6. **Cần bảo đảm consistency nào?** Snapshot, optimistic version, transaction hay eventual consistency?
7. **Có làm lộ schema/driver/SDK không?** Nếu có, chuyển chi tiết vào adapter.
8. **Có thực sự dùng chung ngữ nghĩa giữa nhiều Aggregate không?** Nếu không, đừng ép vào generic interface.
9. **Có cần pagination/sort/filter tùy ý không?** Định nghĩa contract theo sản phẩm, không mở vô hạn SQL/ORM options.
10. **Có test chứng minh contract không phụ thuộc công nghệ không?** Fake tests và adapter contract tests phải bổ sung cho nhau.

### Bảng chọn thiết kế

| Trường hợp | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Một Use Case thay trạng thái Course | `CourseRepository` hẹp + method Entity | Invariant và optimistic concurrency |
| Nhiều màn hình đọc danh sách Course | `CourseCatalogReader` trả projection | Không cần Aggregate đầy đủ |
| ETL/migration kỹ thuật | Generic SQL/ORM helper ở infrastructure | Tái sử dụng cơ chế, không ràng buộc domain |
| Ứng dụng CRUD hành chính rất đơn giản | Generic Repository nhỏ có thể đủ | Ít quy tắc, ít biến thể về consistency |
| Báo cáo dùng truy vấn phức tạp | Report/query port đặc thù | Phục vụ mục tiêu báo cáo, không phình Aggregate Repository |
| Cần lấy Payment từ provider | Gateway theo năng lực ứng dụng | Không mirror SDK |
| Nhiều Aggregate phải commit nguyên tử | Transaction/Unit of Work abstraction có chủ đích | Không truyền ORM transaction object vào Use Case |
| Tìm kiếm nâng cao thật sự | DSL/query port theo ngữ nghĩa sản phẩm | Có khả năng mở rộng mà không lộ DB query AST |

## 24. Những anti-pattern cần nhận diện trong code review

| Dấu hiệu | Hậu quả | Điều chỉnh |
| --- | --- | --- |
| Mọi Entity đều có `IRepository<T>` CRUD 40 method | Interface quá rộng, test giả lập nặng | Hợp đồng hẹp theo Aggregate/mục tiêu |
| Use Case dùng `Prisma.WhereInput` | Phụ thuộc ORM trực tiếp | Chuyển filter thành yêu cầu sản phẩm |
| Port có `include/select/orderBy` bất kỳ | Rò cấu trúc quan hệ và schema | Query port/projection chuyên biệt |
| `update(Partial<T>)` từ HTTP body | Mass assignment, bypass invariant | Entity methods + save có version |
| Repository trả ORM model/lazy proxy | Phụ thuộc session, schema, query ẩn | Mapper tại adapter, trả Aggregate |
| Repository che mọi lỗi bằng `null` | Không phân biệt not-found và outage | Contract lỗi có nghĩa |
| Một method `getAll()` không phân trang | Quá tải và thiếu giới hạn | Pagination/filter có contract |
| Mỗi query nạp Aggregate graph đầy đủ | N+1 và memory pressure | Read projection/batch |
| Port nhận `transactionManager` của ORM | Sai chiều phụ thuộc | Atomic operation/Unit of Work phía trong |
| Repository save không có concurrency contract | Lost update | Version/lock/transaction phù hợp |
| Generic helper bị chuyển vào Domain để “reuse” | Domain biết cơ chế lưu | Giữ helper ở infrastructure |
| Lạm dụng một port cho cả viết, dashboard, report | Nhiều lý do thay đổi | Tách Aggregate Repository và read/report ports |
| Mọi method đều tách thành class riêng không có logic | Overengineering | Gom theo cohesion và người tiêu thụ |
| Gateway copy nguyên SDK | Đổi provider phải sửa Use Case | Adapter translate theo kết quả nghiệp vụ |

**Không đánh giá “xấu” chỉ dựa vào chữ `Generic`.** Chỉ trích thiết kế khi abstraction không bảo vệ ranh giới cần thiết hoặc cản trở việc hiểu, kiểm thử và thay đổi chính sách.

## 25. Bài tập vận dụng

**A.** Một interface trong application định nghĩa `findMany(options: Prisma.CourseFindManyArgs)`. Vi phạm chính nằm ở đâu?

*Đáp án:* Application phụ thuộc kiểu của ORM và phải biết ngôn ngữ truy vấn tầng ngoài; Dependency Rule bị xâm phạm. Nên chuyển truy vấn thành port theo mục tiêu nghiệp vụ.

**B.** Nhóm chuyển `Prisma.CourseFindManyArgs` thành `SearchArgs = { where, include, orderBy }`, không import Prisma nữa. Đã giải quyết vấn đề chưa?

*Đáp án:* Chưa chắc. Có thể hết import trực tiếp nhưng vẫn rò **ngữ nghĩa ORM**. Hãy đánh giá trách nhiệm consumer và thiết kế filter/query contract theo sản phẩm.

**C.** Use Case công bố Course gọi `repo.update(courseId, {status:"PUBLISHED"})`. Vì sao cần xem lại?

*Đáp án:* Lệnh cập nhật field có thể vượt qua `Course.publish()` và invariant về trạng thái/bài học, dễ gây mass assignment hoặc lost update. Nên tải Aggregate, gọi hành vi miền và save có bảo đảm concurrency.

**D.** Một danh sách 100 thẻ khóa học chỉ cần ID, title và level. Có nên tải 100 Course Aggregate với toàn bộ bài học?

*Gợi ý:* Thường không. Dùng read/query port trả projection cùng pagination/batching, không bắt read path đi qua Repository aggregate.

**E.** Một CRUD admin đơn giản không có hành vi miền đáng kể. Có bắt buộc tạo 10 Repository chuyên biệt thay vì một generic abstraction nhỏ?

*Đáp án:* Không. Generic nhỏ có thể đủ nếu contract nhất quán, không lộ công nghệ và phù hợp chi phí bảo trì. Không tạo lớp chỉ để đúng tên mẫu thiết kế.

**F.** Hai request cùng load version 4, request thứ nhất save thành version 5. Request thứ hai vẫn gọi save version 4. Repository nên làm gì?

*Đáp án:* Theo ví dụ, trả `VERSION_CONFLICT` và không ghi đè. Không tự retry vô điều kiện vì cần đánh giá lại invariant và tác dụng phụ của quy trình.

**G.** ORM query của một màn hình mất 2 giây do N+1. Có nên thêm `include: string[]` vào mọi Repository port để consumer tối ưu?

*Gợi ý:* Không nhất thiết. Tối ưu adapter, batching hoặc định nghĩa projection/batch port theo nhu cầu. Tránh đẩy quyết định quan hệ ORM ra application.

**H.** `RowStore<Row, Key>` được dùng chỉ trong infrastructure để tái sử dụng truy vấn. Có phải anti-pattern không?

*Đáp án:* Không. Generic helper kỹ thuật ở adapter có thể hữu ích và không làm lõi phụ thuộc ORM.

**I.** Adapter trả `null` khi database timeout, khiến API nói “không tìm thấy khóa học”. Có đúng không?

*Đáp án:* Không. Timeout là lỗi hạ tầng, không phải not-found. Cần phân biệt loại lỗi và xử lý ở boundary phù hợp.

**J.** Use Case cần cập nhật Course và ghi event outbox trong cùng transaction. Có nên truyền thẳng `Prisma.TransactionClient` vào Use Case?

*Đáp án:* Không. Định nghĩa một atomic commit port hoặc Unit of Work abstraction phía trong, adapter thực hiện SQL transaction; Use Case vẫn chỉ biết ý nghĩa nghiệp vụ.

**K.** Gateway thanh toán cung cấp `post(path, body)` thay vì `capture(paymentId, amount, idempotencyKey)`. Vấn đề giống generic Repository quá rộng ở điểm nào?

*Đáp án:* Port sao chép API hạ tầng/SDK, khiến Use Case biết chi tiết provider. Nên định nghĩa năng lực theo mục tiêu consumer và translate ở adapter.

## 26. Tổng kết

**Tránh generic repository quá rộng** không có nghĩa xóa mọi generic. Điều quan trọng là giữ **hợp đồng phía trong nhỏ, có nghĩa và độc lập với ORM**:

- Repository phục vụ truy cập/lưu Aggregate với những bảo đảm cần thiết như identity, version và transaction.
- Không sao chép `findMany(where/include/select/orderBy)`, `executeRaw` hoặc `Prisma.TransactionClient` sang application.
- Với đọc danh sách, tìm kiếm và báo cáo, dùng **query/read port** trả projection khi không cần nạp Aggregate.
- Để Entity tự bảo vệ invariant; không dùng `update(Partial<Entity>)` từ request để sửa trạng thái nghiệp vụ.
- Giữ SQL, ORM, mapper, lazy loading, batching, cache và những tối ưu kỹ thuật ở persistence adapter.
- Generic helper **bên trong infrastructure** có thể hữu ích, và generic interface nhỏ có thể hợp lý cho miền CRUD đơn giản.
- Use Case cần kết quả có nghĩa: phân biệt không tìm thấy, xung đột phiên bản và lỗi hạ tầng.
- Dùng fake unit tests, repository contract tests, integration/concurrency tests và architecture tests để bảo vệ cả hành vi lẫn Dependency Rule.
- Khi nhiều hệ thống có tác dụng phụ, cần transaction/outbox/idempotency thích hợp; generic repository không tự giải quyết distributed consistency.

Trước khi thêm một method vào Repository, hãy hỏi: **“Use Case thật sự cần năng lực nghiệp vụ gì, và nếu đổi toàn bộ ORM ngày mai thì contract này có còn diễn đạt đúng nhu cầu đó hay không?”** Nếu câu trả lời phụ thuộc vào tên field của `where/include` hoặc kiểu transaction của driver, abstraction đang cần được thiết kế lại.
