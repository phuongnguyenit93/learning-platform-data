# Xác định kích thước use case và chia nhỏ theo trách nhiệm có ý nghĩa

## 1. Vấn đề: một use case nên lớn đến đâu?

Trong nền tảng học tập, người học có thể **gửi đăng ký khóa học**, quản trị viên có thể **phê duyệt**, người học có thể **hủy**, và hệ thống có thể **cấp chứng nhận** sau khi đủ điều kiện. Một cách triển khai thường gặp là viết một lớp `EnrollmentService` chứa tất cả các thao tác từ kiểm tra input, đọc database, áp dụng quy tắc, lưu trạng thái, phát sự kiện đến gửi email.

Đối lập với lớp quá lớn là một hệ thống có hàng chục lớp như `ValidateStudentUseCase`, `LoadCourseUseCase`, `CheckPublishedUseCase`, `CreateEnrollmentRowUseCase`. Mỗi lớp làm một bước kỹ thuật rất nhỏ nhưng không có mục tiêu nghiệp vụ trọn vẹn. Muốn hiểu hành động “đăng ký khóa học”, người đọc phải theo dõi một chuỗi dài các use case phụ thuộc lẫn nhau.

**Cả hai thái cực đều làm mờ ý định kiến trúc.** Clean Architecture không định nghĩa kích thước use case bằng số dòng, số lớp, số bảng hoặc số endpoint. Một use case có trách nhiệm **điều phối một mục tiêu ứng dụng có ý nghĩa đối với tác nhân**, dùng domain để thực hiện chính sách và dùng các port để tương tác với thế giới bên ngoài.

Bài thuộc chương **Use case**, tập trung vào lựa chọn **độ hạt (granularity)** và **ranh giới trách nhiệm**. Sau bài, người học có thể:

1. Xác định một use case dựa trên mục tiêu, tác nhân, kết quả và chính sách thay vì tên phương thức HTTP.
2. Nhận diện dấu hiệu một use case quá lớn hoặc bị chia quá nhỏ.
3. Tách domain policy, thao tác nội bộ và use case có kết quả độc lập.
4. Chọn ranh giới phù hợp với phân quyền, transaction, lỗi, idempotency và xử lý bất đồng bộ.
5. Thiết kế use case hướng vào domain, định nghĩa port ở vùng trong và lắp adapter qua composition root.
6. Kiểm thử từng use case mà không bị buộc phải khởi động giao diện, database hoặc framework.

Ví dụ xuyên suốt là quy trình đăng ký khóa học của một nền tảng học tập. Các quy tắc được nêu là **giả định minh họa**, cần được xác nhận với người hiểu nghiệp vụ nếu triển khai thật.

## 2. Use case là một mục tiêu ứng dụng, không phải một thủ thuật kỹ thuật

Một use case trả lời câu hỏi:

> **Tác nhân nào yêu cầu hệ thống đạt kết quả nghiệp vụ gì, trong những điều kiện nào, và kết quả đó được xác nhận ra sao?**

Ví dụ:

- `SubmitEnrollment` — người học yêu cầu đăng ký một khóa học.
- `ApproveEnrollment` — người quản lý có quyền phê duyệt một đăng ký đang chờ.
- `CancelEnrollment` — người học hoặc quản lý hủy một đăng ký theo chính sách.
- `IssueCertificate` — hệ thống cấp chứng nhận khi người học đã đủ điều kiện.

Các tên này gợi lên **động từ nghiệp vụ và đối tượng được tác động**. Chúng giúp người đọc hiểu hệ thống làm gì, ngay cả khi thay web framework hoặc database.

Một use case thường chịu trách nhiệm:

- Nhận dữ liệu đầu vào ở dạng độc lập với giao thức, với actor/context đáng tin cậy.
- Xác định dữ kiện cần có và lấy chúng qua các **port**.
- Áp dụng chính sách thuộc domain bằng entity, value object hoặc domain service.
- Điều phối thứ tự thực hiện và tương tác với port lưu trữ/tích hợp.
- Xác định kết quả ứng dụng rõ ràng, gồm thành công, bị từ chối, xung đột hoặc không tìm thấy.
- Xác lập ranh giới nhất quán mà mục tiêu nghiệp vụ cần, cùng với adapter và các cơ chế thực thi tương ứng.

Một use case **không** nên tự viết SQL, tạo HTTP response, dùng request object của framework, hoặc chứa tất cả logic domain chỉ vì nó “điều khiển luồng xử lý”.

### 2.1. Đừng nhầm use case với endpoint

Một hành động nghiệp vụ có thể được kích hoạt từ REST, GraphQL, CLI hoặc một job nền. Ví dụ cả HTTP `POST /enrollments` và CLI quản trị đều có thể gọi `SubmitEnrollment` nếu chúng thực sự có cùng chính sách và kết quả.

Ngược lại, một endpoint kiểu `POST /courses/:id/actions` có thể chứa nhiều hành động khác nhau. Không nên ép tất cả vào một use case chỉ vì dùng chung đường dẫn.

Cũng không nhất thiết mỗi HTTP GET phải tương ứng một lớp use case riêng: một truy vấn đọc đơn giản có thể có query handler/application boundary gọn nhẹ. Điều quan trọng là **mục tiêu và trách nhiệm** chứ không phải hình dạng URL.

### 2.2. Đừng nhầm use case với entity hoặc domain service

| Thành phần | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Entity / Value Object** | Trạng thái và giá trị nghiệp vụ nào hợp lệ? | `Course.ensureAcceptingAt(nowMs)`, `Enrollment.approve()` |
| **Domain Service / Policy** | Quy tắc nghiệp vụ nào đúng trên dữ kiện đã có? | `evaluateEnrollmentEligibility(facts)` |
| **Use Case / Application** | Hoàn thành mục tiêu người dùng bằng những bước nào? | `SubmitEnrollment.execute(input)` |
| **Port** | Vùng trong yêu cầu khả năng bên ngoài với hợp đồng gì? | `EnrollmentRegistrar.registerOnce(...)` |
| **Adapter** | Thực hiện I/O/giao thức cụ thể thế nào? | `PostgresEnrollmentRegistrar`, `EnrollmentHttpController` |
| **Composition Root** | Nối implementation nào với các port khi chạy? | Khởi tạo use case với adapter PostgreSQL và clock |

Nếu chỉ cần tính một biểu thức từ dữ liệu đã sẵn có, thường không cần một use case mới: hãy cân nhắc domain method hoặc hàm thuần. Nếu cần một hành động có đầu vào, đầu ra, phân quyền và hiệu ứng nghiệp vụ trọn vẹn, đó là ứng viên use case.

## 3. “Kích thước” gồm nhiều chiều chứ không chỉ số dòng code

Hai use case có thể cùng dài 80 dòng nhưng khác nhau hoàn toàn về trách nhiệm. Khi xác định độ hạt, nên xem xét nhiều chiều:

| Chiều đánh giá | Câu hỏi gợi mở | Dấu hiệu cần cân nhắc tách |
| --- | --- | --- |
| **Mục tiêu** | Có một kết quả nghiệp vụ chính không? | Có hai mục tiêu có thể hoàn tất độc lập |
| **Tác nhân và quyền** | Ai yêu cầu, quyền nào được kiểm tra? | Một luồng do người học thực hiện, luồng khác chỉ quản trị viên |
| **Điểm kích hoạt** | Các hành động khởi đầu từ sự kiện/lệnh nào? | Một phần chạy theo yêu cầu, phần khác theo lịch/sự kiện |
| **Vòng đời** | Các hành động có nằm ở những giai đoạn khác nhau? | Gửi đăng ký hôm nay, phê duyệt sau vài ngày |
| **Kết quả** | Thành công được định nghĩa là gì? | “Đã đăng ký” khác “Đã cấp chứng nhận” |
| **Tính nhất quán** | Những thay đổi nào phải thành công cùng nhau? | Hai bước cần transaction độc lập hoặc eventual consistency |
| **Quy tắc biến động** | Chính sách có lý do thay đổi khác nhau không? | Quy tắc hủy và quy tắc cấp chứng nhận thay đổi độc lập |
| **Lỗi và retry** | Lỗi của một phần có được xử lý mà không đảo ngược phần khác? | Email lỗi không được làm hỏng đăng ký đã commit |
| **Khả năng quan sát** | Có cần trạng thái và kết quả riêng cho tác vụ? | Việc gửi thông báo cần theo dõi/retry riêng |
| **Khả năng tái sử dụng** | Nhiều mục tiêu dùng chung phép quyết định hay cùng một quy trình? | Chỉ cần dùng chung domain policy, không nhất thiết gọi lại use case |

**Không dùng số dòng làm luật cứng** như “mọi use case dưới 100 dòng”. Một use case có một mục tiêu rõ ràng nhưng cần nhiều port vẫn có thể hợp lý. Ngược lại, một lớp 30 dòng phối hợp hai quy trình không liên quan đã có dấu hiệu chia sai.

## 4. Phác họa hợp đồng trước khi tạo class

Một cách hữu ích là ghi **thẻ use case** với các trường ngắn gọn.

~~~text
Tên: SubmitEnrollment
Tác nhân chính: Người học đã xác thực
Trigger: Yêu cầu đăng ký một khóa học
Mục tiêu: Có một lượt đăng ký hợp lệ (hoặc xác định đã đăng ký)
Điều kiện trước: Actor hợp lệ; khóa học có tồn tại
Chính sách: Khóa học nhận đăng ký; giới hạn/điều kiện theo sản phẩm
Dữ kiện cần: Course, actor, thời điểm, trạng thái đăng ký hiện tại
Kết quả: created | already-exists | rejected | conflict
Side effect chính: Ghi bản đăng ký một lần, không trùng
Hợp đồng nhất quán: Chống trùng khi request đồng thời
Sau khi hoàn tất: Có thể phát sự kiện để gửi email
Ngoại lệ: NotFound, NotAuthorized, NotOpen, ConcurrentChange
~~~

Thẻ này giúp nhận ra các đường biên: kết quả “đăng ký đã tạo” là độc lập với việc email gửi thành công, trong khi không tạo trùng là điều kiện trực tiếp của chính thao tác đăng ký.

Một use case tốt không cần chứa mọi câu trả lời trong một class. Nó **sở hữu việc điều phối** và thể hiện hợp đồng; các quy tắc thuần thuộc domain, còn cơ chế I/O ở adapter.

### Kết quả quan sát được quan trọng hơn tên class

Nếu `CheckEnrollmentEligibility` chỉ trả boolean để `SubmitEnrollment` gọi rồi bỏ đi, nhiều khả năng đây nên là **domain policy**. Nhưng nếu người học có mục tiêu độc lập là **xem trước điều kiện được tham gia trước khi đăng ký**, một use case truy vấn `PreviewEnrollmentEligibility` có giá trị riêng: nó có actor, đầu ra giải thích được và không có tác dụng ghi.

Cùng một phép tính miền có thể được chia sẻ, nhưng **xem trước** không thay thế việc xác minh lại khi **ghi đăng ký thật** vì dữ liệu và thời gian có thể thay đổi.

## 5. Dấu hiệu use case quá lớn và quá nhỏ

### 5.1. Use case quá lớn

Một class `LearningManagementUseCase` có methods:

~~~typescript
class LearningManagementUseCase {
  async registerStudent(/* ... */) { /* ... */ }
  async approveRegistration(/* ... */) { /* ... */ }
  async cancelRegistration(/* ... */) { /* ... */ }
  async gradeExam(/* ... */) { /* ... */ }
  async issueCertificate(/* ... */) { /* ... */ }
  async sendNewsletter(/* ... */) { /* ... */ }
}
~~~

Class có nhiều lý do thay đổi: chính sách hủy, cách chấm điểm, quyền phê duyệt, kênh thông báo và quy tắc chứng nhận. Các tác nhân và trạng thái thành công khác nhau. Nếu class còn dùng một transaction khổng lồ, những bước có thể độc lập sẽ bị buộc chung vòng đời.

Dấu hiệu điển hình:

- Nhiều nhánh `if (action === "approve") ... else if (action === "cancel")`.
- Constructor có rất nhiều dependency mà mỗi method chỉ dùng một phần.
- Mọi thay đổi quy tắc phải sửa và kiểm thử một lớp “đầu mối” chung.
- Quyền, lỗi và retry của các mục tiêu bị trộn.
- Một tác vụ hậu giao dịch gây thất bại cả hành động chính.
- Không thể giải thích “thành công” bằng một câu nghiệp vụ.

### 5.2. Use case quá nhỏ

Một luồng đăng ký bị chia thành:

~~~text
ValidateStudentInputUseCase
  -> FindCourseUseCase
  -> CheckCoursePublishedUseCase
  -> CheckCourseDeadlineUseCase
  -> InsertEnrollmentUseCase
  -> BuildEnrollmentResponseUseCase
~~~

Các tên trên là **các bước của một mục tiêu**, không phải sáu mục tiêu độc lập. Việc tạo một use case cho mỗi bước có thể gây:

- Call graph dài, khó theo dõi và khó quyết định nơi sở hữu transaction.
- Phân quyền bị lặp hoặc bỏ sót giữa các bước.
- Khó bảo đảm toàn bộ tiến trình dùng cùng snapshot dữ liệu.
- Nhiều abstraction và DTO chỉ để truyền tiếp dữ liệu.
- Các “use case” thấp hơn bị tái sử dụng ngoài bối cảnh mà không có guard đầy đủ.

Thay vào đó, giữ một `SubmitEnrollment` điều phối và tách phần nhỏ thành **helper private**, **domain policy**, **value object** hoặc **port** tùy trách nhiệm.

### 5.3. Một phép thử nhanh

Nếu có thể nói “người dùng đã hoàn thành **X**” sau khi gọi thành phần, và **X** có điều kiện thành công/thất bại riêng, nó là ứng viên use case. Nếu chỉ nói “đã đọc bảng”, “đã validate một field” hoặc “đã chuyển DTO”, đó thường là bước triển khai của use case khác.

Đây là heuristic, không phải luật tuyệt đối. Một job quản trị như **đối soát các đăng ký** có thể là mục tiêu của tác nhân hệ thống, dù không có người bấm nút.

## 6. Khám phá ranh giới bằng kịch bản và vòng đời

Với quy trình đăng ký khóa học, hãy liệt kê các ý định theo thời gian:

| Ý định/kịch bản | Tác nhân | Kết quả chính | Nên là use case riêng? |
| --- | --- | --- | --- |
| Gửi đăng ký | Người học | Đăng ký được tạo hoặc xác nhận đã tồn tại | **Có — SubmitEnrollment** |
| Xem trạng thái đăng ký | Người học | Nhận dữ liệu hiển thị | **Query handler/application query riêng khi có giá trị** |
| Phê duyệt đăng ký đang chờ | Người quản lý | `PENDING → ACTIVE` | **Có — ApproveEnrollment** |
| Từ chối đăng ký | Người quản lý | `PENDING → REJECTED` | **Có — RejectEnrollment** nếu có quy tắc/kết quả riêng |
| Hủy đăng ký | Người học/quản lý | Đăng ký được hủy hợp lệ | **Có — CancelEnrollment** |
| Đánh giá tiến độ và hoàn thành | Người học/hệ thống | `ACTIVE → COMPLETED` | **Có — CompleteEnrollment** |
| Tính “khóa học đã công bố?” | Domain | Một quyết định đúng/sai | **Không — method/policy miền** |
| Ghi bản đăng ký vào DB | Persistence adapter | Bản ghi được lưu | **Không — implementation của port** |
| Gửi email thông báo sau đăng ký | Consumer/job | Email được gửi hoặc đưa vào hàng đợi | **Không nhất thiết cùng use case đăng ký**; là tác vụ riêng có thể dùng handler |
| Cấp chứng nhận | Người học/hệ thống | Chứng nhận được cấp theo chính sách | **Có — IssueCertificate** |

Bảng này cho thấy **ranh giới use case không trùng ranh giới bảng dữ liệu**. Nhiều use case có thể tác động cùng entity `Enrollment`, nhưng được kích hoạt bởi các ý định khác nhau và chịu quy tắc vòng đời khác nhau.

### Quyền và thời gian là hai tín hiệu chia mạnh

- **SubmitEnrollment** do người học thực hiện ngay; phản hồi tạo/không tạo phải rõ.
- **ApproveEnrollment** do người có quyền thực hiện sau đó; có thể kéo dài nhiều ngày từ lúc gửi.
- **CompleteEnrollment** do hệ thống hoặc người học kích hoạt khi tiến độ đủ.

Gộp cả ba vào một lệnh “xử lý đăng ký” làm ẩn quyền, điều kiện trước và thời điểm hiệu lực. Tách theo ý định giúp mỗi use case nói rõ một chính sách của application.

## 7. Quy trình ra quyết định về độ hạt

Khi đề xuất tách một nhóm code thành use case mới, có thể theo cây quyết định:

~~~mermaid
flowchart TD
    S["Một nhóm hành vi đang nằm trong use case"] --> Q1{"Có mục tiêu nghiệp vụ riêng<br/>với kết quả quan sát được?"}
    Q1 -->|"Không"| Q2{"Đó là quy tắc miền<br/>trên dữ kiện đã có?"}
    Q2 -->|"Có"| D["Entity method / Domain policy"]
    Q2 -->|"Không"| H["Helper nội bộ, mapping hoặc Port/Adapter"]
    Q1 -->|"Có"| Q3{"Có actor, thời điểm, quyền<br/>hoặc kết quả độc lập?"}
    Q3 -->|"Có"| N["Cân nhắc use case riêng"]
    Q3 -->|"Chưa rõ"| Q4{"Hai phần phải cùng một ranh giới<br/>nhất quán để hoàn thành mục tiêu?"}
    Q4 -->|"Có"| U["Giữ một use case điều phối;<br/>tách trách nhiệm thành phần trong"]
    Q4 -->|"Không"| N
    N --> V["Kiểm tra hợp đồng, transaction,<br/>retry và khả năng kiểm thử"]
    U --> V
    D --> V
    H --> V
~~~

**Tách code thành class không đồng nghĩa phải tách thành use case.** Nhiều helper và domain service có thể tồn tại trong cùng một use case. Ngược lại, hai use case có thể dùng chung một policy mà không phải gọi nhau.

### Đặt câu hỏi về “quyền sở hữu kết quả”

Ví dụ, người quản trị phải **phê duyệt** và sau đó hệ thống gửi thông báo. Nếu email lỗi, người quản trị có muốn phê duyệt bị hủy không? Thường câu trả lời là không. Điều đó gợi ý hành động phê duyệt hoàn tất khi trạng thái được lưu, còn thông báo có vòng đời lỗi/retry riêng.

Nếu một thao tác gồm cập nhật sức chứa và tạo đăng ký, nhưng **cả hai phải đúng hoặc không tạo gì**, chúng có thể thuộc cùng hợp đồng transaction của use case đăng ký, dù triển khai bên trong có nhiều bước.

## 8. Một kiến trúc mẫu trước khi xem code

~~~mermaid
flowchart LR
    W["Web / CLI Adapter"] --> S["SubmitEnrollment<br/>Use Case"]
    A["Admin Adapter"] --> P["ApproveEnrollment<br/>Use Case"]
    S --> C["Course<br/>Domain Entity"]
    P --> E["Enrollment<br/>Domain Entity"]
    S --> RC["CourseCatalog<br/>Port"]
    S --> RW["EnrollmentRegistrar<br/>Port"]
    P --> RP["EnrollmentRepository<br/>Port"]
    P --> RA["CourseApprovalAccess<br/>Port"]
    AC["Persistence Adapter"] -.-> RC
    AW["Registration Adapter"] -.-> RW
    AP["Persistence Adapter"] -.-> RP
    AA["Authorization Adapter"] -.-> RA
~~~

Các mũi tên từ adapter tới port biểu diễn **source dependency** của implementation vào interface. `SubmitEnrollment` và `ApproveEnrollment` khác nhau về mục tiêu và quyền, nhưng đều có thể dùng entity/domain ở vòng trong.

Composition root tạo các adapter cụ thể, đưa chúng vào constructor use case. Domain không import framework, ORM hoặc những use case ở phía application. Khi đổi database, thông thường cần sửa adapter và bootstrap, không cần đổi chính sách đăng ký.

## 9. Ví dụ domain: đặt quy tắc ở đúng chủ thể

Để tập trung vào kích thước use case, ta dùng hai entity đơn giản: `Course` bảo vệ điều kiện mở đăng ký; `Enrollment` bảo vệ chuyển trạng thái khi phê duyệt. Các kiểu lỗi dưới đây dùng mã miền, không dùng HTTP status.

~~~typescript
// domain/rules.ts
export class DomainRuleError extends Error {
  constructor(public readonly code: string) {
    super(code);
    this.name = "DomainRuleError";
  }
}

export class Course {
  constructor(
    public readonly id: string,
    private readonly status: "DRAFT" | "PUBLISHED" | "ARCHIVED",
    private readonly enrollmentClosesAtMs: number
  ) {
    if (!id.trim() || !Number.isSafeInteger(enrollmentClosesAtMs)) {
      throw new DomainRuleError("INVALID_COURSE");
    }
  }

  ensureAcceptingEnrollmentAt(nowMs: number): void {
    if (!Number.isSafeInteger(nowMs)) {
      throw new DomainRuleError("INVALID_TIME");
    }
    if (this.status !== "PUBLISHED") {
      throw new DomainRuleError("COURSE_NOT_PUBLISHED");
    }
    // Trong ví dụ này: tại đúng thời điểm hạn chót vẫn được đăng ký.
    if (nowMs > this.enrollmentClosesAtMs) {
      throw new DomainRuleError("ENROLLMENT_CLOSED");
    }
  }
}

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly studentId: string,
    public readonly courseId: string,
    private currentStatus: "PENDING" | "ACTIVE" | "CANCELLED" | "REJECTED"
  ) {}

  static restore(data: {
    id: string;
    studentId: string;
    courseId: string;
    status: "PENDING" | "ACTIVE" | "CANCELLED" | "REJECTED";
  }): Enrollment {
    if (!data.id.trim() || !data.studentId.trim() || !data.courseId.trim()) {
      throw new DomainRuleError("INVALID_ENROLLMENT");
    }
    if (!["PENDING", "ACTIVE", "CANCELLED", "REJECTED"]
          .includes(data.status)) {
      throw new DomainRuleError("INVALID_ENROLLMENT_STATUS");
    }
    return new Enrollment(
      data.id, data.studentId, data.courseId, data.status
    );
  }

  get status() {
    return this.currentStatus;
  }

  approve(): void {
    if (this.currentStatus !== "PENDING") {
      throw new DomainRuleError("APPROVAL_NOT_ALLOWED");
    }
    this.currentStatus = "ACTIVE";
  }
}
~~~

Ví dụ rút gọn. Trong dự án thật, factory/restore cần kiểm tra **runtime data đến từ adapter**, tránh tin mù vào type TypeScript; entity cũng có thể cần version, người phê duyệt và các timestamp theo chính sách đã xác nhận.

Hai method `ensureAcceptingEnrollmentAt` và `approve` là **hành vi domain**, không nên tách thành `CheckCourseOpenUseCase` hoặc `ChangeEnrollmentStatusUseCase`. Chúng không có tác nhân hoặc kết quả ứng dụng độc lập; chúng phục vụ những use case lớn hơn.

## 10. Use case thứ nhất: SubmitEnrollment

### 10.1. Hợp đồng độc lập với HTTP và database

Giả sử sản phẩm quy định:

- Người học chỉ đăng ký cho **chính mình** qua luồng tự phục vụ này.
- Khóa học phải đang công bố và còn trong thời hạn nhận đăng ký.
- Mỗi cặp người học–khóa học có tối đa một bản ghi đăng ký.
- Khi khóa học được cập nhật đồng thời, không được ghi dựa trên phiên bản cũ mà không xác định lại chính sách.

Use case dùng ba port: đọc Course, lấy thời gian, và lưu đăng ký nguyên tử.

~~~typescript
// application/submit-enrollment.ts
import { Course } from "../domain/rules";

export interface CourseCatalog {
  getById(courseId: string): Promise<
    { course: Course; revision: number } | null
  >;
}

export interface Clock {
  nowMs(): number;
}

export type RegistrationOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-exists"; enrollmentId: string }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  // Hợp đồng adapter:
  // 1. Không tạo bản ghi trùng cho một cặp student/course.
  // 2. Chỉ ghi nếu version Course đã kiểm tra còn đúng.
  // 3. Hai điều kiện phải được thực hiện atomically khi lưu.
  registerOnce(input: {
    studentId: string;
    courseId: string;
    expectedCourseRevision: number;
  }): Promise<RegistrationOutcome>;
}

export type SubmitEnrollmentInput = {
  actorId: string;    // Do biên xác thực cung cấp, không tin body HTTP.
  studentId: string;
  courseId: string;
};

export type SubmitEnrollmentResult =
  | { status: "created"; enrollmentId: string }
  | { status: "already-exists"; enrollmentId: string }
  | { status: "not-found" }
  | { status: "not-authorized" }
  | { status: "conflict" };

export class SubmitEnrollment {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly registrar: EnrollmentRegistrar,
    private readonly clock: Clock
  ) {}

  async execute(
    input: SubmitEnrollmentInput
  ): Promise<SubmitEnrollmentResult> {
    if (
      !input.actorId.trim() ||
      !input.studentId.trim() ||
      !input.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    if (input.actorId !== input.studentId) {
      return { status: "not-authorized" };
    }

    const courseRecord = await this.courses.getById(input.courseId);
    if (!courseRecord) {
      return { status: "not-found" };
    }

    courseRecord.course.ensureAcceptingEnrollmentAt(
      this.clock.nowMs()
    );

    const saved = await this.registrar.registerOnce({
      studentId: input.studentId,
      courseId: courseRecord.course.id,
      expectedCourseRevision: courseRecord.revision
    });

    if (saved.kind === "course-changed") {
      return { status: "conflict" };
    }

    return {
      status: saved.kind === "created" ? "created" : "already-exists",
      enrollmentId: saved.enrollmentId
    };
  }
}
~~~

Một use case như vậy có nhiều bước, nhưng các bước cùng phục vụ **một kết quả nghiệp vụ**: đăng ký được tạo, xác nhận đã tồn tại hoặc bị từ chối rõ ràng. Không cần tách mỗi bước thành một use case con.

**Lưu ý về phân quyền:** giá trị `actorId` trong ví dụ phải lấy từ bối cảnh xác thực tin cậy, không được nhận tùy ý từ JSON do client gửi. Nếu hệ thống có tài khoản đại diện hoặc quản trị viên đăng ký hộ, đó là một chính sách khác cần xác định trong input và authorization policy.

### 10.2. Ai chịu trách nhiệm ở từng bước?

| Thao tác | Chủ thể chịu trách nhiệm | Vì sao? |
| --- | --- | --- |
| Biến JSON thành input phù hợp, lấy identity đã xác thực | Inbound adapter | Liên quan HTTP và authentication |
| So sánh actor với người học được đăng ký | Use case/authorization policy | Quyền thực hiện hành động |
| Đọc Course | Application qua `CourseCatalog` | Thu thập dữ kiện cho quyết định |
| Kiểm tra khóa học đã công bố và chưa hết hạn | Domain `Course` | Quy tắc miền độc lập với hạ tầng |
| Yêu cầu lưu không trùng/không dùng phiên bản cũ | Application qua `EnrollmentRegistrar` | Hợp đồng nhất quán của mục tiêu |
| SQL, unique constraint, transaction | Adapter/database | Cơ chế thực hiện hợp đồng |
| Trả HTTP 201, 200, 403, 404 hoặc 409 | Controller/presenter | Chuyển kết quả ứng dụng sang giao thức |

**Không được đánh đồng “port khai báo nguyên tử” với “đã bảo đảm nguyên tử”.** Adapter phải thực hiện và được integration test xác minh. Nếu dữ liệu Course và Enrollment ở hai dịch vụ khác nhau, một transaction database cục bộ không thể tự bảo đảm việc kiểm tra revision xuyên dịch vụ; cần định nghĩa lại ranh giới nhất quán hoặc một workflow phân tán.

**Quy tắc thời gian:** ví dụ kiểm tra thời hạn ở `clock.nowMs()` trước thao tác lưu. Nó tương ứng chính sách “hợp lệ tại thời điểm đánh giá”. Nếu nghiệp vụ yêu cầu khóa học còn mở **tại thời điểm commit**, adapter/port cần bảo đảm thêm điều kiện thời gian trong transaction hoặc áp dụng một cơ chế kiểm tra cuối phù hợp. Không thể chỉ thêm version mà tự động giải quyết thời gian trôi qua.

## 11. Use case thứ hai: ApproveEnrollment

Phê duyệt khác đăng ký về **tác nhân**, **thời điểm**, **trạng thái nguồn** và **kết quả**. Vì vậy đây là use case riêng, dù cùng dùng entity `Enrollment`.

~~~typescript
// application/approve-enrollment.ts
import { Enrollment } from "../domain/rules";

export interface EnrollmentRepository {
  load(id: string): Promise<
    { entity: Enrollment; version: number } | null
  >;

  saveIfVersionMatches(
    entity: Enrollment,
    expectedVersion: number
  ): Promise<"saved" | "conflict">;
}

export interface CourseApprovalAccess {
  canApprove(
    actorId: string,
    courseId: string
  ): Promise<boolean>;
}

export type ApproveEnrollmentResult =
  | { status: "approved" }
  | { status: "not-found" }
  | { status: "not-authorized" }
  | { status: "conflict" };

export class ApproveEnrollment {
  constructor(
    private readonly enrollments: EnrollmentRepository,
    private readonly access: CourseApprovalAccess
  ) {}

  async execute(input: {
    enrollmentId: string;
    actorId: string;
  }): Promise<ApproveEnrollmentResult> {
    if (!input.enrollmentId.trim() || !input.actorId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const record = await this.enrollments.load(input.enrollmentId);
    if (!record) {
      return { status: "not-found" };
    }

    const allowed = await this.access.canApprove(
      input.actorId, record.entity.courseId
    );
    if (!allowed) {
      return { status: "not-authorized" };
    }

    record.entity.approve(); // Guard trạng thái thuộc domain.

    const saved = await this.enrollments.saveIfVersionMatches(
      record.entity, record.version
    );

    return saved === "saved"
      ? { status: "approved" }
      : { status: "conflict" };
  }
}
~~~

Nếu entity không ở `PENDING`, method `approve()` ném `DomainRuleError("APPROVAL_NOT_ALLOWED")`. Inbound adapter/presenter chuyển lỗi thành kết quả giao thức phù hợp. Use case không ném `HttpException` của một framework.

### Vì sao không gọi SubmitEnrollment rồi đổi trạng thái?

Vì `ApproveEnrollment` không phải một biến thể của lệnh tạo đăng ký. Nó xử lý một entity đã có, cần quyền khác, mốc thời gian khác và một hợp đồng ghi có kiểm soát phiên bản. Gọi lại `SubmitEnrollment` sẽ làm sai ý nghĩa và có thể tạo side effect không mong muốn.

### Cạnh tranh khi phê duyệt và hủy

Hai request có thể tải cùng bản ghi `PENDING`:

~~~text
T1: Quản trị viên A tải PENDING, version 8.
T2: Người học B tải PENDING, version 8.
T3: A approve() -> ACTIVE trong bộ nhớ.
T4: B cancel() -> CANCELLED trong bộ nhớ.
T5: A saveIfVersionMatches(version=8) -> thành công, version 9.
T6: B saveIfVersionMatches(version=8) -> conflict.
~~~

Optimistic concurrency giúp không có cả hai thao tác **cùng ghi thành công dựa trên version cũ**. Nếu muốn retry yêu cầu hủy, cần **tải lại và đánh giá lại guard theo version mới**, không chỉ thay số version trong câu SQL.

Như vậy hai use case có thể chia sẻ port hoặc entity, nhưng không nhất thiết chia sẻ toàn bộ quy trình.

## 12. Khi nào chỉ cần helper hoặc domain policy?

Không phải cứ có logic đủ dài thì phải tách thành use case. Hãy phân loại theo **ý nghĩa**.

### 12.1. Helper nội bộ cho cấu trúc dễ đọc

~~~typescript
class SubmitEnrollment {
  // ... các port được inject ...

  private requireValidInput(input: SubmitEnrollmentInput): void {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }
  }

  // execute() gọi helper và tiếp tục một mục tiêu nghiệp vụ.
}
~~~

`requireValidInput` là một bước trong `SubmitEnrollment`, không phải một use case độc lập. Nếu chỉ liên quan một class và không có hợp đồng public, một private method là đủ.

### 12.2. Domain policy cho một quyết định tái sử dụng

~~~typescript
type EligibilityFacts = Readonly<{
  coursePublished: boolean;
  requiredLessonsComplete: boolean;
  enrollmentOpen: boolean;
}>;

type EligibilityDecision = Readonly<{
  allowed: boolean;
  reasons: readonly string[];
}>;

function evaluateEnrollmentEligibility(
  facts: EligibilityFacts
): EligibilityDecision {
  const reasons: string[] = [];

  if (!facts.coursePublished) reasons.push("COURSE_NOT_PUBLISHED");
  if (!facts.requiredLessonsComplete) reasons.push("PREREQUISITES_INCOMPLETE");
  if (!facts.enrollmentOpen) reasons.push("ENROLLMENT_CLOSED");

  return { allowed: reasons.length === 0, reasons };
}
~~~

Đây là **hàm domain thuần** nếu dữ kiện hợp lệ và không phụ thuộc trạng thái ẩn. Use case đăng ký và use case xem trước có thể gọi cùng policy mà không phải gọi lẫn nhau.

**Không chuyển mọi kiểm tra sang một `ValidationUseCase` chung**. Nếu quy tắc gắn trực tiếp với một entity, hãy đặt ở entity. Nếu quyết định cần nhiều dữ kiện nhưng không làm I/O, một domain policy là lựa chọn tự nhiên.

### 12.3. Port cho một khả năng bên ngoài

`EnrollmentRegistrar.registerOnce(...)` là **hợp đồng lưu trữ**, không phải “SaveEnrollmentUseCase”. Port nói với adapter cần bảo đảm hành vi gì; nó không tự tạo thêm một mục tiêu nghiệp vụ.

### 12.4. Một ứng viên use case thật sự: xem trước điều kiện

Nếu người học có màn hình chủ động kiểm tra “Tôi cần làm gì để được đăng ký?”, có thể tạo `PreviewEnrollmentEligibility`. Đây là **use case truy vấn** có đầu ra giải thích riêng, không có side effect ghi. Nó vẫn dùng chung policy với `SubmitEnrollment`.

Nhưng kết quả xem trước chỉ đúng tại snapshot/thời điểm đánh giá. Use case ghi đăng ký phải kiểm tra lại điều kiện thay vì tin tuyệt đối kết quả xem trước từ trước đó.

## 13. Ranh giới transaction quan trọng hơn độ dài method

Khi chia nhỏ use case, hãy hỏi **phần nào phải thành công hoặc thất bại cùng nhau**.

### Ví dụ: đăng ký và giữ chỗ

Nếu sản phẩm giới hạn 30 chỗ và quy định rằng **một đăng ký được chấp nhận chỉ khi đã giữ được chỗ**, thì hai tác dụng:

1. Tạo đăng ký.
2. Giảm số chỗ còn lại hoặc tăng số chỗ đã cấp.

phải được phối hợp để không vượt sức chứa, ngay cả khi hai request chạy đồng thời. **Tách chúng thành hai use case riêng gọi nối tiếp** không tự tạo ra bảo đảm nhất quán.

Một port application có thể diễn đạt một thao tác nguyên tử theo nhu cầu nghiệp vụ:

~~~typescript
export type SeatReservationOutcome =
  | { kind: "enrolled"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-full" }
  | { kind: "conflict" };

export interface EnrollmentWithSeatReservation {
  reserveAndEnroll(input: {
    courseId: string;
    studentId: string;
    expectedCourseRevision: number;
  }): Promise<SeatReservationOutcome>;
}
~~~

Port không nói dùng SQL hay MongoDB. Adapter có trách nhiệm thực hiện đúng semantics với constraint, conditional update hoặc transaction phù hợp. **Không được xem tên method như bằng chứng tính nguyên tử**: cần integration test với các yêu cầu đồng thời.

Nếu việc giữ chỗ nằm ở dịch vụ khác, một transaction SQL tại service đăng ký không đủ. Cần xem xét đặt cùng boundary nhất quán, hoặc mô hình hóa trạng thái `PENDING_RESERVATION` và quy trình có bù trừ theo chính sách đã xác nhận.

### Một use case không nhất thiết chỉ có một transaction

Một use case có thể truy vấn nhiều lần trước khi ghi, hoặc thực hiện công việc dài cần nhiều mốc commit. Ngược lại, một số thao tác ứng dụng có thể được nhóm trong một transaction do một application coordinator sở hữu. **Không đồng nhất số use case với số transaction.**

Nguyên tắc cần giữ: **mục tiêu có ý nghĩa, cam kết thành công và ranh giới nhất quán** phải được mô tả rõ; việc chia class không được lặng lẽ làm mất các cam kết ấy.

## 14. Công việc hậu giao dịch: tách theo vòng đời và khả năng thất bại

Giả sử đăng ký thành công phải gửi thư xác nhận và cập nhật báo cáo học viên. Hai tác vụ này không cần hoàn tất trước khi người học nhận được kết quả “đã đăng ký”.

Một thiết kế ghép chặt:

~~~typescript
async function submitEnrollmentWithEmail(input: Input) {
  const result = await createEnrollment(input);
  await emailClient.sendConfirmation(input.studentId);
  await analyticsClient.trackEnrollment(input.courseId);
  return result;
}
~~~

Nếu email hoặc analytics lỗi, HTTP request có thể báo thất bại dù database đã tạo đăng ký. Người dùng thử lại, gây tăng tải hoặc tác dụng phụ lặp.

Tùy yêu cầu tin cậy, một thiết kế phù hợp hơn là:

~~~mermaid
sequenceDiagram
    actor Student as Người học
    participant Controller as Controller
    participant Submit as SubmitEnrollment
    participant DB as Database + Outbox
    participant Relay as Outbox Relay
    participant Broker as Message Broker
    participant Email as Email Consumer

    Student->>Controller: Yêu cầu đăng ký
    Controller->>Submit: execute(input)
    Submit->>DB: commit enrollment + outbox event
    DB-->>Submit: created
    Submit-->>Controller: created
    Controller-->>Student: Kết quả đăng ký
    Relay->>DB: Đọc event chưa gửi
    Relay->>Broker: Publish EnrollmentCreated
    Broker-->>Email: Delivery (có thể lặp)
    Email->>Email: Dedup + gửi email
~~~

Ở đây:

- `SubmitEnrollment` sở hữu kết quả **đăng ký đã được commit**.
- `EnrollmentCreated` thông báo một sự thật miền đã xảy ra.
- Email consumer/notification handler có công việc, retry và giám sát riêng.
- Transactional outbox giúp ghi dự định phát sự kiện cùng transaction của đăng ký, nếu hệ thống cần tránh mất event giữa commit và publish.
- Message có thể được giao lặp; consumer phải xử lý idempotency khi cần.

**Tách xử lý bất đồng bộ không có nghĩa mọi consumer đều là một use case độc lập theo mô hình người dùng.** Một notification handler có thể là application handler của một công việc nền. Nếu công việc nền có mục tiêu, quyền và kết quả riêng như `GenerateMonthlyLearningReport`, nó có thể được mô hình hóa thành use case của tác nhân hệ thống.

### Chỉ trả kết quả đã thật sự đạt được

Nếu UI báo “đã gửi email” ngay khi đưa message vào queue, đó là sai nghĩa. Hãy phân biệt `accepted`, `queued`, `sent` và `failed` theo hợp đồng thực tế. Tách use case giúp làm rõ vòng đời nhưng không thay thế việc quản lý trạng thái.

## 15. Use case gọi use case khác: khi nào hợp lý?

Có thể xuất hiện yêu cầu “đăng ký nhiều khóa học theo một lộ trình”. Ta có thể nghĩ đến `EnrollStudentInLearningPath` gọi `SubmitEnrollment` nhiều lần.

Không có quy tắc tuyệt đối cấm một use case gọi use case khác. Tuy nhiên, cần xét:

1. **Phân quyền:** use case cấp dưới đã kiểm tra quyền phù hợp cho bối cảnh gọi nội bộ chưa?
2. **Transaction:** từng đăng ký có được commit riêng, hay cả lộ trình phải nguyên tử?
3. **Tác dụng phụ:** các sự kiện/email có bị phát trước khi toàn bộ lộ trình thành công không?
4. **Idempotency:** retry toàn bộ lộ trình có tạo hoặc thông báo trùng không?
5. **Hợp đồng lỗi:** nếu khóa học thứ ba thất bại, hai khóa đầu có giữ nguyên không?
6. **Phụ thuộc vòng tròn:** các use case có bắt đầu gọi qua lại hoặc hiểu chi tiết của nhau không?

Nếu mục tiêu “đăng ký lộ trình” phải **nguyên tử toàn bộ**, gọi `SubmitEnrollment` ba lần (mỗi lần commit riêng) có thể không phù hợp. Tốt hơn là một orchestration có hợp đồng nhất quán riêng, sử dụng các domain policy và port phù hợp.

Nếu mục tiêu là **thực hiện nhiều đăng ký độc lập, chấp nhận thành công một phần**, một application workflow gọi nhiều command/handlers có thể hợp lý, miễn semantics kết quả rõ ràng. Cân nhắc chia sẻ logic nghiệp vụ qua **domain service** và chia sẻ cơ chế qua **port** thay vì buộc các use case phụ thuộc lẫn nhau không cần thiết.

### Một nguyên tắc thực dụng

**Tái sử dụng quy tắc khác với tái sử dụng cả quy trình.** Nếu hai use case chỉ cần cùng điều kiện “khóa học đã công bố”, trích xuất policy/method domain. Nếu chúng thực sự cần cùng một workflow ứng dụng với cùng hậu điều kiện, có thể đặt coordinator phù hợp. Đừng tạo một “use case con” chỉ để tránh trùng vài dòng `if`.

## 16. Chia theo lý do thay đổi, không chia theo bảng hoặc CRUD

Một cấu trúc thư mục theo database có thể là:

~~~text
services/
  EnrollmentService.ts
  CourseService.ts
  UserService.ts
repositories/
  EnrollmentRepository.ts
  CourseRepository.ts
~~~

Cách này không nhất thiết sai, nhưng nếu `EnrollmentService` chứa nhiều nghiệp vụ độc lập, sẽ khó nhìn thấy những hành động hệ thống hỗ trợ.

Tổ chức theo feature/use case có thể làm ý định rõ hơn:

~~~text
src/
  domain/
    course/
      Course.ts
      EnrollmentPolicy.ts
    enrollment/
      Enrollment.ts
      EnrollmentStatus.ts

  application/
    enrollment/
      SubmitEnrollment.ts
      ApproveEnrollment.ts
      CancelEnrollment.ts
      PreviewEnrollmentEligibility.ts
      ports/
        CourseCatalog.ts
        EnrollmentRepository.ts
        EnrollmentRegistrar.ts
    certificates/
      IssueCertificate.ts

  adapters/
    http/
      EnrollmentController.ts
      CertificateController.ts
    persistence/
      PostgresCourseCatalog.ts
      PostgresEnrollmentRepository.ts
      PostgresEnrollmentRegistrar.ts

  bootstrap/
    compositionRoot.ts
~~~

Đây là một cách tổ chức khả thi, **không phải cấu trúc thư mục bắt buộc** của Clean Architecture. Dự án lớn có thể nhóm tất cả thành phần theo feature và vẫn giữ Dependency Rule trong từng feature.

### Vì sao không tách theo CRUD thuần túy?

`CreateEnrollment`, `UpdateEnrollment` và `DeleteEnrollment` có thể là tên hữu ích trong một ứng dụng CRUD đơn giản. Nhưng nếu miền có quy tắc phê duyệt, hủy và hoàn thành, một method `UpdateEnrollment(input)` với `status` tùy ý dễ bỏ qua guard và phân quyền.

Tên `ApproveEnrollment` nói rõ **ý định và chính sách được áp dụng**. Nó cũng giúp test một hành vi nghiệp vụ cụ thể thay vì test vô số kết hợp field update.

## 17. Độ hạt của use case và hợp đồng đầu vào/đầu ra

Input và output là **boundary của ứng dụng**, không phải bản sao request/response của framework. Mỗi use case cần những trường vừa đủ cho mục tiêu của nó.

### 17.1. Tránh DTO dùng chung quá lớn

~~~typescript
// Dễ gây trộn mục tiêu:
type EnrollmentActionRequest = {
  action: "submit" | "approve" | "cancel" | "complete";
  studentId?: string;
  courseId?: string;
  enrollmentId?: string;
  approvedBy?: string;
  cancelReason?: string;
  completionEvidenceId?: string;
};
~~~

Một DTO như vậy cho phép những tổ hợp không hợp lệ: `action = "approve"` nhưng truyền `cancelReason`, hoặc thiếu `enrollmentId`. Controller phải có nhiều nhánh xác thực, còn use case thường trở thành một switch lớn.

Các input cụ thể dễ hiểu hơn:

~~~typescript
type SubmitEnrollmentInput = Readonly<{
  actorId: string;
  studentId: string;
  courseId: string;
}>;

type ApproveEnrollmentInput = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

type CancelEnrollmentInput = Readonly<{
  actorId: string;
  enrollmentId: string;
  reason: string;
}>;
~~~

Nếu giá trị có invariant riêng, có thể dùng `StudentId`, `CourseId` hoặc `CancellationReason` value object. Nhưng không cần tạo lớp bọc cho mọi chuỗi nếu không có ngữ nghĩa hoặc quy tắc riêng.

### 17.2. Kết quả phản ánh cam kết của use case

Ví dụ:

| Use case | Kết quả thành công | Kết quả từ chối/xung đột |
| --- | --- | --- |
| `SubmitEnrollment` | `created`, `already-exists` | `not-authorized`, `not-found`, `conflict`, lỗi domain |
| `ApproveEnrollment` | `approved` | `not-authorized`, `not-found`, `conflict`, `APPROVAL_NOT_ALLOWED` |
| `CancelEnrollment` | `cancelled` | `CANCELLATION_NOT_ALLOWED`, `conflict` |
| `IssueCertificate` | `issued`, `already-issued` | `requirements-not-met`, `conflict` |

Controller/Presenter có thể ánh xạ những kết quả này thành HTTP 201, 200, 403, 404 hoặc 409 theo quy ước API. Domain và application không cần phụ thuộc `Request`, `Response` hoặc `HttpException`.

### 17.3. Đừng làm mất lỗi quan trọng

Khi chia use case, đừng gom mọi lỗi thành `false`. “Không đủ điều kiện”, “không tồn tại”, “không được phép”, “đang có xung đột đồng thời” và “database không sẵn sàng” là các tình huống khác nhau. Hợp đồng rõ giúp caller xử lý đúng, đặc biệt với retry.

## 18. Kiểm thử để xác nhận ranh giới use case đã hợp lý

Một use case với mục tiêu cụ thể thường dễ kiểm thử bằng **fake port**. Test không cần HTTP server hay PostgreSQL để chứng minh thứ tự điều phối và phản hồi nghiệp vụ.

### 18.1. Unit test cho SubmitEnrollment

~~~typescript
import { strict as assert } from "node:assert";
import { Course } from "../domain/rules";
import {
  CourseCatalog,
  EnrollmentRegistrar,
  SubmitEnrollment
} from "../application/submit-enrollment";

const calls: string[] = [];

const courses: CourseCatalog = {
  async getById(courseId) {
    calls.push("get-course");
    return {
      course: new Course(courseId, "PUBLISHED", 3000),
      revision: 7
    };
  }
};

const registrar: EnrollmentRegistrar = {
  async registerOnce(input) {
    calls.push("register");
    assert.equal(input.expectedCourseRevision, 7);
    return { kind: "created", enrollmentId: "enr-9" };
  }
};

const useCase = new SubmitEnrollment(
  courses,
  registrar,
  { nowMs: () => 2000 }
);

const result = await useCase.execute({
  actorId: "student-1",
  studentId: "student-1",
  courseId: "course-9"
});

assert.deepEqual(result, {
  status: "created",
  enrollmentId: "enr-9"
});
assert.deepEqual(calls, ["get-course", "register"]);
~~~

Test tập trung vào mục tiêu **gửi đăng ký**, không kiểm tra SQL hoặc HTTP status. Một test khác có thể dùng Course `DRAFT` để xác nhận domain từ chối và `registrar.registerOnce` không được gọi.

### 18.2. Unit test cho ApproveEnrollment

~~~typescript
import { strict as assert } from "node:assert";
import { Enrollment } from "../domain/rules";
import {
  ApproveEnrollment
} from "../application/approve-enrollment";

let saved = false;

const approve = new ApproveEnrollment(
  {
    async load() {
      return {
        entity: Enrollment.restore({
          id: "enr-9",
          studentId: "student-1",
          courseId: "course-9",
          status: "PENDING"
        }),
        version: 3
      };
    },
    async saveIfVersionMatches(entity, expectedVersion) {
      assert.equal(expectedVersion, 3);
      assert.equal(entity.status, "ACTIVE");
      saved = true;
      return "saved";
    }
  },
  {
    async canApprove(actorId, courseId) {
      return actorId === "manager-1" && courseId === "course-9";
    }
  }
);

const outcome = await approve.execute({
  actorId: "manager-1",
  enrollmentId: "enr-9"
});

assert.deepEqual(outcome, { status: "approved" });
assert.equal(saved, true);
~~~

Kiểm thử thêm trường hợp người không có quyền, đăng ký đã hủy hoặc version conflict. Những test đó thể hiện tính độc lập của quy tắc phê duyệt so với luồng tạo đăng ký.

### 18.3. Integration và architecture tests vẫn cần

| Điều cần chứng minh | Kiểu kiểm thử |
| --- | --- |
| Domain chỉ cho chuyển `PENDING → ACTIVE` | Unit test trên `Enrollment` |
| Submit không ghi khi Course chưa công bố | Unit test use case + fake port |
| Actor không có quyền không được phê duyệt | Use case test |
| Hai request đăng ký đồng thời không tạo trùng | Integration test với DB/constraint thực |
| Lưu stale version trả `conflict` | Integration/contract test của adapter |
| Ghi đăng ký và outbox cùng commit/rollback | Transaction integration test |
| Adapter không phá hợp đồng của port | Contract test |
| Domain/application không import adapter/ORM | Architecture test/lint import |
| HTTP mapping đúng status và schema | Controller/integration test |

Không nên bắt một unit test có fake port chứng minh tính nguyên tử của database. Mỗi ranh giới cần kiểu kiểm thử phù hợp.

## 19. Quy trình refactor một use case quá lớn

Giả sử dự án hiện có một `EnrollmentService.process(action, payload)` chứa mọi thao tác. Có thể refactor từng bước mà không phá chính sách:

1. **Ghi danh sách mục tiêu thật.** Liệt kê Submit, Approve, Cancel, Complete cùng actor và kết quả. Đừng bắt đầu bằng việc tạo nhiều file rỗng.
2. **Đặc tả luồng hiện tại.** Ghi nhận state transition, quyền, lỗi, side effect và kết quả mà người dùng đang trông đợi.
3. **Xác định ranh giới nhất quán.** Những thay đổi nào phải commit cùng nhau, trường hợp nào có thể xử lý hậu giao dịch?
4. **Tách domain rule khỏi controller/ORM.** Đưa bất biến vào entity và phép tính đa dữ kiện vào policy thuần.
5. **Tạo port ở phía tiêu thụ.** Đặt tên theo nhu cầu như `registerOnce`, `saveIfVersionMatches`; không đơn giản sao chép mọi method ORM.
6. **Định nghĩa input/output riêng.** Mỗi use case chỉ nhận dữ kiện phù hợp với mục tiêu của nó.
7. **Trích một use case trước.** Ví dụ chuyển Submit sang `SubmitEnrollment` với một endpoint cũ vẫn có thể gọi qua adapter.
8. **Viết test cho hành vi và tình huống sai.** Chốt chuyện đăng ký trùng, Course đóng, quyền không hợp lệ, concurrent request.
9. **Bảo vệ side effect hậu giao dịch.** Tách email/analytics khi yêu cầu chấp nhận; dùng outbox nếu cần tin cậy.
10. **Tách tiếp các mục tiêu độc lập.** Approve, Cancel, Complete; không tạo use case cho từng câu `if` hoặc truy vấn.
11. **Kiểm tra chiều phụ thuộc và composition root.** Domain/application không import framework hay persistence implementation.
12. **So sánh với acceptance criteria.** Đảm bảo refactor giữ chính sách nghiệp vụ đã được xác nhận, không vô tình đổi quyền hoặc trạng thái.

Một refactor tốt có thể **tăng số file** nhưng **giảm số lý do phải sửa trong mỗi use case**. Thành công không đo bằng bao nhiêu lớp mới được tạo mà bằng khả năng thay đổi một chính sách cụ thể mà không đụng tới các mục tiêu không liên quan.

## 20. Checklist review: một use case có đúng kích thước?

Khi review một pull request, trả lời các câu hỏi sau:

- **Tên:** Có thể diễn đạt mục tiêu bằng một động từ nghiệp vụ và đối tượng không?
- **Tác nhân:** Ai kích hoạt? Actor/context có đến từ nguồn được xác thực không?
- **Điểm bắt đầu/kết thúc:** “Thành công” có nghĩa gì, và kết quả được xác nhận khi nào?
- **Một trách nhiệm:** Class có chứa những hành động độc lập với quyền, thời điểm hoặc vòng đời khác nhau không?
- **Mức chia:** Có “use case” nào thực chất chỉ làm một bước kỹ thuật hoặc kiểm tra một field không?
- **Domain:** Quy tắc có được đặt trong entity/value object/domain policy phù hợp không?
- **Port:** Use case có import SQL, ORM, HTTP client hay implementation adapter không?
- **Consistency:** Điều gì phải nguyên tử, điều gì có thể eventual consistency?
- **Concurrency:** Có bảo vệ dữ liệu stale, giới hạn tài nguyên và trùng lặp khi request đồng thời không?
- **Retry:** Hành động có semantics idempotency rõ hay có side effect trùng khi retry?
- **Hậu giao dịch:** Email, báo cáo hoặc analytics có làm hành động chính thất bại ngoài mong muốn không?
- **Đầu vào/đầu ra:** DTO có mô tả mục tiêu, tránh các field tùy chọn không liên quan không?
- **Lỗi:** Có phân biệt sai quy tắc, không có quyền, không tìm thấy, xung đột và lỗi hạ tầng không?
- **Kiểm thử:** Unit test có diễn đạt được hành vi use case không? Integration test có kiểm tra hợp đồng quan trọng của adapter không?
- **Hướng phụ thuộc:** Có tuân thủ Dependency Rule khi thay framework/database không?

Checklist giúp tìm vấn đề cần thiết kế lại. Không nên biến nó thành một bộ luật tự động như “trên 5 dependency thì bắt buộc tách use case”; phải xem **lý do nghiệp vụ** và ranh giới thật.

## 21. Tình huống luyện tập

### Tình huống A — Đăng ký và nhận email

Người học đăng ký thành công, nhưng hệ thống email mất kết nối. Use case `SubmitEnrollment` có nên trả thất bại và rollback bản đăng ký?

**Gợi ý:** Nếu nghiệp vụ định nghĩa hoàn tất khi bản đăng ký được commit, email là side effect hậu giao dịch; lỗi email không nên hủy kết quả đăng ký. Có thể dùng outbox và consumer retry theo yêu cầu tin cậy.

### Tình huống B — Kiểm tra điều kiện như một use case độc lập

`SubmitEnrollment` đang gọi `CheckCoursePublishedUseCase` và `CheckEnrollmentDeadlineUseCase`. Hai lớp này chỉ nhận Course và thời gian rồi trả boolean, không có actor hoặc kết quả ứng dụng riêng.

**Gợi ý:** Cân nhắc hợp nhất thành method `Course.ensureAcceptingEnrollmentAt(nowMs)` hoặc domain policy thuần. Giữ `SubmitEnrollment` điều phối việc đăng ký.

### Tình huống C — Phê duyệt và từ chối trong một class

Một class `ReviewEnrollment` có input `decision: "approve" | "reject"`. Cả hai dùng cùng actor, quyền, trạng thái nguồn và transaction; chúng khác trạng thái đích và lý do từ chối. Có bắt buộc tách không?

**Gợi ý:** Không bắt buộc. Có thể là một mục tiêu “đưa ra quyết định xét duyệt” nếu nghiệp vụ xem đó là một hành động thống nhất với hợp đồng rõ ràng. Nếu quy tắc, đầu ra, quyền hoặc vòng đời phát triển khác nhau, `ApproveEnrollment` và `RejectEnrollment` riêng sẽ dễ bảo trì hơn. Xem xét **lý do thay đổi**, không áp dụng máy móc một tên hành động cho mọi trường hợp.

### Tình huống D — Đăng ký ba khóa học theo lộ trình

Yêu cầu mới: khi người học đăng ký lộ trình gồm ba khóa, hệ thống chỉ được xác nhận thành công nếu giữ được chỗ ở cả ba. Có nên gọi `SubmitEnrollment` ba lần độc lập rồi trả thành công?

**Gợi ý:** Không nếu mỗi lần gọi commit riêng. Cần một use case/workflow cấp lộ trình với hợp đồng nguyên tử hoặc một trạng thái chờ/compensation rõ ràng; thiết kế phụ thuộc việc các khóa ở cùng persistence hay nhiều dịch vụ.

### Tình huống E — Tự động phê duyệt

Một số khóa học không cần người quản lý phê duyệt; đăng ký được chấp nhận tự động. Có cần bỏ use case `ApproveEnrollment` và đưa mọi quy tắc vào `SubmitEnrollment` không?

**Gợi ý:** Cần xem đây là chính sách xét duyệt của khóa học. Có thể cho `SubmitEnrollment` kết thúc ở trạng thái phù hợp với chính sách, hoặc tạo một application workflow tự động riêng nếu có vòng đời khác. Không nên gọi use case quản trị với một actor giả để vượt phân quyền; tái sử dụng domain policy và quyết định trạng thái theo nghĩa nghiệp vụ.

### Tình huống F — Endpoint cập nhật mọi thuộc tính

API `PATCH /enrollments/:id` cho caller gửi bất cứ trường nào, kể cả `status`. Đội phát triển dùng một `UpdateEnrollmentUseCase` duy nhất. Vấn đề gì có thể xảy ra?

**Gợi ý:** Caller có thể vượt qua chính sách chuyển trạng thái, làm mờ quyền, audit và lỗi. Nên tách các **command có ý nghĩa** như approve/cancel/complete, hoặc tối thiểu giới hạn nghiêm ngặt các trường có thể chỉnh sửa tùy trạng thái.

### Tình huống G — Dùng lại code giữa hai use case

`PreviewEnrollmentEligibility` và `SubmitEnrollment` đều kiểm tra điều kiện khóa học, nhưng một cái trả danh sách lý do, một cái ghi bản đăng ký. Có nên để Preview gọi Submit ở chế độ `dryRun`?

**Gợi ý:** Thường không: `dryRun` trên use case ghi khiến hợp đồng và side effect khó kiểm soát. Chia sẻ một **domain policy thuần**, để Preview và Submit có điều phối, dữ kiện và nhất quán riêng; Submit phải kiểm tra điều kiện tại thời điểm ghi phù hợp.

### Tình huống H — Use case hơn 200 dòng

Một `IssueCertificate` dài 230 dòng nhưng chỉ có một mục tiêu rõ ràng, mỗi phần là thao tác lấy dữ kiện, đánh giá chính sách, lưu chứng nhận, ghi outbox và xử lý kết quả. Có nhất thiết chia thành hai use case?

**Gợi ý:** Không. Nên refactor những khối có trách nhiệm rõ thành policy, helper và adapter/port; chỉ tách use case nếu xuất hiện một **mục tiêu ứng dụng độc lập** với hợp đồng thực sự riêng.

## 22. Tổng kết

**Một use case nên đủ lớn để hoàn tất một mục tiêu nghiệp vụ có ý nghĩa, nhưng đủ tập trung để không gánh nhiều mục tiêu độc lập.** Điểm đo chính không phải số dòng hoặc số endpoint, mà là tác nhân, điều kiện, kết quả, vòng đời, quyền, lý do thay đổi và cam kết nhất quán.

Trong Clean Architecture, use case điều phối; entity/value object/domain policy bảo vệ quy tắc; port mô tả nhu cầu về I/O; adapter thực hiện cơ chế cụ thể; composition root lắp ghép chúng. Khi một bước chỉ là phép kiểm tra thuần hoặc truy vấn nội bộ, hãy dùng thành phần thích hợp thay vì biến nó thành “micro use case”. Khi một hành động có kết quả và thời điểm riêng, hãy cân nhắc tách với boundary rõ ràng.

Cách thiết kế này giữ **chính sách nghiệp vụ độc lập với giao diện, database và framework**, giúp hệ thống dễ thay đổi hơn mà vẫn bảo toàn phân quyền, transaction, hành vi khi retry và tính đúng đắn của dữ liệu.
