# Entity chỉ chứa dữ liệu trong khi controller hoặc service nắm mọi quy tắc

## 1. Dấu hiệu của anemic domain model

Một entity có thể chỉ gồm thuộc tính và getter/setter, trong khi controller hoặc application service thực hiện mọi kiểm tra và thay đổi trạng thái. Cách tổ chức này thường được gọi là **Anemic Domain Model**: đối tượng miền mang dữ liệu nhưng không bảo vệ hành vi và invariant của chính nó.

Ví dụ, quy tắc xuất bản khóa học là: chỉ khóa học ở trạng thái draft mới được xuất bản. Nếu mọi controller đều tự kiểm tra trạng thái trước khi cập nhật, một đường gọi mới như background job hoặc CLI có thể quên điều kiện đó. Quy tắc bị phân tán, lặp lại và dễ mâu thuẫn.

Trong Clean Architecture, cần đặt hành vi vào đúng nơi:

- **Entity/value object:** bảo vệ invariant và chuyển trạng thái của chính đối tượng.
- **Domain service/policy:** xử lý quy tắc miền cần phối hợp nhiều entity/value object mà không thuộc tự nhiên về một đối tượng.
- **Application use case:** điều phối luồng công việc, tải dữ liệu qua port, gọi domain behavior và lưu kết quả.
- **Controller:** chuyển HTTP input thành application input và map kết quả thành HTTP response.

Mục tiêu không phải đưa mọi dòng code vào entity. Mục tiêu là để quy tắc nghiệp vụ có một nơi sở hữu rõ ràng và luôn được thực thi dù hành động đến từ HTTP, queue hay CLI.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện entity chỉ chứa dữ liệu và controller/service đang ôm quy tắc.
2. Phân biệt invariant của entity, domain policy và workflow của use case.
3. Chuyển quy tắc từ controller vào hành vi domain có tên rõ ràng.
4. Giữ application service ở vai trò điều phối qua port.
5. Viết unit test bảo vệ quy tắc và test use case bảo đảm không lưu khi bị từ chối.
6. Nhận biết trường hợp CRUD đơn giản không cần ép thành rich domain model.

## 2. Nhìn vào mã nguồn để nhận diện vấn đề

Entity anemic:

~~~ts
// course.ts
export class Course {
  constructor(
    public id: string,
    public title: string,
    public status: "draft" | "published" | "closed",
  ) {}
}
~~~

Controller chứa quy tắc:

~~~ts
// course-controller.ts — ví dụ có vấn đề
async function publishCourse(courseId: string) {
  const course = await repository.findById(courseId);
  if (!course) return { status: 404 };

  if (course.status !== "draft") {
    return { status: 409 };
  }

  course.status = "published";
  await repository.save(course);
  return { status: 200 };
}
~~~

Thoạt nhìn code ngắn và chạy được. Vấn đề xuất hiện khi một endpoint khác, một worker hoặc một lệnh quản trị cũng cần xuất bản khóa học. Nếu mỗi nơi tự kiểm tra status, các quy tắc sẽ dần khác nhau. Nếu một service chỉ gọi setter, nó có thể thay trạng thái từ closed sang published mà không qua điều kiện.

Các dấu hiệu thường gặp:

- Entity chỉ có constructor, getter/setter và không có hành vi nghiệp vụ.
- Controller chứa nhiều nhánh if/else về trạng thái, quyền, giới hạn hoặc tính hợp lệ nghiệp vụ.
- Nhiều service lặp lại cùng điều kiện trước khi thay đổi dữ liệu.
- Bất kỳ caller nào cũng có thể set trạng thái trực tiếp.
- Unit test phải dựng controller hoặc mock nhiều repository chỉ để kiểm tra một invariant.

Không phải mọi entity ít method đều sai. Một read model hoặc bản ghi thuần dữ liệu có thể hợp lý. Cần xem độ phức tạp và tầm quan trọng của quy tắc nghiệp vụ, không đánh giá chỉ dựa vào số lượng method.

## 3. Phân bổ trách nhiệm vào đúng lớp

| Quy tắc hoặc trách nhiệm | Nơi phù hợp | Ví dụ |
| --- | --- | --- |
| Một khóa học chỉ xuất bản từ draft | Entity | Course.publish() |
| Tiêu đề không được rỗng | Value object hoặc entity | CourseTitle.create() |
| Học viên phải hoàn thành các môn tiên quyết | Domain service/policy nếu cần phối hợp dữ kiện nhiều entity | EnrollmentPolicy |
| Tìm khóa học, gọi hành vi domain, lưu thay đổi | Application use case | PublishCourse.execute() |
| Kiểm tra cú pháp ID, đọc HTTP body, trả status code | Inbound adapter/controller | PublishCourseController |
| Chạy SQL hoặc gọi API ngoài | Outbound adapter | SqlCourseRepository |

Một mẹo phân biệt:

- Nếu câu hỏi là **“đối tượng này có được phép chuyển trạng thái như vậy không?”**, hãy xem xét entity.
- Nếu câu hỏi là **“nhiều đối tượng/dữ kiện miền có thỏa một chính sách chung không?”**, hãy xem xét domain service.
- Nếu câu hỏi là **“cần gọi những bước nào để hoàn thành yêu cầu của actor?”**, đó là use case.
- Nếu câu hỏi là **“HTTP 409 hay 404?”**, đó là controller/presentation adapter.

## 4. Đưa invariant về entity

Entity nên cung cấp hành vi có tên theo ngôn ngữ miền. Không để caller sửa trực tiếp trạng thái quan trọng.

~~~ts
// src/domain/course.ts
export type CourseStatus = "draft" | "published" | "closed";

export type PublishOutcome =
  | { kind: "published" }
  | { kind: "invalid_state"; currentStatus: CourseStatus }
  | { kind: "title_required" };

export class Course {
  private constructor(
    readonly id: string,
    private currentTitle: string,
    private currentStatus: CourseStatus,
  ) {}

  static reconstitute(
    id: string,
    title: string,
    status: CourseStatus,
  ): Course {
    return new Course(id, title, status);
  }

  get title(): string {
    return this.currentTitle;
  }

  get status(): CourseStatus {
    return this.currentStatus;
  }

  publish(): PublishOutcome {
    if (this.currentStatus !== "draft") {
      return {
        kind: "invalid_state",
        currentStatus: this.currentStatus,
      };
    }

    if (!this.currentTitle.trim()) {
      return { kind: "title_required" };
    }

    this.currentStatus = "published";
    return { kind: "published" };
  }

  close(): void {
    if (this.currentStatus !== "published") {
      throw new Error("ONLY_PUBLISHED_COURSE_CAN_CLOSE");
    }
    this.currentStatus = "closed";
  }
}
~~~

Ở đây:

- Trạng thái được giữ trong field private.
- Caller không thể gán trực tiếp status qua public property.
- publish() kiểm tra điều kiện và tự thay đổi trạng thái khi hợp lệ.
- Kết quả từ chối có kiểu rõ ràng để use case chuyển thành outcome phù hợp.
- Entity không biết HTTP, database, logger hoặc framework.

Factory/reconstitution là đường tạo entity từ dữ liệu đã lưu. Dữ liệu đầu vào vẫn phải được validate ở boundary và các invariant quan trọng cần được bảo vệ trong domain. Nếu hệ thống có nhiều cách tạo khóa học, hãy thiết kế factory nghiệp vụ phù hợp thay vì cho phép mọi caller dựng trạng thái tùy ý.

## 5. Quy tắc phối hợp nhiều đối tượng thuộc domain service

Không nên nhồi mọi quy tắc vào một entity. Ví dụ ghi danh cần xem cả khóa học, lịch sử hoàn thành của học viên và chính sách tiên quyết. Đây có thể là domain policy:

~~~ts
// src/domain/enrollment-policy.ts
export type EnrollmentFacts = Readonly<{
  courseStatus: "draft" | "published" | "closed";
  requiredCourseIds: readonly string[];
  completedCourseIds: readonly string[];
}>;

export type EnrollmentDecision =
  | { kind: "allowed" }
  | { kind: "course_not_open" }
  | { kind: "prerequisites_missing"; courseIds: readonly string[] };

export class EnrollmentPolicy {
  evaluate(facts: EnrollmentFacts): EnrollmentDecision {
    if (facts.courseStatus !== "published") {
      return { kind: "course_not_open" };
    }

    const completed = new Set(facts.completedCourseIds);
    const missing = facts.requiredCourseIds.filter(
      id => !completed.has(id),
    );

    if (missing.length > 0) {
      return { kind: "prerequisites_missing", courseIds: missing };
    }
    return { kind: "allowed" };
  }
}
~~~

Policy này thuần: nó nhận facts đã có và trả quyết định, không tự truy vấn repository. Application use case chịu trách nhiệm tải các dữ kiện cần thiết rồi gọi policy. Nếu quy tắc thực sự là invariant riêng của một entity, không cần tách thành domain service chỉ để tăng số lớp.

## 6. Application service điều phối, không sở hữu invariant

Application use case thực hiện workflow:

1. Tìm khóa học qua repository port.
2. Trả not_found nếu không tồn tại.
3. Gọi hành vi publish() trên entity.
4. Chuyển kết quả domain thành kết quả use case.
5. Lưu entity nếu chuyển trạng thái thành công.

~~~ts
// src/application/ports/course-repository.ts
import type { Course } from "../../domain/course";

export interface CourseRepository {
  findById(id: string): Promise<Course | null>;
  save(course: Course): Promise<void>;
}
~~~

~~~ts
// src/application/publish-course.ts
import type { CourseRepository } from "./ports/course-repository";

export type PublishCourseResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" }
  | { kind: "title_required" };

export class PublishCourse {
  constructor(private readonly courses: CourseRepository) {}

  async execute(courseId: string): Promise<PublishCourseResult> {
    const course = await this.courses.findById(courseId);
    if (!course) return { kind: "not_found" };

    const outcome = course.publish();
    if (outcome.kind === "invalid_state") {
      return { kind: "invalid_state" };
    }
    if (outcome.kind === "title_required") {
      return outcome;
    }

    await this.courses.save(course);
    return { kind: "published" };
  }
}
~~~

Use case không tự kiểm tra status rồi gán field. Nó gọi entity và phản ứng với kết quả. Repository là port do application sở hữu; SQL adapter triển khai port ở vòng ngoài.

## 7. Controller chỉ xử lý giao thức

Controller nhận input, gọi use case và map outcome sang HTTP:

~~~ts
// src/adapters/http/publish-course-controller.ts
import type { PublishCourse } from "../../application/publish-course";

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
        return { status: 409, body: { code: "COURSE_NOT_PUBLISHABLE" } };
      case "title_required":
        return { status: 422, body: { code: "COURSE_TITLE_REQUIRED" } };
    }
  }
}
~~~

Controller không quyết định khóa học có được xuất bản không. Nó không truy cập repository, không sửa entity và không lặp lại domain conditions. Nếu mai sau có CLI hoặc message handler, chúng cũng gọi cùng use case và nhận cùng quyết định miền.

## 8. Kiểm thử quy tắc tại nơi sở hữu

### 8.1. Entity test

~~~ts
import { describe, expect, it } from "vitest";
import { Course } from "../src/domain/course";

describe("Course.publish", () => {
  it("xuất bản khóa học draft có tiêu đề hợp lệ", () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "draft",
    );

    expect(course.publish()).toEqual({ kind: "published" });
    expect(course.status).toBe("published");
  });

  it("không xuất bản khóa học đã đóng", () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "closed",
    );

    expect(course.publish()).toEqual({
      kind: "invalid_state",
      currentStatus: "closed",
    });
    expect(course.status).toBe("closed");
  });

  it("không xuất bản khóa học thiếu tiêu đề", () => {
    const course = Course.reconstitute("CLEAN-101", "  ", "draft");

    expect(course.publish()).toEqual({ kind: "title_required" });
    expect(course.status).toBe("draft");
  });
});
~~~

Đây là test quan trọng nhất cho invariant: nó không cần repository, HTTP server hay framework.

### 8.2. Domain policy test

~~~ts
import { describe, expect, it } from "vitest";
import { EnrollmentPolicy } from "../src/domain/enrollment-policy";

describe("EnrollmentPolicy", () => {
  const policy = new EnrollmentPolicy();

  it("cho phép khi khóa học mở và đã hoàn thành mọi tiên quyết", () => {
    expect(policy.evaluate({
      courseStatus: "published",
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION", "BASICS"],
    })).toEqual({ kind: "allowed" });
  });

  it("trả về chính xác các môn tiên quyết còn thiếu", () => {
    expect(policy.evaluate({
      courseStatus: "published",
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION"],
    })).toEqual({
      kind: "prerequisites_missing",
      courseIds: ["BASICS"],
    });
  });
});
~~~

Test policy dùng facts nhỏ và có ý nghĩa. Không mock database vì policy không sở hữu I/O.

### 8.3. Use case test

~~~ts
import { describe, expect, it, vi } from "vitest";
import { Course } from "../src/domain/course";
import { PublishCourse } from "../src/application/publish-course";

describe("PublishCourse use case", () => {
  it("lưu entity sau khi domain cho phép xuất bản", async () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "draft",
    );
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "published" });
    expect(save).toHaveBeenCalledWith(course);
  });

  it("không lưu khi entity từ chối chuyển trạng thái", async () => {
    const course = Course.reconstitute(
      "CLEAN-101",
      "Clean Architecture",
      "closed",
    );
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "invalid_state" });
    expect(save).not.toHaveBeenCalled();
  });

  it("không lưu khi entity yêu cầu tiêu đề", async () => {
    const course = Course.reconstitute("CLEAN-101", "  ", "draft");
    const save = vi.fn(async () => {});
    const useCase = new PublishCourse({
      async findById() { return course; },
      save,
    });

    await expect(useCase.execute("CLEAN-101"))
      .resolves.toEqual({ kind: "title_required" });
    expect(save).not.toHaveBeenCalled();
  });

  it("không gọi save khi khóa học không tồn tại", async () => {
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

Test use case kiểm tra điều phối qua port. Nó không cần biết adapter đang dùng PostgreSQL, document database hay in-memory fake.

## 9. Không chuyển mọi quy tắc vào entity một cách máy móc

“Fat controller” không nên được thay bằng “fat entity”. Cần phân biệt:

- Quy tắc bảo vệ trạng thái của một đối tượng thuộc entity đó.
- Quy tắc phối hợp nhiều đối tượng thuộc domain service/policy.
- Workflow nhiều bước và I/O thuộc application use case.
- Quy tắc định dạng, authentication protocol và HTTP status thuộc adapter.

Ví dụ, kiểm tra học viên đã hoàn thành môn tiên quyết cần dữ kiện từ learner và course. Đưa toàn bộ truy vấn dữ liệu vào Course entity sẽ khiến entity phụ thuộc persistence. Thay vào đó, use case tải facts qua các port rồi gọi EnrollmentPolicy.

Anemic model cũng có thể là lựa chọn chấp nhận được cho:

- CRUD đơn giản, ít invariant và không có hành vi chuyển trạng thái phức tạp.
- Read model/projection chỉ phục vụ truy vấn.
- DTO hoặc persistence record không đại diện cho domain entity.

Không nên tạo method giả tạo như getName()/setName() chỉ để entity trông “giàu hành vi”. Hãy đưa vào những hành vi có ý nghĩa và bảo vệ quy tắc thực sự.

## 10. Các dấu hiệu và cách tái cấu trúc

| Dấu hiệu | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Controller có nhiều nhánh trạng thái nghiệp vụ | Giao thức và policy bị trộn | Chuyển invariant vào entity/domain policy |
| Nhiều service tự gán cùng field status | Entity không bảo vệ state transition | Thêm method nghiệp vụ, giới hạn setter |
| Cùng một điều kiện xuất hiện ở nhiều endpoint | Quy tắc bị phân tán | Đưa về một domain behavior/policy |
| Entity gọi repository hoặc HTTP client | Domain bị kéo ra ngoài | Tải facts ở use case, truyền vào domain |
| Application service chứa toàn bộ phép tính miền | Domain behavior bị đặt sai tầng | Chuyển phần tính toán thuần về entity/value object/policy |
| Mọi thao tác chỉ là CRUD nhưng vẫn nhiều abstraction | Thiết kế quá mức | Giữ model đơn giản theo nhu cầu thực |

Quy trình refactor:

1. Tìm một quy tắc lặp hoặc có nguy cơ bị bỏ qua.
2. Viết test mô tả hành vi hiện tại và các trường hợp từ chối.
3. Xác định quy tắc thuộc một entity hay nhiều đối tượng.
4. Tạo method/policy có tên theo ngôn ngữ nghiệp vụ.
5. Chuyển controller/use case sang gọi hành vi đó.
6. Xóa điều kiện trùng lặp và setter công khai không còn cần.
7. Chạy unit, application và adapter tests để xác nhận boundary.

### Checklist review

- Entity có bảo vệ invariant và state transition quan trọng?
- Controller có còn chứa điều kiện nghiệp vụ?
- Domain service có thực sự xử lý quy tắc liên đối tượng?
- Application use case điều phối qua port thay vì tự gán trạng thái?
- Entity/domain policy không gọi database, HTTP hoặc framework?
- Kết quả từ chối có kiểu và được map ở presentation?
- Test domain không cần hạ tầng?
- Test use case chứng minh không lưu khi domain từ chối?
- Model có được giữ đơn giản ở nơi chỉ cần CRUD/read projection?

## 11. Bài tập vận dụng

**Tình huống A — Nhiều endpoint xuất bản:** HTTP controller và admin service đều kiểm tra status trước khi gán published. Hãy chuyển quy tắc vào domain và viết test để bảo đảm mọi caller nhận cùng kết quả.

**Tình huống B — Quy tắc tiên quyết:** Course cần biết learner đã hoàn thành các môn trước khi ghi danh. Hãy quyết định phần nào thuộc entity, phần nào thuộc EnrollmentPolicy và dữ kiện do use case tải.

**Tình huống C — CRUD đơn giản:** Một bảng danh mục chỉ có mã và tên, không có invariant hay workflow. Có cần tạo rich entity với nhiều method không? Giải thích dựa trên độ phức tạp nghiệp vụ.

**Gợi ý:** (A) tạo Course.publish() trả typed outcome; (B) use case tải course/learner facts, policy đánh giá, entity bảo vệ invariant riêng; (C) model dữ liệu đơn giản có thể phù hợp, không cần abstraction chỉ để làm đẹp kiến trúc.

## 12. Kết luận

Entity chỉ chứa dữ liệu trong khi controller hoặc service nắm mọi quy tắc là dấu hiệu domain behavior bị phân tán. Khi invariant được bảo vệ ở entity và quy tắc phối hợp được đặt trong domain policy, mọi caller có thể dùng cùng một hành vi mà không phải tự nhớ các điều kiện.

Application use case vẫn giữ vai trò điều phối qua port; controller chỉ chuyển đổi giao thức và kết quả. Kiểm thử entity/policy độc lập cùng test use case về lưu trữ giúp xác nhận quy tắc nằm đúng nơi, đồng thời tránh ép mọi model CRUD thành rich domain model.
