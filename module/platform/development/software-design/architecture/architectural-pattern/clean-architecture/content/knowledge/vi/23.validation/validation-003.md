# Kiểm tra điều kiện thực thi và quyền truy cập tài nguyên tại use case

## 1. Validation quyết định một hành động có được thực hiện hay không

Một học viên gửi yêu cầu hủy đăng ký khóa học. Request có thể đúng cú pháp, token có thể hợp lệ, nhưng hành động vẫn không được phép nếu đăng ký thuộc học viên khác, khóa học thuộc tenant khác, đăng ký đã hoàn tất hoặc thời hạn hủy đã qua.

Vì vậy, validation tại Use Case không chỉ là kiểm tra dữ liệu đầu vào. Nó phải xác định:

- **Input có đủ và hợp lệ để thực hiện capability không?**
- **Actor đã xác thực có quyền thực hiện loại hành động này không?**
- **Actor có quyền truy cập đúng tài nguyên và đúng tenant không?**
- **Trạng thái hiện tại của tài nguyên có cho phép hành động không?**
- **Các điều kiện đó còn đúng tại thời điểm ghi dữ liệu không?**

Trong **Clean Architecture**, inbound adapter xác minh giao thức và chuyển request thành input. Application Use Case điều phối quyền truy cập, tải tài nguyên trong phạm vi phù hợp và kiểm tra điều kiện thực thi. Domain bảo vệ invariant của trạng thái. Database adapter thực hiện ghi có điều kiện để chống race condition. Các lớp này cùng bảo vệ hành vi, nhưng mỗi lớp có một trách nhiệm rõ ràng theo **Dependency Rule**.

Ví dụ xuyên suốt: học viên chỉ được hủy Enrollment của chính mình trong tenant đã xác thực, khi Enrollment chưa bị hủy và thời hạn hủy chưa kết thúc.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt authentication, authorization, input validation và business invariant.
2. Kiểm tra quyền ở cả mức chức năng và mức tài nguyên (object-level access).
3. Thiết kế Use Case nhận actor đã xác thực và tải dữ liệu theo tenant.
4. Quyết định khi nào trả 403 và khi nào che giấu tài nguyên bằng 404.
5. Đặt quy tắc trạng thái và thời hạn vào Domain, thay vì dồn vào controller.
6. Phát hiện TOCTOU và dùng conditional write/version để bảo vệ điều kiện tại thời điểm commit.
7. Kiểm thử quyền truy cập, trạng thái, tenant isolation và tranh chấp đồng thời.

## 2. Phân biệt bốn loại kiểm tra

| Loại | Câu hỏi | Ví dụ | Nơi chịu trách nhiệm chính |
| --- | --- | --- | --- |
| **Authentication** | Ai đang gọi? | Token có chữ ký, issuer, audience và expiry hợp lệ? | Inbound security adapter / identity provider |
| **Input validation** | Dữ liệu có đúng hình dạng và giới hạn? | enrollmentId đúng UUID, body không có field lạ? | HTTP/controller boundary; Application kiểm tra contract cần thiết |
| **Authorization** | Actor có quyền làm hành động trên tài nguyên này? | Học viên có phải chủ Enrollment? | Application access policy và các adapter bảo vệ dữ liệu |
| **Business validation** | Hành động có hợp lệ theo trạng thái và quy tắc nghiệp vụ? | Enrollment còn trong thời hạn hủy? | Domain, được Use Case điều phối |

Một token hợp lệ **không chứng minh** actor được xem mọi tài nguyên. Một UUID hợp lệ **không chứng minh** resource tồn tại. Một người có role LEARNER **không chứng minh** họ sở hữu Enrollment đang yêu cầu.

### 2.1. Authentication tạo ra actor đáng tin

Inbound authentication adapter xác minh credential và tạo một principal/actor có cấu trúc:

~~~ts
export type AuthenticatedActor = Readonly<{
  subjectId: string;
  tenantId: string;
  kind: "LEARNER" | "STAFF";
  permissions: readonly string[];
}>;
~~~

Đây là dữ liệu được tạo sau khi xác minh token/session hoặc API credential. Không lấy subjectId, tenantId, kind hay permissions từ JSON body hoặc query string do client tự gửi. TypeScript type không thay thế bước xác minh chữ ký, issuer, audience, expiry, session revocation hoặc quyền của credential.

Use Case nhận actor qua input như một giá trị đã được inbound boundary xác thực. Nếu nhiều adapter gọi cùng Use Case, mỗi adapter phải thực hiện đúng contract xác thực trước khi tạo actor.

## 3. Validation nằm ở đâu trong Clean Architecture?

Quy ước A → B trong sơ đồ biểu diễn **mã nguồn A phụ thuộc vào B**.

~~~mermaid
flowchart TB
  CLIENT["Web / Mobile / Partner"]
  HTTP["HTTP Controller + Authentication"]
  INPUT["Parse và validate Request DTO"]
  UC["CancelEnrollment Use Case"]
  ACCESS["EnrollmentAccessPolicy"]
  DOMAIN["Enrollment.cancel(now)"]
  PORT["EnrollmentRepository Port"]
  DB["Database Adapter"]
  STORE["Database constraints / conditional update"]
  CLIENT --> HTTP
  HTTP --> INPUT
  INPUT --> UC
  UC --> ACCESS
  UC --> DOMAIN
  UC --> PORT
  DB --> PORT
  DB --> STORE
~~~

Luồng thực thi đi từ client vào trong. Nhưng Domain và Application không import Express, HTTP status code, ORM hoặc authentication SDK.

| Lớp | Kiểm tra phù hợp | Không nên làm |
| --- | --- | --- |
| Inbound adapter | JSON, UUID, header, credential, rate limit, request size | Quyết định thời hạn hủy hoặc tự cập nhật trạng thái |
| Application Use Case | Actor có capability; tài nguyên thuộc scope; phối hợp access policy và Domain | Đọc trực tiếp req/res hoặc gọi SQL |
| Domain | Trạng thái chuyển đổi, thời hạn, invariant nghiệp vụ | Kiểm tra chữ ký JWT hoặc HTTP role header |
| Persistence adapter/database | Tenant-scoped query, version, unique/check constraints, conditional update | Là nguồn duy nhất diễn giải chính sách nghiệp vụ |

Không phải mọi kiểm tra đều phải được lặp nguyên văn ở mọi lớp. Hãy đặt **quy tắc có thẩm quyền** tại nơi sở hữu nó và thêm lớp bảo vệ phù hợp cho ranh giới có thể bị bỏ qua hoặc có concurrency.

## 4. Ví dụ: hủy Enrollment của học viên

### 4.1. Quy tắc cần bảo vệ

Giả định nghiệp vụ:

1. Học viên chỉ hủy Enrollment của chính mình trong cùng tenant.
2. Nhân viên chỉ được hủy thay học viên khi có permission chuyên biệt.
3. Enrollment chỉ được hủy khi ở trạng thái PENDING hoặc CONFIRMED.
4. Hành động hủy phải xảy ra trước hoặc đúng thời điểm cancellation deadline theo quy tắc đã công bố.
5. Enrollment đã CANCELLED không bị trừ chỗ lần thứ hai.
6. Nếu dữ liệu đã thay đổi sau lúc đọc, không ghi đè trạng thái mới bằng snapshot cũ.

Các điều kiện 1–2 là **authorization**. Điều kiện 3–5 là **business rule**. Điều kiện 6 là **concurrency protection**.

### 4.2. Application input và các lỗi có nghĩa

~~~ts
// src/application/cancel-enrollment-contract.ts
export type CancelActor = Readonly<{
  subjectId: string;
  tenantId: string;
  kind: "LEARNER" | "STAFF";
  permissions: readonly string[];
}>;

export type CancelEnrollmentInput = Readonly<{
  actor: CancelActor;
  enrollmentId: string;
}>;

export type CancelEnrollmentOutput =
  | Readonly<{ outcome: "CANCELLED"; enrollmentId: string }>
  | Readonly<{ outcome: "ALREADY_CANCELLED"; enrollmentId: string }>;

export class InvalidUseCaseInput extends Error {}
export class ForbiddenAction extends Error {}
export class EnrollmentNotFound extends Error {}
export class ConcurrentModification extends Error {}
~~~

Application contract không chứa HTTP status code. Inbound adapter sẽ quyết định cách biểu diễn các lỗi này ra HTTP. Với hệ thống dùng gRPC hoặc CLI, cùng Use Case có thể được gọi qua adapter khác và ánh xạ lỗi theo giao thức tương ứng.

### 4.3. Domain Entity bảo vệ trạng thái

~~~ts
// src/domain/enrollment.ts
export type EnrollmentStatus =
  | "PENDING" | "CONFIRMED" | "CANCELLED";

export type EnrollmentSnapshot = Readonly<{
  id: string;
  tenantId: string;
  learnerId: string;
  status: EnrollmentStatus;
  cancellationDeadline: Date;
  version: number;
}>;

export class EnrollmentRuleViolation extends Error {
  constructor(
    public readonly code:
      | "CANCELLATION_WINDOW_CLOSED"
      | "ENROLLMENT_NOT_CANCELLABLE",
  ) {
    super(code);
  }
}

export class Enrollment {
  private status: EnrollmentStatus;

  constructor(private readonly data: EnrollmentSnapshot) {
    this.status = data.status;
  }

  cancel(now: Date): void {
    if (this.status === "CANCELLED") return;
    if (this.status !== "PENDING" && this.status !== "CONFIRMED") {
      throw new EnrollmentRuleViolation("ENROLLMENT_NOT_CANCELLABLE");
    }
    if (now.getTime() > this.data.cancellationDeadline.getTime()) {
      throw new EnrollmentRuleViolation("CANCELLATION_WINDOW_CLOSED");
    }
    this.status = "CANCELLED";
  }

}
~~~

Ví dụ dùng Date để dễ đọc; trong hệ thống thực có thể dùng Instant/Clock abstraction và kiểm soát timezone/precision. Domain không nhận request, actor token hoặc database client. Nó chỉ quyết định một Enrollment có thể chuyển trạng thái hay không.

### 4.4. Access policy ở Application

Quyền truy cập phụ thuộc actor đã xác thực và resource được tải. Ta tách hai câu hỏi:

- **Function-level:** actor có được phép thực hiện loại hành động hủy không?
- **Object-level:** actor có được phép hủy đúng Enrollment này không?

~~~ts
// src/application/enrollment-access-policy.ts
import {
  ForbiddenAction, EnrollmentNotFound,
} from "./cancel-enrollment-contract";
import type {
  CancelActor,
} from "./cancel-enrollment-contract";
import type {
  EnrollmentSnapshot,
} from "../domain/enrollment";

export class EnrollmentAccessPolicy {
  assertCanInvoke(actor: CancelActor): void {
    if (actor.kind === "LEARNER") return;

    if (
      actor.kind === "STAFF" &&
      actor.permissions.includes("enrollment:cancel:any")
    ) return;

    throw new ForbiddenAction();
  }

  assertCanAccess(
    actor: CancelActor,
    enrollment: EnrollmentSnapshot,
  ): void {
    if (actor.tenantId !== enrollment.tenantId) {
      throw new EnrollmentNotFound();
    }

    if (
      actor.kind === "LEARNER" &&
      actor.subjectId === enrollment.learnerId
    ) return;

    if (
      actor.kind === "STAFF" &&
      actor.permissions.includes("enrollment:cancel:any")
    ) return;

    // Che giấu sự tồn tại của resource với actor không sở hữu nó.
    throw new EnrollmentNotFound();
  }
}
~~~

Permission trong ví dụ là claim đã được xác minh bởi authentication boundary. Trong hệ thống có quyền thay đổi thường xuyên, Use Case có thể cần một Authorization Port để hỏi policy service hoặc permission store; không nên mặc định claim cũ luôn còn hiệu lực.

### 4.5. Output port và Use Case

~~~ts
// src/application/enrollment-repository.ts
import type {
  EnrollmentSnapshot,
} from "../domain/enrollment";

export interface EnrollmentRepository {
  findForTenant(
    enrollmentId: string,
    tenantId: string,
  ): Promise<EnrollmentSnapshot | null>;

  /**
   * Atomically set status=CANCELLED only when id, tenant, expectedVersion,
   * current status and cancellation deadline still permit the operation.
   * Return false when the condition no longer holds.
   */
  cancelIfVersionMatches(input: Readonly<{
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }>): Promise<boolean>;
}
~~~

~~~ts
// src/application/cancel-enrollment.ts
import { Enrollment } from "../domain/enrollment";
import type { EnrollmentRepository } from "./enrollment-repository";
import { EnrollmentAccessPolicy } from
  "./enrollment-access-policy";
import {
  InvalidUseCaseInput,
  EnrollmentNotFound,
  ConcurrentModification,
} from "./cancel-enrollment-contract";
import type {
  CancelEnrollmentInput, CancelEnrollmentOutput,
} from "./cancel-enrollment-contract";

export interface Clock {
  now(): Date;
}

export class CancelEnrollment {
  constructor(
    private readonly repository: EnrollmentRepository,
    private readonly access: EnrollmentAccessPolicy,
    private readonly clock: Clock,
  ) {}

  async execute(
    input: CancelEnrollmentInput,
  ): Promise<CancelEnrollmentOutput> {
    const actor = input?.actor;
    if (
      !input ||
      !actor ||
      typeof input.enrollmentId !== "string" ||
      !input.enrollmentId.trim() ||
      typeof actor.subjectId !== "string" ||
      !actor.subjectId.trim() ||
      typeof actor.tenantId !== "string" ||
      !actor.tenantId.trim() ||
      !Array.isArray(actor.permissions) ||
      !actor.permissions.every((permission) =>
        typeof permission === "string"
      ) ||
      (actor.kind !== "LEARNER" && actor.kind !== "STAFF")
    ) {
      throw new InvalidUseCaseInput();
    }

    // Kiểm tra quyền gọi chức năng trước khi tra cứu resource.
    this.access.assertCanInvoke(actor);

    // Query đã scope theo tenant để giảm nguy cơ truy cập chéo tenant.
    const snapshot = await this.repository.findForTenant(
      input.enrollmentId,
      actor.tenantId,
    );
    if (!snapshot) throw new EnrollmentNotFound();

    // Kiểm tra quyền với đúng object, không chỉ role chung.
    this.access.assertCanAccess(actor, snapshot);

    if (snapshot.status === "CANCELLED") {
      return {
        outcome: "ALREADY_CANCELLED",
        enrollmentId: snapshot.id,
      };
    }

    const enrollment = new Enrollment(snapshot);
    enrollment.cancel(this.clock.now());

    const saved = await this.repository.cancelIfVersionMatches({
      enrollmentId: snapshot.id,
      tenantId: snapshot.tenantId,
      expectedVersion: snapshot.version,
    });
    if (!saved) throw new ConcurrentModification();

    return { outcome: "CANCELLED", enrollmentId: snapshot.id };
  }
}
~~~

Use Case điều phối đúng thứ tự: kiểm tra input, quyền gọi chức năng, tải resource trong tenant, quyền trên object, quy tắc Domain, rồi lưu có kiểm tra version. Nó không biết cách HTTP controller gửi actor hoặc adapter dùng SQL gì.

**Quyết định về thứ tự là một phần của bảo mật.** Function-level authorization được kiểm tra trước truy vấn để actor không có quyền không thể dùng endpoint làm công cụ dò tài nguyên. Object-level authorization được kiểm tra sau khi tải resource trong phạm vi tenant.

## 5. Truy cập tài nguyên an toàn: tenant scope và object-level permission

Một lỗi phổ biến là chỉ kiểm tra người gọi có role LEARNER rồi cho phép đọc Enrollment theo ID bất kỳ. Đây là dạng **Broken Object Level Authorization (BOLA/IDOR)**: biết hoặc đoán được ID không đồng nghĩa có quyền với object.

### 5.1. Scope truy vấn ngay tại repository

Repository nên nhận tenantId như một phần contract:

~~~ts
const row = await db.enrollment.findFirst({
  where: {
    id: enrollmentId,
    tenantId: actor.tenantId,
  },
});
~~~

Đối với thao tác của học viên, có thể thêm learnerId vào điều kiện truy vấn:

~~~ts
const row = await db.enrollment.findFirst({
  where: {
    id: enrollmentId,
    tenantId: actor.tenantId,
    learnerId: actor.subjectId,
  },
});
~~~

Truy vấn này giảm khả năng trả dữ liệu ngoài phạm vi, nhưng chỉ phù hợp nếu mọi loại actor được xử lý theo cùng quy tắc. Nếu nhân viên hỗ trợ có quyền truy cập theo permission, adapter cần một contract phù hợp với policy; không được âm thầm bỏ tenant filter.

### 5.2. 403 hay 404?

| Tình huống | Phản hồi thường phù hợp | Lý do |
| --- | --- | --- |
| Không có credential hoặc credential không hợp lệ | 401 | Chưa xác thực được actor |
| Actor không được phép gọi chức năng hủy | 403 | Từ chối quyền ở mức chức năng |
| Resource không tồn tại trong tenant | 404 | Không có tài nguyên trong phạm vi |
| Resource tồn tại nhưng thuộc người khác và không muốn tiết lộ | 404 | Che giấu sự tồn tại của object |
| Actor có quyền với object nhưng trạng thái không cho hủy | 409 hoặc 422 theo contract | Xung đột với điều kiện nghiệp vụ |

Không có một quy tắc bắt buộc rằng mọi object-level denial phải trả 404. Đây là lựa chọn bảo mật/API contract. Hệ thống phải nhất quán và tránh cho attacker phân biệt resource của tenant khác qua status, message hoặc timing.

### 5.3. Tránh resource enumeration

- Dùng ID đủ khó đoán là biện pháp phụ, không thay authorization.
- Truy vấn theo tenant và object scope.
- Chuẩn hóa response cho “không tồn tại” và “không được xem” khi cần che giấu.
- Không ghi thông tin nhạy cảm của resource vào lỗi public.
- Rate-limit các endpoint tra cứu ID và ghi nhận hành vi dò quét.

## 6. Điều kiện thực thi và race condition

Một Use Case có thể đọc trạng thái hợp lệ rồi bị một request khác thay đổi trước khi ghi. Đây là lỗi **time-of-check to time-of-use (TOCTOU)**.

~~~text
Request A: đọc Enrollment = CONFIRMED, version 4
Request B: hủy Enrollment, ghi version 5
Request A: dùng snapshot version 4 để cập nhật tiếp
~~~

Nếu adapter ghi không điều kiện, request A có thể ghi đè thay đổi của B. Kiểm tra ở Use Case vẫn cần thiết để đưa ra quyết định đúng, nhưng database phải bảo vệ điều kiện ở thời điểm ghi.

### 6.1. Conditional update bằng version

Ví dụ SQL:

~~~sql
UPDATE enrollments
SET status = 'CANCELLED',
    version = version + 1,
    cancelled_at = statement_timestamp()
WHERE id = :id
  AND tenant_id = :tenant_id
  AND version = :expected_version
  AND status IN ('PENDING', 'CONFIRMED')
  AND cancellation_deadline >= statement_timestamp();
~~~

Nếu số hàng được cập nhật bằng 0, dữ liệu đã biến đổi hoặc điều kiện không còn đúng. Adapter có thể trả conflict để Use Case/client tải lại trạng thái. Tên cột chỉ minh họa; migration và câu lệnh thực tế phải khớp schema.

Ví dụ dùng cú pháp PostgreSQL với statement_timestamp() để đánh giá deadline tại thời điểm câu lệnh chạy. Với database engine khác, thay bằng hàm thời gian và cơ chế conditional update tương ứng.

**Lưu ý:** nếu cần phân biệt resource bị xóa, sai tenant, hết hạn và version conflict, adapter có thể cần truy vấn/transaction bổ sung. Không suy luận nguyên nhân từ rowCount=0 nếu contract chưa đủ dữ liệu.

### 6.2. Quyền và điều kiện phải còn đúng trong thao tác ghi

Nếu quyền có thể bị thu hồi đồng thời, chỉ kiểm tra permission trong JWT lúc đầu có thể không đủ. Tùy yêu cầu, hệ thống cần:

- Token/claim có thời hạn ngắn và chấp nhận độ trễ thu hồi đã định nghĩa.
- Authorization Port kiểm tra quyền hiện tại.
- Gắn version/authorization epoch vào command và xác nhận trong transaction.
- Dùng policy snapshot hoặc lock phù hợp cho hành động nhạy cảm.

Không nên thêm cơ chế phức tạp nếu nghiệp vụ không đòi hỏi; cần ghi rõ **thời điểm quyền được đánh giá** và độ trễ thu hồi có thể chấp nhận.

## 7. Ánh xạ validation error ra API

Application và Domain không nên ném HTTP 403 hoặc 409. Inbound adapter chuyển lỗi có nghĩa thành status và response contract:

| Application error | HTTP mapping ví dụ |
| --- | ---: |
| InvalidUseCaseInput | 400 |
| ForbiddenAction | 403 |
| EnrollmentNotFound | 404 |
| CANCELLATION_WINDOW_CLOSED | 409 hoặc 422 |
| ENROLLMENT_NOT_CANCELLABLE | 409 |
| ConcurrentModification | 409 |

Ví dụ mapper:

~~~ts
import {
  InvalidUseCaseInput,
  ForbiddenAction,
  EnrollmentNotFound,
  ConcurrentModification,
} from "../../application/cancel-enrollment-contract";
import {
  EnrollmentRuleViolation,
} from "../../domain/enrollment";

type ApiProblem = {
  status: number;
  code: string;
  title: string;
};

export function mapCancelError(error: unknown): ApiProblem {
  if (error instanceof InvalidUseCaseInput) {
    return { status: 400, code: "INVALID_INPUT", title: "Yêu cầu không hợp lệ" };
  }
  if (error instanceof ForbiddenAction) {
    return { status: 403, code: "FORBIDDEN", title: "Không có quyền thực hiện" };
  }
  if (error instanceof EnrollmentNotFound) {
    return { status: 404, code: "ENROLLMENT_NOT_FOUND", title: "Không tìm thấy đăng ký" };
  }
  if (error instanceof ConcurrentModification) {
    return { status: 409, code: "ENROLLMENT_CHANGED", title: "Dữ liệu đã thay đổi" };
  }
  if (error instanceof EnrollmentRuleViolation) {
    return {
      status: 409,
      code: error.code,
      title: "Không thể hủy đăng ký ở trạng thái hiện tại",
    };
  }
  return { status: 500, code: "INTERNAL_ERROR", title: "Đã xảy ra lỗi" };
}
~~~

Đoạn mapper là ví dụ rút gọn; cần import các error type từ Application/Domain đúng vị trí và có logging nội bộ với correlation ID. Không đưa stack trace, SQL, token hoặc chi tiết resource của người khác vào response.

## 8. Kiểm thử validation tại Use Case

Unit test nên chứng minh cả **được phép** và **bị từ chối**, đồng thời kiểm tra không có side effect khi validation thất bại.

### 8.1. Fake repository nhỏ

~~~ts
import type { EnrollmentRepository } from
  "../src/application/enrollment-repository";
import type { EnrollmentSnapshot } from "../src/domain/enrollment";

class FakeEnrollmentRepository implements EnrollmentRepository {
  readonly cancelAttempts: Array<{
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }> = [];
  readonly lookups: Array<{ id: string; tenantId: string }> = [];
  result: EnrollmentSnapshot | null = null;
  saveResult = true;

  async findForTenant(id: string, tenantId: string) {
    this.lookups.push({ id, tenantId });
    return this.result;
  }

  async cancelIfVersionMatches(input: {
    enrollmentId: string;
    tenantId: string;
    expectedVersion: number;
  }) {
    this.cancelAttempts.push(input);
    return this.saveResult;
  }
}
~~~

Các test tiếp theo là phần nối tiếp trong cùng test file; chúng dùng các implementation và error type sau:

~~~ts
import { CancelEnrollment } from
  "../src/application/cancel-enrollment";
import { EnrollmentAccessPolicy } from
  "../src/application/enrollment-access-policy";
import {
  EnrollmentNotFound,
  ForbiddenAction,
  ConcurrentModification,
} from "../src/application/cancel-enrollment-contract";
~~~

### 8.2. Chủ sở hữu được hủy khi còn thời hạn

~~~ts
import { it, expect } from "vitest";

it("cho phép học viên hủy Enrollment của mình", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-20T00:00:00Z"),
    version: 4,
  };

  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  const result = await useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "learner-1",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  });

  expect(result.outcome).toBe("CANCELLED");
  expect(repository.cancelAttempts).toEqual([{
    enrollmentId: "enr-1",
    tenantId: "school-1",
    expectedVersion: 4,
  }]);
  expect(repository.lookups).toEqual([{
    id: "enr-1",
    tenantId: "school-1",
  }]);
});
~~~

### 8.3. Actor không sở hữu resource không thể hủy

~~~ts
it("che giấu Enrollment của học viên khác", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-owner",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-20T00:00:00Z"),
    version: 4,
  };
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "another-learner",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  })).rejects.toBeInstanceOf(EnrollmentNotFound);

  expect(repository.cancelAttempts).toHaveLength(0);
});
~~~

### 8.4. Không có quyền gọi chức năng thì không truy vấn resource

~~~ts
it("từ chối staff thiếu permission trước khi truy vấn", async () => {
  const repository = new FakeEnrollmentRepository();
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "staff-1",
      tenantId: "school-1",
      kind: "STAFF",
      permissions: [],
    },
  })).rejects.toBeInstanceOf(ForbiddenAction);

  expect(repository.lookups).toHaveLength(0);
  expect(repository.cancelAttempts).toHaveLength(0);
});
~~~

### 8.5. Hết hạn hoặc resource đã đổi phiên bản

~~~ts
it("từ chối khi thời hạn hủy đã qua", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-01T00:00:00Z"),
    version: 4,
  };
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "learner-1",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  })).rejects.toThrow("CANCELLATION_WINDOW_CLOSED");
  expect(repository.cancelAttempts).toHaveLength(0);
});

it("báo conflict khi version đã thay đổi", async () => {
  const repository = new FakeEnrollmentRepository();
  repository.result = {
    id: "enr-1",
    tenantId: "school-1",
    learnerId: "learner-1",
    status: "CONFIRMED",
    cancellationDeadline: new Date("2026-12-20T00:00:00Z"),
    version: 4,
  };
  repository.saveResult = false;
  const useCase = new CancelEnrollment(
    repository,
    new EnrollmentAccessPolicy(),
    { now: () => new Date("2026-12-10T00:00:00Z") },
  );

  await expect(useCase.execute({
    enrollmentId: "enr-1",
    actor: {
      subjectId: "learner-1",
      tenantId: "school-1",
      kind: "LEARNER",
      permissions: [],
    },
  })).rejects.toBeInstanceOf(ConcurrentModification);
});
~~~

Fake kiểm tra quyết định của Use Case. Nó không chứng minh database thực hiện conditional update đúng; điều đó cần integration test.

## 9. Kiểm thử authorization và tenant isolation ở adapter thật

Với database test, cần tạo ít nhất hai tenant và hai học viên:

| Actor | Enrollment | Kết quả mong đợi |
| --- | --- | --- |
| Learner A, tenant A | Của Learner A, tenant A | Được phép nếu trạng thái/thời hạn hợp lệ |
| Learner A, tenant A | Của Learner B, tenant A | Không tìm thấy hoặc bị che giấu |
| Learner A, tenant A | Của Learner A, tenant B | Không tìm thấy trong scope |
| Staff thiếu permission | Bất kỳ Enrollment | 403 trước khi tra cứu |
| Staff có permission đúng tenant | Enrollment trong tenant được cấp | Được phép theo policy |
| Staff có permission nhưng tenant khác | Enrollment ngoài tenant | Không được truy cập |

Integration test phải xác nhận cả **response** lẫn **database state** sau request bị từ chối: không thay đổi status, version, audit record hoặc outbox event.

### 9.1. Conditional update phải chạy trên database thật

Một test concurrency nên:

1. Seed Enrollment version 4 ở trạng thái CONFIRMED.
2. Đọc snapshot hai lần cho hai request cùng actor.
3. Request A lưu trạng thái CANCELLED với expectedVersion 4 và thành công.
4. Request B cố lưu snapshot cũ với expectedVersion 4 và phải thất bại.
5. Đọc lại database và xác nhận status CANCELLED, version chỉ tăng một lần.

Không dùng fake Map để kết luận về row lock, transaction isolation hoặc SQL affected-row semantics.

## 10. Các trường hợp cần phân tích kỹ

| Trường hợp | Câu hỏi thiết kế |
| --- | --- |
| Actor có role nhưng không sở hữu object | Có quyền theo role hay cần permission object-level? |
| Resource ở tenant khác | Có trả 404 để che giấu không? |
| Resource bị xóa giữa lúc đọc và ghi | Adapter báo not found hay conflict? |
| Permission bị thu hồi khi request đang chạy | Quyền được đánh giá tại thời điểm nào? |
| Hai request cùng hủy | Lần hai trả ALREADY_CANCELLED hay conflict? |
| Domain rule đúng lúc đọc nhưng sai lúc ghi | Conditional update/transaction bảo vệ ra sao? |
| Dependency kiểm tra quyền bị lỗi | Fail closed; không coi lỗi như quyền được cấp |
| Admin thao tác thay học viên | Có audit actor thực hiện và subject bị tác động không? |

### 10.1. Fail closed khi không xác minh được quyền

Nếu Authorization Port hoặc identity provider không thể xác minh quyền hiện tại, không được mặc định cho phép hành động. Tùy chính sách vận hành, Use Case/API có thể trả lỗi dependency unavailable; điều quan trọng là **không diễn giải lỗi kiểm tra quyền thành quyền được cấp**.

### 10.2. Quyền thay mặt và audit

Khi staff hủy thay học viên, cần phân biệt:

- **Actor:** staff thực hiện hành động.
- **Subject/resource owner:** học viên chịu tác động.
- **Permission:** quyền cho phép staff thực hiện thao tác thay mặt.
- **Audit:** ai thực hiện, trên resource nào, khi nào, theo lý do hoặc ticket nào nếu chính sách yêu cầu.

Không thay subjectId của actor thành learnerId của chủ Enrollment để làm cho policy pass. Giữ hai danh tính riêng trong Application input và audit event.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ xác thực token rồi tin mọi ID | IDOR/BOLA | Authorization theo object và tenant |
| Chỉ kiểm tra role chung | Người dùng cùng role truy cập dữ liệu của nhau | Kiểm tra ownership hoặc permission cụ thể |
| Lấy tenantId từ request body | Cross-tenant access | Lấy tenant từ principal đã xác thực |
| Chỉ kiểm tra quyền ở frontend | Client có thể gọi API trực tiếp | Kiểm tra tại server-side Use Case/boundary |
| Đặt business rule trong controller | UI khác có thể bỏ qua quy tắc | Đưa invariant vào Domain |
| Trả 403/404 thiếu nhất quán | Rò rỉ sự tồn tại resource | Công bố chính sách che giấu rõ |
| Đọc rồi ghi không version/condition | TOCTOU, lost update | Conditional write/optimistic concurrency |
| Khi authorization service lỗi thì cho qua | Fail open | Fail closed, báo lỗi có kiểm soát |
| Dùng fake để chứng minh SQL constraint | Test tạo cảm giác an toàn giả | Integration test với database thật |
| Dùng message exception làm API contract | Client phụ thuộc text nội bộ | Error code/type ổn định và mapper |

## 12. Checklist review validation tại Use Case

- [ ] Input contract được kiểm tra trước khi sử dụng; request parsing nằm ở inbound adapter.
- [ ] Actor được tạo từ authentication đã xác minh, không lấy identity từ body/query.
- [ ] Function-level permission được kiểm tra trước truy vấn khi phù hợp.
- [ ] Truy vấn resource luôn được scope theo tenant/authorization context.
- [ ] Object-level access được kiểm tra trên resource cụ thể.
- [ ] Chính sách 403/404 được chọn nhất quán và không tiết lộ dữ liệu ngoài phạm vi.
- [ ] Domain Entity bảo vệ trạng thái và điều kiện thực thi.
- [ ] Ghi dữ liệu có version/conditional update để chống TOCTOU.
- [ ] Lỗi dependency khi xác minh quyền không được coi là allow.
- [ ] Không có side effect khi input, quyền hoặc business rule bị từ chối.
- [ ] Audit phân biệt actor, subject và resource khi thao tác thay mặt.
- [ ] Unit tests bao phủ allowed/denied, tenant, ownership, deadline và conflict.
- [ ] Integration tests xác minh tenant isolation và conditional write trên database thật.
- [ ] Error mapper không lộ stack, SQL, token hoặc resource ngoài quyền.

## 13. Bài tập thực hành

Một API cho phép học viên xem và hủy đăng ký. Controller hiện tại chỉ kiểm tra token tồn tại, sau đó lấy enrollmentId từ URL và gọi repository:

~~~ts
// CỐ Ý SAI
app.delete("/enrollments/:id", async (req, res) => {
  if (!req.headers.authorization) {
    return res.sendStatus(401);
  }
  await db.enrollment.delete({ where: { id: req.params.id } });
  return res.sendStatus(204);
});
~~~

**Yêu cầu:**

1. Liệt kê các rủi ro authentication, function-level authorization, object-level authorization và tenant isolation.
2. Thiết kế AuthenticatedActor được tạo sau xác minh credential.
3. Viết Application input, EnrollmentAccessPolicy và Domain rule cho thời hạn hủy.
4. Thiết kế EnrollmentRepository với truy vấn theo tenant và save có expectedVersion.
5. Viết Use Case kiểm tra quyền trước, tải resource trong scope, kiểm tra ownership rồi mới thực hiện business rule.
6. Chọn trường hợp trả 403 và trường hợp trả 404; giải thích nguy cơ resource enumeration.
7. Viết unit tests cho owner, non-owner, staff thiếu permission, tenant khác, hết hạn và concurrent modification.
8. Viết integration test dùng hai tenant và hai học viên, xác nhận request bị từ chối không thay đổi database.
9. Thiết kế conditional update để hai request cùng hủy không ghi đè nhau.
10. Nêu cách audit khi staff được phép hủy thay học viên và cách xử lý khi authorization service tạm unavailable.

**Gợi ý tự đánh giá:** token hợp lệ chỉ cho biết ai đang gọi. Quyền với một chức năng không tự động cấp quyền với mọi object. Quy tắc trạng thái thuộc Domain, còn quyền và phạm vi truy cập được Use Case điều phối. Một lần kiểm tra thành công khi đọc không đủ nếu điều kiện có thể thay đổi trước lúc ghi.

## 14. Tổng kết

Validation tại Use Case là điểm điều phối giữa **actor đã xác thực, quyền truy cập tài nguyên và điều kiện nghiệp vụ**. Inbound adapter xác minh credential và kiểm tra hình dạng request; Application kiểm tra quyền gọi chức năng, scope tenant và quyền trên object; Domain quyết định trạng thái có thể chuyển đổi; persistence adapter/database bảo vệ lần ghi trước concurrency.

Một Use Case an toàn không chỉ trả đúng kết quả khi mọi thứ hợp lệ. Nó còn từ chối đúng lúc, không làm lộ resource ngoài phạm vi, không tạo side effect khi validation thất bại và không ghi đè dữ liệu đã thay đổi. Kết hợp unit test với integration test về tenant isolation và conditional write giúp các ranh giới này được kiểm chứng mà vẫn giữ **Dependency Rule**.
