# Kiểm thử hợp đồng chung mà mọi implementation của một port phải đáp ứng

## 1. Một port, nhiều adapter, một bộ quy tắc

Trong Clean Architecture, application layer sở hữu **port** mô tả điều use case cần. Adapter ở vòng ngoài triển khai port đó cho từng công nghệ: PostgreSQL, Redis, bộ nhớ trong, API bên ngoài hoặc fake dùng trong test.

Ví dụ, use case cần đọc và lưu khóa học theo tenant. Hệ thống có thể có `InMemoryCourseCatalog` để chạy test nhanh và `SqlCourseCatalog` để chạy production. Cả hai phải có cùng ý nghĩa:

- Khóa học được định danh bởi cặp `(tenantId, courseId)`.
- Lưu cùng một cặp khóa lần nữa sẽ thay thế dữ liệu trước đó.
- Không tìm thấy trả về `null`.
- Xóa chỉ tác động đến đúng tenant và khóa học.
- Hai tenant có thể có cùng `courseId` mà không nhìn thấy dữ liệu của nhau.

**Contract test** biến những quy tắc đó thành một bộ test dùng chung, chạy trên mọi implementation của port. Nhờ vậy, adapter mới không chỉ “đúng interface TypeScript” mà còn đúng hành vi mà use case trông đợi.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Viết port với semantics rõ ràng, không chỉ khai báo chữ ký method.
2. Tạo contract test suite độc lập với implementation.
3. Chạy cùng suite trên in-memory adapter và SQL adapter.
4. Thiết kế fixture/setup/teardown để test cô lập và lặp lại được.
5. Phân biệt contract test chung với integration test riêng cho công nghệ.

## 2. Hợp đồng phải mô tả cả hành vi

Một interface chỉ nói method nhận và trả kiểu gì. Nó chưa nói `put` là insert hay upsert, khóa có phạm vi tenant không, hoặc xóa một bản ghi không tồn tại có phải lỗi không.

File minh họa `src/core/application/ports/course-catalog.ts`:

~~~ts
export type CourseRecord = Readonly<{
  tenantId: string;
  courseId: string;
  title: string;
  status: "draft" | "published" | "closed";
}>;

export interface CourseCatalog {
  // Upsert theo khóa ghép (tenantId, courseId).
  put(course: CourseRecord): Promise<void>;

  // Không tìm thấy trong tenant đã chọn thì trả null.
  find(
    tenantId: string,
    courseId: string,
  ): Promise<CourseRecord | null>;

  // Xóa theo đúng khóa ghép; xóa bản ghi không tồn tại là no-op.
  remove(tenantId: string, courseId: string): Promise<void>;
}
~~~

Đây là **hợp đồng của ví dụ**, không phải semantics bắt buộc cho mọi repository. Nếu port của sản phẩm quy định `insert` phải báo duplicate thay vì upsert, hãy viết contract test theo quy tắc đó. Điều quan trọng là semantics phải được thống nhất trước khi triển khai adapter.

| Hành vi | Quy tắc được kiểm thử |
| --- | --- |
| Round-trip | `put(record)` rồi `find` trả cùng dữ liệu |
| Not found | `find` với khóa chưa có trả `null` |
| Upsert | `put` lần hai cùng khóa ghép thay nội dung cũ |
| Tenant isolation | Cùng `courseId` ở hai tenant trả đúng record từng tenant |
| Scoped delete | Xóa trong tenant A không xóa record cùng ID của tenant B |
| Idempotent delete | Xóa khóa không tồn tại không gây exception |

## 3. Contract suite không biết adapter cụ thể

Đặt bộ test ở thư mục test dùng chung. Nó chỉ nhận một factory tạo `CourseCatalog` cùng hàm dọn dẹp:

~~~ts
// test/contracts/course-catalog.contract.ts
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import type { CourseCatalog } from
  "../../src/core/application/ports/course-catalog";

export type CourseCatalogHarness = Readonly<{
  catalog: CourseCatalog;
  dispose: () => Promise<void>;
}>;

export type CourseCatalogFactory =
  () => Promise<CourseCatalogHarness>;

export function defineCourseCatalogContract(
  implementationName: string,
  createHarness: CourseCatalogFactory,
): void {
  describe(`CourseCatalog contract: ${implementationName}`, () => {
    let harness: CourseCatalogHarness | undefined;

    beforeEach(async () => {
      harness = await createHarness();
    });

    afterEach(async () => {
      await harness?.dispose();
      harness = undefined;
    });

    function catalog(): CourseCatalog {
      if (!harness) throw new Error("HARNESS_NOT_INITIALIZED");
      return harness.catalog;
    }

    it("lưu và đọc lại record theo khóa ghép", async () => {
      const record = {
        tenantId: "school-a",
        courseId: "CLEAN-101",
        title: "Clean Architecture",
        status: "published" as const,
      };

      await catalog().put(record);

      await expect(catalog().find("school-a", "CLEAN-101"))
        .resolves.toEqual(record);
    });

    it("trả null khi record không tồn tại", async () => {
      await expect(catalog().find("school-a", "MISSING-101"))
        .resolves.toBeNull();
    });

    it("put lần hai thay nội dung của cùng khóa ghép", async () => {
      const original = {
        tenantId: "school-a",
        courseId: "CLEAN-101",
        title: "Tên cũ",
        status: "draft" as const,
      };
      const replacement = {
        ...original,
        title: "Tên mới",
        status: "published" as const,
      };

      await catalog().put(original);
      await catalog().put(replacement);

      await expect(catalog().find("school-a", "CLEAN-101"))
        .resolves.toEqual(replacement);
    });

    it("cô lập hai tenant có cùng courseId", async () => {
      const courseA = {
        tenantId: "school-a",
        courseId: "SHARED-101",
        title: "Khóa học của trường A",
        status: "published" as const,
      };
      const courseB = {
        tenantId: "school-b",
        courseId: "SHARED-101",
        title: "Khóa học của trường B",
        status: "draft" as const,
      };

      await catalog().put(courseA);
      await catalog().put(courseB);

      await expect(catalog().find("school-a", "SHARED-101"))
        .resolves.toEqual(courseA);
      await expect(catalog().find("school-b", "SHARED-101"))
        .resolves.toEqual(courseB);
    });

    it("xóa trong một tenant không ảnh hưởng tenant còn lại", async () => {
      const courseA = {
        tenantId: "school-a",
        courseId: "SHARED-101",
        title: "Khóa học A",
        status: "published" as const,
      };
      const courseB = {
        ...courseA,
        tenantId: "school-b",
        title: "Khóa học B",
      };
      await catalog().put(courseA);
      await catalog().put(courseB);

      await catalog().remove("school-a", "SHARED-101");

      await expect(catalog().find("school-a", "SHARED-101"))
        .resolves.toBeNull();
      await expect(catalog().find("school-b", "SHARED-101"))
        .resolves.toEqual(courseB);
    });

    it("xóa khóa không tồn tại là thao tác an toàn", async () => {
      await expect(catalog().remove("school-a", "MISSING-101"))
        .resolves.toBeUndefined();
    });
  });
}
~~~

Mỗi test nhận một harness mới và gọi `dispose` sau khi chạy. Contract suite không import PostgreSQL driver, ORM hoặc class in-memory. Đây là điểm cốt lõi: **cùng một bộ kỳ vọng có thể chạy trên bất kỳ adapter nào triển khai port**.

## 4. Chạy cùng contract trên in-memory adapter

In-memory adapter có thể dùng nested map để khóa tenant và course tách biệt, không phải ghép chuỗi bằng dấu phân cách có nguy cơ va chạm.

~~~ts
// src/adapters/memory/in-memory-course-catalog.ts
import type {
  CourseCatalog,
  CourseRecord,
} from "../../core/application/ports/course-catalog";

export class InMemoryCourseCatalog implements CourseCatalog {
  private readonly tenants = new Map<
    string,
    Map<string, CourseRecord>
  >();

  async put(course: CourseRecord): Promise<void> {
    let courses = this.tenants.get(course.tenantId);
    if (!courses) {
      courses = new Map<string, CourseRecord>();
      this.tenants.set(course.tenantId, courses);
    }
    courses.set(course.courseId, { ...course });
  }

  async find(
    tenantId: string,
    courseId: string,
  ): Promise<CourseRecord | null> {
    const course = this.tenants.get(tenantId)?.get(courseId);
    return course ? { ...course } : null;
  }

  async remove(tenantId: string, courseId: string): Promise<void> {
    const courses = this.tenants.get(tenantId);
    if (!courses) return;
    courses.delete(courseId);
    if (courses.size === 0) this.tenants.delete(tenantId);
  }
}
~~~

File chạy contract:

~~~ts
// test/contracts/in-memory-course-catalog.test.ts
import { defineCourseCatalogContract } from "./course-catalog.contract";
import { InMemoryCourseCatalog } from
  "../../src/adapters/memory/in-memory-course-catalog";

defineCourseCatalogContract("in-memory", async () => {
  return {
    catalog: new InMemoryCourseCatalog(),
    dispose: async () => {},
  };
});
~~~

In-memory adapter phù hợp cho unit test và một số test nhanh. Nó không chứng minh SQL query có tenant predicate, transaction hoạt động hoặc database constraint được cấu hình đúng.

## 5. Chạy cùng contract trên SQL adapter

SQL adapter triển khai đúng semantics đã công bố. Với PostgreSQL, khóa ghép giúp cùng một `courseId` tồn tại ở nhiều tenant:

~~~sql
CREATE TABLE courses (
  tenant_id TEXT NOT NULL,
  course_id TEXT NOT NULL,
  title TEXT NOT NULL,
  status TEXT NOT NULL
    CHECK (status IN ('draft', 'published', 'closed')),
  PRIMARY KEY (tenant_id, course_id)
);
~~~

Adapter dùng khóa ghép cho upsert, read và delete:

~~~ts
// src/adapters/sql/sql-course-catalog.ts
import type {
  CourseCatalog,
  CourseRecord,
} from "../../core/application/ports/course-catalog";

export interface SqlClient {
  query<T>(
    sql: string,
    parameters: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

type CourseRow = {
  tenant_id: string;
  course_id: string;
  title: string;
  status: CourseRecord["status"];
};

export class SqlCourseCatalog implements CourseCatalog {
  constructor(private readonly db: SqlClient) {}

  async put(course: CourseRecord): Promise<void> {
    await this.db.query(
      `INSERT INTO courses (tenant_id, course_id, title, status)
       VALUES ($1, $2, $3, $4)
       ON CONFLICT (tenant_id, course_id)
       DO UPDATE SET title = EXCLUDED.title, status = EXCLUDED.status`,
      [course.tenantId, course.courseId, course.title, course.status],
    );
  }

  async find(
    tenantId: string,
    courseId: string,
  ): Promise<CourseRecord | null> {
    const result = await this.db.query<CourseRow>(
      `SELECT tenant_id, course_id, title, status
         FROM courses
        WHERE tenant_id = $1 AND course_id = $2`,
      [tenantId, courseId],
    );
    const row = result.rows[0];
    if (!row) return null;
    return {
      tenantId: row.tenant_id,
      courseId: row.course_id,
      title: row.title,
      status: row.status,
    };
  }

  async remove(tenantId: string, courseId: string): Promise<void> {
    await this.db.query(
      "DELETE FROM courses WHERE tenant_id = $1 AND course_id = $2",
      [tenantId, courseId],
    );
  }
}
~~~

Contract runner cho SQL dùng database test riêng và schema cô lập:

~~~ts
// test/contracts/sql-course-catalog.test.ts
import { defineCourseCatalogContract } from "./course-catalog.contract";
import { SqlCourseCatalog } from
  "../../src/adapters/sql/sql-course-catalog";
import { testDatabase } from "../support/test-database";

defineCourseCatalogContract("postgres", async () => {
  const schema = await testDatabase.createIsolatedSchema();
  const db = await testDatabase.clientForSchema(schema);
  await testDatabase.migrate(schema);

  return {
    catalog: new SqlCourseCatalog(db),
    dispose: async () => {
      await db.close();
      await testDatabase.dropSchema(schema);
    },
  };
});
~~~

`testDatabase` là helper của test infrastructure: nó tạo schema bằng tên ngẫu nhiên đã kiểm tra/quote an toàn, chạy migration và cấp client trỏ vào schema đó. Không nội suy tên schema tùy ý từ input bên ngoài vào SQL. Mỗi harness phải có dữ liệu riêng; nếu dùng chung schema và chỉ `TRUNCATE`, cần tránh test chạy song song làm xóa dữ liệu của nhau.

## 6. Đặt contract test ở đâu trong chiến lược test?

Contract suite kiểm tra **semantics quan sát được qua port**. Nó không thay thế tất cả test của từng adapter.

| Lớp test | Dùng chung hay riêng? | Ví dụ |
| --- | --- | --- |
| Port contract test | Dùng chung cho mọi implementation | Upsert, not-found, tenant isolation, scoped delete |
| Adapter unit test | Riêng implementation | Mapping row sang record, xử lý kiểu dữ liệu |
| Adapter integration test | Riêng công nghệ | SQL constraint, transaction, RLS, connection pool |
| Application test | Kiểm tra use case với port fake | Policy từ chối thì không gọi `put` |
| End-to-end test | Kiểm tra đường đi qua hệ thống | HTTP request → use case → SQL database |

Ví dụ, contract test chứng minh `find("school-a", "SHARED-101")` không trả record tenant B. SQL integration test riêng cần kiểm tra query thực có cả hai điều kiện, composite primary key tồn tại và RLS hoạt động bằng role ứng dụng nếu hệ thống dùng RLS.

## 7. Những gì một contract suite tốt cần bảo đảm

### 7.1. Test tính độc lập

- Mỗi test bắt đầu với trạng thái sạch hoặc namespace riêng.
- Không phụ thuộc thứ tự test.
- Không dùng ID hoặc dữ liệu tồn tại từ lần chạy trước.
- Teardown chạy kể cả khi assertion thất bại.
- Không chia sẻ database schema giữa test chạy song song nếu chưa có cơ chế cô lập.

### 7.2. Test semantics, không test chi tiết nội bộ

Contract test không nên yêu cầu SQL adapter gọi đúng một câu query hoặc in-memory adapter dùng đúng loại Map. Hai implementation có thể khác cách lưu trữ nhưng phải trả cùng kết quả qua port.

Ngược lại, những thuộc tính chỉ tồn tại ở một công nghệ thuộc adapter-specific tests. Ví dụ:

- SQL dùng bound parameters, index và transaction đúng.
- Redis đặt TTL, xử lý eviction và serialization.
- HTTP client gửi đúng header, timeout và mapping status.
- File adapter xử lý quyền, path và stream.

### 7.3. Thêm test khi semantics của port thay đổi

Nếu use case bắt đầu cần phân trang, sorting hoặc optimistic concurrency, hãy cập nhật port contract trước rồi mở rộng suite. Ví dụ nếu `put` chuyển từ upsert sang insert-only, test upsert hiện tại phải được thay bằng test duplicate có kết quả được định nghĩa. Đừng để adapter tự chọn semantics riêng.

## 8. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ kiểm tra adapter có implement interface | Có thể đúng kiểu nhưng sai semantics | Chạy contract suite trên mọi implementation |
| Viết một bộ test riêng gần như giống nhau cho từng adapter | Test dễ lệch và bỏ sót hành vi | Dùng factory/harness chung |
| Contract test phụ thuộc SQL/ORM | In-memory adapter không chạy được suite | Chỉ gọi public port methods |
| Dùng database/schema chung cho test song song | Test ảnh hưởng dữ liệu lẫn nhau | Schema/database riêng hoặc isolation phù hợp |
| Không định nghĩa upsert/duplicate semantics | Adapter trả hành vi khác nhau | Viết semantics rõ trong port contract |
| Chỉ test round-trip | Bỏ sót tenant scope, delete và not-found | Test mọi hành vi quan sát được quan trọng |
| Dùng in-memory test để khẳng định SQL an toàn | Không kiểm tra constraint/query/RLS | Bổ sung SQL integration tests |
| Contract suite kiểm tra implementation detail | Refactor vô hại làm test vỡ | Assert kết quả qua port |

## 9. Quy trình thêm implementation mới

1. Đọc port và xác định semantics đã công bố.
2. Viết hoặc cập nhật contract suite trước khi thêm adapter.
3. Tạo factory cung cấp adapter cùng tài nguyên test và hàm dispose.
4. Chạy contract suite trên implementation hiện có để xác nhận bộ test phản ánh hành vi đúng.
5. Thêm implementation mới và đăng ký cùng suite.
6. Chạy adapter-specific integration tests cho transaction, constraint, protocol hoặc cấu hình riêng.
7. Lắp adapter tại composition root; use case tiếp tục phụ thuộc port.

### Checklist review

- Port có mô tả semantics của từng method, kể cả not-found và duplicate?
- Contract suite chỉ phụ thuộc public port?
- Mọi implementation đều chạy cùng một suite?
- Setup/teardown cô lập dữ liệu và dọn dẹp tài nguyên?
- Có test round-trip, not-found, upsert, tenant isolation và delete scope?
- Có test riêng cho đặc tính của database/driver/framework?
- Contract test có thể chạy lặp lại và độc lập thứ tự?
- Composition root chọn adapter mà không làm core biết implementation?

## 10. Bài tập vận dụng

**Tình huống A — Thêm Redis adapter:** Port hiện tại có semantics upsert và not-found. Hãy xác định các test trong contract suite phải chạy với Redis và các test Redis-specific cần bổ sung cho TTL/serialization.

**Tình huống B — Hai tenant dùng chung ID:** In-memory suite đạt nhưng SQL suite trả record của tenant B khi đọc tenant A. Hãy chỉ ra điều kiện khóa và truy vấn cần kiểm tra.

**Tình huống C — Đổi semantics:** Sản phẩm đổi `put` từ upsert sang insert-only. Những test nào phải thay đổi và vì sao không nên chỉ sửa SQL adapter?

**Gợi ý:** (A) chạy nguyên suite chung, thêm test TTL và serialization riêng; (B) dùng composite key và predicate gồm tenant ID + resource ID; (C) cập nhật port contract và suite để mọi adapter cùng thay đổi semantics.

## 11. Kết luận

Contract test biến lời hứa của một port thành bộ kiểm chứng có thể chạy trên mọi adapter. Khi cùng một suite được áp dụng cho in-memory, SQL hoặc implementation mới, sai khác về not-found, upsert, khóa tenant hay xóa dữ liệu sẽ được phát hiện ngay tại ranh giới.

Giữ contract test độc lập với công nghệ, cô lập fixture và bổ sung integration test riêng cho đặc tính của adapter. Nhờ đó use case chỉ cần phụ thuộc vào port ổn định, còn việc thay database hoặc thêm implementation không làm thay đổi ý nghĩa nghiệp vụ.
