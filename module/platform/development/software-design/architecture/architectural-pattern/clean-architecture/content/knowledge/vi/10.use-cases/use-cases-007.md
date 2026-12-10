# Quản lý thất bại từng bước và tránh tạo hiệu ứng phụ trước khi kiểm tra điều kiện

Một Use Case trong Clean Architecture không chỉ mô tả **đường đi thành công**. Nó còn phải xác định: **mỗi bước có thể thất bại thế nào, khi nào được phép thay đổi trạng thái, và hệ thống phải làm gì nếu tác dụng phụ đã xảy ra nhưng bước sau thất bại**.

Đặc biệt nguy hiểm là trình tự *“ghi dữ liệu hoặc gọi hệ thống ngoài trước, sau đó mới kiểm tra yêu cầu có hợp lệ không”*. Trình tự này có thể tạo đơn hàng không đủ điều kiện, trừ tiền rồi báo lỗi, gửi thông báo ghi danh cho học viên chưa được chấp nhận hoặc làm thay đổi tài nguyên mà người dùng không có quyền sửa.

Bài thuộc chương **Use case** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module tập trung ứng dụng Clean Architecture: đặt Entity và Use Case ở phía chính sách, tách giao diện/cơ sở dữ liệu/framework bằng **Dependency Rule**, thiết kế boundary, adapter, composition root và kiểm thử phụ thuộc để thay đổi hệ thống an toàn hơn.

**Thông điệp chính:** hãy **kiểm tra sớm những điều kiện có thể kiểm tra mà chưa tạo tác dụng phụ**, tổ chức bước ghi thành một ranh giới nhất quán, và thiết kế tường minh cách xử lý lỗi **trước**, **trong** và **sau** ranh giới đó. Kiểm tra sớm **không thay thế** kiểm tra nguyên tử khi ghi và **không bảo đảm** mọi thất bại đều có thể rollback.

## 1. Phân biệt kiểm tra, đọc dữ liệu và hiệu ứng phụ

**Hiệu ứng phụ (side effect)** là sự thay đổi có thể quan sát được bên ngoài kết quả trả về của hàm, đặc biệt là thay đổi trạng thái tồn tại qua các lần gọi.

| Hoạt động | Vai trò | Ví dụ | Cần lưu ý |
| --- | --- | --- | --- |
| **Kiểm tra thuần** | Xác định điều kiện từ dữ liệu đã có | Mã học viên rỗng? Course đã đóng? | Nên làm trước tác dụng phụ nếu đủ dữ liệu |
| **Đọc ngoài hệ thống** | Nạp dữ liệu cho quyết định | Gọi repository tìm Learner, Course | Có I/O, có thể timeout; thường chưa thay đổi nghiệp vụ |
| **Ghi bền vững** | Thay đổi dữ liệu hoặc trạng thái | Tạo Enrollment, giảm số ghế còn lại | Cần transaction/constraint và xử lý tranh chấp |
| **Gọi dịch vụ có tác dụng phụ** | Thay đổi ở hệ thống khác | Trừ tiền, cấp quyền học, gửi email | Khó hoặc không thể rollback cùng transaction DB |
| **Phát sự kiện/thông báo** | Thông báo cho các hệ thống khác | Publish message, gửi mail ghi danh | Có thể gửi trùng, thất lạc hoặc đến sai thứ tự |

Ngay cả thao tác đọc cũng có thể phát log, tăng metric hoặc tương tác với cache. Trong bài này, “tránh hiệu ứng phụ trước kiểm tra” chủ yếu nói đến **hiệu ứng nghiệp vụ có thể thay đổi kết quả của người dùng**, không có nghĩa mọi thao tác I/O đều bị cấm trước khi xác thực.

Ví dụ lỗi thường thấy:

~~~typescript
// PHẢN VÍ DỤ: lưu trước rồi mới kiểm tra quyền và điều kiện.
async function enrollBadly(input: EnrollInput) {
  await enrollmentRepository.insert(input.learnerId, input.courseId);
  await notificationSender.sendEnrolled(input.learnerId, input.courseId);

  const course = await courseRepository.findById(input.courseId);
  if (!course || !course.enrollmentOpen) {
    throw new Error("COURSE_CLOSED");
  }

  if (input.actorId !== input.learnerId) {
    throw new Error("FORBIDDEN");
  }
}
~~~

Nếu khóa học đóng hoặc actor không được phép, request vẫn đã ghi danh và gửi thông báo. Ném exception **không tự động hoàn tác** hai thao tác đã xảy ra.

Một nguyên tắc làm việc dễ nhớ là: **Validate → Load → Decide → Commit → Notify**, nhưng cần hiểu đây là thứ tự khái niệm, không phải một pipeline cứng cho mọi Use Case. Một số điều kiện phải kiểm tra lại *trong transaction*, và việc thông báo thường nên tách sang worker sau commit.

## 2. Thiết kế cả đường thất bại trước khi triển khai happy path

Trước khi viết `execute()`, liệt kê các điều kiện và tác động nếu thất bại. Ví dụ mục tiêu **“Học viên tự ghi danh vào khóa học”**:

1. Input phải có `requestId`, mã học viên, mã khóa học và danh tính đã xác thực.
2. Actor chỉ được tự ghi danh cho chính mình (quy tắc minh họa của Use Case này).
3. Học viên phải tồn tại và không bị đình chỉ.
4. Khóa học phải tồn tại và đang mở ghi danh.
5. Khi ghi, không được tạo trùng ghi danh; nếu khóa học đã hết chỗ hoặc đóng giữa chừng thì phải từ chối.
6. Khi ghi danh thành công, cần lưu một yêu cầu gửi thông báo xác nhận.
7. Nếu response thất lạc hoặc request được gửi lại, **không tạo hai ghi danh hoặc hai hiệu ứng không mong muốn**.

### Ma trận thất bại

| Bước | Thất bại có thể xảy ra | Đã có hiệu ứng nghiệp vụ chưa? | Cách xử lý chủ đạo |
| --- | --- | --- | --- |
| Kiểm tra input | ID thiếu/rỗng | Chưa | Trả `INVALID_INPUT`, không gọi port ghi |
| Kiểm tra quyền | Actor không được tự ghi danh thay người khác | Chưa | Trả `FORBIDDEN`, không ghi |
| Tìm Learner/Course | Không tồn tại | Chưa | Trả `LEARNER_NOT_FOUND` / `COURSE_NOT_FOUND` |
| Đánh giá miền | Học viên bị đình chỉ, khóa học đóng | Chưa | Trả lý do từ chối có nghĩa |
| Commit ghi danh | Trùng, hết chỗ, trạng thái thay đổi | Có thể có tác động **bên trong transaction** | Adapter bảo đảm commit nguyên tử hoặc không commit |
| Kết nối mất khi commit | Không biết transaction đã commit chưa | **Không xác định** | Tra trạng thái bằng request ID; retry an toàn theo idempotency |
| Gửi thông báo | Email provider lỗi | Ghi danh có thể đã thành công | Outbox + retry độc lập, không tự rollback Enrollment |

Điểm mấu chốt là phân biệt rõ **“thất bại trước commit”**, **“thất bại khi commit”**, và **“thất bại sau commit”**. Ba nhóm này không thể xử lý bằng một lệnh `catch (error) { return failed; }` chung.

## 3. Sắp xếp Use Case để kiểm tra sớm

~~~mermaid
flowchart TD
    IN["EnrollCommand"] --> V{"Input hợp lệ?"}
    V -- "Không" --> E1["INVALID_INPUT"]
    V -- "Có" --> AUTH{"Actor có quyền?"}
    AUTH -- "Không" --> E2["FORBIDDEN"]
    AUTH -- "Có" --> LOAD["Đọc Learner và Course"]
    LOAD --> FOUND{"Đều tồn tại?"}
    FOUND -- "Không" --> E3["NOT_FOUND"]
    FOUND -- "Có" --> DOMAIN["Policy miền: đủ điều kiện?"]
    DOMAIN -- "Không" --> E4["Lý do từ chối"]
    DOMAIN -- "Có" --> COMMIT["Commit đăng ký và outbox<br/>nguyên tử qua port"]
    COMMIT --> DB{"Kết quả commit?"}
    DB -- "Đã ghi" --> OK["ENROLLED / replayed"]
    DB -- "Xung đột / hết chỗ" --> E5["REJECTED"]
    DB -- "Không rõ đã commit" --> UNKNOWN["Tra cứu / retry cùng request ID"]
~~~

Thứ tự có ý nghĩa:

- Điều kiện **không cần I/O** được xử lý trước để giảm lãng phí và giảm rủi ro.
- Sau khi nạp dữ liệu, gọi **Entity/domain policy** để xác định điều kiện nghiệp vụ.
- Chỉ khi các điều kiện sơ bộ đạt, Use Case mới yêu cầu port **tạo thay đổi bền vững**.
- Các điều kiện có nguy cơ thay đổi đồng thời phải được adapter hoặc transaction **kiểm tra lại ngay tại thời điểm ghi**, không chỉ dựa trên snapshot cũ.

Với Use Case đặc biệt, có thể cần đọc một lượng dữ liệu trước khi quyết định quyền (ví dụ quyền thuộc một tài nguyên cụ thể). Nhưng không nên tạo ghi dữ liệu chỉ để “xem thử có quyền hay không”, trừ khi đó là một quy trình nghiệp vụ riêng được thiết kế có chủ đích.

## 4. Phân chia rõ trách nhiệm Entity, Use Case và adapter

| Nơi đặt | Nên quyết định | Không nên làm |
| --- | --- | --- |
| **Entity / Domain Service** | Quy tắc ghi danh dựa trên trạng thái Learner/Course; bất biến miền | Mở DB connection, trả HTTP status, biết ORM |
| **Use Case** | Thứ tự kiểm tra, quyền thực hiện mục tiêu, lúc nào yêu cầu commit, kết quả ứng dụng | Viết SQL trực tiếp, khởi tạo mail client, trả `Express.Response` |
| **Output port** | Hợp đồng về khả năng cần từ ngoài, gồm ý nghĩa kết quả và bảo đảm | Mang kiểu `Prisma.TransactionClient` hoặc SDK response |
| **Persistence adapter** | Transaction, uniqueness, concurrency, atomic write, mapping | Tự ý thay đổi ý nghĩa nghiệp vụ của kết quả port |
| **Notification worker/adapter** | Lấy outbox event, gửi và retry an toàn | Quyết định học viên có đủ điều kiện ghi danh |
| **HTTP/Message adapter** | Parse, xác thực danh tính, chuyển input/output, ánh xạ lỗi | Bỏ qua Use Case để sửa bảng đăng ký |

Theo **Dependency Rule**, mã Entity/Use Case chỉ biết các hợp đồng của phía trong; adapter phía ngoài phụ thuộc vào hợp đồng đó. Việc một Use Case gọi port có implementation ở database **không có nghĩa mã nguồn Use Case phụ thuộc vào database**.

## 5. Entity và chính sách miền trước khi tạo hiệu ứng

Ví dụ TypeScript dưới đây cố ý giữ Entity đơn giản để nhấn mạnh kiểm tra nghiệp vụ không cần I/O.

~~~typescript
// domain/EnrollmentEligibility.ts
export class Learner {
  constructor(
    readonly id: string,
    private readonly active: boolean
  ) {}

  isActive(): boolean {
    return this.active;
  }
}

export class Course {
  constructor(
    readonly id: string,
    private readonly enrollmentOpen: boolean
  ) {}

  isEnrollmentOpen(): boolean {
    return this.enrollmentOpen;
  }
}

export type EligibilityDecision =
  | Readonly<{ kind: "ALLOWED" }>
  | Readonly<{
      kind: "DENIED";
      reason: "LEARNER_SUSPENDED" | "COURSE_CLOSED";
    }>;

export class EnrollmentEligibilityPolicy {
  assess(learner: Learner, course: Course): EligibilityDecision {
    if (!learner.isActive()) {
      return { kind: "DENIED", reason: "LEARNER_SUSPENDED" };
    }
    if (!course.isEnrollmentOpen()) {
      return { kind: "DENIED", reason: "COURSE_CLOSED" };
    }
    return { kind: "ALLOWED" };
  }
}
~~~

`Learner` và `Course` bảo vệ cách truy cập trạng thái của chúng. Policy nhận hai Entity và trả một **quyết định thuần**, không gửi mail, không ghi DB, không có HTTP status. Nếu điều kiện riêng của Course phức tạp hơn, hãy đặt hành vi thích hợp trong chính Course; không cần chuyển mọi `if` của Entity ra policy.

**Giới hạn:** kết quả `ALLOWED` chỉ đúng cho **snapshot đã đọc**. Nếu ngay sau đó người khác đóng khóa học, bước ghi vẫn phải phát hiện. Đây là lý do cần ranh giới commit có bảo đảm được phát biểu rõ.

## 6. Thiết kế hợp đồng lỗi và commit theo nhu cầu Use Case

Use Case cần phân biệt một số loại kết quả, nhưng không cần biết database dùng PostgreSQL, MongoDB hay in-memory store.

~~~typescript
// application/EnrollLearner.ts
import {
  Learner, Course, EnrollmentEligibilityPolicy
} from "../domain/EnrollmentEligibility";

export type EnrollCommand = Readonly<{
  requestId: string;
  actorId: string;
  learnerId: string;
  courseId: string;
}>;

export interface LearnerReader {
  findById(id: string): Promise<Learner | null>;
}

export interface CourseReader {
  findById(id: string): Promise<Course | null>;
}

export type CommitInput = Readonly<{
  requestId: string;
  learnerId: string;
  courseId: string;
}>;

export type CommitRejection =
  | "ALREADY_ENROLLED"
  | "COURSE_FULL"
  | "COURSE_CLOSED"
  | "LEARNER_SUSPENDED"
  | "REQUEST_ID_CONFLICT";

export type CommitOutcome =
  | Readonly<{
      kind: "COMMITTED";
      enrollmentId: string;
      replayed: boolean;
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: CommitRejection;
    }>;

export interface EnrollmentCommitter {
  // Bảo đảm nguyên tử: ghi danh + yêu cầu gửi xác nhận (outbox).
  // Phải tái kiểm tra điều kiện nhất quán khi commit.
  // Cùng requestId và payload: phát lại cùng kết quả, không ghi thêm.
  commitAndQueueConfirmation(input: CommitInput): Promise<CommitOutcome>;
}

export type EnrollRejection =
  | "INVALID_INPUT"
  | "FORBIDDEN"
  | "LEARNER_NOT_FOUND"
  | "COURSE_NOT_FOUND"
  | "LEARNER_SUSPENDED"
  | "COURSE_CLOSED"
  | CommitRejection;

export type EnrollResult =
  | Readonly<{
      kind: "ENROLLED";
      enrollmentId: string;
      replayed: boolean;
    }>
  | Readonly<{
      kind: "REJECTED";
      reason: EnrollRejection;
    }>;

export class EnrollLearner {
  constructor(
    private readonly learners: LearnerReader,
    private readonly courses: CourseReader,
    private readonly committer: EnrollmentCommitter,
    private readonly policy: EnrollmentEligibilityPolicy
  ) {}

  async execute(command: EnrollCommand): Promise<EnrollResult> {
    // 1. Kiểm tra đầu vào trước I/O.
    if (![command.requestId, command.actorId,
           command.learnerId, command.courseId].every(
      value => typeof value === "string" && value.trim().length > 0
    )) {
      return { kind: "REJECTED", reason: "INVALID_INPUT" };
    }

    // 2. Quy tắc ứng dụng ví dụ: chỉ được tự ghi danh.
    // actorId phải do adapter xác thực cung cấp, không tin body của client.
    if (command.actorId !== command.learnerId) {
      return { kind: "REJECTED", reason: "FORBIDDEN" };
    }

    // 3. Đọc dữ liệu, xử lý "not found" trước khi tạo side effect.
    const learner = await this.learners.findById(command.learnerId);
    if (!learner) {
      return { kind: "REJECTED", reason: "LEARNER_NOT_FOUND" };
    }

    const course = await this.courses.findById(command.courseId);
    if (!course) {
      return { kind: "REJECTED", reason: "COURSE_NOT_FOUND" };
    }

    // 4. Domain quyết định dựa trên snapshot.
    const eligibility = this.policy.assess(learner, course);
    if (eligibility.kind === "DENIED") {
      return { kind: "REJECTED", reason: eligibility.reason };
    }

    // 5. Chỉ tại đây bắt đầu thay đổi trạng thái bền vững.
    const outcome = await this.committer.commitAndQueueConfirmation({
      requestId: command.requestId,
      learnerId: learner.id,
      courseId: course.id
    });

    if (outcome.kind === "REJECTED") {
      return { kind: "REJECTED", reason: outcome.reason };
    }

    return {
      kind: "ENROLLED",
      enrollmentId: outcome.enrollmentId,
      replayed: outcome.replayed
    };
  }
}
~~~

Đoạn mã bao gồm **các lỗi dự kiến** dưới dạng kết quả `REJECTED`, không trộn chúng với lỗi kỹ thuật chưa biết trạng thái. Ví dụ, connection timeout trong `commitAndQueueConfirmation()` có thể khiến promise reject; Use Case **không** bắt mọi exception rồi tự kết luận “không đăng ký” hoặc lập tức gửi lại bằng một request ID mới.

Hai giả định quan trọng:

1. `actorId` đến từ **ngữ cảnh đã xác thực** của adapter/middleware. Quy tắc “chỉ tự ghi danh” chỉ đúng với mục tiêu ví dụ; chức năng quản trị viên đăng ký thay cần một Use Case/policy phân quyền khác.
2. Port `EnrollmentCommitter` có một **hợp đồng mạnh hơn câu lệnh insert**: kiểm tra lại điều kiện cần giữ nhất quán, chống trùng, áp dụng idempotency và lưu bản ghi outbox như một đơn vị.

### Vì sao không bắt mọi lỗi trong Use Case?

Một `LEARNER_NOT_FOUND` là kết quả nghiệp vụ có thể dự đoán; trong khi lỗi “mất kết nối sau khi gửi lệnh COMMIT” có trạng thái **không xác định**. Nếu trả cùng một mã `FAILED`, người gọi không biết có nên retry, có cần kiểm tra trạng thái hay phải chờ.

Có thể dùng Result type hoặc typed exception cho lỗi kỹ thuật; quan trọng là **không tuyên bố một tác dụng phụ chưa xảy ra khi chưa có bằng chứng**.

## 7. Lưu nguyên tử và kiểm tra lại tại thời điểm commit

“Đã kiểm tra khóa học mở trước khi ghi” **không đủ** khi nhiều request hoạt động đồng thời.

Ví dụ:

~~~text
T1: Request A đọc Course → OPEN, còn 1 chỗ
T2: Request B đọc Course → OPEN, còn 1 chỗ
T3: A ghi Enrollment
T4: B cũng ghi Enrollment
Kết quả: vượt capacity nếu không có kiểm tra nguyên tử.
~~~

Đây là vấn đề **time-of-check to time-of-use (TOCTOU)**. Việc đưa tất cả kiểm tra vào đầu Use Case giúp tránh ghi sai hiển nhiên, nhưng trạng thái có thể thay đổi trong lúc chờ I/O.

Adapter thực thi `EnrollmentCommitter` cần bảo đảm theo hợp đồng rằng:

- Một học viên không được ghi danh trùng vào cùng khóa học.
- Tại thời điểm ghi, khóa học vẫn mở và còn chỗ.
- Trạng thái học viên còn hợp lệ tại thời điểm cam kết nếu yêu cầu nghiệp vụ đòi tính nhất quán mạnh.
- Dữ liệu ghi danh, idempotency record và outbox event được **commit hoặc rollback cùng nhau** nếu chúng cùng nằm trong một transactional store.

Thuật toán adapter dưới đây là **pseudocode**, không phải đoạn có thể chạy độc lập:

~~~text
commitAndQueueConfirmation(request):
  BEGIN TRANSACTION

  previous = loadIdempotencyResultForUpdate(request.requestId)
  if previous exists:
      if previous.requestPayload != request.payload:
          ROLLBACK; return REQUEST_ID_CONFLICT
      COMMIT; return previous.result with replayed=true

  learner = loadLearnerForUpdate(request.learnerId)
  course  = loadCourseForUpdate(request.courseId)

  if learner is suspended: ROLLBACK; return LEARNER_SUSPENDED
  if course is closed:     ROLLBACK; return COURSE_CLOSED
  if no capacity:         ROLLBACK; return COURSE_FULL
  if enrollment exists:   ROLLBACK; return ALREADY_ENROLLED

  insert Enrollment (with unique learnerId+courseId)
  reserve one seat atomically / update enrollment count
  insert OutboxEvent("EnrollmentConfirmed", enrollmentId)
  insert IdempotencyResult(requestId, requestPayload, COMMITTED, enrollmentId)

  COMMIT
  return COMMITTED with replayed=false
~~~

**Lưu ý triển khai:** cơ sở dữ liệu phải có khóa/constraint hoặc kỹ thuật concurrent write phù hợp. Đọc `enrollment exists` rồi insert trong một transaction chưa chắc đủ nếu không khóa đúng phạm vi hoặc dùng unique index. Kiểm tra capacity cần được bảo vệ bằng lock, conditional update, optimistic version hoặc cơ chế tương đương.

Nếu một request bị từ chối trong transaction, không được tạo Enrollment hay outbox event rồi mới rollback không rõ ràng. Các lỗi kỳ vọng có thể được biểu diễn bằng outcome của port, nhưng lỗi kết nối, deadlock hoặc lost response cần cơ chế retry/reconciliation có giới hạn và kiểm soát idempotency.

## 8. Idempotency: cùng mục tiêu không được tạo thêm tác dụng phụ

HTTP client có thể gửi lại request vì timeout hoặc mạng chập chờn. Người dùng cũng có thể nhấn nút nhiều lần. Trong hệ thống phân tán, một lệnh đã commit nhưng response thất lạc là trường hợp bình thường cần thiết kế.

**Idempotency** nghĩa là thực hiện lại cùng một yêu cầu hợp lệ không tạo thêm hiệu ứng không mong muốn so với thực hiện một lần.

Với Use Case ghi danh:

- `requestId` được giữ **giống nhau** cho cùng một ý định ghi danh khi retry.
- Kết quả của request được lưu cùng định danh và thông tin quan trọng của payload.
- Gặp lại cùng request ID **và cùng nội dung**, trả kết quả đã ghi với `replayed: true`.
- Gặp lại cùng request ID **nhưng khác nội dung**, trả `REQUEST_ID_CONFLICT`, không tự dùng request ID cho một thao tác khác.
- Có unique constraint nghiệp vụ `(learnerId, courseId)` riêng để ngăn hai request ID khác nhau tạo cùng một lượt ghi danh.

**Không nhầm idempotency key với business key.** Request ID xác định **lần yêu cầu/ý định**, còn cặp Learner/Course thể hiện **tính duy nhất của ghi danh**. Cần cả hai nếu muốn vừa chống double-click vừa xử lý an toàn các retry sau timeout.

Nếu hệ thống phải nhớ cả những kết quả bị từ chối hoặc trạng thái đang xử lý, phải thiết kế vòng đời của idempotency record rõ ràng: thời gian lưu, quyền sở hữu theo actor, xung đột payload, bảo vệ thông tin nhạy cảm và cách xử lý khi một request đang thực thi.

### Khi không biết commit đã thành công chưa

~~~mermaid
sequenceDiagram
    participant Client as Client
    participant API as HTTP Adapter
    participant U as EnrollLearner
    participant DB as Committer/DB
    Client->>API: Enroll(requestId=R1)
    API->>U: execute(command)
    U->>DB: commitAndQueueConfirmation(R1)
    DB->>DB: COMMIT enrollment + outbox + R1
    Note over API,DB: Mất kết nối hoặc response sau commit
    Client->>API: Retry với cùng R1
    API->>U: execute(command, R1)
    U->>DB: commitAndQueueConfirmation(R1)
    DB-->>U: COMMITTED, replayed=true
    U-->>API: ENROLLED
    API-->>Client: Kết quả ban đầu được tái sử dụng
~~~

Sơ đồ giả định điều kiện trước ghi vẫn đạt trong lần retry. **Có một trường hợp tinh tế:** nếu điều kiện thay đổi sau lần commit đầu (ví dụ Course vừa đóng), Use Case ở mã minh họa có thể từ chối **trước khi tra idempotency record** dù yêu cầu đầu đã thành công.

Do đó, trong hệ thống cần replay chuẩn xác, phải **tra cứu kết quả theo request ID ở đầu Use Case hoặc qua port có hợp đồng tra cứu trước khi đánh giá lại điều kiện**. Thiết kế chính xác hơn có thể mở đầu bằng `EnrollmentRequestStore.findOutcome(requestId, actorId, payloadFingerprint)`, trả lại kết quả cũ nếu đã terminal; nếu chưa có thì mới chạy kiểm tra. Cơ chế này phải chống đọc dữ liệu giữa chừng và chịu trách nhiệm kiểm tra payload/actor.

Bản `EnrollLearner` ở mục 6 là **mã nền để giải thích thứ tự kiểm tra và commit**, chưa bao gồm nhánh replay trước validation miền. Không nên triển khai idempotency production chỉ bằng cách copy nguyên mã đó.

## 9. Outbox: commit dữ liệu trước, gửi thông báo an toàn sau

Một sai lầm khác là gửi email thông báo ngay trong transaction hoặc gửi trước khi lưu Enrollment:

~~~typescript
// Phản ví dụ: email đã gửi nhưng ghi danh có thể không thành công.
await notificationSender.sendEnrollmentConfirmed(learnerId, courseId);
await enrollmentRepository.insert(learnerId, courseId);
~~~

Một hệ thống email không tham gia transaction SQL nên DB rollback **không thể thu hồi email đã gửi**. Ngược lại, lưu ghi danh trước rồi gửi email đồng bộ cũng có rủi ro: email thất bại khiến API báo lỗi mặc dù Enrollment đã tồn tại.

**Transactional outbox** giải quyết một phần rủi ro bằng cách ghi Enrollment và bản ghi sự kiện cần gửi trong **cùng một transaction DB**:

~~~mermaid
flowchart LR
    UC["EnrollLearner Use Case"] --> PORT["EnrollmentCommitter port"]
    SQL["DB Adapter"] --> PORT
    SQL --> TX["Một DB Transaction"]
    TX --> ENROLL[("Enrollments")]
    TX --> OUTBOX[("Outbox events")]
    WORKER["Outbox Worker"] --> OUTBOX
    WORKER --> PROVIDER["Email / Message Provider"]
~~~

Khi commit thành công, hệ thống ghi danh tồn tại và có sự kiện chờ xử lý. Worker đọc outbox, gửi thông báo và đánh dấu trạng thái theo chiến lược retry. Email có thể đến **sau** response thành công; đây là hợp đồng sản phẩm cần được thể hiện rõ.

**Outbox không tự bảo đảm gửi đúng một lần**: worker có thể gửi thành công rồi crash trước khi đánh dấu đã gửi, khiến lần chạy sau gửi lại. Cần idempotency ở consumer/provider hoặc khóa sự kiện và kỹ thuật deduplication phù hợp.

### Khi nào thông báo là một phần bắt buộc của kết quả?

Nếu nghiệp vụ yêu cầu “chỉ thành công khi đã gửi SMS và nhận xác nhận từ provider”, đó là **một giao thức có nhiều trạng thái** chứ không đơn giản là ghi Enrollment. Cần mô hình trạng thái như `PENDING_CONFIRMATION`, `CONFIRMED`, `FAILED` và thiết kế retry/compensation theo SLA. Không nên giả định gọi SDK rồi rollback transaction DB là đủ.

## 10. Khi nhiều hệ thống phải thay đổi: compensation và saga

Không phải tác vụ nào cũng nằm trong một database transaction. Ví dụ **mua khóa học trả phí** có thể gồm:

1. Xác thực actor và điều kiện mua.
2. Tính học phí bằng Domain Value Object `Money`.
3. Giữ chỗ hoặc tạo bản ghi đăng ký `PENDING_PAYMENT`.
4. Yêu cầu provider thanh toán với idempotency key ổn định.
5. Xác nhận thanh toán; kích hoạt quyền học.
6. Gửi xác nhận sau khi trạng thái bền vững.

Nếu bước 4 thành công nhưng bước 5 lỗi, **không thể đơn giản rollback giao dịch bên provider thanh toán** bằng transaction SQL. Có thể thiết kế một **saga/process manager** với các trạng thái và hành động bù trừ:

~~~text
PENDING_PAYMENT
  -> PAYMENT_REQUESTED
  -> PAYMENT_CONFIRMED
  -> ENROLLMENT_ACTIVATED
  -> NOTIFICATION_PENDING
  -> COMPLETED
~~~

Các trạng thái ngoại lệ cần phân biệt, ví dụ:

- `PAYMENT_UNKNOWN` khi provider timeout, có thể thanh toán đã xảy ra.
- `PAYMENT_DECLINED` khi provider xác nhận từ chối.
- `ACTIVATION_RETRY_REQUIRED` khi đã thanh toán nhưng kích hoạt học lỗi.
- `REFUND_PENDING` khi hệ thống quyết định hoàn tiền bù trừ.

**Compensation** không phải rollback hoàn hảo. Một khoản hoàn tiền khác về thời gian, phí và trạng thái đối soát so với việc thanh toán chưa hề xảy ra. Email đã gửi cũng không thể “rút lại” bằng một rollback đồng bộ.

Một số nguyên tắc cần giữ:

- Trước mỗi bước có tác dụng phụ, lưu trạng thái/ý định đủ để **khôi phục và đối soát**.
- Các lời gọi ngoài cần idempotency hoặc cơ chế kiểm tra trạng thái khi retry.
- Không retry vô hạn hoặc tự động hoàn tiền khi chưa xác định kết quả provider.
- Dùng outbox/inbox và event ID để giảm gửi trùng và xử lý event lặp.
- Định nghĩa kết quả dành cho người dùng như `PROCESSING`/`PENDING` khi chưa thể xác nhận thành công hay thất bại.

Use Case vẫn điều phối **ý nghĩa nghiệp vụ** qua ports; adapter và worker thực hiện SDK, queue và transaction cụ thể.

## 11. Phân loại lỗi để có quyết định đúng

Không phải lỗi nào cũng cần retry, và không phải ngoại lệ nào cũng là lỗi nghiệp vụ.

| Loại | Ví dụ | Chiến lược thường phù hợp |
| --- | --- | --- |
| **Validation** | Thiếu ID, kiểu input sai | Trả lỗi sớm; không ghi; sửa request |
| **Authorization** | Actor không được phép | Từ chối; không thực hiện tác dụng phụ |
| **Domain rejection** | Học viên bị đình chỉ, Course đóng | Trả lý do nghiệp vụ; không retry tự động cùng dữ liệu |
| **Conflict có thể thay đổi** | Hết chỗ, đã ghi danh, version conflict | Trả kết quả rõ; có thể tải lại dữ liệu hoặc yêu cầu hành động |
| **Transient infrastructure error** | Lỗi kết nối trước khi gửi lệnh, deadlock | Retry có giới hạn, backoff và idempotency nếu an toàn |
| **Unknown outcome** | Timeout sau khi gửi COMMIT hoặc payment request | Tra kết quả/idempotency, không tự kết luận chưa thành công |
| **Post-commit delivery failure** | Email/queue gặp lỗi | Outbox + retry, không tự hủy ghi danh |
| **Permanent integration failure** | Credential bị thu hồi, cấu hình provider sai | Quan sát/cảnh báo, sửa cấu hình hoặc thao tác thủ công |

Một mẫu phản diện:

~~~typescript
// KHÔNG NÊN: nuốt mọi lỗi rồi kết luận "không có gì xảy ra".
try {
  await committer.commitAndQueueConfirmation(input);
} catch {
  return { kind: "REJECTED", reason: "NOT_ENROLLED" };
}
~~~

Nếu DB đã commit trước khi mất kết nối, `NOT_ENROLLED` là thông tin sai. Ở boundary, có thể báo kết quả chưa xác định và hướng dẫn truy vấn theo request ID; mã HTTP cụ thể phụ thuộc hợp đồng API, nhưng không nên để lộ connection string, stack trace hoặc SQL đến client.

### Retry an toàn là retry có hiểu biết

Trước khi retry, cần hỏi:

1. Tác dụng phụ có thể đã xảy ra chưa?
2. Có thể xác định kết quả theo request ID không?
3. Bên nhận có xử lý idempotency không?
4. Có giới hạn số lần thử và backoff phù hợp không?
5. Khi hết lần retry, ai chịu trách nhiệm theo dõi trạng thái và xử lý thủ công?

Nếu không trả lời được, **không tự động retry** chỉ vì bắt được exception.

## 12. Không che giấu vấn đề bằng việc “kiểm tra mọi thứ ở đầu”

Kiểm tra sớm rất quan trọng, nhưng có ba giới hạn thường bị hiểu sai.

### 12.1. Một số điều kiện phụ thuộc trạng thái thay đổi liên tục

Sức chứa khóa học, số dư ví, tồn kho, quyền truy cập hoặc trạng thái đơn hàng có thể thay đổi giữa lúc đọc và ghi. Cần bảo đảm tại transaction/commit bằng ràng buộc hoặc kiểm tra dưới khóa phù hợp.

### 12.2. Không thể luôn kiểm tra khả năng thành công của hệ thống ngoài

Không thể biết trước email provider sẽ chấp nhận thông điệp hay payment provider sẽ xác nhận thanh toán. Cần mô hình hóa những kết quả này như **trạng thái của workflow**, không phải cố gắng “preflight” tất cả rồi tin rằng sẽ không còn lỗi.

### 12.3. Thứ tự kiểm tra cũng liên quan bảo mật

Không phải lúc nào cũng nên kiểm tra tài nguyên có tồn tại trước khi kiểm tra quyền. Trả lỗi “không tìm thấy” hoặc “không có quyền” có thể để lộ thông tin về tài nguyên. Ở Use Case tự ghi danh trong ví dụ, kiểm tra actor trước khi đọc Learner/Course giúp giảm truy cập không cần thiết. Các hệ thống có chính sách chống enumeration có thể cố ý trả kết quả không phân biệt các trường hợp nhất định ở HTTP adapter.

**Nguyên tắc thay thế đúng:** kiểm tra sớm những điều có thể kiểm tra an toàn; **đặt các invariant bắt buộc trong miền và bảo đảm nguyên tử tại commit**; sau commit dùng quy trình đáng tin cậy để xử lý tác dụng phụ ngoài transaction.

## 13. Kiểm thử rằng không có tác dụng phụ khi điều kiện chưa đạt

Một bài kiểm thử Use Case tốt không chỉ so sánh kết quả trả về, mà còn kiểm tra **port ghi không được gọi** khi validation, authorization hoặc domain policy từ chối.

### 13.1. Fake ports theo dõi thứ tự gọi

~~~typescript
// tests/EnrollLearner.test.ts
import test from "node:test";
import assert from "node:assert/strict";
import {
  Learner, Course, EnrollmentEligibilityPolicy
} from "../domain/EnrollmentEligibility";
import {
  EnrollLearner, EnrollCommand, CommitOutcome
} from "../application/EnrollLearner";

const validCommand: EnrollCommand = {
  requestId: "request-1",
  actorId: "learner-1",
  learnerId: "learner-1",
  courseId: "course-1"
};

function createFixture(
  learner: Learner | null,
  course: Course | null,
  committed: CommitOutcome = {
    kind: "COMMITTED",
    enrollmentId: "enrollment-1",
    replayed: false
  }
) {
  const calls: string[] = [];

  const useCase = new EnrollLearner(
    {
      findById: async () => {
        calls.push("load-learner");
        return learner;
      }
    },
    {
      findById: async () => {
        calls.push("load-course");
        return course;
      }
    },
    {
      commitAndQueueConfirmation: async () => {
        calls.push("commit");
        return committed;
      }
    },
    new EnrollmentEligibilityPolicy()
  );

  return { useCase, calls };
}
~~~

### 13.2. Lỗi input và quyền không được gọi bất kỳ port nào

~~~typescript
test("input không hợp lệ không truy cập I/O", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true)
  );

  const result = await useCase.execute({
    ...validCommand,
    courseId: "  "
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "INVALID_INPUT"
  });
  assert.deepEqual(calls, []);
});

test("actor không có quyền thì không ghi và không đọc", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true)
  );

  const result = await useCase.execute({
    ...validCommand,
    actorId: "learner-another"
  });

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "FORBIDDEN"
  });
  assert.deepEqual(calls, []);
});
~~~

### 13.3. Domain từ chối: cho phép đọc, tuyệt đối không commit

~~~typescript
test("khóa học đóng không tạo side effect ghi", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", false)
  );

  const result = await useCase.execute(validCommand);

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "COURSE_CLOSED"
  });
  assert.deepEqual(calls, ["load-learner", "load-course"]);
});
~~~

### 13.4. Thành công chỉ gọi commit sau khi đủ điều kiện

~~~typescript
test("đủ điều kiện mới commit đúng một lần", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true)
  );

  const result = await useCase.execute(validCommand);

  assert.deepEqual(result, {
    kind: "ENROLLED",
    enrollmentId: "enrollment-1",
    replayed: false
  });
  assert.deepEqual(calls, [
    "load-learner",
    "load-course",
    "commit"
  ]);
});
~~~

### 13.5. Xung đột tại commit không được báo thành công

~~~typescript
test("hết chỗ tại thời điểm commit trả REJECTED", async () => {
  const { useCase, calls } = createFixture(
    new Learner("learner-1", true),
    new Course("course-1", true),
    { kind: "REJECTED", reason: "COURSE_FULL" }
  );

  const result = await useCase.execute(validCommand);

  assert.deepEqual(result, {
    kind: "REJECTED",
    reason: "COURSE_FULL"
  });
  assert.equal(calls.filter(call => call === "commit").length, 1);
});
~~~

Những test này cho thấy **thứ tự điều phối** và **không gọi port ghi trước khi qua kiểm tra**. Chúng không chứng minh DB adapter thực sự nguyên tử; cần integration test khác cho unique constraint, tranh chấp capacity, outbox và idempotency.

## 14. Integration test cho ranh giới thật

Các bảo đảm quan trọng thuộc adapter không thể kiểm chứng chỉ bằng fake.

| Điều cần thử | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| **Unique enrollment** | Hai request ID khác nhau cùng Learner/Course | Chỉ một bản ghi ghi danh |
| **Capacity** | Hai request đồng thời tranh chỗ cuối | Không vượt sức chứa |
| **Atomic outbox** | Lỗi giữa insert Enrollment và insert Outbox | Cả hai rollback; không có Enrollment thiếu outbox |
| **Idempotency replay** | Gửi lại cùng ID + payload sau commit | Không tạo thêm ghi danh; trả kết quả đã lưu |
| **Idempotency conflict** | Cùng ID nhưng payload khác | Bị từ chối rõ, không dùng kết quả của thao tác khác |
| **Unknown commit outcome** | Cắt kết nối ngay sau khi DB commit | Có thể tra trạng thái và retry an toàn |
| **Delivery retry** | Worker gửi event rồi lỗi trước khi đánh dấu | Không gây hiệu ứng nghiệp vụ lặp ngoài hợp đồng |
| **State change before commit** | Course đóng giữa lúc read và commit | Adapter từ chối ghi dù precheck đã qua |

Nên có **architecture test** kiểm tra domain/application không import adapter hoặc ORM, và **contract test** cho `EnrollmentCommitter` để bất kỳ implementation mới nào vẫn phải đáp ứng ngữ nghĩa của port.

Khi viết test đồng thời, tránh dùng `sleep(100)` rồi hy vọng tạo được tranh chấp. Tốt hơn nên phối hợp request bằng barrier hoặc cơ chế điều khiển đồng bộ trong môi trường test để khiến chúng cạnh tranh đúng khoảng thời gian cần thử.

## 15. Những mùi thiết kế thường gặp

| Mùi thiết kế | Nguy cơ | Cách sửa |
| --- | --- | --- |
| Gọi `save()` trước kiểm tra quyền hoặc invariant | Tạo dữ liệu trái phép | Đưa validation/authorization/policy trước lệnh ghi |
| Gửi email trước commit | Thông báo sai khi ghi thất bại | Lưu outbox trong transaction, gửi sau |
| `catch (e) { return false; }` cho mọi exception | Che mất trạng thái commit không xác định | Phân loại expected rejection, transient/unknown outcome |
| `exists()` rồi `insert()` không có constraint | Race condition và ghi trùng | Unique constraint, lock/conditional write phù hợp |
| HTTP retry mỗi lần tạo request ID mới | Double submit sau timeout | Giữ ID ổn định theo ý định, kiểm tra payload/actor |
| Transaction DB bọc cả HTTP payment call | Không thể rollback tác dụng phụ provider | Thiết kế saga/outbox/compensation |
| Port ghi chỉ trả boolean | Không biết trùng, đầy, đóng hay lỗi | Outcome có ý nghĩa với Use Case |
| Use Case import ORM transaction object | Phá Dependency Rule | Định nghĩa atomic operation/Unit of Work phía trong |
| Hàng loạt kiểm tra ở controller nhưng không ở miền/commit | Entry point khác bỏ qua quy tắc | Domain invariant và commit có bảo đảm |
| Trả lỗi “đăng ký thất bại” sau timeout commit | Người dùng thao tác lại tạo thêm side effect | Tra cứu theo request ID, giữ trạng thái chưa xác định |

### Fail-fast không phải fail-silent

“Thất bại sớm” nghĩa là **dừng ngay khi đã biết không thể tiếp tục hợp lệ**, không phải bắt lỗi rồi bỏ qua. Hệ thống vẫn cần log có cấu trúc, correlation/request ID, metrics và cảnh báo ở lớp ngoài, tránh làm lộ thông tin nhạy cảm tới người dùng. Quy tắc không đòi Domain Entity phải import logger framework.

## 16. Checklist thiết kế Use Case nhiều bước

Trước khi triển khai, hãy tự kiểm:

- [ ] Mục tiêu và kết quả thành công được diễn đạt rõ.
- [ ] Các lỗi dự kiến ở từng bước được liệt kê và có ý nghĩa.
- [ ] Kiểm tra đầu vào/actor trước khi đọc dữ liệu không cần thiết hoặc gây side effect.
- [ ] Entity/domain policy bảo vệ các invariant miền.
- [ ] Không tạo hiệu ứng nghiệp vụ khi điều kiện cần chưa đạt.
- [ ] Các kiểm tra nhạy với concurrency được bảo đảm lại **tại commit**.
- [ ] Port ghi nêu rõ các khả năng từ chối và bảo đảm nguyên tử.
- [ ] Transaction không chứa tác dụng phụ provider không tham gia transaction.
- [ ] Có chiến lược idempotency cho retry và request response bị mất.
- [ ] Có đường xử lý khi kết quả commit **không xác định**, không kết luận sai.
- [ ] Thông báo sau commit dùng outbox hoặc cơ chế phát đáng tin cậy phù hợp.
- [ ] Hệ thống ngoài có thể thất bại một phần thì cần trạng thái, retry và compensation rõ.
- [ ] Unit test xác minh **không gọi write port** khi validation/authorization/domain từ chối.
- [ ] Integration test kiểm tra atomicity, uniqueness, concurrency và outbox.
- [ ] Application và domain không phụ thuộc HTTP/ORM/SDK cụ thể.

Không phải mọi Use Case đều cần saga, outbox và nhiều kiểu trạng thái. Một tác vụ chỉ đọc có thể đơn giản; một phép ghi trong một database có thể chỉ cần transaction và constraint. **Chọn độ phức tạp theo số hệ thống liên quan và hậu quả của thất bại**, nhưng không bỏ qua ranh giới tác dụng phụ.

## 17. Câu hỏi vận dụng

**A.** Use Case ghi danh tạo Enrollment, gửi email rồi kiểm tra Course có đang mở không. Nếu Course đóng, ném exception có hoàn tác email không?

**Đáp án:** Không. Gửi mail là tác dụng phụ ngoài transaction DB. Cần kiểm tra trạng thái trước ghi và lưu thông báo bằng outbox hoặc một workflow phù hợp sau commit.

**B.** Hai request cùng đọc khóa học còn một chỗ và cả hai qua domain policy. Có phải Use Case đã đúng hoàn toàn vì kiểm tra từ sớm?

**Đáp án:** Chưa. Cần bảo đảm capacity ở thời điểm commit bằng transaction/lock/conditional update phù hợp; precheck dựa trên snapshot không ngăn TOCTOU.

**C.** Database trả timeout ngay sau khi client gửi lệnh COMMIT. Có nên trả `NOT_ENROLLED` rồi hướng người dùng gửi request mới?

**Đáp án:** Không thể kết luận như vậy. Kết quả commit có thể đã thành công. Cần tra cứu theo request ID và retry an toàn với cùng idempotency key.

**D.** Có cần dùng outbox cho mọi email như lời nhắc mật khẩu không?

**Gợi ý:** Không có quy tắc tuyệt đối. Xem độ quan trọng, tính nhất quán mong muốn và cách xử lý mất/trùng thông điệp. Outbox đặc biệt hữu ích khi sự kiện phải đi kèm một commit dữ liệu quan trọng.

**E.** Use Case mua khóa học đã trừ tiền nhưng việc kích hoạt quyền học thất bại. Transaction SQL có rollback được khoản trừ tiền ở provider không?

**Đáp án:** Thông thường không. Cần trạng thái workflow, cơ chế khôi phục/đối soát, retry kích hoạt hoặc compensation như refund theo quy tắc; không giả định rollback xuyên hệ thống.

**F.** Unit test fake port cho thấy khi Course đóng thì `commit()` không được gọi. Có đủ để khẳng định không bao giờ bị ghi trùng?

**Đáp án:** Không. Phải thử implementation thật về uniqueness, tranh chấp và transaction. Unit test chỉ chứng minh luồng điều phối trong điều kiện giả lập.

**G.** Một ứng dụng ghi xong Enrollment và outbox rồi trả thành công; worker gửi mail sau vài giây. Kết quả này có mâu thuẫn với “thành công” không?

**Gợi ý:** Không, nếu hợp đồng `ENROLLED` nghĩa là **đã ghi danh bền vững**, còn thông báo là tác vụ bất đồng bộ được theo dõi riêng. Nếu nghiệp vụ đòi mail phải gửi xong mới thành công, phải mô hình kết quả/trạng thái khác.

**H.** Nếu muốn idempotency tuyệt đối với một request đã commit nhưng khóa học vừa đóng trước lần retry, cần cải tiến gì so với mã mẫu?

**Đáp án:** Tra và xác minh kết quả request ID đã hoàn tất **trước khi đánh giá lại điều kiện có thể thay đổi**, hoặc thiết kế một cổng điều phối idempotency có ngữ nghĩa tương đương. Cần gắn request ID với actor/payload và có bảo đảm concurrency phù hợp.

## 18. Tổng kết

Một Use Case có khả năng xử lý thất bại tốt không nhất thiết có nhiều `try/catch`; nó có **trật tự thao tác đúng, hợp đồng kết quả rõ và ranh giới tác dụng phụ được bảo vệ**.

- **Trước side effect:** xác thực input và actor, nạp dữ liệu cần thiết, áp dụng Entity/domain policy, từ chối sớm khi đã biết không đủ điều kiện.
- **Tại điểm commit:** bảo vệ lại các invariant phụ thuộc trạng thái động bằng transaction, uniqueness, lock hoặc optimistic concurrency; tạo dữ liệu và outbox nguyên tử khi phù hợp.
- **Sau commit:** gửi thông báo qua workflow đáng tin cậy, có retry/deduplication; không hiểu lỗi gửi mail là thất bại của ghi danh đã commit.
- **Khi lỗi không rõ kết quả:** dùng request ID/idempotency, tra cứu/đối soát và tránh retry tạo hiệu ứng mới.
- **Khi nhiều hệ thống tham gia:** mô hình hóa trạng thái đang xử lý, compensation và saga thay vì kỳ vọng rollback SQL thu hồi mọi tác dụng phụ.
- **Để bảo vệ kiến trúc:** Use Case điều phối qua ports, Entity giữ chính sách, adapter hiện thực transaction và I/O; kiểm thử cả hành vi lẫn ranh giới.

Câu hỏi nên đặt ra trước mỗi lệnh ghi hoặc lời gọi provider là: **“Nếu bước ngay sau đây thất bại, hệ thống sẽ ở trạng thái nào, ta có biết hiệu ứng đã xảy ra chưa, và làm thế nào để tiếp tục an toàn?”**
