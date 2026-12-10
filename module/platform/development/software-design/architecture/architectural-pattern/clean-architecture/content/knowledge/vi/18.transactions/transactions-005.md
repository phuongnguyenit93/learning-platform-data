# Giữ cùng ngữ cảnh giao dịch cho các adapter tham gia một đơn vị công việc

Trong Clean Architecture, một **đơn vị công việc** (*unit of work*, UoW) thường cần thay đổi nhiều dữ liệu **như một quyết định nghiệp vụ duy nhất**. Ví dụ thao tác **xác nhận đăng ký lớp học** phải đồng thời tăng số chỗ đã sử dụng, chuyển trạng thái đăng ký sang `CONFIRMED` và ghi một sự kiện vào bảng outbox. Nếu chỉ có hai bước đầu thành công, người học có thể được tính một chỗ nhưng không có đăng ký hợp lệ; nếu chỉ có bước ghi trạng thái thành công, lớp có thể vượt chỉ tiêu; nếu thiếu outbox, thông báo hoặc đồng bộ ngoài hệ thống có thể bị bỏ sót.

Cả ba thao tác có thể do **ba output adapter khác nhau** hiện thực. Khi đó, yêu cầu quan trọng không phải “mỗi repository có sử dụng transaction hay không”, mà là **tất cả thao tác thuộc cùng một đơn vị công việc có thực sự tham gia một ngữ cảnh giao dịch duy nhất hay không**. Với một cơ sở dữ liệu quan hệ, điều này thường có nghĩa **cùng transaction trên cùng kết nối/transaction client**, được bắt đầu, commit hoặc rollback **một lần ở ranh giới UoW**.

Nếu `EnrollmentRepository` tự mở và commit một transaction, sau đó `CapacityRepository` lại mở transaction khác, việc cả hai đều có `BEGIN/COMMIT` riêng **không** tạo ra một giao dịch chung. Lỗi ở bước cuối có thể để lại trạng thái nghiệp vụ dở dang.

Bài thuộc chương **Giao dịch** của module Clean Architecture. Mục tiêu là thiết kế **transaction boundary, Unit of Work, output port và adapter phối hợp** theo Dependency Rule: use case nêu các thay đổi phải nguyên tử; phía hạ tầng chọn cách quản lý connection, transaction, isolation và rollback; composition root nối các implementation. Người học sẽ phân biệt ngữ cảnh giao dịch với request context, hiểu các lỗi khi trộn nhiều database/session, thiết kế callback UoW có **quyết định commit/rollback rõ ràng**, thử nghiệm concurrency và nhận diện giới hạn khi giao tiếp dịch vụ ngoài.

## 1. “Cùng ngữ cảnh giao dịch” có nghĩa gì?

Đối với một transaction SQL thông thường, ngữ cảnh cần thiết gồm ít nhất:

- **Kết nối hoặc transaction handle đang hoạt động:** các statement của nhiều adapter phải được thực thi bằng handle **đã tham gia cùng transaction**.
- **Ranh giới vòng đời:** thời điểm bắt đầu, commit, rollback và giải phóng tài nguyên.
- **Chính sách isolation, timeout và lock:** các quyết định ảnh hưởng khả năng nhìn thấy dữ liệu và kiểm soát đồng thời.
- **Danh tính đơn vị công việc:** những thao tác nào thuộc cùng một quyết định nghiệp vụ, những thao tác nào độc lập.
- **Quy tắc lỗi:** khi nào rollback chắc chắn, khi nào đã commit, khi nào **chưa biết kết quả commit**.

Có thể hình dung:

```text
Một Place/Confirm use case
    |
    +-- UnitOfWork.run(callback)
          |
          +-- BEGIN trên transaction client T
          |
          +-- Enrollment adapter  ----          +-- Capacity adapter    -----+----> CÙNG client T / transaction T
          +-- Outbox adapter      ----/
          |
          +-- COMMIT hoặc ROLLBACK đúng một lần
```

**Ngữ cảnh giao dịch không đồng nghĩa** với:

| Khái niệm | Công dụng | Vì sao không thay transaction context? |
| --- | --- | --- |
| HTTP request context | Xác thực, header, locale, request lifecycle | Nhiều connection có thể được mở trong cùng HTTP request |
| Correlation/trace ID | Theo dõi hành trình xử lý | Cùng trace ID không buộc các statement commit cùng nhau |
| Idempotency key | Phân biệt lệnh lặp và chống tác dụng phụ trùng | Không tự tạo atomicity giữa hai bảng |
| Domain aggregate | Ranh giới bất biến và hành vi miền | Không tự mở/commit transaction vật lý |
| Một instance repository | Đóng gói khả năng đọc/ghi | Repository có thể tự xin connection mới cho mỗi method |
| Một DI scope/request | Chia sẻ object theo vòng đời ứng dụng | Scope DI chưa chắc chứa transaction đang mở |
| Một lời gọi `BEGIN` | Bắt đầu transaction **trên một kết nối** | Adapter khác dùng connection khác sẽ không tự nhập chung |
| Một Unit of Work abstraction | Định nghĩa ranh giới giao dịch cho chính sách | Chỉ có giá trị khi implementation bảo đảm mọi adapter tham gia đúng |

**Phát biểu kỹ thuật cần nhớ:** với PostgreSQL thông qua driver như `pg`, việc gọi `BEGIN` trên một `PoolClient` **không** làm các query gửi bằng `pool.query(...)` ở adapter khác tự động tham gia transaction đó.

## 2. Vì sao “mỗi adapter tự quản lý transaction” thường sai?

Giả sử code có ba lớp:

```typescript
// Ví dụ PHẢN DIỆN: mỗi method tự commit riêng
class EnrollmentRepository {
  async markConfirmed(id: string): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.updateEnrollment(id, "CONFIRMED");
    });
  }
}

class CapacityRepository {
  async claimSeat(offeringId: string): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.incrementReservedCount(offeringId);
    });
  }
}

class EventRepository {
  async addOutbox(event: object): Promise<void> {
    await this.db.transaction(async tx => {
      await tx.insertOutbox(event);
    });
  }
}
```

Một interactor gọi các method tuần tự:

```typescript
await capacity.claimSeat(offeringId);         // COMMIT A
await enrollments.markConfirmed(enrollmentId); // COMMIT B
await events.addOutbox(event);                 // COMMIT C?
```

Nếu `COMMIT C` thất bại, A và B đã xảy ra; **không thể rollback A và B bằng một `ROLLBACK` mới**. Nếu `COMMIT B` thất bại, sức chứa đã tăng nhưng đăng ký chưa được xác nhận. Nếu có concurrency, việc `incrementReservedCount` không kiểm tra điều kiện nguyên tử còn có thể làm vượt số chỗ.

### Dòng thời gian lỗi

```mermaid
sequenceDiagram
    participant UC as ConfirmEnrollment
    participant CAP as CapacityAdapter
    participant ENR as EnrollmentAdapter
    participant OUT as OutboxAdapter
    UC->>CAP: claimSeat()
    CAP->>CAP: BEGIN A / UPDATE / COMMIT A
    CAP-->>UC: OK
    UC->>ENR: markConfirmed()
    ENR->>ENR: BEGIN B / UPDATE / COMMIT B
    ENR-->>UC: OK
    UC->>OUT: enqueue(EnrollmentConfirmed)
    OUT--xUC: Lỗi trước COMMIT C
    Note over UC,OUT: A và B đã commit; rollback C không hoàn tác A/B
```

**Đây là lỗi thiết kế ranh giới transaction**, không phải chỉ thiếu `try/catch`. Một use case biết “các việc phải đi cùng nhau” cần một cơ chế để yêu cầu adapter tham gia **cùng** đơn vị công việc.

## 3. Suy ra ranh giới giao dịch từ bất biến nghiệp vụ

Ví dụ xuyên suốt là **xác nhận đăng ký một đợt mở lớp**. Các quy tắc sau là **giả định minh họa**:

**R1.** Chỉ đăng ký ở trạng thái `PENDING` có thể được chuyển sang `CONFIRMED`. `CANCELLED` không được xác nhận trực tiếp.

**R2.** Đợt lớp phải mở và còn chỗ. `confirmed_count` không bao giờ vượt `capacity`, kể cả khi nhiều request chạy đồng thời.

**R3.** Một đăng ký đã ở `CONFIRMED` không được tính thêm chỗ và không ghi thêm sự kiện khi có lời gọi lặp.

**R4.** Ba thay đổi **tăng `confirmed_count`**, **ghi `Enrollment.status = CONFIRMED`** và **thêm outbox event** phải **cùng commit hoặc cùng rollback**.

**R5.** Use case chỉ báo `CONFIRMED` sau khi commit đã được xác nhận. Nếu mất kết nối khi gửi COMMIT, không được tự khẳng định thất bại hoặc thành công.

**R6.** Email/message gửi đến bên ngoài **không** là một phần của transaction SQL; chỉ **outbox record** được ghi cùng transaction. Publisher chạy riêng và có thể gửi lặp, nên consumer cần idempotency nếu yêu cầu.

**R7.** Các đường ghi khác làm thay đổi sức chứa hoặc trạng thái đăng ký phải bảo vệ cùng bất biến; chỉ giữ transaction ở một use case không đủ nếu tác vụ khác bỏ qua quy tắc.

Từ đây có thể mô tả:

| Bước | Port phía trong cần | Bảo đảm bắt buộc |
| --- | --- | --- |
| Tải đăng ký để quyết định | `Enrollments.loadForConfirmation(id)` | Trạng thái ổn định cho đến cuối transaction hoặc có cơ chế phát hiện xung đột tương đương |
| Kiểm tra/chiếm một suất | `OfferingCapacity.tryClaimSeat(offeringId)` | Nguyên tử, không vượt `capacity`, chỉ khi đợt lớp mở |
| Lưu trạng thái đăng ký | `Enrollments.saveConfirmed(enrollment)` | Không ghi đè trạng thái/phiên bản mới hơn; nằm trong cùng transaction |
| Ghi sự kiện cần phát | `EnrollmentOutbox.append(event)` | Ghi vào cùng database transaction |
| Kết thúc đơn vị công việc | `EnrollmentUnitOfWork.run(work)` | **Một** commit/rollback bao trùm các bước trên |

Nếu chỉ chuyển trạng thái `Enrollment` mà không đụng các dữ liệu khác, một thao tác repository nguyên tử có thể đủ. **Không phải mọi use case đều cần một UoW abstraction phức tạp**. Ở đây UoW hữu ích vì **nhiều output adapter phải cùng tuân thủ một transaction boundary**.

## 4. Kiến trúc: chính sách định nghĩa “cùng nhau”, hạ tầng quyết định “bằng cách nào”

```mermaid
flowchart TD
    Actor["Nhân viên / input adapter"] --> UC["ConfirmEnrollment use case"]
    UC --> UOW["EnrollmentUnitOfWork (application port)"]
    UC --> Domain["Enrollment (domain)"]
    UOW --> Scope["EnrollmentTxScope (application contracts)"]
    Scope --> EnPort["EnrollmentPort"]
    Scope --> CapPort["OfferingCapacityPort"]
    Scope --> OutPort["EnrollmentOutboxPort"]
    PgUOW["PgEnrollmentUnitOfWork (infrastructure)"] --> UOW
    PgUOW --> EnImpl["PgEnrollmentAdapter"]
    PgUOW --> CapImpl["PgCapacityAdapter"]
    PgUOW --> OutImpl["PgOutboxAdapter"]
    EnImpl --> EnPort
    CapImpl --> CapPort
    OutImpl --> OutPort
    PgUOW --> DbClient["ONE PostgreSQL PoolClient"]
    EnImpl --> DbClient
    CapImpl --> DbClient
    OutImpl --> DbClient
    DbClient --> Db[("Một database transaction")]
    Root["Composition root"] --> PgUOW
    Root --> UC
```

Trong sơ đồ này, việc adapter gắn vào port là **quan hệ dependency inversion**. Hợp đồng `EnrollmentUnitOfWork` và các scope port nằm ở phía application; `PgEnrollmentUnitOfWork`, `PgEnrollmentAdapter` và `PoolClient` là các chi tiết phía ngoài.

Cách ghép dependency:

- Use case **không** import `pg`, `Prisma.TransactionClient`, `EntityManager` hay `TransactionScope` của ORM.
- Output port không cần trả raw connection cho use case.
- Infrastructure có thể tạo **ba adapter riêng** nhưng inject **cùng một transaction client** vào constructor của cả ba.
- Composition root chọn `PgEnrollmentUnitOfWork` và inject nó cho use case.
- Khi chuyển database, thay implementation và contract tests; **ý nghĩa R1–R7 không đổi** nếu thay adapter thực sự tương đương.

Một cách khác là port `UnitOfWork` cho phép gọi hành vi nguyên tử bao trùm toàn use case mà không lộ scope. Cách **callback nhận transaction-scoped ports** được chọn ở đây vì nó thể hiện rõ những adapter nào tham gia, dễ kiểm thử và tránh giấu trạng thái transaction trong global variable.

## 5. Phân biệt Unit of Work, repository transaction và transaction manager

Các khái niệm có liên quan nhưng không giống nhau:

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Unit of Work ở application boundary** | Nói rằng một nhóm thao tác cần một kết quả commit/rollback thống nhất | `EnrollmentUnitOfWork.run(...)` |
| **Transaction manager ở infrastructure** | Xin connection, bắt đầu/commit/rollback, xử lý isolation/error | `PgEnrollmentUnitOfWork` dùng `PoolClient` |
| **Transaction-scoped repository/gateway** | Thực thi từng khả năng qua **cùng transaction handle** | `PgEnrollmentAdapter(client)` |
| **Domain aggregate** | Bảo vệ chuyển trạng thái trong object | `enrollment.confirm()` |
| **Outbox port/adapter** | Ghi sự kiện cần phát **trong DB transaction** | `outbox.append(...)` |
| **Message publisher** | Đọc outbox và gửi sự kiện sau commit | Dispatcher/worker riêng |
| **Composition root** | Nối use case với UoW implementation | `new ConfirmEnrollment(pgUow, clock, ids)` |

**Không để mỗi repository tự commit.** Một repository có thể dùng transaction bên ngoài, hoặc làm chủ toàn bộ một **thao tác độc lập** nếu được thiết kế như vậy. Nhưng khi nó chỉ là một thành viên của UoW chung, quyền commit phải thuộc **transaction boundary chung**, không thuộc từng method của adapter.

### Mức bảo đảm và phạm vi

Trong ví dụ, cả enrollment, capacity và outbox **nằm trong cùng một PostgreSQL database**. Ta không tuyên bố rằng ba adapter bất kỳ đều có thể tham gia một transaction nếu chúng truy cập **ba database/dịch vụ độc lập**. Trường hợp phân tán cần hợp đồng khác, sẽ được phân tích riêng ở phần sau.

## 6. Domain model không biết transaction handle

Ví dụ TypeScript; các khối mã trong bài đại diện cho **những file riêng**. Domain không import SQL driver, ORM annotation hay transaction context.

```typescript
// domain/enrollments/Enrollment.ts

export type EnrollmentStatus =
  | "PENDING"
  | "CONFIRMED"
  | "CANCELLED";

export type EnrollmentState = Readonly<{
  id: string;
  offeringId: string;
  learnerId: string;
  version: number;
  status: EnrollmentStatus;
}>;

export class InvalidEnrollmentState extends Error {
  constructor(public readonly reason: string) {
    super(reason);
    this.name = "InvalidEnrollmentState";
  }
}

export class Enrollment {
  private constructor(
    public readonly id: string,
    public readonly offeringId: string,
    public readonly learnerId: string,
    public readonly version: number,
    private currentStatus: EnrollmentStatus
  ) {}

  static rehydrate(state: EnrollmentState): Enrollment {
    if (!state ||
        !state.id?.trim() ||
        !state.offeringId?.trim() ||
        !state.learnerId?.trim() ||
        !Number.isSafeInteger(state.version) ||
        state.version < 0 ||
        !["PENDING", "CONFIRMED", "CANCELLED"]
          .includes(state.status)) {
      throw new InvalidEnrollmentState("INVALID_ENROLLMENT_STATE");
    }

    return new Enrollment(
      state.id,
      state.offeringId,
      state.learnerId,
      state.version,
      state.status
    );
  }

  get status(): EnrollmentStatus {
    return this.currentStatus;
  }

  confirm(): void {
    if (this.currentStatus !== "PENDING") {
      throw new InvalidEnrollmentState("ONLY_PENDING_CAN_CONFIRM");
    }
    this.currentStatus = "CONFIRMED";
  }
}
```

`confirm()` bảo vệ **luật chuyển trạng thái**; nó không thực hiện `UPDATE` hay mở transaction. `version` được giữ từ snapshot để adapter kiểm tra optimistic concurrency. Factory `rehydrate` không tạo domain event mới chỉ vì bản ghi vừa được tải; event sẽ được tạo khi **hành vi xác nhận thật sự xảy ra**, rồi lưu vào outbox trong UoW.

Nếu domain cần nhiều invariant hơn, chẳng hạn học viên phải đạt môn tiên quyết, policy có thể được đưa vào domain service/use case. Điều đó không làm thay đổi nguyên tắc **cơ chế commit thuộc phía hạ tầng**.

## 7. Application contract: transaction scope và quyết định commit/rollback

Một API dạng `run(callback)` nghe đơn giản nhưng có một bẫy: **callback có thể trả kết quả từ chối nghiệp vụ mà không ném exception**. Nếu runner mặc định “callback resolve = commit”, một số thay đổi đã làm trước khi trả từ chối có thể bị commit ngoài ý muốn.

Ta chủ động định nghĩa kết quả callback:

- `COMMIT`: tác nhân đã đạt hậu điều kiện và mọi thao tác đã thành công; runner phải commit trước khi trả kết quả ra ngoài.
- `ROLLBACK`: use case quyết định **không áp dụng** thay đổi; runner rollback rồi trả kết quả nghiệp vụ như `CAPACITY_UNAVAILABLE`.
- Callback ném exception: runner rollback nếu chưa gửi COMMIT, sau đó chuyển lỗi ra error boundary.
- Không xác minh được kết quả COMMIT: trả một loại lỗi **outcome unknown**, không nói chắc thành công hay thất bại.

### 7.1. Các port tham gia cùng scope

```typescript
// application/enrollments/EnrollmentUnitOfWork.ts
import type { Enrollment }
  from "../../domain/enrollments/Enrollment";

export interface EnrollmentPort {
  // Trạng thái cho quyết định phải được bảo vệ đến cuối UoW,
  // bằng row lock hoặc cơ chế tương đương.
  loadForConfirmation(
    enrollmentId: string
  ): Promise<Enrollment | null>;

  // Chỉ lưu trạng thái CONFIRMED với version còn đúng.
  // Khi resolve, thao tác đã hoàn tất BÊN TRONG transaction;
  // chưa đồng nghĩa transaction tổng đã commit.
  saveConfirmed(enrollment: Enrollment): Promise<number>;
}

export interface OfferingCapacityPort {
  // Nguyên tử: chỉ claim khi đợt lớp mở và confirmed < capacity.
  // Không thay đổi counter nếu không có suất.
  tryClaimSeat(offeringId: string): Promise<"CLAIMED" | "UNAVAILABLE">;
}

export type EnrollmentConfirmedEvent = Readonly<{
  eventId: string;
  enrollmentId: string;
  offeringId: string;
  occurredAtEpochMs: number;
}>;

export interface EnrollmentOutboxPort {
  // Ghi bản ghi outbox trong CÙNG transaction hiện tại.
  append(event: EnrollmentConfirmedEvent): Promise<void>;
}

export type EnrollmentTxScope = Readonly<{
  enrollments: EnrollmentPort;
  capacity: OfferingCapacityPort;
  outbox: EnrollmentOutboxPort;
}>;

export type TransactionDecision<T> =
  | { action: "COMMIT"; value: T }
  | { action: "ROLLBACK"; value: T };

export function commit<T>(value: T): TransactionDecision<T> {
  return { action: "COMMIT", value };
}

export function rollback<T>(value: T): TransactionDecision<T> {
  return { action: "ROLLBACK", value };
}

export class TransactionOutcomeUnknown extends Error {
  constructor() {
    super("TRANSACTION_OUTCOME_UNKNOWN");
    this.name = "TransactionOutcomeUnknown";
  }
}

export interface EnrollmentUnitOfWork {
  run<T>(
    work: (
      scope: EnrollmentTxScope
    ) => Promise<TransactionDecision<T>>
  ): Promise<T>;
}
```

**Ngữ nghĩa quan trọng:** `saveConfirmed()` resolve chỉ xác nhận statement bên trong transaction chạy thành công; `run()` resolve sau nhánh `COMMIT` mới có thể hứa **toàn bộ đơn vị công việc đã commit**. Đừng hiểu success cục bộ của adapter là success toàn UoW.

Trong một ứng dụng có nhiều use case, có thể định nghĩa một `UnitOfWork` tổng quát hơn với các scope chuyên biệt. Điều cần tránh là một “siêu interface” buộc mọi use case phụ thuộc hàng chục repository không liên quan. Thiết kế theo **tập khả năng use case thực sự cần**.

### 7.2. Tại sao scope nên chỉ sống trong callback?

```typescript
// ĐÚNG: các adapter scoped chỉ được dùng trong callback
await uow.run(async scope => {
  const enrollment = await scope.enrollments
    .loadForConfirmation(enrollmentId);
  // ...
  return commit({ kind: "DONE" as const });
});

// SAI: giữ tham chiếu scoped adapter để gọi SAU khi transaction kết thúc
let leaked: EnrollmentTxScope | undefined;
await uow.run(async scope => {
  leaked = scope;
  return commit("done");
});
await leaked!.capacity.tryClaimSeat(offeringId); // transaction đã đóng
```

TypeScript chỉ chứng minh kiểu dữ liệu, **không tự chứng minh lifetime**. Infrastructure có thể thêm runtime guard để từ chối gọi adapter khi transaction hết hiệu lực, nhưng quy ước thiết kế quan trọng vẫn là **không trả/persist scope** ra ngoài callback. Không chạy tác vụ nền hay `setTimeout` sử dụng client được mượn từ UoW sau khi callback hoàn tất.

## 8. Use case điều phối ba adapter trong một đơn vị công việc

Kết quả ứng dụng:

```typescript
// application/enrollments/ConfirmEnrollment.ts
import { InvalidEnrollmentState }
  from "../../domain/enrollments/Enrollment";
import {
  type EnrollmentUnitOfWork,
  type TransactionDecision,
  TransactionOutcomeUnknown,
  commit,
  rollback
} from "./EnrollmentUnitOfWork";

export type ConfirmationResult =
  | { kind: "CONFIRMED"; enrollmentId: string; newVersion: number }
  | { kind: "ALREADY_CONFIRMED"; enrollmentId: string }
  | { kind: "NOT_FOUND" }
  | { kind: "NOT_PENDING" }
  | { kind: "CAPACITY_UNAVAILABLE" }
  | { kind: "INVALID_INPUT" }
  | { kind: "OUTCOME_UNKNOWN"; enrollmentId: string };

export interface EnrollmentEventIdGenerator {
  nextId(): string;
}

export interface Clock {
  nowEpochMs(): number;
}

export class ConfirmEnrollment {
  constructor(
    private readonly uow: EnrollmentUnitOfWork,
    private readonly ids: EnrollmentEventIdGenerator,
    private readonly clock: Clock
  ) {}

  async execute(input: {
    enrollmentId: string;
  }): Promise<ConfirmationResult> {
    if (!input.enrollmentId?.trim()) {
      return { kind: "INVALID_INPUT" };
    }

    try {
      return await this.uow.run(async scope => {
        const enrollment = await scope.enrollments
          .loadForConfirmation(input.enrollmentId);

        if (!enrollment) {
          return rollback({ kind: "NOT_FOUND" } as ConfirmationResult);
        }

        if (enrollment.status === "CONFIRMED") {
          // Lời gọi lặp không được tăng capacity lần nữa.
          return rollback({
            kind: "ALREADY_CONFIRMED",
            enrollmentId: enrollment.id
          } as ConfirmationResult);
        }

        if (enrollment.status !== "PENDING") {
          return rollback({ kind: "NOT_PENDING" } as ConfirmationResult);
        }

        // Luật miền chỉ cho PENDING -> CONFIRMED.
        enrollment.confirm();

        // Cả claim, save và outbox phải dùng một transaction.
        const claim = await scope.capacity.tryClaimSeat(
          enrollment.offeringId
        );
        if (claim === "UNAVAILABLE") {
          return rollback({
            kind: "CAPACITY_UNAVAILABLE"
          } as ConfirmationResult);
        }

        const newVersion = await scope.enrollments
          .saveConfirmed(enrollment);

        await scope.outbox.append({
          eventId: this.ids.nextId(),
          enrollmentId: enrollment.id,
          offeringId: enrollment.offeringId,
          occurredAtEpochMs: this.clock.nowEpochMs()
        });

        return commit({
          kind: "CONFIRMED",
          enrollmentId: enrollment.id,
          newVersion
        } as ConfirmationResult);
      });
    } catch (error: unknown) {
      if (error instanceof TransactionOutcomeUnknown) {
        return {
          kind: "OUTCOME_UNKNOWN",
          enrollmentId: input.enrollmentId
        };
      }

      if (error instanceof InvalidEnrollmentState) {
        // Lỗi state/invariant bất ngờ sau rehydrate:
        // không nên tự nói là đã từ chối nghiệp vụ có kiểm soát.
        throw error;
      }

      throw error; // Error boundary sẽ xử lý các lỗi chưa phân loại.
    }
  }
}
```

**Lưu ý:** phần xác thực nhân viên hoặc kiểm tra quyền thực hiện hành động được lược khỏi ví dụ để tập trung vào transaction. Trong hệ thống thật, input boundary phải nhận identity đáng tin và use case/policy phải kiểm tra quyền phù hợp **trước khi ghi**; không vì dùng chung transaction mà bỏ qua authorization.

### 8.1. Vì sao trả `ROLLBACK` khi “hết chỗ”?

Ta đã gọi `enrollment.confirm()` trên object trong bộ nhớ rồi thử `capacity.tryClaimSeat()`. Nếu không còn chỗ, UoW cần **rollback mọi thay đổi cơ sở dữ liệu**, và object đang ở scope sẽ bị bỏ đi. Trong ví dụ, nhánh `UNAVAILABLE` có thể chưa phát sinh write; dù vậy `ROLLBACK` là một cam kết rõ ràng rằng **không chấp nhận partial effect** nếu về sau đội phát triển thêm ghi audit hoặc giữ chỗ trước khi biết outcome.

Nếu callback trả `{ kind: "CAPACITY_UNAVAILABLE" }` mà runner commit mọi khi callback resolve, cách thay đổi nội bộ về thứ tự bước có thể biến lỗi nghiệp vụ thành **thay đổi dữ liệu đã commit**. Discriminated decision làm ranh giới rõ và dễ kiểm thử.

### 8.2. Điều gì xảy ra khi outbox lỗi?

Nếu `append()` ném exception **trước COMMIT**:

- UoW rollback phần claim capacity và lưu enrollment.
- Không thể có `CONFIRMED` nếu thiếu outbox record theo R4.
- Lỗi cần được error boundary xử lý; không biến thành `CAPACITY_UNAVAILABLE`.
- Nếu rollback/connection gặp sự cố, runner phải phân loại theo **bằng chứng về việc đã gửi COMMIT hay chưa**, không suy từ loại exception bất kỳ.

Nếu outbox lưu thành công nhưng COMMIT chưa được xác nhận vì mất mạng, kết quả là **`OUTCOME_UNKNOWN`**. Có thể cả ba bản ghi đã commit; không nên gọi lại các write bằng transaction mới mà không có chiến lược idempotency/đối soát phù hợp.

## 9. Infrastructure: cùng một `PoolClient` cho tất cả adapter

Với Node.js và driver `pg`, một `Pool` quản lý nhiều kết nối. Vì transaction gắn với **một connection**, khi bắt đầu UoW ta phải lấy **một `PoolClient`**, mở `BEGIN` trên nó rồi truyền **chính client đó** vào các adapter tham gia.

### 9.1. Transaction runner chịu trách nhiệm duy nhất về lifecycle

```typescript
// adapters/postgres/PgEnrollmentUnitOfWork.ts
import type { Pool, PoolClient } from "pg";
import {
  type EnrollmentUnitOfWork,
  type EnrollmentTxScope,
  type TransactionDecision,
  TransactionOutcomeUnknown
} from "../../application/enrollments/EnrollmentUnitOfWork";
import { PgEnrollmentAdapter } from "./PgEnrollmentAdapter";
import { PgCapacityAdapter } from "./PgCapacityAdapter";
import { PgOutboxAdapter } from "./PgOutboxAdapter";

export class PgEnrollmentUnitOfWork
  implements EnrollmentUnitOfWork {

  constructor(private readonly pool: Pool) {}

  async run<T>(
    work: (
      scope: EnrollmentTxScope
    ) => Promise<TransactionDecision<T>>
  ): Promise<T> {
    // MỘT lần acquire -> MỘT kết nối cho tất cả adapter.
    const client: PoolClient = await this.pool.connect();
    let phase:
      | "NEW"
      | "ACTIVE"
      | "COMMIT_SENT"
      | "FINISHED" = "NEW";
    let discardConnection = false;

    try {
      await client.query("BEGIN");
      phase = "ACTIVE";

      // Mọi adapter dùng CHÍNH CÙNG đối tượng client.
      const scope: EnrollmentTxScope = {
        enrollments: new PgEnrollmentAdapter(client),
        capacity: new PgCapacityAdapter(client),
        outbox: new PgOutboxAdapter(client)
      };

      const decision = await work(scope);

      if (decision.action === "ROLLBACK") {
        await client.query("ROLLBACK");
        phase = "FINISHED";
        return decision.value;
      }

      // Sau khi đã bắt đầu gửi COMMIT, lỗi kết nối có thể
      // khiến outcome không thể xác minh.
      phase = "COMMIT_SENT";
      await client.query("COMMIT");
      phase = "FINISHED";
      return decision.value;
    } catch (error: unknown) {
      if (phase === "COMMIT_SENT") {
        discardConnection = true;
        // Phân loại bảo thủ; driver thật có thể có bằng chứng
        // cho những lỗi rollback chắc chắn (ví dụ serialization).
        throw new TransactionOutcomeUnknown();
      }

      if (phase === "ACTIVE") {
        try {
          await client.query("ROLLBACK");
        } catch {
          discardConnection = true;
          // Không giấu lỗi ban đầu, đồng thời loại connection
          // có trạng thái transaction không còn đáng tin.
        }
      }
      throw error;
    } finally {
      client.release(discardConnection);
    }
  }
}
```

**Đọc kỹ ý nghĩa của code:**

- `BEGIN`/`COMMIT`/`ROLLBACK` **chỉ nằm trong UoW runner**; mỗi repository không được tự gọi `BEGIN` hoặc `COMMIT`.
- `new PgEnrollmentAdapter(client)`, `new PgCapacityAdapter(client)` và `new PgOutboxAdapter(client)` được tạo cho **cùng transaction**.
- Callback trả `ROLLBACK` thì runner gọi `ROLLBACK` **trước khi trả kết quả nghiệp vụ**.
- Callback trả `COMMIT` thì runner **chỉ trả value sau khi `COMMIT` resolve thành công**.
- Callback ném lỗi trong khi `phase === "ACTIVE"` thì runner cố gắng rollback. Connection có rollback lỗi sẽ bị loại thay vì tái sử dụng.
- Lỗi sau khi chuẩn bị/gửi `COMMIT` được **phân loại bảo thủ là outcome unknown**, vì lệnh có thể đã được DB xử lý dù client mất phản hồi.

Đây là **mã minh họa**. Một implementation production phải đặt deadline, cấu hình isolation, phân biệt SQLSTATE/driver error, kiểm soát trạng thái hỏng của connection, log/trace và xử lý việc pool acquire thất bại. Nếu driver xác nhận chắc chắn rằng COMMIT đã bị từ chối/rollback, hệ thống có thể phân loại chính xác hơn thay vì luôn báo unknown. **Không được khẳng định mọi exception từ `COMMIT` đều là rollback**.

### 9.2. Adapter tải/ghi đăng ký qua transaction client đã nhận

```typescript
// adapters/postgres/PgEnrollmentAdapter.ts
import type { PoolClient } from "pg";
import { Enrollment }
  from "../../domain/enrollments/Enrollment";
import type { EnrollmentPort }
  from "../../application/enrollments/EnrollmentUnitOfWork";

type EnrollmentRow = {
  enrollment_id: string;
  offering_id: string;
  learner_id: string;
  status_code: "PENDING" | "CONFIRMED" | "CANCELLED";
  version: string | number;
};

function checkedVersion(raw: string | number): number {
  const value = Number(raw);
  if (!Number.isSafeInteger(value) || value < 0) {
    throw new Error("INVALID_STORED_VERSION");
  }
  return value;
}

export class PgEnrollmentAdapter implements EnrollmentPort {
  constructor(private readonly client: PoolClient) {}

  async loadForConfirmation(id: string): Promise<Enrollment | null> {
    // FOR UPDATE bảo vệ quyết định về trạng thái của một
    // enrollment trước các writer tuân thủ cùng quy ước.
    const data = await this.client.query<EnrollmentRow>(
      "SELECT enrollment_id, offering_id, learner_id, " +
      "status_code, version FROM enrollments " +
      "WHERE enrollment_id = $1 FOR UPDATE",
      [id]
    );

    const row = data.rows[0];
    if (!row) return null;

    return Enrollment.rehydrate({
      id: row.enrollment_id,
      offeringId: row.offering_id,
      learnerId: row.learner_id,
      version: checkedVersion(row.version),
      status: row.status_code
    });
  }

  async saveConfirmed(enrollment: Enrollment): Promise<number> {
    if (enrollment.status !== "CONFIRMED") {
      throw new Error("ENROLLMENT_NOT_CONFIRMED_IN_DOMAIN");
    }

    const result = await this.client.query<{ version: string | number }>(
      "UPDATE enrollments SET status_code = 'CONFIRMED', " +
      "version = version + 1 " +
      "WHERE enrollment_id = $1 " +
      "AND version = $2 AND status_code = 'PENDING' " +
      "RETURNING version",
      [enrollment.id, enrollment.version]
    );

    const row = result.rows[0];
    if (!row) {
      // Có thể là writer không tuân thủ lock/version contract.
      // KHÔNG commit capacity increment đang staged.
      throw new Error("ENROLLMENT_CONCURRENT_WRITE_CONFLICT");
    }
    return checkedVersion(row.version);
  }
}
```

Ở đây `status_code` được lưu bằng cùng các giá trị với enum miền để đơn giản. Nếu schema dùng `P/C/X` hoặc ORM entity, **mapper thuộc adapter** phải giải mã và kiểm tra, không đưa loại row vào domain.

`FOR UPDATE` phù hợp với ví dụ PostgreSQL và cần được xem trong bối cảnh isolation/lock order; port chỉ hứa **một quyết định xác nhận không bị race**, không yêu cầu mọi database phải dùng câu SQL này. Khi gọi `saveConfirmed`, `UPDATE` nằm **trong transaction của UoW**, chưa commit riêng.

### 9.3. Capacity adapter cập nhật nguyên tử và không vượt chỉ tiêu

```typescript
// adapters/postgres/PgCapacityAdapter.ts
import type { PoolClient } from "pg";
import type { OfferingCapacityPort }
  from "../../application/enrollments/EnrollmentUnitOfWork";

export class PgCapacityAdapter implements OfferingCapacityPort {
  constructor(private readonly client: PoolClient) {}

  async tryClaimSeat(
    offeringId: string
  ): Promise<"CLAIMED" | "UNAVAILABLE"> {
    const result = await this.client.query<{ offering_id: string }>(
      "UPDATE course_offerings " +
      "SET confirmed_count = confirmed_count + 1 " +
      "WHERE offering_id = $1 AND is_open = TRUE " +
      "AND confirmed_count < capacity " +
      "RETURNING offering_id",
      [offeringId]
    );

    return result.rows[0] ? "CLAIMED" : "UNAVAILABLE";
  }
}
```

`UPDATE ... WHERE confirmed_count < capacity` bảo đảm **một thay đổi chỉ thành công nếu còn chỗ tại thời điểm ghi**, thay vì hai request cùng đọc “còn một chỗ” rồi đều tăng. Với bảng và khóa phù hợp, PostgreSQL khóa/đánh giá điều kiện khi update, nhờ vậy không vượt `capacity` theo quy tắc của câu lệnh.

`UNAVAILABLE` ở ví dụ **cố ý gộp** các tình huống đợt lớp không tồn tại, đã đóng hoặc hết chỗ. Nếu nghiệp vụ cần lý do riêng, port phải mô tả và adapter phải xác minh từng lý do trong cùng transaction; **không tự suy rằng update 0 row luôn có nghĩa “FULL”**.

### 9.4. Outbox adapter chỉ ghi DB, chưa gửi ra mạng

```typescript
// adapters/postgres/PgOutboxAdapter.ts
import type { PoolClient } from "pg";
import type {
  EnrollmentOutboxPort,
  EnrollmentConfirmedEvent
} from "../../application/enrollments/EnrollmentUnitOfWork";

export class PgOutboxAdapter implements EnrollmentOutboxPort {
  constructor(private readonly client: PoolClient) {}

  async append(event: EnrollmentConfirmedEvent): Promise<void> {
    await this.client.query(
      "INSERT INTO outbox_events " +
      "(event_id, aggregate_id, event_type, payload_json) " +
      "VALUES ($1, $2, $3, $4::jsonb)",
      [
        event.eventId,
        event.enrollmentId,
        "EnrollmentConfirmed",
        JSON.stringify(event)
      ]
    );
  }
}
```

Cùng một client được sử dụng cho ba adapter, vì vậy khi outbox insert ném lỗi, runner rollback cả increment capacity và update enrollment. Sự kiện chỉ được **đăng ký để phát** (outbox record), chứ chưa có bảo đảm email hoặc một broker consumer nhận nó.

### 9.5. Composition root ghép các thành phần

```typescript
// bootstrap/buildConfirmEnrollment.ts
import type { Pool } from "pg";
import { PgEnrollmentUnitOfWork }
  from "../adapters/postgres/PgEnrollmentUnitOfWork";
import {
  ConfirmEnrollment,
  type Clock,
  type EnrollmentEventIdGenerator
} from "../application/enrollments/ConfirmEnrollment";

export function buildConfirmEnrollment(deps: {
  pool: Pool;
  clock: Clock;
  eventIds: EnrollmentEventIdGenerator;
}): ConfirmEnrollment {
  const uow = new PgEnrollmentUnitOfWork(deps.pool);

  return new ConfirmEnrollment(
    uow,
    deps.eventIds,
    deps.clock
  );
}
```

Chỉ **composition root** và infrastructure import `pg`. Use case, domain và các output port không cần quan tâm bạn đang dùng PostgreSQL, SQLite, JPA hay framework web nào. Đây là điểm nối với **Dependency Rule**: chính sách phụ thuộc abstraction của chính nó, không phụ thuộc driver.

## 10. “Cùng một connection” vẫn phải đi cùng bảo đảm đúng

Cùng client là điều kiện thiết yếu trong ví dụ PostgreSQL, nhưng **chưa đủ** nếu adapter sử dụng sai ranh giới.

### 10.1. Không tự lấy connection mới bên trong adapter

```typescript
// SAI: một query thoát khỏi transaction của UoW
class BadPgCapacityAdapter {
  constructor(private readonly pool: Pool) {}

  async claimSeat(id: string): Promise<void> {
    await this.pool.query(
      "UPDATE course_offerings SET confirmed_count = " +
      "confirmed_count + 1 WHERE offering_id = $1",
      [id]
    );
  }
}
```

Ngay cả khi `PgEnrollmentUnitOfWork` đã mở `BEGIN`, lời gọi `pool.query` có thể mượn **connection khác** và auto-commit. Khi transaction chính rollback, capacity increment ngoài luồng vẫn còn.

**Cách đúng:** adapter transaction-scoped nhận `PoolClient` của UoW; không inject global `Pool` vào các method cần tham gia transaction. Cùng một object `Pool` được dùng để tạo client **không** đồng nghĩa các thao tác có cùng transaction.

### 10.2. Không mở transaction lồng nhau độc lập

Nếu `PgCapacityAdapter` tự gọi `BEGIN`/`COMMIT` trên một client khác, đó là transaction độc lập. Nếu cố gọi `BEGIN` trong transaction đã mở trên cùng client, ngữ nghĩa phụ thuộc DB/driver và không nên coi đó là transaction lồng độc lập.

Khi thật sự cần điểm quay lui bên trong một transaction, SQL `SAVEPOINT` có thể hỗ trợ rollback một phần **mà không kết thúc transaction ngoài**, nhưng cần API/hợp đồng rõ về lỗi và quyền sở hữu savepoint. **Savepoint không cho phép một adapter commit riêng phần thay đổi** trong cùng transaction.

### 10.3. Không đưa scope ra ngoài callback

`EnrollmentTxScope` chỉ hợp lệ trong vòng đời `run`. Nếu controller giữ scope vào session, gọi lại sau khi pool trả connection, hoặc chuyển nó cho một background job, có nguy cơ:

- Query chạy khi transaction đã đóng;
- Query chạy trên connection đã được sử dụng cho request khác;
- Lỗi “transaction already closed” hoặc tác dụng phụ xảy ra ngoài transaction;
- Kết quả test khác production do khác cách tái sử dụng connection.

Trong implementation production, có thể thêm token lifetime và kiểm tra **active flag** trước mỗi adapter operation; nhưng quan trọng nhất là **kiến trúc không cho thoát reference scoped**.

### 10.4. Không dùng `Promise.all` một cách ngẫu nhiên trên cùng transaction client

```typescript
// Không phải mô hình mặc định nên dùng trong một transaction:
await Promise.all([
  scope.enrollments.saveConfirmed(enrollment),
  scope.capacity.tryClaimSeat(offeringId),
  scope.outbox.append(event)
]);
```

Cùng một connection thường thực thi truy vấn theo cơ chế tuần tự của driver. `Promise.all` không biến transaction thành “ba lệnh đồng thời an toàn”; nó có thể khiến error ordering khó đoán, một promise khác vẫn đang chờ khi callback đã gặp lỗi, và thứ tự lock không được kiểm soát. Trong ví dụ, các thao tác **có phụ thuộc nghiệp vụ** nên được `await` theo thứ tự.

## 11. Định nghĩa đúng tiêu chí commit và rollback

### Bảng quyết định transaction

| Tình huống | Hành động UoW | Kết quả phía application |
| --- | --- | --- |
| Đăng ký không tồn tại | `ROLLBACK` | `NOT_FOUND` |
| Đã ở trạng thái `CONFIRMED` | `ROLLBACK`, không ghi thêm | `ALREADY_CONFIRMED` |
| Đã `CANCELLED` | `ROLLBACK` | `NOT_PENDING` |
| Capacity không còn chỗ | `ROLLBACK` | `CAPACITY_UNAVAILABLE` |
| Ghi enrollment và outbox đều thành công | `COMMIT`, rồi trả value | `CONFIRMED` sau commit |
| SQL lỗi trước khi gửi COMMIT | Cố gắng `ROLLBACK`, error boundary | Không khẳng định đã confirm |
| Transaction bị abort có bằng chứng (vd. serialization failure) | Rollback/retry theo chính sách | Có thể retry toàn UoW nếu an toàn |
| Mất phản hồi khi gửi COMMIT | Không biết commit thành công hay không | `OUTCOME_UNKNOWN`, đối soát |
| Broker/email thất bại sau commit | Không rollback DB đã commit | Outbox sẽ retry theo hợp đồng delivery |

**Giữ ngữ cảnh giao dịch không có nghĩa bắt mọi lỗi và rollback vĩnh viễn.** Với deadlock hoặc serialization failure đã xác nhận transaction abort, có thể thử lại **toàn bộ UoW** nếu các bước bên trong có thể thực thi lại an toàn và không chứa tác dụng phụ ngoài database. Với commit-unknown, **không được retry mù bằng lệnh tạo hiệu ứng mới**.

### Một lỗi tinh vi: callback trả lỗi nghiệp vụ nhưng runner vẫn commit

```typescript
// SAI nếu runner mặc định callback resolve => commit:
return uow.run(async scope => {
  await scope.capacity.tryClaimSeat(offeringId);
  if (someBusinessRuleFailed()) {
    return { kind: "REJECTED" };
  }
});

// ĐÚNG theo contract của ví dụ:
return uow.run(async scope => {
  await scope.capacity.tryClaimSeat(offeringId);
  if (someBusinessRuleFailed()) {
    return rollback({ kind: "REJECTED" as const });
  }
  return commit({ kind: "SUCCESS" as const });
});
```

Trong trường hợp thật, `someBusinessRuleFailed()` cần là một policy có định nghĩa, và mọi dữ liệu cần cho quyết định phải được đọc/khóa theo mức nhất quán phù hợp. Đoạn mã chỉ làm nổi bật **ngữ nghĩa commit-vs-rollback của callback**.

## 12. Concurrency, isolation và thứ tự lock

Một transaction chung giải quyết tính nguyên tử của nhiều bước, nhưng **không tự động giải quyết mọi race condition**. Cần thêm khóa/conditional update, uniqueness constraint hoặc isolation phù hợp với invariant.

### 12.1. Hai nhân viên xác nhận cùng một đăng ký

```mermaid
sequenceDiagram
    participant A as UoW A
    participant B as UoW B
    participant DB as PostgreSQL
    A->>DB: BEGIN; SELECT enrollment E FOR UPDATE
    DB-->>A: E=PENDING, lock E
    B->>DB: BEGIN; SELECT enrollment E FOR UPDATE
    Note over B,DB: B chờ lock E
    A->>DB: Claim seat; UPDATE E; INSERT outbox
    A->>DB: COMMIT
    DB-->>B: E=CONFIRMED sau khi lock được nhả
    B-->>B: ALREADY_CONFIRMED
    B->>DB: ROLLBACK
```

Chỉ transaction A chiếm một chỗ và ghi outbox. B không được tăng chỗ vì nó đọc lại đăng ký đã xác nhận sau khi chờ lock.

### 12.2. Hai đăng ký khác nhau tranh chỗ cuối

Hai UoW khác nhau có thể khóa hai enrollment riêng, sau đó cùng thực hiện:

```sql
UPDATE course_offerings
SET confirmed_count = confirmed_count + 1
WHERE offering_id = :offering_id
  AND is_open = TRUE
  AND confirmed_count < capacity
RETURNING offering_id;
```

Với transaction/locking thích hợp, chỉ một lời gọi claim thành công nếu còn đúng một suất. Lời gọi kia nhận `UNAVAILABLE` và rollback. **Không** dựa vào việc hai UoW cùng đọc `confirmed_count = capacity - 1` từ replica rồi tăng không điều kiện.

### 12.3. Isolation level và deadlock

- `READ COMMITTED` cùng các thao tác `FOR UPDATE`/conditional update và constraint thích hợp có thể đáp ứng invariant đơn giản trong ví dụ.
- `REPEATABLE READ` cho snapshot đọc mạnh hơn ở một số DB, nhưng không tự thay thế mọi lock/constraint của ghi.
- `SERIALIZABLE` có thể phát hiện các lịch thực thi không tuần tự hóa được và yêu cầu retry toàn transaction. **Không** coi việc chọn isolation cao nhất là giải pháp không cần kiểm thử.
- Nếu một workflow khác khóa `offering` rồi mới khóa `enrollment`, trong khi `ConfirmEnrollment` khóa `enrollment` rồi `offering`, có thể tạo **deadlock**. Nên thống nhất **thứ tự lock giữa các đường ghi** hoặc chấp nhận và xử lý deadlock retry.
- Transaction dài giữ lock lâu, tăng latency và giảm throughput. Không thực hiện HTTP call lâu hoặc chờ người dùng trong transaction.

**Mức isolation là lựa chọn của infrastructure để thực hiện bảo đảm application yêu cầu**, nhưng thay đổi isolation làm khác kết quả race/độ trễ thì phải được đánh giá bằng test và SLO phù hợp.

## 13. Outbox: nối tính nguyên tử DB với thông điệp bất đồng bộ

Một lỗi phổ biến:

```typescript
// SAI: không thể rollback email/broker bằng transaction DB
await uow.run(async scope => {
  await scope.enrollments.saveConfirmed(enrollment);
  await emailProvider.sendConfirmation(enrollment.learnerId);
  return commit("done");
});
```

Nếu gửi email thành công nhưng `COMMIT` thất bại, người dùng nhận thông báo về một trạng thái chưa tồn tại. Nếu DB commit rồi email lỗi, bạn cũng không thể rollback email mà người nhận đã đọc.

**Transactional outbox** giải quyết một phần:

1. Cập nhật enrollment, capacity và **outbox row** trong cùng database transaction.
2. Sau commit, một dispatcher độc lập đọc những outbox row chưa phát.
3. Dispatcher gửi message/email qua adapter ngoài.
4. Sau khi được xác nhận theo contract delivery, dispatcher đánh dấu đã xử lý.
5. Nếu worker crash sau khi gửi nhưng trước khi đánh dấu, message có thể được **gửi lại**; consumer/notification workflow cần dedupe nếu yêu cầu.

```mermaid
flowchart LR
    UC["ConfirmEnrollment UoW"] --> DB[("Một DB transaction")]
    DB --> ER["enrollments row"]
    DB --> CP["course_offerings counter"]
    DB --> OB["outbox_events row"]
    OB --> Worker["Outbox dispatcher sau commit"]
    Worker --> Broker["Message broker / notification"]
    Broker --> Consumer["Idempotent consumer"]
```

Outbox **không tạo transaction phân tán giữa DB và broker**. Nó bảo đảm dữ liệu nghiệp vụ và **ý định phát sự kiện** được lưu cùng nhau; delivery đến bên nhận thường là **at-least-once**, không phải exactly-once mặc định.

### Không phát event khi mới load entity

Nếu `Enrollment.rehydrate` hoặc mapper tự phát `EnrollmentConfirmed` khi gặp status `CONFIRMED`, mỗi lần đọc có thể tạo outbox row lặp. Domain event/outbox cần gắn với **chuyển trạng thái thật sự** được thực hiện trong use case, không với hoạt động đọc dữ liệu.

## 14. Commit-unknown: transaction context không giải quyết được mất phản hồi

Một tình huống:

```mermaid
sequenceDiagram
    participant UC as ConfirmEnrollment
    participant Runner as Pg UoW
    participant DB as PostgreSQL
    UC->>Runner: run(work)
    Runner->>DB: BEGIN
    Runner->>DB: UPDATE capacity + enrollment + INSERT outbox
    Runner->>DB: COMMIT
    DB->>DB: Commit đã hoàn tất
    DB--xRunner: Kết nối mất trước khi ACK tới client
    Runner-->>UC: TransactionOutcomeUnknown
    UC-->>UC: Trả OUTCOME_UNKNOWN, không khẳng định rollback
```

**Thực tế DB có thể đã commit**, nhưng ứng dụng không nhận được bằng chứng. Việc gọi `ROLLBACK` trên một kết nối mới không thể hoàn tác commit đã xảy ra.

### Xử lý đúng

- Trả một loại outcome **chưa xác minh**, ghi correlation ID và khóa định danh nghiệp vụ phù hợp để điều tra.
- Kiểm tra lại trạng thái trong một đường đọc đáng tin cậy hoặc tra cứu một **operation ledger/idempotency record** nếu cần chứng minh chính xác lệnh nào đã commit.
- Khi lệnh có khả năng nhận lại nhiều lần, thiết kế **idempotency key** và ghi kết quả/yêu cầu liên quan vào **cùng transaction**.
- Không để client tự tạo một lệnh mới chỉ vì thấy HTTP 503; với hệ thống có thao tác không dễ đảo ngược, cần hướng dẫn retry/đối soát rõ.
- Nếu UoW nhận được bằng chứng chắc chắn transaction không commit, mới phân loại “not committed” và cho phép retry an toàn theo hợp đồng.

**Ví dụ ConfirmEnrollment ở trên cung cấp idempotency theo trạng thái**: nếu retry thấy `CONFIRMED`, nó không tăng chỗ hoặc ghi outbox lần nữa. Tuy nhiên, điều đó **không nhất thiết chứng minh chính request ban đầu** đã thực hiện xác nhận, vì actor khác có thể đã thay đổi trước đó. Nếu cần replay kết quả **theo từng request**, hãy bổ sung `requestId`, fingerprint và bảng lưu outcome trong **cùng UoW**. Không đồng nhất “trạng thái cuối đã đúng” với “biết chắc lần gọi nào đã thành công”.

## 15. Explicit transaction scope hay ambient context?

Có hai hướng thiết kế thường gặp:

### 15.1. Explicit scope (đang dùng trong bài)

```typescript
await uow.run(async scope => {
  await scope.enrollments.loadForConfirmation(enrollmentId);
  await scope.capacity.tryClaimSeat(offeringId);
  // ...
  return commit(result);
});
```

Ưu điểm:

- Nhìn ngay trong code biết **adapter nào thuộc UoW**.
- Dễ thay fake scope trong unit test.
- Không cần ambient state/global mutable context.
- Không vô tình dùng repository root ngoài transaction nếu scope chỉ chứa adapter scoped.
- Transaction lifetime và quyết định rollback rõ ràng.

Nhược điểm: cần truyền scope trong callback; một số workflow nhiều lớp cần chuyển scope hoặc các khả năng scoped xuống những application service bên trong. Nên giữ việc truyền này theo **hợp đồng application**, không truyền raw database client vào domain.

### 15.2. Ambient context (AsyncLocalStorage, thread-local, DI transaction scope...)

Một số framework hỗ trợ lưu transaction hiện tại theo luồng thực thi:

```text
beginTransaction()
  +-- transaction context được gắn với async call chain / thread
  +-- Repository A tìm transaction hiện tại
  +-- Repository B tìm transaction hiện tại
commitTransaction()
```

Cách này giảm tham số nhưng có rủi ro:

- Một async task bị tách khỏi context, callback chạy ngoài transaction;
- Một hàm gọi qua queue/background worker không kế thừa context;
- Một thư viện khác tự dùng root client/pool thay vì transaction-bound client;
- Transaction bị đóng nhưng reference vẫn tồn tại;
- Nested transaction/propagation (`REQUIRES_NEW`, v.v.) làm một phần thao tác **không thuộc** transaction mong muốn;
- Test chạy một luồng thuận lợi nhưng production có concurrency và scope khác.

**Ambient context không xấu mặc định**, nhưng phải có integration test chứng minh tất cả adapter tham gia đúng transaction, propagation đúng và không bị mất context qua asynchronous boundary. Đừng dùng thread-local/AsyncLocalStorage như một cách “làm phép thuật” thay cho hợp đồng nhất quán.

## 16. Với ORM/framework khác, nguyên tắc có thay đổi không?

Nguyên tắc **một transaction context thật sự** vẫn giữ, chỉ khác cách API cung cấp handle.

### 16.1. Prisma

Một cách tổ chức có thể là:

```typescript
// Pseudo-code định hướng, lược các kiểu cụ thể của Prisma
await prisma.$transaction(async tx => {
  const enrollmentRepo = new PrismaEnrollmentAdapter(tx);
  const capacityRepo = new PrismaCapacityAdapter(tx);
  const outboxRepo = new PrismaOutboxAdapter(tx);

  // Các adapter PHẢI dùng tx, không dùng root prisma client.
  // Nếu quyết định rollback do lỗi nghiệp vụ, cần thiết kế
  // signal/exception hoặc runner bảo đảm rollback rõ.
});
```

Cần đặc biệt chú ý **callback resolve thường dẫn tới commit** theo API; nếu use case trả union “không đủ chỗ” mà transaction callback vẫn resolve, nó có thể commit những write đã làm. Hãy thiết kế helper/runner phù hợp hoặc bảo đảm không có write nào trước nhánh từ chối, và test. Cách “trả `ROLLBACK`” trong bài **không tự động được Prisma hiểu**; đó là contract của UoW mình xây, phải được adapter chuyển thành hành vi rollback thực tế.

### 16.2. JPA/Spring

Một service dùng `@Transactional` có thể cung cấp transaction chung cho các repository qua cùng transaction manager/persistence context khi cấu hình và propagation đúng. Nhưng cần xem:

- Invocation phải đi qua cơ chế proxy/managed context phù hợp; self-invocation có thể không kích hoạt interceptor transaction như mong muốn.
- `REQUIRES_NEW` mở transaction khác; một thao tác như vậy có thể commit dù transaction ngoài rollback.
- Nhiều datasource/transaction manager không tự có atomicity xuyên hệ thống.
- Exception nào gây rollback theo cấu hình? Một result nghiệp vụ bình thường có thể **không** kích hoạt rollback nếu không có chỉ thị rõ.
- ORM flush có thể diễn ra trước commit, nhưng flush thành công **chưa có nghĩa COMMIT đã được xác nhận**.

### 16.3. .NET / EF Core

Cùng `DbContext`/`DbTransaction` thích hợp giúp nhiều repository tham gia một unit of work; nếu dùng nhiều context/connection, cần phối hợp enlistment thực tế. Một `TransactionScope` không đương nhiên chứng minh mọi adapter/remote service đều tham gia và có thể có cơ chế phân tán/hỗ trợ khác nhau theo runtime/provider.

**Hãy kiểm chứng bằng transaction test, không dựa trên annotation hoặc tên method**. Công nghệ khác nhau có propagation/isolation/retry semantics khác nhau, nhưng phía trong vẫn cần một kết quả commit/rollback thống nhất.

## 17. Giới hạn: cùng DB, nhiều DB và dịch vụ ngoài

| Hạ tầng tham gia | Có thể dùng một UoW SQL bình thường không? | Thiết kế phù hợp |
| --- | --- | --- |
| Ba bảng cùng PostgreSQL database, cùng transaction client | Có, nếu adapter cùng kết nối và transaction đúng | UoW callback + transaction-scoped adapters |
| Hai schema trong cùng DB trên cùng connection | Thường có thể, tùy quyền và cách DB quản lý transaction | Test phạm vi giao dịch và khóa |
| Hai connection độc lập tới cùng DB | Không tự động chung transaction | Dùng một transaction client hoặc cơ chế enlistment được chứng minh |
| PostgreSQL và Redis | Không mặc nhiên | Thiết kế nhất quán có chủ đích, outbox/compensation/idempotency |
| Hai database thuộc hai service độc lập | Không thể giả định local transaction chung | Saga/workflow, đối soát và đôi khi distributed transaction có hỗ trợ chính thức |
| SQL và API thanh toán bên ngoài | Không chỉ bằng `BEGIN` trên SQL | Outbox, trạng thái trung gian, idempotency, phục hồi |
| SQL và email provider | Không | Outbox + dispatcher; email có thể gửi trùng |
| SQL và filesystem/object store | Không tự nhiên có atomic commit chung | Staging/compensation, metadata transaction và cleanup |

### Hai kiểu cam kết cần phân biệt

**Atomicity trong một DB transaction**: tất cả thay đổi DB thuộc transaction cùng commit hoặc cùng rollback.

**Nhất quán của workflow phân tán**: nhiều hệ thống thay đổi theo thời gian, qua message hoặc lời gọi HTTP; cần các trạng thái trung gian, retry/idempotency/compensation. Đó **không phải** một transaction ACID duy nhất.

Nếu bài toán thật cần phát lệnh thanh toán, **không giữ transaction DB mở trong khi chờ gateway thanh toán phản hồi nhiều giây**. Điều đó giữ lock, tăng deadlock/timeout và vẫn không cung cấp rollback cho thanh toán ngoài hệ thống.

## 18. Kiểm thử: Unit of Work phải chứng minh cùng transaction thực sự

Các unit test có fake rất hữu ích để kiểm tra hành vi `ConfirmEnrollment`, nhưng **không chứng minh** ba adapter PostgreSQL dùng đúng connection nếu chưa kiểm thử implementation UoW.

### 18.1. Unit test của UoW runner bằng một fake client ghi câu lệnh

Giả sử `PgEnrollmentUnitOfWork` được export để test và các adapter dùng đúng `PoolClient` truyền vào. Bộ test dưới đây dùng Vitest và một pool giả, tập trung vào **lifecycle**.

```typescript
// tests/PgEnrollmentUnitOfWork.test.ts
import { describe, expect, it, vi } from "vitest";
import type { Pool } from "pg";
import { PgEnrollmentUnitOfWork }
  from "../adapters/postgres/PgEnrollmentUnitOfWork";
import { commit, rollback, TransactionOutcomeUnknown }
  from "../application/enrollments/EnrollmentUnitOfWork";

function buildRecordedUow(failOn?: string) {
  const statements: string[] = [];
  const release = vi.fn();
  const query = vi.fn(async (sql: string) => {
    statements.push(sql);
    if (failOn && sql.includes(failOn)) {
      throw new Error("INJECTED_DB_FAILURE");
    }
    // Đủ cho PgCapacityAdapter: một row biểu thị claim thành công.
    return { rows: [{ offering_id: "O-1" }], rowCount: 1 };
  });

  const client = { query, release };
  const connect = vi.fn(async () => client);
  const pool = { connect } as unknown as Pool;

  return {
    uow: new PgEnrollmentUnitOfWork(pool),
    statements,
    release,
    connect
  };
}

describe("PgEnrollmentUnitOfWork", () => {
  it("một connection/BEGIN/COMMIT cho nhiều adapter", async () => {
    const fx = buildRecordedUow();

    const value = await fx.uow.run(async scope => {
      await scope.capacity.tryClaimSeat("O-1");
      await scope.outbox.append({
        eventId: "EV-1",
        enrollmentId: "E-1",
        offeringId: "O-1",
        occurredAtEpochMs: 1
      });
      return commit("done");
    });

    expect(value).toBe("done");
    expect(fx.connect).toHaveBeenCalledTimes(1);
    expect(fx.statements[0]).toBe("BEGIN");
    expect(fx.statements.at(-1)).toBe("COMMIT");
    expect(fx.statements.some(s =>
      s.includes("UPDATE course_offerings")
    )).toBe(true);
    expect(fx.statements.some(s =>
      s.includes("INSERT INTO outbox_events")
    )).toBe(true);
    expect(fx.release).toHaveBeenCalledTimes(1);
  });

  it("business ROLLBACK không được COMMIT dù callback resolve",
    async () => {
      const fx = buildRecordedUow();
      const result = await fx.uow.run(async scope => {
        await scope.capacity.tryClaimSeat("O-1");
        return rollback({ kind: "REJECTED" as const });
      });

      expect(result).toEqual({ kind: "REJECTED" });
      expect(fx.statements.at(-1)).toBe("ROLLBACK");
      expect(fx.statements).not.toContain("COMMIT");
    }
  );

  it("outbox lỗi trước COMMIT phải ROLLBACK", async () => {
    const fx = buildRecordedUow("INSERT INTO outbox_events");

    await expect(fx.uow.run(async scope => {
      await scope.capacity.tryClaimSeat("O-1");
      await scope.outbox.append({
        eventId: "EV-2",
        enrollmentId: "E-2",
        offeringId: "O-1",
        occurredAtEpochMs: 2
      });
      return commit("unreachable");
    })).rejects.toThrow("INJECTED_DB_FAILURE");

    expect(fx.statements.at(-1)).toBe("ROLLBACK");
    expect(fx.statements).not.toContain("COMMIT");
  });

  it("mất phản hồi ở COMMIT trả outcome unknown", async () => {
    const fx = buildRecordedUow("COMMIT");

    await expect(
      fx.uow.run(async () => commit("done"))
    ).rejects.toBeInstanceOf(TransactionOutcomeUnknown);

    expect(fx.statements).toContain("COMMIT");
    expect(fx.release).toHaveBeenCalledWith(true);
  });
});
```

**Giới hạn của fake:** test chứng minh runner xây một client và gửi lệnh trên object đó. Nó **không** chứng minh PostgreSQL thật atomic, lock và xử lý crash đúng như contract. Ngoài ra `Array.prototype.at` cần runtime/TypeScript lib tương ứng; có thể dùng `statements[statements.length - 1]` nếu dự án ở target cũ.

### 18.2. Unit test use case với fake UoW

Một fake UoW có thể giữ state trong bộ nhớ, tạo bản sao trước callback rồi:

- Nếu `COMMIT`, áp dụng state đã staged;
- Nếu `ROLLBACK`, bỏ bản sao;
- Nếu callback throw, không áp dụng;
- Ghi lại thứ tự `load → claim → save → outbox`.

Các kịch bản cần kiểm tra:

| Kịch bản | Kết quả use case | Tác dụng phụ mong đợi |
| --- | --- | --- |
| PENDING, còn chỗ | `CONFIRMED` | Count +1, enrollment CONFIRMED, outbox +1 |
| CONFIRMED từ trước | `ALREADY_CONFIRMED` | Không tăng count, không outbox |
| CANCELLED | `NOT_PENDING` | Không ghi |
| Lớp hết chỗ | `CAPACITY_UNAVAILABLE` | Không thay đổi DB |
| Outbox ném lỗi | Exception error boundary | Cả counter và status rollback |
| Callback trả ROLLBACK sau write | Từ chối nghiệp vụ | Không commit write đã staged |
| Runner ném `TransactionOutcomeUnknown` | `OUTCOME_UNKNOWN` | Không khẳng định side effect đã xảy ra hoặc chưa |
| Cùng confirmation gửi hai lần | Lần 2 `ALREADY_CONFIRMED` | Chỉ một lần claim và một event |

Fake tốt để test **chính sách điều phối**, nhưng không đủ để kiểm tra thật việc ba SQL adapter có dùng cùng connection hoặc behavior dưới nhiều instance.

### 18.3. Integration test trên database thật

Một bộ contract/integration test nên thử:

1. Seed `Enrollment E-1 = PENDING`, `Offering O-1 capacity=1, confirmed_count=0` và outbox rỗng.
2. Gọi `ConfirmEnrollment` thật: đọc lại **tất cả** bảng; phải có status CONFIRMED, count 1 và đúng một outbox event.
3. Gây lỗi trước khi insert outbox hoặc cố tình vi phạm constraint: **không** được có partial change trong enrollment/capacity/outbox.
4. Hai lời gọi đồng thời trên **cùng enrollment**: chỉ một lần tăng count và một event.
5. Hai enrollment khác nhau cùng tranh **chỗ cuối**: chỉ một transaction thắng, transaction kia không commit claim.
6. Gây deadlock/serialization failure và xác minh rollback/retry theo contract.
7. Thử mất connection quanh COMMIT; không được phân loại chắc chắn rollback khi thiếu bằng chứng.
8. Xác minh query log/connection identity: cả ba adapter dùng **cùng transaction client** trong một lần chạy.
9. Thử một adapter cố gọi root `pool.query` để bảo đảm test bắt được lỗi rò transaction.
10. Thử nhánh `ROLLBACK` trả union từ chối nhưng không throw; mọi staged write phải biến mất.

Nên chạy trên database và phiên bản driver tương ứng môi trường thật. **Không biến các bài test này thành bằng chứng “một transaction SQL bảo đảm email gửi exactly once”**.

## 19. Tái cấu trúc khi các repository hiện tại tự mở transaction

Một ứng dụng lâu năm thường có:

```typescript
class EnrollmentService {
  async confirm(id: string) {
    await enrollmentRepository.updateStatus(id, "CONFIRMED");
    await capacityRepository.increment(offeringId);
    await eventRepository.save(event);
  }
}
```

Trước khi thêm `@Transactional` một cách máy móc, hãy thực hiện từng bước:

1. **Xác định các bất biến phải nhất quán:** trạng thái, counter và outbox phải cùng commit.
2. **Kiểm kê cách lấy kết nối của từng adapter:** `pool.query`, ORM root client, connection được inject, các call chạy trên DB khác.
3. **Chọn một chủ sở hữu transaction:** một UoW/transaction manager cấp application boundary với implementation infrastructure.
4. **Định nghĩa callback/scope rõ:** chỉ các khả năng dùng chung transaction mới nằm trong scope.
5. **Đổi constructors của adapter thành transaction-scoped:** nhận `PoolClient`/ORM transaction client từ runner thay vì tự mở connection.
6. **Xóa quyền commit khỏi từng repository method** khi chúng là thành viên của cùng UoW.
7. **Chuyển điều kiện nghiệp vụ vào domain/use case**; repository chỉ thực hiện cơ chế atomic/locking cần thiết.
8. **Phân biệt rollback từ chối với commit chấp nhận:** không mặc định callback resolve là commit khi đã có staged write.
9. **Chuyển ngoại tác ra outbox:** không gửi email/HTTP trong transaction đang giữ lock.
10. **Viết unit và integration test** cho partial failure, concurrency, rollback union và commit unknown.
11. **Ghép tại composition root**, không để controller truyền trực tiếp connection hoặc use case import driver.
12. **Triển khai có quan sát:** theo dõi deadlock, rollback, lock wait, throughput, unknown commit và outbox lag; tránh hai đường ghi cũ/mới có semantics khác nhau.

### Cách phát hiện một adapter âm thầm thoát khỏi transaction

Trong code review hoặc tracing test:

- Adapter nào gọi `pool.connect()`/`new DbContext()` bên trong method đã chạy trong UoW?
- Adapter nào gọi `pool.query(...)` thay vì `transactionClient.query(...)`?
- Adapter nào có annotation/cấu hình propagation tạo transaction mới?
- Adapter nào gọi API ngoài rồi vẫn kỳ vọng rollback DB hoàn tác được?
- Có lời gọi nào bị spawn không `await`, tiếp tục sau khi `run` resolve?
- Có repository nào lưu client hoặc scope scoped vào singleton để tái sử dụng?
- Có chỗ nào bắt exception và trả business result, khiến UoW runner vô tình commit?
- Có thể xác nhận trong integration test rằng các lệnh SQL cùng transaction identity không?

**Đừng suy từ việc code có `Transaction` trong tên class rằng transaction chung đã tồn tại.** Cần chứng minh bằng cơ chế và test.

## 20. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Mỗi adapter tự mở/commit transaction | Partial commit khi bước sau lỗi | UoW sở hữu transaction duy nhất |
| Nhiều adapter dùng chung `Pool` nhưng mỗi method `pool.query` | Khác connection, không cùng transaction | Inject một `PoolClient` scoped |
| Use case import `pg.PoolClient` hoặc `Prisma.TransactionClient` | Dependency Rule bị đảo | Port/scope trung lập công nghệ |
| Controller tạo transaction rồi truyền raw DB client qua domain | Giao thức/hạ tầng rò vào chính sách | Ghép tại composition root qua UoW |
| Callback resolve lỗi nghiệp vụ nhưng runner luôn commit | Commit các write đã staging trước từ chối | Quyết định `COMMIT`/`ROLLBACK` rõ |
| Adapter gọi `COMMIT` riêng khi được dùng trong UoW | Phá atomicity toàn workflow | Chỉ runner được commit |
| Tạo transaction “lồng” trên client khác | Tưởng rollback chung nhưng đã commit khác | Propagation/savepoint rõ; cùng context thật |
| Lưu scope rồi gọi sau khi UoW đóng | Dùng connection trả pool hoặc query ngoài transaction | Scope chỉ sống trong callback |
| `Promise.all` nhiều write trên cùng client không kiểm soát | Lỗi thứ tự, lock và callback lifecycle | Gọi tuần tự có chủ đích |
| Gửi email/payment trong SQL transaction | Không thể rollback ngoại tác, giữ lock lâu | Outbox/workflow phân tán |
| Retry `COMMIT` không có đối soát | Nguy cơ tác dụng phụ lặp | Outcome unknown + idempotency/ledger |
| Giả định transaction chung tự ngăn oversell | Có thể race nếu thiếu conditional write/lock | Atomic update, constraint, isolation phù hợp |
| Chỉ test fake, không test database thật | Không biết connection/transaction semantics thật | Integration/concurrency/fault injection |
| ORM propagation không rõ | Một phần write dùng `REQUIRES_NEW` hoặc context khác | Review/kiểm thử propagation |
| Tăng isolation quá mức để “an toàn tuyệt đối” | Deadlock, latency cao, retry không được thiết kế | Chọn mức vừa đủ theo invariant |
| Log raw SQL/PII/token vào lỗi | Rò dữ liệu nhạy cảm | Observability có kiểm soát, correlation ID |
| Dùng một UoW khổng lồ cho cả workflow dài | Transaction kéo dài, lock và timeout | Chia trạng thái/nhân quả nghiệp vụ, saga/outbox |

## 21. Checklist khi thiết kế một Unit of Work

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Những thay đổi nào phải cùng commit? | Đã liệt kê rõ theo hậu điều kiện nghiệp vụ |
| Những adapter nào tham gia? | Tập port nằm trong transaction scope có giới hạn |
| Tất cả dùng cùng transaction handle thực? | Có thể xác nhận bằng wiring và integration test |
| Ai gọi `BEGIN/COMMIT/ROLLBACK`? | Một transaction runner duy nhất |
| Domain/use case có import driver không? | Không, chỉ interface ở phía trong |
| Khi callback trả từ chối nhưng đã staged write? | Runner rollback đúng |
| Khi callback throw giữa các write? | Cố gắng rollback, xử lý connection hỏng |
| Khi `COMMIT` mất phản hồi? | `OUTCOME_UNKNOWN`, không khẳng định rollback |
| Có constraint/conditional update cho concurrency? | Không vượt capacity hoặc ghi đè trạng thái |
| Có thống nhất lock order không? | Giảm deadlock giữa các workflow |
| Có gọi remote API trong transaction không? | Không, hoặc có lý do rất rõ và chấp nhận giới hạn |
| Sự kiện ngoài hệ thống được xử lý thế nào? | Outbox, dispatcher, dedupe/at-least-once rõ |
| Scope có thể bị dùng sau commit không? | Lifecycle được giới hạn và kiểm tra |
| Có rollback branch test không throw không? | Có, vì đây là lỗi phổ biến |
| Có test hạ tầng thật và fault injection? | Có, trước khi coi adapter thay thế an toàn |
| Có chính sách retry/idempotency khi cần? | Không retry mù sau commit unknown |

## 22. Bài tập thực hành

**Bài tập A — Phát hiện transaction giả:** Một use case gọi ba repository, mỗi repository dùng `pool.query` trên cùng `Pool`. Giải thích vì sao `BEGIN` ở repository đầu không có tác dụng với hai repository còn lại. Đề xuất constructor và callback scope để ba adapter dùng đúng một `PoolClient`.

**Bài tập B — Từ chối không ném exception:** Trong UoW, adapter A đã ghi một dòng, sau đó chính sách trả `CAPACITY_UNAVAILABLE` bằng một result union. Runner hiện tại commit khi callback resolve. Hãy sửa hợp đồng runner để có `ROLLBACK` có chủ đích và viết test bắt lỗi partial commit.

**Bài tập C — Concurrency:** Một đợt lớp còn đúng một suất. Hai enrollment khác nhau được xác nhận đồng thời. Hãy đề xuất câu `UPDATE ... WHERE confirmed_count < capacity`, ranh giới transaction và test xác minh chỉ một transaction có `CONFIRMED`/outbox event.

**Bài tập D — Lời gọi lặp:** Hai nhân viên nhấn xác nhận cùng enrollment. Vì sao cần `loadForConfirmation` có bảo vệ trạng thái và không thể chỉ `UPDATE status='CONFIRMED'` rồi tăng count mỗi lần? Dựng sequence diagram có lock.

**Bài tập E — Outbox lỗi:** Gây exception ở `outbox.append` sau khi claim capacity và lưu enrollment. Viết integration test chứng minh tất cả thay đổi rollback, không có outbox event chưa đồng bộ và không có enrollment đã xác nhận.

**Bài tập F — Commit unknown:** Database đã commit nhưng kết nối mất trước ACK. Trình bày vì sao retry mới với ID khác có thể gây lỗi; đề xuất operation ledger/idempotency key để đối soát chính lệnh đã commit.

**Bài tập G — ORM propagation:** Trong một use case Spring, repository A dùng transaction mặc định, repository B dùng `REQUIRES_NEW`. Phân tích khi B commit rồi A rollback. Thiết kế lại propagation hoặc boundary phù hợp và nêu test chứng minh.

**Bài tập H — Chuyển sang nhiều dịch vụ:** Enrollment lưu trên PostgreSQL A, capacity lưu trên PostgreSQL B do service khác quản lý. Vì sao không thể giữ một `PoolClient` dùng chung? Đề xuất workflow/event/outbox/compensation và xác định các trạng thái tạm thời có thể xuất hiện.

**Bài tập I — Lifetime:** Một background task được tạo trong callback UoW nhưng không `await` và chạy sau khi transaction đã đóng. Hãy tìm rủi ro và đề xuất cách chuyển thành job/outbox có owner/transaction riêng.

**Bài tập J — Test chiến lược:** Liệt kê những điều unit test fake UoW có thể chứng minh và những điều chỉ integration test với PostgreSQL nhiều connection mới kiểm tra được: locking, commit rollback, serialization retry, connection identity, deadlock, snapshot.

### Câu hỏi tự kiểm tra

1. “Cùng một `Pool`” có đồng nghĩa “cùng transaction” không? Vì sao?
2. Điểm khác nhau giữa transaction context, request context và idempotency key?
3. Vì sao mỗi repository có `BEGIN/COMMIT` riêng vẫn không bảo đảm atomicity chung?
4. Use case có cần biết `PoolClient`/`EntityManager` không?
5. Một callback UoW trả result từ chối nhưng không ném exception nên được xử lý ra sao?
6. Vì sao `saveConfirmed()` resolve chưa đồng nghĩa toàn UoW commit?
7. Khi COMMIT mất ACK, tại sao không thể khẳng định chưa có side effect?
8. Outbox bảo đảm điều gì, và **không** bảo đảm điều gì về broker/email?
9. Điều gì có thể xảy ra nếu adapter dùng `pool.query` ngoài scoped client?
10. Vì sao một SQL transaction chung vẫn cần atomic conditional update để tránh vượt chỗ?
11. Tại sao transaction quá dài và lời gọi remote trong transaction là nguy hiểm?
12. Điểm mạnh và điểm yếu của ambient context so với explicit scope?
13. Vì sao dùng `REQUIRES_NEW` có thể phá một UoW kỳ vọng rollback chung?
14. Khi nào phải thiết kế saga thay vì cố tạo một local transaction bao trùm nhiều service?
15. Test nào chứng minh các adapter thực sự dùng cùng transaction handle?

## 23. Kết luận

**Giữ cùng ngữ cảnh giao dịch** không chỉ là thêm transaction vào từng repository. Đó là việc xác định **một ranh giới commit/rollback có nghĩa nghiệp vụ**, cho phép các adapter tham gia cùng một đơn vị công việc bằng **cùng transaction client/handle**, đồng thời bảo vệ invariant dưới concurrency và xử lý lỗi một cách trung thực.

Trong Clean Architecture, **use case định nghĩa những thay đổi phải nguyên tử**, **Unit of Work port** diễn đạt contract về commit/rollback và tập khả năng cần thiết, còn **infrastructure runner** mở transaction, tạo adapter scoped, xử lý rollback/commit và lỗi chưa xác minh. **Domain không biết SQL**, còn composition root chọn implementation. Khi cần phát sự kiện ra hệ thống ngoài, hãy ghi **outbox trong cùng DB transaction** rồi phát sau commit, không giả định HTTP/broker/email cũng tham gia ACID transaction.

Kết hợp ranh giới giao dịch đúng, explicit scope hoặc propagation đã kiểm chứng, các phép ghi nguyên tử, outbox, idempotency và **contract/integration tests với database thật** giúp hệ thống thay repository, framework hoặc cấu trúc hạ tầng mà không âm thầm để lại những trạng thái nghiệp vụ dở dang.
