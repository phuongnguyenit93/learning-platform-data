# Xác định ranh giới nhất quán và những thất bại có thể xảy ra

## 1. Vì sao phân tích nhất quán phải đi trước việc chia tầng?

**Clean Architecture** giúp tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**: thành phần ở vòng trong không phụ thuộc vào chi tiết của vòng ngoài. Tuy nhiên, một hệ thống có entity, use case, port và adapter được tổ chức đúng vẫn có thể **bán vượt số chỗ**, **ghi nhận thanh toán hai lần** hoặc **mất thông báo** nếu người thiết kế chưa xác định yêu cầu nhất quán và các tình huống thất bại.

Trong giai đoạn **phân tích nghiệp vụ**, câu hỏi đầu tiên không phải là “dùng transaction của ORM nào?”, mà là:

- Những điều kiện nào **không bao giờ được phép sai**, kể cả khi nhiều yêu cầu chạy đồng thời?
- Dữ liệu nào phải được thay đổi **nguyên tử**, và dữ liệu nào có thể đồng bộ sau?
- Thành phần nào sở hữu dữ liệu và chịu trách nhiệm bảo vệ từng điều kiện?
- Nếu database, mạng, hàng đợi hoặc dịch vụ ngoài thất bại giữa chừng, **trạng thái nào còn đúng và có thể khôi phục**?
- Người dùng, hệ thống gọi API và đội vận hành cần thấy kết quả gì khi **chưa biết chắc** một thao tác đã thành công hay chưa?

Sau bài này, người học có thể xác định **bất biến nghiệp vụ** (*invariant*), lựa chọn **ranh giới nhất quán** (*consistency boundary*), mô tả trạng thái và các điểm thất bại, thiết kế port biểu diễn bảo đảm nguyên tử, và chọn cách kiểm thử các trường hợp cạnh tranh, retry, trùng thông điệp và lỗi một phần.

## 2. Các thuật ngữ dễ bị nhầm lẫn

| Khái niệm | Ý nghĩa | Điều không nên suy diễn |
| --- | --- | --- |
| **Bất biến nghiệp vụ** (*invariant*) | Điều kiện phải luôn đúng đối với trạng thái đã được chấp nhận, ví dụ số chỗ đã nhận không vượt sức chứa | Một điều kiện kiểm tra ở UI không bảo vệ được bất biến trước cạnh tranh |
| **Ranh giới nhất quán** | Phạm vi dữ liệu và các thao tác cần được xem như một thay đổi hợp lệ theo quy tắc nghiệp vụ | Không nhất thiết trùng với một class, một bảng hay một microservice |
| **Ranh giới transaction** | Phạm vi ghi/đọc được hệ lưu trữ bảo đảm commit cùng nhau hoặc rollback cùng nhau | Không tự bao phủ HTTP, email hoặc hai database độc lập |
| **Strong consistency trong một tác vụ** | Sau khi tác vụ được xác nhận thành công, các bất biến cần thiết đã được giữ đúng tại điểm commit | Không đòi mọi báo cáo, cache và thông báo ngoài đều cập nhật tức thời |
| **Eventual consistency** | Một số bản sao hoặc tác động phụ được phép cập nhật trễ và cuối cùng hội tụ nếu cơ chế chuyển phát/xử lý hoạt động | Không có nghĩa là “cứ để đó rồi dữ liệu tự đúng” |
| **Idempotency** | Thực hiện lặp cùng một yêu cầu hợp lệ không làm phát sinh thêm hiệu ứng ngoài ý muốn | Không tự bảo đảm mọi email hay API của nhà cung cấp chỉ thực thi đúng một lần |
| **Compensation** | Một hành động nghiệp vụ nhằm xử lý/bù lại tác động đã commit khi quy trình nhiều bước không thể hoàn tất | Không phải rollback vật lý; có thể phải phát sinh sự kiện và dấu vết mới |

**Consistency boundary, process boundary, network boundary và deployment boundary là những quyết định khác nhau.** Hai entity nằm trong hai class vẫn có thể cần được thay đổi trong một transaction. Ngược lại, hai module trong cùng tiến trình không tự được bảo đảm nguyên tử nếu chúng ghi vào hai hệ lưu trữ riêng biệt.

## 3. Tình huống xuyên suốt: đăng ký khóa học có giới hạn chỗ

Một nền tảng học tập mở khóa học có **30 chỗ**. Học viên tạo yêu cầu ghi danh ở trạng thái `pending`; khi được chấp nhận, trạng thái chuyển thành `accepted` và một chỗ được giữ cho học viên đó. Hệ thống gửi email thông báo sau khi chấp nhận.

Các khái niệm dữ liệu:

| Đối tượng | Thuộc tính liên quan | Ai có trách nhiệm? |
| --- | --- | --- |
| **CourseOffering** | `id`, `capacity`, `acceptedCount` | Quản lý sức chứa, số chỗ đã nhận |
| **Enrollment** | `id`, `courseId`, `learnerId`, `status` | Quản lý trạng thái ghi danh và người sở hữu |
| **EnrollmentAccepted event** | `eventId`, `enrollmentId`, `courseId`, `learnerId` | Thông báo một thay đổi đã commit để hệ khác xử lý |
| **Email delivery** | `eventId`, người nhận, trạng thái gửi | Gửi thông báo qua nhà cung cấp ngoài |

**Các quy tắc nghiệp vụ cần chốt với chủ sản phẩm:**

1. **I1 — Không bán vượt chỗ:** sau mỗi lần commit, `0 <= acceptedCount <= capacity`.
2. **I2 — Không nhận ghi danh nếu không giữ được chỗ:** khi chuyển một enrollment từ `pending` sang `accepted`, số chỗ đã nhận phải tăng tương ứng trong **cùng một thay đổi nguyên tử**.
3. **I3 — Không nhận một enrollment hai lần:** yêu cầu lặp cho enrollment đã `accepted` phải trả kết quả nhất quán mà **không tăng chỗ thêm** và không tạo thêm sự kiện chấp nhận.
4. **I4 — Chỉ học viên sở hữu ghi danh mới tự xác nhận:** mã học viên đến từ nguồn danh tính đáng tin cậy; mọi lối vào nghiệp vụ đều phải tuân thủ.
5. **I5 — Mỗi học viên tối đa một enrollment cho khóa học** (giả định nghiệp vụ của ví dụ); cần ràng buộc duy nhất phù hợp ở nơi lưu dữ liệu, không chỉ kiểm tra trước khi insert.
6. **I6 — Thông báo gửi sau commit:** email có thể trễ hoặc được gửi lại, nhưng không được khiến chỗ bị ghi nhận sai hoặc làm mất kết quả đã chấp nhận.

Quy tắc I5 là **giả định cần xác nhận**, bởi một sản phẩm có thể cho phép học lại hoặc lưu nhiều lần ghi danh theo kỳ. Khi đó khóa duy nhất phải bao gồm kỳ học hoặc chỉ áp dụng với những trạng thái đang hiệu lực.

### 3.1. Xếp loại nhất quán theo tác động nghiệp vụ

| Điều phải đúng | Mức nhất quán cần thiết | Lý do |
| --- | --- | --- |
| Không vượt `capacity` | **Ngay tại commit** | Vượt chỗ tạo ra cam kết không thể thực hiện |
| Trạng thái accepted và số chỗ được giữ khớp nhau | **Nguyên tử** trong một đơn vị ghi phù hợp | Không để accepted nhưng không có chỗ hoặc mất chỗ mà không accepted |
| Không ghi danh trùng | **Tại commit**, được hỗ trợ bằng unique constraint | Hai request đồng thời đều có thể thấy “chưa tồn tại” |
| Email xác nhận đến hộp thư | **Có thể hoàn thành sau** | Mạng và nhà cung cấp email không thuộc transaction ghi danh |
| Danh sách/thống kê hiển thị trên dashboard | **Có thể trễ theo SLA đã thống nhất** | Read model/cache có thể cập nhật bất đồng bộ |
| Nhật ký sự kiện chấp nhận để gửi thông báo | **Commit cùng thay đổi nghiệp vụ** | Tránh chấp nhận thành công nhưng mất hoàn toàn tín hiệu cần gửi |

Một hệ thống có thể kết hợp **nhất quán mạnh đối với số chỗ** và **nhất quán cuối cùng đối với email, cache, báo cáo**. Không cần đưa mọi tác động phụ vào một transaction rộng bằng mọi giá.

## 4. Chọn ranh giới nhất quán từ bất biến, không chọn từ sơ đồ class

Điều quan trọng của ví dụ là **CourseOffering** và **Enrollment** cùng tham gia quy tắc I1 và I2. Một cách thiết kế là coi toàn bộ hành động “giữ chỗ và chấp nhận ghi danh” như **một ranh giới ghi nhất quán**, dù chúng có thể được mô hình hóa thành hai entity.

~~~mermaid
flowchart LR
    Request["AcceptEnrollment command"] --> UC["Use case<br/>AcceptEnrollment"]
    UC --> Policy["Chính sách nghiệp vụ<br/>kiểm tra quyền, trạng thái, sức chứa"]
    UC --> Tx["AcceptanceUnitOfWork<br/>port do core sở hữu"]
    subgraph Commit["Một transaction tại dữ liệu nguồn"]
      Course["CourseOffering<br/>acceptedCount + 1"]
      Enrollment["Enrollment<br/>pending → accepted"]
      Outbox["Outbox<br/>EnrollmentAccepted event"]
    end
    Tx --> Course
    Tx --> Enrollment
    Tx --> Outbox
    Outbox -. "phát sau commit" .-> Worker["Outbox worker"]
    Worker --> Mail["Email provider"]
~~~

**Trong transaction:** khóa hoặc cơ chế cập nhật điều kiện phải ngăn hai yêu cầu cùng lấy chỗ cuối; cập nhật count, trạng thái và outbox cùng commit. **Ngoài transaction:** worker gửi email, retry khi cần và đánh dấu đã xử lý. Gửi email không được thực hiện ngay bên trong transaction đang giữ khóa database, vì thời gian chờ I/O bên ngoài có thể kéo dài và vẫn không tạo ra tính nguyên tử với nhà cung cấp email.

### 4.1. Ranh giới aggregate có luôn trùng transaction không?

Trong Domain-Driven Design, **aggregate** thường được chọn làm ranh giới bảo vệ bất biến nhất quán mạnh. Đây là một nguyên tắc thiết kế hữu ích nhưng phải xét theo miền cụ thể:

- Nếu CourseOffering sở hữu danh sách/chỉ số chỗ, thao tác chấp nhận có thể được biểu diễn như lệnh lên aggregate quản lý chỗ.
- Nếu Enrollment và CourseOffering là hai aggregate riêng, yêu cầu I2 vẫn phải có một chiến lược rõ ràng: transaction cục bộ được định nghĩa tại application boundary, hoặc reservation workflow nếu không có transaction chung.
- Không nên chia aggregate quá nhỏ chỉ để phù hợp với sơ đồ bảng rồi để use case thực hiện hai lần save độc lập và hy vọng chúng luôn cùng thành công.

Quy mô aggregate quá lớn cũng làm tăng tranh chấp khóa và số thao tác cạnh tranh. Với khóa học rất đông học viên, có thể cần cơ chế **atomic conditional update**, hàng chờ đặt chỗ hoặc token giữ chỗ. Quyết định cuối cùng cần dựa trên yêu cầu bất biến và tải đồng thời dự kiến.

### 4.2. Đừng dùng “đã kiểm tra rồi” thay cho kiểm soát cạnh tranh

Xem trình tự có đúng **một chỗ còn lại**:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: Đọc số chỗ: còn 1
    B->>DB: Đọc số chỗ: còn 1
    DB-->>A: Còn 1
    DB-->>B: Còn 1
    A->>DB: Ghi accepted cho A
    B->>DB: Ghi accepted cho B
    Note over DB: Nếu không khóa/CAS/constraint phù hợp,<br/>hai chỗ có thể được hứa trong khi chỉ còn một
~~~

Một `if (acceptedCount < capacity)` trong use case **chưa đủ** khi việc đọc và cập nhật có thể bị xen kẽ. Phải kết hợp chính sách nghiệp vụ với bảo đảm của lưu trữ, chẳng hạn **row-level lock**, **optimistic concurrency với version** hoặc **UPDATE có điều kiện và kiểm tra số hàng thay đổi**. Các cơ chế này thuộc adapter/storage, còn **yêu cầu không vượt chỗ** là hợp đồng do nghiệp vụ đặt ra.

## 5. Phân tích những thất bại có thể xảy ra

Với mỗi bước nghiệp vụ, ghi rõ **điểm có thể thất bại**, trạng thái có thể còn lại và cách khôi phục an toàn.

| Thời điểm/lỗi | Trạng thái có thể quan sát | Xử lý an toàn |
| --- | --- | --- |
| ID không tồn tại, sai chủ sở hữu, enrollment không còn pending | **Không được commit** bất kỳ thay đổi nào | Trả lỗi nghiệp vụ có mã ổn định; không phát sự kiện |
| Hết chỗ khi nhiều request đồng thời | Một yêu cầu thắng, yêu cầu khác bị từ chối | Khóa/atomic update; trả `NO_SEATS` và không tăng count |
| Lỗi SQL trước commit | Transaction rollback; không có accepted hoặc outbox mới | Phản hồi lỗi kỹ thuật; retry chỉ khi an toàn |
| Crash/timeout trong lúc commit | Client **có thể không biết** commit đã xảy ra hay chưa | Truy vấn theo định danh nghiệp vụ/idempotency key; retry có bảo vệ |
| Đã commit nhưng server chết trước khi gửi HTTP response | Chỗ đã được giữ, client chưa nhận xác nhận | Lặp lại lệnh trả trạng thái accepted mà không tăng count lần nữa |
| Đã commit nhưng worker ngừng hoạt động | Enrollment accepted; outbox chưa được gửi | Worker đọc outbox khi khôi phục; monitor backlog |
| Email provider xử lý rồi response bị mất | Không rõ email đã được gửi hay chưa | Retry có idempotency/dedup nếu hỗ trợ; chấp nhận có thể cần xử lý trùng |
| Worker phát trùng sự kiện hoặc retry do timeout | Một sự kiện được xử lý nhiều lần | Consumer lưu `eventId` đã xử lý hoặc thiết kế hiệu ứng idempotent |
| Dashboard/read model chậm cập nhật | Hệ nguồn accepted nhưng màn hình còn pending | Ghi rõ eventual consistency; hiển thị trạng thái nguồn cho quyết định quan trọng |
| Hai phần hệ thống đổi schema/giao thức lệch phiên bản | Deserialization/validation lỗi hoặc xử lý sai | Versioned contract, schema validation và triển khai tương thích |

Hai khái niệm phải tách rõ:

**Lỗi chắc chắn chưa thực hiện:** một chính sách từ chối trước commit; không có hiệu ứng được chấp nhận.

**Kết quả chưa xác định:** caller thấy timeout hoặc mất kết nối sau khi gửi yêu cầu; phía nhận **có thể đã commit**. Trạng thái này không được tự động coi là “chưa thực hiện” và thực hiện lại với một ID mới.

### 5.1. Ba kịch bản trả kết quả

~~~text
Kịch bản 1 — Không đủ điều kiện:
request → kiểm tra → SCORE_TOO_LOW / NO_SEATS → không commit

Kịch bản 2 — Thành công rõ ràng:
request → transaction COMMIT → response accepted

Kịch bản 3 — Kết quả chưa rõ ở phía client:
request → transaction COMMIT ? → mất kết nối → client timeout
                                      |
                                 hỏi trạng thái / retry có idempotency
~~~

Cần đặc tả **lỗi nghiệp vụ có thể dự đoán** khác **lỗi hạ tầng tạm thời** và **trạng thái chưa rõ**. Mã HTTP 409/422/503 chỉ là cách adapter diễn đạt cho client; core nên dùng lỗi hoặc kết quả theo ngôn ngữ ứng dụng.

## 6. Thiết kế use case theo Dependency Rule và tính nguyên tử cần thiết

Một thiết kế nguy hiểm là use case gọi độc lập `courses.save()` rồi `enrollments.save()`, sau đó `mailer.send()` và mặc định mọi thao tác thành công cùng nhau. Để phản ánh yêu cầu I1/I2/I6, **port ở phía chính sách phải biểu diễn phạm vi nguyên tử mà use case cần**.

### 6.1. Domain: kiểm tra quy tắc trên dữ liệu thuần

File minh họa **src/core/accept-enrollment.ts**:

~~~ts
export type CourseOffering = Readonly<{
  id: string;
  capacity: number;
  acceptedCount: number;
}>;

export type Enrollment = Readonly<{
  id: string;
  courseId: string;
  learnerId: string;
  status: "pending" | "accepted" | "cancelled";
}>;

export class BusinessFailure extends Error {
  constructor(public readonly code: string) {
    super(code);
  }
}

export type Decision =
  | { kind: "already_accepted" }
  | {
      kind: "accept";
      course: CourseOffering;
      enrollment: Enrollment;
    };

// Chính sách miền không biết HTTP, SQL, khóa hay transaction.
export function decideAcceptance(
  course: CourseOffering,
  enrollment: Enrollment,
  actorLearnerId: string,
): Decision {
  if (enrollment.courseId !== course.id) {
    throw new BusinessFailure("COURSE_MISMATCH");
  }
  if (enrollment.learnerId !== actorLearnerId) {
    throw new BusinessFailure("NOT_OWNER");
  }
  if (!Number.isSafeInteger(course.capacity) || course.capacity < 0 ||
      !Number.isSafeInteger(course.acceptedCount) ||
      course.acceptedCount < 0 ||
      course.acceptedCount > course.capacity) {
    throw new BusinessFailure("INVALID_CAPACITY_STATE");
  }

  // Retry sau khi đã commit là một no-op về mặt nghiệp vụ.
  if (enrollment.status === "accepted") {
    return { kind: "already_accepted" };
  }
  if (enrollment.status !== "pending") {
    throw new BusinessFailure("INVALID_STATUS");
  }
  if (course.acceptedCount >= course.capacity) {
    throw new BusinessFailure("NO_SEATS");
  }

  return {
    kind: "accept",
    course: { ...course, acceptedCount: course.acceptedCount + 1 },
    enrollment: { ...enrollment, status: "accepted" },
  };
}
~~~

Hàm thuần trên phát biểu **chính sách**, không tự giải quyết concurrent requests. Kết quả chỉ an toàn nếu dữ liệu `acceptedCount` được đọc và ghi trong một cơ chế cách ly phù hợp. Kiểm thử hàm thuần chứng minh logic quyết định; kiểm thử transaction mới chứng minh logic đó không bị phá bởi cạnh tranh.

### 6.2. Application: port biểu diễn một lần commit nguyên tử

Tiếp tục trong **src/core/accept-enrollment.ts**:

~~~ts
export type EnrollmentAccepted = Readonly<{
  eventId: string;
  enrollmentId: string;
  courseId: string;
  learnerId: string;
}>;

// Giao diện làm việc trong một transaction của adapter.
export interface AcceptanceTx {
  // Khóa course (hoặc bảo đảm tương đương) để serialize các
  // thao tác nhận chỗ cho cùng khóa học cho tới lúc commit.
  getCourseForUpdate(id: string): Promise<CourseOffering | null>;
  getEnrollment(id: string): Promise<Enrollment | null>;
  saveCourse(course: CourseOffering): Promise<void>;
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  enqueue(event: EnrollmentAccepted): Promise<void>;
}

// Port do application layer sở hữu, adapter hạ tầng triển khai.
export interface AcceptanceUnitOfWork {
  runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T>;
}

export class AcceptEnrollment {
  constructor(private readonly unitOfWork: AcceptanceUnitOfWork) {}

  async execute(command: {
    courseId: string;
    enrollmentId: string;
    actorLearnerId: string;
  }): Promise<{ enrollmentId: string; status: "accepted" }> {
    return this.unitOfWork.runInTransaction(async tx => {
      const course = await tx.getCourseForUpdate(command.courseId);
      if (!course) {
        throw new BusinessFailure("COURSE_NOT_FOUND");
      }

      // Đọc enrollment sau khi đã khóa course:
      // các lệnh nhận chỗ cho course này được tuần tự hóa.
      const enrollment = await tx.getEnrollment(command.enrollmentId);
      if (!enrollment) {
        throw new BusinessFailure("ENROLLMENT_NOT_FOUND");
      }

      const decision = decideAcceptance(
        course,
        enrollment,
        command.actorLearnerId,
      );
      if (decision.kind === "already_accepted") {
        return { enrollmentId: enrollment.id, status: "accepted" as const };
      }

      await tx.saveCourse(decision.course);
      await tx.saveEnrollment(decision.enrollment);
      await tx.enqueue({
        eventId: "enrollment-accepted:" + enrollment.id + ":v1",
        enrollmentId: enrollment.id,
        courseId: course.id,
        learnerId: enrollment.learnerId,
      });

      return { enrollmentId: enrollment.id, status: "accepted" as const };
    });
  }
}
~~~

Ba điểm quan trọng:

1. **Use case chứa quyết định nghiệp vụ**, port chỉ cung cấp các thao tác làm việc trong transaction. Core không import `PrismaClient`, `DataSource` hoặc một framework transaction nào.
2. **Điều kiện khóa là một phần hợp đồng port:** `getCourseForUpdate` phải làm cho các lệnh chấp nhận cùng course không thể cùng đọc rồi ghi một `acceptedCount` cũ. Nếu adapter không đáp ứng, kết quả use case **không còn an toàn** dù unit test vẫn xanh.
3. **Outbox được ghi trước khi commit:** event được lưu chung transaction với trạng thái và số chỗ. Worker chỉ phát sau commit. Không thực hiện lời gọi email bên trong callback transaction.

Ví dụ đặt `eventId` ổn định cho đúng **một lần chuyển pending → accepted** của enrollment. Nếu sản phẩm cho phép hủy rồi nhận lại, phải mô hình hóa thêm phiên bản chuyển trạng thái hoặc ID sự kiện khác; không được tái sử dụng `eventId` cũ cho một sự kiện nghiệp vụ mới.

### 6.3. Adapter database phải thực thi đúng bảo đảm đã hứa

Một cách triển khai hợp đồng `AcceptanceUnitOfWork` trên database quan hệ là:

~~~sql
BEGIN;

-- Bước 1: khóa dòng khóa học, serialize mọi chấp nhận
-- có cùng course_id trong thời gian transaction.
SELECT id, capacity, accepted_count
FROM course_offerings
WHERE id = :course_id
FOR UPDATE;

-- Bước 2: sau khi khóa, đọc enrollment và áp dụng
-- decideAcceptance(...) trong use case.
SELECT id, course_id, learner_id, status
FROM enrollments
WHERE id = :enrollment_id;

-- Nếu quyết định là "accept" thì cùng một transaction:
UPDATE course_offerings
SET accepted_count = :next_accepted_count
WHERE id = :course_id;

UPDATE enrollments
SET status = 'accepted'
WHERE id = :enrollment_id;

INSERT INTO outbox(event_id, event_type, payload)
VALUES (:event_id, 'EnrollmentAccepted', :event_payload);

COMMIT;
~~~

Đây là **pseudo-SQL thể hiện thứ tự thao tác**, không phải một đoạn script để chạy nguyên xi. Logic rẽ nhánh nghiệp vụ, xử lý `NOT_FOUND`/`NO_SEATS`, rollback khi lỗi và kết nối transaction được thực hiện trong adapter + use case. Cú pháp tham số khác nhau giữa các driver.

Các biện pháp phòng vệ bổ sung thường cần ở database:

- **Unique constraint** trên `(course_id, learner_id)` nếu I5 đúng với toàn bộ vòng đời ghi danh; nếu có kỳ học hoặc ghi danh lịch sử, chọn khóa theo yêu cầu thực tế.
- **Unique constraint** trên `outbox.event_id` để hạn chế ghi lặp cùng một sự kiện.
- **Check constraint** cho `capacity >= 0`, `accepted_count >= 0` và `accepted_count <= capacity`, đồng thời đảm bảo mọi đường ghi đều tuân thủ.
- **Cập nhật có điều kiện** và kiểm tra số hàng ảnh hưởng, ví dụ `WHERE status = 'pending'`, hoặc **optimistic version** để chống ghi đè nếu có tác vụ khác sửa enrollment.
- **Thứ tự khóa thống nhất** giữa các use case để giảm nguy cơ deadlock; deadlock vẫn có thể xảy ra và cần chính sách retry transaction an toàn.

Khóa course row chỉ bảo vệ I1/I2 nếu **mọi luồng làm thay đổi số chỗ và trạng thái liên quan cùng tuân thủ cơ chế này**. Chẳng hạn tác vụ hủy chỗ phải cập nhật count và enrollment trong một transaction tương thích. Một luồng ghi trực tiếp ngoài port có thể phá vỡ bất biến.

## 7. Ví dụ kiểm thử chính sách và use case

Những phép thử sau minh họa khả năng kiểm thử core mà không khởi động database. Dùng **Vitest** với các tệp TypeScript được ghép từ phần 6.

~~~ts
import { describe, expect, it } from "vitest";
import {
  AcceptEnrollment,
  decideAcceptance,
  type AcceptanceTx,
  type AcceptanceUnitOfWork,
  type CourseOffering,
  type Enrollment,
  type EnrollmentAccepted,
} from "../src/core/accept-enrollment";

const course: CourseOffering = {
  id: "course-1",
  capacity: 2,
  acceptedCount: 1,
};
const enrollment: Enrollment = {
  id: "enr-7",
  courseId: "course-1",
  learnerId: "learner-7",
  status: "pending",
};

class FakeUnitOfWork implements AcceptanceUnitOfWork {
  events: EnrollmentAccepted[] = [];
  failOutbox = false;

  constructor(
    public course: CourseOffering,
    public enrollment: Enrollment,
  ) {}

  async runInTransaction<T>(
    work: (tx: AcceptanceTx) => Promise<T>,
  ): Promise<T> {
    // Bản sao tạo cơ chế commit/rollback đơn giản cho unit test.
    // Không mô phỏng khóa hoặc concurrency thật của database.
    let nextCourse = { ...this.course };
    let nextEnrollment = { ...this.enrollment };
    const nextEvents = [...this.events];

    const tx: AcceptanceTx = {
      getCourseForUpdate: async id =>
        nextCourse.id === id ? { ...nextCourse } : null,
      getEnrollment: async id =>
        nextEnrollment.id === id ? { ...nextEnrollment } : null,
      saveCourse: async value => { nextCourse = { ...value }; },
      saveEnrollment: async value => { nextEnrollment = { ...value }; },
      enqueue: async event => {
        if (this.failOutbox) throw new Error("OUTBOX_WRITE_FAILED");
        nextEvents.push({ ...event });
      },
    };

    const result = await work(tx);
    // Chỉ commit sau khi toàn bộ callback chạy thành công.
    this.course = nextCourse;
    this.enrollment = nextEnrollment;
    this.events = nextEvents;
    return result;
  }
}

const command = {
  courseId: "course-1",
  enrollmentId: "enr-7",
  actorLearnerId: "learner-7",
};

describe("AcceptEnrollment", () => {
  it("chấp nhận, giữ một chỗ và ghi một event", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const useCase = new AcceptEnrollment(uow);

    await expect(useCase.execute(command)).resolves.toEqual({
      enrollmentId: "enr-7",
      status: "accepted",
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.enrollment.status).toBe("accepted");
    expect(uow.events).toHaveLength(1);
    expect(uow.events[0].eventId)
      .toBe("enrollment-accepted:enr-7:v1");
  });

  it("lặp yêu cầu không tăng chỗ và không thêm event", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    const useCase = new AcceptEnrollment(uow);

    await useCase.execute(command);
    await expect(useCase.execute(command)).resolves.toEqual({
      enrollmentId: "enr-7",
      status: "accepted",
    });
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.events).toHaveLength(1);
  });

  it("hết chỗ thì không thay đổi dữ liệu", async () => {
    const full = { ...course, acceptedCount: 2 };
    const uow = new FakeUnitOfWork(full, enrollment);

    await expect(new AcceptEnrollment(uow).execute(command))
      .rejects.toThrow("NO_SEATS");
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.course.acceptedCount).toBe(2);
    expect(uow.events).toEqual([]);
  });

  it("ghi outbox thất bại phải rollback cả count và trạng thái", async () => {
    const uow = new FakeUnitOfWork(course, enrollment);
    uow.failOutbox = true;

    await expect(new AcceptEnrollment(uow).execute(command))
      .rejects.toThrow("OUTBOX_WRITE_FAILED");
    expect(uow.enrollment.status).toBe("pending");
    expect(uow.course.acceptedCount).toBe(1);
    expect(uow.events).toEqual([]);
  });
});

it("chính sách từ chối người không sở hữu enrollment", () => {
  expect(() => decideAcceptance(course, enrollment, "someone-else"))
    .toThrow("NOT_OWNER");
});
~~~

Bộ test này bảo vệ các quyết định **accepted/no-op/no-seats/rollback logic**. Nhưng `FakeUnitOfWork` **không kiểm thử được việc row lock hoặc isolation của PostgreSQL thực sự bảo vệ hai request song song**. Để xác nhận I1/I2 cần một **integration test có cạnh tranh thật**:

1. Seed khóa học `capacity = 1, acceptedCount = 0` cùng hai enrollment pending khác nhau.
2. Gửi hai lệnh chấp nhận đồng thời bằng **hai database connection/transaction riêng**, cùng khóa học.
3. Chờ cả hai hoàn tất; dự kiến **đúng một lệnh thành công**, lệnh còn lại bị từ chối hết chỗ (hoặc retry theo kết quả tranh chấp được đặc tả).
4. Truy vấn lại database: `acceptedCount = 1`, **đúng một** enrollment accepted và **đúng một** outbox event.
5. Lặp thêm các kịch bản transaction rollback, unique constraint, request lại sau khi mất response và luồng hủy chỗ nếu được hỗ trợ.

Đây là kiểm thử cần hạ tầng thực; không được dùng unit test hoặc fake để tuyên bố đã chứng minh tính an toàn đồng thời.

## 8. Outbox, retry và xử lý sự kiện lặp

Nếu use case **commit rồi mới gửi email trực tiếp**, crash giữa hai bước có thể làm mất thông báo. Nếu **gửi email trước commit**, transaction có thể rollback nhưng email đã tới học viên. **Transactional outbox** giải quyết vấn đề **ghi nhận ý định phát sự kiện cùng commit với thay đổi nghiệp vụ** khi chúng dùng chung một transaction database:

~~~mermaid
sequenceDiagram
    participant API as AcceptEnrollment
    participant DB as DB + Outbox
    participant Worker as Outbox relay
    participant Provider as Email provider
    API->>DB: BEGIN, lock course, update count/status
    API->>DB: INSERT outbox(eventId)
    API->>DB: COMMIT
    DB-->>API: accepted
    Worker->>DB: Đọc event chưa phát
    Worker->>Provider: Gửi thông báo với eventId
    Provider-->>Worker: Ack / timeout
    Worker->>DB: Đánh dấu đã xử lý nếu có ack
    Note over Worker,DB: Nếu crash trước khi đánh dấu,<br/>event có thể được gửi lại
~~~

Outbox bảo đảm **event tồn tại bền vững cùng với thay đổi nguồn** khi transaction commit thành công. Nó **không bảo đảm gửi đến hệ đích đúng một lần**. Worker thường phải hoạt động theo mô hình **at-least-once**: đọc sự kiện chưa hoàn thành, gửi, rồi ghi nhận kết quả; nếu crash sau gửi và trước ghi nhận sẽ phát lại.

Khi xử lý event:

- Sử dụng **eventId ổn định** và thiết kế idempotent consumer (ví dụ unique constraint trên `processed_event_id` trong cùng transaction với cập nhật dữ liệu đích).
- Nếu gọi email provider, kiểm tra nhà cung cấp có hỗ trợ idempotency key hoặc cơ chế tránh gửi lặp hay không. Nếu không, không thể khẳng định email sẽ chỉ được gửi một lần trong mọi tình huống.
- Lưu số lần thử, thời điểm thử kế tiếp, kết quả và lỗi có thể vận hành; dùng **backoff** và giới hạn retry để tránh gây áp lực lên hệ bên ngoài.
- Sau ngưỡng thất bại phù hợp, chuyển tác vụ sang trạng thái cần xử lý/thử lại có kiểm soát; không âm thầm xóa event.
- Phân biệt **đã ghi vào outbox**, **đã publish**, **bên nhận đã xử lý** và **email đã được gửi/được người nhận nhận**: chúng là những sự kiện khác nhau.

**Ví dụ yêu cầu phi chức năng cần thống nhất:** “95% email được gửi đi trong 2 phút sau khi enrollment được chấp nhận, các email lỗi phải xuất hiện trên dashboard vận hành”. Đây là **ví dụ minh họa**, không phải SLA mặc định. Chủ sản phẩm và vận hành cần chọn mục tiêu, giới hạn retry, thời gian lưu event và quy trình xử lý ngoại lệ.

## 9. Khi ranh giới nhất quán vượt sang dịch vụ khác

Giả sử danh sách chỗ được quản lý bởi **Course Inventory Service**, còn Enrollment Service có database riêng. Không thể mặc định dùng một transaction SQL thông thường để cập nhật đồng thời hai database và gửi message. Khi đó phải **thay đổi mô hình nghiệp vụ**, không chỉ đổi `AcceptanceUnitOfWork` thành một HTTP client.

Một phương án là **reservation workflow**:

~~~mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Reserving: Gửi yêu cầu giữ chỗ
    Reserving --> Accepted: Inventory xác nhận reservation
    Reserving --> Rejected: Hết chỗ
    Reserving --> Reviewing: Timeout / chưa rõ kết quả
    Reviewing --> Accepted: Đối soát thấy đã giữ chỗ
    Reviewing --> Rejected: Hết thời hạn / hủy reservation
    Accepted --> [*]
    Rejected --> [*]
~~~

Các bước minh họa:

1. Enrollment Service tạo trạng thái **pending/reserving** và phát yêu cầu giữ chỗ với `reservationId` duy nhất.
2. Inventory Service **độc quyền sở hữu số chỗ** và quyết định giữ chỗ nguyên tử trong database của nó, đồng thời xử lý lặp cùng `reservationId`.
3. Enrollment Service nhận kết quả, chuyển sang **accepted** hoặc **rejected**; nếu không có phản hồi, giữ trạng thái **đang xác minh**, truy vấn/đối soát hoặc retry an toàn.
4. Reservation có quy tắc **hết hạn và giải phóng**, tránh giữ chỗ vô hạn khi workflow không tiếp tục.
5. Nếu các bước sau thất bại, thiết kế hành động **compensation** phù hợp: giải phóng reservation, hủy ghi danh hoặc để bộ xử lý phục hồi hoàn tất, tùy cam kết với học viên.

Ở phương án này, I1 “không vượt capacity” phải được **Inventory Service bảo đảm mạnh tại nguồn sở hữu chỗ**. Trạng thái enrollment có thể hội tụ trễ; UI cần thể hiện **pending/reserving** thay vì tuyên bố accepted trước khi có bảo đảm giữ chỗ.

| Lựa chọn | Khi phù hợp | Điểm cần trả giá |
| --- | --- | --- |
| **Một transaction trong một database** | Các dữ liệu cùng quyền sở hữu, cần cập nhật nguyên tử và tải phù hợp | Khóa, tranh chấp, scale write và phụ thuộc transaction store |
| **Atomic conditional update / optimistic version** | Muốn bảo vệ một cập nhật tranh chấp cao mà không giữ lock dài | Phải kiểm tra affected rows, retry conflict và chứng minh không mất cập nhật |
| **Reservation + saga/process manager** | Nhiều hệ sở hữu dữ liệu riêng, không có transaction chung | Trạng thái trung gian, eventual consistency, timeout, compensation và observability |
| **Eventual read model** | Dashboard, tìm kiếm, số liệu tổng hợp có thể trễ | Cần SLA độ trễ, quy trình rebuild/đối soát và UI phù hợp |

**Saga không tự cung cấp atomicity giữa các service.** Nó điều phối một chuỗi transaction cục bộ và hành động bù trừ. Compensation không bảo đảm có thể xóa sạch mọi hệ quả của bước trước: email đã gửi, tiền đã ghi nhận hoặc thông báo bên ngoài có thể không “thu hồi” được.

## 10. Phân tích lỗi bằng bảng trạng thái và tiêu chí nghiệm thu

Khi làm việc với phân tích viên nghiệp vụ, chủ sản phẩm và vận hành, nên tạo một bảng nhỏ cho **mỗi tác vụ quan trọng**:

| Câu hỏi | Câu trả lời mẫu cho chấp nhận ghi danh |
| --- | --- |
| Trạng thái đầu vào hợp lệ? | Enrollment pending, CourseOffering tồn tại, học viên được phép |
| Cam kết ngay khi báo thành công? | Enrollment accepted và một chỗ được giữ, không vượt capacity |
| Thay đổi nào phải nguyên tử? | acceptedCount, trạng thái enrollment, outbox event |
| Việc nào được phép hoàn tất sau? | Email, read model, thống kê |
| Yêu cầu trùng được xử lý ra sao? | Cùng enrollment accepted trả kết quả accepted; không tăng count thêm |
| Nếu mất phản hồi sau commit? | Client truy vấn theo enrollmentId hoặc gửi lại lệnh idempotent |
| Nếu hết chỗ/không có quyền? | Trả lỗi nghiệp vụ, không đổi dữ liệu, không tạo event |
| Nếu outbox bị backlog? | Dữ liệu nguồn vẫn đúng, worker retry, cảnh báo khi quá ngưỡng |
| Nếu hai yêu cầu chiếm chỗ cuối? | Chỉ một thành công; có integration test concurrency |
| Ai xử lý kẹt dài hạn? | Quy định owner vận hành, ngưỡng cảnh báo, công cụ đối soát |

### 10.1. Tiêu chí nghiệm thu viết theo kết quả quan sát được

Ví dụ các tiêu chí có thể chuyển thành automated tests và giám sát:

- **AC1:** Với một chỗ còn trống và hai học viên đồng thời yêu cầu, sau khi hệ thống ổn định chỉ có **một** enrollment được chấp nhận, count không vượt capacity.
- **AC2:** Khi request bị gửi lặp vì mất phản hồi, chỗ chỉ được giữ một lần; kết quả sau lặp có thể xác nhận accepted mà không ghi thêm sự kiện.
- **AC3:** Nếu transaction ghi outbox thất bại, trạng thái accepted và acceptedCount **không commit**.
- **AC4:** Nếu email provider tạm ngừng, việc đã chấp nhận vẫn tồn tại; outbox giữ tác vụ để thử lại hoặc báo lỗi vận hành theo chính sách.
- **AC5:** Nếu actor không sở hữu enrollment, use case không thay đổi trạng thái ngay cả khi lệnh được gọi từ CLI/message consumer thay vì HTTP.
- **AC6:** Khi một trạng thái nghiệp vụ mới xuất hiện, API/client chỉ đưa ra kết quả đã xác minh; không âm thầm biến “chưa rõ” thành “thất bại chắc chắn”.

Các tiêu chí trên có thể kiểm thử ở **nhiều tầng**: unit test chính sách, integration test transaction/concurrency, contract test cho message, test xử lý retry và end-to-end test cho hành trình học viên. Không nên bắt một loại test duy nhất gánh toàn bộ bảo đảm.

### 10.2. Quan sát và đối soát sau khi triển khai

Với các luồng có rủi ro cao, cần khả năng trả lời “điều gì đã xảy ra?” qua những định danh ổn định:

- **Correlation/request ID** để theo dõi yêu cầu từ HTTP đến use case và worker.
- **Enrollment ID / reservation ID / event ID** để đối soát kết quả và loại bỏ xử lý lặp.
- **Metric** về số chỗ còn lại, số lệnh bị từ chối, transaction conflict, outbox backlog, retry và độ tuổi event chưa xử lý.
- **Log có cấu trúc** ghi loại lỗi, hành động, thời điểm và trạng thái; tránh ghi token xác thực hoặc dữ liệu cá nhân không cần thiết.
- **Job đối soát** kiểm tra bất biến, ví dụ so sánh acceptedCount với số enrollment accepted khi nguồn dữ liệu cho phép, tìm event chưa được phát/được xử lý.

Khi phát hiện lệch count, không nên tự sửa bằng một script không có phân tích nguồn gốc; cần xác định **nguồn dữ liệu đúng**, tác động của việc cập nhật và cách giữ bất biến trong lúc sửa.

## 11. Những lỗi thiết kế cần tránh

### 11.1. Đưa quyết định nhất quán vào controller hoặc ORM hook

Controller kiểm tra `acceptedCount < capacity` rồi gọi hai API save có thể hoạt động khi thử tuần tự nhưng sai dưới tải đồng thời. Entity/use case phải phát biểu **quy tắc**, port nêu **bảo đảm dữ liệu cần có**, còn adapter triển khai an toàn với lưu trữ cụ thể.

### 11.2. Coi mỗi repository.save là một transaction độc lập đủ dùng

Hai lần save độc lập có thể tạo acceptedCount tăng nhưng enrollment chưa accepted hoặc ngược lại. Nếu I2 đòi nguyên tử, phải thiết kế transaction boundary rõ ràng và kiểm tra rollback.

### 11.3. Gửi email bên trong transaction database

Giữ khóa trong khi chờ hệ thống ngoài làm tăng độ trễ và contention. Gửi thành công cũng không rollback được email khi transaction DB thất bại. Dùng outbox khi cần kết hợp sự kiện bền vững với commit.

### 11.4. Retry mù quáng khi gặp timeout

Một timeout sau commit không chứng minh tác vụ chưa thực hiện. Mỗi lệnh cần **business operation ID / idempotency key** ổn định, quy tắc xử lý trùng và cách truy vấn kết quả cuối.

### 11.5. Giả định “exactly once delivery” chỉ nhờ message broker

Broker, worker và downstream service có thể retry, redeliver hoặc mất acknowledgment. Cần **xử lý idempotent, dedup và kiểm thử failure window**. Nếu API ngoài không hỗ trợ dedup, phải nói rõ giới hạn.

### 11.6. Tách service theo tầng kỹ thuật mà không xét ownership dữ liệu

Ví dụ một service chỉ sở hữu CourseOffering count, service khác sở hữu Enrollment nhưng cả hai luôn cần cập nhật nguyên tử. Việc tách này có thể buộc triển khai reservation/saga phức tạp. Phải làm rõ bounded context và nơi thực thi bất biến trước khi chọn deployment boundary.

### 11.7. Dùng eventual consistency cho điều kiện không được phép sai

Dashboard trễ vài giây có thể chấp nhận; **bán vượt chỗ** khi chỉ còn một chỗ thì không. Mỗi trường dữ liệu cần phân loại mức nhất quán theo tác động thực, không áp một lựa chọn cho toàn hệ thống.

## 12. Checklist thực hành khi phân tích một use case

1. **Xác định trạng thái và hành động:** entity nào tham gia, trạng thái nào hợp lệ, ai được gọi, khi nào coi là thành công?
2. **Viết bất biến bằng câu kiểm chứng được:** sau commit điều gì bắt buộc đúng, kể cả hai lệnh chạy đồng thời?
3. **Vẽ đường đi của mỗi lệnh và điểm commit:** thao tác nào nằm trong transaction, thao tác nào tới hệ ngoài, điểm nào có thể crash?
4. **Chọn nguồn sở hữu dữ liệu:** bất biến được bảo vệ ở đâu, có thể giữ cùng transaction không, cần reservation hay workflow không?
5. **Thiết kế trạng thái trung gian:** pending, reserving, accepted, rejected hoặc needs_reconciliation có ý nghĩa gì với người dùng?
6. **Xác định idempotency và retry:** khóa ổn định là gì, trùng request/event ảnh hưởng ra sao, timeout sau commit xử lý thế nào?
7. **Xác định compensation và vận hành:** nếu đã commit một phần thì hành động tiếp theo là gì, ai chịu trách nhiệm, khi nào cảnh báo?
8. **Viết acceptance criteria và test theo rủi ro:** unit test chính sách, integration test cạnh tranh/rollback, contract test và kiểm thử thất bại phân tán.

### Câu hỏi vận dụng

1. Một khóa học còn một chỗ; hai HTTP request cùng thấy count bằng 29/30 và đều gọi `save()`. Vì sao unit test từng request riêng lẻ chưa chứng minh I1?
2. Enrollment đã accepted nhưng email provider đang lỗi. Có nên rollback trạng thái accepted không? Điều gì quyết định câu trả lời?
3. Client gửi lệnh, server commit thành công nhưng response bị mất. Client nên dùng định danh nào để xác minh hoặc retry?
4. Nếu Course Inventory và Enrollment là hai service có database riêng, ai phải bảo vệ invariant “không bán vượt chỗ”, và UI thể hiện trạng thái nào trước khi có xác nhận reservation?
5. Vì sao transactional outbox không đồng nghĩa email sẽ chỉ được gửi chính xác một lần?

**Gợi ý phân tích:** (1) cần kiểm tra transaction isolation/atomic update khi cạnh tranh thật; (2) theo cam kết nghiệp vụ, thông thường email là tác động sau commit được retry; (3) enrollment ID và/hoặc operation ID ổn định; (4) nguồn sở hữu sức chứa bảo đảm I1, enrollment hiển thị pending/reserving; (5) crash giữa gửi và ghi nhận kết quả có thể dẫn tới gửi lặp.

## 13. Kết luận

Xác định **ranh giới nhất quán** bắt đầu bằng việc đặt câu hỏi nghiệp vụ: điều gì phải luôn đúng, những thay đổi nào phải commit cùng nhau, thành phần nào sở hữu dữ liệu và những lỗi nào có thể xảy ra ở từng điểm. Clean Architecture giúp chuyển các yêu cầu đó thành **chính sách trong entity/use case** và **hợp đồng port ở phía trong**, để database adapter, transaction manager và worker thực hiện chúng mà không làm core phụ thuộc framework.

Một hệ thống dễ thay đổi không chỉ có dependency hướng đúng: nó còn phải **an toàn khi chạy đồng thời, có cách xử lý kết quả chưa chắc chắn, và có thể phục hồi sau lỗi từng phần**. Phân tích rõ bất biến, transaction, eventual consistency, idempotency, outbox, saga và các tiêu chí nghiệm thu giúp việc thiết kế entity, boundary, adapter và composition root có căn cứ, đồng thời chỉ ra những kiểm thử cần thực hiện với hạ tầng thật.
