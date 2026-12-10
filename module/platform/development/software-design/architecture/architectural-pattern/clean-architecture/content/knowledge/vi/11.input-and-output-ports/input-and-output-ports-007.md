# Mô tả lỗi và bảo đảm của port để adapter có thể được thay thế an toàn

Trong Clean Architecture, **input port** mô tả khả năng mà ứng dụng cung cấp cho tác nhân bên ngoài, còn **output port** mô tả khả năng mà use case cần từ thế giới bên ngoài: lưu dữ liệu, gửi thông điệp, đọc thời gian, gọi dịch vụ khác. **Adapter** thực thi hoặc sử dụng các port đó để nối chính sách với HTTP, SQL, message broker hay framework.

Một port có đúng chữ ký hàm nhưng thiếu mô tả về **lỗi, thứ tự tác dụng phụ và mức bảo đảm** chưa phải là một hợp đồng đủ tốt. Chẳng hạn cả PostgreSQL adapter và HTTP API adapter đều có thể hiện thực `reserveSeat()` trả về `Promise<boolean>`, nhưng:

- Adapter A chỉ trả `true` sau khi **giữ chỗ và commit thành công**.
- Adapter B trả `true` ngay khi **đã gửi yêu cầu** sang dịch vụ khác, dù dịch vụ đó có thể từ chối.
- Adapter C trả `false` khi hết chỗ **lẫn** khi database timeout, khiến use case không biết có nên cho người dùng thử lại.

Ba implementation có cùng kiểu trả về nhưng **không thay thế an toàn cho nhau**. Khi chuyển từ A sang B hoặc C, hệ thống thay đổi ngữ nghĩa nghiệp vụ mà compiler không cảnh báo.

Bài thuộc chương **Input và Output Port** này hướng dẫn viết **hợp đồng hành vi**: tiền điều kiện, hậu điều kiện, mã kết quả nghiệp vụ, lỗi vận hành, tính nguyên tử, nhất quán, idempotency, retry, timeout và kiểm thử hợp đồng. Đây là cơ sở để áp dụng **Dependency Rule** một cách thực chất: entity/use case không cần biết framework hoặc database, trong khi nhiều adapter có thể hoán đổi mà **không phá vỡ kỳ vọng của phía trong**.

## 1. Chữ ký là cần thiết, nhưng chưa đủ

Xét interface:

```typescript
export interface SeatReservationPort {
  reserveSeat(offeringId: string, learnerId: string): Promise<boolean>;
}
```

Chữ ký trên không trả lời được:

1. `true` có nghĩa “đã giữ chỗ”, “đã ghi vào hàng đợi” hay “đã có chỗ từ trước”?
2. `false` là hết chỗ, lớp đã đóng, đầu vào không hợp lệ hay lỗi mạng?
3. Nếu cùng yêu cầu chạy hai lần, hệ thống có **giữ hai chỗ** không?
4. Nếu hai học viên tranh chỗ cuối cùng, port có bảo đảm tối đa một người thắng không?
5. Nếu socket đứt sau khi lệnh được gửi, adapter có biết transaction đã commit không?
6. Khi dùng một adapter mới đọc từ replica, kết quả có thể cũ bao lâu?
7. Nếu nhận lỗi, người gọi có thể retry ngay không, có cần cùng idempotency key không?

**Interface chỉ mô tả hình dạng**; hợp đồng port phải mô tả cả **ngữ nghĩa quan sát được** trong tình huống bình thường, biên và lỗi.

Một cấu trúc đặc tả hữu ích:

| Thành phần hợp đồng | Câu hỏi phải có câu trả lời |
| --- | --- |
| Mục tiêu | Port cung cấp khả năng nghiệp vụ nào? |
| Input và phạm vi | Đơn vị dữ liệu, nguồn danh tính, giới hạn, định danh/idempotency key là gì? |
| Tiền điều kiện | Trước khi gọi, phía trong phải bảo đảm điều gì? |
| Kết quả thành công | Khi resolve, điều gì đã thực sự được xác lập? |
| Kết quả bị từ chối | Những lý do nghiệp vụ nào được phân biệt? |
| Bất biến | Điều gì không bao giờ bị vi phạm, kể cả khi đồng thời? |
| Atomicity | Những ghi nhận nào phải cùng commit hoặc cùng rollback? |
| Nhất quán | Kết quả và các lần đọc sau nhất quán ở mức nào? |
| Idempotency | Cùng request ID được gọi lại có tác dụng gì? |
| Lỗi vận hành | Lỗi nào chắc chắn chưa commit, lỗi nào không xác định? |
| Retry/timeout | Khi nào được retry, cách xác minh kết quả thế nào? |
| Phi chức năng | Quy mô dữ liệu, timeout, bảo mật, quan sát và giới hạn cụ thể nếu cần |

Một contract không nhất thiết là một đặc tả quá dài. Nhưng phần nào **ảnh hưởng quyết định của use case** hoặc khả năng thay adapter thì phải được làm rõ, kiểm chứng được và được lưu cùng API của port.

## 2. Phân biệt input port, output port và hợp đồng theo hai hướng

```mermaid
flowchart LR
    Actor["Học viên / tác nhân"] --> HTTP["HTTP controller (input adapter)"]
    HTTP --> IN["ReserveSeatInputPort"]
    UC["ReserveSeatUseCase (application)"] -->|implements| IN
    UC --> OUT["SeatReservationPort (output port)"]
    SQL["PostgreSQL adapter"] -->|implements| OUT
    API["Remote Reservation API adapter"] -->|implements| OUT
    ROOT["Composition root"] --> UC
    ROOT --> SQL
    ROOT --> API
```

*Các cạnh `implements` thể hiện quan hệ hiện thực interface; những cạnh từ tác nhân thể hiện tương tác. Trong mã nguồn, use case định nghĩa/implement input port và phụ thuộc output port; adapter ngoài phụ thuộc hợp đồng trong. Composition root chọn **một implementation phù hợp** để ghép vào use case.*

### 2.1. Input port cam kết điều gì với tác nhân?

Ví dụ `ReserveSeatInputPort.execute(command)` có thể cam kết:

- Kiểm tra dữ liệu bắt buộc và trả kết quả có cấu trúc.
- Không cho tác nhân tự nhận danh tính của học viên khác; input adapter cung cấp `learnerId` từ ngữ cảnh xác thực đáng tin cậy.
- Trả `RESERVED` **chỉ khi** một chỗ đã được giữ và commit theo contract output port.
- Trả các kết quả `OFFERING_FULL`, `OFFERING_CLOSED`, `IDEMPOTENCY_KEY_REUSED` nếu chính sách từ chối.
- Không trả “chắc chắn thất bại” nếu trạng thái commit **chưa thể xác minh**.

Input adapter chuyển HTTP, CLI hay message thành command và chuyển kết quả use case ra giao thức. HTTP status là **cách biểu diễn ở vòng ngoài**, không nên xâm nhập interface/application.

### 2.2. Output port cam kết điều gì với use case?

`SeatReservationPort.reserve(command)` có thể cam kết:

- Quyết định **nguyên tử** về việc giữ chỗ và ghi yêu cầu idempotency.
- Không phân bổ vượt chỉ tiêu, không tạo hai chỗ hoạt động cho cùng học viên/đợt lớp.
- Hoàn tất commit trước khi trả `RESERVED`.
- Cho biết rõ **từ chối nghiệp vụ** hoặc **không xác định kết quả**.
- Không lộ `SQLException`, `PrismaClientKnownRequestError` hay status code HTTP từ hệ thống ngoài.

Use case nêu **điều phải được bảo đảm**; adapter quyết định **cơ chế thực hiện**, chẳng hạn transaction, unique index, conditional update, compare-and-set hoặc service API có hợp đồng tương đương.

## 3. Ví dụ xuyên suốt: giữ một chỗ trong đợt mở lớp

Giả sử nền tảng có các khái niệm:

- **Đợt mở lớp** (`CourseOffering`): có `capacity`, `reservedCount` và trạng thái nhận giữ chỗ.
- **Lượt giữ chỗ** (`SeatReservation`): gắn một học viên với một đợt lớp, có `reservationId` ổn định.
- **Yêu cầu giữ chỗ** (`ReserveSeat`): do học viên gửi, kèm `requestId` không đổi khi retry.

Các giả định nghiệp vụ của **ví dụ này**:

**R1.** Chỉ có thể giữ chỗ khi đợt lớp đang mở nhận giữ chỗ.

**R2.** Không được có quá `capacity` lượt giữ chỗ hoạt động.

**R3.** Một học viên không được có hai lượt giữ chỗ hoạt động trong cùng một đợt lớp.

**R4.** Một yêu cầu có `requestId` giống nhau và **cùng input** phải cho kết quả cuối như nhau, kể cả khi bị gửi lại sau mất kết nối; không phân bổ chỗ lần nữa.

**R5.** Tái sử dụng cùng `requestId` nhưng **khác `offeringId` hoặc `learnerId`** phải bị từ chối thay vì áp vào yêu cầu cũ.

**R6.** Các kết quả nghiệp vụ, kể cả từ chối `OFFERING_FULL`, `OFFERING_CLOSED` và `OFFERING_NOT_FOUND`, được ghi lại với `requestId` khi giao dịch quyết định thành công. Việc replay dùng **kết quả lịch sử của yêu cầu**, dù sức chứa/trạng thái đợt lớp đã thay đổi sau đó.

**R7.** Lỗi vận hành mà adapter **không biết giao dịch có commit hay không** phải được biểu diễn riêng. Không được tự đổi thành “hết chỗ”, “chưa giữ chỗ” hay “đã giữ chỗ”.

Đây là **đặc tả minh họa**, không phải quy trình bắt buộc cho mọi hệ thống giáo dục. Trong dự án thực, thời hạn giữ chỗ, hủy giữ chỗ, thanh toán, thứ tự ưu tiên và quy tắc sửa chỉ tiêu cần được thống nhất thêm. Sự khác biệt đó phải thể hiện trong contract trước khi thay adapter.

### 3.1. Một bảng quyết định minh bạch

| Điều kiện ở thời điểm quyết định của giao dịch | Kết quả port | Bảo đảm |
| --- | --- | --- |
| `requestId` đã có cùng input và kết quả được lưu | Kết quả đã lưu | Không chạy lại tác dụng phụ |
| `requestId` đã có nhưng input khác | `IDEMPOTENCY_KEY_REUSED` | Không đổi dữ liệu giữ chỗ |
| Đợt lớp không tồn tại | `OFFERING_NOT_FOUND` | Không tạo lượt giữ chỗ |
| Học viên đã có giữ chỗ hoạt động tại đợt lớp | `ALREADY_RESERVED` cùng `reservationId` cũ | Không tăng số chỗ đã giữ |
| Đợt lớp đã đóng | `OFFERING_CLOSED` | Không tạo lượt giữ chỗ |
| Đợt lớp mở, nhưng đã đủ chỉ tiêu | `OFFERING_FULL` | Không tạo lượt giữ chỗ |
| Đợt lớp mở, học viên chưa giữ, còn chỗ | `RESERVED` cùng ID mới | Ghi giữ chỗ và tăng số đã giữ trong cùng giao dịch |

Thứ tự trên là một phần của contract: nếu học viên **đã giữ chỗ**, trả `ALREADY_RESERVED` ngay cả khi đợt lớp sau đó đóng. Adapter khác không được tùy ý kiểm tra “đã đóng” trước rồi trả `OFFERING_CLOSED` cho cùng dữ liệu, bởi kết quả đã đổi ý nghĩa.

R6 có hệ quả quan trọng: lần đầu nhận `OFFERING_FULL` rồi gọi lại **cùng requestId** sau khi có người hủy vẫn nhận `OFFERING_FULL`. Đó là replay **một yêu cầu cũ**, không phải tạo yêu cầu mới. Để thử lại theo điều kiện mới, tác nhân dùng **requestId mới**. Phải diễn giải điều này cho client và nhóm kiểm thử.

## 4. Kết quả nghiệp vụ không phải lỗi vận hành

Một quyết định như “hết chỗ” là **kết quả có ý nghĩa nghiệp vụ**; PostgreSQL chết giữa transaction lại là **sự cố vận hành**. Nếu cả hai đều trả `false`, phía application sẽ không thể quyết định đúng.

### 4.1. Phân loại hữu ích

| Nhóm | Ví dụ | Cách port báo | Use case nên hiểu |
| --- | --- | --- | --- |
| **Thành công** | Giữ được chỗ | `RESERVED` + ID | Bất biến đã được bảo đảm và commit |
| **Đã đạt mục tiêu từ trước** | Học viên đã giữ chỗ | `ALREADY_RESERVED` + ID | Không tạo giữ chỗ mới |
| **Từ chối nghiệp vụ** | Đóng lớp, hết chỗ, không có lớp | `OFFERING_CLOSED`, `OFFERING_FULL`, `OFFERING_NOT_FOUND` | Một quyết định có thể hiển thị cho tác nhân |
| **Vi phạm hợp đồng idempotency** | Một request ID dùng cho input khác | `IDEMPOTENCY_KEY_REUSED` | Không retry bằng payload khác với cùng key |
| **Chưa commit, đã xác nhận** | Giao dịch rollback thành công hoặc chưa hề gửi | Lỗi `NOT_COMMITTED` | Có thể thử lại cùng key theo chính sách retry |
| **Kết quả chưa rõ** | Mất kết nối sau khi gửi COMMIT | Lỗi `OUTCOME_UNKNOWN` | Có thể đã giữ chỗ; cần tra cứu hoặc retry **cùng key** |
| **Dữ liệu adapter không hợp lệ** | Row sai enum, thiếu ID trong kết quả thành công | Lỗi `INVALID_ADAPTER_DATA` | Vấn đề tích hợp/dữ liệu, không hiển thị là “hết chỗ” |
| **Lỗi lập trình bất ngờ** | Null sai kiểu, bug không dự đoán | Exception không thuộc contract | Cơ chế xử lý lỗi chung, ghi nhận để sửa |

**Không được giả định mọi exception có nghĩa thao tác không commit**. Kể cả khi client nhận timeout, database hoặc dịch vụ bên ngoài có thể vẫn hoàn tất thao tác.

### 4.2. Hành động retry phụ thuộc mức chắc chắn

```mermaid
flowchart TD
    A["Gọi output port"] --> B{"Nhận được gì?"}
    B -->|"Quyết định nghiệp vụ"| C["Trả kết quả xác định"]
    B -->|"NOT_COMMITTED"| D["Retry cùng requestId nếu phù hợp"]
    B -->|"OUTCOME_UNKNOWN"| E["Tra cứu kết quả hoặc retry cùng requestId"]
    B -->|"INVALID_ADAPTER_DATA"| F["Báo lỗi nội bộ / điều tra"]
    C --> G["Không diễn giải lại outcome"]
    D --> H["Không thay payload khi retry"]
    E --> H
```

**`OUTCOME_UNKNOWN` không phải trạng thái nghiệp vụ “Đang xử lý”**. Nó có nghĩa *application hiện chưa chứng minh được quyết định cuối cùng*. Khi hệ thống hỗ trợ truy vấn `GetReservationRequestResult(requestId)`, client có thể đối soát kết quả; hoặc gửi lại **cùng idempotency key và cùng input** để port trả kết quả đã lưu. Nếu giao dịch ban đầu còn đang xử lý, adapter phải tuần tự hóa/đợi đúng cách thay vì cho phép ghi trùng.

## 5. Viết contract thành các bảo đảm có thể kiểm thử

Một đặc tả ngắn đặt ngay gần output port có thể như sau:

> **SeatReservationPort.reserve(command)**
>
> - **Tiền điều kiện:** `requestId`, `learnerId`, `offeringId` là chuỗi định danh không rỗng, đã kiểm tra tại input boundary; `learnerId` được lấy từ ngữ cảnh xác thực.
> - **Hậu điều kiện:** khi resolve `RESERVED`, một lượt giữ chỗ hoạt động đã được persist/commit với `reservationId` trả về; `reservedCount ≤ capacity`.
> - **Không trùng:** tại một thời điểm, mỗi cặp (`offeringId`, `learnerId`) có tối đa một lượt giữ chỗ hoạt động.
> - **Nguyên tử:** ghi reservation, cập nhật số chỗ và ghi quyết định idempotency hoặc cùng commit, hoặc không ghi thay đổi nào.
> - **Replay:** cùng `requestId` và input trả cùng kết quả cuối đã ghi; payload khác trả `IDEMPOTENCY_KEY_REUSED`.
> - **Lỗi:** chỉ được báo `NOT_COMMITTED` nếu biết chắc yêu cầu không commit; nếu không xác định, báo `OUTCOME_UNKNOWN`.
> - **Nhất quán:** quyết định giữ chỗ không dựa vào đọc replica trễ khiến vượt chỉ tiêu; kết quả trả về sau commit, nhìn thấy khi đọc theo đường có mức nhất quán đã cam kết.
> - **Giới hạn:** contract không hứa độ trễ cố định, không hứa chuyển email thành công hay xử lý thanh toán; các khả năng đó thuộc port/hợp đồng khác.

Các bảo đảm trên **mạnh hơn** việc “cùng kiểu TypeScript”. Nếu một HTTP adapter phía sau chỉ hỗ trợ `202 Accepted` mà chưa xác nhận giữ chỗ, nó **không thể hiện thực trung thực contract này** nếu không có cơ chế bổ sung để xác minh kết quả cuối.

### Bảo đảm phải đủ rõ nhưng không rò rỉ cơ chế

| Không nên đưa vào contract của lõi | Nên diễn đạt ở mức chính sách |
| --- | --- |
| “Dùng `SELECT ... FOR UPDATE` của PostgreSQL” | “Mỗi quyết định giữ chỗ phải nguyên tử theo đợt lớp” |
| “Bắt `SQLSTATE 23505` rồi trả false” | “Không tạo giữ chỗ thứ hai; trả `ALREADY_RESERVED`” |
| “Tăng cột `reserved_count` trước commit” | “Kết quả thành công không làm vượt chỉ tiêu” |
| “Gọi Redis `SETNX` rồi coi là đã giữ chỗ” | “Idempotency và thay đổi giữ chỗ có cùng mức bền vững đã cam kết” |
| “Bắt mọi timeout thành hết chỗ” | “Phân biệt không commit chắc chắn với kết quả chưa biết” |
| “Nếu dùng Kafka thì gửi event đúng một lần” | “Định nghĩa rõ trùng message, idempotency và delivery semantics nếu có” |

Dependency Rule giữ loại cơ chế bên ngoài **không chảy ngược vào port/use case**. Adapter được thay nhưng **chính sách/hậu điều kiện vẫn là tiêu chuẩn đánh giá**.

## 6. Định nghĩa interface và lỗi có cấu trúc bằng TypeScript

Dưới đây là ví dụ theo các giả định R1–R7. Các khối biểu thị **những file riêng** và được viết để chạy độc lập với framework.

### 6.1. Các kiểu kết quả của port

```typescript
// application/reserve-seat/contracts.ts

export type ReserveSeatCommand = Readonly<{
  requestId: string;
  offeringId: string;
  learnerId: string;
}>;

export type ReservationDecision =
  | { kind: "RESERVED"; reservationId: string }
  | { kind: "ALREADY_RESERVED"; reservationId: string }
  | { kind: "OFFERING_NOT_FOUND" }
  | { kind: "OFFERING_CLOSED" }
  | { kind: "OFFERING_FULL" }
  | { kind: "IDEMPOTENCY_KEY_REUSED" };

export type ReserveSeatResponse =
  | ReservationDecision
  | { kind: "INVALID_INPUT" }
  | { kind: "SERVICE_UNAVAILABLE" }
  | { kind: "OUTCOME_UNKNOWN"; requestId: string }
  | { kind: "INTERNAL_FAILURE" };

// Lỗi vận hành port, không phải chi tiết của DB hoặc HTTP.
export type PortFailureCode =
  | "NOT_COMMITTED"
  | "OUTCOME_UNKNOWN"
  | "INVALID_ADAPTER_DATA";

export class PortFailure extends Error {
  constructor(public readonly code: PortFailureCode) {
    super(code);
    this.name = "PortFailure";
  }
}

// Input port: adapter giao diện gọi use case qua interface này.
export interface ReserveSeatInputPort {
  execute(command: ReserveSeatCommand): Promise<ReserveSeatResponse>;
}

// Output port: một khả năng nguyên tử mà use case yêu cầu.
export interface SeatReservationPort {
  reserve(command: ReserveSeatCommand): Promise<ReservationDecision>;
}
```

Những quyết định `OFFERING_FULL`/`OFFERING_CLOSED` không được ném dưới dạng lỗi driver; chúng nằm trong **union kết quả nghiệp vụ**. `PortFailure` chỉ thể hiện tình huống vận hành mà phía application cần phân loại rõ.

Tên `NOT_COMMITTED` trong contract này **đòi bằng chứng chắc chắn**: chưa dispatch, hoặc rollback được xác nhận. Adapter không được suy luận điều đó chỉ từ một timeout chung. `INVALID_ADAPTER_DATA` thường phải đi kèm log/telemetry ở vòng ngoài; không trả payload hay thông tin kết nối nhạy cảm cho người dùng.

### 6.2. Interactor dùng output port và trả hợp đồng của input port

```typescript
// application/reserve-seat/ReserveSeatUseCase.ts
import {
  PortFailure,
  type ReserveSeatCommand,
  type ReserveSeatInputPort,
  type ReserveSeatResponse,
  type SeatReservationPort
} from "./contracts";

function hasValue(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

export class ReserveSeatUseCase implements ReserveSeatInputPort {
  constructor(private readonly seats: SeatReservationPort) {}

  async execute(
    command: ReserveSeatCommand
  ): Promise<ReserveSeatResponse> {
    if (!hasValue(command.requestId) ||
        !hasValue(command.offeringId) ||
        !hasValue(command.learnerId)) {
      return { kind: "INVALID_INPUT" };
    }

    try {
      return await this.seats.reserve(command);
    } catch (error: unknown) {
      if (!(error instanceof PortFailure)) {
        // Bug/exception ngoài hợp đồng: để error boundary ghi nhận.
        throw error;
      }
      switch (error.code) {
        case "NOT_COMMITTED":
          return { kind: "SERVICE_UNAVAILABLE" };
        case "OUTCOME_UNKNOWN":
          return { kind: "OUTCOME_UNKNOWN",
                   requestId: command.requestId };
        case "INVALID_ADAPTER_DATA":
          return { kind: "INTERNAL_FAILURE" };
      }
    }
  }
}
```

Use case không cần biết SQL transaction, isolation level hay HTTP status. **Quy tắc sức chứa và idempotency** được ghi trong hợp đồng phía trong; output port được thiết kế như một **thao tác nguyên tử** vì chỉ `findOffering()` rồi `saveReservation()` qua hai lệnh rời sẽ khó bảo đảm R2–R5 nếu không có transaction boundary phù hợp.

Trong hệ thống phức tạp hơn, một **entity/domain policy** có thể định nghĩa các điều kiện hợp lệ (ví dụ `CourseOffering.canReserve()`) và use case điều phối các luật đó; adapter thực thi cơ chế nhất quán tương đương ở thời điểm commit. Ví dụ này cố ý tập trung **hợp đồng lỗi và bảo đảm của port**, không nhét thêm quyền quyết định chính sách tùy ý vào SQL adapter.

**Một điểm quan trọng:** giả định ở đây `ReserveSeatUseCase` luôn thực hiện một lần gọi output port. Với use case gọi **nhiều output port**, cần xác định chính xác phạm vi giao dịch, thất bại từng bước, outbox/saga và khả năng compensation. Không thể suy ra “toàn use case là nguyên tử” chỉ vì mỗi port riêng lẻ là nguyên tử.

## 7. Adapter PostgreSQL: mapping lỗi và bảo đảm, không chỉ implement kiểu

Một SQL adapter có thể thực thi port bằng transaction, unique constraint, khóa trên đợt lớp và bảng lưu quyết định idempotency. Ta tách **cơ chế truy cập SQL cụ thể** sau một gateway của infrastructure để thấy rõ ranh giới:

### 7.1. Gateway là chi tiết infrastructure

```typescript
// infrastructure/seats/SqlReservationGateway.ts
import type {
  ReserveSeatCommand
} from "../../application/reserve-seat/contracts";

export type StorageDecision =
  | { type: "CREATED"; reservationId: string }
  | { type: "EXISTS"; reservationId: string }
  | { type: "NOT_FOUND" }
  | { type: "CLOSED" }
  | { type: "FULL" }
  | { type: "KEY_REUSED" };

export type GatewayFailureKind =
  | "ROLLBACK_CONFIRMED"
  | "COMMIT_UNCERTAIN"
  | "INVALID_STORED_DATA";

export class GatewayFailure extends Error {
  constructor(public readonly kind: GatewayFailureKind) {
    super(kind);
    this.name = "GatewayFailure";
  }
}

export interface SqlReservationGateway {
  // Contract nội bộ của infrastructure; tự quản lý transaction.
  runAtomicReservation(
    command: ReserveSeatCommand
  ): Promise<StorageDecision>;
}
```

Interface `SqlReservationGateway` **không phải output port của application**. Nó là cách tổ chức code bên trong adapter và được phép phụ thuộc vào driver, transaction manager hoặc ORM. Cần có implementation thực sự với transaction đúng như contract; chỉ đặt tên `runAtomicReservation` không tự mang lại atomicity.

### 7.2. Mapping kết quả và lỗi về ngôn ngữ port

```typescript
// infrastructure/seats/SqlSeatReservationAdapter.ts
import {
  PortFailure,
  type ReserveSeatCommand,
  type ReservationDecision,
  type SeatReservationPort
} from "../../application/reserve-seat/contracts";
import {
  GatewayFailure,
  type SqlReservationGateway,
  type StorageDecision
} from "./SqlReservationGateway";

function mapDecision(value: StorageDecision): ReservationDecision {
  switch (value.type) {
    case "CREATED":
    case "EXISTS":
      if (!value.reservationId) {
        throw new PortFailure("INVALID_ADAPTER_DATA");
      }
      return value.type === "CREATED"
        ? { kind: "RESERVED", reservationId: value.reservationId }
        : { kind: "ALREADY_RESERVED",
            reservationId: value.reservationId };
    case "NOT_FOUND": return { kind: "OFFERING_NOT_FOUND" };
    case "CLOSED": return { kind: "OFFERING_CLOSED" };
    case "FULL": return { kind: "OFFERING_FULL" };
    case "KEY_REUSED": return { kind: "IDEMPOTENCY_KEY_REUSED" };
    default: throw new PortFailure("INVALID_ADAPTER_DATA");
  }
}

export class SqlSeatReservationAdapter
  implements SeatReservationPort {
  constructor(private readonly gateway: SqlReservationGateway) {}

  async reserve(
    command: ReserveSeatCommand
  ): Promise<ReservationDecision> {
    let decision: StorageDecision;
    try {
      decision = await this.gateway.runAtomicReservation(command);
    } catch (error: unknown) {
      if (!(error instanceof GatewayFailure)) throw error;

      switch (error.kind) {
        case "ROLLBACK_CONFIRMED":
          throw new PortFailure("NOT_COMMITTED");
        case "COMMIT_UNCERTAIN":
          throw new PortFailure("OUTCOME_UNKNOWN");
        case "INVALID_STORED_DATA":
          throw new PortFailure("INVALID_ADAPTER_DATA");
      }
    }
    return mapDecision(decision);
  }
}
```

Sơ đồ mapping:

| Gateway/driver phát hiện | SQL adapter trả cho application | Có được hiểu là thất bại nghiệp vụ không? |
| --- | --- | --- |
| Giao dịch commit và tạo chỗ | `RESERVED` | Không; thành công |
| Đã giữ chỗ hoạt động, không thêm chỗ | `ALREADY_RESERVED` | Không; mục tiêu đã đạt |
| Đã commit quyết định hết chỗ | `OFFERING_FULL` | Có; từ chối theo chính sách |
| Unique conflict được xác minh thuộc cùng learner/offering | `ALREADY_RESERVED` | Không phải “lỗi database” cần lộ ra |
| Cùng key nhưng fingerprint khác | `IDEMPOTENCY_KEY_REUSED` | Vi phạm hợp đồng request |
| Rollback đã xác nhận hoặc chưa dispatch | `PortFailure(NOT_COMMITTED)` | Không; thao tác chưa có quyết định cuối được commit |
| Mất phản hồi sau khi yêu cầu commit | `PortFailure(OUTCOME_UNKNOWN)` | Chưa biết, **không kết luận thất bại** |
| Row từ storage có trạng thái không được hỗ trợ | `PortFailure(INVALID_ADAPTER_DATA)` | Vấn đề dữ liệu/khả năng tương thích |

Cách phân loại **SQLSTATE hoặc exception framework** phụ thuộc driver cụ thể. Ví dụ trên chỉ hiện thực phần **mapping và ý nghĩa**; `SqlReservationGateway` còn cần được hiện thực và kiểm thử. Nếu driver trả lỗi không thể chứng minh rollback, không được gắn nhãn `ROLLBACK_CONFIRMED` cho tiện.

### 7.3. Giao dịch có thể được tổ chức thế nào?

Phác thảo thuật toán **trong một transaction** (pseudo-code, không phải SQL đầy đủ để copy chạy):

```text
reserveAtomically(requestId, offeringId, learnerId):
    BEGIN

    1) Tạo hoặc khóa dòng idempotency theo requestId.
       Lưu fingerprint của (offeringId, learnerId).
       Nếu requestId đã có:
         - fingerprint khác -> KEY_REUSED (không sửa reservation)
         - đã có outcome -> trả outcome đã lưu sau khi bảo đảm
           trạng thái commit của dòng đó

    2) Khóa đợt lớp tương ứng, hoặc bảo đảm quyết định nguyên tử
       bằng một cơ chế conditional update/compare-and-set tương đương.

    3) Kiểm tra theo thứ tự contract:
       - offering không tồn tại -> NOT_FOUND
       - learner đã giữ chỗ hoạt động -> EXISTS (ID cũ)
       - offering đóng -> CLOSED
       - hết chỗ -> FULL
       - còn chỗ -> tạo reservation, tăng reservedCount -> CREATED

    4) Ghi outcome cuối cùng với requestId và fingerprint.
       Các cập nhật reservation, reservedCount và idempotency
       phải nằm trong CÙNG transaction.

    COMMIT
    Chỉ sau khi commit được xác nhận mới return outcome.
```

**Lưu ý với trường hợp “không tìm thấy offering”:** không thể khóa một dòng không tồn tại; cần quyết định chính sách cho giao dịch tạo/đổi offering đồng thời và bảo đảm khả năng ghi kết quả idempotency. Với ví dụ này, quyết định `NOT_FOUND` được lưu như một kết quả cuối; tạo offering cùng ID về sau không làm thay đổi replay của request cũ.

Ví dụ một cơ chế hạn chế vượt chỉ tiêu ở PostgreSQL, khi đã xác nhận các điều kiện khác theo contract:

```sql
UPDATE course_offerings
SET reserved_count = reserved_count + 1
WHERE id = :offering_id
  AND is_open = TRUE
  AND reserved_count < capacity
RETURNING id;
```

Câu SQL trên là **cơ chế**, không phải toàn bộ implementation port: nó **chưa** xử lý idempotency, duplicate learner, hủy giữ chỗ, lock order, kết quả rõ ràng khi update 0 row và việc commit cùng reservation. Để giữ invariant R3, có thể bổ sung unique constraint/index theo quy tắc “chỉ một reservation hoạt động”:

```sql
CREATE UNIQUE INDEX uniq_active_learner_reservation
ON seat_reservations (offering_id, learner_id)
WHERE status = 'ACTIVE';
```

Khi có nhiều kiểu thao tác cùng đổi `reservedCount` (giữ/hủy/chuyển lớp), **tất cả các đường ghi** phải tuân thủ cùng một chiến lược transaction và bất biến. Nếu chỉ adapter mới có khóa mà các luồng cũ vẫn cập nhật tùy ý, contract của toàn hệ thống chưa được bảo đảm.

### 7.4. Không tuyên bố “exactly once” thiếu điều kiện

Transaction database có thể cung cấp **effect-once** cho một request ID trong phạm vi lưu trữ được thiết kế, chứ không đương nhiên tạo “gửi message exactly once” trên mạng. Nếu use case còn phát `SeatReserved` tới broker:

- Một đường thường dùng là **transactional outbox**: ghi reservation và outbox record trong cùng DB transaction.
- Publisher có thể gửi lặp khi retry; consumer nên hỗ trợ **idempotent processing**.
- Contract phải nêu rõ là **at-least-once**, **at-most-once** hay mức bảo đảm khác ở từng boundary, không che khác biệt bằng `Promise<void>`.

Chỉ bổ sung sự kiện/notification nếu mục tiêu nghiệp vụ thật sự cần; không mở rộng bảo đảm giữ chỗ sang email hoặc event một cách ngầm định.

## 8. Retry, timeout và tình huống “đã commit nhưng không nhận được phản hồi”

Giả sử request giữ chỗ đến PostgreSQL:

```mermaid
sequenceDiagram
    participant Client as HTTP adapter
    participant UC as ReserveSeat use case
    participant DB as SQL adapter / DB
    Client->>UC: ReserveSeat(requestId=R-17)
    UC->>DB: reserve(R-17)
    DB->>DB: COMMIT reservation và idempotency
    Note over UC,DB: Kết nối mất trước khi trả kết quả
    DB--xUC: Không nhận được xác nhận COMMIT
    UC-->>Client: OUTCOME_UNKNOWN(R-17)
    Client->>UC: Retry cùng R-17, cùng input
    UC->>DB: reserve(R-17)
    DB-->>UC: RESERVED (outcome đã lưu)
    UC-->>Client: RESERVED (cùng reservationId)
```

Trong sơ đồ, giao dịch đầu **đã commit** nhưng ứng dụng không nhận được phản hồi. Một adapter sai có thể diễn giải timeout thành `NOT_COMMITTED` và tạo lượt giữ chỗ thứ hai ở lần retry. Adapter đúng cần **truy vấn kết quả request ID** hoặc thực hiện lại thao tác idempotent để trả outcome đã ghi.

### Các câu hỏi cần ghi vào contract khi retry

1. **Key thuộc phạm vi nào?** Toàn hệ thống, theo tenant, theo actor, hay theo một lệnh cụ thể?
2. **Payload nào được ràng buộc với key?** Ở ví dụ là cặp `offeringId`/`learnerId` cùng namespace request.
3. **Bao lâu lưu lịch sử idempotency?** Nếu xóa sau một TTL, việc retry **sau TTL** có thể tạo thao tác mới; contract phải ghi giới hạn và chính sách dọn dữ liệu.
4. **Có ghi kết quả từ chối không?** Ví dụ này **có**; do đó `FULL`/`CLOSED` replay không đổi cho cùng key.
5. **Nếu hai request cùng key đến đồng thời?** Phải khóa/tuần tự hóa hoặc đưa ra cơ chế chờ và truy vấn; không thực hiện hai tác dụng phụ.
6. **Nếu request cũ vẫn đang chạy?** Không được coi chưa thấy bản ghi là “chưa xảy ra” rồi ghi chồng.
7. **Client cần làm gì khi UNKNOWN?** Tra cứu bằng key hoặc retry **cùng key, cùng input** theo quy định; không tự chuyển sang key mới.

Một timeout không phải lời khẳng định “không có thay đổi nào đã xảy ra”. Điểm này phải được viết thành **hợp đồng đầu ra**, tài liệu API và bài kiểm thử gây lỗi có chủ đích (*fault injection*).

## 9. Hợp đồng lỗi của input port và chuyển đổi sang HTTP

Output port đã có tập kết quả và lỗi nội bộ; input port cần **dịch thành điều người gọi hiểu** mà không rò rỉ driver exception.

| `ReserveSeatResponse.kind` | Ý nghĩa đối với tác nhân | Gợi ý mapping HTTP ở input adapter |
| --- | --- | --- |
| `RESERVED` | Chỗ đã được giữ thành công | 201 Created, trả `reservationId` |
| `ALREADY_RESERVED` | Đã có chỗ hoạt động, không giữ thêm | 200 OK, trả `reservationId` hiện có |
| `OFFERING_NOT_FOUND` | Không tìm thấy đợt mở lớp | 404 Not Found |
| `OFFERING_CLOSED` | Đợt lớp không nhận giữ chỗ | 409 Conflict |
| `OFFERING_FULL` | Hết chỗ | 409 Conflict |
| `IDEMPOTENCY_KEY_REUSED` | Key cũ được sử dụng với input khác | 409 Conflict, yêu cầu sửa cách gọi |
| `INVALID_INPUT` | Định danh/đầu vào không hợp lệ | 400 Bad Request |
| `SERVICE_UNAVAILABLE` | Không commit, tạm không thực hiện được | 503 Service Unavailable nếu phù hợp |
| `OUTCOME_UNKNOWN` | Chưa xác minh được đã commit hay chưa | Lỗi hạ tầng có mã/JSON rõ; **không** khẳng định thất bại |
| `INTERNAL_FAILURE` | Lỗi dữ liệu/adapter cần kiểm tra | 500 Internal Server Error, không lộ chi tiết |

**Mã HTTP chỉ là một lựa chọn của adapter**, không phải một phần của `ReserveSeatInputPort`. Chẳng hạn với một API công khai, nhóm có thể quyết định mã 503 hoặc 504 cho lỗi trạng thái chưa biết và trả body `code: "OUTCOME_UNKNOWN"` kèm `requestId`; dù chọn mã nào, tài liệu phải cảnh báo **không được suy ra giao dịch chắc chắn chưa commit**.

Với `OUTCOME_UNKNOWN`, **không dùng HTTP 202 Accepted một cách tùy ý** nếu thực sự chưa biết yêu cầu được tiếp nhận hay chưa: 202 có thể khiến client hiểu rằng server đã chấp nhận xử lý. Chọn cách phản hồi đúng nghĩa, bảo toàn key và cung cấp quy trình đối soát.

### Danh tính và bảo mật tại boundary

HTTP adapter phải xác định `learnerId` từ principal đã xác thực và chỉ truyền giá trị hợp lệ vào use case. Nếu cho client tự gửi ID của người khác, dù port bảo đảm atomicity thì hệ thống vẫn có lỗ hổng authorization.

Port có thể quy định input đã được xác thực hoặc use case phải được cung cấp một `AuthorizationPolicy` ở phía trong. **Không lẫn “truy cập được database” với “được phép giữ chỗ cho người khác”**. Không log raw access token, connection string hoặc dữ liệu nhạy cảm khi adapter bắt lỗi.

## 10. Adapter khác công nghệ có thực sự thỏa hợp đồng?

Cùng interface `SeatReservationPort` có thể được implement bằng nhiều loại hạ tầng, nhưng chỉ nên hoán đổi khi bảo đảm tương đương.

| Adapter | Thách thức trước khi thay thế | Điều phải chứng minh |
| --- | --- | --- |
| **PostgreSQL** | Transaction, lock, unique index, retry sau lỗi kết nối | Atomicity, dedupe và xử lý commit-unknown |
| **Redis** | TTL, độ bền khi crash/failover, tính nguyên tử nhiều key, mất trạng thái | Reservation và idempotency có **độ bền, phạm vi và replay** như contract |
| **HTTP Reservation API** | `202 Accepted`, timeout qua mạng, contract phía nhà cung cấp, retry | Có cơ chế chờ/tra cứu quyết định cuối và idempotency đúng phạm vi |
| **Message broker** | Delivery trùng/lệch thứ tự, xử lý bất đồng bộ | Không trả `RESERVED` trước khi có bằng chứng outcome đã commit |
| **In-memory fake** | Không tồn tại sau restart, không chia sẻ nhiều process | Phục vụ unit test quy tắc; **không đại diện** cho độ bền production |
| **SQL database khác** | Isolation và cú pháp khóa khác nhau, xử lý constraint khác | Tương đương ở mức outcome, atomicity và đồng thời |

Nếu adapter HTTP chỉ hứa “đã xếp vào hàng đợi”, có hai cách trung thực:

1. **Bổ sung cơ chế** xác minh quyết định cuối cùng và chỉ return `RESERVED` khi đạt được đúng hậu điều kiện; nếu không thể xác minh, trả `OUTCOME_UNKNOWN`.
2. **Đổi thiết kế port/application** thành `SubmitSeatReservationRequest` với kết quả `ACCEPTED_FOR_PROCESSING`, đồng thời tạo một use case khác để theo dõi kết quả; đây là **thay đổi hợp đồng nghiệp vụ**, không phải hoán đổi adapter thuần túy.

Nguyên tắc **thay thế hành vi** gần với Liskov Substitution Principle: implementation mới không được yếu hơn tiền/hậu điều kiện và bất biến mà người gọi đã dựa vào. Việc TypeScript kiểm tra `implements` chỉ xác nhận **cấu trúc kiểu**, không thể chứng minh thuộc tính transaction, replay hay dữ liệu sau crash.

## 11. Contract test: kiểm tra mọi adapter bằng cùng một bộ tình huống

Các bài test chỉ khẳng định “adapter có phương thức `reserve()`” không đủ. **Contract test** phải chạy những kịch bản sử dụng **cùng input, cùng trạng thái ban đầu và cùng kết quả quan sát** trên mỗi implementation được dự kiến để thay thế.

### 11.1. Thiết kế fixture có thể chạy trên SQL adapter thật

```typescript
// tests/SeatReservationPort.contract.ts
import { describe, it, beforeEach, afterEach, expect } from "vitest";
import type {
  ReserveSeatCommand,
  SeatReservationPort
} from "../application/reserve-seat/contracts";

export interface SeatPortFixture {
  port: SeatReservationPort;
  seedOffering(data: {
    id: string;
    capacity: number;
    reservedCount: number;
    isOpen: boolean;
  }): Promise<void>;
  close(): Promise<void>;
}

export function runSeatPortContract(
  buildFixture: () => Promise<SeatPortFixture>
): void {
  describe("SeatReservationPort contract", () => {
    let fixture: SeatPortFixture;

    beforeEach(async () => {
      fixture = await buildFixture();
      await fixture.seedOffering({
        id: "O-1",
        capacity: 1,
        reservedCount: 0,
        isOpen: true
      });
    });

    afterEach(async () => {
      await fixture.close();
    });

    function command(
      requestId: string, learnerId: string
    ): ReserveSeatCommand {
      return { requestId, learnerId, offeringId: "O-1" };
    }

    it("replay cùng key trả cùng reservation ID", async () => {
      const first = await fixture.port.reserve(command("K-1", "L-1"));
      const replay = await fixture.port.reserve(command("K-1", "L-1"));

      expect(first.kind).toBe("RESERVED");
      expect(replay).toEqual(first);
    });

    it("key cũ không được dùng cho payload khác", async () => {
      await fixture.port.reserve(command("K-1", "L-1"));

      expect(await fixture.port.reserve(command("K-1", "L-2")))
        .toEqual({ kind: "IDEMPOTENCY_KEY_REUSED" });
    });

    it("hai học viên tranh chỗ cuối: tối đa một thành công",
      async () => {
        const results = await Promise.all([
          fixture.port.reserve(command("K-1", "L-1")),
          fixture.port.reserve(command("K-2", "L-2"))
        ]);

        expect(results.map(x => x.kind).sort())
          .toEqual(["OFFERING_FULL", "RESERVED"]);
      }
    );

    it("không tạo chỗ thứ hai cho cùng học viên", async () => {
      const first = await fixture.port.reserve(command("K-1", "L-1"));
      const second = await fixture.port.reserve(command("K-2", "L-1"));

      expect(first.kind).toBe("RESERVED");
      expect(second.kind).toBe("ALREADY_RESERVED");
      if (first.kind === "RESERVED" &&
          second.kind === "ALREADY_RESERVED") {
        expect(second.reservationId).toBe(first.reservationId);
      }
    });

    it("đợt lớp đóng trả kết quả nghiệp vụ riêng", async () => {
      await fixture.seedOffering({
        id: "O-CLOSED",
        capacity: 2,
        reservedCount: 0,
        isOpen: false
      });
      expect(await fixture.port.reserve({
        requestId: "K-3",
        learnerId: "L-3",
        offeringId: "O-CLOSED"
      })).toEqual({ kind: "OFFERING_CLOSED" });
    });
  });
}
```

Bộ test trên là **một phần** của contract. `buildFixture` có thể tạo một PostgreSQL schema/test database cô lập cho từng test hoặc dựng adapter khác với trạng thái ban đầu tương đương. Chú ý `seedOffering` là **tiện ích dành cho test**, không phải thành phần của port production.

Trong dự án thật, phải kiểm tra thêm replay của các **kết quả từ chối** `FULL`/`CLOSED` sau khi trạng thái offering thay đổi, thay adapter hoặc restart process, và quan sát `reservedCount`/bảng reservation trong storage.

### 11.2. Các kịch bản contract không thể bỏ qua

| Nhóm test | Thao tác | Yêu cầu quan sát |
| --- | --- | --- |
| Success | Giữ chỗ khi còn 1 suất | `RESERVED`, ID ổn định, count đúng |
| Dedupe theo learner | Key mới nhưng cùng learner/offering | `ALREADY_RESERVED`, không tăng count |
| Replay | Cùng key/payload sau khi thành công | Cùng outcome và ID cũ |
| Key misuse | Cùng key, payload khác | `IDEMPOTENCY_KEY_REUSED`, không tác dụng phụ |
| Rejection | Lớp đóng, đầy, không tồn tại | Mã kết quả đúng, không thêm reservation |
| Historical replay | Lần đầu `FULL`, sau đó mở thêm chỗ, gọi lại cùng key | Vẫn `FULL` theo R6 |
| Concurrency | 50 request tranh 1 suất với key khác nhau | Đúng 1 `RESERVED`; không vượt chỉ tiêu |
| Concurrent replay | 50 lần cùng một key cùng lúc | Tối đa một tác dụng phụ và một outcome thống nhất |
| Persistence | Adapter/database restart sau commit | Replay cùng key vẫn trả kết quả cũ |
| Confirmed rollback | Gây rollback được chứng minh | `NOT_COMMITTED`, không có reservation |
| Unknown commit | Cắt mạng sau khi gửi COMMIT | `OUTCOME_UNKNOWN` hoặc đã xác minh được outcome; retry cùng key không ghi trùng |
| Corrupt data | Row thiếu ID/trạng thái lạ | `INVALID_ADAPTER_DATA` hoặc quy trình phục hồi được đặc tả |

**Các test concurrency, restart và fault injection cần chạy trên hạ tầng thật hoặc môi trường gần production**. Fake chạy trong một event loop có thể “đạt” bài test tranh chỗ nhưng không chứng minh cơ chế giữa nhiều process/instance.

### 11.3. Test lỗi vận hành tại use case

Để kiểm tra use case **không nói dối về trạng thái commit**, dùng port giả chủ động ném lỗi:

```typescript
// tests/ReserveSeatUseCase.test.ts
import { it, expect } from "vitest";
import { ReserveSeatUseCase }
  from "../application/reserve-seat/ReserveSeatUseCase";
import {
  PortFailure,
  type SeatReservationPort
} from "../application/reserve-seat/contracts";

const sample = {
  requestId: "REQ-17",
  offeringId: "O-1",
  learnerId: "L-1"
};

it("khi commit chưa rõ, input port trả trạng thái chưa xác minh",
  async () => {
    const uncertain: SeatReservationPort = {
      async reserve() {
        throw new PortFailure("OUTCOME_UNKNOWN");
      }
    };

    const result = await new ReserveSeatUseCase(uncertain)
      .execute(sample);

    expect(result).toEqual({
      kind: "OUTCOME_UNKNOWN",
      requestId: "REQ-17"
    });
  }
);

it("rollback được xác nhận không bị đổi thành hết chỗ",
  async () => {
    const rolledBack: SeatReservationPort = {
      async reserve() {
        throw new PortFailure("NOT_COMMITTED");
      }
    };

    expect(await new ReserveSeatUseCase(rolledBack)
      .execute(sample)).toEqual({ kind: "SERVICE_UNAVAILABLE" });
  }
);
```

Các test này xác nhận **cách application diễn giải lỗi port**, không chứng minh adapter SQL phân biệt đúng `ROLLBACK_CONFIRMED` với `COMMIT_UNCERTAIN`. Phần đó vẫn cần kiểm chứng bằng test riêng của gateway/driver.

## 12. Observability, giới hạn thời gian và bảo mật cũng là một phần hợp đồng

Không phải mọi thuộc tính vận hành đều thuộc interface mã nguồn. Tuy nhiên, những thuộc tính có ảnh hưởng đến khả năng thay adapter cần có **tiêu chí chấp nhận rõ ràng**.

### 12.1. Timeout và deadline

- Ghi rõ port trả kết quả cuối khi nào, và **deadline áp dụng cho chờ kết quả hay cho toàn bộ thao tác**.
- Nếu use case áp deadline 2 giây, adapter không được tùy ý “giả thất bại” sau 2 giây khi commit vẫn có thể đang diễn ra.
- Khi hệ thống ngoài hỗ trợ cancellation, **hủy lời gọi không đồng nghĩa rollback thành công**. Sau cancellation vẫn có thể phải báo `OUTCOME_UNKNOWN`.
- Thêm retry có backoff/jitter và giới hạn số lần ở vị trí phù hợp, nhưng chỉ khi contract hỗ trợ replay an toàn.
- SLO như p95 độ trễ hay availability cần được thống nhất **riêng với** kết quả nghiệp vụ; không biến SLO thành lời hứa atomicity.

### 12.2. Logs, metrics và correlation

Adapter nên ghi nhận thông tin đủ điều tra mà không thay đổi output port:

- `requestId` hoặc correlation ID không nhạy cảm, tên adapter và nhóm outcome;
- Các lần retry, tình huống commit-unknown và thời gian xử lý;
- Số lượng xung đột optimistic lock, unique constraint, transaction rollback;
- Số lần replay idempotent và phát hiện key misuse;
- Trace đi qua input adapter → use case → output adapter.

Không ghi mật khẩu, token xác thực, connection string hoặc thông tin cá nhân không cần thiết. Khi đổi PostgreSQL sang HTTP adapter, nên giữ **ý nghĩa metric** tương đương (ví dụ “outcome unknown” vẫn là chưa xác minh), dù cơ chế thu thập khác nhau.

### 12.3. Phạm vi dữ liệu và khả năng tương thích

Port cũng cần làm rõ:

- Phạm vi duy nhất của ID theo tenant/context.
- Đơn vị đo của `capacity`/`reservedCount` và quy tắc đối với số âm.
- Định dạng lỗi được phép phát ra với hệ thống upstream.
- Trường hợp adapter mới đọc dữ liệu từ schema cũ; việc mapping phải được kiểm tra và báo lỗi rõ nếu không thể giữ invariant.
- Vòng đời lịch sử idempotency: giữ đến bao giờ, khi xóa thì hệ quả replay là gì.

**Đổi adapter không đồng nghĩa đổi nghĩa dữ liệu**. Sự tương thích phải được kiểm tra ở cả port, persistence schema, API contract và hành vi khi lỗi.

## 13. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Port trả `boolean` cho mọi kết quả | Từ chối nghiệp vụ và lỗi mạng bị trộn | Dùng union kết quả có tên và lỗi vận hành riêng |
| `Promise<void>` không mô tả lúc nào hoàn tất | Adapter có thể trả trước commit hoặc trước khi message được xử lý | Ghi rõ hậu điều kiện khi resolve |
| Bắt mọi exception thành `OFFERING_FULL` | Lỗi database thành từ chối “hết chỗ” giả | Mapping lỗi driver sang nhóm vận hành trung lập |
| Timeout luôn được coi là rollback | Có thể đã commit, retry sinh chỗ thứ hai | Có `OUTCOME_UNKNOWN` và idempotency/đối soát |
| Retry với request ID mới sau mất kết nối | Dễ tạo tác dụng phụ trùng | Dùng lại key và payload của cùng yêu cầu |
| Idempotency chỉ lưu trong RAM | Mất dữ liệu khi restart hoặc giữa các instance | Lưu quyết định bền vững theo hợp đồng |
| Check `count < capacity` rồi insert không nguyên tử | Race condition dẫn tới vượt chỉ tiêu | Transaction/conditional update và constraint phù hợp |
| Adapter mới chỉ hứa `202 Accepted` nhưng port cũ hứa `RESERVED` | Trả thành công khi chưa chắc có chỗ | Bổ sung cơ chế xác minh hoặc đổi port/use case |
| Lộ `SQLException`/HTTP 429 trực tiếp lên domain | Chính sách phụ thuộc công nghệ, khó thay adapter | Chuẩn hóa lỗi tại boundary |
| Ép mọi lỗi thành HTTP code ngay trong use case | Khóa use case vào một kênh | Mapping giao thức ở input adapter |
| Test fake đạt rồi kết luận SQL adapter tương đương | Fake không phản ánh crash, lock, transaction, replica | Chạy cùng contract suite và fault injection trên hạ tầng thật |
| Bỏ qua replay kết quả từ chối | Retry cùng key có thể đưa ra quyết định mới | Đặc tả lưu/replay tất cả outcome đã quyết định |
| Port quá tổng quát `save(data)` | Không có chỗ phát biểu bảo đảm nghiệp vụ | Thiết kế thao tác có ngữ nghĩa và bất biến rõ |
| Ghi annotation ORM hoặc SDK type trong port | Dependency Rule bị kéo ngược | Dùng kiểu ứng dụng/domain, mapping ở adapter |
| Bảo đảm “exactly once” cho cả broker và database | Các ranh giới mạng có semantics khác nhau | Phân tách transaction/outbox/consumer dedupe và mô tả trung thực |

## 14. Quy trình thay adapter an toàn

Khi chuyển từ SQL adapter sang Redis, API bên ngoài hoặc cơ chế persistence khác, có thể theo thứ tự:

1. **Chốt hợp đồng hiện tại:** liệt kê tất cả outcome và lỗi, tiền/hậu điều kiện, thứ tự ưu tiên, tính nhất quán, idempotency, phạm vi key, timeout và bảo đảm commit.
2. **Xác định bất biến của miền:** đâu là chính sách bất biến (`reservedCount ≤ capacity`), đâu là cơ chế của adapter (transaction, unique index).
3. **Chuẩn hóa kiểu port:** không lộ exception/cấu trúc ORM; trả kết quả nghiệp vụ có phân biệt và mã lỗi vận hành thích hợp.
4. **Viết contract test trước khi đổi:** bao gồm happy path, kết quả bị từ chối, concurrency, replay, restart và lỗi chưa rõ commit.
5. **Kiểm tra giới hạn của adapter ứng viên:** API có hỗ trợ idempotency không? TTL và consistency thế nào? Có cách xác minh outcome cuối không?
6. **Thiết kế mapping lỗi thận trọng:** chỉ nói “not committed” khi đã chứng minh; nếu không, giữ `OUTCOME_UNKNOWN` và cung cấp cơ chế khôi phục.
7. **Chạy test với adapter thực:** test cùng fixture và dữ liệu chuẩn; thử failure injection ở các thời điểm trước/gần/sau COMMIT.
8. **Canary hoặc triển khai có kiểm soát:** giám sát số chỗ, xung đột, unknown outcome, độ trễ và tỉ lệ replay; không chạy song song hai writer không phối hợp lên cùng tài nguyên.
9. **Giữ khả năng khôi phục:** biết cách đối soát request ID, xử lý giao dịch không xác định và rollback deployment khi có sai lệch.
10. **Chỉ công nhận thay thế an toàn** nếu use case không cần đổi ý nghĩa, và tất cả bảo đảm đã được kiểm chứng hoặc ngoại lệ được phê duyệt rõ ràng.

Nếu ứng viên không thể giữ một bảo đảm mà phía trong đang sử dụng, đó là **thay đổi hợp đồng/application design**, không nên ghi là “refactor thay adapter không ảnh hưởng nghiệp vụ”.

### Checklist đánh giá trước khi merge

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Interface có cùng kiểu và cùng ý nghĩa? | Tên outcome, payload, thời điểm resolve như cũ |
| Có phân biệt lỗi nghiệp vụ với lỗi vận hành? | Không sử dụng error code driver ở domain |
| Có chứng minh commit trước success? | Có test/thiết kế transaction hoặc xác nhận outcome |
| Có kiểm soát concurrent writes? | Không vượt capacity; không ghi duplicate |
| Có replay cùng request ID? | Cùng input trả outcome lịch sử, không side effect mới |
| Có xử lý key dùng sai? | Trả `IDEMPOTENCY_KEY_REUSED` |
| Có phân biệt rollback chắc chắn với commit chưa rõ? | Không âm thầm coi timeout là fail |
| Có test restart và mất phản hồi? | Dữ liệu bền vững, retry không thay đổi ý nghĩa |
| Input port không gắn HTTP/ORM? | Adapter phụ thuộc phía trong; application không import driver |
| Cùng contract test chạy trên adapter mới? | Đạt test hành vi, không chỉ unit test fake |
| Có quy trình đối soát và metric lỗi? | Tra được request ID, unknown outcome và sai lệch |
| Những giả định chưa được cung cấp đã nêu rõ? | Không hứa “exactly once” hoặc instant consistency vô căn cứ |

## 15. Bài tập thực hành

**Bài tập A — Phân loại kết quả.** Một port `ChargePaymentPort.charge()` trả `false` cho cả trường hợp thẻ bị từ chối, PSP hết hạn và mất mạng sau khi gửi lệnh. Hãy đề xuất tập outcome/lỗi riêng, nêu khi nào được thông báo “chưa trừ tiền” và khi nào phải trả “chưa biết kết quả”.

**Bài tập B — Thiết kế hợp đồng idempotency.** Hai lời gọi `ReserveSeat(requestId="R1", learnerId="L1", offeringId="O1")` chạy đồng thời; sau đó một lời gọi khác dùng cùng `R1` nhưng đổi `learnerId="L2"`. Hãy mô tả kết quả theo R4/R5 và yêu cầu lưu trữ để không giữ quá một chỗ.

**Bài tập C — Thay adapter.** PostgreSQL adapter chỉ resolve `RESERVED` sau commit. Nhà cung cấp HTTP mới trả `202 Accepted` ngay khi nhận request. Phân tích vì sao không thể chỉ đổi implementation. Đề xuất hai cách khắc phục và ranh giới input/output port cho mỗi cách.

**Bài tập D — Sức chứa dưới cạnh tranh.** Có một chỗ còn lại, 20 học viên đồng thời giữ chỗ. Viết tiêu chí test về số `RESERVED`, số `OFFERING_FULL` và trạng thái `reservedCount`. Tại sao `SELECT count` rồi `INSERT` là chưa đủ?

**Bài tập E — Timeout chưa rõ commit.** Mô phỏng adapter làm xong COMMIT nhưng ứng dụng không nhận phản hồi. Viết kịch bản retry với cùng `requestId`, cách ứng dụng báo người dùng và cách kiểm tra không tạo giữ chỗ thứ hai.

**Bài tập F — Contract của query port.** Thiết kế `GetSeatAvailabilityPort` dùng read replica. Nếu replica có thể trễ vài giây, hợp đồng phải mô tả điều gì? Vì sao kết quả query “còn một chỗ” không được dùng làm bằng chứng cuối để xác nhận reservation?

**Bài tập G — Mở rộng use case.** Sau khi giữ chỗ, cần phát `SeatReserved` ra broker. Đề xuất outbox, mức bảo đảm delivery và kiểm thử dedupe consumer; phân biệt với transaction giữ chỗ trong DB.

### Câu hỏi tự kiểm tra

1. Vì sao hai adapter có cùng interface TypeScript vẫn có thể không thay thế được?
2. Kết quả “hết chỗ” khác `OUTCOME_UNKNOWN` ở đâu?
3. Khi nào một adapter được phép báo `NOT_COMMITTED`?
4. Vì sao same-key/same-input replay phải trả outcome cũ dù chỉ tiêu đã đổi?
5. Trong Clean Architecture, ai sở hữu hợp đồng output port và ai chọn cách triển khai atomicity?
6. Vì sao HTTP adapter có thể trả 409, nhưng use case không nên import mã 409?
7. Contract test cần thêm gì so với unit test chỉ dùng fake?
8. Trong trường hợp nào nên **đổi port và use case** thay vì cố giữ adapter tương thích?

## 16. Kết luận

Một port chỉ thật sự bảo vệ Clean Architecture khi **hợp đồng của nó bao gồm cả hành vi trong tình huống lỗi và ranh giới bảo đảm**: điều gì là kết quả nghiệp vụ, điều gì đã commit, điều gì chưa biết, khi nào được retry, cách chống ghi trùng và điều gì phải đúng dưới truy cập đồng thời. **Chữ ký hàm là bề mặt; ngữ nghĩa là lời hứa với use case.**

Khi output port diễn đạt khả năng bằng ngôn ngữ miền và quy định rõ **atomicity, idempotency, consistency, error semantics**, SQL/Redis/HTTP adapter có thể được so sánh bằng **cùng contract test** thay vì chỉ dựa vào việc code compile. Input port chuyển các quyết định đó thành kết quả dễ hiểu cho tác nhân, không làm sai lệch thời điểm thành công. Kết hợp với **Dependency Rule, composition root và kiểm thử phụ thuộc**, cách làm này giúp thay đổi cơ chế kỹ thuật mà không âm thầm thay đổi chính sách nghiệp vụ.
