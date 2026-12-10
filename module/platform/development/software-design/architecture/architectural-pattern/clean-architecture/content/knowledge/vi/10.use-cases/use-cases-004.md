# Tách orchestration của ứng dụng khỏi phép tính và invariant của domain

## 1. Vấn đề: Use Case điều phối hay quyết định nghiệp vụ?

Giả sử học viên đăng ký khóa học với mức học phí niêm yết **350.000 VND** và chương trình giảm **15%**. Ứng dụng phải tìm khóa học, xác minh tình trạng tài khoản, lấy ưu đãi được áp dụng, tính số tiền phải đóng, tạo đăng ký và lưu kết quả.

Nếu một phương thức \`register()\` vừa gọi API, vừa tính giảm giá, vừa kiểm tra chuyển trạng thái, vừa dùng Prisma để lưu và tự trả HTTP 201/409, mỗi lần thay quy tắc học phí, SDK hoặc giao diện đều có thể kéo theo sửa cùng một lớp. Kiểm thử một phép tính đơn giản cũng có thể phải dựng mock HTTP và database.

Trong **Clean Architecture**, ta cần tách hai loại quyết định:

- **Orchestration của Application/Use Case:** thực hiện *những bước nào, theo thứ tự nào, gọi hợp đồng nào và trả kết quả sử dụng ra sao*. Ví dụ: lấy dữ liệu khóa học → lấy tình trạng học viên → kiểm tra quy tắc → tính học phí → yêu cầu lưu đăng ký.
- **Phép tính và invariant của Domain:** quyết định *điều gì hợp lệ hoặc kết quả nghiệp vụ được tính thế nào*. Ví dụ: khóa học đóng thì không cho ghi danh; tỷ lệ giảm giá từ 0 đến 100%; học phí phải là giá trị không âm; đăng ký đã xác nhận không được xác nhận lần nữa.

**Invariant** (bất biến nghiệp vụ) là điều phải luôn đúng ở những trạng thái hoặc thời điểm quan trọng của mô hình. Invariant có thể được kiểm tra trong Entity, Value Object hoặc Domain service. **Application orchestration** không nên trở thành nơi duy nhất bảo vệ những điều kiện đó.

### Kết quả học tập

Sau bài này, người học có thể:

1. Nhận ra logic điều phối, phép tính miền và invariant trong cùng một quy trình.
2. Chuyển quy tắc gắn với Entity về Entity, phép tính xuyên nhiều dữ kiện về Domain policy/service khi thích hợp.
3. Viết Use Case điều phối qua **input/output boundary** và **outbound ports**.
4. Hiểu hướng phụ thuộc mã nguồn giữa Use Case, Domain, adapter và composition root theo **Dependency Rule**.
5. Viết unit test cho Domain không có I/O, unit test Use Case bằng fake port và integration test cho cam kết lưu trữ.

## 2. Ba câu hỏi để phân loại một đoạn mã

| Câu hỏi | Nếu câu trả lời là… | Nơi chịu trách nhiệm thường phù hợp |
| --- | --- | --- |
| **Quy tắc này có đúng bất kể người dùng đến từ đâu và dùng database nào không?** | “Khóa học phải đang mở”, “giảm giá phải hợp lệ” | Entity, Value Object, Domain service/policy |
| **Đây có phải quyết định về quy trình thực hiện mục tiêu không?** | “Đọc khóa học rồi kiểm tra điều kiện trước khi ghi” | Application Use Case |
| **Đây có phải cách thực hiện bằng công nghệ cụ thể không?** | “Gọi REST”, “truy vấn Prisma”, “chọn HTTP status” | Adapter, framework/driver, composition root |

Một phân loại thực tế cho chức năng đăng ký:

| Hành vi | Phần sở hữu | Lý do |
| --- | --- | --- |
| Xác minh request có đủ hai mã học viên/khóa học | HTTP adapter ở mức định dạng; Application bảo vệ contract use case | Input contract phải hợp lệ trước khi xử lý |
| Tìm khóa học theo mã | Application gọi \`CourseCatalog\` port | Đó là bước lấy dữ liệu để thực hiện mục tiêu |
| Quyết định khóa học đóng có được đăng ký không | Domain policy/Entity | Quy tắc không phụ thuộc giao diện |
| Lấy mức ưu đãi đã được phê duyệt cho học viên | Application qua \`PromotionSource\` port | Cần dữ kiện bên ngoài, không phải bản thân phép tính |
| Tính giảm 15% từ học phí | Domain policy | Công thức và quy tắc làm tròn thuộc nghiệp vụ |
| Tạo Enrollment ở trạng thái \`PENDING\` | Domain Entity | Trạng thái đầu và bất biến của Entity |
| Chọn lúc gọi thao tác ghi đăng ký | Application Use Case | Quy trình và điểm phối hợp |
| Thực thi lệnh insert và unique constraint | Persistence adapter/database | Cơ chế đảm bảo tính nhất quán |
| Biến kết quả thành HTTP 201/409 | HTTP presenter/controller | Chi tiết kênh giao tiếp |

**Không phải mọi câu lệnh \`if\` đều là Domain logic.** Application vẫn có thể phân nhánh vì kết quả “không tìm thấy”, vì quyền thực thi use case, vì thứ tự công việc hoặc vì chính sách điều phối. Điều cần tránh là để nó **tự định nghĩa lại** công thức hoặc bất biến cốt lõi.

## 3. Dependency Rule và vị trí của phép tính miền

Trong ví dụ dưới đây, mũi tên **A → B** chỉ **mã nguồn A phụ thuộc vào kiểu hoặc hợp đồng B**. Nó không biểu diễn chiều gọi hàm lúc chạy.

~~~mermaid
flowchart TB
  subgraph OUT["Lớp ngoài: Adapters và Frameworks"]
    ROOT["Composition Root"]
    HTTP["HTTP Controller"]
    DB["Prisma Course / Enrollment Adapters"]
    API["Student / Promotion API Adapters"]
  end
  subgraph APP["Application: Use Cases"]
    UC["EnrollLearner"]
    PORTS["CourseCatalog / StudentDirectory / PromotionSource / EnrollmentWriter ports"]
    CLOCK["Clock / IdGenerator ports"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering"]
    ELIGIBILITY["EnrollmentEligibility"]
    TUITION["TuitionPolicy"]
    ENTITY["Enrollment"]
  end
  ROOT --> HTTP
  ROOT --> DB
  ROOT --> API
  ROOT --> UC
  HTTP --> UC
  DB --> PORTS
  API --> PORTS
  UC --> PORTS
  UC --> CLOCK
  UC --> COURSE
  UC --> ELIGIBILITY
  UC --> TUITION
  UC --> ENTITY
  PORTS --> COURSE
  PORTS --> ENTITY
  ELIGIBILITY --> COURSE
~~~

**Dependency Rule:** Domain không import Application, HTTP controller, Prisma hoặc SDK; Application không import adapter cụ thể. Adapter phụ thuộc vào port phía trong mà nó hiện thực. Composition root biết implementation cụ thể để lắp ghép.

Trong thực thi, \`EnrollLearner\` có thể gọi \`EnrollmentWriter.createIfAbsent()\`; đối tượng nhận lời gọi là adapter Prisma đã được inject. Hướng **lời gọi lúc chạy** có thể đi tới lớp ngoài, nhưng hướng **import** của Use Case vẫn dừng ở port Application. Đây là cách áp dụng **Dependency Inversion**.

## 4. Kịch bản nghiệp vụ: đăng ký khóa học có giảm học phí

Giả sử nền tảng học tập có các yêu cầu:

1. Học viên chỉ được ghi danh khi tài khoản **đang hoạt động** và khóa học **đang mở đăng ký**.
2. Học phí được lưu bằng **đồng Việt Nam nguyên (VND)**, không dùng số thực để biểu diễn phần lẻ tiền.
3. Ưu đãi có tỷ lệ từ **0 đến 10.000 basis points**; 10.000 basis points = 100%, 1.500 basis points = 15%.
4. Tiền giảm được làm tròn tới VND gần nhất, trường hợp đúng nửa VND thì làm tròn lên; số tiền phải đóng không âm.
5. Một cặp \`(studentId, courseId)\` chỉ có **một đăng ký**.
6. Đăng ký mới có trạng thái \`PENDING\`; chỉ \`PENDING\` mới được chuyển sang \`CONFIRMED\`.

Mức giảm không được lấy trực tiếp từ payload tự khai của học viên; use case lấy giá trị từ nguồn chương trình ưu đãi có thẩm quyền. Nếu nguồn này không khả dụng, adapter báo sự cố tích hợp; hệ thống không lặng lẽ coi kết quả là 0% nếu chính sách không cho phép.

**Đầu vào của Use Case:** \`studentId\`, \`courseId\`. **Đầu ra:** kết quả tạo mới (mã đăng ký, số tiền phải đóng) hoặc trạng thái đã có. Cách trả HTTP, bố cục màn hình, SQL và endpoint nhà cung cấp nằm ngoài phạm vi chính sách bên trong.

### 4.1. Phân chia trách nhiệm trước khi viết mã

| Thành phần | Điều nó quyết định | Điều nó không cần biết |
| --- | --- | --- |
| \`CourseOffering\` | Danh tính, trạng thái mở và học phí niêm yết hợp lệ | Cách lấy bản ghi bằng Prisma |
| \`EnrollmentEligibility\` | Một khóa học và trạng thái học viên có thỏa điều kiện ghi danh không | HTTP endpoint cung cấp trạng thái |
| \`TuitionPolicy\` | Công thức, giới hạn tỷ lệ và làm tròn học phí | Nguồn chiến dịch/khuyến mại |
| \`Enrollment\` | Trạng thái đầu, số tiền hợp lệ, chuyển trạng thái | Cấu trúc bảng enrollment |
| \`EnrollLearner\` | Thứ tự lấy dữ liệu, xét chính sách, tạo và lưu đăng ký | SQL và response của SDK |
| \`EnrollmentWriter\` | Contract ghi duy nhất một đăng ký | Cách database đảm bảo duy nhất |
| \`PrismaEnrollmentWriter\` | Lệnh ghi, ràng buộc unique, ánh xạ lỗi ORM | Cách tính giảm học phí |

## 5. Domain: phép tính và invariant ở lớp trong

Các ví dụ dưới đây sử dụng TypeScript thuần, không cần web framework hoặc ORM. Các file \`domain/*\` có thể được import để test trực tiếp.

### 5.1. Entity khóa học và chính sách đủ điều kiện

~~~ts
// src/domain/course-offering.ts
export type StudentStanding = "ACTIVE" | "INACTIVE";

export type DomainErrorCode =
  | "INVALID_COURSE"
  | "INVALID_DISCOUNT"
  | "INVALID_ENROLLMENT"
  | "COURSE_CLOSED"
  | "STUDENT_INACTIVE"
  | "INVALID_TRANSITION";

export class DomainError extends Error {
  constructor(public readonly code: DomainErrorCode) {
    super(code);
    this.name = "DomainError";
  }
}

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly tuitionVnd: number,
    public readonly registrationOpen: boolean,
  ) {
    if (
      typeof id !== "string" || !id.trim() ||
      !Number.isSafeInteger(tuitionVnd) || tuitionVnd < 0
    ) {
      throw new DomainError("INVALID_COURSE");
    }
  }

  assertRegistrationOpen(): void {
    if (!this.registrationOpen) {
      throw new DomainError("COURSE_CLOSED");
    }
  }
}

// src/domain/enrollment-eligibility.ts
import {
  CourseOffering,
  DomainError,
  type StudentStanding,
} from "./course-offering";

export class EnrollmentEligibility {
  assertCanEnroll(
    course: CourseOffering,
    studentStanding: StudentStanding,
  ): void {
    course.assertRegistrationOpen();
    if (studentStanding !== "ACTIVE") {
      throw new DomainError("STUDENT_INACTIVE");
    }
  }
}
~~~

\`CourseOffering\` sở hữu điều kiện mở đăng ký. \`EnrollmentEligibility\` kết hợp dữ kiện khóa học và trạng thái học viên để xác định khả năng ghi danh; nó **nhận** trạng thái đã được adapter chuẩn hóa, chứ không gọi API hồ sơ học viên. Trong dự án nhỏ, chính sách kết hợp này cũng có thể là một hàm miền thuần, không bắt buộc có class.

**Lưu ý:** \`ACTIVE\` và \`INACTIVE\` là trạng thái được hợp đồng miền định nghĩa. Nếu dịch vụ ngoài có \`SUSPENDED\`, \`UNKNOWN\` hoặc response không hợp lệ, adapter và chủ sở hữu chính sách phải thống nhất cách xử lý. Không nên tự ánh xạ mọi lỗi mạng thành \`INACTIVE\`.

### 5.2. Domain policy tính học phí

~~~ts
// src/domain/tuition-policy.ts
import { DomainError } from "./course-offering";

export type TuitionQuote = Readonly<{
  baseVnd: number;
  discountVnd: number;
  amountDueVnd: number;
}>;

export class TuitionPolicy {
  quote(baseVnd: number, discountBps: number): TuitionQuote {
    if (!Number.isSafeInteger(baseVnd) || baseVnd < 0) {
      throw new DomainError("INVALID_COURSE");
    }
    if (
      !Number.isInteger(discountBps) ||
      discountBps < 0 ||
      discountBps > 10_000
    ) {
      throw new DomainError("INVALID_DISCOUNT");
    }

    // BigInt tránh sai số trung gian khi nhân giá tiền với tỷ lệ.
    // +5000 trước khi chia 10000: làm tròn nửa lên với số không âm.
    const discountVnd = Number(
      (BigInt(baseVnd) * BigInt(discountBps) + 5_000n) / 10_000n,
    );
    return {
      baseVnd,
      discountVnd,
      amountDueVnd: baseVnd - discountVnd,
    };
  }
}
~~~

Với khóa học 350.000 VND và tỷ lệ 1.500 basis points, kết quả là **giảm 52.500 VND**, **còn phải đóng 297.500 VND**. Công thức thuộc Domain vì khi đổi giao diện hoặc cơ sở dữ liệu, người học vẫn phải được tính tiền theo cùng chính sách.

\`BigInt\` ở đây là cách thực hiện phép toán số nguyên an toàn trong TypeScript/JavaScript. Ví dụ yêu cầu runtime/target hỗ trợ ES2020 trở lên. Trong sản phẩm thực tế, có thể bọc số tiền bằng Value Object \`Money\`, dùng decimal library thích hợp hoặc mở rộng quy tắc theo tiền tệ và thuế; điều quan trọng là **quy tắc làm tròn được định nghĩa và kiểm thử tại Domain**.

### 5.3. Entity giữ invariant chuyển trạng thái

~~~ts
// src/domain/enrollment.ts
import { DomainError } from "./course-offering";

export type EnrollmentStatus = "PENDING" | "CONFIRMED";
export type EnrollmentSnapshot = Readonly<{
  id: string;
  studentId: string;
  courseId: string;
  amountDueVnd: number;
  status: EnrollmentStatus;
  createdAtIso: string;
}>;

export class Enrollment {
  private constructor(private readonly data: EnrollmentSnapshot) {}

  static begin(input: {
    id: string;
    studentId: string;
    courseId: string;
    amountDueVnd: number;
    now: Date;
  }): Enrollment {
    if (
      typeof input.id !== "string" || !input.id.trim() ||
      typeof input.studentId !== "string" || !input.studentId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim() ||
      !Number.isSafeInteger(input.amountDueVnd) ||
      input.amountDueVnd < 0 ||
      !(input.now instanceof Date) ||
      Number.isNaN(input.now.getTime())
    ) {
      throw new DomainError("INVALID_ENROLLMENT");
    }

    return new Enrollment({
      id: input.id,
      studentId: input.studentId,
      courseId: input.courseId,
      amountDueVnd: input.amountDueVnd,
      status: "PENDING",
      createdAtIso: input.now.toISOString(),
    });
  }

  confirm(): Enrollment {
    if (this.data.status !== "PENDING") {
      throw new DomainError("INVALID_TRANSITION");
    }
    return new Enrollment({ ...this.data, status: "CONFIRMED" });
  }

  snapshot(): EnrollmentSnapshot {
    return { ...this.data };
  }
}
~~~

Entity này không cho gọi \`confirm()\` hai lần trên một phiên bản đã \`CONFIRMED\`. Nó chứa dữ liệu bất biến nội bộ và trả phiên bản mới sau hành vi nghiệp vụ. Mã Application không cần tự kiểm tra \`if (status === "PENDING")\` rồi sửa trường \`status\`.

**Giới hạn của ví dụ:** \`begin()\` tạo bản đăng ký mới, còn việc khôi phục dữ liệu đã lưu cần một \`restore()\` được thiết kế riêng và cũng phải xác minh invariant. Không nên tạo Entity từ raw ORM row bằng cách bypass constructor hoặc tự sửa trường private. Ở phần Application dưới đây, use case chỉ tạo mới nên chưa cần hàm restore.

## 6. Application: Use Case điều phối những thành phần đó

Use Case nhận **input DTO**, lấy dữ kiện qua port, gọi chính sách Domain và trả **output DTO**. Port thuộc phía Application và mô tả việc use case cần, không công khai loại database hay API bên ngoài.

### 6.1. Khai báo outbound ports

~~~ts
// src/application/ports.ts
import type { CourseOffering, StudentStanding } from "../domain/course-offering";
import type { Enrollment } from "../domain/enrollment";

export interface CourseCatalog {
  findById(courseId: string): Promise<CourseOffering | null>;
}

export interface StudentDirectory {
  getStanding(studentId: string): Promise<StudentStanding>;
}

export interface PromotionSource {
  // Giá trị đã được xác định từ nguồn chính sách có thẩm quyền.
  getDiscountBps(studentId: string, courseId: string): Promise<number>;
}

export interface EnrollmentWriter {
  // Bảo đảm nguyên tử: chỉ một bản ghi cho (studentId, courseId).
  createIfAbsent(
    enrollment: Enrollment,
  ): Promise<"CREATED" | "ALREADY_ENROLLED">;
}

export interface Clock {
  now(): Date;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
~~~

\`PromotionSource\` chỉ trả về tỷ lệ đã được nguồn có thẩm quyền xác định; **TuitionPolicy** mới quyết định cách tính và kiểm tra giới hạn tỷ lệ. Khi nguồn ưu đãi từ database chuyển sang API đối tác, hợp đồng use case vẫn giữ nguyên nếu ý nghĩa nghiệp vụ không đổi.

### 6.2. Use Case chỉ điều phối, không tự tính tiền

~~~ts
// src/application/enroll-learner.ts
import { Enrollment } from "../domain/enrollment";
import { EnrollmentEligibility } from "../domain/enrollment-eligibility";
import { TuitionPolicy } from "../domain/tuition-policy";
import type {
  CourseCatalog, StudentDirectory, PromotionSource,
  EnrollmentWriter, Clock, EnrollmentIdGenerator,
} from "./ports";

export type EnrollLearnerInput = {
  studentId: string;
  courseId: string;
};

export type EnrollLearnerOutput =
  | { outcome: "CREATED"; enrollmentId: string; amountDueVnd: number }
  | { outcome: "ALREADY_ENROLLED" };

export class ApplicationError extends Error {
  constructor(public readonly code: "INVALID_INPUT" | "COURSE_NOT_FOUND") {
    super(code);
  }
}

export class EnrollLearner {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly students: StudentDirectory,
    private readonly promotions: PromotionSource,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator,
    private readonly eligibility: EnrollmentEligibility,
    private readonly tuition: TuitionPolicy,
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerOutput> {
    if (
      typeof input?.studentId !== "string" || !input.studentId.trim() ||
      typeof input?.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new ApplicationError("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new ApplicationError("COURSE_NOT_FOUND");

    const standing = await this.students.getStanding(input.studentId);
    this.eligibility.assertCanEnroll(course, standing);

    const discountBps = await this.promotions.getDiscountBps(
      input.studentId, course.id,
    );
    const quote = this.tuition.quote(course.tuitionVnd, discountBps);

    const enrollment = Enrollment.begin({
      id: this.ids.nextId(),
      studentId: input.studentId,
      courseId: course.id,
      amountDueVnd: quote.amountDueVnd,
      now: this.clock.now(),
    });

    const persisted = await this.enrollments.createIfAbsent(enrollment);
    if (persisted === "ALREADY_ENROLLED") {
      return { outcome: "ALREADY_ENROLLED" };
    }

    return {
      outcome: "CREATED",
      enrollmentId: enrollment.snapshot().id,
      amountDueVnd: quote.amountDueVnd,
    };
  }
}
~~~

Những điều Use Case **quyết định**:

1. Nhận và bảo vệ input contract ở ranh giới ứng dụng.
2. Đọc khóa học; nếu không tồn tại, trả lỗi có ý nghĩa cho use case.
3. Lấy tình trạng học viên và yêu cầu Domain kiểm tra đủ điều kiện.
4. Lấy tỷ lệ ưu đãi đã được xác định và yêu cầu Domain tính học phí.
5. Tạo Entity với dữ liệu hợp lệ, yêu cầu lưu bằng hợp đồng nguyên tử.
6. Chuyển kết quả lưu thành kết quả nghiệp vụ của ứng dụng.

Những điều Use Case **không quyết định**: công thức \`350000 * 15 / 100\`, điều kiện khóa học được mở, cách chuyển \`PENDING\` sang \`CONFIRMED\`, câu SQL \`INSERT\`, endpoint ưu đãi hay HTTP status.

Việc dùng constructor injection làm cho Use Case nhận các dependency cần thiết thay vì tự tạo \`PrismaClient\`, HTTP client hoặc clock. **Dependency Injection** là cách truyền dependency; **Dependency Inversion** là nguyên tắc để dependency về mã nguồn hướng đúng về abstraction phía trong.

### 6.3. Application vẫn có chính sách riêng

Không nên cực đoan rằng Use Case chỉ được chứa các lời gọi liên tiếp và không được có điều kiện. Các quyết định như “đưa trường hợp không tìm thấy thành \`COURSE_NOT_FOUND\`”, “thứ tự gọi các bước”, “trả \`ALREADY_ENROLLED\` thay vì tạo trùng” hoặc “điều phối một bước phê duyệt” có thể là **chính sách ứng dụng**.

Ranh giới cần phân biệt là **quy tắc của khái niệm nghiệp vụ** và **trình tự đạt mục tiêu sử dụng**. Nếu yêu cầu tính tiền được dùng ở nhiều use case (đăng ký, dự toán, gia hạn), công thức nên ở Domain để tránh ba cách tính khác nhau. Nếu một bước chỉ phục vụ quy trình đăng ký, nó có thể nằm trong Use Case.

## 7. Adapter và composition root giữ chi tiết kỹ thuật bên ngoài

### 7.1. Inbound HTTP adapter

HTTP controller chuyển dữ liệu từ framework thành input DTO và chuyển kết quả ra HTTP response. Có thể minh họa với Express:

~~~ts
// src/adapters/http/enroll-controller.ts
import type { Request, Response, NextFunction } from "express";
import type { EnrollLearner } from "../../application/enroll-learner";

export function enrollController(useCase: EnrollLearner) {
  return async (req: Request, res: Response, next: NextFunction) => {
    try {
      const result = await useCase.execute({
        studentId: req.body?.studentId,
        courseId: req.body?.courseId,
      });
      if (result.outcome === "CREATED") {
        res.status(201).json(result);
      } else {
        res.status(200).json(result);
      }
    } catch (error) {
      next(error);
    }
  };
}
~~~

Middleware lỗi tại HTTP layer có thể ánh xạ \`INVALID_INPUT\` thành 400, \`COURSE_NOT_FOUND\` thành 404 hoặc \`COURSE_CLOSED\` thành một mã phù hợp với hợp đồng API. Entity và Use Case không phải nhập \`Request\`, \`Response\` hoặc trả HTTP status.

Kết quả \`ALREADY_ENROLLED\` có thể được trình bày bằng HTTP 200, 409 hoặc một cơ chế khác tùy **API contract** đã chọn; đoạn ví dụ này chọn 200 để minh họa thao tác có thể được gọi lại mà không tạo trùng. Không có một cách ánh xạ HTTP duy nhất áp dụng cho mọi sản phẩm.

### 7.2. Outbound persistence adapter

Giả sử schema Prisma có model enrollment với các trường \`id\`, \`studentId\`, \`courseId\`, \`status\`, \`amountDueVnd\`, \`createdAt\`; cơ sở dữ liệu có **unique constraint** trên cặp \`(studentId, courseId)\`. Adapter chịu trách nhiệm đổi Domain snapshot sang ORM row và bảo đảm contract ghi.

~~~ts
// src/adapters/db/prisma-enrollment-writer.ts
import { Prisma } from "@prisma/client";
import type { PrismaClient } from "@prisma/client";
import type { Enrollment } from "../../domain/enrollment";
import type { EnrollmentWriter } from "../../application/ports";

function isEnrollmentPairUniqueError(error: unknown): boolean {
  if (
    !(error instanceof Prisma.PrismaClientKnownRequestError) ||
    error.code !== "P2002"
  ) return false;

  // Minh họa trường hợp provider trả tên hai cột trong meta.target.
  const target = error.meta?.target;
  return Array.isArray(target) &&
    ["studentId", "courseId"].every((name) => target.includes(name));
}

export class PrismaEnrollmentWriter implements EnrollmentWriter {
  constructor(private readonly db: PrismaClient) {}

  async createIfAbsent(
    enrollment: Enrollment,
  ): Promise<"CREATED" | "ALREADY_ENROLLED"> {
    const data = enrollment.snapshot();
    try {
      await this.db.enrollment.create({
        data: {
          id: data.id,
          studentId: data.studentId,
          courseId: data.courseId,
          status: data.status,
          amountDueVnd: data.amountDueVnd,
          createdAt: new Date(data.createdAtIso),
        },
      });
      return "CREATED";
    } catch (error) {
      if (isEnrollmentPairUniqueError(error)) return "ALREADY_ENROLLED";
      throw error;
    }
  }
}
~~~

Chi tiết \`P2002\` và \`meta.target\` phụ thuộc Prisma và loại database. Ví dụ chỉ xử lý trường hợp target thực sự nhận dạng **cặp học viên/khóa học**; nếu provider báo constraint theo tên khác, adapter phải nhận dạng chính xác theo schema thực tế. Không biến **mọi** lỗi unique (ví dụ trùng \`id\`) thành \`ALREADY_ENROLLED\`.

**Trách nhiệm được tách rõ:** Application sở hữu ý nghĩa “một học viên không đăng ký trùng khóa”; repository port đòi hành vi ghi duy nhất; adapter và database thực thi ràng buộc đó. Domain Entity kiểm tra invariant bên trong một instance, trong khi uniqueness toàn hệ thống cần cơ chế nhất quán ở phía lưu trữ.

### 7.3. Composition root

~~~ts
// src/bootstrap/main.ts — minh họa wiring, lược bỏ import và middleware
const prisma = new PrismaClient();

const useCase = new EnrollLearner(
  new PrismaCourseCatalog(prisma),
  new HttpStudentDirectory(studentApiClient),
  new HttpPromotionSource(promotionApiClient),
  new PrismaEnrollmentWriter(prisma),
  { now: () => new Date() },
  { nextId: () => crypto.randomUUID() },
  new EnrollmentEligibility(),
  new TuitionPolicy(),
);

app.post("/enrollments", enrollController(useCase));
// Bootstrap quản lý vòng đời kết nối, cấu hình và shutdown.
~~~

Đoạn này chỉ cho thấy cách lắp ghép. \`PrismaCourseCatalog\`, \`HttpStudentDirectory\` và \`HttpPromotionSource\` là các adapter có trách nhiệm hiện thực port được khai báo ở Application. Khi đổi ORM hoặc API đối tác, sửa adapter và composition root; Domain không biết tên công nghệ.

## 8. Hai phản ví dụ và cách tái cấu trúc

### 8.1. “Fat Use Case”: điều phối trộn với phép tính

~~~ts
// Ví dụ SAI về trách nhiệm (cố ý rút gọn):
async function enroll(input: {
  studentId: string;
  courseId: string;
  discount: number;
}) {
  const course = await prisma.course.findUnique({
    where: { id: input.courseId },
  });
  if (!course?.open) throw new Error("COURSE_CLOSED");
  const amount = Math.round(course.tuitionVnd * (1 - input.discount));
  await prisma.enrollment.create({
    data: { studentId: input.studentId, courseId: input.courseId, amount },
  });
  return { httpStatus: 201 };
}
~~~

Những rủi ro:

- Use Case gắn với Prisma và HTTP, vi phạm hướng phụ thuộc.
- Công thức giảm giá nằm trong Application, dễ lệch với các use case khác.
- Tỷ lệ giảm giá do client gửi, có thể bị thao túng nếu không được xác định từ nguồn có thẩm quyền.
- Số thực và làm tròn thiếu hợp đồng nghiệp vụ rõ.
- Kiểm tra trạng thái, tính tiền và lưu trữ bị trộn; khó unit test chính sách.

**Cách sửa:** Application lấy khóa học, trạng thái học viên và ưu đãi qua port; Domain quyết định hợp lệ và tính tiền; Entity bảo vệ trạng thái; adapter ghi dữ liệu và HTTP presenter chọn cách trả kết quả.

### 8.2. “Active Record biết tất cả”: Entity tự orchestration

~~~ts
// Ví dụ SAI: Domain import hạ tầng và tự điều phối.
class Enrollment {
  async activate(prisma: PrismaClient, studentApi: StudentSdk) {
    const standing = await studentApi.fetchStatus(this.studentId);
    if (standing !== "ACTIVE") throw new Error("STUDENT_INACTIVE");
    await prisma.enrollment.update({
      where: { id: this.id },
      data: { status: "CONFIRMED" },
    });
  }
}
~~~

Entity giờ biết SDK, ORM và trình tự truy vấn, trong khi khả năng “chuyển \`PENDING\` sang \`CONFIRMED\`” là một bất biến có thể diễn đạt độc lập. **Cách sửa:** Use Case lấy dữ kiện qua port rồi yêu cầu Domain Entity chuyển trạng thái; repository adapter lưu kết quả. Domain không tự tạo connection, session hoặc HTTP client.

### 8.3. Chuyển trách nhiệm mà không tạo các tầng giả

Nếu phép tính chỉ là \`gross - discount\` nhưng vẫn chứa chính sách làm tròn quan trọng, có thể sử dụng một hàm Domain thuần thay cho class \`TuitionPolicy\`. Nếu Entity tự sở hữu tất cả dữ liệu và phép tính phù hợp với nó, ưu tiên phương thức trên Entity hoặc Value Object. Chỉ tạo Domain service khi hành vi nghiệp vụ không thuộc tự nhiên về một Entity/Value Object nào.

## 9. Unit test chứng minh ranh giới

Một thiết kế tách đúng cho phép test **chính sách** mà không tạo database hoặc HTTP server, đồng thời test **điều phối** bằng fake port. Ví dụ dưới dùng Vitest.

### 9.1. Kiểm thử phép tính và invariant của Domain

~~~ts
import { describe, expect, it } from "vitest";
import { TuitionPolicy } from "../src/domain/tuition-policy";
import { Enrollment } from "../src/domain/enrollment";
import { DomainError } from "../src/domain/course-offering";

describe("Domain", () => {
  it("tính học phí 350.000 VND giảm 15%", () => {
    const quote = new TuitionPolicy().quote(350_000, 1_500);
    expect(quote).toEqual({
      baseVnd: 350_000,
      discountVnd: 52_500,
      amountDueVnd: 297_500,
    });
  });

  it("từ chối giảm giá ngoài phạm vi", () => {
    expect(() => new TuitionPolicy().quote(350_000, 10_001))
      .toThrow(DomainError);
  });

  it("không cho xác nhận Enrollment lần thứ hai", () => {
    const pending = Enrollment.begin({
      id: "enr-1",
      studentId: "student-1",
      courseId: "course-1",
      amountDueVnd: 297_500,
      now: new Date("2026-01-15T10:00:00.000Z"),
    });
    const confirmed = pending.confirm();
    expect(pending.snapshot().status).toBe("PENDING");
    expect(confirmed.snapshot().status).toBe("CONFIRMED");
    expect(() => confirmed.confirm()).toThrow(DomainError);
  });
});
~~~

Các test trên không cần fake repository, framework DI hay SDK. Nếu công thức nằm trong HTTP controller, muốn kiểm tra giảm giá phải dựng một lớp giao diện không liên quan tới phép tính.

### 9.2. Kiểm thử Use Case bằng fake port

~~~ts
import { it, expect } from "vitest";
import { EnrollLearner } from "../src/application/enroll-learner";
import { EnrollmentEligibility } from "../src/domain/enrollment-eligibility";
import { TuitionPolicy } from "../src/domain/tuition-policy";
import { CourseOffering } from "../src/domain/course-offering";
import type { Enrollment } from "../src/domain/enrollment";

it("điều phối thành công và lưu số tiền Domain tính", async () => {
  const stored: Enrollment[] = [];
  const useCase = new EnrollLearner(
    { findById: async () => new CourseOffering("course-1", 350_000, true) },
    { getStanding: async () => "ACTIVE" },
    { getDiscountBps: async () => 1_500 },
    {
      createIfAbsent: async (enrollment) => {
        stored.push(enrollment);
        return "CREATED";
      },
    },
    { now: () => new Date("2026-01-15T10:00:00.000Z") },
    { nextId: () => "enr-1" },
    new EnrollmentEligibility(),
    new TuitionPolicy(),
  );

  const output = await useCase.execute({
    studentId: "student-1",
    courseId: "course-1",
  });
  expect(output).toEqual({
    outcome: "CREATED",
    enrollmentId: "enr-1",
    amountDueVnd: 297_500,
  });
  expect(stored[0]?.snapshot().amountDueVnd).toBe(297_500);
});
~~~

Các ca bổ sung nên kiểm tra khóa học không tồn tại, khóa học đóng, học viên không hoạt động, mức giảm bất hợp lệ, \`ALREADY_ENROLLED\`, lỗi nguồn ưu đãi và lỗi repository. Với trường hợp Domain báo lỗi, phải xác nhận **port ghi không được gọi**. Với trường hợp hạ tầng timeout, phải đảm bảo lỗi không bị dịch thành “học viên không hoạt động” hoặc thành số tiền giảm 0 một cách tùy tiện.

### 9.3. Integration test bảo vệ cam kết ở ranh giới hạ tầng

Fake repository chỉ mô phỏng hợp đồng; nó không chứng minh database thực hiện đúng giao dịch. Cần integration/contract test để xác nhận:

- Chỉ có một đăng ký cho mỗi \`(studentId, courseId)\` ngay cả khi có hai request đồng thời.
- Adapter chỉ ánh xạ lỗi unique của đúng cặp khóa nghiệp vụ thành \`ALREADY_ENROLLED\`.
- Số tiền và thời điểm lưu đúng với dữ liệu Domain đã tạo.
- API hồ sơ và khuyến mại được ánh xạ đúng, timeout hoặc JSON lỗi không bị diễn giải thành dữ liệu hợp lệ.
- Khi một chính sách hoặc snapshot dữ liệu thay đổi trong lúc đăng ký, cơ chế nhất quán của ứng dụng đáp ứng yêu cầu đã thống nhất.

**Ba cấp test bổ sung cho nhau:** Domain test bảo vệ phép tính/bất biến, Application test bảo vệ trình tự và kết quả, Integration test bảo vệ contract giữa phần trong và hạ tầng thực.

## 10. Điều phối giao dịch và các bất biến xuyên nhiều bản ghi

Việc đặt invariant trong Domain không tự động giải quyết **race condition**. Nếu hai request đồng thời cùng kiểm tra “chưa có đăng ký” rồi cùng ghi, cả hai có thể tạo bản ghi nếu database không có ràng buộc phù hợp. Vì vậy ví dụ dùng \`createIfAbsent()\` với **hợp đồng nguyên tử** và unique constraint.

Tương tự, nếu số chỗ của một khóa học có giới hạn, hai request đọc cùng số chỗ còn trống rồi cùng ghi có thể vượt quá sức chứa. Domain có thể quyết định “không được ghi danh vượt capacity” nhưng Application phải xác định **ranh giới giao dịch** và adapter/database phải cung cấp cơ chế cập nhật an toàn (transaction với isolation phù hợp, locking hoặc thao tác conditional update nguyên tử).

Một số tình huống khác cần tách trách nhiệm rõ:

| Tình huống | Chính sách Domain | Orchestration của Application | Cơ chế Infrastructure |
| --- | --- | --- | --- |
| Đăng ký trùng | Một học viên không có hai đăng ký cùng khóa | Trả kết quả đã tồn tại hoặc tạo mới | Unique constraint và ánh xạ lỗi |
| Hết chỗ | Số đăng ký không vượt giới hạn | Kiểm tra/đặt chỗ trong một quy trình nhất quán | Transaction, locking/conditional update |
| Giá thay đổi trong lúc đăng ký | Cách xác định giá có hiệu lực | Xác định thời điểm chốt giá và phiên bản quote | Versioning, optimistic concurrency |
| Thanh toán sau khi tạo đăng ký | Các trạng thái và chuyển trạng thái hợp lệ | Điều phối yêu cầu thanh toán, nhận kết quả và hoàn tất | Payment adapter, idempotency, outbox khi cần |
| Gửi thông báo sau commit | Khi nào cần thông báo theo nghiệp vụ | Yêu cầu phát thông báo và phục hồi khi thất bại | Queue/outbox, retry và adapter gửi |

Đừng nhét \`Prisma.TransactionClient\` vào Domain để đạt tính nguyên tử; hãy đặt nhu cầu giao dịch trong contract phía Application hoặc use case, sau đó hiện thực cơ chế ở adapter. Domain bảo vệ quy tắc **trên dữ kiện nhất quán được cung cấp**, còn hạ tầng thực thi tính nhất quán khi nhiều tác nhân chạy song song.

## 11. Checklist khi review Use Case

- [ ] Tên Use Case phản ánh một **mục tiêu ứng dụng** rõ ràng, ví dụ \`EnrollLearner\`.
- [ ] Input và output dùng dữ liệu ứng dụng, không phải \`Request\`, \`Response\` hay ORM model.
- [ ] Use Case thực hiện điều phối và xử lý nhánh của quy trình; không chứa bản sao phép tính nghiệp vụ.
- [ ] Entity/Value Object/Domain policy bảo vệ bất biến và quy tắc làm tròn, chuyển trạng thái.
- [ ] Mọi nguồn dữ liệu và tác vụ I/O bên ngoài đi qua port do phía trong sở hữu.
- [ ] Use Case không import controller, ORM client, database schema, SDK hoặc DI token framework.
- [ ] Adapter chuyển dữ liệu/hành vi kỹ thuật thành contract của ứng dụng; lỗi tích hợp không bị nhầm với trạng thái nghiệp vụ.
- [ ] Composition root là nơi khởi tạo và lắp ghép implementation.
- [ ] Những yêu cầu nguyên tử, transaction và concurrency được ghi rõ trong contract và kiểm thử tích hợp.
- [ ] Có unit test Domain độc lập, unit test Application với fake và integration test adapter phù hợp.

## 12. Bài tập thực hành

Một lớp \`EnrollmentService\` hiện có đang:

1. Nhận thẳng Express Request.
2. Truy vấn Prisma để lấy khóa học và mức ưu đãi.
3. Tính giá \`tuition - tuition * discountPercent / 100\`.
4. Từ chối học viên có trạng thái không hoạt động.
5. Cập nhật bản ghi đăng ký và trạng thái \`CONFIRMED\`.
6. Trả HTTP 201 hoặc 409.

**Yêu cầu:**

1. Tách từng dòng trách nhiệm thành **orchestration**, **phép tính Domain**, **invariant Domain** hoặc **chi tiết adapter**.
2. Thiết kế \`TuitionPolicy\` thuần, chọn một quy tắc làm tròn và viết ba unit test ở biên (0%, 100%, tỷ lệ không hợp lệ).
3. Thiết kế Entity \`Enrollment\` với các trạng thái, hành vi chuyển trạng thái và lỗi Domain có ý nghĩa.
4. Định nghĩa input/output của \`EnrollLearner\`, cùng các port cần thiết để lấy khóa học, tình trạng học viên, tỷ lệ ưu đãi và lưu đăng ký.
5. Vẽ đồ thị import \`A → B\` theo Dependency Rule; giải thích vì sao Prisma adapter phụ thuộc vào port nhưng Use Case không phụ thuộc vào Prisma adapter.
6. Viết fake unit test xác nhận khi khóa học đóng, không có lệnh lưu nào được gọi.
7. Giải thích cách tránh đăng ký trùng hoặc vượt capacity khi hai yêu cầu chạy đồng thời, và tại sao chỉ unit test Domain là chưa đủ.

**Gợi ý tự đánh giá:** Nếu đổi HTTP sang CLI, quy tắc tính học phí và chuyển trạng thái giữ nguyên. Nếu đổi công thức làm tròn, Domain policy cần sửa và unit test Domain phát hiện thay đổi. Nếu hệ thống thêm bước phê duyệt trước thanh toán, Use Case có thể phải điều phối lại. Nếu thay Prisma bằng driver khác, chủ yếu adapter và composition root thay đổi; invariant Domain không được tự ý sửa chỉ để phù hợp schema mới.

## 13. Ghi nhớ

**Use Case** là nơi tổ chức hành động để hoàn thành mục tiêu ứng dụng; **Domain** là nơi định nghĩa và bảo vệ phép tính, bất biến và quyết định nghiệp vụ; **Adapter/Infrastructure** là nơi thực hiện HTTP, truy vấn, tích hợp SDK và các chi tiết kỹ thuật. Ranh giới được giữ bằng port do phía trong sở hữu và Dependency Rule hướng phụ thuộc mã nguồn về những chính sách ổn định hơn.

Một thiết kế tốt cho phép thay giao diện, cơ sở dữ liệu hoặc nhà cung cấp mà không phải viết lại công thức nghiệp vụ; đồng thời, khi chính sách nghiệp vụ đổi, có thể xác định đúng Entity/Domain policy cần sửa và kiểm thử lại. Đây là mục tiêu thực tế của việc **tách orchestration khỏi phép tính và invariant của domain** trong Clean Architecture.
