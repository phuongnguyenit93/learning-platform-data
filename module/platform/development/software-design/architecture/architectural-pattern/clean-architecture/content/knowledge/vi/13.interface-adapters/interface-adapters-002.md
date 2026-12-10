# Phân biệt inbound adapter với outbound adapter theo hướng tương tác

## 1. Vấn đề: cùng là adapter nhưng đứng ở hai phía khác nhau của use case

Giả sử học viên đăng ký khóa học qua một API. Hệ thống nhận yêu cầu HTTP, kiểm tra điều kiện đăng ký, đọc số chỗ còn lại từ PostgreSQL, ghi một lượt đăng ký rồi trả kết quả. Sau đó một tiến trình khác có thể xử lý sự kiện đăng ký để gửi thông báo.

Những thành phần kết nối ứng dụng với HTTP, PostgreSQL và message broker thường đều được gọi là **adapter**. Nhưng chúng không cùng vai trò:

- **Inbound adapter** (*driving/primary adapter*): nhận một tín hiệu từ bên ngoài và **khởi động một tương tác với use case** thông qua input boundary.
- **Outbound adapter** (*driven/secondary adapter*): **đáp ứng một nhu cầu của use case** thông qua output port, bằng cách nói chuyện với database, hệ thống ngoài hoặc một cơ chế hạ tầng khác.

Bài này thuộc chương **Interface Adapter** trong module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Mục đích của module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; từ đó thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc nhằm tái cấu trúc hệ thống dễ thay đổi hơn.

Sau bài học, người học có thể:

1. Phân loại inbound/outbound dựa trên **ai khởi động tương tác và ai cung cấp khả năng**, không dựa trên tên công nghệ.
2. Phân biệt **hướng dữ liệu**, **hướng lời gọi ở runtime** và **hướng phụ thuộc mã nguồn**.
3. Thiết kế input port, output port và DTO trung lập cho use case.
4. Viết HTTP controller, message consumer và PostgreSQL adapter mà không để HTTP/SQL đi vào business policy.
5. Lắp ghép các adapter tại composition root.
6. Kiểm thử các adapter, giao dịch, phân quyền và Dependency Rule bằng các phép kiểm tra đúng mức.
7. Nhận diện trường hợp dễ gây nhầm lẫn: HTTP response, webhook, scheduled job, event producer, presenter, SDK client và queue consumer.

> **Câu hỏi phân loại quan trọng nhất:** Thành phần này **gọi vào ứng dụng để yêu cầu thực hiện một use case**, hay nó **được ứng dụng gọi đến để thực hiện một khả năng mà use case cần**?

## 2. Bức tranh tổng thể: primary/secondary và trong/ngoài

Trong một cách tổ chức theo Ports and Adapters, chính sách nghiệp vụ nằm ở trung tâm. Những thứ như web framework, command-line interface, database driver, mail provider và message broker là chi tiết bên ngoài.

```mermaid
flowchart LR
    User["Học viên"]
    Scheduler["Scheduler"]
    Http["HTTP Controller\nInbound adapter"]
    Job["Job Handler\nInbound adapter"]
    Input["Application Input Port"]
    UC["RegisterForCourse\nUse case"]
    Domain["Domain Policy / Entity"]
    RepoPort["RegistrationTransaction\nOutput port"]
    Pg["PostgreSQL Adapter\nOutbound adapter"]
    Db[("PostgreSQL")]

    User -->|"HTTP request"| Http
    Scheduler -->|"trigger"| Job
    Http -->|"execute(command)"| Input
    Job -->|"execute(command)"| Input
    Input --> UC
    UC --> Domain
    UC -->|"gọi port"| RepoPort
    RepoPort -.->|"implementation đã inject"| Pg
    Pg -->|"SQL"| Db
```

**Sơ đồ này minh họa luồng tương tác ở runtime**, không phải đồ thị `import`. Inbound adapter là thứ đưa hành động từ bên ngoài vào use case; outbound adapter cung cấp thao tác ngoài mà use case cần để đạt mục tiêu. Port là **hợp đồng**, không phải một process hoặc service mặc định.

Về **mã nguồn**, controller có thể import input port của application, và PostgreSQL adapter import output port để implement. Nhưng **application không import controller hoặc PostgreSQL adapter**. Sự đảo chiều phụ thuộc này là trọng tâm của Dependency Rule.

### 2.1. Bảng so sánh có hệ thống

| Tiêu chí | Inbound adapter | Outbound adapter |
| --- | --- | --- |
| Tên gọi thường gặp | **Driving**, **Primary** | **Driven**, **Secondary** |
| Ai bắt đầu tương tác? | Actor, sự kiện, scheduler, caller bên ngoài | Use case/application đang cần một khả năng |
| Vai trò | Chuyển kích thích bên ngoài thành lời gọi use case | Hiện thực một output port để hỗ trợ use case |
| Port liên quan | **Input boundary/input port** | **Output port** do phía trong định nghĩa |
| Đầu vào đặc thù | HTTP request, CLI args, message envelope, webhook payload | SQL row, SDK request/response, email API, file object |
| Đầu ra với phía trong | Command/query DTO trung lập | Dữ kiện hoặc kết quả theo output port |
| Ví dụ | REST controller, CLI command, queue consumer, cron handler | SQL repository, REST client, file storage gateway, event publisher |
| Rủi ro khi viết sai | Truyền `Request` vào use case, bỏ qua xác thực | Trả `AxiosResponse`/ORM model cho use case, làm rò SDK |
| Kiểm thử nổi bật | Parsing, authentication, mapping, gọi đúng use case | Contract port, mapping, lỗi DB/SDK, transaction |
| Thay đổi công nghệ | Đổi Express thành Fastify | Đổi PostgreSQL driver hoặc email provider |

**Cùng một công nghệ có thể có hai vai trò.** HTTP controller nhận request là inbound; HTTP client gọi API vendor là outbound. Message consumer lấy event từ queue để kích hoạt use case là inbound; event publisher gửi event ra broker theo output port là outbound.

### 2.2. Không đồng nhất primary với “quan trọng hơn”

“Primary” chỉ nói về **vị trí tương tác**: phía bên ngoài điều khiển use case. “Secondary” nói về một khả năng được dùng bởi use case. Nó **không** có nghĩa database kém quan trọng hoặc không cần bảo vệ tính đúng đắn.

Một transaction adapter có thể quyết định liệu ràng buộc đồng thời có được bảo vệ hay không; lỗi ở đây có thể nghiêm trọng hơn lỗi format JSON. Tên gọi chỉ giúp thiết kế dependency và phân chia trách nhiệm.

## 3. Ba hướng khác nhau: điều dễ gây nhầm nhất

Trong Clean Architecture, cần tách biệt ba kiểu “hướng”:

1. **Hướng tương tác:** ai chủ động khởi động use case, use case cần gọi khả năng nào.
2. **Hướng dòng dữ liệu:** request, command, domain facts, result và response dịch chuyển qua đâu.
3. **Hướng phụ thuộc mã nguồn:** package/module nào **import** kiểu hoặc implementation của package/module nào.

### 3.1. Runtime có thể gọi từ trong ra ngoài

Một use case gọi:

```ts
const enrollment = await repository.save(command);
```

Trong thực thi, `repository` là một object adapter đã được inject và code của nó có thể gọi SQL. Nhưng use case chỉ import interface `EnrollmentRepository` nằm ở phía application; nó **không cần biết** lớp `SqlEnrollmentRepository`.

```mermaid
flowchart TB
    subgraph Source["Phụ thuộc mã nguồn (mũi tên import)"]
        Http["HTTP adapter"] --> Application["Application: use case + ports"]
        Sql["SQL adapter"] --> Application
        Application --> Domain["Domain"]
        Sql --> Domain
        Bootstrap["Composition root"] --> Http
        Bootstrap --> Sql
        Bootstrap --> Application
    end
```

Điểm **không xuất hiện** là cạnh `Application → Sql`. Đây mới là điều Dependency Rule kiểm soát.

### 3.2. Đảo chiều phụ thuộc không làm đảo chiều lời gọi runtime

Giả sử ở runtime:

```text
HTTP Controller → RegisterForCourse → EnrollmentRepository port
                                      → SqlEnrollmentRepository → DB
```

Trong mã nguồn:

```text
HTTP Controller imports Application Input Port
RegisterForCourse imports Application Output Port + Domain
SqlEnrollmentRepository imports Application Output Port
Composition Root imports các implementation để ghép
```

Use case **điều khiển yêu cầu** đối với khả năng lưu dữ liệu nhưng **không phụ thuộc mã nguồn** vào implementation của khả năng đó. Đây là tinh thần của **Dependency Inversion Principle**.

### 3.3. Luồng phản hồi không biến inbound thành outbound

Một HTTP controller nhận `POST /enrollments` rồi gọi use case; sau đó nó trả JSON response ra client. **Nó vẫn là inbound adapter** đối với tương tác ấy. Việc dữ liệu đi **ra ngoài** qua response không khiến controller trở thành outbound adapter.

Ngược lại, một HTTP client outbound nhận response JSON của vendor đưa vào application; việc nó **nhận dữ liệu từ ngoài** không khiến nó trở thành inbound adapter. Phân loại theo **vai trò trong tương tác** và **port được phục vụ**, không theo việc payload đang đi vào hay đi ra.

## 4. Input port và output port: ai sở hữu hợp đồng?

### 4.1. Input port mô tả use case mà caller được yêu cầu

Input port (input boundary) là hợp đồng phía application công bố: “Để thực hiện đăng ký khóa học, hãy gọi `execute()` với command này và nhận các outcome này.”

```ts
// application/inputs/RegisterForCourseInput.ts
export type RegisterForCourseCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RegisterForCourseResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>;

export interface RegisterForCourseInput {
  execute(input: RegisterForCourseCommand):
    Promise<RegisterForCourseResult>;
}
```

Input command dùng **ngôn ngữ nghiệp vụ** và không có `Express.Request`, `Response`, SQL model, token, cookies hoặc trạng thái framework. `learnerId` phải được lấy từ **principal đã xác thực**, không từ bất kỳ trường tùy ý trong JSON body.

Một class use case implement interface này; **nhiều inbound adapter có thể gọi cùng input port** mà không cần copy quy tắc nghiệp vụ.

### 4.2. Output port mô tả khả năng use case yêu cầu

Output port được thiết kế từ **nhu cầu phía trong**:

```ts
// application/ports/RegistrationTransaction.ts
import type { RegistrationSnapshot } from "../../domain/RegistrationPolicy";

export interface RegistrationSession {
  readSnapshot(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationSnapshot | null>;

  insertActive(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationTransaction {
  // Snapshot và ghi phải được bảo vệ cùng phạm vi nhất quán.
  withLockedCourse<T>(
    courseId: string,
    run: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdSource {
  generate(): string;
}
```

Ở đây `RegistrationTransaction` không chứa `pg.Pool` hoặc `Prisma.TransactionClient`. Các adapter khác nhau có thể hiện thực cùng hợp đồng, miễn là giữ **ngữ nghĩa transaction/khóa** đã được yêu cầu.

**Không phải mọi port đều là interface cho database.** `Clock` và `EnrollmentIdSource` cũng là output ports/capabilities nếu use case muốn tránh gọi hằng số công nghệ hoặc phụ thuộc nguồn không xác định trong lúc test.

### 4.3. Port của ai thì định nghĩa ở đâu?

Thông thường:

- **Input port** do application/use-case layer sở hữu vì nó diễn đạt khả năng ứng dụng cung cấp.
- **Output port** do application (hoặc domain khi domain thực sự cần abstraction) sở hữu vì nó diễn đạt nhu cầu của chính sách.
- **Inbound adapter** import input port và gọi nó.
- **Outbound adapter** import output port và implement.
- **Composition root** biết cả port lẫn concrete implementation để wire.

Nếu một thư viện SDK định nghĩa interface rồi use case import nguyên interface SDK, ứng dụng **không thực sự sở hữu port**. Đổi SDK có thể làm use case phải sửa. Port nên là hợp đồng do phía trong kiểm soát.

## 5. Chọn use case xuyên suốt: ghi danh khóa học

Ta xây chức năng **đăng ký khóa học** với các quy tắc giả định rõ ràng:

- Học viên phải được xác thực và chỉ được đăng ký bằng danh tính của chính mình.
- Khóa học phải tồn tại, đã xuất bản, đang mở nhận đăng ký và chưa đến lúc bắt đầu.
- Số lượt enrollment `ACTIVE` không được vượt quá `capacity`.
- Học viên đã có enrollment `ACTIVE` ở khóa thì yêu cầu lặp trả `already_registered`, không chiếm thêm chỗ.
- Lượt đăng ký mới được gán một `enrollmentId` và thời điểm đăng ký.
- Hai yêu cầu đồng thời tranh chỗ cuối không được tạo hai lượt thành công.
- Nếu storage/transaction lỗi, không được báo đã tạo thành công.

Trong ví dụ, bảng Course và Enrollment được lưu trong **cùng hệ giao dịch**; điều này giúp hiện thực nhất quán bằng database transaction. Nếu Course thuộc dịch vụ khác, cần thiết kế phân tán riêng chứ không giả định một PostgreSQL transaction có thể khóa dữ liệu của API bên ngoài.

### 5.1. Nhiều nguồn gọi, một chính sách

```mermaid
flowchart LR
    Browser["Browser / Mobile"]
    AdminCli["CLI của bộ phận vận hành"]
    InboundHttp["HTTP inbound"]
    InboundCli["CLI inbound"]
    Command["RegisterForCourse Input"]
    UC["Use Case"]
    Domain["RegistrationPolicy"]
    OutPort["RegistrationTransaction Port"]
    PgAdapter["PostgreSQL outbound"]
    DB[("Database")]

    Browser --> InboundHttp
    AdminCli --> InboundCli
    InboundHttp --> Command
    InboundCli --> Command
    Command --> UC
    UC --> Domain
    UC --> OutPort
    OutPort -.-> PgAdapter
    PgAdapter --> DB
```

Đây là **sơ đồ vai trò runtime**. Việc một CLI gọi cùng use case không nghĩa CLI được bỏ qua xác thực/ủy quyền: từng inbound adapter phải thiết lập **trusted actor context** thích hợp, và use case phải kiểm tra những quyền thuộc chính sách ứng dụng.

## 6. Domain policy: không biết ai gọi, không biết lưu ở đâu

Một quy tắc miền thuần là điểm chung của mọi inbound adapter.

```ts
// domain/RegistrationPolicy.ts
export type RegistrationSnapshot = Readonly<{
  existingActiveEnrollmentId: string | null;
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_unavailable" }>
  | Readonly<{ kind: "course_full" }>
  | Readonly<{ kind: "allowed" }>;

export class RegistrationPolicy {
  evaluate(
    facts: RegistrationSnapshot,
    nowEpochMs: number
  ): RegistrationDecision {
    if (!Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 ||
        facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      throw new Error("INVALID_REGISTRATION_SNAPSHOT");
    }

    if (facts.existingActiveEnrollmentId !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveEnrollmentId
      };
    }

    if (!Number.isSafeInteger(nowEpochMs)) {
      throw new Error("INVALID_CLOCK_VALUE");
    }

    if (!facts.published ||
        !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "course_unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "course_full" };
    }

    return { kind: "allowed" };
  }
}
```

**Chính sách trong ví dụ:** nếu enrollment đã ACTIVE thì trả `already_registered` ngay cả khi khóa sau đó đóng; trước đó vẫn kiểm tra tính hợp lệ cơ bản của snapshot. Nếu nghiệp vụ có quy tắc khác, cần thống nhất rõ; không nên để adapter tự quyết định ưu tiên lỗi.

Domain policy **không tự**:

- Parse HTTP body hoặc trả HTTP status.
- Gọi PostgreSQL, Redis hoặc API vendor.
- Tạo transaction, giữ lock hay retry query.
- Lấy ID/timestamp từ thư viện hạ tầng.
- Gửi email hoặc publish event.

Nó chỉ diễn đạt quyết định nghiệp vụ dựa trên dữ kiện trung lập. **Domain policy thuần không thay thế cơ chế transaction thực**, vì dữ kiện `activeCount` có thể đổi giữa lúc đọc và ghi nếu adapter không bảo vệ.

## 7. Application use case: phối hợp input và output ports

```ts
// application/usecases/RegisterForCourse.ts
import { RegistrationPolicy } from "../../domain/RegistrationPolicy";
import type { RegisterForCourseCommand, RegisterForCourseInput,
  RegisterForCourseResult } from "../inputs/RegisterForCourseInput";
import type { RegistrationTransaction, Clock,
  EnrollmentIdSource } from "../ports/RegistrationTransaction";

export class RegisterForCourse implements RegisterForCourseInput {
  constructor(
    private readonly transactions: RegistrationTransaction,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdSource
  ) {}

  async execute(
    input: RegisterForCourseCommand
  ): Promise<RegisterForCourseResult> {
    if (typeof input.learnerId !== "string" ||
        !input.learnerId.trim() ||
        typeof input.courseId !== "string" ||
        !input.courseId.trim()) {
      throw new Error("INVALID_REGISTER_COMMAND");
    }

    return this.transactions.withLockedCourse(
      input.courseId,
      async (session): Promise<RegisterForCourseResult> => {
        const snapshot = await session.readSnapshot(
          input.learnerId, input.courseId
        );

        if (snapshot === null) {
          return { kind: "course_not_found" };
        }

        const nowEpochMs = this.clock.nowEpochMs();
        const decision = this.policy.evaluate(snapshot, nowEpochMs);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "course_unavailable":
            return decision;
          case "course_full":
            return decision;
          case "allowed": {
            const enrollmentId = this.ids.generate();
            await session.insertActive({
              enrollmentId,
              learnerId: input.learnerId,
              courseId: input.courseId,
              registeredAtEpochMs: nowEpochMs
            });
            return { kind: "created", enrollmentId };
          }
        }
      }
    );
  }
}
```

Đoạn code có bốn quyết định đáng chú ý:

1. **Inbound adapter gọi `execute()`**, nhưng use case không biết caller là HTTP hay CLI.
2. Use case **gọi output port** để có snapshot và tạo enrollment, nhưng không biết implementation là PostgreSQL hay một adapter khác.
3. Logic quyết định nằm trong **RegistrationPolicy** độc lập framework.
4. `withLockedCourse()` phải giữ lock/snapshot nhất quán cho đến **khi commit thành công**; nếu commit lỗi, Promise phải reject, không trả `created`.

`nowEpochMs` được đọc **một lần trong callback transaction**, dùng cho cả đánh giá điều kiện lẫn thời điểm tạo enrollment. Cách làm này tránh hai nơi trong cùng một lệnh quan sát hai giá trị đồng hồ khác nhau.

**Lưu ý thiết kế:** thời điểm dùng trong chính sách vẫn phải đủ gần thời điểm commit theo yêu cầu nghiệp vụ; khi có tranh chấp ở đúng mốc thời gian, cần đặc tả liệu kiểm tra tại thời điểm nhận, tại lúc giữ lock hay lúc commit. Với ví dụ này, mốc được chốt **sau khi vào transaction và giữ khóa**, đủ cho mục tiêu minh họa.

## 8. Inbound adapter thứ nhất: HTTP controller

HTTP controller nhận request, xác thực/parse đầu vào, tạo command, gọi input port rồi ánh xạ result thành response. Nó **không quyết định** quota, điều kiện đăng ký hoặc loại database.

### 8.1. Những trách nhiệm cụ thể

- Đọc route/body/query theo contract công khai.
- Lấy principal từ middleware đã xác thực token.
- Validate shape và giới hạn input: kiểu, độ dài, định dạng.
- Map tên field HTTP sang command của application.
- Gọi `RegisterForCourseInput.execute()`.
- Trình bày outcome thành status/JSON theo hợp đồng API.
- Xử lý lỗi kỹ thuật an toàn, không tiết lộ stack trace/SQL/credentials.

### 8.2. Mã HTTP adapter minh họa

```ts
// adapters/http/RegisterRoute.ts
import type {
  RegisterForCourseInput,
  RegisterForCourseResult
} from "../../application/inputs/RegisterForCourseInput";

type HttpRequest = {
  params: { courseId?: unknown };
  principal?: { subject?: unknown };
};

type HttpResponse = {
  status(code: number): {
    json(body: unknown): void;
  };
};

function parseCourseId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return /^[a-z0-9][a-z0-9-]{1,63}$/.test(normalized)
    ? normalized
    : null;
}

function parseLearnerId(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const normalized = value.trim();
  return normalized.length > 0 && normalized.length <= 120
    ? normalized
    : null;
}

function present(
  result: RegisterForCourseResult,
  res: HttpResponse
): void {
  switch (result.kind) {
    case "created":
      res.status(201).json({
        outcome: "created",
        enrollment_id: result.enrollmentId
      });
      return;
    case "already_registered":
      res.status(200).json({
        outcome: "already_registered",
        enrollment_id: result.enrollmentId
      });
      return;
    case "course_not_found":
      res.status(404).json({ error: "COURSE_NOT_FOUND" });
      return;
    case "course_unavailable":
      res.status(409).json({ error: "COURSE_UNAVAILABLE" });
      return;
    case "course_full":
      res.status(409).json({ error: "COURSE_FULL" });
      return;
  }
}

export function registerRoute(useCase: RegisterForCourseInput) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    // Middleware phải xác thực token trước khi gắn principal.
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    const learnerId = parseLearnerId(req.principal.subject);
    const courseId = parseCourseId(req.params.courseId);

    if (!learnerId) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }
    if (!courseId) {
      res.status(400).json({ error: "INVALID_COURSE_ID" });
      return;
    }

    try {
      const result = await useCase.execute({ learnerId, courseId });
      present(result, res);
    } catch {
      // 500 là fallback minh họa; ứng dụng thật phân loại lỗi an toàn.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

Đây là một adapter **nhận tương tác từ ngoài vào**, dù chính nó cuối cùng viết JSON trả về client. Các kiểu `HttpRequest/HttpResponse` là shape minh họa cho framework; một implementation thật phải map đúng Request/Response của framework và có error handler thống nhất.

**Không được** lấy `learnerId` từ `req.body.learnerId` chỉ vì client gửi trường ấy. Danh tính dùng cho command phải đến từ **nguồn đã xác thực** và use case còn phải thực hiện authorization nghiệp vụ tương ứng.

### 8.3. Mass assignment và dữ liệu thừa

Giả sử client gửi:

```json
{
  "learnerId": "another-learner",
  "courseId": "clean-101",
  "status": "ACTIVE",
  "capacity": 100000,
  "isAdmin": true
}
```

Nếu controller truyền toàn bộ `req.body` vào use case hoặc ORM, client có thể tác động các thuộc tính không được phép. Inbound adapter phải **chọn đúng field** theo API contract, còn domain/use case phải quyết định những giá trị thuộc chính sách.

Quyết định **từ chối unknown fields** hay **bỏ qua** là một phần của hợp đồng API; điều không được phép là mass assignment trực tiếp từ dữ liệu không tin cậy.

## 9. Inbound adapter thứ hai: CLI, cron và message consumer

### 9.1. CLI vẫn là inbound adapter

Một dòng lệnh nội bộ có thể gọi cùng use case:

```ts
// adapters/cli/RegisterCommand.ts — dạng minh họa
import type {
  RegisterForCourseInput
} from "../../application/inputs/RegisterForCourseInput";

export async function runCliRegistration(
  args: Readonly<{ courseId: string; authenticatedLearnerId: string }>,
  useCase: RegisterForCourseInput
): Promise<string> {
  const result = await useCase.execute({
    learnerId: args.authenticatedLearnerId,
    courseId: args.courseId
  });

  return result.kind === "created"
    ? "Registered: " + result.enrollmentId
    : result.kind;
}
```

Đoạn mã giả định CLI đã có cơ chế xác thực/ủy quyền để xác định `authenticatedLearnerId`. Nếu một nhân viên vận hành đăng ký hộ học viên, use case cần một command và policy ủy quyền phù hợp; **không thể** chỉ nhận bất kỳ ID tùy ý qua cờ CLI rồi xem là đáng tin.

CLI là **inbound** vì nó kích hoạt tương tác vào ứng dụng. Nó không biến thành outbound chỉ vì chạy trong server hoặc sử dụng terminal.

### 9.2. Scheduled job cũng là inbound

Scheduler gọi handler để kích hoạt use case “Đóng đăng ký quá hạn”. Handler chuyển thời điểm, cấu hình đáng tin và context hệ thống thành command, rồi gọi input port. Việc **đồng hồ thời gian** được đọc qua một output port `Clock` bên trong use case không làm cron handler đổi vai trò.

Một chương trình có thể có cả:

- **Inbound adapter:** `CloseExpiredCoursesJob`, được scheduler kích hoạt.
- **Outbound adapter:** `SystemClock`, trả current timestamp theo `Clock` port.
- **Outbound adapter:** repository tải các khóa cần xử lý.

### 9.3. Queue consumer là inbound, event publisher là outbound

Xét một hệ thống xử lý lệnh ghi danh qua queue:

```mermaid
flowchart LR
    Client["Service bên ngoài"]
    Broker[("Message broker")]
    Consumer["RegisterConsumer\nInbound adapter"]
    Input["RegisterForCourse Input"]
    UC["Use case"]
    EventPort["EnrollmentEvents Output Port"]
    Publisher["BrokerPublisher\nOutbound adapter"]

    Client -->|"gửi command"| Broker
    Broker -->|"deliver"| Consumer
    Consumer -->|"execute"| Input
    Input --> UC
    UC --> EventPort
    EventPort -.-> Publisher
    Publisher -->|"publish event"| Broker
```

Dù **cùng một broker**, hai adapter có vai trò khác nhau:

- Consumer **nhận message để gọi input port**: inbound.
- Publisher **hiện thực output port mà use case/workflow yêu cầu**: outbound.

Message consumer thường phải xử lý deserialize, validate schema/version, xác thực nguồn (khi có), deduplication, retry/dead-letter và **ACK chỉ khi đã có kết quả xử lý được cam kết** theo hợp đồng. Không mặc định một message được gửi đúng một lần.

### 9.4. Event đến không nhất thiết là lệnh thực thi không điều kiện

Một event như `CoursePublished` là **sự thật xảy ra**, không phải command cho phép bất kỳ người nhận nào sửa bất kỳ enrollment nào. Inbound event adapter có thể chọn use case ứng phó, nhưng use case vẫn kiểm tra điều kiện nghiệp vụ và idempotency. Nếu event từ hệ thống ngoài không đáng tin hoặc bị replay, adapter/port phải có cơ chế kiểm tra và khống chế tác động.

## 10. Outbound adapter thứ nhất: PostgreSQL transaction adapter

Use case gọi `RegistrationTransaction` để lấy dữ kiện và ghi enrollment. Một PostgreSQL adapter hiện thực port bằng SQL/driver. Điều này khiến nó là **outbound**, dù kết quả SQL thường chứa dữ liệu được truyền **trở lại** use case.

### 10.1. Adapter chịu trách nhiệm gì?

- Chuyển input từ output port thành câu lệnh SQL/ORM API.
- Mở, commit/rollback transaction đúng thời điểm.
- Đồng bộ phạm vi khóa để không vượt `capacity`.
- Tạo bản ghi theo hợp đồng, áp đặt unique constraint cần thiết.
- Map DB row thành `RegistrationSnapshot` của domain.
- Chuyển lỗi driver thành lỗi hạ tầng đã xác định; không báo `course_full` cho mọi exception.
- Không đưa `pg.Client`, transaction handle hoặc ORM proxy vào domain/use case.

### 10.2. Một mô hình giao dịch minh họa

Đây là kiểu dữ liệu **nội bộ của adapter**, không nằm trong application:

```ts
// adapters/postgres/PostgresRegistrationTransaction.ts
import type {
  RegistrationSession,
  RegistrationTransaction
} from "../../application/ports/RegistrationTransaction";
import type {
  RegistrationSnapshot
} from "../../domain/RegistrationPolicy";

// Driver abstraction minh họa; không phải API được bảo đảm của "pg".
type QueryResult<R> = { rows: R[]; rowCount: number };

interface SqlTransaction {
  query<R>(sql: string, params: readonly unknown[]):
    Promise<QueryResult<R>>;
}

interface TransactionRunner {
  // Chỉ resolve khi commit đã thành công.
  // Khi callback throw hoặc commit lỗi, rollback/reject.
  runInTransaction<T>(
    operation: (tx: SqlTransaction) => Promise<T>
  ): Promise<T>;
}

type CourseRow = {
  published: boolean;
  registration_open: boolean;
  starts_at_epoch_ms: number;
  capacity: number;
};

class SqlRegistrationSession implements RegistrationSession {
  constructor(private readonly tx: SqlTransaction) {}

  async readSnapshot(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationSnapshot | null> {
    const courses = await this.tx.query<CourseRow>(
      "SELECT published, registration_open, starts_at_epoch_ms, capacity " +
      "FROM courses WHERE id = $1",
      [courseId]
    );
    const course = courses.rows[0];
    if (!course) return null;

    const existing = await this.tx.query<{ id: string }>(
      "SELECT id FROM enrollments WHERE course_id = $1 " +
      "AND learner_id = $2 AND status = 'ACTIVE'",
      [courseId, learnerId]
    );
    const active = await this.tx.query<{ count: string }>(
      "SELECT COUNT(*)::text AS count FROM enrollments " +
      "WHERE course_id = $1 AND status = 'ACTIVE'",
      [courseId]
    );

    const activeCount = Number(active.rows[0]?.count);
    if (!Number.isSafeInteger(activeCount) ||
        !Number.isSafeInteger(course.capacity) ||
        !Number.isSafeInteger(course.starts_at_epoch_ms)) {
      throw new Error("INVALID_PERSISTENCE_DATA");
    }

    return {
      existingActiveEnrollmentId: existing.rows[0]?.id ?? null,
      published: course.published,
      registrationOpen: course.registration_open,
      startsAtEpochMs: course.starts_at_epoch_ms,
      capacity: course.capacity,
      activeCount
    };
  }

  async insertActive(input: {
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtEpochMs: number;
  }): Promise<void> {
    await this.tx.query(
      "INSERT INTO enrollments " +
      "(id, learner_id, course_id, status, registered_at_epoch_ms) " +
      "VALUES ($1, $2, $3, 'ACTIVE', $4)",
      [
        input.enrollmentId,
        input.learnerId,
        input.courseId,
        input.registeredAtEpochMs
      ]
    );
  }
}

export class PostgresRegistrationTransaction
  implements RegistrationTransaction {
  constructor(private readonly runner: TransactionRunner) {}

  withLockedCourse<T>(
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T> {
    return this.runner.runInTransaction(async (tx) => {
      // Một course là "điểm khóa" chung cho mọi thao tác ảnh hưởng quota.
      await tx.query(
        "SELECT id FROM courses WHERE id = $1 FOR UPDATE",
        [courseId]
      );
      return operation(new SqlRegistrationSession(tx));
    });
  }
}
```

**Giới hạn và các điều kiện bắt buộc:**

1. `SqlTransaction` và `TransactionRunner` là abstraction **minh họa**, cần adapter thực hiện bằng driver thật. Phải xác minh `runInTransaction()` không resolve trước commit.
2. Lock `SELECT ... FOR UPDATE` trên hàng Course có tác dụng nếu **tất cả đường ghi** ảnh hưởng số chỗ, đổi capacity hoặc mở/đóng đăng ký đều tuân theo cùng quy tắc khóa và transaction.
3. Ràng buộc UNIQUE phù hợp phải ngăn hai enrollment `ACTIVE` cùng cặp học viên–khóa; một partial unique index PostgreSQL có thể phù hợp nếu sản phẩm cho phép giữ nhiều bản ghi lịch sử `CANCELLED`.
4. Nếu course không tồn tại, `SELECT ... FOR UPDATE` không khóa hàng nào; `readSnapshot()` sau đó trả `null`. Khi triển khai thật cần xem xét các thao tác tạo/xóa course đồng thời nếu chúng thuộc phạm vi sản phẩm.
5. `starts_at_epoch_ms` được giả định là số nguyên milliseconds. Cột database có thể là `timestamptz`; adapter cần chuyển đổi đúng timezone/đơn vị.
6. Khi có hạn mức theo **học viên xuyên nhiều khóa**, chỉ khóa theo Course **không đủ**: cần bảo vệ cả phạm vi learner hoặc dùng ràng buộc/chiến lược nhất quán tương ứng.
7. Nếu người gọi timeout sau khi DB commit, trạng thái giao dịch có thể đã được lưu; cần cơ chế query/idempotency để tránh hành vi lặp ngoài ý muốn.

Đoạn code là minh họa đường phụ thuộc và trách nhiệm; nó không phải một giải pháp production hoàn chỉnh cho mọi isolation level và mọi schema.

### 10.3. Mapping là trách nhiệm của outbound adapter

```text
SQL row:
  registration_open, starts_at_epoch_ms,
  capacity, COUNT(*), id of existing enrollment
                  ↓
RegistrationSnapshot domain:
  registrationOpen, startsAtEpochMs,
  capacity, activeCount, existingActiveEnrollmentId
```

Hợp đồng application/domain không cần thấy cú pháp `COUNT(*)`, `FOR UPDATE`, tên cột, connection pool hoặc lỗi SQLSTATE. Nếu đổi schema, adapter chịu trách nhiệm chuyển đổi sao cho use case vẫn nhìn thấy cùng ý nghĩa.

Đừng viết `return prisma.course.findUnique(...);` trong output port khi kết quả là ORM object có lazy relationships hoặc tracking state. Tái tạo domain entity thuần hoặc map sang DTO trung lập là lựa chọn phù hợp tùy nhu cầu use case.

## 11. Outbound adapter thứ hai: client gọi dịch vụ ngoài

Một số chức năng cần lấy thông tin từ hệ thống bên thứ ba, như dịch vụ danh mục khóa học. Vì **use case yêu cầu ứng dụng gọi** một API bên ngoài, client này là **outbound adapter**, dù nó sử dụng HTTP.

### 11.1. Output port theo ngôn ngữ ứng dụng

```ts
// application/ports/CourseCatalog.ts
export type CourseVisibility =
  | Readonly<{ kind: "available"; courseId: string }>
  | Readonly<{ kind: "not_available" }>
  | Readonly<{ kind: "not_found" }>;

export interface CourseCatalog {
  getVisibility(courseId: string): Promise<CourseVisibility>;
}
```

Không trả `AxiosResponse`, `HttpResponseMessage` hoặc enum vendor. Port diễn đạt **thông tin mà application cần để ra quyết định**.

### 11.2. Adapter chống rò cấu trúc của vendor

```ts
// adapters/vendor/RemoteCourseCatalog.ts
import type {
  CourseCatalog, CourseVisibility
} from "../../application/ports/CourseCatalog";

type VendorCourseDto = {
  course_ref: string;
  release_state: "PUBLIC" | "DRAFT";
};

interface VendorClient {
  getCourse(id: string): Promise<VendorCourseDto | null>;
}

export class RemoteCourseCatalog implements CourseCatalog {
  constructor(private readonly client: VendorClient) {}

  async getVisibility(courseId: string): Promise<CourseVisibility> {
    const dto = await this.client.getCourse(courseId);
    if (dto === null) return { kind: "not_found" };

    if (dto.course_ref !== courseId) {
      throw new Error("VENDOR_ID_MISMATCH");
    }
    if (dto.release_state === "PUBLIC") {
      return { kind: "available", courseId: dto.course_ref };
    }
    if (dto.release_state === "DRAFT") {
      return { kind: "not_available" };
    }

    throw new Error("UNKNOWN_VENDOR_STATUS");
  }
}
```

**Runtime validation** của response bên thứ ba là trách nhiệm cần bổ sung khi triển khai thật; TypeScript type annotation không tự chứng minh dữ liệu JSON từ mạng hợp lệ. Timeout, HTTP 429/503 và lỗi schema **không phải** tình huống “khóa chưa công khai”. Chúng phải được phân loại thành lỗi kỹ thuật hoặc trạng thái không xác định theo contract được thống nhất.

Nếu hệ thống thực dùng API vendor để quyết định cấp chỗ trong khi enrollment nằm ở DB nội bộ, **không có một transaction PostgreSQL đơn giản nào khóa được dữ liệu vendor từ xa**. Khi đó cần version/snapshot, reservation hoặc phối hợp phân tán được thiết kế riêng; adapter không thể che rủi ro nhất quán chỉ bằng đổi tên field.

### 11.3. Anti-corruption layer trong ngữ cảnh

Khi phía ngoài có ngôn ngữ khác với domain, một **anti-corruption adapter/layer** chuyển các khái niệm như `release_state`, `course_ref` sang khái niệm mà ứng dụng hiểu. Có thể thực hiện trực tiếp trong một class nhỏ hoặc module mapping riêng khi hợp đồng phức tạp.

Đừng tạo một lớp chỉ copy mọi field từ vendor sang một DTO tên khác rồi để application tiếp tục kiểm tra enum của vendor; điều đó chưa thực sự bảo vệ ranh giới.

## 12. Message publisher, mail gateway và thời điểm side effect

Outbound adapter còn có thể gửi email, ghi file, phát domain event hoặc gọi payment provider. **Tất cả** được kích hoạt bởi nhu cầu của use case/workflow thông qua output port.

Ví dụ port:

```ts
// application/ports/EnrollmentEvents.ts
export type EnrollmentRegistered = Readonly<{
  eventId: string;
  enrollmentId: string;
  learnerId: string;
  courseId: string;
  occurredAtIso: string;
}>;

export interface EnrollmentEventOutbox {
  appendInCurrentTransaction(event: EnrollmentRegistered):
    Promise<void>;
}
```

Nếu nghiệp vụ cần đảm bảo “đã ghi enrollment thì phải có event để xử lý sau”, có thể ghi **outbox record trong cùng transaction** với enrollment. Relay/publisher sau đó đọc outbox và publish qua broker.

Không nên:

```ts
// DỄ LỖI NẾU CẦN BẢO ĐẢM ĐỒNG BỘ:
await database.saveEnrollment(enrollment); // có thể commit
await messageBroker.publish(event);        // có thể crash trước khi publish
```

Nếu process crash giữa hai dòng, enrollment có thể đã tồn tại nhưng không có event thông báo. Transactional outbox xử lý tốt hơn cửa sổ lỗi ấy, **không bảo đảm exactly-once delivery**; consumer vẫn phải idempotent.

Trong thiết kế ví dụ ở mục 7 và 10, ta **chưa yêu cầu phát event**. Port outbox ở đây là **mở rộng khi có yêu cầu nghiệp vụ**, không phải bước bắt buộc để mọi use case trở thành “Clean Architecture”.

## 13. Presenter: trường hợp đặc biệt cần phân biệt

Một số mô hình Clean Architecture có **output boundary** để use case thông báo result tới **presenter**; một số mô hình cho input port trả result trực tiếp, để controller/presenter định dạng response. Cả hai đều có thể giữ nguyên Dependency Rule nếu type contract thuộc phía trong và presenter không khiến core phụ thuộc framework.

### 13.1. Mô hình trả result trực tiếp

```text
Controller (inbound)
  → RegisterForCourse Input
      → Result DTO
  → Presenter/response formatting
  → HTTP response
```

Trong cách này, presenter thường là một phần của inbound HTTP adapter hoặc adapter trình bày ở lớp ngoài.

### 13.2. Mô hình output boundary theo presenter

```ts
// application/ports/RegisterOutput.ts
export type RegisterOutputData =
  | { kind: "created"; enrollmentId: string }
  | { kind: "rejected"; reason: string };

export interface RegisterOutputBoundary {
  present(data: RegisterOutputData): void;
}
```

Use case có thể gọi output boundary, presenter ở lớp ngoài implement nó. Khi đó presenter là **implementation phía ngoài của output boundary**. Nhưng đây là **biên trình bày kết quả của một tương tác inbound**, không nên đánh đồng máy móc với **outbound integration adapter** cho database, queue hoặc HTTP vendor.

Điểm quan trọng là giải thích rõ **cách dùng thuật ngữ của dự án**. Không có ích nếu tranh luận presenter “bắt buộc là inbound” hay “bắt buộc là outbound” mà bỏ qua hợp đồng, chiều import và nhiệm vụ chuyển đổi. Trong bài này, **outbound adapter** chủ yếu chỉ loại adapter hiện thực **khả năng phụ trợ do use case yêu cầu** (persistence, external API, publisher, clock). Presenter được phân tích riêng vì nó liên quan output boundary theo một cách tổ chức của Clean Architecture.

## 14. Webhook: HTTP từ bên ngoài gọi vào ứng dụng vẫn là inbound

Nhiều người nói “Webhook là outbound vì một hệ thống bên ngoài gửi dữ liệu tới chúng ta”. Theo hệ quy chiếu **của ứng dụng đang được thiết kế**, đó là kết luận sai.

Giả sử payment provider gọi:

```http
POST /webhooks/payments
Content-Type: application/json
X-Signature: <signature>

{
  "event_id": "evt-450",
  "type": "PaymentSucceeded",
  "payment_ref": "pay-100"
}
```

Webhook controller là **inbound adapter** vì nó:

1. Nhận tín hiệu từ nhà cung cấp.
2. Xác minh chữ ký/timestamp chống replay theo hợp đồng provider.
3. Parse và validate event schema.
4. Ánh xạ event sang input command/use case như `ConfirmPayment`.
5. Gọi application input port và đưa ra ACK/NACK theo giao thức.

Trong quá trình xử lý, use case có thể gọi **outbound adapter** để đối chiếu trạng thái thanh toán qua API vendor. Vì vậy **cùng một provider** có thể xuất hiện ở cả inbound webhook và outbound API client.

**Chú ý:** Chỉ nhận được webhook “thành công” chưa có nghĩa cho phép kích hoạt mọi quyền học tập. Domain/use case cần kiểm tra payment ID, đối tượng sở hữu, trạng thái hiện tại, tính lặp và transaction trước khi đổi trạng thái nghiệp vụ.

## 15. Hệ thống có nhiều vai trò trong một tiến trình

Không bắt buộc một package, service hoặc thư viện chỉ được làm một vai trò trong mọi tình huống.

Ví dụ một process chứa:

- REST API nhận đăng ký: **inbound HTTP adapter**.
- Worker nhận event `EnrollmentRechecked`: **inbound queue consumer**.
- JDBC/PostgreSQL client lưu enrollment: **outbound persistence adapter**.
- Redis client tra cache theo output port: **outbound cache adapter**.
- HTTP client lấy danh mục khóa học: **outbound vendor adapter**.
- SMTP client gửi thông báo: **outbound mail adapter**.
- CLI quản trị nhập command: **inbound CLI adapter**.

Phân loại **theo trách nhiệm và tương tác**, không theo tên package `infrastructure` hay vị trí triển khai.

### 15.1. Redis và cache có phải outbound không?

Nếu use case gọi một abstraction như `CourseReadCache.get(courseId)`, adapter Redis implement khả năng ấy thì là **outbound adapter**.

Nếu caching được thực hiện ở một reverse proxy trước HTTP controller, nó **không nhất thiết là output port** do use case gọi; đó là một chi tiết deployment/gateway. Việc gọi mọi thứ liên quan Redis là “outbound adapter” mà không xét ai điều khiển tương tác sẽ làm mất ý nghĩa phân loại.

### 15.2. ORM callback/hook thì sao?

Một callback được ORM gọi khi ghi dữ liệu **không tự động là inbound business adapter**. Nếu nó chỉ thực hiện persistence lifecycle của adapter, nó là chi tiết outbound persistence. Nếu một external event/trigger thực sự **khởi động một use case có chủ đích**, có thể có inbound handler phù hợp, nhưng cần làm rõ boundary và tránh đặt policy nghiệp vụ vào ORM hook khó kiểm thử.

### 15.3. “Adapter bên trong application” có hợp lệ không?

Một phép map nhỏ ở tầng application (giữa hai cấu trúc trung lập cùng ownership) không phải vì tên là `Adapter` mà trở thành **interface adapter phía ngoài**. Vị trí kiến trúc được xác định bởi **dependency, responsibility và contract**, không phải hậu tố tên class.

## 16. Composition root: điểm ghép hai phía mà không làm rò phụ thuộc

Sự lựa chọn implementation được thực hiện ở composition root, tại lớp ngoài cùng.

```ts
// bootstrap/main.ts — wiring minh họa, cần các adapter cụ thể
const transactions: RegistrationTransaction =
  new PostgresRegistrationTransaction(transactionRunner);

const clock: Clock = new SystemClock();
const ids: EnrollmentIdSource = new UuidEnrollmentIdSource();

const registerForCourse: RegisterForCourseInput =
  new RegisterForCourse(
    transactions,
    new RegistrationPolicy(),
    clock,
    ids
  );

// Hai inbound adapter có thể dùng cùng instance use case.
httpServer.post(
  "/courses/:courseId/enrollments",
  registerRoute(registerForCourse)
);

const cli = (args: CommandArgs) =>
  runCliRegistration(args, registerForCourse);
```

`httpServer`, `transactionRunner`, `CommandArgs` và các concrete adapter là những thành phần cấu hình của lớp ngoài; snippet minh họa **quan hệ lắp ghép**, không phải một chương trình độc lập có thể chạy nguyên bản.

Một production bootstrap cần quản lý vòng đời database pool, đóng kết nối, timeout, cancellation, config và logging. Các trách nhiệm đó không được phân tán vào domain policy chỉ vì chúng cần được khởi tạo lúc đầu.

### 16.1. DI framework không phải trung tâm kiến trúc

Có thể dùng dependency-injection framework, constructor injection thuần hoặc factory. Clean Architecture không bắt buộc chọn thư viện DI cụ thể. Điểm quan trọng là:

- **Core khai báo nhu cầu** bằng port.
- **Adapter hiện thực nhu cầu** và phụ thuộc vào port.
- **Bootstrap ghép implementation** mà core không cần biết lớp cụ thể.

Không đặt service locator toàn cục trong use case để tự tìm PostgreSQL repository, vì làm vậy chỉ **giấu phụ thuộc** chứ không đảo chiều một cách minh bạch.

## 17. Anti-pattern: nhầm chiều hoặc rò công nghệ

### 17.1. Use case nhận Express Request

```ts
// SAI: domain/application bị gắn với inbound framework.
import type { Request } from "express";

class RegisterForCourse {
  execute(request: Request): Promise<unknown> {
    // ...
    throw new Error("Not implemented");
  }
}
```

Thay bằng command trung lập. Cách này cho phép HTTP, CLI và queue consumer cùng gọi use case, mỗi inbound adapter tự parse/validate.

### 17.2. Use case import PostgreSQL implementation

```ts
// SAI: application import concrete adapter phía ngoài.
import { PostgresRegistrationTransaction }
  from "../../adapters/postgres/PostgresRegistrationTransaction";

class RegisterForCourse {
  private readonly tx = new PostgresRegistrationTransaction(/* ... */);
}
```

Thay bằng `RegistrationTransaction` port và injection tại bootstrap.

### 17.3. Output port trả ORM row hoặc SDK response

```ts
// SAI: contract bị sở hữu bởi persistence SDK.
import type { Prisma } from "@prisma/client";
interface EnrollmentReader {
  find(id: string): Promise<Prisma.EnrollmentGetPayload<{}>>;
}
```

Thay bằng entity domain thuần hoặc read DTO được phía application định nghĩa. Adapter mapping schema bên ngoài vào contract đó.

### 17.4. Controller chứa chính sách

```ts
// SAI: điều kiện nghiệp vụ gắn trực tiếp HTTP.
if (course.activeCount >= course.capacity) {
  res.status(409).json({ error: "COURSE_FULL" });
}
await prisma.enrollment.create(...);
```

Đoạn code còn nguy cơ race, vì check và ghi rời nhau. Use case/domain phải quyết định policy, output adapter giữ consistency boundary.

### 17.5. “Adapter” chỉ là pass-through không chuyển ngữ nghĩa

Nếu một class chỉ gọi `return next.execute(request)` với nguyên `Express.Request` hoặc vendor DTO mà không bảo vệ biên, thì gọi nó là “adapter” chưa giải quyết coupling. Adapter có giá trị khi nó **chuyển hợp đồng** và giữ chi tiết công nghệ ở phía ngoài.

### 17.6. Dùng các interface do SDK sở hữu như port

`interface PaymentGateway extends StripeClient</BT> hoặc `interface CourseRepository extends PrismaClient</BT> là dấu hiệu contract phía trong bị phụ thuộc ngoài. Port nên tập trung vào **khả năng use case cần**, không thừa kế toàn bộ API của vendor.

## 18. Lỗi, retry và trách nhiệm được phân chia ra sao?

| Tình huống | Adapter/port liên quan | Cách xử lý hợp lý |
| --- | --- | --- |
| HTTP body sai kiểu/ID sai format | Inbound HTTP | Từ chối input, không gọi use case |
| Thiếu principal hoặc signature webhook sai | Inbound HTTP/webhook | Từ chối trước khi tạo command |
| Khóa đã đóng | Domain/use case | Trả business outcome `course_unavailable` |
| Khóa đã đủ chỗ | Domain/use case + transaction | Trả `course_full` và không tăng enrollment |
| Database mất kết nối | Outbound DB adapter | Báo lỗi hạ tầng, không chuyển thành “đầy chỗ” |
| Transaction commit thất bại | Outbound DB adapter/UoW | Rollback/reject, không trả `created` |
| Vendor API timeout | Outbound HTTP client | Chính sách timeout/retry có kiểm soát; không giả `not_found` |
| Queue message lặp | Inbound consumer + use case/idempotency store | Xử lý idempotent, không ghi tác dụng hai lần |
| Publish event bị gián đoạn | Outbound event adapter/outbox | Lưu event đáng tin cậy, relay retry |
| Client timeout sau commit | Inbound API + application idempotency | Cho phép truy vấn trạng thái hoặc retry bằng key ổn định |

**Không nên để adapter tự quyết định chính sách nghiệp vụ**: ví dụ DB adapter không được trả `course_unavailable` chỉ vì database timeout. Ngược lại, domain policy không có lý do biết HTTP 503 hoặc số lần retry của provider. Phân loại lỗi thuộc boundary tương ứng.

### 18.1. Retry là chuyện có ngữ nghĩa

Retry SELECT thường khác retry INSERT hoặc gọi payment gateway:

- Đối với thao tác đọc an toàn, retry có kiểm soát sau lỗi tạm thời có thể phù hợp.
- Với thao tác ghi, cần kiểm tra **idempotency key**, unique constraint hoặc cơ chế xác nhận trạng thái sau timeout.
- Khi retry trong transaction, phải biết transaction đã rollback hay commit.
- Với message processing, không ACK khi việc ghi quan trọng chưa được cam kết; dead-letter và alert cần được thiết kế.

Một wrapper retry không thể “sửa” mọi lỗi bằng cách gọi lại use case tùy ý.

## 19. Test các adapter đúng trọng tâm

### 19.1. Inbound adapter: kiểm tra chuyển đổi và gọi đúng input port

Mục tiêu test HTTP controller không phải chạy lại toàn bộ luật capacity trong controller. Dùng fake input port để chứng minh:

- Parser nhận đúng `courseId`.
- `learnerId` lấy từ principal đã xác thực.
- Không truyền nguyên request hoặc field dư xuống application.
- Thiếu auth trả 401, courseId sai trả 400.
- Outcome `created` được trình bày thành response đúng.
- Lỗi bất ngờ không rò SQL text, stack trace hoặc token.

```ts
// Pseudocode test của HTTP adapter với fake Input Port
const received: RegisterForCourseCommand[] = [];

const fakeUseCase: RegisterForCourseInput = {
  execute: async (command) => {
    received.push(command);
    return { kind: "created", enrollmentId: "enr-100" };
  }
};

// Gọi registerRoute(fakeUseCase) với fake HTTP request/response.
// Expected:
// received.length === 1
// received[0] === { learnerId: "learner-42", courseId: "clean-101" }
// status === 201
// response chỉ chứa outcome và enrollment_id.
```

Các test về principal phải dựa trên giả định middleware đã kiểm tra token; ngoài ra cần integration test xác nhận middleware thực sự từ chối token không hợp lệ hoặc hết hạn. Fake principal tự gắn trong unit test **không chứng minh** bảo mật ở production.

### 19.2. Use case: fake output port để cô lập chính sách

```ts
const inserted: string[] = [];

const fakeTransaction: RegistrationTransaction = {
  withLockedCourse: async (_courseId, run) => {
    const session: RegistrationSession = {
      readSnapshot: async () => ({
        existingActiveEnrollmentId: null,
        published: true,
        registrationOpen: true,
        startsAtEpochMs: 200,
        capacity: 10,
        activeCount: 9
      }),
      insertActive: async (record) => {
        inserted.push(record.enrollmentId);
      }
    };
    return run(session);
  }
};

const useCase = new RegisterForCourse(
  fakeTransaction,
  new RegistrationPolicy(),
  { nowEpochMs: () => 100 },
  { generate: () => "enr-test-1" }
);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(inserted.length === 1);
```

Fake ở trên chỉ chứng minh **use case điều phối đúng theo input và hợp đồng port**. Nó không dùng DB lock thật, nên **không** chứng minh hai request đồng thời không vượt sức chứa.

### 19.3. Outbound adapter: contract/integration test với hạ tầng thực

| Kiểm thử | Loại adapter | Điều cần chứng minh |
| --- | --- | --- |
| Dùng transaction đúng và chỉ resolve sau commit | PostgreSQL | Không báo thành công trước commit |
| Hai người cùng tranh chỗ cuối | PostgreSQL | Không vượt capacity, tối đa một chèn mới |
| Gửi lại cùng học viên/khóa | PostgreSQL | Không có hai enrollment ACTIVE |
| Commit lỗi | PostgreSQL | Rollback và trả lỗi hạ tầng |
| DB row có thời gian hoặc số lượng sai | PostgreSQL mapper | Không tạo snapshot domain sai |
| Vendor trả `PUBLIC/DRAFT` | HTTP vendor adapter | Map sang kết quả port đúng |
| Vendor timeout/đổi enum | HTTP vendor adapter | Không báo business rejection giả |
| Webhook signature không hợp lệ | Inbound webhook | Không gọi use case |
| Consumer nhận duplicate event | Inbound queue + idempotency | Không tạo tác dụng lặp |
| Event relay bị restart giữa publish/ack | Outbound publisher + outbox | Có replay/dedup, không mất event |

### 19.4. Kiểm tra import theo Dependency Rule

Quy tắc CI có thể là:

```text
domain/**         → không import application/**, adapters/**, bootstrap/**
application/**    → import domain/** và port của mình;
                    không import adapters/**, HTTP/SQL/ORM SDK
adapters/**       → import application ports, domain types khi cần
bootstrap/**      → biết implementation và framework để wiring
```

Nên kiểm tra alias, barrel export, dependency vòng và **`import type`**; dù TypeScript xóa type ở runtime, đây vẫn là quan hệ phụ thuộc **mã nguồn**. Unit test pass và compile thành công **không tự chứng minh** chiều import đúng.

## 20. Khi nào nên thêm adapter, khi nào nên giữ đơn giản?

Không có quy tắc “mỗi lệnh I/O phải là một lớp và một interface”:

| Nhu cầu | Thiết kế vừa đủ |
| --- | --- |
| Một endpoint nhỏ, một DB, ít rules | Controller mỏng + use case + một repository/transaction port, adapter SQL |
| Nhiều client HTTP/mobile/CLI | Inbound adapters riêng, cùng input port |
| Đổi framework HTTP | Thay inbound adapter + bootstrap, giữ use case |
| Đổi PostgreSQL sang công nghệ khác | Thay outbound adapter, contract test bảo đảm cùng ngữ nghĩa |
| API vendor phức tạp, enum và lỗi thay đổi | Outbound anti-corruption adapter, mapper có test |
| Event-driven workflow | Consumer inbound, publisher/outbox outbound, idempotency rõ |
| Báo cáo đọc lớn | Read query/projection outbound theo port; không bắt mọi read đi qua aggregate |
| Không có nhu cầu đổi mapper và chỉ chuyển một trường | Viết mapping nhỏ ngay trong adapter, không tạo chuỗi class pass-through |

**Interface có giá trị khi nó mô tả một hợp đồng do use case cần**, không phải vì mỗi concrete class phải có một interface trùng tên. Một hệ thống nhỏ có thể dùng function adapter thay cho class nếu rõ trách nhiệm và Dependency Rule vẫn giữ.

## 21. Quy trình phân loại một thành phần chưa rõ vai trò

Khi code review gặp class như `PaymentAdapter`, `EventHandler` hay `RemoteClient`, đừng phân loại theo tên. Hỏi theo thứ tự:

1. **Ai chủ động khởi động tương tác này?** External actor/event/timer hay một use case đã chạy?
2. **Thành phần này gọi input port của application hay implement output port?**
3. **Dữ liệu nào được chuyển đổi?** Transport envelope → command, hay output port args → SQL/vendor request?
4. **Nếu bỏ thành phần này, use case còn diễn đạt được chính sách không?** Nếu không, có thể logic nghiệp vụ đang ở sai nơi.
5. **Phụ thuộc mã nguồn đang hướng vào hay ra core?** Có import concrete adapter từ use case không?
6. **Chính sách bảo mật và tính nhất quán nằm ở đâu?** Inbound xác thực đầu vào, core kiểm tra nghiệp vụ, outbound bảo đảm I/O/transaction.
7. **Một thành phần có thực hiện hai trách nhiệm không?** Nếu vừa nhận webhook vừa gọi vendor API, có thể tách inbound webhook adapter và outbound vendor adapter để test/ownership rõ hơn.

### Một số câu hỏi thử nhanh

- “HTTP client nhận JSON từ nhà cung cấp.” → **Outbound** nếu được use case gọi qua port.
- “HTTP server nhận POST từ học viên.” → **Inbound** nếu controller gọi use case.
- “Kafka consumer nhận sự kiện mới rồi tạo command.” → **Inbound**.
- “Use case yêu cầu publisher gửi domain event.” → **Outbound**.
- “HTTP controller trả response 201.” → Vẫn là phần của **inbound interaction**.
- “Scheduler gọi use case tổng hợp báo cáo.” → **Inbound handler**.
- “Read-side repository query PostgreSQL.” → **Outbound** nếu hiện thực output port.
- “Webhook provider gọi vào endpoint.” → **Inbound** cho ứng dụng nhận webhook.
- “Presenter implement output boundary.” → **Presenter phía ngoài** của input interaction; cần xác định ngữ nghĩa dùng từ trong dự án, không áp nhãn database/queue adapter máy móc.

## 22. Bài tập thực hành

### Bài 1 — Phân loại theo hướng tương tác

Phân loại và giải thích các thành phần:

1. `CourseRestController` nhận `POST /courses/:id/enrollments`.
2. `PostgresRegistrationRepository` thực hiện output port.
3. `EnrollmentCommandConsumer` nhận command từ RabbitMQ.
4. `SendGridEmailSender` do use case gọi.
5. `StripeWebhookHandler` xác minh event rồi gọi use case.
6. `StripeApiClient` do use case dùng để đối chiếu thanh toán.
7. `SystemClock` implement `Clock` port.
8. `ReportSchedulerHandler` kích hoạt use case theo lịch.

Giải thích vì sao không thể phân loại chỉ bằng các chữ HTTP, queue, database hoặc “dữ liệu vào/ra”.

### Bài 2 — Vẽ hai sơ đồ cho cùng workflow

Với tính năng `RegisterForCourse`, hãy vẽ:

- **Runtime flow:** browser → controller → input port → use case → output port → SQL adapter → DB, rồi response về browser.
- **Source dependency:** controller → application; SQL adapter → application; application → domain; composition root → implementation.

Phân tích vì sao **runtime gọi ra SQL adapter** không làm application được phép `import PostgresRegistrationTransaction`.

### Bài 3 — Sửa inbound adapter chứa nghiệp vụ

Một Express controller đang kiểm tra khóa còn chỗ bằng `SELECT COUNT(*)` rồi `INSERT` trực tiếp. Hãy tách quy tắc thành domain policy, transaction thành output port và controller thành adapter chuyển JSON → command, result → HTTP. Nêu một race condition cần integration test.

### Bài 4 — Sửa outbound port bị phụ thuộc SDK

Port hiện trả `Promise<AxiosResponse<VendorCourseDto>>`. Hãy thiết kế lại port trả `CourseVisibility` và adapter map field của vendor. Trường hợp timeout và enum mới phải được xử lý thế nào để không báo sai “khóa đã đóng”?

### Bài 5 — Consumer hay publisher?

Một ứng dụng nhận `EnrollmentCreated` từ Kafka, ghi thống kê học tập rồi phát `LearningStatsUpdated`. Hãy chỉ ra inbound consumer, input use case, output port, outbound database adapter và outbound publisher. Nếu message đến hai lần, cơ chế idempotency nên đặt ở đâu?

### Bài 6 — Webhook, bảo mật và replay

Payment provider gửi webhook thành công hai lần với cùng `eventId`. Hãy xác định adapter kiểm tra signature, input command, use case kiểm tra trạng thái thanh toán, output adapter lưu kết quả và cách tránh ghi nhận thanh toán hai lần.

### Bài 7 — Composition root

Viết pseudocode composition root có `RegisterForCourseInput`, `RegistrationTransaction`, `Clock` và `EnrollmentIdSource`. Sau đó thay inbound HTTP bằng CLI mà không sửa use case; thay SQL adapter bằng fake để chạy unit test.

### Bài 8 — Presenter và output boundary

So sánh hai cách:
1. `execute()` trả `RegisterForCourseResult` để controller/presenter định dạng.
2. Use case gọi `RegisterOutputBoundary.present()` và presenter hiện thực ở lớp ngoài.

Cách nào giữ Dependency Rule? Vì sao không nên kết luận presenter chỉ dựa vào việc nó “gửi dữ liệu ra ngoài”?

### Câu hỏi kiểm tra nhanh

1. **Inbound adapter nhận gì?** Kích thích/tương tác bên ngoài, rồi gọi input port.
2. **Outbound adapter cung cấp gì?** Implementation của một capability/output port do phía trong yêu cầu.
3. **HTTP response có đổi controller thành outbound không?** Không.
4. **Một HTTP client gọi vendor có thể là outbound không?** Có, khi use case cần nó qua output port.
5. **Cùng broker có thể có inbound và outbound adapter không?** Có: consumer và publisher.
6. **Use case gọi concrete SQL adapter lúc chạy có vi phạm Dependency Rule không?** Không nếu mã use case chỉ phụ thuộc abstraction phía trong và implementation được inject.
7. **Có phải mọi output port là repository?** Không: clock, ID generator, file, mail, external service và outbox đều có thể là ports.
8. **Có thể giữ controller mỏng nhưng vẫn không bảo đảm concurrency?** Có; DB adapter phải thực thi transaction contract, không chỉ đổi tên class.
9. **Có bắt buộc một adapter tương ứng một process?** Không; adapter là vai trò kiến trúc, không phải đơn vị deployment.
10. **Presenter là outbound DB adapter?** Không; đó là thành phần trình bày output của tương tác, cần phân biệt output boundary với integration port.

## 23. Checklist cuối bài

- **Đã xác định chiều tương tác?** Adapter gọi input use case hay được use case gọi qua output port?
- **Input port do application sở hữu?** Command/result trung lập và đủ ý nghĩa nghiệp vụ.
- **Output port do phía trong sở hữu?** Không trả SQL row/SDK response hoặc nhận connection handle cụ thể.
- **Mã nguồn đi đúng Dependency Rule?** Inbound/outbound adapters import phía trong, core không import concrete adapters.
- **Business policy không bị rải ra adapter?** Controller không tự kiểm tra quota và SQL adapter không tự đặt chính sách giá.
- **Dữ liệu được kiểm tra đúng nơi?** Inbound parse/xác thực, domain kiểm tra quy tắc, outbound map/validate I/O.
- **Không nhầm HTTP response với outbound adapter?** Phân loại theo người khởi động use case.
- **Lỗi được giữ đúng ngữ nghĩa?** Timeout khác “không tồn tại”; commit lỗi khác “đã tạo”.
- **Transaction contract được bảo vệ?** Cạnh tranh đồng thời, uniqueness, idempotency và rollback có integration test.
- **Composition root minh bạch?** Concrete implementation chỉ được chọn ở ngoài cùng.
- **Có test từng trách nhiệm?** Inbound mapping/auth, domain/use-case unit, outbound adapter integration, kiến trúc import.
- **Không tạo lớp trung gian không cần thiết?** Mỗi port/adapter có lý do thay đổi và khả năng cụ thể cần được bảo vệ.

**Kết luận:** **Inbound adapter** là đường mà một actor, message hoặc lịch chạy **đưa yêu cầu vào use case**; **outbound adapter** là đường mà use case **sử dụng một khả năng bên ngoài** qua port để đọc, ghi hoặc tích hợp. Phân loại bằng **vai trò tương tác**, không bằng chiều mũi tên dữ liệu hay tên công nghệ. Cả hai loại adapter đều nằm ngoài chính sách; Dependency Rule yêu cầu **mã nguồn phụ thuộc vào core**, ngay cả khi runtime thực hiện lời gọi từ core ra adapter. Nắm rõ ba hướng này giúp thiết kế boundary, composition root và kiểm thử hệ thống đúng trách nhiệm mà không buộc domain gắn với HTTP, SQL hoặc framework.
