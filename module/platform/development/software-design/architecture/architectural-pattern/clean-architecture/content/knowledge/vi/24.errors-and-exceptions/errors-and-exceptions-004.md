# Chuyển lỗi ứng dụng thành phản hồi HTTP, CLI hoặc message tại adapter

## 1. Một lỗi nghiệp vụ có thể đi ra nhiều giao diện

Giả sử nền tảng học tập có Use Case đăng ký khóa học. Học viên có thể đăng ký qua web, nhân viên hỗ trợ có thể chạy lệnh CLI để xử lý một yêu cầu, còn consumer nền xử lý message đồng bộ dữ liệu. Cả ba cách gọi đều sử dụng cùng chính sách nghiệp vụ: khóa học phải đang mở, học viên đủ điều kiện và còn chỗ.

Nếu Use Case tự trả HTTP 409, in thông báo ra terminal hoặc gọi nack trên message broker, Application sẽ phụ thuộc vào những giao thức bên ngoài. Khi thêm CLI hoặc đổi broker, logic nghiệp vụ phải thay đổi theo.

Trong **Clean Architecture**, lỗi và kết quả của Application cần có ý nghĩa độc lập với giao thức. Inbound adapter chuyển request thành input; Use Case thực thi chính sách và trả kết quả hoặc phát sinh lỗi có nghĩa; adapter ánh xạ kết quả đó thành HTTP response, CLI output hay hành vi ACK/retry của message. Database và gateway adapter cũng có trách nhiệm chuyển lỗi kỹ thuật riêng của chúng thành hợp đồng lỗi mà lớp trong hiểu được.

**Mục tiêu của bài học:** giữ ý nghĩa lỗi ổn định bên trong, để mỗi adapter tự quyết định cách biểu diễn và xử lý lỗi phù hợp với consumer của nó.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt business rejection, lỗi input, lỗi quyền, lỗi dependency và lỗi lập trình.
2. Chọn giữa Result/union type và exception cho từng loại tình huống.
3. Thiết kế error code/type độc lập với HTTP, CLI và message broker.
4. Ánh xạ lỗi sang HTTP status/Problem Details, CLI output/exit code và ACK/retry/DLQ.
5. Giữ nguyên nguyên nhân kỹ thuật để chẩn đoán nhưng không làm lộ chi tiết nội bộ.
6. Xử lý lỗi trong transaction, retry, cancellation và idempotency đúng cách.
7. Viết unit, adapter và integration tests để chứng minh contract lỗi.

## 2. Phân loại lỗi trước khi quyết định cách xử lý

Không phải mọi tình huống không thành công đều là exception. Hãy phân loại theo **ý nghĩa và khả năng phục hồi**:

| Nhóm | Ví dụ | Ý nghĩa | Xử lý điển hình |
| --- | --- | --- | --- |
| Input không hợp lệ | Thiếu courseId, UUID sai định dạng | Consumer gửi dữ liệu sai contract | Trả lỗi validation; không chạy Use Case |
| Business rejection | Hết chỗ, khóa học đóng đăng ký | Hành động không được phép theo chính sách hiện tại | Trả kết quả từ chối có mã ổn định |
| Authorization | Actor không có quyền đăng ký thay học viên | Actor không được phép thực hiện hành động | Từ chối; không tiết lộ resource ngoài phạm vi |
| Resource conflict | Đăng ký đã tồn tại, version đã đổi | Trạng thái hiện tại xung đột với yêu cầu | Báo conflict hoặc trả kết quả idempotent |
| Dependency unavailable | Database timeout, upstream tạm ngừng | Hệ thống chưa thể hoàn tất công việc | Retry có giới hạn hoặc báo tạm thời không khả dụng |
| Unexpected failure | Null dereference, invariant bị phá vỡ do bug | Lỗi không nằm trong contract dự kiến | Ghi nhận/alert, trả lỗi tổng quát |

Một COURSE_FULL là kết quả nghiệp vụ có thể dự đoán. Nó không nhất thiết cần exception để điều khiển luồng. Ngược lại, database mất kết nối trong lúc lưu thường là lỗi vận hành mà Use Case không thể tự coi như một kết quả thành công hay từ chối nghiệp vụ bình thường.

### 2.1. Phân biệt “từ chối” và “không thể xử lý”

- **Từ chối:** hệ thống đã hiểu yêu cầu và xác định điều kiện không cho phép hành động. Ví dụ khóa học đã đóng.
- **Không thể xử lý:** hệ thống chưa thể xác định kết quả vì dependency lỗi. Ví dụ database timeout trước khi xác nhận transaction.
- **Kết quả chưa rõ:** connection mất trong lúc commit; client không biết transaction đã commit hay chưa. Cần idempotency/reconciliation, không tự kết luận rollback.

Phân biệt ba tình huống này giúp adapter quyết định có nên retry, yêu cầu client sửa input hay thông báo business rejection.

## 3. Dependency Rule áp dụng cho lỗi như thế nào?

Quy ước A → B trong sơ đồ là **mã nguồn A phụ thuộc vào B**.

~~~mermaid
flowchart TB
  subgraph OUT["Frameworks và Interface Adapters"]
    HTTP["HTTP Controller / Error Mapper"]
    CLI["CLI Command"]
    MSG["Message Consumer"]
    DB["Database Adapter"]
  end
  subgraph APP["Application"]
    UC["RegisterLearner Use Case"]
    PORT["RegistrationRepository Port"]
    RESULT["RegistrationResult / Application Errors"]
  end
  subgraph DOMAIN["Domain"]
    POLICY["Registration Policy"]
    ENTITY["Course / Enrollment"]
  end
  HTTP --> UC
  CLI --> UC
  MSG --> UC
  UC --> PORT
  UC --> POLICY
  UC --> RESULT
  POLICY --> ENTITY
  DB --> PORT
  HTTP --> RESULT
  CLI --> RESULT
  MSG --> RESULT
~~~

Use Case không import Express, process.exit, amqplib, KafkaJS, PrismaClient hoặc HTTP status code. Nó có thể trả một RegistrationResult do Application sở hữu hoặc ném một lỗi Application có nghĩa. Adapter bên ngoài import các kiểu đó để chuyển đổi.

### 3.1. Lỗi kỹ thuật cũng phải đi qua abstraction

Database adapter biết mã lỗi PostgreSQL/ORM; HTTP gateway biết timeout và status upstream; broker adapter biết delivery tag và channel state. Những chi tiết đó không nên truyền nguyên vào Domain.

Adapter có thể chuyển:

- Unique constraint tương ứng với business key → kết quả ALREADY_REGISTERED.
- Connection reset hoặc timeout được nhận diện → DependencyUnavailable.
- SQL syntax error hoặc lỗi lập trình không nhận diện → giữ nguyên lỗi nội bộ để hệ thống ghi nhận như unexpected failure.

**Không ánh xạ mọi lỗi database thành DependencyUnavailable.** Một migration sai hoặc câu SQL lỗi không phải sự cố mạng tạm thời và không nên tự động retry vô hạn.

## 4. Dùng Result cho business outcome, exception cho failure bất thường

Hai cách có thể cùng tồn tại; chọn dựa trên contract và mức độ dự kiến của tình huống.

### 4.1. Result/union type cho kết quả từ chối dự kiến

Một Use Case có thể định nghĩa:

~~~ts
// src/application/register-learner-contract.ts
export type RegisterFailure =
  | { kind: "COURSE_CLOSED" }
  | { kind: "COURSE_FULL" }
  | { kind: "LEARNER_NOT_ELIGIBLE" }
  | { kind: "ALREADY_REGISTERED" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" };

export type RegisterSuccess = Readonly<{
  enrollmentId: string;
  courseId: string;
  status: "PENDING";
  replayed: boolean;
}>;

export type RegisterResult =
  | { ok: true; value: RegisterSuccess }
  | { ok: false; error: RegisterFailure };

export type RegisterInput = Readonly<{
  tenantId: string;
  learnerId: string;
  courseId: string;
  idempotencyKey: string;
}>;
~~~

Consumer của Application buộc phải xử lý hai nhánh ok. TypeScript có thể kiểm tra tính đầy đủ bằng exhaustive switch.

~~~ts
function assertNever(value: never): never {
  throw new Error("UNHANDLED_REGISTER_FAILURE");
}

function describeFailure(error: RegisterFailure): string {
  switch (error.kind) {
    case "COURSE_CLOSED": return "COURSE_CLOSED";
    case "COURSE_FULL": return "COURSE_FULL";
    case "LEARNER_NOT_ELIGIBLE": return "LEARNER_NOT_ELIGIBLE";
    case "ALREADY_REGISTERED": return "ALREADY_REGISTERED";
    case "IDEMPOTENCY_KEY_REUSED": return "IDEMPOTENCY_KEY_REUSED";
    default: return assertNever(error);
  }
}
~~~

Không dùng Result như một cái túi chứa mọi exception tùy ý. Hãy định nghĩa các outcome có ý nghĩa và ổn định; lỗi không lường trước vẫn cần được phát hiện, log và xử lý ở lớp ngoài.

### 4.2. Exception cho dependency failure

Application có thể sở hữu một lỗi biểu diễn dependency bắt buộc tạm thời không khả dụng:

~~~ts
// src/application/errors/dependency-unavailable.ts
export class DependencyUnavailable extends Error {
  readonly code = "DEPENDENCY_UNAVAILABLE";

  constructor(
    readonly dependency: "registration-store" | "learner-directory",
    options?: ErrorOptions,
  ) {
    super("A required dependency is unavailable", options);
    this.name = "DependencyUnavailable";
  }
}
~~~

Đây là lỗi có nghĩa đối với Application/host. Nó không chứa HTTP 503 hoặc tên thư viện database. cause giữ lỗi gốc để chẩn đoán ở nội bộ; response công khai không được serialize cause.

### 4.3. Quy tắc lựa chọn thực tế

| Câu hỏi | Cách thường phù hợp |
| --- | --- |
| Đây có phải kết quả bình thường mà consumer cần quyết định tiếp? | Result/union type |
| Đây là điều kiện nghiệp vụ bị từ chối? | Result hoặc typed domain/application error theo convention của dự án |
| Đây là lỗi kỹ thuật khiến Use Case không thể hoàn tất? | Typed exception hoặc error channel của Application |
| Đây là bug không dự kiến? | Exception không nhận diện, để error boundary ghi nhận |

Không có luật tuyệt đối rằng business error luôn phải là Result hay luôn phải là exception. Điều quan trọng là **một Use Case nhất quán, contract rõ và adapter không phải đoán từ chuỗi message**.

## 5. Use Case điều phối mà không biết giao thức bên ngoài

Giả sử Application có một port ghi danh nguyên tử:

~~~ts
// src/application/registration-repository.ts
import type {
  RegisterInput, RegisterSuccess,
} from "./register-learner-contract";

export type PersistRegistrationOutcome =
  | { kind: "CREATED"; value: RegisterSuccess }
  | { kind: "COURSE_FULL" }
  | { kind: "ALREADY_REGISTERED" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" };

export interface RegistrationRepository {
  registerAtomically(
    input: RegisterInput,
  ): Promise<PersistRegistrationOutcome>;
}
~~~

Repository contract nói về kết quả nghiệp vụ cần phối hợp với lưu trữ, không nói về SQLSTATE hay ORM exception. Adapter thực hiện transaction/constraint và chuyển các trường hợp đã biết thành outcome.

~~~ts
// src/application/register-learner.ts
import type {
  RegisterInput, RegisterResult,
} from "./register-learner-contract";
import type {
  RegistrationRepository,
} from "./registration-repository";

export interface RegistrationPolicy {
  check(input: RegisterInput): Promise<
    { allowed: true } |
    { allowed: false; reason: "COURSE_CLOSED" | "LEARNER_NOT_ELIGIBLE" }
  >;
}

export class RegisterLearner {
  constructor(
    private readonly policy: RegistrationPolicy,
    private readonly repository: RegistrationRepository,
  ) {}

  async execute(input: RegisterInput): Promise<RegisterResult> {
    const decision = await this.policy.check(input);
    if (!decision.allowed) {
      return { ok: false, error: { kind: decision.reason } };
    }

    const outcome = await this.repository.registerAtomically(input);
    switch (outcome.kind) {
      case "CREATED":
        return { ok: true, value: outcome.value };
      case "COURSE_FULL":
      case "ALREADY_REGISTERED":
      case "IDEMPOTENCY_KEY_REUSED":
        return { ok: false, error: { kind: outcome.kind } };
    }
  }
}
~~~

DependencyUnavailable được ném từ repository adapter và đi lên error boundary ở adapter gọi Use Case. Use Case không biến lỗi kỹ thuật thành business rejection. Validation input shape (UUID, field bắt buộc) thường diễn ra ở inbound adapter; Application vẫn nên bảo vệ precondition quan trọng nếu Use Case được gọi từ CLI, job hoặc adapter khác.

## 6. Adapter database chuyển lỗi nhà cung cấp thành contract phía trong

Một adapter có thể nhận lỗi unique constraint từ PostgreSQL. Chỉ khi biết constraint đó đại diện cho business key nào mới chuyển thành ALREADY_REGISTERED.

~~~ts
// src/adapters/db/postgres-registration-repository.ts
import type {
  RegistrationRepository, PersistRegistrationOutcome,
} from "../../application/registration-repository";
import type {
  RegisterInput,
} from "../../application/register-learner-contract";
import { DependencyUnavailable } from
  "../../application/errors/dependency-unavailable";

export class PostgresRegistrationRepository
  implements RegistrationRepository {
  constructor(private readonly db: DatabaseClient) {}

  async registerAtomically(
    input: RegisterInput,
  ): Promise<PersistRegistrationOutcome> {
    try {
      return await this.db.transaction(async (tx) => {
        // Transaction phải kiểm tra idempotency và số chỗ nguyên tử.
        return tx.createEnrollmentIfAvailable(input);
      });
    } catch (error) {
      if (isUniqueConstraintViolation(error, "uq_enrollment_business_key")) {
        return { kind: "ALREADY_REGISTERED" };
      }
      if (isTransientConnectionFailure(error)) {
        throw new DependencyUnavailable(
          "registration-store",
          { cause: error },
        );
      }
      throw error;
    }
  }
}
~~~

DatabaseClient, isUniqueConstraintViolation và isTransientConnectionFailure là abstraction/helper phụ thuộc driver cụ thể, được lược bỏ để tập trung vào mapping. Trong adapter thật, phải kiểm tra **đúng constraint name**; không chuyển mọi unique violation thành đăng ký trùng vì một constraint khác có thể chỉ ra bug hoặc dữ liệu sai.

### 6.1. Vì sao không bắt mọi lỗi rồi trả COURSE_FULL?

Nếu lỗi mất kết nối bị biến thành COURSE_FULL, người dùng sẽ thấy thông báo sai và có thể không thử lại. Nếu lỗi SQL do bug bị biến thành ALREADY_REGISTERED, bug bị che giấu. Mapping chỉ an toàn khi dựa trên **mã lỗi/constraint đã nhận diện và contract đã định nghĩa**.

## 7. HTTP adapter: Result thành status và Problem Details

HTTP controller nhận kết quả Application rồi chuyển thành response. Nó không sửa business rule để phù hợp với HTTP.

### 7.1. Mapping business outcome

| Application result | HTTP status ví dụ | Mã public |
| --- | ---: | --- |
| Created | 201 | — |
| COURSE_CLOSED | 409 | COURSE_CLOSED |
| COURSE_FULL | 409 | COURSE_FULL |
| LEARNER_NOT_ELIGIBLE | 422 | LEARNER_NOT_ELIGIBLE |
| ALREADY_REGISTERED | 409 | ALREADY_REGISTERED |
| IDEMPOTENCY_KEY_REUSED | 409 | IDEMPOTENCY_KEY_REUSED |
| DependencyUnavailable | 503 | DEPENDENCY_UNAVAILABLE |
| Unexpected exception | 500 | INTERNAL_ERROR |

Status code cụ thể cần được công bố nhất quán. Ví dụ, một API có thể dùng 422 cho điều kiện nghiệp vụ; API khác có thể dùng 409 nếu trạng thái resource hiện tại xung đột với command.

### 7.2. Problem Details mapper

~~~ts
// src/adapters/http/registration-problem-mapper.ts
import type { RegisterFailure } from
  "../../application/register-learner-contract";

type Problem = Readonly<{
  type: string;
  title: string;
  status: number;
  code: string;
}>;

export function toRegistrationProblem(
  error: RegisterFailure,
): Problem {
  switch (error.kind) {
    case "COURSE_CLOSED":
      return {
        type: "https://api.example.com/problems/course-closed",
        title: "Khóa học đã đóng đăng ký",
        status: 409,
        code: error.kind,
      };
    case "COURSE_FULL":
      return {
        type: "https://api.example.com/problems/course-full",
        title: "Khóa học đã hết chỗ",
        status: 409,
        code: error.kind,
      };
    case "LEARNER_NOT_ELIGIBLE":
      return {
        type: "https://api.example.com/problems/learner-not-eligible",
        title: "Học viên chưa đủ điều kiện",
        status: 422,
        code: error.kind,
      };
    case "ALREADY_REGISTERED":
      return {
        type: "https://api.example.com/problems/already-registered",
        title: "Học viên đã đăng ký khóa học",
        status: 409,
        code: error.kind,
      };
    case "IDEMPOTENCY_KEY_REUSED":
      return {
        type: "https://api.example.com/problems/idempotency-key-reused",
        title: "Khóa idempotency đã được dùng cho yêu cầu khác",
        status: 409,
        code: error.kind,
      };
  }
}
~~~

Đây là Problem Details theo hướng RFC 9457, với code là extension ổn định cho client. Title có thể được bản địa hóa ở adapter; client nên dựa vào code/type, không parse câu tiếng Việt.

### 7.3. Error boundary cho exception

~~~ts
// src/adapters/http/error-boundary.ts
import { DependencyUnavailable } from
  "../../application/errors/dependency-unavailable";

export function mapUnexpectedHttpError(error: unknown) {
  if (error instanceof DependencyUnavailable) {
    return {
      status: 503,
      body: {
        type: "https://api.example.com/problems/dependency-unavailable",
        title: "Dịch vụ tạm thời không khả dụng",
        status: 503,
        code: error.code,
      },
    };
  }

  // Logger ghi stack/cause ở nội bộ, có redaction.
  return {
    status: 500,
    body: {
      type: "about:blank",
      title: "Đã xảy ra lỗi",
      status: 500,
      code: "INTERNAL_ERROR",
    },
  };
}
~~~

Không trả error.message, stack, cause, SQL text, connection string hoặc token cho client. Ghi log nội bộ với correlation/trace ID và thông tin đã lọc để đội vận hành tìm được nguyên nhân.

## 8. CLI adapter: cùng lỗi, contract khác

CLI thường cần thông báo ngắn, có hướng xử lý và exit code để script/CI biết lệnh thành công hay thất bại.

~~~ts
// src/adapters/cli/register-command.ts
export async function runRegisterCommand(
  useCase: RegisterLearner,
  input: RegisterInput,
  io: { stdout: (text: string) => void; stderr: (text: string) => void },
): Promise<number> {
  try {
    const result = await useCase.execute(input);
    if (result.ok) {
      io.stdout("Created enrollment " + result.value.enrollmentId);
      return 0;
    }

    switch (result.error.kind) {
      case "COURSE_FULL":
        io.stderr("Course is full.");
        return 3;
      case "COURSE_CLOSED":
        io.stderr("Registration is closed.");
        return 3;
      case "LEARNER_NOT_ELIGIBLE":
        io.stderr("Learner is not eligible.");
        return 3;
      case "ALREADY_REGISTERED":
        io.stderr("Learner is already registered.");
        return 3;
      case "IDEMPOTENCY_KEY_REUSED":
        io.stderr("Idempotency key belongs to another request.");
        return 2;
    }
  } catch (error) {
    if (error instanceof DependencyUnavailable) {
      io.stderr("A required service is temporarily unavailable.");
      return 75; // Quy ước ví dụ cho temporary failure.
    }
    io.stderr("Registration failed. Reference: see operation logs.");
    return 1;
  }
}
~~~

Exit code 75 là lựa chọn minh họa theo quy ước thường dùng cho temporary failure trên một số hệ Unix; CLI thực tế phải công bố quy ước riêng và cân nhắc nền tảng chạy. Không in raw exception vào terminal nếu nó có thể chứa secret hoặc dữ liệu người dùng.

CLI không cần giả lập HTTP 503. Nó biểu diễn cùng DependencyUnavailable bằng thông báo và exit code có ý nghĩa với shell/automation.

## 9. Message adapter: ACK, retry và dead-letter

Message consumer có semantics khác HTTP và CLI. Khi xử lý message:

- Business rejection vĩnh viễn thường được ghi nhận và **ACK** để tránh phát lại vô hạn.
- Dependency tạm thời không khả dụng có thể **NACK/retry** với backoff và giới hạn số lần.
- Message sai schema hoặc không thể xử lý sau chính sách retry cần được đưa vào **dead-letter queue (DLQ)** để điều tra.
- Chỉ ACK sau khi kết quả cần thiết đã commit bền vững.

~~~ts
// src/adapters/messaging/registration-consumer.ts
export async function handleRegistrationMessage(
  message: RegistrationMessage,
  useCase: RegisterLearner,
  broker: {
    ack(message: RegistrationMessage): Promise<void>;
    retry(message: RegistrationMessage, delayMs: number): Promise<void>;
    deadLetter(message: RegistrationMessage, reason: string): Promise<void>;
  },
) {
  try {
    const result = await useCase.execute(message.payload);

    if (result.ok) {
      await broker.ack(message);
      return;
    }

    // Business rejection là kết quả đã hiểu, không retry vô ích.
    await recordRejectedMessage(message.id, result.error.kind);
    await broker.ack(message);
  } catch (error) {
    if (error instanceof DependencyUnavailable) {
      if (message.attempt < 5) {
        const delayMs = Math.min(30_000, 500 * 2 ** message.attempt);
        await broker.retry(message, delayMs);
      } else {
        await broker.deadLetter(message, "DEPENDENCY_RETRY_EXHAUSTED");
      }
      return;
    }

    // Lỗi không dự kiến: ghi nhận, giới hạn retry rồi DLQ.
    await broker.deadLetter(message, "UNEXPECTED_PROCESSING_FAILURE");
  }
}
~~~

RegistrationMessage, broker API và recordRejectedMessage là thành phần minh họa. Adapter thật phải tuân theo semantics của broker (visibility timeout, ack deadline, requeue, delivery count). Nếu recordRejectedMessage là một ghi dữ liệu cần bảo đảm, nó phải commit trước ACK.

### 9.1. Vì sao không retry mọi exception?

Retry một lỗi schema vĩnh viễn hoặc bug deterministic có thể tạo **poison message** và lặp vô hạn. Retry cần:

- Phân loại transient/permanent.
- Có exponential backoff và jitter phù hợp.
- Có giới hạn attempt hoặc thời hạn xử lý.
- Có DLQ và quy trình replay có kiểm soát.
- Có idempotent consumer vì message có thể được giao nhiều lần.

### 9.2. Không ACK trước khi commit

Nếu consumer ACK trước rồi mới ghi database, process crash ở giữa có thể làm mất công việc. Nếu commit trước rồi crash trước ACK, message có thể được giao lại. Đây là lý do consumer cần idempotency/deduplication và transactional outbox/inbox khi phải phối hợp nhiều hệ thống.

## 10. Retry, transaction và kết quả chưa xác định

### 10.1. Không retry business rejection

COURSE_FULL, COURSE_CLOSED hoặc LEARNER_NOT_ELIGIBLE không tự hết chỉ vì client gửi lại ngay. Consumer có thể tải trạng thái mới hoặc đợi điều kiện thay đổi, nhưng không nên retry mù.

### 10.2. Dependency failure có thể retry, nhưng phải có giới hạn

Retry chỉ hợp lý khi:

- Lỗi được xác định là tạm thời.
- Thao tác có semantics an toàn khi lặp hoặc có idempotency key.
- Deadline tổng còn đủ.
- Số lần thử và backoff được giới hạn.

Không retry lỗi permission, dữ liệu sai, SQL syntax error hoặc lỗi nghiệp vụ như thể đó là sự cố mạng.

### 10.3. Timeout trong lúc commit là trạng thái chưa rõ

Nếu connection bị mất khi client đang chờ kết quả COMMIT, server có thể đã commit nhưng phản hồi không đến được client. **Không thể suy ra transaction rollback chỉ từ timeout.**

Giải pháp thường dùng:

- Idempotency key được lưu cùng kết quả trong transaction.
- Client retry cùng key để nhận lại kết quả đã commit.
- Có query/reconciliation theo business key khi cần.
- Side effect ra hệ thống khác được phát qua outbox sau commit.

Không tạo key mới cho mỗi lần retry cùng một ý định nghiệp vụ.

## 11. Cancellation và lỗi khi xử lý đã bắt đầu

Request HTTP bị client đóng kết nối không đồng nghĩa Use Case đã dừng. Một signal hủy có thể truyền qua adapter và Application nếu contract cần hỗ trợ, nhưng cancellation **không chứng minh** transaction đã rollback hoặc external side effect chưa xảy ra.

- Trước khi bắt đầu side effect: có thể dừng sớm an toàn.
- Trong transaction: adapter phải rollback khi có thể và luôn release connection.
- Trong lúc commit: kết quả có thể chưa xác định; dùng idempotency/reconciliation.
- Sau khi gửi message/email: không thể giả định đã thu hồi được; cần compensating action nếu nghiệp vụ hỗ trợ.

Không chuyển AbortError thành COURSE_FULL hoặc INTERNAL_ERROR một cách máy móc. Phân loại cancellation theo semantics của caller và trạng thái side effect.

## 12. Logging, correlation và bảo vệ thông tin

Lỗi cần đủ thông tin để chẩn đoán, nhưng không được biến log/response thành nơi rò rỉ dữ liệu.

Một log event hữu ích có thể gồm:

- Error code/type đã chuẩn hóa.
- Use Case hoặc operation name.
- Correlation ID / trace ID.
- Dependency name và retry attempt nếu liên quan.
- Tenant/actor identifier ở dạng được policy cho phép, có thể pseudonymize.
- Duration, transaction outcome và deployment version.
- Original cause/stack trong hệ thống log có kiểm soát.

Không ghi access token, password, connection string, cookie, secret, toàn bộ request body hoặc dữ liệu cá nhân không cần thiết. Không trả stack trace/cause cho HTTP consumer. Dùng log level phù hợp: business rejection thường không cần error log cho từng lần nếu đã được đo bằng metric; unexpected failure cần được quan sát/alert.

## 13. Kiểm thử contract lỗi

Test nên xác nhận **ý nghĩa lỗi và hành vi adapter**, không chỉ so sánh chuỗi message.

### 13.1. Unit test: business rejection là Result

~~~ts
import { it, expect } from "vitest";

it("trả COURSE_FULL mà không ném exception", async () => {
  const useCase = new RegisterLearner(
    { check: async () => ({ allowed: true }) },
    {
      registerAtomically: async () => ({ kind: "COURSE_FULL" }),
    },
  );

  const result = await useCase.execute({
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "key-1",
  });

  expect(result).toEqual({
    ok: false,
    error: { kind: "COURSE_FULL" },
  });
});
~~~

### 13.2. Adapter test: lỗi kết nối được chuyển đúng

~~~ts
import { it, expect } from "vitest";
import { DependencyUnavailable } from
  "../src/application/errors/dependency-unavailable";

it("wrap lỗi kết nối và giữ cause để chẩn đoán", async () => {
  const networkError = new Error("connection reset");
  const db = {
    transaction: async () => { throw networkError; },
  };
  const repository = new PostgresRegistrationRepository(db as any);
  const input = {
    tenantId: "school-1",
    learnerId: "learner-1",
    courseId: "course-1",
    idempotencyKey: "key-1",
  };

  await expect(repository.registerAtomically(input))
    .rejects.toMatchObject({
      code: "DEPENDENCY_UNAVAILABLE",
      dependency: "registration-store",
      cause: networkError,
    });
});
~~~

Đây là test minh họa; fake db cần khớp interface thực và helper isTransientConnectionFailure phải nhận diện networkError trong test fixture. Không cast any trong test production code.

### 13.3. HTTP mapper: không lộ cause

~~~ts
it("chuyển dependency error thành 503 không chứa chi tiết nội bộ", () => {
  const secretCause = new Error("password=do-not-return");
  const error = new DependencyUnavailable(
    "registration-store",
    { cause: secretCause },
  );
  const response = mapUnexpectedHttpError(error);

  expect(response.status).toBe(503);
  expect(JSON.stringify(response.body)).not.toContain("password");
  expect(JSON.stringify(response.body)).not.toContain("connection");
});
~~~

### 13.4. Test consumer: business rejection không retry

~~~ts
it("ACK business rejection thay vì retry message", async () => {
  const calls = { ack: 0, retry: 0, deadLetter: 0 };
  const broker = {
    ack: async () => { calls.ack += 1; },
    retry: async () => { calls.retry += 1; },
    deadLetter: async () => { calls.deadLetter += 1; },
  };
  const useCase = {
    execute: async () => ({
      ok: false as const,
      error: { kind: "COURSE_FULL" as const },
    }),
  };

  await handleRegistrationMessage(
    { id: "msg-1", attempt: 0, payload: {} as any },
    useCase as any,
    broker,
  );

  expect(calls).toEqual({ ack: 1, retry: 0, deadLetter: 0 });
});
~~~

### 13.5. Integration test cho transaction và retry

Với database/broker test thật, cần xác minh:

- Unique constraint được map thành ALREADY_REGISTERED, không thành lỗi 500.
- Lỗi connection thực sự được phân loại đúng, còn lỗi SQL không nhận diện vẫn nổi lên.
- Retry cùng idempotency key không tạo hai Enrollment hoặc trừ chỗ hai lần.
- Message được ACK sau commit; crash sau commit trước ACK không tạo side effect lặp khi redelivery.
- Retry hết giới hạn thì message vào DLQ và có đủ correlation metadata để điều tra.

Fake test chứng minh logic mapping; integration test chứng minh driver/broker thực sự có semantics như giả định.

## 14. Những phản ví dụ thường gặp

| Phản ví dụ | Hậu quả | Cách sửa |
| --- | --- | --- |
| Use Case trả res.status(409) | Application phụ thuộc HTTP | Trả Result/error có nghĩa |
| Domain gọi process.exit(1) | Nghiệp vụ phụ thuộc CLI/runtime | Adapter quyết định exit code |
| Use Case gọi channel.nack() | Application phụ thuộc broker | Message adapter xử lý ACK/retry |
| Mọi lỗi đều thành 500 | Consumer không phân biệt lỗi có thể xử lý | Error taxonomy và mapping rõ |
| Bắt mọi exception rồi trả success | Che giấu dữ liệu thất bại | Không nuốt lỗi; xử lý đúng contract |
| Bắt mọi DB error thành COURSE_FULL | Báo sai nguyên nhân, che bug | Map constraint/lỗi đã nhận diện |
| Retry mọi lỗi liên tục | Poison message, tải tăng | Phân loại transient, backoff, giới hạn, DLQ |
| Trả error.message và stack cho client | Rò rỉ secret/implementation | Public error code + log nội bộ |
| Timeout đồng nghĩa rollback | Tạo duplicate side effect khi retry | Idempotency và reconciliation |
| So sánh exception theo message tự do | Contract mong manh, dễ nhầm lỗi | Typed error/code |

## 15. Quy trình thiết kế và review

1. Liệt kê các outcome nghiệp vụ bình thường và các failure kỹ thuật có thể xảy ra.
2. Quyết định outcome nào dùng Result và failure nào dùng typed exception/error channel.
3. Định nghĩa error code/type ở Domain/Application, không chứa HTTP/CLI/broker type.
4. Yêu cầu mỗi output adapter xử lý đầy đủ outcome của Application.
5. Yêu cầu mỗi outbound adapter chuyển lỗi driver/upstream đã nhận diện thành contract phía trong.
6. Xác định retryability, deadline, idempotency và trạng thái chưa rõ sau timeout.
7. Đặt error boundary tại entrypoint/controller/consumer; log có correlation ID và redaction.
8. Viết unit tests cho Result/error, adapter tests cho mapping và integration tests cho transaction/retry/ACK.

## 16. Checklist review

- [ ] Business rejection có mã ổn định và được phân biệt với dependency failure.
- [ ] Application/Domain không import HTTP, CLI, broker hoặc framework exception.
- [ ] HTTP, CLI và message adapter tự ánh xạ cùng contract theo semantics riêng.
- [ ] Database/Gateway adapter không làm lộ mã lỗi nhà cung cấp vào Application.
- [ ] Chỉ lỗi kỹ thuật đã nhận diện mới được coi là transient/retryable.
- [ ] Unknown exception không bị nuốt hoặc biến thành kết quả thành công.
- [ ] HTTP response không lộ stack, SQL, credentials hoặc cause.
- [ ] CLI có exit code và thông báo phù hợp cho người/script gọi.
- [ ] Message chỉ ACK sau commit; retry có backoff/limit/DLQ.
- [ ] Timeout trong lúc commit được xử lý như kết quả chưa xác định.
- [ ] Idempotency/deduplication bảo vệ thao tác khi retry/redelivery.
- [ ] Log/metric có correlation ID, error type và redaction.
- [ ] Có unit, adapter, HTTP/CLI/message và integration tests phù hợp.

## 17. Bài tập thực hành

Một Use Case đăng ký khóa học đang ném chuỗi lỗi tự do: full, duplicate, db timeout. HTTP controller trả tất cả thành 500; CLI in stack trace; message consumer NACK mọi lỗi với requeue ngay lập tức.

**Yêu cầu:**

1. Phân loại từng lỗi thành input error, business rejection, conflict, dependency failure hoặc unexpected failure.
2. Thiết kế RegisterResult và DependencyUnavailable không phụ thuộc giao thức.
3. Viết adapter mapping unique constraint có tên thành ALREADY_REGISTERED; lỗi connection thành DependencyUnavailable; lỗi SQL không nhận diện phải được giữ lại.
4. Ánh xạ Result sang HTTP Problem Details và status code.
5. Ánh xạ cùng Result sang CLI output/exit code có quy ước.
6. Thiết kế message consumer ACK business rejection, retry transient failure và DLQ sau giới hạn.
7. Phân tích trường hợp timeout sau COMMIT; thiết kế idempotency key và reconciliation.
8. Viết unit test cho business rejection, adapter test giữ cause, HTTP redaction test và consumer retry test.
9. Đề xuất log/metric để tìm lỗi theo correlation ID mà không ghi secrets.

**Gợi ý tự đánh giá:** Use Case không biết caller là HTTP, CLI hay broker. COURSE_FULL không bị retry vô hạn; database timeout không bị giả thành business rejection; lỗi không nhận diện không bị che giấu. Mỗi adapter biểu diễn cùng ý nghĩa theo đúng contract của giao thức.

## 18. Tổng kết

**Lỗi bên trong phải diễn đạt ý nghĩa của ứng dụng; adapter bên ngoài quyết định cách trình bày và xử lý.** Business outcome có thể dùng Result/union type để consumer xử lý tường minh. Dependency failure và unexpected exception cần error boundary phù hợp, giữ nguyên cause cho chẩn đoán và không lộ chi tiết nội bộ.

HTTP mapper chuyển outcome thành status/Problem Details; CLI chuyển thành thông báo và exit code; message adapter quyết định ACK, retry hoặc DLQ. Outbound adapter chuyển lỗi driver/upstream thành contract phía trong. Khi kết hợp phân loại lỗi, retry có giới hạn, idempotency, transaction semantics và test ở đúng ranh giới, cùng một Use Case có thể phục vụ nhiều giao diện mà vẫn tuân thủ **Dependency Rule**.
