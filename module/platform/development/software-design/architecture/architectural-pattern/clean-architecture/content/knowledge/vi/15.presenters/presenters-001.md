# Vai trò của presenter trong việc biến kết quả ứng dụng thành dữ liệu hiển thị

Hãy hình dung một hệ thống quản lý hóa đơn có màn hình “Chi tiết hóa đơn”. Người dùng cần thấy số hóa đơn, tổng tiền, ngày phát hành, hạn thanh toán và trạng thái dễ hiểu như **“Chưa thanh toán”**, **“Đã thanh toán”** hoặc **“Quá hạn”**. Cùng dữ liệu ấy có thể được xem trên web tiếng Việt, ứng dụng di động tiếng Anh hoặc xuất thành văn bản qua CLI.

Một thiết kế vội vàng thường cho use case trả ngay HTML, chuỗi tiền có ký hiệu `₫`, định dạng ngày `"10/12/2026"` hoặc HTTP status code. Cách làm này khiến **chính sách ứng dụng phụ thuộc vào cách trình bày**: đổi ngôn ngữ, múi giờ, công nghệ UI hoặc kiểu giao diện có thể buộc sửa use case. Ở chiều ngược lại, nếu frontend phải tự tính xem một hóa đơn đã quá hạn hay chưa, logic miền lại bị phân tán ra từng nơi hiển thị.

**Presenter** là thành phần thuộc lớp **Interface Adapters**, nhận kết quả đã được use case xác định theo hợp đồng, rồi **biến nó thành view model hoặc dữ liệu hiển thị phù hợp với một kênh**. Nó có thể lựa chọn nhãn, định dạng ngày giờ, biểu diễn tiền tệ, tạo thông báo cho người dùng và phân nhóm trạng thái trực quan. Presenter **không nên ra quyết định nghiệp vụ mới**, tự truy vấn repository hoặc biết chi tiết ORM/SDK.

Trong **Clean Architecture**, domain sở hữu bất biến và phép toán; use case điều phối mục tiêu và tạo dữ liệu kết quả trung lập; input/output boundary mô tả hợp đồng; presenter chuyển đổi output thành dữ liệu phục vụ view; controller/adapter nhận yêu cầu và điều khiển giao thức; composition root nối các thành phần. **Dependency Rule** bảo đảm vòng trong không import React, Express, thư viện template, HTML/CSS hoặc nhà cung cấp UI.

Bài học thuộc chương **Presenter**, với mục tiêu:

- Giải thích presenter là gì và vị trí của nó giữa **use case output** và **view/view model**.
- Phân biệt **domain model**, **application output DTO**, **view model**, **view**, **controller** và **serializer**.
- Xác định điều gì thuộc **chính sách nghiệp vụ** và điều gì chỉ là **quyết định trình bày**.
- Thiết kế presenter thuần, không giữ trạng thái request dùng chung, có thể gọi từ web/CLI và kiểm thử độc lập.
- Thực hành với ví dụ `GetInvoiceDetail`, hóa đơn VND nguyên, nhãn tiếng Việt/Anh, múi giờ và thông báo lỗi.
- So sánh hai cách nối presenter thường gặp: **interactor gọi output boundary** và **controller chuyển kết quả use case cho presenter**.
- Xử lý vấn đề định dạng tiền lớn, thời gian, i18n, XSS, thông tin nhạy cảm, accessibility và thay đổi giao diện.

## 1. Vì sao cần presenter thay vì trả thẳng dữ liệu miền?

Giả sử đối tượng nghiệp vụ có dữ liệu:

~~~text
invoiceId = "INV-2042"
status = "ISSUED"
amountVnd = 1250000
issuedAtEpochMs = 1796842800000
dueAtEpochMs = 1797706800000
isOverdue = false
~~~

Đây là dữ liệu có ý nghĩa với ứng dụng. Nhưng màn hình người dùng còn cần:

~~~text
Tiêu đề: "Hóa đơn INV-2042"
Tổng tiền: "1.250.000 ₫" (theo locale tiếng Việt)
Trạng thái: "Chưa thanh toán"
Ngày phát hành: ngày/giờ đã định dạng theo múi giờ người xem
Hạn thanh toán: ngày/giờ đã định dạng theo múi giờ người xem
Tông hiển thị trạng thái: trung tính
~~~

Giá trị tiền, trạng thái và mốc thời gian không tự chứa quyết định **viết nhãn bằng ngôn ngữ nào, dùng dấu phân cách nào hay gợi ý màu trạng thái nào**. Nếu use case tự thực hiện các quyết định ấy, nó sẽ phụ thuộc yêu cầu hiển thị.

Nếu lại để **view** tự tính `isOverdue = Date.now() > dueAt`, giao diện đã sở hữu một quy tắc thuộc miền. Web có thể dùng mốc thời gian của trình duyệt, CLI dùng giờ máy chủ; hai kênh có thể cho kết quả khác nhau. Use case/domain phải quyết định **quá hạn hay chưa** theo policy và nguồn thời gian đã xác định; presenter chỉ quyết định **cách nói và cách hiển thị** điều đó.

### 1.1. Ba biểu diễn, ba lý do thay đổi

| Biểu diễn | Ví dụ | Lý do thay đổi |
| --- | --- | --- |
| **Domain state / business fact** | `status = "ISSUED"`, `isOverdue = true`. | Quy tắc thanh toán, thời điểm quá hạn, vòng đời hóa đơn. |
| **Application output DTO** | `{ ok: true, amountVnd: "1250000", ... }`. | Hợp đồng dữ liệu use case, thông tin mà caller cần, lỗi ứng dụng. |
| **View model do presenter tạo** | `{ statusText: "Quá hạn", statusTone: "warning", amountText: "1.250.000 ₫" }`. | Ngôn ngữ, định dạng, thiết kế giao diện, khả năng đọc. |

Không phải lúc nào cũng cần **ba class khác nhau**. Một object thuần bất biến có thể đủ cho DTO. Điểm quan trọng là **ba trách nhiệm không bị trộn** và các thay đổi của giao diện không lan ngược vào chính sách.

### 1.2. Presenter là một boundary có lợi ích đo được

Thiết kế hợp lý cho phép:

- Thêm UI tiếng Anh mà **không sửa** `Invoice.isOverdueAt()` hoặc `GetInvoiceDetail`.
- Đổi framework từ React sang Vue mà không đổi repository hoặc domain.
- Unit test quy tắc quá hạn bằng fake clock, không cần render DOM.
- Test locale và hiển thị nhãn bằng dữ liệu ứng dụng cố định, không cần database.
- Ngăn ORM proxy, SDK response hoặc thông tin người dùng nhạy cảm lọt vào view.
- Có một nơi rõ ràng để sửa cách viết nhãn, định dạng tiền và hiển thị lỗi.

## 2. Vị trí presenter trong Clean Architecture

Trong mô hình thường dùng, luồng thực hiện là:

~~~mermaid
flowchart LR
    UI["View / UI"]
    CTRL["Input Adapter / Controller"]
    IB["Input Boundary"]
    UC["Use Case / Interactor"]
    DOM["Domain"]
    PORT["Output Port"]
    DB["Persistence Adapter"]
    PRES["Presenter"]
    VM["View Model"]

    UI --> CTRL
    CTRL --> IB
    IB --> UC
    UC --> DOM
    UC --> PORT
    DB -. "implements" .-> PORT
    UC -. "Kết quả ứng dụng" .-> PRES
    PRES --> VM
    VM --> UI
~~~

**Sơ đồ này nhấn mạnh luồng tương tác và dữ liệu**; không được coi mọi mũi tên là chiều import của mã nguồn. Ở góc nhìn mã nguồn, `GetInvoiceDetail` chỉ phụ thuộc domain và các port thuộc vòng trong; presenter thuộc vòng ngoài, nên **có thể import type của kết quả use case**. Nếu interactor gọi presenter qua một **output boundary interface**, interface đó thuộc phía trong; use case chỉ biết interface, không import presenter cụ thể.

### 2.1. Bảng phân vai cụ thể

| Thành phần | Câu hỏi nó trả lời | Không nên sở hữu |
| --- | --- | --- |
| **Entity/Domain** | Hóa đơn có quá hạn không? Có thể thanh toán không? | Chuỗi `"Quá hạn"`, CSS class, format ngày theo browser. |
| **Use case** | Ai được xem hóa đơn, cần đọc gì, kết quả/lỗi ứng dụng là gì? | `res.status(404)`, HTML template, locale cố định. |
| **Input controller** | Lấy ID từ đâu, actor được xác thực thế nào, gọi use case ra sao? | Quy tắc quá hạn, tính tiền hoặc đặt nhãn. |
| **Presenter** | Làm sao biến kết quả thành nhãn, giá trị định dạng và view model? | Truy vấn database, quyết định quyền, tính lại tiền. |
| **View** | Hiển thị view model, phát sinh sự kiện tương tác thế nào? | Tự gọi ORM, lặp quy tắc domain. |
| **Output adapter** | Truy vấn/lưu dữ liệu và chuyển kiểu công nghệ ra sao? | Định dạng tiền/HTML để trình bày cho người dùng. |
| **Composition root** | Kết nối adapter/presenter cụ thể với use case như thế nào? | Quy tắc thanh toán hoặc policy quá hạn. |

### 2.2. Presenter, serializer và template khác nhau ở đâu?

- **Serializer:** chuyển object sang JSON, protobuf hoặc dạng truyền tải khác. Nó có thể không mang quyết định về hiển thị.
- **Presenter:** chọn cấu trúc view model và các quy ước trình bày như nhãn, trạng thái trực quan, chuỗi tiền/ngày, thông báo lỗi.
- **Template/view:** chuyển view model thành HTML, terminal text hoặc thành phần UI cụ thể.
- **Controller:** nhận input/giao thức, chuyển sang use case và quyết định trình tự adapter; với HTTP, nó có thể chọn HTTP status dựa trên kết quả ứng dụng.

Trong ứng dụng nhỏ, presenter có thể chỉ là **hàm ánh xạ kết quả thành JSON response DTO**, hoặc việc trình bày đủ đơn giản để controller làm trực tiếp. Không nên tạo một class Presenter rỗng chỉ để đáp ứng sơ đồ; chỉ tách khi nó giúp **bảo vệ ranh giới thay đổi và kiểm thử**.

## 3. Dữ liệu nào được đi qua output boundary?

Một kết quả use case tốt diễn đạt **điều ứng dụng đã biết**, chưa chọn cách hiển thị cuối cùng:

| Trường | Biểu diễn trong application output | Có nên định dạng sẵn trong use case? |
| --- | --- | --- |
| Mã hóa đơn | `invoiceId: string` | Không cần dịch. |
| Tổng tiền | `amountVnd: string` (số VND nguyên) | Không thêm dấu phân cách hay ký hiệu `₫`. |
| Trạng thái | `status: "ISSUED" \| "PAID" \| "VOID"` | Không đổi thành `"Đã thanh toán"`. |
| Quá hạn | `isOverdue: boolean` | **Có** quyết định nghiệp vụ về quá hạn; không tạo CSS warning. |
| Ngày phát hành/hạn | `issuedAtEpochMs`, `dueAtEpochMs` | Không đổi thành `"ngày 10 tháng 12"`. |
| Thời điểm thanh toán | `paidAtEpochMs: number \| null` | Không tự thêm chữ `"Thanh toán lúc..."`. |
| Lỗi | `code: "INVALID_INPUT" \| "NOT_FOUND"` | Không bắt use case viết thông báo tiếng Việt/Anh. |

### 3.1. Output DTO không nên là một entity sống

Sai:

~~~ts
// Đẩy toàn bộ entity qua ranh giới trình bày:
return { ok: true, invoice: ormInvoice };
~~~

Một entity ORM có thể chứa trường nội bộ, lazy relation hoặc method gọi I/O. Một entity domain có thể có nhiều dữ liệu mà view không được biết. Output DTO nên **chọn trường cần công bố**, ở dạng đã được định nghĩa rõ đơn vị và khả năng serialize.

### 3.2. View model là hợp đồng với view, không phải với database

View model có thể chứa:

~~~ts
type InvoiceReadyViewModel = Readonly<{
  kind: "ready";
  heading: string;
  amountText: string;
  issuedDateText: string;
  dueDateText: string;
  statusText: string;
  statusTone: "neutral" | "success" | "warning";
  attentionText: string | null;
}>;
~~~

Những trường như `statusTone` là **gợi ý hiển thị**, không phải trạng thái nghiệp vụ được lưu. Nếu ngày mai đổi bảng màu, có thể thay presenter/view mà không tác động vào `Invoice.status`.

### 3.3. Đơn vị và thời điểm phải được mô tả trước khi format

`amountVnd = "1250000"` phải rõ là **VND nguyên**, không phải 1.250.000 xu hay 1.250.000 USD. `dueAtEpochMs` phải rõ là **mili-giây Unix epoch**, không phải giây hoặc chuỗi thiếu timezone. Presenter có thể format dữ liệu **chỉ khi hợp đồng đã bảo đảm ngữ nghĩa**; nó không nên đoán lại đơn vị do database hoặc SDK trả về.

## 4. Ví dụ xuyên suốt: màn hình xem hóa đơn

Các quy định sau là **giả định dùng cho bài học**, không phải quy định thanh toán của doanh nghiệp cụ thể:

1. Hóa đơn có một chủ sở hữu, tổng tiền nguyên dương tính bằng VND, ngày phát hành và hạn thanh toán.
2. Trạng thái chính là `ISSUED` (đã phát hành/chưa thanh toán), `PAID` (đã thanh toán), `VOID` (đã hủy).
3. Hóa đơn `PAID` phải có thời điểm thanh toán; `ISSUED` và `VOID` không có.
4. Một hóa đơn được xem là **quá hạn** khi trạng thái là `ISSUED` và thời điểm hiện tại **lớn hơn** `dueAtEpochMs` (đúng thời điểm hạn chưa bị xem là quá hạn).
5. Chỉ khách sở hữu hóa đơn được xem chi tiết trong use case này. Để tránh tiết lộ ID, đơn không tồn tại và đơn thuộc khách khác cùng trả `NOT_FOUND`.
6. Application trả ngày giờ theo epoch milliseconds, tiền dưới dạng **chuỗi số nguyên**, trạng thái có mã ổn định và cờ quá hạn.
7. Presenter web tiếng Việt hiển thị nhãn/đơn vị theo `vi-VN` và múi giờ `Asia/Ho_Chi_Minh`; giao diện khác có thể dùng `en-US` và `UTC`.
8. Không có thao tác thanh toán, chỉnh sửa hóa đơn hoặc gửi email trong use case xem này.

### 4.1. Lưu ý nghiệp vụ và trình bày

Sự khác biệt giữa “đúng hạn” và “quá hạn” là **chính sách**: nếu thay mốc `>` thành `>=`, phải sửa domain và test. Sự khác biệt giữa **“Chưa thanh toán”** và **“Unpaid”** là **trình bày**: đổi locale không được làm thay số tiền, trạng thái hoặc quyền truy cập.

## 5. Domain và policy: tính sự thật, không tạo nhãn

Domain có thể khôi phục một `Invoice` từ dữ liệu đã được adapter kiểm tra. Những phần thuộc miền như trạng thái, thời điểm và điều kiện quá hạn được giữ ở entity:

~~~ts
// domain/invoice.ts
export type InvoiceStatus = "ISSUED" | "PAID" | "VOID";

export type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  amountVnd: bigint;
  status: InvoiceStatus;
  issuedAtEpochMs: number;
  dueAtEpochMs: number;
  paidAtEpochMs: number | null;
}>;

export class InvalidInvoice extends Error {}

export class Invoice {
  private constructor(private readonly data: InvoiceSnapshot) {}

  static restore(input: InvoiceSnapshot): Invoice {
    const maxDateMs = 8_640_000_000_000_000;
    const validInstant = (value: unknown): value is number =>
      typeof value === "number" &&
      Number.isSafeInteger(value) &&
      value >= 0 && value <= maxDateMs;

    if (!input ||
        typeof input.id !== "string" || !input.id.trim() ||
        typeof input.customerId !== "string" || !input.customerId.trim() ||
        typeof input.amountVnd !== "bigint" || input.amountVnd <= 0n ||
        !["ISSUED", "PAID", "VOID"].includes(input.status) ||
        !validInstant(input.issuedAtEpochMs) ||
        !validInstant(input.dueAtEpochMs) ||
        input.dueAtEpochMs < input.issuedAtEpochMs) {
      throw new InvalidInvoice("Snapshot hóa đơn không hợp lệ");
    }

    if (input.status === "PAID") {
      if (!validInstant(input.paidAtEpochMs) ||
          input.paidAtEpochMs < input.issuedAtEpochMs) {
        throw new InvalidInvoice("Hóa đơn đã trả thiếu thời gian thanh toán");
      }
    } else if (input.paidAtEpochMs !== null) {
      throw new InvalidInvoice("Trạng thái chưa trả/hủy không có paidAt");
    }

    // Copy vào dữ liệu riêng: caller không thể thay object input để đổi entity.
    return new Invoice(Object.freeze({ ...input }));
  }

  get id(): string { return this.data.id; }
  get customerId(): string { return this.data.customerId; }
  get amountVnd(): bigint { return this.data.amountVnd; }
  get status(): InvoiceStatus { return this.data.status; }
  get issuedAtEpochMs(): number { return this.data.issuedAtEpochMs; }
  get dueAtEpochMs(): number { return this.data.dueAtEpochMs; }
  get paidAtEpochMs(): number | null { return this.data.paidAtEpochMs; }

  isOverdueAt(nowEpochMs: number): boolean {
    if (!Number.isSafeInteger(nowEpochMs) ||
        nowEpochMs < 0 || nowEpochMs > 8_640_000_000_000_000) {
      throw new InvalidInvoice("Thời điểm đánh giá không hợp lệ");
    }
    return this.data.status === "ISSUED" &&
           nowEpochMs > this.data.dueAtEpochMs;
  }
}
~~~

`Invoice.isOverdueAt()` chỉ trả `true`/`false`, không trả `"Quá hạn"` hoặc `"Overdue"`. Múi giờ không thay kết quả so sánh hai thời điểm tuyệt đối theo epoch ms; múi giờ chỉ quyết định cách hiển thị cùng thời điểm.

**Giới hạn ví dụ:** trạng thái và dữ liệu thời gian đã được mô hình hóa đơn giản. Một sản phẩm thật có thể tính hạn thanh toán theo *ngày địa phương*, ngày làm việc hoặc múi giờ hợp đồng; khi đó domain cần loại dữ liệu và quy tắc phù hợp, không đưa phép tính hạn vào presenter.

### 5.1. Tại sao tiền dùng bigint?

Với giá trị VND nguyên, `bigint` giúp giữ chính xác các số lớn. JavaScript `number` không biểu diễn chính xác mọi số nguyên lớn hơn `Number.MAX_SAFE_INTEGER`. Domain có thể dùng Value Object `MoneyVnd` thay cho `bigint` nguyên thủy để đóng gói nhiều phép toán; ví dụ chỉ cần trường tiền hợp lệ để tập trung vào presenter.

Ứng dụng không nên ép số tiền sang `Number(...)` để thêm dấu phân cách trong view. Presenter có thể dùng API định dạng hỗ trợ `bigint`, giữ nguyên từng chữ số.

## 6. Use case tạo kết quả application trung lập

Output port của use case dùng để đọc hóa đơn và thời gian. Nó không biết HTTP route, ORM proxy hoặc template:

~~~ts
// application/invoice-ports.ts
import type { Invoice } from "../domain/invoice";

export interface InvoiceReader {
  findById(invoiceId: string): Promise<Invoice | null>;
}

export interface Clock {
  nowEpochMs(): number;
}
~~~

Hợp đồng đầu vào/đầu ra của `GetInvoiceDetail`:

~~~ts
// application/get-invoice-detail-contract.ts
import type { InvoiceStatus } from "../domain/invoice";

export type GetInvoiceDetailInput = Readonly<{
  invoiceId: string;
  actor: Readonly<{ customerId: string }>;
}>;

export type GetInvoiceDetailResult =
  | Readonly<{
      ok: true;
      invoiceId: string;
      amountVnd: string;
      currency: "VND";
      status: InvoiceStatus;
      isOverdue: boolean;
      issuedAtEpochMs: number;
      dueAtEpochMs: number;
      paidAtEpochMs: number | null;
    }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "NOT_FOUND";
    }>;

export interface GetInvoiceDetailInputBoundary {
  execute(input: GetInvoiceDetailInput): Promise<GetInvoiceDetailResult>;
}
~~~

Interactor:

~~~ts
// application/get-invoice-detail.ts
import type {
  GetInvoiceDetailInput, GetInvoiceDetailResult,
  GetInvoiceDetailInputBoundary,
} from "./get-invoice-detail-contract";
import type { InvoiceReader, Clock } from "./invoice-ports";

export class GetInvoiceDetail
  implements GetInvoiceDetailInputBoundary {
  constructor(
    private readonly invoices: InvoiceReader,
    private readonly clock: Clock,
  ) {}

  async execute(
    input: GetInvoiceDetailInput,
  ): Promise<GetInvoiceDetailResult> {
    if (!input ||
        typeof input.invoiceId !== "string" ||
        !input.invoiceId.trim() ||
        typeof input.actor?.customerId !== "string" ||
        !input.actor.customerId.trim()) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const invoice = await this.invoices.findById(input.invoiceId);
    if (invoice === null ||
        invoice.customerId !== input.actor.customerId) {
      // Không tiết lộ hóa đơn của người khác.
      return { ok: false, code: "NOT_FOUND" };
    }

    return {
      ok: true,
      invoiceId: invoice.id,
      amountVnd: invoice.amountVnd.toString(),
      currency: "VND",
      status: invoice.status,
      isOverdue: invoice.isOverdueAt(this.clock.nowEpochMs()),
      issuedAtEpochMs: invoice.issuedAtEpochMs,
      dueAtEpochMs: invoice.dueAtEpochMs,
      paidAtEpochMs: invoice.paidAtEpochMs,
    };
  }
}
~~~

Khi use case trả `GetInvoiceDetailResult`:

- **Quyền xem** đã được kiểm tra theo actor đáng tin cậy.
- **Quá hạn** đã được quyết định qua hành vi domain và thời điểm do `Clock` cung cấp.
- **Tiền** được truyền dưới dạng chuỗi số nguyên không mất chữ số khi serialize.
- **Trạng thái** là mã ổn định, chưa có bản dịch.
- **Thời điểm** còn ở dạng epoch ms, chưa áp quy tắc hiển thị theo múi giờ.
- **Lỗi** là mã có ý nghĩa ứng dụng, chưa biến thành `404` hay câu tiếng Việt.

**Không có `Intl.NumberFormat`, `DateTimeFormat`, `res.render`, CSS class hay React component trong use case.** Presenter có thể thay đổi hoàn toàn mà không cần sửa lớp này, miễn hợp đồng output không đổi.

## 7. Thiết kế view model trước khi viết presenter

View sẽ cần những trường gì để vẽ một trang hóa đơn? Tránh trả toàn bộ `GetInvoiceDetailResult` rồi để mỗi component tự diễn giải mã trạng thái và tự format.

Một view model web có thể là union phân biệt:

~~~ts
// presentation/invoice-view-model.ts
export type InvoiceViewModel =
  | Readonly<{
      kind: "ready";
      heading: string;
      invoiceReference: string;
      amountLabel: string;
      amountText: string;
      statusText: string;
      statusTone: "neutral" | "warning" | "success";
      issuedLabel: string;
      issuedDateText: string;
      dueLabel: string;
      dueDateText: string;
      paidDateText: string | null;
      attentionText: string | null;
    }>
  | Readonly<{
      kind: "error";
      heading: string;
      description: string;
      errorCode: "INVALID_INPUT" | "NOT_FOUND";
    }>;
~~~

Với union này, view chỉ cần rẽ nhánh theo `kind`. Nó không phải tự biết `"ISSUED"` nghĩa là gì, cách nhóm hàng nghìn trong tiền VND hay nên hiển thị thông báo lỗi bằng ngôn ngữ nào.

### 7.1. Tại sao không thêm sẵn HTML vào view model?

Không nên trả:

~~~ts
{
  statusHtml: "<span class='red'>Quá hạn</span>",
  amountHtml: "<strong>1.250.000 ₫</strong>"
}
~~~

Đưa HTML thô vào output có thể gây rủi ro XSS khi dữ liệu chứa chuỗi không đáng tin và làm presenter phụ thuộc chi tiết DOM/CSS. View model thường nên mang **chuỗi hiển thị** và **semantic tone/key**; template hoặc UI component tự render HTML an toàn. Nếu ứng dụng cần rich text thật, phải có chính sách sanitize/escaping rõ tại boundary phù hợp.

### 7.2. Đặt tên tường minh giúp giảm việc lặp logic trong view

`amountText` nói rõ đây là chuỗi đã định dạng; `amountVnd` nói rõ dữ liệu nguyên bản của application. `isOverdue` là fact miền; `attentionText` là thông báo trình bày. `statusTone` là thuộc tính thị giác, không phải trạng thái thanh toán.

Những tên rõ ngữ nghĩa ngăn nhầm lẫn khi đội frontend muốn thay format mà đội domain không phải sửa quy tắc.

## 8. Presenter web: biến application result thành view model

Chúng ta hỗ trợ hai locale và hai múi giờ trong ví dụ. Đây là một **allowlist trình bày**; hệ thống thật có thể có danh mục rộng hơn nhưng phải xác định nguồn và fallback hợp lệ.

~~~ts
// presentation/invoice-web-presenter.ts
import type {
  GetInvoiceDetailResult,
} from "../application/get-invoice-detail-contract";
import type { InvoiceViewModel } from "./invoice-view-model";

export type UiLocale = "vi-VN" | "en-US";
export type UiTimeZone = "Asia/Ho_Chi_Minh" | "UTC";

export type InvoicePresentationOptions = Readonly<{
  locale: UiLocale;
  timeZone: UiTimeZone;
}>;

const copy = {
  "vi-VN": {
    invoice: "Hóa đơn",
    amount: "Tổng tiền",
    issued: "Ngày phát hành",
    due: "Hạn thanh toán",
    issuedStatus: "Chưa thanh toán",
    paidStatus: "Đã thanh toán",
    voidStatus: "Đã hủy",
    overdueStatus: "Quá hạn",
    overdueAttention: "Hóa đơn đã quá hạn thanh toán.",
    paidAt: "Đã thanh toán lúc",
    missingTitle: "Không tìm thấy hóa đơn",
    missingText: "Không có hóa đơn phù hợp để hiển thị.",
    invalidTitle: "Yêu cầu không hợp lệ",
    invalidText: "Hãy kiểm tra đường dẫn hóa đơn.",
  },
  "en-US": {
    invoice: "Invoice",
    amount: "Total amount",
    issued: "Issued",
    due: "Due",
    issuedStatus: "Unpaid",
    paidStatus: "Paid",
    voidStatus: "Voided",
    overdueStatus: "Overdue",
    overdueAttention: "This invoice is past its due date.",
    paidAt: "Paid at",
    missingTitle: "Invoice not found",
    missingText: "No matching invoice is available to display.",
    invalidTitle: "Invalid request",
    invalidText: "Check the invoice link and try again.",
  },
} as const;

function formatVnd(amountVnd: string, locale: UiLocale): string {
  // Hợp đồng application: chuỗi số nguyên không âm, không dấu phân tách.
  if (!/^(0|[1-9][0-9]*)$/.test(amountVnd)) {
    throw new TypeError("Application output money không hợp lệ");
  }
  // Intl.NumberFormat hỗ trợ bigint; không ép Number(amountVnd).
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(BigInt(amountVnd));
}

function dateFormatter(options: InvoicePresentationOptions) {
  return new Intl.DateTimeFormat(options.locale, {
    timeZone: options.timeZone,
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export class InvoiceWebPresenter {
  present(
    output: GetInvoiceDetailResult,
    options: InvoicePresentationOptions,
  ): InvoiceViewModel {
    // Các giá trị options phải đến từ preference/route đã kiểm tra.
    if (!Object.prototype.hasOwnProperty.call(copy, options.locale) ||
        (options.timeZone !== "Asia/Ho_Chi_Minh" &&
         options.timeZone !== "UTC")) {
      throw new TypeError("Tùy chọn trình bày không hợp lệ");
    }
    const text = copy[options.locale];

    if (!output.ok) {
      if (output.code === "NOT_FOUND") {
        return {
          kind: "error",
          heading: text.missingTitle,
          description: text.missingText,
          errorCode: output.code,
        };
      }
      return {
        kind: "error",
        heading: text.invalidTitle,
        description: text.invalidText,
        errorCode: output.code,
      };
    }

    const fmtDate = dateFormatter(options);
    const statusText = output.isOverdue
      ? text.overdueStatus
      : output.status === "PAID"
        ? text.paidStatus
        : output.status === "VOID"
          ? text.voidStatus
          : text.issuedStatus;

    const statusTone = output.isOverdue
      ? "warning" as const
      : output.status === "PAID"
        ? "success" as const
        : "neutral" as const;

    const paidDateText = output.paidAtEpochMs === null
      ? null
      : text.paidAt + ": " +
        fmtDate.format(new Date(output.paidAtEpochMs));

    return {
      kind: "ready",
      heading: text.invoice + " " + output.invoiceId,
      invoiceReference: output.invoiceId,
      amountLabel: text.amount,
      amountText: formatVnd(output.amountVnd, options.locale),
      statusText,
      statusTone,
      issuedLabel: text.issued,
      issuedDateText: fmtDate.format(new Date(output.issuedAtEpochMs)),
      dueLabel: text.due,
      dueDateText: fmtDate.format(new Date(output.dueAtEpochMs)),
      paidDateText,
      attentionText: output.isOverdue ? text.overdueAttention : null,
    };
  }
}
~~~

### 8.1. Presenter này chịu trách nhiệm gì?

- Chọn bản dịch dựa trên locale đã được kiểm tra.
- Định dạng **VND nguyên** và ngày giờ theo timezone hiển thị.
- Chuyển `status` và `isOverdue` thành nhãn, tông trạng thái và thông báo.
- Đưa kết quả thành công/thất bại vào một **view model dễ render**.
- Không gọi database, đồng hồ, SDK hoặc thay trạng thái hóa đơn.

**Tính thuần của phương thức:** cùng `output` và `options` sẽ cho cùng giá trị view model trong cùng môi trường locale/Intl đã cấu hình. Không phụ thuộc `Date.now()` hoặc hidden mutable state. Để snapshot test chuỗi ngày/tiền ổn định giữa môi trường, cần cố định locale, timezone và dữ liệu/phiên bản ICU ở mức test thích hợp.

### 8.2. Vấn đề với điều kiện status và cờ quá hạn

Presenter dùng `output.isOverdue` để chọn nhãn **“Quá hạn”** thay cho **“Chưa thanh toán”**. Nó **không tự kiểm tra** ngày đến hạn hoặc quyết định một hóa đơn `PAID` có bị quá hạn không. Ứng dụng bảo đảm sự thật nghiệp vụ. Nếu người ta thay cờ `isOverdue` bằng logic `new Date() > dueAt` trong presenter, chính sách sẽ phụ thuộc đồng hồ hiển thị và có thể lệch với use case.

Tông màu `warning` hay `success` thuộc presentation. Nếu UI dùng tone để **bật quyền thanh toán hoặc hủy**, đó là dấu hiệu sai: quyền hành động phải do một use case/authorization policy xác định và được kiểm tra lại khi thực hiện, không dựa vào CSS class hoặc nhãn.

### 8.3. Kỹ thuật định dạng không nên làm mất chính xác

`Intl.NumberFormat` có thể format `bigint` trực tiếp. Không dùng:

~~~ts
// Rủi ro mất chính xác khi tổng tiền rất lớn.
const amountText = Number(output.amountVnd).toLocaleString("vi-VN");
~~~

Khi dùng `Number(...)`, các giá trị vượt số nguyên an toàn có thể bị làm tròn trước khi format. Dữ liệu tiền tệ cần được chuẩn hóa tại boundary ứng dụng, và presenter chỉ được thay **biểu diễn nhìn thấy**, không thay bản chất số.

## 9. Kết nối HTTP controller, presenter và view

Ở mô hình **use case trả output DTO**, controller gọi interactor, đưa kết quả cho presenter rồi chuyển view model sang template. Use case không phải biết presenter cụ thể.

~~~ts
// infrastructure/http/invoice-detail-route.ts (mã minh họa)
import type {
  GetInvoiceDetailInputBoundary,
} from "../../application/get-invoice-detail-contract";
import {
  InvoiceWebPresenter,
  type UiLocale,
} from "../../presentation/invoice-web-presenter";

export function registerInvoiceDetailRoute(
  router: Router,
  useCase: GetInvoiceDetailInputBoundary,
  presenter: InvoiceWebPresenter,
): void {
  router.get(
    "/invoices/:invoiceId",
    requireAuthenticatedCustomer,
    async (req, res, next) => {
      try {
        const output = await useCase.execute({
          invoiceId: req.params.invoiceId,
          // Middleware đã xác thực session/token.
          actor: { customerId: req.auth.customerId },
        });

        const locale: UiLocale =
          req.userPreferences?.locale === "en-US"
            ? "en-US" : "vi-VN";

        const vm = presenter.present(output, {
          locale,
          timeZone: "Asia/Ho_Chi_Minh",
        });

        const httpStatus = output.ok ? 200 :
          output.code === "NOT_FOUND" ? 404 : 400;

        // Template phải escape các giá trị text theo mặc định.
        res.status(httpStatus).render("invoices/detail", { vm });
      } catch (error) {
        next(error); // Xử lý lỗi adapter/DB bất thường ở outermost.
      }
    },
  );
}
~~~

`Router`, `requireAuthenticatedCustomer`, `req.auth` và `res.render` là các thành phần giả định thuộc HTTP framework; đây là ví dụ **cách lắp ghép**. Một HTTP adapter thực tế phải xác thực và kiểm soát quyền truy cập trước hoặc trong use case; `req.auth.customerId` không được lấy từ body do client tự khai.

**Một ranh giới cần giữ rõ:** controller ánh xạ lỗi application thành **HTTP status code** (404/400). Presenter ánh xạ cùng lỗi thành **tiêu đề và mô tả cho người xem**. Hai loại ánh xạ có mục đích khác nhau và không buộc application phụ thuộc HTTP.

### 9.1. View nhận model đã sẵn sàng hiển thị

Ví dụ template kiểu Nunjucks/EJS được viết dưới dạng minh họa:

~~~html
<!-- Mã ý tưởng; template engine phải escape text động. -->
<article aria-labelledby="invoice-title">
  <h1 id="invoice-title"><!-- vm.heading (escaped) --></h1>
  <p><!-- vm.amountLabel -->: <!-- vm.amountText --></p>
  <p role="status"><!-- vm.statusText --></p>
  <p><!-- vm.issuedLabel -->: <!-- vm.issuedDateText --></p>
  <p><!-- vm.dueLabel -->: <!-- vm.dueDateText --></p>
  <!-- Nếu vm.attentionText khác null, render thông báo. -->
</article>
~~~

View quyết định thứ tự DOM và CSS, nhưng **không tự tính** tiền, timezone hay policy quá hạn. Không nối chuỗi HTML từ `vm.heading` và chèn bằng `innerHTML`; renderer phải escape dữ liệu động hoặc dùng API text node/component framework an toàn.

### 9.2. View model không phải dữ liệu để cập nhật ngược vào domain

Chuỗi `"1.250.000 ₫"` đã format **không nên** được gửi lại làm số tiền cho lệnh thanh toán. Khi user thao tác, controller tạo **input DTO mới** có giá trị/ID đã được kiểm tra; use case thanh toán phải đọc giá/điều kiện từ nguồn tin cậy và kiểm tra lại policy.

View model có thể trở nên cũ sau khi render. Đó là đặc tính bình thường của dữ liệu hiển thị, không phải bằng chứng chính sách ứng dụng đã được cam kết tại thời điểm click.

## 10. Cùng output DTO, nhiều presenter theo từng kênh

Với cùng `GetInvoiceDetailResult`, một CLI có thể trình bày bằng dòng văn bản thay vì view model web. Không cần đặt code tạo text trong use case.

~~~ts
// presentation/invoice-cli-presenter.ts
import type {
  GetInvoiceDetailResult,
} from "../application/get-invoice-detail-contract";

export class InvoiceCliPresenter {
  present(output: GetInvoiceDetailResult): string {
    if (!output.ok) {
      return output.code === "NOT_FOUND"
        ? "Invoice not found"
        : "Invalid invoice input";
    }

    // CLI dùng format máy đọc được, không lấy chuỗi HTML/CSS.
    return [
      "Invoice: " + output.invoiceId,
      "Amount (VND): " + output.amountVnd,
      "Status: " + output.status,
      "Overdue: " + (output.isOverdue ? "yes" : "no"),
      "Due (epoch ms): " + output.dueAtEpochMs,
    ].join("\n");
  }
}
~~~

CLI presenter cố ý ưu tiên **tính đọc được bởi công cụ**: giữ tiền VND nguyên dưới dạng chuỗi, hạn thời gian dạng epoch. Một CLI hướng người dùng có thể dùng `Intl.NumberFormat` và `DateTimeFormat` giống web hoặc tái sử dụng formatter presentation; lựa chọn ấy vẫn không tác động vào use case.

| Kênh | Presenter có thể tạo | Những thứ phải không đổi |
| --- | --- | --- |
| Web tiếng Việt | View model với nhãn tiếng Việt, format VND, ngày HCMC. | Quyền xem, số tiền gốc, điều kiện quá hạn. |
| Mobile tiếng Anh | View model hoặc response resource với nhãn tiếng Anh, timezone user. | Cùng output application về fact. |
| CLI/batch report | Văn bản, dòng CSV hoặc object dễ serialize. | Cùng ý nghĩa status và amount. |
| Public JSON API | Resource DTO ổn định theo API contract, có thể **không format cho người**. | Không lộ ORM/domain object, cùng ngữ nghĩa dữ liệu. |
| Unit test | Không cần presenter hoặc dùng fake presenter. | Domain/application được test độc lập. |

**Presenter không bắt buộc phải có UI đồ họa.** Bất kỳ bước chuyển kết quả ứng dụng sang hình thức để một consumer sử dụng đều có thể đóng vai trò presenter. Tuy nhiên, không nên gọi mọi serializer cơ học là một lớp Presenter cần tồn tại riêng; hãy cân nhắc lý do thay đổi.

### 10.1. Tránh chung một “siêu presenter”

Một class `UniversalPresenter` có hàng trăm nhánh `if (channel === "web")`, `if (channel === "cli")`, `if (language === "en")` và `if (format === "csv")` thường có quá nhiều lý do thay đổi.

Có thể tách các presenter theo consumer và chia sẻ các helper **thuần ở tầng presentation** như định dạng `MoneyVnd`, lựa chọn bản dịch hoặc chuẩn hóa ngày giờ. Không đưa các helper này vào domain nếu chúng chỉ phục vụ cách hiển thị.

## 11. Hai cách nối presenter hợp lệ trong Clean Architecture

Trong tài liệu và codebase thực tế, bạn có thể gặp hai biến thể cùng phù hợp với Dependency Rule nếu bố trí đúng.

### 11.1. Biến thể A — Use case trả output DTO, adapter gọi presenter

~~~text
HTTP/CLI Adapter
      |
      v
Input Boundary.execute(input)
      |
      v
GetInvoiceDetailResult
      |
      v
Web/CLI Presenter.present(output)
      |
      v
View Model / Text / API Resource
~~~

Đây là biến thể dùng trong ví dụ TypeScript ở trên. Controller phụ thuộc input boundary và một presenter cụ thể của vòng ngoài; interactor **không import presenter**. Nó đơn giản, thuận tiện với promise/async và nhiều kênh gọi.

### 11.2. Biến thể B — Use case gọi Output Boundary / Presenter interface

Trong sơ đồ Clean Architecture kinh điển, interactor có thể gọi **output boundary** do vòng trong khai báo, còn presenter ở vòng ngoài implement interface:

~~~ts
// application/get-invoice-output-boundary.ts
import type {
  GetInvoiceDetailResult,
} from "./get-invoice-detail-contract";

export interface InvoiceOutputBoundary {
  present(output: GetInvoiceDetailResult): void | Promise<void>;
}

// presentation/web-invoice-output-presenter.ts (phác thảo)
class WebInvoiceOutputPresenter implements InvoiceOutputBoundary {
  constructor(
    private readonly render: (vm: InvoiceViewModel) => void,
    private readonly mapper: InvoiceWebPresenter,
    private readonly options: InvoicePresentationOptions,
  ) {}

  present(output: GetInvoiceDetailResult): void {
    this.render(this.mapper.present(output, this.options));
  }
}
~~~

Interactor khi đó được cấu hình với `InvoiceOutputBoundary` và gọi `await outputBoundary.present(result)` khi hoàn thành. **Import của interactor vẫn hướng về interface thuộc application**, không import `WebInvoiceOutputPresenter`. Composition root khởi tạo concrete presenter rồi truyền qua boundary.

Sự khác nhau chủ yếu là **ai chủ động gọi presenter**:

| Khía cạnh | Biến thể A: return DTO | Biến thể B: output boundary |
| --- | --- | --- |
| Interactor trả dữ liệu trực tiếp? | Có. | Có thể không; gọi interface `present`. |
| Presenter được gọi bởi | Input adapter/controller. | Interactor qua output boundary. |
| Interactor import presenter cụ thể? | Không. | Không; chỉ import output interface. |
| Phù hợp | Async CRUD/query, API, web app gọn. | Kiến trúc output boundary rõ, pipeline presenter nhiều bước. |
| Rủi ro thường gặp | Controller bị chất đầy logic format nếu không tách presenter. | Presenter giữ mutable response state trong singleton; coupling vòng đời request. |

**Cả hai đều có thể sạch.** Không nên kết luận một dự án sai chỉ vì presenter không được interactor gọi trực tiếp. Điều cốt lõi là **phụ thuộc mã nguồn đúng chiều và chính sách không nằm trong lớp trình bày**.

### 11.3. Cẩn thận với presenter có trạng thái

Nếu presenter giữ:

~~~ts
class MutableInvoicePresenter {
  currentViewModel: InvoiceViewModel | null = null;
  present(output: GetInvoiceDetailResult) {
    this.currentViewModel = mapper.present(output, options);
  }
}
~~~

và được DI container tạo **singleton** cho nhiều request đồng thời, kết quả có thể bị ghi đè chéo người dùng. Cách an toàn hơn là:

- Presenter **thuần, stateless**, trả view model (ưu tiên nếu phù hợp).
- Hoặc presenter/render callback được tạo **theo request**, có vòng đời rõ ràng.
- Hoặc dùng cơ chế bất biến/response-scoped phù hợp với framework, không giữ dữ liệu cá nhân ở biến global.

Vấn đề ở đây là **lifecycle và concurrency của adapter**, không phải một invariant của hóa đơn. Đừng tạo trạng thái tùy ý trong presenter chỉ để mô phỏng một sơ đồ.

## 12. Định dạng, i18n và accessibility thuộc presentation

### 12.1. Tiền tệ và độ chính xác

Phân biệt:

- **Số tiền gốc:** `1250000` VND, có thể dùng cho phép toán miền.
- **Chuỗi máy đọc:** `"1250000"`, bảo toàn chữ số qua JSON.
- **Chuỗi cho người:** có dấu phân cách, vị trí ký hiệu và khoảng trắng phụ thuộc locale.

Trong code ví dụ, `formatVnd` dùng `Intl.NumberFormat` với `bigint` để không mất chính xác. Kết quả hiển thị có thể chứa **non-breaking space** hoặc ký tự ký hiệu tiền tệ khác nhau theo dữ liệu locale của runtime. **Không nên dùng chuỗi hiển thị như dữ liệu để tính toán hoặc làm khóa so sánh nghiệp vụ.**

### 12.2. Ngày giờ và timezone

Mốc epoch milliseconds chỉ một thời điểm tuyệt đối. Một người xem ở Việt Nam và một người ở UTC có thể thấy giờ/ngày khác nhau nhưng vẫn là **cùng thời điểm**.

~~~ts
const instant = new Date(1_800_000_000_000);
const vn = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  dateStyle: "medium",
  timeStyle: "short",
}).format(instant);

const utc = new Intl.DateTimeFormat("en-US", {
  timeZone: "UTC",
  dateStyle: "medium",
  timeStyle: "short",
}).format(instant);
~~~

Presenter cần nguồn timezone **được kiểm soát** (user preference đã kiểm tra, hợp đồng tổ chức hoặc địa phương giao dịch). Không suy ra chính sách thời hạn thanh toán từ timezone của trình duyệt nếu domain đã quy định khác.

Nếu nghiệp vụ nói **“hạn vào cuối ngày 15/12 theo giờ Việt Nam”**, hãy mô hình hóa mốc hạn trong miền trước, sau đó chuyển thành instant thích hợp. Không để từng presenter tự quyết định “cuối ngày” là `23:59:59` ở múi giờ nào.

### 12.3. Đa ngôn ngữ

Use case trả mã `"PAID"`, presenter chọn `"Đã thanh toán"` hoặc `"Paid"`. Không lưu nhãn đã dịch làm trạng thái database. Với hệ thống lớn, presenter có thể sử dụng một translation catalog thuộc presentation hoặc một localization service phù hợp; thay bản dịch không làm thay chính sách.

Các thông báo có thông số động nên dùng i18n interpolation chuẩn và escaping an toàn, tránh nối HTML từ dữ liệu người dùng. Việc pluralization có thể thuộc presentation; quy tắc tính **số lượng** trước đó vẫn thuộc domain/application.

### 12.4. Accessibility: màu không phải thông tin duy nhất

`statusTone = "warning"` giúp UI chọn trình bày nhưng **không đủ** để truyền tải “Quá hạn” cho người dùng không phân biệt được màu sắc. View cần hiển thị nhãn bằng chữ, cấu trúc heading và khi phù hợp dùng aria/role cho thông báo trạng thái.

Presenter có thể cung cấp `statusText` hoặc `accessibleStatusLabel`; view quyết định vai trò ARIA và tập trung bàn phím theo semantics. Không ép domain biết `aria-live`, CSS class hoặc icon.

## 13. Presenter không được tự tạo thêm quyết định nghiệp vụ

### 13.1. Ví dụ sai: tự xét quá hạn từ thời gian trên browser

~~~ts
// Không nên quyết định policy quá hạn ở presentation.
const overdue = Date.now() > output.dueAtEpochMs;
const statusText = overdue ? "Quá hạn" : "Chưa thanh toán";
~~~

Khi kết quả application đã có `isOverdue`, presenter phải dùng fact đó. Nếu policy thay thành chỉ quá hạn sau một ngày làm việc, app/domain cập nhật, presenter vẫn hiển thị đúng từ cùng cờ.

### 13.2. Ví dụ sai: presenter tự quyết định quyền

~~~ts
// Không an toàn nếu UI chỉ dựa vào điều kiện này để cấp quyền.
const canCancel = output.status === "ISSUED";
~~~

Quyền hủy còn có thể phụ thuộc actor, trạng thái thanh toán, thời hạn, hợp đồng và chính sách khác. Nếu view cần nút Hủy, use case nên cung cấp **khả năng hành động theo policy** hoặc một use case authorization/read model thích hợp; presenter chỉ biến kết quả thành nhãn/trạng thái nút. Và use case hủy **phải kiểm tra lại quyền lúc thực thi**, dù UI đã ẩn nút.

### 13.3. Ví dụ sai: presenter truy cập repository để bổ sung dữ liệu

~~~ts
class InvoicePresenterWithDb {
  async present(output: GetInvoiceDetailResult) {
    const customer = await db.customers.findOne(...);
    // ...
  }
}
~~~

Presenter đang phát sinh I/O và một quy trình đọc dữ liệu mới mà use case không kiểm soát. Nếu view cần tên khách hàng, cân nhắc mở rộng read use case/output contract với quyền truy cập và nguồn dữ liệu phù hợp. Adapter có thể hỗ trợ mapper hoặc localization lookup thuộc presentation nếu có lý do, nhưng **không biến presenter thành application service ngầm**.

### 13.4. Ví dụ sai: tạo chuỗi lỗi chứa thông tin hạ tầng

Không hiển thị:

~~~ts
return {
  heading: error.stack,
  description: databaseError.query + " / " + sdkError.rawResponse,
};
~~~

Thông tin SQL, token, stack trace và raw response phải được xử lý/log an toàn ở outer error handling. Presenter chỉ hiển thị thông điệp phù hợp hợp đồng ứng dụng và không tiết lộ dữ liệu riêng tư.

## 14. Kiểm thử presenter độc lập với database, HTTP và domain policy

Vì presenter lý tưởng là một phép ánh xạ thuần, có thể test nó bằng **output DTO cố định**. Test này khác với test use case/domain.

### 14.1. Test biến trạng thái thành nhãn và tone

~~~ts
// presentation/invoice-web-presenter.test.ts
import { strict as assert } from "node:assert";
import { InvoiceWebPresenter } from "./invoice-web-presenter";
import type {
  GetInvoiceDetailResult,
} from "../application/get-invoice-detail-contract";

const presenter = new InvoiceWebPresenter();
const paid: GetInvoiceDetailResult = {
  ok: true,
  invoiceId: "INV-2042",
  amountVnd: "1250000",
  currency: "VND",
  status: "PAID",
  isOverdue: false,
  issuedAtEpochMs: 1_800_000_000_000,
  dueAtEpochMs: 1_800_864_000_000,
  paidAtEpochMs: 1_800_100_000_000,
};

const vi = presenter.present(paid, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
assert.equal(vi.kind, "ready");
if (vi.kind === "ready") {
  assert.equal(vi.statusText, "Đã thanh toán");
  assert.equal(vi.statusTone, "success");
  assert.equal(vi.attentionText, null);
  assert.ok(vi.amountText.length > 0);
  assert.ok(vi.dueDateText.length > 0);
}

const en = presenter.present(paid, {
  locale: "en-US",
  timeZone: "UTC",
});
assert.equal(en.kind, "ready");
if (en.kind === "ready") {
  assert.equal(en.statusText, "Paid");
  assert.ok(en.amountText.includes("1,250,000"));
}

const overdue: GetInvoiceDetailResult = {
  ...paid, status: "ISSUED", isOverdue: true, paidAtEpochMs: null,
};
const vmOverdue = presenter.present(overdue, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
assert.equal(vmOverdue.kind, "ready");
if (vmOverdue.kind === "ready") {
  assert.equal(vmOverdue.statusText, "Quá hạn");
  assert.equal(vmOverdue.statusTone, "warning");
  assert.ok(vmOverdue.attentionText !== null);
}
~~~

Test này không tạo `Invoice` và không gọi `InvoiceReader`. Nó chỉ kiểm tra **mapping của presentation**. Chuỗi tiền/ngày có thể thay đổi khoảng trắng/ký hiệu theo dữ liệu ICU; các test cần kiểm soát runtime hoặc so sánh theo các thuộc tính có ngữ nghĩa, tránh snapshot quá nhạy với khác biệt môi trường.

### 14.2. Test lỗi không lộ dữ liệu

~~~ts
const missing = presenter.present(
  { ok: false, code: "NOT_FOUND" },
  { locale: "vi-VN", timeZone: "UTC" },
);

assert.deepEqual(missing, {
  kind: "error",
  heading: "Không tìm thấy hóa đơn",
  description: "Không có hóa đơn phù hợp để hiển thị.",
  errorCode: "NOT_FOUND",
});
~~~

Không cần chuyển nội dung database exception vào presenter. Với trường hợp exception hạ tầng, HTTP error handler có thể trả trang lỗi chung; điều đó **không phải** kết quả `NOT_FOUND` của use case.

### 14.3. Test policy quá hạn thuộc domain, không thuộc presenter

~~~ts
// domain/invoice.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Invoice } from "./invoice";

const invoice = Invoice.restore({
  id: "INV-2042",
  customerId: "C-1",
  amountVnd: 1_250_000n,
  status: "ISSUED",
  issuedAtEpochMs: 1_000,
  dueAtEpochMs: 10_000,
  paidAtEpochMs: null,
});

assert.equal(invoice.isOverdueAt(9_999), false);
assert.equal(invoice.isOverdueAt(10_000), false);
assert.equal(invoice.isOverdueAt(10_001), true);
~~~

Nếu policy thay đổi, test này thay; test presenter “cờ true hiển thị warning” vẫn giữ nguyên. Đó là bằng chứng của **phân chia lý do thay đổi**.

### 14.4. Unit test use case bằng fake port

~~~ts
// application/get-invoice-detail.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Invoice } from "../domain/invoice";
import { GetInvoiceDetail } from "./get-invoice-detail";

let reads = 0;
const reader = {
  async findById() {
    reads += 1;
    return Invoice.restore({
      id: "INV-2042",
      customerId: "C-1",
      amountVnd: 1_250_000n,
      status: "ISSUED",
      issuedAtEpochMs: 1_000,
      dueAtEpochMs: 10_000,
      paidAtEpochMs: null,
    });
  },
};

const useCase = new GetInvoiceDetail(
  reader, { nowEpochMs: () => 10_001 },
);

const result = await useCase.execute({
  invoiceId: "INV-2042",
  actor: { customerId: "C-1" },
});
assert.equal(result.ok, true);
if (result.ok) {
  assert.equal(result.amountVnd, "1250000");
  assert.equal(result.isOverdue, true);
  assert.equal(result.status, "ISSUED");
}

const other = await useCase.execute({
  invoiceId: "INV-2042",
  actor: { customerId: "C-2" },
});
assert.deepEqual(other, { ok: false, code: "NOT_FOUND" });
assert.equal(reads, 2);
~~~

Fake chứng minh use case kiểm tra quyền và áp dụng domain policy với `Clock`; nó không chứng minh SQL reader khôi phục đúng dữ liệu hay HTTP route bảo vệ session. Những phần đó cần **adapter/integration test** riêng.

## 15. Ma trận kiểm thử theo ranh giới

| Yêu cầu | Chủ sở hữu | Kiểm thử thích hợp |
| --- | --- | --- |
| Hóa đơn `ISSUED` sau hạn được xem là quá hạn. | Domain `Invoice`. | Unit test các mốc `due-1`, `due`, `due+1`. |
| Actor chỉ thấy hóa đơn của mình. | Application/use case. | Fake reader, test kết quả không tồn tại và không có quyền. |
| Tổng tiền xuất ra không mất chữ số. | Domain/application output contract. | Test `bigint` lớn và DTO `amountVnd` dạng chuỗi. |
| `isOverdue=true` hiển thị “Quá hạn”. | Presenter. | Unit test mapping độc lập. |
| Nhãn tiếng Việt/Anh thay đổi theo locale. | Presenter/i18n. | Unit test hai locale và fallback có kiểm soát. |
| Ngày đúng timezone, không lẫn seconds/ms. | Port/adapter + presenter. | Contract test nguồn epoch, presenter date-format test. |
| VND nguyên được format đúng đơn vị. | Presenter. | Test `Intl.NumberFormat` với số lớn, không ép number. |
| Lỗi `NOT_FOUND` hiển thị thông báo trung tính. | Presenter. | Unit test error view model. |
| Lỗi application được map thành HTTP status. | HTTP adapter. | Controller test với fake input boundary. |
| Trang không chèn dữ liệu động thành raw HTML. | View/template. | Component/template security test. |
| Không lộ database/SDK exception cho khách. | Error handler/adapter. | HTTP integration test lỗi hạ tầng. |
| Presenter stateless không lẫn dữ liệu giữa request. | Presenter và DI lifecycle. | Concurrent request/adapter test nếu có mutable state. |
| Domain/application không import presentation/framework. | Architecture boundary. | Static dependency rule/lint. |

### 15.1. Test adapter bằng fake input boundary

Giả sử HTTP controller nhận một fake `GetInvoiceDetailInputBoundary` luôn trả:

~~~ts
const fakeBoundary: GetInvoiceDetailInputBoundary = {
  async execute(input) {
    assert.equal(input.invoiceId, "INV-2042");
    assert.equal(input.actor.customerId, "C-1");
    return { ok: false, code: "NOT_FOUND" };
  },
};
~~~

Controller test xác minh ID, actor xác thực, `404` và template nhận `kind="error"`. Không cần lặp lại test điều kiện quá hạn ở HTTP route. Nếu dùng mô hình classic output boundary, có thể thay presenter bằng fake để xác nhận interactor gọi `present` đúng kết quả.

### 15.2. Snapshot test có ích nhưng cần giới hạn

Snapshot của view model giúp phát hiện thay đổi ngoài ý muốn về nhãn và thứ tự trường. Nhưng định dạng `Intl` có thể khác theo locale data hoặc phiên bản runtime. Hãy:

- Cố định locale và timezone trong test.
- Dùng một runtime/ICU nhất quán cho snapshot quan trọng.
- Kiểm tra thuộc tính ngữ nghĩa (`statusTone`, `errorCode`, không mất tiền) độc lập với snapshot.
- Giữ test policy ở domain, không buộc snapshot thay khi logic không đổi.

## 16. Những sai lầm thường gặp khi thiết kế presenter

### 16.1. Use case trả HTML hoặc CSS

~~~ts
class GetInvoiceDetail {
  execute() {
    return "<div class='warning'>Quá hạn</div>";
  }
}
~~~

Use case đã bị ràng buộc vào UI và không dễ dùng lại cho CLI/JSON API. Trả output DTO có mã trạng thái và fact nghiệp vụ; presenter tạo view model, view render markup.

### 16.2. Presenter quyết định chính sách quá hạn

`Date.now() > dueAt` trong presenter có thể khác nguồn clock của application và lệch quy tắc khi có ngày làm việc/grace period. Chỉ hiển thị `isOverdue` hoặc trạng thái miền đã được quyết định.

### 16.3. View tự đọc entity, repository hoặc SDK response

View phải hiểu ORM schema, lazy loading và logic miền, khó thay database hoặc giao diện. Hãy đưa dữ liệu cần thiết qua output DTO và presenter; không truyền đối tượng công nghệ ngoài nguyên trạng.

### 16.4. Presenter lẫn trách nhiệm controller

Presenter được yêu cầu tự nhận `req`, tự xác thực session, đọc `res` và gọi SQL để biết phải trình bày gì. Nó đã trở thành một lớp điều phối khác, khó test và có nhiều lý do thay đổi. Giữ HTTP request/response management ở input/output adapter thích hợp.

### 16.5. Presenter giữ cache toàn cục chứa view model của người dùng

Một singleton presenter có trường `lastResult` hoặc `currentCustomerView` có thể gây lộ thông tin giữa request đồng thời. Dùng phép biến đổi stateless hoặc request-scoped state; cache có phân quyền, key, TTL và chính sách bảo mật nếu thực sự cần.

### 16.6. Map lỗi ứng dụng thành HTTP 200 theo mặc định

Một presenter có thể tạo view model lỗi đẹp, nhưng HTTP adapter vẫn cần trả status phù hợp. `NOT_FOUND` là lỗi ứng dụng có ý nghĩa; render trang lỗi 200 cho mọi trường hợp có thể làm sai cache, monitoring và hành vi client. **Trình bày thông báo** và **chọn HTTP status** là hai quyết định có thể phối hợp nhưng không đánh đồng.

### 16.7. Sử dụng chuỗi đã format để tính tiền

`"1.250.000 ₫"` hoặc `"$1,250.00"` là dữ liệu **trình bày**. Dùng nó trong phép toán miền hoặc round-trip parse tùy locale rất dễ sai. Giữ tiền VND nguyên/Value Object, tạo chuỗi mới khi hiển thị.

### 16.8. Lộ thông tin nhạy cảm qua view model

Trả nguyên `InvoiceSnapshot`, `customerEmail`, `internalNotes` và `paymentToken` rồi nói frontend “chỉ đừng hiển thị” không bảo vệ dữ liệu: chúng vẫn nằm trong response, devtools và log. Use case/output contract chỉ công bố dữ liệu được phép; presenter không nên chấp nhận hoặc chuyển dữ liệu không cần thiết.

### 16.9. Presenter có quá nhiều nhánh theo giao diện

Một presenter lớn quản lý web, email, PDF, CLI và mọi locale sẽ có nhiều lý do thay đổi. Chia theo consumer và giữ helper formatting thuần tại presentation; không nhân bản business policy trong mỗi presenter.

### 16.10. Áp đặt một Presenter class cho mọi endpoint

Nếu một endpoint chỉ trả một mã tình trạng máy đọc và không có khác biệt về trình bày, một mapping đơn giản ở HTTP adapter có thể đủ. Đừng tạo `FooPresenter` chỉ chuyển `{ id }` thành `{ id }` mà không cung cấp hợp đồng mới hoặc khả năng thay đổi độc lập.

## 17. Từng bước refactor một use case đang tự format UI

Giả sử một `GetInvoice` hiện tại:

~~~ts
// Mã cũ: chính sách và trình bày trộn lẫn.
async function getInvoiceForPage(id: string) {
  const invoice = await db.invoice.findUnique({ where: { id } });
  return {
    amount: Number(invoice.amount_vnd).toLocaleString("vi-VN") + " ₫",
    status: Date.now() > invoice.due_at ? "Quá hạn" : "Chưa thanh toán",
  };
}
~~~

Các bước refactor có thể kiểm soát:

1. **Ghi lại mục tiêu ứng dụng:** xem chi tiết hóa đơn, ai được xem, dữ liệu nào được công bố.
2. **Liệt kê quy tắc và định dạng đang trộn:** quyền, quá hạn, số tiền VND, nhãn ngôn ngữ và timezone.
3. **Đưa điều kiện nghiệp vụ vào domain:** `Invoice.isOverdueAt(clock)`, kiểm tra status và invariant liên quan.
4. **Định nghĩa input/output DTO trung lập:** tiền chuỗi số nguyên, trạng thái có mã, thời điểm epoch, mã lỗi ứng dụng.
5. **Đưa I/O ra output port:** `InvoiceReader` và `Clock`, SQL adapter mapping dữ liệu đúng đơn vị/độ chính xác.
6. **Viết interactor độc lập framework:** kiểm tra actor, đọc hóa đơn, tính fact miền và trả result.
7. **Định nghĩa view model theo nhu cầu UI:** nhãn, tiền/ngày đã format, semantic tone và message.
8. **Viết presenter thuần:** dùng `Intl`/localization, không tự đọc clock hay database.
9. **Thu gọn controller:** parse URL, lấy verified actor, gọi input boundary, presenter và render.
10. **Tách test theo owner:** domain/clock boundary, use case/fake reader, presenter/locale, HTTP/template.
11. **Kiểm tra bảo mật và concurrency:** output không chứa trường nhạy cảm; presenter không giữ state cross-request.
12. **Xóa đường format cũ:** tránh một trang dùng nhãn từ use case, trang khác từ presenter.

**Refactor** nên giữ nguyên chính sách và các cam kết đã thỏa thuận. Nếu đồng thời đổi định nghĩa “quá hạn” hay đơn vị tiền, hãy tách đó thành thay đổi nghiệp vụ riêng với test/migration phù hợp.

## 18. Bài tập thực hành

### Bài tập A — Phân loại trách nhiệm

Hệ thống có các công việc: xác minh quyền xem hóa đơn, tính `isOverdue`, format VND, ánh xạ `NOT_FOUND` sang HTTP 404, chọn chữ “Quá hạn” và render nút thanh toán.

**Yêu cầu:** phân loại vào domain, use case, presenter, controller và view.

**Gợi ý:** Domain tính quá hạn; use case kiểm tra quyền; presenter format tiền/chọn nhãn; HTTP adapter chọn 404; view render nút theo capability đã được application cung cấp và vẫn cần xác minh lại khi người dùng thực hiện thao tác.

### Bài tập B — Hai locale, một policy

Web dùng tiếng Việt/múi giờ HCMC, CLI dùng tiếng Anh/UTC. Hai màn hình phải hiển thị cùng số tiền và cùng kết quả nghiệp vụ.

**Yêu cầu:** xác định các trường giữ nguyên trong output DTO và các trường khác nhau trong view model.

**Gợi ý:** `amountVnd`, `status`, `isOverdue`, epoch times không đổi; `amountText`, `dueDateText`, `statusText`, `attentionText` có thể thay đổi theo locale/timezone. Không tạo use case riêng chỉ để đổi ngôn ngữ.

### Bài tập C — Chính xác tiền lớn

Hóa đơn có `amountVnd = "9007199254740993"`, vượt số nguyên an toàn của JavaScript.

**Yêu cầu:** giải thích vì sao `Number(amountVnd).toLocaleString()` có rủi ro và đề xuất cách format.

**Gợi ý:** Chuyển sang `number` có thể mất chữ số. Giữ chuỗi số nguyên, parse bằng `BigInt` sau khi kiểm tra định dạng, dùng `Intl.NumberFormat(locale, { currency:"VND", style:"currency" }).format(bigint)` hoặc formatter decimal phù hợp. Không dùng giá trị đã format để thanh toán.

### Bài tập D — Một màn hình tự tính quá hạn

Màn hình A dùng `isOverdue` từ use case; màn hình B tự tính `Date.now() >= dueAtEpochMs`.

**Yêu cầu:** chỉ ra hai nguồn sai lệch có thể xảy ra.

**Gợi ý:** Quy ước `>` khác `>=` tại đúng thời điểm hạn; clock của browser khác clock đáng tin cậy. Nếu domain thêm grace period hoặc ngày làm việc, màn hình B càng sai. Cả hai nên dùng cùng business fact do domain/application cung cấp.

### Bài tập E — Presenter và HTTP 404

Presenter trả view model `{ kind: "error", heading: "Không tìm thấy hóa đơn" }`. Controller luôn trả `200` vì template đã render thành công.

**Yêu cầu:** phân biệt hai loại kết quả và đề xuất mapping đúng.

**Gợi ý:** Render template thành công về mặt kỹ thuật không thay kết quả use case. Controller ánh xạ `NOT_FOUND` thành HTTP 404, presenter cung cấp nội dung dễ hiểu. Không để thông báo văn bản quyết định status.

### Bài tập F — Presenter singleton bị lẫn request

Presenter có thuộc tính `currentViewModel` dùng chung; request của khách A và B đến đồng thời. A nhận nhầm view model của B.

**Yêu cầu:** nêu nguyên nhân và hai cách khắc phục.

**Gợi ý:** Mutable request-specific state ở singleton gây race/cross-user leakage. Dùng phương thức thuần `present(output, options): ViewModel`, hoặc scope presenter theo request với lifecycle rõ. Không cache thông tin riêng tư toàn cục mà không có phân tách.

### Bài tập G — Khi nào không cần presenter riêng?

Một API nội bộ chỉ trả `{ healthy: true }` và không có yêu cầu hiển thị. Nhóm đề xuất thêm `HealthCheckPresenter` chỉ trả lại đúng object input.

**Yêu cầu:** đánh giá lợi ích của lớp này.

**Gợi ý:** Có thể không cần. Mapping rất đơn giản trong adapter là đủ nếu không có boundary trình bày đáng kể. Clean Architecture không đánh giá qua số lượng lớp.

### Bài tập H — Xây view model có khả năng truy cập

Thiết kế hiển thị `isOverdue = true` bằng một chấm màu đỏ, không có nhãn.

**Yêu cầu:** sửa view model và trách nhiệm của view để hỗ trợ người dùng không phân biệt màu.

**Gợi ý:** Presenter cấp `statusText="Quá hạn"`, `statusTone="warning"` và thông báo có nghĩa; view render text, heading/role/aria khi phù hợp. Domain không cần biết màu sắc hay thuộc tính ARIA.

## 19. Checklist review presenter

- [ ] Presenter nhận **kết quả application có hợp đồng**, không nhận ORM proxy hoặc HTTP request.
- [ ] Domain/use case không import presenter concrete, React/Vue, HTML, CSS hay formatter UI.
- [ ] Output DTO phân biệt **business fact** và **presentation text**.
- [ ] Quy tắc quyền, tiền, trạng thái và quá hạn được quyết định ở domain/application.
- [ ] Presenter chỉ chọn nhãn, định dạng, cấu trúc view model và semantic visual cues.
- [ ] Tiền có đơn vị và precision rõ; định dạng không ép `bigint` lớn sang `number`.
- [ ] Thời gian có đơn vị rõ (epoch ms) và timezone được chọn/kiểm tra.
- [ ] Locale và bản dịch được quản lý tại presentation, không lưu nhãn làm trạng thái database.
- [ ] HTTP status/headers và authentication thuộc input/output adapter thích hợp.
- [ ] View model không chứa entity sống, raw SDK response hoặc thông tin nhạy cảm thừa.
- [ ] View render chuỗi bằng escaping an toàn, không dùng raw HTML tùy tiện.
- [ ] Trạng thái không chỉ truyền bằng màu; có nhãn và thông tin accessible.
- [ ] Presenter thuần/stateless hoặc có vòng đời request-scoped, không lẫn dữ liệu giữa người dùng.
- [ ] Có test mapping trạng thái, lỗi, locale, timezone, số tiền lớn và dữ liệu null.
- [ ] Domain test policy độc lập; use case test dùng fake port; presenter test không cần DB/server.
- [ ] Hai biến thể gọi presenter (return DTO hoặc output boundary) đều giữ Dependency Rule.
- [ ] Có thể thêm một kênh hiển thị mà không sửa quy tắc miền cốt lõi.
- [ ] Không tạo presenter vô nghĩa cho những chuyển đổi hoàn toàn cơ học không có lý do thay đổi riêng.

## Kết luận

**Presenter biến kết quả ứng dụng thành dữ liệu sẵn sàng hiển thị**: đặt nhãn, định dạng tiền và thời gian, chọn thông báo, tạo view model phù hợp kênh web, CLI hay mobile. Nó tạo **ranh giới thay đổi** giữa chính sách và cách con người nhìn thấy kết quả.

Trong Clean Architecture, **entity/domain** quyết định hóa đơn có quá hạn hay không, **use case** kiểm soát quyền truy cập và tạo output DTO trung lập, **presenter** chuyển các fact thành view model, **controller/view** thực hiện giao thức và render, còn **composition root** lắp ghép phần cụ thể. Với **Dependency Rule**, UI có thể đổi ngôn ngữ, framework và định dạng mà không buộc thay phép toán hay chính sách nghiệp vụ.

Điều quan trọng không phải luôn có một class tên `Presenter`, mà là **dữ liệu miền không biến thành HTML, quyết định nghiệp vụ không trôi vào UI, và mỗi lớp phụ thuộc đúng hướng**. Khi làm rõ ba ranh giới **application output → presenter → view**, hệ thống vừa dễ kiểm thử vừa dễ thay đổi cách trình bày mà vẫn bảo toàn kết quả nghiệp vụ.
