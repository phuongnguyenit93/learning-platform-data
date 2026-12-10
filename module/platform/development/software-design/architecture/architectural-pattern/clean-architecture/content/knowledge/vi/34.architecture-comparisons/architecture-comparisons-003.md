# Đối chiếu Onion Architecture qua lõi miền và các vòng phụ thuộc

## 1. Điểm chung: domain ở trung tâm

**Onion Architecture** và **Clean Architecture** đều đặt chính sách nghiệp vụ ở lõi, còn framework, database và giao diện nằm ở vòng ngoài. Mã nguồn ở vòng ngoài có thể phụ thuộc vào abstraction ở vòng trong; chiều ngược lại bị hạn chế. Đây là cách áp dụng Dependency Inversion và Dependency Rule để nghiệp vụ ít bị ảnh hưởng khi thay công nghệ.

Hãy hình dung một nền tảng học tập cần xuất bản khóa học. Quy tắc “chỉ khóa học ở trạng thái draft mới được xuất bản” thuộc domain. Use case điều phối việc tìm khóa học, gọi hành vi domain và lưu thay đổi. HTTP controller nhận request; SQL adapter lưu dữ liệu. Domain không cần biết request đến từ Express hay dữ liệu được lưu trong PostgreSQL.

Hai kiến trúc có chung định hướng, nhưng cách trình bày và nhấn mạnh khác nhau:

- Onion Architecture mô tả các vòng quanh domain model, thường phân biệt domain model, domain services, application services và infrastructure.
- Clean Architecture mô tả rõ hơn các nhóm Enterprise Business Rules, Application Business Rules, Interface Adapters và Frameworks/Drivers; đồng thời nhấn mạnh use case và boundary vào/ra.

Không nên coi hai tên gọi là hai sơ đồ hoàn toàn khác nhau hoặc ép mọi dự án phải có cùng số vòng. Điều cần giữ là hướng phụ thuộc và vị trí của chính sách nghiệp vụ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích lõi domain và các vòng phụ thuộc của Onion Architecture.
2. Đối chiếu các vòng Onion với các nhóm trong Clean Architecture.
3. Xác định vị trí của entity, domain service, use case, port và adapter.
4. Đọc một dependency graph để phát hiện phụ thuộc hướng ra ngoài.
5. Chọn cách tổ chức phù hợp mà không biến kiến trúc thành quy tắc đặt folder máy móc.

## 2. Nhìn hai mô hình qua các vòng

Onion Architecture thường được mô tả từ trong ra ngoài:

1. **Domain Model:** entity và value object giữ trạng thái cùng invariant cốt lõi.
2. **Domain Services:** quy tắc thuộc domain nhưng không tự nhiên nằm trong một entity.
3. **Application Services:** điều phối use case, gọi domain và abstraction cần thiết.
4. **Infrastructure:** database, message broker, file system, web framework và dịch vụ ngoài.

Clean Architecture thường dùng bốn nhóm:

1. **Entities:** quy tắc nghiệp vụ cốt lõi.
2. **Use Cases:** quy tắc ứng dụng và luồng nghiệp vụ cụ thể.
3. **Interface Adapters:** controller, presenter, gateway và chuyển đổi dữ liệu.
4. **Frameworks and Drivers:** database, web framework, UI, thiết bị và công cụ ngoài.

~~~mermaid
flowchart TB
  OUT["Infrastructure / Frameworks and Drivers<br/>Database, HTTP, message broker"]
  ADAPTER["Interface Adapters<br/>Controller, presenter, repository implementation"]
  APP["Application Services / Use Cases<br/>Điều phối một mục tiêu nghiệp vụ"]
  DOMAIN["Domain Model / Entities<br/>Invariant và hành vi cốt lõi"]
  OUT --> ADAPTER
  ADAPTER --> APP
  APP --> DOMAIN
  RULE["Source dependency hướng vào lõi"]
  RULE -.-> DOMAIN
~~~

Sơ đồ đặt hai cách gọi cạnh nhau để đối chiếu, không khẳng định mọi cách triển khai Onion phải có một layer adapter riêng. Trong cả hai mô hình, infrastructure có thể gọi các abstraction được định nghĩa ở trong; chiều phụ thuộc mã nguồn vẫn hướng vào lõi.

## 3. Bảng đối chiếu: tương đồng nhưng không đồng nhất từng tên

| Onion Architecture | Clean Architecture | Vai trò |
| --- | --- | --- |
| Domain Model | Entities | Giữ invariant và hành vi nghiệp vụ bền vững |
| Domain Services | Thường thuộc Entities/domain layer | Quy tắc domain phối hợp nhiều đối tượng |
| Application Services | Use Cases | Điều phối một mục tiêu của actor |
| Interface/Infrastructure abstractions | Input/output ports, tùy cách tổ chức | Định nghĩa hợp đồng qua boundary |
| Infrastructure | Interface Adapters và Frameworks/Drivers | Triển khai giao tiếp, persistence và framework |

Đây là mapping khái niệm, không phải phép đổi tên một-một:

- Onion Architecture thường nhấn mạnh domain model là trung tâm và các layer bên ngoài phụ thuộc vào layer bên trong.
- Clean Architecture tách rõ **use case** khỏi entity và chỉ ra controller/presenter/gateway là interface adapters.
- Vị trí interface repository có thể khác giữa các codebase Onion. Theo Dependency Rule, abstraction phải nằm ở phía trong so với implementation; use case sở hữu port nếu use case là bên cần khả năng đó.
- Một domain service không phải application service. Domain service thực hiện quy tắc domain; application service điều phối workflow và ranh giới.

## 4. Cùng một ví dụ trong hai cách tổ chức

### 4.1. Domain model giữ invariant

File `src/domain/course.ts`:

~~~ts
export type CourseStatus = "draft" | "published" | "closed";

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

  publish(): "published" | "invalid_state" {
    if (this.currentStatus !== "draft") {
      return "invalid_state";
    }
    this.currentStatus = "published";
    return "published";
  }
}
~~~

Entity bảo vệ invariant của mình. Nó không import ORM model, HTTP request, logger hoặc database client. Cả Onion và Clean Architecture đều đặt loại hành vi này trong lõi domain.

### 4.2. Application service/use case điều phối

Port được đặt trong application vì use case cần đọc và lưu khóa học:

~~~ts
// src/application/ports/course-repository.ts
import type { Course } from "../../domain/course";

export interface CourseRepository {
  findById(id: string): Promise<Course | null>;
  save(course: Course): Promise<void>;
}
~~~

Use case:

~~~ts
// src/application/publish-course.ts
import type { Course } from "../domain/course";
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

    if (course.publish() === "invalid_state") {
      return { kind: "invalid_state" };
    }

    await this.courses.save(course);
    return { kind: "published" };
  }
}
~~~

Domain trả kết quả có kiểu cho một chuyển trạng thái bị từ chối theo quy tắc dự kiến. Application chuyển kết quả đó thành outcome của use case; exception vẫn dành cho tình huống kỹ thuật hoặc bất ngờ.

### 4.3. Infrastructure adapter triển khai port

~~~ts
// src/infrastructure/sql-course-repository.ts
import { Course } from "../domain/course";
import type { CourseRepository } from
  "../application/ports/course-repository";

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

Adapter biết SQL và cách tái tạo entity. Application chỉ biết `CourseRepository`. Khi thay PostgreSQL bằng một persistence adapter khác, use case không cần import implementation mới.

### 4.4. Composition root lắp implementation

~~~ts
// src/bootstrap/create-publish-course.ts
import { PublishCourse } from "../application/publish-course";
import { SqlCourseRepository } from
  "../infrastructure/sql-course-repository";
import type { SqlClient } from
  "../infrastructure/sql-course-repository";

export function createPublishCourse(db: SqlClient): PublishCourse {
  const repository = new SqlCourseRepository(db);
  return new PublishCourse(repository);
}
~~~

Composition root nằm ngoài lõi nên được phép biết concrete adapter và use case. Trong dự án thật, HTTP controller gọi use case đã được tạo ở đây; controller không tự khởi tạo SQL repository.

## 5. Đọc dependency graph thay vì chỉ nhìn folder

Dependency Rule nói về **import/source dependency**, không phải thứ tự gọi lúc runtime:

~~~mermaid
flowchart LR
  HTTP["HTTP Controller"] --> UC["PublishCourse use case"]
  SQL["SQL Repository"] --> PORT["CourseRepository port"]
  UC --> PORT
  UC --> ENTITY["Course entity"]
  SQL --> ENTITY
  ROOT["Composition root"] --> HTTP
  ROOT --> SQL
  ROOT --> UC
~~~

Trong sơ đồ, SQL repository triển khai port do application định nghĩa. Use case không phụ thuộc vào SQL repository. Khi chạy, use case gọi method trên interface và object được inject là SQL adapter; dependency inversion cho phép luồng runtime này mà không đảo chiều source dependency.

Các dấu hiệu vi phạm:

- Entity import `Request`, `Model` của ORM hoặc client cloud.
- Application service import `SqlCourseRepository` thay vì port.
- Controller gọi trực tiếp database adapter và tự thực hiện quy tắc nghiệp vụ.
- Domain service gọi HTTP API để tự lấy dữ liệu.
- Domain/application cần biết framework để khởi tạo dependency.

## 6. Kiểm thử lõi không cần infrastructure

### 6.1. Domain test

~~~ts
import { describe, expect, it } from "vitest";
import { Course } from "../src/domain/course";

describe("Course", () => {
  it("chuyển draft thành published", () => {
    const course = Course.reconstitute("CLEAN-101", "draft");

    expect(course.publish()).toBe("published");

    expect(course.status).toBe("published");
  });

  it("không cho xuất bản khóa học đã published", () => {
    const course = Course.reconstitute("CLEAN-101", "published");

    expect(course.publish()).toBe("invalid_state");
    expect(course.status).toBe("published");
  });
});
~~~

Test entity không cần database hoặc framework. Nó xác nhận invariant ở trung tâm của cả hai kiến trúc.

### 6.2. Application test với fake port

~~~ts
import { describe, expect, it, vi } from "vitest";
import { PublishCourse } from "../src/application/publish-course";
import { Course } from "../src/domain/course";

describe("PublishCourse", () => {
  it("lưu entity sau khi domain cho phép xuất bản", async () => {
    const course = Course.reconstitute("CLEAN-101", "draft");
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "published" });

    expect(course.status).toBe("published");
    expect(save).toHaveBeenCalledWith(course);
  });

  it("không lưu khi không tìm thấy khóa học", async () => {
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

Fake repository thay thế infrastructure trong test use case. Điều này cho thấy application phụ thuộc abstraction và có thể kiểm thử độc lập với SQL.

### 6.3. Adapter integration test

SQL adapter vẫn cần integration test riêng để xác minh:

- Row được map đúng sang entity và ngược lại.
- Query dùng bound parameters.
- `save` cập nhật đúng record.
- Constraint, transaction và migration hoạt động.

Không thể kết luận SQL adapter đúng chỉ từ domain/application unit tests. Tương tự, in-memory fake không chứng minh transaction của database.

## 7. Khi nào cách diễn đạt Onion hữu ích, khi nào Clean Architecture rõ hơn?

| Bối cảnh | Onion Architecture giúp gì? | Clean Architecture giúp gì? |
| --- | --- | --- |
| Domain nhiều invariant và quy tắc phức tạp | Giữ domain model là trung tâm, phân biệt domain service | Tách entity khỏi use case cụ thể |
| Nhiều workflow của actor | Application services điều phối các layer | Mô tả từng use case và input/output boundary rõ |
| Nhiều loại giao diện | Giữ giao diện ở vòng ngoài | Nêu rõ controller, presenter và gateway là interface adapters |
| Nhiều database/provider | Infrastructure phụ thuộc abstraction bên trong | Output ports và adapter implementation thể hiện rõ điểm thay thế |
| Team cần kiểm soát dependency | Dùng quy tắc vòng trong/vòng ngoài | Dùng Dependency Rule và boundary cụ thể để viết architecture tests |

Không có kiến trúc nào tự động tốt hơn chỉ vì tên gọi. Với ứng dụng nhỏ, một domain model, vài use case và một adapter có thể đủ. Với hệ thống có nhiều workflow, team và integration, việc đặt tên boundary rõ ràng giúp review và thay đổi an toàn hơn.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Điều cần hiểu |
| --- | --- |
| Onion và Clean Architecture hoàn toàn giống nhau | Chúng chia sẻ dependency direction nhưng khác cách trình bày và mức nhấn mạnh |
| Mỗi vòng phải là một project/folder riêng | Folder là cách tổ chức; ranh giới thực nằm ở dependency và hợp đồng |
| Infrastructure luôn là nơi định nghĩa interface repository | Interface nên nằm phía trong, nơi có nhu cầu đối với khả năng đó |
| Domain service và application service là một | Domain service chứa quy tắc domain; application service điều phối use case |
| Dependency inversion nghĩa là runtime không gọi database | Runtime vẫn có thể gọi SQL adapter qua port được inject |
| Dùng Onion là không cần ports/adapters | Vẫn cần abstraction và adapter khi muốn thay công nghệ hoặc cô lập I/O |
| Unit test pass chứng minh kiến trúc đúng | Cần architecture tests để kiểm tra dependency graph và integration tests cho adapter |

## 9. Cách chọn và áp dụng

1. Xác định invariant và mô hình domain trước khi chia folder.
2. Liệt kê các workflow/actor mà application phải hỗ trợ.
3. Định nghĩa use case và port ở phía trong theo nhu cầu của application.
4. Đặt HTTP, SQL, message broker và framework ở vòng ngoài.
5. Dùng composition root để inject implementation.
6. Kiểm thử domain và use case bằng unit test; kiểm thử adapter bằng integration/contract test.
7. Thêm architecture test để ngăn import hướng ra ngoài.

### Checklist review

- Domain model có độc lập framework và persistence?
- Domain service có chứa quy tắc miền thay vì I/O?
- Application service/use case có điều phối thay vì tự triển khai SQL/HTTP?
- Port được định nghĩa ở phía trong so với adapter?
- Inbound và outbound adapter giao tiếp qua application boundary?
- Composition root là nơi lắp implementation?
- Dependency graph có hướng vào lõi và không có cycle?
- Test domain/use case chạy không cần infrastructure?
- Adapter có integration test riêng?

## 10. Bài tập vận dụng

**Tình huống A — Thay PostgreSQL bằng document database:** Hãy xác định file nào cần thay, file nào giữ nguyên nếu application chỉ phụ thuộc `CourseRepository`.

**Tình huống B — Domain service gọi HTTP:** Một `EnrollmentPolicy` gọi API thanh toán để lấy trạng thái giao dịch. Hãy phân tích vì sao trách nhiệm này làm lõi domain phụ thuộc infrastructure và đề xuất boundary phù hợp.

**Tình huống C — So sánh hai sơ đồ:** Hãy ánh xạ Domain Model, Application Services và Infrastructure của Onion sang Entities, Use Cases, Interface Adapters và Frameworks/Drivers của Clean Architecture. Nêu ít nhất một điểm không ánh xạ một-một.

**Gợi ý:** (A) thay SQL adapter và wiring; domain/use case/port giữ nguyên nếu semantics port không đổi; (B) application gọi payment port, adapter giao tiếp HTTP, policy chỉ đánh giá dữ kiện miền; (C) domain model gần với entities, application services gần use cases, còn infrastructure có thể trải qua cả interface adapters và frameworks/drivers.

## 11. Kết luận

Onion Architecture và Clean Architecture cùng bảo vệ lõi nghiệp vụ bằng cách hướng source dependency vào trong. Onion nhấn mạnh domain model và các vòng phụ thuộc; Clean Architecture diễn đạt rõ entity, use case, interface adapter, framework/driver và boundary vào/ra.

Khi thiết kế hệ thống, hãy đối chiếu theo trách nhiệm thực tế: invariant ở domain, workflow ở application, hợp đồng ở port và tích hợp ở adapter. Kiến trúc được giữ đúng khi use case có thể kiểm thử bằng fake, adapter có thể thay thế qua contract và dependency graph không cho phép chi tiết bên ngoài rò vào lõi.
