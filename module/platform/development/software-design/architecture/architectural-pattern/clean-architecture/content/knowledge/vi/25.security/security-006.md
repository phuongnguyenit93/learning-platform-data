# Cô lập tenant và ngăn truy cập chéo dữ liệu tại hợp đồng ứng dụng và adapter

## 1. Tenant isolation là một bất biến bảo mật xuyên suốt

Một nền tảng học tập SaaS phục vụ nhiều trường học. Trường A và trường B cùng dùng một ứng dụng, cùng endpoint và có thể cùng lưu dữ liệu trong một database. Người dùng của trường A chỉ được xem khóa học, học viên và ghi danh thuộc phạm vi được cấp quyền ở trường A.

Nếu API nhận course ID rồi gọi repository chỉ bằng ID đó, người dùng có thể thay ID trong URL để thử đọc dữ liệu của tenant khác. Đây là lỗi **Broken Object Level Authorization (BOLA)**: người gọi đã đăng nhập nhưng không có quyền trên đối tượng cụ thể. Authentication xác định ai đang gọi; tenant isolation và authorization xác định người đó được truy cập dữ liệu nào.

Trong Clean Architecture, cô lập tenant không thể chỉ là một middleware hoặc một điều kiện lọc bị quên ở một repository. Nó cần được thể hiện tại nhiều boundary:

- **Inbound adapter** lấy danh tính từ credential đã xác minh và giải quyết tenant đang hoạt động.
- **Application contract** yêu cầu tenant scope tường minh cho use case cần dữ liệu tenant.
- **Use case/policy** kiểm tra tư cách thành viên và quyền trên tài nguyên theo chính sách.
- **Repository adapter** bắt buộc truy vấn/cập nhật trong đúng tenant.
- **Database** dùng khóa, constraint và có thể thêm row-level security để phòng thủ nhiều lớp.

Mục tiêu là làm cho thao tác thiếu tenant scope khó được biểu diễn, đồng thời bảo vệ dữ liệu ngay tại nơi lưu trữ.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt authentication, tenant resolution, membership và resource authorization.
2. Thiết kế application input contract bắt buộc có tenant context đáng tin cậy.
3. Thiết kế repository port và SQL adapter không cung cấp đường đọc/ghi không có tenant scope.
4. Dùng composite key/foreign key và row-level security như lớp bảo vệ bổ sung.
5. Cô lập cache, file storage, search index và background job theo tenant.
6. Kiểm thử trường hợp truy cập chéo tenant ở use case, adapter và database.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Authentication** | Chủ thể đã được xác thực là ai? | JWT hợp lệ xác định subject ID là user-17 |
| **Tenant resolution** | Request đang thao tác trong tenant nào? | Người dùng chọn school-a trong danh sách tenant được phép |
| **Membership** | Người đó có còn là thành viên tenant này không? | user-17 đang là giáo viên của school-a |
| **Authorization** | Vai trò đó có được thao tác trên tài nguyên cụ thể không? | Giáo viên chỉ xem lớp học được phân công |

Một tenant ID có định dạng hợp lệ không chứng minh người dùng thuộc tenant đó. Một JWT được ký hợp lệ cũng không tự chứng minh membership vẫn còn hiệu lực nếu quyền vừa bị thu hồi. Tùy yêu cầu bảo mật, membership có thể được kiểm tra theo request, theo session ngắn hạn hoặc theo cơ chế cache có thời hạn và invalidation rõ ràng.

### 2.1. Không tin tenant ID do client tự khai

Client có thể gửi tenant được chọn qua path hoặc header:

~~~http
GET /api/tenants/school-a/courses/course-42
Authorization: Bearer <token>
~~~

Hoặc:

~~~http
GET /api/courses/course-42
Authorization: Bearer <token>
X-Tenant-ID: school-a
~~~

Đây chỉ là **tenant selector**, không phải bằng chứng quyền. Inbound adapter phải:

1. Xác minh token/session và lấy subject ID từ danh tính đã xác thực.
2. Đọc tenant selector từ nguồn API công bố.
3. Kiểm tra subject có membership hợp lệ với tenant được chọn.
4. Tạo tenant context nội bộ chỉ sau khi xác minh.
5. Chuyển context đó vào use case.

Không lấy tenant ID từ body của một lệnh nghiệp vụ rồi mặc nhiên tin cậy. Nếu sản phẩm cho phép một người dùng thuộc nhiều tenant, việc chọn tenant là bình thường; việc **xác minh quyền chọn tenant** mới là bắt buộc.

## 3. Luồng tin cậy từ HTTP đến database

~~~mermaid
flowchart TD
  Client["Client: token + tenant selector + resource ID"]
  Auth["Authentication adapter<br/>verify token/session"]
  Resolve["Tenant resolver<br/>verify active membership"]
  Context["Trusted TenantContext<br/>actorId + tenantId"]
  Controller["Inbound controller"]
  UseCase["Application use case"]
  Policy["Membership / resource policy"]
  Port["Tenant-scoped repository port"]
  Adapter["SQL adapter<br/>tenant predicate on every operation"]
  DB[("Database<br/>composite constraints / optional RLS")]
  Client --> Auth --> Resolve --> Context --> Controller
  Controller --> UseCase --> Policy
  UseCase --> Port
  Adapter -. "implements" .-> Port
  Adapter --> DB
~~~

Một ứng dụng có thể gộp authentication và tenant resolution trong middleware, nhưng vẫn cần giữ các trách nhiệm logic riêng. **Middleware không thay thế việc repository nhận tenant scope**, và repository không thay thế policy kiểm tra quyền của actor.

## 4. Application contract phải biểu diễn tenant scope

Một hợp đồng như findById(courseId) không thể hiện dữ liệu thuộc tenant nào. Hợp đồng tốt hơn buộc caller truyền tenant:

~~~ts
// src/core/tenancy/tenant-context.ts
export type TenantId = string & { readonly __brand: "TenantId" };
export type ActorId = string & { readonly __brand: "ActorId" };
export type CourseId = string & { readonly __brand: "CourseId" };

export type TenantContext = Readonly<{
  tenantId: TenantId;
  actorId: ActorId;
}>;
~~~

Brand type giúp tránh nhầm lẫn giữa các ID trong code TypeScript, nhưng **không phải ranh giới bảo mật runtime**. Bất kỳ code nào cũng có thể ép kiểu bằng type assertion; chỉ adapter xác minh mới được tạo context dùng cho request. Không coi việc parse format là kiểm tra membership.

### 4.1. Tenant-scoped port

~~~ts
// src/core/application/ports/course-reader.ts
import type { CourseId, TenantId } from "../../tenancy/tenant-context";

export type Course = Readonly<{
  id: CourseId;
  tenantId: TenantId;
  title: string;
  status: "draft" | "published" | "closed";
}>;

export interface CourseReader {
  findInTenant(
    tenantId: TenantId,
    courseId: CourseId,
  ): Promise<Course | null>;
}
~~~

Tên findInTenant và tham số bắt buộc làm rõ phạm vi truy vấn. Tránh cung cấp method không scope như findById(id) trong repository được dùng cho dữ liệu tenant. Nếu cần truy vấn toàn cục cho tác vụ quản trị, hãy tạo **port riêng, quyền riêng và use case riêng** để quyền vượt tenant được nhìn thấy trong code review.

### 4.2. Port kiểm tra membership và quyền trên tài nguyên

~~~ts
// src/core/application/ports/access-policy.ts
import type { ActorId, TenantId } from "../../tenancy/tenant-context";
import type { Course } from "./course-reader";

export interface TenantMembershipReader {
  isActiveMember(actorId: ActorId, tenantId: TenantId): Promise<boolean>;
}

export interface CourseAccessPolicy {
  canRead(actorId: ActorId, course: Course): Promise<boolean>;
}
~~~

Membership trả lời actor có thuộc tenant hay không; resource policy trả lời actor có được đọc course cụ thể hay không. Một giáo viên có thể là thành viên trường nhưng không được xem mọi lớp học của trường. Không gộp hai khái niệm thành một phép so sánh tenant ID.

## 5. Use case kiểm tra context và truy vấn trong tenant

File minh họa src/core/application/get-course.ts:

~~~ts
import type {
  CourseId,
  TenantContext,
} from "../tenancy/tenant-context";
import type {
  Course,
  CourseReader,
} from "./ports/course-reader";
import type {
  TenantMembershipReader,
  CourseAccessPolicy,
} from "./ports/access-policy";

export type GetCourseResult =
  | { kind: "found"; course: Course }
  | { kind: "not_found" }
  | { kind: "forbidden" };

export class GetCourse {
  constructor(
    private readonly memberships: TenantMembershipReader,
    private readonly courses: CourseReader,
    private readonly access: CourseAccessPolicy,
  ) {}

  async execute(input: {
    tenant: TenantContext;
    courseId: CourseId;
  }): Promise<GetCourseResult> {
    const { tenant, courseId } = input;
    const isMember = await this.memberships.isActiveMember(
      tenant.actorId,
      tenant.tenantId,
    );
    if (!isMember) return { kind: "forbidden" };

    const course = await this.courses.findInTenant(
      tenant.tenantId,
      courseId,
    );
    if (!course) return { kind: "not_found" };

    // Defense in depth: không tin adapter trả sai tenant.
    if (course.tenantId !== tenant.tenantId) {
      throw new Error("TENANT_SCOPE_VIOLATION");
    }
    if (!(await this.access.canRead(tenant.actorId, course))) {
      return { kind: "forbidden" };
    }
    return { kind: "found", course };
  }
}
~~~

Use case:

- Không nhận tenant từ request body; nhận TenantContext do inbound boundary xây dựng.
- Kiểm tra membership để xử lý trường hợp quyền đã bị thu hồi.
- Gọi repository bằng tenant ID bắt buộc.
- Kiểm tra resource policy riêng.
- Phòng thủ thêm nếu adapter trả record sai tenant.

Trong hệ thống thật, lựa chọn trả not_found hay forbidden cho tài nguyên không thuộc tenant cần theo threat model. Trả not_found có thể giảm khả năng dò ID của tenant khác; membership không hợp lệ thường vẫn có thể trả 403. Giữ quy ước nhất quán và không để response tiết lộ tài nguyên có tồn tại ở tenant khác.

### 5.1. Tenant context phải được tạo tại boundary tin cậy

~~~ts
// src/adapters/auth/tenant-context-resolver.ts
import type {
  ActorId,
  TenantContext,
  TenantId,
} from "../../core/tenancy/tenant-context";
import type { TenantMembershipReader } from
  "../../core/application/ports/access-policy";

export class TenantContextResolver {
  constructor(private readonly verifier: TenantMembershipReader) {}

  async resolve(input: {
    authenticatedActorId: ActorId;
    selectedTenantId: string;
  }): Promise<TenantContext | null> {
    if (!/^[a-z0-9][a-z0-9-]{1,62}$/.test(input.selectedTenantId)) {
      return null;
    }
    const tenantId = input.selectedTenantId as TenantId;
    const allowed = await this.verifier.isActiveMember(
      input.authenticatedActorId,
      tenantId,
    );
    if (!allowed) return null;
    return { actorId: input.authenticatedActorId, tenantId };
  }
}
~~~

Resolver nhận authenticatedActorId từ middleware đã xác minh credential; không nhận actor ID do client tự gửi. Nếu token chứa tenant ID, vẫn cần xem xét độ mới của claim và cơ chế thu hồi membership. Khi người dùng đổi tenant đang hoạt động, adapter phải xác minh tenant được chọn trước khi tạo context mới.

Use case vẫn kiểm tra membership ở ví dụ trên như một lớp phòng thủ. Có thể tránh truy vấn lặp nếu context là capability đã được xác minh trong một request và policy cho phép; nhưng phải quyết định rõ thời hạn tin cậy và cách thu hồi quyền. **Không bỏ kiểm tra chỉ vì middleware đã từng chạy.**

## 6. SQL adapter phải áp tenant predicate trên mọi đường truy cập

File minh họa src/adapters/persistence/sql-course-reader.ts:

~~~ts
import type { CourseId, TenantId } from
  "../../core/tenancy/tenant-context";
import type { Course, CourseReader } from
  "../../core/application/ports/course-reader";

export interface SqlClient {
  query<T>(
    sql: string,
    params: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

type CourseRow = {
  id: string;
  tenant_id: string;
  title: string;
  status: "draft" | "published" | "closed";
};

export class SqlCourseReader implements CourseReader {
  constructor(private readonly db: SqlClient) {}

  async findInTenant(
    tenantId: TenantId,
    courseId: CourseId,
  ): Promise<Course | null> {
    const result = await this.db.query<CourseRow>(
      "SELECT id, tenant_id, title, status " +
      "FROM courses WHERE tenant_id = $1 AND id = $2",
      [tenantId, courseId],
    );
    const row = result.rows[0];
    if (!row) return null;
    return {
      id: row.id as CourseId,
      tenantId: row.tenant_id as TenantId,
      title: row.title,
      status: row.status,
    };
  }
}
~~~

Điều kiện tenant_id = $1 phải nằm trong câu truy vấn ở persistence adapter, không chỉ lọc sau khi lấy record về memory. Dùng bound parameters để chống SQL injection. Không nối chuỗi tenant ID hoặc resource ID vào SQL.

### 6.1. Update và delete cũng phải scoped

~~~sql
-- Sai: ID có thể thuộc tenant khác.
UPDATE courses
SET title = $1
WHERE id = $2;

-- Đúng: tenant là một phần của điều kiện cập nhật.
UPDATE courses
SET title = $1
WHERE tenant_id = $2
  AND id = $3;
~~~

Adapter cần kiểm tra số dòng bị ảnh hưởng. Nếu không có dòng nào, use case có thể trả not_found hoặc conflict theo hợp đồng. Không được đọc một record của tenant A rồi update record tenant B bằng ID do client cung cấp.

Mọi đường truy cập cần được xem xét: find, list, count, exists, update, delete, bulk update, export, report và raw SQL. Một helper chung có thể giúp thêm tenant predicate nhất quán, nhưng cần test câu SQL/ORM được tạo ra.

## 7. Database constraints là lớp phòng thủ bổ sung

Với shared database/shared schema, mỗi bảng dữ liệu tenant nên có tenant_id. Không chỉ lưu tenant ID để lọc; hãy dùng nó trong khóa và quan hệ.

~~~sql
CREATE TABLE courses (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE enrollments (
  tenant_id TEXT NOT NULL,
  id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  learner_id TEXT NOT NULL,
  PRIMARY KEY (tenant_id, id),
  FOREIGN KEY (tenant_id, course_id)
    REFERENCES courses (tenant_id, id)
);
~~~

Composite foreign key bảo đảm enrollment của tenant A không thể tham chiếu course chỉ tồn tại trong tenant B. Một khóa ngoại chỉ dùng course_id sẽ không thể diễn đạt ràng buộc tenant này.

Nếu nghiệp vụ quy định một học viên chỉ được ghi danh một lần trong một khóa học trong cùng tenant, có thể thêm:

~~~sql
CREATE UNIQUE INDEX uq_enrollment_per_learner
ON enrollments (tenant_id, course_id, learner_id);
~~~

Đây là constraint theo giả định nghiệp vụ của ví dụ; nếu có nhiều đợt học hoặc đăng ký lại, cần thêm khóa kỳ học hoặc trạng thái vào mô hình uniqueness.

### 7.1. Row-Level Security trong PostgreSQL

RLS có thể bổ sung hàng rào ở database:

~~~sql
ALTER TABLE courses ENABLE ROW LEVEL SECURITY;
ALTER TABLE courses FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_courses_policy ON courses
USING (
  tenant_id = current_setting('app.tenant_id', true)
)
WITH CHECK (
  tenant_id = current_setting('app.tenant_id', true)
);
~~~

Trong mỗi transaction, adapter đặt tenant context:

~~~sql
BEGIN;
SELECT set_config('app.tenant_id', $1, true);
-- Các câu SELECT/INSERT/UPDATE/DELETE của tenant ở đây.
COMMIT;
~~~

Adapter truyền tenant ID bằng bind parameter ở vị trí $1. Tham số thứ ba true của set_config làm giá trị chỉ có hiệu lực trong transaction hiện tại. Đây là điểm quan trọng khi dùng connection pool: không đặt tenant bằng session state tồn tại lâu rồi trả connection về pool mà quên reset. Cần bảo đảm mọi query dùng đúng transaction connection; query chạy ngoài transaction có thể không có tenant context và phải bị từ chối.

RLS không thay thế authorization trong ứng dụng. Cần kiểm tra quyền của database role, owner/bypass-RLS, quyền migration và đường kết nối quản trị. Trong production, kiểm thử bằng role thực tế của ứng dụng; role có quyền bypass có thể làm RLS không còn là hàng rào như mong đợi.

### 7.2. Chọn topology lưu trữ không thay thế tenant scope

| Mô hình | Cách cô lập | Đánh đổi chính |
| --- | --- | --- |
| **Shared schema** | Mọi bảng dùng tenant_id, composite key và predicate/RLS | Dễ vận hành tập trung; yêu cầu kỷ luật tenant filter cao |
| **Schema per tenant** | Mỗi tenant có schema riêng, adapter định tuyến schema | Tăng độ phức tạp migration, connection và quản lý schema |
| **Database per tenant** | Mỗi tenant có database/connection riêng | Cô lập vận hành mạnh hơn; backup, migration, pooling và chi phí phức tạp hơn |

Dù chọn mô hình nào, application contract vẫn nên mang tenant context. Nó giúp xác định tenant khi chọn connection, tạo cache key, lưu file, xử lý job và audit; tách database không tự giải quyết authorization ở các boundary khác.

## 8. Cô lập không dừng ở repository

Một use case có thể đọc database đúng tenant nhưng vẫn làm lộ dữ liệu qua cache, file, search index hoặc background job.

| Thành phần | Rủi ro | Quy tắc cô lập |
| --- | --- | --- |
| **Cache** | Key course:42 dùng chung giữa tenant | Key phải chứa tenant: tenant:school-a:course:42 |
| **Object storage** | Đoán URL/file key của tenant khác | Prefix theo tenant, kiểm tra quyền trước khi cấp signed URL |
| **Search index** | Query không filter tenant | Tenant filter bắt buộc và kiểm tra quyền trước khi trả kết quả |
| **Background job** | Message chỉ có resource ID, worker tra cứu toàn cục | Message chứa tenant ID + operation ID; worker xác minh và gọi scoped port |
| **Export/report** | Query tổng hợp quên tenant predicate | Tenant context bắt buộc ở report query và file output |
| **WebSocket/event** | Subscribe vào channel chỉ theo resource ID | Channel/topic có tenant scope và kiểm tra quyền khi subscribe |
| **Logs/metrics** | Dữ liệu tenant nhạy cảm bị lộ hoặc cardinality quá lớn | Chỉ ghi tenant reference đã được phép; không đưa PII vào label |

### 8.1. Cache key phải có tenant

~~~ts
function courseCacheKey(tenantId: TenantId, courseId: CourseId): string {
  return "tenant:" + tenantId + ":course:" + courseId;
}
~~~

Không dùng cache key chỉ dựa trên resource ID nếu ID không đảm bảo global unique hoặc nội dung có thể khác giữa tenant. Cache invalidation cũng phải mang tenant scope; nếu xóa nhầm key chung, dữ liệu có thể bị trộn hoặc làm mất cache của tenant khác.

### 8.2. Background job mang tenant context tường minh

~~~ts
// src/adapters/workers/rebuild-course-index.ts
import type {
  ActorId,
  CourseId,
  TenantId,
} from "../../core/tenancy/tenant-context";
import { TenantContextResolver } from "../auth/tenant-context-resolver";

type RebuildCourseIndexJob = Readonly<{
  tenantId: string;
  courseId: string;
  producerId: string;
  jobId: string;
}>;

interface JobActorResolver {
  authenticatedActorFor(job: RebuildCourseIndexJob): Promise<ActorId | null>;
}

interface TenantCourseIndexer {
  rebuildForTenant(tenantId: TenantId, courseId: CourseId): Promise<void>;
}

function parseCourseId(value: string): CourseId | null {
  if (!/^[A-Za-z0-9][A-Za-z0-9-]{2,63}$/.test(value)) return null;
  return value as CourseId;
}

async function handleRebuildCourseIndex(
  job: RebuildCourseIndexJob,
  actors: JobActorResolver,
  resolver: TenantContextResolver,
  indexer: TenantCourseIndexer,
): Promise<void> {
  // Xác minh producer/message trước khi tin tenant selector trong job.
  const actorId = await actors.authenticatedActorFor(job);
  if (!actorId) throw new Error("UNTRUSTED_JOB_PRODUCER");
  const courseId = parseCourseId(job.courseId);
  if (!courseId) throw new Error("INVALID_COURSE_ID_IN_JOB");
  const tenant = await resolver.resolve({
    authenticatedActorId: actorId,
    selectedTenantId: job.tenantId,
  });
  if (!tenant) throw new Error("JOB_TENANT_ACCESS_REVOKED");
  await indexer.rebuildForTenant(
    tenant.tenantId,
    courseId,
  );
}
~~~

Đây là pseudocode để minh họa context. Worker cần xác minh job producer đáng tin cậy, kiểm tra actor/service identity và tenant membership theo policy; không được tin message chỉ vì nó nằm trong queue nội bộ. Một số job hệ thống chạy bằng service principal thay cho user; khi đó cần policy và audit riêng, không giả actor thành người dùng.

## 9. Kiểm thử chéo tenant: phải chứng minh tenant B không đọc được dữ liệu A

Kiểm thử tenant isolation cần cả test dương và âm:

- Tenant A đọc dữ liệu A thành công.
- Tenant A không đọc, sửa hoặc xóa dữ liệu B dù biết ID.
- User không còn membership bị từ chối.
- Repository không trả record nếu tenant predicate không khớp.
- Query list/count/export/cache cũng giữ scope.
- Database constraint/RLS từ chối thao tác chéo tenant ngay cả khi application adapter bị gọi sai.

### 9.1. Unit test use case

~~~ts
import { describe, expect, it, vi } from "vitest";
import { GetCourse } from "../src/core/application/get-course";
import type {
  TenantId,
  ActorId,
  CourseId,
  TenantContext,
} from "../src/core/tenancy/tenant-context";

const tenantId = (value: string) => value as TenantId;
const actorId = (value: string) => value as ActorId;
const courseId = (value: string) => value as CourseId;
const tenantA: TenantContext = {
  tenantId: tenantId("school-a"),
  actorId: actorId("user-a"),
};

describe("GetCourse tenant boundary", () => {
  it("truy vấn với tenant của context đã xác minh", async () => {
    const findInTenant = vi.fn(async () => ({
      id: courseId("course-1"),
      tenantId: tenantA.tenantId,
      title: "Clean Architecture",
      status: "published" as const,
    }));
    const useCase = new GetCourse(
      { async isActiveMember() { return true; } },
      { findInTenant },
      { async canRead() { return true; } },
    );

    const result = await useCase.execute({
      tenant: tenantA,
      courseId: courseId("course-1"),
    });

    expect(result.kind).toBe("found");
    expect(findInTenant).toHaveBeenCalledWith(
      tenantA.tenantId,
      courseId("course-1"),
    );
  });

  it("từ chối actor không còn membership trước khi đọc course", async () => {
    const findInTenant = vi.fn(async () => null);
    const useCase = new GetCourse(
      { async isActiveMember() { return false; } },
      { findInTenant },
      { async canRead() { return true; } },
    );

    const result = await useCase.execute({
      tenant: tenantA,
      courseId: courseId("course-1"),
    });

    expect(result).toEqual({ kind: "forbidden" });
    expect(findInTenant).not.toHaveBeenCalled();
  });

  it("phát hiện adapter trả record từ tenant khác", async () => {
    const useCase = new GetCourse(
      { async isActiveMember() { return true; } },
      {
        async findInTenant() {
          return {
            id: courseId("course-1"),
            tenantId: tenantId("school-b"),
            title: "Private course",
            status: "published" as const,
          };
        },
      },
      { async canRead() { return true; } },
    );

    await expect(useCase.execute({
      tenant: tenantA,
      courseId: courseId("course-1"),
    })).rejects.toThrow("TENANT_SCOPE_VIOLATION");
  });
});
~~~

Các factory trong test chỉ rút gọn phần tạo branded ID. Trong ứng dụng thực tế, tenant context chỉ được tạo bởi adapter sau khi xác minh actor và membership; không dùng type assertion này để tin dữ liệu client.

### 9.2. Integration test repository

Với database test thật, seed hai tenant và hai course có cùng ID nếu schema dùng composite key:

~~~ts
it("không trả course của tenant B khi truy vấn trong tenant A", async () => {
  await seedCourse({ tenantId: "school-a", id: "course-1", title: "Course A" });
  await seedCourse({ tenantId: "school-b", id: "course-1", title: "Course B" });

  const result = await reader.findInTenant(
    tenantId("school-a"),
    courseId("course-1"),
  );

  expect(result?.tenantId).toBe("school-a");
  expect(result?.title).toBe("Course A");
});
~~~

Test bổ sung cần chứng minh:

1. Update với tenant A và ID chỉ thuộc tenant B ảnh hưởng 0 dòng.
2. Composite foreign key từ enrollment tenant A sang course tenant B bị từ chối.
3. RLS không trả row tenant B khi session context là tenant A.
4. Connection pool không giữ tenant context của request trước cho request sau.
5. Bulk query, count, pagination và export đều filter tenant.

Chỉ kiểm tra mock được gọi với tenant ID là chưa đủ để chứng minh SQL adapter an toàn. Cần chạy integration test bằng database role ứng dụng, xác minh record trả về và số dòng bị thay đổi. Nếu có RLS, phải test bằng role không phải owner/bypass để bảo đảm policy thực sự được áp dụng.

## 10. Lỗi thiết kế thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
| --- | --- | --- |
| Tin X-Tenant-ID hoặc body tenantId | Client tự chọn tenant không có quyền | Xác minh membership rồi tạo context nội bộ |
| Repository chỉ có findById(id) | Quên tenant predicate | Tenant-scoped port bắt buộc tenant ID |
| Chỉ lọc tenant trong controller | Worker/CLI có thể gọi repository bỏ qua filter | Scope tại application contract và adapter |
| Chỉ kiểm tra membership, không kiểm tra resource permission | Thành viên đọc mọi tài nguyên tenant | Policy theo vai trò/quyền trên resource |
| Chỉ đọc có tenant filter, update/delete không có | Sửa/xóa chéo tenant | Scope mọi thao tác CRUD và bulk |
| Composite foreign key thiếu tenant ID | Quan hệ dữ liệu nối chéo tenant | Composite PK/FK hoặc constraint tương đương |
| Cache key không có tenant | Trả cache của tenant khác | Tenant prefix và invalidation scoped |
| Worker tin message tenant ID | Queue trở thành đường bypass authorization | Xác minh producer/context và scoped port |
| RLS dùng session state không reset | Tenant context rò qua connection pool | Transaction-local setting, test connection reuse |
| Admin bypass không được audit | Truy cập toàn cục khó kiểm soát | Port/use case admin riêng, policy và audit |

## 11. Quy trình review tenant isolation

Với mỗi use case đọc/ghi dữ liệu tenant:

1. Xác định actor, tenant selector và nguồn xác thực.
2. Kiểm tra membership và quyền chọn tenant.
3. Đưa tenant context vào input contract; không để tenant là tham số tùy chọn hoặc default ngầm.
4. Thiết kế repository port scoped theo tenant.
5. Đảm bảo mọi truy vấn, cập nhật, xóa, đếm và export có tenant predicate.
6. Thêm composite key/foreign key và RLS nếu phù hợp với database.
7. Kiểm tra cache, storage, search, event và background job.
8. Viết test chéo tenant ở use case, adapter và database.
9. Thiết kế quyền quản trị cross-tenant như một use case đặc biệt, có audit.

### Checklist

- Tenant ID có được xác minh dựa trên actor đã authentication?
- Membership bị thu hồi có được phản ánh theo thời hạn tin cậy đã chọn?
- Application command có tenant scope bắt buộc?
- Có repository method không tenant scope cho dữ liệu tenant không?
- Read/write/delete/bulk/report có cùng chính sách?
- Resource-level authorization có tách khỏi tenant membership?
- Database constraints có ngăn quan hệ chéo tenant?
- RLS và connection pool có được test bằng role ứng dụng?
- Cache, file, search, event và worker có tenant scope?
- Cross-tenant access có audit và response không tiết lộ sự tồn tại dữ liệu?

## 12. Bài tập vận dụng

**Tình huống A — Người dùng thuộc hai trường:** Người dùng có membership ở school A và B. Họ gửi X-Tenant-ID: school-b. Hãy mô tả cách xác minh tenant selector và tạo context cho request.

**Tình huống B — Đã biết ID của tenant khác:** User A đoán được course ID thuộc tenant B. Thiết kế application port và SQL query để không trả record.

**Tình huống C — Background job:** Queue chứa tenantId và courseId. Vì sao worker vẫn cần xác minh context và dùng repository scoped?

**Tình huống D — RLS với connection pool:** Request tenant A kết thúc, connection được tái sử dụng cho tenant B. Điều gì phải bảo đảm để tenant A không trở thành session context của request B?

**Gợi ý:** (A) xác thực actor, kiểm tra membership của tenant được chọn, tạo context đã xác minh; (B) findInTenant(tenantA, courseId) và SQL có cả tenant predicate; (C) message không tự chứng minh quyền, worker cần service/actor identity và scoped port; (D) dùng transaction-local setting, cùng connection trong transaction và kiểm thử reuse/reset.

## 13. Kết luận

**Tenant isolation là một bất biến xuyên từ danh tính đến nơi lưu dữ liệu.** Inbound adapter xác minh actor và tenant được chọn; application contract yêu cầu tenant context; use case kiểm tra membership và resource permission; repository adapter áp tenant predicate trên mọi thao tác; database constraints và RLS có thể bổ sung hàng rào.

Clean Architecture giúp làm rõ trách nhiệm này bằng các port tenant-scoped do application sở hữu và adapter triển khai ở vòng ngoài. Cùng nguyên tắc phải được áp dụng cho cache, object storage, search, event và background job. Kiểm thử quan trọng nhất là chứng minh một actor của tenant A không thể đọc hoặc thay đổi dữ liệu tenant B, kể cả khi biết ID của tài nguyên.
