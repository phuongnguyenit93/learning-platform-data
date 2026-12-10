# Kiểm tra cấu trúc mã có thể hiện được mục tiêu và ngôn ngữ nghiệp vụ

## 1. Kiến trúc tốt phải giúp người đọc nhận ra hệ thống đang làm gì

Clean Architecture giúp tách chính sách nghiệp vụ khỏi giao diện, database và framework. Tuy nhiên, dependency direction đúng chưa đủ để chứng minh cấu trúc mã phản ánh đúng mục tiêu sản phẩm. Một codebase có thể có đủ thư mục entities, use-cases, repositories và controllers nhưng vẫn khó trả lời:

- Hệ thống hỗ trợ những năng lực nghiệp vụ nào?
- Người học, giảng viên hoặc quản trị viên có thể thực hiện những hành động gì?
- Quy tắc ghi danh, xuất bản khóa học hay theo dõi tiến độ nằm ở đâu?
- Một thay đổi nghiệp vụ sẽ tác động đến những module nào?

Architecture review cần kiểm tra khả năng truy vết từ mục tiêu và thuật ngữ nghiệp vụ đến use case, domain model, boundary, adapter và test. Người đọc nên hiểu ý nghĩa của module qua tên và trách nhiệm của nó, không phải lần theo hàng loạt class chung chung như Manager, Processor, Helper hoặc DataService.

Trong bài này, ví dụ thuộc một nền tảng học tập. Các năng lực minh họa gồm quản lý khóa học, xuất bản khóa học, ghi danh học viên và theo dõi tiến độ. Đây là ví dụ thiết kế để thực hành review, không phải giả định về cấu trúc của một sản phẩm cụ thể.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Truy vết mục tiêu sản phẩm tới capability, use case và domain concept.
2. Đánh giá tên module/class/method có dùng đúng ngôn ngữ nghiệp vụ không.
3. Phát hiện cấu trúc kỹ thuật che khuất năng lực sản phẩm hoặc trộn nhiều capability.
4. Kiểm tra domain ownership, boundary và hướng phụ thuộc.
5. Dùng test và dependency rules để xác minh các phần có thể tự động hóa.
6. Đưa ra review finding có bằng chứng, tác động và hướng xử lý cụ thể.

## 2. Bắt đầu từ mục tiêu và thuật ngữ được thống nhất

Trước khi review folder hoặc class, hãy đọc yêu cầu sản phẩm và lập một glossary nhỏ. Glossary làm rõ từ nào có nghĩa nghiệp vụ cụ thể, ai sử dụng từ đó và các khái niệm liên quan.

Ví dụ:

| Thuật ngữ | Ý nghĩa trong miền | Không nên dùng thay thế tùy tiện |
| --- | --- | --- |
| Course | Khóa học có nội dung, trạng thái và điều kiện xuất bản | Product, Item |
| Learner | Người học tham gia khóa học | User nếu cần phân biệt vai trò |
| Instructor | Người tạo/quản lý nội dung khóa học | Admin |
| Enrollment | Quan hệ ghi danh của một learner vào một course | Registration nếu hai từ bị dùng lẫn |
| Prerequisite | Điều kiện học trước khi được ghi danh | Requirement chung chung |
| Learning Progress | Tiến độ hoàn thành nội dung học | Status nếu không nói rõ trạng thái nào |
| Publish Course | Hành động đưa khóa học sang trạng thái có thể được ghi danh | Update Course |

Glossary không phải danh sách từ tiếng Anh cần ép vào code. Nó là thỏa thuận về ý nghĩa. Nếu nghiệp vụ dùng “ghi danh”, code nên dùng Enrollment; không nên tạo thêm Registration cho cùng khái niệm trừ khi chúng thực sự khác nhau.

Một thuật ngữ cần được định nghĩa đủ để phân biệt với thuật ngữ gần nghĩa. Ví dụ, Course.status = published mô tả trạng thái khóa học; Enrollment.status = active mô tả trạng thái ghi danh. Dùng một enum Status dùng chung cho cả hai dễ làm mờ ý nghĩa và tạo các trạng thái không hợp lệ.

## 3. Truy vết từ mục tiêu đến cấu trúc mã

Review theo chuỗi:

1. **Business goal:** kết quả mà sản phẩm hoặc actor cần đạt.
2. **Capability:** năng lực nghiệp vụ mà hệ thống cung cấp.
3. **Use case:** hành động cụ thể của actor hoặc workflow.
4. **Domain concept/policy:** entity, value object và quy tắc bảo vệ hành vi.
5. **Boundary/port:** khả năng use case cần hoặc kết quả cần trả ra.
6. **Adapter:** HTTP, database, queue hoặc dịch vụ ngoài triển khai giao tiếp.
7. **Tests:** bằng chứng hành vi và dependency boundary được giữ đúng.

Ví dụ bảng truy vết:

| Business goal | Capability | Use case | Domain concept | Boundary |
| --- | --- | --- | --- | --- |
| Học viên học được khóa phù hợp | Enrollment | Enroll Learner | Learner, Course, Enrollment, Prerequisite | CourseCatalog, EnrollmentRepository |
| Giảng viên đưa nội dung lên hệ thống | Course Publishing | Publish Course | Course, PublicationPolicy | CourseRepository, AuditRecorder |
| Học viên theo dõi kết quả học | Learning Progress | Record Lesson Completion | Lesson, LearningProgress | ProgressRepository |

Nếu một goal không tìm thấy use case hoặc một use case không liên hệ được với capability nào, cần hỏi lại phạm vi và mục đích của code. Có thể đó là một workflow kỹ thuật cần thiết; khi ấy hãy giải thích nó phục vụ capability nào.

## 4. Tên và cấu trúc module có thể hiện capability không?

Một cấu trúc chỉ phân loại theo công nghệ:

~~~text
src/
  controllers/
  services/
  managers/
  repositories/
  models/
  helpers/
~~~

không cho biết CourseService xử lý xuất bản, ghi danh hay tiến độ. Khi số lượng tính năng tăng, các class liên quan cùng một thay đổi bị rải qua nhiều folder và các class chung dễ trở thành nơi chứa logic của nhiều miền.

Có thể tổ chức theo capability rồi giữ các boundary bên trong:

~~~text
src/
  courses/
    domain/
      course.ts
      publication-policy.ts
    application/
      publish-course.ts
      ports/
        course-repository.ts
        audit-recorder.ts
    adapters/
      http/
      persistence/
    public/
      index.ts
  enrollments/
    domain/
      enrollment.ts
      prerequisite-policy.ts
    application/
      enroll-learner.ts
      ports/
        course-catalog.ts
        enrollment-repository.ts
    adapters/
      http/
      persistence/
    public/
      index.ts
  learning-progress/
    domain/
    application/
    adapters/
  bootstrap/
~~~

Đây là một lựa chọn tổ chức, không phải folder template bắt buộc. Feature đơn giản có thể không cần đủ mọi thư mục. Điều cần review là:

- Mỗi module có capability và ownership rõ không?
- Các use case trong module có phục vụ cùng một mục tiêu nghiệp vụ không?
- Domain và application có độc lập framework/persistence không?
- Feature khác có import private implementation của module này không?
- Public API có thể hiện đúng những khả năng module muốn cung cấp không?

## 5. So sánh tên kỹ thuật chung chung với tên nghiệp vụ

| Tên khó hiểu | Tên thể hiện ý định | Vì sao rõ hơn |
| --- | --- | --- |
| DataManager | EnrollmentRepository | Nêu rõ dữ liệu thuộc aggregate nào |
| ProcessRequest | EnrollLearner | Nêu hành động và actor |
| UpdateStatus | PublishCourse | Nêu chuyển đổi nghiệp vụ cụ thể |
| Item | Course hoặc Lesson | Phân biệt khái niệm miền |
| CheckService | PrerequisitePolicy | Nêu quy tắc đang được đánh giá |
| CommonHelper | Một hàm có tên theo hành vi | Tránh gom logic không cùng trách nhiệm |

Không phải mọi tên kỹ thuật đều cần chuyển thành thuật ngữ nghiệp vụ. SqlTransaction, HttpClient, Clock hoặc JsonSerializer là những tên phù hợp ở vòng ngoài. Review cần tập trung vào tên và abstraction ở domain/application/public API, nơi thuật ngữ nghiệp vụ có giá trị cao nhất.

Tên method nên nói lên hành vi hoặc câu hỏi miền:

~~~ts
// Mơ hồ: người đọc phải mở method để biết quy tắc.
service.process(data);
course.updateStatus("published");

// Thể hiện ý định nghiệp vụ.
enrollLearner.execute({ learnerId, courseId });
course.publish();
prerequisitePolicy.evaluate(learner, course);
~~~

Tránh đặt tên quá dài bằng cách ghép mọi điều kiện vào method name. Tên tốt là tên ngắn nhất vẫn giữ được ý nghĩa trong glossary và ngữ cảnh module.

## 6. Review một use case theo ngôn ngữ nghiệp vụ

Giả sử yêu cầu là: “Học viên được ghi danh vào khóa học đã xuất bản nếu đã hoàn thành các khóa tiên quyết và chưa ghi danh trước đó.”

Use case nên thể hiện mục tiêu đó:

~~~ts
// enrollments/application/ports/enrollment-ports.ts
import type { Enrollment } from "../../domain/enrollment";

export interface CourseCatalog {
  findPublishedById(courseId: string): Promise<{
    id: string;
    prerequisiteCourseIds: readonly string[];
  } | null>;
}

export interface LearningProgressReader {
  completedCourseIdsFor(learnerId: string): Promise<readonly string[]>;
}

export interface EnrollmentRepository {
  find(learnerId: string, courseId: string): Promise<Enrollment | null>;
  save(enrollment: Enrollment): Promise<void>;
}

export interface EnrollmentIdGenerator {
  next(): string;
}
~~~

Policy và entity thuộc domain:

~~~ts
// enrollments/domain/prerequisite-policy.ts
export type PrerequisiteDecision =
  | { kind: "met" }
  | { kind: "not_met"; missingCourseIds: string[] };

export class PrerequisitePolicy {
  evaluate(input: {
    requiredCourseIds: readonly string[];
    completedCourseIds: readonly string[];
  }): PrerequisiteDecision {
    const completed = new Set(input.completedCourseIds);
    const missingCourseIds = input.requiredCourseIds.filter(
      id => !completed.has(id),
    );
    return missingCourseIds.length === 0
      ? { kind: "met" }
      : { kind: "not_met", missingCourseIds };
  }
}
~~~

~~~ts
// enrollments/domain/enrollment.ts
export class Enrollment {
  private constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
  ) {}

  static start(input: {
    id: string;
    learnerId: string;
    courseId: string;
  }): Enrollment {
    return new Enrollment(input.id, input.learnerId, input.courseId);
  }
}
~~~

Use case điều phối các port:

~~~ts
// enrollments/application/enroll-learner.ts
import { Enrollment } from "../domain/enrollment";
import type {
  CourseCatalog,
  EnrollmentIdGenerator,
  EnrollmentRepository,
  LearningProgressReader,
} from "./ports/enrollment-ports";
import type { PrerequisitePolicy } from "../domain/prerequisite-policy";

export type EnrollLearnerResult =
  | { kind: "enrolled"; enrollmentId: string }
  | { kind: "course_unavailable" }
  | { kind: "already_enrolled" }
  | { kind: "prerequisites_not_met"; missingCourseIds: string[] };

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly enrollments: EnrollmentRepository,
    private readonly prerequisites: PrerequisitePolicy,
    private readonly progress: LearningProgressReader,
    private readonly ids: EnrollmentIdGenerator,
  ) {}

  async execute(input: {
    learnerId: string;
    courseId: string;
  }): Promise<EnrollLearnerResult> {
    const course = await this.courses.findPublishedById(input.courseId);
    if (!course) return { kind: "course_unavailable" };

    const existing = await this.enrollments.find(
      input.learnerId,
      input.courseId,
    );
    if (existing) return { kind: "already_enrolled" };

    const completedCourseIds =
      await this.progress.completedCourseIdsFor(input.learnerId);
    const decision = this.prerequisites.evaluate({
      requiredCourseIds: course.prerequisiteCourseIds,
      completedCourseIds,
    });
    if (decision.kind === "not_met") {
      return {
        kind: "prerequisites_not_met",
        missingCourseIds: decision.missingCourseIds,
      };
    }

    const enrollment = Enrollment.start({
      id: this.ids.next(),
      learnerId: input.learnerId,
      courseId: input.courseId,
    });
    await this.enrollments.save(enrollment);
    return { kind: "enrolled", enrollmentId: enrollment.id };
  }
}
~~~

Trong hệ thống thực, learnerId phải đến từ identity đã xác thực; không tin ID do client tự khai báo nếu nó có thể cho phép ghi danh thay người khác. Use case tải lịch sử hoàn thành qua LearningProgressReader, còn policy chỉ nhận facts thuần và đánh giá quy tắc. Như vậy domain không phụ thuộc vào hệ thống tiến độ, database hoặc API.

Một review tốt sẽ hỏi:

- EnrollLearner có phản ánh đúng hành động mà nghiệp vụ gọi là “ghi danh” không?
- PrerequisitePolicy có thực sự sở hữu quy tắc tiên quyết hay chỉ chuyển tiếp lời gọi?
- CourseCatalog trả về dữ liệu tối thiểu cần thiết hay để use case phụ thuộc vào ORM model?
- EnrollmentRepository có giới hạn theo learner/course và bảo vệ duplicate enrollment ở database không?
- Kết quả prerequisites_not_met có được controller map thành response phù hợp mà không để HTTP status lọt vào application không?

## 7. Kiểm tra domain concept và ownership

Một dấu hiệu cấu trúc không phản ánh nghiệp vụ là cùng một quy tắc bị sở hữu bởi nhiều module hoặc không module nào chịu trách nhiệm.

Ví dụ:

- Course sở hữu trạng thái draft/published/archived và transition xuất bản.
- Enrollment sở hữu trạng thái ghi danh như active/completed/cancelled.
- PrerequisitePolicy đánh giá điều kiện học trước.
- LearningProgress sở hữu quy tắc hoàn thành lesson hoặc module.

Không nên đặt mọi trạng thái vào một UserService hay StatusManager. Cũng không nên tạo một entity Status tổng quát để biểu diễn các state machine không liên quan.

Khi hai capability cùng cần một quy tắc, hãy xác định domain owner. Có thể công bố một abstraction hoặc domain event ổn định để capability khác sử dụng. Tránh import entity private của module khác hoặc sao chép invariant thành hai bản độc lập.

## 8. Review dependency direction và boundary

Tên nghiệp vụ rõ nhưng dependency sai vẫn là vi phạm Clean Architecture. Ví dụ EnrollLearner import SqlEnrollmentRepository sẽ khiến use case biết chi tiết persistence. Ngược lại, adapter có thể triển khai port mà application định nghĩa.

Dependency graph mong muốn:

~~~mermaid
flowchart TB
  HTTP["HTTP Controller"] --> UC["EnrollLearner use case"]
  UC --> PORTS["CourseCatalog / EnrollmentRepository"]
  UC --> DOMAIN["PrerequisitePolicy / Enrollment"]
  SQL["SQL adapters"] --> PORTS
  ROOT["Composition root"] --> HTTP
  ROOT --> UC
  ROOT --> SQL
~~~

Review cần xác nhận:

- Domain không import application, adapter, framework hoặc database.
- Application phụ thuộc domain và port, không phụ thuộc concrete adapter.
- Inbound adapter gọi use case, không tự thực hiện domain policy.
- Outbound adapter triển khai port và map dữ liệu persistence sang domain/application types.
- Composition root là nơi biết implementation cụ thể.
- Module khác giao tiếp qua public API hoặc integration contract.

Một cấu trúc có tên module đẹp nhưng import graph xuyên tầng không phải boundary thật. Dùng architecture test để kiểm tra dependency direction thay vì chỉ dựa vào quy ước folder.

## 9. Kiểm thử để chứng minh mục tiêu và cấu trúc được giữ đúng

### 9.1. Domain test theo ngôn ngữ nghiệp vụ

Ví dụ policy tiên quyết:

~~~ts
import { describe, expect, it } from "vitest";
import { PrerequisitePolicy } from
  "../src/enrollments/domain/prerequisite-policy";

describe("PrerequisitePolicy", () => {
  const policy = new PrerequisitePolicy();

  it("cho phép khi learner hoàn thành tất cả prerequisite", () => {
    expect(policy.evaluate({
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION", "BASICS", "EXTRA"],
    })).toEqual({ kind: "met" });
  });

  it("trả về prerequisite còn thiếu", () => {
    expect(policy.evaluate({
      requiredCourseIds: ["FOUNDATION", "BASICS"],
      completedCourseIds: ["FOUNDATION"],
    })).toEqual({
      kind: "not_met",
      missingCourseIds: ["BASICS"],
    });
  });
});
~~~

Tên test đọc như quy tắc nghiệp vụ. Người review có thể hiểu chính sách mà không cần biết framework, database hay HTTP.

### 9.2. Use case test theo mục tiêu actor

~~~ts
import { describe, expect, it, vi } from "vitest";
import { EnrollLearner } from
  "../src/enrollments/application/enroll-learner";

describe("EnrollLearner", () => {
  it("không lưu enrollment khi prerequisite chưa đạt", async () => {
    const save = vi.fn(async () => {});
    const useCase = new EnrollLearner(
      {
        async findPublishedById() {
          return {
            id: "COURSE-201",
            prerequisiteCourseIds: ["FOUNDATION"],
          };
        },
      },
      {
        async find() { return null; },
        save,
      },
      {
        evaluate() {
          return {
            kind: "not_met" as const,
            missingCourseIds: ["FOUNDATION"],
          };
        },
      },
      { async completedCourseIdsFor() { return []; } },
      { next: () => "enrollment-1" },
    );

    await expect(useCase.execute({
      learnerId: "LEARNER-7",
      courseId: "COURSE-201",
    })).resolves.toEqual({
      kind: "prerequisites_not_met",
      missingCourseIds: ["FOUNDATION"],
    });

    expect(save).not.toHaveBeenCalled();
  });
});
~~~

Test này xác nhận kết quả gắn với mục tiêu “ghi danh học viên” và không lưu khi policy từ chối. Fake thay thế port; use case không cần database.

### 9.3. Architecture test bảo vệ dependency boundary

Ví dụ dependency-cruiser rule rút gọn:

~~~js
// .dependency-cruiser.cjs
module.exports = {
  forbidden: [
    {
      name: "domain-must-not-depend-on-outer-layers",
      severity: "error",
      from: { path: "^src/.*/domain" },
      to: { path: "^src/.*/(application|adapters)" },
    },
    {
      name: "application-must-not-import-adapters",
      severity: "error",
      from: { path: "^src/.*/application" },
      to: { path: "^src/.*/adapters" },
    },
    {
      name: "domain-must-not-import-frameworks",
      severity: "error",
      from: { path: "^src/.*/domain" },
      to: {
        path: "^node_modules/(express|fastify|typeorm|sequelize)/",
      },
    },
  ],
};
~~~

Lệnh kiểm tra:

~~~bash
npx depcruise --validate .dependency-cruiser.cjs src
~~~

Với monorepo, nên khai báo package boundaries hoặc tags theo feature/layer để cấm import private entry point giữa các feature. Rule regex cần được hiệu chỉnh theo cấu trúc repository và kiểm tra kết quả resolve thực tế trước khi bật trong CI. Không coi một ví dụ rút gọn là policy dùng được nguyên trạng cho mọi dự án.

Architecture test xác minh dependency graph; nó không thể tự xác nhận tên EnrollLearner có đúng với cách nghiệp vụ gọi hay không. Phần đó cần glossary, review với product/domain expert và traceability matrix.

## 10. Rubric review kiến trúc

Dùng rubric để thảo luận có cấu trúc. Có thể chấm 0–2:

- **0:** chưa thể hiện hoặc có vi phạm rõ.
- **1:** có một phần nhưng chưa nhất quán hoặc thiếu bằng chứng.
- **2:** rõ ràng, nhất quán và có test/bằng chứng phù hợp.

| Tiêu chí | Câu hỏi review |
| --- | --- |
| Goal traceability | Mỗi capability quan trọng có use case và module sở hữu? |
| Ubiquitous language | Tên domain/use case dùng đúng glossary và không trộn khái niệm? |
| Domain ownership | Mỗi invariant có nơi sở hữu rõ, không bị sao chép? |
| Cohesion | Module gom các hành vi cùng capability và có trách nhiệm rõ? |
| Boundary clarity | Port và public API thể hiện nhu cầu/capability ổn định? |
| Dependency direction | Import graph hướng vào domain/application? |
| Replaceability | Có thể thay adapter mà không sửa chính sách nghiệp vụ? |
| Test evidence | Domain/use case và dependency rules có test bảo vệ? |

Điểm số chỉ giúp chỉ ra nơi cần thảo luận, không phải chứng nhận kiến trúc. Một tiêu chí có điểm thấp cần đi kèm ví dụ cụ thể: file, import, duplicated rule, use case thiếu hoặc test đang thất bại.

## 11. Viết review finding có thể hành động

Tránh nhận xét chung chung như “cần clean code hơn” hoặc “module này chưa chuẩn Clean Architecture”. Một finding hữu ích có:

1. **Evidence:** file, symbol, dependency hoặc test cụ thể.
2. **Business impact:** mục tiêu hoặc quy tắc nào đang khó tìm, dễ sai hoặc khó thay đổi.
3. **Architecture impact:** coupling, ownership hoặc dependency direction nào bị ảnh hưởng.
4. **Recommendation:** bước thay đổi nhỏ và có thể xác minh.

Ví dụ:

~~~text
Finding: Quy tắc prerequisite bị phân tán

Evidence:
- CourseController kiểm tra prerequisite trước khi ghi danh.
- AdminEnrollmentService lặp lại điều kiện nhưng bỏ qua một prerequisite.

Business impact:
- Cùng một learner có thể được ghi danh qua admin flow nhưng bị từ chối
  qua learner flow.

Architecture impact:
- Quy tắc thuộc enrollment domain đang nằm ở hai inbound/application path.

Recommendation:
- Đưa đánh giá prerequisite vào PrerequisitePolicy.
- Cả hai use case gọi policy qua cùng domain behavior.
- Bổ sung policy tests và use case tests cho cả hai entry point.
~~~

Ưu tiên finding theo mức ảnh hưởng tới business goal, khả năng gây sai dữ liệu/quyền và phạm vi thay đổi. Không cần refactor toàn bộ module nếu một policy có thể được tách an toàn trong một lát cắt nhỏ.

## 12. Quy trình thực hiện architecture review

1. **Chốt mục tiêu:** chọn capability hoặc thay đổi sản phẩm đang cần đánh giá.
2. **Thống nhất từ vựng:** ghi các domain terms, định nghĩa và từ dễ nhầm.
3. **Lập traceability:** goal → capability → use case → domain concept → port/adapter → test.
4. **Đọc cấu trúc:** xem module names, ownership, public API và vị trí của policy.
5. **Kiểm tra dependency graph:** tìm import xuyên tầng, import private feature và cycle.
6. **Kiểm tra hành vi:** đọc domain/use case tests, contract/integration tests và coverage của nhánh quan trọng.
7. **Ghi finding:** kèm evidence, business impact và recommendation.
8. **Chọn bước tiếp theo:** ưu tiên thay đổi nhỏ, có test và đo được kết quả.

### Checklist review

- Cấu trúc module có cho thấy các capability chính của sản phẩm?
- Người đọc có thể tìm use case từ mục tiêu nghiệp vụ?
- Tên entity, value object, policy và use case nhất quán với glossary?
- Mỗi invariant có domain owner rõ ràng?
- Application phụ thuộc port, adapter nằm ở vòng ngoài?
- Feature khác chỉ dùng public contract thay vì import private files?
- Controller không chứa business policy?
- Test được đặt tên theo hành vi nghiệp vụ và bảo vệ các trường hợp từ chối?
- Review finding có evidence, business impact và recommendation?

## 13. Bài tập vận dụng

**Tình huống A — Module UserService:** Module xử lý đăng nhập, ghi danh khóa học, cập nhật tiến độ và cấp chứng chỉ. Hãy xác định capability nào đang bị gom chung, glossary nào cần làm rõ và cách chia ownership.

**Tình huống B — Hai tên cho một khái niệm:** Một phần code dùng Registration, phần khác dùng Enrollment cho cùng quan hệ learner-course. Hãy đánh giá tác động tới API, event, database và cách chuẩn hóa mà không phá consumer hiện tại.

**Tình huống C — Tên đúng nhưng boundary sai:** EnrollLearner có tên nghiệp vụ rõ nhưng import trực tiếp SqlEnrollmentRepository. Hãy mô tả finding và đề xuất port/wiring phù hợp.

**Gợi ý:** (A) tách identity, enrollment, learning progress và certification theo capability/ownership; (B) thống nhất glossary và migration contract có version/deprecation; (C) định nghĩa EnrollmentRepository ở application, adapter SQL triển khai port và composition root inject implementation.

## 14. Kết luận

Architecture review cần chứng minh cấu trúc mã thể hiện được mục tiêu và ngôn ngữ nghiệp vụ. Từ goal, người đọc phải truy ra capability, use case, domain policy, port, adapter và test liên quan. Tên module và public API nên dùng đúng thuật ngữ đã thống nhất; domain invariant cần có owner; dependency graph phải giữ hướng vào lõi.

Clean Architecture cung cấp các boundary và Dependency Rule để bảo vệ chính sách nghiệp vụ. Review theo traceability, glossary, dependency graph và test evidence giúp xác định liệu các boundary đó có thực sự phản ánh cách sản phẩm hoạt động hay chỉ là các folder kỹ thuật. Mỗi finding nên có bằng chứng và bước xử lý cụ thể để kiến trúc cải thiện cùng với sản phẩm.
