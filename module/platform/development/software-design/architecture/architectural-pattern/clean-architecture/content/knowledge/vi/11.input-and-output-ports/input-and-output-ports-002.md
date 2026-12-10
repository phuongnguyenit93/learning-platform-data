# Output port cho lưu trữ, thanh toán, thông báo và các nhu cầu ra ngoài

## 1. Output port giải quyết vấn đề gì?

Trong nền tảng học tập, một Use Case **đăng ký khóa học có thanh toán** phải làm việc với nhiều thứ nằm ngoài chính sách nghiệp vụ: đọc khóa học từ cơ sở dữ liệu, lưu đơn đăng ký, tạo phiên thanh toán và yêu cầu gửi hướng dẫn cho học viên. Nếu Use Case import trực tiếp Prisma, HTTP SDK của cổng thanh toán hay API gửi email, các quyết định công nghệ sẽ trộn với quy trình đăng ký.

**Output port** theo nghĩa **outbound port / driven port** là hợp đồng do phía bên trong kiến trúc sở hữu để nói rõ: *“Tôi cần khả năng này từ thế giới bên ngoài; tôi không cần biết khả năng ấy được cung cấp bằng công nghệ nào.”* Hợp đồng có thể là interface, protocol hoặc một kiểu hàm tùy ngôn ngữ và thiết kế.

Ví dụ:

- Use Case cần **lưu một đăng ký duy nhất**, không cần biết database là PostgreSQL hay MongoDB.
- Use Case cần **tạo đường dẫn thanh toán** cho một khoản tiền đã được Domain xác định, không cần biết nhà cung cấp dùng REST hay gRPC.
- Use Case cần **ghi nhận yêu cầu thông báo** với mã chống trùng, không cần biết adapter dùng email, message broker hay dịch vụ thông báo khác.
- Use Case cần **đọc danh mục khóa học, kiểm tra trạng thái học viên, lấy thời gian và sinh ID**, cũng có thể thông qua các output port thích hợp.

Đây là một phần của **Dependency Rule** trong Clean Architecture: Use Case phụ thuộc vào abstraction ở phía trong; adapter nằm ngoài phụ thuộc vào abstraction ấy để hiện thực. Nhờ vậy chính sách nghiệp vụ không phải thay đổi chỉ vì giao diện, cơ sở dữ liệu, framework hoặc SDK thay đổi.

Sau bài học, người đọc có thể:

1. Phân biệt input port, output port dùng cho hệ thống ngoài và output boundary dành cho presenter.
2. Thiết kế hợp đồng outbound cho lưu trữ, thanh toán, thông báo và các nhu cầu khác bằng ngôn ngữ của Use Case.
3. Chọn kiểu dữ liệu, kết quả, lỗi, thời gian và cam kết nhất quán phù hợp cho từng port.
4. Gắn implementation bằng adapter và composition root mà không làm Application import công nghệ.
5. Phân tích idempotency, transaction, outbox, timeout và kiểm thử ở các ranh giới.

## 2. Phân biệt ba khái niệm có thể bị gọi là “port”

Trong tài liệu Clean Architecture, tên **output port** đôi khi được dùng với hai nghĩa khác nhau. Cần nhận diện ngữ cảnh thay vì áp dụng một tên gọi máy móc.

| Khái niệm | Ai gọi? | Mục đích | Ví dụ |
| --- | --- | --- | --- |
| **Input port / input boundary** | Inbound adapter gọi vào Use Case | Công bố các thao tác ứng dụng có thể thực hiện | StartEnrollment.execute(input) |
| **Outbound port / driven port** | Use Case gọi tới một abstraction | Yêu cầu lưu trữ, thanh toán, thông báo, đồng hồ hoặc dịch vụ ngoài | EnrollmentStore, PaymentCheckout, NotificationDispatch |
| **Output boundary cho presenter** | Use Case gọi hợp đồng trình bày kết quả | Chuyển kết quả ứng dụng cho presenter mà không phụ thuộc UI | StartEnrollmentOutputBoundary.present(responseModel) |

Trong một số cách trình bày của Clean Architecture, **output port** chủ yếu chỉ **output boundary** mà presenter hiện thực. Trong Ports and Adapters/Hexagonal Architecture, **output port** thường được dùng cho **outbound/driven port**. Bài này tập trung vào nghĩa thứ hai theo đề bài: **những khả năng mà Application cần từ lưu trữ, thanh toán, thông báo và thế giới ngoài**.

Output boundary cho presenter vẫn có giá trị, nhưng **không nên đánh đồng presenter với PaymentGateway**. Presenter chuyển đổi dữ liệu ứng dụng thành dữ liệu hiển thị; PaymentGateway hiện thực một tác vụ tích hợp ra hệ thống thanh toán.

### 2.1. Hướng phụ thuộc và hướng gọi

Trong sơ đồ dưới, mũi tên **A → B** nghĩa là **mã nguồn A phụ thuộc vào B**, không phải thứ tự lời gọi lúc chạy.

~~~mermaid
flowchart TB
  subgraph OUTER["Lớp ngoài: Interface Adapters / Frameworks & Drivers"]
    WEB["HTTP Controller / Presenter"]
    DATABASE["Prisma Enrollment Adapter"]
    PAYMENT["Payment Provider Adapter"]
    NOTIFY["Notification Queue Adapter"]
    BOOT["Composition Root"]
  end
  subgraph APP["Application / Use Case"]
    INPUT["StartEnrollment Input Port"]
    UC["StartEnrollment Interactor"]
    STORAGE["EnrollmentStore Outbound Port"]
    PAYPORT["PaymentCheckout Outbound Port"]
    MESSAGE["NotificationDispatch Outbound Port"]
    COURSEPORT["CourseReader Outbound Port"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["CourseOffering Entity"]
  end
  WEB --> INPUT
  UC --> INPUT
  UC --> STORAGE
  UC --> PAYPORT
  UC --> MESSAGE
  UC --> COURSEPORT
  UC --> COURSE
  DATABASE --> STORAGE
  PAYMENT --> PAYPORT
  NOTIFY --> MESSAGE
  BOOT --> WEB
  BOOT --> DATABASE
  BOOT --> PAYMENT
  BOOT --> NOTIFY
  BOOT --> UC
  COURSEPORT --> COURSE
~~~

Trong runtime, StartEnrollment có thể gọi phương thức createCheckout trên một tham chiếu có kiểu PaymentCheckout. Đối tượng thực thi là adapter của nhà cung cấp thanh toán đã được **inject** tại composition root. Lời gọi có thể hướng ra ngoài; **phụ thuộc mã nguồn** vẫn hướng vào hợp đồng phía trong.

## 3. Nguyên tắc thiết kế một outbound port tốt

### 3.1. Phía cần hành vi sở hữu hợp đồng

Một Use Case phải ghi đăng ký chỉ cần một khả năng có ý nghĩa như **reservePendingEnrollment**. Nếu interface yêu cầu dùng PrismaClient, TransactionClient, Model hoặc tên bảng, Use Case đã bị buộc biết chi tiết lưu trữ.

Tương tự, khi cần khởi tạo thanh toán, hợp đồng nên dùng khái niệm **enrollmentId, amountVnd, idempotencyKey** chứ không bắt Use Case biết kiểu request của nhà cung cấp. Adapter có nhiệm vụ dịch dữ liệu giữa hai thế giới.

Quy tắc sở hữu hợp đồng có thể viết ngắn gọn:

> Application quyết định **cần hành vi và bảo đảm gì**; adapter quyết định **dùng công nghệ nào để đáp ứng**.

Không phải mọi interface đều mặc nhiên đúng Dependency Rule. Nếu interface PaymentCheckout nằm trong package hạ tầng mà Application phải import package ấy, chiều phụ thuộc vẫn sai.

### 3.2. Đặt tên theo khả năng và ngôn ngữ nghiệp vụ

| Hợp đồng gắn công nghệ | Hợp đồng hướng nhu cầu | Vì sao tốt hơn? |
| --- | --- | --- |
| PrismaEnrollmentRepository | EnrollmentStore | Không gắn ORM |
| StripePaymentClient | PaymentCheckout | Không gắn một nhà cung cấp |
| SendGridEmailApi | NotificationDispatch | Không gắn SDK cụ thể |
| HttpCourseService | CourseReader | Không buộc đọc bằng HTTP |
| RedisClockCache | Clock hoặc TimeSource | Nói rõ nhu cầu thời gian, không phải giải pháp kỹ thuật |

Một interface tên chung như GenericRepository<T> với hàng chục phương thức không tự động là thiết kế tốt. **Port hẹp theo Use Case** thường dễ hiểu, dễ mock và dễ kiểm tra contract hơn cổng CRUD quá lớn.

### 3.3. Chỉ truyền kiểu dữ liệu phía trong sở hữu

Các kiểu input/output của port phải phù hợp với ngôn ngữ Application hoặc Domain:

- Được: EnrollmentId, LearnerId, AmountVnd, payment reference, checkout URL, kết quả đã chuẩn hóa, mã lỗi ứng dụng.
- Nên tránh: Express.Request, HTTP.Response, Prisma row, webhook raw payload, SDK payment session object, SMTP transport hoặc database transaction context.
- Với tiền: xác định **đơn vị** (VND nguyên, minor units hoặc decimal), **tiền tệ**, cách làm tròn và giới hạn hợp lệ. Đừng để một adapter mặc định cents còn Use Case mặc định VND.
- Với thời gian: xác định timestamp, timezone, hạn hiệu lực và nguồn thời gian khi chúng ảnh hưởng nghiệp vụ.

**Đưa một DTO trung lập vào port không có nghĩa nó là Domain Entity.** Application có thể định nghĩa request/result DTO để hợp đồng gọn. Khi Domain Entity có hành vi quan trọng, port lưu trữ có thể trả Entity hoặc snapshot đã ánh xạ, nhưng không được làm rò rỉ model ORM.

### 3.4. Hợp đồng bao gồm cả ngữ nghĩa, không chỉ chữ ký

Hai implementation có cùng chữ ký TypeScript chưa chắc thay thế được nhau. Ví dụ:

~~~ts
interface EnrollmentStore {
  reserve(input: ReserveInput): Promise<ReserveResult>;
}
~~~

Hợp đồng thực tế còn phải làm rõ:

1. **Tính duy nhất:** một học viên có bao nhiêu đăng ký đối với cùng khóa học?
2. **Tính nguyên tử:** hai yêu cầu đồng thời có thể tạo hai bản ghi không?
3. **Giá bất biến:** nếu gọi lại cùng yêu cầu sau khi học phí thay đổi, tiền phải đóng là giá đã chốt hay giá mới?
4. **Idempotency:** gọi lại có trả cùng một kết quả mà không tạo tác dụng phụ mới không?
5. **Lỗi:** khi database không khả dụng hoặc mất kết nối sau khi commit, bên gọi có biết kết quả cuối cùng không?

Các cam kết này nên được ghi cùng port và có contract/integration test. **Interface không tự tạo ra tính nguyên tử**; adapter và hệ thống thật phải cung cấp cơ chế phù hợp.

## 4. Ba nhóm output port quan trọng

| Nhóm | Nhu cầu của Application | Hợp đồng gợi ý | Điều hạ tầng được quyền biết |
| --- | --- | --- | --- |
| **Lưu trữ** | Đọc khóa học, giữ chỗ, tạo đăng ký duy nhất, cập nhật trạng thái | CourseReader, EnrollmentStore | SQL/ORM/schema, khóa, transaction, indexes |
| **Thanh toán** | Tạo phiên checkout, đối soát trạng thái, hoàn tiền theo quyết định ứng dụng | PaymentCheckout, PaymentStatusReader, RefundGateway | API key, SDK, endpoint, retry, mã lỗi provider |
| **Thông báo** | Yêu cầu gửi thông điệp hoặc ghi nhận công việc cần gửi đáng tin cậy | NotificationDispatch, NotificationOutbox | Email/SMS/push provider, template transport, queue |

Ngoài ba nhóm này, Use Case có thể cần các cổng khác: StudentDirectory để lấy trạng thái học viên, Clock để xác định thời gian, IdGenerator để tạo mã, FileStorage, SearchIndex, FraudCheck, AuditLog hoặc dịch vụ chữ ký số. Không phải mọi dependency kỹ thuật đều cần interface riêng; chỉ thêm port khi có một **nhu cầu rõ ràng cần bảo vệ ở boundary**.

### 4.1. Port lưu trữ

Port lưu trữ nên nêu điều ứng dụng cần: **tìm thông tin, tạo duy nhất, cập nhật trạng thái có điều kiện, bảo đảm transaction**. Không nên lộ câu truy vấn SQL hoặc cú pháp include/join của ORM.

Một phương thức save chung chung có thể che giấu rủi ro:

~~~ts
// Dễ mơ hồ về contract:
save(enrollment: Enrollment): Promise<void>;

// Rõ ràng hơn về ý nghĩa:
reservePendingEnrollment(
  input: ReservePendingInput,
): Promise<ReservePendingResult>;
~~~

Với ví dụ thứ hai, hợp đồng có thể quy định **giữ nguyên giá đã chốt** và **tối đa một đăng ký cho cặp học viên/khóa học**. Hạ tầng có thể dùng unique constraint và giao dịch để bảo vệ các yêu cầu này.

### 4.2. Port thanh toán

PaymentCheckout không nên nhận trực tiếp đối tượng Card, số thẻ, token nhạy cảm hoặc model SDK nếu use case chỉ cần tạo phiên thanh toán. Payment adapter phải quản lý credentials, chuyển đơn vị tiền, xác nhận nhà cung cấp và xử lý lỗi theo contract.

**Cần phân biệt các thời điểm:**

- **Tạo checkout:** mới có hướng dẫn/link thanh toán, **chưa thể kết luận đã trả tiền**.
- **Thanh toán được xác nhận:** thông tin từ webhook hoặc kết quả đối soát đáng tin cậy chứng minh trạng thái giao dịch phù hợp.
- **Ghi nhận nghiệp vụ đã thanh toán:** Application cập nhật trạng thái Enrollment sau khi kiểm tra sự kiện đúng đơn, đúng tiền, đúng giao dịch và chưa xử lý trước đó.

Thành công của HTTP redirect hoặc việc provider trả checkout URL **không phải** bằng chứng tiền đã được thu.

### 4.3. Port thông báo

Hai hợp đồng sau mang ý nghĩa khác nhau:

~~~ts
// Yêu cầu gửi ngay; có thể thất bại khi nhà cung cấp không khả dụng.
send(message: Notification): Promise<void>;

// Chấp nhận một công việc thông báo để xử lý về sau.
enqueue(message: NotificationJob): Promise<void>;
~~~

**Enqueue thành công** chỉ chứng minh hệ thống tiếp nhận công việc theo contract, **không** chứng minh email đã đến hộp thư người nhận. Cần xác định rõ ai quản lý retry, dedupe key, dead-letter và thời hạn gửi.

Nếu thông báo phải chắc chắn được yêu cầu sau khi cập nhật trạng thái thanh toán, một **transactional outbox** thường thích hợp: ghi thay đổi trạng thái và sự kiện cần gửi **trong cùng giao dịch database**, rồi một worker chuyển sự kiện ra queue hoặc provider. Tách hai lời gọi I/O khác nhau trong Use Case **không tự động** tạo ra một giao dịch phân tán.

## 5. Ví dụ xuyên suốt: bắt đầu đăng ký khóa học có thanh toán

Giả sử người học đăng ký một khóa học thu phí. Chính sách sản phẩm:

1. Chỉ khóa học còn mở mới có thể tạo **đăng ký mới**.
2. Học phí dùng **VND nguyên**, không âm và phải là số nguyên an toàn.
3. Một học viên chỉ có một đăng ký cho cùng khóa học. Đăng ký đang chờ thanh toán có thể được truy cập lại.
4. Khi giữ chỗ lần đầu, hệ thống **chốt số tiền** vào bản đăng ký. Lần gọi lại không tự đổi số tiền đó.
5. Use Case có thể tạo một checkout cho đăng ký đang chờ thanh toán và yêu cầu gửi hướng dẫn.
6. Tạo checkout **không** chuyển trạng thái đăng ký sang **PAID**. Trạng thái thanh toán sẽ được xác nhận qua quy trình riêng.

Ví dụ này minh họa cách thiết kế output port. Nó **chưa phải quy trình thu tiền production hoàn chỉnh**: phần về giao dịch, đối soát, idempotency và bảo đảm thông báo được phân tích riêng ở các mục sau.

### 5.1. Domain Entity giữ chính sách của khóa học

~~~ts
// src/domain/course-offering.ts
export class DomainError extends Error {
  constructor(
    public readonly code: "INVALID_COURSE" | "REGISTRATION_CLOSED",
  ) {
    super(code);
    this.name = "DomainError";
  }
}

export class CourseOffering {
  constructor(
    public readonly id: string,
    public readonly tuitionVnd: number,
    private readonly acceptingEnrollment: boolean,
  ) {
    if (
      typeof id !== "string" || !id.trim() ||
      !Number.isSafeInteger(tuitionVnd) || tuitionVnd < 0
    ) {
      throw new DomainError("INVALID_COURSE");
    }
  }

  assertCanEnroll(): void {
    if (!this.acceptingEnrollment) {
      throw new DomainError("REGISTRATION_CLOSED");
    }
  }
}
~~~

Entity biết thế nào là khóa học mở và học phí hợp lệ, nhưng không import HTTP, Prisma, thư viện gửi email hoặc payment SDK.

### 5.2. Outbound ports do Application định nghĩa

~~~ts
// src/application/outbound-ports.ts
import type { CourseOffering } from "../domain/course-offering";

export interface CourseReader {
  findById(courseId: string): Promise<CourseOffering | null>;
}

export type ReservePendingInput = Readonly<{
  learnerId: string;
  courseId: string;
  amountVnd: number;
}>;

export type ReservePendingResult = Readonly<{
  enrollmentId: string;
  amountVnd: number; // Giá đã chốt khi giữ chỗ.
  state: "PENDING_PAYMENT" | "PAID";
}>;

export interface EnrollmentStore {
  /**
   * Tạo mới hoặc trả đăng ký hiện có của cặp learner/course.
   * Nguyên tử khi gọi đồng thời. Nếu đã tồn tại, giữ nguyên amountVnd.
   */
  reservePending(
    input: ReservePendingInput,
  ): Promise<ReservePendingResult>;
}

export type CheckoutDetails = Readonly<{
  checkoutUrl: string;
  providerReference: string;
}>;

export interface PaymentCheckout {
  /**
   * Với cùng idempotencyKey và cùng payload, không tạo phiên
   * thanh toán mới ngoài ý muốn khi gọi lại.
   */
  createCheckout(input: {
    enrollmentId: string;
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<CheckoutDetails>;
}

export interface NotificationDispatch {
  /**
   * Chấp nhận công việc thông báo. dedupeKey ngăn tạo trùng
   * theo hợp đồng; không cam kết email đã được nhận.
   */
  enqueuePaymentInstructions(input: {
    learnerId: string;
    enrollmentId: string;
    checkoutUrl: string;
    dedupeKey: string;
  }): Promise<void>;
}
~~~

Điểm đáng chú ý:

- **EnrollmentStore** chốt giá và bảo đảm tính duy nhất bằng một thao tác có nghĩa nghiệp vụ; Use Case không cần tự dùng SELECT rồi INSERT theo hai bước rời.
- **PaymentCheckout** không có phương thức getStripeSession hoặc nhận SDK object. Nó nói về checkout theo ID đăng ký và số tiền.
- **NotificationDispatch** nói về một công việc thông báo và mã chống gửi trùng; nó không gắn với SMTP hay provider.
- Cả ba interface nằm ở phía Application, nên adapter triển khai chúng từ bên ngoài.

**Ngữ nghĩa idempotencyKey phải được bảo đảm bằng adapter/provider.** Nếu nhà cung cấp không hỗ trợ idempotency natively, adapter phải có chiến lược tra cứu/ghi nhận kết quả và phục hồi an toàn. Chữ ký phương thức không tự đem lại bảo đảm đó.

### 5.3. Input port / Use Case điều phối qua output ports

~~~ts
// src/application/start-enrollment.ts
import type {
  CourseReader,
  EnrollmentStore,
  PaymentCheckout,
  NotificationDispatch,
} from "./outbound-ports";

export type StartEnrollmentInput = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type StartEnrollmentResult =
  | Readonly<{
      outcome: "PAYMENT_REQUIRED";
      enrollmentId: string;
      checkoutUrl: string;
    }>
  | Readonly<{
      outcome: "ALREADY_PAID";
      enrollmentId: string;
    }>;

export interface StartEnrollmentInputPort {
  execute(input: StartEnrollmentInput): Promise<StartEnrollmentResult>;
}

export class StartEnrollment implements StartEnrollmentInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentStore,
    private readonly payments: PaymentCheckout,
    private readonly notifications: NotificationDispatch,
  ) {}

  async execute(input: StartEnrollmentInput): Promise<StartEnrollmentResult> {
    if (
      typeof input?.learnerId !== "string" || !input.learnerId.trim() ||
      typeof input?.courseId !== "string" || !input.courseId.trim()
    ) {
      throw new Error("INVALID_INPUT");
    }

    const course = await this.courses.findById(input.courseId);
    if (!course) throw new Error("COURSE_NOT_FOUND");
    course.assertCanEnroll();

    const reservation = await this.enrollments.reservePending({
      learnerId: input.learnerId,
      courseId: course.id,
      amountVnd: course.tuitionVnd,
    });

    if (reservation.state === "PAID") {
      return {
        outcome: "ALREADY_PAID",
        enrollmentId: reservation.enrollmentId,
      };
    }

    // Key ổn định trên cùng một bản đăng ký, không sinh key mới mỗi lần retry.
    const key = "checkout:" + reservation.enrollmentId;
    const checkout = await this.payments.createCheckout({
      enrollmentId: reservation.enrollmentId,
      amountVnd: reservation.amountVnd,
      idempotencyKey: key,
    });

    await this.notifications.enqueuePaymentInstructions({
      learnerId: input.learnerId,
      enrollmentId: reservation.enrollmentId,
      checkoutUrl: checkout.checkoutUrl,
      dedupeKey: "payment-instructions:" + reservation.enrollmentId,
    });

    return {
      outcome: "PAYMENT_REQUIRED",
      enrollmentId: reservation.enrollmentId,
      checkoutUrl: checkout.checkoutUrl,
    };
  }
}
~~~

Application quyết định **thứ tự** đọc khóa học, giữ chỗ, tạo checkout, yêu cầu thông báo và trả kết quả. Domain quyết định **đăng ký có được mở và học phí hợp lệ hay không**. Infrastructure quyết định **ghi vào database, gọi provider và nhận việc gửi thông báo bằng công nghệ gì**.

Use Case không trả Response của Express và không import Prisma/SDK. HTTP controller có thể ánh xạ PAYMENT_REQUIRED thành HTTP 200 hoặc 201 tùy hợp đồng API, nhưng **không được tự kết luận đã thanh toán**.

Ví dụ coi việc gọi **StartEnrollment** là yêu cầu thực hiện đăng ký khi khóa học đang mở, kể cả trong trường hợp retry. Nếu người học cần **tra cứu hoặc tiếp tục thanh toán cho đăng ký cũ sau khi khóa học đóng**, hãy quy định riêng nghiệp vụ này và cung cấp Use Case tra cứu/tiếp tục phù hợp; không áp đặt điều kiện “khóa học còn mở để tạo mới” cho mọi truy vấn về đăng ký đã tồn tại.

**Giới hạn quan trọng:** Bốn lời gọi đọc/ghi/checkout/notification ở trên không tạo thành một transaction phân tán. Nếu PaymentCheckout thành công nhưng enqueue thất bại, Use Case sẽ ném lỗi sau khi đã tạo bản ghi và checkout. Cơ chế retry với key ổn định giúp giảm rủi ro tạo trùng; để bảo đảm thông báo không bị thất lạc cần một luồng outbox/worker và phục hồi được thiết kế rõ ràng (mục 8).

### 5.4. Sơ đồ sequence của luồng gọi lúc chạy

~~~mermaid
sequenceDiagram
  participant A as HTTP Controller
  participant U as StartEnrollment Use Case
  participant C as CourseReader
  participant S as EnrollmentStore
  participant P as PaymentCheckout
  participant N as NotificationDispatch
  A->>U: execute(learnerId, courseId)
  U->>C: findById(courseId)
  C-->>U: CourseOffering
  Note over U: Domain kiểm tra khóa học mở
  U->>S: reservePending(input)
  S-->>U: enrollmentId, amountVnd, state
  alt Đã thanh toán
    U-->>A: ALREADY_PAID
  else Đang chờ thanh toán
    U->>P: createCheckout(key ổn định)
    P-->>U: checkoutUrl
    U->>N: enqueuePaymentInstructions(dedupeKey)
    N-->>U: đã tiếp nhận
    U-->>A: PAYMENT_REQUIRED
  end
~~~

Đây là **sơ đồ lời gọi lúc chạy**. Không suy ra rằng Use Case import các adapter thực tế; các tên CourseReader, EnrollmentStore, PaymentCheckout và NotificationDispatch đều là interface bên trong.

## 6. Adapter hiện thực ba output port

### 6.1. Persistence adapter: tính nguyên tử và giá chốt

Một Prisma adapter phải hiện thực reservePending sao cho đồng thời hai request cho cùng học viên/khóa học không tạo hai đăng ký. Nó có thể dùng unique constraint **(learnerId, courseId)**, transaction và cách tạo-hoặc-lấy phù hợp với phiên bản ORM và hệ quản trị đang sử dụng.

Ví dụ *minh họa kỹ thuật*, lược bớt phần ánh xạ lỗi riêng của provider:

~~~ts
// src/adapters/db/prisma-enrollment-store.ts (minh họa)
import type { PrismaClient } from "@prisma/client";
import type {
  EnrollmentStore,
  ReservePendingInput,
  ReservePendingResult,
} from "../../application/outbound-ports";

export class PrismaEnrollmentStore implements EnrollmentStore {
  constructor(private readonly db: PrismaClient) {}

  async reservePending(
    input: ReservePendingInput,
  ): Promise<ReservePendingResult> {
    // Giả định có unique index trên (learnerId, courseId).
    // Cần kiểm tra upsert thực sự nguyên tử trên provider đang dùng.
    const row = await this.db.enrollment.upsert({
      where: {
        learnerId_courseId: {
          learnerId: input.learnerId,
          courseId: input.courseId,
        },
      },
      create: {
        learnerId: input.learnerId,
        courseId: input.courseId,
        amountVnd: input.amountVnd,
        state: "PENDING_PAYMENT",
      },
      update: {}, // Không ghi đè giá đã chốt khi gọi lại.
    });

    if (row.state !== "PENDING_PAYMENT" && row.state !== "PAID") {
      throw new Error("UNSUPPORTED_ENROLLMENT_STATE");
    }
    return {
      enrollmentId: row.id,
      amountVnd: row.amountVnd,
      state: row.state,
    };
  }
}
~~~

Đoạn mã giả định schema Prisma phù hợp và chỉ có hai trạng thái cần xử lý trong phạm vi bài. **Không được mặc định mọi cấu hình upsert đều có cùng đảm bảo race-safety**: kiểm tra chiến lược truy vấn do ORM/provider sinh ra, unique index thật và thử nghiệm concurrency. Nếu ORM cần xử lý lỗi unique để tra cứu lại bản ghi đã có, hãy bổ sung ở adapter, không đẩy lỗi P2002 hoặc SQLSTATE ra Use Case.

Nếu ứng dụng có trạng thái CANCELLED, EXPIRED hoặc REFUNDED, hợp đồng reservePending phải làm rõ thao tác tương ứng: được khởi tạo lượt mới không, có giữ giá cũ không, hoặc trả kết quả nào. Không tự ép mọi trạng thái thành PENDING_PAYMENT chỉ vì ví dụ chưa liệt kê.

### 6.2. Payment adapter: chuyển đổi hợp đồng provider

Một provider giả định có API createSession trả về URL và mã giao dịch. Chỉ adapter được biết payload và tên trường riêng của provider:

~~~ts
// src/adapters/payment/provider-checkout-adapter.ts
import type {
  PaymentCheckout,
  CheckoutDetails,
} from "../../application/outbound-ports";

type ProviderClient = {
  createSession(input: {
    merchantReference: string;
    currency: "VND";
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<{ url: string; transactionId: string }>;
};

export class ProviderCheckoutAdapter implements PaymentCheckout {
  constructor(private readonly client: ProviderClient) {}

  async createCheckout(input: {
    enrollmentId: string;
    amountVnd: number;
    idempotencyKey: string;
  }): Promise<CheckoutDetails> {
    const result = await this.client.createSession({
      merchantReference: input.enrollmentId,
      currency: "VND",
      amountVnd: input.amountVnd,
      idempotencyKey: input.idempotencyKey,
    });
    return {
      checkoutUrl: result.url,
      providerReference: result.transactionId,
    };
  }
}
~~~

Đây là **interface nhà cung cấp giả định** để minh họa adapter, không phải đặc tả API của một cổng thanh toán thật. Trong tích hợp thực, adapter phải tuân thủ chính xác định dạng đơn vị tiền, giới hạn số tiền, chính sách idempotency, thời gian hết hạn checkout, xác thực và lỗi của provider. Tránh log khóa bí mật, payload có thông tin thanh toán nhạy cảm hoặc nguyên checkout URL khi URL chứa token truy cập.

### 6.3. Notification adapter: tiếp nhận công việc và chống trùng

~~~ts
// src/adapters/notification/queue-notification-adapter.ts
import type { NotificationDispatch } from "../../application/outbound-ports";

type MessageQueue = {
  publish(input: {
    topic: string;
    dedupeKey: string;
    payload: Record<string, string>;
  }): Promise<void>;
};

export class QueueNotificationAdapter implements NotificationDispatch {
  constructor(private readonly queue: MessageQueue) {}

  async enqueuePaymentInstructions(input: {
    learnerId: string;
    enrollmentId: string;
    checkoutUrl: string;
    dedupeKey: string;
  }): Promise<void> {
    await this.queue.publish({
      topic: "enrollment.payment-instructions",
      dedupeKey: input.dedupeKey,
      payload: {
        learnerId: input.learnerId,
        enrollmentId: input.enrollmentId,
        checkoutUrl: input.checkoutUrl,
      },
    });
  }
}
~~~

MessageQueue trên là abstraction minh họa. Không phải broker nào cũng hỗ trợ dedupeKey hoặc tự loại bỏ bản tin trùng. Adapter phải hiện thực hoặc phối hợp với consumer để đạt ngữ nghĩa đã hứa; nếu không làm được phải điều chỉnh contract và quy trình retry, không ghi chú “idempotent” chỉ vì có trường tên dedupeKey.

Nếu nội dung thông báo mang tính nhạy cảm, nên truyền ID tham chiếu thay vì checkout URL dài hạn, mã bí mật hoặc dữ liệu thanh toán. Worker có thể truy xuất thông tin cần thiết ở thời điểm gửi qua hợp đồng phù hợp và kiểm tra quyền/hiệu lực.

## 7. Composition root và hướng phụ thuộc đúng

Use Case chỉ biết interface. Composition root ở lớp ngoài khởi tạo implementation cụ thể và truyền qua constructor:

~~~ts
// src/bootstrap/main.ts — minh họa wiring; đã lược bỏ import
const prisma = new PrismaClient();
const useCase = new StartEnrollment(
  new PrismaCourseReader(prisma),
  new PrismaEnrollmentStore(prisma),
  new ProviderCheckoutAdapter(paymentProviderClient),
  new QueueNotificationAdapter(notificationQueue),
);

app.post("/enrollments/start", startEnrollmentHandler(useCase));
// Bootstrap chịu trách nhiệm cấu hình, lifecycle và shutdown.
~~~

Việc đổi Prisma thành một database adapter khác, thay cổng thanh toán hoặc nhà cung cấp thông báo chủ yếu tác động **adapter và composition root**. Domain và Use Case chỉ cần sửa khi **ngữ nghĩa hợp đồng hoặc chính sách nghiệp vụ** thật sự thay đổi.

Trong kiến trúc có DI framework, các decorator, provider token và container-specific lifetime nên được giữ ở lớp ngoài. Một interface TypeScript có thể bị xóa khi compile sang JavaScript; nếu container cần token runtime, composition root hoặc adapter quản lý token đó, không bắt Domain import DI framework.

## 8. Tính nhất quán: không thể có transaction tự động giữa ba port

Đây là điểm quan trọng nhất khi sử dụng nhiều output port để thao tác với thế giới ngoài.

Giả sử flow đang:

1. Lưu bản đăng ký trạng thái PENDING_PAYMENT.
2. Gọi payment provider tạo checkout.
3. Yêu cầu queue gửi thông báo.

Ba bước có thể thành công hoặc thất bại độc lập. Không có một transaction database thông thường nào tự động rollback được phiên checkout đã tạo ở hệ thống bên ngoài.

### 8.1. Các điểm lỗi cần xác định trước

| Sự cố | Rủi ro nếu thiết kế thiếu | Cách tiếp cận cần xem xét |
| --- | --- | --- |
| Lưu pending thành công, gọi payment thất bại | Có đăng ký chờ nhưng chưa có checkout | Retry với idempotencyKey ổn định; có trạng thái phục hồi |
| Provider tạo checkout nhưng response timeout | Không biết đã tạo chưa, gọi lại có thể tạo trùng | Tra cứu/đối soát bằng reference và idempotency key |
| Checkout tạo thành công, enqueue thông báo thất bại | Học viên không nhận hướng dẫn | Outbox, retry công việc gửi, khả năng xem lại checkout |
| Gửi thông báo thành công nhưng client nhận timeout | Gọi lại có thể gửi trùng | Dedupe key, thiết kế consumer idempotent |
| Provider báo đã thanh toán qua webhook trùng lặp | Ghi thanh toán hoặc gửi thông báo nhiều lần | Event ID dedupe, cập nhật trạng thái có điều kiện |
| Giao dịch thành công nhưng webhook đến muộn | Học viên vẫn thấy pending | Đối soát trạng thái, timeout policy, eventual consistency |
| Khóa học hoặc giá thay đổi sau khi đặt chỗ | Checkout không khớp số tiền đã chốt | Dùng giá trong reservation, version/expiry policy |

**Exactly-once end-to-end** không thể chỉ có bằng cách đặt tên phương thức enqueue hoặc một lần gọi API. Trong nhiều hệ thống, cách thực tế là **at-least-once delivery + idempotent processing + nguồn dữ liệu nhất quán + đối soát**.

### 8.2. Giữ chỗ rồi xử lý thanh toán là hai vòng đời khác nhau

Một trạng thái đăng ký có thể gồm:

~~~text
PENDING_PAYMENT --[xác nhận tiền hợp lệ]--> PAID
       |
       +--[hết hạn/hủy theo chính sách]--> EXPIRED

PAID --[hoàn tiền/hủy theo chính sách]--> REFUND_PENDING / REFUNDED
~~~

Việc tạo checkout chỉ giúp người học có thể thanh toán; nó **không** chuyển đăng ký sang PAID. Payment webhook phải đi qua **inbound adapter** kiểm tra chữ ký hoặc cơ chế xác thực tương ứng, chuẩn hóa event rồi gọi một **Use Case riêng** như RecordPaymentResult.

Use Case xác nhận thanh toán cần kiểm tra đúng enrollment ID, số tiền, tiền tệ, reference, trạng thái hiện tại và event chưa xử lý. Một redirect từ trình duyệt về trang “thanh toán thành công” không nên tự được coi là bằng chứng chắc chắn của giao dịch.

### 8.3. Transactional outbox cho thông báo xác nhận

Khi đã xác nhận thanh toán, ta thường muốn **vừa cập nhật Enrollment sang PAID vừa ghi yêu cầu gửi xác nhận**. Hai thao tác nên được cam kết cùng giao dịch của hệ lưu trữ khi có thể.

~~~mermaid
sequenceDiagram
  participant Provider as Payment Provider
  participant Webhook as Inbound Webhook Adapter
  participant UC as RecordPaymentResult Use Case
  participant Store as EnrollmentStore Port
  participant DB as Database + Outbox
  participant Worker as Outbox Worker
  participant N as Notification Adapter
  Provider->>Webhook: payment event
  Note over Webhook: Xác thực chữ ký + chuẩn hóa dữ liệu
  Webhook->>UC: record(validated event)
  UC->>Store: markPaidAndAppendNotification(...)
  Store->>DB: transaction: state + outbox row
  DB-->>Store: committed / already processed
  Store-->>UC: result
  UC-->>Webhook: acknowledged
  Worker->>DB: đọc outbox chưa gửi
  Worker->>N: gửi với dedupe key
  N-->>Worker: acknowledged
  Worker->>DB: đánh dấu outbox đã gửi
~~~

Một contract thích hợp có thể là:

~~~ts
// Ví dụ port khác cho use case xác nhận thanh toán:
export interface PaymentCompletionStore {
  markPaidAndQueueConfirmation(input: {
    enrollmentId: string;
    paymentReference: string;
    paymentEventId: string;
    amountVnd: number;
  }): Promise<"PAID_NOW" | "ALREADY_PROCESSED" | "REJECTED">;
}
~~~

**Lưu ý:** Contract này cố ý gộp **ghi trạng thái và ghi outbox** trong một khả năng nguyên tử. Nếu tách thành hai output port dùng hai cơ sở dữ liệu độc lập rồi gọi lần lượt, không thể khẳng định chúng có chung transaction.

Worker có thể thử gửi lại khi lỗi. Việc gửi notification phải idempotent (hoặc chấp nhận và quản lý khả năng gửi lặp theo yêu cầu sản phẩm). Trường hợp outbox row được gửi nhưng worker dừng trước khi đánh dấu, hệ thống vẫn có thể gửi lại; dedupe là phần thiết yếu của contract.

### 8.4. Payment port và việc thực hiện hành động có rủi ro

Thanh toán, hoàn tiền và thu tiền thật là thao tác có hậu quả tài chính. Output port phải tách **ý định nghiệp vụ**, **ủy quyền thực hiện** và **xác nhận kết quả**:

- Phân biệt create checkout, authorize, capture, void và refund theo lifecycle nhà cung cấp.
- Dùng reference/idempotency key ổn định và lưu chứng cứ giao dịch để đối soát.
- Không bắt Use Case tiếp nhận thông tin thẻ trực tiếp nếu dùng hosted checkout.
- Không coi mọi timeout là thất bại chắc chắn; kết quả có thể **chưa biết**.
- Với refund, cần chính sách Domain/Application về số tiền và điều kiện, còn adapter mới gọi SDK.

Thiết kế output port là một phần của bảo vệ quy tắc nghiệp vụ và kiểm soát tác dụng phụ, không chỉ là “dễ mock”.

## 9. Thiết kế lỗi và kết quả trả về tại ranh giới

Use Case cần phân biệt **kết quả nghiệp vụ** với **sự cố tích hợp**.

| Trường hợp | Bản chất | Xử lý phù hợp |
| --- | --- | --- |
| Khóa học đóng | Domain rule | Domain error; không tạo đăng ký mới |
| Khóa học không tồn tại | Kết quả truy vấn/use case | Trả lỗi ứng dụng phù hợp |
| Đăng ký đã PAID | Trạng thái nghiệp vụ | Trả ALREADY_PAID; không tạo checkout mới |
| Database từ chối do trùng cặp learner/course | Cơ chế lưu thực thi bất biến | Adapter trả bản ghi đã có hoặc kết quả hợp đồng |
| Database timeout sau khi ghi | Kết quả ghi có thể chưa xác định | Tra cứu/đối soát theo key trước khi retry mù |
| Provider từ chối giao dịch theo quy định | Kết quả nghiệp vụ của luồng thanh toán | Chuẩn hóa thành trạng thái/từ chối có ý nghĩa |
| Provider timeout hoặc mất kết nối | Sự cố tích hợp, có thể chưa rõ kết quả | Retriable/unknown outcome, đối soát |
| Notification enqueue thất bại | Sự cố hạ tầng | Retry/outbox; không tự đổi PAID thành thất bại |

Một cách thiết kế có thể dùng **Result union** cho những trạng thái được mong đợi, và exception/error có phân loại rõ cho lỗi vận hành. Không nhất thiết port nào cũng phải return Result; điều quan trọng là **định nghĩa hợp đồng nhất quán và kiểm chứng được**.

Tránh chuyển một lỗi “không liên lạc được với cổng thanh toán” thành “học viên không hợp lệ” hoặc “học phí bằng 0”. Đó là làm sai thông tin nghiệp vụ, không phải xử lý lỗi khéo léo.

## 10. Kiểm thử output ports ở ba mức

### 10.1. Unit test Use Case bằng fake ports

Để kiểm tra Use Case, cung cấp fake CourseReader, EnrollmentStore, PaymentCheckout và NotificationDispatch. Không cần mở kết nối database hay gọi provider thật.

~~~ts
import { describe, expect, it } from "vitest";
import { CourseOffering } from "../src/domain/course-offering";
import { StartEnrollment } from "../src/application/start-enrollment";

describe("StartEnrollment", () => {
  it("dùng giá đã chốt và key ổn định khi tạo checkout", async () => {
    const payments: Array<{
      enrollmentId: string;
      amountVnd: number;
      idempotencyKey: string;
    }> = [];
    const notices: Array<{ dedupeKey: string }> = [];

    const useCase = new StartEnrollment(
      {
        findById: async () => new CourseOffering(
          "course-1", 350_000, true,
        ),
      },
      {
        // Giá đã chốt có thể khác giá vừa đọc nếu là lượt gọi lại.
        reservePending: async () => ({
          enrollmentId: "enr-1",
          amountVnd: 300_000,
          state: "PENDING_PAYMENT",
        }),
      },
      {
        createCheckout: async (input) => {
          payments.push(input);
          return {
            checkoutUrl: "https://checkout.example/pay/enr-1",
            providerReference: "payment-1",
          };
        },
      },
      {
        enqueuePaymentInstructions: async (input) => {
          notices.push({ dedupeKey: input.dedupeKey });
        },
      },
    );

    const result = await useCase.execute({
      learnerId: "learner-1",
      courseId: "course-1",
    });

    expect(result.outcome).toBe("PAYMENT_REQUIRED");
    expect(payments).toEqual([{
      enrollmentId: "enr-1",
      amountVnd: 300_000,
      idempotencyKey: "checkout:enr-1",
    }]);
    expect(notices).toEqual([{
      dedupeKey: "payment-instructions:enr-1",
    }]);
  });

  it("không gọi payment hoặc notification khi đã PAID", async () => {
    let paymentCalled = false;
    let notificationCalled = false;
    const useCase = new StartEnrollment(
      {
        findById: async () => new CourseOffering(
          "course-1", 350_000, true,
        ),
      },
      {
        reservePending: async () => ({
          enrollmentId: "enr-1",
          amountVnd: 350_000,
          state: "PAID",
        }),
      },
      {
        createCheckout: async () => {
          paymentCalled = true;
          throw new Error("SHOULD_NOT_CALL_PAYMENT");
        },
      },
      {
        enqueuePaymentInstructions: async () => {
          notificationCalled = true;
        },
      },
    );

    expect(await useCase.execute({
      learnerId: "learner-1",
      courseId: "course-1",
    })).toEqual({ outcome: "ALREADY_PAID", enrollmentId: "enr-1" });
    expect(paymentCalled).toBe(false);
    expect(notificationCalled).toBe(false);
  });
});
~~~

Các test bổ sung cần xác nhận **khóa học đóng thì không gọi các port có side effect**, **reserve thất bại thì không gọi payment**, và **notification thất bại sau checkout phải được quan sát/phục hồi**. Với cùng một ID đăng ký, key gửi provider phải ổn định khi use case được chạy lại.

### 10.2. Contract test cho từng adapter

Để adapter thay thế được nhau, hãy kiểm tra **cam kết hành vi** chứ không chỉ kiểm tra nó implement interface ở TypeScript:

- **EnrollmentStore:** hai lời gọi đồng thời giữ chỗ không tạo bản ghi trùng; giá đã chốt không bị ghi đè; xử lý bản ghi PAID đúng.
- **PaymentCheckout:** tạo checkout đúng currency/amount; key lặp không vô tình tạo giao dịch khác; timeout được phân loại, không được báo thành đã thanh toán.
- **NotificationDispatch:** queue nhận đúng payload và dedupe key; lỗi publish báo ra theo contract; consumer xử lý bản tin lặp.
- **CourseReader:** mapper không để lộ Prisma record; trả dữ liệu/domain entity hợp lệ.

Ở ranh giới thanh toán thật, nên có sandbox/contract test với provider và dữ liệu kiểm thử riêng, không dùng thẻ hoặc giao dịch thật ngoài quy trình được kiểm soát. Secret và token không được ghi vào log hoặc test artifact.

### 10.3. Integration test cho transaction và quy trình bất đồng bộ

Unit test với fake không thể chứng minh:

- Unique constraint và transaction thật bảo vệ đăng ký đồng thời.
- Outbox row và thay đổi trạng thái PAID được commit cùng một giao dịch.
- Worker khởi chạy lại không làm mất công việc chưa gửi.
- Webhook đến trễ hoặc trùng không gây hai lần xác nhận.
- Nhà cung cấp thanh toán trả timeout nhưng thực tế đã tạo giao dịch.

Những tình huống này cần kiểm thử integration, concurrency, hợp đồng provider và kịch bản lỗi có kiểm soát. Nên ghi rõ tiêu chí đạt/không đạt cho mỗi **bảo đảm của port**.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao có vấn đề | Cách sửa |
| --- | --- | --- |
| Use Case import PrismaClient, Stripe SDK hoặc thư viện gửi email | Phần trong phụ thuộc lớp ngoài | Đặt outbound port ở Application; triển khai ở adapter |
| Đặt PaymentGateway interface trong package infrastructure | Application vẫn phải import ra ngoài | Chuyển contract sang bên cần hành vi |
| Port dùng raw JSON hoặc SDK response | Provider schema lan vào chính sách | Adapter chuyển sang Application DTO |
| GenericRepository có quá nhiều CRUD method | Khó thấy ý nghĩa use case và tính nguyên tử | Thiết kế cổng hẹp theo năng lực nghiệp vụ |
| Gọi createCheckout thành công thì đánh dấu PAID | Nhầm checkout với tiền đã xác nhận | Dùng webhook/đối soát đáng tin cậy và use case cập nhật trạng thái |
| Retry thanh toán với key mới mỗi lần | Có thể tạo phiên hoặc giao dịch trùng | Key ổn định, idempotency và đối soát |
| Gửi email rồi coi như chắc chắn đã nhận | Provider/queue có thể thất bại hoặc gửi lặp | Xác định delivery contract, retry/outbox/dedupe |
| Tách save và enqueue rồi gọi là transaction | Hai side effect không tự commit cùng nhau | Ghi state + outbox nguyên tử hoặc orchestration phục hồi rõ |
| Đưa mọi dependency qua interface không có lý do | Tăng chi phí thiết kế không cần thiết | Tạo port nơi có nhu cầu bảo vệ một boundary rõ ràng |

## 12. Quy trình thiết kế output port từ một Use Case

1. **Viết mục tiêu nghiệp vụ:** học viên bắt đầu đăng ký và nhận hướng dẫn thanh toán.
2. **Xác định chính sách ở Domain:** khóa học còn mở, tiền hợp lệ, trạng thái đăng ký được phép chuyển đổi.
3. **Liệt kê nhu cầu ra ngoài:** đọc khóa học, lưu pending, tạo checkout, ghi yêu cầu thông báo.
4. **Đặt tên port theo nhu cầu:** CourseReader, EnrollmentStore, PaymentCheckout, NotificationDispatch.
5. **Thiết kế input/output không lộ công nghệ:** ID, số tiền VND, kết quả được chuẩn hóa, idempotency key.
6. **Ghi contract phi chức năng:** tính nguyên tử, trạng thái lỗi, timeout, giá đã chốt, bảo mật và khả năng gọi lại.
7. **Viết Use Case điều phối thông qua interface**, chưa chọn ORM hay SDK.
8. **Hiện thực adapters** cho công nghệ cần dùng và lắp ghép ở composition root.
9. **Kiểm thử từng ranh giới:** Domain thuần, Use Case bằng fake, adapter bằng contract/integration test và luồng bất đồng bộ bằng fault injection.
10. **Review Dependency Rule:** Domain/Application không import mã framework, database, cổng thanh toán hoặc nhà cung cấp thông báo.

Nếu thay một provider nhưng vẫn giữ đúng contract, Use Case nên không cần thay đổi. Nếu yêu cầu nghiệp vụ đổi từ **tạo checkout** sang **thu tiền ngay**, đó là thay đổi có ý nghĩa và có thể cần port khác, trạng thái khác, bảo đảm bảo mật mới và điều phối Use Case mới.

## 13. Bài tập thực hành

Một nhóm đang phát triển đăng ký khóa học có thanh toán. Class EnrollmentService hiện tại tự tạo PrismaClient, gọi API thanh toán, gửi email và trả Express.Response. Khi provider timeout, code tự gọi lại với request ID mới; khi email lỗi, nó đánh dấu bản đăng ký là FAILED mặc dù thanh toán đã thành công.

**Nhiệm vụ:**

1. Liệt kê mọi phụ thuộc lớp ngoài đang lọt vào Application và giải thích hậu quả.
2. Thiết kế ít nhất ba outbound port cho **lưu đăng ký**, **thanh toán** và **thông báo**. Ghi input, output, lỗi và các bảo đảm cần thiết.
3. Viết sơ đồ hướng import theo quy ước A → B, chỉ ra port nằm ở đâu và adapter ở đâu.
4. Phân biệt kết quả tạo checkout với kết quả thanh toán hoàn tất. Đề xuất một Use Case để xử lý webhook hợp lệ.
5. Đề xuất cách dùng idempotency key ổn định, unique constraint và transactional outbox.
6. Viết unit test với fake port để chứng minh khi đăng ký đã PAID thì không tạo checkout hoặc thông báo thanh toán mới.
7. Viết ít nhất bốn kịch bản integration test bao gồm concurrency, timeout, webhook trùng và outbox worker dừng giữa chừng.
8. Giải thích trách nhiệm thay đổi khi thay PostgreSQL bằng hệ lưu trữ khác, thay nhà cung cấp thanh toán và thay email bằng push notification.

**Gợi ý tự kiểm tra:** Domain không biết cách lấy dữ liệu hoặc gửi tiền; Application sở hữu contract và điều phối; adapter hiện thực công nghệ. Một checkout không chứng minh đã thanh toán; một lần gửi queue không chứng minh người nhận đã nhận thông báo. Ghi state + outbox trong cùng giao dịch khi cần bảo đảm không mất thông báo, và xử lý retry/duplicate theo các hợp đồng đã công bố.

## 14. Tổng kết

Output port cho lưu trữ, thanh toán, thông báo và những nhu cầu ra ngoài giúp Use Case **mô tả điều ứng dụng cần**, thay vì bị ràng buộc vào framework, database hoặc SDK. Hợp đồng tốt có tên theo nghiệp vụ, kiểu dữ liệu thuộc phần trong, kết quả và lỗi rõ ràng, cùng các bảo đảm về idempotency, transaction, timeout và tính nhất quán.

Với **Dependency Rule**, adapter phụ thuộc vào port để hiện thực; Use Case phụ thuộc vào port để điều phối; Domain bảo vệ invariant và chính sách. Composition root nối các implementation lại. Khi xử lý thanh toán và thông báo, cần nhớ một interface không làm các hệ thống ngoài trở nên nguyên tử: hãy thiết kế luồng phục hồi, webhook, outbox và kiểm thử tích hợp tương xứng với rủi ro.
