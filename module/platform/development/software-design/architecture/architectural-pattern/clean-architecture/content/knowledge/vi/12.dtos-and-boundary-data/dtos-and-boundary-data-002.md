# Chỉ truyền dữ liệu cần thiết qua biên và tránh cấu trúc phụ thuộc tầng ngoài

## 1. Mục tiêu của bài: boundary mang dữ liệu, không mang công nghệ

Một học viên nhấn **Đăng ký khóa học**. HTTP controller có thể nhận một request chứa headers, cookies, query string, thông tin kết nối, middleware state, token và body. Nhưng use case **Đăng ký khóa học** chỉ cần biết học viên đã được xác thực là ai, đăng ký khóa nào và các dữ kiện nghiệp vụ cần thiết để ra quyết định.

Nếu chuyển nguyên đối tượng HTTP `Request` vào use case, chính sách đăng ký sẽ phụ thuộc vào framework. Nếu chuyển nguyên một ORM entity từ database qua use case rồi trả thẳng ra JSON, hệ thống có thể rò trạng thái persistence, dữ liệu riêng tư và chi tiết schema ra giao diện công khai.

Đây là lý do phải **chỉ truyền dữ liệu cần thiết qua biên** (*boundary data minimization*) và **tránh cấu trúc phụ thuộc tầng ngoài**.

Bài thuộc chương **DTO và dữ liệu biên**, module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE**. Phạm vi module là áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, người học có thể:

1. Xác định các biên dữ liệu giữa transport, application, domain, persistence và hệ thống ngoài.
2. Thiết kế **input command**, **output result**, **read DTO** và **output port** vừa đủ cho nhu cầu phía trong.
3. Ngăn kiểu dữ liệu HTTP, ORM, SDK, DB row và framework exception rò vào entity/use case.
4. Chuyển đổi định dạng, xác thực đầu vào, kiểm tra quyền và chọn thời điểm tạo Value Object đúng trách nhiệm.
5. Nhận diện **over-posting/mass assignment**, **over-fetching**, rò dữ liệu nhạy cảm và DTO quá rộng.
6. Kiểm tra hợp đồng dữ liệu, quy tắc import và tính đúng đắn giao dịch bằng test phù hợp.
7. Biết khi nào cần thêm mapper và khi nào chỉ cần một phép chuyển đổi ngắn tại adapter.

> **Nguyên tắc chính:** Dữ liệu đi qua biên phải phục vụ một **hợp đồng cụ thể do phía tiêu thụ cần**, không phải bản sao của mọi trường đang có trong request, bảng dữ liệu hoặc SDK.

## 2. “Biên” trong Clean Architecture là gì?

**Boundary** là một ranh giới trách nhiệm hoặc phụ thuộc giữa các thành phần. Khi đi qua biên, dữ liệu cần được biểu diễn theo **ngôn ngữ và hợp đồng của phía nhận**, không buộc phía nhận phụ thuộc vào cách phía gửi được triển khai.

Các biên điển hình:

| Biên | Phía ngoài thường có | Phía trong nên nhận | Điều không nên đi xuyên |
| --- | --- | --- | --- |
| HTTP controller → application input | `Request`, headers, query, body, session, principal | Command/query DTO trung lập | Object của Express/Fastify, `Response`, cookie, raw access token |
| Application → domain | Command đã validate, dữ kiện nghiệp vụ | Entity/Value Object, domain policy input | HTTP status, JSON field name, ORM metadata |
| Application → output port | Dữ liệu cần lưu/tra cứu, ý nghĩa thao tác | Hợp đồng do use case sở hữu | `PrismaClient`, `DbConnection`, SQL AST của framework |
| Persistence adapter → application/domain | Row, ORM model, transaction handle | Entity/domain value hoặc read DTO theo port | Lazy-loaded proxy, tracking state, DB exception thô |
| Third-party adapter → application | Vendor DTO, response code, token | Giá trị/kết quả ổn định theo port | `AxiosResponse`, vendor enum, toàn bộ JSON bên thứ ba |
| Application output → presenter | Result/response model trung lập | HTTP/GraphQL/CLI output của từng adapter | Đối tượng SQL/ORM hay internal secret |

**Biên không bắt buộc là biên giữa hai tiến trình.** Use case và adapter có thể cùng chạy trong một ứng dụng, nhưng vẫn phải giữ chiều phụ thuộc mã nguồn đúng.

```mermaid
flowchart LR
  Client["Client HTTP"]
  In["Inbound HTTP adapter"]
  App["Application: input port + use case"]
  Domain["Domain: entity/policy"]
  Out["Outbound adapter"]
  DB[("Database")]

  Client -->|"JSON request"| In
  In -->|"Command DTO"| App
  App -->|"Value Objects / policy facts"| Domain
  App -->|"Output port contract"| Out
  Out -->|"Driver + DB row"| DB
  App -->|"Result DTO"| In
  In -->|"JSON response"| Client
```

Mũi tên trên mô tả **dòng dữ liệu và lời gọi lúc chạy**, không phải đồ thị import của mã nguồn. Ở runtime, application gọi adapter qua port; về **mã nguồn**, adapter import abstraction do phía application sở hữu.

### 2.1. “Truyền qua biên” không đồng nghĩa “serialize qua mạng”

Trong cùng một process, truyền `{ learnerId, courseId }` là lời gọi hàm. Qua HTTP hoặc message broker, phải serialize, version và xác thực dữ liệu. Cả hai đều cần hợp đồng rõ, nhưng **chi phí vận hành và độ tin cậy khác nhau**.

Nhiệm vụ của Clean Architecture là quản lý **chiều phụ thuộc và quyền sở hữu chính sách**, không yêu cầu mọi boundary phải có JSON, queue hoặc DTO class riêng.

## 3. DTO là gì và khác gì Entity, Value Object, ORM Model?

**DTO (Data Transfer Object)** là cấu trúc chuyển dữ liệu qua một ranh giới hoặc giữa hai trách nhiệm. DTO thường chỉ chứa field cần thiết, không gánh toàn bộ hành vi nghiệp vụ và không giữ connection/transaction.

| Loại | Vai trò | Ví dụ | Điểm cần nhớ |
| --- | --- | --- | --- |
| **HTTP Request DTO** | Hợp đồng transport nhận từ client | `{ course_id: string }` | Dữ liệu chưa đáng tin, có version của API |
| **Application Command DTO** | Ý định gọi use case | `{ learnerId, courseId }` | Có thể kết hợp dữ liệu từ principal đã xác thực |
| **Application Result DTO** | Kết quả nghiệp vụ của use case | `{ kind: "created", enrollmentId }` | Không chứa HTTP status hoặc ORM model |
| **Read DTO / Projection** | Dữ liệu hiển thị cần cho truy vấn | `{ courseTitle, status, registeredAtIso }` | Có thể không cần dựng domain aggregate |
| **Domain Entity** | Danh tính, vòng đời, bất biến | `Enrollment.cancel()` | Không phải DTO; có hành vi và quy tắc nghiệp vụ |
| **Value Object** | Giá trị và bất biến thuần | `EnrollmentId`, `Money` | Có thể dùng trong inner layer khi đúng ngữ nghĩa |
| **ORM/Persistence Model** | Mapping, quan hệ và tracking DB | `EnrollmentRow` hoặc Prisma model | Thuộc hạ tầng, không phải API công khai |

Một object có field giống nhau **không có nghĩa cùng hợp đồng**. `course_id` trong JSON, `courseId` trong command và cột `course_id` trong SQL có thể có cùng giá trị hôm nay nhưng do **ba phía khác nhau sở hữu**.

Mục tiêu không phải tạo 5 DTO class bắt buộc cho 5 tầng. Chúng có thể là object literal/readonly type nhỏ và mapping ngay trong adapter. Chỉ tách khi một hợp đồng hoặc một nguyên nhân thay đổi độc lập cần được bảo vệ.

## 4. Quy tắc “chỉ truyền những gì phía nhận cần”

Để xác định dữ liệu đi qua boundary, hãy hỏi:

- **Phía nhận phải ra quyết định nào?** Use case đăng ký cần học viên nào, khóa nào, dữ kiện trạng thái/mức chỗ; không cần user-agent hay đối tượng response.
- **Giá trị lấy từ đâu và có đáng tin không?** `learnerId` lấy từ principal xác thực; `courseId` lấy từ route/body và phải validate.
- **Ai là chủ sở hữu của tên trường và format?** `course_id` là API transport; application có thể dùng `courseId`.
- **Field này có tiết lộ dữ liệu quá mức không?** Query của học viên không cần email, payment token hay ghi chú nội bộ của người khác.
- **Field này có gắn implementation không?** `status: Prisma.Enums.Status` sẽ kéo ORM vào phía trong nếu export trực tiếp.
- **Khi thay API/DB, phải sửa đâu?** Thay field transport không nên sửa use case; thay schema SQL không nên sửa entity.

### 4.1. Ma trận dữ liệu cho một đăng ký

Giả định học viên đã đăng nhập và gửi request:

```http
POST /courses/clean-101/enrollments
Authorization: Bearer <token>
Content-Type: application/json

{}
```

Với contract này, course ID nằm trên route, danh tính học viên đến từ principal. Từng biên chỉ cần:

| Bước | Dữ liệu tối thiểu | Không cần truyền |
| --- | --- | --- |
| HTTP → controller | Route `courseId`, authenticated principal, thông tin request để validate | Database connection, toàn bộ user profile |
| Controller → use case | `learnerId`, `courseId` | Bearer token, cookies, IP, `req`, `res` |
| Use case → domain policy | Trạng thái khóa, thời điểm, chỗ còn, enrollment hiện có | Raw DB row, JSON từ vendor, ORM transaction |
| Use case → write port | ID và dữ liệu ghi cần thiết; yêu cầu ranh giới nhất quán | Entire HTTP request hoặc response JSON |
| Use case → controller | `created/already_registered/unavailable/full` + ID khi cần | Entity có field nội bộ, SQL error, stack trace |
| Query → learner | Mã khóa, tên khóa, trạng thái, thời điểm đăng ký | PII của người khác, giá nội bộ không công bố, token |

Đây là một **mẫu thiết kế**, không có quy tắc cứng rằng mọi use case phải dùng đúng những trường này. Nếu chính sách bổ sung tenant, học phí hoặc hàng chờ, hợp đồng phải thay đổi có chủ đích, không “cắt field” đến mức mất ngữ nghĩa.

### 4.2. Truyền ít dữ liệu có ba lợi ích

1. **Giảm coupling:** use case không biết phần lớn field chỉ xuất hiện vì framework.
2. **Giảm rủi ro:** ít dữ liệu nhạy cảm và ít input có thể bị dùng sai.
3. **Đọc code dễ hơn:** chữ ký `execute({ learnerId, courseId })` diễn đạt ý định rõ hơn `execute(req)`.

Tuy vậy, “ít nhất” không đồng nghĩa bỏ dữ kiện quan trọng. Không thể đánh giá sức chứa với chỉ một `courseId` nếu không có dữ kiện quota nhất quán; các dữ kiện này phải được truy xuất qua port thích hợp.

## 5. Thiết kế sai: để kiểu HTTP/ORM đi vào use case

### 5.1. Anti-pattern: use case nhận nguyên HTTP Request

```ts
// SAI: application phụ thuộc vào Express và transport details.
import type { Request, Response } from "express";
import { PrismaClient } from "@prisma/client";

export class RegisterCourse {
  constructor(private readonly prisma: PrismaClient) {}

  async execute(req: Request, res: Response): Promise<void> {
    const learnerId = req.body.learnerId;
    const courseId = req.params.courseId;

    await this.prisma.enrollment.create({
      data: { learnerId, courseId, status: "ACTIVE" }
    });
    res.status(201).json({ ok: true });
  }
}
```

Các vấn đề:

- Application import Express/Prisma, **vi phạm Dependency Rule**.
- `learnerId` do client tự gửi, có thể giả mạo danh tính.
- Không kiểm tra khóa mở, chỗ còn, đăng ký trùng hay transaction.
- HTTP status và DB API gắn chặt với use case; khó gọi lại từ CLI/queue.
- Dễ trả lỗi driver/stack trace thô hoặc lộ schema.

Nếu tách mỗi đoạn thành ba phương thức `handle()`, `service()`, `repository()` nhưng vẫn truyền nguyên `req` qua cả ba, kiến trúc **chưa thực sự có boundary**.

### 5.2. Anti-pattern: trả toàn bộ ORM entity ra ngoài

```ts
// SAI: field database vô tình trở thành public API.
const enrollment = await prisma.enrollment.findUnique({
  where: { id: enrollmentId },
  include: { learner: true, course: true }
});

return res.json(enrollment);
```

Nếu `learner` chứa email, trạng thái khóa tài khoản, ghi chú hỗ trợ hoặc field nội bộ, JSON response có thể lộ thông tin ngoài nhu cầu. Nếu đổi quan hệ `include` của ORM, API cũng thay đổi theo dù không có quyết định sản phẩm.

**Cách sửa:** đọc các field cần thiết hoặc map sang response DTO có whitelist; kiểm tra người xem có quyền với bản ghi; không để schema DB tự định nghĩa API.

### 5.3. Anti-pattern: output port trả SDK response

```ts
// SAI: abstraction của application phụ thuộc vào SDK ở ngoài.
import type { AxiosResponse } from "axios";

export interface CourseCatalogPort {
  fetchCourse(id: string): Promise<AxiosResponse<VendorCourseDto>>;
}
```

Port như trên ép use case biết `response.data`, status code và vendor DTO. Thay Axios hay nhà cung cấp có thể buộc sửa application.

Một port tốt mô tả **khả năng nghiệp vụ cần**:

```ts
// TỐT: contract do application sở hữu.
export interface CourseAvailability {
  getEnrollmentStatus(courseId: string):
    Promise<"OPEN" | "CLOSED" | "NOT_FOUND">;
}
```

Nếu cần phân biệt lỗi hạ tầng, adapter **throw lỗi chuẩn hóa** (hoặc trả error result riêng đã định nghĩa), không đổi timeout thành `"CLOSED"`. Port phải đủ thông tin để use case xử lý đúng chứ không đơn giản hóa đến mức xóa ngữ nghĩa quan trọng.

## 6. Thiết kế luồng đăng ký khóa học từ trong ra ngoài

Ta dùng một trường hợp tương đối nhỏ nhưng có đủ boundary:

- Học viên `learner-42` đã xác thực.
- Khóa `clean-101` phải xuất bản, đang mở, chưa đến ngày bắt đầu.
- Không được có quá `capacity` enrollment ACTIVE.
- Một học viên đang ACTIVE ở cùng khóa được coi là đã đăng ký, không tạo row thứ hai.
- Các yêu cầu cạnh tranh phải không làm vượt quota.
- HTTP controller không tự thực thi quy tắc nghiệp vụ.

Trong ví dụ này, **course registration state được lưu trong cùng hệ giao dịch**. Nếu khóa nằm ở một service bên ngoài, transaction cục bộ không thể đảm bảo lock nguyên tử giữa hai service; cần thiết kế consistency khác.

### 6.1. Tách Domain Policy khỏi dữ liệu transport

```ts
// src/domain/RegistrationPolicy.ts
export type RegistrationFacts = Readonly<{
  existingActiveEnrollmentId: string | null;
  published: boolean;
  registrationOpen: boolean;
  startsAtEpochMs: number;
  capacity: number;
  activeCount: number;
}>;

export type RegistrationDecision =
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "full" }>
  | Readonly<{ kind: "allowed" }>;

export class RegistrationPolicy {
  assess(
    facts: RegistrationFacts,
    nowEpochMs: number
  ): RegistrationDecision {
    if (facts.existingActiveEnrollmentId !== null) {
      return {
        kind: "already_registered",
        enrollmentId: facts.existingActiveEnrollmentId
      };
    }

    if (!Number.isSafeInteger(nowEpochMs) ||
        !Number.isSafeInteger(facts.startsAtEpochMs) ||
        !Number.isSafeInteger(facts.capacity) ||
        !Number.isSafeInteger(facts.activeCount) ||
        facts.capacity < 0 || facts.activeCount < 0 ||
        facts.activeCount > facts.capacity) {
      throw new Error("INVALID_REGISTRATION_FACTS");
    }

    if (!facts.published || !facts.registrationOpen ||
        nowEpochMs >= facts.startsAtEpochMs) {
      return { kind: "unavailable" };
    }

    if (facts.activeCount >= facts.capacity) {
      return { kind: "full" };
    }

    return { kind: "allowed" };
  }
}
```

`RegistrationFacts` chỉ gồm **dữ kiện chính sách cần**. Không có raw JSON, IP address, Prisma model hay mã HTTP. `startsAtEpochMs` là thời điểm được chuẩn hóa ở nguồn đáng tin cậy. Hệ thống thật cũng cần validate timestamp cấu hình và xử lý dữ liệu sai ngay tại adapter/domain boundary.

Quy tắc kiểm tra đăng ký trùng trước điều kiện khóa đóng là **giả định sản phẩm của ví dụ**: retry cho enrollment đang ACTIVE trả `already_registered`. Nếu sản phẩm ưu tiên ẩn trạng thái khóa hoặc không tiết lộ bản ghi, cần xác nhận lại cách xử lý.

### 6.2. Input DTO là hợp đồng của application

```ts
// src/application/RegisterEnrollment.ts
export type RegisterEnrollmentCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;

export type RegisterEnrollmentResult =
  | Readonly<{ kind: "created"; enrollmentId: string }>
  | Readonly<{ kind: "already_registered"; enrollmentId: string }>
  | Readonly<{ kind: "course_not_found" }>
  | Readonly<{ kind: "unavailable" }>
  | Readonly<{ kind: "full" }>;

export interface RegisterEnrollmentInputPort {
  execute(command: RegisterEnrollmentCommand):
    Promise<RegisterEnrollmentResult>;
}
```

Ở đây **command chứa đúng hai field** có ý nghĩa cho use case. Không truyền thêm `status: "ACTIVE"` do client chỉ định: trạng thái mới được xác lập bởi nghiệp vụ. Không truyền `price` hoặc `capacity` do client đưa vào: chúng phải đến từ nguồn tin cậy.

Nếu nhiều kênh như HTTP, message consumer và CLI cùng gọi use case, mỗi adapter chuyển dữ liệu đầu vào thành **cùng một command trung lập**.

### 6.3. Output port định nghĩa dữ liệu transaction tối thiểu

```ts
// src/application/ports.ts
import type { RegistrationFacts } from "../domain/RegistrationPolicy";

export interface RegistrationSession {
  // Chỉ những facts cần đánh giá policy, không trả Course ORM model.
  getRegistrationFacts(
    learnerId: string,
    courseId: string
  ): Promise<RegistrationFacts | null>;

  createActive(input: Readonly<{
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    registeredAtEpochMs: number;
  }>): Promise<void>;
}

export interface RegistrationTransaction {
  // Bảo vệ sự nhất quán của course quota và các đường ghi liên quan.
  withCourseBoundary<T>(
    courseId: string,
    operation: (session: RegistrationSession) => Promise<T>
  ): Promise<T>;
}

export interface Clock {
  nowEpochMs(): number;
}

export interface EnrollmentIdGenerator {
  generate(): string;
}
```

Ý nghĩa của output port:

- Application chỉ biết **cần đọc dữ kiện nào và ghi kết quả gì**.
- Adapter PostgreSQL/ORM có thể đọc thêm field kỹ thuật để thực hiện query, nhưng **chỉ trả những giá trị mà port cần**.
- Port không truyền connection object, transaction object hay cấu hình driver vào application.
- `withCourseBoundary` phải bảo đảm commit trước khi trả thành công; nếu commit lỗi, Promise reject.

Việc bảo vệ tranh chỗ cuối thuộc **consistency contract** của port. Nếu một hệ thống có thêm hạn mức theo học viên xuyên nhiều khóa, khóa theo course thôi không đủ; phải mở rộng boundary tương ứng.

### 6.4. Use case điều phối nhưng không biết technology

```ts
// src/application/RegisterEnrollment.ts (phần hiện thực)
import { RegistrationPolicy } from "../domain/RegistrationPolicy";
import type {
  Clock,
  EnrollmentIdGenerator,
  RegistrationTransaction
} from "./ports";

export class RegisterEnrollment implements RegisterEnrollmentInputPort {
  constructor(
    private readonly tx: RegistrationTransaction,
    private readonly policy: RegistrationPolicy,
    private readonly clock: Clock,
    private readonly ids: EnrollmentIdGenerator
  ) {}

  async execute(
    command: RegisterEnrollmentCommand
  ): Promise<RegisterEnrollmentResult> {
    if (!command.learnerId.trim() || !command.courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT_COMMAND");
    }

    return this.tx.withCourseBoundary(
      command.courseId,
      async (session): Promise<RegisterEnrollmentResult> => {
        const facts = await session.getRegistrationFacts(
          command.learnerId,
          command.courseId
        );
        if (facts === null) return { kind: "course_not_found" };

        const nowEpochMs = this.clock.nowEpochMs();
        const decision = this.policy.assess(facts, nowEpochMs);

        switch (decision.kind) {
          case "already_registered":
            return decision;
          case "unavailable":
          case "full":
            return decision;
          case "allowed": {
            const id = this.ids.generate();
            await session.createActive({
              enrollmentId: id,
              learnerId: command.learnerId,
              courseId: command.courseId,
              registeredAtEpochMs: nowEpochMs
            });
            return { kind: "created", enrollmentId: id };
          }
        }
      }
    );
  }
}
```

Chữ ký `execute(command)` diễn đạt một mục tiêu nghiệp vụ. Nó không nhận body dạng `any` và không trả `Response` của Express. Các method được split thành đoạn code trong cùng tệp cho dễ đọc; một project thực có thể tổ chức các interface/class thành nhiều tệp.

**Điểm quan trọng về dữ kiện:** `RegistrationFacts` có thể được tải trong transaction và được bảo vệ trước thay đổi đồng thời. Đưa một object nhỏ vào domain policy **không có nghĩa** đã bảo đảm atomicity; tính đúng đắn phụ thuộc implementation của `RegistrationTransaction` và mọi writer liên quan.

## 7. Inbound adapter: từ HTTP request đến command đáng tin

Dữ liệu đi qua biên đầu vào cần qua **hai lớp kiểm tra khác nhau**:

1. **Validation ở transport:** kiểu, format, kích thước, encoding và các field hợp lệ.
2. **Business validation/authorization ở application/domain:** ai có quyền thực hiện, khóa còn nhận không, có đủ chỗ không.

Ví dụ HTTP adapter đơn giản:

```ts
// src/adapters/http/registerRoute.ts
import type { RegisterEnrollmentInputPort } from "../../application/RegisterEnrollment";

type HttpRequest = {
  params: { courseId?: unknown };
  principal?: { subject?: unknown };
};

type HttpResponse = {
  status(code: number): { json(body: unknown): void };
};

function parseNonBlankString(value: unknown, field: string): string {
  if (typeof value !== "string" ||
      value.trim().length === 0 ||
      value.length > 120) {
    throw new Error("INVALID_" + field);
  }
  return value.trim();
}

export function makeRegisterRoute(useCase: RegisterEnrollmentInputPort) {
  return async (req: HttpRequest, res: HttpResponse): Promise<void> => {
    if (!req.principal) {
      res.status(401).json({ error: "UNAUTHENTICATED" });
      return;
    }

    let learnerId: string;
    let courseId: string;

    try {
      learnerId = parseNonBlankString(req.principal.subject, "PRINCIPAL");
      courseId = parseNonBlankString(req.params.courseId, "COURSE_ID");
    } catch {
      res.status(400).json({ error: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({ learnerId, courseId });

      switch (result.kind) {
        case "created":
          res.status(201).json({ enrollment_id: result.enrollmentId });
          return;
        case "already_registered":
          res.status(200).json({
            enrollment_id: result.enrollmentId,
            outcome: result.kind
          });
          return;
        case "course_not_found":
          res.status(404).json({ error: "COURSE_NOT_FOUND" });
          return;
        case "unavailable":
        case "full":
          res.status(409).json({ error: result.kind });
          return;
      }
    } catch {
      // Ví dụ tối giản: không trả raw DB error hay stack trace.
      res.status(500).json({ error: "INTERNAL_ERROR" });
    }
  };
}
```

Đây là code **minh họa cho shape và trách nhiệm**. Middleware cần xác minh token trước khi điền `principal`, và trong thực tế principal thiếu/không hợp lệ cần được xử lý nhất quán (thường là 401 thay vì 400). Lỗi giao dịch có thể được chuyển thành 503/500 tùy chính sách hệ thống; không log token hay dữ liệu nhạy cảm.

**Quan trọng:** `principal.subject` không phải field body do client tự nhập. Nếu yêu cầu đại diện cho tổ chức/tenant, application cũng phải mang tenant scope đáng tin và port phải kiểm tra tương ứng.

### 7.1. Ngăn mass assignment

Ví dụ client gửi thêm:

```json
{
  "course_id": "clean-101",
  "learner_id": "another-user",
  "status": "ACTIVE",
  "is_admin": true,
  "discount_percent": 100
}
```

Không được dùng:

```ts
// SAI: body được spread vào model hoặc command.
await repository.create({ ...req.body });
```

Nếu API cho phép `course_id` trong body, hãy whitelist đúng field:

```ts
const body = parseEnrollmentBody(req.body);
const command = {
  learnerId: authenticatedPrincipal.subject,
  courseId: body.course_id
};
```

Các field `learner_id`, `status`, `is_admin`, `discount_percent` bị **từ chối hoặc bỏ qua theo contract rõ ràng**, không được truyền đến persistence. Việc từ chối unknown fields thường hữu ích để phát hiện client sai contract; cần quy định nhất quán khi hỗ trợ mở rộng/version.

## 8. Dữ liệu domain không phải dữ liệu HTTP

### 8.1. Tạo Value Object ở phía có ngữ nghĩa

`courseId` từ route là chuỗi chưa kiểm tra; domain có thể biểu diễn nó bằng `CourseId` VO:

```ts
// src/domain/CourseId.ts
export class CourseId {
  private constructor(readonly value: string) {
    Object.freeze(this);
  }

  static from(raw: string): CourseId {
    const normalized = raw.trim();
    if (!/^[a-z0-9][a-z0-9-]{1,63}$/.test(normalized)) {
      throw new Error("INVALID_COURSE_ID");
    }
    return new CourseId(normalized);
  }

  equals(other: CourseId): boolean {
    return this.value === other.value;
  }
}
```

Khi use case cần kiểm tra domain ID, có thể gọi `CourseId.from(command.courseId)` rồi dùng value object. Không để HTTP controller tự quyết định mọi bất biến của domain; controller chỉ kiểm tra shape đầu vào, còn domain bảo vệ ngữ nghĩa.

Trong ví dụ use case trước, ta dùng `string` để không làm đoạn code rối. Đây là một lựa chọn **độ hạt của mô hình**, không phủ nhận Value Object. Khi module lớn hơn, đưa `CourseId` vào command/port hoặc tạo trong use case có thể làm hợp đồng mạnh hơn mà vẫn đúng Dependency Rule.

### 8.2. Không dùng ORM entity làm Domain Entity

Đoạn code:

```ts
// SAI nếu domain chính sách phụ thuộc vào ORM metadata.
export class Enrollment extends BaseEntity {
  @Column()
  status!: string;

  @ManyToOne(() => CourseOrmEntity)
  course!: CourseOrmEntity;
}
```

đẩy kiến thức ORM/lazy relations vào domain. Với Clean Architecture minh họa, nên để entity domain độc lập:

```ts
// src/domain/Enrollment.ts
export type EnrollmentStatus = "ACTIVE" | "CANCELLED";

export class Enrollment {
  private constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private currentStatus: EnrollmentStatus
  ) {}

  static createActive(
    id: string,
    learnerId: string,
    courseId: string
  ): Enrollment {
    if (!id.trim() || !learnerId.trim() || !courseId.trim()) {
      throw new Error("INVALID_ENROLLMENT");
    }
    return new Enrollment(id, learnerId, courseId, "ACTIVE");
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  cancel(): void {
    if (this.currentStatus !== "ACTIVE") {
      throw new Error("ENROLLMENT_NOT_ACTIVE");
    }
    this.currentStatus = "CANCELLED";
  }
}
```

Adapter lưu trữ có thể map entity sang row hoặc reconstitute entity từ row bằng factory/domain method phù hợp. Domain không cần biết PK tự tăng, decorator hay driver.

**Không phải cứ DTO có tên “Entity” là domain entity**. Hãy xem nó có định danh/vòng đời/bất biến và có import ORM hay không.

## 9. Outbound adapter: từ port trung lập sang dữ liệu lưu trữ

Application port có phương thức `getRegistrationFacts()`. SQL adapter có thể sử dụng join, subquery, lock và nhiều cột kỹ thuật, nhưng **không trả toàn bộ row lên use case**.

Ví dụ minh họa:

```ts
// src/adapters/postgres/registrationMapper.ts
import type { RegistrationFacts } from "../../domain/RegistrationPolicy";

type RegistrationDbRow = {
  published_flag: boolean;
  registration_open_flag: boolean;
  starts_at_epoch_ms: number;
  max_seats: number;
  active_enrollment_count: number;
  existing_active_enrollment_id: string | null;
  // DB có thể còn nhiều trường kỹ thuật nhưng không đi vào facts.
};

export function toRegistrationFacts(
  row: RegistrationDbRow
): RegistrationFacts {
  if (!Number.isSafeInteger(row.starts_at_epoch_ms) ||
      !Number.isSafeInteger(row.max_seats) ||
      !Number.isSafeInteger(row.active_enrollment_count)) {
    throw new Error("INVALID_PERSISTENCE_DATA");
  }

  return {
    existingActiveEnrollmentId: row.existing_active_enrollment_id,
    published: row.published_flag,
    registrationOpen: row.registration_open_flag,
    startsAtEpochMs: row.starts_at_epoch_ms,
    capacity: row.max_seats,
    activeCount: row.active_enrollment_count
  };
}
```

Ở đây `RegistrationDbRow` là **kiểu nội bộ của adapter**, không được export làm contract của application. `toRegistrationFacts()` là một phép chuyển đổi nhỏ có giá trị: nó tạo ra dữ kiện miền trung lập và là nơi kiểm tra sự không hợp lệ của kiểu dữ liệu từ hạ tầng.

Trong production, `BIGINT` của PostgreSQL có thể được driver trả thành chuỗi; không thể cứ ép sang `number` mà bỏ qua `Number.isSafeInteger`. Timestamp cần được chuẩn hóa theo timezone và kiểm tra rõ unit milliseconds/seconds.

### 9.1. Truy vấn chỉ lấy cột cần thiết

Một SQL read projection minh họa:

```sql
SELECT
  e.id,
  e.course_id,
  c.title AS course_title,
  e.status,
  e.registered_at
FROM enrollments e
JOIN courses c ON c.id = e.course_id
WHERE e.id = $1
  AND e.learner_id = $2;
```

Nó không cần `SELECT *`, không load quan hệ learner và không lấy cột payment/notes nếu read DTO không dùng. **Projection ở DB giúp giảm I/O**; mapping từ một row đã quá rộng trong code chỉ che bớt dữ liệu sau khi đã đọc.

Hãy giữ các quyền truy cập phù hợp với query: `WHERE learner_id = $2` là một lớp bảo vệ ở persistence; use case và inbound adapter vẫn phải xác định principal đã được xác thực.

### 9.2. Cẩn thận với trạng thái ORM và lazy loading

Một ORM model có thể:

- Có property/proxy kích hoạt query khi truy cập.
- Gắn connection/transaction context hoặc tracking state.
- Phụ thuộc cách ORM serialize `Date`, `Decimal`, enum.
- Có quan hệ circular reference hoặc thông tin ngoài phạm vi read DTO.

Truyền nó qua application hoặc đưa vào cache như một DTO bất biến là nguy hiểm. Mapper nên **materialize các giá trị thuần cần thiết** trong adapter và xác định rõ khi nào query được thực hiện.

### 9.3. Nếu port cần Domain Entity thì sao?

Không phải lúc nào cũng cấm đưa entity qua output port. Với write use case cần gọi hành vi domain, một repository port ở application/domain có thể hợp lý khi trả về **domain entity thuần**, được adapter tái tạo từ DB row.

Điều cần tránh là trả **ORM entity của framework** và bắt inner layer biết cách lưu/tracking. Phân biệt **domain object** và **persistence object** dựa trên dependency và trách nhiệm, không chỉ dựa vào tên `Enrollment`.

## 10. Output DTO và Presenter: không phơi bày trạng thái nội bộ

Đầu ra của use case:

```ts
type RegisterEnrollmentResult =
  | { kind: "created"; enrollmentId: string }
  | { kind: "already_registered"; enrollmentId: string }
  | { kind: "course_not_found" }
  | { kind: "unavailable" }
  | { kind: "full" };
```

không có mã HTTP. HTTP presenter có thể ánh xạ:

| Outcome application | API response minh họa | Có thể tiết lộ |
| --- | --- | --- |
| `created` | HTTP 201 + `enrollment_id` | Mã enrollment mới của chính học viên |
| `already_registered` | HTTP 200 + `enrollment_id` | Mã enrollment hiện hữu của chính học viên |
| `course_not_found` | HTTP 404 + error code | Không tiết lộ khóa nội bộ |
| `unavailable` | HTTP 409 + error code | Trạng thái từ chối chung |
| `full` | HTTP 409 + error code | Thông tin khóa đã đủ chỗ, nếu sản phẩm cho phép |
| Exception hạ tầng | HTTP 500/503 chung + correlation ID | Không trả SQL text, stack trace, token hay connection string |

Việc ánh xạ thành 200/201/404/409 là **hợp đồng API minh họa**, không phải quyết định bắt buộc của Clean Architecture. Khi có nhiều giao thức, CLI adapter có thể in message, message consumer có thể ack/nack theo policy riêng, trong khi **result DTO của use case không đổi**.

### 10.1. Bảo vệ thông tin nhạy cảm trên cả đường lỗi

Không chỉ response thành công cần giới hạn field; lỗi cũng có thể lộ:

```json
{
  "error": "SQLSTATE 23505",
  "statement": "INSERT INTO enrollments ...",
  "connection_string": "postgres://...",
  "request_headers": {
    "authorization": "Bearer ..."
  }
}
```

Dữ liệu như trên **không được trả ra client**. Adapter/presenter dùng lỗi ổn định theo contract; hệ thống logging có thể giữ thông tin kỹ thuật cần thiết nhưng phải loại/bảo vệ bí mật và thông tin nhận dạng không cần thiết.

Không in toàn bộ raw request body/response SDK vào log chỉ để debug một trường. **Minimization cũng áp dụng cho logging, tracing, events, cache và queue payload**.

## 11. Read DTO nên được thiết kế theo nhu cầu người xem

Một chức năng `GET /my-enrollments/{id}` cần hiển thị:

- Mã đăng ký.
- Tên khóa học.
- Trạng thái.
- Thời điểm đăng ký.

Không cần tải toàn bộ entity có phương thức `cancel()` hoặc toàn bộ bảng learner.

```ts
// src/application/queries/GetMyEnrollment.ts
export type GetMyEnrollmentQuery = Readonly<{
  viewerLearnerId: string;
  enrollmentId: string;
}>;

export type MyEnrollmentView = Readonly<{
  enrollmentId: string;
  courseTitle: string;
  status: "ACTIVE" | "CANCELLED";
  registeredAtIso: string;
}>;

export interface MyEnrollmentReader {
  findForLearner(
    query: GetMyEnrollmentQuery
  ): Promise<MyEnrollmentView | null>;
}

export class GetMyEnrollment {
  constructor(private readonly reader: MyEnrollmentReader) {}

  async execute(
    query: GetMyEnrollmentQuery
  ): Promise<MyEnrollmentView | null> {
    if (!query.viewerLearnerId.trim() ||
        !query.enrollmentId.trim()) {
      throw new Error("INVALID_QUERY");
    }
    return this.reader.findForLearner(query);
  }
}
```

Read DTO chỉ chứa **bốn trường** cần cho màn hình minh họa. Không có người sở hữu, payment token hay hồ sơ người dùng khác.

**Không được chỉ lọc ở frontend.** Read adapter phải thực hiện authorization scope tin cậy (ví dụ `WHERE enrollment_id = ? AND learner_id = ?`), hoặc một cơ chế đã thiết kế tương đương, để người dùng không thể đọc enrollment của người khác chỉ bằng đoán ID.

### 11.1. Projection có thể bỏ qua entity khi chỉ đọc

Với query chỉ cần hiển thị, read adapter có thể thực hiện SQL projection và tạo `MyEnrollmentView` trực tiếp. Không cần dựng toàn bộ `Enrollment` domain entity rồi mới copy field ra DTO nếu không thực thi bất biến/hành vi domain.

Đây là cách giảm **mapping không cần thiết**, vẫn đúng Clean Architecture khi application sở hữu read port/DTO và adapter thực hiện chi tiết SQL.

### 11.2. Truy vấn danh sách: giới hạn số lượng cũng là giới hạn dữ liệu

Nếu read API trả mọi enrollment của học viên và toàn bộ course details, payload có thể lớn không cần thiết. Thiết kế pagination, filter và fields theo nhu cầu.

Ví dụ:

```ts
export type ListMyEnrollmentsQuery = Readonly<{
  viewerLearnerId: string;
  status?: "ACTIVE" | "CANCELLED";
  limit: number;         // Ví dụ 1..50
  cursor?: string;
}>;

export type Page<T> = Readonly<{
  items: ReadonlyArray<T>;
  nextCursor: string | null;
}>;
```

Cursor cần gắn thứ tự ổn định và validate scope để không thể sử dụng cursor của người khác. `limit` phải bị giới hạn ở application/adapter. Với dữ liệu lớn, chọn cột cần và index phù hợp có thể hiệu quả hơn copy cả entity vào nhiều mapper.

## 12. Adapter bên thứ ba: chống rò vendor DTO

Giả sử nền tảng dùng dịch vụ danh mục khóa học ngoài để kiểm tra trạng thái nhận đăng ký. Response từ vendor có nhiều field:

```json
{
  "course_ref": "clean-101",
  "display_label": "Clean Architecture",
  "registration_phase": "OPEN",
  "vendor_flags": ["featured", "beta"],
  "internal_pricing_rules": {},
  "provider_version": "v8"
}
```

Use case chỉ cần một phần ngữ nghĩa. Port:

```ts
// application/ports/CourseCatalog.ts
export type CourseRegistrationSummary = Readonly<{
  courseId: string;
  enrollmentOpen: boolean;
}>;

export interface CourseCatalog {
  getRegistrationSummary(
    courseId: string
  ): Promise<CourseRegistrationSummary | null>;
}
```

Adapter chuyển dữ liệu cụ thể:

```ts
// adapters/vendor/VendorCourseCatalog.ts
import type {
  CourseCatalog,
  CourseRegistrationSummary
} from "../../application/ports/CourseCatalog";

type VendorCourse = {
  course_ref: string;
  registration_phase: "OPEN" | "CLOSED";
};

type VendorClient = {
  getCourse(courseId: string): Promise<VendorCourse | null>;
};

export class VendorCourseCatalog implements CourseCatalog {
  constructor(private readonly client: VendorClient) {}

  async getRegistrationSummary(
    courseId: string
  ): Promise<CourseRegistrationSummary | null> {
    const vendor = await this.client.getCourse(courseId);
    if (vendor === null) return null;

    if (vendor.course_ref !== courseId) {
      throw new Error("VENDOR_COURSE_ID_MISMATCH");
    }

    return {
      courseId: vendor.course_ref,
      enrollmentOpen: vendor.registration_phase === "OPEN"
    };
  }
}
```

Response thực tế cần runtime validation. Timeout, 429 hoặc 503 là **lỗi truy xuất vendor**, không được giả thành `enrollmentOpen = false`. Nếu trạng thái vendor có enum mới, adapter phải phát hiện/đánh giá thay vì mặc định mọi giá trị không biết là CLOSED một cách âm thầm.

**Anti-corruption layer (ACL)** trong DDD thường làm công việc tương tự: chuyển ngôn ngữ/vendor model sang ngôn ngữ miền nội bộ. Có thể là một adapter hoặc nhóm adapter/mapper; không cần tách thành microservice để có giá trị.

### 12.1. Ranh giới phân tán không bảo đảm transaction cục bộ

Không có phép mapping nào biến HTTP vendor call thành một DB read được khóa cùng transaction. Nếu trạng thái course được lấy từ dịch vụ ngoài nhưng enrollment lưu trong DB nội bộ, chính sách nhất quán khi vendor đổi trạng thái cần được thiết kế: snapshot/version, reservation, saga hoặc quyết định thực thi phía sở hữu dữ liệu.

**DTO tối thiểu giúp giảm coupling, không tự giải quyết distributed consistency.**

## 13. Chiều phụ thuộc mã nguồn: ai được import ai?

Một cấu trúc TypeScript minh họa:

```text
src/
├── domain/
│   ├── Enrollment.ts
│   ├── CourseId.ts
│   └── RegistrationPolicy.ts
├── application/
│   ├── RegisterEnrollment.ts
│   ├── ports.ts
│   └── queries/GetMyEnrollment.ts
├── adapters/
│   ├── http/registerRoute.ts
│   ├── postgres/RegistrationTransactionAdapter.ts
│   ├── postgres/registrationMapper.ts
│   └── vendor/VendorCourseCatalog.ts
└── bootstrap/main.ts
```

Đồ thị đúng chiều:

```mermaid
flowchart TB
    Domain["Domain: Enrollment, CourseId, RegistrationPolicy"]
    App["Application: commands, queries, input/output ports"]
    Http["Inbound HTTP adapter"]
    Pg["PostgreSQL adapter"]
    Vendor["Vendor SDK adapter"]
    Root["Composition root"]

    App -->|"import"| Domain
    Http -->|"import"| App
    Pg -->|"import"| App
    Pg -->|"import"| Domain
    Vendor -->|"import"| App
    Root -->|"wiring"| App
    Root -->|"wiring"| Http
    Root -->|"wiring"| Pg
    Root -->|"wiring"| Vendor
```

Không có cạnh `App → Pg`, `App → Http` hoặc `Domain → Vendor`. Use case có thể gọi adapter ở runtime qua một object được inject nhưng **không import implementation**.

### 13.1. Composition root là nơi chứa kiến thức công nghệ

```ts
// bootstrap/main.ts — pseudocode wiring
const tx: RegistrationTransaction =
  new PostgresRegistrationTransaction(pgPool);

const registration: RegisterEnrollmentInputPort =
  new RegisterEnrollment(
    tx,
    new RegistrationPolicy(),
    new SystemClock(),
    new UuidEnrollmentIdGenerator()
  );

httpServer.post(
  "/courses/:courseId/enrollments",
  makeRegisterRoute(registration)
);
```

Trong snippet, `pgPool`, `httpServer`, `PostgresRegistrationTransaction`, `SystemClock` và ID generator là các instance/implementation cần khởi tạo trong bootstrap thực tế. Chúng không phải dependency mà domain/use case phải biết.

Nếu thay Express bằng Fastify hoặc PostgreSQL bằng một implementation khác mà port giữ cùng ngữ nghĩa, phần lớn thay đổi nằm ở adapter và bootstrap. Đây là **phép thử thực tiễn** cho boundary data tốt.

## 14. Truyền dữ liệu tối thiểu không đồng nghĩa DTO nào cũng chỉ có primitive

Clean Architecture thường khuyên dữ liệu vượt các ranh giới ngoài vào core nên là cấu trúc đơn giản; nhưng “đơn giản” cần hiểu là **không kéo theo dependency và hành vi công nghệ bên ngoài**.

Các kiểu có thể phù hợp tùy biên:

- **Primitive/readonly DTO:** `string`, `number`, `boolean`, mảng/record hữu hạn có ý nghĩa.
- **Value Object của domain:** `CourseId`, `Money` nếu hợp đồng/application cần và không phụ thuộc công nghệ.
- **Domain entity thuần:** một repository port có thể trả entity nếu use case cần gọi hành vi của nó.
- **Result union:** các trạng thái nghiệp vụ được đặt tên rõ ràng.
- **Read projection:** trả vừa đủ field hiển thị, tránh load entity khi không cần.

Không phù hợp khi kéo vào inner boundary:

- HTTP `Request/Response`, GraphQL framework context, HTTP status code.
- ORM tracked entity, `PrismaClient`, `EntityManager`, `DbConnection`.
- SDK response có `headers`, `retryCount`, `rawRequest` và vendor error.
- File handle/stream ngoài phạm vi hợp đồng, network socket hoặc transaction context.
- Object `any`/`unknown` không được decode tại nơi nhận mà bị đẩy sâu vào domain.

### 14.1. Khi cần stream hoặc dữ liệu lớn

Nếu use case xuất báo cáo hàng triệu enrollment, truyền một mảng object khổng lồ qua nhiều mapper có thể quá tốn bộ nhớ. Port có thể cung cấp **iterator/stream abstraction trung lập** hoặc một read projection phân trang; adapter chịu trách nhiệm kết nối DB/CSV cụ thể.

Cần cân nhắc đóng tài nguyên, cancellation, backpressure và timeout. Đừng đưa trực tiếp `pg.Cursor` hoặc `Express.Response` vào domain chỉ để tránh một lần copy. Sự tối ưu phải giữ trách nhiệm và lifetime của tài nguyên rõ ràng.

## 15. Chuyển đổi định dạng có ngữ nghĩa: thời gian, tiền, null, enum

Một mapper tốt không chỉ đổi tên field. Nó phải bảo toàn **đơn vị, ý nghĩa và phạm vi hợp lệ**.

### 15.1. Thời gian

| Biên | Biểu diễn minh họa | Điểm cần kiểm tra |
| --- | --- | --- |
| HTTP | ISO 8601 có timezone | Có timezone? Ngày không hợp lệ? |
| Application/domain | Epoch milliseconds hoặc `Instant` VO | So sánh cùng đơn vị, không phụ thuộc timezone máy |
| SQL | `timestamptz` | Driver trả `Date` hay chuỗi? |
| Output | UTC ISO string | Định dạng công khai ổn định |

Đừng so sánh `"2026-12-10"` với một timestamp theo timezone ngầm định rồi giả định ý nghĩa đúng. Với quy tắc “đăng ký trước giờ bắt đầu”, định nghĩa mốc thời gian và điều kiện biên là một phần của domain.

### 15.2. Tiền tệ

| Biên | Biểu diễn minh họa | Nguy cơ |
| --- | --- | --- |
| HTTP | `price_minor_units`, `currency` | Client tự đặt giá/discount |
| Domain | `Money(amountMinorUnits, currency)` | Sai đơn vị hoặc cộng khác currency |
| SQL | `BIGINT`, `currency_code` | Mất chính xác khi ép > MAX_SAFE_INTEGER |
| Output | Số tiền và đơn vị theo API contract | Trình bày nhầm VND, USD, cent |

Với amount lớn hoặc có phần lẻ, dùng `bigint` hay decimal library với chính sách serialize riêng. Không truyền object `Decimal` đặc thù ORM xuyên mọi tầng chỉ để tiện tính giá.

### 15.3. Null, optional và enum

- Phân biệt **không tồn tại**, **chưa biết**, **đang chờ**, **không được phép xem**.
- `null` có thể là hợp đồng rõ nghĩa; `undefined` có thể biểu thị field không được gửi ở transport. Đừng gộp tất cả vào một giá trị thiếu mà không xét nghiệp vụ.
- Enum database/SDK có thể mở rộng; adapter cần cơ chế xử lý giá trị mới, không ép cast sang union rồi bỏ qua validation.
- Nếu API dùng `PATCH`, phân biệt “field không có” với “field có giá trị null để xóa” là bắt buộc để tránh cập nhật sai.

Ví dụ type union:

```ts
type CourseLookup =
  | { kind: "found"; courseId: string }
  | { kind: "not_found" }
  | { kind: "forbidden" };
```

Giúp làm rõ các outcome có ý nghĩa thay vì trả object SDK kèm `statusCode` và `data?: any` để use case tự đoán.

## 16. Đặt mapper ở đâu, bao nhiêu mapper là đủ?

Một thiết kế gọn:

```text
HTTP JSON
  → (validate/parse tại HTTP adapter)
  → Application Command
  → (tạo VO / domain policy nếu cần)
  → Domain facts / Entity
  → (mapping tại persistence adapter)
  → DB row
  → (mapping tại persistence/read adapter)
  → Application Result hoặc Read DTO
  → (presenter trong HTTP adapter)
  → JSON response
```

**Không phải mỗi mũi tên cần một class mapper riêng.** Nếu chỉ cần một hai dòng rõ nghĩa, có thể viết ngay trong controller hoặc adapter.

Thêm mapper riêng khi:

- Format phức tạp và được dùng ở nhiều thao tác cùng ownership.
- Cần xử lý quy tắc chuyển đổi tiền/ngày/enum/nullable cẩn thận.
- Có nhiều phiên bản public API hoặc vendor schemas.
- Có test hợp đồng quan trọng cho quá trình chuyển đổi.
- Một adapter sẽ đổi độc lập với application/domain, cần điểm thay thế rõ ràng.

Không nên thêm mapper riêng khi:

- Chỉ copy object cùng field qua ba lớp liên tục.
- Không có owner hay nguyên nhân thay đổi độc lập.
- Phép mapping làm domain import schema SQL để tái sử dụng.
- Tạo `RequestDTO → InputDTO → DomainDTO → BusinessDTO` không có ý nghĩa gì ngoài đổi tên.

### 16.1. Đánh giá bằng chi phí thay đổi

Giả sử API chuyển `course_id` thành `courseCode`. Với boundary tốt, chỉ inbound adapter và API contract test cần đổi; use case vẫn nhận `courseId`. Nếu đổi tên cột SQL `course_id` thành `course_ref`, chỉ mapper/query adapter và integration test cần cập nhật.

Khi một thay đổi kỹ thuật đơn giản buộc sửa domain policy, dấu hiệu đó cho thấy **chi tiết ngoài đã thâm nhập boundary**.

### 16.2. Không biến “tối thiểu” thành thiếu dữ liệu nghiệp vụ

Một port `CourseAvailability.isOpen(id): boolean` có vẻ tối thiểu nhưng có thể quá nghèo nếu use case cần phân biệt:

- Khóa không tồn tại.
- Khóa chưa xuất bản.
- Khóa đã đóng.
- Khóa bắt đầu trong tương lai nhưng hiện chưa mở.
- Lỗi mạng/timeout.

Nếu các trạng thái đó có **đường xử lý khác nhau**, port phải có đủ ngữ nghĩa. Đừng giảm số field bằng cách **gộp mất ý nghĩa**.

## 17. Versioning boundary và tương thích thay đổi

### 17.1. Public API có thể tiến hóa độc lập với use case

Giả sử API v1 nhận:

```json
{ "course_id": "clean-101" }
```

API v2 nhận:

```json
{ "courseCode": "clean-101", "source": "mobile" }
```

Hai adapter v1/v2 có thể cùng map về:

```ts
type RegisterEnrollmentCommand = Readonly<{
  learnerId: string;
  courseId: string;
}>;
```

Nếu `source` chỉ phục vụ analytics của giao diện, không nên mặc định đưa nó vào domain command. Nó có thể được ghi ở ranh giới quan sát phù hợp, có cân nhắc quyền riêng tư. Nếu `source` thực sự quyết định chính sách ưu đãi, lúc đó cần xác nhận nghiệp vụ và đưa dữ kiện đã được tin cậy vào application.

### 17.2. Tương thích schema và dữ liệu cũ

Thêm field không bắt buộc vào response có thể được client dung nạp nhưng cần hợp đồng version; đổi tên hoặc đổi ý nghĩa field thường gây breaking change. Đối với events và queue payload, còn có producer/consumer chạy khác phiên bản. Phải xác định:

- Trường nào bắt buộc, mặc định hợp lệ là gì?
- Có thể nhận enum/field không biết hay không?
- Khi đổi schema DB, mapper tương thích cả hai dạng trong migration được không?
- Có replay được sự kiện cũ sang read model mới?
- Dữ liệu thuộc owner/tenant nào và có quyền gửi qua boundary hay không?

**Hợp đồng ổn định là lợi ích chính** của việc không xuất raw ORM/vendor DTO ra bên ngoài: thay đổi tầng ngoài không đồng nghĩa buộc client/use case cập nhật theo.

## 18. Kiểm thử boundary data ở nhiều mức

### 18.1. Unit test use case với fake port

```ts
// Giả sử đã import RegistrationPolicy, RegisterEnrollment
// và các kiểu port từ những ví dụ ở trên.
const saved: Array<{
  enrollmentId: string;
  learnerId: string;
  courseId: string;
}> = [];

const fakeSession: RegistrationSession = {
  getRegistrationFacts: async () => ({
    existingActiveEnrollmentId: null,
    published: true,
    registrationOpen: true,
    startsAtEpochMs: 200,
    capacity: 2,
    activeCount: 1
  }),
  createActive: async (entry) => { saved.push(entry); }
};

const fakeTx: RegistrationTransaction = {
  withCourseBoundary: async (_courseId, work) => work(fakeSession)
};

const useCase = new RegisterEnrollment(
  fakeTx,
  new RegistrationPolicy(),
  { nowEpochMs: () => 100 },
  { generate: () => "enr-100" }
);

const result = await useCase.execute({
  learnerId: "learner-42",
  courseId: "clean-101"
});

console.assert(result.kind === "created");
console.assert(saved.length === 1);
console.assert(saved[0].learnerId === "learner-42");
```

Test không cần HTTP server hay ORM vì use case chỉ nhận **DTO và port trung lập**. Bổ sung test khóa đóng, full, đã đăng ký, commit error. **Fake không chứng minh tính nguyên tử dưới cạnh tranh**; cần integration test DB thật cho quota.

### 18.2. Test controller không tin input giả mạo

Một số tình huống cần kiểm tra:

| Tình huống | Kỳ vọng |
| --- | --- |
| Không có principal đã xác thực | Trả 401, không gọi use case |
| Route `courseId` thiếu/sai kiểu | Trả lỗi input, không gọi use case |
| Client gửi `learner_id` của người khác | Không dùng giá trị đó; command luôn lấy principal |
| Client gửi `status: ACTIVE` | Không thể tự chọn trạng thái qua mass assignment |
| Use case trả `created` | Response chỉ có ID cần thiết, không leak domain entity |
| Adapter ném lỗi SQL | Không trả SQL text, stack trace hay connection string |

Để thực thi test, có thể viết fake `RegisterEnrollmentInputPort` ghi lại command và assert chính xác **các field** được gửi; kiểm tra response chỉ có whitelist keys. Nếu ở bước thiết kế dùng body thay route, parser phải xử lý unknown fields theo quy ước API.

### 18.3. Contract test persistence mapping

- SQL row có timestamp kiểu driver trả phải được chuẩn hóa đúng đơn vị.
- Nếu `capacity` hoặc `activeCount` âm/không nguyên → báo lỗi dữ liệu, không coi khóa đã đầy.
- Adapter chỉ đưa các field theo port, không trả ORM proxy hoặc transaction handle.
- Khi có hai request cùng tranh chỗ cuối, DB giữ bất biến `activeCount ≤ capacity`.
- Khi commit lỗi, port không trả thành công.
- Query theo ID luôn ràng buộc owner/tenant scope.

### 18.4. Kiểm tra kiến trúc bằng quy tắc import

```text
domain/**          không import application/**, adapters/**,
                   express, fastify, prisma, pg, vendor SDK
application/**     import domain/** và port của chính nó;
                   không import adapters/**, HTTP/SQL/ORM framework
adapters/**        import application ports và domain types khi cần
bootstrap/**       import concrete implementation để wiring
```

Có thể dùng lint/import rules và dependency graph trong CI. `import type` trong TypeScript vẫn là **phụ thuộc mã nguồn** dù bị xóa khỏi runtime JavaScript. Chú ý cả alias, barrel re-export và generated ORM types.

### 18.5. Kiểm tra dữ liệu thật sự không bị lộ

Test snapshot của public JSON không đủ nếu dữ liệu có thể rò ở các kênh khác. Xem xét:

- HTTP response của cả thành công và lỗi.
- Structured logs/traces, request capture và telemetry attributes.
- Event/message payload, cache entries.
- CSV export, analytics, audit report.
- Lỗi từ SDK được format vào message.
- Debug endpoint và đối tượng được serialize mặc định.

Chỉ ghi nhận các trường **phù hợp mục đích và quyền truy cập**; giảm giữ bí mật trong bộ nhớ/log khi không cần thiết.

## 19. Những nhầm lẫn và anti-pattern thường gặp

| Nhận định/thiết kế | Tại sao sai hoặc rủi ro | Phương án tốt hơn |
| --- | --- | --- |
| “Có DTO class thì chắc chắn Clean Architecture.” | DTO có thể import ORM/HTTP hoặc chứa toàn bộ dữ liệu thừa. | Kiểm tra ownership, field và chiều phụ thuộc. |
| Use case nhận `Express.Request`. | Framework lọt vào application. | Map thành command/query DTO trung lập. |
| Use case trả `Prisma.EnrollmentGetPayload`. | DB schema, quan hệ và tracking state lọt ra ngoài. | Trả result/read DTO hoặc domain entity thuần theo port. |
| Dùng `req.body` để ghi thẳng vào row. | Mass assignment, spoofing identity, client tự chọn trạng thái. | Whitelist fields, identity từ principal, policy quyết định state. |
| Trả toàn bộ row vì “frontend sẽ chọn field”. | Rò dữ liệu và coupling theo schema. | Projection/presenter chỉ trả những field được phép. |
| Port dùng `AxiosResponse<VendorDto>`. | Application bị khóa với SDK và vendor schema. | Adapter map sang kiểu nghiệp vụ trung lập. |
| Chỉ kiểm tra DTO bằng TypeScript interface. | TypeScript types bị xóa ở runtime; JSON vẫn có thể sai. | Runtime parser/validator tại boundary ngoài. |
| Mapper biến lỗi vendor timeout thành `false`. | Nghiệp vụ hiểu sai “đóng” thay vì “không xác định”. | Tách lỗi kỹ thuật và kết quả nghiệp vụ. |
| Tạo 5 mapper copy cùng field không có ý nghĩa. | Chi phí đổi field tăng, khó đọc. | Giữ mapping nhỏ tại adapter; chỉ tách khi có lý do. |
| Đọc `SELECT *` rồi map bỏ 90% field. | DB/I/O vẫn tải dữ liệu thừa. | Query projection chọn đúng cột cần thiết. |
| Dùng read model eventual để quyết định quota ghi. | Dữ liệu có thể trễ và race. | Write-side consistency boundary với nguồn tin cậy. |
| Truyền ORM transaction handle vào domain service. | Lớp trong phụ thuộc hạ tầng. | Application-owned UoW/session abstraction. |
| Dữ liệu “đơn giản” nên không cần phân quyền. | DTO ít field vẫn có thể chứa thông tin riêng tư. | Scope quyền theo resource, tenant và principal. |
| Mọi DTO phải có interface và mapper riêng. | Overengineering, không thêm trách nhiệm mới. | Tối giản theo nguyên nhân thay đổi thực. |

## 20. Bài tập thực hành

### Bài 1 — Rút gọn command

HTTP request của một endpoint có 18 trường: `headers`, `cookies`, `remoteIp`, `userAgent`, `requestId`, `learnerId`, `courseId`, `status`, `discount`, `createdAt` và các metadata khác. Hãy thiết kế command tối thiểu cho use case đăng ký khóa học. Nêu field nào lấy từ principal, field nào lấy từ input và field nào do domain/adapter tự quyết định.

### Bài 2 — Sửa phụ thuộc sai chiều

Một `RegisterEnrollment` use case đang import `PrismaClient` và trả `Promise<Prisma.Enrollment>`. Hãy đề xuất input port, output port, result union và mapper. Vẽ đồ thị import trước/sau khi sửa.

### Bài 3 — Ngăn rò dữ liệu trên read API

Bảng `enrollments` có `learner_email`, `payment_token`, `internal_notes`, `course_title`, `status` và `registered_at`. Màn hình của học viên chỉ cần tên khóa, trạng thái và ngày đăng ký. Viết read DTO và SQL projection trả đúng dữ liệu; nêu điều kiện WHERE theo người được xác thực.

### Bài 4 — Phân biệt validation transport và business

Một client gửi `course_id: 42` thay vì chuỗi; client khác gửi khóa đúng format nhưng đã đóng. Ở hai tình huống, lớp nào nên từ chối? Kết quả nào là lỗi input, kết quả nào là business rejection? Vì sao domain không nên trả mã HTTP 400/409?

### Bài 5 — Kiểm thử mapper timestamp

SQL driver trả `starts_at` là `Date`, JSON response dùng ISO UTC string, use case dùng epoch milliseconds. Hãy mô tả mapper/validator qua ba biên, viết test với một timestamp có timezone offset và giải thích lỗi nếu dùng seconds thay vì milliseconds.

### Bài 6 — Tối thiểu nhưng không mất ngữ nghĩa

Port `isCourseOpen(id): boolean` đang trả `false` cho cả khóa đóng, khóa không tồn tại và vendor timeout. Hãy thiết kế lại result hoặc error contract để use case xử lý đúng mà không import HTTP/SDK response.

### Bài 7 — Thiết kế khi API v2 thay tên field

V1 nhận `course_id`, v2 nhận `courseCode`. Hãy chỉ ra tệp/hợp đồng nào cần đổi, tệp nào nên giữ nguyên và khi nào cần có hai adapter cùng tồn tại. Nếu v2 bổ sung `source`, nêu câu hỏi phải đặt ra trước khi chuyển field đó vào domain command.

### Bài 8 — Tính nguyên tử không nằm trong DTO

Hai học viên cùng gửi command hợp lệ vào chỗ cuối. Dù command chỉ có `learnerId` và `courseId`, điều gì còn cần có trong output port và adapter để không vượt capacity? Đề xuất integration test với DB thật.

### Câu hỏi tự kiểm tra

1. **DTO có đồng nghĩa với domain entity không?** Không; DTO chuyển dữ liệu, entity có identity/vòng đời/bất biến.
2. **Có bắt buộc mỗi tầng một class DTO riêng?** Không; tách khi cần bảo vệ hợp đồng hoặc ngữ nghĩa độc lập.
3. **Use case có thể nhận HTTP Request trực tiếp không?** Tránh; đây là coupling với framework phía ngoài.
4. **Có thể dùng Domain Value Object qua application port không?** Có khi nó thuộc inner layer và phù hợp hợp đồng.
5. **Trả nguyên ORM model qua API có rủi ro gì?** Leak field, coupling schema, lazy loading/serialization và security.
6. **Chuyển input thành type TypeScript đã đủ validate JSON?** Không; cần runtime parser/validator.
7. **Field nào xác định chủ sở hữu enrollment?** Giá trị từ principal đã xác thực, không từ body do client tùy ý sửa.
8. **Port chỉ trả boolean có luôn “tối thiểu và tốt” không?** Không nếu làm mất ngữ nghĩa kết quả/lỗi cần thiết.
9. **Mapping sang DTO thuần có tự đảm bảo concurrency không?** Không; cần consistency contract và DB integration test.
10. **Nếu SQL schema đổi, use case có nhất thiết phải đổi không?** Không, nếu port/adapter che được khác biệt và ý nghĩa nghiệp vụ không đổi.

## 21. Checklist khi review boundary data

- **Mục tiêu use case rõ?** Command/query truyền đúng dữ kiện cần cho quyết định.
- **Nguồn dữ liệu đáng tin?** Identity, tenant, price, privilege không do client tùy ý quyết định.
- **Kiểu ở phía trong trung lập?** Không `HttpRequest`, `PrismaClient`, DB row, SDK response hoặc exception cụ thể.
- **Hợp đồng đủ ngữ nghĩa?** Không gộp lỗi mạng thành “khóa đóng”, không bỏ mất trạng thái cần phân biệt.
- **Transport validation và business validation tách đúng?** JSON shape ở adapter; invariant/policy ở domain/use case.
- **Output được whitelist?** Không trả toàn bộ ORM entity hay payload bên thứ ba.
- **Có bảo vệ quyền?** Query lọc owner/tenant; response/log/event không tiết lộ dữ liệu vượt nhu cầu.
- **Mapping nằm đúng phía?** JSON/HTTP ở controller/presenter; DB row/SDK ở outbound adapter.
- **Conversion đúng đơn vị?** Ngày giờ, tiền, enum, null/optional đã có contract.
- **Transaction được thực thi?** Port đủ nghĩa và adapter bảo vệ cạnh tranh; DTO nhỏ không thay cho atomicity.
- **Không overengineering?** Mỗi mapper/DTO thêm vào đều có lý do độc lập.
- **Kiểm thử đầy đủ?** Unit use case, contract mapping, API security/privacy, concurrency integration, dependency import tests.
- **Thay đổi công nghệ có bị lan vào core không?** Thử thay transport/ORM/schema để xem phần nào phải sửa.

**Kết luận:** Dữ liệu qua boundary trong Clean Architecture nên là **hợp đồng vừa đủ, có ý nghĩa nghiệp vụ và không phụ thuộc công nghệ phía ngoài**. Controller chuyển request chưa đáng tin thành command; use case nhận dữ liệu cần thiết và phối hợp domain policy; output port mô tả khả năng dữ liệu/giao dịch; adapter chuyển đổi SQL/SDK; presenter công bố đúng phần kết quả cần cho người dùng. Làm vậy giúp giảm coupling, hạn chế rò dữ liệu và bảo vệ **Dependency Rule** mà không cần nhân bản DTO hoặc lớp mapper vô ích.
