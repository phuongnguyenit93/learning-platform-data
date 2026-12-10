# Tránh interface sao chép máy móc từng lớp và port chung phục vụ mọi use case

Trong **Clean Architecture**, chúng ta thường được khuyên đặt interface ở vòng trong rồi để lớp ở vòng ngoài hiện thực. Lời khuyên ấy có thể bị hiểu sai theo hai hướng: **mỗi class phải có một interface giống hệt nó** hoặc **mọi use case phải dùng chung một repository/port lớn**. Cả hai đều làm tăng độ phức tạp mà không nhất thiết bảo vệ chính sách nghiệp vụ.

Một hệ thống quản lý khoản chi có hai chức năng: **xem thông tin khoản chi** và **duyệt khoản chi**. Chức năng xem chỉ cần đọc vài trường; chức năng duyệt cần khôi phục entity, kiểm tra quyền và chuyển trạng thái, rồi ghi có điều kiện để tránh ghi đè khi có hai người duyệt cùng lúc. Nếu cả hai phụ thuộc vào một `IExpenseRepository` chứa `findAll`, `create`, `delete`, `approve`, `reject`, `getReport` và hàng chục phương thức khác, mỗi use case bị buộc biết về khả năng mà nó không sử dụng.

Ngược lại, nếu tạo `IExpenseEntity` cho `ExpenseEntity`, `IGetExpenseOverview` cho mọi class nhỏ, rồi viết lớp wrapper chỉ chuyển tiếp từng phương thức mà không xuất hiện ranh giới phụ thuộc thực sự, codebase sẽ đầy abstraction không mang hợp đồng mới.

Bài học thuộc chương **Input và Output Port**. Mục tiêu là biết cách thiết kế **port xuất phát từ nhu cầu của bên sử dụng (consumer)**, giữ đúng **Dependency Rule**, áp dụng **Interface Segregation Principle (ISP)** và tránh trừu tượng hóa mang tính nghi thức.

Sau khi học, bạn có thể:

- Giải thích **input port**, **output port**, **gateway port**, **presenter boundary** và vai trò của adapter.
- Phân biệt **interface có giá trị kiến trúc** với interface sao chép máy móc từng class.
- Thiết kế port tối thiểu theo mục tiêu và hợp đồng của **từng use case**, không tạo một “god port” cho cả module.
- Xác định khi nào nhiều use case có thể **chia sẻ một port nhỏ** và khi nào nên tách.
- Xây dựng hai use case xem và duyệt khoản chi bằng TypeScript, có read port và approval port khác nhau nhưng **cùng một SQL adapter** có thể hiện thực cả hai.
- Viết unit test use case, kiểm thử hợp đồng adapter, kiểm tra phụ thuộc và refactor repository cồng kềnh có kiểm soát.

## 1. Hai cực đoan cần tránh khi thiết kế interface

### 1.1. Mỗi lớp phải có một interface cùng tên

Ví dụ:

~~~ts
interface IExpenseClaim {
  approve(actorId: string): void;
  getStatus(): string;
}

class ExpenseClaim implements IExpenseClaim {
  // Chỉ có một hiện thực và đây là entity miền nghiệp vụ.
  // Không có dependency hướng ra ngoài cần đảo chiều.
}
~~~

Ở đây `IExpenseClaim` chỉ lặp lại API của entity. Nếu không có nhu cầu đa hình hay một boundary độc lập thật sự, interface này **không tự làm hệ thống tuân thủ Clean Architecture**. Nó có thể khiến người đọc phải mở hai tệp để hiểu một hành vi vốn chỉ cần một nơi.

Một biến thể khác:

~~~ts
interface IExpenseFormatter {
  format(expense: ExpenseClaim): string;
}

class ExpenseFormatter implements IExpenseFormatter {
  format(expense: ExpenseClaim): string {
    return expense.id;
  }
}
~~~

Khi không có chính sách biến thể và không cần đảo chiều một phụ thuộc bên ngoài, một hàm thuần cũng có thể đủ. Việc **có interface** không phải bằng chứng rằng mã đã có ranh giới kiến trúc.

### 1.2. Một interface có tất cả khả năng

~~~ts
interface IExpenseRepository {
  findById(id: string): Promise<ExpenseClaim | null>;
  findAll(): Promise<ExpenseClaim[]>;
  search(query: unknown): Promise<ExpenseClaim[]>;
  create(expense: ExpenseClaim): Promise<void>;
  update(expense: ExpenseClaim): Promise<void>;
  delete(id: string): Promise<void>;
  approve(id: string): Promise<void>;
  reject(id: string): Promise<void>;
  exportCsv(): Promise<string>;
  generateAuditReport(): Promise<string>;
}
~~~

Use case chỉ muốn xem khoản chi sẽ phải phụ thuộc vào interface có khả năng xóa, duyệt, xuất báo cáo và nhiều trách nhiệm khác. Một adapter mới muốn hiện thực interface này cũng phải xử lý toàn bộ phương thức, dù nó chỉ có thể cung cấp dữ liệu đọc.

Vấn đề không chỉ là “quá nhiều dòng”. Đây là **coupling về khả năng và lý do thay đổi**:

- Thay báo cáo CSV có thể khiến port được import bởi use case duyệt khoản chi cũng phải thay đổi.
- Fake trong unit test thường phải giả lập hàng loạt phương thức không liên quan, hoặc dùng ép kiểu để bỏ qua.
- Adapter chỉ đọc bị ép phải có phương thức ghi, dễ sinh các hàm ném lỗi “not implemented”.
- Tên `Repository` che giấu yêu cầu quan trọng, chẳng hạn **duyệt có kiểm tra version và commit nguyên tử**.
- Client dễ gọi một khả năng quá rộng như `update(expense)`, bỏ qua ranh giới nghiệp vụ của thao tác cụ thể.

**Mục tiêu không phải mọi interface chỉ có một phương thức**. Mục tiêu là **mỗi client chỉ biết đúng những khả năng nó cần**, và các phương thức trong cùng port có **ý nghĩa gắn kết**.

## 2. Port là hợp đồng tại một ranh giới phụ thuộc

Một **port** diễn tả cách một thành phần phía trong giao tiếp với thành phần khác mà không phải biết công nghệ bên ngoài. **Adapter** là mã chuyển đổi hoặc hiện thực hợp đồng port để làm việc với HTTP, CLI, SQL, message broker, SDK hay giao diện người dùng.

Trong Clean Architecture, có thể thấy một số thuật ngữ hơi khác nhau giữa tài liệu:

| Thuật ngữ | Vai trò | Ví dụ |
| --- | --- | --- |
| **Input port / input boundary** | Hợp đồng mà input adapter gọi để thực hiện một mục tiêu ứng dụng. | `ApproveExpenseInputBoundary.execute(input)`. |
| **Interactor / use case** | Hiện thực quy trình ứng dụng; gọi entity, domain policy và output port. | `ApproveExpense.execute()`. |
| **Output/gateway port** | Khả năng phía trong cần từ hệ thống ngoài như lưu trữ, gửi thông báo, đồng hồ. | `ApprovalExpenseStore.saveApprovalIfVersion()`. |
| **Output boundary / presenter port** | Trong một số biến thể Clean Architecture, giao diện để interactor cung cấp kết quả cho presenter. | `ApprovalPresenter.present(result)`. |
| **Input adapter** | Chuyển yêu cầu từ giao thức thành input DTO và gọi use case. | HTTP controller, CLI command, message handler. |
| **Output adapter** | Hiện thực gateway/presenter port hoặc ánh xạ kết quả sang công nghệ. | SQL gateway, SMTP adapter, presenter HTTP. |
| **Composition root** | Khởi tạo concrete adapters và ghép chúng với use case. | Bootstrap ứng dụng. |

Từ “output port” đôi khi được dùng rộng cho **outbound gateway** (database/clock/payment), còn một số sơ đồ dùng riêng “output boundary” cho **presenter**. Hãy thống nhất cách đặt tên trong dự án; **ý nghĩa và chiều phụ thuộc quan trọng hơn nhãn**.

### 2.1. Dependency Rule là trọng tâm

Khi `ApproveExpense` cần đọc và lưu dữ liệu, application có thể định nghĩa `ApprovalExpenseStore`. `SqlExpenseAdapter` ở vòng ngoài import và implement interface đó.

~~~mermaid
flowchart TB
  subgraph OUT["Vòng ngoài: Interface Adapters / Infrastructure"]
    HTTP["HTTP Controller"]
    CLI["CLI Adapter"]
    SQL["SqlExpenseAdapter"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application / Use cases"]
    IN1["GetExpenseOverviewInputBoundary"]
    IN2["ApproveExpenseInputBoundary"]
    READ["ExpenseOverviewReader"]
    WRITE["ApprovalExpenseStore"]
    U1["GetExpenseOverview"]
    U2["ApproveExpense"]
  end
  subgraph DOM["Domain"]
    CLAIM["ExpenseClaim Entity"]
  end

  HTTP --> IN1
  HTTP --> IN2
  CLI --> IN2
  U1 -. "implements" .-> IN1
  U2 -. "implements" .-> IN2
  U1 --> READ
  U2 --> WRITE
  U2 --> CLAIM
  SQL -. "implements" .-> READ
  SQL -. "implements" .-> WRITE
  ROOT --> U1
  ROOT --> U2
  ROOT --> SQL
  ROOT --> HTTP
  ROOT --> CLI
~~~

Mũi tên thể hiện **phụ thuộc mã nguồn**, không phải thứ tự lời gọi lúc chạy. Use case gọi SQL adapter thông qua port, nhưng **adapter phụ thuộc vào hợp đồng phía trong**. Vòng trong không import Express, Prisma hoặc các class SQL cụ thể.

**Một adapter có thể implement nhiều port; một port cũng có thể có nhiều adapter.** Không có quy tắc 1:1 giữa interface, class, use case và adapter.

### 2.2. Port phải diễn đạt nhu cầu của caller

So sánh:

~~~ts
// Sao chép công nghệ, thiếu ý nghĩa nghiệp vụ:
interface ExpenseRepository {
  update(table: string, filter: unknown, values: unknown): Promise<number>;
}

// Diễn đạt một capability cần từ adapter:
interface ApprovalExpenseStore {
  loadForApproval(id: string): Promise<LoadedApproval | null>;
  saveApprovalIfVersion(
    approved: ExpenseClaim,
    expectedVersion: number,
  ): Promise<"SAVED" | "CONFLICT">;
}
~~~

Phương án thứ hai diễn đạt **cần một khoản chi để áp dụng quy tắc duyệt** và **chỉ được ghi sau khi kiểm tra phiên bản**. Application không cần biết `WHERE`, transaction API hay schema ORM.

Trong hệ thống cụ thể, tên có thể là `ExpenseApprovalGateway`, `ApprovalStore` hoặc `ExpenseApprovalRepository`. Không có tiền tố `I` bắt buộc. Điều cần kiểm tra là **hợp đồng có diễn đạt đúng nhu cầu và bảo đảm của use case không**.

## 3. Vì sao ISP quan trọng với Clean Architecture?

**Interface Segregation Principle (ISP)** nhấn mạnh: *client không nên bị buộc phụ thuộc vào những phương thức nó không sử dụng*. “Client” ở đây có thể là một use case hoặc một tập use case có nhu cầu thật sự giống nhau, không nhất thiết là một lớp HTTP controller.

| Vấn đề quan sát được | Tác động | Thiết kế có ích hơn |
| --- | --- | --- |
| Use case đọc phải import `save`, `delete`. | Coupling và khả năng vô tình gọi sai tăng. | `ExpenseOverviewReader` chỉ đọc dữ liệu phục vụ màn hình. |
| Use case duyệt chỉ nhận `update(entity)`. | Không nói rõ kiểm tra version và trạng thái trước commit. | `saveApprovalIfVersion` có ngữ nghĩa nguyên tử. |
| Báo cáo và duyệt khoản chi dùng chung port 20 phương thức. | Thay đổi một luồng ảnh hưởng type/mocks của luồng khác. | Tách capability theo nhu cầu. |
| Mỗi phương thức tạo một interface độc lập, không xét cộng tác. | Quá nhiều DI và tệp; khó hiểu transaction chung. | Giữ các thao tác **gắn kết** trong một port nhỏ. |
| Mọi adapter phải implement `UnsupportedOperation`. | Interface hứa điều adapter không thể thực hiện. | Chia port cho đúng khả năng hoặc xem lại ranh giới. |

ISP không tự động có nghĩa một interface cho một method. Với use case duyệt khoản chi, **đọc bản ghi để duyệt** và **ghi kết quả duyệt theo version** có thể là hai phương thức hợp lý trong *một* port vì cùng phục vụ một hợp đồng cộng tác.

### 3.1. Port “đủ nhỏ” được đánh giá theo ngữ nghĩa

Đừng đặt một con số cố định như “tối đa ba phương thức”. Hãy hỏi:

1. Những phương thức này có cùng **mục đích nghiệp vụ** không?
2. Caller hiện tại có **thật sự dùng** tất cả khả năng không?
3. Thay đổi một phương thức có khiến nhiều caller không liên quan phải sửa không?
4. Adapter có thể hiện thực đầy đủ hợp đồng mà không ném lỗi “không hỗ trợ” không?
5. Hành vi quan trọng như transaction/concurrency có được giữ rõ trong tên và đặc tả không?

Nếu nhiều client phụ thuộc vào cùng một tập khả năng với **ý nghĩa và mức bảo đảm trùng nhau**, chia sẻ một port có thể hợp lý. Nhưng chỉ vì các use case cùng thao tác bảng `expenses` thì không có nghĩa chúng cùng một hợp đồng.

## 4. Bắt đầu từ hành vi use case, không bắt đầu từ bảng database

Giả sử doanh nghiệp có hai mục tiêu:

- **GetExpenseOverview:** nhân viên xem trạng thái và tổng số tiền của khoản chi do mình tạo.
- **ApproveExpense:** người có quyền duyệt một khoản chi đang chờ; người lập không được tự duyệt; kết quả phải lưu thành công mà không ghi đè cập nhật đồng thời.

Cùng là dữ liệu khoản chi nhưng hai use case **cần khả năng khác nhau**:

| Tiêu chí | GetExpenseOverview | ApproveExpense |
| --- | --- | --- |
| Câu hỏi chính | “Khoản chi của tôi đang ở trạng thái nào?” | “Khoản chi này có được duyệt không và việc duyệt đã được lưu chưa?” |
| Đầu vào | ID khoản chi, danh tính người xem. | ID khoản chi, danh tính người duyệt và quyền đã được xác minh. |
| Dữ liệu đọc | Projection nhỏ: ID, chủ khoản chi, trạng thái, tiền. | Entity đầy đủ để kiểm tra bất biến và chuyển trạng thái. |
| Hành vi miền | Có thể không cần khởi tạo entity nếu chỉ đọc thông tin. | `ExpenseClaim.approve()` bảo vệ quy tắc duyệt. |
| Ghi dữ liệu | Không. | Có, cập nhật có điều kiện theo version. |
| Bảo đảm | Không tiết lộ khoản chi của người khác. | Không tự duyệt, không duyệt lại, không mất cập nhật cạnh tranh. |
| Output port | `ExpenseOverviewReader`. | `ApprovalExpenseStore`. |
| Kiểm thử | Fake read port và kiểm tra khả năng nhìn thấy. | Fake approval port, policy test và concurrency integration test. |

Một port chung như `IExpenseRepository` “để các use case tiện dùng” sẽ đánh mất khác biệt giữa **query** và **command**. Chúng không bắt buộc phải triển khai CQRS đầy đủ hoặc tách database vật lý; chỉ cần phản ánh **nhu cầu đọc/ghi khác nhau** trong hợp đồng.

### 4.1. Lập bảng trách nhiệm trước khi viết interface

| Quy tắc / nhu cầu | Chủ sở hữu | Port/adapter có liên quan |
| --- | --- | --- |
| Khoản chi phải có số tiền dương. | `ExpenseClaim` entity/value object thích hợp. | SQL adapter kiểm tra dữ liệu khi rehydrate, không được sửa chính sách. |
| Chỉ khoản `PENDING` được duyệt. | `ExpenseClaim.approve()`. | `ApprovalExpenseStore` bảo đảm ghi nguyên tử. |
| Người lập không tự duyệt khoản của mình. | Entity hoặc domain policy; trong ví dụ ở entity. | Use case cung cấp actor đã xác thực. |
| Người gọi cần quyền `expense:approve`. | `ApproveExpense` use case. | Input adapter xác thực actor; không tin quyền do body tự gửi. |
| Người xem chỉ thấy khoản chi do mình lập. | `GetExpenseOverview` use case. | `ExpenseOverviewReader` chỉ trả projection cần dùng. |
| Kiểm tra `version` và commit có điều kiện. | Application định nghĩa bảo đảm; persistence adapter thực hiện. | `ApprovalExpenseStore.saveApprovalIfVersion`. |
| Ánh xạ lỗi thành HTTP `403/404/409` hoặc CLI exit code. | Input/output adapter. | Không thuộc domain entity. |
| Tạo SQL adapter và gắn vào hai use case. | Composition root. | Có thể dùng **cùng một adapter** implement hai port. |

## 5. Ví dụ xuyên suốt: domain entity bảo vệ quy tắc duyệt

Các giả định dưới đây phục vụ bài học, không phải quy chế của một công ty cụ thể:

1. Khoản chi có mã, người lập, số tiền VND nguyên dương và trạng thái `PENDING`, `APPROVED` hoặc `REJECTED`.
2. Chỉ khoản `PENDING` mới được duyệt.
3. Người lập khoản chi không được tự duyệt.
4. Đã duyệt phải lưu mã người duyệt; chưa duyệt không có mã người duyệt.
5. Mỗi ghi thay đổi khoản chi đều kiểm tra/tăng `version` một cách nhất quán.
6. Use case duyệt không gửi email hay thanh toán; nếu thêm tác động ngoài, phải thiết kế transaction/outbox và idempotency riêng.

### 5.1. Entity độc lập với port và framework

~~~ts
// domain/expense-claim.ts
export type ExpenseStatus = "PENDING" | "APPROVED" | "REJECTED";

export type ExpenseSnapshot = Readonly<{
  id: string;
  claimantId: string;
  amountVnd: bigint;
  status: ExpenseStatus;
  approvedBy: string | null;
}>;

export class InvalidExpense extends Error {}
export class NotPending extends Error {}
export class SelfApprovalForbidden extends Error {}

export class ExpenseClaim {
  private constructor(
    public readonly id: string,
    public readonly claimantId: string,
    public readonly amountVnd: bigint,
    private state: ExpenseStatus,
    private approverId: string | null,
  ) {}

  static restore(snapshot: ExpenseSnapshot): ExpenseClaim {
    if (!snapshot ||
        typeof snapshot.id !== "string" || !snapshot.id.trim() ||
        typeof snapshot.claimantId !== "string" ||
        !snapshot.claimantId.trim() ||
        typeof snapshot.amountVnd !== "bigint" ||
        snapshot.amountVnd <= 0n ||
        !["PENDING", "APPROVED", "REJECTED"].includes(snapshot.status) ||
        (snapshot.status === "APPROVED") !==
          (typeof snapshot.approvedBy === "string" &&
           snapshot.approvedBy.trim().length > 0) ||
        (snapshot.status !== "APPROVED" && snapshot.approvedBy !== null)) {
      throw new InvalidExpense("Dữ liệu khoản chi vi phạm bất biến");
    }
    return new ExpenseClaim(
      snapshot.id, snapshot.claimantId, snapshot.amountVnd,
      snapshot.status, snapshot.approvedBy,
    );
  }

  approve(actorId: string): void {
    if (typeof actorId !== "string" || !actorId.trim()) {
      throw new InvalidExpense("Thiếu danh tính người duyệt");
    }
    if (this.state !== "PENDING") throw new NotPending();
    if (this.claimantId === actorId) throw new SelfApprovalForbidden();

    this.approverId = actorId;
    this.state = "APPROVED";
  }

  get status(): ExpenseStatus {
    return this.state;
  }

  get approvedBy(): string | null {
    return this.approverId;
  }

  snapshot(): ExpenseSnapshot {
    return {
      id: this.id,
      claimantId: this.claimantId,
      amountVnd: this.amountVnd,
      status: this.state,
      approvedBy: this.approverId,
    };
  }
}
~~~

`ExpenseClaim` không cần interface `IExpenseClaim` chỉ để “đúng kiến trúc”. Nó là entity miền có hành vi cụ thể và bất biến của riêng mình. Controller không được gọi `claim.status = "APPROVED"`; use case gọi `claim.approve(verifiedActorId)`.

Trong hệ thống thật, nên dùng Value Object cho tiền và có thể lưu thêm lịch sử xét duyệt. `bigint` ở đây giúp minh họa VND nguyên và tránh lỗi số thực; việc chuyển `bigint` sang JSON/database sẽ do adapter thực hiện.

## 6. Thiết kế read port theo nhu cầu của use case xem

Đối với `GetExpenseOverview`, khởi tạo entity đầy đủ chỉ để hiển thị ID, tổng tiền và trạng thái có thể không cần thiết. Application có thể định nghĩa một **read model** tối thiểu:

~~~ts
// application/get-expense-overview.ts
import type { ExpenseStatus } from "../domain/expense-claim";

export type ExpenseOverviewRecord = Readonly<{
  id: string;
  claimantId: string;
  amountVnd: bigint;
  status: ExpenseStatus;
}>;

export interface ExpenseOverviewReader {
  findById(id: string): Promise<ExpenseOverviewRecord | null>;
}

export type GetExpenseOverviewInput = Readonly<{
  expenseId: string;
  actor: Readonly<{ employeeId: string }>;
}>;

export type GetExpenseOverviewResult =
  | Readonly<{
      ok: true;
      expenseId: string;
      amountVnd: string;
      status: ExpenseStatus;
    }>
  | Readonly<{ ok: false; code: "INVALID_INPUT" | "NOT_FOUND" }>;

export interface GetExpenseOverviewInputBoundary {
  execute(input: GetExpenseOverviewInput):
    Promise<GetExpenseOverviewResult>;
}

export class GetExpenseOverview
  implements GetExpenseOverviewInputBoundary {

  constructor(private readonly reader: ExpenseOverviewReader) {}

  async execute(
    input: GetExpenseOverviewInput,
  ): Promise<GetExpenseOverviewResult> {
    if (!input ||
        typeof input.expenseId !== "string" || !input.expenseId.trim() ||
        typeof input.actor?.employeeId !== "string" ||
        !input.actor.employeeId.trim()) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const record = await this.reader.findById(input.expenseId);
    // Trả cùng kết quả cho không tồn tại hoặc không thuộc người xem.
    if (record === null || record.claimantId !== input.actor.employeeId) {
      return { ok: false, code: "NOT_FOUND" };
    }

    return {
      ok: true,
      expenseId: record.id,
      amountVnd: record.amountVnd.toString(),
      status: record.status,
    };
  }
}
~~~

Đây là một **output port riêng** theo đúng nhu cầu của use case đọc. Nó **không có** `save`, `delete` hoặc `approve`. Dù vậy, nó không nhất thiết phải có một class SQL riêng chỉ để “đối xứng” với interface; một adapter hạ tầng có thể hiện thực port này cùng port khác.

`GetExpenseOverviewInputBoundary` cũng là lựa chọn thiết kế: hữu ích khi HTTP, CLI hoặc presenter cần phụ thuộc một API application ổn định. Nếu chỉ có một caller đơn giản, việc dùng trực tiếp lớp `GetExpenseOverview` cũng có thể hợp lý mà không vi phạm Dependency Rule.

**Điều kiện bảo mật:** `actor.employeeId` phải do adapter xác thực cung cấp, không được tin body tự khai. Use case kiểm tra quyền nhìn thấy khoản chi ở cấp đối tượng; nếu môi trường cần cấp quyền cho quản lý hoặc kế toán xem nhiều khoản, phải định nghĩa chính sách khác có chủ đích thay vì bỏ guard trong adapter.

## 7. Thiết kế command port cho use case duyệt

Use case duyệt cần nhiều hơn một read model. Nó cần:

1. Khôi phục `ExpenseClaim` để gọi hành vi `approve`.
2. Biết `version` đã đọc.
3. Ghi trạng thái `APPROVED` bằng phép cập nhật có điều kiện **nguyên tử**.
4. Trả lỗi rõ khi không tìm thấy, không đủ quyền, tự duyệt, không còn chờ hoặc bị tranh chấp.

### 7.1. Output port của use case duyệt

~~~ts
// application/approve-expense-ports.ts
import type { ExpenseClaim } from "../domain/expense-claim";

export type LoadedApproval = Readonly<{
  claim: ExpenseClaim;
  version: number;
}>;

export interface ApprovalExpenseStore {
  loadForApproval(id: string): Promise<LoadedApproval | null>;

  // SAVED chỉ sau khi cập nhật trạng thái/approver và version
  // được commit nguyên tử. Mọi đường ghi cùng aggregate đều tăng version.
  saveApprovalIfVersion(
    approved: ExpenseClaim,
    expectedVersion: number,
  ): Promise<"SAVED" | "CONFLICT">;
}

export class ExpenseStoreUnavailable extends Error {}
~~~

Chữ ký này không sao chép API của một ORM. Nó truyền đạt những **bảo đảm mà application cần**. Hai phương thức cùng thuộc một port vì chúng là hai bước cộng tác gắn kết của use case duyệt. Không phải “cứ hai phương thức là phải tách hai interface”.

**Một điểm cần thận trọng:** số `version` là metadata nhất quán của persistence. Mọi lệnh ghi trên cùng bản ghi phải tuân thủ quy ước version; riêng interface không thể tự chứng minh bảo đảm concurrency.

### 7.2. Input boundary và use case duyệt

~~~ts
// application/approve-expense.ts
import {
  NotPending, SelfApprovalForbidden,
} from "../domain/expense-claim";
import type { ApprovalExpenseStore } from "./approve-expense-ports";

export type ApproveExpenseInput = Readonly<{
  expenseId: string;
  actor: Readonly<{
    employeeId: string;
    permissions: readonly string[];
  }>;
}>;

export type ApproveExpenseResult =
  | Readonly<{
      ok: true;
      expenseId: string;
      status: "APPROVED";
      version: number;
    }>
  | Readonly<{
      ok: false;
      code:
        | "INVALID_INPUT"
        | "FORBIDDEN"
        | "NOT_FOUND"
        | "SELF_APPROVAL"
        | "NOT_PENDING"
        | "VERSION_CONFLICT";
    }>;

export interface ApproveExpenseInputBoundary {
  execute(input: ApproveExpenseInput): Promise<ApproveExpenseResult>;
}

export class ApproveExpense implements ApproveExpenseInputBoundary {
  constructor(private readonly store: ApprovalExpenseStore) {}

  async execute(input: ApproveExpenseInput):
    Promise<ApproveExpenseResult> {

    if (!input ||
        typeof input.expenseId !== "string" || !input.expenseId.trim() ||
        typeof input.actor?.employeeId !== "string" ||
        !input.actor.employeeId.trim() ||
        !Array.isArray(input.actor.permissions)) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    if (!input.actor.permissions.includes("expense:approve")) {
      return { ok: false, code: "FORBIDDEN" };
    }

    const loaded = await this.store.loadForApproval(input.expenseId);
    if (loaded === null) return { ok: false, code: "NOT_FOUND" };

    try {
      loaded.claim.approve(input.actor.employeeId);
    } catch (error) {
      if (error instanceof NotPending) {
        return { ok: false, code: "NOT_PENDING" };
      }
      if (error instanceof SelfApprovalForbidden) {
        return { ok: false, code: "SELF_APPROVAL" };
      }
      throw error; // Lỗi lập trình/snapshot hỏng không giả làm lỗi input.
    }

    const outcome = await this.store.saveApprovalIfVersion(
      loaded.claim, loaded.version,
    );
    if (outcome === "CONFLICT") {
      return { ok: false, code: "VERSION_CONFLICT" };
    }

    return {
      ok: true,
      expenseId: loaded.claim.id,
      status: "APPROVED",
      version: loaded.version + 1,
    };
  }
}
~~~

Use case không biết `Prisma.ExpenseWhereInput`, kiểu trả về HTTP hoặc tên bảng dữ liệu. Nó **sở hữu trình tự** kiểm tra đầu vào và quyền, lấy entity, gọi domain, ghi qua port và trả kết quả.

Trong thiết kế đầy đủ, actor/permissions phải được lấy từ nguồn xác thực đáng tin cậy. Nếu quyền duyệt phụ thuộc hạn mức, phòng ban hoặc phân cấp nhân sự, bổ sung một domain policy/authorization service được gọi bởi use case; không giấu điều kiện đó trong `SqlExpenseAdapter`.

### 7.3. Kết quả và lỗi thuộc application, không thuộc HTTP

| Kết quả use case | Ý nghĩa | HTTP mapping có thể dùng | CLI mapping có thể dùng |
| --- | --- | --- | --- |
| `ok: true` | Đã ghi duyệt thành công và tăng version. | `200 OK` | Exit code `0`. |
| `INVALID_INPUT` | Đầu vào thiếu hoặc sai cấu trúc. | `400 Bad Request` | Báo sai tham số. |
| `FORBIDDEN` | Actor không có quyền. | `403 Forbidden` | Báo thiếu quyền. |
| `NOT_FOUND` | Không tìm thấy khoản chi. | `404 Not Found` | Báo không tồn tại. |
| `SELF_APPROVAL` | Người lập cố tự duyệt. | `409 Conflict` hoặc `403` theo hợp đồng API. | Báo vi phạm quy tắc. |
| `NOT_PENDING` | Khoản chi không còn chờ duyệt. | `409 Conflict` | Báo trạng thái không hợp lệ. |
| `VERSION_CONFLICT` | Bản ghi đã thay đổi sau lần đọc. | `409 Conflict` | Tải lại rồi quyết định thử lại. |

Mã HTTP/exit code là **trách nhiệm adapter**, không nên xuất hiện trong `ExpenseClaim` hoặc `ApproveExpense`. Khi thêm kênh mới, hợp đồng nghiệp vụ giữ nguyên.

## 8. Một SQL adapter có thể hiện thực hai port khác nhau

Tách interface theo nhu cầu use case **không bắt buộc** tạo hai database, hai connection pool hoặc hai class adapter. Một SQL adapter có thể triển khai cả `ExpenseOverviewReader` và `ApprovalExpenseStore` nếu cách tổ chức đó gọn gàng.

### 8.1. Ví dụ adapter

~~~ts
// infrastructure/sql/sql-expense-adapter.ts (mã minh họa)
import {
  ExpenseClaim,
  type ExpenseStatus,
} from "../../domain/expense-claim";
import type {
  ExpenseOverviewReader, ExpenseOverviewRecord,
} from "../../application/get-expense-overview";
import type {
  ApprovalExpenseStore, LoadedApproval,
} from "../../application/approve-expense-ports";

type ExpenseRow = Readonly<{
  id: string;
  claimant_id: string;
  amount_vnd: string; // DB driver trả chuỗi số VND nguyên.
  status: ExpenseStatus;
  approved_by: string | null;
  version: number;
}>;

// Abstraction minh họa API driver ở vòng infrastructure, không phải port domain.
interface ExpenseDbClient {
  readExpense(id: string): Promise<ExpenseRow | null>;
  approveIfPendingAndVersionMatches(input: {
    expenseId: string;
    approverId: string;
    expectedVersion: number;
  }): Promise<0 | 1>; // 1 chỉ khi transaction đã commit.
}

export class SqlExpenseAdapter
  implements ExpenseOverviewReader, ApprovalExpenseStore {

  constructor(private readonly db: ExpenseDbClient) {}

  async findById(id: string): Promise<ExpenseOverviewRecord | null> {
    const row = await this.db.readExpense(id);
    if (row === null) return null;
    return {
      id: row.id,
      claimantId: row.claimant_id,
      amountVnd: BigInt(row.amount_vnd),
      status: row.status,
    };
  }

  async loadForApproval(id: string): Promise<LoadedApproval | null> {
    const row = await this.db.readExpense(id);
    if (row === null) return null;
    return {
      claim: ExpenseClaim.restore({
        id: row.id,
        claimantId: row.claimant_id,
        amountVnd: BigInt(row.amount_vnd),
        status: row.status,
        approvedBy: row.approved_by,
      }),
      version: row.version,
    };
  }

  async saveApprovalIfVersion(
    approved: ExpenseClaim,
    expectedVersion: number,
  ): Promise<"SAVED" | "CONFLICT"> {
    if (approved.status !== "APPROVED" ||
        approved.approvedBy === null) {
      throw new Error("Adapter nhận entity chưa duyệt");
    }

    const changed = await this.db.approveIfPendingAndVersionMatches({
      expenseId: approved.id,
      approverId: approved.approvedBy,
      expectedVersion,
    });
    return changed === 1 ? "SAVED" : "CONFLICT";
  }
}
~~~

Đây là mã **minh họa ở tầng infrastructure**, không phải driver SQL hoàn chỉnh. `ExpenseDbClient` chỉ tổ chức thao tác database để ví dụ dễ đọc; trong dự án thật, adapter cần mapping lỗi, kiểm tra snapshot, validate `version` và cấu hình transaction rõ ràng. `BigInt(row.amount_vnd)` chỉ hợp lệ nếu dữ liệu là chuỗi số nguyên đúng định dạng; các giá trị xấu từ database phải được báo là lỗi dữ liệu, không âm thầm quy về `0`.

Điểm quan trọng là **hai interface nhỏ có thể dùng chung một implementation cụ thể**. Nếu adapter ngày càng lớn vì bao gồm nhiều truy vấn báo cáo, vẫn có thể tách nó thành nhiều class hạ tầng sau này. Cách tách **hợp đồng ứng dụng** và cách chia **class adapter** là hai quyết định khác nhau.

### 8.2. SQL phải đáp ứng bảo đảm nguyên tử

Phương thức `approveIfPendingAndVersionMatches` có thể dùng:

~~~sql
UPDATE expense_requests
SET status = 'APPROVED',
    approved_by = :approverId,
    version = version + 1
WHERE id = :expenseId
  AND status = 'PENDING'
  AND version = :expectedVersion;
~~~

Adapter trả `SAVED` **chỉ khi** đúng một hàng được cập nhật và commit thành công. Nếu không hàng nào khớp, trả `CONFLICT`; trong lúc tải lần đầu, use case có thể đã thấy `PENDING`, nhưng một yêu cầu khác vừa duyệt hoặc từ chối trước khi lệnh ghi chạy.

Điều kiện cần thiết: **mọi đường ghi khoản chi** phải kiểm tra/tăng version một cách thống nhất. Nếu có luồng `reject` sửa status mà không tăng version, optimistic locking không còn bảo đảm như đã hứa. Khi nhiều bảng phải thay đổi cùng nhau, cần transaction đúng phạm vi; unit test dùng fake port không thể chứng minh điều này.

### 8.3. Query port có thể có read model khác aggregate

`ExpenseOverviewReader` trả projection nhỏ; `ApprovalExpenseStore` trả entity có bất biến. Đó là lựa chọn để tránh dùng toàn bộ aggregate cho một màn hình chỉ đọc.

Tuy nhiên, **không cần ép tất cả query vào read model**. Nếu use case xem phải thực hiện logic miền phức tạp hoặc quyết định quyền cần hành vi của aggregate, có thể khôi phục entity qua một port có hợp đồng thích hợp. Hãy xuất phát từ nhu cầu thực, không tạo quy tắc cố định “query luôn DTO, command luôn entity”.

## 9. Composition root ghép capability thay vì ghép một interface cho mỗi class

~~~ts
// infrastructure/bootstrap.ts (mã minh họa)
const dbClient = createExpenseDbClient(config.database);
const expenseGateway = new SqlExpenseAdapter(dbClient);

const getExpenseOverview = new GetExpenseOverview(expenseGateway);
const approveExpense = new ApproveExpense(expenseGateway);

registerExpenseHttpRoutes({
  getExpenseOverview,
  approveExpense,
});

registerApproveExpenseCli(approveExpense);
~~~

Composition root phụ thuộc cả application và infrastructure để lắp ghép. `GetExpenseOverview` chỉ thấy `ExpenseOverviewReader`; `ApproveExpense` chỉ thấy `ApprovalExpenseStore`. **Không có lý do kiến trúc nào bắt buộc `SqlExpenseAdapter` phải tách thành hai lớp chỉ vì có hai port.**

Ở unit test, mỗi use case nhận fake đúng giao diện nó cần. Trong production, cả hai có thể dùng cùng pool kết nối. Ngày mai nếu màn hình xem chuyển sang search index, chỉ cần truyền một adapter đọc khác vào `GetExpenseOverview`; hợp đồng duyệt và SQL transaction vẫn độc lập.

### 9.1. Interface có thể dùng cho input boundary nhưng không bắt buộc luôn luôn

Ví dụ cả HTTP và CLI gọi `ApproveExpenseInputBoundary` có lý do để giữ hợp đồng đầu vào rõ. Nhưng nếu một helper thuần trong domain chỉ có một implementation và không phải điểm thay thế, hãy cân nhắc dùng hàm hoặc class trực tiếp.

**Số lượng interface không phải chỉ số đánh giá Clean Architecture.** Giá trị thật là: vòng trong độc lập công nghệ, các client chỉ phụ thuộc khả năng cần thiết, và việc thay đổi một cơ chế không bắt buộc thay chính sách nghiệp vụ.

## 10. Khi nào chia sẻ một port là hợp lý?

“Tránh port chung phục vụ mọi use case” **không đồng nghĩa cấm chia sẻ port**. Một capability ổn định và có hợp đồng nhất quán có thể được nhiều use case sử dụng.

| Tình huống | Có thể chia sẻ? | Cách đánh giá |
| --- | --- | --- |
| Hai use case cần `Clock.now()` cùng ngữ nghĩa về thời gian. | Thường có. | Mọi caller cùng hiểu timezone/precision/source, không có side effect. |
| Nhiều use case cần phát một domain audit record theo hợp đồng thống nhất. | Có thể. | Định nghĩa rõ bảo đảm lưu, lỗi, correlation và transaction. |
| Xem danh sách và xem chi tiết cần các projection rất khác nhau. | Không bắt buộc. | Tách nếu một client bị kéo theo schema/filter của client khác. |
| Duyệt và từ chối khoản chi cùng dùng điều kiện version. | Cân nhắc. | Có thể dùng một capability ghi chuyển trạng thái có nghĩa rõ, **nếu** không biến thành setter tùy ý vượt quy tắc. |
| Mọi use case cùng truy cập bảng `expenses`. | Chưa đủ lý do. | Cùng bảng không có nghĩa cùng hợp đồng. |
| Nhiều use case cần `save(entity)` nhưng cam kết transaction khác nhau. | Không nên gộp mơ hồ. | Khác hậu điều kiện/atomicity là khác capability quan trọng. |

### 10.1. Tiêu chí chung để chia sẻ

Chia sẻ khi **đồng thời** có:

1. **Cùng ý nghĩa input/output**, không phải hai thứ chỉ tình cờ cùng kiểu.
2. **Cùng bảo đảm và lỗi**: atomicity, idempotency, consistency, durability nếu liên quan.
3. **Cùng lý do thay đổi**: sửa hợp đồng là một quyết định nghiệp vụ/kỹ thuật liên quan tất cả client.
4. **Client thật sự cần** toàn bộ phương thức của port.
5. Không xuất hiện cách implement “không hỗ trợ” cho một số client/adapter.

Nếu một port chỉ được dùng bởi một use case, điều đó không phải lỗi. **Một use case là một consumer hợp lệ.** Ngược lại, nếu ba use case thực sự dùng cùng một abstraction nhỏ, nhân bản ba interface giống hệt nhau có thể tạo dư thừa không cần thiết.

### 10.2. Tách tên theo capability, không theo lịch sử tổ chức

Thay vì `ICommonRepository` hay `IDataManager`, hãy ưu tiên tên nói rõ hợp đồng:

- `ExpenseOverviewReader` — đọc projection phục vụ màn hình.
- `ApprovalExpenseStore` — phục vụ luồng duyệt, có ghi có điều kiện.
- `Clock` — cung cấp thời gian theo nguồn đã định.
- `PaymentAuthorizationGateway` — yêu cầu ủy quyền thanh toán với trạng thái rõ.
- `InvoiceNumberAllocator` — cấp số hóa đơn với cam kết không trùng nếu nghiệp vụ yêu cầu.

Tên rõ giúp reviewer nhận ra ranh giới. Nhưng không nên biến mỗi danh từ hoặc hàm đơn giản thành interface chỉ vì dễ đặt tên.

## 11. Kiểm thử port theo hai góc nhìn

Một port có hai góc nhìn kiểm thử riêng:

- **Client/use case test:** use case có gọi và xử lý kết quả của port đúng không? Dùng fake được.
- **Contract/integration test:** adapter có thực sự đáp ứng ngữ nghĩa của port không? Cần adapter thật với database, clock hay dịch vụ ngoài được kiểm soát.

### 11.1. Unit test use case đọc chỉ cần một fake nhỏ

~~~ts
// application/get-expense-overview.test.ts (minh họa)
import { strict as assert } from "node:assert";
import {
  GetExpenseOverview,
  type ExpenseOverviewReader,
} from "./get-expense-overview";

const reader: ExpenseOverviewReader = {
  async findById() {
    return {
      id: "expense-100",
      claimantId: "employee-A",
      amountVnd: 125_000n,
      status: "PENDING",
    };
  },
};

const useCase = new GetExpenseOverview(reader);
const own = await useCase.execute({
  expenseId: "expense-100",
  actor: { employeeId: "employee-A" },
});
assert.deepEqual(own, {
  ok: true,
  expenseId: "expense-100",
  amountVnd: "125000",
  status: "PENDING",
});

const foreign = await useCase.execute({
  expenseId: "expense-100",
  actor: { employeeId: "employee-B" },
});
assert.deepEqual(foreign, { ok: false, code: "NOT_FOUND" });
~~~

Fake này không cần có `save`, `delete` hoặc `approve`; **ISP làm unit test dễ viết hơn** mà không đòi mock frameworks phức tạp.

### 11.2. Unit test use case duyệt chỉ cần các phương thức của approval port

~~~ts
// application/approve-expense.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { ExpenseClaim } from "../domain/expense-claim";
import { ApproveExpense } from "./approve-expense";
import type { ApprovalExpenseStore } from "./approve-expense-ports";

const writes: string[] = [];
const store: ApprovalExpenseStore = {
  async loadForApproval() {
    return {
      claim: ExpenseClaim.restore({
        id: "expense-100",
        claimantId: "employee-A",
        amountVnd: 125_000n,
        status: "PENDING",
        approvedBy: null,
      }),
      version: 7,
    };
  },
  async saveApprovalIfVersion(claim, version) {
    writes.push(claim.id + ":" + version + ":" + claim.status);
    return "SAVED";
  },
};

const approve = new ApproveExpense(store);
const result = await approve.execute({
  expenseId: "expense-100",
  actor: {
    employeeId: "manager-B",
    permissions: ["expense:approve"],
  },
});

assert.deepEqual(result, {
  ok: true,
  expenseId: "expense-100",
  status: "APPROVED",
  version: 8,
});
assert.deepEqual(writes, ["expense-100:7:APPROVED"]);
~~~

Để kiểm tra **tự duyệt**, dùng fake trả khoản chi với `claimantId` trùng `actor.employeeId` rồi xác nhận `SELF_APPROVAL` và **không gọi** `saveApprovalIfVersion`. Để kiểm tra xung đột, fake trả `CONFLICT` và xác nhận use case trả `VERSION_CONFLICT`, không báo duyệt thành công.

### 11.3. Ma trận test và bảo đảm

| Điều khoản | Unit test use case | Contract/integration test adapter |
| --- | --- | --- |
| Người xem chỉ thấy khoản của mình. | Fake reader, kiểm tra cùng mã `NOT_FOUND` cho không tìm thấy và khác chủ. | Kiểm tra projection không chứa dữ liệu thừa; xác minh mapping. |
| Người duyệt phải có quyền. | Actor thiếu `expense:approve` thì không gọi store. | Input adapter xác thực quyền từ nguồn tin cậy. |
| Người lập không tự duyệt. | Entity/use case test trả `SELF_APPROVAL`. | Có thể thêm constraint/transaction nếu hệ thống có đường ghi khác. |
| Chỉ khoản `PENDING` được duyệt. | Test `NotPending` ở entity và mapping use case. | SQL `WHERE status='PENDING'` giữ điều kiện khi ghi. |
| Cùng version cũ không được cả hai ghi thành công. | Fake trả `CONFLICT` để test nhánh. | Hai cập nhật cạnh tranh trên database thật; chỉ một `SAVED`. |
| Ghi thành công tăng version. | Use case dùng version mới theo hợp đồng. | Đọc lại row và xác minh version/approved_by thực sự đổi. |
| Amount VND không mất chính xác. | Test `bigint` và serialization DTO. | Test lưu/đọc số lớn bằng database driver thật. |
| Domain/application không import ORM. | Không cần mock. | Static architecture test/linters kiểm tra import. |

**Không thể dùng mock để chứng minh transaction thật.** Test use case xác minh xử lý đúng khi port đáp ứng lời hứa, còn integration test mới kiểm tra adapter có thực hiện lời hứa đó trong thực tế.

## 12. Refactor interface lớn mà không phá hệ thống

Giả sử một ứng dụng đang dùng `IExpenseRepository` chung cho 15 use case. Đổi ngay interface này có thể gây ảnh hưởng rộng; nên refactor theo hành vi.

1. **Liệt kê client thật:** các use case nào import interface và gọi phương thức nào? Không suy đoán chỉ từ tên lớp.
2. **Lập ma trận client–capability:** ví dụ View dùng `findById`, Approve dùng `findById` + `update`, Export dùng `search`; ghi rõ bảo đảm từng lời gọi.
3. **Tìm semantic mismatch:** `update` có cần optimistic locking? `findById` trả model ORM hay read projection? Những khác biệt này quan trọng hơn việc đổi tên.
4. **Định nghĩa một port nhỏ cho use case thí điểm:** `ExpenseOverviewReader` hoặc `ApprovalExpenseStore` do phía application sở hữu.
5. **Cho adapter cũ implement port mới:** có thể dùng một class hiện có implement nhiều interface mà không cần đổi database ngay.
6. **Chuyển từng use case sang port phù hợp:** giữ output và hành vi đã được kiểm thử; không nhân tiện sửa chính sách nghiệp vụ.
7. **Thêm unit test và adapter contract test:** nhấn vào các bảo đảm trước đây bị mơ hồ như version, durability và mapping.
8. **Gỡ dần phương thức khỏi universal port:** chỉ sau khi không còn client dùng; bỏ interface cũ khi hết vai trò.
9. **Rà lại dependency graph:** phía application không import hạ tầng; adapter phụ thuộc port do application định nghĩa.
10. **Đánh giá lại mức chia:** có những port đang bị tách vụn mà hai use case thực sự có cùng hợp đồng không? Nếu có, hợp nhất có chủ đích.

### 12.1. Ma trận client–capability mẫu

| Client | `findForView` | `loadForApproval` | `saveApprovalIfVersion` | `searchForReport` | `sendReminder` |
| --- | :---: | :---: | :---: | :---: | :---: |
| `GetExpenseOverview` | ✓ |  |  |  |  |
| `ApproveExpense` |  | ✓ | ✓ |  |  |
| `ExportExpenseReport` |  |  |  | ✓ |  |
| `RemindPendingApprovals` |  |  |  | ✓* | ✓ |

**Dấu \*** biểu thị cần xem lại: dùng chung `searchForReport` với tác vụ nhắc duyệt có thể là tái sử dụng sai ngữ nghĩa. Tác vụ nhắc duyệt cần danh sách chờ trong kỳ hạn; báo cáo cần projection và bộ lọc riêng. Nếu điều kiện và bảo đảm khác nhau, nên định nghĩa capability mới thay vì lợi dụng một hàm có vẻ “đọc được dữ liệu”.

## 13. Những sai lầm tinh vi khi thiết kế port

### 13.1. Chỉ đổi tiền tố interface

~~~ts
interface IOrderService {
  execute(request: any): Promise<any>;
}

class OrderService implements IOrderService {
  // Import ORM và HTTP request ngay bên trong.
}
~~~

`IOrderService` không làm ứng dụng độc lập công nghệ nếu chính implementation thuộc application vẫn import framework/ORM. **Dependency Rule kiểm tra chiều import và sở hữu hợp đồng**, không kiểm tra số lượng interface.

### 13.2. Generic repository che đi khả năng quan trọng

~~~ts
interface Repository<T> {
  find(id: string): Promise<T | null>;
  save(entity: T): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

Kiểu `Repository<T>` có thể hữu ích như **helper nội bộ hạ tầng**, nhưng khi trở thành port duy nhất cho mọi use case, nó che khuất ý nghĩa như “ghi duyệt chỉ khi version còn khớp” hoặc “ghi hàng đợi sự kiện cùng transaction”. `save(entity)` không tự mô tả bảo đảm nào.

Nếu một nhóm use case thật sự cần generic CRUD với cùng semantics, không có lệnh cấm tuyệt đối. Nhưng hãy ghi rõ hợp đồng về transaction, lỗi và quyền; không dùng một abstraction quá tổng quát để lách việc thiết kế policy.

### 13.3. Cho output port nhận cấu trúc framework

~~~ts
// Application không nên biết kiểu của ORM:
interface ExpenseStore {
  list(args: Prisma.ExpenseFindManyArgs): Promise<Prisma.Expense[]>;
}
~~~

Port này khiến application phải thay đổi khi đổi ORM, và dễ phát tán query logic vào use case. Nên dùng các tiêu chí mang ý nghĩa ứng dụng hoặc nghiệp vụ cùng kiểu kết quả độc lập công nghệ.

### 13.4. Tách port nhưng giữ cùng một DTO “vạn năng”

Hai interface nhỏ vẫn có thể gắn chặt vào nhau nếu cùng nhận `ExpenseEverythingDto` chứa 50 trường cho tất cả màn hình và tác vụ. **Interface segregation cần đi kèm data contract phù hợp**: read model chỉ trả trường cần đọc; command nhận entity/giá trị được xác minh theo policy.

### 13.5. Port thông qua exception “not implemented”

Một adapter cache chỉ đọc implement `save` bằng `throw new Error("Not supported")` là dấu hiệu interface quá rộng hoặc adapter bị gán sai trách nhiệm. Split port theo khả năng để client không thể gọi một thao tác mà adapter không hứa hỗ trợ.

### 13.6. Chia một workflow thành quá nhiều port không cần thiết

Nếu `ApproveExpense` phải nhận `ExpenseLoader`, `ExpenseWriter`, `ExpenseStatusUpdater`, `VersionChecker` và `ApprovalCommitter`, trong khi chúng đều là những bước inseparable của một thao tác ghi, số dependency có thể làm mờ hợp đồng transaction. Một `ApprovalExpenseStore` gắn kết với `loadForApproval` và `saveApprovalIfVersion` dễ hiểu hơn.

### 13.7. Để adapter quyết định chính sách truy cập

Nếu `SqlExpenseAdapter` tự quyết định “manager có thể duyệt mọi khoản” dựa trên bảng role trong khi use case không thể thấy quy tắc, business policy đã chui xuống hạ tầng. Adapter được phép thực hiện **cơ chế lọc dữ liệu an toàn bổ sung**, nhưng ý nghĩa quyết định quyền phải được sở hữu rõ ở application/domain.

### 13.8. Không xử lý thay đổi ngữ nghĩa của port

Một port ban đầu hứa “ghi thành công” nhưng implementation mới chỉ enqueue công việc và trả trước commit. Dù chữ ký giữ nguyên, **hợp đồng đã bị phá**. Thay đổi cách thực hiện cần giữ hậu điều kiện, hoặc phải thiết kế lại kết quả (`ACCEPTED` khác `COMMITTED`) và cập nhật caller/test.

### 13.9. Đồng nhất port và adapter theo tệp

`ExpenseOverviewReader.ts` và `SqlExpenseOverviewReader.ts` có thể là cách chia hợp lý, nhưng không phải quy tắc bắt buộc. Một adapter implement nhiều port, hoặc nhiều adapter cùng implement một port, đều được phép. Ranh giới là **hợp đồng phụ thuộc**, không phải cách xếp file đối xứng.

### 13.10. Input boundary cũng bị biến thành “god interface”

~~~ts
interface AllApplicationUseCases {
  listExpenses(): Promise<unknown>;
  approveExpense(): Promise<unknown>;
  rejectExpense(): Promise<unknown>;
  sendReminder(): Promise<unknown>;
}
~~~

Controller cho “xem khoản chi” không cần phụ thuộc mọi hành động của ứng dụng. Có thể tách input boundary theo mục tiêu, hoặc nhóm các thao tác có thật sự cùng client và bảo đảm chung. Đừng gom chúng chỉ vì một class `ApplicationService` lớn đang hiện thực tất cả.

## 14. Quy trình ra quyết định nhanh khi review PR

Khi thấy một interface mới, không hỏi “interface này có bao nhiêu phương thức?” trước. Hãy hỏi theo thứ tự:

1. **Ai là consumer?** Một use case cụ thể, nhiều use case cùng nhu cầu hay một adapter?
2. **Boundary ở đâu?** Có phụ thuộc framework, database, clock, API hoặc presenter cần đảo chiều không?
3. **Năng lực cần là gì?** Phương thức nào thật sự được gọi? Cần semantics, đầu vào/đầu ra và hậu điều kiện nào?
4. **Chữ ký có tiết lộ công nghệ không?** Nếu có `HttpRequest`, `PrismaModel` hoặc query builder, hãy xem lại vị trí sở hữu.
5. **Client có bị ép biết phương thức khác không?** Nếu có, cân nhắc chia port theo ISP.
6. **Các port mới có trùng ý nghĩa không?** Nếu nhiều client dùng chung một capability với bảo đảm giống nhau, có thể giữ một port chung nhỏ.
7. **Interface có tạo ra giá trị thực không?** Nếu chỉ sao chép entity/hàm thuần và không tạo boundary hoặc đa hình có nghĩa, có thể bỏ.
8. **Test nào chứng minh hợp đồng?** Unit test ở client, integration/contract test ở adapter và architecture test cho chiều phụ thuộc.

### 14.1. Ví dụ hai lựa chọn đều có thể đúng

**Phương án A:** `GetExpenseOverview` và `GetExpenseHistory` cùng dùng `ExpenseReadModelReader` nếu cả hai đều cần đúng tập phương thức, cùng projection và semantics. Đây là chia sẻ có chủ đích.

**Phương án B:** `GetExpenseOverview` dùng `ExpenseOverviewReader`, còn `GetExpenseHistory` dùng `ExpenseHistoryReader` nếu lịch sử cần phân trang, lọc thời gian và projection khác hẳn. Đây là tách vì khách hàng của port khác nhu cầu.

Không thể chọn A hoặc B chỉ bằng đếm số interface. Cần hiểu **các lý do thay đổi** và **hợp đồng thật của client**.

## 15. Bài tập thực hành

### Bài tập A — Phát hiện interface sao chép máy móc

Nhóm tạo `IPriceCalculator` chỉ để bao lấy `PriceCalculator.calculate()`, trong khi tính giá là hàm thuần, chỉ có một thuật toán và không cần cấu hình/đa hình.

**Yêu cầu:** giải thích interface này có mang giá trị kiến trúc không.

**Gợi ý:** Có thể không. Một class hoặc hàm domain thuần là đủ; nếu sau này có nhiều chiến lược giá thật sự, hãy định nghĩa contract dựa trên biến thể có ý nghĩa, không mặc định tạo interface trước mọi class.

### Bài tập B — Tách universal port

`IExpenseRepository` có `findById`, `findAll`, `save`, `delete`, `approve`, `generateReport`. Use case xem chỉ gọi `findById`, còn use case duyệt cần load entity và update có điều kiện.

**Yêu cầu:** đề xuất hai port và trình bày vì sao một SQL adapter có thể implement cả hai.

**Gợi ý:** `ExpenseOverviewReader.findById` và `ApprovalExpenseStore.loadForApproval/saveApprovalIfVersion`. Hai contract thuộc application, adapter SQL implement chúng và có thể dùng chung một database connection. Không phải tạo một adapter riêng cho từng phương thức.

### Bài tập C — Generic repository không nói đủ bảo đảm

Use case chuyển tiền có port `Repository<Transfer>.save(transfer)`; developer khẳng định điều đó đảm bảo không chuyển tiền hai lần.

**Yêu cầu:** chỉ ra thiếu sót.

**Gợi ý:** Chữ ký `save` không phát biểu transaction, idempotency key, ghi sổ kép, concurrency hoặc đối soát. Hợp đồng phải biểu diễn những điều nghiệp vụ cần và adapter phải chứng minh qua integration/contract test; interface generic không tự cấp bảo đảm.

### Bài tập D — Khi nào nên chia sẻ?

Ba use case cần thời gian hệ thống cùng ngữ nghĩa; hai use case khác cần đọc lịch sử đơn theo bộ lọc rất khác nhau.

**Yêu cầu:** đánh giá việc dùng chung `Clock` và `OrderReader`.

**Gợi ý:** Có thể dùng chung `Clock` nhỏ với hợp đồng cùng đơn vị/nguồn. Với đọc lịch sử, xem xét projection, cách phân trang và điều kiện truy vấn; nếu client không cùng nhu cầu, tách port theo hành vi.

### Bài tập E — Lỗi giao dịch giữa đọc và ghi

Hai quản lý cùng tải khoản chi `PENDING` version `7`. Cả hai gọi `approve()` trên entity rồi ghi bằng `UPDATE expense_requests SET status='APPROVED' WHERE id=:id`.

**Yêu cầu:** giải thích vì sao entity bảo vệ invariant vẫn chưa đủ; viết điều kiện cập nhật chính xác hơn.

**Gợi ý:** Cả hai đã đọc snapshot cũ. SQL cần thêm `WHERE status='PENDING' AND version=:expectedVersion` và tăng version nguyên tử. Hai yêu cầu cùng version không thể cùng báo `SAVED`. Sau `CONFLICT`, use case phải đọc lại để quyết định kết quả phù hợp.

### Bài tập F — Port trùng tên nhưng khác ngữ nghĩa

`SaveOrderPort` của use case tạo đơn hứa “commit bản ghi đơn trước khi trả”; một adapter mới triển khai bằng cách đưa lệnh vào hàng đợi rồi trả thành công ngay.

**Yêu cầu:** adapter có tuân thủ port không?

**Gợi ý:** Không nếu hợp đồng vẫn là `COMMITTED`. Enqueue bền vững có thể chỉ hứa `ACCEPTED`, chưa chắc đơn đã được ghi. Cần giữ hậu điều kiện hoặc đổi hợp đồng và flow của use case.

### Bài tập G — Tách input boundary

Một `ApplicationFacade` chứa 40 chức năng, mọi controller và worker đều import interface này. Hãy đề xuất cách tách và lưu ý trường hợp không cần interface.

**Gợi ý:** Tạo input boundary cho những mục tiêu có contract rõ như `ApproveExpenseInputBoundary`, `SendExpenseReminderInputBoundary`; những use case rất đơn giản có thể được gọi qua class trực tiếp nếu không có nhu cầu interface riêng. Client không nên phụ thuộc chức năng không dùng.

## 16. Checklist review port

- [ ] Có một **consumer thực** cần hợp đồng này; không tạo interface chỉ vì có một class.
- [ ] Port diễn đạt **capability và ngữ nghĩa** của use case, không phải CRUD của database.
- [ ] Hợp đồng nằm phía trong ranh giới; adapter/phụ thuộc kỹ thuật hướng vào đó.
- [ ] Input boundary nhận DTO thuần, không nhận request hoặc message của framework.
- [ ] Output port không lộ ORM entity, raw SQL hoặc SDK type.
- [ ] Client không bị buộc biết phương thức không sử dụng (**ISP**).
- [ ] Những phương thức cùng port có trách nhiệm gắn kết; không chia vụn vô nghĩa.
- [ ] Có lý do rõ khi nhiều use case dùng chung một port; không gộp chỉ vì cùng bảng.
- [ ] Không buộc adapter implement phương thức “not supported”.
- [ ] Một adapter được phép hiện thực nhiều port và một port có thể có nhiều adapter.
- [ ] Có hợp đồng về input, output, lỗi, transaction, concurrency và idempotency khi cần.
- [ ] Query và command có read model/entity phù hợp, không chung DTO vạn năng.
- [ ] Chính sách nghiệp vụ thuộc entity/domain/use case, không bị giấu trong SQL adapter.
- [ ] Composition root biết adapter cụ thể; application/domain không import ngược hạ tầng.
- [ ] Unit test use case chỉ fake capability nó cần; integration test chứng minh adapter đúng contract.
- [ ] Việc đổi database, framework hoặc phương thức trình bày không bắt buộc viết lại chính sách.

## Kết luận

Trong Clean Architecture, **port là hợp đồng cho một nhu cầu thật tại ranh giới phụ thuộc**, chứ không phải bản sao của từng class và cũng không phải “siêu repository” chứa mọi thao tác của module. **Dependency Rule** quyết định hướng phụ thuộc; **Interface Segregation Principle** giúp mỗi use case chỉ biết những khả năng nó cần.

Khi thiết kế theo consumer, `GetExpenseOverview` có thể chỉ cần `ExpenseOverviewReader`, còn `ApproveExpense` cần `ApprovalExpenseStore` với cam kết cập nhật có điều kiện. Cả hai vẫn có thể dùng chung một SQL adapter ở vòng ngoài. Cách phân chia này giữ entity/use case độc lập framework, làm hợp đồng dễ kiểm thử, và cho phép thay cơ sở dữ liệu hoặc thêm kênh giao diện mà không phải nhân bản hoặc làm loãng chính sách nghiệp vụ.
