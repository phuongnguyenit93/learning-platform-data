# Đánh giá sự tương thích với vertical slice và kiến trúc hướng tính năng

## 1. Hai cách nhìn giải quyết hai câu hỏi khác nhau

Clean Architecture tổ chức **hướng phụ thuộc**: domain và application không phụ thuộc database, framework hay giao diện. Vertical slice và feature-oriented architecture tổ chức **mã nguồn theo năng lực nghiệp vụ hoặc luồng người dùng**: các thành phần cùng phục vụ một tính năng được đặt gần nhau.

Vì vậy, hai cách tiếp cận có thể kết hợp:

- Clean Architecture trả lời module nào được phép biết module nào, và abstraction thuộc về phía nào.
- Vertical slice trả lời mã của một thay đổi nghiệp vụ được tìm thấy ở đâu, gồm những phần nào và được phát triển cùng nhau ra sao.

Ví dụ, tính năng xuất bản khóa học có entity, use case, repository port, SQL adapter và HTTP controller. Ta có thể gom chúng trong một feature PublishCourse mà vẫn giữ dependency direction hướng vào domain. Cấu trúc theo feature không có nghĩa controller được phép gọi thẳng SQL hoặc entity được phép import framework.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt tổ chức theo layer với tổ chức theo feature/vertical slice.
2. Đánh giá cách kết hợp vertical slice với Dependency Rule.
3. Thiết kế một feature có domain, use case, port và adapter riêng.
4. Xác định public API để các feature giao tiếp mà không xuyên vào implementation.
5. Kiểm thử hành vi feature và ranh giới phụ thuộc.
6. Nhận biết khi nào nên chia sẻ domain policy và khi nào nên giữ logic riêng trong slice.

## 2. Layered folders và feature folders

Một cấu trúc tập trung theo layer thường có dạng:

~~~text
src/
  domain/
  application/
  adapters/
    http/
    persistence/
  bootstrap/
~~~

Khi số lượng use case tăng, một thay đổi nhỏ có thể phải tìm file ở nhiều thư mục. Cấu trúc theo feature gom các phần liên quan:

~~~text
src/
  features/
    publish-course/
      domain/
      application/
        ports/
      adapters/
        http/
        persistence/
      public/
    enroll-learner/
      domain/
      application/
        ports/
      adapters/
      public/
  platform/
    http/
    persistence/
  bootstrap/
~~~

Hai cách tổ chức đều có thể tuân thủ Clean Architecture. Điểm kiểm soát không phải tên folder mà là dependency graph:

| Thành phần | Có thể phụ thuộc vào | Không nên phụ thuộc vào |
| --- | --- | --- |
| Domain trong feature | Domain types/value objects cùng feature; shared kernel được kiểm soát | Application, HTTP, ORM, database client |
| Application trong feature | Domain và port do application cần | Concrete adapter, framework, feature khác qua file nội bộ |
| Adapter của feature | Port, domain types và thư viện công nghệ | Private implementation của feature khác |
| Bootstrap | Public API/use case và concrete adapters | Không có giới hạn hướng ra ngoài vì đây là composition root |

Vertical slice gom mã theo chiều nghiệp vụ; Clean Architecture giữ các vòng phụ thuộc bên trong slice. Mỗi feature không cần sao chép toàn bộ bốn layer nếu use case đơn giản, nhưng mọi phụ thuộc vẫn phải hướng về abstraction phù hợp.

## 3. Một feature theo vertical slice vẫn có lõi hướng vào trong

Ví dụ feature PublishCourse:

~~~text
src/features/publish-course/
  domain/
    course.ts
  application/
    publish-course.ts
    ports/
      course-repository.ts
  adapters/
    http/
      publish-course-controller.ts
    persistence/
      sql-course-repository.ts
  public/
    index.ts
~~~

### 3.1. Domain giữ invariant

~~~ts
// features/publish-course/domain/course.ts
export type CourseStatus = "draft" | "published" | "closed";

export type PublishOutcome =
  | { kind: "published" }
  | { kind: "invalid_state" };

export class Course {
  private constructor(
    readonly id: string,
    private currentStatus: CourseStatus,
  ) {}

  static reconstitute(id: string, status: CourseStatus): Course {
    return new Course(id, status);
  }

  get status(): CourseStatus {
    return this.currentStatus;
  }

  publish(): PublishOutcome {
    if (this.currentStatus !== "draft") {
      return { kind: "invalid_state" };
    }
    this.currentStatus = "published";
    return { kind: "published" };
  }
}
~~~

Entity chỉ biết trạng thái và quy tắc xuất bản. Nó không biết HTTP route, database row hay controller.

### 3.2. Application sở hữu port và use case

~~~ts
// features/publish-course/application/ports/course-repository.ts
import type { Course } from "../../domain/course";

export interface CourseRepository {
  findById(id: string): Promise<Course | null>;
  save(course: Course): Promise<void>;
}
~~~

~~~ts
// features/publish-course/application/publish-course.ts
import type { CourseRepository } from "./ports/course-repository";

export type PublishCourseResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" };

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(courseId: string): Promise<PublishCourseResult> {
    const course = await this.courses.findById(courseId);
    if (!course) return { kind: "not_found" };

    const outcome = course.publish();
    if (outcome.kind === "invalid_state") {
      return outcome;
    }

    await this.courses.save(course);
    return { kind: "published" };
  }
}
~~~

Port được đặt gần use case vì use case cần khả năng đọc/lưu khóa học. Nếu đổi SQL sang document database, use case và domain không phải import implementation mới.

### 3.3. Adapter nằm cùng feature nhưng ở vòng ngoài

~~~ts
// features/publish-course/adapters/persistence/sql-course-repository.ts
import { Course } from "../../domain/course";
import type { CourseRepository } from
  "../../application/ports/course-repository";

export interface SqlClient {
  query<T>(
    sql: string,
    parameters: readonly unknown[],
  ): Promise<{ rows: T[] }>;
}

type CourseRow = {
  id: string;
  status: "draft" | "published" | "closed";
};

export class SqlCourseRepository implements CourseRepository {
  constructor(private readonly db: SqlClient) {}

  async findById(id: string): Promise<Course | null> {
    const result = await this.db.query<CourseRow>(
      "SELECT id, status FROM courses WHERE id = $1",
      [id],
    );
    const row = result.rows[0];
    return row ? Course.reconstitute(row.id, row.status) : null;
  }

  async save(course: Course): Promise<void> {
    await this.db.query(
      "UPDATE courses SET status = $1 WHERE id = $2",
      [course.status, course.id],
    );
  }
}
~~~

Adapter được đặt trong slice để người phát triển tìm thấy persistence của feature. Tuy vậy, nó vẫn phụ thuộc vào port phía trong. Đặt hai file gần nhau không làm thay đổi chiều phụ thuộc.

## 4. Public API ngăn feature phụ thuộc vào implementation riêng

Feature-oriented architecture có nguy cơ tạo ra những import xuyên module như:

~~~ts
// Không nên: feature khác truy cập implementation riêng.
import { SqlCourseRepository } from
  "../publish-course/adapters/persistence/sql-course-repository";
~~~

Feature EnrollLearner không nên biết cách PublishCourse lưu dữ liệu. Nếu cần phản ứng sau khi khóa học được xuất bản, hai feature có thể giao tiếp qua public contract hoặc event:

~~~ts
// features/publish-course/public/index.ts
export type CoursePublished = Readonly<{
  eventId: string;
  courseId: string;
  occurredAt: string;
}>;

export type PublishCourseNotification = (
  event: CoursePublished,
) => Promise<void>;
~~~

Trong hệ thống thực tế, integration event thường được đặt ở module contracts/events ổn định nếu nhiều feature cùng sử dụng. Consumer phụ thuộc vào schema công khai, không import entity hoặc repository nội bộ của producer.

Không nên biến public API thành một barrel export mọi file. Chỉ công bố những use case, command/query contract hoặc event mà module khác thực sự cần. Giữ phần còn lại private giúp feature có thể refactor mà không buộc các feature khác thay đổi.

## 5. Composition root lắp các phần của slice

Composition root được phép biết concrete adapter và use case:

~~~ts
// bootstrap/create-publish-course.ts
import { PublishCourse } from
  "../features/publish-course/application/publish-course";
import { SqlCourseRepository } from
  "../features/publish-course/adapters/persistence/sql-course-repository";
import type { SqlClient } from
  "../features/publish-course/adapters/persistence/sql-course-repository";

export function createPublishCourse(db: SqlClient): PublishCourse {
  const repository = new SqlCourseRepository(db);
  return new PublishCourse(repository);
}
~~~

HTTP adapter nhận use case qua constructor hoặc được tạo từ composition root. Nó chuyển request thành input và map kết quả thành HTTP response:

~~~ts
// features/publish-course/adapters/http/publish-course-controller.ts
import type { PublishCourse } from
  "../../application/publish-course";

export class PublishCourseController {
  constructor(private readonly publishCourse: PublishCourse) {}

  async handle(courseId: string) {
    const result = await this.publishCourse.execute(courseId);
    switch (result.kind) {
      case "published":
        return { status: 200, body: { status: "published" } };
      case "not_found":
        return { status: 404, body: { code: "COURSE_NOT_FOUND" } };
      case "invalid_state":
        return { status: 409, body: { code: "COURSE_NOT_DRAFT" } };
    }
  }
}
~~~

Vertical slice không có nghĩa mọi thứ phải nằm trong một file hoặc controller chứa toàn bộ logic. Nó gom những thành phần cùng phục vụ một capability, đồng thời vẫn giữ ranh giới rõ ràng.

## 6. Kiểm thử theo feature và theo boundary

### 6.1. Domain test

~~~ts
import { describe, expect, it } from "vitest";
import { Course } from
  "../src/features/publish-course/domain/course";

describe("PublishCourse domain behavior", () => {
  it("chuyển khóa học draft thành published", () => {
    const course = Course.reconstitute("CLEAN-101", "draft");

    expect(course.publish()).toEqual({ kind: "published" });
    expect(course.status).toBe("published");
  });

  it("từ chối trạng thái không phải draft", () => {
    const course = Course.reconstitute("CLEAN-101", "closed");

    expect(course.publish()).toEqual({ kind: "invalid_state" });
    expect(course.status).toBe("closed");
  });
});
~~~

Test domain không cần biết feature được đóng gói theo vertical slice hay theo layer.

### 6.2. Use case test bằng fake port

~~~ts
import { describe, expect, it, vi } from "vitest";
import { Course } from
  "../src/features/publish-course/domain/course";
import { PublishCourse } from
  "../src/features/publish-course/application/publish-course";

describe("PublishCourse use case", () => {
  it("lưu thay đổi khi domain cho phép xuất bản", async () => {
    const course = Course.reconstitute("CLEAN-101", "draft");
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "published" });
    expect(save).toHaveBeenCalledWith(course);
  });

  it("không lưu khi khóa học không tồn tại", async () => {
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return null; },
      save,
    });

    await expect(useCase.execute("MISSING"))
      .resolves.toEqual({ kind: "not_found" });
    expect(save).not.toHaveBeenCalled();
  });
});
~~~

Fake chỉ thay output port, không thay domain entity. Test xác nhận use case điều phối đúng mà không khởi động SQL hoặc HTTP server.

### 6.3. Adapter và feature integration tests

SQL adapter cần integration test riêng cho mapping, query, transaction và constraint. HTTP adapter cần test mapping status/body. Một end-to-end test có thể xác nhận request đi qua controller, use case và repository được wiring đúng.

Các test này không nên bị gộp thành một suite khổng lồ. Unit test domain/application chạy nhanh; adapter integration tests xác nhận công nghệ; end-to-end test kiểm tra một số luồng quan trọng qua composition root.

## 7. Kiểm soát dependency giữa các feature

Khi số feature tăng, vấn đề mới là phụ thuộc chéo:

~~~text
publish-course/
  domain/
  application/
  adapters/
  public/

enroll-learner/
  domain/
  application/
  adapters/
  public/
~~~

Quy tắc nên áp dụng:

- Một feature không import file private domain/application/adapter của feature khác.
- Tương tác liên feature đi qua public use case contract, application port được công bố hoặc integration event.
- Không tạo một shared module chứa mọi thứ chỉ để tránh import chéo; shared kernel cần nhỏ và có ownership rõ.
- Nếu hai feature cần cùng một invariant domain, xem xét đưa policy/value object vào domain module có chủ sở hữu rõ ràng thay vì sao chép quy tắc.
- Không để shared module trở thành nơi chứa framework hoặc service locator toàn cục.

Có thể enforce bằng package boundaries, ESLint import restrictions, Nx module boundaries hoặc dependency-cruiser. Với monorepo, gắn tag theo scope feature và loại layer giúp giới hạn feature chỉ phụ thuộc vào chính nó cùng shared contracts được cho phép.

Ví dụ ma trận:

| Nguồn | Đích được phép |
| --- | --- |
| publish-course/domain | domain của chính feature; shared kernel ổn định |
| publish-course/application | domain/application ports của chính feature; shared kernel |
| publish-course/adapters | application/domain của chính feature; public contracts cần thiết |
| enroll-learner/* | public API/event của publish-course, không import private files |
| bootstrap | public entry points và concrete adapters của các feature |

Architecture test nên chạy trong CI để phát hiện import xuyên feature và import hướng ra ngoài. Folder convention đơn thuần không ngăn được một import sai.

## 8. Khi nào vertical slice kết hợp tốt với Clean Architecture?

| Bối cảnh | Cách kết hợp phù hợp |
| --- | --- |
| Nhiều capability độc lập, team sở hữu theo feature | Gom domain/use case/adapter theo feature, enforce boundary bằng public API |
| Một feature có workflow phức tạp và nhiều adapter | Giữ các layer nội bộ trong slice để dependency direction rõ |
| Nhiều feature dùng chung một policy domain | Đặt policy trong domain/shared kernel có ownership; các slice gọi abstraction đó |
| CRUD đơn giản, ít quy tắc | Slice gọn có thể chỉ cần handler và persistence boundary; không tạo layer rỗng |
| Nhiều feature cần cùng một workflow | Xem xét application capability dùng chung thay vì copy-paste hoặc import private implementation |

Vertical slice không bắt buộc mỗi feature phải có entity riêng, repository riêng hoặc database table riêng. Clean Architecture cũng không yêu cầu mọi use case phải có đủ mọi loại layer. Hãy tạo boundary khi nó bảo vệ một quy tắc, một thay đổi độc lập hoặc một dependency cần thay thế.

## 9. Dấu hiệu kết hợp sai

| Dấu hiệu | Rủi ro | Cách điều chỉnh |
| --- | --- | --- |
| Feature folder chỉ là nơi gom file, mọi thứ import tự do | Không có boundary thật | Định nghĩa public API và dependency constraints |
| Mỗi slice sao chép entity/policy dùng chung | Quy tắc nghiệp vụ lệch nhau | Xác định domain ownership và shared invariant |
| Feature import SQL adapter của feature khác | Coupling implementation, khó thay đổi | Giao tiếp qua public contract hoặc event |
| Tạo repository/use case/interface cho mọi thao tác nhỏ | Quá nhiều abstraction không mang giá trị | Chỉ tạo boundary khi có lý do |
| Controller chứa policy và SQL | Slice bị dồn thành một lớp | Tách domain behavior, use case và persistence adapter |
| Shared kernel chứa mọi tiện ích | Module dùng chung trở thành monolith mới | Giới hạn shared code theo domain ownership |
| Test chỉ kiểm tra một feature riêng lẻ | Bỏ sót wiring và giao tiếp liên feature | Thêm contract/integration tests tại public boundary |

## 10. Quy trình thiết kế một vertical slice có Dependency Rule

1. Đặt tên feature theo capability hoặc kết quả người dùng cần đạt.
2. Xác định invariant domain mà feature sở hữu.
3. Viết use case và các port mà use case cần.
4. Đặt adapter ở ngoài, trong cùng feature nếu điều đó giúp ownership rõ.
5. Công bố public contract tối thiểu cho consumer khác.
6. Dùng composition root để wiring implementation.
7. Viết unit test cho domain/use case, integration test cho adapter và architecture test cho dependency boundaries.
8. Theo dõi import chéo; chuyển tương tác sang public contract hoặc event khi cần.

### Checklist review

- Folder organization phản ánh capability thay vì chỉ phản ánh công nghệ?
- Domain/application trong slice có giữ Dependency Rule?
- Port được định nghĩa ở phía cần abstraction?
- Adapter không phụ thuộc private implementation của feature khác?
- Public API có nhỏ và ổn định?
- Shared kernel có ownership và phạm vi rõ?
- Composition root là nơi lắp concrete dependencies?
- Unit, integration và architecture tests kiểm tra đúng từng boundary?
- Có tránh tạo layer/interface chỉ để làm đủ sơ đồ?

## 11. Bài tập vận dụng

**Tình huống A — Hai feature cần thông tin khóa học:** EnrollLearner cần biết khóa học đã published. Hãy chọn giữa import Course entity nội bộ, gọi public query contract hoặc nhận integration event; giải thích đánh đổi.

**Tình huống B — Thay database cho một slice:** PublishCourse chuyển từ SQL sang document database. Những thành phần nào có thể giữ nguyên nếu semantics port không đổi?

**Tình huống C — Shared policy:** Cả PublishCourse và EnrollLearner cùng cần quy tắc tenant ownership. Hãy xác định vị trí policy và cách hai slice phụ thuộc mà không sao chép invariant.

**Gợi ý:** (A) ưu tiên public query contract khi cần trạng thái hiện tại đồng bộ; dùng event khi consumer xây read model theo eventual consistency; tránh import private entity; (B) thay persistence adapter và composition-root wiring, giữ use case/domain/port; (C) đặt invariant trong domain module/shared kernel có ownership, để hai feature phụ thuộc vào abstraction ổn định.

## 12. Kết luận

Vertical slice và feature-oriented architecture tương thích với Clean Architecture vì chúng giải quyết hai chiều khác nhau: một bên tổ chức mã theo capability, bên kia giữ hướng phụ thuộc vào lõi. Một feature có thể chứa domain, use case, ports và adapters của chính nó mà vẫn tuân thủ Dependency Rule.

Để kết hợp hiệu quả, hãy giữ public API nhỏ, không cho feature import implementation riêng của feature khác, đặt shared policy theo domain ownership và wiring ở composition root. Kiểm thử domain/use case, adapter và module boundaries giúp cấu trúc theo feature vẫn dễ thay đổi mà không làm suy yếu lõi nghiệp vụ.
