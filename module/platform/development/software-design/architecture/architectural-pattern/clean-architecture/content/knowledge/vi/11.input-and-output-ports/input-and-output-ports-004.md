# Thiết kế tham số và kết quả theo ý nghĩa nghiệp vụ thay vì API hạ tầng

## 1. Vì sao hợp đồng ở ranh giới quyết định chất lượng kiến trúc?

Giả sử một nền tảng học tập có chức năng đăng ký khóa học. Hôm nay người học gửi yêu cầu qua HTTP; ngày mai đội vận hành muốn hỗ trợ CLI, ứng dụng di động hoặc một job tự động. Nếu use case nhận trực tiếp `Express.Request`, dùng `PrismaClient` để lưu, rồi trả `Express.Response`, chính sách đăng ký bị buộc vào cách giao tiếp và công nghệ cụ thể.

Một cách thiết kế khác là cho use case nhận **ý định đăng ký**:

- Ai đang yêu cầu?
- Người học nào muốn đăng ký khóa học nào?
- Kết quả nghiệp vụ nào phải được báo: tạo mới, đã tồn tại, không đủ quyền, khóa học đóng hay dữ liệu đã thay đổi?

Và để vùng ngoài lo cách nhận JSON, tra bảng SQL, gọi API hay biểu diễn kết quả thành mã trạng thái HTTP.

Đó là mục đích của **Input Port và Output Port** trong Clean Architecture: tạo những **hợp đồng diễn đạt nhu cầu của phần trong**, không để hạ tầng bên ngoài quyết định cách phần trong nghĩ về nghiệp vụ.

Bài thuộc chương **Input và Output Port**, trong module áp dụng Clean Architecture để tách chính sách khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**. Mục tiêu cụ thể:

1. Phân biệt input port, outbound/output port và output boundary/presenter.
2. Thiết kế request/command và result theo hành động, dữ kiện và trạng thái nghiệp vụ.
3. Ngăn các kiểu HTTP, ORM, SQL, SDK hoặc broker lọt vào hợp đồng use case.
4. Đặt interface ở phía tiêu thụ để dependency của mã nguồn hướng vào trong.
5. Biến lỗi, phân quyền, thời gian và concurrency thành hợp đồng có thể kiểm thử.
6. Xây adapter HTTP, persistence và presenter dựa trên các hợp đồng ấy.

Bài sử dụng TypeScript để minh họa. Tên class, kiểu dữ liệu và quy tắc đăng ký là **ví dụ**, không mặc định là chính sách của mọi nền tảng học tập.

## 2. Làm rõ thuật ngữ: có nhiều cách gọi “output port”

Trong các tài liệu về Clean Architecture, Hexagonal Architecture và Ports and Adapters, thuật ngữ có thể khác nhau. Cần thống nhất cách dùng trước khi vẽ sơ đồ.

### 2.1. Input port (inbound port)

**Input port** là hợp đồng phía ứng dụng công bố cho các tác nhân bên ngoài **yêu cầu thực hiện một use case**. Nó mô tả thao tác có ý nghĩa nghiệp vụ, input và kiểu kết quả.

~~~typescript
export interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>;
}
~~~

HTTP controller, CLI adapter hoặc message handler là **input adapter**: chúng chuyển thông tin từ giao thức bên ngoài thành `SubmitEnrollmentCommand` và gọi use case.

Không bắt buộc tạo interface đầu vào riêng cho mọi use case. Trong ứng dụng TypeScript nhỏ, một class `SubmitEnrollment` với method `execute` đã có thể là hợp đồng đầu vào đủ rõ; interface hữu ích khi cần công bố, thay thế hoặc kiểm tra boundary nhất quán.

### 2.2. Output port theo nghĩa “outbound port”

Trong Ports and Adapters, **output port** thường chỉ một hợp đồng mà use case dùng để **yêu cầu khả năng từ thế giới bên ngoài**: tìm khóa học, ghi đăng ký, lấy thời gian, gọi dịch vụ thanh toán.

~~~typescript
export interface EnrollmentRegistrar {
  registerOnce(input: RegisterEnrollment): Promise<RegisterOutcome>;
}
~~~

Use case **sở hữu nhu cầu**, adapter database **hiện thực** hợp đồng. Đây là cơ chế đảo ngược phụ thuộc: phần trong không import `PrismaClient`, `PostgresEnrollmentRegistrar` hoặc cú pháp SQL.

### 2.3. Output boundary theo nghĩa “cổng trình bày kết quả”

Trong mô hình interactor–presenter của Clean Architecture, **output boundary** là interface do use case gọi để **đưa response model tới presenter**. Presenter biến kết quả thành view model/HTTP response/CLI output.

~~~typescript
export interface SubmitEnrollmentOutputBoundary {
  present(result: SubmitEnrollmentResult): void;
}
~~~

Đây là **một cách tổ chức luồng trình bày**, không phải điều kiện bắt buộc để một use case tuân thủ Clean Architecture. Một thiết kế khác hoàn toàn hợp lệ là `execute()` **trả về result thuần**, sau đó input adapter gọi presenter để chuyển result sang giao thức.

**Kết luận thuật ngữ:** trong bài, chúng ta gọi rõ **inbound input port**, **outbound gateway port** và **presentation output boundary** khi cần phân biệt. Không coi mọi interface tên `OutputPort` là cùng một trách nhiệm.

| Khái niệm | Ai gọi? | Diễn đạt cái gì? | Adapter liên quan |
| --- | --- | --- | --- |
| Input port | Controller, CLI, job | “Hãy thực hiện mục tiêu nghiệp vụ X” | Inbound adapter |
| Outbound gateway port | Use case | “Tôi cần đọc/ghi/gọi khả năng Y” | Persistence/API adapter |
| Presentation output boundary | Use case (trong biến thể presenter) | “Hãy trình bày outcome Z” | Presenter/output adapter |
| Result được trả trực tiếp | Use case trả cho caller | “Hành động đã có kết quả nghiệp vụ Z” | Caller/presenter chuyển đổi |

Sơ đồ sau minh họa cách **application sở hữu hợp đồng** và để adapter xử lý công nghệ cụ thể. Mũi tên liền thể hiện tương tác/phụ thuộc được trình bày ở mức khái quát; mũi tên nét đứt cho biết adapter hiện thực interface.

~~~mermaid
flowchart LR
    IN["HTTP / CLI<br/>Inbound adapter"] -->|"command"| UC["SubmitEnrollment<br/>Input port / Use case"]
    UC -->|"chính sách"| DOMAIN["Domain model / Policy"]
    UC -->|"gọi khả năng"| OUT["EnrollmentRegistrar<br/>Outbound port"]
    ADAPTER["Persistence adapter"] -.->|"implements"| OUT
    ADAPTER --> DB[("Database")]
    UC -->|"application result"| PRES["Presenter / Output boundary"]
    PRES --> UI["HTTP / CLI response"]
~~~

Lưu ý: với biến thể use case trả result, presenter nhận kết quả ở phía caller; với biến thể output boundary, use case gọi presenter qua một interface do application sở hữu. Cả hai vẫn giữ domain độc lập với UI và database.

## 3. Hợp đồng nên bám vào ngôn ngữ nghiệp vụ

So sánh hai interface:

~~~typescript
// Không nên: hợp đồng trộn công nghệ với nghiệp vụ.
interface EnrollmentProcess {
  process(request: Express.Request): Promise<Prisma.Enrollment>;
}

// Nên: hợp đồng thể hiện ý định và kết quả của một use case.
interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>;
}
~~~

Interface thứ nhất khiến use case biết về Express và ORM. Thay giao diện hoặc database có thể buộc sửa hợp đồng dù chính sách đăng ký không đổi. Interface thứ hai không biết yêu cầu xuất phát từ HTTP hay CLI, và không làm lộ record của database.

Một hợp đồng tốt trả lời bốn câu hỏi:

1. **Ý định:** tác nhân muốn làm gì? Ví dụ `SubmitEnrollment` thay vì `processRow`.
2. **Dữ kiện:** cần những thông tin nghiệp vụ tối thiểu nào? Ví dụ người học, khóa học, actor đã xác thực.
3. **Cam kết:** thao tác thành công nghĩa là gì? Ví dụ đã tạo một đăng ký, hoặc đã tồn tại đăng ký theo chính sách.
4. **Các nhánh kết quả:** bị từ chối vì sao? Ví dụ chưa được phép, khóa học chưa mở, xung đột phiên bản.

Không nhầm **tên miền** với việc đặt tên dài: `insertRow` vẫn là thuật ngữ cơ sở dữ liệu dù tham số là `courseId`. Ngược lại, `registerOnce` nói lên một **cam kết nghiệp vụ về chống trùng**, dù được adapter triển khai bằng SQL, NoSQL hay API.

## 4. Bắt đầu từ kịch bản thay vì từ chữ ký method

Giả sử chính sách minh họa của `SubmitEnrollment`:

- Người học đã xác thực chỉ có thể tự đăng ký cho tài khoản của mình trong luồng tự phục vụ.
- Khóa học phải tồn tại, đã công bố và còn nhận đăng ký.
- Mỗi cặp người học–khóa học chỉ có một đăng ký theo chính sách hiện tại.
- Nếu khóa học thay đổi trong lúc xử lý, không âm thầm ghi theo trạng thái cũ.
- Lỗi gửi email thông báo không làm đảo ngược đăng ký đã được lưu thành công.

Từ đó xác định **đầu vào** và **đầu ra**:

| Câu hỏi nghiệp vụ | Trường/hợp đồng cần có | Không nên thay bằng |
| --- | --- | --- |
| Ai đang yêu cầu? | `actorId` đến từ cơ chế xác thực | Toàn bộ `Request`, hoặc `userId` do body tự khai |
| Người học nào? | `studentId`, có nghĩa và kiểm tra rõ | `req.params.id` |
| Khóa học nào? | `courseId` hoặc `CourseId` value object | Bản ghi ORM của Course |
| Hành động này đã hoàn tất chưa? | `created`, `already-enrolled` | Boolean `true` không có ngữ nghĩa |
| Vì sao bị từ chối? | `not-authorized`, `course-not-open` | HTTP 403/409 nằm trong domain |
| Có thể xảy ra tranh chấp dữ liệu? | `conflict` với lý do nghiệp vụ | Exception thô từ database driver |

Hãy định nghĩa **kết quả quan sát được** trước khi chọn return type. Nếu người dùng cần biết “đã đăng ký hay chưa”, một response `{ ok: true }` không đủ phân biệt tạo mới với thao tác đã tồn tại.

## 5. Thiết kế Input Model theo ý định nghiệp vụ

### 5.1. Một command dành cho một mục tiêu

~~~typescript
// application/enrollment/contracts.ts
export type SubmitEnrollmentCommand = Readonly<{
  actorId: string;
  studentId: string;
  courseId: string;
}>;
~~~

Một kiểu input nhỏ không có nghĩa “thiếu sức mạnh”. Nó thể hiện **tối thiểu dữ kiện use case thực sự cần**, độc lập với `Headers`, `Cookies`, `HttpContext`, SQL connection hoặc tracing span.

Nguồn của `actorId` là **bối cảnh xác thực đáng tin cậy** từ inbound adapter. Use case vẫn thực hiện **authorization** theo chính sách: không nên tin rằng do controller đã xác thực, người học chắc chắn có quyền tác động đến mọi `studentId`.

### 5.2. Các trường tùy chọn phải mang nghĩa rõ ràng

Nếu hệ thống cần retry an toàn, có thể thêm một giá trị như `submissionKey` hoặc `idempotencyKey`. Trước đó cần trả lời:

- Ai tạo key và phạm vi duy nhất của key là gì?
- Key có hiệu lực bao lâu?
- Gửi lại cùng key nhưng payload khác thì kết quả là gì?
- Đăng ký đã tồn tại theo **quy tắc nghiệp vụ** khác với lặp lại **cùng một request** như thế nào?

Không nên thêm `idempotencyKey?: string` rồi giả định database hoặc broker tự cung cấp tính idempotent. Đó là một **hợp đồng có semantics**, phải được use case/adapter triển khai rõ.

### 5.3. Đừng lấy nguyên request API làm input model

~~~typescript
// Anti-pattern: use case buộc vào Express và nội dung HTTP.
async function execute(req: Express.Request) {
  const studentId = req.body.studentId;
  const courseId = req.params.courseId;
  const actorId = req.user?.id;
  // ...
}
~~~

Với cách này, một job nền muốn đăng ký phải giả lập object Express. Điều đó cho thấy hợp đồng đã nằm sai phía của ranh giới.

Đúng hơn, inbound adapter chuyển giao thức sang command. Khi cần đổi API từ `POST /courses/:id/enrollments` sang GraphQL, use case không đổi nếu ý nghĩa nghiệp vụ giữ nguyên.

### 5.4. Sử dụng value object đúng chỗ

Nếu `CourseId`, `StudentId` có invariant riêng, input port có thể nhận value object đã được tạo từ dữ liệu đã kiểm tra. Hoặc use case nhận chuỗi đơn giản rồi tạo value object bên trong.

Cả hai lựa chọn có thể hợp lý:

- **Command nhận primitive đơn giản:** thuận tiện cho nhiều entry point, nhưng use case cần xác minh quy tắc miền trước khi sử dụng.
- **Command nhận value object miền:** compiler hỗ trợ phân biệt mã học viên và mã khóa học, nhưng adapter phải dựng giá trị hợp lệ.

Dù chọn cách nào, không được xem `as CourseId` với dữ liệu JSON là validation runtime. Value object phải được tạo bằng factory/constructor kiểm tra invariant.

## 6. Tránh DTO kỹ thuật và DTO “dùng chung mọi hành động”

Một kiểu dữ liệu ghép nhiều mục tiêu thường gây tổ hợp vô nghĩa:

~~~typescript
// Anti-pattern: đầu vào trộn nhiều hành vi khác nhau.
type EnrollmentAction = {
  action: "submit" | "approve" | "reject" | "cancel";
  courseId?: string;
  studentId?: string;
  enrollmentId?: string;
  approvedBy?: string;
  rejectReason?: string;
  cancelReason?: string;
};
~~~

Caller có thể gửi `action: "approve"` nhưng thiếu `enrollmentId` và truyền `cancelReason`. Use case phải phân nhánh lớn, phân quyền và validate theo những cách không còn rõ trong chữ ký.

Các command chuyên biệt dễ kiểm tra hơn:

~~~typescript
type SubmitEnrollmentCommand = Readonly<{
  actorId: string;
  studentId: string;
  courseId: string;
}>;

type ApproveEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
}>;

type CancelEnrollmentCommand = Readonly<{
  actorId: string;
  enrollmentId: string;
  reason: string;
}>;
~~~

Không có quy tắc cứng rằng mỗi HTTP endpoint phải có một command. Sự tách biệt xuất phát từ **ý định, quyền, điều kiện trước và trạng thái kết quả** của nghiệp vụ.

### DTO kỹ thuật nên nằm ở adapter

| Kiểu dữ liệu | Nơi phù hợp | Có nên vào input port? |
| --- | --- | --- |
| `Express.Request`, `FastifyRequest` | HTTP adapter | Không |
| GraphQL resolver args theo schema công khai | GraphQL adapter | Ánh xạ sang command |
| `Prisma.EnrollmentCreateInput` | Persistence adapter | Không |
| `SQLTransaction`, `DbConnection` | Adapter/unit of work kỹ thuật | Không |
| `SubmitEnrollmentCommand` | Application/input port | Có |
| `CourseId` value object | Domain/application | Có thể |
| `actorId` đã được xác thực | Command/application | Có, với nguồn tin cậy |
| `correlationId` | Boundary/observability | Chỉ đưa vào khi use case có nhu cầu thật, không mặc định |

Đưa một object `context` khổng lồ chứa request, logger, database client và config vào command chỉ **giấu dependency**, không loại bỏ nó.

## 7. Thiết kế Result Model để diễn đạt mọi kết quả có nghĩa

Một boolean trả về từ `execute` thường quá nghèo thông tin:

~~~typescript
async execute(command: SubmitEnrollmentCommand): Promise<boolean> {
  // false có thể là: khóa học không tồn tại, chưa được phép,
  // khóa học đã đóng, hay xung đột ghi dữ liệu?
  return false;
}
~~~

Khi nghiệp vụ có nhiều outcome, TypeScript **discriminated union** giúp kết quả rõ và compiler hỗ trợ kiểm tra nhánh:

~~~typescript
// application/enrollment/contracts.ts
export type SubmitEnrollmentResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-not-found" }
  | { kind: "not-authorized" }
  | {
      kind: "course-not-open";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    }
  | {
      kind: "conflict";
      reason: "COURSE_CHANGED";
    };

export interface SubmitEnrollmentInputPort {
  execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>;
}
~~~

Đối với kết quả này:

- `created` nói rằng **một đăng ký mới đã được lưu thành công**.
- `already-enrolled` nói rằng **bản ghi đã tồn tại theo chính sách**, không tạo thêm.
- `course-not-found` là không có đối tượng để xử lý.
- `not-authorized` là actor không có quyền thực hiện.
- `course-not-open` phân biệt chưa công bố và đã quá hạn.
- `conflict` cho biết kết quả đánh giá không còn phù hợp với phiên bản dữ liệu tại thời điểm ghi.

Không có status code HTTP, exception của ORM, body JSON của nhà cung cấp hay `AxiosResponse`. Đây là **kết quả ứng dụng theo ý nghĩa nghiệp vụ**; presenter sẽ quyết định cách biểu diễn.

### 7.1. Kết quả hợp lệ khác lỗi hệ thống

Một lần đăng ký không được phép vì chưa công bố có thể là **kết quả nghiệp vụ dự kiến**, không nhất thiết là exception trong application. Nhưng mất kết nối database hoặc lỗi lập trình chưa chắc là một outcome nghiệp vụ.

Một quy ước khả thi:

| Nhóm | Ví dụ | Diễn đạt ở đâu? |
| --- | --- | --- |
| Thành công | `created`, `already-enrolled` | Result |
| Từ chối theo chính sách | `course-not-open`, `not-authorized` | Result hoặc domain error có nghĩa |
| Xung đột dự kiến | `conflict` | Result |
| Dữ liệu thô sai định dạng | Body không phải object, ID sai kiểu | Validation ở adapter/factory |
| Hạ tầng không sẵn sàng | Connection timeout, broker lỗi | Lỗi adapter/application được phân loại, không biến thành “khóa học đóng” |
| Lỗi lập trình | Null không được dự kiến, vi phạm assertion | Exception được giám sát, không nuốt thành boolean |

Không có một lựa chọn bắt buộc “mọi lỗi phải trả Result” hay “mọi lỗi phải throw”. Điều quan trọng là **phân loại có chủ đích** và giữ công nghệ ở ngoài ranh giới.

### 7.2. Exhaustive mapping cho result

~~~typescript
function assertNever(value: never): never {
  throw new Error("UNHANDLED_RESULT: " + String(value));
}

function summarize(result: SubmitEnrollmentResult): string {
  switch (result.kind) {
    case "created":
      return "Đã tạo đăng ký " + result.enrollmentId;
    case "already-enrolled":
      return "Đăng ký đã tồn tại";
    case "course-not-found":
      return "Không tìm thấy khóa học";
    case "not-authorized":
      return "Không được phép";
    case "course-not-open":
      return "Khóa học chưa nhận đăng ký";
    case "conflict":
      return "Dữ liệu đã thay đổi";
    default:
      return assertNever(result);
  }
}
~~~

Mã hiển thị ở đây chỉ để minh họa `switch` đầy đủ; chuỗi giao diện thực tế thuộc presenter. Khi thêm một biến thể result mà quên cập nhật `switch`, TypeScript có thể chỉ ra nhánh còn thiếu nếu các kiểu được khai báo chính xác và không bị ép kiểu `any`.

## 8. Chữ ký port phải phản ánh **cam kết**, không chỉ tham số

Xét hai outbound port:

~~~typescript
// Không rõ nghĩa: save cái gì, nếu trùng thì sao?
interface GenericRepository {
  save(data: Record<string, unknown>): Promise<boolean>;
}

// Rõ yêu cầu của use case.
interface EnrollmentRegistrar {
  registerOnce(input: {
    studentId: string;
    courseId: string;
    expectedCourseRevision: number;
  }): Promise<
    | { kind: "created"; enrollmentId: string }
    | { kind: "already-enrolled"; enrollmentId: string }
    | { kind: "course-changed" }
  >;
}
~~~

Ở interface thứ hai:

- `registerOnce` thể hiện thao tác ghi phải chống tạo trùng.
- `expectedCourseRevision` thể hiện use case không muốn ghi dựa trên dữ liệu Course cũ.
- Result cho biết chính xác đăng ký được tạo, đã tồn tại hay dữ liệu thay đổi.
- Không có SQL transaction, tên bảng, `INSERT ... ON CONFLICT` hay SDK cụ thể.

Những điều được mô tả phải **được adapter thực thi và kiểm thử**. Đặt tên method `registerOnce` không tự tạo ra bảo đảm tính nguyên tử. Nếu Course và Enrollment ở các dịch vụ không chung transaction, version check cũng cần một cơ chế nhất quán thực sự chứ không chỉ so một con số đọc trước đó.

### Cần trả dữ liệu gì sau lệnh ghi?

Không nên mặc định trả toàn bộ database record. Với `SubmitEnrollment`, caller chỉ cần biết `enrollmentId` và loại kết quả, không cần cột `created_at`, `internal_version`, khóa ngoại, metadata ORM hoặc audit fields không liên quan.

Nếu nghiệp vụ cần ngày có hiệu lực hoặc trạng thái hiện tại để hiển thị, có thể thêm **thuộc tính có nghĩa nghiệp vụ** vào result. Mục tiêu là **đủ dữ liệu để tiếp tục hành động**, không phải trả mọi thứ chỉ vì database có sẵn.

## 9. Thiết kế outbound port theo nhu cầu của bên tiêu thụ

Giả sử `SubmitEnrollment` cần:

1. Đọc khóa học.
2. Lấy thời điểm hệ thống.
3. Ghi đăng ký với bảo đảm nhất quán.

Các port có thể định nghĩa ở vùng application:

~~~typescript
// application/enrollment/ports.ts
export type CourseForEnrollment = Readonly<{
  id: string;
  publicationStatus: "DRAFT" | "PUBLISHED" | "ARCHIVED";
  enrollmentClosesAtMs: number;
  revision: number;
}>;

export interface CourseCatalog {
  findForEnrollment(courseId: string):
    Promise<CourseForEnrollment | null>;
}

export interface Clock {
  nowMs(): number;
}

export type RegisterEnrollment = Readonly<{
  studentId: string;
  courseId: string;
  expectedCourseRevision: number;
}>;

export type RegisterOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-enrolled"; enrollmentId: string }
  | { kind: "course-changed" };

export interface EnrollmentRegistrar {
  registerOnce(input: RegisterEnrollment): Promise<RegisterOutcome>;
}
~~~

Hợp đồng `CourseCatalog.findForEnrollment` **không phải** `prisma.course.findUnique(args)`, mặc dù adapter bên ngoài có thể dùng Prisma để hiện thực. Nó trả một snapshot tối thiểu mà use case và chính sách miền cần.

Đặt tên `CourseForEnrollment` giúp diễn đạt mục đích. Khi thiết kế domain đầy đủ, có thể thay snapshot bằng `Course` entity/value object, nhưng không bắt buộc materialize một aggregate lớn nếu use case chỉ cần vài dữ kiện. Quan trọng là **không trả thẳng ORM model làm hợp đồng ổn định của application**.

### 9.1. Port đặt ở đâu?

Với outbound port, đặt interface ở nơi **cần khả năng**: application/use case hoặc miền trong phù hợp. Adapter trong vòng ngoài import và hiện thực port. Đây chính là Dependency Inversion áp dụng vào Dependency Rule.

- Application → `CourseCatalog` interface: hợp lệ.
- `PostgresCourseCatalog` → `CourseCatalog` interface: hợp lệ.
- Application → `PostgresCourseCatalog` class cụ thể: không hợp lệ nếu muốn giữ dependency hướng vào trong.
- Domain → `PrismaClient`: không hợp lệ với mục tiêu tách chính sách khỏi hạ tầng.

Không nên đặt tất cả interface ở một package `infrastructure/interfaces` rồi buộc application import package đó. Dù tên là “interface”, **vị trí sở hữu và hướng import** vẫn quyết định chiều phụ thuộc.

### 9.2. Interface thường là nhu cầu hẹp, không phải bản sao SDK

Một adapter có thể implement nhiều port hẹp của các use case khác nhau. Không cần tạo một `GenericRepository<T>` với `findAll`, `deleteWhere`, `transaction` nếu use case không cần những thao tác đó.

Hợp đồng hẹp như `findForEnrollment` cho phép thay implementation mà không ảnh hưởng đến những chức năng ngoài phạm vi đăng ký.

### 9.3. `Promise` không có nghĩa “phụ thuộc hạ tầng”

Use case có thể dùng `Promise` để chờ dữ liệu bất đồng bộ, vì đó là đặc điểm thực thi của TypeScript, không đồng nghĩa phải truyền `AxiosResponse`. Port vẫn biểu diễn dữ liệu và lỗi miền.

Tuy vậy, một lời gọi ra mạng còn có timeout, trạng thái không chắc chắn và retry. Những bảo đảm này cần được định nghĩa ở hợp đồng hoặc adapter, không nên bị che giấu sau một `Promise<boolean>` chung chung.

## 10. Domain policy ở giữa input và output

Port không thay thế domain. Application điều phối, domain đánh giá quy tắc.

~~~typescript
// domain/enrollment-policy.ts
export type Availability =
  | { kind: "open" }
  | {
      kind: "closed";
      reason: "NOT_PUBLISHED" | "DEADLINE_PASSED";
    };

export function evaluateEnrollmentAvailability(
  course: Readonly<{
    publicationStatus: "DRAFT" | "PUBLISHED" | "ARCHIVED";
    enrollmentClosesAtMs: number;
  }>,
  nowMs: number
): Availability {
  if (!Number.isSafeInteger(nowMs)) {
    throw new Error("INVALID_TIME");
  }
  if (course.publicationStatus !== "PUBLISHED") {
    return { kind: "closed", reason: "NOT_PUBLISHED" };
  }
  return nowMs <= course.enrollmentClosesAtMs
    ? { kind: "open" }
    : { kind: "closed", reason: "DEADLINE_PASSED" };
}
~~~

**Điểm về Dependency Rule:** file domain không import kiểu `CourseForEnrollment` thuộc application. Nó chỉ nhận dữ kiện với kiểu cấu trúc độc lập được khai báo ngay trong chữ ký; application đưa dữ liệu có sẵn từ port vào hàm domain. Chiều phụ thuộc vì vậy hướng từ application vào domain, không phải ngược lại.

Chính sách ví dụ quy định “đúng thời điểm hạn chót vẫn được đăng ký”. Nếu sản phẩm yêu cầu khác, đổi guard theo quyết định nghiệp vụ; không để dấu so sánh phát sinh từ cú pháp SQL hay HTTP.

**Lưu ý thiết kế:** một bài minh họa không nên có import sai ngay trong code mẫu, vì người học có thể copy nguyên. Khi xây code thực tế, file domain chỉ chứa chính hàm và các kiểu miền. Input của policy có thể là domain value object `CourseEnrollmentPolicyFacts`; use case ánh xạ snapshot từ port vào kiểu đó.

## 11. Ví dụ use case hoàn chỉnh theo input và output semantics

Với các hợp đồng ở trên, use case không cần biết HTTP, SQL hay trình duyệt.

~~~typescript
// application/enrollment/submit-enrollment.ts
import {
  CourseCatalog,
  Clock,
  EnrollmentRegistrar
} from "./ports";
import {
  evaluateEnrollmentAvailability
} from "../../domain/enrollment-policy";
import type {
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult,
  SubmitEnrollmentInputPort
} from "./contracts";

export class SubmitEnrollment implements SubmitEnrollmentInputPort {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly registrar: EnrollmentRegistrar,
    private readonly clock: Clock
  ) {}

  async execute(
    command: SubmitEnrollmentCommand
  ): Promise<SubmitEnrollmentResult> {
    if (
      !command.actorId.trim() ||
      !command.studentId.trim() ||
      !command.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    // Chính sách của luồng tự phục vụ: chỉ tự đăng ký.
    if (command.actorId !== command.studentId) {
      return { kind: "not-authorized" };
    }

    const course = await this.courses.findForEnrollment(command.courseId);
    if (!course) {
      return { kind: "course-not-found" };
    }

    const availability = evaluateEnrollmentAvailability(
      course,
      this.clock.nowMs()
    );

    if (availability.kind === "closed") {
      return {
        kind: "course-not-open",
        reason: availability.reason
      };
    }

    const written = await this.registrar.registerOnce({
      studentId: command.studentId,
      courseId: course.id,
      expectedCourseRevision: course.revision
    });

    switch (written.kind) {
      case "created":
        return {
          kind: "created",
          enrollmentId: written.enrollmentId
        };
      case "already-enrolled":
        return {
          kind: "already-enrolled",
          enrollmentId: written.enrollmentId
        };
      case "course-changed":
        return { kind: "conflict", reason: "COURSE_CHANGED" };
    }
  }
}
~~~

Trong code này:

- Input `SubmitEnrollmentCommand` mang **ý định nghiệp vụ**, không chứa HTTP request.
- Domain policy đánh giá trạng thái khóa học dựa trên **facts** và thời điểm đã truyền.
- Outbound `CourseCatalog` và `EnrollmentRegistrar` mô tả nhu cầu của application.
- Result `SubmitEnrollmentResult` diễn đạt **kết quả theo nghiệp vụ**, không chứa HTTP status.
- Application không import implementation database hoặc framework.

**Cảnh báo về trust boundary:** `actorId` phải do inbound authentication adapter tạo từ phiên đăng nhập/token đã xác minh, không được lấy tùy ý từ request body. Nếu có nhiều adapter, chúng phải tuân thủ cùng nguyên tắc tin cậy này.

**Cảnh báo về consistency:** kết quả `created` chỉ đúng nếu adapter thực sự đã lưu thành công. Một port `registerOnce` cũng phải áp dụng phiên bản Course và unique constraint một cách nhất quán. Nếu khóa học có thể đóng do thời gian trôi qua, chỉ kiểm tra `clock.nowMs()` trước khi lưu **không bảo đảm** điều kiện “vẫn mở lúc commit”. Hãy chốt điểm thời gian hiệu lực và bảo đảm tương ứng tại boundary.

### Chia nhỏ khác biệt giữa “lỗi input” và “kết quả nghiệp vụ”

Ví dụ use case ném `Error("INVALID_INPUT")` khi command thiếu ID. Đây là một cách thể hiện tiền điều kiện, nhưng có thể thay bằng result có `kind: "invalid-input"` để tránh dùng exception cho lỗi dự kiến. Điều quan trọng là controller phải **chuyển được lỗi thành giao thức**, không để raw exception đi thẳng ra client.

Nếu nhiều use case cùng nhận ID, có thể dùng `StudentId`/`CourseId` value object để thống nhất invariant. Đừng để mỗi adapter tự phát minh một regex khác nhau.

## 12. HTTP adapter: dịch giao thức, không tái viết chính sách

Một HTTP endpoint cần giải quyết những điều mà input port không cần biết: body JSON, authentication, đường dẫn, mã trạng thái và schema response.

### 12.1. Parse dữ liệu `unknown` trước khi tạo command

~~~typescript
// adapters/http/submit-enrollment-controller.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentCommand,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";

type AuthenticatedRequest = {
  body: unknown;
  authenticatedUserId: string | null;
};

type HttpReply = Readonly<{
  status: number;
  body: Record<string, unknown>;
}>;

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" &&
    value !== null &&
    !Array.isArray(value);
}

function parseBody(raw: unknown):
  | { ok: true; studentId: string; courseId: string }
  | { ok: false } {
  if (!isRecord(raw)) return { ok: false };
  if (
    typeof raw.studentId !== "string" ||
    !raw.studentId.trim() ||
    typeof raw.courseId !== "string" ||
    !raw.courseId.trim()
  ) {
    return { ok: false };
  }
  return {
    ok: true,
    studentId: raw.studentId,
    courseId: raw.courseId
  };
}
~~~

Controller có thể dùng schema validation library trong dự án thật; đoạn minh họa cho thấy **kiểm tra kiểu runtime**, không chỉ ép `body as SomeType` rồi tin dữ liệu hợp lệ. Authentication do framework/middleware thực hiện trước khi thiết lập `authenticatedUserId`.

### 12.2. Presenter chuyển Result thành HTTP

~~~typescript
// adapters/http/submit-enrollment-controller.ts (tiếp theo)
function present(result: SubmitEnrollmentResult): HttpReply {
  switch (result.kind) {
    case "created":
      return {
        status: 201,
        body: {
          outcome: "created",
          enrollmentId: result.enrollmentId
        }
      };

    case "already-enrolled":
      return {
        status: 200,
        body: {
          outcome: "already-enrolled",
          enrollmentId: result.enrollmentId
        }
      };

    case "course-not-found":
      return {
        status: 404,
        body: { code: "COURSE_NOT_FOUND" }
      };

    case "not-authorized":
      return {
        status: 403,
        body: { code: "NOT_AUTHORIZED" }
      };

    case "course-not-open":
      return {
        status: 409,
        body: {
          code: "COURSE_NOT_OPEN",
          reason: result.reason
        }
      };

    case "conflict":
      return {
        status: 409,
        body: { code: "COURSE_CHANGED" }
      };
  }
}
~~~

HTTP status và body format chỉ xuất hiện trong **HTTP adapter**. Các mã 200, 201, 403, 404, 409 là **lựa chọn giao thức minh họa**, không phải quy tắc của domain. Một API có thể cần chính sách ẩn thông tin khi chưa có quyền, hoặc quy ước trả 422 cho một số điều kiện không hợp lệ.

### 12.3. Gắn adapter với input port

~~~typescript
export async function postEnrollment(
  req: AuthenticatedRequest,
  useCase: SubmitEnrollmentInputPort
): Promise<HttpReply> {
  if (!req.authenticatedUserId) {
    return {
      status: 401,
      body: { code: "UNAUTHENTICATED" }
    };
  }

  const parsed = parseBody(req.body);
  if (!parsed.ok) {
    return {
      status: 400,
      body: { code: "INVALID_REQUEST" }
    };
  }

  const command: SubmitEnrollmentCommand = {
    actorId: req.authenticatedUserId,
    studentId: parsed.studentId,
    courseId: parsed.courseId
  };

  const result = await useCase.execute(command);
  return present(result);
}
~~~

Đoạn code tối giản này chưa có exception mapping cho lỗi domain `INVALID_INPUT` (adapter đã loại một số input sai) hoặc lỗi hạ tầng. Trong ứng dụng hoàn chỉnh, cần một **error handler ở boundary** để chuyển lỗi dự kiến thành HTTP response phù hợp, ghi log/correlation ID và tránh rò rỉ thông tin nhạy cảm. Lỗi database không nên bị phản hồi thành `COURSE_NOT_OPEN`.

## 13. Cùng input port, adapter khác vẫn dùng được

Một CLI có thể dùng cùng `SubmitEnrollmentInputPort` mà không cần tạo HTTP request giả:

~~~typescript
// adapters/cli/submit-enrollment-command.ts
import type {
  SubmitEnrollmentInputPort,
  SubmitEnrollmentResult
} from "../../application/enrollment/contracts";

export async function runSubmitEnrollmentCli(
  args: {
    authenticatedUserId: string;
    studentId: string;
    courseId: string;
  },
  useCase: SubmitEnrollmentInputPort
): Promise<string> {
  const result: SubmitEnrollmentResult = await useCase.execute({
    actorId: args.authenticatedUserId,
    studentId: args.studentId,
    courseId: args.courseId
  });

  if (result.kind === "created") {
    return "Đã tạo đăng ký: " + result.enrollmentId;
  }
  if (result.kind === "already-enrolled") {
    return "Đăng ký đã tồn tại: " + result.enrollmentId;
  }
  return "Không thể đăng ký: " + result.kind;
}
~~~

Trong thực tế, CLI cần lấy identity từ bối cảnh đăng nhập/ủy quyền đáng tin cậy giống HTTP; chỉ đổi nguồn nhập lệnh và cách in kết quả, không được bỏ qua kiểm tra quyền.

Một background job có thể có **kịch bản nghiệp vụ khác** (ví dụ đăng ký thay mặt học viên); khi đó không nên gọi `SubmitEnrollment` bằng actor giả hoặc lách guard. Hãy xác định use case hoặc policy ủy quyền phù hợp cho tác nhân hệ thống.

## 14. Output Boundary / Presenter: hai cách tổ chức hợp lệ

### Cách A — Use case trả result thuần

~~~typescript
const result = await submitEnrollment.execute(command);
const reply = httpPresenter.present(result);
~~~

Ưu điểm: use case dễ gọi từ HTTP, CLI, job và test. Presenter có thể là function hoặc class ở adapter. Đây là cách các ví dụ ở trên dùng.

### Cách B — Use case gọi output boundary

~~~typescript
// application
export interface EnrollmentPresenterPort {
  present(result: SubmitEnrollmentResult): void;
}

export class SubmitEnrollmentWithPresenter {
  constructor(
    private readonly useCase: SubmitEnrollmentInputPort,
    private readonly output: EnrollmentPresenterPort
  ) {}

  async execute(command: SubmitEnrollmentCommand): Promise<void> {
    const result = await this.useCase.execute(command);
    this.output.present(result);
  }
}
~~~

Ở đây, `EnrollmentPresenterPort` là interface phía trong, còn presenter cụ thể của HTTP/CLI nằm ở vòng ngoài. Đoạn minh họa là một **bộ điều phối trình bày** dựa trên use case đã có; trong thiết kế interactor–presenter nguyên bản, chính interactor có thể gọi trực tiếp output boundary thay vì thêm một wrapper.

**Không nên sử dụng đồng thời cả hai cách chỉ để “đúng mẫu”**. Chọn cách phù hợp với kiến trúc dự án và giữ hợp đồng rõ: use case không được import `Express.Response` hoặc gọi API của framework để trình bày.

### Ai sở hữu việc định dạng?

| Dữ liệu | Phía sở hữu phù hợp |
| --- | --- |
| `created` / `course-not-open` | Application result |
| `enrollmentId` | Dữ kiện nghiệp vụ trong application result |
| HTTP 201 / 409 | HTTP presenter/adapter |
| JSON field `error_code`, `message` | Public API contract/presenter |
| Chuỗi thông báo bằng tiếng Việt/Anh | Presenter/localization |
| Mã exit code của CLI | CLI adapter |
| HTML/React view model | Presenter/view layer |
| Câu SQL và ORM model | Persistence adapter |

Trách nhiệm trình bày có thể phức tạp, nhưng không vì vậy mà thành domain policy. “Khóa học đóng” là sự thật nghiệp vụ; “hiển thị banner màu vàng với nội dung X” là quyết định UI.

## 15. Port cho database: ánh xạ sang ngữ nghĩa, không làm lộ SQL

Adapter có thể hiện thực `EnrollmentRegistrar` bằng PostgreSQL, MySQL hoặc một dịch vụ từ xa. Không nên để những chi tiết đó đi vào chữ ký của use case.

~~~typescript
// adapters/persistence/postgres-enrollment-registrar.ts
import type {
  EnrollmentRegistrar,
  RegisterEnrollment,
  RegisterOutcome
} from "../../application/enrollment/ports";

export interface EnrollmentSqlGateway {
  // API nội bộ của adapter. Không đi vào application.
  registerWithExpectedCourseRevision(
    input: RegisterEnrollment
  ): Promise<RegisterOutcome>;
}

export class PostgresEnrollmentRegistrar implements EnrollmentRegistrar {
  constructor(private readonly sql: EnrollmentSqlGateway) {}

  registerOnce(input: RegisterEnrollment): Promise<RegisterOutcome> {
    return this.sql.registerWithExpectedCourseRevision(input);
  }
}
~~~

Đây là **phác họa adapter**, chưa phải implementation SQL đầy đủ. `EnrollmentSqlGateway` là thành phần nằm hoàn toàn ở vòng ngoài; nếu chuyển database, thay hoặc viết lại thành phần này. Use case chỉ thấy `EnrollmentRegistrar`.

### Những bảo đảm mà adapter phải thực hiện

Giả sử Course và Enrollment cùng nằm trong một database hỗ trợ transaction:

~~~text
BEGIN TRANSACTION
  - Kiểm tra phiên bản Course và điều kiện đăng ký theo chính sách
    đã thống nhất (đọc/khóa/cập nhật có điều kiện thích hợp).
  - Tạo Enrollment nếu chưa có cho cặp student/course.
  - Nếu đã tồn tại: xác định kết quả already-enrolled.
  - Nếu phiên bản Course không khớp: trả course-changed.
COMMIT

RETURN RegisterOutcome
~~~

Đây chỉ là **mã giả**. Cần unique constraint trên cặp khóa nghiệp vụ hoặc cơ chế tương đương để tránh race condition giữa hai request. Mức cô lập, thứ tự khóa và phân loại xung đột phải được thiết kế theo database thật.

Nếu chính sách cho phép đăng ký lại sau khi hủy, constraint `UNIQUE(student_id, course_id)` có thể sai. Cần xác nhận chính sách rồi định nghĩa hợp đồng và constraint tương ứng.

**Điều cốt yếu:** SQL có thể thay đổi đáng kể nhưng kết quả `created`, `already-enrolled` và `course-changed` giữ nguyên ý nghĩa với application.

## 16. Xử lý lỗi ngoại vi mà không làm méo kết quả nghiệp vụ

Một số lỗi không thể biến trực tiếp thành “không đủ điều kiện”:

- Database mất kết nối trước khi ghi.
- Ghi thành công nhưng phản hồi bị mất vì timeout.
- Broker chấp nhận message nhưng consumer chưa xử lý.
- Một dịch vụ từ xa trả dữ liệu không phù hợp schema.
- Cơ sở dữ liệu phát hiện deadlock và hủy transaction.

Đây là **đặc điểm của boundary/hạ tầng**, cần phân loại rõ ràng:

| Tình huống | Cách nhìn từ use case | Hướng xử lý |
| --- | --- | --- |
| Khóa học chưa công bố | Nghiệp vụ không cho đăng ký | `course-not-open` |
| Không tìm thấy Course | Không có đối tượng mục tiêu | `course-not-found` |
| Hai request tranh chấp phiên bản | Kết quả ghi không thể áp dụng trên snapshot cũ | `conflict` |
| Driver báo timeout trước khi biết trạng thái ghi | Kết quả **có thể chưa xác định** | Retry có idempotency/query trạng thái, không đoán `created` hoặc `failed` |
| Database chưa sẵn sàng | Hạ tầng không đáp ứng | Lỗi kỹ thuật rõ ràng, giám sát và phản hồi phù hợp |
| Dữ liệu adapter không thể parse | Vi phạm hợp đồng dữ liệu | Báo lỗi dữ liệu/migration, không tráo thành course-not-found |

**Không viết** `catch { return {kind:"course-not-open"} }` để gộp mọi lỗi. Nó khiến hệ thống báo sai về chính sách khi thật ra có sự cố hạ tầng.

Một hợp đồng port có thể bổ sung kiểu lỗi kỹ thuật đã chuẩn hóa nếu use case có chiến lược retry/compensation cụ thể. Nhưng không nên đưa `PostgresErrorCode` hay `AxiosError` trực tiếp vào kiểu kết quả của phần trong.

## 17. Đồng thời và idempotency là một phần của semantics

Hai request gửi đồng thời có thể cùng thấy “chưa có đăng ký” rồi cùng tạo nếu adapter chỉ làm:

~~~text
IF NOT EXISTS enrollment(studentId, courseId):
  INSERT enrollment
~~~

Hai bước tách rời không bảo đảm đúng dưới concurrency. Port `registerOnce` nên có **semantics nguyên tử** và adapter dùng transaction/constraint phù hợp.

### 17.1. Business uniqueness khác idempotency key

- **Business uniqueness:** trong mô hình này, không có hai đăng ký cho cùng cặp người học–khóa học.
- **Request idempotency:** cùng một lệnh gửi lại với cùng key không tạo tác dụng phụ lặp, và có kết quả theo chính sách retry đã định.

Ví dụ, nếu một người học có thể đăng ký nhiều lần vào các kỳ khác nhau, business key có thể cần thêm `offeringId` hoặc `attemptId`; dùng chỉ `studentId + courseId` có thể từ chối nhầm các lượt hợp lệ.

Một API có key idempotency phải quy định **phạm vi, thời hạn, sự khác biệt payload và trạng thái lưu kết quả**. Không thể lấy việc “database có unique index” làm lời giải đầy đủ cho mọi retry của cả quy trình.

### 17.2. Transaction và thời gian

Use case kiểm tra `course.enrollmentClosesAtMs >= nowMs` trước khi gọi port. Nếu đến hạn chót giữa lúc kiểm tra và commit, quy tắc “chấp nhận tại thời điểm commit” có thể bị vi phạm.

Cần xác định **mốc quyết định**:

- Nếu tính thời điểm **nhận yêu cầu**: ghi nhận mốc tin cậy và định nghĩa rõ quy tắc.
- Nếu tính thời điểm **commit/giữ chỗ**: adapter phải kiểm tra điều kiện cuối cùng trong transaction hoặc thao tác tương đương.
- Nếu dùng hàng đợi: phải xác định lúc enqueue hay lúc consumer xử lý mới có hiệu lực.

Đừng chuyển kỹ thuật `Date.now()` vào domain để tránh thiết kế contract thời gian. Hãy đưa thời điểm được chọn thành dữ kiện hoặc một yêu cầu của port.

### 17.3. Kết quả bất đồng bộ không phải hoàn tất

Nếu sau đăng ký cần gửi email, application có thể ghi `EnrollmentCreated` vào outbox cùng transaction rồi cho một worker phát event sau commit. Nhưng `publish succeeded` chỉ có thể cho biết broker nhận message; **không mặc định** consumer đã gửi email.

Result `created` trong ví dụ chỉ cam kết **đăng ký đã được lưu**, không cam kết email đã được nhận. Nếu hợp đồng thay đổi sang “đã đưa yêu cầu đăng ký vào hàng đợi”, outcome phải đổi nghĩa, ví dụ `accepted-for-processing` kèm mã tác vụ để theo dõi.

## 18. Kiểm thử input port, output port và presenter

### 18.1. Unit test input port với fake gateway

~~~typescript
// tests/submit-enrollment.test.ts
import { strict as assert } from "node:assert";
import { SubmitEnrollment } from "../application/enrollment/submit-enrollment";
import type {
  CourseCatalog,
  EnrollmentRegistrar
} from "../application/enrollment/ports";

const calls: string[] = [];

const catalog: CourseCatalog = {
  async findForEnrollment(courseId) {
    calls.push("read-course");
    return {
      id: courseId,
      publicationStatus: "PUBLISHED",
      enrollmentClosesAtMs: 2000,
      revision: 3
    };
  }
};

const registrar: EnrollmentRegistrar = {
  async registerOnce(input) {
    calls.push("register");
    assert.deepEqual(input, {
      studentId: "student-7",
      courseId: "course-9",
      expectedCourseRevision: 3
    });
    return { kind: "created", enrollmentId: "enr-42" };
  }
};

const useCase = new SubmitEnrollment(
  catalog,
  registrar,
  { nowMs: () => 1000 }
);

const outcome = await useCase.execute({
  actorId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(outcome, {
  kind: "created",
  enrollmentId: "enr-42"
});
assert.deepEqual(calls, ["read-course", "register"]);
~~~

Test này không chạy HTTP server và không tạo database thật. Nó chứng minh:

1. Input là command có nghĩa nghiệp vụ.
2. Use case đọc Course và chỉ ghi sau khi domain cho phép.
3. Register port nhận những trường cần thiết, không nhận ORM hoặc request object.
4. Output là result rõ ràng.

### 18.2. Test trường hợp từ chối và không gọi ghi

~~~typescript
const blockedUseCase = new SubmitEnrollment(
  {
    async findForEnrollment(courseId) {
      return {
        id: courseId,
        publicationStatus: "DRAFT" as const,
        enrollmentClosesAtMs: 2000,
        revision: 2
      };
    }
  },
  {
    async registerOnce() {
      throw new Error("Must not register a draft course");
    }
  },
  { nowMs: () => 1000 }
);

const blocked = await blockedUseCase.execute({
  actorId: "student-7",
  studentId: "student-7",
  courseId: "course-9"
});

assert.deepEqual(blocked, {
  kind: "course-not-open",
  reason: "NOT_PUBLISHED"
});
~~~

Giả lập outbound port **ném lỗi nếu bị gọi**, giúp khẳng định use case không ghi đăng ký khi khóa học chưa được công bố.

### 18.3. Contract test cho adapter persistence

Fake port không chứng minh database thực thi `registerOnce` đúng. Cần integration test với database thật:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Đăng ký lần đầu | `created` và có đúng một bản ghi |
| Đăng ký lại cùng cặp theo chính sách | `already-enrolled`, không thêm dòng |
| Hai request cùng tạo đồng thời | Chỉ có một bản ghi, kết quả phù hợp hợp đồng |
| Course revision thay đổi trước khi commit | `course-changed`, không ghi theo dữ liệu cũ |
| Transaction bị rollback | Không có bản ghi nửa chừng |
| Lỗi hạ tầng xảy ra sau ghi nhưng trước phản hồi | Có cơ chế xác định trạng thái và retry an toàn |

Nếu adapter khác như `InMemoryEnrollmentRegistrar` hoặc implementation API được dùng, cả hai đều cần tuân thủ **cùng semantics** của port. Không nên chỉ kiểm tra TypeScript `implements` vì compiler không thể tự chứng minh tính nguyên tử hoặc idempotency.

### 18.4. Test presenter/HTTP adapter

~~~typescript
import { strict as assert } from "node:assert";

assert.deepEqual(
  present({ kind: "created", enrollmentId: "enr-42" }),
  {
    status: 201,
    body: {
      outcome: "created",
      enrollmentId: "enr-42"
    }
  }
);

assert.deepEqual(
  present({
    kind: "course-not-open",
    reason: "DEADLINE_PASSED"
  }),
  {
    status: 409,
    body: {
      code: "COURSE_NOT_OPEN",
      reason: "DEADLINE_PASSED"
    }
  }
);
~~~

Đoạn test giả định `present` được export từ module HTTP adapter tương ứng. Đây là test **chuyển ngữ nghĩa ứng dụng thành giao thức**, không phải test domain policy.

### 18.5. Architecture test

Một rule kiến trúc cần ngăn:

~~~text
domain/        -> express, prisma, axios, postgres driver
application/   -> controllers, adapter implementations, framework request
~~~

Và cho phép:

~~~text
adapters/      -> application contracts / domain model
bootstrap/     -> adapters + application classes
application/   -> domain + owned ports
~~~

Architecture test có thể dùng lint/import graph tùy công cụ của dự án. **Mục tiêu** là bắt vi phạm Dependency Rule trước khi review bằng mắt, không phải ép một layout thư mục duy nhất.

## 19. Thay đổi giao diện hoặc database: kiểm tra tính bền của hợp đồng

Một cách thực hành quan trọng là đặt câu hỏi phản thực tế:

### Nếu đổi REST sang GraphQL

- HTTP/GraphQL adapter mới chuyển input của giao thức thành `SubmitEnrollmentCommand`.
- Presenter mới chuyển `SubmitEnrollmentResult` sang GraphQL schema.
- Use case và domain policy **không cần đổi** nếu hành vi nghiệp vụ không đổi.

### Nếu đổi PostgreSQL sang MongoDB

- Viết adapter MongoDB hiện thực `CourseCatalog` và `EnrollmentRegistrar`.
- Chứng minh bằng integration test rằng `registerOnce` vẫn chống trùng, kiểm tra version và trả outcome giống nhau.
- Use case **không cần biết** adapter dùng transaction, unique index hoặc câu lệnh nào.

### Nếu chuyển gửi email sang message broker

- Điều khoản “đăng ký đã được tạo” vẫn dựa trên việc ghi nghiệp vụ thành công.
- Công việc hậu đăng ký có thể đi qua outbox và consumer.
- Không âm thầm đổi nghĩa `created` thành “đã enqueue yêu cầu” nếu use case chưa commit đăng ký.

### Khi nào hợp đồng **phải** đổi?

Nếu chính sách nghiệp vụ thay đổi thật — ví dụ đăng ký mới yêu cầu người bảo trợ, có nhiều đợt học hoặc cần thanh toán trước khi kích hoạt — input/result và port có thể phải thay đổi. Mục tiêu của Clean Architecture là **cô lập thay đổi công nghệ**, không phải đóng băng những thay đổi có ý nghĩa nghiệp vụ.

## 20. Bảng anti-pattern và hướng cải thiện

| Thiết kế có vấn đề | Hệ quả | Thay bằng |
| --- | --- | --- |
| Input port nhận `Express.Request` | Use case buộc vào HTTP | Command/DTO theo nghiệp vụ |
| Input port nhận `Prisma.EnrollmentCreateInput` | Hợp đồng bị điều khiển bởi schema ORM | Value object và input model độc lập |
| Command có `action` và hàng loạt field tùy chọn | Tạo nhiều tổ hợp vô nghĩa và quyền mơ hồ | Command cho mục tiêu nghiệp vụ cụ thể |
| Use case nhận `userId` từ body rồi coi đã xác thực | Client có thể mạo danh người khác | Actor từ trust boundary; use case kiểm tra quyền |
| Output trả `Response` hoặc `AxiosResponse` | Application phụ thuộc framework/SDK | Result có discriminator nghiệp vụ |
| Output trả `boolean` cho nhiều lý do | Caller không biết nên retry, từ chối hay báo lỗi | Discriminated union/result có mã nghĩa |
| Gateway port chỉ có `save(data: any)` | Không thể đọc ra cam kết lưu | `registerOnce` và outcome cụ thể |
| Port trả nguyên ORM record | Schema database lan vào use case | DTO/domain snapshot tối thiểu |
| Domain import kiểu dữ liệu từ application | Dependency Rule bị đảo chiều | Kiểu domain độc lập; application ánh xạ |
| Adapter báo `created` ngay khi mới enqueue | Trả trạng thái hoàn tất không đúng | Tách `accepted`/`queued`/`created` |
| Xem `implements` là đã bảo đảm transaction | Race condition không được kiểm chứng | Integration/contract test adapter |
| Dùng `catch { return course-not-found }` cho mọi lỗi | Che lỗi hệ thống thành lỗi nghiệp vụ | Phân loại lỗi dự kiến và lỗi hạ tầng |
| Coi `Promise` là message hoặc hạ tầng | Hiểu sai mô hình tương tác | Phân biệt async runtime và message/broker |
| Tạo interface cho mọi helper thuần | Nhiều lớp không bảo vệ boundary nào | Hàm/method trực tiếp khi phù hợp |
| Chỉnh response schema public rồi sửa domain để theo | Hướng phụ thuộc bị đảo | Presenter ánh xạ và version API |
| Nhét `logger`, `db`, `res` vào một `context` | Che giấu dependency hạ tầng | Input tối thiểu; port riêng theo nhu cầu |

## 21. Checklist thiết kế Input/Output Port

Trước khi hoàn thành một use case, kiểm tra:

1. **Ý định:** tên input port/command có mô tả đúng mục tiêu nghiệp vụ?
2. **Tối thiểu:** command có chỉ chứa những dữ kiện cần thiết không?
3. **Nguồn tin cậy:** actor và quyền có được xác minh ở boundary và trong application theo chính sách?
4. **Định dạng:** request HTTP/GraphQL/CLI có được ánh xạ vào command thay vì lọt qua?
5. **Kiểu giá trị:** có value object khi dữ kiện mang đơn vị, invariant hoặc ý nghĩa riêng?
6. **Kết quả:** các nhánh thành công/từ chối/xung đột có tên rõ và đầy đủ?
7. **Lỗi:** có phân biệt input invalid, nghiệp vụ không cho phép, lỗi hạ tầng và lỗi lập trình?
8. **Output:** result có độc lập với HTTP status, SQL row, ORM model và framework exception?
9. **Outbound ports:** tên method có thể hiện cam kết nghiệp vụ thay vì sao chép CRUD/SDK?
10. **Source dependency:** interface do phía tiêu thụ sở hữu và adapter phụ thuộc ngược vào nó?
11. **Concurrency:** những ràng buộc cần atomically có được đưa vào contract và thực thi thật?
12. **Thời gian:** thời điểm quyết định hợp lệ có được xác định rõ?
13. **Idempotency:** duplicate theo business key khác replay theo request key đã được làm rõ?
14. **Trình bày:** controller/presenter chịu trách nhiệm HTTP/CLI/UI, không bắt domain hiểu giao thức?
15. **Kiểm thử:** có unit test cho command/result, contract test cho adapter, test presenter và kiểm tra chiều import?
16. **Thay đổi:** nếu đổi DB/framework, có thể giữ hợp đồng use case khi nghiệp vụ không đổi?

Không phải tất cả ứng dụng cần mọi port dưới dạng class hoặc interface riêng. **Ranh giới được bảo vệ bởi hợp đồng, ý nghĩa và hướng phụ thuộc**, không bởi số lượng file.

## 22. Tình huống thực hành và gợi ý

### Tình huống 1 — Use case nhận raw request

Một method đang khai báo:

~~~typescript
execute(req: Express.Request): Promise<Express.Response>
~~~

Hãy đề xuất chữ ký độc lập với HTTP.

**Gợi ý:** `execute(command: SubmitEnrollmentCommand): Promise<SubmitEnrollmentResult>`. Controller lấy ID, actor từ thông tin xác thực và body hợp lệ; presenter chuyển kết quả sang HTTP status.

### Tình huống 2 — Kết quả `false` mơ hồ

`approveEnrollment(id)` trả `false` khi không tìm thấy, không có quyền, không còn chờ duyệt hoặc database timeout.

**Gợi ý:** Tách `not-found`, `not-authorized`, `invalid-transition`, `conflict` thành outcome có nghĩa. Lỗi hạ tầng báo theo kênh lỗi riêng, không biến thành “bị từ chối”.

### Tình huống 3 — Port bộc lộ ORM

Ứng dụng khai báo `save(data: Prisma.EnrollmentCreateInput): Promise<Prisma.Enrollment>`.

**Gợi ý:** Dùng `registerOnce({ studentId, courseId, ... }): Promise<RegisterOutcome>` và đặt Prisma types hoàn toàn trong adapter. Định nghĩa rõ uniqueness và conflict.

### Tình huống 4 — Authentication và authorization

Người dùng đăng nhập là `student-7` nhưng body gửi `studentId: "student-8"`. Controller chỉ kiểm tra token hợp lệ và chuyển tiếp body.

**Gợi ý:** Controller chuyển `actorId` từ thông tin đã xác minh. Use case kiểm tra `actorId === studentId` cho luồng tự phục vụ, hoặc dùng policy ủy quyền đã xác nhận khi có đại diện.

### Tình huống 5 — Hai adapter cho một input port

CLI và HTTP đều gọi `SubmitEnrollment`. CLI cần in chuỗi tiếng Việt còn HTTP trả JSON theo schema.

**Gợi ý:** Giữ command/result chung ở application, còn hai presenter xử lý định dạng. Không đưa `HttpReply` vào input port chỉ vì HTTP là kênh đầu tiên.

### Tình huống 6 — Mất response sau commit

Database đã tạo Enrollment nhưng mạng đứt trước khi controller nhận outcome. Người dùng gửi lại request.

**Gợi ý:** Có cơ chế uniqueness/idempotency đúng hợp đồng và cách truy vấn hoặc xác định kết quả đã ghi. Không giả định timeout đồng nghĩa giao dịch thất bại; cũng không tùy ý trả `created` khi chưa biết.

### Tình huống 7 — Trường mới trong response

UI muốn hiển thị giờ hết hạn đăng ký và tên khóa học. Có nên thêm toàn bộ `Prisma.Course` vào `SubmitEnrollmentResult`?

**Gợi ý:** Nếu use case cần cam kết trả hai dữ kiện nghiệp vụ đó, thêm các giá trị tối thiểu có ý nghĩa vào result hoặc dùng query riêng. Presenter ánh xạ thành response schema; không trả record ORM.

### Tình huống 8 — Output port và presenter

Đội phát triển tranh luận “output port” phải là repository hay presenter. Ai đúng?

**Gợi ý:** Cả hai cách dùng tồn tại trong các biến thể Ports and Adapters/Clean Architecture. Hãy đặt tên rõ `outbound gateway port` và `presentation output boundary`, rồi chọn một mô hình điều phối phù hợp thay vì tranh luận bằng nhãn.

### Tình huống 9 — Thay database mà test vẫn xanh

Adapter PostgreSQL dùng unique constraint; adapter mới chỉ `checkExists` rồi `insert`. Tất cả unit test dùng fake đều PASS.

**Gợi ý:** Fake test không chứng minh concurrency. Viết contract/integration test cùng semantics `registerOnce` với các yêu cầu song song trên adapter thật.

### Tình huống 10 — Time semantics bị bỏ quên

Use case xét khóa học còn mở lúc 09:59:59 nhưng giao dịch ghi vào 10:00:01, sau hạn chót. API vẫn trả created.

**Gợi ý:** Xác định thời điểm nghiệp vụ quyết định (request accepted hay commit), rồi đưa vào port/transaction những bảo đảm cần thiết. Không chỉ sửa dấu so sánh trong domain.

## 23. Tổng kết

**Input và Output Port tốt mô tả “hệ thống phải làm gì, với dữ liệu gì và cam kết kết quả nào” bằng ngôn ngữ nghiệp vụ.** Input port không cần biết Express hay GraphQL; outbound gateway port không cần biết SQL hay Prisma; presentation output boundary không cần đem HTTP status vào domain.

Khi thiết kế tham số và kết quả, hãy ưu tiên **mục tiêu của use case**, dữ liệu tối thiểu có invariant rõ, outcome diễn đạt thành công/từ chối/xung đột, và cam kết nhất quán có thể kiểm thử. Adapter đảm nhiệm chuyển đổi giao thức, validation ở biên, persistence, retry và định dạng trình bày.

Đây là cách **Dependency Rule** trở nên thực dụng: phần trong quyết định ý nghĩa, phần ngoài hiện thực cơ chế. Nhờ đó, việc thay giao diện, cơ sở dữ liệu hoặc framework không ép nhóm phát triển viết lại chính sách đăng ký khóa học khi nghiệp vụ không thay đổi.
