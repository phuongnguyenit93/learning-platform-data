# Biểu diễn lệnh và truy vấn; áp dụng CQRS khi lợi ích đủ rõ

## 1. Mục tiêu: tách ý định thay đổi trạng thái khỏi nhu cầu đọc dữ liệu

Trong một nền tảng học tập, học viên có thể **đăng ký khóa học**, **hủy đăng ký**, **xem trạng thái đăng ký** và **xem danh sách khóa học đã tham gia**. Những thao tác này đều có thể được đưa qua HTTP API, nhưng không có cùng mục đích:

- **Lệnh (command)** thể hiện ý định yêu cầu hệ thống thực hiện một thay đổi nghiệp vụ: đăng ký, hủy, cập nhật trạng thái. Nó có thể thành công, bị từ chối do quy tắc nghiệp vụ hoặc thất bại do hạ tầng.
- **Truy vấn (query)** yêu cầu thông tin và không được chủ ý làm thay đổi trạng thái nghiệp vụ mà nó truy vấn: xem một lượt đăng ký, tìm các khóa đang tham gia, xem tiến độ.

Phân biệt hai loại thao tác giúp thiết kế **use case**, input/output boundary, port và kiểm thử rõ ràng. Tuy nhiên, từ việc phân biệt lệnh với truy vấn đến quyết định triển khai **CQRS (Command Query Responsibility Segregation)** là một bước nữa, cần lý do cụ thể.

Bài học thuộc chương **Use case** của module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Trọng tâm module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc, từ đó tái cấu trúc hệ thống dễ thay đổi hơn.

Sau bài này, bạn sẽ có thể:

1. Biểu diễn command và query bằng hợp đồng dữ liệu có ý nghĩa nghiệp vụ.
2. Phân biệt nguyên tắc **CQS** ở mức thao tác với mẫu kiến trúc **CQRS** ở mức mô hình đọc/ghi.
3. Thiết kế command handler bảo vệ bất biến và query handler trả read DTO đúng mục đích.
4. Bắt đầu từ mô hình dùng chung đơn giản, rồi tiến tới CQRS logic hoặc CQRS có read store riêng khi cần.
5. Cân nhắc tính nhất quán, idempotency, phân quyền, outbox, độ trễ và chi phí vận hành.
6. Kiểm thử cả hành vi use case lẫn ranh giới phụ thuộc và giao dịch thực.

> **Nguyên tắc chọn thiết kế:** Phân biệt command/query là một cách làm rõ trách nhiệm hữu ích ngay từ đầu. **Tách database, event bus và microservice không phải điều kiện bắt buộc của CQRS** — và cũng không nên là điểm khởi đầu mặc định.

## 2. Làm rõ thuật ngữ: CQS, CQRS và Clean Architecture

### 2.1. CQS: phân biệt hành vi thay đổi và hành vi quan sát

**Command–Query Separation (CQS)** là nguyên tắc thiết kế thao tác: một thao tác nên có mục đích chính là **thay đổi trạng thái** hoặc **trả thông tin**, tránh trộn cả hai theo cách gây bất ngờ cho người gọi.

Ví dụ:

```ts
interface CourseEnrollment {
  // Command: làm thay đổi trạng thái.
  cancel(): void;

  // Query: chỉ quan sát trạng thái.
  getStatus(): "ACTIVE" | "CANCELLED";
}
```

Ngược lại, một phương thức tên `getEnrollmentStatus()` mà tự động tạo enrollment, gia hạn đăng ký hoặc tăng lượt tham gia là hành vi đáng ngờ: caller nghĩ rằng mình **đang đọc**.

CQS ở dạng nghiêm ngặt đôi khi được diễn giải là command không trả dữ liệu, query không gây side effect. Nhưng trong ứng dụng thực tế, một command handler thường trả **mã định danh, trạng thái tiếp nhận hoặc kết quả nghiệp vụ** để người gọi biết thao tác ra sao. Điều đó **không tự phủ nhận giá trị** của việc tách mục đích command/query. Quan trọng là không dùng command như một truy vấn tùy tiện và không để query âm thầm sửa chính sách nghiệp vụ.

Ghi log/metrics quan sát cho query là một side effect kỹ thuật phổ biến; nó khác với việc query cố tình thay đổi entity. Nếu có yêu cầu **audit truy cập có tính pháp lý**, cần xác định trách nhiệm và bảo đảm riêng, chứ không mượn GET để bí mật thực hiện nghiệp vụ.

### 2.2. CQRS: tách trách nhiệm mô hình ghi và mô hình đọc

**Command Query Responsibility Segregation (CQRS)** là một mẫu kiến trúc phân tách cách xử lý **ghi/thay đổi trạng thái** và **đọc/trình bày dữ liệu**. Hai phía có thể:

- Dùng **các handler/DTO khác nhau nhưng chung database**.
- Dùng **write model domain giàu bất biến** và một **read projection** tối ưu truy vấn, vẫn trên cùng database.
- Dùng **write store và read store riêng** được đồng bộ qua sự kiện, thường có độ trễ.

Không phải mọi hệ thống có `CreateCourse()` và `GetCourse()` là một triển khai CQRS phức tạp. Điểm có ý nghĩa của CQRS là **hai phía được phép có mô hình và chiến lược tối ưu khác nhau** thay vì buộc một mô hình phục vụ mọi thao tác.

### 2.3. CQRS khác các khái niệm gần nó

| Khái niệm | Điều nó giải quyết | Không mặc định yêu cầu |
| --- | --- | --- |
| **CQS** | Làm rõ thao tác quan sát và thao tác thay đổi | Database hoặc service riêng |
| **CQRS** | Tách trách nhiệm/mô hình đọc và ghi | Event sourcing, message broker, microservices |
| **Event sourcing** | Lưu chuỗi sự kiện làm nguồn sự thật để dựng lại trạng thái | Mọi ứng dụng CQRS phải dùng nó |
| **Outbox pattern** | Phát sự kiện đáng tin cậy cùng một transaction với thay đổi dữ liệu | Mọi truy vấn phải bất đồng bộ |
| **Event-driven architecture** | Các thành phần phản ứng với sự kiện | Read model luôn phải nằm DB khác |
| **Clean Architecture** | Kiểm soát chiều phụ thuộc mã nguồn và bảo vệ chính sách | Tách command/query thành hai deployable |

**CQRS và Event Sourcing có thể phối hợp nhưng độc lập.** Hệ thống CQRS có thể ghi trạng thái hiện tại vào bảng SQL thông thường. Ngược lại, hệ thống event-sourced có thể phục vụ một số truy vấn bằng mô hình đọc tích hợp mà không nhất thiết tách thành service vật lý.

### 2.4. Command/query là ý định, không chỉ là HTTP verb

`POST /enrollments` thường kích hoạt command; `GET /my-enrollments` thường kích hoạt query. Nhưng phân loại **không dựa hoàn toàn** vào `POST` hay `GET`:

- GraphQL có query/mutation nhưng mỗi mutation vẫn phải được thiết kế như ý định nghiệp vụ.
- Message consumer có thể xử lý `RegisterLearner` command mà không đi qua HTTP.
- Một HTTP POST có thể chỉ dùng để tìm kiếm phức tạp vì payload lọc dài; về nghiệp vụ nó vẫn là **query**.
- Một GET không được âm thầm kích hoạt `MarkCourseCompleted` chỉ vì người dùng mở trang.

Trong thiết kế HTTP, GET phải được giữ **safe** theo ý nghĩa giao thức: không được chủ đích làm thay đổi trạng thái mà người dùng có trách nhiệm về nó. Đánh dấu “đã xem”, ghi nhận hoàn thành, tăng số lượt tải có ý nghĩa nghiệp vụ nên có command rõ, không giấu bên trong query.

## 3. Bối cảnh ví dụ: đăng ký và xem tình trạng khóa học

Một nền tảng cung cấp các mục tiêu:

| Mã use case | Mục tiêu của actor | Loại thao tác |
| --- | --- | --- |
| **UC-01 RegisterForCourse** | Học viên yêu cầu đăng ký một khóa đang nhận và còn chỗ | **Command** |
| **UC-02 CancelEnrollment** | Học viên hủy lượt đăng ký đang có trước giờ bắt đầu | **Command** |
| **UC-03 GetMyEnrollment** | Học viên xem một lượt đăng ký của chính mình | **Query** |
| **UC-04 ListMyEnrollments** | Học viên xem danh sách lượt đăng ký, có lọc trạng thái | **Query** |

Các quy tắc **giả định cho bài học**, không phải quy tắc của mọi nền tảng:

1. Một khóa có `published`, `registrationOpen`, `startsAt` và `capacity`.
2. Học viên chỉ được đăng ký khi khóa đã xuất bản, đang mở và `now < startsAt`.
3. Số lượt đăng ký `ACTIVE` của khóa không vượt `capacity`.
4. Học viên đang có enrollment `ACTIVE` cho cùng khóa thì kết quả là `already_registered`, không tạo lượt thứ hai.
5. Học viên được hủy enrollment của mình khi nó `ACTIVE` và chưa đến `startsAt`.
6. Query chỉ hiển thị dữ liệu mà principal đã xác thực có quyền đọc.
7. Đăng ký và hủy phải bảo vệ bất biến khi nhiều yêu cầu đồng thời.

Bài chưa xử lý thanh toán, ưu đãi, thông báo email hoặc hàng chờ. Những quy trình đó có thể tạo command/use case và port khác **khi có yêu cầu rõ ràng**.

### 3.1. Hai góc nhìn lên cùng một enrollment

**Góc ghi (write model):** domain cần biết identity, trạng thái và các quy tắc chuyển trạng thái; use case phải đảm bảo không vượt capacity.

**Góc đọc (read model):** giao diện muốn thấy mã lượt đăng ký, tên khóa, trạng thái, thời điểm đăng ký và có thể trang tiếp theo. Nó không cần một entity với `cancel()`, connection handle hay metadata ORM để hiển thị danh sách.

```mermaid
flowchart LR
    Actor["Học viên"]
    Register["RegisterForCourse Command"]
    Cancel["CancelEnrollment Command"]
    Writer["Write side: domain + transaction port"]
    ReadOne["GetMyEnrollment Query"]
    ReadMany["ListMyEnrollments Query"]
    Reader["Read side: projection/DTO"]
    Db[("Database dùng chung")]

    Actor --> Register --> Writer
    Actor --> Cancel --> Writer
    Writer --> Db
    Actor --> ReadOne --> Reader
    Actor --> ReadMany --> Reader
    Reader --> Db
```

Sơ đồ minh họa **hai luồng sử dụng** có thể chạy trong cùng ứng dụng và dùng chung DB. Mũi tên là luồng tương tác/runtime, **không phải quan hệ import mã nguồn**.

## 4. Đặt tên và biểu diễn Command

Một command nên thể hiện **ý định nghiệp vụ** và đủ ngữ cảnh được xác thực, thay vì yêu cầu gọi thao tác CRUD quá tổng quát.

Ví dụ tốt:

- `RegisterForCourse`, `CancelEnrollment`, `ApproveCoursePublication`.
- `ChangeLearnerEmail` nếu có invariant đổi email, xác minh địa chỉ và audit.

Ví dụ dễ làm mờ chính sách:

- `SaveRecord`, `PatchEntity`, `UpdateTable`.
- `ExecuteSQL` hoặc `SetStatus("ACTIVE")` cho bất cứ người gọi nào.

### 4.1. Hợp đồng Command ở application

```ts
// src/application/commands/RegisterForCourse.ts
export type RegisterForCourseCommand = Readonly<{
  learnerId: string;   // Từ principal đã xác thực
  courseId: string;    // Từ tham số đầu vào đã validate
}>;

export type RegisterForCourseResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>;

export interface RegisterForCourseInputPort {
  execute(command: RegisterForCourseCommand):
    Promise<RegisterForCourseResult>;
}
```

Hợp đồng không chứa `HttpRequest`, `PrismaClient`, `Express.Response` hoặc câu SQL. Kết quả của command là **outcome có ý nghĩa nghiệp vụ**, không phải toàn bộ một màn hình dữ liệu.

Nếu xảy ra timeout, mất kết nối DB hoặc commit thất bại, use case không nên giả vờ trả `course_full`. Lỗi kỹ thuật cần một **hợp đồng lỗi riêng** (exception chuẩn hóa, result dạng error phù hợp) để adapter vào quyết định phản hồi.

### 4.2. Tại sao command có thể trả enrollmentId?

Trong hệ thống thực tế, client cần biết đối tượng vừa được tạo để điều hướng và thực hiện query tiếp theo. Trả `enrollmentId` hoặc `kind` là phản hồi của thao tác ghi, không biến command thành query có mục đích tìm kiếm tùy ý.

Khi command được xếp hàng bất đồng bộ, có thể trả `accepted` với `commandId` hoặc receipt ID; **được tiếp nhận** khác với **đã ghi thành công**. API phải phân biệt hai trạng thái này thay vì trả `created` ngay khi chỉ enqueue.

### 4.3. Command hợp lệ không đồng nghĩa mọi thuộc tính client là tin cậy

Hãy phân biệt:

```json
{
  "course_id": "clean-101"
}
```

và command:

```ts
const command: RegisterForCourseCommand = {
  learnerId: principal.subject,
  courseId: parsedBody.course_id
};
```

`principal.subject` do inbound adapter lấy từ phiên/token **đã xác thực**; không được nhận `learnerId` do client tùy ý khai báo để đăng ký hộ người khác.

Phía application vẫn cần kiểm tra authorization phù hợp với use case. Việc controller đã parse body không có nghĩa mọi giá trị nghiệp vụ hợp lệ; domain/use case chịu trách nhiệm những luật như trạng thái khóa, sức chứa và trùng enrollment.

## 5. Đặt tên và biểu diễn Query

Một query nên nêu **thông tin cần xem** và **phạm vi người được xem**, không buộc caller biết cấu trúc bảng.

Ví dụ:

- `GetMyEnrollment` theo ID, có kiểm tra owner.
- `ListMyEnrollments` theo trạng thái với pagination.
- `SearchPublishedCourses` với tiêu chí tìm kiếm.

Không nên có query tên `GetAndActivateEnrollment` hoặc `FindAndIncrementSeats`, vì chúng trộn quan sát và ghi.

### 5.1. Query contract và read DTO tối giản

```ts
// src/application/queries/GetMyEnrollment.ts
export type GetMyEnrollmentQuery = Readonly<{
  viewerLearnerId: string;  // Từ principal đã xác thực
  enrollmentId: string;
}>;

// DTO phục vụ hiển thị, không phải ORM entity hay domain aggregate.
export type MyEnrollmentView = Readonly<{
  enrollmentId: string;
  courseId: string;
  courseTitle: string;
  status: "ACTIVE" | "CANCELLED";
  registeredAtIso: string;
}>;

export interface EnrollmentReadStore {
  findForLearner(
    enrollmentId: string,
    viewerLearnerId: string
  ): Promise<MyEnrollmentView | null>;
}

export interface GetMyEnrollmentInputPort {
  execute(query: GetMyEnrollmentQuery):
    Promise<MyEnrollmentView | null>;
}

export class GetMyEnrollment implements GetMyEnrollmentInputPort {
  constructor(private readonly reader: EnrollmentReadStore) {}

  async execute(
    query: GetMyEnrollmentQuery
  ): Promise<MyEnrollmentView | null> {
    if (!query.viewerLearnerId.trim() || !query.enrollmentId.trim()) {
      throw new Error("INVALID_QUERY");
    }

    return this.reader.findForLearner(
      query.enrollmentId,
      query.viewerLearnerId
    );
  }
}
```

Điểm quan trọng: `viewerLearnerId` đại diện danh tính **đã được xác thực**. Query read store phải lọc theo cả `enrollmentId` và `viewerLearnerId` (hoặc một chính sách authorization tương đương) để không trả dữ liệu người khác. Ví dụ chọn trả `null` cho cả bản ghi không tồn tại và bản ghi không được phép xem; điều này giúp tránh làm lộ sự tồn tại của enrollment. Hệ thống cần xác định và thống nhất chính sách này.

Read DTO không bắt buộc đi qua domain entity nếu chỉ là phép chiếu dữ liệu để trình bày. Chính sách domain vẫn được bảo vệ tại **write side**; read side không được dùng shortcut này để bí mật thực hiện thay đổi trạng thái.

### 5.2. Query danh sách có lọc và pagination

```ts
// src/application/queries/ListMyEnrollments.ts
import type { MyEnrollmentView } from "./GetMyEnrollment";

export type EnrollmentFilter = "ALL" | "ACTIVE" | "CANCELLED";

export type ListMyEnrollmentsQuery = Readonly<{
  viewerLearnerId: string;
  status: EnrollmentFilter;
  pageSize: number;            // Ví dụ giới hạn 1..50
  afterId?: string;            // Cursor đã validate
}>;

export type EnrollmentPage = Readonly<{
  items: ReadonlyArray<MyEnrollmentView>;
  nextCursor: string | null;
}>;

export interface EnrollmentListReader {
  listForLearner(query: ListMyEnrollmentsQuery):
    Promise<EnrollmentPage>;
}

export class ListMyEnrollments {
  constructor(private readonly reader: EnrollmentListReader) {}

  async execute(query: ListMyEnrollmentsQuery): Promise<EnrollmentPage> {
    if (!query.viewerLearnerId.trim() ||
        !Number.isSafeInteger(query.pageSize) ||
        query.pageSize < 1 || query.pageSize > 50 ||
        !["ALL", "ACTIVE", "CANCELLED"].includes(query.status)) {
      throw new Error("INVALID_QUERY");
    }
    return this.reader.listForLearner(query);
  }
}
```

**Pagination không chỉ là truyền một con số offset.** Nếu dữ liệu có thể được thêm/xóa trong lúc người dùng chuyển trang, dùng cursor với thứ tự ổn định có thể phù hợp hơn. Một cursor chỉ chứa ID được minh họa ở đây; production cần định nghĩa thứ tự (ví dụ `registeredAt DESC, enrollmentId DESC`), encoding/validation cursor, ràng buộc scope và quy tắc xử lý thay đổi giữa các trang.

Query cần có **giới hạn page size** để không vô tình tải hàng triệu bản ghi, và luôn lọc theo quyền truy cập trước khi trả dữ liệu.

## 6. Mô hình tối giản: tách use case mà chưa tách database

Khi ứng dụng nhỏ, việc có command/query riêng **không buộc** phải thêm hai hệ lưu trữ, hai service hoặc message broker.

Một cấu trúc mã có thể bắt đầu như sau:

```text
src/
├── domain/
│   └── EnrollmentPolicy.ts
├── application/
│   ├── commands/
│   │   └── RegisterForCourse.ts
│   ├── queries/
│   │   ├── GetMyEnrollment.ts
│   │   └── ListMyEnrollments.ts
│   └── ports/
│       └── RegistrationUnitOfWork.ts
├── adapters/
│   ├── http/
│   │   └── enrollmentsRoutes.ts
│   └── postgres/
│       ├── PostgresRegistrationUnitOfWork.ts
│       └── PostgresEnrollmentReader.ts
└── bootstrap/
    └── main.ts
```

Nhìn vào **Dependency Rule**:

```mermaid
flowchart TB
    Domain["Domain: EnrollmentPolicy"]
    Write["Application: RegisterForCourse + write port"]
    Read["Application: GetMyEnrollment/ListMyEnrollments + read ports"]
    Inbound["HTTP adapters"]
    DbWrite["Postgres write adapter"]
    DbRead["Postgres read adapter"]
    Root["Composition root"]

    Write --> Domain
    Inbound --> Write
    Inbound --> Read
    DbWrite --> Write
    DbWrite --> Domain
    DbRead --> Read
    Root --> Inbound
    Root --> Write
    Root --> Read
    Root --> DbWrite
    Root --> DbRead
```

Mũi tên biểu diễn **phụ thuộc mã nguồn**. Read adapter và write adapter có thể cùng dùng một connection pool/database. Read side không cần import các entity nếu query chỉ dùng projection trung lập; write adapter có thể cần domain model để map và lưu.

**Không bắt buộc hai package/domain khác nhau** chỉ vì có hai handler. Phân tách ở mức trách nhiệm là đủ cho giai đoạn đầu.

## 7. Write side: dùng policy, transaction và port

### 7.1. Domain policy kiểm tra điều kiện nghiệp vụ

```ts
// src/domain/EnrollmentPolicy.ts
export type RegistrationFacts = Readonly<{
  existingActiveId: string | null;
  coursePublished: boolean;
  registrationOpen: boolean;
  nowMs: number;
  courseStartsAtMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>
  | Readonly<{ kind: "allowed" }>;

export class EnrollmentPolicy {
  decide(facts: RegistrationFacts): RegistrationDecision {
    // Nếu đã đăng ký, retry không chiếm thêm chỗ.
    if (facts.existingActiveId) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveId
      };
    }

    if (!Number.isSafeInteger(facts.nowMs) ||
        !Number.isSafeInteger(facts.courseStartsAtMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      // Dữ liệu bất hợp lệ là lỗi, không phải một từ chối nghiệp vụ.
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (!facts.coursePublished || !facts.registrationOpen ||
        facts.nowMs >= facts.courseStartsAtMs) {
      return { kind: "course_unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "course_full" };
    }

    return { kind: "allowed" };
  }
}
```

Chính sách trả kết quả thuần dựa trên dữ kiện, **không truy vấn PostgreSQL**. Trong triển khai thực, dữ kiện đồng hồ/snapshot cần được kiểm tra tính hợp lệ ngay cả khi có enrollment đã ACTIVE; ví dụ đặt nhánh retry trước kiểm tra capacity vì nghiệp vụ mong muốn không từ chối yêu cầu lặp. Nếu dữ liệu DB hỏng, adapter và hệ thống quan sát phải vẫn có cơ chế phát hiện, không coi policy là bộ kiểm tra duy nhất.

### 7.2. Output port cho phạm vi giao dịch nhất quán

Với khóa có `capacity = 1`, hai học viên gửi command đồng thời sẽ cùng quan sát `activeCount = 0` nếu đọc không bảo vệ rồi cùng INSERT. Vì vậy, phần kiểm tra đủ chỗ và ghi enrollment phải nằm trong **một ranh giới nhất quán**.

```ts
// src/application/ports/RegistrationUnitOfWork.ts
import type { RegistrationFacts } from "../../domain/EnrollmentPolicy";

export interface RegistrationSession {
  loadFacts(
    learnerId: string,
    courseId: string,
    nowMs: number
  ): Promise<RegistrationFacts | null>;

  createActiveEnrollment(input: {
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtMs: number;
  }): Promise<void>;
}

export interface RegistrationUnitOfWork {
  withCourseLock<T>(
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowMs(): number;
}

export interface EnrollmentIdSource {
  next(): string;
}
```

Hợp đồng `withCourseLock` yêu cầu adapter:

- Khóa hoặc đồng bộ chính xác **phạm vi khóa học** trong transaction, trước khi đọc số đăng ký.
- Giữ điều kiện nhất quán đến commit; nếu lỗi commit, Promise reject thay vì trả thành công.
- Bảo đảm các đường ghi liên quan đến `capacity`, `registrationOpen` và enrollment cũng tuân cùng kỷ luật.
- Có unique constraint hoặc cơ chế tương đương ngăn trùng `(learnerId, courseId)` ACTIVE; nếu cho phép hủy rồi đăng ký lại, quy tắc identity và uniqueness cần được thiết kế tương ứng.

Đây là **hợp đồng ý nghĩa**. Adapter PostgreSQL có thể dùng transaction với locking/conditional update, nhưng **không được** dùng một SELECT ngoài transaction và gọi nó là đã bảo đảm.

Nếu bổ sung hạn mức đăng ký **theo học viên xuyên nhiều khóa**, chỉ khóa course là chưa đủ; cần mở rộng phạm vi đồng bộ (course + learner theo thứ tự nhất quán, hoặc giải pháp atomically enforce được quy tắc đó).

### 7.3. Command handler điều phối domain và port

```ts
// src/application/commands/RegisterForCourse.ts
import { EnrollmentPolicy } from "../../domain/EnrollmentPolicy";
import type {
  Clock, EnrollmentIdSource, RegistrationUnitOfWork
} from "../ports/RegistrationUnitOfWork";

export type RegisterForCourseCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RegisterForCourseResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "course_unavailable" }
  | { kind: "course_full" };

export class RegisterForCourse {
  constructor(
    private readonly uow: RegistrationUnitOfWork,
    private readonly policy: EnrollmentPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    cmd: RegisterForCourseCommand
  ): Promise<RegisterForCourseResult> {
    if (!cmd.learnerId.trim() || !cmd.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.uow.withCourseLock(
      cmd.courseId,
      async (tx): Promise<RegisterForCourseResult> => {
        const nowMs = this.clock.nowMs();
        const facts = await tx.loadFacts(
          cmd.learnerId, cmd.courseId, nowMs
        );

        if (facts === null) return { kind: "course_not_found" };

        const decision = this.policy.decide(facts);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "course_unavailable":
            return decision;
          case "course_full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.next();
            await tx.createActiveEnrollment({
              enrollmentId,
              learnerId: cmd.learnerId,
              courseId: cmd.courseId,
              registeredAtMs: nowMs
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

Đoạn code này cố ý **không import** PostgreSQL client, HTTP framework hoặc concrete adapter. Nó chỉ biết domain policy và các port **được sở hữu bởi application**.

Lưu ý `switch` trên discriminated union giúp mã kiểm soát rõ các outcome; khi thêm rule mới, cần sửa loại kết quả, presenter và test phù hợp.

**Ngữ nghĩa commit:** `withCourseLock()` phải trả kết quả chỉ sau khi commit thành công. Nếu transaction lỗi trong giai đoạn commit, adapter phải reject. Nếu quá trình mạng bị gián đoạn sau commit nhưng trước khi client nhận phản hồi, trạng thái commit có thể đã thành công; đó là tình huống cần giải pháp idempotency/reconciliation, không thể kết luận chỉ từ việc client timeout.

### 7.4. Khi nào command cần idempotency key?

`already_registered` xử lý yêu cầu lặp khi có enrollment ACTIVE. Nhưng không giải quyết mọi kiểu retry:

- Một command hủy đã thành công rồi client gửi lại.
- Một command cập nhật giá có thể áp dụng nhiều lần.
- Enrollment hủy và đăng ký lại khiến yêu cầu cũ có thể bị thực thi sai thời điểm.
- Mạng timeout khiến client không biết transaction đã commit hay chưa.

Khi lặp command có thể gây **hậu quả khác lần đầu**, cần cơ chế idempotency rõ: một `idempotencyKey` trong phạm vi actor/operation, record kết quả hoặc command receipt, unique constraint và chính sách lưu/TTL. **Key không được thay cho kiểm tra quyền và invariant**.

## 8. Read side: tạo projection thay vì tải đầy đủ aggregate

### 8.1. Query tối ưu cho nhu cầu hiển thị

Một query muốn trả:

```json
{
  "enrollment_id": "enr-100",
  "course_id": "clean-101",
  "course_title": "Clean Architecture cơ bản",
  "status": "ACTIVE",
  "registered_at": "2026-12-10T09:30:00.000Z"
}
```

Không có lý do buộc read handler tải cả `Course` aggregate với mọi rule, tạo `Enrollment` entity rồi gọi mapper qua nhiều lớp nếu nhiệm vụ chỉ là hiển thị vài trường.

Read adapter có thể SELECT những cột cần thiết, JOIN bảng danh mục, và ánh xạ sang `MyEnrollmentView` trung lập. Đây là **mô hình đọc riêng theo mục đích**, ngay cả khi chung database với write side.

### 8.2. Adapter truy vấn chỉ trả dữ liệu trong phạm vi người xem

```ts
// src/adapters/postgres/PostgresEnrollmentReader.ts
import type {
  EnrollmentReadStore, MyEnrollmentView
} from "../../application/queries/GetMyEnrollment";

type QueryClient = {
  query(
    sql: string,
    values: ReadonlyArray<string>
  ): Promise<{ rows: Array<{
    enrollment_id: string;
    course_id: string;
    course_title: string;
    status: "ACTIVE" | "CANCELLED";
    registered_at_iso: string;
  }> }>;
};

export class PostgresEnrollmentReader implements EnrollmentReadStore {
  constructor(private readonly db: QueryClient) {}

  async findForLearner(
    enrollmentId: string,
    viewerLearnerId: string
  ): Promise<MyEnrollmentView | null> {
    const result = await this.db.query(
      "SELECT e.id AS enrollment_id, e.course_id, " +
      "c.title AS course_title, e.status, " +
      "e.registered_at_iso " +
      "FROM enrollments e JOIN courses c ON c.id = e.course_id " +
      "WHERE e.id = $1 AND e.learner_id = $2",
      [enrollmentId, viewerLearnerId]
    );

    const row = result.rows[0];
    if (!row) return null;

    return {
      enrollmentId: row.enrollment_id,
      courseId: row.course_id,
      courseTitle: row.course_title,
      status: row.status,
      registeredAtIso: row.registered_at_iso
    };
  }
}
```

`QueryClient` và `registered_at_iso` là những **abstraction/giả định minh họa** của adapter; PostgreSQL thực tế thường lưu `timestamp with time zone` và driver có thể trả `Date` hoặc chuỗi theo cấu hình. Adapter cần chuẩn hóa UTC ISO, validate enum/DTO và xử lý lỗi DB. Đừng sao chép ví dụ thành production schema nếu chưa xác định kiểu dữ liệu thực.

Câu SQL giới hạn bằng `e.learner_id = $2` ngay tại nguồn. Việc frontend giấu nút “xem enrollment người khác” **không thay thế** quyền truy cập ở backend.

Read model có thể bổ sung thông tin hiển thị `courseTitle` mà write entity không cần mang theo; đó là một lợi ích thực tế của CQRS logic.

### 8.3. Query không được giả định tức thời với mọi topology

Với **cùng database** và query đến primary sau khi transaction commit, có thể đạt read-after-write theo khả năng nhất quán của DB. Nếu query đọc từ replica hoặc projection bất đồng bộ, kết quả có thể trễ.

Vì vậy, độ nhất quán được quyết định bởi **cách triển khai read store**, không bởi từ khóa `QueryHandler`. Ngay cả khi CQRS chỉ tổ chức ở mức class, vẫn cần nói rõ read đi vào primary hay replica.

## 9. HTTP adapter và composition root nối hai phía

### 9.1. Controller command và controller query có trách nhiệm khác nhau

**Đối với command**:

```ts
// adapters/http/registerRoute.ts — dạng minh họa
function registerRoute(handler: RegisterForCourseInputPort) {
  return async (req: HttpRequest, res: HttpResponse) => {
    try {
      const courseId = parseCourseId(req.params.courseId);
      const learnerId = authenticatedPrincipal(req).subject;

      const outcome = await handler.execute({ learnerId, courseId });

      switch (outcome.kind) {
        case "created":
          return res.status(201).json({
            enrollment_id: outcome.enrollmentId
          });
        case "already_registered":
          return res.status(200).json({
            enrollment_id: outcome.enrollmentId,
            outcome: outcome.kind
          });
        case "course_not_found":
          return res.status(404).json({ error: outcome.kind });
        case "course_unavailable":
        case "course_full":
          return res.status(409).json({ error: outcome.kind });
      }
    } catch (error) {
      const view = mapUnexpectedOrValidationError(error);
      return res.status(view.status).json(view.body);
    }
  };
}
```

Trong bài, `HttpRequest`, `HttpResponse`, `parseCourseId`, `authenticatedPrincipal` và hàm ánh xạ lỗi đều là thành phần **thuộc HTTP adapter**, được rút gọn để nhấn mạnh trách nhiệm. Mã HTTP cụ thể cần import input port từ application; command handler không import những thành phần này.

Các status 201/200/404/409 là **quy ước API minh họa**. Nếu chính sách không muốn tiết lộ khóa chưa xuất bản, presenter có thể ánh xạ `course_unavailable` thành kết quả khác; đó là quyết định hợp đồng API và bảo mật cần thống nhất.

**Đối với query**:

```ts
// adapters/http/getEnrollmentRoute.ts — dạng minh họa
function getEnrollmentRoute(handler: GetMyEnrollmentInputPort) {
  return async (req: HttpRequest, res: HttpResponse) => {
    const viewerLearnerId = authenticatedPrincipal(req).subject;
    const enrollmentId = parseEnrollmentId(req.params.id);

    const view = await handler.execute({
      viewerLearnerId,
      enrollmentId
    });

    if (!view) return res.status(404).json({ error: "NOT_FOUND" });

    return res.status(200).json({
      enrollment_id: view.enrollmentId,
      course_id: view.courseId,
      course_title: view.courseTitle,
      status: view.status,
      registered_at: view.registeredAtIso
    });
  };
}
```

Ứng dụng thật cần middleware/handler lỗi chung cho query. Điểm chính là query handler **trả read DTO**, controller **format response**, và không bên nào gọi `cancel()` hoặc `save()` khi đọc.

### 9.2. Composition root biết implementation, use case không biết

```ts
// bootstrap/main.ts — phần wiring minh họa
const writer: RegistrationUnitOfWork =
  new PostgresRegistrationUnitOfWork(pgPool);

const reader: EnrollmentReadStore =
  new PostgresEnrollmentReader(pgPool);

const registration = new RegisterForCourse(
  writer,
  new EnrollmentPolicy(),
  new SystemClock(),
  new UuidEnrollmentIdSource()
);

const getMyEnrollment = new GetMyEnrollment(reader);

httpServer.post(
  "/courses/:courseId/enrollments",
  registerRoute(registration)
);
httpServer.get(
  "/enrollments/:id",
  getEnrollmentRoute(getMyEnrollment)
);
```

`pgPool`, `httpServer` và những concrete adapter trong snippet là đối tượng được khởi tạo tại bootstrap (không phải đoạn mã ứng dụng chạy độc lập). Hai port vẫn có thể dùng **cùng một PostgreSQL**. Chính sách domain nằm phía trong và không import repository implementation.

Nếu sau này read side dùng Redis/Elasticsearch hoặc một bảng projection, composition root có thể thay `EnrollmentReadStore` implementation mà **không** bắt `GetMyEnrollment` thay chữ ký, miễn là ngữ nghĩa dữ liệu, quyền và consistency contract vẫn giữ đúng.

## 10. Từ tách handler sang các mức CQRS

CQRS có thể được áp dụng theo từng mức, không phải quyết định bật/tắt tuyệt đối.

### Mức 0 — CRUD hoặc một application model đơn giản

Một ứng dụng nhỏ có `EnrollmentService` vừa đăng ký vừa xem, một repository và một DB. Miễn là trách nhiệm rõ, domain không import adapter, use case có test và không giấu side effect trong read, đây có thể là **điểm khởi đầu phù hợp**.

### Mức 1 — Command và Query handler riêng, vẫn chung database

Tách `RegisterForCourse` và `GetMyEnrollment`, dùng input DTO khác nhau, nhưng cùng các bảng gốc. Đây là **phân chia logic** nhẹ và giúp audit permission/test theo thao tác.

### Mức 2 — Mô hình đọc riêng nhưng cùng hệ lưu trữ

Command side làm việc với entity/aggregate và transaction; query side dùng SQL projection, JOIN, view hoặc bảng chuyên phục vụ báo cáo. Hai bên có thể cùng PostgreSQL và dùng cùng transaction khi cập nhật projection đồng bộ.

### Mức 3 — Write store và read store riêng, cập nhật bất đồng bộ

Một dịch vụ ghi transaction vào source of truth rồi phát event; consumer cập nhật read model tối ưu tìm kiếm/báo cáo. Hệ thống có độ trễ đồng bộ, phải xử lý replay, duplicate, version và failure. Đây là thiết kế **có giá trị khi nhu cầu thực tế đòi hỏi**, đồng thời tăng chi phí đáng kể.

| Tiêu chí | Mức 0: chung model | Mức 1–2: tách logic/model trong cùng DB | Mức 3: read store riêng |
| --- | --- | --- | --- |
| Phức tạp ban đầu | Thấp | Vừa | Cao |
| Transaction read/write | Thường cùng DB | Có thể cùng DB và cùng commit | Thường không cùng transaction |
| Độ mới dữ liệu | Theo query DB | Theo query DB/view; có thể tức thời | Có thể eventual consistency |
| Đa dạng read projection | Có thể tăng dần | Tốt, rõ trách nhiệm | Rất linh hoạt |
| Scale đọc/ghi độc lập | Hạn chế theo hạ tầng | Hạn chế ở DB chung; có thể dùng replica | Linh hoạt hơn nhưng tốn vận hành |
| Schema và migration | Tương đối đơn giản | Có thêm projection/DTO | Có event schema, replay, monitoring |
| Khi nên cân nhắc | Ít yêu cầu, read/write khá giống nhau | Nhiều query/report khác write model | Tải đọc lớn, nhu cầu search riêng, tích hợp/event rõ |

**Không có “mức trưởng thành bắt buộc” phải đi từ 0 đến 3**. Một ứng dụng quy mô lớn có thể dùng mức 2 cho phần lớn chức năng, mức 3 chỉ cho search/report; một ứng dụng nhỏ có thể mãi ở mức 0–1.

## 11. Read store riêng: consistency là một phần hợp đồng

Giả sử yêu cầu mới là tìm hàng triệu enrollment theo nhiều bộ lọc, full-text search theo tên khóa và gợi ý kết quả. Đội có thể chọn read store riêng tối ưu tìm kiếm.

```mermaid
flowchart LR
    Client["Client"]
    CommandApi["Command API / Use case"]
    WriteDb[("Write DB + Outbox")]
    Relay["Outbox relay"]
    Bus["Message broker"]
    Projector["Projection consumer"]
    ReadDb[("Read store")]
    QueryApi["Query API / Use case"]

    Client -->|"RegisterForCourse"| CommandApi
    CommandApi -->|"transaction"| WriteDb
    WriteDb --> Relay
    Relay --> Bus
    Bus --> Projector
    Projector --> ReadDb
    Client -->|"Get/List/Search"| QueryApi
    QueryApi --> ReadDb
```

Trong mô hình này, write database là **nguồn sự thật cho giao dịch ghi**. Read store là **bản chiếu** của dữ liệu phục vụ nhu cầu đọc.

### 11.1. Vì sao cần outbox?

Nếu command handler:

1. Commit enrollment vào database.
2. Gửi event trực tiếp đến message broker.

thì process có thể crash **sau bước 1 nhưng trước bước 2**, khiến read store không bao giờ biết enrollment đã được tạo. Nếu đảo thứ tự phát event rồi mới commit DB, read store có thể quan sát sự kiện mà giao dịch ghi sau đó rollback.

**Transactional outbox** đưa bản ghi event vào cùng transaction với thay đổi enrollment:

```text
BEGIN
  INSERT / UPDATE enrollment
  INSERT outbox_event(event_id, aggregate_id, version, payload)
COMMIT

Sau commit:
  relay đọc outbox
  publish message
  consumer cập nhật read projection
```

Đây là cách cải thiện độ tin cậy giữa DB và broker, **không bảo đảm exactly-once delivery toàn hệ thống**. Relay có thể publish lại event sau crash; consumer phải idempotent.

### 11.2. Projector xử lý duplicate và event không đúng thứ tự

Một event có thể có:

```json
{
  "event_id": "evt-204",
  "type": "EnrollmentCreated",
  "aggregate_id": "enr-100",
  "version": 1,
  "occurred_at": "2026-12-10T09:30:00.000Z",
  "payload": {
    "learner_id": "learner-42",
    "course_id": "clean-101",
    "status": "ACTIVE"
  }
}
```

Consumer nên:

- Kiểm tra `event_id` đã xử lý hay chưa; bỏ qua duplicate theo hợp đồng.
- Dùng `aggregate_id` và `version` để không áp sự kiện cũ đè lên projection mới.
- Xử lý sự kiện thiếu/thứ tự sai bằng replay, retry hoặc parking/dead-letter có quan sát.
- Chỉ ACK sau khi cập nhật projection và trạng thái xử lý event được commit an toàn.
- Tránh coi một event thiếu hoặc lỗi dữ liệu là trạng thái “không có enrollment”.

Ví dụ pseudocode:

```ts
async function applyEnrollmentEvent(event: EnrollmentEvent): Promise<void> {
  await readStore.transaction(async (tx) => {
    if (await tx.wasProcessed(event.eventId)) return;

    const currentVersion =
      await tx.currentVersion(event.aggregateId);

    if (currentVersion !== null &&
        event.version <= currentVersion) {
      await tx.markProcessed(event.eventId);
      return;
    }

    if (currentVersion !== null &&
        event.version !== currentVersion + 1) {
      throw new Error("EVENT_VERSION_GAP");
    }

    await tx.upsertProjection(event);
    await tx.markProcessed(event.eventId);
  });
}
```

Pseudocode trên mô tả giao dịch read side và giả định có khả năng xử lý trường hợp event đầu tiên. Trong production phải kiểm tra event khởi tạo/khôi phục, cách xử lý khi chưa có projection, event mất/đổi schema, việc khóa theo aggregate và đường khôi phục sự kiện; không thể chỉ dựa vào một so sánh version đơn giản để bảo đảm toàn bộ tính nhất quán.

### 11.3. Eventual consistency và trải nghiệm người dùng

Tình huống có thể xảy ra:

1. Command ghi enrollment thành công lúc 09:30:00.
2. Client nhận `201 Created, enrollmentId = enr-100`.
3. Client gọi query ngay sau đó.
4. Read store chưa nhận event → query trả `null` hoặc trạng thái cũ.
5. Vài giây sau read projection mới cập nhật.

Đây là **eventual consistency**, không phải lỗi logic của query handler nếu hợp đồng hệ thống đã cho phép độ trễ. Nhưng nếu UX hứa “đăng ký xong thấy ngay”, kiến trúc phải đáp ứng kỳ vọng đó.

Các lựa chọn:

- Trả **receipt/outcome đủ hiển thị** từ command cho màn hình xác nhận mà không đòi query lập tức.
- Cho phép query enrollment mới đọc **primary/write model** trong một khoảng chuyển tiếp có kiểm soát.
- Dùng **read-your-writes** theo version/token, để client chờ read projection đến version cần thiết hoặc trả trạng thái `processing` rõ ràng.
- Dùng read model cập nhật **đồng bộ trong cùng DB transaction** nếu không có lý do tách store.
- Nếu dùng polling, đặt backoff/timeout và trạng thái UX minh bạch; không giả vờ dữ liệu đã đồng bộ.

**Cần đặc tả độ trễ chấp nhận được** theo loại query. Dữ liệu đăng ký/chỗ còn có tác động quyền lợi nên có thể cần nhất quán mạnh hơn một bảng báo cáo thống kê.

### 11.4. Khi đồng bộ có nguy cơ đổ vỡ

Nên giám sát:

- Độ trễ projection theo **thời gian** và **event version/offset**.
- Số event chờ, retry, dead-letter, tỷ lệ duplicate.
- Lỗi transform khi schema event thay đổi.
- Khả năng dựng lại read store từ nguồn sự thật.
- Tính tương thích producer/consumer khi triển khai khác phiên bản.

Đây là **chi phí vận hành thực** của CQRS có read store riêng. Tách store mà không có cách kiểm tra, khôi phục và phát hiện lệch dữ liệu có thể làm hệ thống khó tin cậy hơn thiết kế ban đầu.

## 12. CQRS không tự giải quyết tính nhất quán của write side

CQRS tách mô hình đọc/ghi, **không thay thế** transaction, locking và nghiệp vụ.

Ví dụ tranh chỗ cuối:

```mermaid
sequenceDiagram
    autonumber
    actor A as Học viên A
    actor B as Học viên B
    participant W as RegisterForCourse
    participant T as Write DB Transaction

    A->>W: Command đăng ký
    B->>W: Command đăng ký
    W->>T: Đăng ký A với khóa chỗ
    T-->>W: A tạo thành công, commit
    W->>T: Đăng ký B; kiểm tra lại số chỗ
    T-->>W: B course_full
    W-->>A: created
    W-->>B: course_full
```

Sơ đồ trình bày **một thứ tự hoàn tất hợp lệ**, không khẳng định A luôn thắng. Cơ chế bảo vệ transaction/unique constraint/conditional update quyết định các kết quả hợp lệ khi yêu cầu cạnh tranh.

Một read projection có thể đang hiển thị “còn một chỗ” dù thực tế đã hết. **Command vẫn phải dựa trên write-side transaction**, không được tin trường `availableSeats` trong read store như nguồn quyết định nguyên tử.

Nếu read store là eventual consistency, số chỗ hiển thị nên được hiểu là **tham khảo tại thời điểm đọc**, còn kết quả đăng ký do command side quyết định. Hãy thể hiện rõ điều này cho người dùng khi sản phẩm có rủi ro tranh chỗ cao.

## 13. Chọn CQRS bằng bài toán thay đổi và chi phí, không bằng khẩu hiệu

### 13.1. Các tín hiệu có thể tạo giá trị

| Dấu hiệu | Vì sao CQRS có thể giúp | Mức áp dụng nên cân nhắc |
| --- | --- | --- |
| Write model có nhiều invariant, read chỉ cần vài trường | Tránh tải aggregate nặng cho màn hình | Query projection độc lập trên cùng DB |
| Nhiều query/report cần JOIN, filter, search khác write schema | Read model được tối ưu theo use case | Read SQL/view/materialized projection |
| Số lượt đọc lớn hơn ghi nhiều lần và có tải độc lập | Có thể tối ưu index, cache, replica/read store | CQRS mức 2 hoặc 3 tùy đo đạc |
| Giao diện có mobile, admin, analytics với dữ liệu hiển thị rất khác | DTO và projection theo nhu cầu riêng | Nhiều query handler/read models |
| Nhiều consumer ngoài cần phản ứng với domain events | Outbox + event projection có thể giảm coupling | CQRS mức 3 khi chấp nhận eventual consistency |
| Quyền truy cập query khác write và cần kiểm toán rõ | Tách điểm kiểm soát và test | Command/query handler riêng ngay cùng DB |
| Cần phục hồi, replay hoặc build lại báo cáo | Projection event-driven có lợi | Chỉ khi có chiến lược event/version rõ |

### 13.2. Khi CQRS có thể không đáng giá

- CRUD nhỏ, read/write schema gần giống và ít quy tắc.
- Nhu cầu báo cáo đơn giản, cùng transaction với write là lợi thế.
- Chưa có quan sát hiệu năng; thêm message broker chỉ dựa vào suy đoán.
- Đội chưa có quy trình quản lý event schema, retry, idempotency và monitoring.
- Sản phẩm yêu cầu **read-your-writes tức thời** nhưng phương án dự kiến chỉ eventual consistency.
- Phải vận hành nhiều DB/service chỉ để hỗ trợ một endpoint nhỏ.
- Tách quá nhiều `Handler → Mediator → Dispatcher → Bus → Consumer` nhưng không có lý do thay đổi riêng.

**Chọn phương án ít phức tạp nhất đủ đáp ứng yêu cầu.** Bạn có thể có các class command/query rõ nghĩa và vẫn không cần đặt nhãn “CQRS toàn hệ thống”.

### 13.3. Ma trận ra quyết định

| Câu hỏi đánh giá | Nếu trả lời “có” | Nếu trả lời “không” |
| --- | --- | --- |
| Có khác biệt đáng kể giữa luật ghi và dữ liệu hiển thị? | Tách read DTO/projection có lợi | Dùng chung model có thể đủ |
| Read query gây tải lớn hoặc truy vấn phức tạp đã được đo? | Cân nhắc projection/index/read store | Chưa cần tách DB |
| Có yêu cầu phát event/integration đáng tin cậy? | Cân nhắc outbox và projector | Tránh event bus chỉ để đổi tên method |
| Chấp nhận dữ liệu đọc trễ? | Read store async khả thi | Ưu tiên cùng DB hoặc đồng bộ |
| Có thể version, replay, monitor và xử lý duplicate? | Mức 3 có thể vận hành bền vững | Giữ mức 1–2 |
| Domain có invariant mạnh phải giữ khi concurrent? | Write side phải có consistency boundary | Vẫn kiểm tra transaction cho write đơn giản |
| Ranh giới module và quyền truy cập đã rõ? | Tách handler sẽ an toàn hơn | Chốt nghiệp vụ/phân quyền trước khi tách hệ thống |

## 14. Testing: hai phía và hai loại đảm bảo khác nhau

### 14.1. Unit test domain/write command

```ts
// Giả sử import EnrollmentPolicy và các kiểu từ ví dụ trên.
const policy = new EnrollmentPolicy();

const eligible = policy.decide({
  existingActiveId: null,
  coursePublished: true,
  registrationOpen: true,
  nowMs: 100,
  courseStartsAtMs: 200,
  capacity: 2,
  activeCount: 1
});
console.assert(eligible.kind === "allowed");

const full = policy.decide({
  existingActiveId: null,
  coursePublished: true,
  registrationOpen: true,
  nowMs: 100,
  courseStartsAtMs: 200,
  capacity: 2,
  activeCount: 2
});
console.assert(full.kind === "course_full");

const duplicate = policy.decide({
  existingActiveId: "enr-100",
  coursePublished: true,
  registrationOpen: false,
  nowMs: 200,
  courseStartsAtMs: 200,
  capacity: 2,
  activeCount: 2
});
console.assert(duplicate.kind === "already_registered");
```

Test này kiểm tra **quy tắc ưu tiên** và điều kiện nghiệp vụ. Bổ sung test thời điểm `now = startsAt`, khóa chưa xuất bản, dữ liệu `activeCount > capacity` và khóa capacity bằng 0.

### 14.2. Unit test command handler với fake transaction

```ts
import type {
  RegistrationUnitOfWork, RegistrationSession
} from "../src/application/ports/RegistrationUnitOfWork";
import { RegisterForCourse } from "../src/application/commands/RegisterForCourse";
import { EnrollmentPolicy } from "../src/domain/EnrollmentPolicy";

const inserted: string[] = [];

const session: RegistrationSession = {
  loadFacts: async () => ({
    existingActiveId: null,
    coursePublished: true,
    registrationOpen: true,
    nowMs: 100,
    courseStartsAtMs: 200,
    capacity: 2,
    activeCount: 1
  }),
  createActiveEnrollment: async (data) => {
    inserted.push(data.enrollmentId);
  }
};

const uow: RegistrationUnitOfWork = {
  withCourseLock: async (_courseId, work) => work(session)
};

const handler = new RegisterForCourse(
  uow,
  new EnrollmentPolicy(),
  { nowMs: () => 100 },
  { next: () => "enr-test-1" }
);

const result = await handler.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
```

Fake cho phép kiểm tra cách command handler gọi policy/port mà không cần DB. Nhưng **fake không khóa transaction thực**; nó không chứng minh hệ thống chống vượt capacity khi chạy đồng thời.

### 14.3. Unit test query handler và quyền truy cập

```ts
import { GetMyEnrollment } from "../src/application/queries/GetMyEnrollment";
import type { EnrollmentReadStore } from "../src/application/queries/GetMyEnrollment";

const store: EnrollmentReadStore = {
  findForLearner: async (id, viewerId) => {
    if (id !== "enr-100" || viewerId !== "learner-42") return null;
    return {
      enrollmentId: "enr-100",
      courseId: "clean-101",
      courseTitle: "Clean Architecture cơ bản",
      status: "ACTIVE",
      registeredAtIso: "2026-12-10T09:30:00.000Z"
    };
  }
};

const query = new GetMyEnrollment(store);

console.assert(
  (await query.execute({
    viewerLearnerId: "learner-42",
    enrollmentId: "enr-100"
  }))?.status === "ACTIVE"
);

console.assert(
  await query.execute({
    viewerLearnerId: "learner-other",
    enrollmentId: "enr-100"
  }) === null
);
```

Test authorization ở **backend**, không chỉ test rằng frontend giấu một nút. Với các read adapter có join/cache/search index, phải kiểm tra scope quyền ở chính implementation, vì một bug điều kiện WHERE có thể làm lộ dữ liệu.

### 14.4. Integration/contract tests

| Phạm vi | Tình huống quan trọng | Bằng chứng cần có |
| --- | --- | --- |
| Write adapter | Hai học viên tranh chỗ cuối | Không bao giờ vượt capacity |
| Write adapter | Gửi lại cùng học viên/khóa | Không tạo hai enrollment ACTIVE |
| Write adapter | Commit thất bại | Không báo `created`; dữ liệu không nửa chừng |
| Query adapter | Chỉ trả enrollment đúng owner | Không có dữ liệu người khác dù đoán được ID |
| Query adapter | JOIN/format thời gian | Trả đúng DTO và UTC ISO theo contract |
| List query | Cursor, pageSize, filter | Không trùng/thiếu do lỗi sort-key trong điều kiện kiểm thử |
| Projection async | Duplicate event | Không cập nhật hai lần |
| Projection async | Event đảo thứ tự / thiếu version | Không ghi đè trạng thái mới; có retry/recovery |
| Read-your-writes | Query ngay sau command | Hành vi đúng mức consistency đã cam kết |
| Architecture | Application/domain import rule | Không có dependency ra concrete adapter |

Một bài kiểm thử **đặc biệt cần thiết** là lỗi sau commit nhưng trước response: thực thi lại command với key thích hợp và kiểm tra không tạo tác dụng phụ lặp. Tính idempotency không được suy từ HTTP method hay từ việc dùng event bus.

### 14.5. Kiểm soát Dependency Rule trong CI

Ràng buộc ví dụ:

```text
domain/**          không import application/**, adapters/**, bootstrap/**
application/**     được import domain/**;
                    không import adapters/**, database driver, HTTP framework
adapters/**        import application ports và domain types khi cần
bootstrap/**       khởi tạo adapter và inject vào command/query handlers
```

Đừng nghĩ `import type` không tính là phụ thuộc: nó vẫn là **phụ thuộc mã nguồn** dù bị xóa ở runtime. Kiểm tra cả alias, barrel exports và chu trình package.

## 15. Sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách chỉnh |
| --- | --- | --- |
| “Có command/query tức là phải dùng Kafka và hai DB.” | Đó là một phương án CQRS phức tạp, không phải định nghĩa bắt buộc. | Bắt đầu bằng tách handler/DTO, chỉ phân tán nếu có lợi ích đo được. |
| “Mọi GET đều là query nên không cần bảo vệ quyền.” | Query có thể chứa dữ liệu nhạy cảm. | Authorization ở application và adapter read scope. |
| “POST trả ID là vi phạm CQRS.” | Command cần phản hồi kết quả/receipt; không có nghĩa nó là query để tìm kiếm. | Trả outcome/ID tối thiểu, không lẫn nhiệm vụ hiển thị lớn. |
| “Read model có thể dùng để quyết định số chỗ cuối.” | Projection có thể trễ và không được khóa cùng transaction. | Kiểm tra invariant tại write-side consistency boundary. |
| “Eventual consistency nghĩa là dữ liệu đôi khi sai và không cần xử lý.” | Cần hợp đồng độ trễ, idempotency, retry, observability và UX rõ. | Thiết kế consistency theo nhu cầu từng query. |
| “Đẩy event sau commit trực tiếp là đủ.” | Crash giữa commit và publish khiến read store mất thay đổi. | Transactional outbox hoặc cơ chế đáng tin cậy khác. |
| “Broker đảm bảo exactly once cho mọi side effect.” | Delivery/replay và consumer side effect có thể lặp. | Consumer idempotent, versioning và transaction projection. |
| “Read DTO phải luôn là entity domain.” | Query đơn giản không cần load aggregate đầy đủ. | Dùng projection read-side trung lập theo nhu cầu. |
| “Cứ query nào lớn là phải tách microservice.” | SQL indexing, projection, cache hoặc pagination có thể đủ. | Profile, thử giải pháp đơn giản hơn trước. |
| “Mediator/dispatcher càng nhiều càng clean.” | Các lớp chỉ forward tăng cognitive overhead. | Thêm abstraction khi có trách nhiệm/hợp đồng thật. |
| “Bảo vệ import là đủ để tránh mất dữ liệu.” | Dependency Rule không thay thế giao dịch và test concurrent. | Kết hợp kiểm thử domain/transaction và kiểm tra kiến trúc. |
| “Query không thay đổi trạng thái nên có thể bỏ logging/metrics.” | Cần observability; đặc biệt read store async. | Duy trì logging kỹ thuật và audit phù hợp. |

## 16. Lộ trình refactor từ CRUD sang CQRS vừa đủ

Giả sử dự án hiện có một class `EnrollmentService` vừa ghi, vừa đọc, trả ORM entity và một HTTP controller tự gọi SQL.

**Bước 1 — Liệt kê mục tiêu actor.** Xác định rõ `RegisterForCourse`, `CancelEnrollment`, `GetMyEnrollment`, `ListMyEnrollments`. Ghi quy tắc, quyền và hậu điều kiện.

**Bước 2 — Trích chính sách ghi.** Đưa kiểm tra trạng thái khóa, thời điểm, capacity, uniqueness vào domain/application phù hợp; bổ sung unit test và integration test concurrent.

**Bước 3 — Định nghĩa command/query DTO trung lập.** Không truyền `HttpRequest` hoặc ORM model vào inner layers. Command result trả outcome; query result trả dữ liệu hiển thị.

**Bước 4 — Tách input ports và output ports.** Application sở hữu các hợp đồng mà nó cần, adapter HTTP/SQL phụ thuộc vào chúng.

**Bước 5 — Tách read query logic.** Dùng SELECT/projection phù hợp, tránh khởi tạo aggregate nếu chỉ hiển thị, nhưng vẫn kiểm tra quyền.

**Bước 6 — Giữ một database trước nếu phù hợp.** Đo query latency, DB load, phạm vi thay đổi code và thời gian kiểm thử. Không thêm message broker chỉ vì đổi cấu trúc thư mục.

**Bước 7 — Nếu đọc thực sự có nhu cầu khác biệt, thử projection riêng.** Cân nhắc view/index/replica/bảng projection trước; xác định read-after-write và quyền.

**Bước 8 — Chỉ thêm outbox/read store async khi đã thiết kế toàn bộ vòng đời.** Cần event schema/version, retry/replay, idempotency, monitoring, migration và kế hoạch recovery.

**Bước 9 — Kiểm tra Dependency Rule và hợp đồng vận hành.** Command/query handler không import concrete adapter; không có trạng thái “created” trước commit; read side trả kết quả phù hợp consistency contract.

Mục tiêu refactor là **giảm nguyên nhân thay đổi lan truyền** và **đơn giản hóa ý nghĩa nghiệp vụ**, không phải đạt số package hay số queue nhiều nhất.

## 17. Bài tập thực hành

### Bài 1 — Phân loại thao tác

Cho các thao tác:

1. Học viên xem danh sách khóa đã hoàn thành.
2. Giảng viên đánh dấu một học viên hoàn thành bài học.
3. Học viên mở một trang và hệ thống tự động đánh dấu hoàn thành.
4. Admin tìm học viên theo khóa và trạng thái.
5. Học viên bấm “Hủy đăng ký”.
6. Hệ thống tính bảng xếp hạng để hiển thị mà không lưu kết quả mới.

Hãy phân loại command/query và chỉ ra vì sao thao tác số 3 nên được tách thành **query trang** và **command ghi nhận hoàn thành** nếu chính sách thực sự yêu cầu đánh dấu.

### Bài 2 — Thiết kế command/query hợp đồng

Viết `CancelEnrollmentCommand` và `GetMyEnrollmentQuery` với các ID từ nguồn tin cậy, result union và DTO cần thiết. Giải thích vì sao command result không nên trả toàn bộ entity ORM, còn query read model không cần phương thức `cancel()`.

### Bài 3 — Quyết định mức CQRS

Một ứng dụng có 6 màn hình CRUD, 1.000 người dùng mỗi ngày, mọi query dưới mục tiêu latency, đội 3 người và yêu cầu dữ liệu hiển thị ngay sau ghi. Hãy đề xuất mức tổ chức ban đầu và nêu thêm bằng chứng nào khiến bạn cân nhắc read store riêng.

### Bài 4 — Phát hiện vấn đề eventual consistency

Client nhận `201 Created` rồi GET ngay đến read store và nhận 404. Nêu ít nhất ba cách giải quyết phù hợp các hợp đồng consistency khác nhau. Cách nào phù hợp nếu quyền truy cập enrollment có hiệu lực ngay sau commit?

### Bài 5 — Kiểm chứng concurrency write side

Khóa có capacity 20 và 19 enrollment ACTIVE. Hai học viên đồng thời đăng ký. Hãy thiết kế test integration chạy trên database thật; chỉ ra phạm vi khóa, ràng buộc unique và assertion sau khi các transaction kết thúc.

### Bài 6 — Outbox và idempotency

Mô tả chuyện gì xảy ra nếu relay publish event rồi crash trước khi đánh dấu outbox đã xử lý. Consumer cần lưu gì để replay không tạo duplicate? Nếu event có version nhỏ hơn version read model, nên xử lý thế nào?

### Bài 7 — Phân quyền read side

Một API `GET /enrollments/:id` nhận ID bất kỳ. Hãy viết truy vấn read side có điều kiện owner từ principal đã xác thực, nêu khác biệt giữa `404` và `403` trong chính sách không tiết lộ sự tồn tại của tài nguyên.

### Bài 8 — Vẽ đồ thị kiến trúc

Vẽ hai sơ đồ riêng cho `RegisterForCourse` và `GetMyEnrollment`:

- **Sơ đồ phụ thuộc mã nguồn:** application → domain/port, adapters → application, bootstrap → implementation.
- **Sơ đồ runtime:** controller → command/query handler → concrete adapter qua port → database.

Giải thích tại sao handler gọi adapter lúc chạy **không** cho phép handler import concrete PostgreSQL repository.

### Câu hỏi tự kiểm tra

1. **CQS có giống CQRS không?** Không. CQS nói về mục đích thao tác; CQRS tách trách nhiệm/mô hình đọc và ghi.
2. **Có cần hai database để áp dụng CQRS không?** Không. Có thể tách handler/model mà vẫn dùng chung một DB.
3. **CQRS có bắt buộc dùng Event Sourcing không?** Không. Hai mẫu có thể kết hợp nhưng độc lập.
4. **Command có được trả ID vừa tạo không?** Có, đó là outcome/receipt có ích, không biến command thành query tùy ý.
5. **Query có được tự tạo enrollment nếu chưa có không?** Không nếu đó là side effect nghiệp vụ ẩn, trái với mục đích query.
6. **Read DTO có phải luôn là domain entity không?** Không; có thể là projection phù hợp nhu cầu đọc.
7. **Read store async có luôn đọc ngay dữ liệu mới nhất không?** Không; thường cần xác định eventual consistency hoặc chiến lược read-your-writes.
8. **CQRS có bảo đảm không vượt capacity không?** Không. Cần transaction/lock/atomic operation ở write side.
9. **Outbox có bảo đảm consumer chỉ nhận event một lần không?** Không. Consumer vẫn phải idempotent.
10. **Khi nào nên nâng mức CQRS?** Khi khác biệt mô hình, tải đọc, nhu cầu search/tích hợp và khả năng vận hành biện minh được chi phí bổ sung.

## 18. Checklist review một thiết kế Command/Query

- **Mục đích có rõ?** Command nêu ý định thay đổi, query nêu thông tin cần đọc.
- **Hợp đồng có trung lập?** Không rò HTTP/SQL/ORM object vào domain/application.
- **Chính sách ghi nằm đúng chỗ?** Domain/use case, với transaction/port bảo vệ bất biến.
- **Command outcome có chính xác?** `accepted` khác `committed`; lỗi hạ tầng không hóa thành business rejection giả.
- **Quyền truy cập được kiểm soát?** Principal tin cậy, resource scope, query không lộ dữ liệu.
- **Read DTO phục vụ đúng người dùng?** Chỉ projection cần thiết, pagination/filter giới hạn rõ.
- **Độ mới của dữ liệu được công bố?** Cùng DB, replica hay read projection async; UX đáp ứng nhất quán được cam kết.
- **Nếu có event, đường phát có đáng tin?** Outbox hoặc phương án tương đương, retry/replay/version/idempotency.
- **Có kiểm thử đúng mức?** Domain và handler unit tests; DB concurrency/integration tests; query authorization; projection recovery.
- **Dependency Rule được chặn bằng CI?** Core không import concrete adapters; composition root chọn implementation.
- **Lợi ích CQRS đã đủ rõ?** Có dữ liệu về thay đổi, tải, nhu cầu tìm kiếm và chi phí vận hành, không chỉ sở thích công nghệ.

**Kết luận:** Biểu diễn **lệnh** và **truy vấn** riêng giúp use case rõ ý định, hợp đồng và khả năng kiểm thử. **CQRS** có thể bắt đầu rất nhẹ bằng hai loại handler/read DTO cùng một database; chỉ tách read model, read store hay event pipeline khi sự khác biệt giữa nghiệp vụ ghi và nhu cầu đọc tạo ra lợi ích thực sự. Dù lựa chọn mức nào, Clean Architecture vẫn đòi hỏi **Dependency Rule**, quyền truy cập đúng, write-side invariant nhất quán và một hợp đồng rõ ràng về độ mới của dữ liệu.
