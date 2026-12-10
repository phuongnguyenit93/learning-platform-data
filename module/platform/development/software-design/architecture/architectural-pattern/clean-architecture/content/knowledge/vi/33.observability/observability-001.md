# Phân biệt quan sát kỹ thuật với audit có ý nghĩa nghiệp vụ

## 1. Hai câu hỏi khác nhau cần hai loại dữ liệu khác nhau

Một quản trị viên xuất bản khóa học. Đội vận hành cần biết request mất bao lâu, database có timeout không và service có lỗi hay không. Bộ phận hỗ trợ hoặc kiểm toán lại cần trả lời: **ai đã xuất bản khóa học nào, thuộc tenant nào, vào lúc nào và kết quả ra sao?**

Đó là hai mục đích khác nhau:

- **Quan sát kỹ thuật (observability)** giúp hiểu trạng thái và hành vi vận hành của hệ thống qua logs, metrics và traces.
- **Audit nghiệp vụ (business audit trail)** lưu lại những hành động có ý nghĩa về trách nhiệm, bảo mật, tuân thủ hoặc lịch sử nghiệp vụ.

Một log “POST /courses trả 200” không đủ để chứng minh ai đã thay đổi trạng thái khóa học. Ngược lại, một audit record “course.published” không cho biết database mất 4 giây hay request phải retry ba lần.

Trong Clean Architecture, application layer định nghĩa sự kiện/audit contract mà nghiệp vụ cần. Adapter ở vòng ngoài gửi log, metrics, trace và lưu audit vào hệ thống phù hợp. Entity không import logging SDK, tracing SDK hay database audit client.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt logs, metrics, traces và business audit.
2. Xác định hành động nào cần audit theo ý nghĩa nghiệp vụ và rủi ro.
3. Thiết kế audit record có actor, tenant, action, resource, outcome và correlation.
4. Đặt audit port tại application boundary và triển khai bằng adapter.
5. Bảo đảm thay đổi nghiệp vụ và audit quan trọng được ghi nhất quán.
6. Kiểm thử audit event, quyền riêng tư và khả năng truy vết.

## 2. So sánh observability và business audit

| Khía cạnh | Quan sát kỹ thuật | Audit nghiệp vụ |
| --- | --- | --- |
| Câu hỏi | Hệ thống hoạt động thế nào? | Ai đã làm gì, trên đối tượng nào và kết quả ra sao? |
| Dữ liệu | Log kỹ thuật, metric, span, exception | Actor, tenant, action, resource, outcome, reason, thời điểm |
| Đơn vị | Request, span, service, dependency, host | Hành động nghiệp vụ hoặc sự kiện bảo mật |
| Người dùng | Developer, SRE, vận hành | Hỗ trợ, quản trị, kiểm toán, điều tra bảo mật |
| Lưu trữ | Log/metrics/tracing backend, retention theo vận hành | Audit store/outbox, retention theo chính sách và quy định |
| Tính toàn vẹn | Có thể sampling, aggregate hoặc expire | Cần kiểm soát sửa/xóa, truy cập và lịch sử |
| Dữ liệu nhạy cảm | Tránh log payload/token/PII không cần thiết | Chỉ lưu dữ liệu cần chứng minh hành động, có kiểm soát truy cập |

### 2.1. Logs, metrics và traces

- **Logs** ghi sự kiện kỹ thuật có ngữ cảnh: lỗi kết nối database, retry, exception hoặc cảnh báo cấu hình.
- **Metrics** tổng hợp số đo theo thời gian: request rate, p95 latency, error rate, queue depth. Labels cần có tập giá trị hữu hạn.
- **Traces** nối các span của một request qua HTTP, use case, database và service ngoài bằng trace/correlation context.

Ví dụ log kỹ thuật:

~~~json
{
  "level": "error",
  "event": "database.query_failed",
  "service": "learning-api",
  "operation": "publish-course",
  "dependency": "course-store",
  "requestId": "req-7f21",
  "errorType": "ConnectionTimeout"
}
~~~

Ví dụ metric:

~~~text
http_server_request_duration_seconds{route="/courses/:id/publish",method="POST"}
http_server_requests_total{route="/courses/:id/publish",status="500"}
~~~

Ví dụ trace có span:

~~~text
HTTP POST /courses/:id/publish
  ├─ Authenticate                 5 ms
  ├─ PublishCourse use case       9 ms
  ├─ CourseRepository.save        7 ms
  └─ AuditOutbox.append            2 ms
~~~

Đây là dữ liệu vận hành. Nó không thay thế một bản ghi audit thể hiện actor đã xuất bản khóa học.

### 2.2. Ví dụ business audit

~~~json
{
  "eventType": "course.published",
  "occurredAt": "2026-12-10T09:30:00.000Z",
  "actor": { "type": "user", "id": "user-17" },
  "tenantId": "school-a",
  "action": "publish",
  "resource": { "type": "course", "id": "CLEAN-101" },
  "outcome": "succeeded",
  "correlationId": "req-7f21",
  "reasonCode": null
}
~~~

Audit record trả lời được ai, ở tenant nào, đã làm gì, trên đối tượng nào, kết quả ra sao và liên kết với request nào. Không cần lưu toàn bộ HTTP body hoặc access token để đạt mục đích này.

## 3. Quyết định hành động nào cần audit

Không phải mọi lần đọc dữ liệu đều cần một audit record. Nếu ghi audit cho mọi request health check hoặc mỗi lần tải ảnh, audit store sẽ lớn nhưng ít giá trị. Hãy xác định hành động theo ý nghĩa và rủi ro.

| Hành động | Có nên audit? | Lý do |
| --- | --- | --- |
| Xuất bản/ẩn khóa học | Có | Thay đổi trạng thái được người khác nhìn thấy |
| Cấp/thu hồi vai trò quản trị | Có | Thay đổi quyền truy cập |
| Xuất dữ liệu học viên | Thường có | Hành động truy cập/xử lý dữ liệu nhạy cảm |
| Thanh toán/hoàn tiền | Có | Ảnh hưởng tài chính và tranh chấp |
| Đăng nhập thất bại | Tùy chính sách bảo mật | Có thể là tín hiệu điều tra truy cập trái phép |
| GET ảnh thumbnail công khai | Thường không | Không tạo thay đổi hay quyết định quan trọng |
| Health check | Không | Tần suất cao, không phải hành động người dùng |

Một audit policy nên trả lời:

1. Sự kiện nào là bằng chứng cần giữ?
2. Actor có thể là user, service account hay system process?
3. Tenant và resource scope nào cần ghi?
4. Cần ghi cả thành công lẫn bị từ chối không?
5. Ai được đọc audit, trong bao lâu và theo quy trình nào?
6. Có cần chứng minh bản ghi không bị sửa hoặc xóa trái phép không?

Audit thất bại không nên bị đánh đồng với log kỹ thuật. Ví dụ, người dùng không có quyền xuất dữ liệu là một kết quả bảo mật có ý nghĩa; database timeout khi ghi audit lại là một lỗi hạ tầng.

## 4. Thiết kế audit record có schema ổn định

Một audit record nên có schema rõ ràng, có version để tiến hóa:

~~~ts
// src/application/ports/audit-recorder.ts
export type AuditActor = Readonly<{
  type: "user" | "service" | "system";
  id: string;
}>;

export type AuditOutcome = "succeeded" | "rejected";

export type AuditRecord = Readonly<{
  schemaVersion: 1;
  eventType: string;
  occurredAt: string;
  actor: AuditActor;
  tenantId: string;
  action: string;
  resource: Readonly<{
    type: string;
    id: string;
  }>;
  outcome: AuditOutcome;
  correlationId: string;
  reasonCode?: string;
  metadata?: Readonly<Record<string, string | number | boolean>>;
}>;

export interface AuditOutbox {
  append(record: AuditRecord): Promise<void>;
}
~~~

Các trường cốt lõi:

- **schemaVersion:** cho phép consumer đọc được nhiều phiên bản schema.
- **occurredAt:** thời điểm hành động theo clock đáng tin cậy của ứng dụng.
- **actor:** chủ thể thực hiện; không nhận actor ID từ body client.
- **tenantId:** phạm vi dữ liệu của hành động.
- **action/eventType:** tên ổn định, có quy ước đặt tên.
- **resource:** loại và ID đối tượng bị tác động.
- **outcome:** thành công hay bị từ chối.
- **correlationId:** liên kết với request/trace để điều tra.
- **reasonCode:** lý do nghiệp vụ có kiểm soát, không phải exception message tùy ý.
- **metadata:** chỉ chứa thuộc tính cần thiết, đã được allowlist.

Không đưa mật khẩu, token, cookie, thông tin thẻ, toàn bộ request body hoặc dữ liệu cá nhân không cần thiết vào audit. Tránh dùng message tự do làm event type; consumer nên dựa trên code ổn định.

## 5. Đặt audit contract ở application boundary

Application sở hữu port vì use case cần khả năng ghi nhận hành động có ý nghĩa nghiệp vụ. Adapter có thể lưu vào outbox SQL, audit service hoặc message broker.

Ví dụ use case xuất bản khóa học:

~~~ts
// src/application/use-cases/publish-course.ts
import type { AuditOutbox, AuditRecord } from "../ports/audit-recorder";

export interface CourseRepository {
  findById(tenantId: string, courseId: string): Promise<Course | null>;
  save(tenantId: string, course: Course): Promise<void>;
}

export interface UnitOfWork {
  execute<T>(work: () => Promise<T>): Promise<T>;
}

export interface Clock {
  now(): Date;
}

export type Course = {
  id: string;
  tenantId: string;
  status: "draft" | "published" | "closed";
  publish(): void;
};

export type PublishResult =
  | { kind: "published" }
  | { kind: "not_found" }
  | { kind: "invalid_state" };

export class PublishCourse {
  constructor(
    private readonly courses: CourseRepository,
    private readonly audit: AuditOutbox,
    private readonly unitOfWork: UnitOfWork,
    private readonly clock: Clock,
  ) {}

  execute(input: {
    actorId: string;
    tenantId: string;
    courseId: string;
    correlationId: string;
  }): Promise<PublishResult> {
    return this.unitOfWork.execute(async () => {
      const course = await this.courses.findById(
        input.tenantId,
        input.courseId,
      );
      if (!course) return { kind: "not_found" };

      if (course.status !== "draft") {
        const rejected: AuditRecord = {
          schemaVersion: 1,
          eventType: "course.publish_rejected",
          occurredAt: this.clock.now().toISOString(),
          actor: { type: "user", id: input.actorId },
          tenantId: input.tenantId,
          action: "publish",
          resource: { type: "course", id: input.courseId },
          outcome: "rejected",
          correlationId: input.correlationId,
          reasonCode: "COURSE_NOT_DRAFT",
        };
        await this.audit.append(rejected);
        return { kind: "invalid_state" };
      }

      course.publish();
      await this.courses.save(input.tenantId, course);

      const succeeded: AuditRecord = {
        schemaVersion: 1,
        eventType: "course.published",
        occurredAt: this.clock.now().toISOString(),
        actor: { type: "user", id: input.actorId },
        tenantId: input.tenantId,
        action: "publish",
        resource: { type: "course", id: input.courseId },
        outcome: "succeeded",
        correlationId: input.correlationId,
        metadata: { previousStatus: "draft", newStatus: "published" },
      };
      await this.audit.append(succeeded);
      return { kind: "published" };
    });
  }
}
~~~

Trong ví dụ, actor ID và tenant ID đến từ context đã xác thực/ủy quyền ở inbound adapter, không lấy từ payload tùy ý. Clock được inject để test không phụ thuộc thời gian thật. Application không biết audit được lưu bằng SQL hay gửi qua broker.

### 5.1. Vì sao dùng outbox trong cùng transaction?

Nếu cập nhật khóa học commit thành công nhưng ghi audit thất bại, lịch sử không còn phản ánh đầy đủ thay đổi. Nếu ghi audit trước rồi cập nhật khóa học thất bại, audit lại nói rằng hành động đã thành công dù trạng thái không đổi.

Với hành động cần audit đáng tin cậy, lưu thay đổi nghiệp vụ và outbox record trong **cùng transaction database**:

~~~mermaid
sequenceDiagram
  participant U as Use case
  participant T as Unit of Work
  participant C as Course repository
  participant O as Audit outbox
  participant D as Database
  U->>T: execute transaction
  U->>C: save published course
  C->>D: UPDATE courses
  U->>O: append audit event
  O->>D: INSERT audit_outbox
  T->>D: COMMIT
  Note over D: Course và outbox cùng commit
~~~

Outbox publisher gửi record đến audit store/broker sau commit. Publisher cần retry và consumer nên xử lý idempotent vì message có thể được gửi lại. Không nên gọi external audit API đồng bộ bên trong database transaction dài; việc đó giữ lock lâu và vẫn không tạo được atomic transaction xuyên hai hệ thống.

Điều kiện quan trọng: repository và outbox adapter phải dùng **cùng transaction context** do Unit of Work cung cấp. Chỉ đặt hai lời gọi trong một callback không tự động bảo đảm atomicity nếu mỗi adapter mở connection/transaction riêng.

## 6. Phân biệt audit record với domain event

Hai loại event có thể được tạo từ cùng một hành động nhưng có mục đích khác:

| | Domain event | Audit event |
| --- | --- | --- |
| Mục đích | Thông báo điều gì đã xảy ra trong domain để phần khác phản ứng | Lưu bằng chứng hành động có trách nhiệm |
| Consumer | Projection, workflow, integration handler | Hỗ trợ, kiểm toán, security investigation |
| Nội dung | Ngôn ngữ miền, đủ cho consumer | Actor, tenant, resource, outcome, correlation |
| Retention | Theo nhu cầu xử lý/event integration | Theo chính sách audit và pháp lý |
| Quyền sửa/xóa | Tùy event store/transport | Thường kiểm soát chặt, append-only hoặc có bằng chứng sửa đổi |

Ví dụ, CoursePublished có thể kích hoạt gửi thông báo và cập nhật catalog. Audit event course.published lưu ai xuất bản, cho tenant nào và thời điểm nào. Không mặc định mọi domain event đều là audit record; domain event có thể thiếu actor hoặc tenant, còn audit record cần metadata trách nhiệm.

## 7. Bảo vệ tính toàn vẹn và quyền riêng tư của audit

Audit chỉ hữu ích nếu người không có quyền không thể âm thầm sửa hoặc xóa lịch sử.

- Dùng quyền database riêng: ứng dụng chỉ được append, không được tùy ý update/delete audit record.
- Giới hạn quyền đọc audit theo vai trò và mục đích; truy vấn audit cũng có thể cần audit.
- Đặt retention theo chính sách tổ chức và quy định áp dụng; không giữ vô thời hạn mặc định.
- Đồng bộ thời gian hệ thống và lưu timestamp UTC; không dùng timestamp làm thứ tự tuyệt đối khi có nhiều node.
- Dùng ID sự kiện duy nhất và correlation ID; consumer phải xử lý duplicate.
- Với yêu cầu chống sửa đổi cao, cân nhắc hash chain, chữ ký, lưu trữ WORM hoặc bản sao độc lập. Các cơ chế này cần quản lý khóa, kiểm tra integrity và quy trình vận hành; chỉ thêm cột hash không tự tạo được tamper-proof audit.
- Redact/allowlist metadata; không ghi raw payload hoặc secret.

Không dùng metric label chứa actor ID, tenant ID hoặc resource ID. Audit store có thể cần các ID này để truy vết, nhưng phải có kiểm soát truy cập, retention và query audit phù hợp. Hai hệ thống có chính sách dữ liệu khác nhau.

## 8. Kiểm thử use case tạo audit đúng nghĩa

Unit test xác nhận hành động thành công ghi đúng actor, tenant, resource, outcome và correlation ID:

~~~ts
import { describe, expect, it, vi } from "vitest";
import { PublishCourse } from
  "../src/application/use-cases/publish-course";
import type { Course } from
  "../src/application/use-cases/publish-course";

describe("PublishCourse audit", () => {
  it("ghi audit thành công cùng ngữ cảnh nghiệp vụ", async () => {
    const course: Course = {
      id: "CLEAN-101",
      tenantId: "school-a",
      status: "draft" as const,
      publish() {
        this.status = "published";
      },
    };
    const save = vi.fn(async () => {});
    const append = vi.fn(async () => {});
    const useCase = new PublishCourse(
      {
        async findById() { return course; },
        save,
      },
      { append },
      { async execute(work) { return work(); } },
      { now: () => new Date("2026-12-10T09:30:00.000Z") },
    );

    await expect(useCase.execute({
      actorId: "user-17",
      tenantId: "school-a",
      courseId: "CLEAN-101",
      correlationId: "req-7f21",
    })).resolves.toEqual({ kind: "published" });

    expect(save).toHaveBeenCalledWith("school-a", course);
    expect(append).toHaveBeenCalledWith(expect.objectContaining({
      eventType: "course.published",
      actor: { type: "user", id: "user-17" },
      tenantId: "school-a",
      action: "publish",
      resource: { type: "course", id: "CLEAN-101" },
      outcome: "succeeded",
      correlationId: "req-7f21",
      occurredAt: "2026-12-10T09:30:00.000Z",
    }));
  });

  it("không ghi audit thành công khi khóa học không tồn tại", async () => {
    const save = vi.fn();
    const append = vi.fn();
    const useCase = new PublishCourse(
      { async findById() { return null; }, save },
      { append },
      { async execute(work) { return work(); } },
      { now: () => new Date("2026-12-10T09:30:00.000Z") },
    );

    await expect(useCase.execute({
      actorId: "user-17",
      tenantId: "school-a",
      courseId: "MISSING",
      correlationId: "req-7f22",
    })).resolves.toEqual({ kind: "not_found" });

    expect(save).not.toHaveBeenCalled();
    expect(append).not.toHaveBeenCalled();
  });

  it("ghi lý do khi hành động bị từ chối theo policy", async () => {
    const course: Course = {
      id: "CLEAN-101",
      tenantId: "school-a",
      status: "published" as const,
      publish() {
        throw new Error("should not publish");
      },
    };
    const save = vi.fn();
    const append = vi.fn(async () => {});
    const useCase = new PublishCourse(
      { async findById() { return course; }, save },
      { append },
      { async execute(work) { return work(); } },
      { now: () => new Date("2026-12-10T09:30:00.000Z") },
    );

    await expect(useCase.execute({
      actorId: "user-17",
      tenantId: "school-a",
      courseId: "CLEAN-101",
      correlationId: "req-7f23",
    })).resolves.toEqual({ kind: "invalid_state" });

    expect(save).not.toHaveBeenCalled();
    expect(append).toHaveBeenCalledWith(expect.objectContaining({
      eventType: "course.publish_rejected",
      outcome: "rejected",
      reasonCode: "COURSE_NOT_DRAFT",
    }));
  });
});
~~~

Fake Unit of Work trong unit test chỉ chạy callback; nó **không chứng minh rollback transaction**. Đây là test hành vi use case và audit contract, không phải kiểm thử atomicity database.

## 9. Integration test tính nguyên tử của audit outbox

Với database test thật, cần kiểm tra nếu append audit thất bại thì thay đổi nghiệp vụ không được commit:

~~~ts
it("rollback thay đổi khóa học khi append audit outbox thất bại", async () => {
  await seedDraftCourse({
    tenantId: "school-a",
    courseId: "CLEAN-101",
  });
  const app = createApplication({
    database: testDatabase,
    auditOutbox: failingAuditOutbox,
  });

  await expect(app.publishCourse.execute({
    actorId: "user-17",
    tenantId: "school-a",
    courseId: "CLEAN-101",
    correlationId: "req-failure",
  })).rejects.toThrow("AUDIT_STORAGE_UNAVAILABLE");

  const stored = await testDatabase.findCourse("school-a", "CLEAN-101");
  expect(stored?.status).toBe("draft");
  expect(await testDatabase.countAuditOutbox("req-failure")).toBe(0);
});
~~~

Đây là pseudocode integration test: harness phải dùng cùng transaction connection cho course repository và outbox adapter; adapter test được cấu hình để lỗi khi append. Test cần xác nhận trạng thái database sau rollback, không chỉ kiểm tra mock được gọi.

## 10. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Coi access log là audit | Không biết actor/action/resource/outcome có ý nghĩa | Tạo audit schema riêng |
| Ghi audit bằng câu log tự do | Khó query, khó version và kiểm toán | Dùng event type và field có kiểu |
| Chỉ ghi thành công | Không thấy hành động nhạy cảm bị từ chối | Audit rejection theo policy khi phù hợp |
| Ghi audit trước/sau transaction riêng | Có thể thiếu hoặc sai lịch sử | Transactional outbox cùng transaction |
| Gọi audit service đồng bộ trong transaction | Giữ lock lâu, không atomic xuyên service | Outbox và publisher retry |
| Ghi toàn bộ request body | Rò token/PII và tăng chi phí | Allowlist field có mục đích |
| Cho ứng dụng quyền sửa/xóa audit | Có thể xóa dấu vết | Append-only permission, retention và integrity control |
| Dùng audit làm metric | Cardinality và truy vấn không phù hợp | Metrics tổng hợp; audit lưu từng hành động |
| Cho rằng unit test mock chứng minh atomicity | Không kiểm tra rollback thực | Integration test với database |

## 11. Quy trình thiết kế audit cho use case

1. Xác định hành động có ý nghĩa nghiệp vụ, bảo mật hoặc tuân thủ.
2. Định nghĩa actor, tenant, action, resource, outcome và reason code.
3. Xác định dữ liệu nào cần lưu và dữ liệu nào phải loại bỏ.
4. Đặt AuditOutbox/AuditRecorder port ở application boundary.
5. Lắp adapter tại composition root; dùng transaction/outbox nếu audit là yêu cầu bắt buộc.
6. Tạo log/metric/trace riêng cho sức khỏe vận hành và liên kết bằng correlation ID.
7. Xác định quyền đọc, append-only, retention và quy trình điều tra.
8. Unit test semantics và integration test transaction, persistence, access control.

### Checklist review

- Audit có trả lời được ai, làm gì, trên tài nguyên/tenant nào, khi nào và kết quả?
- Actor lấy từ identity đã xác thực, không từ body tùy ý?
- Event type, reason code và schema version ổn định?
- Audit record có correlation ID để nối với trace/log?
- Metadata đã allowlist và loại bỏ secret/PII không cần thiết?
- Thay đổi nghiệp vụ và audit quan trọng có cùng transaction/outbox?
- Publisher retry và consumer idempotent?
- Quyền đọc/ghi, retention và integrity có được xác định?
- Logs/metrics/traces có phục vụ vận hành mà không thay thế audit?

## 12. Bài tập vận dụng

**Tình huống A — Xuất dữ liệu học viên:** Hãy thiết kế audit record cho một quản trị viên xuất danh sách học viên. Những thông tin nào cần lưu để điều tra, và dữ liệu nào không nên sao chép vào audit?

**Tình huống B — Database timeout:** Request xuất bản khóa học timeout khi ghi outbox. Vì sao không nên trả thành công nếu trạng thái nghiệp vụ đã commit nhưng audit không có?

**Tình huống C — Điều tra request chậm:** Audit record cho biết ai xuất bản khóa học, nhưng không giải thích vì sao request mất 5 giây. Cần dùng dữ liệu nào?

**Gợi ý:** (A) actor, tenant, action, phạm vi export, outcome, timestamp và correlation ID; tránh lưu nội dung file/token; (B) nếu audit là bắt buộc, state và outbox phải atomic; (C) dùng trace, logs, metrics và profiler để xác định dependency/span chậm.

## 13. Kết luận

Quan sát kỹ thuật và audit nghiệp vụ bổ sung cho nhau nhưng không thay thế nhau. Logs, metrics và traces giúp đội kỹ thuật hiểu hệ thống vận hành; audit trail ghi lại hành động có ý nghĩa về trách nhiệm, bảo mật và lịch sử nghiệp vụ.

Trong Clean Architecture, application định nghĩa audit contract và use case tạo record có actor, tenant, action, resource, outcome cùng correlation ID. Adapter chịu trách nhiệm lưu trữ và phát hành; transactional outbox bảo đảm thay đổi quan trọng và audit được commit nhất quán. Giữ dữ liệu audit tối thiểu, có kiểm soát truy cập và kiểm thử bằng cả unit test lẫn integration test.
