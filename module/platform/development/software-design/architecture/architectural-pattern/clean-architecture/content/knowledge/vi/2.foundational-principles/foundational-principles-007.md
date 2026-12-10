# Nguyên tắc kiến trúc thể hiện ý định nghiệp vụ qua tên và cấu trúc mã

## 1. Kiến trúc nên cho người đọc biết hệ thống làm gì

Khi mở một dự án lần đầu, người đọc thường nhìn vào tên thư mục, package, module, lớp và use case trước khi đọc từng dòng triển khai. Những tên đó tạo nên bản đồ đầu tiên của hệ thống. Nếu bản đồ chỉ có các mục như `controllers`, `services`, `repositories`, `utils` và `helpers`, người đọc biết dự án có dùng một kiểu tổ chức kỹ thuật, nhưng vẫn chưa biết sản phẩm đang giải quyết vấn đề gì.

Một kiến trúc tốt nên thể hiện **ý định nghiệp vụ**: những khả năng mà hệ thống cung cấp, những quy tắc mà nó bảo vệ và các quy trình mà người dùng thực hiện. Với một nền tảng học tập, người đọc nên nhận ra các khái niệm như khóa học, đăng ký học, công bố khóa học, ghi nhận tiến độ và cấp chứng nhận. Các chi tiết như Express, PostgreSQL, ORM hoặc thư viện giao diện có thể xuất hiện ở những vùng phù hợp, nhưng không nên trở thành bản sắc chính của cấu trúc hệ thống.

Nguyên tắc này thường được diễn đạt bằng ý tưởng **“kiến trúc nên nói lên các use case của hệ thống”** (*architecture should scream use cases*). Khi nhìn vào cấu trúc mã, ta có thể đoán được ứng dụng phục vụ ai và thực hiện những mục tiêu nào, thay vì chỉ đoán được framework được chọn.

Trong phạm vi Clean Architecture, nguyên tắc này bổ sung cho Dependency Rule:

- **Tên gọi** cho biết một thành phần tồn tại để thực hiện hoặc bảo vệ điều gì.
- **Cấu trúc mã** cho biết các khả năng nghiệp vụ được nhóm và phân chia ở đâu.
- **Ranh giới phụ thuộc** bảo vệ phần ý định nghiệp vụ khỏi chi tiết kỹ thuật.

Mục tiêu của bài là biết cách đặt tên và tổ chức mã để kiến trúc tự giải thích được, đồng thời vẫn giữ được các boundary, adapter, composition root và khả năng kiểm thử độc lập.

## 2. Phân biệt tên thể hiện ý định với tên mô tả cơ chế

Một tên tốt giúp trả lời câu hỏi “thành phần này làm gì trong nghiệp vụ?”. Tên mô tả cơ chế chủ yếu trả lời “thành phần này dùng công nghệ nào hoặc thuộc loại kỹ thuật nào?”.

| Tên thiên về cơ chế | Tên thể hiện ý định | Người đọc có thể hiểu thêm điều gì? |
| --- | --- | --- |
| `DataService` | `PublishCourse` | Quy trình công bố khóa học là một khả năng của ứng dụng. |
| `ProcessManager` | `ApproveEnrollment` | Hệ thống có hành động phê duyệt đăng ký học. |
| `RepositoryImpl` | `PostgresEnrollmentStore` | Đây là implementation lưu đăng ký bằng PostgreSQL. |
| `CommonController` | `CourseEnrollmentController` | Controller nhận yêu cầu liên quan đến đăng ký khóa học. |
| `validate()` | `ensureCourseCanBePublished()` | Điều kiện kiểm tra gắn với một chính sách cụ thể. |
| `updateStatus()` | `closeEnrollment()` | Hành động nghiệp vụ và ý nghĩa chuyển trạng thái được nói rõ. |

Không phải mọi tên kỹ thuật đều xấu. `HttpController`, `PostgresCourseRepository` hay `JsonCoursePresenter` là những tên hữu ích ở adapter vì chúng cho biết cơ chế tích hợp cụ thể. Vấn đề xuất hiện khi tên kỹ thuật chiếm toàn bộ bản đồ và che khuất các năng lực nghiệp vụ.

Có thể dùng quy tắc đơn giản:

- Với **entity, policy và use case**, ưu tiên thuật ngữ miền nghiệp vụ và động từ mô tả mục tiêu.
- Với **port**, đặt tên theo nhu cầu mà vùng trong cần, chẳng hạn `CourseCatalog` hoặc `EnrollmentStore`.
- Với **adapter**, có thể kết hợp công nghệ và hợp đồng mà nó hiện thực, chẳng hạn `PostgresEnrollmentStore`.
- Với **composition root**, đặt tên cho vai trò khởi tạo và ghép nối ứng dụng, chẳng hạn `ApplicationBootstrap` hoặc `CompositionRoot`.

### Dùng ngôn ngữ thống nhất của miền

Tên cần phản ánh cách người dùng và chuyên gia nghiệp vụ gọi sự vật, hành động. Nếu sản phẩm phân biệt “đăng ký học”, “ghi danh” và “phê duyệt đăng ký”, mã nguồn cũng cần giữ được sự phân biệt đó khi chúng có ý nghĩa khác nhau.

Ví dụ:

- `EnrollStudentInCourse`: người học gửi yêu cầu đăng ký.
- `ApproveEnrollment`: người có quyền duyệt một đăng ký đang chờ.
- `CancelEnrollment`: hủy một đăng ký đã tạo.
- `PublishCourse`: đưa khóa học đã chuẩn bị sang trạng thái được công bố.

Nếu tất cả đều được gọi là `updateCourseData`, ý nghĩa và quy tắc riêng của từng hành động sẽ khó nhận ra. Ngược lại, không nên sáng tạo thuật ngữ riêng trong code khi đội ngũ đã có một từ nghiệp vụ rõ ràng. Tên nhất quán giúp trao đổi giữa lập trình viên, người kiểm thử, người thiết kế sản phẩm và chuyên gia miền.

## 3. Cấu trúc thư mục nên phản ánh khả năng của sản phẩm

Có nhiều cách tổ chức mã hợp lệ. Cách phổ biến là chia toàn bộ ứng dụng thành các lớp kỹ thuật:

~~~text
src/
  controllers/
  services/
  repositories/
  models/
  validators/
  utils/
~~~

Cách này có thể phù hợp với ứng dụng nhỏ. Tuy nhiên, khi hệ thống phát triển, muốn tìm toàn bộ mã liên quan đến một khả năng như đăng ký học, người đọc phải đi qua nhiều thư mục và suy đoán file nào phối hợp với file nào. Tên thư mục chưa thể hiện được mục tiêu của hệ thống.

Một lựa chọn khác là nhóm theo **khả năng nghiệp vụ hoặc feature**, sau đó thể hiện các boundary bên trong từng nhóm:

~~~text
src/
  course-enrollment/
    domain/
      enrollment.ts
      enrollment-policy.ts
    application/
      enroll-student-in-course.ts
      ports/
        course-catalog.ts
        enrollment-store.ts
    adapters/
      http/
        course-enrollment-controller.ts
      persistence/
        postgres-course-catalog.ts
        postgres-enrollment-store.ts
    tests/
      enroll-student-in-course.test.ts

  course-publishing/
    domain/
      publication-policy.ts
    application/
      publish-course.ts
    adapters/
      http/
      persistence/

  bootstrap/
    composition-root.ts
~~~

Trong cấu trúc này, `course-enrollment` và `course-publishing` nói lên các khả năng của sản phẩm. Các thư mục `domain`, `application` và `adapters` tiếp tục làm rõ vai trò kiến trúc. Người đọc có thể tìm điểm bắt đầu của một quy trình và lần theo các boundary từ đó.

Đây là một ví dụ tổ chức, không phải quy định bắt buộc của Clean Architecture. Dự án có thể chọn package theo feature, theo use case, theo layer hoặc kết hợp các cách đó. Điều quan trọng là:

1. Nhóm mã theo một lý do nghiệp vụ hoặc một boundary có ý nghĩa.
2. Không để cấu trúc khiến một thay đổi nhỏ phải dò tìm khắp dự án.
3. Giữ hướng phụ thuộc từ adapter/framework vào các hợp đồng và chính sách bên trong.
4. Không tạo thêm tầng thư mục chỉ để làm sơ đồ trông giống một mẫu kiến trúc.

### Cấu trúc mã không tự động bảo đảm kiến trúc

Đặt một class vào `domain/` không biến nó thành domain model. Nếu class đó import ORM, gửi HTTP hoặc đọc biến môi trường, nó vẫn phụ thuộc vào chi tiết kỹ thuật. Tương tự, một file có tên `IEnrollmentRepository` đặt trong thư mục `infrastructure/` rồi bị use case import vẫn tạo ra phụ thuộc hướng ra ngoài.

Hãy xem đồng thời ba bằng chứng:

- **Tên:** thành phần tuyên bố chịu trách nhiệm gì?
- **Nội dung:** nó thực sự thực hiện trách nhiệm nào?
- **Imports/dependencies:** nó biết và phụ thuộc vào những thành phần nào?

Chỉ khi ba yếu tố nhất quán, cấu trúc mới thực sự truyền đạt được ý định kiến trúc.

## 4. Tên của từng thành phần trong Clean Architecture

Mỗi vùng nên dùng tên phù hợp với vai trò của nó. Tên không cần dài dòng, nhưng phải đủ cụ thể để người đọc không phải mở file chỉ để đoán trách nhiệm.

| Thành phần | Nên thể hiện | Ví dụ |
| --- | --- | --- |
| Entity / Value Object | Danh từ miền và bất biến | `Course`, `Enrollment`, `Money`, `CourseSchedule` |
| Domain Policy / Domain Service | Quy tắc hoặc phép quyết định nghiệp vụ | `EnrollmentEligibilityPolicy`, `CoursePublicationPolicy` |
| Use Case | Hành động hoặc mục tiêu của ứng dụng | `EnrollStudentInCourse`, `PublishCourse`, `RecordLearningProgress` |
| Input / Output Model | Dữ liệu vào/ra của use case | `EnrollStudentInput`, `EnrollmentResult` |
| Port | Nhu cầu mà use case cần từ bên ngoài | `CourseCatalog`, `EnrollmentStore`, `NotificationSender` |
| Inbound Adapter | Kênh đưa yêu cầu vào ứng dụng | `CourseEnrollmentController`, `EnrollmentCommandHandler` |
| Outbound Adapter | Công nghệ hiện thực một port | `PostgresEnrollmentStore`, `SmtpNotificationSender` |
| Presenter | Cách trình bày kết quả cho một kênh | `EnrollmentJsonPresenter`, `EnrollmentAdminPresenter` |
| Composition Root | Nơi khởi tạo và kết nối các dependency | `CompositionRoot`, `ApplicationBootstrap` |

Một số lưu ý khi đặt tên:

- Use case thường dùng **động từ + đối tượng nghiệp vụ** để nói rõ hành động.
- Entity thường là danh từ miền, không thêm hậu tố `Model` nếu không cần phân biệt với một kiểu dữ liệu khác.
- Port mô tả năng lực cần dùng, không nhất thiết tiết lộ công nghệ. `EnrollmentStore` nói về nhu cầu lưu đăng ký; `PostgresEnrollmentStore` nói về cách thực hiện.
- Tên adapter có thể nói rõ công nghệ vì adapter nằm ở rìa và được phép phụ thuộc vào chi tiết đó.
- Tránh các tên chung chung như `Manager`, `Helper`, `Processor`, `Handler` khi không có danh từ nghiệp vụ hoặc vai trò cụ thể đi kèm. Những từ này không sai trong mọi trường hợp, nhưng thường chưa đủ để mô tả trách nhiệm.

## 5. Ví dụ: tên gọi làm lộ ý định của use case

Giả sử nền tảng học tập cho phép người học đăng ký khóa học. Khi đọc mã, ta muốn hiểu được:

1. Người học yêu cầu đăng ký một khóa học.
2. Ứng dụng tìm khóa học và kiểm tra chính sách đăng ký.
3. Ứng dụng lưu kết quả qua một port.
4. HTTP controller và database adapter chỉ chuyển đổi dữ liệu ở biên.

### Tên mơ hồ làm che khuất nghiệp vụ

~~~typescript
class DataService {
  constructor(
    private readonly repository: any,
    private readonly validator: any
  ) {}

  async process(data: any) {
    const valid = await this.validator.check(data);
    if (!valid) return false;
    await this.repository.save(data);
    return true;
  }
}
~~~

Đọc đoạn mã này không thể biết dữ liệu nào đang được xử lý, mục tiêu nghiệp vụ là gì, hay điều kiện hợp lệ đại diện cho chính sách nào. `repository` và `validator` cũng không cho biết hợp đồng cần bảo vệ.

### Tên nói rõ mục tiêu và boundary

~~~typescript
// application/enroll-student-in-course.ts
export type EnrollStudentInput = {
  studentId: string;
  courseId: string;
};

export type EnrollmentResult =
  | { status: "enrolled"; enrollmentId: string }
  | { status: "already-enrolled"; enrollmentId: string };

export interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  createIfAbsent(
    enrollment: Enrollment
  ): Promise<EnrollmentResult>;
}

export class EnrollStudentInCourse {
  constructor(
    private readonly courseCatalog: CourseCatalog,
    private readonly enrollmentStore: EnrollmentStore
  ) {}

  async execute(input: EnrollStudentInput): Promise<EnrollmentResult> {
    const course = await this.courseCatalog.findById(input.courseId);
    if (!course) {
      throw new CourseNotFound(input.courseId);
    }

    course.ensureEnrollmentIsOpen();

    const enrollment = Enrollment.start({
      studentId: input.studentId,
      courseId: course.id
    });

    return this.enrollmentStore.createIfAbsent(enrollment);
  }
}
~~~

Đoạn mã giả định `Course`, `Enrollment` và `CourseNotFound` là các kiểu miền được định nghĩa ở vùng trong. Điều đáng chú ý là tên đã nói rõ mục tiêu và các nhu cầu mà use case cần: `CourseCatalog` để tìm khóa học, `EnrollmentStore` để lưu đăng ký. Không có tên framework hay database trong hợp đồng.

Adapter ở ngoài có thể mang tên cụ thể:

~~~typescript
// adapters/persistence/postgres-enrollment-store.ts
export class PostgresEnrollmentStore implements EnrollmentStore {
  constructor(private readonly database: SqlDatabase) {}

  async createIfAbsent(
    enrollment: Enrollment
  ): Promise<EnrollmentResult> {
    // Chuyển Enrollment thành câu lệnh SQL và ánh xạ kết quả.
    // Chi tiết transaction/unique constraint thuộc adapter.
    return this.insertEnrollmentAtomically(enrollment);
  }
}
~~~

Tên `PostgresEnrollmentStore` nói rõ đây là cơ chế lưu trữ; `EnrollmentStore` nói rõ nhu cầu của use case. Adapter phụ thuộc vào port và hiện thực nó. Use case không cần biết tên adapter.

### Tên tốt giúp kiểm thử cũng nói lên ý định

Tên test nên mô tả hành vi có thể quan sát, điều kiện và kết quả:

~~~typescript
describe("EnrollStudentInCourse", () => {
  it("rejects enrollment when the course is closed", async () => {
    // ...
  });

  it("returns already-enrolled when the student has enrolled before", async () => {
    // ...
  });

  it("creates an enrollment for an eligible student", async () => {
    // ...
  });
});
~~~

Khi test có tên cụ thể, danh sách test cũng trở thành một bản mô tả hành vi của ứng dụng. Người đọc có thể hiểu các chính sách quan trọng mà không cần bắt đầu từ implementation.

## 6. Boundary làm cho cấu trúc có ý nghĩa

Tên và thư mục chỉ là bề mặt dễ nhìn thấy. Muốn ý định nghiệp vụ thực sự được bảo vệ, mỗi boundary cần có hợp đồng rõ ràng.

Ví dụ use case đăng ký học cần hai khả năng:

- Tìm thông tin khóa học theo mã.
- Tạo đăng ký nếu chưa tồn tại.

Đó là các **port** mà use case sở hữu hoặc định nghĩa trong vùng ứng dụng. Adapter PostgreSQL, adapter gọi dịch vụ catalog từ xa hoặc implementation in-memory trong test đều có thể hiện thực hợp đồng tương ứng.

~~~mermaid
flowchart LR
    HTTP["HTTP Controller<br/>Inbound Adapter"]
    UC["EnrollStudentInCourse<br/>Use Case"]
    C["CourseCatalog<br/>Port"]
    S["EnrollmentStore<br/>Port"]
    PG1["PostgresCourseCatalog<br/>Adapter"]
    PG2["PostgresEnrollmentStore<br/>Adapter"]
    DB[("Database")]

    HTTP -->|"gọi execute(input)"| UC
    UC --> C
    UC --> S
    PG1 -.->|"implements"| C
    PG2 -.->|"implements"| S
    PG1 --> DB
    PG2 --> DB
~~~

Sơ đồ cho thấy use case được mô tả bằng ngôn ngữ ứng dụng, còn các adapter mang tên công nghệ. Khi chuyển từ HTTP sang CLI, có thể thêm inbound adapter mới. Khi đổi database, có thể thay outbound adapter và cách lắp ghép. Tên use case vẫn giữ nguyên nếu mục tiêu nghiệp vụ không đổi.

### Luồng điều khiển và hướng phụ thuộc

Một tên package không thể thay thế việc kiểm tra dependency. Trong lúc chạy, controller gọi use case, use case gọi port và adapter thực hiện thao tác với database. Nhưng trong mã nguồn, use case chỉ biết port; adapter biết port để hiện thực nó. Hướng phụ thuộc source vẫn hướng về phần trong.

Composition root nằm ở vùng ngoài có thể import use case, controller, adapter và cấu hình để tạo graph đối tượng. Tên `CompositionRoot` hoặc `ApplicationBootstrap` cho biết nơi kết nối các thành phần; nó không phải nơi để đưa quy tắc “khóa học đóng thì không nhận đăng ký”.

## 7. Đặt tên cho thay đổi nghiệp vụ, tránh đặt tên theo màn hình

Một lỗi thường gặp là đặt cấu trúc ứng dụng theo màn hình hoặc endpoint hiện tại:

~~~text
src/
  pages/
    enroll-course-page/
    course-detail-page/
  api/
    post-enrollment/
    get-course/
~~~

Cách tổ chức này có thể phù hợp với một frontend hoặc một lớp giao tiếp cụ thể. Nhưng nếu nó trở thành cấu trúc chính của toàn bộ hệ thống, chính sách đăng ký có thể bị phân tán giữa page, endpoint và service. Một use case thường có thể được gọi từ nhiều kênh: web, mobile, CLI, tác vụ nền hoặc API đối tác.

Hãy ưu tiên tên của hành vi ứng dụng ở vùng trong, rồi để từng adapter thể hiện kênh giao tiếp:

~~~text
course-enrollment/
  application/
    enroll-student-in-course.ts
  adapters/
    http/
      enroll-student-controller.ts
    cli/
      enroll-student-command.ts
    messaging/
      enrollment-request-handler.ts
~~~

Ba adapter có thể cùng gọi một use case nếu chúng thực hiện cùng mục tiêu và tuân theo cùng hợp đồng. Nếu một kênh có chính sách riêng thực sự, hãy thể hiện rõ quy tắc đó trong mô hình hoặc use case phù hợp thay vì giấu nó trong tên endpoint.

## 8. Những kiểu đặt tên và tổ chức dễ gây hiểu nhầm

| Dấu hiệu | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| `services/` chứa hàng chục class `*Service` | Không biết class nào là use case, domain policy hay adapter. | Đặt tên theo hành động/khái niệm nghiệp vụ; nhóm theo boundary. |
| `utils/` chứa logic tính phí hoặc điều kiện đăng ký | Chính sách quan trọng bị xem như hàm tiện ích chung. | Đưa quy tắc vào domain policy hoặc use case có tên rõ. |
| `CommonRepository` có method cho nhiều miền | Một abstraction lớn gom nhiều lý do thay đổi. | Chia port theo nhu cầu và quyền sở hữu của từng vùng ứng dụng. |
| `IRepository` là tên duy nhất cho mọi hợp đồng | Không thể biết repository phục vụ đối tượng hay hành vi nào. | Dùng `EnrollmentStore`, `CourseCatalog` hoặc tên theo năng lực cụ thể. |
| Package đặt theo framework như `NestApp/` bao trùm toàn bộ code | Cấu trúc khiến framework trở thành trung tâm kiến trúc. | Để framework ở adapter/bootstrap; thể hiện các khả năng nghiệp vụ ở cấp cao. |
| File tên `domain.ts` chứa nhiều domain không liên quan | Tên file không giúp tìm khái niệm hoặc thay đổi. | Tách theo entity, value object hoặc policy có ý nghĩa. |
| Tên use case là `SaveCourse` dù hành vi là công bố khóa học | “Lưu” mô tả thao tác persistence, không diễn tả chính sách công bố. | Đặt `PublishCourse`; adapter tự lo cách lưu trạng thái. |
| Tạo interface cho mọi class mà không có boundary | Tăng gián tiếp nhưng không tăng khả năng thay thế hay kiểm thử có ý nghĩa. | Tạo port khi có nhu cầu bên ngoài, điểm biến đổi hoặc ranh giới cần kiểm soát. |

Một tên không cần dài nhất có thể. Tên phải đủ cụ thể để phân biệt trách nhiệm, nhưng vẫn ngắn và nhất quán với ngôn ngữ của đội ngũ.

## 9. Quy trình cải thiện cấu trúc hiện có

Không cần đổi tên toàn bộ dự án trong một lần. Có thể cải thiện từng khả năng nghiệp vụ theo các bước sau:

### Bước 1 — Bắt đầu từ mục tiêu người dùng

Liệt kê những điều người dùng hoặc hệ thống cần thực hiện: đăng ký khóa học, công bố khóa học, ghi nhận tiến độ, hoàn tất bài học, cấp chứng nhận. Mỗi mục tiêu là ứng viên để tìm use case và nhóm mã liên quan.

### Bước 2 — Tìm thuật ngữ nghiệp vụ

Trao đổi với người hiểu miền để xác nhận tên khái niệm và hành động. Phân biệt những từ gần nghĩa nhưng có quy tắc khác nhau. Ghi lại định nghĩa ngắn để tránh mỗi package dùng một thuật ngữ.

### Bước 3 — Lần theo mã đang thực hiện mục tiêu đó

Tìm controller, service, truy vấn, model và test liên quan. Đừng chỉ dựa vào tên file: kiểm tra hành vi thực tế, dữ liệu vào/ra và các dependency được import.

### Bước 4 — Đặt tên lại theo trách nhiệm

Thay những tên quá chung bằng tên mô tả nghiệp vụ hoặc vai trò cụ thể. Ví dụ, `EnrollmentService.process()` có thể được tách thành `EnrollStudentInCourse.execute()`, còn truy vấn database chuyển sang adapter `PostgresEnrollmentStore`.

### Bước 5 — Làm rõ boundary và hướng phụ thuộc

Xác định use case cần những khả năng bên ngoài nào. Định nghĩa port với input/output thuần; đưa implementation phụ thuộc database, HTTP, queue hoặc framework ra adapter. Đặt composition root ở vùng ngoài để lắp ghép các implementation.

### Bước 6 — Tổ chức lại theo feature hoặc use case

Nhóm các thành phần có cùng lý do thay đổi và giúp người đọc tìm được một hành vi từ điểm vào đến chính sách. Tránh di chuyển file hàng loạt nếu chưa hiểu dependency; thực hiện từng nhóm nhỏ để dễ review.

### Bước 7 — Kiểm tra bằng test và imports

Chạy unit test cho entity/use case với dependency giả lập. Kiểm tra integration test cho adapter. Nếu dự án có công cụ kiểm tra kiến trúc, thêm quy tắc import để domain không phụ thuộc adapter/framework và application không phụ thuộc hạ tầng.

### Bước 8 — Cập nhật tài liệu và ví dụ

Sơ đồ module, hướng dẫn onboarding và ví dụ code cần dùng cùng thuật ngữ với source. Một tài liệu gọi là `EnrollStudentInCourse` trong khi code vẫn chỉ có `DataService` sẽ làm người đọc mất niềm tin vào bản đồ kiến trúc.

## 10. Đánh giá một cấu trúc có thể tự giải thích hay không

Khi review một module hoặc pull request, có thể dùng các câu hỏi sau:

| Câu hỏi | Dấu hiệu tốt |
| --- | --- |
| Nhìn vào tên package cấp cao, có nhận ra khả năng nghiệp vụ không? | Tên như `course-enrollment`, `course-publishing`, `learning-progress`. |
| Có thể tìm điểm bắt đầu của một hành động người dùng không? | Có use case tên theo mục tiêu và input/output rõ. |
| Entity và policy có diễn đạt quy tắc miền không? | Tên phản ánh khái niệm, method phản ánh hành vi và bất biến. |
| Port có nói rõ nhu cầu của vùng trong không? | Tên theo năng lực, không phụ thuộc công nghệ. |
| Adapter có làm lộ chi tiết tích hợp đúng vị trí không? | Tên và nội dung cho biết HTTP, PostgreSQL, SMTP, queue... |
| Có thể thay kênh giao tiếp hoặc storage mà không đổi chính sách không? | Thêm/thay adapter và composition root; use case không import framework. |
| Test có mô tả hành vi nghiệp vụ không? | Tên test nói điều kiện và kết quả quan sát được. |
| Cấu trúc có quá nhiều lớp hoặc abstraction không cần thiết không? | Mỗi boundary giải quyết một lý do thay đổi hoặc một nhu cầu kiểm thử cụ thể. |

Không cần mọi dự án có cùng tên thư mục. Hãy đánh giá xem người đọc có hiểu được ý định, trách nhiệm và hướng phụ thuộc từ cấu trúc thực tế hay không.

## 11. Bài tập tự kiểm tra

**Câu 1.** Một package cấp cao có tên `postgres/` và chứa toàn bộ controller, use case, entity lẫn query. Cấu trúc đó đang nói lên điều gì?

**Gợi ý:** Nó đặt công nghệ lưu trữ làm trung tâm, trong khi người đọc khó nhận diện các khả năng nghiệp vụ. Nên tổ chức để nghiệp vụ và boundary xuất hiện rõ ở cấp cao, còn PostgreSQL ở adapter.

**Câu 2.** `EnrollmentStore` và `PostgresEnrollmentStore` khác nhau ở ý nghĩa nào?

**Gợi ý:** Tên đầu mô tả port/năng lực mà ứng dụng cần; tên sau mô tả adapter cụ thể dùng PostgreSQL để hiện thực năng lực đó.

**Câu 3.** Đổi tên `services/` thành `use-cases/` có đủ để hệ thống tuân thủ Clean Architecture không?

**Gợi ý:** Không. Cần kiểm tra nội dung và dependency. Nếu use case vẫn import ORM, router hoặc adapter, hướng phụ thuộc vẫn sai.

**Câu 4.** Tại sao `PublishCourse` thường truyền đạt ý định tốt hơn `SaveCourse` khi người dùng yêu cầu công bố khóa học?

**Gợi ý:** Công bố là mục tiêu nghiệp vụ, có thể gồm kiểm tra điều kiện và chuyển trạng thái. Lưu chỉ là một thao tác kỹ thuật có thể xảy ra trong quá trình đó.

**Câu 5.** Có nên tạo interface cho mọi class để dễ thay thế không?

**Gợi ý:** Không. Hãy tạo abstraction tại boundary có nhu cầu thay đổi, kiểm thử hoặc đảo ngược phụ thuộc rõ ràng. Interface không có lý do tồn tại sẽ làm tăng gián tiếp và chi phí bảo trì.

## 12. Ghi nhớ

Kiến trúc nên giúp người đọc nhận ra **sản phẩm làm gì và vì sao các thành phần tồn tại**. Tên entity, policy và use case cần phản ánh ngôn ngữ nghiệp vụ; cấu trúc cấp cao nên cho thấy các khả năng của sản phẩm; port mô tả nhu cầu của phần trong; adapter nêu rõ cơ chế tích hợp ở bên ngoài. Khi tên, cấu trúc và hướng phụ thuộc cùng thể hiện một ý định, mã nguồn trở thành bản đồ đáng tin cậy để phát triển và thay đổi hệ thống.
