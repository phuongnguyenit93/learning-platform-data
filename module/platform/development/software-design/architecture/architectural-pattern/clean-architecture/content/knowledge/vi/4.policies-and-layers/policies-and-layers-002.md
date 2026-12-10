# Trách nhiệm và mức độ ổn định của tầng domain

## 1. Vì sao tầng domain là phần cần bảo vệ?

Một nền tảng học tập có thể bắt đầu bằng giao diện web, lưu dữ liệu trong PostgreSQL và sử dụng một framework HTTP. Sau đó đội phát triển có thể bổ sung ứng dụng di động, đổi framework, chuyển một phần dữ liệu sang dịch vụ khác hoặc bổ sung hàng đợi sự kiện. Những thay đổi này chủ yếu liên quan đến **cách hệ thống hoạt động về mặt kỹ thuật**.

Trong khi đó, các quy tắc như “khóa học chỉ nhận đăng ký khi đã công bố”, “không được cấp chứng nhận khi chưa hoàn thành đủ điều kiện” hay “một người học không thể đăng ký cùng một khóa học hai lần” mô tả **điều sản phẩm phải bảo đảm**. Chúng vẫn có ý nghĩa ngay cả khi bỏ giao diện, database và framework hiện tại.

Trong **Clean Architecture**, phần mã biểu diễn những khái niệm, hành vi và quy tắc như vậy được đặt ở **tầng domain** (miền nghiệp vụ). Tầng domain là phần gần lõi nhất của thiết kế: nó phải thể hiện chính sách bằng ngôn ngữ của bài toán và không phụ thuộc vào các cơ chế kỹ thuật có thể thay thế.

Bài học này thuộc chương **Chính sách và tầng** và tập trung vào hai câu hỏi:

1. **Trách nhiệm:** Tầng domain nên quyết định điều gì, và điều gì nên thuộc application/use case hoặc adapter?
2. **Mức độ ổn định:** Vì sao domain thường ổn định trước các thay đổi công nghệ, và khi nào chính domain cần thay đổi?

Sau bài học, người học có thể phân loại một quy tắc theo đúng tầng, xây dựng entity và domain policy độc lập, thiết kế ranh giới phụ thuộc hợp lý và kiểm thử chính sách mà không phải khởi chạy framework hay cơ sở dữ liệu.

## 2. Tầng domain nằm ở đâu trong Clean Architecture?

Clean Architecture thường mô tả bốn vòng: **Entities**, **Use Cases**, **Interface Adapters** và **Frameworks & Drivers**. Trong cách diễn giải phổ biến, các entity và chính sách miền thuộc phần **domain**; use case thuộc **application**; controller, presenter và repository implementation thuộc adapter; database driver và web framework ở vòng ngoài.

~~~mermaid
flowchart LR
    F["Frameworks & Drivers<br/>HTTP, database driver, UI"] --> A["Interface Adapters<br/>Controller, presenter, persistence adapter"]
    A --> U["Use Cases / Application<br/>Quy trình ứng dụng, ports"]
    U --> D["Domain / Entities<br/>Khái niệm, bất biến, chính sách"]
~~~

Mũi tên trong sơ đồ diễn đạt **hướng phụ thuộc mã nguồn** từ ngoài vào trong. Domain không import controller, ORM, repository adapter hoặc use case. Use case có thể import các kiểu và quy tắc domain; adapter có thể import cả hợp đồng application và kiểu domain để thực hiện việc chuyển đổi.

Tên gọi “domain layer” thường xuất hiện trong kiến trúc phân tầng và Domain-Driven Design (DDD). Không nên hiểu rằng Clean Architecture bắt buộc có đúng một package tên `domain` hoặc bắt buộc dùng toàn bộ chiến thuật DDD. Điều quan trọng là vai trò và chiều phụ thuộc: **chính sách miền nằm ở phía trong, chi tiết tích hợp ở phía ngoài**.

### Domain chịu trách nhiệm gì?

Tầng domain mô hình hóa:

- **Khái niệm nghiệp vụ:** khóa học, lượt đăng ký, bài học, tiến độ học, chứng nhận.
- **Trạng thái và vòng đời hợp lệ:** khóa học nháp → đã công bố → ngừng cung cấp; đăng ký chờ duyệt → được duyệt hoặc bị từ chối.
- **Bất biến (invariant):** điều kiện phải đúng với mỗi đối tượng hoặc trạng thái nghiệp vụ hợp lệ.
- **Quy tắc và phép quyết định:** có được đăng ký ngay lúc này không, có đủ điều kiện cấp chứng nhận không, một chuyển trạng thái có được phép không.
- **Hành vi có ý nghĩa miền:** `publish()`, `closeEnrollment()`, `markCompleted()` thay vì chỉ có hàm đổi trường dữ liệu chung chung.
- **Kết quả hoặc lỗi mang ý nghĩa nghiệp vụ:** `CourseNotPublished`, `EnrollmentDeadlinePassed`, `AlreadyCertified`.

Một số thành phần có thể dùng để biểu đạt các trách nhiệm này là entity, value object, domain service và domain policy. Cách biểu đạt có thể là class, hàm thuần hoặc kiểu dữ liệu bất biến; **domain không đồng nghĩa với một tập các class có thật nhiều getter/setter**.

### Domain không nên chịu trách nhiệm gì?

Tầng domain thường không cần biết:

- Request đến từ REST, GraphQL, CLI hay queue; HTTP status cần trả là bao nhiêu.
- Database là PostgreSQL hay MongoDB; bảng dữ liệu có tên gì; ORM cần annotation/decorator nào.
- Cơ chế khởi tạo dependency, cấu hình môi trường hoặc tên module của framework.
- Format JSON của response, nội dung màn hình hay cách bản địa hóa thông báo.
- Cách gửi email, thao tác message broker, retry network hay ghi log kỹ thuật.

Một hành vi có sử dụng dữ liệu từ database **vẫn có thể là chính sách domain**. Vấn đề là nơi quyết định quy tắc và nơi thực hiện I/O được tách ra: application lấy dữ liệu cần thiết qua port, domain áp dụng chính sách trên dữ liệu đã nhận, adapter phụ trách I/O.

## 3. Nhận diện entity, value object, domain policy và domain service

Tầng domain không chỉ chứa “bảng dữ liệu đã đổi thành class”. Các khối xây dựng thường gặp có trách nhiệm khác nhau:

| Khối xây dựng | Đặc trưng | Ví dụ trong nền tảng học tập |
| --- | --- | --- |
| **Entity** | Có danh tính, trạng thái và hành vi riêng; bảo vệ bất biến của đối tượng. | `Course` có mã khóa học, trạng thái công bố và quy tắc mở đăng ký. |
| **Value Object** | Được nhận diện chủ yếu bằng giá trị; lý tưởng là bất biến và tự kiểm tra tính hợp lệ. | `CourseId`, `EnrollmentWindow`, `ProgressPercent`. |
| **Domain Policy** | Diễn đạt một quyết định/quy tắc miền, có thể dùng một hoặc nhiều dữ kiện. | `CertificationEligibilityPolicy` đánh giá đủ điều kiện cấp chứng nhận. |
| **Domain Service** | Hành vi nghiệp vụ không thuộc tự nhiên về một entity/value object riêng lẻ. | Tính điều kiện chuyển tín chỉ giữa hai chương trình học, nếu quy tắc thật sự cần phối hợp nhiều khái niệm. |
| **Domain Event** *(khi cần)* | Ghi nhận một sự kiện có ý nghĩa nghiệp vụ đã xảy ra. | `CoursePublished` hoặc `EnrollmentApproved`. |

Không phải dự án nào cũng cần tất cả các loại. Ví dụ, một quy tắc nhỏ có thể nằm trong method của `Course`; không nên tạo `CoursePolicyServiceManager` chỉ để gọi chuyển tiếp method đó.

### Bất biến khác với kiểm tra định dạng

Giả sử API nhận `studentId` và `courseId`:

- “`courseId` phải là chuỗi theo định dạng API” là **kiểm tra hợp đồng đầu vào**, thường do inbound adapter xử lý.
- “Mã khóa học phải hợp lệ để tạo một đối tượng `CourseId`” có thể là **bất biến của value object**.
- “Chỉ khóa học đã công bố mới được nhận đăng ký” là **quy tắc nghiệp vụ**, thuộc domain.
- “Trả HTTP 409 khi không thể đăng ký” là **quyết định trình bày giao thức**, thuộc controller/presenter.

Một điều kiện có thể được kiểm tra ở nhiều biên vì mục đích khác nhau: controller kiểm tra input để phản hồi sớm, nhưng domain vẫn phải tự bảo vệ bất biến không được phép bị vượt qua khi hệ thống có thêm CLI hoặc background job.

## 4. Phân biệt trách nhiệm domain và application/use case

Hai vùng này đều ở phía trong, đều dùng thuật ngữ nghiệp vụ và thường thay đổi khi sản phẩm thay đổi. Tuy nhiên, chúng trả lời hai loại câu hỏi khác nhau:

- **Domain:** “Quy tắc nào phải đúng?”; “Một trạng thái/chuyển đổi có hợp lệ không?”.
- **Application / Use Case:** “Để hoàn thành mục tiêu này, cần gọi các bước nào, theo thứ tự nào, và cần tương tác với những cổng nào?”.

Ví dụ use case **Đăng ký khóa học** có thể:

1. Kiểm tra dữ liệu đầu vào ở cấp lệnh ứng dụng.
2. Yêu cầu port tìm khóa học.
3. Gọi entity để xác định khóa học có cho phép đăng ký ở thời điểm được cung cấp hay không.
4. Yêu cầu port lưu đăng ký nếu chưa tồn tại.
5. Trả kết quả `enrolled` hoặc `already-enrolled` cho phía gọi.

Quy tắc “chỉ khóa học đã công bố và chưa hết hạn mới nhận đăng ký” thuộc domain. Thứ tự “tìm → kiểm tra → lưu → trả kết quả” thuộc use case. Việc gửi câu lệnh `INSERT` thuộc adapter lưu trữ.

| Câu hỏi/việc cần làm | Vị trí điển hình | Lý do |
| --- | --- | --- |
| Một khóa học đã đóng có được nhận đăng ký? | Domain | Chính sách không phụ thuộc công nghệ. |
| Tìm khóa học rồi gọi chính sách trước khi lưu? | Application/use case | Điều phối mục tiêu của người dùng. |
| Use case cần đọc khóa học bằng hợp đồng nào? | Port ở phía trong, thường thuộc application | Vùng tiêu thụ định nghĩa nhu cầu, adapter hiện thực. |
| Tìm khóa học bằng truy vấn SQL nào? | Persistence adapter | Chi tiết phụ thuộc database. |
| Dùng HTTP 404 hay 409 cho một lỗi? | HTTP adapter/presenter | Chính sách biểu diễn response của giao thức. |
| Nhận thời gian hiện tại từ đâu? | Application qua `Clock` port hoặc truyền giá trị thời gian | Chính sách domain nhận dữ liệu thời gian, tránh bị buộc vào đồng hồ thật. |
| Kết nối adapter nào vào use case? | Composition root | Lắp ghép dependency ở vùng ngoài. |

**Điểm tinh tế:** Một domain policy cần dữ liệu của nhiều entity không nhất thiết phải tự truy cập repository. Use case có thể tập hợp dữ kiện và truyền vào policy. Nếu một mô hình domain đặc thù cần port ở domain, cổng đó phải là hợp đồng vùng trong và không được import hạ tầng. Nơi đặt port là quyết định thiết kế dựa vào chủ thể thực sự tiêu thụ nó.

## 5. “Ổn định” của domain là ổn định theo chiều thay đổi

“Domain ổn định” không có nghĩa domain bất biến, ít sửa file nhất, luôn chạy nhanh hơn, hay hoàn toàn không có lỗi. Ổn định ở đây là **ít bị buộc phải sửa vì những thay đổi không liên quan đến chính sách nghiệp vụ**.

Giả sử hệ thống có bốn thay đổi:

| Thay đổi | Bộ phận dự kiến đổi | Domain có cần sửa? |
| --- | --- | --- |
| Đổi HTTP framework hoặc tên route | Inbound adapter, bootstrap | **Thường không**, nếu mục tiêu và hợp đồng use case giữ nguyên. |
| Chuyển lưu trữ sang database khác | Outbound adapter, persistence mapping, composition root | **Thường không**, nếu đặc tính hành vi mà port hứa hẹn được giữ nguyên. |
| Thêm ứng dụng mobile gọi cùng nghiệp vụ | Inbound adapter/presenter mới | **Thường không**, nếu không phát sinh quy tắc mới. |
| Chỉ khóa học đã công bố, chưa hết hạn, và được chủ sở hữu phê duyệt mới cho đăng ký | Domain và có thể application/test | **Có**, vì chính sách thực sự đã đổi. |

Khi chính sách đổi, ta **muốn** sửa domain vì đó là nơi sở hữu sự thật nghiệp vụ. Để domain ổn định không phải là cố định mọi quy tắc bằng cách đẩy chúng sang controller, file cấu hình hoặc SQL. Làm vậy chỉ giấu biến động nghiệp vụ ở nơi khác và khiến hệ thống khó hiểu hơn.

### Vì sao lõi cần ít phụ thuộc hơn?

Trong thiết kế phần mềm, một thành phần càng bị nhiều thành phần khác dựa vào thì khi nó thay đổi càng có thể gây tác động lớn. Chính sách trung tâm thường được nhiều use case tái sử dụng. Vì thế, nó cần giao diện rõ ràng, phạm vi trách nhiệm tập trung và ít phụ thuộc vào công nghệ thay đổi nhanh.

~~~mermaid
flowchart TD
    Web["HTTP Adapter"] --> App["Use Case"]
    CLI["CLI Adapter"] --> App
    App --> Domain["Domain Policy"]
    Pg["PostgreSQL Adapter"] -.-> Port["Persistence Port"]
    App --> Port
~~~

Sơ đồ trên chỉ nhằm chỉ ra domain được nhiều kênh và use case sử dụng gián tiếp. Khi kiểm tra source code, hãy giữ nguyên tắc: **các thành phần ngoài phụ thuộc vào phần trong**; use case có thể cần port, adapter hiện thực port. Đường nối use case–port tượng trưng cho quan hệ sử dụng hợp đồng, không phải một vòng phụ thuộc hai chiều.

### Ổn định không đồng nghĩa với không có dependency

Domain có thể phụ thuộc vào:

- Ngôn ngữ lập trình và các thư viện chuẩn phù hợp.
- Những kiểu dữ liệu, value object và domain policy khác ở cùng vùng trong.
- Các thư viện thuần, ổn định, nếu lợi ích rõ ràng và không kéo theo framework/hạ tầng.

Điểm cần kiểm soát là **hướng và bản chất phụ thuộc**. Một class domain import ORM, web framework hoặc service gửi email thường đang đánh đổi khả năng độc lập của lõi. Ngược lại, một use case import `Course` hoặc `EnrollmentPolicy` là phù hợp với Dependency Rule.

## 6. Ví dụ xuyên suốt: chính sách đăng ký khóa học

Xét quy tắc của nền tảng học tập:

1. Chỉ khóa học ở trạng thái **PUBLISHED** mới cho đăng ký.
2. Đăng ký được chấp nhận đến hết thời điểm hạn chót; sau hạn chót thì bị từ chối.
3. Một người học chỉ có một đăng ký cho mỗi khóa học.
4. API có thể trả lỗi tương ứng với lý do nghiệp vụ.

Hãy phân trách nhiệm trước khi viết mã:

- Domain quyết định điều kiện **đã công bố** và **chưa hết hạn**.
- Application điều phối việc tìm khóa học, lấy thời gian kiểm tra, yêu cầu lưu và trả kết quả.
- Persistence adapter bảo đảm thao tác **lưu nếu chưa có** theo hợp đồng, kể cả khi hai request đến đồng thời.
- HTTP adapter xác thực hình dạng request, ánh xạ lỗi nghiệp vụ thành response.
- Composition root nối adapter thật với use case.

### 6.1. Domain entity tự bảo vệ quy tắc

~~~typescript
// domain/course.ts
export type CourseState = "DRAFT" | "PUBLISHED" | "ARCHIVED";

export type EnrollmentRuleCode =
  | "COURSE_NOT_PUBLISHED"
  | "ENROLLMENT_DEADLINE_PASSED";

export class EnrollmentRuleViolation extends Error {
  constructor(public readonly code: EnrollmentRuleCode) {
    super(code);
    this.name = "EnrollmentRuleViolation";
  }
}

export class Course {
  constructor(
    public readonly id: string,
    public readonly state: CourseState,
    private readonly enrollmentDeadlineMs: number
  ) {
    if (!id.trim() || !Number.isFinite(enrollmentDeadlineMs)) {
      throw new Error("INVALID_COURSE");
    }
  }

  ensureEnrollmentAllowedAt(nowMs: number): void {
    if (!Number.isFinite(nowMs)) {
      throw new Error("INVALID_TIME");
    }

    if (this.state !== "PUBLISHED") {
      throw new EnrollmentRuleViolation("COURSE_NOT_PUBLISHED");
    }

    // Quy ước: tại đúng thời điểm hạn chót vẫn được đăng ký.
    if (nowMs > this.enrollmentDeadlineMs) {
      throw new EnrollmentRuleViolation("ENROLLMENT_DEADLINE_PASSED");
    }
  }
}
~~~

Đoạn mã chỉ dùng dữ liệu đầu vào và kiểu của ngôn ngữ lập trình; nó không import Express, Prisma hay PostgreSQL. Mốc thời gian dùng **Unix timestamp tính bằng mili giây** để so sánh nhất quán; việc người dùng nhập múi giờ hoặc hệ thống hiển thị lịch thuộc biên giao tiếp.

Quy tắc có ý nghĩa rõ ràng trong tên `ensureEnrollmentAllowedAt`. Nếu sau này chính sách cho phép đăng ký muộn thêm một ngày, đây là vị trí thích hợp để sửa. Nếu database đổi, method này vẫn không có lý do phải đổi.

**Vì sao truyền `nowMs` vào method?** Vì domain cần **thời điểm để ra quyết định**, chứ không cần biết thời gian được lấy từ máy chủ, thiết bị người dùng hay một dịch vụ bên ngoài. Điều này giúp kiểm thử đúng ranh giới “trước / đúng / sau hạn chót” mà không phụ thuộc đồng hồ thật.

### 6.2. Use case phối hợp, không quyết định thay domain

~~~typescript
// application/enroll-student.ts
import { Course } from "../domain/course";

export interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

export interface EnrollmentStore {
  saveIfAbsent(
    studentId: string,
    courseId: string
  ): Promise<"created" | "exists">;
}

export interface Clock {
  nowMs(): number;
}

export type EnrollStudentInput = {
  studentId: string;
  courseId: string;
};

export type EnrollStudentResult = {
  status: "enrolled" | "already-enrolled";
};

export class EnrollStudent {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly enrollments: EnrollmentStore,
    private readonly clock: Clock
  ) {}

  async execute(input: EnrollStudentInput): Promise<EnrollStudentResult> {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) {
      throw new Error("COURSE_NOT_FOUND");
    }

    course.ensureEnrollmentAllowedAt(this.clock.nowMs());

    const outcome = await this.enrollments.saveIfAbsent(
      input.studentId,
      course.id
    );

    return {
      status: outcome === "created" ? "enrolled" : "already-enrolled"
    };
  }
}
~~~

`EnrollStudent` import `Course`, nhưng không import `PostgresCourseCatalog` hay `PostgresEnrollmentStore`. Nó định nghĩa các port theo nhu cầu ứng dụng:

- `CourseCatalog` đọc thông tin cần cho quyết định.
- `EnrollmentStore` yêu cầu lưu đăng ký với kết quả rõ ràng.
- `Clock` cung cấp thời điểm kiểm tra một cách có thể thay thế khi kiểm thử.

`EnrollmentStore.saveIfAbsent` được thiết kế với ý nghĩa “tạo một đăng ký nếu chưa có”. Hợp đồng này quan trọng hơn một API mơ hồ như `save(entity)` vì nó diễn đạt được kết quả nghiệp vụ và yêu cầu bảo vệ tính duy nhất.

### 6.3. Adapter thực hiện I/O mà không sở hữu chính sách

~~~typescript
// adapters/persistence/postgres-enrollment-store.ts
import { EnrollmentStore } from "../../application/enroll-student";

type SqlDatabase = {
  query(
    sql: string,
    params: readonly unknown[]
  ): Promise<{ rowCount: number | null }>;
};

export class PostgresEnrollmentStore implements EnrollmentStore {
  constructor(private readonly database: SqlDatabase) {}

  async saveIfAbsent(
    studentId: string,
    courseId: string
  ): Promise<"created" | "exists"> {
    const result = await this.database.query(
      "INSERT INTO enrollments (student_id, course_id) " +
        "VALUES ($1, $2) " +
        "ON CONFLICT (student_id, course_id) DO NOTHING",
      [studentId, courseId]
    );

    return result.rowCount === 1 ? "created" : "exists";
  }
}
~~~

Ví dụ giả định bảng `enrollments` có unique constraint trên cặp `(student_id, course_id)`. Adapter **phải** thực thi đúng tính nguyên tử của `saveIfAbsent`. Chỉ kiểm tra `exists` rồi mới `insert` bằng hai truy vấn riêng biệt có thể gây trùng khi nhiều yêu cầu đồng thời.

Tính duy nhất của đăng ký là một **quy tắc nghiệp vụ**; unique constraint và `INSERT ... ON CONFLICT` là **cơ chế kỹ thuật bảo đảm quy tắc** tại boundary lưu trữ. Việc có logic bảo vệ ở database không có nghĩa tất cả nghiệp vụ nên được chuyển vào SQL. Ngược lại, chỉ viết rule trong domain mà không bảo đảm tính nhất quán khi dữ liệu được ghi cũng chưa đủ cho các bất biến liên quan đến nhiều request.

**Lưu ý về cạnh tranh trạng thái:** Ví dụ tách “kiểm tra khóa học được phép đăng ký” khỏi “lưu đăng ký”. Nếu khóa học có thể bị đóng giữa hai bước, hệ thống thực tế cần xác định bất biến phải được bảo đảm tại thời điểm nào và cân nhắc transaction, khóa dữ liệu, điều kiện ghi hoặc một hợp đồng lưu nguyên tử rộng hơn. Cách phối hợp transaction có thể nằm ở application port và được hiện thực trong adapter; quyết định “đóng thì không nhận” vẫn thuộc chính sách domain.

### 6.4. HTTP adapter và composition root thuộc vùng ngoài

HTTP controller nhận body, xác thực kiểu và chuyển sang `EnrollStudentInput`. Khi domain trả `EnrollmentRuleViolation`, controller/presenter có thể ánh xạ:

| Kết quả của phần trong | Ví dụ biểu diễn qua HTTP |
| --- | --- |
| `status: "enrolled"` | `201 Created`, JSON có trạng thái đăng ký. |
| `status: "already-enrolled"` | `200 OK` hoặc lựa chọn giao thức phù hợp với API. |
| `COURSE_NOT_FOUND` | `404 Not Found`. |
| `COURSE_NOT_PUBLISHED` hoặc `ENROLLMENT_DEADLINE_PASSED` | `409 Conflict` hoặc quy ước lỗi đã thống nhất của API. |

Cùng một lỗi nghiệp vụ có thể được hiển thị bằng thông báo tiếng Việt trên web hoặc được ghi vào kết quả của job nền. Domain chỉ mang **ý nghĩa lỗi**, không mang HTTP status hay văn bản giao diện.

Composition root có nhiệm vụ lắp ghép:

~~~typescript
// bootstrap/composition-root.ts (phác họa)
const database = createDatabaseConnection(settings);
const courses = new PostgresCourseCatalog(database);
const enrollments = new PostgresEnrollmentStore(database);
const clock = new SystemClock();

const enrollStudent = new EnrollStudent(courses, enrollments, clock);
const controller = new EnrollmentHttpController(enrollStudent);
~~~

Các thành phần như `PostgresCourseCatalog`, `SystemClock` và `EnrollmentHttpController` là adapter cần triển khai riêng. Đoạn code minh họa điểm lắp ghép, không phải file chạy độc lập. Composition root ở vòng ngoài được phép biết cả implementation lẫn hợp đồng; domain thì không.

## 7. Hướng phụ thuộc và hướng thực thi là hai chuyện khác nhau

Khi chương trình chạy, use case có thể gọi port lưu trữ, rồi adapter thực hiện truy vấn. Nhìn từ trình tự thực thi, dữ liệu “đi ra ngoài” tới database. Nhưng Dependency Rule nói về **source code biết và import ai**, không phải hướng của lời gọi runtime.

~~~mermaid
flowchart LR
    A["HTTP Controller"] -->|"gọi"| U["EnrollStudent"]
    U -->|"dùng"| D["Course (Domain)"]
    U -->|"gọi interface"| P["EnrollmentStore (Port)"]
    I["PostgresEnrollmentStore"] -.->|"implements"| P
    I -->|"query"| DB[("PostgreSQL")]
~~~

Adapter phụ thuộc vào port vì adapter phải biết interface mà nó thực hiện. Use case chỉ phụ thuộc vào port được đặt ở phía trong. Domain không phụ thuộc vào adapter hay port lưu trữ của application nếu bản thân chính sách chỉ cần dữ liệu được truyền vào.

Một dấu hiệu cần xem xét: file `domain/course.ts` import `PrismaClient`; method `ensureEnrollmentAllowedAt` tự lấy bản ghi khóa học; hoặc class `Course` kế thừa entity base class của ORM. Khi đó cách triển khai khiến chính sách và cơ chế lưu trữ bị buộc vào nhau.

**Định hướng giải quyết:** tách model persistence và domain model, chuyển đổi ở adapter, để application điều phối quá trình nạp dữ liệu và để domain quyết định trên các đối tượng đã được xây dựng hợp lệ.

## 8. Điều gì khiến một domain “kém ổn định”?

Không phải hệ thống nào có `domain/` cũng có lõi ổn định. Có hai nguồn thay đổi khác nhau cần tách bạch:

### 8.1. Biến động do chính sách nghiệp vụ

Ví dụ, sản phẩm bổ sung học phí theo nhóm người học, yêu cầu phê duyệt trước khi đăng ký, hoặc thay điều kiện cấp chứng nhận. Đây là thay đổi **đúng lý do** khiến domain phải phát triển.

Khi quy tắc quá lớn, mâu thuẫn hoặc thay đổi thường xuyên, có thể chia domain thành các bounded context hoặc nhóm policy nhỏ có trách nhiệm rõ ràng. Mục tiêu không phải làm domain “bất động”, mà làm cho mỗi thay đổi có **vùng ảnh hưởng dễ dự đoán**.

### 8.2. Biến động bị truyền vào từ hạ tầng

Ví dụ:

- Tên cột database đổi khiến method của `Course` phải sửa.
- Chuyển từ Express sang NestJS khiến domain phải thay kiểu input.
- Một phiên bản ORM mới buộc entity nghiệp vụ sửa decorator.
- Format response cho ứng dụng mobile thay đổi khiến domain bổ sung trường hiển thị.

Những sửa đổi này cho thấy biên giữa chính sách và chi tiết kỹ thuật đang bị xuyên thủng. Việc đổi một adapter có thể là công việc đáng kể, nhưng không nên bắt domain đổi chỉ để đáp ứng chữ ký API của framework.

### 8.3. “Ổn định” không phải lý do để tạo hàng loạt abstraction

Không phải class nào cũng cần interface, DTO, mapper và factory riêng. Nếu mỗi thao tác thuần nhỏ phải đi qua nhiều lớp trung gian, code có thể khó đọc và khó thay đổi hơn.

Thường chỉ nên tạo ranh giới khi có:

1. Một khác biệt rõ ràng về **trách nhiệm** hoặc **lý do thay đổi**.
2. Một dependency hướng ra ngoài cần được đảo ngược, ví dụ database, email, thời gian hoặc hệ thống thanh toán.
3. Một hợp đồng có giá trị cho nhiều kênh sử dụng hoặc cho kiểm thử.

Mục tiêu là giảm sự lan truyền của thay đổi, không phải tối đa hóa số tầng thư mục.

## 9. Kiểm thử cho thấy domain có độc lập thật hay không

Domain thuần có thể được kiểm thử mà không mở port HTTP, kết nối database hay khởi động dependency injection container.

### 9.1. Kiểm thử quy tắc trong entity

~~~typescript
// tests/course.test.ts (Node assert, ví dụ độc lập)
import { strict as assert } from "node:assert";
import { Course, EnrollmentRuleViolation } from "../domain/course";

const deadline = Date.parse("2026-12-31T23:59:59.000Z");
const published = new Course("course-42", "PUBLISHED", deadline);
const draft = new Course("course-42", "DRAFT", deadline);

// Trước và đúng hạn chót đều được chấp nhận.
assert.doesNotThrow(() => published.ensureEnrollmentAllowedAt(deadline - 1));
assert.doesNotThrow(() => published.ensureEnrollmentAllowedAt(deadline));

// Qua hạn chót bị từ chối bởi một lỗi nghiệp vụ.
assert.throws(
  () => published.ensureEnrollmentAllowedAt(deadline + 1),
  (error: unknown) =>
    error instanceof EnrollmentRuleViolation &&
    error.code === "ENROLLMENT_DEADLINE_PASSED"
);

// Khóa học nháp bị từ chối dù chưa đến hạn.
assert.throws(
  () => draft.ensureEnrollmentAllowedAt(deadline - 1),
  (error: unknown) =>
    error instanceof EnrollmentRuleViolation &&
    error.code === "COURSE_NOT_PUBLISHED"
);
~~~

Kiểm thử này chứng minh một thuộc tính hữu ích: domain áp dụng chính sách từ dữ liệu được cung cấp và trả lỗi xác định. Không có mock framework hay database vì domain không phụ thuộc các thứ đó.

### 9.2. Kiểm thử use case với port giả

~~~typescript
// tests/enroll-student.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Course, EnrollmentRuleViolation } from "../domain/course";
import { EnrollStudent } from "../application/enroll-student";

let writes = 0;
const useCase = new EnrollStudent(
  {
    async findById() {
      return new Course("course-42", "DRAFT", 5000);
    }
  },
  {
    async saveIfAbsent() {
      writes += 1;
      return "created";
    }
  },
  { nowMs: () => 1000 }
);

await assert.rejects(
  useCase.execute({ studentId: "student-17", courseId: "course-42" }),
  (error: unknown) =>
    error instanceof EnrollmentRuleViolation &&
    error.code === "COURSE_NOT_PUBLISHED"
);

assert.equal(writes, 0); // Không ghi khi domain từ chối đăng ký.
~~~

Use case test có thể kiểm tra thứ tự phối hợp và lỗi nghiệp vụ mà không truy cập hạ tầng. Nhưng **test này chưa chứng minh adapter lưu dữ liệu đúng**: vẫn cần integration test với database thật để xác minh unique constraint, tính nguyên tử và xử lý đồng thời.

### 9.3. Kiểm thử hướng phụ thuộc

Có thể dùng công cụ kiểm tra import hoặc quy tắc lint để thiết lập các ràng buộc sau:

~~~text
domain        -> domain hoặc thư viện thuần được cho phép
application   -> application, domain
adapters      -> application, domain, framework/driver
bootstrap     -> application, domain, adapters, framework/driver
~~~

Với kiểu tổ chức này, **application có thể định nghĩa port** và adapter hiện thực port. Không có import từ `domain` sang `application` hoặc `adapters`, và không có import từ `application` sang implementation trong `adapters`. Quy tắc có thể thay đổi theo kiến trúc dự án, nhưng luôn phải kiểm tra Dependency Rule bằng **đồ thị phụ thuộc thực tế**, thay vì dựa vào tên thư mục.

## 10. Các sai lầm thường gặp khi phân chia tầng

| Dấu hiệu | Vì sao gây vấn đề? | Cách sửa |
| --- | --- | --- |
| `Course` chứa method `saveToDatabase()` | Entity phụ thuộc persistence và khó kiểm thử độc lập. | Entity chỉ giữ chính sách; application yêu cầu lưu qua port. |
| Controller tự kiểm tra trạng thái công bố và hạn đăng ký | Quy tắc dễ bị lặp ở REST, CLI và background job. | Chuyển quyết định vào domain; controller chỉ chuyển input/lỗi. |
| Use case tự viết SQL vì “thuộc nghiệp vụ” | Trộn quy trình ứng dụng với chi tiết lưu trữ. | Định nghĩa port theo nhu cầu, để adapter thực hiện truy vấn. |
| Tạo entity bằng cách kế thừa class ORM | Miền bị ràng buộc với vòng đời và API framework. | Dùng domain model độc lập; ánh xạ record tại adapter. |
| Chỉ dùng DTO với getter/setter, toàn bộ quy tắc nằm trong `CourseService` chung | Domain model thiếu hành vi và quy tắc khó định vị. | Đưa bất biến vào entity/value object hoặc domain policy thích hợp. |
| Domain đọc `Date.now()` trong mọi method cần kiểm thử theo thời gian | Kết quả test phụ thuộc thời điểm chạy, khó tái tạo ranh giới. | Truyền thời gian vào domain; use case lấy thời gian qua port nếu cần. |
| Đổi quy tắc đăng ký bằng cấu hình HTTP controller | Chính sách không nhất quán giữa các kênh. | Đưa tham số chính sách vào model/domain policy với cách nạp do application điều phối. |
| Tin rằng một unit test với repository giả bảo đảm mọi yêu cầu đồng thời | Logic kiểm tra và lưu có thể cạnh tranh ở database thật. | Bổ sung integration test và cơ chế nhất quán ở adapter/transaction. |
| Tạo nhiều interface không có trường hợp thay thế thực tế | Abstraction làm tăng độ phức tạp không cần thiết. | Chỉ trừu tượng hóa tại boundary có lý do thay đổi hoặc kiểm thử rõ ràng. |

Một quy tắc dễ nhớ là **nghiệp vụ quyết định “có được làm không”; use case quyết định “làm theo quy trình nào”; adapter quyết định “kết nối và biểu diễn bằng công nghệ nào”**.

## 11. Hướng dẫn thiết kế domain đủ ổn định cho thay đổi

Khi triển khai một tính năng mới, có thể thực hiện theo trình tự:

1. **Viết quy tắc bằng ngôn ngữ nghiệp vụ.** Ví dụ: “khóa học nháp không nhận đăng ký” thay vì “trả status 409 nếu `published = false`”.
2. **Xác định đối tượng có trách nhiệm bảo vệ quy tắc.** Hỏi quy tắc thuộc một entity, một value object hay một policy phối hợp nhiều khái niệm.
3. **Làm rõ input cần thiết để quyết định.** Ví dụ `Course` cần trạng thái và hạn chót, thêm thời điểm hiện tại do bên gọi cung cấp.
4. **Viết domain không phụ thuộc I/O.** Không dùng HTTP object, ORM entity hoặc database driver trong chữ ký domain.
5. **Tạo use case cho mục tiêu của người dùng.** Use case chuẩn bị dữ liệu, áp dụng chính sách và điều phối các port.
6. **Định nghĩa port tại phía tiêu thụ.** Port phải nói được hành vi cần bảo đảm, chẳng hạn `saveIfAbsent`, thay vì chỉ bọc một API framework.
7. **Viết adapter và composition root ở vòng ngoài.** Adapter chịu trách nhiệm ánh xạ dữ liệu; composition root nối implementation phù hợp.
8. **Kiểm thử theo ranh giới.** Unit test cho chính sách domain; use case test cho phối hợp; integration test cho hợp đồng adapter và tính nhất quán; kiểm tra import để ngăn phụ thuộc ngược.

Khi một yêu cầu thay đổi xuất hiện, hãy hỏi “đó là thay đổi **chính sách** hay thay đổi **cơ chế**?”. Câu trả lời giúp xác định vùng cần sửa và giới hạn tác động lên phần còn lại của hệ thống.

## 12. Tình huống luyện tập

### Tình huống A — Chuyển từ REST sang xử lý sự kiện

Ứng dụng đang nhận yêu cầu đăng ký qua HTTP, sau đó cần hỗ trợ đăng ký qua message queue. Phần nào nên thêm và phần nào có thể giữ nguyên?

**Gợi ý:** Thêm inbound adapter cho message; dùng lại `EnrollStudent` và domain policy nếu cùng một hành vi và hợp đồng. Composition root bổ sung cách kết nối. Không cần chuyển điều kiện “khóa học đã công bố” vào message handler.

### Tình huống B — Quy định mới: người học phải hoàn tất bài định hướng

Trước khi đăng ký khóa học chuyên sâu, người học phải hoàn thành bài định hướng. Có nên viết điều kiện này trong repository không?

**Gợi ý:** Đây là chính sách nghiệp vụ. Application có thể lấy thông tin tiến độ từ một port, sau đó truyền dữ kiện cho domain policy đánh giá. Adapter chỉ cung cấp dữ liệu, không sở hữu quyết định.

### Tình huống C — Hai request đăng ký cùng lúc

Hai request đồng thời vượt qua kiểm tra domain, cùng cố tạo đăng ký cho một người học và khóa học. Nếu chỉ kiểm tra `exists` rồi `insert`, có rủi ro gì?

**Gợi ý:** Cả hai có thể thấy chưa có bản ghi và cùng tạo. Cần hợp đồng lưu nguyên tử, unique constraint hoặc transaction phù hợp. Quy tắc tính duy nhất vẫn thuộc nghiệp vụ; hạ tầng phải thực hiện đúng cam kết nhất quán.

### Tình huống D — Đổi ngôn ngữ hiển thị lỗi

Ứng dụng chuyển thông báo “Khóa học chưa công bố” sang tiếng Anh. Có cần sửa `EnrollmentRuleViolation` không?

**Gợi ý:** Không nếu domain trả **mã lỗi nghiệp vụ** độc lập với ngôn ngữ. Presenter/controller ánh xạ mã lỗi sang thông điệp và giao thức của từng kênh.

### Tình huống E — Domain đổi thường xuyên vì yêu cầu sản phẩm

Một sản phẩm đang thử nghiệm chính sách đăng ký hằng tuần. Có nên đẩy toàn bộ rule vào controller để domain ít thay đổi hơn?

**Gợi ý:** Không. Domain thay đổi khi chính sách thay đổi là hợp lý. Nên tách policy nhỏ theo lý do thay đổi, viết test hành vi và giữ ranh giới rõ để thay đổi được an toàn.

## 13. Ghi nhớ

Tầng domain chịu trách nhiệm biểu diễn **khái niệm, bất biến và quyết định nghiệp vụ**. Nó không phải bản sao của database schema và không phải nơi chứa mọi thao tác của một yêu cầu HTTP. Application/use case điều phối mục tiêu người dùng; adapter và framework lo cách tương tác với thế giới bên ngoài; composition root lắp ghép các dependency.

**Mức độ ổn định của domain là khả năng giữ chính sách độc lập trước thay đổi kỹ thuật**, không phải cam kết rằng chính sách không bao giờ đổi. Khi quy tắc nghiệp vụ thay đổi, domain cần thay đổi một cách rõ ràng; khi UI, database hoặc framework thay đổi, Dependency Rule và những boundary tốt giúp hạn chế sửa đổi không cần thiết ở lõi.
