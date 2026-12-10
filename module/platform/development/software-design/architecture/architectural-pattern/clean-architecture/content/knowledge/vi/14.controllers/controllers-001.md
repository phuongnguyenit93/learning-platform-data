# Tiếp nhận yêu cầu và chuyển dữ liệu giao thức thành input của use case

## 1. Vai trò của Controller trong Clean Architecture

Một yêu cầu đăng ký khóa học có thể đi vào hệ thống qua HTTP, hàng đợi thông điệp, dòng lệnh hoặc một tác vụ theo lịch. Mỗi kênh có cách biểu diễn dữ liệu riêng: HTTP có URL, header, body và mã trạng thái; dòng lệnh có tham số và mã thoát; hàng đợi có message envelope và cơ chế xác nhận. Tuy vậy, **quy tắc ai được đăng ký khóa học nào** không nên phụ thuộc vào kênh đã tiếp nhận yêu cầu.

Trong Clean Architecture, **Controller là một inbound adapter** thuộc lớp Interface Adapters. Nó tiếp nhận dữ liệu từ giao thức bên ngoài, chuyển dữ liệu đó thành một **input model do phía Application sở hữu**, rồi gọi **input port** của use case. Controller không phải nơi cài đặt chính sách nghiệp vụ hay truy vấn cơ sở dữ liệu.

Ví dụ, khi học viên gửi một HTTP POST để đăng ký khóa học:

1. Web framework nhận request và kích hoạt route.
2. Cơ chế xác thực xác minh phiên/token và tạo ngữ cảnh danh tính đáng tin cậy.
3. Controller đọc courseId từ route, studyNote từ body và idempotency key từ header.
4. Controller kiểm tra hình dạng dữ liệu, chuẩn hóa theo hợp đồng API và dựng EnrollLearnerInput.
5. Controller gọi EnrollLearner.execute(input) thông qua input port.
6. Controller hoặc presenter chuyển EnrollLearnerOutput thành response phù hợp với HTTP.

Quy trình ứng dụng và Domain không cần biết các trường ấy từng nằm trong req.params, req.body hay req.headers.

**Sau bài học, người đọc có thể:**

- Phân biệt nhiệm vụ của Controller, authentication middleware, Use Case, Entity, Presenter và repository adapter.
- Xây dựng mapping tường minh từ HTTP path, query, header, body và danh tính đã xác minh sang input model thuần.
- Kiểm tra dữ liệu không đáng tin ở runtime, hạn chế overposting và không lấy vai trò/quyền từ payload do client tự khai.
- Giữ controller mỏng nhưng đủ trách nhiệm, tránh biến use case thành đối tượng phụ thuộc Express/NestJS.
- Viết unit/adapter tests để chứng minh mapping, lỗi giao thức và hướng phụ thuộc.

## 2. Ranh giới giữa Controller và Use Case

### 2.1. Đặt đúng trách nhiệm

| Việc cần thực hiện | Thành phần chịu trách nhiệm chính | Giải thích |
| --- | --- | --- |
| Định tuyến POST /courses/:courseId/enrollments | Router / framework | Quyết định endpoint nào kích hoạt controller |
| Parse JSON, giới hạn kích thước request | Middleware / HTTP framework | Quan tâm giao thức và bảo vệ tài nguyên |
| Xác thực chữ ký token hoặc session | Authentication boundary / middleware | Không được tin token chưa xác minh |
| Đọc và kiểm tra courseId trong URL | Controller | Chuyển dữ liệu giao thức thành định danh có định dạng hợp lệ |
| Kiểm tra schema của studyNote | Controller / input mapper | Ngăn payload thừa, sai kiểu hoặc quá kích thước |
| Lấy learnerId và tenantId đã xác minh | Controller từ ngữ cảnh tin cậy | Không nhận danh tính này từ request body |
| Quyết định học viên có quyền ghi danh không | Use Case / policy thích hợp | Quy tắc truy cập và chính sách ứng dụng |
| Quyết định khóa học còn mở đăng ký không | Domain Entity / policy | Invariant nghiệp vụ không phụ thuộc HTTP |
| Kiểm tra tenant và đọc khóa học | Use Case qua port; adapter hiện thực query | Bảo vệ ranh giới truy cập dữ liệu |
| Tạo bản ghi duy nhất | Repository port + persistence adapter | Hợp đồng ứng dụng, transaction và unique constraint |
| Chọn HTTP 201/200/404/409 | HTTP presenter / error mapper | Chi tiết biểu diễn kết quả theo giao thức |
| Khởi tạo Express, database adapter, Use Case | Composition root | Quản lý implementation và vòng đời tài nguyên |

Không nên cực đoan rằng controller chỉ được có một dòng gọi Use Case. Controller vẫn cần xử lý những thứ **thuộc hợp đồng HTTP**: kiểm tra route param, body, header, content type, hình dạng dữ liệu, ngữ cảnh xác thực và ánh xạ response. Điểm cần bảo vệ là controller **không sở hữu** công thức hay bất biến miền.

### 2.2. Sơ đồ phụ thuộc mã nguồn

Trong sơ đồ dưới, mũi tên **A → B** biểu diễn **mã nguồn A phụ thuộc vào B**, không phải thứ tự lời gọi khi ứng dụng chạy.

~~~mermaid
flowchart TB
  subgraph OUTER["Interface Adapters / Frameworks"]
    ROUTE["Express Router"]
    CONTROLLER["Enroll HTTP Controller"]
    PRESENTER["HTTP Response Mapper"]
    DB["Database Adapter"]
    ROOT["Composition Root"]
  end
  subgraph APPLICATION["Application"]
    INPUT["EnrollLearner Input Port"]
    UC["EnrollLearner Use Case"]
    PORTS["CourseReader / EnrollmentWriter Ports"]
  end
  subgraph DOMAIN["Domain"]
    COURSE["Course Entity"]
    NOTE["EnrollmentNote Policy"]
  end
  ROUTE --> CONTROLLER
  CONTROLLER --> INPUT
  CONTROLLER --> PRESENTER
  UC --> INPUT
  UC --> PORTS
  UC --> COURSE
  UC --> NOTE
  DB --> PORTS
  DB --> COURSE
  ROOT --> ROUTE
  ROOT --> CONTROLLER
  ROOT --> UC
  ROOT --> DB
~~~

**Dependency Rule:** Controller có thể import input port ở Application, nhưng Application không import Controller, Express Request hay HTTP Response. Persistence adapter biết các port phía trong; Use Case không import Prisma Client. Composition root đứng ở lớp ngoài, nối các implementation và quản lý vòng đời kỹ thuật.

Khi Controller gọi input port, đối tượng thực hiện có thể là Use Case concrete đã được inject từ composition root. **Hướng gọi lúc chạy** không làm đảo **hướng phụ thuộc mã nguồn**.

## 3. Những nguồn dữ liệu HTTP cần phân biệt

Một request có thể chứa cùng một ý nghĩa ở nhiều vị trí khác nhau; API cần xác định **một nguồn có thẩm quyền** cho từng trường.

| Vị trí | Ví dụ | Nội dung phù hợp | Mức độ tin cậy |
| --- | --- | --- | --- |
| URL path | /courses/COURSE_ID/enrollments | Đối tượng hoặc resource đang được thao tác | Client kiểm soát, phải validate và authorize |
| Query string | ?includeDetails=true | Lọc, phân trang, hiển thị, tùy chọn truy vấn | Client kiểm soát |
| Request body | { "studyNote": "..." } | Dữ liệu được phép nhập cho thao tác | Client kiểm soát; phải validate runtime |
| Header | Idempotency-Key: enroll-key-12345 | Metadata giao thức, chống lặp request theo contract | Client kiểm soát; không phải bằng chứng danh tính |
| Cookie / Authorization | Cookie hoặc Bearer token | Chứng chỉ dùng để xác thực | Chỉ đáng tin sau khi server xác minh |
| Verified auth context | learnerId, tenantId | Danh tính và phạm vi do auth boundary đã xác minh | Tin cậy trong phạm vi hợp đồng xác thực |
| Server-derived data | Thời gian server, record hiện tại | Dữ liệu do backend xác định | Phụ thuộc nguồn dữ liệu và chính sách nhất quán |

Ví dụ client gửi learnerId = "admin" hoặc tenantId = "other-school" trong JSON. Controller **không được** coi đó là danh tính đã xác thực. Nó phải lấy actor từ ngữ cảnh server đã kiểm chứng; Use Case tiếp tục kiểm tra người đó có quyền với tài nguyên đích hay không.

**Authentication** trả lời “ai đang gửi yêu cầu?”. **Authorization** trả lời “người đó có quyền thực hiện hành động này trên tài nguyên này không?”. Việc đã đăng nhập không đủ chứng minh một học viên được sửa hoặc đăng ký tài nguyên của mọi tổ chức.

### 3.1. Không cho dữ liệu giao thức tràn vào bên trong

Ví dụ không phù hợp:

~~~ts
// Ví dụ SAI: Use Case phải biết Express.
import type { Request, Response } from "express";

export class EnrollLearner {
  async execute(req: Request, res: Response): Promise<void> {
    const courseId = req.params.courseId;
    const learnerId = req.body.learnerId;
    // Điều phối nghiệp vụ, trả res.status(...), truy vấn ORM...
  }
}
~~~

Use Case trở nên khó dùng qua CLI, queue hoặc test thuần; hơn nữa việc lấy learnerId từ body có thể khiến server tin danh tính client tự khai. **Thiết kế đúng** là controller dựng một dữ liệu ứng dụng thuần, không truyền cả Request hay Response vào use case.

## 4. Tình huống xuyên suốt: học viên đăng ký khóa học

Ta xây dựng HTTP API giả định:

~~~http
POST /courses/11111111-1111-4111-8111-111111111111/enrollments
Authorization: Bearer <access-token>
Idempotency-Key: enroll-key-123456789
Content-Type: application/json

{
  "studyNote": "Muốn học nền tảng kiến trúc."
}
~~~

Các quy tắc ví dụ:

1. Actor phải là học viên đã được xác thực; subject ID và tenant ID đến từ auth boundary đã xác minh.
2. Course ID nằm trong URL, là UUID hợp lệ; không nhận courseId khác từ body.
3. Body chỉ cho phép trường **studyNote** tùy chọn, tối đa 200 ký tự sau trim.
4. Header **Idempotency-Key** phải có định dạng quy định; key không phải mật khẩu hay token xác thực.
5. Khóa học phải thuộc phạm vi tenant và còn mở đăng ký.
6. Một học viên chỉ có một đăng ký cho mỗi khóa học trong phạm vi tổ chức; thao tác lưu phải an toàn khi có request đồng thời.
7. Kết quả ứng dụng không chứa mã HTTP; HTTP adapter chọn cách biểu diễn.

**Phạm vi của bài:** mô tả ranh giới đầu vào và cách phối hợp cơ bản. Các yêu cầu khác như thanh toán, điều kiện tiên quyết, sức chứa, quyền nhân viên đăng ký thay hoặc giới hạn tần suất được xác định ở use case/chính sách riêng khi xuất hiện trong đặc tả sản phẩm.

## 5. Định nghĩa input port và dữ liệu thuần ở Application

Input model là **hợp đồng ứng dụng**, không phải HTTP DTO. Chẳng hạn, Application cần actor, course ID, ghi chú đã chuẩn hóa và key phục vụ idempotency:

~~~ts
// src/application/enroll-learner.ts
import { EnrollmentNote } from "../domain/enrollment-note";
import type { Course } from "../domain/course";

export type AuthenticatedLearner = Readonly<{
  learnerId: string;
  tenantId: string;
}>;

export type EnrollLearnerInput = Readonly<{
  actor: AuthenticatedLearner;
  courseId: string;
  studyNote?: string;
  idempotencyKey: string;
}>;

export type EnrollLearnerOutput = Readonly<{
  outcome: "CREATED" | "ALREADY_ENROLLED";
  enrollmentId: string;
  status: "PENDING" | "CONFIRMED";
}>;

export interface EnrollLearnerInputPort {
  execute(input: EnrollLearnerInput): Promise<EnrollLearnerOutput>;
}

export interface CourseReader {
  findForTenant(
    courseId: string,
    tenantId: string,
  ): Promise<Course | null>;
}

export interface EnrollmentWriter {
  /**
   * Tối đa một đăng ký cho (tenantId, learnerId, courseId).
   * Cùng idempotencyKey trong đúng phạm vi actor + thao tác
   * và cùng payload phải không tạo thêm tác dụng phụ.
   */
  reserveUnique(input: {
    tenantId: string;
    learnerId: string;
    courseId: string;
    studyNote: string | null;
    idempotencyKey: string;
  }): Promise<EnrollLearnerOutput>;
}
~~~

Các tên **CourseReader**, **EnrollmentWriter** là output ports của Application; chúng không nhắc đến Prisma hoặc SDK. Input port cho phép một HTTP controller, CLI adapter hoặc message handler cùng kích hoạt quy trình đăng ký.

### 5.1. Domain bảo vệ chính sách, không kiểm tra HTTP

~~~ts
// src/domain/course.ts
export class DomainFailure extends Error {
  constructor(
    public readonly code: "INVALID_COURSE" | "COURSE_CLOSED" |
      "INVALID_NOTE",
  ) {
    super(code);
    this.name = "DomainFailure";
  }
}

export class Course {
  constructor(
    public readonly id: string,
    public readonly tenantId: string,
    private readonly registrationOpen: boolean,
  ) {
    if (!id.trim() || !tenantId.trim()) {
      throw new DomainFailure("INVALID_COURSE");
    }
  }

  assertEnrollmentOpen(): void {
    if (!this.registrationOpen) {
      throw new DomainFailure("COURSE_CLOSED");
    }
  }
}
~~~

~~~ts
// src/domain/enrollment-note.ts
import { DomainFailure } from "./course";

export class EnrollmentNote {
  private constructor(public readonly value: string | null) {}

  static from(value?: string): EnrollmentNote {
    if (value === undefined) return new EnrollmentNote(null);
    if (typeof value !== "string") {
      throw new DomainFailure("INVALID_NOTE");
    }
    const normalized = value.trim();
    if (normalized.length > 200) {
      throw new DomainFailure("INVALID_NOTE");
    }
    return new EnrollmentNote(normalized || null);
  }
}
~~~

HTTP adapter kiểm tra giao thức và định dạng; Domain vẫn bảo vệ bất biến **khóa học mở đăng ký** và **giới hạn ghi chú** để các input adapter khác không vô tình bỏ qua quy tắc.

### 5.2. Use Case thực hiện điều phối và phân quyền theo tenant

~~~ts
// Phần bổ sung của src/application/enroll-learner.ts
export class EnrollmentApplicationFailure extends Error {
  constructor(
    public readonly code: "INVALID_INPUT" | "COURSE_NOT_FOUND",
  ) {
    super(code);
    this.name = "EnrollmentApplicationFailure";
  }
}

export class EnrollLearner implements EnrollLearnerInputPort {
  constructor(
    private readonly courses: CourseReader,
    private readonly enrollments: EnrollmentWriter,
  ) {}

  async execute(input: EnrollLearnerInput): Promise<EnrollLearnerOutput> {
    if (
      !input || !input.actor ||
      typeof input.actor.learnerId !== "string" ||
      !input.actor.learnerId.trim() ||
      typeof input.actor.tenantId !== "string" ||
      !input.actor.tenantId.trim() ||
      typeof input.courseId !== "string" || !input.courseId.trim() ||
      typeof input.idempotencyKey !== "string" ||
      !input.idempotencyKey.trim()
    ) {
      throw new EnrollmentApplicationFailure("INVALID_INPUT");
    }

    const course = await this.courses.findForTenant(
      input.courseId,
      input.actor.tenantId,
    );
    // Không tiết lộ sự tồn tại của khóa học thuộc tenant khác.
    if (!course || course.tenantId !== input.actor.tenantId) {
      throw new EnrollmentApplicationFailure("COURSE_NOT_FOUND");
    }

    course.assertEnrollmentOpen();
    const studyNote = EnrollmentNote.from(input.studyNote);
    return this.enrollments.reserveUnique({
      tenantId: input.actor.tenantId,
      learnerId: input.actor.learnerId,
      courseId: course.id,
      studyNote: studyNote.value,
      idempotencyKey: input.idempotencyKey,
    });
  }
}
~~~

Use Case không quan tâm courseId đến từ URL hay CLI option, idempotencyKey đến từ header hay message ID. Nó chỉ biết ngữ nghĩa của input model và các ports. Tại runtime, adapter lưu trữ **phải thực hiện** cam kết uniqueness và idempotency; khai báo interface không thay thế unique constraint, transaction, kiểm tra payload replay hoặc concurrency test.

**Chú ý bảo mật:** một Idempotency-Key do client đưa vào phải được **phân vùng theo người dùng/tenant/hành động** và gắn với fingerprint của payload theo hợp đồng. Không được cho phép một actor đoán key của actor khác rồi đọc lại dữ liệu của họ. Key không chứng minh danh tính và không thể thay token/session.

## 6. Controller ánh xạ HTTP Request thành input model

Trong ví dụ, Express là thư viện nằm ở lớp ngoài. Zod dùng để kiểm tra dữ liệu đầu vào tại runtime, không xuất hiện trong Domain hoặc Use Case. Việc xác thực token/session được thực hiện bởi **middleware đã cấu hình** trước controller.

### 6.1. Khai báo các schema HTTP

~~~ts
// src/adapters/http/enroll-schemas.ts
import { z } from "zod";

export const EnrollPathSchema = z.object({
  courseId: z.string().uuid(),
}).strict();

export const EnrollBodySchema = z.object({
  studyNote: z.string().trim().max(200).optional(),
}).strict();

export const IdempotencyHeaderSchema = z
  .string()
  .min(12)
  .max(80)
  .regex(/^[A-Za-z0-9_-]+$/);
~~~

- **Path schema** chấp nhận UUID cho courseId; việc một UUID tồn tại hoặc thuộc tenant nào được xác định sau đó qua Use Case.
- **Body schema** chỉ chấp nhận studyNote; trường role, tenantId, learnerId, registrationStatus hoặc amountVnd gửi thừa sẽ bị từ chối.
- **Header schema** kiểm tra định dạng key. Độ dài, character set và việc bắt buộc có key là quyết định API contract của ví dụ, không phải quy tắc cố định của mọi HTTP API.
- **Runtime schema** bảo vệ dữ liệu thật. TypeScript interface hoặc phép ép kiểu không tự loại trường thừa khỏi JSON đã được parse.

Tại route bootstrap, nên cấu hình JSON parser với giới hạn payload phù hợp (ví dụ vài KB cho body nhỏ này), xử lý lỗi malformed JSON, giới hạn thời gian request và Content-Type theo hợp đồng. Những lỗi parser có thể xảy ra **trước khi controller chạy**; framework error middleware phải trả lỗi có kiểm soát.

### 6.2. Chỉ tin danh tính đã xác minh

Controller có thể nhận identity từ res.locals, nhưng **nguồn tạo ra identity phải thực sự xác minh** session hoặc token. Việc kiểm tra object có hai trường subjectId, tenantId chỉ là kiểm tra **hình dạng**, không phải xác minh chữ ký!

~~~ts
// src/adapters/http/verified-identity.ts
export type VerifiedIdentity = Readonly<{
  subjectId: string;
  tenantId: string;
}>;

export function hasIdentityShape(value: unknown):
  value is VerifiedIdentity {
  if (!value || typeof value !== "object") return false;
  const data = value as Record<string, unknown>;
  return typeof data.subjectId === "string" &&
    data.subjectId.trim().length > 0 &&
    typeof data.tenantId === "string" &&
    data.tenantId.trim().length > 0;
}
~~~

**Điều kiện sử dụng:** chỉ gọi hasIdentityShape trên một giá trị do authentication middleware **đã xác minh** đặt vào ngữ cảnh. Nếu controller lấy từ req.headers["x-user-id"] hoặc decode một JWT chưa verify rồi cho qua hàm trên, đó vẫn là lỗ hổng giả mạo danh tính.

### 6.3. Controller mỏng nhưng có mapping tường minh

~~~ts
// src/adapters/http/enroll-controller.ts
import type { Request, Response, NextFunction } from "express";
import type {
  EnrollLearnerInputPort,
} from "../../application/enroll-learner";
import {
  EnrollPathSchema,
  EnrollBodySchema,
  IdempotencyHeaderSchema,
} from "./enroll-schemas";
import { hasIdentityShape } from "./verified-identity";

export function enrollController(useCase: EnrollLearnerInputPort) {
  return async (req: Request, res: Response, next: NextFunction) => {
    // res.locals.identity chỉ được authentication middleware đã
    // xác thực đặt vào, không đọc từ client-supplied header tùy ý.
    const identity: unknown = res.locals.identity;
    if (!hasIdentityShape(identity)) {
      res.status(401).json({ code: "UNAUTHENTICATED" });
      return;
    }

    const path = EnrollPathSchema.safeParse(req.params);
    const body = EnrollBodySchema.safeParse(req.body ?? {});
    const key = IdempotencyHeaderSchema.safeParse(
      req.get("Idempotency-Key"),
    );

    if (!path.success || !body.success || !key.success) {
      res.status(400).json({ code: "INVALID_INPUT" });
      return;
    }

    try {
      const result = await useCase.execute({
        actor: {
          learnerId: identity.subjectId,
          tenantId: identity.tenantId,
        },
        courseId: path.data.courseId,
        studyNote: body.data.studyNote,
        idempotencyKey: key.data,
      });

      // HTTP presentation ở biên: Use Case không trả status code.
      const status = result.outcome === "CREATED" ? 201 : 200;
      res.status(status).json({
        enrollmentId: result.enrollmentId,
        status: result.status,
        outcome: result.outcome,
      });
    } catch (error) {
      next(error);
    }
  };
}
~~~

Controller không có Prisma Client, không gọi payment SDK và không quyết định trạng thái đăng ký nghiệp vụ. Nó chỉ kiểm tra và **dựng một đối tượng mới** gồm những dữ liệu Use Case thực sự cần.

**Vì sao không dùng spread?** Nếu viết useCase.execute({ ...req.body, ...req.params }), client có thể tự thêm role, tenantId, paid hoặc status. Ngay cả khi Use Case hiện tại không dùng chúng, việc truyền quá nhiều dữ liệu khiến hợp đồng khó review và dễ xuất hiện lỗi mass assignment khi sau này thêm tính năng.

**Vì sao không trả nguyên result một cách mù quáng?** Khi API có yêu cầu công bố khác output model, controller hoặc presenter phải liệt kê chính xác các trường cho phép. Trong ví dụ, response được tạo tường minh từ enrollmentId, status và outcome; không serialize ORM row hay một Entity có thuộc tính nhạy cảm.

### 6.4. Mapping giữa năm nguồn dữ liệu

| Giá trị đưa vào Use Case | Nguồn HTTP | Chuyển đổi ở Controller | Điều Use Case tiếp tục kiểm soát |
| --- | --- | --- | --- |
| actor.learnerId | res.locals.identity.subjectId | Lấy từ ngữ cảnh đã xác minh | Quyền thực hiện của actor |
| actor.tenantId | res.locals.identity.tenantId | Lấy từ ngữ cảnh đã xác minh | Phạm vi tenant của khóa học và lệnh ghi |
| courseId | req.params.courseId | Validate UUID, chuẩn hóa nếu API quy định | Sự tồn tại, trạng thái, quyền trên khóa học |
| studyNote | req.body.studyNote | Runtime parse, trim, max length | Invariant của Domain/EnrollmentNote |
| idempotencyKey | Idempotency-Key header | Validate định dạng và hiện diện | Phạm vi actor, payload matching, ngữ nghĩa retry |

Một số API sẽ lấy giá trị từ query string hoặc cookie đã xác thực; nguyên tắc vẫn giống nhau: **Controller chuyển dữ liệu giao thức thành ngôn ngữ Use Case**, còn quyết định chính sách được giữ bên trong.

## 7. Xử lý lỗi: controller không nên tự quyết định mọi quy tắc

Lỗi có thể xảy ra ở ba vùng:

1. **Giao thức/validation:** JSON sai định dạng, UUID sai, header thiếu, body có trường lạ. Controller hoặc HTTP middleware trả lỗi 400 phù hợp.
2. **Nghiệp vụ/ứng dụng:** khóa học không tồn tại, khóa học đóng, actor không có quyền, đã đăng ký. Use Case/Domain tạo kết quả hoặc mã lỗi có ý nghĩa, không nhắc tới HTTP.
3. **Hạ tầng:** database timeout, mất kết nối, lỗi tích hợp. Adapter phân loại lỗi theo hợp đồng; error presenter chuyển thành response an toàn và không phơi bày chi tiết kỹ thuật.

### 7.1. Bảng ánh xạ lỗi ở HTTP boundary

| Kết quả bên trong | HTTP response có thể chọn | Lưu ý |
| --- | --- | --- |
| Input sai schema hoặc thiếu header bắt buộc | 400 INVALID_INPUT | Không công bố nguyên payload lỗi |
| Chưa xác thực | 401 UNAUTHENTICATED | Không trả token hoặc thông tin phiên |
| Không có quyền với hành động | 403 FORBIDDEN hoặc 404 theo policy | Cân nhắc tránh lộ sự tồn tại của tài nguyên |
| Không tìm thấy khóa học trong tenant | 404 COURSE_NOT_FOUND | Không lộ tên tenant khác |
| Khóa học đã đóng | 409 COURSE_CLOSED (ví dụ) | Đây là lỗi chính sách, không phải lỗi JSON |
| Đăng ký đã tồn tại | 200 ALREADY_ENROLLED trong API ví dụ | Tránh tạo bản ghi trùng khi retry |
| Lỗi DB tạm thời | 503 SERVICE_UNAVAILABLE hoặc 500 | Không trả SQL, stack trace hay credentials |
| Lỗi ngoài dự kiến | 500 INTERNAL_ERROR | Log được lọc thông tin nhạy cảm |

Chọn 409 hay 422 cho một vi phạm nghiệp vụ là **quyết định API contract**, không có một mã duy nhất đúng cho mọi hệ thống. Domain chỉ cần biểu diễn điều kiện “khóa học đóng”, không nên ném lỗi tên HTTP_CONFLICT.

### 7.2. Error mapping mẫu đặt ở lớp HTTP

~~~ts
// src/adapters/http/enroll-error-middleware.ts
import type {
  ErrorRequestHandler,
} from "express";
import { EnrollmentApplicationFailure } from
  "../../application/enroll-learner";
import { DomainFailure } from "../../domain/course";

export const enrollErrorMiddleware: ErrorRequestHandler =
  (error: unknown, _req, res, _next) => {
    if (error instanceof EnrollmentApplicationFailure) {
      const status = error.code === "COURSE_NOT_FOUND" ? 404 : 400;
      res.status(status).json({ code: error.code });
      return;
    }
    if (error instanceof DomainFailure &&
        error.code === "COURSE_CLOSED") {
      res.status(409).json({ code: "COURSE_CLOSED" });
      return;
    }

    // Lỗi database/integration cần được phân loại riêng ở adapter;
    // không trả exception object thô cho client.
    res.status(500).json({ code: "INTERNAL_ERROR" });
  };
~~~

Đây là error mapper rút gọn; khi sử dụng thực tế cần quy định lỗi retryable/unavailable của adapter, xử lý lỗi JSON parser, theo dõi correlation ID và tránh double-send sau khi response đã bắt đầu. Việc giám sát lỗi nên ghi metadata đã làm sạch, không log nguyên request body, Authorization header hoặc thông tin cá nhân nhạy cảm.

## 8. Cấu hình route và composition root

Composition root là nơi chọn implementation cụ thể cho các port, lắp ghép controller và quản lý tài nguyên kỹ thuật. Controller có thể giữ tham chiếu tới **input port** được inject, không cần gọi service locator hoặc tự tạo Prisma Client.

~~~ts
// src/bootstrap/app.ts — ví dụ wiring đã lược bỏ import.
const prisma = new PrismaClient();
const courses = new PrismaCourseReader(prisma);
const enrollmentWriter = new PrismaEnrollmentWriter(prisma);
const useCase = new EnrollLearner(courses, enrollmentWriter);

const app = express();
app.use(express.json({ limit: "8kb" }));
app.post(
  "/courses/:courseId/enrollments",
  verifiedAuthMiddleware, // middleware xác thực token/session thật
  enrollController(useCase),
);
app.use(enrollErrorMiddleware);

// Bootstrap cũng quản lý shutdown kết nối Prisma.
~~~

Đoạn mã minh họa không cung cấp implementation của Prisma adapters hoặc verifiedAuthMiddleware; chúng thuộc các ranh giới khác. Việc kết nối thật phải sử dụng các hàm hiện thực hợp đồng Application, có chính sách xác thực và tenant scoping phù hợp.

**Điểm quan trọng:** nếu đổi Express sang một HTTP framework khác, Controller mới có thể thay đổi cách đọc request và tạo response, nhưng **EnrollLearnerInput và EnrollLearner Use Case vẫn có thể giữ nguyên**. Nếu thay Prisma bằng database khác, thay persistence adapter, không sửa Controller hay Domain chỉ vì SQL đổi.

## 9. Input boundary không đồng nghĩa với HTTP

**Input port** mô tả khả năng ứng dụng cung cấp. **Controller** mô tả một cách chuyển một giao thức cụ thể thành khả năng đó.

### 9.1. CLI adapter sử dụng cùng input port

~~~ts
// src/adapters/cli/enroll-command.ts — ví dụ minh họa.
import type {
  EnrollLearnerInputPort,
} from "../../application/enroll-learner";

export async function enrollFromCli(
  useCase: EnrollLearnerInputPort,
  args: {
    learnerId: string;
    tenantId: string;
    courseId: string;
    studyNote?: string;
    requestKey: string;
  },
) {
  // CLI được dùng bởi một tiến trình đã được cấp quyền phù hợp.
  // Không mặc định tin các ID này nếu người dùng CLI chưa được xác thực.
  const result = await useCase.execute({
    actor: { learnerId: args.learnerId, tenantId: args.tenantId },
    courseId: args.courseId,
    studyNote: args.studyNote,
    idempotencyKey: args.requestKey,
  });
  return result.outcome === "CREATED"
    ? "Ghi danh thành công: " + result.enrollmentId
    : "Đã đăng ký: " + result.enrollmentId;
}
~~~

CLI adapter không tạo HTTP request giả chỉ để gọi Use Case. Nó chuyển dữ liệu CLI thành cùng input model. Nếu tác vụ CLI chỉ dành cho quản trị, quyền hạn phải được xác minh ở biên vận hành và Use Case phù hợp, không được coi tham số gõ vào là danh tính đáng tin.

### 9.2. Message consumer là một inbound adapter khác

Một consumer có thể nhận sự kiện **enrollment.requested** gồm event ID, learner ID, tenant ID, course ID. Nó kiểm tra schema thông điệp, xác thực nguồn phát sự kiện, ánh xạ event ID sang idempotency key và gọi input port. Việc ACK/NACK, retry, dead-letter và thứ tự thông điệp thuộc adapter/transport.

Không nên đưa RabbitMQ delivery tag hoặc Kafka offset vào Domain Entity. Một yêu cầu đến lại do retry cũng không được tạo đăng ký thứ hai; hợp đồng lưu trữ/idempotency phải bảo đảm điều đó.

Việc sử dụng một Use Case chung có giới hạn: nếu message consumer thực hiện **một mục tiêu nghiệp vụ khác** (ví dụ ghi danh thay theo quyết định của nhân viên), cần một input port/use case tương ứng, không nên mở rộng quyền trên EnrollLearner chỉ để dùng lại code.

## 10. Chống quá tải và bảo vệ dữ liệu tại Controller

Controller là một trong những điểm tiếp xúc đầu tiên với đầu vào không đáng tin, nhưng không thể tự thay thế các lớp bảo vệ khác.

### 10.1. Hợp đồng input nên hẹp

- Chỉ chấp nhận những trường body thực sự được phép: trong ví dụ chỉ có studyNote.
- Từ chối trường lạ như learnerId, tenantId, paid, role hoặc status; không dùng deep merge/spread trực tiếp vào Domain/ORM.
- Giới hạn kích thước JSON body, chiều dài chuỗi và định dạng ID/header ở lớp HTTP.
- Phân biệt trường vắng mặt, null và chuỗi rỗng theo API contract: ví dụ studyNote vắng mặt và chuỗi rỗng được Domain chuyển thành ghi chú null; studyNote = null bị schema từ chối.
- Giới hạn Content-Type và cách parse body. Tránh coi dữ liệu text/html, multipart hoặc form-urlencoded là JSON khi API không hỗ trợ.

### 10.2. Không nhầm validation với authorization

UUID đúng định dạng **không** chứng minh actor được truy cập khóa học đó. Header chứa key hợp lệ **không** chứng minh quyền. Ngay cả khi Controller đã chạy middleware xác thực, Use Case vẫn nên xác nhận object/tenant scope phù hợp với hành động.

Nếu hệ thống có role riêng như STAFF hoặc ADMIN, thông tin role cần đi qua **ngữ cảnh xác thực/phân quyền đã được xác minh** và Use Case tương ứng; client không thể cấp quyền bằng cách tự gửi role = ADMIN trong body.

### 10.3. Các kiểm soát bổ sung

| Vấn đề | Nơi kiểm soát |
| --- | --- |
| Body quá lớn, JSON sai, content type không đúng | HTTP parser, middleware và Controller |
| Brute force, tần suất gọi API quá cao | Gateway/rate limiter theo chính sách |
| Session/cookie bị dùng trong yêu cầu giả mạo | CSRF protection khi dùng cookie-based auth |
| Token sai chữ ký, hết hạn, sai issuer/audience | Authentication middleware |
| Đăng ký khóa học của tenant khác | Application + scoped repository |
| Đăng ký đồng thời, trùng request | Persistence contract, DB constraint/transaction |
| Thông tin cá nhân bị log | Logging middleware, redaction, audit policy |
| HTML/script trong ghi chú khi hiển thị | Contextual output encoding ở presenter/view |

Không nên đặt toàn bộ những yêu cầu này trong một Controller dài hàng nghìn dòng. Kiểm soát có thể chia thành middleware nhỏ, runtime schema, input mapper, Use Case, Domain policy và adapter lưu trữ; **boundary rõ** quan trọng hơn việc mọi thứ nằm trong một class.

## 11. Kiểm thử Controller độc lập với ORM

Một Controller tốt có thể được kiểm thử với input port giả, không cần khởi động Prisma hay dùng database thật. Mục tiêu test là xác minh **mapping** và **hành vi giao thức**.

### 11.1. Kiểm thử route bằng Express + Supertest và fake input port

~~~ts
// tests/enroll-controller.test.ts — ví dụ dùng Vitest + Supertest.
import express from "express";
import request from "supertest";
import { describe, it, expect } from "vitest";
import type {
  EnrollLearnerInput,
  EnrollLearnerInputPort,
} from "../src/application/enroll-learner";
import { enrollController } from
  "../src/adapters/http/enroll-controller";

const COURSE_ID = "11111111-1111-4111-8111-111111111111";

function makeApp(
  useCase: EnrollLearnerInputPort,
  authenticated = true,
) {
  const app = express();
  app.use(express.json());
  if (authenticated) {
    // Chỉ là fixture đã được xác thực trong TEST,
    // không phải middleware xác thực sử dụng ở production.
    app.use((_req, res, next) => {
      res.locals.identity = {
        subjectId: "learner-1",
        tenantId: "school-1",
      };
      next();
    });
  }
  app.post("/courses/:courseId/enrollments", enrollController(useCase));
  return app;
}

describe("Enroll HTTP Controller", () => {
  it("ánh xạ path, body, header và verified identity", async () => {
    const inputs: EnrollLearnerInput[] = [];
    const fake: EnrollLearnerInputPort = {
      execute: async (input) => {
        inputs.push(input);
        return {
          outcome: "CREATED",
          enrollmentId: "enr-1",
          status: "PENDING",
        };
      },
    };

    const response = await request(makeApp(fake))
      .post("/courses/" + COURSE_ID + "/enrollments")
      .set("Idempotency-Key", "enroll-key-123456789")
      .send({ studyNote: "  Học kiến trúc  " });

    expect(response.status).toBe(201);
    expect(response.body).toEqual({
      enrollmentId: "enr-1",
      status: "PENDING",
      outcome: "CREATED",
    });
    expect(inputs).toEqual([{
      actor: { learnerId: "learner-1", tenantId: "school-1" },
      courseId: COURSE_ID,
      studyNote: "Học kiến trúc",
      idempotencyKey: "enroll-key-123456789",
    }]);
  });

  it("từ chối field client tự thêm và không gọi Use Case", async () => {
    let called = false;
    const fake: EnrollLearnerInputPort = {
      execute: async () => {
        called = true;
        throw new Error("SHOULD_NOT_BE_CALLED");
      },
    };
    const response = await request(makeApp(fake))
      .post("/courses/" + COURSE_ID + "/enrollments")
      .set("Idempotency-Key", "enroll-key-123456789")
      .send({ learnerId: "admin", role: "ADMIN" });

    expect(response.status).toBe(400);
    expect(response.body).toEqual({ code: "INVALID_INPUT" });
    expect(called).toBe(false);
  });

  it("chặn khi không có ngữ cảnh xác thực", async () => {
    let called = false;
    const fake: EnrollLearnerInputPort = {
      execute: async () => {
        called = true;
        throw new Error("SHOULD_NOT_BE_CALLED");
      },
    };
    const response = await request(makeApp(fake, false))
      .post("/courses/" + COURSE_ID + "/enrollments")
      .set("Idempotency-Key", "enroll-key-123456789")
      .send({});

    expect(response.status).toBe(401);
    expect(called).toBe(false);
  });
});
~~~

Các test này kiểm tra mapping từ HTTP request thành application input. Chúng không chứng minh auth middleware production đã xác minh chữ ký token; phần đó cần test tích hợp với auth mechanism thật.

### 11.2. Ma trận test cần có

| Trường hợp | Kết quả mong đợi | Có gọi Use Case không? |
| --- | --- | --- |
| Request hợp lệ, actor đã xác thực | Map đúng input, response 201/200 | Có, đúng một lần |
| Body thêm role/tenantId/learnerId | 400 INVALID_INPUT | Không |
| Course ID sai UUID | 400 INVALID_INPUT | Không |
| Header idempotency thiếu/sai định dạng | 400 INVALID_INPUT | Không |
| Body sai kiểu, studyNote quá dài | 400 INVALID_INPUT | Không |
| Body JSON lỗi cú pháp | Lỗi parser được trình bày an toàn | Không |
| Thiếu verified identity | 401 UNAUTHENTICATED | Không |
| Course trong tenant khác | Use Case từ chối, ví dụ 404 | Có |
| Course đóng | Domain/Use Case báo lỗi, HTTP mapper trả theo contract | Có |
| Adapter DB timeout | Response lỗi hạ tầng được chuẩn hóa | Có |
| Use Case trả ALREADY_ENROLLED | Response 200, không tạo mới ở adapter | Có |

### 11.3. Kiểm thử hướng phụ thuộc

Ngoài unit và HTTP adapter test, cần kiểm tra **import graph** để không có import ngược:

~~~text
domain/*              KHÔNG import application/*, adapters/*, express, prisma
application/*         KHÔNG import adapters/*, express, prisma
adapters/http/*       CÓ THỂ import application/input port
adapters/db/*         CÓ THỂ import application/output port và domain model
bootstrap/*           CÓ THỂ biết các implementation cần lắp ghép
~~~

ESLint rule, module boundary linter, dependency-cruiser hoặc kiểm tra kiến trúc trong CI có thể bảo vệ quy tắc này. Framework không tự thực thi Dependency Rule; nếu không có ràng buộc module rõ ràng, một import Express vào Application vẫn có thể được compiler chấp nhận.

## 12. Tái cấu trúc từ Fat Controller sang Controller mỏng

Một anti-pattern thường gặp:

~~~ts
// Ví dụ SAI: controller chứa toàn bộ quy trình.
app.post("/enrollments", async (req, res) => {
  const course = await prisma.course.findUnique({
    where: { id: req.body.courseId },
  });
  if (!course || !course.registrationOpen) {
    return res.status(409).json({ error: "CANNOT_ENROLL" });
  }
  const enrollment = await prisma.enrollment.create({
    data: {
      learnerId: req.body.learnerId,
      courseId: req.body.courseId,
      status: "PENDING",
    },
  });
  return res.status(201).json(enrollment);
});
~~~

**Vấn đề:**

- Controller import ORM, chứa policy và phụ thuộc schema lưu trữ.
- learnerId đến từ body do client tự kiểm soát, có nguy cơ ghi danh thay người khác.
- Không giới hạn tenant/object-level access.
- Không có hợp đồng idempotency/uniqueness rõ ràng; request đồng thời có thể tạo trùng.
- Trả raw ORM row có thể làm lộ dữ liệu nội bộ khi schema thay đổi.
- Bổ sung CLI hoặc message consumer phải sao chép quy trình đăng ký.

**Các bước tái cấu trúc:**

1. **Ghi rõ Use Case:** actor, đầu vào, quy tắc Domain, đầu ra và các lỗi nghiệp vụ.
2. **Tạo input model thuần** thuộc Application; không chứa Express Request hay HTTP status.
3. **Tách Domain invariant**: Course tự xác nhận trạng thái nhận đăng ký; xử lý ghi chú theo quy tắc miền.
4. **Tạo outbound ports** cho CourseReader và EnrollmentWriter, mô tả cả tính duy nhất/idempotency.
5. **Chuyển orchestration sang Use Case**, đặt kiểm tra tenant và trình tự đọc/kiểm tra/ghi ở đó.
6. **Rút gọn Controller:** parse và validate HTTP, lấy identity đáng tin, map input, gọi input port, map response.
7. **Đặt ORM trong persistence adapter**, không trả raw row qua HTTP.
8. **Lắp ghép trong composition root**, viết test controller bằng fake input port, test Domain/Use Case độc lập và integration test transaction/auth.

Không cần tạo một class controller cho mỗi endpoint nếu các hàm route nhỏ đủ rõ và được test tốt. **Controller là vai trò kiến trúc**, không phụ thuộc vào việc lớp có decorator @Controller hay file có tên Controller.ts.

## 13. Những hiểu nhầm thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Controller chỉ được gọi Use Case, không được validate gì.” | Controller có trách nhiệm validate/chuẩn hóa dữ liệu **giao thức**; Domain/Application bảo vệ các quy tắc nghiệp vụ. |
| “Nếu TypeScript đã khai báo DTO, dữ liệu JSON là an toàn.” | TypeScript không lọc runtime JSON; cần schema runtime hoặc mapper có kiểm soát. |
| “Đã xác thực thì courseId nào cũng được thao tác.” | Còn cần authorization theo hành động, tài nguyên và tenant. |
| “Idempotency-Key chính là token của người dùng.” | Key chỉ phục vụ chống lặp, không chứng minh danh tính hoặc quyền. |
| “Chuyển Express.Request vào Use Case tiện hơn.” | Làm Application phụ thuộc giao thức và khó tái sử dụng qua adapter khác. |
| “Mỗi if trong Controller đều là logic nghiệp vụ.” | if kiểm tra shape/schema, route/header hay chọn mã HTTP là logic adapter; quy tắc đăng ký thuộc Domain/Application. |
| “Use Case nên trả Response để giảm code.” | Output model nên độc lập; presenter/controller mới tạo response giao thức. |
| “Test controller là đã test nghiệp vụ.” | Controller test mapping; Domain/Application tests bảo vệ chính sách; integration tests bảo vệ ORM/auth/concurrency. |
| “Input port và Controller là một.” | Input port là hợp đồng Application; Controller là một adapter gọi hợp đồng đó. |
| “Chỉ cần DTO đẹp là tránh được lỗi lưu trữ.” | Tính nguyên tử, unique constraint, tenant scoping và retry cần contract + implementation thật. |

## 14. Checklist review Controller

- [ ] Controller có một trách nhiệm rõ: tiếp nhận dữ liệu giao thức và gọi Use Case thích hợp.
- [ ] Input port và input model do Application sở hữu, không có Request/Response/Prisma types.
- [ ] Route param, query, header và body có schema/normalization theo hợp đồng API.
- [ ] Không dùng spread nguyên req.body vào Use Case hoặc ORM.
- [ ] Identity/tenant/role đến từ auth boundary đã xác minh, không lấy tùy ý từ payload client.
- [ ] Application kiểm tra quyền trên tài nguyên thực, kể cả khi Controller đã xác thực.
- [ ] Controller không tự tính tiền, sửa trạng thái Domain hoặc viết truy vấn SQL.
- [ ] Domain giữ invariant; Application giữ trình tự use case; output ports được adapter hiện thực.
- [ ] Response tạo tường minh các field cho phép; không serialize raw ORM record hoặc exception.
- [ ] API error mapping rõ, có phân biệt validation, nghiệp vụ và lỗi tích hợp.
- [ ] Retry/idempotency, timeout và concurrency có contract và kiểm thử phù hợp.
- [ ] Có test mapping HTTP và input invalid mà không dùng database thật.
- [ ] Có kiểm tra import graph để chống phụ thuộc ngược.

## 15. Bài tập thực hành

Một nhóm phát triển có route POST /courses/:id/enrollments với những hành vi:

- Đọc learnerId và role trực tiếp từ req.body.
- Dùng Prisma để lấy khóa học và insert bản ghi.
- Tính học phí giảm giá ngay trong controller.
- Gửi email xác nhận bằng SDK.
- Trả cả object Prisma qua res.json.
- Khi client gửi lại request do timeout, có thể tạo thêm bản ghi thứ hai.

**Yêu cầu:**

1. Gạch rõ hành vi thuộc **Controller**, **Use Case**, **Domain Entity/Policy**, **Outbound Port** và **Infrastructure Adapter**.
2. Thiết kế HTTP input contract chỉ chứa những trường client có quyền gửi; nêu các nguồn path, header, body và verified auth context.
3. Viết EnrollLearnerInput thuần TypeScript, không import Request/Response và không dùng object ORM.
4. Chỉ ra bước xác thực và phân quyền tenant cần diễn ra ở đâu; giải thích tại sao role do client gửi không đáng tin.
5. Viết controller dùng runtime schema và mapping tường minh, gọi input port đã inject.
6. Thiết kế output DTO không làm lộ database record; nêu cách ánh xạ ít nhất ba lỗi.
7. Nêu contract cho thao tác ghi để tránh tạo đăng ký trùng khi hai request chạy đồng thời.
8. Viết test HTTP adapter cho body hợp lệ, trường lạ, thiếu identity, idempotency key sai và lỗi Use Case.
9. Giả sử cần nhận yêu cầu tương tự từ message queue: hãy viết mapping ở inbound adapter khác **mà không sửa Domain để biết Kafka hoặc HTTP**.

**Gợi ý tự đánh giá:** Một bài làm tốt cho thấy Controller **hiểu giao thức nhưng không hiểu chi tiết lưu trữ**, Use Case **hiểu mục tiêu ứng dụng nhưng không hiểu Express**, Domain **bảo vệ quy tắc mà không hiểu request hay database**. Nếu thay Express bằng một framework khác, phần lớn thay đổi giới hạn ở HTTP adapter và composition root; nếu quy tắc đăng ký đổi, thay Domain/Use Case và test tương ứng thay vì sửa nhiều controller.

## 16. Tổng kết

Controller trong Clean Architecture là một **inbound adapter**: tiếp nhận yêu cầu, xác minh dữ liệu ở ranh giới giao thức, chuyển path/query/body/header và danh tính đáng tin thành input model của Use Case, rồi trình bày kết quả hoặc chuyển cho presenter. Controller không nên giữ quy tắc nghiệp vụ, truy vấn cơ sở dữ liệu hay buộc Application phụ thuộc vòng đời framework.

Sự phân tách này không chỉ giúp dùng lại cùng Use Case qua HTTP, CLI hoặc message consumer. Nó còn giảm rủi ro mass assignment, giả mạo danh tính, lộ dữ liệu và thử nghiệm khó khăn. Giữ **Dependency Rule** bằng input/output ports, mapping tường minh, kiểm thử từng boundary và lắp ghép tại composition root sẽ giúp hệ thống thay đổi giao diện hay hạ tầng mà không làm xáo trộn chính sách nghiệp vụ.
