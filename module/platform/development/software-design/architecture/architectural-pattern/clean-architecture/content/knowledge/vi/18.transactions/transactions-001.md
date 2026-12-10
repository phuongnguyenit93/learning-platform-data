# Xác định ranh giới giao dịch từ một mục tiêu nghiệp vụ và invariant cần bảo vệ

## 1. Đi từ cam kết nghiệp vụ thay vì đi từ API transaction

Trong Clean Architecture, `transaction` không phải một khái niệm nên được quyết định chỉ bằng cách nhìn xem repository nào sử dụng ORM, hay controller có bao nhiêu bước `save()`. **Ranh giới giao dịch** là tập hợp những thay đổi cần được hệ lưu trữ chấp nhận hoặc từ chối **như một đơn vị nguyên tử**, dựa trên một mục tiêu và các **bất biến nghiệp vụ (invariant)** cần bảo vệ.

Một API `POST /enrollments/:id/accept` có thể thực hiện ba thao tác quan trọng: chấp nhận ghi danh, tăng số chỗ đã nhận và ghi sự kiện để gửi email. Nếu chỉ hai thao tác đầu commit, nhưng sự kiện bị mất, hệ thống đã ghi danh thành công mà không còn dấu vết bền vững để thông báo. Nếu chỉ tăng count mà chưa chuyển ghi danh sang `accepted`, hệ thống giữ một chỗ nhưng không chỉ ra được ai đã nhận.

Ngược lại, không nên mở transaction rồi chờ HTTP email provider hoặc một dịch vụ thanh toán từ xa trả lời. Database không thể rollback email đã gửi; transaction giữ khóa lâu, dễ gây tranh chấp và timeout. **Một mục tiêu nghiệp vụ có thể chứa cả phần cần atomic commit và phần phải phối hợp bên ngoài commit.**

Đây là bài học thuộc chương **Giao dịch** của module Clean Architecture: chọn boundary dựa trên invariant trước, rồi mới chọn Unit of Work, repository port, transaction manager và adapter phù hợp theo **Dependency Rule**.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Chuyển mục tiêu nghiệp vụ thành các invariant có thể kiểm chứng.
2. Xác định tập dữ liệu và sự kiện phải commit cùng nhau; tách tác động phụ hoàn tất sau commit.
3. Phân biệt **use case boundary**, **aggregate boundary**, **database transaction boundary** và **network/deployment boundary**.
4. Chọn cách bảo vệ khi có nhiều yêu cầu đồng thời: khóa, cập nhật có điều kiện, phiên bản lạc quan hoặc mức cô lập thích hợp.
5. Thiết kế **Unit of Work port** do application sở hữu mà không đưa ORM/SQL vào entity hoặc use case.
6. Kiểm thử rollback, idempotency, cạnh tranh, lỗi sau commit và khôi phục sự kiện.

## 2. Các thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa trong thiết kế | Không đồng nghĩa với |
| --- | --- | --- |
| **Mục tiêu nghiệp vụ** | Cam kết mà người dùng hoặc hệ thống cần đạt | Một HTTP endpoint hay một hàm ORM |
| **Invariant** | Điều luôn phải đúng sau một thay đổi trạng thái được chấp nhận | Một câu `if` trên dữ liệu có thể đã cũ |
| **Atomicity** | Các thay đổi thuộc cùng transaction cùng commit hoặc cùng rollback | Mọi hành động ở mọi dịch vụ đều rollback được |
| **Consistency** | Trạng thái đã commit thỏa invariant đã xác định | Mọi cache, email, màn hình đều được cập nhật ngay |
| **Isolation** | Các transaction đồng thời không làm phát sinh kết quả ngoài những bảo đảm được chọn | Mọi truy vấn mặc nhiên tương đương chạy tuần tự |
| **Durability** | Thay đổi đã commit vẫn được lưu bền theo bảo đảm của storage | Caller chắc chắn đã nhận HTTP response |
| **Aggregate boundary** | Phạm vi mô hình bảo vệ invariant theo thiết kế miền | Một bảng, một class, một service hoặc tự động một transaction |
| **Unit of Work** | Hợp đồng điều phối thay đổi trong một đơn vị lưu, thường bao quanh transaction | Nhất thiết là API của một ORM cụ thể |
| **Outbox** | Bản ghi sự kiện/ý định gửi được commit cùng dữ liệu nguồn | Đảm bảo bên nhận xử lý đúng một lần |
| **Idempotency** | Lặp một thao tác không tạo thêm hiệu ứng nghiệp vụ ngoài ý muốn | Không có retry hoặc không có message trùng |

Khi nói `transaction boundary`, cần nêu rõ **cơ chế thực thi ở đâu**. Trong một database quan hệ, có thể là một `BEGIN ... COMMIT`. Nếu dữ liệu nằm ở hai database hay hai service độc lập, không được mặc định một lời gọi `@Transactional` trong application sẽ bảo vệ cả hai.

## 3. Kịch bản: chấp nhận ghi danh có giới hạn chỗ

Nền tảng học tập có một khóa học `CLEAN-101` với **30 chỗ**. Học viên có `Enrollment` ở trạng thái `pending`; khi yêu cầu được chấp nhận, trạng thái thành `accepted`. Hệ thống giữ một chỗ và thông báo cho học viên.

### 3.1. Định nghĩa thành công từ góc nhìn nghiệp vụ

“Chấp nhận ghi danh thành công” có nghĩa là:

- Học viên thực sự sở hữu enrollment và enrollment thuộc đúng khóa học.
- Khóa học đang cho phép chấp nhận ghi danh.
- Nếu enrollment chuyển từ `pending` sang `accepted`, số chỗ đã nhận tăng **chính xác một**.
- Số ghi danh được chấp nhận không vượt `capacity`.
- Có bản ghi sự kiện bền vững để hệ thống gửi thông báo sau commit.
- Nếu cùng lệnh được gửi lại sau timeout, học viên không bị chiếm thêm chỗ.

Việc **email đã đến hộp thư** không phải điều kiện để transaction ghi danh thành công. Email là một tác động bên ngoài, có thể xử lý sau khi kết quả nghiệp vụ được commit.

### 3.2. Viết invariant có thể quan sát

| Mã | Invariant / yêu cầu | Cần bảo vệ khi nào? |
| --- | --- | --- |
| **I1** | `0 <= acceptedCount <= capacity` | Sau mọi transaction tác động đến chỗ |
| **I2** | Một lần chuyển `pending → accepted` tương ứng với đúng một chỗ được nhận | Cùng atomic commit |
| **I3** | Một enrollment không được chấp nhận nhiều lần hoặc sinh event chấp nhận lặp do retry | Khi xử lý lệnh và khi commit |
| **I4** | Không chấp nhận enrollment của người khác hoặc khóa học khác | Trước thay đổi nghiệp vụ |
| **I5** | Khi một lần chuyển `pending → accepted` commit, outbox event tương ứng cũng phải được commit; nếu rollback thì không có event mới | Cùng transaction nguồn |
| **I6** | Mọi đường ghi làm tăng/giảm số chỗ đều bảo vệ cùng một quy tắc | Trên toàn bộ hệ thống, không chỉ một endpoint |

**I2 cần định nghĩa chính xác cách đếm.** Nếu `acceptedCount` là số enrollment đang `accepted`, tác vụ hủy ghi danh phải giảm count cùng transaction và có quy tắc xử lý trùng. Một counter đúng trong riêng use case chấp nhận nhưng bị luồng hủy cập nhật sai vẫn phá invariant toàn cục.

**I5 nói về việc ghi outbox tại commit, không nói về email đến đích hoặc việc giữ event vô thời hạn.** Event chỉ được chèn khi có lần chuyển mới, và được lưu trong cùng database transaction với count và enrollment. Relay gửi đi sau commit có thể phát lại event khi gặp lỗi; chính sách lưu trữ hoặc dọn outbox về sau là một vấn đề riêng.

### 3.3. Xác định dữ liệu cùng thay đổi

| Dữ liệu/tác động | Có nằm trong transaction nhận chỗ? | Lý do |
| --- | --- | --- |
| `course_offerings.accepted_count` | **Có** | Bảo vệ sức chứa |
| `enrollments.status` | **Có** | Không để accepted mà không giữ chỗ |
| `outbox` với `EnrollmentAccepted` | **Có** | Không mất ý định thông báo sau commit |
| Gửi email qua SMTP/HTTP | **Không** | Hệ bên ngoài không rollback theo DB |
| Cập nhật dashboard/cache/search index | Thường **không** | Có thể hoàn tất sau theo SLA |
| Gọi hệ thanh toán độc lập | **Không mặc định** | Cần quy trình nghiệp vụ riêng, trạng thái trung gian và phục hồi |

Đó là quyết định xuất phát từ invariant. Không chọn ranh giới bằng cách “bao tất cả các dòng code trong use case vào một transaction” mà không xét các tài nguyên nằm ở đâu.

## 4. Từ mục tiêu đến transaction boundary bằng năm câu hỏi

Một cách phân tích hữu ích là ghi rõ:

1. **Thành công nghĩa là gì?** Trong ví dụ: enrollment accepted, một chỗ được giữ, ý định thông báo không bị mất.
2. **Điều gì tuyệt đối không được sai tại commit?** Count không vượt capacity, count/trạng thái không mâu thuẫn, event đi cùng lần chuyển.
3. **Dữ liệu nào quyết định invariant và ai sở hữu nó?** Trạng thái course, acceptedCount, enrollment và outbox đều thuộc một đơn vị lưu dữ liệu được kiểm soát trong ví dụ.
4. **Những thay đổi nào phải cùng commit/rollback?** Count, trạng thái và outbox.
5. **Những hiệu ứng nào có thể hoàn tất muộn nhưng phải khôi phục được?** Email, analytics, read model.

~~~mermaid
flowchart TD
  Goal["Mục tiêu: chấp nhận ghi danh và giữ chỗ"]
  Goal --> Rules["Invariant I1-I6"]
  Rules --> Scope{"Có thể dùng<br/>một transaction nguồn?"}
  Scope -->|"Có"| Tx["Transaction cục bộ"]
  Tx --> Lock["Đọc/khóa hoặc cập nhật có điều kiện"]
  Lock --> Changes["Tăng acceptedCount<br/>Đổi enrollment.status<br/>Ghi outbox event"]
  Changes --> Commit{"Commit?"}
  Commit -->|"Thành công"| Worker["Outbox relay<br/>gửi email sau commit"]
  Commit -->|"Thất bại"| Rollback["Rollback toàn bộ thay đổi"]
  Scope -->|"Không"| Workflow["Thiết kế reservation/workflow<br/>và invariant tại từng owner"]
~~~

Nếu dữ liệu được sở hữu bởi **một database**, transaction cục bộ thường là lựa chọn đơn giản. Nếu mục tiêu trải qua các service không có transaction chung, cần phân tích lại cam kết và các trạng thái trung gian thay vì hứa một atomic commit không tồn tại.

## 5. Ranh giới use case, aggregate và transaction không phải một

### 5.1. Use case boundary

`AcceptEnrollment` biểu diễn thao tác mà application cho phép thực hiện. Nó điều phối lấy dữ liệu, gọi chính sách, yêu cầu ghi và trả kết quả. Một use case có thể có **một transaction ghi**, nhiều truy vấn chỉ đọc trước đó, hoặc các bước phối hợp ngoài transaction. **Không suy từ một use case là một transaction bao trùm mọi I/O.**

### 5.2. Aggregate boundary

Trong DDD, aggregate giúp bảo vệ nhóm bất biến cần nhất quán mạnh. Ví dụ khóa học có thể sở hữu bộ đếm chỗ và các hành vi giữ/giải phóng chỗ. Nhưng `Enrollment` và `CourseOffering` có thể được mô hình hóa thành hai entity hoặc hai aggregate khác nhau.

Nếu nghiệp vụ yêu cầu count và enrollment **cùng thay đổi nguyên tử**, việc thiết kế aggregate phải làm rõ chiến lược đảm bảo I2: cùng transaction cục bộ hoặc **reservation** khi không có khả năng commit chung. Không thể suy rằng đặt hai class trong cùng thư mục `domain` là đủ để bảo đảm nguyên tử.

### 5.3. Database transaction boundary

Đây là nơi storage thật sự bảo đảm commit/rollback. Cần xác định:

- Những câu truy vấn/ghi nào dùng **cùng connection hoặc transaction context**?
- Mức isolation/locking nào được dùng khi nhiều request xử lý cùng course?
- Có khóa, constraint hoặc conditional update nào ở nguồn dữ liệu không?
- Có tác vụ ngoài database nào bị thực hiện khi transaction còn giữ khóa không?

### 5.4. Network và deployment boundary

Hai module trong cùng tiến trình nhưng ghi **hai database riêng** không tự có transaction chung. Hai container được triển khai độc lập có thể dùng cùng database nhưng vẫn có vấn đề ownership và coupling. Quyết định transaction phải dựa trên **tài nguyên và bảo đảm thực**, không dựa trên sơ đồ deployment.

## 6. Phân tích concurrency: vì sao kiểm tra trước chưa đủ

Giả sử còn **một chỗ** (`capacity=30, acceptedCount=29`). Hai request A và B đồng thời đọc course và kiểm tra `acceptedCount < capacity`:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: SELECT accepted_count = 29
    B->>DB: SELECT accepted_count = 29
    DB-->>A: Còn 1 chỗ
    DB-->>B: Còn 1 chỗ
    A->>DB: Chấp nhận enrollment A
    B->>DB: Chấp nhận enrollment B
    Note over DB: Nếu thao tác không được<br/>đồng bộ/kiểm soát phù hợp,<br/>có thể hứa 2 chỗ
~~~

Việc đặt đoạn code `if (count < capacity)` bên trong một hàm có decorator `@Transactional` **không tự chứng minh tính an toàn**. Tùy mức isolation và cách ghi, hai transaction vẫn có thể đọc cùng snapshot hoặc gây **lost update**, **write skew**, **serialization failure** hay tranh chấp khóa.

### 6.1. Những cơ chế thường được chọn

| Cơ chế | Ý tưởng | Khi phù hợp / điều cần kiểm tra |
| --- | --- | --- |
| **Row-level lock** | Khóa dòng course trước khi quyết định nhận chỗ; giữ đến commit | Các request nhận chỗ cùng course cần được tuần tự hóa; mọi luồng ghi cùng tài nguyên phải tuân thủ thứ tự khóa |
| **Atomic conditional update** | `UPDATE ... SET count=count+1 WHERE count<capacity` và kiểm tra số hàng | Thích hợp cho bộ đếm tranh chấp; kết hợp cùng trạng thái enrollment trong transaction |
| **Optimistic concurrency** | Đọc version, chỉ cập nhật khi version chưa đổi | Thích hợp khi xung đột không quá cao; xử lý conflict/retry lại toàn bộ phép quyết định |
| **Serializable isolation** | Yêu cầu hiệu ứng tương đương các transaction thực thi tuần tự theo bảo đảm DB | Có thể bị từ chối bằng serialization error, ứng dụng phải xử lý retry có giới hạn |
| **Unique/Check constraint** | DB từ chối trạng thái không hợp lệ hoặc khóa trùng | Hàng rào quan trọng nhưng không thay được mọi quy tắc liên bảng |

Các mức `READ COMMITTED`, `REPEATABLE READ` và `SERIALIZABLE` có hành vi cụ thể tùy database. Không kết luận một mức isolation tự bảo vệ mọi invariant nếu chưa phân tích câu truy vấn, cách khóa và kiểm thử với hệ quản trị thực tế.

### 6.2. Khóa theo một thứ tự có chủ đích

Một chiến lược là **mọi lệnh chấp nhận ghi danh phải khóa dòng CourseOffering trước**, rồi mới đọc/sửa Enrollment và chèn outbox. Điều này giúp tuần tự hóa những thay đổi nhận chỗ của cùng khóa học và tạo một thứ tự khóa nhất quán.

Tuy nhiên, nếu lệnh hủy ghi danh khóa Enrollment trước rồi mới khóa CourseOffering, trong khi lệnh chấp nhận làm ngược lại, vẫn có thể xảy ra deadlock. **Thứ tự khóa cần nhất quán giữa các use case chạm cùng invariant**, và adapter phải xử lý lỗi deadlock/serialization theo chính sách retry an toàn.

## 7. Core biểu diễn invariant mà không biết transaction framework

Ví dụ sau dùng **TypeScript**. File minh họa `src/core/accept-enrollment.ts` gồm kiểu dữ liệu miền, hàm ra quyết định, port giao dịch và application use case. Core không import Express, ORM, SQL driver hoặc SMTP client.

### 7.1. Hàm chính sách miền

~~~ts
export type CourseOffering = Readonly<{
  id: string;
  status: "draft" | "published" | "closed";
  capacity: number;
  acceptedCount: number;
}>;

export type Enrollment = Readonly<{
  id: string;
  courseId: string;
  learnerId: string;
  status: "pending" | "accepted" | "cancelled";
}>;

export type AcceptanceRejection =
  | "NOT_OWNER"
  | "COURSE_MISMATCH"
  | "INVALID_ENROLLMENT_STATUS"
  | "COURSE_NOT_OPEN"
  | "NO_SEATS";

export type AcceptanceDecision =
  | { kind: "already_accepted" }
  | { kind: "rejected"; reason: AcceptanceRejection }
  | {
      kind: "accept";
      course: CourseOffering;
      enrollment: Enrollment;
    };

export class CorruptDomainStateError extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export function decideAcceptance(
  course: CourseOffering,
  enrollment: Enrollment,
  actorLearnerId: string,
): AcceptanceDecision {
  if (
    !Number.isSafeInteger(course.capacity) ||
    !Number.isSafeInteger(course.acceptedCount) ||
    course.capacity < 0 ||
    course.acceptedCount < 0 ||
    course.acceptedCount > course.capacity
  ) {
    throw new CorruptDomainStateError("INVALID_COURSE_CAPACITY");
  }
  if (course.id !== enrollment.courseId) {
    return { kind: "rejected", reason: "COURSE_MISMATCH" };
  }
  if (actorLearnerId !== enrollment.learnerId) {
    return { kind: "rejected", reason: "NOT_OWNER" };
  }

  // Retry cùng enrollment sau commit không nhận thêm chỗ.
  if (enrollment.status === "accepted") {
    return { kind: "already_accepted" };
  }
  if (enrollment.status !== "pending") {
    return {
      kind: "rejected",
      reason: "INVALID_ENROLLMENT_STATUS",
    };
  }
  if (course.status !== "published") {
    return { kind: "rejected", reason: "COURSE_NOT_OPEN" };
  }
  if (course.acceptedCount >= course.capacity) {
    return { kind: "rejected", reason: "NO_SEATS" };
  }

  return {
    kind: "accept",
    course: { ...course, acceptedCount: course.acceptedCount + 1 },
    enrollment: { ...enrollment, status: "accepted" },
  };
}
~~~

Đây là hàm **thuần**: nhận những trạng thái hợp lệ, quyết định được nhận chỗ hay không và trả trạng thái mới. Kiểm thử nó không cần database. Nhưng nó **không tự đảm bảo concurrency**: nếu hai lần gọi cùng đọc `acceptedCount=29`, cả hai có thể đều quyết định accept. Adapter phải bảo đảm dữ liệu dùng cho quyết định không bị cạnh tranh sai.

### 7.2. Port định nghĩa phạm vi nguyên tử ứng dụng cần

Tiếp tục file `src/core/accept-enrollment.ts`:

~~~ts
export type EnrollmentAcceptedEvent = Readonly<{
  eventId: string;
  enrollmentId: string;
  courseId: string;
  learnerId: string;
}>;

// Chỉ dùng trong callback transaction do adapter cung cấp.
export interface AcceptanceTx {
  loadCourseForUpdate(id: string): Promise<CourseOffering | null>;
  loadEnrollment(id: string): Promise<Enrollment | null>;
  saveCourse(course: CourseOffering): Promise<void>;
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  appendOutbox(event: EnrollmentAcceptedEvent): Promise<void>;
}

// Interface do application định nghĩa, infrastructure triển khai.
export interface AcceptanceUnitOfWork {
  runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T>;
}

export type AcceptEnrollmentResult =
  | { kind: "accepted"; enrollmentId: string; repeated: boolean }
  | {
      kind: "rejected";
      reason:
        | AcceptanceRejection
        | "COURSE_NOT_FOUND"
        | "ENROLLMENT_NOT_FOUND";
    };

export type AcceptEnrollmentCommand = Readonly<{
  courseId: string;
  enrollmentId: string;
  actorLearnerId: string;
}>;
~~~

Tên `loadCourseForUpdate` không phải một SQL statement bắt buộc, nhưng **hợp đồng cần nêu rõ bảo đảm**: trong phạm vi transaction, các yêu cầu thay đổi số chỗ cùng khóa học được đồng bộ để không cùng chấp nhận dựa trên trạng thái cũ. Với một adapter dùng optimistic lock hoặc conditional update, thiết kế port có thể khác; điều cần giữ là **bảo đảm nghiệp vụ**, không phải tên phương thức.

### 7.3. Use case xác định chính xác những việc bên trong commit

Tiếp tục file `src/core/accept-enrollment.ts`:

~~~ts
export class AcceptEnrollment {
  constructor(private readonly unitOfWork: AcceptanceUnitOfWork) {}

  async execute(
    command: AcceptEnrollmentCommand,
  ): Promise<AcceptEnrollmentResult> {
    if (
      !command.courseId.trim() ||
      !command.enrollmentId.trim() ||
      !command.actorLearnerId.trim()
    ) {
      throw new Error("INVALID_ACCEPT_ENROLLMENT_COMMAND");
    }

    return this.unitOfWork.runInTransaction<AcceptEnrollmentResult>(
      async tx => {
        // Khóa/đồng bộ course trước, sau đó mới đọc enrollment.
        const course = await tx.loadCourseForUpdate(command.courseId);
        if (!course) {
          return { kind: "rejected", reason: "COURSE_NOT_FOUND" };
        }

        const enrollment = await tx.loadEnrollment(command.enrollmentId);
        if (!enrollment) {
          return { kind: "rejected", reason: "ENROLLMENT_NOT_FOUND" };
        }

        const decision = decideAcceptance(
          course,
          enrollment,
          command.actorLearnerId,
        );
        if (decision.kind === "rejected") {
          return { kind: "rejected", reason: decision.reason };
        }
        if (decision.kind === "already_accepted") {
          return {
            kind: "accepted",
            enrollmentId: enrollment.id,
            repeated: true,
          };
        }

        // Ba thao tác này PHẢI commit hoặc rollback cùng nhau.
        await tx.saveCourse(decision.course);
        await tx.saveEnrollment(decision.enrollment);
        await tx.appendOutbox({
          eventId: "enrollment-accepted:" + enrollment.id + ":v1",
          enrollmentId: enrollment.id,
          courseId: course.id,
          learnerId: enrollment.learnerId,
        });

        return {
          kind: "accepted",
          enrollmentId: enrollment.id,
          repeated: false,
        };
      },
    );
  }
}
~~~

Trong use case này:

- **Core** sở hữu chính sách và port; nó không import transaction manager.
- **Application** chọn những việc phải cùng commit: course, enrollment, outbox.
- **Adapter** phải chạy callback trong một transaction thật, commit khi callback hoàn tất và rollback nếu callback throw.
- Khi đã `accepted`, lệnh lặp trả `repeated=true`, **không tăng count hoặc tạo event mới**.
- Một lỗi `appendOutbox` phải khiến cả count và enrollment rollback; không trả kết quả accepted từ một transaction đã thất bại.

ID sự kiện được chọn ổn định cho **một lần chuyển pending → accepted**. Nếu nghiệp vụ cho phép hủy rồi nhận lại nhiều lần, phải bổ sung version/transition ID vào event; không thể dùng mã v1 trên cho tất cả các lần chuyển độc lập.

## 8. Adapter: transaction là bảo đảm triển khai, không phải decorator trang trí

Một adapter sử dụng PostgreSQL/SQL Server/MySQL hoặc ORM có transaction support có thể triển khai `AcceptanceUnitOfWork`. Ý tưởng:

~~~mermaid
sequenceDiagram
    participant UC as AcceptEnrollment
    participant UOW as UnitOfWork adapter
    participant DB as Database
    UC->>UOW: runInTransaction(work)
    UOW->>DB: BEGIN
    UC->>UOW: loadCourseForUpdate()
    UOW->>DB: SELECT course ... FOR UPDATE
    DB-->>UOW: Course đã được bảo vệ
    UC->>UOW: loadEnrollment()
    UOW->>DB: SELECT enrollment
    DB-->>UOW: Enrollment
    Note over UC: decideAcceptance(...)
    UC->>UOW: saveCourse + saveEnrollment
    UOW->>DB: UPDATE course, enrollment
    UC->>UOW: appendOutbox(event)
    UOW->>DB: INSERT outbox
    UOW->>DB: COMMIT
    UOW-->>UC: AcceptEnrollmentResult
~~~

Tất cả lệnh phải dùng **transaction/connection context được adapter cấp**. Nếu một repository dùng connection mới nằm ngoài transaction, lệnh đó có thể commit riêng dù hàm bao ngoài trông như đang dùng Unit of Work.

### 8.1. Pseudo-SQL thể hiện ranh giới atomic commit

~~~sql
BEGIN;

-- 1. Khóa nguồn quản lý sức chứa.
SELECT id, status_code, capacity, accepted_count
FROM course_offerings
WHERE id = :course_id
FOR UPDATE;

-- 2. Đọc enrollment sau khi đã khóa course theo thứ tự chung.
SELECT id, course_id, learner_id, status
FROM enrollments
WHERE id = :enrollment_id;

-- 3. Application áp dụng decideAcceptance(...).
-- Nếu đã accepted, trả idempotent outcome và không ghi.
-- Nếu bị từ chối, kết thúc transaction mà không có thay đổi.

-- 4. Với decision = accept:
UPDATE course_offerings
SET accepted_count = accepted_count + 1
WHERE id = :course_id
  AND accepted_count < capacity
  AND status_code = 'P';

UPDATE enrollments
SET status = 'accepted'
WHERE id = :enrollment_id
  AND course_id = :course_id
  AND learner_id = :learner_id
  AND status = 'pending';

INSERT INTO outbox(event_id, event_type, payload)
VALUES (:event_id, 'EnrollmentAccepted', :event_payload);

COMMIT;
~~~

**Đây chỉ là pseudo-SQL minh họa thứ tự và các điều kiện**, không phải script chạy nguyên xi. Adapter cần kiểm tra **mỗi UPDATE phải thay đổi đúng một dòng**; nếu không, phải rollback và diễn đạt conflict/rejection theo hợp đồng. Driver khác nhau về cú pháp tham số và cách lấy số hàng bị ảnh hưởng.

Các hàng rào hữu ích ở database:

- `CHECK (capacity >= 0)`, `CHECK (accepted_count >= 0)` và `CHECK (accepted_count <= capacity)`.
- `UNIQUE (course_id, learner_id)` nếu sản phẩm quy định một enrollment cho mỗi học viên/khóa học trong toàn bộ vòng đời. Nếu có đăng ký lại hoặc nhiều kỳ, điều chỉnh khóa duy nhất theo chính sách thật.
- `UNIQUE (outbox.event_id)` để không ghi trùng một lần chuyển.
- Cập nhật `Enrollment.status` với điều kiện `status='pending'`, không ghi đè trạng thái mới hơn.

**CHECK trên một dòng không tự bảo vệ invariant liên bảng** như `acceptedCount` bằng đúng số enrollment đang accepted; các đường ghi đều phải tuân thủ cùng một transaction protocol và có công cụ đối soát nếu dùng bộ đếm lưu sẵn.

### 8.2. Nếu dùng ORM?

Một implementation có thể dùng `transaction(callback)` của ORM; những repository hoặc adapter hoạt động trong callback phải nhận cùng **transaction-scoped session/client**. Không truyền `Prisma.TransactionClient`, `EntityManager` hoặc `DbContext` vào chữ ký core nếu mục tiêu là độc lập hạ tầng.

~~~ts
// Pseudocode tại infrastructure, không phải API ORM cụ thể.
class DatabaseUnitOfWork implements AcceptanceUnitOfWork {
  constructor(private readonly db: DatabaseDriver) {}

  async runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T> {
    return this.db.transaction(async session => {
      const adapter = new SqlAcceptanceTx(session);
      return work(adapter);
    });
  }
}
~~~

Hai tên `DatabaseDriver` và `SqlAcceptanceTx` là placeholder của infrastructure. Chúng phải thực thi đúng hợp đồng `AcceptanceTx`, bao gồm khóa/cập nhật có điều kiện và commit/rollback. Đừng copy đoạn pseudocode rồi coi đây là một package TypeScript đầy đủ.

### 8.3. Composition root lắp dependency

~~~ts
// Lắp tại bootstrap: chỉ outer layer biết concrete implementations.
const unitOfWork = new DatabaseUnitOfWork(databaseDriver);
const acceptEnrollment = new AcceptEnrollment(unitOfWork);
const httpController = new AcceptEnrollmentHttpController(acceptEnrollment);
~~~

Controller nhận command từ request/principal và ánh xạ `AcceptEnrollmentResult` sang HTTP. Nó không mở database transaction trực tiếp; core không biết HTTP. Khi đổi SQL/ORM, chỉ implementation `AcceptanceUnitOfWork` và composition root phải đổi nếu hợp đồng ứng dụng được giữ nguyên.

## 9. Vì sao transaction không bao trùm email và API ngoài?

Một sai lầm phổ biến:

~~~ts
// Không nên trông đợi đây là một atomic transaction thực sự.
await db.transaction(async tx => {
  await tx.acceptEnrollment();
  await smtp.sendEmail();       // I/O ngoài DB, không rollback được.
  await paymentApi.capture();   // Một hệ khác, có failure window riêng.
});
~~~

Nếu `smtp.sendEmail()` thành công nhưng DB commit thất bại, email đã gửi không thể “undo” bằng rollback SQL. Nếu provider chậm, transaction giữ khóa lâu. Nếu API thanh toán thành công nhưng DB rollback, tiền và trạng thái ghi danh lệch nhau.

Giải pháp cần dựa trên yêu cầu:

1. **Commit dữ liệu nguồn cùng outbox event**: bảo đảm có dấu vết bền vững về ý định phát sự kiện.
2. **Gửi sau commit**: worker đọc outbox, phát tới queue/email provider, đánh dấu đã xử lý khi có xác nhận.
3. **Xử lý phát lại**: relay có thể chết sau khi gửi nhưng trước khi lưu ack; consumer hoặc nhà cung cấp cần hỗ trợ dedup/idempotency nếu muốn giới hạn hiệu ứng trùng.
4. **Theo dõi ngoại lệ**: backlog, số lần retry, thời gian chờ, dead-letter hoặc trạng thái cần xử lý thủ công.

~~~mermaid
sequenceDiagram
    participant App as AcceptEnrollment
    participant DB as Database + Outbox
    participant Relay as Outbox relay
    participant Mail as Email provider
    App->>DB: Transaction ghi enrollment + count + outbox
    DB-->>App: COMMIT thành công
    App-->>App: Trả accepted
    Relay->>DB: Đọc event chưa xử lý
    Relay->>Mail: Gửi thông báo(eventId)
    Mail-->>Relay: Ack hoặc timeout
    Relay->>DB: Đánh dấu event đã xử lý khi có ack
    Note over Relay,Mail: Nếu crash sau gửi trước ack,<br/>event có thể được gửi lại
~~~

**Outbox không tự bảo đảm exactly-once delivery.** Nó giải quyết sự lệch giữa dữ liệu đã commit và ý định phát sự kiện. Việc gửi và xử lý ở hệ đích có thể theo **at-least-once**, nên cần thiết kế idempotent consumer, event ID ổn định và xử lý lỗi.

## 10. Các cửa sổ lỗi cần phân tích trước khi triển khai

| Thời điểm xảy ra lỗi | Kết quả có thể còn lại | Cách xử lý |
| --- | --- | --- |
| Validation nghiệp vụ từ chối trước khi ghi | Không có thay đổi | Trả mã từ chối theo miền |
| UPDATE count thất bại | Transaction chưa commit | Rollback; trả conflict hoặc lỗi hạ tầng phù hợp |
| UPDATE enrollment thất bại sau khi tăng count | Count đã sửa trong transaction chưa commit | Rollback **cả count** |
| INSERT outbox thất bại | Count/enrollment đã sửa trong transaction chưa commit | Rollback toàn bộ |
| Database crash trước commit | Không có xác nhận commit | Phụ thuộc kết quả phục hồi của DB; caller có thể phải đối soát |
| Commit thành công nhưng HTTP response bị mất | Enrollment accepted; caller thấy timeout | Retry bằng ID ổn định hoặc truy vấn kết quả, không ghi nhận lần hai |
| Worker dừng trước khi gửi | Outbox còn bản ghi chưa xử lý | Khôi phục worker và xử lý lại |
| Provider xử lý xong nhưng ack bị mất | Không rõ đã gửi chưa | Retry/dedup theo khả năng nhà cung cấp; không tuyên bố exactly once |
| Hai request tranh chỗ cuối | Một hoặc nhiều transaction xung đột | Khóa/conditional update; chỉ một lệnh được chấp nhận theo capacity |
| Một transaction bị deadlock/serialization failure | DB có thể rollback transaction | Retry có giới hạn với cùng operation ID, không retry mù quáng |

### 10.1. “Timeout” không có nghĩa “chưa commit”

Giả sử:

~~~text
Client      Server                 DB
  |           |                    |
  |--- POST ->|--- BEGIN/UPDATE -->|
  |           |<------ COMMIT OK --|
  |<-- kết nối bị ngắt X           |
  |                                 |
  | client không thấy response      |
  | DB đã chấp nhận ghi danh        |
~~~

Client không thể kết luận thao tác chưa thực hiện chỉ vì không nhận được response. Dùng `enrollmentId` hoặc một **idempotency key/operation ID** ổn định để truy vấn trạng thái hoặc gửi lại mà không tăng số chỗ lần hai. Với lệnh tạo enrollment mới, idempotency key cần được lưu cùng kết quả/khóa duy nhất theo quy tắc đã thống nhất.

### 10.2. Retry transaction cần có điều kiện

Retry hợp lý với một số lỗi tạm thời như serialization conflict hoặc deadlock **khi toàn bộ callback chỉ làm các thao tác có thể rollback** và không phát tác dụng phụ ngoài. Dùng số lần retry có giới hạn, backoff phù hợp và metric quan sát. Không tự động retry vô hạn khi gặp lỗi `NOT_OWNER`, `NO_SEATS` hoặc dữ liệu miền hỏng.

Nếu callback transaction đã gọi email hoặc dịch vụ thanh toán ngoài, retry toàn callback có thể gây **gửi trùng/thanh toán trùng**. Đó là lý do phải giữ callback transaction ngắn và chỉ chứa các thao tác thuộc bảo đảm ghi nguồn.

## 11. Kiểm thử core độc lập database bằng fake Unit of Work

Unit test xác nhận **hành vi nghiệp vụ và yêu cầu rollback theo hợp đồng**. Dưới đây là fake có staging state: chỉ “commit” thay đổi vào bộ nhớ khi callback kết thúc thành công. Fake **không mô phỏng row lock/isolation thật**.

File minh họa `test/accept-enrollment.test.ts` dùng **Vitest**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  AcceptEnrollment,
  type AcceptanceTx,
  type AcceptanceUnitOfWork,
  type CourseOffering,
  type Enrollment,
  type EnrollmentAcceptedEvent,
} from "../src/core/accept-enrollment";

class FakeUnitOfWork implements AcceptanceUnitOfWork {
  events: EnrollmentAcceptedEvent[] = [];
  failOutbox = false;

  constructor(
    public course: CourseOffering,
    public enrollment: Enrollment,
  ) {}

  async runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T> {
    // Staging thay đổi để giả lập commit/rollback.
    let nextCourse = { ...this.course };
    let nextEnrollment = { ...this.enrollment };
    const nextEvents = [...this.events];

    const tx: AcceptanceTx = {
      loadCourseForUpdate: async id =>
        nextCourse.id === id ? { ...nextCourse } : null,
      loadEnrollment: async id =>
        nextEnrollment.id === id ? { ...nextEnrollment } : null,
      saveCourse: async value => {
        nextCourse = { ...value };
      },
      saveEnrollment: async value => {
        nextEnrollment = { ...value };
      },
      appendOutbox: async event => {
        if (this.failOutbox) throw new Error("OUTBOX_INSERT_FAILED");
        nextEvents.push({ ...event });
      },
    };

    const result = await work(tx);
    // Chỉ cập nhật nguồn dữ liệu sau khi mọi bước thành công.
    this.course = nextCourse;
    this.enrollment = nextEnrollment;
    this.events = nextEvents;
    return result;
  }
}

const course: CourseOffering = {
  id: "CLEAN-101",
  status: "published",
  capacity: 2,
  acceptedCount: 1,
};
const enrollment: Enrollment = {
  id: "enr-7",
  courseId: "CLEAN-101",
  learnerId: "learner-7",
  status: "pending",
};
const command = {
  courseId: "CLEAN-101",
  enrollmentId: "enr-7",
  actorLearnerId: "learner-7",
};

describe("AcceptEnrollment", () => {
  it("commit trạng thái, số chỗ và outbox cùng nhau", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const result = await new AcceptEnrollment(uow).execute(command);

    expect(result).toEqual({
      kind: "accepted",
      enrollmentId: "enr-7",
      repeated: false,
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.enrollment.status).toBe("accepted");
    expect(uow.events).toHaveLength(1);
    expect(uow.events[0].eventId)
      .toBe("enrollment-accepted:enr-7:v1");
  });

  it("retry không chiếm thêm chỗ hoặc phát thêm event", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const useCase = new AcceptEnrollment(uow);
    await useCase.execute(command);

    await expect(useCase.execute(command)).resolves.toEqual({
      kind: "accepted",
      enrollmentId: "enr-7",
      repeated: true,
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.events).toHaveLength(1);
  });

  it("hết chỗ thì không sửa trạng thái", async () => {
    const full = { ...course, acceptedCount: 2 };
    const uow = new FakeUnitOfWork(full, enrollment);

    await expect(new AcceptEnrollment(uow).execute(command))
      .resolves.toEqual({ kind: "rejected", reason: "NO_SEATS" });
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.events).toHaveLength(0);
  });

  it("ghi outbox lỗi làm rollback count và enrollment", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    uow.failOutbox = true;

    await expect(new AcceptEnrollment(uow).execute(command))
      .rejects.toThrow("OUTBOX_INSERT_FAILED");
    expect(uow.course.acceptedCount).toBe(1);
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.events).toHaveLength(0);
  });

  it("actor không sở hữu enrollment bị từ chối trước khi ghi", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const result = await new AcceptEnrollment(uow).execute({
      ...command,
      actorLearnerId: "someone-else",
    });
    expect(result).toEqual({ kind: "rejected", reason: "NOT_OWNER" });
    expect(uow.course.acceptedCount).toBe(1);
    expect(uow.events).toHaveLength(0);
  });
});
~~~

**Giới hạn bắt buộc phải nhớ:** fake chạy tuần tự trong một tiến trình; hai lời gọi `runInTransaction` trên fake vẫn có thể cùng đọc trạng thái cũ nếu chạy song song. Test với fake chứng minh cấu trúc nghiệp vụ và việc use case **yêu cầu** rollback; nó không chứng minh adapter thật cung cấp isolation.

## 12. Integration test để chứng minh transaction boundary thật

Để kiểm tra chiến lược row lock, conditional update và các ràng buộc SQL, cần **database/driver thật** với ít nhất hai connection/transaction riêng.

### 12.1. Kịch bản tranh chỗ cuối

1. Seed course `capacity=1`, `acceptedCount=0`, status `published`.
2. Tạo hai enrollment pending thuộc hai học viên khác nhau.
3. Chạy đồng thời hai lệnh `AcceptEnrollment` bằng hai connection.
4. Chờ hoàn tất; dự kiến **đúng một** lệnh accepted mới và lệnh kia trả `NO_SEATS` hoặc conflict được chuyển thành kết quả tương ứng.
5. Kiểm tra database: `acceptedCount=1`, chỉ **một** enrollment accepted, chỉ **một** outbox event cho lần chuyển được chấp nhận.

### 12.2. Kịch bản rollback từng bước

- Gây lỗi ở bước cập nhật enrollment sau khi count đã tăng → cả count và status trở lại trạng thái cũ.
- Gây lỗi khi ghi outbox → count và status rollback, không có event dang dở.
- Trùng `eventId` → unique constraint ngăn ghi sai; transaction thất bại và rollback theo thiết kế.
- Sai `learnerId` hoặc course không tồn tại → không cập nhật.
- Retry cùng enrollment đã accepted → không tăng count và không ghi event mới.

### 12.3. Kịch bản xung đột với use case khác

Không chỉ test hai lệnh chấp nhận. Cần chạy đồng thời:

- Một học viên chấp nhận ghi danh, một học viên hủy ghi danh.
- Admin giảm capacity trong khi enrollment mới được chấp nhận.
- Hai lệnh thao tác cùng enrollment ở trạng thái khác nhau.

Những đường ghi ấy phải tuân thủ **cùng invariant, thứ tự khóa/optimistic version và transaction strategy**. Nếu admin được phép giảm capacity nhưng không kiểm tra count mới nhất tại commit, I1 vẫn có thể bị phá dù `AcceptEnrollment` hoàn hảo.

### 12.4. Điều kiểm thử cần chứng minh

| Lớp kiểm thử | Bằng chứng cần có |
| --- | --- |
| **Domain unit** | `decideAcceptance` từ chối và tạo trạng thái mới đúng |
| **Application unit** | Use case gọi đúng port, không ghi khi từ chối, yêu cầu outbox cùng commit |
| **Adapter integration** | Transaction dùng cùng connection/context; rollback bảo vệ mọi thay đổi |
| **Concurrency integration** | Invariant giữ đúng khi nhiều transaction interleave |
| **Recovery / outbox** | Event commit cùng nghiệp vụ, relay xử lý lại sau crash |
| **End-to-end** | Client retry sau timeout xác nhận kết quả mà không tạo hiệu ứng trùng |

Không nên chỉ dùng một unit test và tuyên bố hệ thống đã đạt ACID. **ACID là bảo đảm của transaction implementation trong điều kiện cụ thể**, cần được kiểm thử qua adapter và cách truy cập database thực.

## 13. Khi không thể commit trong cùng một database

Giả sử **Inventory Service** sở hữu số chỗ, **Enrollment Service** sở hữu trạng thái ghi danh và **Notification Service** gửi thông báo. Mỗi service có database riêng. Khi đó không thể mặc định một callback transaction SQL bao trùm tất cả.

Một thiết kế phù hợp có thể là **reservation workflow**:

~~~mermaid
stateDiagram-v2
  [*] --> Pending
  Pending --> Reserving: Yêu cầu giữ chỗ với reservationId
  Reserving --> Accepted: Inventory xác nhận giữ chỗ
  Reserving --> Rejected: Inventory từ chối hết chỗ
  Reserving --> Reconciling: Timeout hoặc chưa biết kết quả
  Reconciling --> Accepted: Đối soát thấy đã giữ chỗ
  Reconciling --> Rejected: Chứng minh chưa giữ hoặc đã giải phóng
  Accepted --> [*]
  Rejected --> [*]
~~~

Ở đây **Inventory** phải bảo vệ invariant không vượt capacity tại dữ liệu nó sở hữu; **Enrollment** có trạng thái trung gian `Reserving` hoặc `Reconciling`. UI không được báo accepted chỉ vì đã gửi HTTP request đặt chỗ. Các message/command cần **reservation ID ổn định**, idempotency, cơ chế hết hạn và đối soát.

Nếu bước sau không thể hoàn tất, một **compensation** có thể giải phóng reservation hoặc hủy ghi danh theo chính sách. Compensation là hành động nghiệp vụ mới, **không phải rollback vật lý** của các transaction đã commit ở các service. Những tác dụng phụ như email hoặc thanh toán có thể không thể “thu hồi” hoàn toàn.

Kết luận thiết kế: **một mục tiêu xuyên service có thể cần nhiều transaction cục bộ và một workflow phục hồi**, thay vì một “transaction khổng lồ”. Phải thay đổi mô hình trạng thái và cam kết với người dùng tương ứng.

## 14. Chọn transaction boundary vừa đủ: không quá nhỏ, không quá rộng

| Phương án | Nguy cơ | Điều chỉnh |
| --- | --- | --- |
| Mỗi repository `save` commit riêng | Count đã tăng nhưng enrollment chưa accepted | Bao những thay đổi cùng invariant trong một transaction |
| Một transaction mở qua email/HTTP provider | Giữ khóa dài, rollback không bù được I/O ngoài | Dùng outbox, tác động bên ngoài sau commit |
| Đưa toàn bộ quy trình nhiều phút vào DB transaction | Timeout, lock contention và khó phục hồi | Tách workflow thành các bước/transaction ngắn |
| Chỉ mở transaction quanh bước INSERT cuối | Quyết định dựa trên trạng thái stale | Khóa/cập nhật có điều kiện hoặc isolation phù hợp |
| Bao nhiều báo cáo/read query không liên quan vào write transaction | Tăng thời gian giữ khóa và nguy cơ deadlock | Chỉ giữ những đọc/ghi phục vụ invariant tại commit |
| Retry toàn use case có I/O bên ngoài | Gửi trùng email, capture trùng thanh toán | Thiết kế idempotency, đặt I/O ngoài retryable transaction |

### 14.1. Trường hợp giao dịch chỉ sửa một bảng

Không phải lúc nào cũng cần `UnitOfWork` nhiều interface. Nếu một thao tác cập nhật một dòng theo điều kiện, **atomic conditional update** trong repository có thể đã là một transaction đủ để bảo vệ invariant:

~~~sql
UPDATE course_offerings
SET accepted_count = accepted_count + 1
WHERE id = :course_id
  AND accepted_count < capacity;
~~~

Nhưng **trong bài toán ghi danh**, cần cập nhật thêm enrollment và outbox. Một câu UPDATE đơn lẻ không đáp ứng I2/I5; cần transaction bao các thay đổi hoặc thiết kế state machine khác có bảo đảm tương đương.

### 14.2. Không dùng “transaction” thay cho ownership dữ liệu

Một module có thể trực tiếp cập nhật bảng của module khác nếu cùng database, nhưng điều đó có thể phá ranh giới ownership và khiến module kia không biết invariant của nó đã bị thay đổi. Cần xác định **ai sở hữu trạng thái và chính sách ghi**; transaction kỹ thuật không tự giải quyết coupling giữa các bounded context.

### 14.3. Không được quên transaction read-only

Một số use case đọc nhiều snapshot và cần tính nhất quán quan sát có thể dùng **read-only transaction** hoặc một snapshot nhất quán theo khả năng database. Tuy nhiên, không nên mở transaction dài chỉ để render báo cáo nếu có thể dùng một projection/query phù hợp.

Ranh giới đọc phục vụ mục tiêu **quan sát nhất quán**, khác với ranh giới ghi phục vụ **bảo vệ invariant khi commit**. Quyết định mức isolation và nguồn đọc (primary, replica, cache) theo độ mới dữ liệu thực sự cần thiết.

## 15. Quy trình phân tích transaction cho một use case mới

Khi nhận yêu cầu nghiệp vụ, dùng quy trình sau trước khi chọn ORM và transaction annotation:

1. **Viết cam kết sau thành công:** user nhận điều gì? Một trạng thái đã tồn tại bền hay chỉ một yêu cầu đang xử lý?
2. **Liệt kê invariant:** viết thành điều kiện có thể kiểm chứng trên trạng thái đã commit.
3. **Xác định owner và hệ lưu trữ:** dữ liệu nằm cùng database hay qua nhiều service? Ai có quyền thay đổi từng phần?
4. **Vẽ tập thay đổi nguyên tử:** field/table/event nào phải commit hoặc rollback cùng nhau?
5. **Tách I/O bên ngoài:** email, thanh toán, search index, cache, telemetry có cần hoàn thành ngay hay có thể phục hồi sau?
6. **Phân tích concurrency:** hai request cùng lúc, luồng hủy/đổi sức chứa, lost update, deadlock, retry.
7. **Chọn chiến lược transaction:** lock, conditional update, optimistic version, isolation và unique/check constraints.
8. **Định nghĩa port theo bảo đảm nghiệp vụ:** application yêu cầu atomicity nhưng không import transaction manager/ORM.
9. **Thiết kế các kết quả chưa rõ:** timeout sau commit, idempotency key, truy vấn kết quả và đối soát.
10. **Viết test từ failure window:** unit test chính sách; integration test rollback, concurrency và outbox; recovery test sau crash.

### Checklist review

- Mục tiêu nghiệp vụ đã nêu rõ điều kiện thành công chưa?
- Invariant nào cần đúng **tại commit**, invariant nào được phép hội tụ sau?
- Có đường ghi nào khác có thể phá invariant của transaction này không?
- Mọi câu SQL/ORM update có dùng **cùng transaction context**?
- Có I/O ngoài DB bị gọi trong lúc đang giữ khóa không?
- Có cơ chế bảo vệ request đồng thời và trường hợp retry không?
- Có kiểm tra số dòng cập nhật/unique constraint và rollback khi ghi một phần lỗi?
- Outbox có commit cùng dữ liệu nguồn không, relay có xử lý trùng và phục hồi?
- Khi response bị mất, client có cách truy vấn/ retry không gây hiệu ứng trùng?
- Có test thực tế với nhiều connection chứng minh các bảo đảm storage không?
- Core có độc lập database, framework và email provider theo Dependency Rule?

## 16. Bài tập vận dụng và tiêu chí nghiệm thu

### Tình huống A — Đăng ký khóa học còn một chỗ

Hai học viên cùng chấp nhận ghi danh. Mỗi request đọc `acceptedCount=29` và `capacity=30`, sau đó cập nhật enrollment của mình. Hãy chỉ ra điều kiện `if` nào không đủ, cơ chế nào phải bảo vệ tại DB và trạng thái cuối được chấp nhận.

**Tiêu chí nghiệm thu:** sau hai transaction, đúng một enrollment mới accepted, count không vượt 30 và có đúng một outbox event cho lần chuyển thành công.

### Tình huống B — Email gửi thành công nhưng COMMIT thất bại

Use case gọi email provider trong transaction trước khi commit. Provider trả 200 nhưng DB rollback. Tại sao không thể coi đây là giao dịch nguyên tử? Bạn sẽ tổ chức lại boundary như thế nào?

**Gợi ý:** email là hiệu ứng bên ngoài; ghi outbox cùng thay đổi nguồn, gửi sau commit và xử lý phát lại.

### Tình huống C — Mất HTTP response sau COMMIT

Học viên đã accepted, server gửi response nhưng kết nối bị ngắt. Client gửi lại lệnh. Làm sao để không tăng `acceptedCount` lần hai?

**Gợi ý:** dùng ID nghiệp vụ/operation ID ổn định, phát hiện `accepted` và trả kết quả idempotent, không chèn lại event.

### Tình huống D — Admin giảm sức chứa khi học viên đang được nhận

Admin muốn đổi `capacity` từ 30 xuống 29 trong khi một request khác tăng `acceptedCount` từ 28 lên 29. Chọn cách khóa/version/conditional update để bảo đảm `acceptedCount <= capacity` sau commit. Nếu admin muốn giảm xuống 28 thì phải xảy ra điều gì?

**Gợi ý:** chỉ một trạng thái hợp lệ được commit; giảm xuống dưới acceptedCount mới nhất bị từ chối. Các lệnh thay đổi count/capacity phải cùng tuân thủ chiến lược concurrency.

### Tình huống E — Hai database không có transaction chung

Enrollment Service và Inventory Service có database độc lập. Một yêu cầu giữ chỗ thành công ở Inventory nhưng phản hồi bị mất. Enrollment Service phải hiển thị trạng thái gì, retry thế nào và đối soát ra sao?

**Gợi ý:** trạng thái `Reserving/Reconciling`, reservation ID idempotent, Inventory bảo vệ sức chứa, workflow kiểm tra kết quả và compensation khi cần.

## 17. Kết luận

**Ranh giới giao dịch phải được suy ra từ mục tiêu và invariant nghiệp vụ**, không phải từ ranh giới controller, số lượng repository hay sự tiện lợi của ORM. Trong ví dụ chấp nhận ghi danh, số chỗ đã nhận, trạng thái enrollment và outbox event phải cùng commit hoặc rollback; email và read model được xử lý ngoài transaction theo cơ chế phục hồi phù hợp.

Clean Architecture giúp diễn đạt yêu cầu đó bằng **domain policy**, **application use case** và **Unit of Work/repository port do phía trong sở hữu**. Adapter dùng transaction, khóa, cập nhật có điều kiện và constraint của database để thực hiện bảo đảm mà core yêu cầu. Khi tài nguyên thuộc nhiều service, cần mô hình hóa trạng thái trung gian, idempotency và workflow bù trừ thay vì giả định có atomic commit phân tán.

Một thiết kế giao dịch tốt cần vừa **đủ rộng để bảo vệ invariant**, vừa **đủ ngắn để tránh giữ khóa qua I/O ngoài**, đồng thời có bằng chứng từ kiểm thử rollback và concurrency thực tế. Đó là nền tảng để hệ thống thay database hay framework mà vẫn giữ được chính sách nghiệp vụ và các cam kết với người dùng.
