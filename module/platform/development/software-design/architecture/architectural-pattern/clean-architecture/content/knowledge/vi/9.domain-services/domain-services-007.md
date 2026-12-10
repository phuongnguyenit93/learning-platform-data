# Tránh domain service khổng lồ và tránh đẩy mọi hành vi ra khỏi entity

Trong Clean Architecture, **Domain Service (dịch vụ miền)** là nơi đặt một chính sách nghiệp vụ **không thuộc tự nhiên về một Entity hay Value Object cụ thể**, nhưng vẫn là chính sách của miền. Domain Service giúp mô hình biểu đạt những quyết định liên quan nhiều khái niệm nghiệp vụ mà không ép một Entity biết quá nhiều về các Entity khác.

Có hai cực đoan dễ gặp: **Domain Service khổng lồ** ôm mọi quy tắc, từ tạo khóa học đến ghi danh và thanh toán; hoặc **Entity thiếu hành vi** chỉ chứa dữ liệu, còn mọi điều kiện đều bị chuyển vào service. Cả hai làm mất ranh giới trách nhiệm và tăng chi phí thay đổi.

Bài thuộc chương **Dịch vụ miền** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Mục tiêu chung của module là áp dụng **Dependency Rule** để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework; thiết kế Entity, Use Case, boundary, adapter, composition root và kiểm thử phụ thuộc, từ đó tái cấu trúc hệ thống dễ thay đổi.

**Mục tiêu riêng:** biết xác định nơi đặt hành vi theo quyền sở hữu chính sách, tạo Domain Service đủ tập trung, phân biệt nó với Application Service/Use Case và phát hiện các dấu hiệu mô hình miền thiếu hành vi.

## 1. Domain Service là gì và không phải là gì?

Domain Service biểu diễn một **năng lực hoặc quyết định thuộc miền nghiệp vụ** mà không có một đối tượng miền đơn lẻ nào là chủ sở hữu hợp lý. Nó thường:

- Được đặt tên bằng **ngôn ngữ nghiệp vụ**, chẳng hạn `EnrollmentEligibilityPolicy` hoặc `TuitionDiscountPolicy`.
- Nhận Entity, Value Object hoặc dữ liệu miền và trả một **quyết định/kết quả miền** có ý nghĩa.
- Không cần biết HTTP, ORM, SQL, giao diện hay cách khởi tạo server.
- Có thể thuần (pure) và không lưu trạng thái; đây là lựa chọn thuận tiện cho nhiều chính sách, không phải điều kiện bắt buộc với mọi Domain Service.
- Không biến thành nơi điều phối toàn bộ mục tiêu người dùng hay nơi chứa mọi thao tác CRUD.

Trong Clean Architecture, mã Domain Service thuộc **chính sách phía trong**. Mã ứng dụng có thể gọi nó, còn adapter ngoài thực thi các chi tiết kỹ thuật theo port. **Không phải cứ một class có hậu tố `Service` là Domain Service.**

| Thành phần | Trách nhiệm chính | Ví dụ |
| --- | --- | --- |
| **Entity** | Bảo vệ bất biến và trạng thái thuộc chính nó | `Course.openEnrollment()`, `Learner.suspend()` |
| **Value Object** | Bảo vệ ý nghĩa, giá trị và phép toán của một khái niệm bất biến | `Money.add()`, `DateRange.overlaps()` |
| **Domain Service** | Thực thi một chính sách miền cần thông tin hoặc quy tắc từ nhiều khái niệm, không thuộc về một Entity duy nhất | `EnrollmentEligibilityPolicy.assess(learner, course)` |
| **Application Service / Use Case** | Điều phối mục tiêu người dùng: tải dữ liệu, gọi chính sách, yêu cầu lưu hoặc phát sự kiện qua port | `EnrollLearner.execute(command)` |
| **Adapter/Infrastructure** | Chuyển dữ liệu, truy vấn DB, gọi SDK/API, ánh xạ lỗi giao thức | `PostgresEnrollmentRegistrar`, HTTP controller |

Một Domain Service có thể nhỏ, chỉ một phương thức. **Độ dài class không phải tiêu chí**, mà là **lý do tồn tại và ranh giới trách nhiệm** của nó.

## 2. Hai cực đoan: God Domain Service và Anemic Domain Model

### 2.1. God Domain Service: mọi thứ đều vào một nơi

~~~typescript
// Ví dụ phản diện: quá nhiều lý do thay đổi trong một lớp.
class LearningDomainService {
  createCourse(data: unknown) { /* ... */ }
  renameCourse(courseId: string, title: string) { /* ... */ }
  enrollLearner(learnerId: string, courseId: string) { /* ... */ }
  calculateTuition(courseId: string) { /* ... */ }
  refundPayment(paymentId: string) { /* ... */ }
  publishCourse(courseId: string) { /* ... */ }
  sendWelcomeEmail(learnerId: string) { /* ... */ }
  exportAttendanceCsv(courseId: string) { /* ... */ }
}
~~~

Lớp này có thể phải thay đổi khi quy tắc đặt tên khóa học đổi, chương trình học thay đổi, provider thanh toán đổi hoặc định dạng CSV đổi. Những nguyên nhân thay đổi khác nhau bị trộn vào một chỗ.

Hậu quả thường thấy:

- Một class có rất nhiều phụ thuộc đến repository, provider, clock, email và mapper.
- Unit test một chính sách phải tạo fake cho nhiều khả năng không liên quan.
- Chỉnh sửa một tác vụ dễ ảnh hưởng hành vi khác; xung đột khi nhiều người cùng sửa tăng.
- Tên phương thức không giải thích được ranh giới nhất quán của từng Entity.
- Domain Service có nguy cơ trở thành **“God Object”**: vừa chính sách, vừa ứng dụng, vừa hạ tầng.

Lưu ý: **nhiều dòng mã chưa chắc là God Service** nếu chúng mô tả một thuật toán nghiệp vụ phức tạp nhưng nhất quán về mục đích. Điều quan trọng là số **trách nhiệm và lý do thay đổi độc lập**, không chỉ số phương thức.

### 2.2. Anemic Domain Model: Entity chỉ là túi dữ liệu

~~~typescript
// Ví dụ phản diện: Entity không bảo vệ trạng thái.
class Course {
  constructor(
    public id: string,
    public status: "DRAFT" | "PUBLISHED",
    public lessons: string[]
  ) {}
}

class CourseDomainService {
  publish(course: Course): void {
    if (course.lessons.length === 0) {
      throw new Error("EMPTY_COURSE");
    }
    course.status = "PUBLISHED";
  }
}

const course = new Course("course-1", "DRAFT", []);
course.status = "PUBLISHED"; // Có thể bỏ qua kiểm tra.
~~~

Service có phương thức `publish` nhưng Entity công khai toàn bộ trạng thái. Mã khác có thể sửa trạng thái mà không qua chính sách. **Anemic Domain Model** làm mô hình thiếu hành vi tại nơi có thể bảo vệ bất biến.

Một Entity tốt nên **sở hữu** quy tắc thay đổi trạng thái của chính nó:

~~~typescript
// domain/Course.ts — ý tưởng tốt hơn
export class Course {
  #published = false;
  #lessons: string[] = [];

  constructor(readonly id: string) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");
  }

  addLesson(lessonId: string): void {
    if (!lessonId.trim()) throw new Error("INVALID_LESSON_ID");
    if (this.#lessons.includes(lessonId)) {
      throw new Error("DUPLICATE_LESSON");
    }
    this.#lessons.push(lessonId);
  }

  publish(): void {
    if (this.#lessons.length === 0) {
      throw new Error("EMPTY_COURSE");
    }
    this.#published = true;
  }

  isPublished(): boolean {
    return this.#published;
  }
}
~~~

Quy tắc “không công bố khóa học rỗng” thuộc trạng thái của Course, nên Course tự bảo vệ. Không cần tạo `CoursePublishingDomainService` chỉ để đặt một câu lệnh `if` rồi gán trạng thái vào Course.

## 3. Quy tắc chọn nơi đặt hành vi

Hãy hỏi **“Ai sở hữu dữ liệu và bất biến mà hành vi phải bảo vệ?”** trước khi hỏi nên tạo class Service nào.

| Câu hỏi | Tín hiệu phù hợp | Vị trí ưu tiên |
| --- | --- | --- |
| Hành vi chỉ cần trạng thái của một Entity và thay đổi trạng thái đó? | Đổi trạng thái khóa học, thêm bài, hủy ghi danh | **Entity method** |
| Hành vi thuần trên một giá trị, cần tạo giá trị hợp lệ mới? | Cộng tiền, tính giao của hai khoảng thời gian | **Value Object** |
| Hành vi là quyết định miền cần kết hợp nhiều Entity/VO, không có chủ sở hữu đơn lẻ? | Kiểm tra điều kiện ghi danh từ trình độ học viên và yêu cầu khóa học | **Domain Service/Policy** |
| Hành vi cần tải repository, gọi nhiều bước ứng dụng, phân quyền, lưu giao dịch? | Tìm Learner và Course rồi yêu cầu ghi danh | **Use Case** |
| Hành vi dựa vào giao thức hoặc công nghệ? | Parse request, chạy SQL, gửi email qua SDK | **Adapter** |

Ba phép thử nhanh:

1. **Tính đúng của một Entity có bị phá nếu bỏ qua thao tác này?** Nếu có, ưu tiên đặt kiểm tra trong Entity hoặc Aggregate Root.
2. **Nếu lấy một Entity duy nhất để sở hữu hành vi, nó có buộc phải hiểu một Entity độc lập khác hay hệ thống ngoài không?** Nếu có, cân nhắc Domain Service cho phần chính sách cần kết hợp.
3. **Đoạn code đang quyết định nghiệp vụ hay chỉ điều phối lấy/lưu dữ liệu?** Quyết định miền có thể thuộc Domain Service; trình tự ứng dụng thuộc Use Case.

Không nên mặc định “cứ có hai tham số Entity thì phải tạo Domain Service”. Đôi khi một Entity có thể hợp lý nhận một Value Object hoặc dữ liệu cần thiết và tự kiểm tra bất biến. Domain Service nên tồn tại vì có **chính sách độc lập có ý nghĩa**, không vì số lượng tham số.

## 4. Ví dụ xuyên suốt: quyết định học viên có đủ điều kiện ghi danh

Giả sử nền tảng học tập có những quy tắc:

- **Course** tự quản lý trạng thái mở/đóng ghi danh và danh sách khóa học tiên quyết.
- **Learner** tự quản lý việc bị đình chỉ và các khóa học đã hoàn thành.
- Một học viên được ghi danh khóa học chỉ khi: không bị đình chỉ, khóa học đang mở, trình độ đáp ứng mức tối thiểu và học viên hoàn thành các khóa tiên quyết.

Quy tắc sau cùng kết hợp **thông tin từ hai đối tượng có vòng đời độc lập**. Nó có thể được diễn đạt bằng một Domain Service có tên rõ: `EnrollmentEligibilityPolicy`.

~~~mermaid
flowchart TD
    UC["EnrollLearner Use Case"] --> P["EnrollmentEligibilityPolicy<br/>Domain Service"]
    P --> L["Learner Entity<br/>đình chỉ, cấp độ, học phần đã hoàn thành"]
    P --> C["Course Entity<br/>trạng thái mở, điều kiện tiên quyết"]
    UC --> R["EnrollmentRegistrar port"]
    SQL["Persistence Adapter"] --> R
~~~

Trong sơ đồ, Use Case gọi policy để lấy **quyết định nghiệp vụ**, sau đó dùng port để yêu cầu ghi danh. Domain Service không cần biết khóa học được tải từ PostgreSQL hay từ API khác.

### 4.1. Entity giữ hành vi thuộc chính nó

~~~typescript
// domain/Models.ts
export type LearningLevel = "BASIC" | "INTERMEDIATE" | "ADVANCED";

const LEVEL_RANK: Readonly<Record<LearningLevel, number>> = {
  BASIC: 1,
  INTERMEDIATE: 2,
  ADVANCED: 3
};

export class Learner {
  #suspended = false;
  readonly #completedCourseIds: Set<string>;

  constructor(
    readonly id: string,
    readonly level: LearningLevel,
    completedCourseIds: readonly string[] = []
  ) {
    if (!id.trim()) throw new Error("INVALID_LEARNER_ID");
    this.#completedCourseIds = new Set(completedCourseIds);
  }

  suspend(): void {
    this.#suspended = true;
  }

  reactivate(): void {
    this.#suspended = false;
  }

  canParticipate(): boolean {
    return !this.#suspended;
  }

  meetsMinimumLevel(required: LearningLevel): boolean {
    return LEVEL_RANK[this.level] >= LEVEL_RANK[required];
  }

  hasCompleted(courseId: string): boolean {
    return this.#completedCourseIds.has(courseId);
  }

  recordCompletion(courseId: string): void {
    if (!courseId.trim()) throw new Error("INVALID_COURSE_ID");
    this.#completedCourseIds.add(courseId);
  }
}

export class Course {
  #enrollmentOpen = false;
  readonly #prerequisiteIds: readonly string[];

  constructor(
    readonly id: string,
    readonly minimumLevel: LearningLevel,
    prerequisiteIds: readonly string[] = []
  ) {
    if (!id.trim()) throw new Error("INVALID_COURSE_ID");

    const unique = new Set(prerequisiteIds);
    if (unique.size !== prerequisiteIds.length ||
        unique.has(id) ||
        prerequisiteIds.some(item => !item.trim())) {
      throw new Error("INVALID_PREREQUISITES");
    }
    this.#prerequisiteIds = Object.freeze([...prerequisiteIds]);
  }

  openEnrollment(): void {
    this.#enrollmentOpen = true;
  }

  closeEnrollment(): void {
    this.#enrollmentOpen = false;
  }

  isEnrollmentOpen(): boolean {
    return this.#enrollmentOpen;
  }

  prerequisiteIds(): readonly string[] {
    return this.#prerequisiteIds;
  }
}
~~~

**Những hành vi đã nằm đúng nơi:**

- Learner tự biết mình bị đình chỉ hay đủ trình độ.
- Course tự biết mình đang mở ghi danh không và tự bảo vệ các khóa tiên quyết khỏi trùng lặp.
- Không để service tự ý sửa `course.enrollmentOpen = true` hay `learner.suspended = false` vì như vậy bỏ qua quyền kiểm soát trạng thái của Entity.
- Collection khóa tiên quyết được sao chép và đóng băng; caller không thể sửa mảng truyền vào rồi thay đổi Course.

Các quy tắc trong ví dụ được đơn giản hóa theo phạm vi bài học. Thực tế, “đã hoàn thành” có thể là thông tin từ một aggregate tiến độ học tập riêng; khi đó Learner không nhất thiết phải chứa toàn bộ collection và chính sách cần một snapshot hoặc dữ liệu miền phù hợp.

### 4.2. Domain Service giữ quyết định liên quan nhiều khái niệm

~~~typescript
// domain/EnrollmentEligibilityPolicy.ts
import { Course, Learner } from "./Models";

export type EligibilityDecision =
  | Readonly<{ kind: "ALLOWED" }>
  | Readonly<{
      kind: "DENIED";
      reason:
        | "LEARNER_SUSPENDED"
        | "COURSE_CLOSED"
        | "LEVEL_TOO_LOW"
        | "PREREQUISITES_MISSING";
      missingCourseIds?: readonly string[];
    }>;

export class EnrollmentEligibilityPolicy {
  assess(learner: Learner, course: Course): EligibilityDecision {
    if (!learner.canParticipate()) {
      return { kind: "DENIED", reason: "LEARNER_SUSPENDED" };
    }

    if (!course.isEnrollmentOpen()) {
      return { kind: "DENIED", reason: "COURSE_CLOSED" };
    }

    if (!learner.meetsMinimumLevel(course.minimumLevel)) {
      return { kind: "DENIED", reason: "LEVEL_TOO_LOW" };
    }

    const missing = course.prerequisiteIds().filter(
      id => !learner.hasCompleted(id)
    );

    if (missing.length > 0) {
      return {
        kind: "DENIED",
        reason: "PREREQUISITES_MISSING",
        missingCourseIds: Object.freeze(missing)
      };
    }

    return { kind: "ALLOWED" };
  }
}
~~~

Policy có **một nhiệm vụ rõ**: đưa ra quyết định đủ điều kiện ghi danh. Nó không tải Learner hoặc Course từ database, không quyết định HTTP status, không thêm Enrollment và không gửi email.

Domain Service này chủ yếu gọi các hành vi đã có của Entity; việc kết hợp và thứ tự ưu tiên các lý do từ chối là phần chính sách liên quan giữa Learner và Course. Nếu sau này có quy tắc “học viên hoàn thành chứng chỉ tương đương được miễn điều kiện tiên quyết”, có thể mở rộng đúng policy mà không biến nó thành kho chứa mọi chức năng quản lý học tập.

**Lưu ý:** Trong hệ thống có phân quyền hoặc yêu cầu thay đổi theo thời gian, quyết định `ALLOWED` là kết quả kiểm tra **trên trạng thái đã đọc**. Nó không tự cam kết còn chỗ hoặc ngăn yêu cầu đồng thời; cơ chế lưu trữ và transaction phải bảo vệ các bất biến tương ứng ở bước ghi.

## 5. Application Use Case vẫn điều phối dữ liệu và tác dụng phụ

Một lỗi phân chia trách nhiệm là để Domain Service vừa truy vấn DB, vừa ghi Enrollment, vừa gửi thông báo. Đó là việc của **Use Case và adapter qua output port**.

~~~typescript
// application/EnrollLearner.ts
import { Course, Learner } from "../domain/Models";
import {
  EnrollmentEligibilityPolicy
} from "../domain/EnrollmentEligibilityPolicy";

export interface LearnerReader {
  findById(id: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentRegistrar {
  register(
    learnerId: string,
    courseId: string
  ): Promise<"CREATED" | "ALREADY_EXISTS" | "COURSE_FULL">;
}

export type EnrollCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type EnrollResult =
  | Readonly<{ status: "REGISTERED" }>
  | Readonly<{
      status: "REJECTED";
      reason:
        | "INVALID_INPUT"
        | "LEARNER_NOT_FOUND"
        | "COURSE_NOT_FOUND"
        | "ALREADY_EXISTS"
        | "COURSE_FULL"
        | "LEARNER_SUSPENDED"
        | "COURSE_CLOSED"
        | "LEVEL_TOO_LOW"
        | "PREREQUISITES_MISSING";
      missingCourseIds?: readonly string[];
    }>;

export class EnrollLearner {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly registrations: EnrollmentRegistrar,
    private readonly policy: EnrollmentEligibilityPolicy
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      return { status: "REJECTED", reason: "INVALID_INPUT" };
    }

    const learner = await this.learners.findById(command.learnerId);
    if (!learner) {
      return { status: "REJECTED", reason: "LEARNER_NOT_FOUND" };
    }

    const course = await this.courses.findById(command.courseId);
    if (!course) {
      return { status: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    const decision = this.policy.assess(learner, course);
    if (decision.kind === "DENIED") {
      return {
        status: "REJECTED",
        reason: decision.reason,
        missingCourseIds: decision.missingCourseIds
      };
    }

    const write = await this.registrations.register(learner.id, course.id);
    if (write !== "CREATED") {
      return { status: "REJECTED", reason: write };
    }

    return { status: "REGISTERED" };
  }
}
~~~

Phân chia trên thể hiện rõ:

- **Use Case**: nhận command, kiểm tra đầu vào, tải Entity, gọi policy và yêu cầu ghi dữ liệu.
- **Domain Service**: ra quyết định nghiệp vụ về đủ điều kiện dựa trên hai Entity.
- **Entity**: bảo vệ trạng thái và quy tắc thuộc chính nó.
- **Output port**: `EnrollmentRegistrar` mô tả yêu cầu lưu có kết quả nghiệp vụ, không làm lộ SQL hoặc ORM.
- **Adapter**: thực hiện việc tìm/ghi trong công nghệ cụ thể.
- **Composition root**: tạo implementation và truyền vào Use Case.

Nếu Use Case chuyển sang CLI hoặc message consumer, policy không cần đổi. Nếu chuyển PostgreSQL sang database khác, policy và Entity cũng không cần thay chỉ vì tên driver thay đổi.

### Hướng phụ thuộc và luồng gọi

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Adapter ngoài"] --> UC["EnrollLearner<br/>Use Case"]
    UC --> P["EnrollmentEligibilityPolicy<br/>Domain Service"]
    P --> E["Course / Learner<br/>Entities"]
    UC --> R["EnrollmentRegistrar<br/>Output port trong application"]
    SQL["SQL Adapter"] --> R
    MAIN["Composition Root"] --> UC
    MAIN --> SQL
~~~

Mũi tên ở sơ đồ này là **phụ thuộc mã nguồn**. Khi chạy, Use Case có thể gọi `EnrollmentRegistrar`, và adapter thực hiện SQL ở phía ngoài nhờ Dependency Inversion. **Domain không import application, SQL, framework hay composition root.**

## 6. Domain Service nên giữ một khả năng miền có tên rõ

Nếu một Service có các phương thức không cùng một ý nghĩa nghiệp vụ, hãy xem có đang gộp các chính sách độc lập.

Ví dụ một class chứa `assessEnrollmentEligibility()`, `calculatePromotion()`, `refundTuition()` và `sendCertificate()` có ít nhất bốn lý do thay đổi khác nhau. Có thể tách theo chính sách:

~~~text
domain/
  enrollment/
    EnrollmentEligibilityPolicy.ts
  tuition/
    TuitionDiscountPolicy.ts
  certification/
    CertificationEligibilityPolicy.ts
application/
  EnrollLearner.ts
  RequestRefund.ts
  IssueCertificate.ts
adapters/
  persistence/
  notification/
  payments/
~~~

Đây là **minh họa cách đặt tên và phân chia**, không phải cấu trúc thư mục bắt buộc. Nếu chính sách đủ đơn giản để đặt vào một Entity/VO, không tạo service riêng chỉ để phù hợp cây thư mục.

Một Domain Service tốt thường có **độ kết dính cao (cohesion)**: mọi hành vi và dependency đều phục vụ cùng một khả năng miền. Thay đổi quy tắc ưu đãi học phí không cần sửa policy đủ điều kiện ghi danh.

### Phụ thuộc ít và chỉ cần thiết

Domain Service thuần ở ví dụ không có constructor vì chỉ cần các Entity được truyền vào. Nếu có chính sách cần clock, tỷ giá hoặc phép tính chuyên dụng, có thể dùng **abstraction phù hợp được phía trong sở hữu**, nhưng nên cân nhắc liệu yêu cầu đó thực sự thuộc domain hay quy trình application.

Tránh biến constructor thành hàng dài repository, email client, queue publisher, ORM transaction và logging SDK. Những dependency này thường là dấu hiệu một service đang làm việc của Use Case hoặc adapter.

## 7. Không đẩy hành vi ra khỏi Entity chỉ để “tái sử dụng”

Một lập luận thường gặp: “Đặt mọi logic trong Domain Service sẽ dễ tái sử dụng hơn Entity method”. Cách này có thể làm mất tính đóng gói.

Ví dụ thiếu bảo vệ:

~~~typescript
class Enrollment {
  constructor(
    public status: "ACTIVE" | "CANCELLED"
  ) {}
}

class EnrollmentRules {
  cancel(enrollment: Enrollment): void {
    if (enrollment.status === "CANCELLED") {
      throw new Error("ALREADY_CANCELLED");
    }
    enrollment.status = "CANCELLED";
  }
}

// Bất kỳ caller nào cũng có thể bypass service:
const enrollment = new Enrollment("ACTIVE");
enrollment.status = "CANCELLED";
~~~

Thay bằng Entity sở hữu vòng đời:

~~~typescript
// domain/Enrollment.ts
export class Enrollment {
  #status: "ACTIVE" | "CANCELLED" = "ACTIVE";

  cancel(): void {
    if (this.#status === "CANCELLED") {
      throw new Error("ALREADY_CANCELLED");
    }
    this.#status = "CANCELLED";
  }

  currentStatus(): "ACTIVE" | "CANCELLED" {
    return this.#status;
  }
}
~~~

Bất biến “không hủy hai lần” gắn trực tiếp với trạng thái của Enrollment. Entity có thể được gọi từ nhiều Use Case mà không phải đi qua một service tổng quát. Đây là **tái sử dụng ở đúng chủ sở hữu**.

Một ví dụ tương tự: `Money.add(other)` là phép toán của Value Object tiền, không cần `MoneyDomainService.add(a,b)` chỉ để chuyển tiếp lời gọi. Hành vi nào thuộc chính giá trị nên nằm ở VO nếu ngữ nghĩa phù hợp.

## 8. Khi nào Domain Service thực sự cần thiết?

Các tình huống gợi ý tạo Domain Service:

| Tình huống | Lý do có thể hợp lý |
| --- | --- |
| Xét điều kiện ghi danh dựa trên Learner và Course | Không có một Entity sở hữu toàn bộ thông tin/quy tắc |
| Tính ưu đãi theo gói hội viên và học phí khóa học | Một policy kết hợp nhiều mô hình/điều kiện miền |
| Quy tắc phân bổ chỗ dựa trên các ứng viên độc lập | Thuật toán miền được tách khỏi vòng đời một Entity |
| Tính điểm xếp hạng dùng nhiều chỉ số miền | Một quyết định miền có công thức và chiến lược rõ |

Các tình huống **chưa cần Domain Service**:

| Tình huống | Nơi phù hợp hơn |
| --- | --- |
| Khóa học đổi trạng thái khi đã có ít nhất một bài học | `Course.publish()` |
| Hủy một Enrollment đang ACTIVE | `Enrollment.cancel()` |
| Cộng hai khoản Money cùng currency | `Money.add()` |
| Tìm Learner qua repository rồi gọi policy và lưu Enrollment | `EnrollLearner` Use Case |
| Chuyển lỗi `COURSE_CLOSED` thành HTTP 409 | HTTP adapter/presenter |
| Gọi SDK gửi thư và retry theo cấu hình kỹ thuật | Notification adapter/worker |

Trong các trường hợp phức tạp, vị trí đặt chính sách có thể khác nhau giữa dự án. Chọn theo **invariant, ownership, testability và lý do thay đổi**, thay vì lập quy tắc rằng mọi thứ liên quan nhiều class đều phải vào Service.

## 9. Domain Service có được gọi repository không?

Đây là chủ đề có nhiều biến thể giữa các cách tổ chức DDD và Clean Architecture.

Một số mô hình cho phép Domain Service phụ thuộc vào **repository abstraction thuộc domain** nếu chính sách không thể tính mà không tìm thông tin miền. Tuy nhiên, thiết kế đó làm việc kiểm thử và suy luận về policy khó hơn; dễ khiến Domain Service dần kiêm điều phối và I/O.

Trong bài này, lựa chọn mặc định đơn giản và dễ kiểm thử là:

1. **Use Case** lấy những Entity/snapshot cần thiết qua port.
2. **Domain Service** nhận chúng làm đầu vào và tính quyết định.
3. **Use Case** yêu cầu lưu/điều phối tác dụng phụ qua port.

Ví dụ rõ vai trò:

~~~typescript
// Đúng ý: chính sách không tự tải dữ liệu.
const learner = await learners.findById(command.learnerId);
const course = await courses.findById(command.courseId);

if (!learner || !course) {
  // Use Case quyết định kết quả "not found".
} else {
  const decision = eligibilityPolicy.assess(learner, course);
  // Use Case dùng decision để quyết định bước ghi tiếp theo.
}
~~~

Nếu một policy cần nhiều dữ liệu và việc tải dữ liệu trở thành vấn đề hiệu năng, có thể chuyển sang projection/snapshot phù hợp hoặc cân nhắc abstraction truy vấn. **Điều kiện không thay đổi:** Domain Service không phụ thuộc trực tiếp SQL client, ORM model, HTTP request hoặc infrastructure package.

Không nên dùng quy tắc “service luôn phải stateless” như định luật cứng; các domain service có strategy hoặc cấu hình miền bất biến vẫn có thể hợp lý. Nhưng **trạng thái vòng đời của một Entity** không nên bị giấu trong singleton domain service để nhiều Use Case cùng thay.

## 10. Duy trì tính đúng đắn khi có nhiều Aggregate và cạnh tranh đồng thời

Domain Service ở ví dụ kiểm tra `Learner` và `Course` tại thời điểm chúng được tải. Đó là **policy decision trên snapshot**; điều này không thay thế cơ chế bảo đảm tính nhất quán khi có cập nhật đồng thời.

Chẳng hạn hai request cùng ghi danh vào khóa học còn một chỗ:

1. Cả hai thấy Course đang mở.
2. Cả hai đều được policy trả `ALLOWED`.
3. Nếu adapter ghi không kiểm tra sức chứa nguyên tử, hai lượt ghi danh có thể vượt quá giới hạn.

Use Case phải yêu cầu một **port có ngữ nghĩa ghi rõ ràng**, chẳng hạn `register()` trả `COURSE_FULL` hoặc `ALREADY_EXISTS`. Adapter thực hiện unique constraint, transaction, lock hoặc optimistic concurrency theo yêu cầu.

**Chính sách** “không ghi danh khi đã đủ chỗ” có thể được biểu diễn trong Entity/domain policy; **cơ chế thực hiện nguyên tử** nằm ở repository/adapter. Trong hệ thống nhiều aggregate, cần thận trọng với transaction, event/outbox, idempotency và trạng thái có thể thay đổi giữa lúc kiểm tra với lúc ghi.

Mã giả SQL để làm rõ yêu cầu nguyên tử:

~~~sql
-- Ví dụ minh họa một thao tác kiểm soát tranh chấp.
-- Cú pháp/transaction thật tùy schema và database.
BEGIN;

SELECT capacity, enrolled_count
FROM courses
WHERE id = :courseId
FOR UPDATE;

-- Kiểm tra số chỗ còn lại và uniqueness trong cùng transaction.
-- Chỉ khi còn chỗ mới INSERT enrollment và cập nhật bộ đếm.

COMMIT;
~~~

Chỉ viết `exists()` rồi `insert()` trong hai lời gọi tách biệt mà không có ràng buộc thích hợp có thể gây race condition.

Đừng ép Domain Service nhận `Prisma.TransactionClient` hoặc biết `SELECT ... FOR UPDATE`. Nếu application phải định nghĩa yêu cầu transaction, nó có thể dùng port/Unit of Work phía trong, trong khi adapter đảm nhiệm cơ chế kỹ thuật cụ thể.

## 11. Kiểm thử đúng lớp trách nhiệm

Một dấu hiệu thiết kế Domain Service tốt là có thể kiểm thử chính sách **không cần dựng server, repository hoặc database**.

### 11.1. Kiểm thử policy với Entity thật

~~~typescript
// tests/EnrollmentEligibilityPolicy.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Learner } from "../domain/Models";
import { EnrollmentEligibilityPolicy } from "../domain/EnrollmentEligibilityPolicy";

const policy = new EnrollmentEligibilityPolicy();

test("đủ điều kiện khi học viên đáp ứng khóa tiên quyết", () => {
  const learner = new Learner("learner-1", "ADVANCED", ["course-basic"]);
  const course = new Course("course-arch", "INTERMEDIATE", ["course-basic"]);
  course.openEnrollment();

  assert.deepEqual(policy.assess(learner, course), {
    kind: "ALLOWED"
  });
});

test("thiếu điều kiện tiên quyết trả danh sách cụ thể", () => {
  const learner = new Learner("learner-1", "ADVANCED");
  const course = new Course(
    "course-arch",
    "INTERMEDIATE",
    ["course-basic", "course-design"]
  );
  course.openEnrollment();

  assert.deepEqual(policy.assess(learner, course), {
    kind: "DENIED",
    reason: "PREREQUISITES_MISSING",
    missingCourseIds: ["course-basic", "course-design"]
  });
});

test("học viên bị đình chỉ không thể ghi danh", () => {
  const learner = new Learner("learner-1", "ADVANCED");
  learner.suspend();

  const course = new Course("course-arch", "BASIC");
  course.openEnrollment();

  assert.deepEqual(policy.assess(learner, course), {
    kind: "DENIED",
    reason: "LEARNER_SUSPENDED"
  });
});
~~~

Các test tập trung vào **quyết định nghiệp vụ**, không giả lập thao tác truy vấn vì policy không có I/O. Có thể mở rộng ca khóa học đóng, trình độ thấp, quy tắc miễn trừ và thứ tự ưu tiên lý do từ chối.

### 11.2. Kiểm thử Entity tự bảo vệ trạng thái

~~~typescript
test("Course không công bố khi chưa có bài học", () => {
  // Ví dụ này sử dụng phiên bản Course minh họa ở mục 2.2.
  const course = new Course("course-1");
  assert.throws(() => course.publish(), /EMPTY_COURSE/);

  course.addLesson("lesson-1");
  course.publish();
  assert.equal(course.isPublished(), true);
});
~~~

**Lưu ý về các ví dụ mã:** đoạn kiểm thử này sử dụng `Course` của mục 2.2, còn các test ở mục 11.1 sử dụng `Course` thuộc mô hình ghi danh ở mục 4. Đây là **hai biến thể độc lập để minh họa trách nhiệm**, không phải các đoạn cần ghép vào một file để chạy cùng nhau.

### 11.3. Kiểm thử Use Case bằng fake ports

~~~typescript
// tests/EnrollLearner.test.ts — test riêng của tầng application
import test from "node:test";
import assert from "node:assert/strict";
import { Course, Learner } from "../domain/Models";
import { EnrollmentEligibilityPolicy } from "../domain/EnrollmentEligibilityPolicy";
import { EnrollLearner } from "../application/EnrollLearner";

test("Use Case không gọi ghi khi policy từ chối", async () => {
  const learner = new Learner("learner-1", "BASIC");
  const course = new Course("course-arch", "ADVANCED");
  course.openEnrollment();

  let writeCount = 0;
  const useCase = new EnrollLearner(
    { findById: async () => learner },
    { findById: async () => course },
    {
      register: async () => {
        writeCount++;
        return "CREATED";
      }
    },
    new EnrollmentEligibilityPolicy()
  );

  const result = await useCase.execute({
    learnerId: learner.id,
    courseId: course.id
  });

  assert.deepEqual(result, {
    status: "REJECTED",
    reason: "LEVEL_TOO_LOW",
    missingCourseIds: undefined
  });
  assert.equal(writeCount, 0);
});
~~~

Test Use Case chứng minh **luồng điều phối dừng trước I/O ghi** khi policy từ chối. Nó không chứng minh adapter `register()` thực sự xử lý tranh chấp đồng thời; điều đó cần integration test với database thực hoặc môi trường thử nghiệm tương đương.

| Cấp kiểm thử | Điều cần bảo vệ |
| --- | --- |
| **Entity unit test** | Bất biến riêng, khả năng từ chối thay đổi sai trạng thái |
| **Domain Service unit test** | Quy tắc kết hợp Entity/VO, các nhánh quyết định và giá trị biên |
| **Use Case unit test** | Thứ tự tải/kiểm tra/ghi, xử lý kết quả và lỗi, không ghi khi policy từ chối |
| **Adapter integration test** | Mapping, transaction, uniqueness, xử lý ghi đồng thời |
| **Architecture test** | Import/domain không phụ thuộc application, adapter, ORM và framework |

## 12. Kỹ thuật refactor God Domain Service

Giả sử code hiện tại có một `LearningService` dài, vừa gọi ORM vừa thực hiện các kiểm tra và cập nhật trạng thái. Thay vì tách class theo độ dài tùy ý, hãy phân tích trách nhiệm:

**Bước 1 — Liệt kê lý do thay đổi.** Ví dụ: quy tắc công bố khóa học, điều kiện ghi danh, tính giảm giá, gửi thông báo và format response.

**Bước 2 — Chuyển invariant nội bộ về Entity.** Ví dụ `Course.publish()` kiểm tra khóa học có bài học; `Enrollment.cancel()` bảo vệ chuyển trạng thái.

**Bước 3 — Chuyển phép toán giá trị về VO.** Ví dụ `Money.add()`, `Money.subtract()` bảo vệ đơn vị tiền và số tiền.

**Bước 4 — Xác định policy liên Entity thật sự.** Ví dụ `EnrollmentEligibilityPolicy.assess(learner, course)`. Đặt tên theo quyết định miền, không đặt `CommonBusinessService`.

**Bước 5 — Chuyển điều phối sang Use Case.** Use Case tải đối tượng qua repository port, gọi Entity/policy, thực hiện ghi qua port và trả kết quả ứng dụng.

**Bước 6 — Đưa I/O vào adapter.** HTTP, SQL, ORM, email SDK, lịch và queue nằm ở lớp ngoài; composition root thực hiện wiring.

**Bước 7 — Bảo vệ kết quả bằng kiểm thử.** Viết test cho invariant, policy và orchestration; thêm integration test cho transaction/race condition.

Trước refactor:

~~~text
LearningService
  ├─ tải khóa học từ ORM
  ├─ kiểm tra published, bài học, học viên
  ├─ tính học phí/giảm giá
  ├─ insert enrollment
  ├─ gửi email
  └─ trả JSON + HTTP status
~~~

Sau refactor:

~~~mermaid
flowchart TB
    CTRL["HTTP Controller"] --> UC["EnrollLearner Use Case"]
    UC --> L["Learner Entity"]
    UC --> C["Course Entity"]
    UC --> POLICY["EnrollmentEligibilityPolicy"]
    POLICY --> L
    POLICY --> C
    UC --> PORT["EnrollmentRegistrar port"]
    SQL["SQL Adapter"] --> PORT
    UC --> NOTIF["Notification port"]
    EMAIL["Email Adapter"] --> NOTIF
~~~

Sơ đồ chỉ hướng phụ thuộc quan niệm; quyết định miền nằm ở Entity/policy, điều phối nằm ở Use Case, cơ chế nằm ở adapter. Nếu yêu cầu gửi email bất đồng bộ cần outbox/workflow, hãy đưa chúng vào thiết kế thích hợp, không đưa API email vào Domain Service.

## 13. Các dấu hiệu thiết kế cần xem lại

| Mùi thiết kế | Tác động | Cách xem lại |
| --- | --- | --- |
| Một `DomainService` có quá nhiều phương thức không liên quan | Nhiều lý do thay đổi, test khó | Tách theo khả năng/policy miền, trả hành vi về Entity/VO |
| Service đổi trực tiếp `entity.status` hoặc `entity.items` public | Bỏ qua invariant của Entity | Đóng gói trạng thái, cung cấp hành vi có tên |
| Entity chỉ có getter/setter, mọi kiểm tra ở service | Anemic model, quy tắc phân tán | Đặt invariant thuộc Entity vào chính Entity |
| Domain Service tạo ORM client hoặc trả HTTP response | Vi phạm Dependency Rule và trách nhiệm | Dời I/O sang port/adapter, protocol mapping sang controller |
| Một service chỉ chuyển tiếp `course.publish()` | Thêm lớp không có chính sách riêng | Gọi trực tiếp hành vi Entity từ Use Case |
| Service biết cả khóa học, thanh toán, CSV và email | God Service, coupling nhiều context | Tách policy, Use Case và adapter theo từng mục tiêu |
| Domain Service có nhiều repository nhưng chủ yếu `find/save` | Khả năng đang kiêm application orchestration | Để Use Case tải/lưu, truyền Entity/snapshot vào policy khi phù hợp |
| Một kiểm tra điều kiện được sao chép ở nhiều Use Case | Bất nhất quy tắc | Đưa về Entity hoặc domain policy chung |
| Mọi hành vi có hai tham số đều bị tách sang service | Over-abstraction | Đánh giá ownership và invariant thực |
| Service giữ state toàn cục thay vì trong Entity | Khó kiểm soát vòng đời, race condition | Đưa state về aggregate hoặc storage phù hợp |

Đừng áp dụng bảng như quy tắc tuyệt đối. Trong một số dự án, một domain service có nhiều phương thức vẫn hợp lý nếu tất cả phục vụ cùng một thuật toán miền chặt chẽ. Cần đọc **ý nghĩa và lý do thay đổi**, không chỉ đếm dependency.

## 14. Checklist khi thiết kế Domain Service

- [ ] Domain Service có tên diễn tả **một quyết định hoặc năng lực nghiệp vụ**.
- [ ] Có lý do rõ tại sao hành vi **không thuộc về một Entity/VO duy nhất**.
- [ ] Những invariant riêng của Entity vẫn được bảo vệ bởi Entity/Aggregate Root.
- [ ] Domain Service không chỉ ủy quyền lại cho một phương thức Entity.
- [ ] Có thể giải thích tất cả method/dependency của service phục vụ cùng một trách nhiệm.
- [ ] Service không trả về HTTP response, database row hoặc SDK object.
- [ ] Service không import framework, ORM, controller hoặc composition root.
- [ ] Mã tải/lưu dữ liệu và điều phối các bước mục tiêu nằm trong Use Case phù hợp.
- [ ] Kết quả policy được biểu diễn thành quyết định/lỗi có ý nghĩa với miền.
- [ ] Các giả định về concurrency, transaction và idempotency được xác định ở ranh giới ghi.
- [ ] Có unit test cho Entity, chính sách miền và Use Case; có integration test cho adapter quan trọng.

Checklist giúp phát hiện vấn đề; không bắt buộc mỗi policy có class riêng nếu một hàm thuần hoặc một phương thức Entity đã thể hiện đủ ý nghĩa.

## 15. Tình huống vận dụng

**A.** Khi đổi tiêu đề khóa học, quy tắc yêu cầu tiêu đề không rỗng và khóa học đã công bố không cho đổi tên. Đặt ở đâu?

*Gợi ý:* `Course.rename()` phù hợp vì các điều kiện gắn với trạng thái và hành vi của Course. Có thể dùng `CourseTitle` Value Object cho quy tắc giá trị tiêu đề nếu cần.

**B.** Một policy xét việc học viên được dự thi dựa trên tình trạng học viên, số buổi đã tham gia và yêu cầu từng khóa học. Có nhất thiết đưa toàn bộ vào Learner?

*Gợi ý:* Nếu quyết định phối hợp nhiều mô hình độc lập và không một Entity sở hữu toàn bộ, một `ExamEligibilityPolicy` Domain Service có thể phù hợp. Các kiểm tra cục bộ vẫn nằm trong Entity/VO.

**C.** Domain Service có `createCourse()`, `enroll()`, `refund()` và `sendCertificateEmail()`. Một vài phương thức chỉ mười dòng. Có nên giữ chung vì file vẫn ngắn?

*Đáp án:* Độ ngắn không quyết định cohesion. Chúng có những mục tiêu và lý do thay đổi khác nhau; nên xem lại vị trí Entity, policy, Use Case và adapter cho từng hành vi.

**D.** Use Case đã lấy Learner và Course từ repository. Domain Service nhận chúng rồi trả `ALLOWED` hoặc `DENIED`. Có cần cho service gọi repository thêm một lần?

*Đáp án:* Không nếu dữ liệu đã đủ để quyết định. Một policy thuần dễ kiểm thử và tránh I/O thừa.

**E.** Chỉ cần đổi trạng thái Enrollment từ ACTIVE sang CANCELLED. Có nên tạo `CancellationDomainService`?

*Gợi ý:* Nếu đó là bất biến và chuyển trạng thái của chính Enrollment, ưu tiên `Enrollment.cancel()`. Use Case chịu trách nhiệm tìm rồi lưu.

**F.** Hai request cùng được policy cho phép ghi danh dù khóa học chỉ còn một chỗ. Domain Service đã sai chưa?

*Đáp án:* Policy có thể đúng trên snapshot đã đọc nhưng chưa bảo đảm nguyên tử. Cần hợp đồng ghi và cơ chế transaction/constraint phù hợp để chống cập nhật đồng thời. Nếu chính sách về sức chứa là bắt buộc, cần biểu diễn ở miền và kiểm tra lại hoặc cưỡng chế khi ghi.

**G.** Một Domain Service có một thuật toán tính điểm phức tạp hàng trăm dòng, chỉ nhận các VO và trả kết quả. Có phải God Service vì nhiều dòng?

*Đáp án:* Chưa chắc. Nếu mọi phần phục vụ một công thức miền rõ ràng, phụ thuộc tập trung và kiểm thử độc lập, độ dài tự nó không làm service sai. Có thể tách helper/strategy để dễ đọc nhưng không nên tách thành nhiều service không có trách nhiệm riêng.

## 16. Ghi nhớ

- **Entity** sở hữu trạng thái và những quy tắc thay đổi trạng thái của chính nó; **Value Object** sở hữu các phép toán và giá trị hợp lệ.
- **Domain Service** là nơi cho một chính sách miền không có chủ sở hữu tự nhiên là một Entity/VO đơn lẻ.
- **Application Use Case** điều phối mục tiêu người dùng, tải dữ liệu, gọi policy và yêu cầu tác dụng phụ qua port.
- **God Domain Service** trộn nhiều trách nhiệm, nhiều lý do thay đổi; **Anemic Domain Model** để dữ liệu mở và đẩy invariant ra service.
- **Dependency Rule** yêu cầu domain độc lập framework, HTTP và database; adapter hiện thực các port phía trong, composition root lắp ghép.
- **Thời điểm policy đánh giá** không tự bảo đảm tính nhất quán khi có nhiều request; cần transaction, uniqueness và cơ chế đồng thời phù hợp.
- **Kiểm thử** tách theo mức trách nhiệm: invariant Entity, quyết định policy, điều phối Use Case và tích hợp adapter.

Một câu hỏi đủ sức hướng dẫn phần lớn quyết định thiết kế là: **“Quy tắc này thuộc trạng thái của một đối tượng, thuộc giá trị của một khái niệm, hay thực sự là chính sách kết hợp nhiều khái niệm độc lập?”** Trả lời được câu hỏi đó sẽ giúp tránh cả service khổng lồ lẫn Entity bị rút hết hành vi.
