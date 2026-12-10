# Chọn interface, lời gọi hàm hoặc message phù hợp cho từng ranh giới

## 1. Bài toán: các thành phần cần giao tiếp qua ranh giới như thế nào?

Một nền tảng học tập có tính năng đăng ký khóa học. Khi người học nhấn **Đăng ký**, hệ thống cần xác nhận khóa học còn mở, kiểm tra điều kiện, lưu đăng ký và có thể gửi thư xác nhận. Nếu đưa tất cả việc này vào một controller, thay đổi cơ sở dữ liệu hoặc hệ thống email sẽ dễ ảnh hưởng trực tiếp đến chính sách nghiệp vụ.

Clean Architecture đặt chính sách vào phần trong (entity, use case) và đưa cơ chế giao tiếp, lưu trữ, framework ra phần ngoài. **Dependency Rule** yêu cầu sự phụ thuộc của mã nguồn hướng vào trong. Tuy nhiên, ngay cả khi đã chia thành các tầng đúng trách nhiệm, ta vẫn phải quyết định **các thành phần trao đổi với nhau bằng gì**:

- Gọi trực tiếp một hàm hoặc method?
- Định nghĩa một interface/port rồi gọi qua port?
- Gửi một message để thành phần khác xử lý?

Không có cơ chế duy nhất phù hợp với mọi ranh giới. Chọn cách giao tiếp phụ thuộc vào nhu cầu trả kết quả ngay, phạm vi triển khai, khả năng thay thế cơ chế, chi phí lỗi, tính nhất quán và yêu cầu mở rộng.

Mục tiêu của bài thuộc chương **Ranh giới kiến trúc**:

1. Phân biệt **interface**, **lời gọi hàm** và **message** trên các trục thiết kế khác nhau.
2. Chọn cơ chế thích hợp cho ranh giới domain–use case, use case–adapter và giữa các dịch vụ.
3. Duy trì Dependency Rule khi luồng điều khiển đi từ use case tới hệ thống bên ngoài.
4. Nhận diện yêu cầu đồng bộ, bất đồng bộ, transaction, idempotency và xử lý lỗi.
5. Viết hợp đồng và kiểm thử giúp hệ thống thay đổi UI, database hoặc framework với phạm vi ảnh hưởng rõ ràng.

## 2. Ba khái niệm không hoàn toàn cùng cấp độ

**Lời gọi hàm (function/method call)** là một cách thực thi: bên gọi truyền đối số, thành phần được gọi xử lý và có thể trả kết quả hoặc báo lỗi. Thường các thành phần ở cùng tiến trình sẽ gọi trực tiếp; lời gọi có thể là hàm đồng bộ hoặc hàm trả về `Promise`.

**Interface** là **hợp đồng mã nguồn**: mô tả các thao tác, kiểu dữ liệu và kỳ vọng hành vi mà phía tiêu thụ cần. Interface không tự thực thi hay tự truyền dữ liệu. Sau khi nhận implementation, use case vẫn thường gọi method như bình thường. Trong Clean Architecture, interface đặt ở phía trong để adapter ở phía ngoài phụ thuộc vào hợp đồng này.

**Message** là một đơn vị dữ liệu/ý nghĩa được gửi đến handler hoặc hệ thống nhận. Nó có thể được chuyển qua queue, broker, event bus hoặc thậm chí dispatcher trong cùng tiến trình. Message thường giúp tách thời điểm gửi và xử lý, nhưng chỉ thực sự có độ bền và khả năng xử lý sau sự cố khi hạ tầng vận chuyển cung cấp các bảo đảm cần thiết.

| Câu hỏi | Gọi hàm/method | Interface/port | Message |
| --- | --- | --- | --- |
| Bản chất chính | Cách thực thi một tương tác | Hợp đồng giữa bên tiêu thụ và implementation | Dữ liệu yêu cầu hoặc thông báo một hành vi/sự kiện |
| Giải quyết điều gì? | Thực hiện hành vi, nhận kết quả/lỗi | Kiểm soát phụ thuộc, cho phép thay implementation | Tách bên gửi–nhận, có thể tách thời điểm và nơi xử lý |
| Bên gọi có cần biết implementation cụ thể? | Có thể có hoặc không | Không, khi phụ thuộc đúng vào port | Thường chỉ cần biết schema/đích logic hoặc publisher port |
| Có mặc nhiên bất đồng bộ? | Không; `async` có thể vẫn là gọi trực tiếp | Không | Không; broker thường bất đồng bộ nhưng in-process dispatch có thể đồng bộ |
| Có tự bảo đảm giao thành công và lưu bền? | Không | Không | Không; phụ thuộc broker, cấu hình và cách xử lý |
| Có thể kết hợp với cơ chế khác? | Có: gọi method trên interface | Có: method có thể gửi message bên trong adapter | Có: application gọi `EventPublisher` port để phát message |

Điểm quan trọng: **“interface hay lời gọi hàm” không phải là lựa chọn loại trừ nhau**. Một lời gọi hàm có thể đi qua interface. Tương tự, một message publisher có thể được triển khai phía sau một port ở application.

### Ví dụ tối giản

~~~typescript
// Gọi trực tiếp một quy tắc miền.
const decision = enrollmentPolicy.canEnroll(course, student);

// Gọi method qua port do application sở hữu.
interface EnrollmentStore {
  createIfAbsent(studentId: string, courseId: string): Promise<boolean>;
}
const created = await enrollmentStore.createIfAbsent(studentId, courseId);

// Message được đưa vào một cổng phát sự kiện.
interface EnrollmentEventPublisher {
  publish(event: EnrollmentCreatedV1): Promise<void>;
}
await eventPublisher.publish(event);
~~~

Ba dòng thao tác có thể cùng tồn tại trong một hệ thống. Vấn đề cần giải quyết là **dòng thứ ba được gọi khi nào và có yêu cầu tin cậy nào**, chứ không chỉ là thay `createIfAbsent` bằng `publish`.

## 3. Xác định ranh giới trước khi chọn phương tiện

Một ranh giới có thể xuất phát từ **khác biệt trách nhiệm**, **khác biệt công nghệ**, **quyền sở hữu dữ liệu**, hoặc **khả năng vận hành độc lập**:

- **Trong cùng domain:** entity gọi value object hoặc domain policy; các hàm thuần trao đổi đối tượng nghiệp vụ.
- **Use case → domain:** use case yêu cầu entity kiểm tra chính sách; thông thường gọi method trực tiếp.
- **HTTP/CLI adapter → use case:** controller chuyển input thành kiểu ứng dụng rồi gọi `execute`; việc gọi có thể trực tiếp.
- **Use case → dịch vụ lưu trữ/ngoại vi:** use case định nghĩa port; adapter ở ngoài triển khai port và gọi database/API thật.
- **Giữa các dịch vụ hoặc bounded context:** cân nhắc request/response đồng bộ hay thông điệp bất đồng bộ dựa vào mục tiêu và khả năng chịu lỗi, không chỉ dựa vào việc có hai process.

~~~mermaid
flowchart LR
    H["HTTP Controller<br/>Inbound adapter"]
    U["EnrollStudent<br/>Use case"]
    D["Course / EnrollmentPolicy<br/>Domain"]
    P["EnrollmentStore<br/>Port ở application"]
    A["PostgresEnrollmentStore<br/>Outbound adapter"]
    DB[("PostgreSQL")]

    H -->|"gọi execute"| U
    U -->|"gọi quy tắc"| D
    U -->|"gọi method qua port"| P
    A -.->|"hiện thực port"| P
    A -->|"truy vấn"| DB
~~~

Sơ đồ biểu diễn **phụ thuộc mã nguồn** qua port. Ở thời điểm chạy, `EnrollStudent` gọi method trên object được truyền vào, object đó có thể là `PostgresEnrollmentStore`; nhưng source code của use case chỉ biết `EnrollmentStore`. Đây là cách đảo ngược phụ thuộc để giữ chính sách tách khỏi framework và database.

**Không đồng nhất ranh giới kiến trúc với ranh giới mạng.** Hai class ở cùng process vẫn có thể nằm ở hai phía của ranh giới quan trọng (use case và database adapter). Ngược lại, hai dịch vụ trao đổi message vẫn có thể ghép chặt vào nhau nếu message lộ trực tiếp cấu trúc bảng hoặc một dịch vụ biết quá nhiều chi tiết của dịch vụ kia.

## 4. Tiêu chí ra quyết định

Khi chọn cách giao tiếp, nên trả lời những câu hỏi sau trước:

| Tiêu chí | Câu hỏi cần trả lời | Tác động đến lựa chọn |
| --- | --- | --- |
| **Cần kết quả ngay?** | Hành động hiện tại có phải biết thành công/thất bại trước khi trả response? | Ưu tiên lời gọi trực tiếp hoặc request/response có kiểm soát. |
| **Cùng tiến trình?** | Hai thành phần chạy chung bộ nhớ và vòng đời hay triển khai độc lập? | Cùng tiến trình thường bắt đầu từ hàm; khác tiến trình cần xét network, retry và version. |
| **Ranh giới phụ thuộc?** | Bên trong có đang import database/SDK hoặc implementation ở ngoài? | Dùng port/interface do phía trong định nghĩa. |
| **Độ trễ chấp nhận được?** | Có thể xử lý thông báo sau, theo cơ chế eventual consistency không? | Có thể dùng message bất đồng bộ nếu phù hợp. |
| **Tính nhất quán?** | Nhiều thay đổi có phải thành công/thất bại cùng nhau? | Transaction cục bộ; hoặc thiết kế quy trình phân tán, không giả định message tự tạo transaction. |
| **Khả năng phục hồi?** | Nếu bên nhận tạm thời không hoạt động thì bên gửi cần xử lý thế nào? | Queue bền vững, retry và idempotency có thể phù hợp. |
| **Số bên nhận?** | Có một kết quả cần dùng ngay hay nhiều consumer độc lập quan tâm sự kiện? | Event có thể hỗ trợ nhiều subscriber; request/response phù hợp cho một tác vụ đòi kết quả. |
| **Chi phí vận hành?** | Đội ngũ có khả năng giám sát broker, retry, dead-letter và schema versioning không? | Tránh message nếu chi phí lớn hơn giá trị tách thời điểm xử lý. |

Hãy tránh suy luận tắt như “mỗi boundary phải có interface” hoặc “microservice thì luôn dùng queue”. Một interface không giải quyết timeout mạng; một queue cũng không tự bảo đảm bất biến nghiệp vụ.

### Cây quyết định tham khảo

~~~mermaid
flowchart TD
    S["Cần trao đổi qua một ranh giới"] --> Q1{"Có cần kết quả ngay<br/>để hoàn thành thao tác?"}
    Q1 -->|"Có"| Q2{"Có thuộc cùng tiến trình?"}
    Q2 -->|"Có"| C["Gọi hàm / method<br/>thêm port nếu cần đảo ngược phụ thuộc"]
    Q2 -->|"Không"| R["Request/response qua adapter<br/>timeout, retry có kiểm soát, lỗi rõ ràng"]
    Q1 -->|"Không"| Q3{"Xử lý sau có được phép<br/>và chấp nhận eventual consistency?"}
    Q3 -->|"Có"| M["Message / event bất đồng bộ<br/>xác định delivery và idempotency"]
    Q3 -->|"Không"| C2["Giữ lời gọi trong quy trình hiện tại<br/>hoặc làm rõ yêu cầu"]
    C --> B["Kiểm tra Dependency Rule<br/>và hợp đồng dữ liệu"]
    R --> B
    M --> B
    C2 --> B
~~~

Đây là **gợi ý thiết kế ban đầu**, không phải thuật toán cố định. Ví dụ, ứng dụng có thể trả `202 Accepted` khi nhận một công việc lớn rồi xử lý qua queue; khi ấy yêu cầu kinh doanh đã chấp nhận kết quả chưa hoàn tất. Ngược lại, một lệnh qua message vẫn cần cơ chế phản hồi nếu bên gọi thực sự phải biết kết quả cuối cùng.

## 5. Khi nào gọi hàm trực tiếp?

**Gọi trực tiếp là lựa chọn mặc định hợp lý** giữa những thành phần ở cùng tiến trình, có chung vòng đời và cần kết quả ngay. Nó có đường đi rõ ràng, ít cơ chế vận hành và dễ debug theo call stack.

Ví dụ entity tự áp dụng quy tắc:

~~~typescript
// domain/course.ts
export class Course {
  constructor(
    public readonly id: string,
    private readonly published: boolean,
    private readonly enrollmentDeadlineMs: number
  ) {}

  ensureCanEnroll(nowMs: number): void {
    if (!this.published) throw new Error("COURSE_NOT_PUBLISHED");
    if (nowMs > this.enrollmentDeadlineMs) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}

// application/use-case.ts (trích phần quyết định)
course.ensureCanEnroll(nowMs);
~~~

Ở đây, tạo `ICoursePolicyInterface` chỉ để gọi đúng một method của `Course` thường không mang lại lợi ích. Use case **được phép phụ thuộc vào domain** theo Dependency Rule. Giữ lời gọi ngắn gọn giúp chủ đích của quy tắc dễ nhận ra.

Lời gọi trực tiếp cũng phù hợp với:

- Hàm thuần tính phí, đánh giá điều kiện, tạo value object.
- Use case gọi domain service thuộc cùng lớp trách nhiệm.
- Controller chuyển request thành input và gọi use case đã được composition root tạo sẵn.
- Presenter chuyển output DTO thành response JSON trong cùng luồng xử lý.

### Khi nào gọi trực tiếp bắt đầu có vấn đề?

- Use case gọi `new PrismaClient()` hoặc SQL trực tiếp: **vi phạm chiều phụ thuộc**.
- Controller lặp lại chính sách nghiệp vụ: **đặt sai nơi sở hữu quyết định**.
- Một hàm đồng bộ bên trong request gọi mạng nhiều lần: **gắn thời gian đáp ứng với độ trễ và lỗi của dịch vụ khác**.
- Luồng xử lý phải thực hiện một tác vụ không cần thiết cho kết quả ngay, ví dụ gửi email: **kéo dài latency và tạo điểm lỗi không cần thiết**.

Giải pháp không nhất thiết là message. Nếu chỉ có vấn đề phụ thuộc mã nguồn, **port/interface với lời gọi trực tiếp** thường đã đủ. Message chỉ có giá trị bổ sung khi nhu cầu về thời điểm xử lý, độ bền, tách vòng đời hoặc phân phối sự kiện thật sự xuất hiện.

## 6. Khi nào tạo interface/port?

Đặt interface tại ranh giới khi **vùng trong cần một khả năng do vùng ngoài thực hiện**, chẳng hạn tìm dữ liệu, lưu đăng ký, phát thông báo, gọi cổng thanh toán hoặc lấy thời gian hệ thống.

Ví dụ use case cần tìm khóa học và lưu đăng ký:

~~~typescript
// application/ports.ts
import type { Course } from "../domain/course";

export interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

export type SaveEnrollmentOutcome =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already-exists"; enrollmentId: string };

export interface EnrollmentRegistration {
  registerOnce(
    studentId: string,
    courseId: string
  ): Promise<SaveEnrollmentOutcome>;
}
~~~

Hai interface được diễn đạt bằng **nhu cầu ứng dụng**. `CourseCatalog` không nhắc PostgreSQL; `EnrollmentRegistration` nói rõ semantics “đăng ký đúng một lần cho cặp người học–khóa học” thay vì một lời gọi chung chung `save()`.

Adapter có thể hiện thực hợp đồng:

~~~typescript
// adapters/postgres-enrollment-registration.ts
import type {
  EnrollmentRegistration,
  SaveEnrollmentOutcome
} from "../application/ports";

export class PostgresEnrollmentRegistration
  implements EnrollmentRegistration {
  constructor(private readonly db: SqlDatabase) {}

  async registerOnce(
    studentId: string,
    courseId: string
  ): Promise<SaveEnrollmentOutcome> {
    // Sử dụng transaction/unique constraint để tránh ghi trùng.
    return this.db.registerEnrollmentAtomically(studentId, courseId);
  }
}
~~~

Trong ví dụ, `SqlDatabase` là kiểu phụ trợ của adapter với method phù hợp; implementation cụ thể phải bảo đảm hợp đồng, ví dụ unique constraint `(student_id, course_id)` và thao tác nguyên tử. Mã minh họa lược bỏ cách kết nối và câu SQL.

Composition root tạo `PostgresEnrollmentRegistration` rồi đưa vào use case. **Use case không import class adapter**. Nếu chuyển database, có thể viết implementation mới với cùng semantics. Khi test, có thể truyền fake port trong bộ nhớ.

### Interface có giá trị khi nào?

Một interface thường có ích nếu:

1. Cần đảo ngược phụ thuộc giữa chính sách và hạ tầng.
2. Có nhiều implementation hợp lệ (thật, fake, bộ nhớ, nhà cung cấp khác).
3. Hợp đồng cần được kiểm thử hoặc giữ ổn định trong khi chi tiết bên ngoài thay đổi.
4. Muốn thể hiện một nhu cầu rõ ràng của use case thay vì tiết lộ API của thư viện.

Không cần tạo interface cho mọi entity, value object hoặc hàm thuần. Nếu interface chỉ sao chép một implementation và không bảo vệ ranh giới nào, nó có thể tăng gián tiếp và làm mã khó đọc hơn.

### Đặt interface ở đâu?

Với **outbound port** (use case cần lưu dữ liệu hoặc gửi yêu cầu ra ngoài), interface thường nằm ở **application** hoặc một vùng trong thích hợp với nhu cầu tiêu thụ. Adapter phụ thuộc vào hợp đồng này.

Với **inbound port**, use case có thể chính là class được controller gọi hoặc có interface do application công bố nếu nhiều entry point cần chung hợp đồng. Không bắt buộc luôn có `IUseCase` riêng. Điều phải giữ là controller thuộc vòng ngoài và domain/application không tham chiếu ngược đến controller.

## 7. Khi nào chọn message?

Message có ích khi một thành phần cần thông báo **một việc đã xảy ra** hoặc yêu cầu **một công việc có thể xử lý sau**, đặc biệt nếu bên nhận có vòng đời độc lập và bên gửi không cần kết quả tức thời.

Ví dụ: sau khi đăng ký khóa học thành công, hệ thống cần gửi email chào mừng và cập nhật báo cáo. Hai tác vụ này có thể diễn ra sau khi response đăng ký được trả về. Chúng không nên khiến việc đăng ký thất bại chỉ vì máy chủ email tạm ngừng.

### Phân biệt ba kiểu tương tác thường gặp

| Kiểu | Ý nghĩa | Ví dụ | Cách hiểu kết quả |
| --- | --- | --- | --- |
| **Command** | Yêu cầu bên nhận thực hiện một hành động; có bên chịu trách nhiệm chính. | `SendEnrollmentConfirmation` | Đưa vào queue chỉ có nghĩa hệ thống nhận việc; chưa chứng minh đã gửi email. |
| **Event** | Thông báo một sự thật nghiệp vụ đã xảy ra. | `EnrollmentCreated` | Bên nhận có thể cập nhật read model, gửi thư hoặc chạy thống kê. |
| **Query/request–response** | Hỏi dữ liệu hoặc yêu cầu kết quả ngay. | “Khóa học này còn chỗ không?” | Thường phù hợp với lời gọi đồng bộ; có thể dùng RPC/HTTP qua adapter. |

Một **event** nên đặt tên ở thì đã xảy ra, ví dụ `EnrollmentCreated`, và không sai khiến một consumer cụ thể. Một **command** như `SendEnrollmentConfirmation` thể hiện chủ đích giao việc. Sự khác biệt quan trọng vì nó quyết định quyền sở hữu hợp đồng, cơ chế retry và cách xử lý thất bại.

### Message không tự bảo đảm “đã xử lý”

`publish(event)` trả thành công chỉ có thể cho biết publisher hoặc broker đã chấp nhận message, tùy hợp đồng cụ thể. Nó **không mặc nhiên** có nghĩa consumer đã xử lý xong. Nếu người dùng phải nhận kết quả trước khi hoàn thành giao dịch, cần thiết kế response/acknowledgement rõ ràng hoặc chọn lời gọi đồng bộ.

Sử dụng queue còn kéo theo những quyết định:

- Chấp nhận message đến trễ, đến lặp, hoặc có thể không theo thứ tự mong muốn hay không.
- Bên gửi và bên nhận có thể xử lý lại như thế nào.
- Có cần retry, dead-letter queue và khả năng quan sát các lỗi tồn đọng không.
- Khi schema message đổi, consumer cũ vẫn đọc được hay cần version mới.
- Một nghiệp vụ chạy qua nhiều service sẽ phối hợp trạng thái và bù trừ ra sao.

## 8. Ví dụ hoàn chỉnh: đồng bộ để đăng ký, message để thông báo

Xây dựng tính năng **Đăng ký khóa học** theo hai yêu cầu độc lập:

**Yêu cầu A:** Người học phải biết ngay rằng đã đăng ký hay đã tồn tại đăng ký. Hệ thống không chấp nhận hai bản ghi trùng.

**Yêu cầu B:** Email xác nhận được gửi sau, có thể retry nếu nhà cung cấp email bị lỗi. Không đòi email phải gửi xong trước khi trả kết quả A.

### 8.1. Domain chỉ quyết định chính sách

~~~typescript
// domain/course.ts
export type CourseStatus = "draft" | "published" | "archived";

export class Course {
  constructor(
    public readonly id: string,
    private readonly status: CourseStatus,
    private readonly closeAtMs: number
  ) {}

  assertOpenForEnrollment(nowMs: number): void {
    if (this.status !== "published") {
      throw new Error("COURSE_NOT_PUBLISHED");
    }
    if (nowMs > this.closeAtMs) {
      throw new Error("ENROLLMENT_CLOSED");
    }
  }
}
~~~

Domain nhận một thời điểm và quyết định có được đăng ký không. Nó không import queue, thư viện email, web framework hay ORM.

### 8.2. Use case điều phối qua port

~~~typescript
// application/enroll-student.ts
import type { Course } from "../domain/course";

export interface CourseCatalog {
  findById(id: string): Promise<Course | null>;
}

export interface EnrollmentWriter {
  // Nếu tạo mới, phải ghi bản ghi đăng ký và một sự kiện
  // EnrollmentCreated vào outbox trong CÙNG transaction.
  // Nếu đã tồn tại, không ghi thêm sự kiện tạo mới.
  saveIfAbsentAndRecordEvent(input: {
    studentId: string;
    courseId: string;
  }): Promise<
    | { status: "created"; enrollmentId: string }
    | { status: "already-exists"; enrollmentId: string }
  >;
}

export interface Clock {
  nowMs(): number;
}

export class EnrollStudent {
  constructor(
    private readonly courses: CourseCatalog,
    private readonly enrollments: EnrollmentWriter,
    private readonly clock: Clock
  ) {}

  async execute(input: { studentId: string; courseId: string }) {
    if (!input.studentId.trim() || !input.courseId.trim()) {
      throw new Error("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");

    course.assertOpenForEnrollment(this.clock.nowMs());

    return this.enrollments.saveIfAbsentAndRecordEvent({
      studentId: input.studentId,
      courseId: course.id
    });
  }
}
~~~

Use case vẫn được gọi bằng method trực tiếp từ controller và vẫn nhận kết quả ngay. `CourseCatalog` và `EnrollmentWriter` là các port do phía application định nghĩa. Kỹ thuật **outbox** xuất hiện như một yêu cầu về **hợp đồng nguyên tử** của port, không khiến use case biết broker hay mã SQL cụ thể.

### 8.3. Persistence adapter bảo vệ transaction và outbox

~~~text
BEGIN TRANSACTION
    INSERT enrollment IF ABSENT
    IF created:
        INSERT outbox_event(type="EnrollmentCreated", payload=...)
COMMIT

RETURN { status: "created" hoặc "already-exists", enrollmentId }
~~~

Đây là **mã giả**: adapter hiện thực bằng cơ chế transaction của database đang dùng. Unique constraint trên cặp `(student_id, course_id)` giúp ngăn hai request đồng thời tạo đăng ký trùng. Bản ghi outbox chỉ được tạo khi đăng ký mới được lưu thành công.

**Vì sao không “ghi DB xong thì publish event” theo hai thao tác rời?** Nếu tiến trình dừng ngay sau khi commit DB nhưng trước khi gửi message, đăng ký vẫn tồn tại mà sự kiện có thể mất. Transactional outbox ghi sự kiện cần phát vào cùng transaction với dữ liệu. Sau commit, một publisher/relay độc lập đọc outbox và gửi tới broker, có thể retry khi thất bại.

Outbox giảm nguy cơ **mất sự kiện giữa commit và publish**, nhưng không mặc nhiên tạo delivery đúng một lần: relay có thể gửi lại nếu đã publish nhưng chưa đánh dấu outbox là hoàn tất. Consumer cần xử lý trùng an toàn.

### 8.4. Schema message được version hóa

~~~json
{
  "eventId": "evt-7b",
  "eventType": "EnrollmentCreated",
  "version": 1,
  "occurredAt": "2026-12-10T10:00:00Z",
  "data": {
    "enrollmentId": "enr-42",
    "studentId": "stu-17",
    "courseId": "course-9"
  }
}
~~~

Message chỉ chứa những dữ liệu đủ để consumer nhận diện sự kiện và thực hiện trách nhiệm của mình. Nếu email service cần địa chỉ nhận, nó có thể truy vấn nguồn có quyền truy cập phù hợp; không nên mặc định sao chép toàn bộ thông tin cá nhân hoặc ORM record vào message.

`eventId` hỗ trợ **deduplication**, `eventType` phân biệt ý nghĩa, `version` quản lý thay đổi schema. Nếu consumer phải duy trì đúng thứ tự theo một enrollment, thiết kế thêm khóa phân vùng hoặc cơ chế kiểm tra phiên bản trạng thái; **không nên giả định tất cả message toàn hệ thống luôn đến đúng thứ tự**.

### 8.5. Luồng tổng thể

~~~mermaid
sequenceDiagram
    actor S as Người học
    participant H as HTTP Controller
    participant U as EnrollStudent
    participant D as Domain Course
    participant P as EnrollmentWriter / Adapter
    participant DB as Database + Outbox
    participant R as Outbox Relay
    participant B as Broker
    participant C as Email Consumer

    S->>H: POST /enrollments
    H->>U: execute(input)
    U->>D: assertOpenForEnrollment(nowMs)
    D-->>U: OK hoặc lỗi miền
    U->>P: saveIfAbsentAndRecordEvent(input)
    P->>DB: transaction: enrollment + outbox
    DB-->>P: commit / outcome
    P-->>U: created / already-exists
    U-->>H: kết quả đăng ký
    H-->>S: 201 hoặc 200
    R->>DB: đọc outbox chưa phát
    DB-->>R: EnrollmentCreated
    R->>B: publish event
    B-->>C: nhận event (có thể lặp)
    C->>C: dedup eventId + gửi email
~~~

Trong ví dụ, response cho người học được trả sau khi transaction đăng ký commit, **không phải sau khi email gửi thành công**. Khi trạng thái “đã đăng ký” cần có hiệu lực ngay, điểm commit DB là mốc nhất quán. Email và báo cáo có thể đồng bộ sau theo mô hình **eventual consistency**.

### 8.6. Trường hợp nào không nên dùng message ở đây?

Nếu yêu cầu nghiệp vụ là “chỉ xác nhận hoàn tất đăng ký khi một dịch vụ thanh toán đã phê duyệt”, ứng dụng phải xác định kết quả thanh toán trước hoặc quản lý một trạng thái chờ và tiến trình bù trừ rõ ràng. Chỉ phát event `PaymentRequested` rồi trả ngay `enrolled` có thể diễn đạt sai trạng thái thật.

Nếu hệ thống nhỏ và việc gửi email không yêu cầu retry đáng tin cậy, lời gọi trực tiếp qua `NotificationSender` port có thể đơn giản hơn. Khi yêu cầu vận hành thay đổi, có thể thay adapter hoặc triển khai message mà vẫn giữ được ranh giới domain–application.

## 9. Chọn hợp đồng theo kết quả mà bên gọi cần

Thiết kế boundary bắt đầu bằng câu hỏi **bên gọi phải hiểu điều gì để tiếp tục?** Không nên chọn cơ chế chỉ vì tên công nghệ đang phổ biến.

### 9.1. Hợp đồng đồng bộ

Một use case cần dữ liệu để ra quyết định nên có hợp đồng thể hiện kết quả:

~~~typescript
interface CourseCatalog {
  findById(courseId: string): Promise<Course | null>;
}

type EnrollmentOutcome =
  | { status: "enrolled"; enrollmentId: string }
  | { status: "already-enrolled"; enrollmentId: string };
~~~

Trong interface này, `Promise` chỉ cho biết phía gọi chờ một kết quả có thể bất đồng bộ ở runtime. Nó **không có nghĩa lời gọi đã thành message**. Nếu implementation gọi một API từ xa, cần quy định timeout, lỗi có thể retry và độ nhất quán dữ liệu trả về.

### 9.2. Hợp đồng message

Một event nên mô tả **điều đã xảy ra**, có tên ổn định và dữ liệu cần thiết:

~~~typescript
type EnrollmentCreatedV1 = {
  eventId: string;
  eventType: "EnrollmentCreated";
  version: 1;
  occurredAt: string;
  data: {
    enrollmentId: string;
    studentId: string;
    courseId: string;
  };
};
~~~

Consumer không nên cần biết tên bảng SQL hoặc class nội bộ của publisher. Đưa nguyên ORM entity vào message có thể khiến một lần refactor database làm hỏng nhiều consumer.

### 9.3. Message dạng command và event khác nhau về quyền sở hữu

Ví dụ command `IssueCertificate` nhằm yêu cầu một bộ phận có thẩm quyền cấp chứng nhận; event `CertificateIssued` cho biết chứng nhận đã được cấp. Không nên xem hai tên này là tương đương:

- Command có thể thất bại vì **không đủ điều kiện** hoặc lỗi xử lý; cần trạng thái và cách báo kết quả nếu người gửi quan tâm.
- Event là thông báo **đã xảy ra**; consumer không “từ chối” sự kiện đó, nhưng có thể xử lý lỗi riêng.
- Cả hai đều cần quản lý trùng lặp và thay đổi schema khi truyền qua broker.

## 10. Đổi cơ chế giao tiếp nhưng vẫn giữ Dependency Rule

Một use case ban đầu gọi API đồng bộ qua port:

~~~typescript
interface NotificationSender {
  sendEnrollmentEmail(input: EnrollmentEmail): Promise<void>;
}
~~~

Nếu sản phẩm quyết định chuyển email sang xử lý nền, có hai hướng hợp lệ:

1. **Giữ hợp đồng khi semantics không đổi ở góc nhìn use case:** adapter mới nhận yêu cầu và ghi bền tác vụ vào queue; `sendEnrollmentEmail` lúc này cần được đổi tên hoặc mô tả rõ rằng nó chỉ xác nhận **đã xếp việc**, tránh gây hiểu nhầm là email đã được gửi.
2. **Thay hợp đồng để thể hiện semantics mới:** application ghi nhận `EnrollmentCreated` qua outbox; email consumer tự phản ứng với event. Cách này tốt khi nhiều chức năng độc lập cùng quan tâm sự kiện.

Điểm cần bảo vệ là **ý nghĩa hợp đồng**. Interface giữ nguyên chữ ký nhưng thay “đã gửi email” thành “đã đưa vào queue” mà không cập nhật tên, tài liệu hoặc test sẽ tạo lỗi nghiệp vụ tinh vi dù Dependency Rule vẫn đúng về imports.

### Boundary là nơi chuyển đổi dữ liệu

Khi một request HTTP đi vào use case, controller chuyển body thành input DTO. Khi use case gọi database port, adapter chuyển kiểu ứng dụng thành bản ghi persistence. Khi phát event, publisher chuyển domain/application event thành schema công khai và version hóa.

~~~mermaid
flowchart LR
    Req["HTTP JSON"] --> Ctrl["HTTP Adapter"]
    Ctrl --> Input["EnrollInput"]
    Input --> UC["EnrollStudent"]
    UC --> Output["EnrollResult"]
    Output --> Pres["HTTP Presenter"]
    Pres --> Resp["HTTP JSON"]
    UC --> Port["EnrollmentWriter Port"]
    Impl["Persistence Adapter"] -.-> Port
    Impl --> Store[("Database / Outbox")]
~~~

**Không truyền thẳng** `Express.Request`, `Prisma.Model`, SQL transaction object hoặc broker message handle vào entity/use case chỉ để tiết kiệm bước ánh xạ. Những kiểu dữ liệu ấy ràng buộc chính sách với chi tiết của vòng ngoài.

## 11. Ma trận gợi ý theo loại ranh giới

| Ranh giới và tình huống | Lựa chọn thường hợp lý | Lý do | Cần chú ý |
| --- | --- | --- | --- |
| Entity → value object/domain policy cùng process | **Lời gọi hàm trực tiếp** | Đơn giản; quy tắc cần kết quả ngay; cùng lớp trách nhiệm | Giữ hàm thuần, bảo vệ bất biến |
| Use case → entity | **Gọi method trực tiếp** | Phụ thuộc hướng vào domain là hợp lệ | Domain không import use case |
| HTTP controller → use case | **Gọi `execute` trực tiếp** qua đối tượng đã inject | Cùng tiến trình, cần kết quả hiện tại | Controller chỉ đổi DTO và response |
| Use case → database | **Port/interface + lời gọi method** | Đảo ngược phụ thuộc; đổi DB hoặc fake trong test | Semantics lưu, transaction và lỗi |
| Use case → cổng thanh toán cần kết quả ngay | **Port + request/response adapter** | Quy trình cần kết quả phê duyệt | Timeout, retry, idempotency, kết quả không chắc chắn |
| Đăng ký thành công → gửi email sau | **Event/outbox + consumer** khi cần tin cậy | Không chặn luồng chính; có thể retry | At-least-once, dedup, giám sát backlog |
| Bộ phận A yêu cầu B xử lý một công việc nền | **Command message** | Tách thời gian và khả năng xử lý | Ai sở hữu command, ack và trạng thái công việc |
| Hệ thống khác cần dữ liệu để ra quyết định ngay | **Query/request–response qua adapter** | Cần câu trả lời hiện tại | Network failure, cache, khả năng sẵn sàng |
| Nhiều bounded context quan tâm “khóa học được công bố” | **Domain/integration event** có schema | Giảm phụ thuộc trực tiếp giữa publisher và consumer | Versioning, quyền sở hữu dữ liệu, eventual consistency |
| Hàm thuần tính giá trị từ dữ kiện đã có | **Lời gọi trực tiếp** | Không có I/O hoặc lý do tách thời điểm | Tránh tạo abstraction thừa |

Ma trận này không cấm một cách khác; nó yêu cầu lý do cụ thể cho lựa chọn đó.

## 12. Các rủi ro kỹ thuật và bảo đảm cần nói rõ

### 12.1. Đồng bộ không đồng nghĩa với đơn giản khi đi qua mạng

Một lời gọi hàm cục bộ có stack và chi phí rõ ràng; một adapter gọi API từ xa còn có timeout, lỗi kết nối, response thất lạc và retry. Sau khi timeout, bên gọi có thể **không biết** bên nhận đã xử lý thành công hay chưa.

Vì vậy, những command có side effect qua mạng nên cân nhắc **idempotency key**, truy vấn trạng thái hoặc cơ chế hòa giải. Retry mù một thao tác thanh toán có thể gây xử lý trùng.

### 12.2. Message bất đồng bộ kéo theo tính nhất quán cuối cùng

Khi consumer xử lý muộn, dữ liệu phản ánh bên nhận có thể chậm hơn trạng thái đã commit ở nguồn. UI và API cần mô tả trạng thái hợp lý như `pending`, `completed` hoặc `failed` khi người dùng cần theo dõi.

Không nên trả một kết quả “đã hoàn tất” chỉ vì message đã được đưa vào queue nếu nghiệp vụ thực tế vẫn đang chờ xử lý.

### 12.3. Delivery, trùng lặp, thứ tự và transaction

Một số broker hỗ trợ acknowledgment và retry, nhưng quy tắc cụ thể khác nhau theo sản phẩm và cấu hình. Thiết kế thường cần chuẩn bị cho **at-least-once delivery**:

- Gán `eventId` hoặc business idempotency key ổn định.
- Consumer ghi nhận ID đã xử lý hoặc dùng thao tác upsert an toàn.
- Retry với backoff và giới hạn; chuyển message lỗi dai dẳng sang dead-letter queue hoặc cơ chế xử lý sự cố.
- Quy định thứ tự theo thực thể nếu quy trình cần thứ tự; không giả định thứ tự toàn cục.
- Dùng transactional outbox nếu cần lưu nghiệp vụ và ý định phát sự kiện cùng một transaction.

“Exactly once” thường không phải bảo đảm đầu cuối đơn giản khi đi qua database, broker và dịch vụ ngoại vi. Nên thiết kế **kết quả nghiệp vụ có thể đạt tính đúng đắn khi xử lý lặp**.

### 12.4. Quan sát và thay đổi hợp đồng

Khi message được xử lý ngoài request gốc, hệ thống cần log có `correlationId`/`eventId`, metric độ trễ queue, retry count và lỗi consumer. Khi thay schema, ưu tiên thay đổi tương thích hoặc version mới; không thay tên/trường với giả định tất cả subscriber sẽ cập nhật cùng lúc.

Với port interface, đổi chữ ký có thể được compiler hoặc test chỉ ra ở các adapter trong cùng repository. Với message giữa các service triển khai độc lập, cần quản lý tương thích tại runtime và kiểm thử contract giữa producer–consumer.

## 13. Kiểm thử theo đúng loại ranh giới

Ba lựa chọn giao tiếp dẫn đến các loại kiểm thử khác nhau:

| Cần chứng minh | Kiểm thử phù hợp |
| --- | --- |
| Domain từ chối đăng ký khi khóa học đã đóng | Unit test gọi trực tiếp method trên entity, không database |
| Use case gọi port lưu sau khi kiểm tra hợp lệ | Unit test với fake `CourseCatalog` và fake `EnrollmentWriter` |
| Adapter PostgreSQL thực hiện chính xác `registerOnce` | Integration test với database thật, gồm trường hợp gọi đồng thời |
| Outbox chỉ sinh event khi đăng ký tạo mới | Transaction/integration test kiểm tra enrollment và outbox cùng commit/rollback |
| Consumer xử lý event hai lần mà không gửi kết quả trùng ngoài ý muốn | Consumer test với cùng `eventId` được nhận lặp |
| Schema event thay đổi không làm hỏng consumer | Contract test với các phiên bản hỗ trợ |
| Hướng import tuân thủ Dependency Rule | Architecture test/lint kiểm tra application/domain không import adapter/framework |

### Unit test cho ranh giới use case

~~~typescript
// Minh họa: không cần database hay broker thật.
import { strict as assert } from "node:assert";

const calls: string[] = [];
const courseCatalog = {
  async findById(id: string) {
    calls.push("find-course");
    return new Course(id, true, 2000);
  }
};
const enrollmentWriter = {
  async saveIfAbsentAndRecordEvent(input: {
    studentId: string;
    courseId: string;
  }) {
    calls.push("save-enrollment");
    return { status: "created" as const, enrollmentId: "enr-42" };
  }
};
const clock = { nowMs: () => 1000 };

const useCase = new EnrollStudent(courseCatalog, enrollmentWriter, clock);
const result = await useCase.execute({
  studentId: "student-17",
  courseId: "course-9"
});

assert.deepEqual(result, { status: "created", enrollmentId: "enr-42" });
assert.deepEqual(calls, ["find-course", "save-enrollment"]);
~~~

Đoạn test giả định `Course` và `EnrollStudent` từ các đoạn code trên đã được import. Nó chứng minh luồng điều phối mà không cần khởi động framework. Tuy nhiên, test với fake **không xác minh transaction/outbox trong adapter**; việc đó cần integration test.

### Kiểm thử message cần tập trung hành vi

Đừng chỉ kiểm tra “handler đã được gọi”. Với message, các trường hợp có giá trị hơn là: nhận một event hai lần; consumer thất bại rồi retry; nhận message sai version; publisher crash sau commit; consumer xử lý sự kiện cũ sau sự kiện mới. Các bài test này xác nhận đúng ranh giới và những bảo đảm thực tế mà hệ thống đưa ra.

## 14. Lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Tạo interface cho mọi class, kể cả hàm thuần nội bộ | Nhiều abstraction nhưng không bảo vệ dependency nào | Dùng gọi trực tiếp trong cùng miền; tạo port tại ranh giới thực |
| Use case import `PostgresEnrollmentStore` | Chi tiết hạ tầng đi vào application | Interface ở phía trong, adapter implement |
| Đưa mọi bước của một quy trình đơn giản qua event bus | Luồng khó theo dõi, tăng trạng thái trung gian và xử lý lỗi | Giữ lời gọi trực tiếp cho các bước cần kết quả ngay |
| Gửi email trong transaction đăng ký | Thời gian giữ transaction dài, lỗi mạng gây rollback không mong muốn | Ghi outbox trong transaction rồi phát sau commit |
| Ghi DB và publish message tách rời mà không xử lý điểm lỗi giữa hai thao tác | Có thể mất event dù nghiệp vụ đã commit | Transactional outbox hoặc cơ chế nhất quán được thiết kế rõ |
| Xem “publish thành công” là “consumer hoàn tất” | Trả trạng thái sai cho người dùng | Phân biệt accepted, pending và completed |
| Event chứa nguyên ORM object | Consumer bị buộc vào schema và triển khai database | Dùng schema integration event có version và dữ liệu tối thiểu |
| Consumer không xử lý message lặp | Gửi thông báo hoặc cập nhật dữ liệu nhiều lần | Idempotency/dedup theo event ID hoặc business key |
| Gọi RPC qua mạng như gọi hàm local không có timeout | Treo request, lỗi dây chuyền | Timeout, retry có kiểm soát, circuit breaker khi phù hợp |
| Đổi nghĩa port từ “đã thực hiện” sang “đã xếp hàng” nhưng giữ tên cũ | Code vẫn chạy nhưng hợp đồng nghiệp vụ bị hiểu sai | Đặt tên và output theo semantics mới; cập nhật test |

## 15. Quy trình chọn cơ chế cho một tính năng mới

1. **Mô tả mục tiêu nghiệp vụ:** người dùng hoặc hệ thống cần biết kết quả nào và tại thời điểm nào?
2. **Xác định phần sở hữu chính sách:** entity/domain policy quyết định quy tắc, use case điều phối các bước.
3. **Vẽ ranh giới trách nhiệm và deployment:** lớp nào ở cùng tiến trình, thành phần nào dùng database/API hoặc triển khai độc lập?
4. **Chọn lời gọi trực tiếp ở nơi đủ đơn giản:** đặc biệt với domain logic thuần và thao tác cần kết quả tức thời.
5. **Thêm port cho phụ thuộc hướng ra ngoài:** định nghĩa interface và semantics ở bên tiêu thụ; adapter bên ngoài hiện thực.
6. **Chỉ chọn message khi chấp nhận xử lý tách thời điểm:** xác nhận eventual consistency, retry, ack và người chịu trách nhiệm xử lý.
7. **Quy định tính nhất quán:** transaction cục bộ, unique constraint; nếu có message sau commit, xem xét outbox và idempotency.
8. **Thiết kế dữ liệu qua boundary:** DTO/schema riêng, mã lỗi có ý nghĩa, versioning khi trao đổi giữa các service.
9. **Kiểm thử hợp đồng và failure mode:** fake port cho use case, integration test cho adapter, test duplicate/ordering cho message.
10. **Review Dependency Rule:** không có import từ domain/application vào adapter hoặc công nghệ cụ thể ở ngoài.

## 16. Tình huống luyện tập

**Tình huống 1 — Kiểm tra điều kiện học.** Use case đã tải `Course` và `StudentProgress`. Cần quyết định có thể mở bài tiếp theo không. Nên dùng interface, method trực tiếp hay event?

**Gợi ý:** Domain policy hoặc method trực tiếp nếu dữ kiện đã có và cần kết quả ngay. Không có lý do tạo message; port chỉ cần nếu chính sách phải truy cập một nguồn dữ liệu bên ngoài.

**Tình huống 2 — Đổi database.** `EnrollStudent` đang gọi trực tiếp Prisma client. Cần thay đổi gì để theo Dependency Rule?

**Gợi ý:** Application định nghĩa `EnrollmentWriter` port với semantics rõ; adapter Prisma hiện thực port; composition root inject implementation vào use case. Vẫn là lời gọi method, nhưng phụ thuộc source đã hướng vào trong.

**Tình huống 3 — Cấp chứng nhận sau khi đủ điều kiện.** Người dùng bấm “Cấp chứng nhận” và bắt buộc nhận kết quả hợp lệ hoặc bị từ chối ngay. Có nên chỉ phát `CertificateIssueRequested` rồi trả “đã cấp”?

**Gợi ý:** Không. Có thể xử lý đồng bộ và trả kết quả thực, hoặc thay đổi hợp đồng UI thành “đã nhận yêu cầu, đang xử lý” nếu cần queue. Trạng thái thông báo phải khớp với nghĩa nghiệp vụ.

**Tình huống 4 — Gửi nhiều thông báo hậu đăng ký.** Email, hệ thống phân tích và dịch vụ gợi ý khóa học đều cần biết khi người học đăng ký thành công, nhưng không cần kết quả để hoàn thành đăng ký.

**Gợi ý:** Một integration event `EnrollmentCreated` được phát sau commit qua outbox là ứng viên tốt. Mỗi consumer xử lý riêng, có dedup và schema ổn định.

**Tình huống 5 — Email consumer nhận cùng một event hai lần.** Vì sao điều đó có thể xảy ra và cần làm gì?

**Gợi ý:** Broker/relay có thể giao lại sau lỗi hoặc sau khi chưa kịp ack; thiết kế consumer idempotent, ghi nhận `eventId` hoặc dùng business key để tránh thực hiện tác dụng phụ lặp không mong muốn.

**Tình huống 6 — Interface có đúng chữ ký nhưng đổi ý nghĩa.** Adapter cũ trả về sau khi gửi email xong; adapter mới trả về ngay khi đưa vào queue. Có cần cập nhật use case không?

**Gợi ý:** Cần xem lại hợp đồng nghiệp vụ. Nếu use case phụ thuộc vào việc “đã gửi”, adapter mới không thỏa hợp đồng dù type giống nhau. Có thể chuyển sang kết quả `queued`, đổi tên port hoặc thiết kế event/outbox để thể hiện trạng thái mới.

## 17. Ghi nhớ

**Gọi hàm** thích hợp khi cần thực hiện hành vi và nhận kết quả rõ ràng, đặc biệt giữa các thành phần trong cùng tiến trình. **Interface/port** dùng để kiểm soát phụ thuộc và bảo vệ phần trong trước implementation bên ngoài; nó hoàn toàn có thể được gọi bằng method trực tiếp. **Message** phù hợp khi cần tách thời điểm hoặc nơi xử lý và nghiệp vụ chấp nhận một mô hình hoàn tất bất đồng bộ.

Sự lựa chọn đúng không chỉ dựa vào “cùng process hay khác process”, mà còn dựa trên **ý nghĩa kết quả, ranh giới trách nhiệm, độ nhất quán, lỗi và khả năng vận hành**. Clean Architecture giữ chính sách ổn định bằng Dependency Rule, còn thiết kế boundary tốt bảo đảm rằng mỗi lời gọi hay thông điệp có một hợp đồng đúng với điều hệ thống thật sự cam kết.
