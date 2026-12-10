# Kiểm thử tình huống ghi thất bại, cập nhật đồng thời và vi phạm tính nhất quán

## 1. Vì sao transaction phải được kiểm thử bằng các tình huống xấu?

Trong nền tảng học tập, khi một học viên đăng ký lớp còn đúng **một chỗ**, hệ thống có thể phải tạo Enrollment, trừ số chỗ trống và ghi một sự kiện để gửi thông báo. Nếu chỉ kiểm thử trường hợp tất cả câu lệnh đều thành công, ta chưa biết hệ thống có đúng khi **câu lệnh thứ hai thất bại**, **hai người đăng ký đồng thời**, hoặc **database đã commit nhưng ứng dụng mất kết nối trước khi nhận phản hồi**.

Ba kiểu lỗi cần phân biệt:

1. **Ghi thất bại giữa chừng:** một số câu lệnh đã chạy, một câu lệnh sau đó ném lỗi. Nếu cùng một database transaction, các thay đổi chưa commit cần được rollback.
2. **Cập nhật đồng thời:** hai luồng đọc cùng trạng thái rồi cùng ghi. Các lời gọi riêng lẻ có vẻ hợp lệ nhưng kết quả cuối cùng có thể vượt số chỗ, ghi đè dữ liệu hoặc tạo bản ghi trùng.
3. **Vi phạm tính nhất quán:** dữ liệu cuối không thỏa invariant, ví dụ số chỗ trống âm, Enrollment không tương ứng với chỗ đã giữ, cùng học viên bị ghi danh hai lần hoặc một thông báo được ghi mà không có giao dịch nghiệp vụ tương ứng.

Đây là bài học về **cách thiết kế và kiểm thử các bảo đảm giao dịch**, không chỉ về cách gọi một API transaction. Trong **Clean Architecture**, Domain định nghĩa quy tắc, Application định nghĩa nhu cầu nguyên tử và các bước use case, còn persistence adapter/database thực hiện kỹ thuật transaction theo **Dependency Rule**.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Xây dựng các **invariant có thể quan sát và kiểm thử** trước khi viết transaction.
- Phân biệt rollback của transaction database với lỗi của API/queue nằm ngoài transaction.
- Kiểm thử lỗi có kiểm soát tại các checkpoint của transaction và kiểm tra **toàn bộ trạng thái sau lỗi**.
- Thiết kế kiểm thử concurrency tái lập được cho **duplicate registration**, **overselling**, **lost update** và xung đột phiên bản.
- Kiểm chứng unique constraint, conditional update, isolation, deadlock/retry và transactional outbox bằng database thật.
- Đặt repository/transaction port ở phía Application, giữ ORM và API giao dịch ngoài Domain.

## 2. Xác định invariant trước khi chọn phương án transaction

Ví dụ xuyên suốt: học viên đăng ký một khóa học thuộc tổ chức (tenant), khóa học có **availableSeats** và chỉ có thể nhận đăng ký khi trạng thái **OPEN**.

| Mã | Invariant phải luôn được bảo vệ | Cách quan sát sau test |
| --- | --- | --- |
| INV-01 | availableSeats không âm | SELECT availableSeats; CHECK constraint |
| INV-02 | Một tenant + learner + course có tối đa một Enrollment | GROUP BY và unique constraint |
| INV-03 | Mỗi đăng ký được tạo mới tiêu thụ đúng một chỗ | Số Enrollment mới và số chỗ giảm khớp nhau |
| INV-04 | Khi đăng ký thất bại trước commit, không có bản ghi/chỗ/outbox mới còn lại | So sánh ảnh chụp trước/sau |
| INV-05 | Khi tạo Enrollment thành công, một outbox event được ghi trong cùng transaction | Kiểm tra outbox event theo enrollmentId |
| INV-06 | Không đăng ký mới vào khóa học đã CLOSED hoặc không còn chỗ | Kết quả use case và trạng thái database |
| INV-07 | Replay một đăng ký đã có không tạo thêm bản ghi, không trừ chỗ nữa | Cùng khóa nghiệp vụ gọi hai lần |

Các invariant cần có **chủ sở hữu rõ ràng**:

- **Domain:** quy tắc “chỉ khóa học OPEN và còn chỗ mới có thể nhận học viên”, trạng thái khởi đầu của Enrollment.
- **Application:** quyết định một đăng ký mới là một đơn vị công việc; hợp đồng yêu cầu **Enrollment + giảm số chỗ + outbox** thành công hoặc thất bại cùng nhau.
- **Persistence Adapter:** transaction, conditional update, unique constraint, phát hiện lỗi tranh chấp.
- **Database:** bảo vệ tính toàn vẹn xuyên tiến trình bằng constraint/locking/isolation.
- **Outbox Worker:** phát sự kiện sau commit, retry và xử lý khả năng gửi lặp.

**Lưu ý quan trọng:** Domain đã kiểm tra còn chỗ ở thời điểm đọc **không đủ** khi có concurrency. Adapter/database phải kiểm tra lại điều kiện còn chỗ **ngay tại thao tác ghi nguyên tử**.

### 2.1. Bảng điều kiện trước/sau

Giả sử khóa học ban đầu OPEN, còn 2 chỗ, chưa có Enrollment hoặc outbox event trong phạm vi bài kiểm thử.

| Hành động | Enrollment mới | availableSeats | Outbox mới |
| --- | ---: | ---: | ---: |
| Không gọi use case | 0 | 2 | 0 |
| Một đăng ký thành công | 1 | 1 | 1 |
| Gọi lại đúng học viên/khóa sau thành công | Vẫn 1 | Vẫn 1 | Vẫn 1 |
| Lỗi ở giữa transaction, rollback thành công | 0 | 2 | 0 |
| Hai học viên khác nhau đăng ký khi chỉ còn 1 chỗ | Tổng cộng 1 | 0 | 1 |
| Hai request của cùng học viên chạy đồng thời | Tổng cộng 1 | Giảm đúng 1 | 1 |

Các giá trị là **kết quả cần chứng minh** bằng truy vấn vào database thật, không phải những gì một fake repository tự trả theo kịch bản.

## 3. Transaction boundary trong Clean Architecture

### 3.1. Phân biệt hướng phụ thuộc mã nguồn với luồng thực thi

Mũi tên **A → B** trong sơ đồ dưới biểu diễn **mã nguồn A phụ thuộc vào B**.

~~~mermaid
flowchart TB
  subgraph OUTER["Infrastructure và Interface Adapters"]
    HTTP["HTTP Controller"]
    PRISMA["Prisma Enrollment Transaction Adapter"]
    DB["PostgreSQL"]
    OUTBOX["Outbox Worker"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    UC["RegisterLearner Use Case"]
    QUERY["CourseReader Port"]
    TX["RegistrationTransaction Port"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["RegistrationPolicy"]
    COURSE["CourseSnapshot"]
  end
  HTTP --> UC
  UC --> QUERY
  UC --> TX
  UC --> POLICY
  QUERY --> COURSE
  POLICY --> COURSE
  PRISMA --> TX
  PRISMA --> QUERY
  PRISMA --> DB
  OUTBOX --> DB
  ROOT --> HTTP
  ROOT --> PRISMA
  ROOT --> UC
~~~

Use Case không import **PrismaClient**, **TransactionClient**, SQL transaction type, HTTP SDK hoặc queue client. Nó chỉ biết port có ý nghĩa nghiệp vụ: **đăng ký một học viên như một thao tác nguyên tử**.

**Dependency Injection** truyền adapter thực tế vào Use Case. **Dependency Inversion** giữ hợp đồng ở phía sử dụng, để adapter phụ thuộc vào port và Domain thay vì Use Case phụ thuộc adapter.

### 3.2. Đặt transaction ở đâu?

Trong một use case, có hai cách thường dùng:

| Kiểu contract | Khi phù hợp | Cần tránh |
| --- | --- | --- |
| Một port nghiệp vụ thực hiện trọn tác vụ nguyên tử | Tạo đăng ký, giữ chỗ và ghi outbox cùng database | Đừng đưa quyết định chính sách mới vào adapter |
| Unit of Work/transaction port phía Application | Nhiều repository phối hợp theo một phạm vi transaction rõ | Đừng để callback Application nhận Prisma.TransactionClient |

Bài này chọn **RegistrationTransaction.registerAtomically()**: một port hẹp, có contract rõ. Adapter sẽ sử dụng transaction nội bộ. Không phải mọi thao tác nhỏ đều cần một abstraction Unit of Work tổng quát.

## 4. Mô hình ví dụ và biên giao dịch

### 4.1. Quy trình logic

~~~mermaid
sequenceDiagram
  participant C as Controller
  participant U as RegisterLearner
  participant R as CourseReader
  participant D as RegistrationPolicy
  participant T as RegistrationTransaction
  participant B as PostgreSQL
  C->>U: execute(actor, courseId)
  U->>R: findForTenant(courseId, tenantId)
  R-->>U: CourseSnapshot
  U->>D: assertCanRegister(course)
  Note over U: Kiểm tra sớm, không thay bảo vệ khi ghi
  U->>T: registerAtomically(command)
  T->>B: BEGIN
  T->>B: INSERT enrollment
  T->>B: UPDATE course WHERE OPEN AND seats > 0
  T->>B: INSERT outbox event
  T->>B: COMMIT
  T-->>U: CREATED / ALREADY_ENROLLED
  U-->>C: Application result
~~~

Trong transaction, nếu lỗi xảy ra sau INSERT nhưng trước COMMIT, transaction rollback phải đưa database về trạng thái trước yêu cầu. Nếu thao tác INSERT gặp unique conflict theo khóa nghiệp vụ, adapter trả **ALREADY_ENROLLED** và không trừ chỗ thêm.

**Tại sao INSERT trước khi trừ chỗ?** Khi cùng một học viên gửi lại yêu cầu, unique constraint phát hiện trùng trước khi thay đổi số chỗ. Nếu trừ chỗ trước rồi phát hiện trùng, transaction vẫn có thể rollback, nhưng thứ tự này giúp làm rõ ý nghĩa idempotent. **Đừng dùng thứ tự câu lệnh thay cho constraint**; cả hai vẫn cần một transaction.

### 4.2. Domain policy thuần

~~~ts
// src/domain/registration-policy.ts
export type CourseSnapshot = Readonly<{
  id: string;
  tenantId: string;
  status: "OPEN" | "CLOSED";
  availableSeats: number;
}>;

export class RegistrationError extends Error {
  constructor(
    public readonly code: "COURSE_CLOSED" | "NO_SEATS",
  ) {
    super(code);
  }
}

export class RegistrationPolicy {
  assertCanRegister(course: CourseSnapshot): void {
    if (course.status !== "OPEN") {
      throw new RegistrationError("COURSE_CLOSED");
    }
    if (
      !Number.isSafeInteger(course.availableSeats) ||
      course.availableSeats <= 0
    ) {
      throw new RegistrationError("NO_SEATS");
    }
  }
}
~~~

Domain diễn tả điều kiện có ý nghĩa nghiệp vụ; nó **không dùng SQL** để bảo vệ điều kiện đó. Khi số chỗ thay đổi giữa lúc kiểm tra và lúc ghi, adapter phải dùng cập nhật có điều kiện và trả lỗi phù hợp.

### 4.3. Port do Application sở hữu

~~~ts
// src/application/registration-ports.ts
import type { CourseSnapshot } from "../domain/registration-policy";

export interface CourseReader {
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<CourseSnapshot | null>;
}

export type RegisterCommand = Readonly<{
  enrollmentId: string;
  tenantId: string;
  learnerId: string;
  courseId: string;
}>;

export type RegisterResult =
  | Readonly<{ outcome: "CREATED"; enrollmentId: string }>
  | Readonly<{ outcome: "ALREADY_ENROLLED"; enrollmentId: string }>;

export interface RegistrationTransaction {
  /**
   * Bảo đảm trong CÙNG database transaction:
   * 1. Tối đa một enrollment cho tenant/learner/course.
   * 2. Nếu tạo mới: trừ chính xác 1 chỗ khi course OPEN và còn chỗ.
   * 3. Ghi đúng một outbox event cho đăng ký mới.
   * 4. Lỗi trước COMMIT: không giữ lại bất kỳ thay đổi nào.
   */
  registerAtomically(command: RegisterCommand): Promise<RegisterResult>;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
~~~

Phần **contract bằng lời** quan trọng không kém chữ ký TypeScript. Một fake, Prisma adapter hoặc SQL adapter chỉ thực sự thay thế được nhau nếu cùng đáp ứng các cam kết nêu trong port.

### 4.4. Use Case điều phối, không quản lý kết nối

~~~ts
// src/application/register-learner.ts
import { RegistrationPolicy } from "../domain/registration-policy";
import type {
  CourseReader, RegistrationTransaction,
  EnrollmentIdGenerator, RegisterResult,
} from "./registration-ports";

export class CourseNotFound extends Error {
  constructor() { super("COURSE_NOT_FOUND"); }
}

export class RegisterLearner {
  constructor(
    private readonly courses: CourseReader,
    private readonly transactions: RegistrationTransaction,
    private readonly ids: EnrollmentIdGenerator,
    private readonly policy: RegistrationPolicy,
  ) {}

  async execute(input: {
    tenantId: string;
    learnerId: string;
    courseId: string;
  }): Promise<RegisterResult> {
    if (
      !input ||
      typeof input.tenantId !== "string" || !input.tenantId.trim() ||
      typeof input.learnerId !== "string" || !input.learnerId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    // Các ID này phải đến từ ngữ cảnh xác thực/ủy quyền thích hợp.
    const course = await this.courses.findForTenant(
      input.courseId, input.tenantId,
    );
    if (!course || course.tenantId !== input.tenantId) {
      throw new CourseNotFound();
    }

    this.policy.assertCanRegister(course);
    return this.transactions.registerAtomically({
      enrollmentId: this.ids.nextId(),
      tenantId: input.tenantId,
      learnerId: input.learnerId,
      courseId: course.id,
    });
  }
}
~~~

**Giới hạn của ví dụ:** use case trên kiểm tra trạng thái khóa học trước khi thử lưu. Nếu một đăng ký đã tồn tại mà khóa học sau đó đóng, lời gọi lại có thể báo **COURSE_CLOSED** thay vì trả **ALREADY_ENROLLED**. Nếu sản phẩm yêu cầu replay sau khi đóng vẫn trả kết quả cũ, cần thiết kế một nhánh tra cứu đăng ký hiện có trước khi đánh giá điều kiện cho **đăng ký mới**, hoặc một endpoint kiểm tra kết quả riêng. Đây là quyết định nghiệp vụ, không được tình cờ phụ thuộc thứ tự truy vấn.

## 5. Database schema thực thi ràng buộc nhất quán

Một lược đồ Prisma minh họa cho PostgreSQL:

~~~prisma
enum CourseStatus {
  OPEN
  CLOSED
}

enum EnrollmentStatus {
  PENDING
}

model Course {
  id             String       @id @db.Uuid
  tenantId       String       @db.Uuid
  status         CourseStatus @default(OPEN)
  availableSeats Int
  enrollments    Enrollment[]

  @@unique([id, tenantId])
}

model Enrollment {
  id        String           @id @db.Uuid
  tenantId  String           @db.Uuid
  learnerId String           @db.Uuid
  courseId  String           @db.Uuid
  status    EnrollmentStatus @default(PENDING)
  course    Course           @relation(
    fields: [courseId, tenantId],
    references: [id, tenantId]
  )

  @@unique(
    [tenantId, learnerId, courseId],
    map: "uq_enrollment_business"
  )
}

model OutboxEvent {
  id          String    @id @db.Uuid
  eventKey    String    @unique
  eventType   String
  payload     Json
  publishedAt DateTime?
  createdAt   DateTime  @default(now())
}
~~~

Schema ở trên là **mô hình giả định để minh họa**; cú pháp và migration phải được xác minh với phiên bản ORM/provider thực tế. Composite foreign key đảm bảo Enrollment tham chiếu Course trong cùng tenant. Migration cần bổ sung **CHECK (availableSeats >= 0)** nếu ORM không mô tả trực tiếp constraint đó; application validation không thay thế ràng buộc tại database.

Những constraint cần kiểm tra trên database **thực**:

- **Unique (tenantId, learnerId, courseId):** ngăn hai đăng ký trùng.
- **Foreign key (courseId, tenantId):** ngăn đăng ký trỏ tới khóa học thuộc tenant khác.
- **CHECK availableSeats >= 0:** ngăn số chỗ bị âm ngay cả từ một writer ngoài ứng dụng.
- **Unique eventKey:** hỗ trợ dedupe một sự kiện nghiệp vụ cụ thể.

Một index không tự bảo vệ invariant nếu nó không phải unique/check constraint phù hợp. Một validation ở Domain cũng không tự bảo vệ thao tác ghi của hai tiến trình chạy đồng thời.

## 6. Adapter Prisma: một transaction gồm ba thao tác

### 6.1. Tạo checkpoint để gây lỗi có kiểm soát

Ta muốn kiểm tra lỗi chính xác **sau INSERT enrollment**, **sau UPDATE seat** và **sau INSERT outbox**. Để tránh sửa code mỗi lần test, adapter nhận một test hook có mặc định không làm gì. Hook thuộc **infrastructure/testing**, không xuất hiện trong Domain hoặc public HTTP contract.

~~~ts
// src/adapters/db/transaction-checkpoint.ts
export type TxStage =
  | "AFTER_ENROLLMENT_INSERT"
  | "AFTER_SEAT_DECREMENT"
  | "AFTER_OUTBOX_INSERT";

export interface TransactionCheckpoint {
  hit(stage: TxStage): Promise<void>;
}

export const noopCheckpoint: TransactionCheckpoint = {
  hit: async () => {},
};
~~~

**Quan trọng:** hook chỉ được cài từ composition root của test hoặc môi trường kiểm soát. Không tạo endpoint cho người dùng tùy ý kích hoạt checkpoint. Không thay production behavior bằng logic ngẫu nhiên hoặc lỗi cố ý.

### 6.2. Implementation của RegistrationTransaction

~~~ts
// src/adapters/db/prisma-registration-transaction.ts
import { Prisma, PrismaClient } from "@prisma/client";
import type {
  RegistrationTransaction, RegisterCommand, RegisterResult,
} from "../../application/registration-ports";
import {
  noopCheckpoint, type TransactionCheckpoint,
} from "./transaction-checkpoint";

export class NoSeatAvailable extends Error {
  constructor() { super("NO_SEATS"); }
}

function isEnrollmentBusinessKeyConflict(error: unknown): boolean {
  if (
    !(error instanceof Prisma.PrismaClientKnownRequestError) ||
    error.code !== "P2002"
  ) return false;

  const target = error.meta?.target;
  if (target === "uq_enrollment_business") return true;
  return Array.isArray(target) && target.length === 3 &&
    ["tenantId", "learnerId", "courseId"].every(
      (field) => target.includes(field),
    );
}

export class PrismaRegistrationTransaction
  implements RegistrationTransaction {
  constructor(
    private readonly db: PrismaClient,
    private readonly checkpoint: TransactionCheckpoint = noopCheckpoint,
  ) {}

  async registerAtomically(
    cmd: RegisterCommand,
  ): Promise<RegisterResult> {
    try {
      return await this.db.$transaction(async (tx) => {
        // Uniqueness được kiểm tra bởi UNIQUE constraint của DB.
        await tx.enrollment.create({
          data: {
            id: cmd.enrollmentId,
            tenantId: cmd.tenantId,
            learnerId: cmd.learnerId,
            courseId: cmd.courseId,
            status: "PENDING",
          },
        });
        await this.checkpoint.hit("AFTER_ENROLLMENT_INSERT");

        // Điều kiện và phép trừ nằm trong CÙNG thao tác SQL.
        // Giá trị đã đọc ở Use Case có thể đã lỗi thời.
        const seat = await tx.course.updateMany({
          where: {
            id: cmd.courseId,
            tenantId: cmd.tenantId,
            status: "OPEN",
            availableSeats: { gt: 0 },
          },
          data: { availableSeats: { decrement: 1 } },
        });
        if (seat.count !== 1) throw new NoSeatAvailable();
        await this.checkpoint.hit("AFTER_SEAT_DECREMENT");

        await tx.outboxEvent.create({
          data: {
            id: cmd.enrollmentId,
            eventKey: "enrollment-created:" + cmd.enrollmentId,
            eventType: "ENROLLMENT_CREATED",
            payload: {
              enrollmentId: cmd.enrollmentId,
              tenantId: cmd.tenantId,
              learnerId: cmd.learnerId,
              courseId: cmd.courseId,
            },
          },
        });
        await this.checkpoint.hit("AFTER_OUTBOX_INSERT");
        return { outcome: "CREATED", enrollmentId: cmd.enrollmentId };
      }, {
        isolationLevel: Prisma.TransactionIsolationLevel.ReadCommitted,
      });
    } catch (error) {
      if (!isEnrollmentBusinessKeyConflict(error)) throw error;

      // Chạy SAU khi transaction thất bại và rollback.
      // Chỉ diễn giải xung đột của đúng business unique key.
      const existing = await this.db.enrollment.findFirst({
        where: {
          tenantId: cmd.tenantId,
          learnerId: cmd.learnerId,
          courseId: cmd.courseId,
        },
        select: { id: true },
      });
      if (!existing) throw new Error("CONFLICT_RESULT_UNRESOLVED");
      return {
        outcome: "ALREADY_ENROLLED",
        enrollmentId: existing.id,
      };
    }
  }
}
~~~

Đây là **ví dụ định hướng** cho Prisma/PostgreSQL với schema ở mục 5. Bản thân phương thức không được gọi HTTP hay gửi email trong transaction. Outbox event là **dữ liệu trong cùng database**; worker phát thông báo sau khi commit.

Về tính an toàn:

1. INSERT enrollment tạo candidate, unique constraint bảo vệ đăng ký trùng.
2. UPDATE course có điều kiện **status OPEN và availableSeats > 0**, nên nhiều request cho hai học viên khác nhau không cùng tiêu thụ chỗ cuối nếu database thực thi phép cập nhật nguyên tử.
3. Outbox INSERT nằm cùng transaction.
4. Bất kỳ exception trước COMMIT khiến các thay đổi trong transaction bị rollback theo bảo đảm của database/ORM.
5. Chỉ unique conflict **đúng khóa nghiệp vụ** mới được chuyển thành **ALREADY_ENROLLED**. Trùng UUID kỹ thuật hoặc eventKey phải được phân loại khác.

**Lưu ý về mức cô lập:** ví dụ dùng PostgreSQL **READ COMMITTED** kết hợp cập nhật nguyên tử và constraint cụ thể; không tuyên bố mọi bất biến có thể được bảo vệ chỉ bằng READ COMMITTED. Các nghiệp vụ đòi kiểm tra tập nhiều bản ghi có thể cần locking, thao tác conditional write khác hoặc SERIALIZABLE và retry phù hợp. Cũng cần xem xét timeout của interactive transaction, connection pool và SQL được ORM sinh ra.

### 6.3. Tại sao không nên giữ transaction khi gọi API ngoài?

Một cách sai là gọi payment/email API **bên trong** callback transaction:

~~~ts
// Sai về ranh giới tác dụng phụ:
await db.$transaction(async (tx) => {
  await tx.enrollment.create({ data: ... });
  await emailApi.sendConfirmation(...); // Không rollback cùng DB!
  await tx.course.updateMany({ ... });
});
~~~

Nếu email đã gửi rồi transaction rollback, người nhận thấy thông báo về đăng ký không tồn tại. Gọi mạng còn kéo dài thời gian giữ lock, tăng timeout và nguy cơ deadlock.

**Đúng hướng hơn:** ghi Enrollment, cập nhật seat và chèn OutboxEvent trong transaction; **sau commit**, worker đọc outbox và phát thông điệp. Outbox/consumer phải có retry, event ID và xử lý lặp. Queue publish thành công không đồng nghĩa người nhận đã nhận thông báo.

## 7. Ma trận kiểm thử lỗi ghi tại từng checkpoint

Khởi tạo trạng thái trước mỗi test: khóa học OPEN còn 2 chỗ, không có Enrollment hoặc OutboxEvent trong phạm vi test.

| Vị trí gây lỗi | Enrollment sau lỗi | Số chỗ còn lại | Outbox sau lỗi | Bảo đảm cần kiểm tra |
| --- | ---: | ---: | ---: | --- |
| Trước BEGIN | 0 | 2 | 0 | Không có ghi |
| AFTER_ENROLLMENT_INSERT | 0 | 2 | 0 | INSERT đã chạy nhưng bị rollback |
| AFTER_SEAT_DECREMENT | 0 | 2 | 0 | INSERT và UPDATE đều rollback |
| AFTER_OUTBOX_INSERT | 0 | 2 | 0 | Cả ba thao tác rollback |
| COMMIT thành công | 1 | 1 | 1 | Cả ba thay đổi cùng tồn tại |

**Không thể chứng minh rollback** chỉ bằng việc fake trả lỗi cho phương thức repository. Bằng chứng cần là **đọc lại database thật sau khi transaction kết thúc** và đối chiếu cả ba bảng/cột.

### 7.1. Một test thực hiện fault injection

Ví dụ sau dùng Vitest và Prisma test database. Các hàm **seedCourse**, **makeUuid** và **countForScope** là test fixtures do dự án triển khai; chúng không phải API có sẵn của Prisma.

~~~ts
// tests/integration/rollback.test.ts
import { it, expect } from "vitest";
import {
  NoSeatAvailable,
  PrismaRegistrationTransaction,
} from
  "../../src/adapters/db/prisma-registration-transaction";

it.each([
  "AFTER_ENROLLMENT_INSERT",
  "AFTER_SEAT_DECREMENT",
  "AFTER_OUTBOX_INSERT",
] as const)("rollback toàn bộ khi lỗi tại %s", async (stage) => {
  // Fixture tạo tenant/course/learner và ID khác các test khác.
  const fx = await seedCourse({ availableSeats: 2, status: "OPEN" });
  const before = await countForScope(fx);

  const adapter = new PrismaRegistrationTransaction(prisma, {
    hit: async (current) => {
      if (current === stage) {
        throw new Error("INJECTED_FAILURE:" + stage);
      }
    },
  });

  await expect(adapter.registerAtomically({
    enrollmentId: makeUuid(),
    tenantId: fx.tenantId,
    learnerId: fx.learnerId,
    courseId: fx.courseId,
  })).rejects.toThrow("INJECTED_FAILURE:" + stage);

  // Truy vấn thật, không đọc trạng thái của fake port.
  const after = await countForScope(fx);
  expect(after).toEqual(before);
  expect(after.availableSeats).toBe(2);
  expect(after.enrollments).toBe(0);
  expect(after.outboxEvents).toBe(0);
});
~~~

**Thiết kế fixtures cần chú ý:**

- Mỗi test dùng tenant/course/learner hoặc namespace riêng; không xóa dữ liệu chung của test khác khi chạy song song.
- countForScope phải đếm đúng khóa học, đăng ký và outbox event liên quan, không đếm toàn bộ database.
- Tạo fixtures **trước** lời gọi adapter; chúng không nằm trong transaction bị thử rollback.
- Không dùng một outer transaction test có semantics khác thường để giả lập môi trường production một cách thiếu kiểm soát.
- Chạy test trên DB thật có cùng engine/schema/constraint quan trọng với production, không mặc định SQLite giống PostgreSQL.

### 7.2. Phép đối chiếu chi tiết

Ngoài so sánh số lượng, nên kiểm tra:

~~~sql
SELECT available_seats
FROM courses
WHERE id = :course_id AND tenant_id = :tenant_id;

SELECT id, status
FROM enrollments
WHERE course_id = :course_id AND learner_id = :learner_id
  AND tenant_id = :tenant_id;

SELECT id, event_key
FROM outbox_events
WHERE event_key = :expected_event_key;
~~~

Tên bảng/cột trong SQL chỉ minh họa, có thể khác tên model/cột Prisma thực tế. Điểm quan trọng là **không chỉ kiểm tra response có lỗi**; phải kiểm tra **dữ liệu cuối cùng vẫn thỏa invariant**.

## 8. Kiểm thử concurrent registration: hai bài toán khác nhau

### 8.1. Hai yêu cầu của cùng một học viên

Giả sử còn 3 chỗ và cùng học viên gửi hai POST đăng ký song song. **Kết quả hợp lệ**:

- Chỉ có **một Enrollment** cho cùng tenant/learner/course.
- availableSeats giảm **đúng một**.
- Chỉ có một outbox event cho Enrollment được tạo.
- Một lời gọi có thể trả CREATED, lời gọi còn lại ALREADY_ENROLLED theo contract.

Nếu chỉ kiểm tra “không có exception”, test có thể bỏ qua trường hợp hai Enrollment đều được tạo rồi sau đó xử lý lỗi ở chỗ khác.

### 8.2. Hai học viên khác nhau giành chỗ cuối

Giả sử course còn **1 chỗ**, học viên A và B gửi yêu cầu gần như đồng thời. **Kết quả hợp lệ**:

- Chính xác **một** Enrollment mới.
- availableSeats cuối cùng bằng **0**, không âm.
- Một outbox event tương ứng với Enrollment được tạo.
- Một yêu cầu thành công, yêu cầu còn lại bị từ chối vì hết chỗ (hoặc nhận một lỗi tranh chấp được ứng dụng chuẩn hóa theo contract); không thể cả hai được xác nhận tạo mới.

**Cần hai test riêng:** unique constraint bảo vệ việc **cùng học viên đăng ký trùng**; conditional seat update bảo vệ **hai học viên tranh cùng nguồn lực**. Một test không chứng minh luôn cả hai.

### 8.3. Integration test concurrency trên PostgreSQL

~~~ts
// tests/integration/registration-concurrency.test.ts
import { it, expect } from "vitest";
import { PrismaRegistrationTransaction } from
  "../../src/adapters/db/prisma-registration-transaction";

it("hai học viên tranh chỗ cuối: chỉ một được ghi danh", async () => {
  const fx = await seedCourse({ availableSeats: 1, status: "OPEN" });
  const adapter = new PrismaRegistrationTransaction(prisma);

  const commands = [fx.learnerId, fx.otherLearnerId].map(
    (learnerId) => ({
      enrollmentId: makeUuid(),
      tenantId: fx.tenantId,
      courseId: fx.courseId,
      learnerId,
    }),
  );

  // Hai tác vụ được bắt đầu mà không await tuần tự.
  const outcomes = await Promise.allSettled(
    commands.map((cmd) => adapter.registerAtomically(cmd)),
  );
  const successes = outcomes.filter(
    (x) => x.status === "fulfilled",
  );
  const failures = outcomes.filter(
    (x) => x.status === "rejected",
  );
  expect(successes).toHaveLength(1);
  const created = successes[0];
  if (created?.status !== "fulfilled") {
    throw new Error("EXPECTED_CREATED");
  }
  expect(created.value.outcome).toBe("CREATED");
  expect(failures).toHaveLength(1);
  const rejected = failures[0];
  if (rejected?.status !== "rejected") {
    throw new Error("EXPECTED_NO_SEATS");
  }
  expect(rejected.reason).toBeInstanceOf(NoSeatAvailable);

  const state = await countForScope(fx);
  expect(state.availableSeats).toBe(0);
  expect(state.enrollments).toBe(1);
  expect(state.outboxEvents).toBe(1);
});

it("hai request của cùng học viên: chỉ một Enrollment", async () => {
  const fx = await seedCourse({ availableSeats: 3, status: "OPEN" });
  const adapter = new PrismaRegistrationTransaction(prisma);
  const command = {
    tenantId: fx.tenantId,
    learnerId: fx.learnerId,
    courseId: fx.courseId,
  };

  const results = await Promise.all([
    adapter.registerAtomically({ ...command, enrollmentId: makeUuid() }),
    adapter.registerAtomically({ ...command, enrollmentId: makeUuid() }),
  ]);
  expect(results.map((r) => r.outcome).sort())
    .toEqual(["ALREADY_ENROLLED", "CREATED"]);

  const state = await countForScope(fx);
  expect(state.availableSeats).toBe(2);
  expect(state.enrollments).toBe(1);
  expect(state.outboxEvents).toBe(1);
});
~~~

Các test trên là **mẫu kiểm chứng contract** cho provider/cấu hình đã giả định; cần thiết lập Prisma test database và fixtures. Với cơ sở dữ liệu, connection pool hoặc isolation khác, một concurrent test có thể nhận deadlock/serialization failure thay cho NO_SEATS. Khi đó phải định nghĩa rõ **chiến lược retry hoặc chuẩn hóa lỗi** rồi điều chỉnh kỳ vọng, không coi một lỗi bất kỳ là thành công.

**Giới hạn của Promise.all:** nó khởi chạy các task gần cùng lúc nhưng không đảm bảo chúng xen kẽ tại checkpoint nguy hiểm. Một lần test pass không phải bằng chứng không còn race condition. Hãy chạy lặp với dữ liệu cô lập và dùng synchronization hook hoặc test harness kiểm soát interleaving khi cần chứng minh một cửa sổ tranh chấp cụ thể. Test phải xác minh **đúng loại lỗi bị từ chối** (như NoSeatAvailable), không cho một lỗi bất kỳ của database hoặc fixture được tính là hành vi hợp lệ.

### 8.4. Synchronization barrier và cách tránh deadlock của test

Một **barrier** giúp ép hai luồng cùng đến một điểm trước khi được phép tiếp tục. Nó hữu ích khi kiểm thử tình huống **read → decide → write** của một implementation cố ý dễ bị race.

Tuy nhiên, không nên đặt barrier đợi **hai transaction** cùng giữ một database lock không thể chia sẻ rồi mới giải phóng: một transaction có thể chặn transaction kia **trước khi** đạt barrier, khiến test treo vĩnh viễn. Nên đặt barrier ở **trước lúc mở transaction** hoặc ở một điểm đọc không giữ lock xung đột, rồi phát lệnh ghi gần đồng thời.

Nếu cần chứng minh chính xác thời điểm row lock được lấy và nhả, sử dụng test harness dành riêng cho PostgreSQL, giới hạn timeout và quan sát lock; không đưa barrier vào code production.

## 9. Lost update: khi một bản ghi bị ghi đè âm thầm

Ví dụ một Enrollment có trường **note** và **status**, hai request đều đọc version 4. Request A cập nhật note; Request B xác nhận status rồi ghi cả row bằng dữ liệu cũ. Nếu không kiểm soát version, bản ghi của request sau có thể ghi đè giá trị vừa được request trước cập nhật.

~~~text
T0: Enrollment(version=4, note="cũ", status=PENDING)

A đọc version=4                B đọc version=4
A đặt note="mới"               B đặt status=CONFIRMED
A save toàn row -> version=5   B save toàn row cũ -> mất note="mới"
~~~

**Optimistic concurrency control** giúp phát hiện tranh chấp:

~~~sql
UPDATE enrollments
SET status = 'CONFIRMED',
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant_id
  AND version = :expected_version;
~~~

Nếu số hàng được cập nhật là **0**, application không nên tự giả định thành công. Nó cần phân biệt lỗi không có bản ghi, sai tenant hoặc conflict theo chính sách công bố, rồi quyết định báo xung đột hay tải lại để xử lý từ trạng thái mới.

### 9.1. Unit test kiểm tra Application truyền version

~~~ts
import { it, expect } from "vitest";

it("use case yêu cầu lưu đúng phiên bản đã đọc", async () => {
  const calls: Array<{ expectedVersion: number }> = [];
  const repository = {
    findForTenant: async () => ({
      entity: pendingEnrollmentFixture(),
      persistenceVersion: 4,
    }),
    save: async (_entity: unknown, expectedVersion: number) => {
      calls.push({ expectedVersion });
    },
  };
  await new ConfirmEnrollment(repository).execute({
    enrollmentId: "enr-1",
    tenantId: "school-1",
    now: new Date("2026-01-15T08:00:00.000Z"),
  });
  expect(calls).toEqual([{ expectedVersion: 4 }]);
});
~~~

Đây là **unit test orchestration**, giả định ConfirmEnrollment và pendingEnrollmentFixture được định nghĩa trong cùng bộ bài tập/use case. Nó không chứng minh database **thực sự từ chối** version sai.

### 9.2. Integration test cho phiên bản cũ

~~~ts
// Giả định fixture đã tạo Enrollment ở version=4.
const first = await repository.findForTenant(id, tenantId);
const second = await repository.findForTenant(id, tenantId);

await repository.save(first!.entity.confirm(now), first!.persistenceVersion);
await expect(
  repository.save(second!.entity.confirm(now), second!.persistenceVersion),
).rejects.toThrow("PERSISTENCE_CONFLICT");

// Tải lại từ DB, xác minh trạng thái và version đã được cập nhật đúng.
~~~

Không tự động retry lệnh save với cùng Entity cũ: một bước khác có thể đã thay đổi trạng thái, khiến quy tắc Domain cần được đánh giá lại.

## 10. Write skew, phantom và isolation level

Conditional update một hàng và unique constraint xử lý nhiều trường hợp, nhưng không bảo vệ **mọi** invariant trên nhiều bản ghi.

### 10.1. Write skew

Giả sử quy tắc: **mỗi ca trực phải có ít nhất một nhân viên được phân công**. Hai transaction cùng đọc thấy A và B đều đang trực. Transaction 1 hủy A; transaction 2 hủy B. Mỗi transaction ghi một hàng khác nhau, nên nếu không có cơ chế phù hợp, cuối cùng **không còn ai trực**, dù từng transaction quyết định dựa trên một snapshot trông hợp lệ.

Tương tự trong nền tảng học tập: **phải còn ít nhất một giảng viên phụ trách một lớp**; hai người cùng rút khỏi lớp có thể tạo write skew.

Giải pháp có thể gồm:

- Cập nhật một hàng tổng hợp/guard row bằng điều kiện nguyên tử.
- Lock các hàng liên quan hoặc khóa đại diện cho invariant.
- Sử dụng **SERIALIZABLE** với retry có giới hạn khi database báo serialization failure.
- Chuyển invariant thành constraint hoặc thiết kế lưu trữ có thể thực thi atomically khi phù hợp.

Không chỉ tăng isolation một cách mù quáng; cần biết anomaly, phạm vi invariant và chi phí lock/throughput.

### 10.2. Phantom read

Một transaction kiểm tra “không có Enrollment nào thỏa điều kiện X” rồi định tạo mới. Nếu transaction khác chèn một bản ghi thỏa X, kết quả query về sau có thể khác; đó là một dạng **phantom**. Với tính duy nhất, **UNIQUE constraint** thường trực tiếp và chắc chắn hơn việc tin một truy vấn SELECT kiểm tra không tồn tại.

### 10.3. Isolation không đồng nghĩa với transaction bao mọi thứ

| Khái niệm | Bảo vệ chính | Không tự làm được |
| --- | --- | --- |
| READ COMMITTED | Không đọc dữ liệu chưa commit; thao tác cập nhật hàng tuân thủ khóa/điều kiện của DB | Không ngăn mọi write skew hoặc kiểm tra nhiều hàng bị lỗi thời |
| REPEATABLE READ | Cách nhìn dữ liệu ổn định hơn trong transaction, tùy engine | Không thay tất cả constraint và retry |
| SERIALIZABLE | Các transaction commit có hiệu ứng tương đương một lịch tuần tự | Không tự retry transaction bị abort; không rollback email/API đã gửi |
| Optimistic locking | Phát hiện ghi đè lên phiên bản cũ | Không tự bảo vệ mọi invariant nhiều hàng |
| UNIQUE / CHECK / FK | Bảo vệ ràng buộc dữ liệu rõ ràng | Không tự thực thi toàn bộ chính sách Domain |

Mức cô lập và anomaly chính xác phụ thuộc database engine. PostgreSQL có cơ chế MVCC/locking/Serializable Snapshot Isolation riêng; không nên suy quy tắc của engine này cho SQLite, MySQL hoặc SQL Server mà không kiểm chứng.

## 11. Deadlock, serialization failure và retry

Khi nhiều transaction lock các hàng theo thứ tự khác nhau, database có thể phát hiện **deadlock** và hủy một transaction. Ở isolation mạnh hơn, database cũng có thể buộc transaction **serialization failure** để bảo vệ nhất quán.

Trong Prisma với một số connector/cấu hình, lỗi xung đột ghi hoặc deadlock có thể được báo bằng mã **P2034**. Đây là chi tiết của adapter, không nên truyền nguyên mã Prisma vào Domain.

### 11.1. Nguyên tắc retry an toàn

1. **Chỉ retry loại lỗi được xác định retryable**, không retry mọi exception.
2. **Retry toàn bộ transaction** từ đầu, không chỉ câu SQL cuối nếu các bước đọc/ra quyết định phụ thuộc snapshot trước đó.
3. **Giới hạn số lần thử**, dùng backoff/jitter và timeout phù hợp.
4. **Không thực hiện tác dụng phụ ngoài database trước commit** nếu dự định retry.
5. Với business key/idempotency key, phải đảm bảo replay không tạo thêm hiệu ứng.
6. Nếu kết quả commit **không rõ** vì mất kết nối, phải truy vấn/đối soát trước khi thử lại không điều kiện.

### 11.2. Pseudocode cho retry theo contract

~~~ts
async function retryTransaction<T>(
  operation: () => Promise<T>,
  isRetryable: (error: unknown) => boolean,
  pause: (ms: number) => Promise<void>,
): Promise<T> {
  const delays = [0, 20, 60, 140];
  for (let attempt = 0; attempt < delays.length; attempt += 1) {
    if (attempt > 0) await pause(delays[attempt]);
    try {
      return await operation();
    } catch (error) {
      if (!isRetryable(error) || attempt === delays.length - 1) {
        throw error;
      }
    }
  }
  throw new Error("UNREACHABLE");
}
~~~

Đây chỉ là khung minh họa. Production nên có jitter, tracing, retry budget, cancellation và tách lỗi **transaction đã rollback chắc chắn** khỏi **commit outcome không xác định**. Nếu dùng idempotency key do client gửi, phải ràng buộc key với actor/tenant/payload, không cho một actor đọc kết quả của actor khác.

## 12. Transactional outbox: bảo vệ ghi DB, không hứa exactly-once delivery

Một outbox event được ghi trong cùng transaction với Enrollment và cập nhật seat. Vì vậy khi transaction rollback, **outbox không tồn tại**; khi commit, **outbox tồn tại** cùng dữ liệu nghiệp vụ.

~~~mermaid
sequenceDiagram
  participant U as RegisterLearner
  participant T as RegistrationTransaction
  participant DB as Database
  participant W as Outbox Worker
  participant Q as Queue / Notification
  U->>T: registerAtomically
  T->>DB: BEGIN + Enrollment + Seat + Outbox
  T->>DB: COMMIT
  DB-->>T: committed
  T-->>U: CREATED
  W->>DB: đọc event chưa published
  W->>Q: publish(eventId, payload)
  Q-->>W: acknowledge
  W->>DB: đánh dấu đã publish
~~~

**Một điểm khó:** worker có thể publish thành công rồi sập trước khi đánh dấu publishedAt. Khi khởi động lại, worker sẽ gửi event lần nữa. Vì thế outbox thường đi với **at-least-once delivery** và **consumer idempotency**, không thể tuyên bố exactly-once end-to-end chỉ vì bản ghi outbox là unique.

### 12.1. Các test bổ sung cho outbox

| Tình huống | Kết quả cần kiểm chứng |
| --- | --- |
| Transaction rollback ở AFTER_OUTBOX_INSERT | Enrollment, seat và outbox đều trở về trạng thái cũ |
| Commit thành công nhưng queue không khả dụng | Outbox vẫn tồn tại, chưa marked published |
| Worker publish rồi dừng trước khi mark | Retry có thể gửi lặp, consumer xử lý event ID an toàn |
| Hai worker cùng lấy một outbox row | Cơ chế claim/lock tránh xử lý đồng thời không cần thiết |
| Một event được giao lại | Consumer không thực hiện side effect nghiệp vụ lần thứ hai |

**Không gửi notification trong callback transaction.** Test cần tách rõ **durability của outbox trong database** với **delivery semantics của queue/provider**.

## 13. Sự cố sau COMMIT: kết quả chưa biết khác với rollback

Một failure injection bên trong callback cho phép kiểm tra **exception trước COMMIT**. Nhưng lỗi mạng cũng có thể xuất hiện **sau khi database đã commit mà client chưa nhận ACK**.

~~~text
Ứng dụng                   Database
   |--- COMMIT ----------->|
   |                       | COMMITTED
   |<--- kết nối mất -------X
   |
   | Không biết chắc lệnh COMMIT đã có hiệu lực hay chưa.
~~~

Không thể kết luận “giao dịch đã rollback” chỉ vì ứng dụng nhận timeout hoặc connection error.

**Chiến lược đúng:**

- Có một khóa nghiệp vụ hoặc idempotency key bền vững để tra cứu kết quả.
- Sau sự cố mơ hồ, kiểm tra Enrollment theo tenant/learner/course và event tương ứng.
- Nếu đã tồn tại và hợp đồng khớp, trả kết quả đã tạo mà không trừ chỗ lại.
- Nếu không có dữ liệu, mới cân nhắc thực hiện lại toàn bộ thao tác theo chính sách.
- Nếu dữ liệu đang ở trạng thái chuyển tiếp hoặc DB chưa khả dụng, trả trạng thái **chưa xác định/retryable** thay vì giả mạo thành công hoặc thất bại chắc chắn.

**Đừng tự giả lập mất ACK bằng cách ném lỗi ngay trước COMMIT rồi kết luận đã kiểm tra được tình huống này.** Đó vẫn chỉ là một lỗi trước commit. Muốn kiểm tra ambiguous commit phải có fault injection/chaos setup ở tầng kết nối phù hợp, kết hợp truy vấn đối soát kết quả sau khi kết nối được khôi phục.

## 14. Thiết kế test suite theo tầng

| Loại test | Chứng minh được | Không chứng minh được |
| --- | --- | --- |
| **Domain unit test** | Quy tắc OPEN, có chỗ, trạng thái hợp lệ | DB rollback/locking thực tế |
| **Application unit test** | Thứ tự gọi port, không ghi khi policy từ chối | Atomicity giữa nhiều bảng |
| **Adapter contract test** | Implementation đáp ứng hợp đồng port trên môi trường thử | Mọi sự cố production ngoài mô hình thử |
| **DB integration test** | Constraint, rollback, concurrency, conditional update, isolation của engine đang chạy | Delivery của email/provider khác |
| **Outbox/worker integration test** | Retry, lock, at-least-once và dedupe theo thiết kế | Exactly-once end-to-end nếu downstream không hỗ trợ |
| **End-to-end/chaos test** | Hành vi xuyên service khi timeout, restart, mất mạng | Chứng minh toán học mọi lịch interleaving |
| **Architecture test** | Dependency Rule không bị import ngược | Tính đúng của DB transaction |

### 14.1. Unit test Application: không gọi transaction khi Domain từ chối

~~~ts
import { it, expect } from "vitest";
import { RegisterLearner } from "../src/application/register-learner";
import { RegistrationPolicy } from
  "../src/domain/registration-policy";

it("khóa CLOSED không kích hoạt port ghi", async () => {
  let transactions = 0;
  const useCase = new RegisterLearner(
    {
      findForTenant: async () => ({
        id: "course-1",
        tenantId: "tenant-1",
        status: "CLOSED",
        availableSeats: 5,
      }),
    },
    {
      registerAtomically: async () => {
        transactions += 1;
        throw new Error("SHOULD_NOT_CALL_TRANSACTION");
      },
    },
    { nextId: () => "enrollment-1" },
    new RegistrationPolicy(),
  );

  await expect(useCase.execute({
    tenantId: "tenant-1",
    learnerId: "learner-1",
    courseId: "course-1",
  })).rejects.toThrow("COURSE_CLOSED");
  expect(transactions).toBe(0);
});
~~~

Unit test này kiểm tra policy và orchestration. Việc fake không bị gọi **không chứng minh** một transaction database thật sẽ rollback đúng khi gặp constraint violation.

### 14.2. Test SQL/DB constraints độc lập với adapter

Khi có quyền thao tác trên test database, dùng các câu lệnh có chủ đích để thử:

~~~sql
-- Trong môi trường test: phải thất bại vì số chỗ âm.
UPDATE courses
SET available_seats = -1
WHERE id = :course_id AND tenant_id = :tenant_id;

-- Thử tạo Enrollment thứ hai với cùng tenant/learner/course,
-- nhưng một ID kỹ thuật khác: unique constraint phải từ chối.

-- Thử trỏ Enrollment sang Course thuộc tenant khác:
-- composite foreign key phải từ chối.
~~~

**Lưu ý:** SQL ví dụ dùng tên cột snake_case, còn Prisma model ở mục 5 dùng camelCase nếu chưa cấu hình ánh xạ tên. Khi triển khai, migration và truy vấn test phải cùng dùng tên vật lý thực tế. Test phải rollback hoặc chạy trên dữ liệu cô lập, không để các thao tác cố tình vi phạm làm hỏng dữ liệu test của ca khác.

### 14.3. Kiểm tra kiến trúc

~~~text
domain/*              KHÔNG import prisma, HTTP adapter, DB transaction
application/*         KHÔNG import PrismaClient, TransactionClient
adapters/db/*         CÓ THỂ import application ports và Prisma
bootstrap/*           CÓ THỂ lắp các implementation cụ thể
tests/integration/*   CÓ THỂ dùng Prisma/SQL để xác minh trạng thái DB
~~~

Có thể dùng import restrictions, dependency-cruiser hoặc kiểm tra kiến trúc trong CI. Một Use Case có test đúng nhưng trực tiếp import Prisma vẫn có thể vi phạm Dependency Rule.

## 15. Những lỗi thiết kế và kiểm thử thường gặp

| Sai lầm | Vì sao test có thể pass giả | Cách sửa |
| --- | --- | --- |
| Chỉ test response CREATED | Không kiểm tra chỗ/outbox sau commit | Assert toàn bộ invariant database |
| Mock transaction bằng object thuần rồi khẳng định đã rollback | Fake không có ACID/row locks | DB integration test trên engine thật |
| Chạy hai promise nhưng không đồng bộ interleaving | Hai thao tác có thể thực sự chạy nối tiếp | Test lặp và fault/barrier hợp lý |
| Đặt barrier bên trong transaction đang giữ lock xung đột | Hai task không thể cùng tới barrier | Barrier trước transaction hoặc lock-aware harness |
| SELECT thấy còn chỗ rồi INSERT | Snapshot có thể lỗi thời | Conditional update trong transaction |
| Đếm Enrollment trùng chỉ bằng logic ứng dụng | Race làm hai INSERT đều đi qua | Unique constraint ở DB |
| Bất kỳ lỗi P2002 nào cũng là đăng ký trùng | Có thể là trùng UUID kỹ thuật hoặc eventKey | Nhận diện đúng business constraint |
| Retry mọi exception | Có thể lặp vô hạn hoặc thực hiện side effect nhiều lần | Chỉ retry lỗi xác định, bounded budget |
| Timeout sau COMMIT bị coi là rollback | DB có thể đã commit | Reconcile theo business/idempotency key |
| Gọi email API trong DB transaction | Email không rollback cùng DB | Transactional outbox |
| Test trên SQLite rồi khẳng định PostgreSQL đúng | Isolation/locking/constraint khác nhau | Tích hợp trên DB engine đích |
| Dùng chung fixture/cùng course cho test chạy song song | Test ảnh hưởng lẫn nhau | Namespace/ID riêng, cleanup an toàn |

## 16. Một ma trận kiểm thử tối thiểu cho chức năng ghi danh

| ID | Điều kiện kiểm thử | Kết quả use case/adapter | Trạng thái DB phải đúng |
| --- | --- | --- | --- |
| T01 | Một học viên, còn chỗ | CREATED | 1 Enrollment, -1 seat, 1 outbox |
| T02 | Cùng học viên gọi lại | ALREADY_ENROLLED | Không thay đổi thêm |
| T03 | Hai request cùng học viên | Một CREATED, một ALREADY_ENROLLED theo contract | Chỉ 1 Enrollment và 1 outbox |
| T04 | Hai học viên tranh chỗ cuối | Chỉ một tạo mới | availableSeats = 0, không âm |
| T05 | Course CLOSED | COURSE_CLOSED hoặc lỗi nhất quán đã chuẩn hóa | Không thêm dữ liệu |
| T06 | availableSeats = 0 | NO_SEATS | Không thêm dữ liệu |
| T07 | Lỗi sau INSERT Enrollment | Exception test | Rollback Enrollment/seat/outbox |
| T08 | Lỗi sau giảm seat | Exception test | Rollback cả 2 thao tác |
| T09 | Lỗi sau INSERT outbox | Exception test | Rollback cả 3 thao tác |
| T10 | Trùng khóa kỹ thuật không phải business key | Lỗi hạ tầng phù hợp | Không diễn giải ALREADY_ENROLLED |
| T11 | Xung đột optimistic version | ENROLLMENT_CONFLICT hoặc lỗi có nghĩa | Không lost update |
| T12 | Vi phạm check/foreign key | DB từ chối | Constraint bảo vệ dữ liệu |
| T13 | Deadlock/serialization failure | Retry có giới hạn hoặc lỗi chuẩn hóa | Không tạo side effect trùng |
| T14 | Mất kết nối sau COMMIT | Kết quả ban đầu có thể chưa rõ | Reconcile, không tạo thêm đăng ký |
| T15 | Worker gửi outbox rồi crash | Event có thể được phát lại | Consumer idempotent |

Các ca T11–T15 là những **kịch bản nâng cao** có thể cần harness riêng và hợp đồng bổ sung; đừng giả định adapter mẫu ở mục 6 tự hiện thực toàn bộ retry/đối soát. Hãy ghi rõ ca nào đã tự động hóa được, ca nào cần test integration/chaos ở môi trường thích hợp.

## 17. Checklist review transaction và test

- [ ] Mỗi invariant có biểu thức đo được và test assert **trạng thái cuối**, không chỉ exception.
- [ ] Xác định rõ ranh giới COMMIT/ROLLBACK và dữ liệu nào cùng transaction.
- [ ] Application sở hữu port nói về **ngữ nghĩa nguyên tử**; Domain không import ORM transaction.
- [ ] Database có unique/check/foreign-key constraints thực tế, không chỉ validation code.
- [ ] Điều kiện về số chỗ được kiểm tra ngay trong thao tác cập nhật nguyên tử.
- [ ] Có test lỗi ở các checkpoint trước COMMIT và đối chiếu cả Enrollment, seat, outbox.
- [ ] Có test concurrency cho **cùng học viên** và **hai học viên tranh chỗ cuối**.
- [ ] Có optimistic version hoặc cơ chế tương đương khi cần chống lost update.
- [ ] Isolation và retry policy được chọn theo invariant và engine, không mặc định mọi DB như nhau.
- [ ] Không có lời gọi email/payment/queue không thể rollback bên trong DB transaction.
- [ ] Outbox được ghi cùng transaction; consumer có dedupe khi có khả năng phát lại.
- [ ] Phân biệt failure trước COMMIT với **unknown commit outcome** do mất ACK.
- [ ] Test được cô lập, có timeout, không dùng dữ liệu production và không gây xóa nhầm dữ liệu test khác.
- [ ] CI chạy integration test trên database engine đích và kiểm tra migration/constraint.
- [ ] Import graph vẫn tuân thủ Dependency Rule.

## 18. Bài tập thực hành

Một hệ thống đang xử lý đăng ký bằng cách:

~~~ts
// Ví dụ SAI: race condition và partial write.
const course = await db.course.findUnique({ where: { id: courseId } });
if (course.availableSeats > 0) {
  await db.enrollment.create({ data: enrollmentData });
  await db.course.update({
    where: { id: courseId },
    data: { availableSeats: course.availableSeats - 1 },
  });
  await emailApi.sendConfirmation(email);
}
~~~

**Yêu cầu:**

1. Viết ít nhất **năm invariant** cho Enrollment, số chỗ và thông báo.
2. Chỉ ra **ba điểm** có thể khiến dữ liệu không nhất quán khi ghi thất bại hoặc hai request chạy đồng thời.
3. Thiết kế RegistrationTransaction port ở Application, không để Use Case import Prisma.TransactionClient.
4. Viết transaction adapter sử dụng unique constraint và UPDATE có điều kiện số chỗ; thêm outbox.
5. Thiết kế các fault injection checkpoints, mô tả chính xác trạng thái sau mỗi lỗi và viết test rollback bằng DB thật.
6. Viết hai concurrent integration tests: cùng học viên gọi hai lần; hai học viên tranh chỗ cuối.
7. Chứng minh bằng ví dụ vì sao một SELECT kiểm tra trước khi INSERT chưa đủ để ngăn đăng ký trùng.
8. Đề xuất optimistic version để tránh lost update khi nhiều tác nhân cùng cập nhật Enrollment.
9. Mô tả một trường hợp write skew và chọn một cơ chế bảo vệ phù hợp.
10. Giải thích khác biệt giữa exception trước COMMIT và timeout sau khi DB đã commit; nêu cách reconciliation theo khóa nghiệp vụ.
11. Viết test worker outbox dừng sau publish nhưng trước mark, và xác nhận xử lý replay không gây hiệu ứng trùng.
12. Phân loại mỗi test thuộc unit, contract, database integration hay chaos/E2E; chỉ ra mỗi loại thực sự chứng minh được gì.

**Gợi ý tự đánh giá:** nếu có lỗi ở bước thứ ba, database không còn một nửa kết quả. Nếu có hai request đồng thời, số chỗ không âm và không có đăng ký trùng. Nếu commit có thể đã hoàn tất nhưng client mất ACK, hệ thống có thể tìm lại kết quả thay vì ghi tiếp không kiểm soát. Nếu worker outbox phát lại event, consumer không thực thi side effect nghiệp vụ lần thứ hai.

## 19. Tổng kết

Kiểm thử transaction trong Clean Architecture phải bắt đầu từ **invariant có thể đo**, sau đó chứng minh bằng dữ liệu thật rằng các thao tác trong một transaction **cùng commit hoặc cùng rollback**. Cần thử lỗi tại nhiều checkpoint và concurrency trên những nguồn lực khác nhau: trùng khóa nghiệp vụ, tranh chỗ cuối, cập nhật phiên bản cũ, write skew và tình huống kết quả COMMIT không chắc chắn.

**Dependency Rule** giúp Domain giữ quy tắc, Use Case giữ hợp đồng nguyên tử, còn adapter/database chịu trách nhiệm constraint, locking, isolation và retry ở mức kỹ thuật. Đối với tác dụng phụ ngoài database, transactional outbox cùng dedupe/đối soát giúp đạt tính nhất quán thực tế; một transaction SQL đơn lẻ không thể rollback email hoặc payment đã được gửi. Khi unit test, integration test, concurrency test và failure injection được sử dụng đúng mục đích, hệ thống có thể thay đổi hạ tầng mà vẫn giữ cam kết dữ liệu nghiệp vụ.
