# Vai trò chuyển đổi giữa thế giới bên ngoài và hợp đồng của ứng dụng

Trong Clean Architecture, **Interface Adapter** là lớp chuyển đổi cách thế giới bên ngoài **nói chuyện và lưu dữ liệu** sang cách ứng dụng **diễn đạt chính sách nghiệp vụ**, và ngược lại. Tầng này không phải nơi quyết định mọi quy tắc kinh doanh, cũng không đơn thuần là những class tên kết thúc bằng `Controller`. Trách nhiệm cốt lõi của nó là **bảo vệ hợp đồng application/domain khỏi những chi tiết của giao thức, trình bày và hạ tầng**.

Ví dụ một khách hàng gửi HTTP `POST /offerings/O-17/enrollments` với header `Idempotency-Key`. HTTP framework cung cấp request, header, principal, route param, JSON body; còn use case `RequestEnrollment` chỉ cần biết **ai muốn đăng ký đợt lớp nào, với định danh yêu cầu nào**. Một input adapter phải chuyển đổi hai “ngôn ngữ” đó. Ở chiều lưu trữ, use case cần khả năng “tiếp nhận yêu cầu đăng ký nguyên tử và trả kết quả nghiệp vụ”; output adapter chuyển khả năng đó thành transaction, truy vấn SQL hoặc lệnh gửi đến dịch vụ khác. Ở chiều phản hồi, presenter chuyển kết quả use case thành HTTP status và JSON — **không để entity quyết định mã HTTP**.

Bài học thuộc chương **Interface Adapter** nhằm giúp người học áp dụng Dependency Rule khi thiết kế entity, use case, input/output boundary, adapter và composition root. Trọng tâm là **vai trò chuyển đổi**: thông tin nào được dịch, được kiểm tra và được phép đi qua ranh giới; thông tin nào phải dừng lại để chính sách nghiệp vụ có thể kiểm thử và thay đổi độc lập giao diện, database hoặc framework.

## 1. Interface Adapter nằm ở đâu và giải quyết vấn đề gì?

Xét một kiến trúc có các phần:

```mermaid
flowchart LR
    User["Học viên / CLI / Web"] --> Controller["HTTP Controller (input adapter)"]
    Controller --> Input["RequestEnrollment input boundary"]
    Input --> UseCase["RequestEnrollment use case"]
    UseCase --> Entity["Enrollment / domain policy"]
    UseCase --> Output["EnrollmentWritePort (output boundary)"]
    SQL["SqlEnrollmentAdapter (gateway)"] --> Output
    SQL --> Entity
    SQL --> Driver["SQL driver / ORM / database"]
    UseCase --> Result["Application result"]
    Result --> Presenter["HTTP Presenter (output formatting)"]
    Presenter --> User
    Root["Composition root"] --> Controller
    Root --> UseCase
    Root --> SQL
    Root --> Presenter
```

Sơ đồ là **sơ đồ trách nhiệm và luồng dữ liệu ở mức khái niệm**, nên một số mũi tên biểu thị lời gọi hoặc dữ liệu, không phải import. Về **phụ thuộc mã nguồn**:

- `application` và `domain` **không import** `infrastructure`, HTTP framework, ORM, driver hoặc presenter HTTP.
- Controller tham chiếu **input boundary** do phía application sở hữu; một implementation use case đáp ứng hợp đồng đó.
- SQL adapter tham chiếu **output port** và mô hình miền mà nó cần chuyển đổi; output port **không tham chiếu ngược** SQL adapter.
- Presenter ở ngoài ánh xạ **application result/output data** thành view model/giao thức. Nếu dùng output-boundary callback, interface của callback thuộc phía trong, còn presenter là implementation phía ngoài.
- Composition root ở vòng ngoài được phép biết cả use case lẫn các adapter để ghép hệ thống.

**Hướng gọi lúc chạy** có thể là `useCase → repositoryAdapter`, trong khi **hướng import khi biên dịch** là `repositoryAdapter → outputPort` và `useCase → outputPort`. Không mâu thuẫn: dependency inversion cho phép gọi implementation qua hợp đồng phía trong.

### 1.1. Một bảng phân định trách nhiệm

| Thành phần | Biết gì? | Không nên quyết định gì? |
| --- | --- | --- |
| **Input adapter / controller** | HTTP/CLI/message, body/header, xác thực ở biên, chuyển đổi kiểu, ánh xạ input | Quy tắc xét đủ điều kiện đăng ký, câu SQL, cập nhật trạng thái miền tùy ý |
| **Input boundary** | Command hoặc request model mà application chấp nhận | `Express.Request`, annotation controller, mã HTTP |
| **Use case / interactor** | Mục tiêu tác nhân, thứ tự điều phối, quyền/chính sách, output port cần thiết | Chi tiết router, SQL driver, ORM entity, serializer |
| **Domain entity/value object** | Danh tính, trạng thái, bất biến và hành vi miền | Giao thức, persistence context, giao diện người dùng |
| **Output port** | Khả năng và kết quả mà use case cần; bảo đảm vận hành nếu có | `PrismaClient`, SQLSTATE, tên bảng/cột |
| **Gateway / persistence adapter** | SQL/ORM/API ngoài và cách ánh xạ với output port | Tùy tiện thay đổi kết quả nghiệp vụ đã được hợp đồng xác định |
| **Presenter / view-model adapter** | Cách biểu diễn response cho HTTP, UI, CLI, lỗi | Tự “phê duyệt” hoặc chuyển trạng thái domain để có dữ liệu hiển thị |
| **Composition root** | Tạo và nối implementation, cấu hình framework | Chứa toàn bộ business policy thay use case |

“Adapter” là **vai trò**, không nhất thiết là một object lớn. Một controller nhỏ cùng mapper thuần hàm có thể đóng vai trò input adapter; một gateway có thể dùng mapper riêng; một presenter có thể là hàm chuyển output model thành response. **Không cần tạo class hình thức cho mỗi dòng code**.

## 2. Chuyển đổi giữa hai thế giới: kỹ thuật và nghiệp vụ

Một hệ thống có hai nhóm khái niệm thường bị trộn:

**Thế giới bên ngoài:**

- `POST`, `GET`, route, query string, header, cookie, status code.
- JSON, timestamp string, locale, serialization, camelCase/snake_case.
- Row, foreign key, enum database, join, ORM proxy, pagination cursor.
- Kafka topic, schema sự kiện tích hợp, protobuf, SDK đối tác, lỗi mạng.

**Hợp đồng của ứng dụng:**

- `RequestEnrollment`, `learnerId`, `offeringId`, `requestId`.
- `Enrollment`, `CourseOffering`, `PENDING`, `ALREADY_ENROLLED`.
- Các input/output model phù hợp use case, value object và lỗi nghiệp vụ.
- Port như `EnrollmentWritePort.createPendingIfEligible(...)` cùng hậu điều kiện nguyên tử đã được đặc tả.

Interface Adapter **phiên dịch** giữa hai nhóm. Một thay đổi như chuyển JSON key từ `offering_id` sang `offeringId` nên chủ yếu ảnh hưởng HTTP mapper; đổi cột `enrollment_status` sang `state_code` nên ảnh hưởng persistence mapper; **không tự buộc thay đổi hành vi `RequestEnrollment`**.

### Luồng theo một yêu cầu cụ thể

```mermaid
sequenceDiagram
    actor Learner as Học viên
    participant HTTP as HTTP Controller
    participant UC as RequestEnrollment
    participant Port as EnrollmentWritePort
    participant SQL as SQL Adapter
    participant DB as Database
    participant Presenter as HTTP Presenter
    Learner->>HTTP: POST /offerings/O-17/enrollments
    Note over HTTP: Đọc auth principal, route, key
    HTTP->>UC: execute({ learnerId, offeringId, requestId })
    UC->>UC: Tạo entity/kiểm tra quy tắc trong phạm vi biết được
    UC->>Port: createPendingIfEligible(...)
    Note over Port,SQL: Port là hợp đồng; adapter là implementation
    Port->>SQL: Lời gọi runtime qua interface
    SQL->>DB: Transaction / conditional update
    DB-->>SQL: Kết quả đã commit
    SQL-->>UC: CREATED / ALREADY_ACTIVE / FULL / CLOSED
    UC-->>Presenter: Application result
    Presenter-->>HTTP: HTTP status + JSON response
    HTTP-->>Learner: Phản hồi
```

Ở đây, việc chuyển **HTTP → command** và **application result → HTTP response** nằm ngoài application. Việc chuyển **port command → transaction** và **row → domain data** nằm trong persistence adapter. Use case giữ lại các **quyết định nghiệp vụ** và điều phối hành vi.

## 3. Input adapter: đưa thông tin vào application mà không kéo framework theo

Một HTTP controller, CLI handler hoặc message consumer có thể là **input adapter**. Công việc thường gồm:

1. Đọc và parse giao thức: route, JSON body, header, message payload.
2. Xác định principal và dữ liệu tin cậy từ middleware xác thực/ủy quyền đã cấu hình.
3. Kiểm tra **hình dạng và giới hạn kỹ thuật**: trường bắt buộc, encoding, số nguyên, kích thước payload, định dạng ID.
4. Chuyển dữ liệu thành **input model/command** được application định nghĩa.
5. Gọi **input port** và chuyển kết quả tới presenter hoặc response mapper.
6. Dịch lỗi adapter/giao thức sang phản hồi phù hợp, ghi log và trace theo chính sách.

Controller không nên biến thành use case thứ hai bằng cách tự so sánh sức chứa lớp, kiểm tra quy tắc hủy hay phát event domain. Nhưng nó có thể **từ chối cú pháp HTTP sai** trước khi gọi application: đó là validation của **giao thức**, không phải quyết định “người này đủ điều kiện đăng ký hay không”.

### 3.1. Ba lớp validation dễ nhầm

| Kiểu kiểm tra | Ví dụ | Nơi thích hợp |
| --- | --- | --- |
| **Cấu trúc giao thức** | Không có route param, JSON body quá lớn, header key sai dạng | HTTP input adapter/middleware |
| **Input contract/application** | `requestId` có bắt buộc không, số lượng yêu cầu hợp lệ, actor có quyền thực hiện use case không | Input boundary/use case hoặc thành phần kiểm tra ứng dụng phù hợp |
| **Bất biến và luật miền** | Đợt lớp đã đóng, không cho đăng ký hai lần, không vượt số chỗ | Domain policy/entity và cơ chế bảo vệ tính nhất quán khi ghi |

Một quy tắc có thể được kiểm tra **hơn một lần để bảo vệ các ranh giới khác nhau**. Ví dụ adapter kiểm tra ID không rỗng để trả HTTP 400 sớm; use case/domain cũng không mặc nhiên tin caller khác luôn đi qua HTTP. Duplicated validation có chủ đích không đồng nghĩa duplicated business logic.

### 3.2. Danh tính: không tin dữ liệu do khách hàng tự khai

Nếu body nhận `learnerId: "L-999"`, client có thể thử đăng ký hộ người khác. Controller phải dùng **identity đã xác thực** theo thiết kế ứng dụng, hoặc application phải kiểm tra ủy quyền dựa trên ngữ cảnh tin cậy. Không nhầm “dữ liệu đã parse được” với “dữ liệu đáng tin”.

Một input adapter có thể gắn `learnerId` từ principal xác thực vào command và bỏ qua giá trị tự khai từ body. Với nhiều kênh (HTTP, queue, batch), **hợp đồng của application** cần xác định những thuộc tính nào đã được xác thực và cơ chế kiểm tra tương ứng.

## 4. Output adapter/gateway: dịch một nhu cầu nghiệp vụ thành cơ chế cụ thể

Use case không nên yêu cầu “thực thi câu SQL A bằng transaction isolation B”. Nó nên yêu cầu một **khả năng và mức bảo đảm**:

```typescript
export interface EnrollmentWritePort {
  createPendingIfEligible(input: {
    requestId: string;
    enrollment: Enrollment;
  }): Promise<EnrollmentWriteDecision>;
}
```

Tên port trên gợi ý một thao tác **nguyên tử**: xác minh đợt mở lớp hợp lệ và nhận đăng ký, đồng thời bảo đảm không vượt sức chứa. Gateway có thể dùng:

- PostgreSQL transaction với khóa/conditional update và unique constraint.
- Một dịch vụ nội bộ có API bảo đảm idempotency và quyết định cuối.
- Một implementation trong bộ nhớ cho unit test không đòi database.
- Một persistence technology khác, **nếu** giữ đúng contract.

Gateway chuyển đổi **tên trường, mã trạng thái, cách truy cập dữ liệu và lỗi driver**, nhưng không được tùy ý nới yếu hậu điều kiện. Ví dụ SQL adapter trả `CREATED` **chỉ sau khi commit được xác nhận**, còn HTTP adapter chỉ nhận `202 Accepted` từ service ngoài không thể coi đó là “đã giữ chỗ”.

### 4.1. Tại sao gateway khác repository pattern ở mức tên gọi?

**Repository** mô tả cách làm việc với collection của entity/aggregate theo ngữ nghĩa miền; **gateway** là cách gọi rộng cho adapter kết nối database, external API hoặc hệ thống khác. Trong Clean Architecture, output adapter có thể là repository implementation, API client, email gateway, file reader. Điều quan trọng không phải hậu tố `Repository` hay `Gateway`, mà là:

- **Port thuộc phía trong** và mô tả điều cần làm.
- **Adapter thuộc phía ngoài** và chọn cơ chế làm việc đó.
- **Use case phụ thuộc port, không phụ thuộc adapter cụ thể.**

Nếu một lớp `UserRepository` chứa annotation ORM và trả trực tiếp `UserJpaEntity`, interface của nó chưa chắc là **output port sạch** dù tên trông đúng.

### 4.2. Mapper nằm ở đâu?

Mapper chuyển đổi giữa:

- API/request DTO và input model: **input adapter**;
- Application result và JSON/view model: **presenter/response adapter**;
- Database row/ORM model và domain entity/value object: **persistence adapter**;
- API đối tác và ngôn ngữ miền: **anti-corruption adapter** hoặc integration mapping layer.

Mapper là một **hàm hoặc class kỹ thuật**. Không nên để domain import `OrderDto`, `EnrollmentRow` hoặc mapping configuration chỉ để “tận dụng lại” một phép chuyển đổi.

## 5. Ví dụ xuyên suốt: yêu cầu đăng ký lớp học

Giả định nghiệp vụ minh họa:

- **R1:** Chỉ học viên đã được xác thực có thể yêu cầu đăng ký cho chính mình.
- **R2:** Đợt mở lớp phải tồn tại và đang nhận đăng ký.
- **R3:** Số đăng ký hoạt động không vượt quá sức chứa đợt lớp.
- **R4:** Một học viên chỉ có tối đa một đăng ký hoạt động trong cùng đợt lớp.
- **R5:** Một yêu cầu được tiếp nhận sẽ tạo `Enrollment` ở trạng thái `PENDING`; **chưa đồng nghĩa với được xác nhận chính thức**.
- **R6:** `requestId` được dùng làm khóa idempotency trong phạm vi đã xác định; retry cùng key/cùng payload không được tạo thêm đăng ký.
- **R7:** Nếu mạng lỗi sau khi gửi lệnh commit, adapter không được nói chắc “chưa đăng ký”; trạng thái commit có thể chưa xác minh.

Các quy tắc trên **phục vụ ví dụ học tập**, không phải quy định bắt buộc của mọi nền tảng khóa học. Trong hệ thống thật còn có học phí, thời gian hủy, danh sách chờ và phân quyền đăng ký hộ, mỗi thứ cần được xác định riêng.

### Mỗi bên có ngôn ngữ riêng

| Thế giới bên ngoài | Hợp đồng application/domain |
| --- | --- |
| `POST /offerings/:offeringId/enrollments` | `RequestEnrollment.execute(input)` |
| Header `Idempotency-Key` | `requestId` |
| Auth principal trong HTTP middleware | `learnerId` tin cậy trong command |
| Body JSON/route string | Input model có kiểu ổn định |
| `201 Created` và JSON `data.enrollmentId` | `ACCEPTED` + `enrollmentId` |
| `409 Conflict` | `ALREADY_ENROLLED`, `OFFERING_CLOSED` hoặc `OFFERING_FULL` |
| `course_offerings.id`, `status_code`, `reserved_count` | `offeringId`, trạng thái/điều kiện miền |
| SQLSTATE / exception ORM | Lỗi persistence trung lập hoặc quyết định nghiệp vụ |
| `enrollments.enrollment_id` | `Enrollment.id` |
| Timestamp database | Thời điểm yêu cầu theo hợp đồng ứng dụng |

Không có ánh xạ “một-một bắt buộc” giữa HTTP status và outcome: nhiều kết quả nghiệp vụ có thể cùng mã 409 nhưng khác **error code và cách người dùng xử lý**. Ngược lại, một use case có thể được gọi từ CLI và trả chính các outcome đó dưới dạng text/exit code riêng.

## 6. Domain và các hợp đồng ứng dụng: hoàn toàn không biết HTTP/SQL

Đoạn mã sau dùng TypeScript để làm rõ hướng import. Mỗi khối đại diện cho **một file riêng**, không phải tất cả được dán vào cùng một file để build.

### 6.1. Entity bảo vệ trạng thái đầu và danh tính

```typescript
// domain/enrollments/Enrollment.ts
export type EnrollmentStatus = "PENDING" | "CONFIRMED" | "CANCELLED";

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly offeringId: string,
    public readonly learnerId: string,
    public readonly requestedAtEpochMs: number,
    private currentStatus: EnrollmentStatus
  ) {
    if (!id.trim() || !offeringId.trim() || !learnerId.trim()) {
      throw new Error("ENROLLMENT_IDENTIFIERS_REQUIRED");
    }
    if (!Number.isSafeInteger(requestedAtEpochMs) ||
        requestedAtEpochMs < 0) {
      throw new Error("INVALID_ENROLLMENT_TIME");
    }
  }

  static request(input: {
    id: string;
    offeringId: string;
    learnerId: string;
    requestedAtEpochMs: number;
  }): Enrollment {
    return new Enrollment(
      input.id,
      input.offeringId,
      input.learnerId,
      input.requestedAtEpochMs,
      "PENDING"
    );
  }

  // Dùng riêng cho việc dựng lại từ storage; vẫn cần validation.
  static rehydrate(input: {
    id: string;
    offeringId: string;
    learnerId: string;
    requestedAtEpochMs: number;
    status: EnrollmentStatus;
  }): Enrollment {
    if (!["PENDING", "CONFIRMED", "CANCELLED"].includes(input.status)) {
      throw new Error("INVALID_ENROLLMENT_STATUS");
    }
    return new Enrollment(
      input.id,
      input.offeringId,
      input.learnerId,
      input.requestedAtEpochMs,
      input.status
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  confirm(): void {
    if (this.currentStatus !== "PENDING") {
      throw new Error("ONLY_PENDING_CAN_BE_CONFIRMED");
    }
    this.currentStatus = "CONFIRMED";
  }
}
```

Entity không chứa `@Entity`, `Express.Request` hay `PrismaClient`. `requestedAtEpochMs` là một số nguyên chỉ thời điểm theo mili giây UTC để tránh đưa một `Date` có thể thay đổi vào trạng thái công khai của object. Quy tắc thời gian mang ý nghĩa khác có thể được mô hình hóa bằng value object riêng.

Phương thức `confirm()` chỉ bảo vệ chuyển trạng thái nội bộ; **không có nghĩa use case RequestEnrollment được quyền xác nhận ngay**. Vấn đề đủ sức chứa và tranh chấp giữa nhiều học viên phải được bảo đảm ở ranh giới nhất quán phù hợp, không thể chỉ dựa vào một object `Enrollment`.

### 6.2. Input port và kết quả của use case

```typescript
// application/enrollments/RequestEnrollmentContract.ts
export type RequestEnrollmentInput = Readonly<{
  offeringId: string;
  learnerId: string;
  requestId: string;
}>;

export type RequestEnrollmentResult =
  | { kind: "ACCEPTED"; enrollmentId: string; status: "PENDING" }
  | { kind: "ALREADY_ENROLLED"; enrollmentId: string }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "OFFERING_CLOSED" }
  | { kind: "OFFERING_FULL" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" }
  | { kind: "OUTCOME_UNKNOWN"; requestId: string };

export interface RequestEnrollmentInputPort {
  execute(input: RequestEnrollmentInput): Promise<RequestEnrollmentResult>;
}
```

Kiểu kết quả trên không mang HTTP status, tên cột hay mã lỗi ORM. Nó cũng **không hứa xác nhận chính thức**: `ACCEPTED` đi với trạng thái `PENDING`. `OUTCOME_UNKNOWN` dành riêng cho trường hợp chưa thể chứng minh kết quả ghi khi lỗi vận hành, không được nhầm với `OFFERING_FULL`.

### 6.3. Output port theo bảo đảm cần thiết

```typescript
// application/enrollments/EnrollmentWritePort.ts
import type { Enrollment }
  from "../../domain/enrollments/Enrollment";

export type EnrollmentWriteDecision =
  | { kind: "CREATED"; enrollmentId: string }
  | { kind: "ALREADY_ACTIVE"; enrollmentId: string }
  | { kind: "NOT_FOUND" }
  | { kind: "CLOSED" }
  | { kind: "FULL" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" }
  | { kind: "OUTCOME_UNKNOWN" };

export interface EnrollmentWritePort {
  // Contract: nguyên tử về sức chứa, đăng ký trùng và requestId;
  // CREATED chỉ khi transaction đã commit/được xác minh.
  createPendingIfEligible(input: {
    requestId: string;
    enrollment: Enrollment;
  }): Promise<EnrollmentWriteDecision>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdGenerator {
  nextId(): string;
}
```

Cần đọc tên `createPendingIfEligible` như **khả năng nghiệp vụ**. Nó không cho phép SQL adapter tự phát minh điều kiện “đủ điều kiện”; bộ quy tắc R2–R6 là **hợp đồng phía trong**. Adapter có quyền chọn cơ chế kiểm tra nguyên tử bằng khóa, constraint và transaction. Khi luật đủ điều kiện phức tạp hơn, domain policy/use case cần là nơi định nghĩa quy tắc, còn adapter thực hiện bảo đảm ghi nhất quán tương ứng.

### 6.4. Use case điều phối và giữ nguyên ngữ nghĩa

```typescript
// application/enrollments/RequestEnrollment.ts
import { Enrollment } from "../../domain/enrollments/Enrollment";
import type {
  RequestEnrollmentInput,
  RequestEnrollmentInputPort,
  RequestEnrollmentResult
} from "./RequestEnrollmentContract";
import type {
  EnrollmentWritePort,
  Clock,
  EnrollmentIdGenerator
} from "./EnrollmentWritePort";

export class RequestEnrollment implements RequestEnrollmentInputPort {
  constructor(
    private readonly writer: EnrollmentWritePort,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator
  ) {}

  async execute(
    input: RequestEnrollmentInput
  ): Promise<RequestEnrollmentResult> {
    if (!input.offeringId.trim() ||
        !input.learnerId.trim() ||
        !input.requestId.trim()) {
      throw new Error("INVALID_ENROLLMENT_INPUT");
    }

    const enrollment = Enrollment.request({
      id: this.ids.nextId(),
      offeringId: input.offeringId,
      learnerId: input.learnerId,
      requestedAtEpochMs: this.clock.nowEpochMs()
    });

    const decision = await this.writer.createPendingIfEligible({
      requestId: input.requestId,
      enrollment
    });

    switch (decision.kind) {
      case "CREATED":
        return {
          kind: "ACCEPTED",
          enrollmentId: decision.enrollmentId,
          status: "PENDING"
        };
      case "ALREADY_ACTIVE":
        return {
          kind: "ALREADY_ENROLLED",
          enrollmentId: decision.enrollmentId
        };
      case "NOT_FOUND":
        return { kind: "OFFERING_NOT_FOUND" };
      case "CLOSED":
        return { kind: "OFFERING_CLOSED" };
      case "FULL":
        return { kind: "OFFERING_FULL" };
      case "IDEMPOTENCY_KEY_REUSED":
        return { kind: "IDEMPOTENCY_KEY_REUSED" };
      case "OUTCOME_UNKNOWN":
        return { kind: "OUTCOME_UNKNOWN", requestId: input.requestId };
    }
  }
}
```

Dù `RequestEnrollment` gọi một implementation SQL lúc runtime, class này chỉ import domain và interface application. Một use case khác có thể phát `ConfirmEnrollment` hoặc `CancelEnrollment` sau này; không để controller trực tiếp gọi `enrollment.confirm()` rồi ghi database.

**Giới hạn minh họa:** port phải xử lý các race giữa check sức chứa, trạng thái đợt lớp và insert. Nếu một hệ thống thật có xác thực theo nhiều tenant, điều kiện thanh toán hay cơ chế dọn idempotency key, cần làm rõ chúng trong **hợp đồng ứng dụng** và test tương ứng. Code ở đây chưa phải hệ thống đăng ký thực tế hoàn chỉnh.

## 7. HTTP controller là input adapter, không phải nơi chứa policy

Thay vì import một framework cụ thể vào ví dụ, ta mô tả request/response tối giản mà **HTTP adapter** sở hữu. Khi triển khai Express, NestJS, Spring hay Fastify, chính adapter sẽ đọc object framework và tạo các kiểu này.

```typescript
// adapters/http/EnrollmentHttpTypes.ts
export type EnrollmentHttpRequest = {
  params: { offeringId?: string };
  headers: { "idempotency-key"?: string };
  principal: { learnerId: string } | null;
};

export type EnrollmentHttpResponse = {
  statusCode: number;
  body: unknown;
  headers?: Record<string, string>;
};
```

Các kiểu `EnrollmentHttpRequest` và `EnrollmentHttpResponse` thuộc **thế giới HTTP adapter**. Chúng không nên xuất hiện trong constructor hoặc phương thức của `Enrollment` hay `RequestEnrollment`.

### 7.1. Controller xử lý cú pháp và lấy danh tính tin cậy

```typescript
// adapters/http/RequestEnrollmentController.ts
import type { RequestEnrollmentInputPort }
  from "../../application/enrollments/RequestEnrollmentContract";
import type {
  EnrollmentHttpRequest,
  EnrollmentHttpResponse
} from "./EnrollmentHttpTypes";
import { EnrollmentHttpPresenter }
  from "./EnrollmentHttpPresenter";

export class RequestEnrollmentController {
  constructor(
    private readonly useCase: RequestEnrollmentInputPort,
    private readonly presenter: EnrollmentHttpPresenter
  ) {}

  async handle(
    request: EnrollmentHttpRequest
  ): Promise<EnrollmentHttpResponse> {
    if (!request.principal) {
      return {
        statusCode: 401,
        body: { error: { code: "UNAUTHENTICATED" } }
      };
    }

    const offeringId = request.params.offeringId?.trim();
    const requestId = request.headers["idempotency-key"]?.trim();

    if (!offeringId || !requestId) {
      return {
        statusCode: 400,
        body: { error: { code: "MISSING_REQUIRED_INPUT" } }
      };
    }

    const result = await this.useCase.execute({
      offeringId,
      requestId,
      learnerId: request.principal.learnerId
    });

    return this.presenter.present(result);
  }
}
```

Quan sát:

1. **HTTP-specific:** controller biết `401`, `400`, header `idempotency-key` và route param.
2. **Boundary-specific:** controller truyền `RequestEnrollmentInput` theo interface trong application, không chuyển nguyên `request` vào use case.
3. **Trusted identity:** `learnerId` lấy từ principal đã xác thực, không nhận tự do từ JSON body.
4. **Không có SQL hoặc trạng thái miền tùy ý:** controller không gọi transaction hay sửa `Enrollment.status`.
5. **Không quyết định đợt lớp còn chỗ:** quyết định thuộc use case/domain và output port theo hợp đồng nhất quán.

Trong ứng dụng thật, middleware xác thực cung cấp principal, và adapter còn cần kiểm tra định dạng ID/key, độ dài, rate limit, truyền correlation ID, validate schema của payload và mapping exception chung. **Đầu vào bị từ chối ở HTTP chưa phải một từ chối theo luật nghiệp vụ**.

## 8. Presenter chuyển kết quả use case thành view model hoặc response

Một presenter có thể là class, hàm hoặc đối tượng triển khai **output boundary**. Nhiệm vụ là tạo hình thức trình bày mong muốn: HTTP response, HTML view model, CLI text, GraphQL result...

Ví dụ presenter HTTP:

```typescript
// adapters/http/EnrollmentHttpPresenter.ts
import type { RequestEnrollmentResult }
  from "../../application/enrollments/RequestEnrollmentContract";
import type { EnrollmentHttpResponse }
  from "./EnrollmentHttpTypes";

export class EnrollmentHttpPresenter {
  present(result: RequestEnrollmentResult): EnrollmentHttpResponse {
    switch (result.kind) {
      case "ACCEPTED":
        return {
          statusCode: 201,
          body: {
            data: {
              enrollmentId: result.enrollmentId,
              status: result.status
            }
          }
        };
      case "ALREADY_ENROLLED":
        return {
          statusCode: 200,
          body: {
            data: {
              enrollmentId: result.enrollmentId,
              alreadyEnrolled: true
            }
          }
        };
      case "OFFERING_NOT_FOUND":
        return {
          statusCode: 404,
          body: { error: { code: "OFFERING_NOT_FOUND" } }
        };
      case "OFFERING_CLOSED":
        return {
          statusCode: 409,
          body: { error: { code: "OFFERING_CLOSED" } }
        };
      case "OFFERING_FULL":
        return {
          statusCode: 409,
          body: { error: { code: "OFFERING_FULL" } }
        };
      case "IDEMPOTENCY_KEY_REUSED":
        return {
          statusCode: 409,
          body: { error: { code: "IDEMPOTENCY_KEY_REUSED" } }
        };
      case "OUTCOME_UNKNOWN":
        return {
          statusCode: 503,
          body: {
            error: {
              code: "OUTCOME_UNKNOWN",
              requestId: result.requestId,
              message: "Chưa xác minh được kết quả. Hãy tra cứu hoặc thử lại với cùng khóa yêu cầu."
            }
          }
        };
    }
  }
}
```

Ở ví dụ này, `OUTCOME_UNKNOWN` có **HTTP 503 theo quy ước minh họa** nhưng body nêu rõ rằng chưa biết giao dịch đã commit hay chưa; client không được tự đổi sang `requestId` mới khi retry. Một hệ thống API khác có thể chọn mã khác nếu tài liệu chính thức bảo toàn đúng nghĩa.

Presenter không có cơ sở để chuyển `ACCEPTED` thành `CONFIRMED` hay `COMPLETED` cho đẹp giao diện. Nó chỉ **diễn đạt trung thực** kết quả application. Một lớp UI khác có thể dịch mã lỗi sang ngôn ngữ hiển thị, nhưng không được làm sai trạng thái nghiệp vụ.

### 8.1. Trả result trực tiếp hay dùng output boundary interface?

Hai kiểu tổ chức đều hợp lệ:

- **Return-result:** `RequestEnrollment.execute()` trả `RequestEnrollmentResult`; HTTP adapter gọi `EnrollmentHttpPresenter.present(result)`. Thuận lợi cho request-response ngắn, unit test bằng giá trị trả về.
- **Output-boundary callback:** use case gọi `outputBoundary.present(outputData)` qua interface được định nghĩa **ở phía trong**; presenter implement interface đó và tạo view model ở bên ngoài. Hữu ích khi cần thay đổi luồng output hoặc tổ chức presenter theo phong cách Clean Architecture cổ điển.

```typescript
// application/enrollments/EnrollmentOutputBoundary.ts
import type { RequestEnrollmentResult }
  from "./RequestEnrollmentContract";

export interface EnrollmentOutputBoundary {
  present(output: RequestEnrollmentResult): void;
}
```

Nếu chọn callback, không đưa `EnrollmentHttpResponse` vào `EnrollmentOutputBoundary`; adapter presenter lưu/chuyển view model hoặc kết quả qua cơ chế ngoài phù hợp. **Không cần vừa bắt use case phụ thuộc presenter HTTP vừa nói rằng đã đảo chiều phụ thuộc**.

Trong cả hai cách, **result của application được định nghĩa bởi phía trong**, và mọi định dạng HTTP/CLI phụ thuộc vào result chứ không bắt result phụ thuộc HTTP/CLI.

## 9. Persistence adapter: chuyển output port thành transaction và dữ liệu lưu trữ

Ví dụ cơ sở dữ liệu dùng cột `enrollment_id`, `offering_id`, `learner_id` và `status_code`. Các cột này là **chi tiết của storage**, có thể đổi độc lập với tên thuộc tính miền.

### 9.1. Mapper chuyển domain entity sang row

```typescript
// adapters/persistence/EnrollmentRowMapper.ts
import type { Enrollment }
  from "../../domain/enrollments/Enrollment";

export type EnrollmentInsertRow = {
  enrollment_id: string;
  offering_id: string;
  learner_id: string;
  status_code: "PENDING";
  requested_at_epoch_ms: number;
};

export function toInsertRow(
  enrollment: Enrollment
): EnrollmentInsertRow {
  if (enrollment.status !== "PENDING") {
    throw new Error("ONLY_PENDING_ENROLLMENT_CAN_BE_INSERTED");
  }

  return {
    enrollment_id: enrollment.id,
    offering_id: enrollment.offeringId,
    learner_id: enrollment.learnerId,
    status_code: "PENDING",
    requested_at_epoch_ms: enrollment.requestedAtEpochMs
  };
}
```

**Hướng import:** mapper ở `adapters/persistence` biết `domain/enrollments/Enrollment`, nhưng entity **không biết** `EnrollmentInsertRow`. Domain có thể đổi phương thức thực thi nội bộ mà SQL schema không nhất thiết đổi; SQL schema có thể đổi tên cột mà domain không phải thay.

Nếu adapter đọc dữ liệu để dựng lại entity, có thể dùng `Enrollment.rehydrate(...)` sau khi **kiểm tra dữ liệu storage**, phân biệt lỗi dữ liệu hỏng với kết quả nghiệp vụ như `OFFERING_FULL`. Không dùng setter tự do để tạo trạng thái bất hợp lệ cho đủ dữ liệu.

### 9.2. SQL gateway nằm sau một hợp đồng kỹ thuật riêng

Thay vì giả vờ implement một transaction đầy đủ chỉ bằng vài dòng, ta diễn đạt cách **SQL gateway** cung cấp kết quả đã commit. Phần SQL/ORM triển khai giao dịch thực sẽ tùy driver, schema, isolation và constraint của hệ thống.

```typescript
// adapters/persistence/TransactionalEnrollmentGateway.ts
import type { EnrollmentInsertRow }
  from "./EnrollmentRowMapper";

export type DatabaseEnrollmentOutcome =
  | { code: "INSERTED"; enrollmentId: string }
  | { code: "EXISTS"; enrollmentId: string }
  | { code: "MISSING_OFFERING" }
  | { code: "OFFERING_NOT_OPEN" }
  | { code: "NO_CAPACITY" }
  | { code: "KEY_REUSED" }
  | { code: "COMMIT_UNCERTAIN" };

export interface TransactionalEnrollmentGateway {
  // Thực thi và ghi outcome idempotency trong cùng transaction.
  // INSERTED được trả sau khi commit đã xác nhận.
  createPendingAtomically(input: {
    requestId: string;
    row: EnrollmentInsertRow;
  }): Promise<DatabaseEnrollmentOutcome>;
}
```

Ở đây `TransactionalEnrollmentGateway` **không phải application output port**. Nó là abstraction thuộc **persistence adapter**, có thể hiện thực bằng driver/ORM cụ thể. Nó không được import vào application; nếu chuyển PostgreSQL sang công nghệ khác thì phần adapter/gateway này thay đổi, không phải `RequestEnrollment`.

### 9.3. Adapter thực thi output port và ánh xạ lỗi kỹ thuật

```typescript
// adapters/persistence/SqlEnrollmentWriteAdapter.ts
import type {
  EnrollmentWritePort,
  EnrollmentWriteDecision
} from "../../application/enrollments/EnrollmentWritePort";
import { toInsertRow } from "./EnrollmentRowMapper";
import type { TransactionalEnrollmentGateway }
  from "./TransactionalEnrollmentGateway";

export class SqlEnrollmentWriteAdapter implements EnrollmentWritePort {
  constructor(private readonly sql: TransactionalEnrollmentGateway) {}

  async createPendingIfEligible(input: Parameters<
    EnrollmentWritePort["createPendingIfEligible"]
  >[0]): Promise<EnrollmentWriteDecision> {
    const decision = await this.sql.createPendingAtomically({
      requestId: input.requestId,
      row: toInsertRow(input.enrollment)
    });

    switch (decision.code) {
      case "INSERTED":
        return {
          kind: "CREATED",
          enrollmentId: decision.enrollmentId
        };
      case "EXISTS":
        return {
          kind: "ALREADY_ACTIVE",
          enrollmentId: decision.enrollmentId
        };
      case "MISSING_OFFERING":
        return { kind: "NOT_FOUND" };
      case "OFFERING_NOT_OPEN":
        return { kind: "CLOSED" };
      case "NO_CAPACITY":
        return { kind: "FULL" };
      case "KEY_REUSED":
        return { kind: "IDEMPOTENCY_KEY_REUSED" };
      case "COMMIT_UNCERTAIN":
        return { kind: "OUTCOME_UNKNOWN" };
    }
  }
}
```

Adapter chịu trách nhiệm **dịch mã storage** (ví dụ `NO_CAPACITY`) sang **kết quả của output port** (`FULL`); use case không biết enum/cột database. Nếu driver có lỗi chưa được mô hình hóa, infrastructure phải phân loại hoặc chuyển qua error boundary theo contract, **không tự coi mọi exception là `FULL`**.

Cần phân biệt:

- `COMMIT_UNCERTAIN`: **chưa biết có ghi thành công hay không**. Nếu nhận được kết quả này, input adapter cần hướng dẫn tra cứu hoặc retry với cùng request ID.
- Rollback được xác nhận hoặc chưa gửi lệnh: có thể là lỗi **chắc chắn chưa ghi**, dùng cơ chế trả lỗi tương ứng, khác hoàn toàn commit-unknown.
- Hạ tầng không thể xác minh trạng thái: không được trả `CREATED` chỉ để giảm lỗi hiển thị.

### 9.4. Port “nguyên tử” không phải phép thuật

Nếu quy tắc là “mỗi học viên chỉ đăng ký một lần, tổng số chỗ không vượt `capacity`”, SQL gateway phải dùng **transaction/conditional update, khóa/constraint và idempotency** thích hợp. Một cách mô tả sơ lược:

```text
BEGIN TRANSACTION
  - Khóa hoặc nhận diện requestId để chống thực thi lại.
  - Nếu đã có outcome cho cùng requestId/payload: trả outcome cũ.
  - Nếu requestId được dùng cho payload khác: KEY_REUSED.
  - Bảo đảm quyết định với offering được tuần tự hóa hoặc nguyên tử.
  - Kiểm tra learner đã đăng ký hoạt động, offering mở, sức chứa.
  - Tạo enrollment PENDING và cập nhật số chỗ theo transaction.
  - Ghi quyết định cuối cùng cùng requestId.
COMMIT
Chỉ sau khi xác nhận COMMIT mới trả INSERTED/EXISTS/...
```

Dãy bước là **pseudo-code minh họa**, không phải implementation hoàn chỉnh. Cần quy định rõ thứ tự kết quả, phạm vi idempotency key, thời hạn giữ lịch sử và khi đọc từ replica có thể trễ. Một SQL adapter khác dùng cách khóa khác vẫn có thể hợp lệ **nếu bảo đảm quan sát được không thay đổi**.

## 10. Composition root ghép mọi phía, nhưng không đưa dependency vào lõi

```typescript
// bootstrap/buildRequestEnrollmentController.ts
import { RequestEnrollment }
  from "../application/enrollments/RequestEnrollment";
import { RequestEnrollmentController }
  from "../adapters/http/RequestEnrollmentController";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";
import { SqlEnrollmentWriteAdapter }
  from "../adapters/persistence/SqlEnrollmentWriteAdapter";
import type { TransactionalEnrollmentGateway }
  from "../adapters/persistence/TransactionalEnrollmentGateway";
import type {
  Clock,
  EnrollmentIdGenerator
} from "../application/enrollments/EnrollmentWritePort";

export function buildRequestEnrollmentController(deps: {
  gateway: TransactionalEnrollmentGateway;
  clock: Clock;
  ids: EnrollmentIdGenerator;
}): RequestEnrollmentController {
  const writer = new SqlEnrollmentWriteAdapter(deps.gateway);
  const useCase = new RequestEnrollment(writer, deps.clock, deps.ids);
  const presenter = new EnrollmentHttpPresenter();

  return new RequestEnrollmentController(useCase, presenter);
}
```

Composition root có thể biết `SqlEnrollmentWriteAdapter` và controller. Chính sách nghiệp vụ **không** phụ thuộc composition root. Muốn đổi gateway hoặc presenter, cập nhật wiring/test ở vòng ngoài, không cần sửa cách `Enrollment` kiểm tra invariant.

Có thể dùng framework dependency injection hoặc ghép tay. **DI container không phải mục tiêu của Clean Architecture**; mục tiêu là cách các dependency được định hướng và loại bỏ khỏi lõi.

## 11. Mapping lỗi: không để ORM exception thành lỗi nghiệp vụ giả

Interface Adapter phải phản ánh **ngữ nghĩa thật** của một lỗi, không chỉ đổi tên exception.

| Nguồn lỗi bên ngoài | Adapter cần phân tích | Đầu ra phía trong/ngoài |
| --- | --- | --- |
| Request thiếu `Idempotency-Key` | Sai hợp đồng HTTP input | HTTP 400, chưa gọi use case |
| Chưa đăng nhập | Không có principal tin cậy | HTTP 401 ở input boundary |
| Đợt lớp không tồn tại | Kết quả nghiệp vụ đã xác nhận | `OFFERING_NOT_FOUND` → presenter 404 |
| Đợt lớp hết chỗ | Kết quả nghiệp vụ đã xác nhận nguyên tử | `OFFERING_FULL` → presenter 409 |
| Trùng đăng ký hoạt động | Có enrollment cũ | `ALREADY_ENROLLED` và ID hiện có |
| Unique constraint violation của SQL | Xác định ràng buộc nào bị vi phạm, có race không? | Mapping thành kết quả đúng **sau khi xác minh**, không trả nguyên SQLSTATE |
| Database timeout **trước gửi lệnh** | Có chứng cứ thao tác chưa chạy? | Lỗi tạm thời, có thể retry theo contract |
| Mất kết nối **sau gửi commit** | Không biết transaction đã commit chưa | `OUTCOME_UNKNOWN`, không khẳng định rollback |
| Row lưu trữ sai enum | Dữ liệu/adapter không tương thích | Lỗi tích hợp, quan sát/điều tra; không giả lập kết quả nghiệp vụ |
| Driver exception bất ngờ | Chưa phân loại được một cách an toàn | Error boundary trung lập + logging, không rò secret |

Một SQL adapter có thể dùng exception class của ORM trong code **của chính nó**, nhưng loại exception ấy không nên xuất hiện trong output port hoặc `RequestEnrollmentResult`. Tại input adapter, error handler có trách nhiệm bảo vệ thông tin nội bộ, cung cấp mã lỗi ổn định và ghi trace.

**Không được coi HTTP 409 luôn là lỗi nghiệp vụ và HTTP 500 luôn là đã rollback:** HTTP status là kết quả mapping, không phải bằng chứng về transaction. Nếu dịch vụ bên ngoài dùng status code không đồng nhất, adapter phải dựa trên **hợp đồng của nhà cung cấp** và các dữ kiện có thể xác minh.

## 12. Presenter khác view, UI component và framework ở điểm nào?

Một **presenter** chuyển application output thành cấu trúc phù hợp cho hiển thị; **view** kết xuất cấu trúc đó bằng HTML, mobile UI, console hoặc công nghệ khác. Trong API chỉ trả JSON, presenter có thể gần như chính là response mapper. Với web UI phức tạp, presenter có thể chuẩn hóa số tiền, ngày tháng, trạng thái, quyền thao tác cho view model.

Ví dụ:

- Application trả `{ kind: "ACCEPTED", enrollmentId, status: "PENDING" }`.
- HTTP presenter trả `201` cùng JSON `{ data: { enrollmentId, status: "PENDING" } }`.
- CLI presenter có thể trả text “Đã nhận yêu cầu đăng ký; mã: ...”.
- Mobile presenter có thể tạo view model riêng để hiển thị một trạng thái **đang chờ**, không phải đã xác nhận.

Trình bày **số tiền, ngày giờ hay thông báo lỗi theo locale** thuộc boundary hiển thị. Nhưng **quy tắc tính học phí, xét hoàn phí hoặc thời hạn đăng ký** không thể thay đổi chỉ vì chuyển locale.

### 12.1. Presenter không được bí mật sửa policy

Một dấu hiệu sai là presenter truy vấn database bổ sung rồi tự phán đoán “còn chỗ không”, hoặc hiện `CONFIRMED` nếu HTTP status 201 dù use case trả `PENDING`. Khi phát hiện UI cần thông tin mới, hãy thiết kế **output model/read use case** có hợp đồng rõ, hoặc một truy vấn riêng, thay vì nhúng business logic vào presenter.

### 12.2. Presenter có thể dùng helper chung không?

Có, khi helper chỉ làm **formatting/mapping** như định dạng tiền theo locale, loại trường không được công khai hay chuyển UTC sang timezone hiển thị. Không cần nhân bản một formatter cho mọi adapter. Nhưng module formatter ngoài **không nên** được import ngược vào domain nếu nó chứa giao thức/framework.

## 13. Adapter tích hợp bên ngoài và Anti-Corruption Layer

Khi ứng dụng gọi API của đối tác, nguy cơ không chỉ là phụ thuộc HTTP mà còn là **phụ thuộc ngôn ngữ nghiệp vụ của đối tác**.

Ví dụ một nhà cung cấp trả:

```json
{
  "class_no": "EXT-17",
  "seat_flag": "Y",
  "enrolment_state": "W"
}
```

Trong miền nội bộ, `seat_flag="Y"` có thể tương ứng “có thể tiếp nhận yêu cầu”, còn `enrolment_state="W"` là “đang chờ”. Tuy nhiên, ý nghĩa thực tế phải được xác nhận bằng tài liệu/hợp đồng đối tác: “Y” có thể là chỉ báo cache, không bảo đảm còn chỗ khi ghi.

Một **Anti-Corruption Layer (ACL)** tại integration adapter:

- Dịch cấu trúc và thuật ngữ của đối tác sang **khái niệm miền nội bộ**;
- Kiểm tra giá trị enum/định dạng lạ, không âm thầm mặc định;
- Duy trì bảng ánh xạ mã lỗi và độ chắc chắn của kết quả;
- Ngăn `ExternalEnrollmentDto` rò vào entity/use case;
- Có thể kết hợp nhiều request API bên ngoài để thực thi một output port **nếu vẫn đáp ứng bảo đảm đã cam kết**.

Ví dụ:

```typescript
// adapters/partner/OfferingAvailabilityMapper.ts
export type ExternalAvailabilityDto = {
  class_no: string;
  seat_flag: "Y" | "N";
};

export type OfferingAvailability = {
  offeringId: string;
  seatsAdvertisedAvailable: boolean;
};

export function toOfferingAvailability(
  dto: ExternalAvailabilityDto
): OfferingAvailability {
  if (!dto.class_no.trim() ||
      (dto.seat_flag !== "Y" && dto.seat_flag !== "N")) {
    throw new Error("INVALID_PARTNER_AVAILABILITY");
  }

  return {
    offeringId: dto.class_no,
    seatsAdvertisedAvailable: dto.seat_flag === "Y"
  };
}
```

Tên `seatsAdvertisedAvailable` cố ý nhấn mạnh **đây là dữ liệu đối tác công bố**, chưa phải bằng chứng có thể ghi đăng ký nguyên tử. Nếu adapter không thể chứng minh contract `createPendingIfEligible`, nó không nên tự nhận mình implement đầy đủ port đó. Có thể cần **thay đổi thiết kế** thành port hỏi khả năng và port gửi yêu cầu bất đồng bộ, cùng use case theo dõi kết quả.

## 14. Kiểm thử ranh giới chuyển đổi

Thay vì chỉ kiểm thử business logic của use case, hãy kiểm thử **mọi phép dịch tại ranh giới**. Một cách tổ chức:

| Cấp kiểm thử | Đối tượng | Câu hỏi chính |
| --- | --- | --- |
| **Unit test controller** | Fake input port, request HTTP mẫu | Có lấy ID từ principal, parse đúng header/route, từ chối lỗi cú pháp? |
| **Unit test presenter** | Application result mẫu | Có status code, body và mã lỗi đúng, không hứa thành công quá mức? |
| **Unit test mapper** | Domain object hoặc row/DTO mẫu | Field, enum, đơn vị, timezone, nullable, dữ liệu lạ được chuyển đúng? |
| **Use case test** | Fake output port | Chính sách điều phối và kết quả của application không phụ thuộc HTTP/SQL? |
| **Adapter contract/integration test** | SQL/ORM/API thật | Có thỏa tính nhất quán, idempotency, lỗi và transaction của output port? |
| **Architecture test** | Module dependency graph | Có import từ domain/application vào adapter/ORM/framework không? |
| **E2E/contract API test** | Controller → use case → adapter → presenter | Mục tiêu người dùng, bảo mật và phản hồi có khớp hợp đồng không? |

### 14.1. Test controller bằng fake input port

```typescript
// tests/RequestEnrollmentController.test.ts
import { expect, it } from "vitest";
import { RequestEnrollmentController }
  from "../adapters/http/RequestEnrollmentController";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";
import type {
  RequestEnrollmentInput,
  RequestEnrollmentInputPort
} from "../application/enrollments/RequestEnrollmentContract";

it("dùng learnerId từ principal chứ không từ người gửi", async () => {
  let seen: RequestEnrollmentInput | undefined;

  const fake: RequestEnrollmentInputPort = {
    async execute(input) {
      seen = input;
      return {
        kind: "ACCEPTED",
        enrollmentId: "E-9",
        status: "PENDING"
      };
    }
  };

  const controller = new RequestEnrollmentController(
    fake, new EnrollmentHttpPresenter()
  );
  const result = await controller.handle({
    params: { offeringId: "O-17" },
    headers: { "idempotency-key": "REQ-17" },
    principal: { learnerId: "L-9" }
  });

  expect(seen).toEqual({
    offeringId: "O-17",
    learnerId: "L-9",
    requestId: "REQ-17"
  });
  expect(result.statusCode).toBe(201);
  expect(result.body).toEqual({
    data: { enrollmentId: "E-9", status: "PENDING" }
  });
});

it("không gọi use case khi chưa xác thực", async () => {
  let invoked = false;

  const fake: RequestEnrollmentInputPort = {
    async execute() {
      invoked = true;
      return { kind: "OFFERING_FULL" };
    }
  };
  const controller = new RequestEnrollmentController(
    fake, new EnrollmentHttpPresenter()
  );

  const result = await controller.handle({
    params: { offeringId: "O-17" },
    headers: { "idempotency-key": "REQ-17" },
    principal: null
  });

  expect(result.statusCode).toBe(401);
  expect(invoked).toBe(false);
});
```

Test controller không cần database vì nó chỉ kiểm tra **phép dịch và quyền truy cập tại biên**. Test này cũng chưa chứng minh middleware thật đã xác thực đúng; phải có integration/E2E test cho việc dựng principal từ token hợp lệ.

### 14.2. Test presenter bằng result thuần

```typescript
// tests/EnrollmentHttpPresenter.test.ts
import { expect, it } from "vitest";
import { EnrollmentHttpPresenter }
  from "../adapters/http/EnrollmentHttpPresenter";

it("phân biệt hết chỗ với không tìm thấy lớp", () => {
  const presenter = new EnrollmentHttpPresenter();

  expect(presenter.present({ kind: "OFFERING_FULL" }))
    .toEqual({
      statusCode: 409,
      body: { error: { code: "OFFERING_FULL" } }
    });

  expect(presenter.present({ kind: "OFFERING_NOT_FOUND" }))
    .toEqual({
      statusCode: 404,
      body: { error: { code: "OFFERING_NOT_FOUND" } }
    });
});

it("không khẳng định thành công khi outcome chưa rõ", () => {
  const response = new EnrollmentHttpPresenter().present({
    kind: "OUTCOME_UNKNOWN",
    requestId: "REQ-17"
  });

  expect(response.statusCode).toBe(503);
  expect(response.body).toMatchObject({
    error: {
      code: "OUTCOME_UNKNOWN",
      requestId: "REQ-17"
    }
  });
});
```

Test presenter cần kiểm tra cả những trường nhạy cảm **không được lộ** trong body, sự ổn định của error code và khả năng client dùng lại request ID khi retry.

### 14.3. Test mapper và contract SQL adapter

Một test mapper có thể:

```typescript
// tests/EnrollmentRowMapper.test.ts
import { expect, it } from "vitest";
import { Enrollment } from "../domain/enrollments/Enrollment";
import { toInsertRow }
  from "../adapters/persistence/EnrollmentRowMapper";

it("ánh xạ domain PENDING thành cấu trúc storage", () => {
  const domain = Enrollment.request({
    id: "E-9",
    offeringId: "O-17",
    learnerId: "L-9",
    requestedAtEpochMs: 1780000000000
  });

  expect(toInsertRow(domain)).toEqual({
    enrollment_id: "E-9",
    offering_id: "O-17",
    learner_id: "L-9",
    status_code: "PENDING",
    requested_at_epoch_ms: 1780000000000
  });
});
```

Nhưng test mapper **không thể chứng minh** rằng câu SQL ở production chống được đăng ký trùng dưới concurrency. Adapter SQL thật cần integration/contract test: 20 request tranh một chỗ, replay cùng request ID sau restart, mất mạng sau COMMIT, lỗi unique constraint, read-back và dữ liệu row không hợp lệ. **Fake không thay thế được kiểm thử mức bảo đảm của persistence**.

### 14.4. Architecture test giúp ranh giới không bị phá

Quy tắc có thể kiểm tra bằng dependency linter, static analysis hoặc tool phù hợp ngôn ngữ:

```text
domain/**       KHÔNG import adapters/**, infrastructure/**, express, prisma...
application/**  KHÔNG import adapters/**, infrastructure/**, express, prisma...
adapters/http/**          CÓ THỂ import application contracts
adapters/persistence/**   CÓ THỂ import domain + application output port
bootstrap/**              CÓ THỂ import application + adapters
```

Việc tách folder **không tự tạo ra Dependency Rule**: nếu `application/RequestEnrollment.ts` import `SqlEnrollmentWriteAdapter` trực tiếp thì vẫn sai hướng phụ thuộc, dù tên folder trông chuẩn.

## 15. Những tình huống mapping cần suy nghĩ kỹ

### 15.1. Null và dữ liệu thiếu

API có thể phân biệt **trường vắng mặt**, `null` và chuỗi rỗng. Domain có thể coi chúng là ba trạng thái khác nhau, hoặc từ chối tất cả. Mapper không nên tùy ý đổi `null` thành `""` vì điều đó có thể biến lỗi dữ liệu thành giá trị hợp lệ.

### 15.2. Đơn vị đo, tiền tệ và thời gian

Database lưu `amount_cents` còn domain dùng `Money`: adapter phải biết **đơn vị nhỏ nhất theo loại tiền**. Tránh chuyển `double` rồi làm tròn không có quy tắc. Thời gian `2026-12-10T08:00:00+07:00` phải được phân biệt với một `LocalDate` không chứa timezone; ánh xạ không được âm thầm làm lệch hạn nghiệp vụ.

### 15.3. Phiên bản schema và tương thích ngược

Client cũ có thể gửi `courseId`, client mới gửi `offeringId`; hệ thống có thể hỗ trợ cả hai tại adapter trong giai đoạn chuyển đổi, nhưng nên chuẩn hóa về **một khái niệm miền đã được thống nhất**. Tương tự, SQL schema cũ có `status_code="W"` và schema mới có `PENDING`. Đó là vấn đề mapping/compatibility, không có nghĩa domain cần giữ tất cả mã trạng thái lịch sử.

### 15.4. Phân trang và truy vấn đọc

Query output port như `ListEnrollmentSummaries` có thể trả read model chuyên biệt. Adapter map pagination cursor, filter và sort từ HTTP sang hợp đồng ứng dụng; database adapter map sang query/index thích hợp. **Không nên đẩy nguyên Prisma query object hoặc MongoDB filter vào use case** chỉ vì nó tiết kiệm mã lúc đầu.

### 15.5. Bất đồng bộ và eventual consistency

Nếu broker chỉ xác nhận “đã nhận message” nhưng use case kỳ vọng “đã hoàn tất đăng ký”, adapter không thỏa hợp đồng. Có thể cần **outbox, inbox/dedupe, polling hoặc một use case có kết quả `ACCEPTED_FOR_PROCESSING`**. Sự khác nhau về mức bảo đảm là **thay đổi semantics**, không phải thay đổi tên class.

### 15.6. Thay framework

Khi đổi từ Express sang Fastify/NestJS, cấu trúc HTTP request hoặc DI adapter có thể đổi. Nếu command/result và entity không đổi, chính sách nghiệp vụ vẫn có thể giữ nguyên. Khi đổi từ PostgreSQL sang API đối tác, cần kiểm tra **bảo đảm của output port** trước khi coi hai implementation tương đương.

## 16. Các lỗi kiến trúc thường gặp ở tầng Interface Adapter

| Dấu hiệu | Hệ quả | Điều chỉnh |
| --- | --- | --- |
| Controller chứa tính toán điều kiện đủ chỗ, transaction và gửi email | Một HTTP route kiêm use case; khó dùng lại/test | Tách orchestration vào use case, storage vào port/adapter |
| Use case nhận `Express.Request` hoặc `HttpServletRequest` | Gắn chính sách vào HTTP | Dùng input model độc lập framework |
| Domain entity nhận `@Entity` hoặc trả `PrismaModel` ra ngoài | Chính sách gắn ORM và schema | Tách persistence model/mapper khi cần |
| Repository port trả thẳng `SQLException` | Application cần biết driver để xử lý | Mapping sang lỗi/kết quả trung lập |
| Presenter truy vấn SQL để quyết định trạng thái | Hiển thị có thể làm thay đổi diễn giải nghiệp vụ | Dùng output model từ use case hoặc read use case riêng |
| Map mọi lỗi adapter thành HTTP 500 | Mất phân biệt lỗi nghiệp vụ, lỗi auth và commit-unknown | Xây error taxonomy và presenter mapping có kiểm thử |
| Map `202 Accepted` từ đối tác thành `COMPLETED` | Hứa kết quả chưa được chứng minh | Giữ trạng thái đang xử lý/unknown hoặc đổi hợp đồng |
| Controller tin `learnerId` trong request body | Người dùng có thể giả danh | Dùng principal đáng tin; kiểm tra ủy quyền |
| Mapper bỏ qua enum lạ và đặt mặc định `PENDING` | Làm sai dữ liệu và che lỗi migration | Từ chối/ghi nhận lỗi tích hợp rõ ràng |
| Gọi `new SqlAdapter()` trực tiếp trong use case | Vi phạm dependency inversion | Ghép implementation tại composition root |
| Thêm adapter chỉ để bọc một dòng gọi không có trách nhiệm chuyển đổi | Tăng boilerplate vô ích | Chỉ tách khi có ranh giới trách nhiệm, khả năng thay thế/test rõ |
| Unit test fake pass, không kiểm tra transaction thật | Race condition hoặc idempotency vẫn sai | Integration/contract test với hạ tầng phù hợp |
| Tất cả controller cùng dùng một `GenericSaveService` | Mục tiêu nghiệp vụ bị che bởi CRUD | Thiết kế port theo use case/khả năng cần thiết |

## 17. Quy trình thiết kế một Interface Adapter từ yêu cầu

Một quy trình có thể thực hiện ở dự án thực tế:

1. **Chốt mục tiêu nghiệp vụ:** actor muốn đạt điều gì, hậu điều kiện nào xác nhận thành công? Ví dụ: “yêu cầu đăng ký đã được tiếp nhận ở PENDING”.
2. **Định nghĩa input/output boundary:** command, result, lỗi, ngữ nghĩa và các đơn vị dữ liệu; không đặt framework type tại đây.
3. **Xác định nguồn dữ liệu tin cậy:** auth principal, request ID, thời gian chuẩn, nguồn đối soát; phân biệt input của người dùng và dữ liệu server.
4. **Đặt chính sách ở phía trong:** entity/value object, domain policy và use case điều phối; xác định các bất biến và mức nhất quán cần thiết.
5. **Thiết kế output port dựa trên nhu cầu:** thao tác và kết quả có tên nghiệp vụ, bảo đảm về commit, idempotency và concurrency khi có.
6. **Viết input adapter:** parse giao thức, validate cấu trúc, tạo command, gọi input port.
7. **Viết presenter:** map output result thành HTTP/CLI/view model; không đổi nghĩa kết quả.
8. **Viết gateway/mapper:** chuyển domain data thành row/API DTO, thực thi hợp đồng port qua framework/driver.
9. **Nối tại composition root:** chọn implementation và cấu hình, tránh import ngược vào application.
10. **Test từng ranh giới:** unit test mapping, fake use case, contract test adapter thật, architecture lint và E2E bảo mật.
11. **Thử thay đổi:** thay route/schema/framework và quan sát phần nào phải sửa. Nếu domain policy phải sửa chỉ vì đổi giao thức, xem lại ranh giới.

### Ma trận đánh giá quyết định

| Câu hỏi | Nếu “có” | Nơi xem xét |
| --- | --- | --- |
| Thông tin chứa HTTP status, route, cookie, JSON? | Chi tiết giao thức | Input adapter / presenter |
| Thông tin chứa SQLSTATE, column, transaction API, ORM proxy? | Chi tiết lưu trữ | Output adapter / gateway |
| Logic xác định đăng ký được phép hay không? | Quy tắc nghiệp vụ | Use case / domain policy |
| Logic chỉ chuyển `snake_case` sang `camelCase`? | Mapping cấu trúc | Adapter mapper |
| Logic xác định đơn vị tiền, loại ngày hoặc enum partner? | Cần khớp ngữ nghĩa miền | Chốt policy, thực hiện mapping ở adapter |
| Cần gọi lại cùng hành vi từ CLI và HTTP? | Một use case, nhiều input adapter | Dùng chung input port |
| Cần thay SQL bằng API mà không đổi use case? | Nhiều output adapter | Kiểm tra cả **bảo đảm**, không chỉ method signature |
| Cần tạo các implementation ở runtime? | Wiring | Composition root |

## 18. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập A — Xác định ranh giới.** Một `EnrollmentController` đọc JWT, truy vấn `CourseOfferingJpaEntity`, gọi `entityManager.persist`, tính học phí và trả `201`. Hãy phân loại từng thao tác thành input adapter, use case/domain, output port, persistence adapter và presenter. Đề xuất tên class/port phù hợp và hướng import.

**Bài tập B — Mapping hai chiều.** API có `learner_id`, `offering_id` và `requested_at`; domain dùng `learnerId`, `offeringId`, `requestedAtEpochMs`; DB dùng `learner_fk`, `offering_fk`, `created_epoch_ms`. Thiết kế mapper ở đúng ranh giới, nêu cách xử lý ngày không hợp lệ và trường `null`.

**Bài tập C — Bảo mật.** Client gửi `learnerId` trong body khác với principal xác thực. Controller nào được phép chuyển giá trị nào vào input boundary? Nếu muốn nhân viên được đăng ký hộ, cần mở rộng quyền ở tầng nào để không biến controller thành nơi đặt luật nghiệp vụ?

**Bài tập D — Presenter trung thực.** Use case trả `{ kind: "ACCEPTED", status: "PENDING" }`, nhưng UI muốn ghi “Đăng ký thành công và đã xác nhận”. Hãy giải thích vì sao presenter không nên làm vậy, và thay đổi output contract thế nào nếu thực sự có bước xác nhận tiếp theo.

**Bài tập E — Thay persistence.** `SqlEnrollmentWriteAdapter` bảo đảm atomicity và replay theo request ID. API đối tác chỉ trả `202 Accepted`. Xác định vì sao implementation mới **chưa** thay thế được; đề xuất cách xác minh kết quả hoặc một hợp đồng khác trung thực hơn.

**Bài tập F — Test boundary.** Viết unit test cho trường hợp thiếu `Idempotency-Key` không gọi use case, test presenter với `OFFERING_FULL`/`OUTCOME_UNKNOWN`, và integration test 20 học viên tranh một chỗ. Nêu điều gì các fake không thể chứng minh.

**Bài tập G — Dịch thuật ngữ đối tác.** Một API ngoài dùng `state="W"` hoặc `"S"`. Bạn chưa có tài liệu xác nhận `S` là “đã xác nhận” hay “đã gửi yêu cầu”. Adapter có được tự map `S` thành `CONFIRMED` không? Hãy nêu cách xử lý enum không xác minh.

### Câu hỏi tự kiểm tra

1. Vì sao cùng một interface TypeScript chưa đủ để chứng minh hai output adapter thay thế an toàn?
2. Hướng gọi từ use case sang SQL adapter có vi phạm Dependency Rule không? Hãy phân biệt nó với hướng import.
3. Controller nên kiểm tra những gì trước khi gọi input port? Những quy tắc nào phải ở application/domain?
4. Presenter khác entity method và view ở điểm nào?
5. Mapper persistence được phép import domain entity không? Domain entity có được import mapper không?
6. Vì sao `OUTCOME_UNKNOWN` khác `OFFERING_FULL`, và presenter cần phản ánh thế nào?
7. Một integration adapter khi nào cần Anti-Corruption Layer, và ACL có tự bảo đảm atomicity không?
8. Nếu chuyển từ HTTP sang CLI, những thành phần nào nên thay và những thành phần nào nên giữ nguyên?
9. Vì sao composition root được phép biết cả adapter lẫn use case nhưng use case không được tạo adapter trực tiếp?
10. Test nào chứng minh JSON mapping đúng, test nào chứng minh không vượt sức chứa dưới concurrency?

## 19. Kết luận

**Interface Adapter là lớp phiên dịch hai chiều**: từ HTTP, UI, CLI hoặc message thành input model mà application hiểu; từ application result thành output phù hợp người dùng; và từ output port của use case thành SQL, ORM, API đối tác hoặc cơ chế hạ tầng khác. Controller, presenter, gateway và mapper có thể được tổ chức khác nhau, nhưng đều có chung nhiệm vụ **giữ ranh giới ngữ nghĩa và phụ thuộc**.

Một adapter tốt không chỉ đổi tên trường dữ liệu. Nó **bảo toàn điều kiện, kết quả, lỗi và mức bảo đảm mà hợp đồng phía trong yêu cầu**; không tự phán quyết nghiệp vụ, không lộ framework vào domain và không nói “đã thành công” khi hệ thống chỉ biết “đã tiếp nhận để xử lý”. Kết hợp input/output boundary, Dependency Rule, composition root và kiểm thử tại các ranh giới giúp hệ thống thay giao diện, database hay framework **mà vẫn giữ vững chính sách nghiệp vụ**.
