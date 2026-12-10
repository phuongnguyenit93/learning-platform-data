# Phân biệt domain event, application event và integration event theo phạm vi

## 1. Vì sao cần phân biệt các loại event?

Khi học viên đăng ký một khóa học, hệ thống có thể cần cập nhật trạng thái ghi danh, gửi xác nhận, làm mới màn hình tổng quan và thông báo cho hệ thống phân tích. Những công việc này có liên quan nhưng không cùng phạm vi:

- Mô hình nghiệp vụ cần ghi nhận sự kiện **Enrollment đã được đăng ký**.
- Ứng dụng có thể cần phát tín hiệu rằng **Use Case đăng ký đã hoàn tất** để phối hợp các bước nội bộ.
- Hệ thống khác cần nhận một hợp đồng ổn định để biết **một ghi danh đã được tạo**.

Nếu dùng một event object cho cả ba mục đích, Domain dễ phụ thuộc message broker, event công khai có thể lộ cấu trúc nội bộ, còn các handler khó xác định ai sở hữu semantics và retry.

Trong **Clean Architecture**, phân biệt event theo phạm vi giúp xác định nơi tạo, nơi xử lý, chiều phụ thuộc và độ tin cậy cần có. Domain giữ ngôn ngữ nghiệp vụ; Application điều phối công việc; adapter tích hợp chịu trách nhiệm vận chuyển sự kiện ra ngoài.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt Domain Event, Application Event và Integration Event theo mục đích, phạm vi và quyền sở hữu.
2. Chọn nơi tạo và xử lý event phù hợp với Dependency Rule.
3. Chuyển Domain Event thành Integration Event mà không công khai mô hình nội bộ.
4. Dùng transactional outbox để không mất event khi transaction commit.
5. Thiết kế consumer idempotent, xử lý giao hàng ít nhất một lần và thứ tự event.
6. Phân biệt event với command và phối hợp workflow dài hạn.
7. Kiểm thử event ở Domain, Application, adapter và contract boundary.

## 2. Ba loại event trả lời ba câu hỏi khác nhau

| Loại | Câu hỏi | Phạm vi | Ví dụ |
| --- | --- | --- | --- |
| **Domain Event** | Điều gì có ý nghĩa trong nghiệp vụ vừa xảy ra? | Domain/bounded context | EnrollmentRegistered |
| **Application Event** | Một bước hoặc hoạt động của ứng dụng vừa hoàn tất, cần phối hợp nội bộ nào? | Một ứng dụng | RegistrationUseCaseCompleted |
| **Integration Event** | Hệ thống khác cần biết sự thật hoặc thay đổi nào qua hợp đồng công khai? | Ranh giới giữa ứng dụng/service | EnrollmentRegisteredV1 |

Tên gọi Application Event không được mọi kiến trúc sử dụng giống nhau. Trong bài này, thuật ngữ được quy ước là **tín hiệu điều phối nội bộ ở cấp ứng dụng**, không phải sự thật nghiệp vụ độc lập và cũng không phải contract gửi sang hệ thống khác. Dự án nên ghi rõ quy ước này để tránh nhầm lẫn.

### 2.1. Domain Event: sự thật nghiệp vụ đã xảy ra

Domain Event:

- Diễn đạt bằng ngôn ngữ của domain, thường đặt tên ở thì quá khứ.
- Được phát sinh bởi aggregate/entity hoặc domain service khi một thay đổi nghiệp vụ hợp lệ xảy ra.
- Không chứa HTTP request, broker message, ORM record hoặc SDK bên ngoài.
- Thường bất biến; mô tả điều đã xảy ra, không phải yêu cầu điều gì phải xảy ra.
- Có phạm vi bounded context. Nó có thể được nhiều handler nội bộ quan tâm nhưng không mặc nhiên là public API.

Ví dụ: EnrollmentRegistered, EnrollmentCancelled, CourseCapacityReached.

### 2.2. Application Event: tín hiệu phối hợp nội bộ

Application Event:

- Được Application Use Case hoặc application workflow phát ra.
- Báo một bước xử lý của ứng dụng đã hoàn tất hoặc đạt một mốc điều phối.
- Có thể kích hoạt handler nội bộ, cập nhật read model, ghi nhận telemetry hoặc đánh thức một process manager.
- Không nên được coi là sự thật domain nếu nó chỉ mô tả chi tiết triển khai của Use Case.
- Không mặc nhiên được công bố cho service khác.

Ví dụ: RegistrationUseCaseCompleted, EnrollmentImportBatchProcessed. Các tên này nói về hoạt động của ứng dụng hoặc batch, không thay thế Domain Event EnrollmentRegistered.

Nếu một handler cần thực hiện một hành động cụ thể, hãy cân nhắc **command** thay vì đặt tên event như một mệnh lệnh. Ví dụ SendEnrollmentReceipt là yêu cầu thực hiện công việc; EnrollmentRegistered là sự thật đã xảy ra.

### 2.3. Integration Event: hợp đồng thông tin giữa các hệ thống

Integration Event:

- Được công bố qua message broker, webhook hoặc một cơ chế tích hợp khác.
- Có schema và semantics được consumer bên ngoài hiểu.
- Được version và quản lý khả năng tương thích.
- Chỉ công bố dữ liệu cần thiết; không serialize trực tiếp Domain Entity/Event.
- Cần delivery/retry/idempotency semantics được xác định rõ.

Ví dụ: EnrollmentRegisteredV1 với enrollmentId, courseId, tenantId và occurredAt. Consumer không cần biết aggregate nội bộ có bao nhiêu method hay ORM lưu các cột nào.

## 3. Cùng một hành động, ba phạm vi event

Khi Use Case đăng ký khóa học thành công:

~~~mermaid
flowchart TB
  UC["RegisterLearner Use Case"]
  AGG["Enrollment Aggregate"]
  DE["Domain Event: EnrollmentRegistered"]
  APP["Application Event: RegistrationUseCaseCompleted"]
  MAP["Integration Event Mapper"]
  OUTBOX["Transactional Outbox"]
  BROKER["Message Broker"]
  CONSUMER["Analytics / Notification Service"]
  UC --> AGG
  AGG --> DE
  DE --> UC
  UC --> APP
  DE --> MAP
  MAP --> OUTBOX
  OUTBOX --> BROKER
  BROKER --> CONSUMER
~~~

Luồng khái niệm:

1. Aggregate thay đổi trạng thái và ghi nhận Domain Event.
2. Use Case lưu aggregate và ghi Integration Event tương ứng vào outbox trong cùng transaction.
3. Sau khi commit, ứng dụng có thể phát Application Event nội bộ để phối hợp công việc trong process.
4. Outbox dispatcher gửi Integration Event đến broker; consumer xử lý theo contract.

Application Event không nhất thiết phải tồn tại nếu không có nhu cầu phối hợp nội bộ. Không tạo thêm event chỉ để có đủ ba loại. Một Domain Event có thể được xử lý trực tiếp bởi application handler; một số hệ thống không dùng Application Event riêng.

## 4. Domain Event thuộc Domain

Ví dụ Enrollment aggregate phát sinh sự kiện sau khi đăng ký hợp lệ:

~~~ts
// src/domain/enrollment.ts
export type EnrollmentRegistered = Readonly<{
  type: "EnrollmentRegistered";
  enrollmentId: string;
  learnerId: string;
  courseId: string;
  occurredAt: string;
}>;

export type EnrollmentDomainEvent = EnrollmentRegistered;

export class Enrollment {
  private pendingEvents: EnrollmentDomainEvent[] = [];

  private constructor(
    readonly id: string,
    readonly learnerId: string,
    readonly courseId: string,
    private status: "PENDING" | "CONFIRMED" | "CANCELLED",
  ) {}

  static register(input: {
    enrollmentId: string;
    learnerId: string;
    courseId: string;
    courseIsOpen: boolean;
    hasCapacity: boolean;
    occurredAt: Date;
  }): Enrollment {
    if (!input.courseIsOpen) throw new Error("COURSE_CLOSED");
    if (!input.hasCapacity) throw new Error("COURSE_FULL");

    const enrollment = new Enrollment(
      input.enrollmentId,
      input.learnerId,
      input.courseId,
      "PENDING",
    );
    enrollment.pendingEvents.push({
      type: "EnrollmentRegistered",
      enrollmentId: input.enrollmentId,
      learnerId: input.learnerId,
      courseId: input.courseId,
      occurredAt: input.occurredAt.toISOString(),
    });
    return enrollment;
  }

  domainEvents(): readonly EnrollmentDomainEvent[] {
    return [...this.pendingEvents];
  }

  clearDomainEvents(): void {
    this.pendingEvents = [];
  }
}
~~~

Đây là ví dụ rút gọn để minh họa việc aggregate ghi nhận event. Trong hệ thống thật, các điều kiện sức chứa và trạng thái khóa học phải được xác nhận an toàn với concurrency; không dựa vào một boolean cũ được đọc trước transaction. Event chỉ được tạo sau khi các invariant của aggregate được thỏa mãn.

Aggregate không tự gửi event lên broker. Nó chỉ ghi nhận sự kiện nghiệp vụ; Application/Unit of Work quyết định lưu và chuyển tiếp như thế nào.

### 4.1. Khi nào phát Domain Event?

Chỉ phát event khi một sự thật nghiệp vụ đã xảy ra. Nếu đăng ký bị từ chối vì hết chỗ, không phát EnrollmentRegistered. Nếu một yêu cầu được tiếp nhận để xử lý sau, có thể có một event khác như RegistrationRequestAccepted nếu đó là khái niệm domain thật sự.

Event nên bất biến và chứa facts cần thiết để handler hiểu sự kiện tại thời điểm xảy ra. Tránh lưu tham chiếu đến mutable Entity rồi để handler đọc trạng thái mới ở thời điểm xử lý; điều đó có thể làm sai ý nghĩa lịch sử.

## 5. Application Event thuộc Application

Application Event mô tả tiến trình của ứng dụng. Ví dụ, sau khi Use Case đăng ký hoàn tất, ứng dụng có thể phát tín hiệu để làm mới một read model nội bộ:

~~~ts
// src/application/events/registration-use-case-completed.ts
export type RegistrationUseCaseCompleted = Readonly<{
  type: "RegistrationUseCaseCompleted";
  enrollmentId: string;
  completedAt: string;
}>;

export interface ApplicationEventPublisher {
  publish(event: RegistrationUseCaseCompleted): Promise<void>;
}
~~~

Publisher là port của Application. Implementation có thể là in-process dispatcher, nhưng Application không import event emitter cụ thể của framework.

### 5.1. Application Event không phải Domain Event đổi tên

Hãy hỏi event đang mô tả điều gì:

- Enrollment được tạo thành công là sự thật nghiệp vụ → Domain Event.
- Use Case hoàn tất sau khi đã lưu và thực hiện các bước điều phối → Application Event.
- Một service khác cần biết enrollment đã tạo để cập nhật hệ thống của họ → Integration Event.

Một event có thể dẫn đến event khác, nhưng không phải mọi tầng đều cần một bản sao. Nếu không có consumer hoặc nhu cầu điều phối rõ, không cần phát Application Event chỉ vì đã có Domain Event.

### 5.2. Độ bền của Application Event

In-process Application Event thường chỉ tồn tại trong bộ nhớ. Nếu process dừng sau commit nhưng trước khi handler chạy, tín hiệu có thể mất. Vì vậy:

- Dùng cho phối hợp nội bộ không quan trọng hoặc có thể tái tạo khi phù hợp.
- Nếu handler phải chạy chắc chắn, lưu công việc cần thực hiện trong transaction/outbox hoặc workflow state bền vững.
- Không coi publish in-memory thành công là bảo đảm giao hàng bền vững.

Nếu công việc là một yêu cầu cụ thể cần được thực hiện, có thể mô hình hóa thành command/job có trạng thái và retry thay vì một event không có cơ chế phục hồi.

## 6. Integration Event là public contract

Không serialize Domain Event trực tiếp rồi gửi ra ngoài. Hãy tạo contract độc lập:

~~~ts
// src/application/integration/enrollment-registered-v1.ts
export type EnrollmentRegisteredV1 = Readonly<{
  eventId: string;
  eventType: "enrollment.registered";
  schemaVersion: 1;
  occurredAt: string;
  aggregateVersion?: number;
  tenantId: string;
  data: Readonly<{
    enrollmentId: string;
    courseId: string;
  }>;
}>;
~~~

Contract trên không công bố learnerId nếu consumer không cần nó. Nếu consumer cần subject identity, chỉ thêm định danh tối thiểu theo chính sách bảo vệ dữ liệu. Không đưa access token, email, số điện thoại hoặc toàn bộ aggregate snapshot vào event theo thói quen.

### 6.1. Mapping là ranh giới có chủ đích

~~~ts
import type { EnrollmentDomainEvent } from
  "../../domain/enrollment";
import type { EnrollmentRegisteredV1 } from
  "./enrollment-registered-v1";

export function toEnrollmentRegisteredV1(
  event: EnrollmentDomainEvent,
  metadata: {
    eventId: string;
    tenantId: string;
    aggregateVersion?: number;
  },
): EnrollmentRegisteredV1 {
  return {
    eventId: metadata.eventId,
    eventType: "enrollment.registered",
    schemaVersion: 1,
    occurredAt: event.occurredAt,
    aggregateVersion: metadata.aggregateVersion,
    tenantId: metadata.tenantId,
    data: {
      enrollmentId: event.enrollmentId,
      courseId: event.courseId,
    },
  };
}
~~~

Mapper có thể nằm trong Application integration boundary hoặc adapter tùy cách tổ chức module. Điều quan trọng là public contract không kéo Domain phụ thuộc transport/schema registry và việc thay đổi Domain không vô tình phá consumer.

### 6.2. Event envelope và payload

Envelope thường chứa metadata phục vụ vận chuyển và quan sát:

| Trường | Ý nghĩa |
| --- | --- |
| eventId | Định danh duy nhất để deduplicate |
| eventType | Tên loại event ổn định |
| schemaVersion | Phiên bản schema |
| occurredAt | Thời điểm sự kiện nghiệp vụ xảy ra |
| tenantId | Phạm vi tenant nếu consumer cần |
| correlationId | Liên kết các bước trong một hành trình |
| causationId | Định danh command/event dẫn đến event hiện tại |
| data | Payload nghiệp vụ tối thiểu |

Không phải event nào cũng cần mọi trường. Định nghĩa semantics và quyền truy cập của từng field; không dùng correlationId thay eventId để deduplicate.

## 7. Lưu trạng thái và outbox trong cùng transaction

Một lỗi thường gặp là lưu Enrollment rồi publish message ngay sau đó:

1. Database commit thành công.
2. Process crash trước khi publish.
3. Enrollment tồn tại nhưng hệ thống khác không bao giờ nhận event.

Chiều ngược lại cũng nguy hiểm: publish trước rồi transaction database rollback khiến consumer nhận một sự kiện về dữ liệu chưa từng được commit.

**Transactional Outbox** giải quyết khoảng hở này bằng cách lưu thay đổi nghiệp vụ và bản ghi cần publish trong cùng một transaction database.

~~~mermaid
sequenceDiagram
  participant U as Use Case
  participant DB as Database transaction
  participant O as Outbox dispatcher
  participant B as Broker
  U->>DB: Save Enrollment
  U->>DB: Insert Integration Event into outbox
  DB-->>U: Commit
  O->>DB: Read pending outbox rows
  O->>B: Publish event
  B-->>O: Acknowledge publish
  O->>DB: Mark row delivered
~~~

### 7.1. Port thể hiện transaction boundary

~~~ts
// src/application/registration-unit-of-work.ts
import { Enrollment } from "../domain/enrollment";
import type { EnrollmentRegisteredV1 } from
  "./integration/enrollment-registered-v1";

export interface RegistrationTransaction {
  saveEnrollment(enrollment: Enrollment): Promise<void>;
  appendOutbox(events: readonly EnrollmentRegisteredV1[]): Promise<void>;
}

export interface RegistrationUnitOfWork {
  execute<T>(
    work: (tx: RegistrationTransaction) => Promise<T>,
  ): Promise<T>;
}
~~~

Use Case phối hợp:

~~~ts
const enrollment = Enrollment.register(input);
const domainEvents = enrollment.domainEvents();
const integrationEvents = domainEvents.map((event) =>
  toEnrollmentRegisteredV1(event, {
    eventId: idGenerator.next(),
    tenantId: input.tenantId,
  })
);

await unitOfWork.execute(async (tx) => {
  await tx.saveEnrollment(enrollment);
  await tx.appendOutbox(integrationEvents);
});

// Chỉ clear event sau khi transaction đã commit thành công.
enrollment.clearDomainEvents();

await applicationEvents.publish({
  type: "RegistrationUseCaseCompleted",
  enrollmentId: enrollment.id,
  completedAt: clock.now().toISOString(),
});
~~~

Đây là pseudocode; trong implementation thật, Repository và Outbox phải dùng **cùng transaction/connection** do Unit of Work sở hữu. Nếu commit thất bại, không clear pending events như thể chúng đã được lưu. Nếu Application Event sau commit là công việc bắt buộc không được mất, hãy lưu nó bền vững trong outbox/workflow state thay vì chỉ publish in-memory.

Nếu in-process Application Event publisher ném lỗi sau commit, transaction nghiệp vụ đã thành công và không thể rollback bằng cách trả lỗi cho caller. Hãy quy định rõ đây là notification best-effort (ghi log/metric, không đổi kết quả Use Case) hay công việc bền vững phải được lưu trong outbox/workflow trước commit.

Event ID phải ổn định cho cùng một logical event. Dispatcher retry publish lại row outbox phải dùng nguyên eventId đã lưu. Nếu client retry command sau timeout không rõ commit, Application cần idempotency theo command key để trả kết quả đã ghi nhận, không tạo thêm Enrollment và event mới cho cùng một ý định.

### 7.2. Dispatcher và delivery semantics

Outbox dispatcher thường:

1. Đọc các row chưa gửi, có lock/claim để nhiều worker không xử lý trùng không kiểm soát.
2. Publish event kèm eventId.
3. Chỉ đánh dấu delivered sau khi broker xác nhận.
4. Retry lỗi tạm thời với backoff.
5. Theo dõi tuổi row pending, số lần thử và lỗi publish.

Nếu publish thành công nhưng process crash trước khi đánh dấu delivered, row có thể được gửi lại. Vì vậy outbox thường cung cấp **at-least-once delivery**, không phải exactly-once end-to-end.

## 8. Consumer phải idempotent

Consumer có thể nhận cùng event nhiều lần. Hãy dùng eventId và inbox/deduplication record trong cùng transaction với side effect nội bộ.

~~~ts
// src/adapters/messaging/registration-consumer.ts
import type { EnrollmentRegisteredV1 } from
  "../../application/integration/enrollment-registered-v1";

export interface ConsumerTransaction {
  inbox: {
    has(eventId: string): Promise<boolean>;
    record(eventId: string): Promise<void>;
  };
  analytics: {
    incrementEnrollmentCount(input: {
      tenantId: string;
      courseId: string;
    }): Promise<void>;
  };
}

export interface ConsumerUnitOfWork {
  execute<T>(work: (tx: ConsumerTransaction) => Promise<T>): Promise<T>;
}

export async function handleEnrollmentRegistered(
  event: EnrollmentRegisteredV1,
  uow: ConsumerUnitOfWork,
): Promise<void> {
  await uow.execute(async (tx) => {
    const alreadyHandled = await tx.inbox.has(event.eventId);
    if (alreadyHandled) return;

    await tx.analytics.incrementEnrollmentCount({
      tenantId: event.tenantId,
      courseId: event.data.courseId,
    });
    await tx.inbox.record(event.eventId);
  });
}
~~~

Nếu side effect là gọi một hệ thống ngoài transaction hiện tại, inbox một mình chưa đủ để đảm bảo atomicity. Hãy ghi một job/outbox tiếp theo hoặc dùng API đích hỗ trợ idempotency.

### 8.1. Thứ tự event

Broker có thể giao event trễ hoặc không đúng thứ tự toàn cục. Nếu consumer cần thứ tự theo aggregate:

- Gửi aggregateId làm partition key khi broker hỗ trợ.
- Có aggregateVersion/sequence trong contract.
- Consumer phát hiện version cũ, version kế tiếp bị thiếu hoặc event trùng.
- Quy định rõ xử lý gap: chờ, tải snapshot mới hoặc yêu cầu replay.

Không giả định event đến đúng thứ tự chỉ vì producer publish tuần tự.

## 9. Event, command và query không giống nhau

| Loại thông điệp | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Command | Yêu cầu một bên thực hiện việc gì | RegisterLearner, SendReceipt |
| Event | Thông báo một điều đã xảy ra | EnrollmentRegistered |
| Query | Yêu cầu đọc dữ liệu | GetEnrollmentDetails |

Command có người nhận/handler chịu trách nhiệm thực hiện; event mô tả sự thật và có thể có nhiều subscriber; query mong đợi dữ liệu trả về. Đặt tên event như mệnh lệnh dễ khiến consumer hiểu nhầm quyền sở hữu và semantics.

Ví dụ SendEnrollmentReceipt là command/job; EnrollmentRegistered là event có thể khiến notification workflow quyết định gửi receipt.

## 10. Sự kiện trong long-running workflow

Một quy trình có thể kéo dài nhiều phút hoặc nhiều ngày: đăng ký khóa học, chờ thanh toán, xác nhận chỗ, gửi thông báo. Không nên giữ một database transaction mở trong suốt quy trình.

Process manager/saga thường:

- Nhận Domain/Application/Integration Event.
- Lưu trạng thái workflow và correlation ID.
- Phát command tới bước tiếp theo.
- Xử lý event thành công/thất bại hoặc timeout.
- Retry bước tạm lỗi; dùng compensating action khi nghiệp vụ cho phép.

Ví dụ:

~~~mermaid
flowchart LR
  A["EnrollmentRegistered"] --> S["Registration Process Manager"]
  S --> C["RequestPayment"]
  C --> P["PaymentCaptured"]
  P --> E["ConfirmEnrollment"]
  E --> D["EnrollmentConfirmed"]
  P --> F["PaymentFailed"]
  F --> X["ReleaseReservedSeat"]
~~~

Process manager là Application orchestration, không phải Domain Entity khổng lồ chứa mọi trạng thái của nhiều bounded context. Mỗi bước cần state bền vững, timeout, retry và correlation. Compensation là hành động nghiệp vụ mới, không phải rollback một transaction đã commit từ lâu.

## 11. Versioning và quyền sở hữu schema

Integration Event là contract giữa các team/service. Trước khi thay schema:

- Thêm field tùy chọn có default/fallback rõ thường tương thích hơn xóa/đổi field.
- Không đổi nghĩa một field đang tồn tại mà giữ nguyên version.
- Consumer nên bỏ qua field không biết khi schema cho phép.
- Breaking change cần version mới hoặc migration plan có thời hạn.
- Có contract/schema tests trong CI và ví dụ payload được quản lý.
- Xác định team sở hữu event type và quy trình deprecation.

Domain Event nội bộ có thể đổi cùng Domain model nếu tất cả handler trong bounded context được cập nhật. Integration Event cần ổn định hơn vì consumer độc lập có thể triển khai chậm.

## 12. Bảo mật và dữ liệu trong event

Event có thể được lưu lâu trong outbox, broker, retry queue, DLQ và log. Vì vậy:

- Chỉ đưa dữ liệu consumer thật sự cần.
- Không gửi token, password, session cookie hoặc secret.
- Tránh payload chứa dữ liệu cá nhân nhạy cảm; dùng ID và truy vấn có authorization khi cần thêm dữ liệu.
- Phân quyền publish/subscribe theo event type và tenant.
- Có retention, encryption và quy trình xử lý DLQ.
- Không xem event bus là nơi mọi service được quyền đọc mọi dữ liệu.

Nếu consumer cần dữ liệu chi tiết, hãy cân nhắc gọi API có authorization hoặc phát một event riêng với payload tối thiểu đã được phê duyệt.

## 13. Kiểm thử theo phạm vi event

Mỗi test chứng minh một bảo đảm cụ thể:

| Test | Điều cần xác nhận |
| --- | --- |
| Domain unit | Event được ghi nhận đúng khi state transition hợp lệ; không có event khi bị từ chối |
| Application unit | Use Case map đúng Domain Event, gọi port đúng và không publish trước commit |
| Outbox integration | Aggregate và outbox cùng commit hoặc cùng rollback |
| Dispatcher integration | Publish retry được; duplicate delivery không làm mất dữ liệu |
| Consumer integration | Inbox và side effect commit nguyên tử; redelivery không áp dụng hai lần |
| Contract test | Schema Integration Event tương thích với consumer |
| Workflow test | Timeout, retry, compensation và event đến trễ được xử lý |

### 13.1. Domain unit test

~~~ts
import { it, expect } from "vitest";
import { Enrollment } from "../src/domain/enrollment";

it("ghi EnrollmentRegistered sau khi đăng ký hợp lệ", () => {
  const enrollment = Enrollment.register({
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    courseIsOpen: true,
    hasCapacity: true,
    occurredAt: new Date("2026-12-10T08:00:00Z"),
  });

  expect(enrollment.domainEvents()).toEqual([{
    type: "EnrollmentRegistered",
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    occurredAt: "2026-12-10T08:00:00.000Z",
  }]);
});

it("không phát event khi khóa học đã đóng", () => {
  expect(() => Enrollment.register({
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    courseIsOpen: false,
    hasCapacity: true,
    occurredAt: new Date("2026-12-10T08:00:00Z"),
  })).toThrow("COURSE_CLOSED");
});
~~~

### 13.2. Application test: outbox chỉ được ghi trong transaction

~~~ts
import { Enrollment } from "../src/domain/enrollment";
import type { EnrollmentRegisteredV1 } from
  "../src/application/integration/enrollment-registered-v1";
import type {
  RegistrationTransaction,
  RegistrationUnitOfWork,
} from "../src/application/registration-unit-of-work";

async function persistRegistration(
  unitOfWork: RegistrationUnitOfWork,
  enrollment: Enrollment,
  events: readonly EnrollmentRegisteredV1[],
): Promise<void> {
  await unitOfWork.execute(async (tx) => {
    await tx.saveEnrollment(enrollment);
    await tx.appendOutbox(events);
  });
}

it("lưu aggregate và integration event trong cùng unit of work", async () => {
  const calls: string[] = [];
  const unitOfWork = {
    execute: async <T>(
      work: (tx: RegistrationTransaction) => Promise<T>,
    ): Promise<T> => {
      calls.push("begin");
      const result = await work({
        saveEnrollment: async () => { calls.push("save"); },
        appendOutbox: async (events) => {
          calls.push("outbox:" + events.length);
        },
      });
      calls.push("commit");
      return result;
    },
  };

  const enrollment = Enrollment.register({
    enrollmentId: "enr-1",
    learnerId: "learner-1",
    courseId: "course-1",
    courseIsOpen: true,
    hasCapacity: true,
    occurredAt: new Date("2026-12-10T08:00:00Z"),
  });
  const event: EnrollmentRegisteredV1 = {
    eventId: "evt-1",
    eventType: "enrollment.registered",
    schemaVersion: 1,
    occurredAt: "2026-12-10T08:00:00.000Z",
    tenantId: "school-1",
    data: { enrollmentId: "enr-1", courseId: "course-1" },
  };
  await persistRegistration(unitOfWork, enrollment, [event]);
  expect(calls).toEqual(["begin", "save", "outbox:1", "commit"]);
});
~~~

Đây là test minh họa thứ tự gọi port. Integration test với database thật vẫn cần chứng minh rollback đồng thời khi save hoặc append outbox thất bại.

### 13.3. Consumer test: event trùng không áp dụng hai lần

~~~ts
import type { EnrollmentRegisteredV1 } from
  "../src/application/integration/enrollment-registered-v1";
import {
  handleEnrollmentRegistered,
  type ConsumerTransaction,
} from "../src/adapters/messaging/registration-consumer";

const eventFixture: EnrollmentRegisteredV1 = {
  eventId: "evt-1",
  eventType: "enrollment.registered",
  schemaVersion: 1,
  occurredAt: "2026-12-10T08:00:00.000Z",
  tenantId: "school-1",
  data: { enrollmentId: "enr-1", courseId: "course-1" },
};

it("bỏ qua event đã có trong inbox", async () => {
  const calls = { increment: 0, record: 0 };
  const uow = {
    execute: async <T>(
      work: (tx: ConsumerTransaction) => Promise<T>,
    ): Promise<T> =>
      work({
        inbox: {
          has: async () => true,
          record: async () => { calls.record += 1; },
        },
        analytics: {
          incrementEnrollmentCount: async () => {
            calls.increment += 1;
          },
        },
      }),
  };

  await handleEnrollmentRegistered(eventFixture, uow);
  expect(calls).toEqual({ increment: 0, record: 0 });
});

it("áp dụng event mới và ghi inbox trong cùng transaction", async () => {
  const calls = { increment: 0, record: 0 };
  const uow = {
    execute: async <T>(
      work: (tx: ConsumerTransaction) => Promise<T>,
    ): Promise<T> => work({
      inbox: {
        has: async () => false,
        record: async () => { calls.record += 1; },
      },
      analytics: {
        incrementEnrollmentCount: async () => {
          calls.increment += 1;
        },
      },
    }),
  };

  await handleEnrollmentRegistered(eventFixture, uow);
  expect(calls).toEqual({ increment: 1, record: 1 });
});
~~~

Fixture và transaction interface cần được khai báo theo codebase thực tế; test tập trung vào hành vi deduplication.

## 14. Anti-patterns thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Domain Entity publish trực tiếp lên Kafka | Domain phụ thuộc transport | Ghi Domain Event; adapter/outbox vận chuyển |
| Gửi Domain Event object ra ngoài | Lộ mô hình nội bộ, contract dễ vỡ | Map sang Integration Event |
| Gọi email/API trong aggregate | Side effect ngoài transaction, khó test | Handler/worker ở lớp ngoài |
| Dùng Application Event làm tên khác của mọi Domain Event | Không rõ ownership và semantics | Chỉ tạo khi có nhu cầu điều phối app riêng |
| Publish trước database commit | Consumer thấy dữ liệu chưa tồn tại | Transactional outbox |
| Commit xong rồi publish trực tiếp không bền vững | Mất event khi process crash | Outbox |
| Giả định exactly-once | Duplicate side effect | At-least-once + idempotent consumer |
| Consumer ACK trước khi commit | Mất công việc khi crash | Commit trước ACK |
| Không version integration schema | Consumer cũ bị hỏng | Versioning và contract tests |
| Dùng event thay cho command | Không rõ ai phải thực hiện hành động | Phân biệt notification và request |

## 15. Checklist review

- [ ] Domain Event mô tả sự thật nghiệp vụ đã xảy ra, được tạo từ Domain.
- [ ] Application Event chỉ tồn tại khi có nhu cầu phối hợp nội bộ rõ ràng.
- [ ] Integration Event là contract riêng, không serialize Domain Entity/Event trực tiếp.
- [ ] Tên, payload, owner và consumer của mỗi event đã được xác định.
- [ ] Domain/Application không phụ thuộc broker hoặc framework.
- [ ] State change và outbox record dùng cùng transaction.
- [ ] Dispatcher retry có giới hạn và theo dõi pending/failed event.
- [ ] Consumer deduplicate theo eventId trong cùng transaction với side effect.
- [ ] Ordering/version semantics được xác định khi consumer cần.
- [ ] Integration schema có version, compatibility và owner.
- [ ] Payload tối thiểu, không chứa credential/secret/dữ liệu không cần thiết.
- [ ] Có unit, outbox, consumer, contract và workflow tests phù hợp.

## 16. Bài tập thực hành

Một hệ thống đăng ký khóa học cần cập nhật read model, gửi email, đồng bộ dữ liệu phân tích và yêu cầu thanh toán. Hiện tại aggregate gọi trực tiếp broker và email client sau khi đổi trạng thái.

**Yêu cầu:**

1. Phân loại thông tin nào là Domain Event, Application Event, Integration Event, command hoặc query.
2. Thiết kế EnrollmentRegistered Domain Event và giải thích khi nào event được tạo.
3. Xác định Application Event nào thực sự cần cho workflow nội bộ; loại bỏ event chỉ lặp lại cùng một ý nghĩa.
4. Thiết kế EnrollmentRegisteredV1 contract chỉ chứa dữ liệu consumer cần.
5. Vẽ transaction lưu Enrollment và outbox, sau đó mô tả dispatcher.
6. Thiết kế inbox/deduplication cho analytics consumer.
7. Phân tích trường hợp publish thành công nhưng process crash trước khi đánh dấu outbox delivered.
8. Thiết kế process manager cho payment timeout/failure và compensation nếu cần.
9. Viết domain unit test, outbox integration test và consumer idempotency test.
10. Đề xuất versioning, retention, quyền publish/subscribe và dữ liệu được phép đưa vào event.

**Gợi ý tự đánh giá:** Domain chỉ ghi nhận sự thật nghiệp vụ; Application điều phối use case/workflow; Integration Event là hợp đồng công khai. Aggregate không gọi broker. Outbox giải quyết khoảng hở giữa commit và publish; consumer vẫn phải chịu duplicate delivery.

## 17. Tổng kết

**Domain Event, Application Event và Integration Event khác nhau chủ yếu ở phạm vi và trách nhiệm.** Domain Event diễn đạt sự thật trong mô hình nghiệp vụ. Application Event báo một bước điều phối nội bộ đã xảy ra. Integration Event công bố một contract ổn định cho hệ thống khác.

Giữ ranh giới này giúp Domain không phụ thuộc hạ tầng, Application điều phối workflow có chủ đích và adapter chịu trách nhiệm vận chuyển. Với transactional outbox, consumer idempotent, schema versioning và kiểm thử ở từng boundary, event-driven workflow có thể mở rộng mà vẫn giữ tính nhất quán và **Dependency Rule** của Clean Architecture.
