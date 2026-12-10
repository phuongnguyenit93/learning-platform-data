# Input port như hợp đồng thực thi một khả năng của ứng dụng

## 1. Vấn đề: ứng dụng có một khả năng, nhưng nhiều cách gọi

Một nền tảng học tập cho phép học viên ghi danh khóa học. Ban đầu, chức năng được kích hoạt bằng HTTP: người học nhấn nút **Ghi danh** trong giao diện web. Sau đó, nhóm sản phẩm bổ sung giao diện dòng lệnh cho bộ phận hỗ trợ và một kênh gọi từ ứng dụng di động.

Nếu toàn bộ nghiệp vụ nằm trong HTTP controller, mỗi kênh mới phải gọi vòng qua HTTP hoặc sao chép các bước kiểm tra: khóa còn mở không, học viên đã ghi danh chưa, đã hoàn thành các khóa tiên quyết chưa và cần lưu gì. Nếu controller gọi trực tiếp SQL và gửi thông báo, một thay đổi của web framework hoặc cơ sở dữ liệu có thể kéo theo sửa chính sách ứng dụng.

**Input port** (còn gọi là *input boundary* hoặc *inbound port* trong nhiều cách diễn giải Clean Architecture) giải quyết vấn đề này: nó xác định **hợp đồng mà tác nhân ở vòng ngoài sử dụng để yêu cầu ứng dụng thực hiện một khả năng có ý nghĩa**.

Ví dụ, thay vì yêu cầu controller biết chi tiết đăng ký, ứng dụng công bố:

```ts
interface RequestCourseEnrollment {
  execute(command: RequestEnrollmentCommand):
    Promise<RequestEnrollmentResult>;
}
```

Controller HTTP, CLI adapter hoặc tác nhân gọi khác đều dựa vào hợp đồng này. **Use-case interactor** là lớp hoặc hàm hiện thực hợp đồng, còn domain entity/policy và các output port hỗ trợ nó ra quyết định, đọc và ghi dữ liệu.

Bài học thuộc chương **Input và Output Port** của Clean Architecture. Trọng tâm là input port: mục đích, quyền sở hữu, cách thiết kế request/response, hướng phụ thuộc, cách wiring và kiểm thử. Output port được giới thiệu để đặt input port đúng vị trí trong toàn bộ luồng.

> **Thông điệp chính:** Input port mô tả *“ứng dụng cho phép thực hiện hành động gì và trả kết quả có nghĩa ra sao”*, không mô tả *“HTTP endpoint nhận JSON theo định dạng nào”* hoặc *“SDK nào được gọi để làm việc đó”*.

## 2. Input port là ranh giới, không phải HTTP endpoint

Hãy phân biệt ba đối tượng thường bị nhầm:

| Thành phần | Nó công bố điều gì? | Ai định nghĩa/sở hữu? | Ví dụ |
| --- | --- | --- | --- |
| **HTTP endpoint** | Giao thức, URL, method, authentication, status code, JSON schema của một kênh | Lớp giao tiếp/transport | `POST /courses/:id/enrollments` |
| **Input port** | Một khả năng ứng dụng cùng input, kết quả và cam kết nghiệp vụ cần thiết | Tầng application | `RequestCourseEnrollment.execute(command)` |
| **Use-case interactor** | Cách thực hiện khả năng đó: đọc dữ liệu, gọi domain, ghi kết quả | Tầng application | `RequestCourseEnrollmentInteractor` |

Một input port không nhất thiết tương ứng một HTTP endpoint. Nhiều endpoint hoặc kênh có thể cùng gọi một use case; ngược lại, một màn hình có nhiều thao tác có thể gọi nhiều input port khác nhau. Số lượng hợp đồng xuất phát từ **năng lực ứng dụng**, không từ số route hoặc số nút bấm.

### 2.1. Đặc điểm quan trọng

- **Thuộc về ứng dụng:** tên và kiểu dữ liệu do nhu cầu use case quyết định, không do framework hoặc nhà cung cấp database quyết định.
- **Độc lập giao thức:** không nhận `Express.Request`, `HttpServletRequest`, mã HTTP status, session framework hay entity ORM.
- **Có mục tiêu rõ:** phương thức thường biểu diễn một hành động người dùng/tác nhân, như `requestEnrollment`, `issueCertificate` hoặc `cancelBooking`.
- **Có kết quả được mô tả:** phân biệt thành công, không đủ điều kiện, đã thực hiện trước đó và những lỗi mà người gọi cần xử lý.
- **Dễ thay adapter:** cùng một interactor có thể được gọi qua REST, CLI hoặc message consumer mà không đổi domain policy.
- **Có thể kiểm thử độc lập:** adapter được kiểm thử dựa vào input port; interactor được kiểm thử qua fake outbound dependencies.

**Không nên đánh đồng việc tồn tại interface với việc đã có ranh giới đúng.** Một interface có phương thức `execute(request: Express.Request): Promise<Prisma.Enrollment>` vẫn kéo giao thức và ORM vào chính sách ứng dụng.

### 2.2. Input port có bắt buộc phải là một interface riêng?

Trong cách trình bày kinh điển của Clean Architecture, controller gọi *input boundary* và use-case interactor hiện thực boundary đó. Trong ngôn ngữ hỗ trợ interface, ta có thể khai báo interface tường minh; trong TypeScript, cũng có thể dùng một type hàm hoặc cấu trúc đối tượng.

Tuy nhiên, **không có quy tắc rằng mọi use case phải có cặp `IUseCase` và `UseCaseImpl`**. Nếu chỉ có một inbound adapter và không cần phân tách hợp đồng khỏi class, adapter có thể phụ thuộc trực tiếp vào một lớp application có API rõ ràng. Điều quan trọng là *hướng phụ thuộc* vẫn đi từ vòng ngoài vào application.

Interface input port tường minh đặc biệt hữu ích khi nhiều adapter cần một hợp đồng ổn định, khi cần thay interactor trong test của adapter, hoặc khi module công bố một public API cho các thành phần khác. Đừng tạo nó chỉ để đủ mẫu thư mục.

## 3. Hướng phụ thuộc và hướng chạy không giống nhau

```mermaid
flowchart LR
    HTTP["HTTP adapter"] --> IP["Input port<br/>RequestCourseEnrollment"]
    CLI["CLI adapter"] --> IP
    UC["Application interactor"] --> IP
    UC --> DOM["Domain policy"]
    UC --> OP["Output ports<br/>CourseCatalog, EnrollmentRecords"]
    SQL["SQL adapters"] --> OP
    BOOT["Composition root"] --> HTTP
    BOOT --> CLI
    BOOT --> UC
    BOOT --> SQL
```

**Mũi tên liền trong sơ đồ mô tả phụ thuộc mã nguồn.**

1. HTTP/CLI adapter biết interface input port do application định nghĩa.
2. Interactor hiện thực interface đó, dùng domain policy và phụ thuộc vào output port do phía application sở hữu.
3. SQL adapter hiện thực output port; application không import SQL adapter.
4. Composition root được phép biết concrete implementations ở nhiều tầng để khởi tạo và nối chúng.

Trong lúc chạy, luồng có thể là:

```text
Người dùng
  -> HTTP adapter
    -> RequestCourseEnrollment.execute(...)
      -> Use-case interactor
        -> CourseCatalog / LearningProgress / EnrollmentRecords (qua port)
        -> Domain policy
        -> EnrollmentRecords.registerOnce(...)
      <- RequestEnrollmentResult
    <- HTTP response
```

Đây là **control flow** từ ngoài vào trong rồi quay ra. Dependency Rule nói về **source-code dependencies**, không cấm interactor gọi một đối tượng adapter được truyền qua interface.

### 3.1. Input port và output port khác gì nhau?

| Câu hỏi | Input port | Output port dùng cho gateway/repository |
| --- | --- | --- |
| Hướng sử dụng | Vòng ngoài yêu cầu ứng dụng thực hiện một năng lực | Use case yêu cầu một năng lực của thế giới bên ngoài |
| Chủ sở hữu hợp đồng | Application | Application (hoặc tầng trong sở hữu nhu cầu) |
| Bên hiện thực | Use-case interactor | Persistence/API/notification adapter |
| Động từ điển hình | `requestEnrollment`, `cancelBooking`, `issueCertificate` | `findCourse`, `completedCourseIds`, `registerIfAbsent` |
| Dữ liệu | Command/query ứng dụng và kết quả có nghĩa | Dữ liệu đọc/ghi hoặc kết quả tương tác cần cho use case |
| Điều không nên lộ | HTTP request/response, SDK request, ORM model | SQL driver, HTTP client, provider-specific DTO |

**Lưu ý về thuật ngữ:** Trong một số tài liệu Clean Architecture, *output boundary/output port* còn có nghĩa là **giao diện để use-case interactor đưa kết quả tới presenter**, không chỉ outbound gateway/repository. Hai ý nghĩa này đều xuất hiện trong thực tế; cần định danh rõ là *presenter output boundary* hay *outbound gateway port* để tránh nhầm. Bài này dùng “output port” chủ yếu cho các gateway và sẽ giải thích presenter riêng ở phần sau.

## 4. Từ yêu cầu nghiệp vụ đến input port có ý nghĩa

Giả định use case **Ghi danh khóa học** có yêu cầu:

1. Một học viên đã xác thực được yêu cầu ghi danh cho **chính mình**.
2. Nếu đã có ghi danh cho cặp học viên/khóa học, trả kết quả “đã ghi danh” và không tạo thêm bản ghi.
3. Khóa học phải tồn tại và còn mở ghi danh.
4. Học viên phải hoàn thành các khóa học tiên quyết do khóa học yêu cầu.
5. Nếu đủ điều kiện và chưa ghi danh, tạo đúng một bản ghi ghi danh; ghi nhận sự kiện cần phát bằng cơ chế bền vững nếu sản phẩm yêu cầu thông báo.
6. Kết quả của use case không khẳng định email đã được gửi hoặc đã có chứng chỉ.

Để ví dụ tập trung vào input port, ta giả định chưa có giới hạn số chỗ, thanh toán, phê duyệt thủ công hoặc chính sách ghi danh lại sau hủy. Các yêu cầu ấy nếu xuất hiện sẽ thay đổi hợp đồng và bất biến.

### 4.1. Xác định dữ kiện thực sự đi qua input port

**Tác nhân yêu cầu:** học viên đã được hệ thống xác thực. **Dữ liệu cần thiết:** ID học viên đáng tin cậy và ID khóa học muốn ghi danh. Không cần đưa cả JWT token, HTTP headers, cookie, ORM entity học viên hoặc cấu trúc form của giao diện vào hợp đồng.

Ngữ nghĩa input:

| Trường | Ý nghĩa | Nguồn đáng tin |
| --- | --- | --- |
| `learnerId` | Học viên thực hiện ghi danh cho chính mình | Security context đã xác thực của inbound adapter |
| `courseId` | Khóa học được yêu cầu | Route/CLI input, được kiểm tra định dạng |

Từ “đáng tin” không có nghĩa use case có thể mù quáng tin mọi caller. Mọi inbound adapter phải thực hiện cơ chế xác thực thích hợp; use case cũng cần bảo vệ các quy tắc phân quyền nghiệp vụ thuộc trách nhiệm của nó. Nếu sau này có tính năng quản trị viên ghi danh hộ, hãy bổ sung một use case hoặc hợp đồng actor/authorization rõ ràng; đừng chỉ cho người dùng gửi một `learnerId` tùy ý.

### 4.2. Xác định output theo kết quả nghiệp vụ

Kết quả cần phân biệt:

- `ENROLLED`: bản ghi ghi danh mới đã được lưu theo cam kết của storage.
- `ALREADY_ENROLLED`: một bản ghi tương ứng đã tồn tại; không tạo bản ghi mới.
- `COURSE_NOT_FOUND`: khóa học không tồn tại.
- `COURSE_CLOSED`: khóa không còn mở ghi danh.
- `MISSING_PREREQUISITES`: học viên thiếu một hoặc nhiều khóa tiên quyết.

Những kết quả trên **không phải HTTP 200/404/409**. Adapter sẽ chọn cách biểu diễn chúng theo kênh. Một giao diện CLI có thể in thông báo, HTTP API trả JSON, còn message consumer có thể ghi nhận kết quả vào log nghiệp vụ.

### 4.3. Input port khai báo hợp đồng, không chứa thuật toán

```ts
// enrollment/application/ports/request-course-enrollment.ts
export type RequestEnrollmentCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RequestEnrollmentResult =
  | Readonly<{ kind: "ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "ALREADY_ENROLLED"; enrollmentId: string }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>
  | Readonly<{ kind: "COURSE_CLOSED" }>
  | Readonly<{
      kind: "MISSING_PREREQUISITES";
      missingCourseIds: readonly string[];
    }>;

// Input port: một khả năng công khai của tầng application.
export interface RequestCourseEnrollment {
  execute(command: RequestEnrollmentCommand):
    Promise<RequestEnrollmentResult>;
}

export class InvalidEnrollmentCommandError extends Error {
  constructor() {
    super("Invalid enrollment command");
  }
}
```

Ưu điểm của kiểu kết quả *discriminated union*:

1. Caller có thể xử lý từng `kind` tường minh, không phải đoán từ chuỗi thông báo tự do.
2. `enrollmentId` chỉ xuất hiện khi thật sự có bản ghi đã lưu hoặc đã tồn tại.
3. Danh sách thiếu tiên quyết chỉ xuất hiện khi chính sách đánh giá cần nó.
4. Không lộ ORM row, mã lỗi SQL, SDK response hay đối tượng của HTTP framework.
5. Hợp đồng có thể được dùng cho nhiều kênh mà không phải tạo một use case riêng cho mỗi transport.

`Promise` chỉ phản ánh việc thực thi use case có thể bất đồng bộ vì phải truy cập I/O. Điều đó **không bắt buộc domain policy cũng phải bất đồng bộ**.

## 5. Domain giữ quy tắc; input port không thay entity

Use case cần kiểm tra học viên đã hoàn thành toàn bộ khóa tiên quyết hay chưa. Một domain function thuần túy có thể thực hiện phép so sánh này.

```ts
// enrollment/domain/prerequisite-policy.ts
export function missingPrerequisiteCourseIds(
  requiredCourseIds: readonly string[],
  completedCourseIds: readonly string[]
): readonly string[] {
  const completed = new Set(completedCourseIds);
  return [...new Set(requiredCourseIds)]
    .filter((courseId) => !completed.has(courseId));
}
```

Đây là quy tắc domain đơn giản. Hàm không nhận HTTP request, không đọc SQL và không gọi SDK học tập. Nếu danh sách tiên quyết trống, kết quả trống, nghĩa là không có khóa nào cần hoàn thành trước.

**Không nên nhầm** `RequestCourseEnrollment.execute` với chỗ sở hữu quy tắc học tiên quyết. Input port mô tả khả năng application; domain function quyết định một điều kiện. Khi quy tắc mở rộng thành nhiều điều khoản học thuật, nó có thể được chuyển thành domain policy/value object hoặc hành vi aggregate phù hợp, không phải nhồi vào controller.

## 6. Outbound dependencies: những dữ liệu use case cần

Interactor phải:

1. Kiểm tra xem học viên đã ghi danh chưa.
2. Tìm điều kiện ghi danh của khóa học.
3. Lấy kết quả các khóa học học viên đã hoàn thành.
4. Nếu đủ điều kiện, đăng ký một lần theo invariant không trùng.

Các năng lực I/O này là **output ports/gateway ports** được phía application xác định từ nhu cầu thực tế.

```ts
// enrollment/application/ports/enrollment-dependencies.ts
export type CourseAdmission = Readonly<{
  courseId: string;
  openForEnrollment: boolean;
  requiredCourseIds: readonly string[];
}>;

export interface CourseCatalog {
  findForEnrollment(courseId: string):
    Promise<CourseAdmission | null>;
}

export interface LearningProgress {
  completedCourseIds(learnerId: string): Promise<readonly string[]>;
}

export type ExistingEnrollment = Readonly<{
  enrollmentId: string;
}>;

export type EnrollmentRegistrationReceipt = Readonly<{
  kind: "CREATED" | "ALREADY_EXISTS";
  enrollmentId: string;
}>;

export interface EnrollmentRecords {
  findExisting(
    learnerId: string,
    courseId: string
  ): Promise<ExistingEnrollment | null>;

  // Bảo đảm không tạo hai ghi danh cho cùng cặp learner/course.
  // Khi CREATED, ghi bản ghi và event cần phát (nếu có) theo
  // cam kết transaction của ứng dụng.
  registerIfAbsent(input: Readonly<{
    learnerId: string;
    courseId: string;
  }>): Promise<EnrollmentRegistrationReceipt>;
}
```

Các tên hợp đồng phản ánh nhu cầu ứng dụng, thay vì tạo `StorageManager` với tất cả thao tác CRUD. `CourseCatalog` có thể được hiện thực bằng SQL hoặc API; `LearningProgress` cũng vậy. Use case không nên phải sửa khi chỉ thay nhà cung cấp lưu trữ hoặc framework.

**Quy ước quan trọng của ví dụ:** `findExisting` trả về một bản ghi ghi danh hiện có của cặp learner/course; ta giả định một cặp này chỉ được ghi danh một lần trong vòng đời nghiệp vụ. Nếu sản phẩm cho phép hủy rồi ghi danh lại, phải đổi định nghĩa “đã ghi danh”, khóa duy nhất và trạng thái được phép tạo mới. Đừng để một `SELECT` ngầm quyết định chính sách.

## 7. Use-case interactor hiện thực input port

Interactor nằm trong application. Nó dùng input port để công bố API, outbound ports để lấy dữ liệu và domain function để áp dụng quy tắc:

```ts
// enrollment/application/request-course-enrollment-interactor.ts
import {
  InvalidEnrollmentCommandError,
  type RequestCourseEnrollment,
  type RequestEnrollmentCommand,
  type RequestEnrollmentResult
} from "./ports/request-course-enrollment";
import {
  type CourseCatalog,
  type LearningProgress,
  type EnrollmentRecords
} from "./ports/enrollment-dependencies";
import {
  missingPrerequisiteCourseIds
} from "../domain/prerequisite-policy";

export class RequestCourseEnrollmentInteractor
  implements RequestCourseEnrollment {
  constructor(
    private readonly records: EnrollmentRecords,
    private readonly courses: CourseCatalog,
    private readonly progress: LearningProgress
  ) {}

  async execute(
    command: RequestEnrollmentCommand
  ): Promise<RequestEnrollmentResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new InvalidEnrollmentCommandError();
    }

    // Ưu tiên nhận diện yêu cầu lặp: bản ghi đã có được trả về
    // ngay cả khi khóa học đã đóng sau lần ghi danh đầu tiên.
    const existing = await this.records.findExisting(
      command.learnerId,
      command.courseId
    );
    if (existing !== null) {
      return {
        kind: "ALREADY_ENROLLED",
        enrollmentId: existing.enrollmentId
      };
    }

    const course = await this.courses.findForEnrollment(command.courseId);
    if (course === null) return { kind: "COURSE_NOT_FOUND" };
    if (!course.openForEnrollment) return { kind: "COURSE_CLOSED" };

    const completed = await this.progress.completedCourseIds(
      command.learnerId
    );
    const missing = missingPrerequisiteCourseIds(
      course.requiredCourseIds,
      completed
    );
    if (missing.length > 0) {
      return {
        kind: "MISSING_PREREQUISITES",
        missingCourseIds: missing
      };
    }

    // registerIfAbsent phải chống race condition tại điểm ghi,
    // không chỉ dựa vào lần đọc findExisting ở trên.
    const receipt = await this.records.registerIfAbsent({
      learnerId: command.learnerId,
      courseId: command.courseId
    });

    return {
      kind: receipt.kind === "CREATED"
        ? "ENROLLED"
        : "ALREADY_ENROLLED",
      enrollmentId: receipt.enrollmentId
    };
  }
}
```

### 7.1. Vì sao đây là application orchestration?

Code trong `execute` được đọc như một kịch bản:

1. Xác minh command có các ID cần thiết.
2. Đọc trạng thái ghi danh đã tồn tại để xử lý lệnh gửi lại.
3. Đọc thông tin khóa học.
4. Chặn nếu khóa đóng.
5. Đọc tiến độ đã hoàn thành.
6. Gọi domain policy để biết còn thiếu tiên quyết hay không.
7. Yêu cầu port ghi một bản ghi nếu chưa có, rồi trả kết quả.

Interactor **không gọi `SELECT` hay `INSERT`**, **không biết ORM**, **không biết HTTP status** và **không tự tính logic học thuật bằng một điều kiện rải rác trong controller**.

### 7.2. Trình tự kiểm tra là một phần của hợp đồng hành vi

Ví dụ kiểm tra ghi danh đã tồn tại **trước** trạng thái mở/đóng khóa. Như vậy một học viên đã ghi danh vẫn được nhận `ALREADY_ENROLLED` khi khóa vừa đóng, thay vì bị báo `COURSE_CLOSED` và không biết việc gửi lại có tạo bản ghi mới hay không.

Đây là quyết định của use case, không phải quy tắc bắt buộc cho mọi sản phẩm. Nếu yêu cầu là kiểm tra trạng thái khóa trước trong mọi tình huống, hãy đổi thứ tự và test tương ứng. **Input port nên diễn đạt kết quả có nghĩa ổn định**, còn thứ tự thực thi là phần interactor chịu trách nhiệm theo tiêu chí chấp nhận.

### 7.3. Input port không tự bảo đảm tính đúng khi concurrency

Hai request có thể cùng đọc `findExisting = null` rồi cùng đi tới `registerIfAbsent`. Vì vậy adapter phải dùng unique constraint, transaction hoặc cơ chế nguyên tử tương đương để đảm bảo chỉ một bản ghi được tạo. Việc đặt tên `registerIfAbsent` không biến hai lệnh đọc/ghi độc lập thành một thao tác nguyên tử.

Một vấn đề khác: trạng thái khóa hoặc tiên quyết có thể thay đổi sau khi đọc nhưng trước khi ghi. Nếu yêu cầu nghiệp vụ đòi điều kiện phải đúng **tại thời điểm cam kết**, adapter và workflow phải phối hợp version/transaction hoặc kiểm tra lại bằng nguồn sự thật phù hợp. Không nên tuyên bố input port đã đảm bảo điều đó khi hợp đồng chỉ gồm các bước đọc rồi ghi.

## 8. HTTP adapter gọi input port qua hợp đồng chung

Inbound HTTP adapter nhận dữ liệu của giao thức, xác thực nguồn input và chuyển thành command ứng dụng. Nó có thể mapping kết quả sang JSON/status code.

```ts
// enrollment/adapters/http/enrollment-http-handler.ts
import {
  InvalidEnrollmentCommandError,
  type RequestCourseEnrollment,
  type RequestEnrollmentResult
} from "../../application/ports/request-course-enrollment";

// Kiểu giả lập dữ liệu đã qua middleware xác thực.
type AuthenticatedEnrollmentHttpRequest = Readonly<{
  principal: Readonly<{ learnerId: string }> | null;
  courseIdParam: unknown;
}>;

type HttpResult = Readonly<{
  statusCode: number;
  body: unknown;
}>;

export class EnrollmentHttpHandler {
  constructor(
    private readonly enrollment: RequestCourseEnrollment
  ) {}

  async handle(
    request: AuthenticatedEnrollmentHttpRequest
  ): Promise<HttpResult> {
    if (request.principal === null) {
      return { statusCode: 401, body: { error: "UNAUTHENTICATED" } };
    }
    if (
      typeof request.courseIdParam !== "string" ||
      !request.courseIdParam.trim()
    ) {
      return { statusCode: 400, body: { error: "INVALID_COURSE_ID" } };
    }

    let result: RequestEnrollmentResult;
    try {
      result = await this.enrollment.execute({
        learnerId: request.principal.learnerId,
        courseId: request.courseIdParam
      });
    } catch (error) {
      if (error instanceof InvalidEnrollmentCommandError) {
        return { statusCode: 400, body: { error: "INVALID_COMMAND" } };
      }
      throw error; // Lỗi hạ tầng tới middleware xử lý lỗi thích hợp.
    }

    switch (result.kind) {
      case "ENROLLED":
        return {
          statusCode: 201,
          body: { enrollmentId: result.enrollmentId }
        };
      case "ALREADY_ENROLLED":
        return {
          statusCode: 200,
          body: { enrollmentId: result.enrollmentId, alreadyExists: true }
        };
      case "COURSE_NOT_FOUND":
        return { statusCode: 404, body: { error: result.kind } };
      case "COURSE_CLOSED":
        return { statusCode: 409, body: { error: result.kind } };
      case "MISSING_PREREQUISITES":
        return {
          statusCode: 409,
          body: {
            error: result.kind,
            missingCourseIds: result.missingCourseIds
          }
        };
    }
  }
}
```

**Điểm đáng chú ý:**

- Không đưa `Express.Request` hay `Response` vào chữ ký input port. Đoạn adapter dùng kiểu mô phỏng để người học không cần cài framework cụ thể.
- `learnerId` lấy từ `principal` đã xác thực, **không từ JSON do người dùng tự khai**.
- HTTP status nằm trong adapter, không nằm trong `RequestEnrollmentResult`.
- Lỗi mạng/SQL không bị chuyển thành `COURSE_NOT_FOUND`. Một error handler chung có thể trả HTTP 503 khi hệ thống tạm thời không khả dụng.
- Controller phụ thuộc vào **interface input port**, không phụ thuộc vào class SQL. Vì thế có thể unit test controller với fake port.

Trong hệ thống thực, việc middleware xác thực có đúng, token có hợp lệ, role/tenant có quyền truy cập, giới hạn tần suất yêu cầu và log có tránh dữ liệu nhạy cảm hay không phải được kiểm tra riêng. Input port không tự động bảo đảm bảo mật chỉ vì dùng kiểu `principal`.

## 9. CLI hoặc event adapter cũng dùng được input port ấy

Một CLI dành cho nhân viên hỗ trợ có thể sử dụng cùng hợp đồng **nếu** đã xác lập được danh tính học viên được phép thực hiện lệnh và chính sách nghiệp vụ không thay đổi. Ví dụ một chương trình CLI tin cậy nhận một context chứa danh tính học viên đã được xác minh:

```ts
// enrollment/adapters/cli/enrollment-cli-action.ts
import {
  type RequestCourseEnrollment
} from "../../application/ports/request-course-enrollment";

type VerifiedCliContext = Readonly<{
  learnerId: string;
  courseIdArgument: string;
}>;

export class EnrollmentCliAction {
  constructor(
    private readonly enrollment: RequestCourseEnrollment
  ) {}

  async run(context: VerifiedCliContext): Promise<string> {
    const result = await this.enrollment.execute({
      learnerId: context.learnerId,
      courseId: context.courseIdArgument
    });

    switch (result.kind) {
      case "ENROLLED":
        return "Ghi danh thành công: " + result.enrollmentId;
      case "ALREADY_ENROLLED":
        return "Đã ghi danh trước đó: " + result.enrollmentId;
      case "COURSE_NOT_FOUND":
        return "Không tìm thấy khóa học";
      case "COURSE_CLOSED":
        return "Khóa học đã đóng ghi danh";
      case "MISSING_PREREQUISITES":
        return "Còn thiếu: " + result.missingCourseIds.join(", ");
    }
  }
}
```

Interactor và domain không biết lời gọi đến từ web hay CLI. Chỉ **adapter chịu trách nhiệm cách trình bày kết quả**.

Nếu CLI dành cho quản trị viên ghi danh **hộ người khác**, đó là một hành vi có yêu cầu phân quyền khác. Cần một authorization policy có chủ sở hữu rõ, hoặc input port riêng như `EnrollLearnerOnBehalfOfAdmin` khi cần, thay vì giả định rằng chỉ vì CLI là “nội bộ” thì mọi ID đều đáng tin.

Một message consumer cũng có thể là inbound adapter: nó giải mã event, kiểm tra tính xác thực và idempotency, chuyển thành command ứng dụng và xử lý lỗi/ack theo giao thức broker. Việc retry của broker không được biến thành ghi danh trùng; cơ chế chống trùng tại điểm ghi vẫn là thiết yếu.

## 10. Composition root nối một interactor cho nhiều adapter

Không nên để HTTP handler tự tạo repository hoặc use case bằng `new PrismaClient()`. Việc lắp ghép phụ thuộc thực tế được đặt ở vùng ngoài:

```ts
// bootstrap/main.ts — minh họa một phần composition root
const records = new SqlEnrollmentRecords(database);
const courses = new SqlCourseCatalog(database);
const progress = new SqlLearningProgress(database);

const requestEnrollment: RequestCourseEnrollment =
  new RequestCourseEnrollmentInteractor(
    records,
    courses,
    progress
  );

const httpHandler = new EnrollmentHttpHandler(requestEnrollment);
const cliAction = new EnrollmentCliAction(requestEnrollment);
```

Đây là **mã minh họa wiring**; các class adapter, kết nối database và import cụ thể được định nghĩa ở nơi triển khai thực. Composition root biết mọi implementation, nhưng domain/application chỉ biết những interface mà chúng sở hữu.

Lợi ích thực tế là: nếu chuyển từ SQL sang API học tập, bạn có thể thay `SqlLearningProgress` bằng adapter khác mà không sửa chữ ký `RequestCourseEnrollment.execute` hoặc logic tiên quyết. Nếu thêm giao diện mobile gọi HTTP API hiện có, application cũng không bị kéo vào phần giao thức riêng của mobile.

## 11. Input port và output boundary dành cho presenter

Ở ví dụ trên, interactor **trả một `RequestEnrollmentResult`**. Adapter HTTP/CLI tự ánh xạ kết quả cho kênh tương ứng. Đây là một cách làm đơn giản, phổ biến trong các ứng dụng dùng Promise và API đồng bộ theo request/response.

Một biến thể Clean Architecture khác dùng **presenter output boundary**: interactor không trả DTO kết quả trực tiếp cho controller, mà gọi một interface do phía trong xác định để presenter tạo view model. Ví dụ về *một thiết kế thay thế*:

```ts
// application/ports/enrollment-presenter.ts
export interface EnrollmentOutputBoundary {
  present(result: RequestEnrollmentResult): void | Promise<void>;
}

// Minh họa ý tưởng, không phải bản thay thế đầy đủ cho interactor ở trên.
class EnrollmentInteractorWithPresenter {
  constructor(
    private readonly output: EnrollmentOutputBoundary
  ) {}

  async report(result: RequestEnrollmentResult): Promise<void> {
    await this.output.present(result);
  }
}
```

Khi đó presenter HTTP hoặc UI ở tầng adapter hiện thực `EnrollmentOutputBoundary` và chuyển result thành view model. Interactor phụ thuộc vào **interface của presenter** ở phía application, không import class presenter cụ thể.

**Hai lựa chọn cần phân biệt rõ:**

1. **Return result:** input port trả `Promise<RequestEnrollmentResult>`; inbound adapter mapping kết quả.
2. **Output boundary/presenter:** input port có thể trả `Promise<void>` hoặc một receipt tối thiểu; interactor gửi result vào presenter port; presenter adapter chuẩn bị output.

Không cần sử dụng cả hai nếu chúng tạo hai nguồn dữ liệu kết quả gây trùng lặp. Chọn dựa trên nhu cầu kiểm soát trình bày, tính bất đồng bộ, cấu trúc UI và mức phức tạp hợp lý. **Input port vẫn là lối vào một khả năng ứng dụng trong cả hai cách.**

### 11.1. Không nhầm outbound gateway với presenter

Một port `EnrollmentRecords.registerIfAbsent` yêu cầu thế giới ngoài **lưu dữ liệu**. Một presenter output boundary yêu cầu thế giới ngoài **trình bày kết quả**. Cả hai được gọi từ phía trong qua interface, nhưng khác mục đích, vòng đời và ngữ nghĩa.

Nếu nhóm gọi cả hai là “OutputPort” mà không phân biệt, code review dễ nhầm repository với presenter. Đặt tên theo năng lực và nhóm sử dụng: `EnrollmentRecords`, `CourseCatalog`, `EnrollmentOutputBoundary`.

## 12. Kiểm thử input port ở ba cấp độ

### 12.1. Unit test use-case interactor

Mục tiêu là xác nhận **hành vi của khả năng ứng dụng**, không phải SQL query hoặc HTTP status. Các fake outbound ports giúp kích hoạt từng nhánh mà không chạy database.

```ts
// enrollment/application/request-course-enrollment-interactor.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { RequestCourseEnrollmentInteractor } from
  "./request-course-enrollment-interactor";
import {
  type EnrollmentRecords,
  type CourseCatalog,
  type LearningProgress
} from "./ports/enrollment-dependencies";

const command = {
  learnerId: "learner-7",
  courseId: "clean-architecture"
} as const;

test("đủ tiên quyết thì ghi danh đúng một lần", async () => {
  const calls: string[] = [];
  const records: EnrollmentRecords = {
    findExisting: async () => {
      calls.push("existing");
      return null;
    },
    registerIfAbsent: async (input) => {
      calls.push("register");
      assert.deepEqual(input, command);
      return { kind: "CREATED", enrollmentId: "enrollment-42" };
    }
  };
  const courses: CourseCatalog = {
    findForEnrollment: async (courseId) => {
      calls.push("course");
      return {
        courseId,
        openForEnrollment: true,
        requiredCourseIds: ["intro-programming"]
      };
    }
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => {
      calls.push("progress");
      return ["intro-programming"];
    }
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  const result = await port.execute(command);

  assert.deepEqual(result, {
    kind: "ENROLLED",
    enrollmentId: "enrollment-42"
  });
  assert.deepEqual(
    calls,
    ["existing", "course", "progress", "register"]
  );
});

test("đã ghi danh thì không đọc tiếp và không ghi lại", async () => {
  const records: EnrollmentRecords = {
    findExisting: async () => ({ enrollmentId: "enrollment-old" }),
    registerIfAbsent: async () => {
      throw new Error("Register must not run");
    }
  };
  const courses: CourseCatalog = {
    findForEnrollment: async () => {
      throw new Error("Course lookup must not run");
    }
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => {
      throw new Error("Progress lookup must not run");
    }
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  assert.deepEqual(await port.execute(command), {
    kind: "ALREADY_ENROLLED",
    enrollmentId: "enrollment-old"
  });
});
```

Test đầu xác minh thành công và các bước cần gọi. Test thứ hai xác minh tính lặp theo quy tắc đã chọn. Khi thay cách tối ưu I/O, không cần khăng khăng kiểm tra thứ tự của mọi lời gọi nếu thứ tự không ảnh hưởng kết quả; ở ví dụ này việc kiểm tra đã ghi danh trước là **một phần hành vi có chủ đích**.

### 12.2. Kiểm thử nhánh từ chối và race condition

```ts
test("thiếu tiên quyết thì không lưu", async () => {
  let writes = 0;
  const records: EnrollmentRecords = {
    findExisting: async () => null,
    registerIfAbsent: async () => {
      writes++;
      return { kind: "CREATED", enrollmentId: "unexpected" };
    }
  };
  const courses: CourseCatalog = {
    findForEnrollment: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: ["intro-programming", "data-structures"]
    })
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => ["intro-programming"]
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  assert.deepEqual(await port.execute(command), {
    kind: "MISSING_PREREQUISITES",
    missingCourseIds: ["data-structures"]
  });
  assert.equal(writes, 0);
});

test("ghi đồng thời gặp bản ghi đã tạo thì trả ALREADY_ENROLLED", async () => {
  const records: EnrollmentRecords = {
    findExisting: async () => null,
    // Một request khác đã đăng ký trước thời điểm ghi.
    registerIfAbsent: async () => ({
      kind: "ALREADY_EXISTS",
      enrollmentId: "enrollment-created-elsewhere"
    })
  };
  const courses: CourseCatalog = {
    findForEnrollment: async (courseId) => ({
      courseId,
      openForEnrollment: true,
      requiredCourseIds: []
    })
  };
  const progress: LearningProgress = {
    completedCourseIds: async () => []
  };

  const port = new RequestCourseEnrollmentInteractor(
    records, courses, progress
  );
  assert.deepEqual(await port.execute(command), {
    kind: "ALREADY_ENROLLED",
    enrollmentId: "enrollment-created-elsewhere"
  });
});
```

Fake test cuối cho thấy interactor **xử lý đúng kết quả** từ adapter khi có cuộc đua ghi. Nó **không chứng minh** SQL adapter thật có unique constraint hoặc transaction đúng; điều đó cần kiểm thử tích hợp.

### 12.3. Unit test inbound adapter bằng fake input port

Để test HTTP handler, ta có thể cung cấp một fake implement cùng interface ứng dụng:

```ts
// enrollment/adapters/http/enrollment-http-handler.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import {
  type RequestCourseEnrollment
} from "../../application/ports/request-course-enrollment";
import { EnrollmentHttpHandler } from "./enrollment-http-handler";

test("HTTP chỉ truyền danh tính đã xác thực tới input port", async () => {
  const fakePort: RequestCourseEnrollment = {
    execute: async (command) => {
      assert.deepEqual(command, {
        learnerId: "authenticated-learner",
        courseId: "clean-architecture"
      });
      return { kind: "ENROLLED", enrollmentId: "enrollment-42" };
    }
  };
  const handler = new EnrollmentHttpHandler(fakePort);
  const response = await handler.handle({
    principal: { learnerId: "authenticated-learner" },
    courseIdParam: "clean-architecture"
  });

  assert.deepEqual(response, {
    statusCode: 201,
    body: { enrollmentId: "enrollment-42" }
  });
});
```

Test này không cần database. Nó chứng minh adapter nhận được kết quả domain-neutral của input port, chuyển sang status/JSON đúng và truyền danh tính từ context đã được xác thực. Cần test riêng middleware xác thực thật và các trường hợp không có quyền.

### 12.4. Integration/contract test của output ports

Các cam kết quan trọng cần kiểm chứng tại tầng ngoài:

| Boundary | Cần xác nhận bằng test tích hợp |
| --- | --- |
| `CourseCatalog` | Không lộ row/DTO của ORM; `null` chỉ khi thật sự không có khóa |
| `LearningProgress` | Danh sách hoàn thành theo đúng ngữ nghĩa nghiệp vụ, không lẫn khóa đang học |
| `EnrollmentRecords.registerIfAbsent` | Hai request đồng thời chỉ tạo một ghi danh; cả hai nhận ID phù hợp |
| Transaction/outbox | Chỉ tạo event khi ghi danh mới được commit; rollback không để lại event giả |
| HTTP adapter và authentication middleware | Danh tính từ context thực sự được kiểm chứng; client không tự giả mạo ID |
| Retry/lỗi kết nối | Không trả `COURSE_NOT_FOUND` khi SQL/API timeout; kết quả chưa chắc chắn được xử lý đúng |

Input port giúp phân chia **cái cần test** giữa application và adapter. Không nên đánh đồng một unit test với fake repository với bằng chứng hệ thống đã chống race condition ngoài thực tế.

## 13. Hợp đồng input port phải nói rõ cả thành công lẫn thất bại

Một input port được thiết kế tốt không chỉ có danh sách tham số. Nó còn có **semantics**:

### 13.1. Kết quả nghiệp vụ dự kiến

`COURSE_CLOSED` và `MISSING_PREREQUISITES` là những từ chối **dự kiến** theo chính sách; chúng có thể nằm trong union kết quả. Tương tự, `ALREADY_ENROLLED` là tình huống lặp được định nghĩa rõ.

Một input port chỉ trả `boolean` khiến adapter phải đoán: `false` nghĩa là khóa không tồn tại, đóng ghi danh, thiếu tiên quyết hay database đang lỗi? Điều đó làm mất ý nghĩa và tạo coupling ngầm.

### 13.2. Vi phạm tiền điều kiện và dữ liệu không hợp lệ

Input từ web có thể sai định dạng, thiếu ID, dài quá mức cho phép hoặc chứa dữ liệu không được phép. Adapter cần kiểm tra ở biên giao thức; application cũng nên bảo vệ những tiền điều kiện quan trọng vì use case có thể được gọi qua các adapter khác.

Ở ví dụ, command có ID trống gây `InvalidEnrollmentCommandError`. Đó không phải là kết quả “học viên thiếu tiên quyết” và nên được ánh xạ phù hợp ở adapter. Nếu muốn hợp đồng ứng dụng không throw cho lỗi tiền điều kiện, có thể bổ sung một `INVALID_INPUT` vào result type, nhưng phải quyết định nhất quán, không vừa ném lỗi vừa trả kết quả không tương thích một cách ngẫu nhiên.

### 13.3. Lỗi kỹ thuật và kết quả chưa xác định

Khi SQL hoặc hệ thống học tập timeout, không được chuyển lỗi thành `COURSE_NOT_FOUND`. Một lỗi timeout ở bước ghi có thể xảy ra **sau khi cơ sở dữ liệu đã commit**. Nếu client gửi lại, tính duy nhất ở storage và cơ chế đối soát/receipt là cần thiết để trả kết quả hợp lý.

Sử dụng error hierarchy/result type phù hợp với dự án, nhưng bảo đảm người gọi phân biệt được:

- **Bị từ chối theo nghiệp vụ** vì điều kiện không thỏa.
- **Không thể xử lý hiện tại** do hạ tầng lỗi.
- **Chưa chắc thao tác đã cam kết hay chưa** vì mất phản hồi.

**Input port không tự tạo ra idempotency hoặc exactly-once.** Đây là trách nhiệm phải có hợp đồng và hiện thực ở storage/workflow tương ứng.

### 13.4. Quyền truy cập là chính sách ứng dụng, không chỉ là middleware

Inbound adapter xác thực caller và trích danh tính đáng tin. Use case phải bảo vệ những quy tắc ứng dụng về **ai được yêu cầu khả năng này cho đối tượng nào**. Với trường hợp người học tự ghi danh, adapter cung cấp `learnerId` của người đã đăng nhập; với yêu cầu quản trị viên ghi danh hộ, cần kiểm tra role/permission và đối tượng đích bằng một chính sách rõ ràng.

Đừng làm một input port tổng quát `execute(actorId, targetLearnerId, bypassRules)` chỉ để mọi nơi đều gọi được. Cờ `bypassRules` sẽ đưa quyền vượt chính sách vào caller và làm ranh giới khó kiểm toán. Một khả năng đặc quyền nên có hợp đồng và authorization được kiểm soát riêng.

## 14. Thiết kế input port đủ nhỏ nhưng không cực đoan

### 14.1. Một khả năng ứng dụng, không phải gateway bao mọi thứ

Thiết kế kém:

```ts
// Không khuyến khích:
interface ApplicationController {
  execute(action: string, payload: any): Promise<any>;
}
```

Nó đánh mất ngữ nghĩa của các hành động, điều kiện tiền đề, kiểu dữ liệu và các kết quả; khi thêm khả năng mới, mọi adapter có thể tự đoán tên action và cấu trúc payload.

Thiết kế tốt thường bộc lộ một mục tiêu rõ ràng như `RequestCourseEnrollment`, `CancelEnrollment`, `IssueCertificate` hoặc `RequestRefund`. Tuy nhiên, một interface có thể chứa nhiều phương thức **thực sự cùng một năng lực và cùng nhóm consumer** nếu điều đó giúp code cohesive. Không có quy định “mỗi interface đúng một method”.

### 14.2. Một input port không cần biết mọi hệ thống bên ngoài

Đừng đưa dữ liệu kiểu `DbTransaction`, `PaymentSdkClient` hoặc `HttpResponseWriter` làm tham số input để “đủ linh hoạt”. Những chi tiết này là hạ tầng hoặc trách nhiệm wiring. Nếu use case cần phát thông báo, nó nên phụ thuộc một output port mô tả năng lực thông báo hoặc ghi outbox, không nhận trực tiếp client SDK từ controller.

### 14.3. Không tạo hợp đồng theo tương lai suy đoán

Nếu hiện tại chỉ có một luồng ghi danh, input port nên diễn đạt đúng yêu cầu đã biết. Không cần tạo lớp kế thừa `BaseUseCase<In, Out>` với 20 hook cấu hình, strategy cho mọi loại xác thực và factory cho các database chưa có.

Khi xuất hiện nhu cầu khác thực sự, tái cấu trúc hợp đồng có kiểm soát. Mục tiêu là **ổn định trước các thay đổi ngoài miền**, không phải tiên đoán mọi tính năng tương lai.

## 15. Khi thay đổi UI, hạ tầng hoặc chính sách, phần nào phải sửa?

| Thay đổi | Thành phần thường bị ảnh hưởng | Input port có cần đổi không? |
| --- | --- | --- |
| Chuyển Express sang Fastify | HTTP adapter, bootstrap | Không, nếu khả năng và kết quả ứng dụng giữ nguyên |
| Thêm CLI cho cùng nghiệp vụ | CLI adapter, wiring | Không |
| Đổi SQL sang một API dữ liệu | Outbound adapter, integration test | Không, nếu semantics đọc/ghi không đổi |
| Đổi JSON response từ `snake_case` sang `camelCase` | Presenter/HTTP adapter | Không |
| Thay chính sách yêu cầu thêm một chứng chỉ tiên quyết | Domain policy và use case nếu cần dữ liệu mới | Có thể không, nếu input/output vẫn đủ diễn đạt |
| Bổ sung trạng thái `WAITLISTED` cho khóa hết chỗ | Domain, workflow, output contract, adapters | Có thể cần thêm variant kết quả có ý nghĩa |
| Cho quản trị viên đăng ký thay học viên | Authorization/use case và có thể input port riêng | Có thể cần hợp đồng mới; tránh cờ bỏ qua policy |
| Trả trạng thái `PENDING_APPROVAL` thay vì ghi danh ngay | Workflow/application và result type | Có thể cần thay semantics của contract |

Không nên cố giữ nguyên interface bằng mọi giá. **Thay đổi nghiệp vụ thật sự** có thể chính đáng làm thay đổi input port. Điều cần tránh là thay đổi chi tiết SQL/HTTP/SDK kéo theo chỉnh sửa contract nghiệp vụ không cần thiết.

### 15.1. Versioning và khả năng tương thích

Nếu input port được các module khác sử dụng như một public API nội bộ, hãy coi thay đổi chữ ký là thay đổi hợp đồng: thêm một trường bắt buộc, đổi ngữ nghĩa `ENROLLED` hoặc xóa một variant có thể làm caller hỏng. Dùng type checking, contract test, versioning của module hoặc giai đoạn tương thích nếu có nhiều consumer.

Không tự động gắn version vào mọi interface chỉ vì API HTTP có `/v1`. Quyết định versioning phụ thuộc số lượng consumer, cách triển khai và quy trình thay đổi của dự án.

## 16. Các anti-pattern cần tránh

| Biểu hiện | Tại sao có vấn đề? | Cách khắc phục |
| --- | --- | --- |
| Input port nhận `Express.Request` | Application lệ thuộc web framework | Ánh xạ ở HTTP adapter sang command ứng dụng |
| Input port trả `Prisma.Enrollment` | Lộ schema và kiểu ORM | Trả result/response model có ngữ nghĩa |
| Controller chạy SQL và tính chính sách | Lặp nghiệp vụ ở các kênh; khó test | Gọi interactor qua input port |
| Interactor tự `new SqlRepository` | Đảo ngược Dependency Rule | Inject output port, wiring ở composition root |
| Mỗi route tạo use case khác nhau dù cùng khả năng | Sao chép logic, thay đổi nhiều nơi | Dùng chung input port khi semantics giống nhau |
| Một `ApplicationGateway.execute(any)` cho mọi nghiệp vụ | Mất type safety và ý nghĩa khả năng | Định nghĩa các hợp đồng theo hành động cụ thể |
| Input port có tham số `skipChecks = true` | Caller có thể vượt chính sách nghiệp vụ | Tách khả năng đặc quyền và authorization |
| Biến lỗi hạ tầng thành `COURSE_NOT_FOUND` | Che sự cố và trả sai kết quả | Phân biệt lỗi kỹ thuật với kết quả nghiệp vụ |
| Coi kiểm tra trùng trước khi ghi là đủ | Hai request đồng thời vẫn có thể ghi trùng | Bảo đảm uniqueness/atomicity tại điểm ghi |
| Coi `ENROLLED` là email đã gửi | Đánh đồng commit với tác vụ ngoài | Quy định semantics, dùng outbox nếu cần |
| Tạo `IUseCase` cho mọi hàm không có lý do | Gia tăng abstraction mà không giảm coupling | Interface tường minh khi có giá trị rõ |
| Test chỉ mock HTTP hoặc ORM | Không kiểm được hành vi use case độc lập | Fake input/output ports, unit + integration test đúng lớp |

## 17. Bài tập: thiết kế input port cho yêu cầu cấp chứng chỉ

Một hệ thống đào tạo cho phép học viên yêu cầu phát hành chứng chỉ sau khi hoàn tất khóa học. Yêu cầu:

- Chỉ học viên đã xác thực mới được yêu cầu chứng chỉ cho chính mình.
- Phải hoàn thành khóa học theo quy tắc chương trình và chưa có chứng chỉ đã phát hành.
- Nếu đã có chứng chỉ, trả tham chiếu tới chứng chỉ đó.
- Khi hợp lệ, hệ thống **ghi nhận yêu cầu phát hành** để worker dựng PDF và lưu vào object storage.
- API không được trả `ISSUED` khi mới xếp yêu cầu vào hàng đợi; phải phân biệt `ACCEPTED_FOR_PROCESSING` và `ISSUED`.
- REST API và tác vụ CLI được ủy quyền cần gọi cùng khả năng.
- Nếu lưu yêu cầu thành công nhưng phản hồi bị mất, retry không được tạo nhiều yêu cầu trùng ngoài ý muốn.

**Nhiệm vụ:**

1. Đặt tên input port theo khả năng ứng dụng, xác định command và các kết quả có nghĩa.
2. Liệt kê outbound ports cần dùng: đọc kết quả hoàn tất, đọc chứng chỉ đã có, ghi nhận yêu cầu phát hành.
3. Đề xuất interactor thực hiện đúng thứ tự, chỉ gọi domain policy khi cần.
4. Chỉ ra HTTP adapter lấy `learnerId` từ đâu và ánh xạ `ACCEPTED_FOR_PROCESSING` thành phản hồi gì.
5. Xác định ranh giới transaction/idempotency của yêu cầu phát hành và tác dụng phụ dựng PDF.
6. Viết hai unit test interactor và một contract test cho storage adapter.

### 17.1. Hướng giải tham khảo

Một input port có thể viết:

```ts
export type RequestCertificateCommand = Readonly<{
  learnerId: string;     // từ danh tính đã xác thực
  courseId: string;
}>;

export type RequestCertificateResult =
  | Readonly<{
      kind: "ACCEPTED_FOR_PROCESSING";
      requestId: string;
    }>
  | Readonly<{
      kind: "ALREADY_ISSUED";
      certificateId: string;
    }>
  | Readonly<{ kind: "NOT_ELIGIBLE" }>
  | Readonly<{ kind: "COURSE_NOT_FOUND" }>;

export interface RequestCertificate {
  execute(command: RequestCertificateCommand):
    Promise<RequestCertificateResult>;
}
```

Interactor có thể dùng `CourseCompletionReader`, `CertificateCatalog` và `CertificateIssuanceRequests`. Nó kiểm tra bản ghi chứng chỉ hiện có trước, kiểm tra điều kiện đã hoàn thành rồi gọi một phương thức **ghi yêu cầu nếu chưa tồn tại**. Nếu hai request đồng thời yêu cầu cùng chứng chỉ, adapter phải bảo đảm duy nhất theo khóa nghiệp vụ và trả cùng một receipt hoặc trạng thái phù hợp; không chỉ dùng bước đọc trước để chống trùng.

**Phân biệt những trạng thái quan trọng:**

- `ACCEPTED_FOR_PROCESSING` chỉ có nghĩa yêu cầu đã được ghi bền vững và chờ xử lý theo cam kết; chưa có PDF.
- `ALREADY_ISSUED` chỉ xuất hiện khi đã có chứng chỉ hoàn tất thực sự.
- Nếu có yêu cầu đang xử lý từ trước, hợp đồng có thể cần thêm `ALREADY_PENDING` kèm request ID, hoặc quy định `ACCEPTED_FOR_PROCESSING` trả lại ID cũ. Đây là lựa chọn phải làm rõ với sản phẩm.
- Nếu worker PDF thất bại, tiến trình cần trạng thái thất bại/retry/đối soát, không được để input port báo thành công phát hành vĩnh viễn.

HTTP adapter có thể trả 202 Accepted cho `ACCEPTED_FOR_PROCESSING`, 200 OK cho `ALREADY_ISSUED`, và từ chối phù hợp cho trường hợp chưa đủ điều kiện. CLI adapter có thể in “Đã ghi nhận yêu cầu; mã theo dõi: ...” mà không phải dùng HTTP. Các số status chỉ là biểu diễn giao thức, không phải dữ liệu của input port.

**Gợi ý test:** học viên chưa đủ điều kiện không gọi ghi yêu cầu; đã có chứng chỉ thì trả tham chiếu và không tạo yêu cầu mới; hai lệnh đồng thời qua storage adapter chỉ tạo một request có trạng thái hợp lệ; sự kiện xử lý phát hành chỉ được ghi sau khi commit. Unit test fake port không thay cho test transaction trong database.

## 18. Quy trình review input port trước khi chốt

Hãy đi từ nhu cầu đến mã nguồn theo thứ tự:

1. **Xác định tác nhân và khả năng:** “Ai đang yêu cầu ứng dụng làm gì?” chứ không phải “Route có method nào?”.
2. **Xác định giới hạn tin cậy:** danh tính caller, quyền thao tác, dữ liệu nào do người dùng khai báo và dữ liệu nào từ nguồn có thẩm quyền.
3. **Xác định command/query:** trường nào thực sự cần cho use case, có cần chuyển đổi/chuẩn hóa tại biên không?
4. **Xác định result:** những trạng thái nghiệp vụ nào caller phải phân biệt để hành động tiếp?
5. **Xác định domain policy:** bất biến thuộc entity/aggregate hay quy tắc liên khái niệm nào không có chủ sở hữu tự nhiên?
6. **Xác định outbound dependencies:** cần đọc/ghi gì, port nào che hệ thống ngoài và cam kết của chúng là gì?
7. **Thiết kế interactor:** luồng điều phối có đọc như một kịch bản nghiệp vụ, không chứa SQL/HTTP hoặc copy lại policy không?
8. **Tạo inbound adapters:** HTTP/CLI/event có cùng gọi hợp đồng và ánh xạ kết quả theo từng giao thức không?
9. **Lắp ghép ở composition root:** interactor có được inject các output ports và adapter có phụ thuộc vào input port đúng hướng không?
10. **Kiểm thử có tầng:** fake output ports kiểm use case, fake input port kiểm controller, integration/contract test kiểm adapter thật.
11. **Rà soát concurrency/idempotency:** lời hứa “đã tạo” hay “đã phát hành” có được bảo đảm tại điểm commit và khi retry không?
12. **Rà soát độ cần thiết:** interface đã giải quyết ranh giới có thật hay chỉ tăng số lớp để khớp mẫu?

## 19. Kết luận

**Input port là hợp đồng công khai một khả năng của tầng application.** Nó cho phép những tác nhân ở vòng ngoài — HTTP controller, CLI, event consumer hoặc adapter giao diện khác — yêu cầu use-case interactor thực hiện hành vi qua command/query và nhận kết quả có ý nghĩa nghiệp vụ. Hợp đồng thuộc về ứng dụng, không chứa HTTP request, ORM entity, database driver hay SDK response.

Interactor hiện thực input port, phối hợp domain policy và các output ports cần thiết để đọc/ghi dữ liệu. Outbound adapters hiện thực các port đó, còn composition root lắp implementation cụ thể. **Dependency Rule được giữ vì source code của cơ chế bên ngoài phụ thuộc vào hợp đồng của phía trong**, không phải vì mọi dự án có đủ bốn thư mục hoặc mọi use case đều có một interface trống.

Một input port tốt phải đủ nhỏ và đủ rõ: nó biểu diễn đúng khả năng người dùng cần, phân biệt kết quả thành công/từ chối/lệnh lặp, không giấu lỗi hạ tầng thành kết quả nghiệp vụ và có cam kết hợp lý về tính nhất quán khi ghi. Số phương thức hoặc số lớp ít hơn không tự làm kiến trúc tốt; **tính độc lập của chính sách và khả năng thay đổi, kiểm thử** mới là mục tiêu.

Khi review, hãy tự hỏi: **“Nếu thay toàn bộ HTTP framework và database nhưng vẫn giữ nguyên khả năng ghi danh, tôi có thể giữ nguyên input port, interactor và domain policy hay không?”** Nếu có, ranh giới này đang thực sự bảo vệ ứng dụng khỏi những chi tiết bên ngoài.
