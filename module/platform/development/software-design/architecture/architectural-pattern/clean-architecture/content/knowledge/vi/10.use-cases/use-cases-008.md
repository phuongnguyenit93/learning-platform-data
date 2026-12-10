# Thiết kế use case có thể được gọi từ HTTP, CLI, tác vụ nền hoặc kiểm thử

Một nghiệp vụ không nên thay đổi chỉ vì người dùng thực hiện nó qua trình duyệt, quản trị viên gọi lệnh trong terminal hay một worker tự động chạy lúc nửa đêm. Ví dụ, quy tắc “chỉ đánh dấu giữ chỗ là hết hạn khi đã đến thời điểm hết hạn” phải đúng với cả API HTTP, công cụ CLI và tác vụ nền. Nếu mỗi kênh tự triển khai quy tắc, cùng một yêu cầu có thể tạo ra ba kết quả khác nhau.

Trong **Clean Architecture**, *use case* (hay *interactor*) mô tả **một mục tiêu ứng dụng và trình tự thực hiện mục tiêu đó**, độc lập với phương tiện gọi. Controller HTTP, CLI command, scheduler hoặc message consumer chỉ là **input adapter**: chúng chuyển dữ liệu từ môi trường bên ngoài thành hợp đồng đầu vào của use case, gọi cùng một application boundary, rồi trình bày kết quả theo giao thức riêng. Use case sử dụng entity, chính sách miền và output port; các adapter ở vòng ngoài hiện thực port để giao tiếp với database, đồng hồ hệ thống hoặc dịch vụ ngoài.

Thiết kế như vậy thực hiện mục tiêu của module Clean Architecture: tách **chính sách nghiệp vụ** khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; giữ entity, use case, boundary, adapter và composition root có trách nhiệm riêng; và giúp kiểm thử nghiệp vụ mà không phải dựng HTTP server hay database cho mọi tình huống.

Bài thuộc chương **Use case**. Sau khi học, bạn có thể:

- Phân biệt **use case**, **input boundary**, **input adapter**, **output port**, **output adapter** và **composition root**.
- Định nghĩa một hợp đồng use case chung về đầu vào, kết quả, lỗi, quyền truy cập và các bảo đảm.
- Gọi **cùng một interactor** từ HTTP, CLI, worker/tác vụ nền và unit test mà không nhân bản chính sách.
- Đưa thời gian, persistence và ID generator ra sau port để kiểm thử có thể kiểm soát.
- Xử lý khác biệt giữa các kênh về xác thực, HTTP status, exit code, retry, idempotency và concurrency.
- Nhận diện trường hợp **không nên** ép nhiều mục tiêu nghiệp vụ khác nhau vào một use case chỉ vì chúng cùng sửa một entity.

## 1. Vấn đề: một quy tắc, nhiều đường vào

Giả sử hệ thống đặt chỗ có các kênh sau:

1. **HTTP API:** quản trị viên chọn “Đánh dấu giữ chỗ hết hạn” trong giao diện.
2. **CLI:** nhân viên vận hành chạy lệnh để xử lý một giữ chỗ cần kiểm tra.
3. **Tác vụ nền:** worker nhận ID giữ chỗ từ queue hoặc scheduler khi đến hạn.
4. **Kiểm thử:** test gọi trực tiếp nghiệp vụ với dữ liệu và thời điểm do test kiểm soát.

Mục tiêu của cả bốn đường là như nhau: **đánh dấu một giữ chỗ đã đến hạn thành hết hạn**, miễn là nó còn ở trạng thái có thể hết hạn.

### 1.1. Thiết kế dễ trùng lặp

~~~ts
// HTTP controller
if (reservation.status === "HELD" &&
    Date.now() >= reservation.expiresAtEpochMs) {
  await db.reservations.update({ status: "EXPIRED" });
}

// CLI command
if (reservation.status !== "CONFIRMED") {
  await repository.expire(reservation.id);
}

// Background job
await db.reservations.setExpired(job.reservationId);
~~~

Ba đoạn mã có ba định nghĩa không giống nhau về “được hết hạn”. HTTP so thời gian; CLI chỉ loại một trạng thái; worker không kiểm tra trạng thái. Mọi kênh đều biết persistence và một phần chính sách, nên khó bảo đảm kết quả nhất quán.

Đặt cùng logic vào một HTTP endpoint rồi để CLI/worker gọi HTTP có thể giảm trùng lặp, nhưng **không giải quyết tận gốc quyền sở hữu**: chính sách vẫn bị gắn vào HTTP, còn các tác vụ nội bộ phải phụ thuộc mạng/giao thức chỉ để thực hiện một hành động trong cùng ứng dụng.

Một API HTTP từ xa đôi khi là boundary hợp lý giữa hai **hệ thống độc lập**. Nhưng khi HTTP, CLI và worker là các adapter của cùng một ứng dụng, tốt hơn nên cho chúng phụ thuộc vào **input boundary thuộc application**, không phải bắt các kênh nội bộ đi vòng qua controller.

### 1.2. Thiết kế hướng mục tiêu chung

~~~text
HTTP request ──────┐
CLI arguments ──────┼──> ExpireReservationInputBoundary
Job message ────────┤               |
Unit test ──────────┘               v
                         ExpireReservationInteractor
                              |           |
                              v           v
                       Reservation     Output Ports
                         Entity       (Store, Clock)
                                          |
                                          v
                                    Outer Adapters
~~~

Các kênh khác nhau có thể cần cách **đọc input** và **trình bày output** khác nhau; đó là nhiệm vụ của adapter. Chúng không cần mang công thức hoặc điều kiện chuyển trạng thái vào từng controller.

## 2. Xác định ranh giới: điều gì phải giống nhau, điều gì được khác?

| Mối quan tâm | Phần phải thống nhất ở ứng dụng | Phần được khác theo kênh |
| --- | --- | --- |
| Mục tiêu | “Hết hạn giữ chỗ khi đã đến hạn và còn hợp lệ”. | Nút bấm UI, câu lệnh CLI hoặc job định kỳ. |
| Quy tắc trạng thái | `HELD` có thể thành `EXPIRED` nếu đến hạn; `CONFIRMED` không được hết hạn. | HTTP nhận ID từ URL; CLI nhận ID từ tham số; worker nhận ID từ message. |
| Quyền | Người/tác nhân gọi phải được cấp quyền thực hiện use case. | Cơ chế xác thực: session/token, service principal, OS/SSO hoặc worker identity. |
| Thời điểm | Cần thời gian đáng tin cậy từ một `Clock` port. | Adapter thời gian thực dùng đồng hồ hệ thống, unit test dùng fake clock. |
| Persistence | Chỉ cập nhật bản ghi nếu trạng thái và phiên bản còn phù hợp. | SQL, NoSQL hoặc adapter in-memory cho test. |
| Kết quả | Mã kết quả nghiệp vụ phân biệt hết hạn thành công, đã hết hạn, chưa đến hạn, xung đột. | HTTP status + JSON, CLI exit code + stdout/stderr, job ACK/retry/DLQ. |
| Logging | Không lộ dữ liệu nhạy cảm; có thể truy vết thao tác. | HTTP correlation ID, CLI command log, worker trace ID. |

**Không phụ thuộc HTTP** không có nghĩa không có hợp đồng. Ngược lại, khi có nhiều caller, hợp đồng cần **rõ hơn**: dữ liệu nào đáng tin, lỗi nào có thể xử lý, khi nào được báo thành công và điều gì được bảo đảm.

### 2.1. Input boundary không đồng nghĩa input DTO

- **Input DTO** là dữ liệu đi vào một use case, ví dụ `ExpireReservationInput`.
- **Input boundary** là hợp đồng về thao tác, ví dụ interface `ExpireReservationInputBoundary.execute(input)`.
- **Interactor** hiện thực hợp đồng, điều phối domain và các port.
- **Input adapter** nhận HTTP/CLI/message, tạo DTO và gọi boundary.

Một số hệ thống nhỏ có thể dùng trực tiếp lớp interactor mà không tạo interface đầu vào riêng; điều đó vẫn có thể sạch nếu controller phụ thuộc một API application không biết framework. Interface phát huy giá trị khi cần **định nghĩa hợp đồng ổn định, thay thế interactor hoặc kiểm thử các adapter tách biệt**; đừng tạo interface trống chỉ để đủ số lớp.

### 2.2. Output port là nhu cầu, không phải tên công nghệ

Use case có thể cần:

- `ReservationRepository.getById()`: lấy giữ chỗ.
- `ReservationRepository.expireIfVersion()`: ghi thay đổi có điều kiện.
- `Clock.nowEpochMs()`: biết thời điểm hiện tại.

Các interface này phải được định nghĩa ở phía trong mà use case sở hữu. SQL adapter và system clock adapter phụ thuộc vào interface đó. Application **không import** `PrismaClient` hoặc `Date.now` trực tiếp để gọi I/O.

Khi một port trả kết quả `SAVED`, adapter phải thực sự đáp ứng **ý nghĩa cam kết** (ghi thành công với điều kiện phiên bản), không phải chỉ khai báo đúng chữ ký TypeScript.

## 3. Thiết kế hợp đồng độc lập kênh

Trước khi viết controller, đặc tả use case theo bốn nhóm:

| Thành phần | Hợp đồng minh họa của `ExpireReservation` |
| --- | --- |
| **Đầu vào** | `reservationId` không rỗng; `actor` được xác thực và có danh tính/permissions từ nguồn đáng tin cậy. |
| **Quyết định** | Chỉ actor có quyền `reservation:expire` được gọi; chỉ `HELD` đã đến hạn mới chuyển `EXPIRED`. |
| **Thành công** | `EXPIRED` nếu cập nhật đã commit, hoặc `ALREADY_EXPIRED` nếu dữ liệu đã ở trạng thái hết hạn và không cần ghi lại. |
| **Lỗi dự kiến** | `INVALID_INPUT`, `FORBIDDEN`, `NOT_FOUND`, `NOT_DUE`, `INELIGIBLE`, `CONFLICT`. |
| **Bảo đảm** | Không làm hết hạn sớm, không sửa `CONFIRMED`/`CANCELLED`; không ghi đè một cập nhật đồng thời; không báo `EXPIRED` nếu chưa commit. |
| **Lỗi hạ tầng** | Database hoặc đồng hồ lỗi phải được xử lý ở boundary vận hành; không giả thành lỗi dữ liệu người dùng. |

Input DTO không chứa `Express.Request`, `CliParserResult` hay cấu trúc message queue. Output DTO cũng không chứa `HttpResponse` hoặc exit code.

### 3.1. Kết quả có cấu trúc hơn boolean

Hàm `expire(id): Promise<boolean>` thường quá mơ hồ. `false` có thể là chưa đến hạn, không tìm thấy, không đủ quyền hoặc xung đột đồng thời. Chúng cần **hành động khác nhau**:

| Kết quả application | Ý nghĩa | Hành động có thể làm |
| --- | --- | --- |
| `EXPIRED` | Thay đổi đã được lưu theo hợp đồng. | Hiển thị thành công; ACK job. |
| `ALREADY_EXPIRED` | Không cần thay đổi vì đã hết hạn. | Hiển thị đã xử lý; ACK job. |
| `INVALID_INPUT` | ID hoặc dữ liệu đầu vào vi phạm hợp đồng. | Sửa input; không retry y nguyên. |
| `FORBIDDEN` | Actor chưa được cấp quyền. | Yêu cầu quyền thích hợp; cảnh báo cấu hình worker. |
| `NOT_FOUND` | Không tìm thấy giữ chỗ. | Hiển thị thông báo; có thể ACK job đã lỗi thời. |
| `NOT_DUE` | Giữ chỗ còn thời gian hiệu lực. | Hẹn xử lý lúc đến hạn; không sửa dữ liệu. |
| `INELIGIBLE` | Giữ chỗ đã xác nhận hoặc hủy; không được chuyển hết hạn. | Dừng; không retry nguyên yêu cầu. |
| `CONFLICT` | Có cập nhật cạnh tranh giữa lần đọc và ghi. | Đọc lại và đánh giá tình trạng mới; retry có giới hạn nếu phù hợp. |

Không nên xếp tất cả kết quả vào cùng nhóm “lỗi 500”. Mỗi adapter có thể ánh xạ chúng ra cách trình bày riêng, nhưng **ngữ nghĩa** cần do application quy định.

### 3.2. Actor phải do adapter đáng tin cậy tạo

Một trường `actor.permissions` trong input DTO **không phải** lời mời để caller bên ngoài tự khai quyền. HTTP adapter phải đọc quyền từ cơ chế xác thực đã kiểm chứng; CLI adapter phải xác minh danh tính người vận hành hoặc service principal; worker dùng danh tính dịch vụ được cấp quyền riêng.

Use case vẫn **kiểm tra quyền ở cấp ứng dụng**, để thêm kênh mới không vô tình bỏ qua policy. Adapter chịu trách nhiệm **xác minh actor là ai**; use case chịu trách nhiệm **actor ấy có được thực hiện mục tiêu này hay không**.

## 4. Bài toán xuyên suốt: đánh dấu giữ chỗ hết hạn

Các quy tắc dưới đây là **giả định học tập**, không phải chính sách chung cho mọi hệ thống đặt chỗ:

1. Một giữ chỗ bắt đầu với trạng thái `HELD` và có thời điểm hết hạn `expiresAtEpochMs`.
2. Khi thời gian hiện tại **lớn hơn hoặc bằng** thời điểm hết hạn, `HELD` có thể chuyển thành `EXPIRED`.
3. `CONFIRMED` và `CANCELLED` không thể bị chuyển thành `EXPIRED` bằng use case này.
4. Gọi lại một giữ chỗ `EXPIRED` không tạo thêm ghi dữ liệu; use case trả `ALREADY_EXPIRED`.
5. Chỉ actor có quyền `reservation:expire` được thực hiện.
6. Mọi thay đổi trên cùng một giữ chỗ đều dùng **version** để chống ghi đè.
7. Không gửi email, hoàn tiền hay phát thông báo bên ngoài trong use case này; nếu thêm, phải định nghĩa cam kết nhất quán và idempotency riêng.

### 4.1. Sơ đồ vòng đời nhỏ

~~~mermaid
stateDiagram-v2
    [*] --> HELD
    HELD --> CONFIRMED: confirm()
    HELD --> CANCELLED: cancel()
    HELD --> EXPIRED: expire(now) khi đến hạn
    CONFIRMED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
~~~

Nếu một tác vụ nền chạy sớm hơn dự kiến do lệch lịch, entity vẫn phải từ chối chuyển `EXPIRED` trước hạn. Nếu người dùng xác nhận giữ chỗ đúng lúc worker xử lý, persistence adapter phải bảo vệ không ghi đè cập nhật mới nhất.

## 5. Entity bảo vệ chuyển trạng thái

Entity không biết request đến từ HTTP, CLI hay queue. Nó chỉ biết **trạng thái hiện tại**, **thời hạn** và **điều kiện chuyển trạng thái**.

~~~ts
// domain/reservation.ts
export type ReservationStatus =
  | "HELD"
  | "CONFIRMED"
  | "CANCELLED"
  | "EXPIRED";

export type ReservationSnapshot = Readonly<{
  id: string;
  status: ReservationStatus;
  expiresAtEpochMs: number;
}>;

export class InvalidReservation extends Error {}
export class CannotExpire extends Error {}
export class NotDueYet extends Error {}

export class Reservation {
  private constructor(
    public readonly id: string,
    private state: ReservationStatus,
    public readonly expiresAtEpochMs: number,
  ) {}

  static restore(snapshot: ReservationSnapshot): Reservation {
    const statuses: readonly ReservationStatus[] = [
      "HELD", "CONFIRMED", "CANCELLED", "EXPIRED",
    ];
    if (!snapshot ||
        typeof snapshot.id !== "string" || !snapshot.id.trim() ||
        !statuses.includes(snapshot.status) ||
        !Number.isSafeInteger(snapshot.expiresAtEpochMs) ||
        snapshot.expiresAtEpochMs < 0) {
      throw new InvalidReservation("Snapshot giữ chỗ không hợp lệ");
    }
    return new Reservation(
      snapshot.id, snapshot.status, snapshot.expiresAtEpochMs,
    );
  }

  get status(): ReservationStatus {
    return this.state;
  }

  expire(nowEpochMs: number): "EXPIRED" | "ALREADY_EXPIRED" {
    if (!Number.isSafeInteger(nowEpochMs) || nowEpochMs < 0) {
      throw new InvalidReservation("Thời điểm đánh giá không hợp lệ");
    }
    if (this.state === "EXPIRED") return "ALREADY_EXPIRED";
    if (this.state !== "HELD") throw new CannotExpire();
    if (nowEpochMs < this.expiresAtEpochMs) throw new NotDueYet();

    this.state = "EXPIRED";
    return "EXPIRED";
  }
}
~~~

Điểm quan trọng:

- `Reservation.expire()` giữ quy tắc trạng thái ở **domain**, không dựa vào tên caller.
- `nowEpochMs` là thời điểm tuyệt đối tính theo mili-giây từ Unix epoch. Vì vậy không bị nhầm múi giờ ở bước so sánh; việc **hiển thị ngày giờ theo múi giờ địa phương** thuộc adapter.
- Điều kiện `now >= expiresAt` được phát biểu rõ. Test có thể dùng `now = expiresAt - 1` và `now = expiresAt`.
- Với `EXPIRED`, phương thức trả `ALREADY_EXPIRED` mà không sửa trạng thái, thể hiện **idempotency ở mức tác động của entity**.
- Mã khôi phục từ persistence kiểm tra trạng thái/định dạng cơ bản; dữ liệu sai nghiêm trọng không bị che thành kết quả nghiệp vụ `NOT_FOUND`.

Entity có thể có thêm các hành vi `confirm()` và `cancel()` ở một mô hình đầy đủ; ví dụ chỉ cần hành vi `expire()` để tập trung vào việc gọi cùng use case từ nhiều kênh.

## 6. Application định nghĩa hợp đồng và output ports

Application nêu nhu cầu, không chọn ORM hay framework. Các kiểu sau có thể đặt ở module application:

~~~ts
// application/expire-reservation-contract.ts
export type VerifiedActor = Readonly<{
  subjectId: string;
  permissions: readonly string[];
}>;

export type ExpireReservationInput = Readonly<{
  reservationId: string;
  actor: VerifiedActor;
}>;

export type ExpireReservationResult =
  | Readonly<{
      ok: true;
      reservationId: string;
      outcome: "EXPIRED" | "ALREADY_EXPIRED";
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "NOT_DUE"
        | "INELIGIBLE"
        | "CONFLICT";
    }>;

export interface ExpireReservationInputBoundary {
  execute(input: ExpireReservationInput): Promise<ExpireReservationResult>;
}
~~~

`VerifiedActor` là **tên hợp đồng**: adapter phải chứng minh thông tin này đã được xác thực. TypeScript không tự bảo đảm tính tin cậy nếu một adapter lấy `permissions` từ body. Vì vậy bảo mật vẫn cần kiểm thử ở boundary thật.

Output ports:

~~~ts
// application/expire-reservation-ports.ts
import type { Reservation } from "../domain/reservation";

export type LoadedReservation = Readonly<{
  reservation: Reservation;
  version: number;
}>;

export interface ReservationRepository {
  getById(id: string): Promise<LoadedReservation | null>;

  // Chỉ ghi EXPIRED khi bản ghi vẫn HELD, đúng version
  // và thời hạn đã qua tại observedAtEpochMs.
  // SAVED chỉ được trả sau khi ghi đã commit theo hợp đồng.
  expireIfVersion(
    id: string,
    expectedVersion: number,
    observedAtEpochMs: number,
  ): Promise<"SAVED" | "CONFLICT">;
}

export interface Clock {
  nowEpochMs(): number;
}

export class ReservationStoreUnavailable extends Error {}
~~~

Tên `expireIfVersion` chủ đích thể hiện một nhu cầu application cụ thể hơn `save(any)`: tránh ghi đè khi có cập nhật cạnh tranh và không được hết hạn sớm. SQL adapter thực hiện thao tác nguyên tử đáp ứng hợp đồng; in-memory fake có thể trả kết quả kiểm soát được cho unit test.

**Version là metadata nhất quán**, không phải trạng thái nghiệp vụ. Việc tách `LoadedReservation.version` khỏi entity giúp domain tập trung vào chính sách hết hạn; hệ thống khác vẫn có thể đặt version trên aggregate nếu nhất quán hơn với kiến trúc thực tế.

## 7. Interactor thực hiện một mục tiêu, không chứa code theo kênh

~~~ts
// application/expire-reservation-interactor.ts
import {
  CannotExpire, InvalidReservation, NotDueYet,
} from "../domain/reservation";
import type {
  ExpireReservationInput, ExpireReservationResult,
  ExpireReservationInputBoundary,
} from "./expire-reservation-contract";
import type {
  Clock, ReservationRepository,
} from "./expire-reservation-ports";

export class ExpireReservationInteractor
  implements ExpireReservationInputBoundary {

  constructor(
    private readonly reservations: ReservationRepository,
    private readonly clock: Clock,
  ) {}

  async execute(
    input: ExpireReservationInput,
  ): Promise<ExpireReservationResult> {
    if (!input ||
        typeof input.reservationId !== "string" ||
        !input.reservationId.trim() ||
        !input.actor ||
        typeof input.actor.subjectId !== "string" ||
        !input.actor.subjectId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("reservation:expire")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const loaded = await this.reservations.getById(input.reservationId);
    if (loaded === null) {
      return { ok: false, code: "NOT_FOUND" };
    }

    const observedAt = this.clock.nowEpochMs();
    let outcome: "EXPIRED" | "ALREADY_EXPIRED";
    try {
      outcome = loaded.reservation.expire(observedAt);
    } catch (error) {
      if (error instanceof NotDueYet) {
        return { ok: false, code: "NOT_DUE" };
      }
      if (error instanceof CannotExpire) {
        return { ok: false, code: "INELIGIBLE" };
      }
      // InvalidReservation (đồng hồ/snapshot hỏng) là lỗi nội bộ,
      // không biến thành INVALID_INPUT do người dùng.
      throw error;
    }

    if (outcome === "ALREADY_EXPIRED") {
      return {
        ok: true,
        reservationId: loaded.reservation.id,
        outcome,
      };
    }

    const persisted = await this.reservations.expireIfVersion(
      loaded.reservation.id, loaded.version, observedAt,
    );
    if (persisted === "CONFLICT") {
      return { ok: false, code: "CONFLICT" };
    }

    return {
      ok: true,
      reservationId: loaded.reservation.id,
      outcome: "EXPIRED",
    };
  }
}
~~~

**Use case chỉ biết mục tiêu ứng dụng:**

1. Kiểm tra hợp đồng đầu vào.
2. Kiểm tra quyền thực hiện.
3. Đọc entity qua repository port.
4. Lấy thời gian từ clock port.
5. Yêu cầu entity áp dụng quy tắc nghiệp vụ.
6. Nếu cần thay đổi, yêu cầu repository cập nhật có điều kiện.
7. Trả kết quả ứng dụng trung lập về giao thức.

Không có `req.params`, `console.log`, `process.exit`, `amqp.ack` hay `PrismaClient` trong interactor. Khi SQL adapter trả `SAVED` sau commit, use case mới trả `EXPIRED`. Trường hợp xung đột, entity trong bộ nhớ đã đổi nhưng đối tượng đó không được trả lại để tái sử dụng; trạng thái đã lưu **không được giả định là EXPIRED**.

**Điểm phân biệt quan trọng:** nếu operator muốn **hủy giữ chỗ trước hạn** hoặc khách muốn **xác nhận giữ chỗ**, đó là **mục tiêu khác**, cần `CancelReservation` hoặc `ConfirmReservation`. Không nên nhét mọi thao tác vào `ExpireReservation` với một tham số `force: true` rồi cho các kênh tự bỏ qua bất biến.

## 8. HTTP adapter: chuyển giao thức thành hợp đồng application

Input adapter HTTP thường chịu trách nhiệm xác thực, giới hạn payload, routing và ánh xạ kết quả thành status/body.

~~~ts
// infrastructure/http/expire-reservation-route.ts (minh họa)
import type {
  ExpireReservationInputBoundary,
} from "../../application/expire-reservation-contract";

export function registerExpireRoute(
  router: Router,
  useCase: ExpireReservationInputBoundary,
) {
  router.post(
    "/reservations/:id/expire",
    requireAuthenticatedAdmin,
    async (req, res, next) => {
      try {
        const result = await useCase.execute({
          reservationId: req.params.id,
          // req.auth được middleware xác thực từ nguồn đáng tin cậy.
          actor: {
            subjectId: req.auth.subjectId,
            permissions: req.auth.permissions,
          },
        });

        if (result.ok) {
          res.status(200).json({
            reservationId: result.reservationId,
            outcome: result.outcome,
          });
          return;
        }

        const statusByCode = {
          INVALID_INPUT: 400,
          FORBIDDEN: 403,
          NOT_FOUND: 404,
          NOT_DUE: 409,
          INELIGIBLE: 409,
          CONFLICT: 409,
        } as const;
        res.status(statusByCode[result.code]).json({
          code: result.code,
        });
      } catch (error) {
        next(error); // Handler ngoài ánh xạ sự cố hạ tầng sang 503/500.
      }
    },
  );
}
~~~

Đoạn mã giả định `Router`, middleware `requireAuthenticatedAdmin` và kiểu `req.auth` đã được khai báo trong ứng dụng HTTP. Đây là **mã minh họa tại adapter**, không phải thư viện cần dùng trong domain. Với request chưa xác thực, middleware có thể trả `401` trước khi use case chạy; với actor đã xác thực nhưng thiếu quyền, use case trả `FORBIDDEN` để HTTP adapter ánh xạ `403`.

Controller không tự so `Date.now() >= expiresAt`, không tự chạy SQL, cũng không dùng `req.body.permissions` để tạo quyền. Khi thay Express bằng Fastify hoặc GraphQL, thay đổi nằm ở adapter và bootstrap, còn contract/use case không cần đổi nếu mục tiêu nghiệp vụ giữ nguyên.

### 8.1. API endpoint không phải use case

Một endpoint có thể gọi nhiều use case, nhưng mỗi use case nên có **mục tiêu rõ ràng**. Ngược lại, nhiều endpoint hoặc kênh có thể gọi cùng một use case.

Ví dụ, `POST /reservations/:id/expire` là cách biểu diễn thao tác trong HTTP; tên route, status code, request schema và cơ chế xác thực của framework không nên quyết định kiểu dữ liệu nội bộ của `Reservation`.

## 9. CLI adapter: cùng use case, khác cách nhập/xuất

CLI có thể là công cụ vận hành chạy trong môi trường đã cấu hình quyền. Trách nhiệm của CLI adapter là:

- Parse tham số, hiển thị trợ giúp và thông báo.
- Xác minh danh tính/role bằng SSO, service principal, OS policy hoặc cơ chế tổ chức chấp thuận.
- Gọi **cùng** `ExpireReservationInputBoundary`.
- Chuyển mã kết quả thành stdout/stderr và exit code phù hợp.

~~~ts
// infrastructure/cli/expire-command.ts (minh họa)
import type {
  ExpireReservationInputBoundary, VerifiedActor,
} from "../../application/expire-reservation-contract";

export async function runExpireCommand(
  reservationId: string,
  authenticatedActor: VerifiedActor,
  useCase: ExpireReservationInputBoundary,
): Promise<number> {
  const result = await useCase.execute({
    reservationId,
    actor: authenticatedActor,
  });

  if (result.ok) {
    console.log(result.outcome + ": " + result.reservationId);
    return 0;
  }

  console.error(result.code + ": " + reservationId);
  return result.code === "CONFLICT" ? 75 : 2;
}
~~~

Quy ước minh họa: `0` là thành công, `2` là lỗi nghiệp vụ/đầu vào không nên retry y nguyên, `75` là xung đột có thể thử lại có kiểm soát. Exit code không phải ngữ nghĩa phổ quát; đội vận hành phải ghi rõ quy ước của công cụ. Lỗi dependency được xử lý ở lớp CLI outermost, có thể ghi log và trả một mã tạm lỗi, không bắt tất cả exception thành `INVALID_INPUT`.

**Không nhận tùy chọn `--permissions=reservation:expire` như bằng chứng được cấp quyền.** Quyền phải đến từ ngữ cảnh tin cậy. Một script kiểm thử CLI cũng phải dùng cơ chế xác thực hoặc môi trường kiểm thử được kiểm soát, thay vì biến production thành công cụ cho phép tự phong quyền.

## 10. Tác vụ nền: cùng mục tiêu nhưng có retry và delivery semantics

Background worker thường không có người bấm nút. Nó nhận message hoặc ID được scheduler tạo ra, nhưng vẫn phải đi qua use case để áp dụng **đúng cùng quy tắc domain**.

~~~ts
// infrastructure/worker/expire-reservation-handler.ts (minh họa)
import type {
  ExpireReservationInputBoundary, VerifiedActor,
} from "../../application/expire-reservation-contract";

type ExpireReservationJob = Readonly<{ reservationId: string }>;
type JobOutcome = "ACK" | "RETRY_LATER" | "RESCHEDULE" | "DEAD_LETTER";

export async function handleExpireJob(
  job: ExpireReservationJob,
  serviceActor: VerifiedActor,
  useCase: ExpireReservationInputBoundary,
): Promise<JobOutcome> {
  // serviceActor là danh tính dịch vụ đã được cấp quyền qua worker runtime.
  const result = await useCase.execute({
    reservationId: job.reservationId,
    actor: serviceActor,
  });

  if (result.ok) return "ACK"; // EXPIRED hoặc ALREADY_EXPIRED

  switch (result.code) {
    case "NOT_DUE":
      return "RESCHEDULE";
    case "CONFLICT":
      return "RETRY_LATER";
    case "NOT_FOUND":
    case "INELIGIBLE":
      return "ACK";
    case "INVALID_INPUT":
    case "FORBIDDEN":
      return "DEAD_LETTER";
  }
}
~~~

Đây là một **chính sách xử lý message minh họa**, không phải quy tắc mặc định của mọi queue. `RESCHEDULE` phải được hiện thực bằng scheduler có thể biết thời hạn hoặc tra cứu lại thời hạn trước khi hẹn; không tạo vòng lặp tức thì. `RETRY_LATER` phải có backoff, giới hạn số lần thử và giám sát. Lỗi hạ tầng bị ném ra cần được lớp worker vận hành phân loại để retry an toàn hoặc đưa vào dead-letter queue khi cần.

### 10.1. At-least-once delivery và idempotency

Nhiều hệ thống queue có thể giao **cùng message nhiều lần**. Cũng có thể xảy ra tình huống database đã commit thành công nhưng worker chết trước khi ACK, khiến message được giao lại.

Trong ví dụ:

1. Lần đầu, `HELD` hợp lệ chuyển `EXPIRED` và commit.
2. Lần sau, repository đọc `EXPIRED`, entity trả `ALREADY_EXPIRED`.
3. Worker ACK cả hai kết quả mà không phát sinh một lần cập nhật thứ hai.

Đây là **idempotency về hiệu ứng trạng thái**, không phải cam kết rằng hai lần gọi trả cùng một chuỗi kết quả. `EXPIRED` và `ALREADY_EXPIRED` khác nhau nhưng có cùng trạng thái cuối.

Nếu use case còn **gửi email, trừ tiền hoặc tạo sự kiện tích hợp**, chỉ bảo vệ cột trạng thái là chưa đủ. Cần lưu idempotency key hoặc event ID, outbox trong transaction, deduplication và chính sách retry phù hợp để tránh tác động phụ trùng lặp hoặc thất lạc.

### 10.2. Sử dụng scheduler không có nghĩa bỏ kiểm tra thời hạn

Scheduler có thể chạy sớm hoặc muộn, clock ở worker có thể bị lệch, và trạng thái giữ chỗ có thể thay đổi sau khi job được tạo. **Thời hạn vẫn phải được kiểm tra khi use case chạy**, không tin tuyệt đối thời gian nằm trong message. Trong ví dụ, `Clock` cung cấp thời điểm được tin cậy; domain kiểm tra và SQL adapter kiểm tra lại điều kiện nguyên tử.

## 11. Persistence adapter hiện thực bảo đảm cạnh tranh

Giả sử `reservations` có `id`, `status`, `expires_at_epoch_ms` và `version`. SQL adapter có thể hiện thực `expireIfVersion()` bằng:

~~~sql
UPDATE reservations
SET status = 'EXPIRED',
    version = version + 1
WHERE id = :reservationId
  AND status = 'HELD'
  AND version = :expectedVersion
  AND expires_at_epoch_ms <= :observedAtEpochMs;
~~~

Phải kiểm tra **số hàng cập nhật và kết quả commit**:

- **Một hàng được cập nhật/commit:** trả `SAVED`.
- **Không có hàng khớp:** trả `CONFLICT` để caller đọc lại, vì trạng thái, version hoặc điều kiện thời hạn có thể đã thay đổi.
- **Lỗi cơ sở dữ liệu:** chuyển thành lỗi dependency có ngữ nghĩa rõ (hoặc để boundary vận hành xử lý), không trả `SAVED` giả.

Đây là một lệnh nguyên tử ở những database hỗ trợ update có điều kiện theo transaction. Nếu cần cập nhật thêm nhiều bản ghi hoặc phát event, phải xác định transaction boundary và các cơ chế nhất quán bổ sung.

**Điều kiện sống còn:** mọi tác vụ thay đổi giữ chỗ, như `confirm` hoặc `cancel`, cũng phải tăng và kiểm tra `version` một cách nhất quán. Nếu một code path tự ghi `status = 'CONFIRMED'` mà không tăng version, hợp đồng optimistic concurrency có thể bị phá vỡ.

### 11.1. Tranh chấp giữa xác nhận và hết hạn

Giả sử:

1. Worker đọc `HELD` với version `7`.
2. Người dùng xác nhận, adapter lưu `CONFIRMED` và tăng version lên `8`.
3. Worker cố ghi hết hạn bằng version `7`.

Lệnh `UPDATE ... WHERE version = 7 AND status = 'HELD'` không khớp hàng nào. Worker nhận `CONFLICT`, không ghi đè `CONFIRMED`. Khi đọc lại, entity thấy `CONFIRMED` và trả `INELIGIBLE` cho yêu cầu hết hạn. Một quy trình có thể coi đó là kết quả kết thúc và ACK job.

Chỉ kiểm tra `status` trên entity trong bộ nhớ mà không có điều kiện lưu nguyên tử **không thể ngăn race condition** này.

### 11.2. Phân biệt timeout với thất bại nghiệp vụ

Nếu database commit xong nhưng kết nối mất trước khi trả kết quả, caller có thể không biết lệnh đã thành công. Đừng coi timeout là bằng chứng “chưa hết hạn”. Khi retry, đọc trạng thái hiện tại; nếu đã `EXPIRED`, use case trả `ALREADY_EXPIRED`. Với các thao tác có thêm hiệu ứng tài chính/thông báo, cần cơ chế đối soát/idempotency riêng.

### 11.3. Thời gian phải có nguồn và ngữ nghĩa rõ

`Clock` có thể dùng `Date.now()` ở hạ tầng:

~~~ts
// infrastructure/time/system-clock.ts
import type { Clock } from "../../application/expire-reservation-ports";

export class SystemClock implements Clock {
  nowEpochMs(): number {
    return Date.now();
  }
}
~~~

Múi giờ địa phương chỉ ảnh hưởng cách hiển thị/lên lịch; epoch milliseconds là một thời điểm tuyệt đối. Trong hệ thống phân tán có yêu cầu chính xác cao, cần quy định nguồn đồng hồ, chênh lệch chấp nhận được và có thể chọn thời gian database làm nguồn quyết định thay vì đồng hồ từng worker. Nếu thay nguồn thời gian, contract của port phải phản ánh **độ tin cậy** và **thời điểm được đánh giá**, không giấu thay đổi ý nghĩa sau một interface giống tên.

## 12. Composition root ghép use case và adapter cho từng môi trường

**Composition root** là nơi một ứng dụng chọn implementation thực tế cho các interface. Nó có thể biết về application, domain và infrastructure; domain/application không được import ngược composition root.

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const repository = new SqlReservationRepository(database);
const clock = new SystemClock();

const expireReservation = new ExpireReservationInteractor(
  repository,
  clock,
);

registerExpireRoute(router, expireReservation);
registerExpireCliCommand(expireReservation, verifiedCliIdentity);
registerExpireWorkerHandler(expireReservation, workerServiceIdentity);
~~~

Các hàm `register...`, `SqlReservationRepository` và các identity provider ở đây là những adapter minh họa. Production có thể chạy HTTP server, CLI và worker ở **ba process khác nhau**; mỗi process có composition root riêng, nhưng chúng vẫn **dùng chung module application/domain** và tuân thủ cùng hợp đồng.

### 12.1. Sơ đồ phụ thuộc

~~~mermaid
flowchart TB
    subgraph INPUTS["Vòng ngoài: Input Adapters"]
      HTTP["HTTP Controller"]
      CLI["CLI Command"]
      JOB["Worker / Scheduler Handler"]
    end
    subgraph APP["Application"]
      IB["ExpireReservationInputBoundary"]
      UC["ExpireReservationInteractor"]
      RP["ReservationRepository Port"]
      CP["Clock Port"]
    end
    subgraph DOMAIN["Domain"]
      RES["Reservation Entity"]
    end
    subgraph OUTPUTS["Vòng ngoài: Output Adapters"]
      SQL["SQL Repository"]
      CLOCK["System Clock"]
      BOOT["Composition Root"]
    end

    HTTP --> IB
    CLI --> IB
    JOB --> IB
    UC -. "implements" .-> IB
    UC --> RES
    UC --> RP
    UC --> CP
    SQL -. "implements" .-> RP
    CLOCK -. "implements" .-> CP
    BOOT --> HTTP
    BOOT --> CLI
    BOOT --> JOB
    BOOT --> UC
    BOOT --> SQL
    BOOT --> CLOCK
~~~

Các mũi tên biểu diễn **phụ thuộc mã nguồn**, không phải thứ tự gọi lúc chạy. Các input adapter import application boundary; interactor dùng domain và output port; SQL/clock adapter import port thuộc phía trong. Composition root ở ngoài có thể tham chiếu những thành phần cần nối.

**Một điểm tinh tế:** không bắt buộc cùng một instance interactor được chia sẻ giữa các process. “Cùng use case” có nghĩa **cùng hợp đồng và mã triển khai nghiệp vụ**, còn mỗi tiến trình có thể khởi tạo instance riêng, phụ thuộc database, config và identity phù hợp.

## 13. Unit test use case mà không cần HTTP, CLI hay queue

Vì tất cả nguồn I/O là port, test có thể cung cấp fake repository và fake clock. Test không cần chạy scheduler hoặc sleep chờ một mốc thời gian thực.

### 13.1. Fake port có thể điều khiển

~~~ts
// application/expire-reservation-interactor.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Reservation } from "../domain/reservation";
import { ExpireReservationInteractor } from "./expire-reservation-interactor";
import type {
  ReservationRepository, Clock,
} from "./expire-reservation-ports";

const authorized = {
  subjectId: "operator-1",
  permissions: ["reservation:expire"],
} as const;

function makeUseCase(
  state: "HELD" | "CONFIRMED" | "CANCELLED" | "EXPIRED",
  now: number,
) {
  const writes: Array<{
    id: string;
    expectedVersion: number;
    observedAt: number;
  }> = [];
  const reservation = Reservation.restore({
    id: "reservation-42",
    status: state,
    expiresAtEpochMs: 10_000,
  });
  const repository: ReservationRepository = {
    async getById() {
      return { reservation, version: 4 };
    },
    async expireIfVersion(id, expectedVersion, observedAt) {
      writes.push({ id, expectedVersion, observedAt });
      return "SAVED";
    },
  };
  const clock: Clock = { nowEpochMs: () => now };
  return {
    useCase: new ExpireReservationInteractor(repository, clock),
    writes,
  };
}

const due = makeUseCase("HELD", 10_000); // Đúng thời điểm hết hạn
assert.deepEqual(
  await due.useCase.execute({
    reservationId: "reservation-42", actor: authorized,
  }),
  { ok: true, reservationId: "reservation-42", outcome: "EXPIRED" },
);
assert.deepEqual(due.writes, [{
  id: "reservation-42", expectedVersion: 4, observedAt: 10_000,
}]);

const early = makeUseCase("HELD", 9_999);
assert.deepEqual(
  await early.useCase.execute({
    reservationId: "reservation-42", actor: authorized,
  }),
  { ok: false, code: "NOT_DUE" },
);
assert.equal(early.writes.length, 0);

const already = makeUseCase("EXPIRED", 12_000);
assert.deepEqual(
  await already.useCase.execute({
    reservationId: "reservation-42", actor: authorized,
  }),
  {
    ok: true, reservationId: "reservation-42",
    outcome: "ALREADY_EXPIRED",
  },
);
assert.equal(already.writes.length, 0);
~~~

Test trên chứng minh **use case dùng port đúng** và không có phụ thuộc vào thời gian thật. Nhưng fake trả `SAVED` mà không ghi database, nên không thể chứng minh tính nguyên tử của SQL. Để kiểm tra concurrency, cần integration test với adapter thật.

### 13.2. Ma trận kiểm thử đầy đủ

| Điều kiện | Kết quả | Kiểm thử phù hợp |
| --- | --- | --- |
| ID rỗng hoặc actor không đúng hợp đồng. | `INVALID_INPUT`; không truy vấn lưu trữ. | Unit test use case. |
| Actor đã xác thực nhưng thiếu quyền. | `FORBIDDEN`; không đọc/ghi entity. | Unit test use case. |
| Không tìm thấy giữ chỗ. | `NOT_FOUND`. | Unit test use case. |
| `HELD`, now nhỏ hơn thời hạn 1ms. | `NOT_DUE`; không ghi. | Domain + use case unit test. |
| `HELD`, now đúng thời hạn. | `EXPIRED` sau khi `SAVED`. | Domain + use case unit test. |
| `HELD`, now sau thời hạn. | `EXPIRED`. | Unit test. |
| `EXPIRED` đã lưu. | `ALREADY_EXPIRED`; không ghi thêm. | Domain + use case unit test. |
| `CONFIRMED` hoặc `CANCELLED`. | `INELIGIBLE`. | Domain + use case unit test. |
| Adapter trả `CONFLICT`. | `CONFLICT`; không tuyên bố đã ghi. | Unit test use case. |
| Hai thao tác cùng version trên database. | Chỉ một ghi thành công; ghi sau không đè kết quả mới. | Integration test SQL adapter. |
| HTTP thiếu token hoặc cố tự khai permissions. | Bị từ chối trước khi/đúng lúc qua boundary. | HTTP authentication/adapter test. |
| CLI không có danh tính tin cậy. | Không cấp quyền chỉ vì flag dòng lệnh. | CLI adapter test. |
| Worker nhận message trùng. | Không lặp hiệu ứng; ACK sau khi đã xử lý. | Worker + integration test. |
| Domain import HTTP/ORM hoặc application import SQL adapter. | Vi phạm Dependency Rule. | Static architecture test. |

### 13.3. Test HTTP, CLI và worker là test adapter, không nhân bản nghiệp vụ

Để test adapter, có thể tạo **fake input boundary** trả một kết quả xác định:

~~~ts
const fakeBoundary: ExpireReservationInputBoundary = {
  async execute(input) {
    assert.equal(input.reservationId, "reservation-42");
    assert.equal(input.actor.subjectId, "operator-1");
    return {
      ok: true,
      reservationId: "reservation-42",
      outcome: "EXPIRED",
    };
  },
};
~~~

- HTTP test dùng fake này để xác minh route lấy đúng ID, truyền actor đã xác thực và map kết quả thành status/body.
- CLI test xác minh argument parsing, thông báo và exit code, **không cần database**.
- Worker test xác minh kết quả `NOT_DUE` được reschedule, `CONFLICT` retry có giới hạn và `ALREADY_EXPIRED` ACK.
- Unit test interactor dùng fake repository/clock để xác minh **nghiệp vụ**.
- Integration test repository với database thật xác minh **nghĩa của port**.

**Không cần gọi HTTP endpoint từ unit test để test use case**. Nếu test use case chỉ thông qua HTTP, chạy chậm hơn và khó phân biệt lỗi nghiệp vụ với lỗi router/middleware.

## 14. Những sai lầm thường gặp

### 14.1. Dùng HTTP request làm tham số interactor

~~~ts
// Thiết kế làm application phụ thuộc framework:
class ExpireReservation {
  execute(request: Express.Request): Promise<Express.Response> {
    // ...
  }
}
~~~

CLI và worker không có `Express.Request`. Hãy chuyển dữ liệu cần thiết thành input DTO thuần, trả application result và để controller ánh xạ giao thức.

### 14.2. Gọi controller trực tiếp từ tác vụ nền

Một worker tạo request giả để gọi controller làm use case phụ thuộc middleware, router và HTTP status. Nếu worker và HTTP cùng ứng dụng, hãy gọi **application input boundary**. Nếu thật sự là hai dịch vụ độc lập, HTTP/gRPC giữa chúng có thể cần thiết nhưng phải được xem là boundary hệ thống, không phải business logic của controller.

### 14.3. Bỏ kiểm tra quyền vì job là “nội bộ”

Một queue không mặc định là nguồn tin cậy. Service account của worker cần được cấp quyền tối thiểu; message cần được xác thực hoặc nhận từ hạ tầng đã giới hạn publisher. Use case tiếp tục kiểm tra quyền cấp ứng dụng. Không để `actor = { permissions: ["*"] }` được tự tạo từ dữ liệu bên ngoài.

### 14.4. Dùng `Date.now()` trực tiếp trong use case

Unit test phải phụ thuộc giờ chạy hoặc sửa global clock. Đưa thời gian qua `Clock` port, có fake clock trong test; đồng thời xác định nguồn thời gian đáng tin và cách giải quyết lệch đồng hồ khi chạy nhiều máy.

### 14.5. Cho use case biết SQL hoặc SDK của queue

Một interactor gọi trực tiếp `db.query()`, `queue.ack()` hoặc `process.exit()` sẽ gắn mục tiêu nghiệp vụ với công nghệ/kênh. Dùng output port cho I/O; ack, log, exit code nằm ở adapter ngoài.

### 14.6. Coi mọi lỗi đều retry được

`NOT_DUE` cần hẹn lại đúng thời điểm, `FORBIDDEN` là vấn đề quyền, `INELIGIBLE` có thể kết thúc job, `CONFLICT` cần đọc lại; chỉ lỗi tạm thời và điều kiện có thể thay đổi mới phù hợp với retry. Retry mù quáng gây vòng lặp, tải hệ thống hoặc tác động trùng.

### 14.7. Đánh đồng “gọi lại an toàn” với “luôn trả cùng phản hồi”

Một thao tác có thể idempotent về tác động nhưng lần đầu trả `EXPIRED` và lần sau trả `ALREADY_EXPIRED`. Nếu sản phẩm yêu cầu **replay chính xác kết quả**, phải lưu idempotency key/kết quả và thiết kế chính sách riêng.

### 14.8. Ép nhiều use case khác mục tiêu vào một phương thức

`changeReservationStatus(id, targetStatus, force, skipChecks)` thường cho phép bỏ qua invariant và làm mờ mục tiêu. `ExpireReservation`, `ConfirmReservation` và `CancelReservation` có thể dùng cùng entity/repository nhưng là **các use case khác nhau** nếu actor, điều kiện và kết quả khác nhau.

### 14.9. Tạo port chỉ để “đủ Clean Architecture”

Không phải hàm thuần nào cũng cần interface. Port nên xuất hiện tại **ranh giới có phụ thuộc cần đảo chiều**: database, hệ thống ngoài, đồng hồ hoặc một capability cần fake. Một domain function thuần có thể được gọi trực tiếp từ application.

### 14.10. Chỉ kiểm thử use case bằng fake, bỏ test port thật

Fake có thể trả `SAVED` dù SQL adapter thực tế chỉ làm `UPDATE` không điều kiện. Cần integration/contract test cho cơ chế nguyên tử, mapping và transaction, đặc biệt với nghiệp vụ có tranh chấp.

## 15. Quy trình thiết kế và refactor một use case đa kênh

1. **Viết mục tiêu nghiệp vụ bằng một câu:** tác nhân muốn đạt kết quả gì, không đề cập HTTP route, lệnh shell hay job name.
2. **Tách use case theo mục tiêu:** hết hạn, xác nhận, hủy là các hành động khác nhau nếu có chính sách riêng.
3. **Đặc tả input/output:** dữ liệu bắt buộc, nguồn tin cậy của actor, kết quả thành công và lỗi dự kiến.
4. **Liệt kê invariant:** điều kiện nào thuộc entity/domain service; application cần điều phối gì.
5. **Xác định output ports:** lưu trữ, đồng hồ, phát sự kiện, dịch vụ ngoài và các cam kết.
6. **Viết interactor chỉ phụ thuộc phía trong:** không nhập framework, logger SDK, ORM hoặc queue client.
7. **Tạo fake cho unit test:** cho phép kiểm soát thời gian, dữ liệu, xung đột và lỗi.
8. **Viết adapter từng kênh:** HTTP mapping, CLI argument/exit code, worker scheduling/ack/retry.
9. **Lắp ghép ở composition root:** mỗi process/kênh có thể có cấu hình riêng nhưng dùng cùng hợp đồng nghiệp vụ.
10. **Kiểm thử tích hợp:** SQL update có điều kiện, authentication boundary, duplicate messages, lỗi sau commit.
11. **Xóa logic trùng:** controller, CLI và worker không còn mỗi nơi một phép kiểm tra trạng thái khác nhau.
12. **Kiểm tra import/dependency:** vòng trong không phụ thuộc các adapter; đổi kênh gọi không cần sửa entity/use case.

Khi chuyển một hệ thống đang chạy, nên viết test mô tả hành vi hiện tại trước, thay từng kênh bằng adapter gọi use case mới và so sánh kết quả theo hợp đồng. Đừng thay đồng thời cả nghiệp vụ, giao thức và transaction nếu không có kế hoạch kiểm thử/migration tương ứng.

## 16. Bài tập thực hành

### Bài tập A — Chuyển controller thành use case

Một controller dùng `req.params.id`, đọc bản ghi bằng ORM, kiểm tra `Date.now()`, cập nhật trạng thái và trả `res.status(200)`. Một script CLI đang copy chính thuật toán này.

**Yêu cầu:** liệt kê thành phần cần tách.

**Gợi ý:** Đưa điều kiện trạng thái/thời hạn vào `Reservation` entity; đặt `ExpireReservationInputBoundary` và interactor trong application; tạo `ReservationRepository`, `Clock` ports. HTTP/CLI adapter parse input, tạo actor tin cậy và map result; SQL/system clock adapter thực hiện I/O; composition root nối các dependency.

### Bài tập B — Tác vụ nền chạy trước hạn

Scheduler phát message lúc 09:59:59.999, trong khi giữ chỗ hết hạn lúc 10:00:00.000.

**Yêu cầu:** xác định kết quả application và cách worker xử lý.

**Gợi ý:** Entity trả `NotDueYet`, use case trả `NOT_DUE` và không lưu. Worker cần reschedule theo deadline thực hoặc để cron đúng hạn quét lại; không sửa đồng hồ hoặc bỏ guard để làm “chạy cho xong”.

### Bài tập C — Xác thực qua ba kênh

HTTP client gửi `permissions = ["reservation:expire"]` trong JSON; CLI có flag `--admin`; worker nhận message không có chữ ký/ngữ cảnh publisher.

**Yêu cầu:** nêu rủi ro và đề xuất nguồn actor cho từng kênh.

**Gợi ý:** HTTP lấy danh tính/quyền từ middleware xác thực; CLI dùng SSO/OS policy hoặc service principal đã được cấp quyền; worker dùng identity riêng được quản lý, queue giới hạn publisher. Không nhận quyền tự khai; use case vẫn kiểm tra permission ứng dụng.

### Bài tập D — Hai yêu cầu cạnh tranh

HTTP và worker cùng đọc giữ chỗ `HELD` version `7`. HTTP xác nhận giữ chỗ, worker đánh dấu hết hạn.

**Yêu cầu:** chứng minh vì sao kiểm tra domain trong bộ nhớ chưa đủ và viết điều kiện SQL ngăn lost update.

**Gợi ý:** Cả hai có thể đọc trạng thái cũ. Dùng `UPDATE ... WHERE id = ? AND version = 7 AND status = 'HELD' ...` và tăng version nguyên tử; với worker còn cần `expires_at_epoch_ms <= observedAt`. Chỉ một cập nhật dựa trên cùng version được phép commit. Đọc lại sau `CONFLICT` để quyết định tiếp.

### Bài tập E — Kiểm thử không phụ thuộc thời gian thực

Bạn muốn kiểm thử giới hạn `now == expiresAt` mà không dùng `sleep()`.

**Yêu cầu:** thiết kế fake clock và ba case biên.

**Gợi ý:** `Clock.nowEpochMs()` trả giá trị có thể gán trong test. Với `expiresAt = 10_000`, kiểm tra `9_999` trả `NOT_DUE`, `10_000` trả `EXPIRED` và `10_001` trả `EXPIRED`. Không cần chỉnh đồng hồ hệ thống.

### Bài tập F — Khi nào không tái sử dụng cùng use case?

HTTP cho khách hủy giữ chỗ theo ý muốn; worker đánh dấu giữ chỗ hết hạn; CLI cho quản trị viên xác nhận đặt chỗ.

**Yêu cầu:** có nên gộp cả ba thành `UpdateReservationStatus` chỉ vì cùng sửa bảng `reservations`?

**Gợi ý:** Không nếu mục tiêu, actor và điều kiện nghiệp vụ khác nhau. Tách `CancelReservation`, `ExpireReservation` và `ConfirmReservation`, chia sẻ entity/Value Object/domain policy nơi thích hợp. “Đa kênh” nghĩa là **cùng mục tiêu có thể đi qua nhiều adapter**, không phải mọi mục tiêu ép thành một lệnh kỹ thuật.

### Bài tập G — Worker chết sau commit

Worker đánh dấu một giữ chỗ hết hạn, database commit, nhưng tiến trình chết trước ACK. Queue phát lại cùng message.

**Yêu cầu:** đề xuất kết quả và giải thích idempotency; nếu đồng thời gửi email thì còn cần gì?

**Gợi ý:** Lần chạy lại thấy `EXPIRED` và trả `ALREADY_EXPIRED`, không ghi trạng thái lần hai. Nếu phải gửi email đúng một lần về mặt hiệu ứng, cần thiết kế lưu sự kiện/outbox và idempotent notification consumer với event ID; chỉ có phương thức entity idempotent chưa đủ.

## 17. Checklist review use case đa kênh

- [ ] Use case được đặt tên theo **mục tiêu ứng dụng**, không theo HTTP route hay job runner.
- [ ] Input boundary nhận DTO thuần; không có `Request`, `Response`, ORM model hay queue message type.
- [ ] Actor được tạo từ **nguồn xác thực đáng tin cậy** ở mỗi kênh; use case bảo vệ authorization cần thiết.
- [ ] Entity/domain sở hữu bất biến và chính sách, không nằm độc quyền ở controller/CLI/worker.
- [ ] Use case chỉ phụ thuộc domain và các abstraction phía trong.
- [ ] Đồng hồ, database và I/O được truy cập qua port có hợp đồng rõ.
- [ ] Kết quả và lỗi có ngữ nghĩa trung lập; HTTP/CLI/worker tự ánh xạ theo kênh.
- [ ] Use case không có `process.exit`, `console.log` như cách trả kết quả, `ack/nack` hoặc thư viện framework.
- [ ] Retry, timeout, duplicate message và idempotency được xác định theo **hiệu ứng thật**.
- [ ] Port ghi dữ liệu có điều kiện nguyên tử khi có rủi ro concurrent update.
- [ ] Background scheduler không thể bỏ qua guard về thời gian/trạng thái.
- [ ] Composition root được phép biết adapter; domain/application không import ngược nó.
- [ ] Unit test use case dùng fake repository/clock; adapter và transaction có test riêng.
- [ ] HTTP, CLI và worker gọi **cùng input boundary** cho cùng mục tiêu, không copy chính sách.
- [ ] Những mục tiêu có điều kiện nghiệp vụ khác nhau vẫn được tách thành các use case riêng.

## Kết luận

Thiết kế một use case có thể gọi từ **HTTP, CLI, tác vụ nền hoặc kiểm thử** là bài tập về **sở hữu chính sách và hợp đồng**, không chỉ là thao tác tái sử dụng một hàm. Application công bố input, output, quyền và các bảo đảm; domain giữ bất biến; output port diễn đạt nhu cầu I/O; adapter chuyển giao thức và thực hiện cơ chế; composition root lắp ghép chúng.

Khi nhiều kênh cùng gọi `ExpireReservationInputBoundary`, chúng có thể khác cách xác thực, nhập dữ liệu, hiển thị lỗi và retry, nhưng đều tuân theo một quy tắc chuyển trạng thái. Nhờ **Dependency Rule**, việc thêm một giao diện hoặc thay SQL database không bắt buộc viết lại nghiệp vụ. Unit test có thể gọi trực tiếp interactor bằng fake clock/repository, còn integration test chứng minh adapter thật giữ được cam kết transaction và concurrency.
