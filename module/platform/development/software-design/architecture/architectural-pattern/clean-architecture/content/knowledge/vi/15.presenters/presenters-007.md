# Tránh lưu trạng thái phản hồi dùng chung gây rò rỉ dữ liệu giữa các yêu cầu

Một nhân viên mở trang phiếu lương tháng của mình. Cùng lúc, một nhân viên khác mở phiếu lương của họ trên cùng máy chủ. Mỗi người đều đã đăng nhập đúng tài khoản, input adapter đã xác thực và use case đã kiểm tra quyền xem dữ liệu. Tuy nhiên, cả hai request cùng dùng một **presenter singleton** lưu kết quả vào thuộc tính `currentViewModel`. Chỉ cần một thao tác bất đồng bộ xen vào giữa bước `present()` và `render()`, request A có thể nhận **view model của request B** — gồm số tiền lương, mã nhân viên hoặc thông tin riêng tư.

Đây là lỗi **rò rỉ dữ liệu giữa các yêu cầu (cross-request data leakage)**. Nó không nhất thiết do thiếu xác thực, SQL injection hay một framework cụ thể. Nguyên nhân có thể là **trạng thái phản hồi riêng tư bị đặt trong đối tượng có vòng đời rộng hơn request**, hoặc một tham chiếu mutable được tái sử dụng giữa các lần gọi.

Trong **Clean Architecture**, presenter thuộc vòng **Interface Adapters** và làm công việc biến **application output DTO** thành **view model**. Nó không nên lưu “kết quả gần nhất” trong một nơi dùng chung, không tự quyết định quyền truy cập và không giữ tham chiếu tới `Request`, `Response` hay entity/ORM proxy. Entity và use case giữ chính sách; input/output boundary mô tả hợp đồng; adapter chuyển đổi giao thức và dữ liệu; composition root lắp ghép vòng đời dependency. **Dependency Rule** giúp thay công nghệ giao diện mà không đưa chi tiết trình bày vào lõi, còn thiết kế không chia sẻ mutable state giúp kết quả **đúng người, đúng request và đúng tenant**.

Bài này thuộc chương **Presenter** của module Clean Architecture. Sau khi học, bạn có thể:

- Nhận diện presenter singleton, static field, biến module, cache và response object bị chia sẻ sai phạm vi.
- Giải thích vì sao **JavaScript chạy một luồng** vẫn có race condition logic khi `await` cho phép các request xen kẽ.
- Phân biệt **authorization trong use case** với **cách ly dữ liệu trong presentation**, tránh phụ thuộc hoàn toàn vào một trong hai.
- Thiết kế presenter **stateless**: nhận result và context trình bày, trả về **view model mới**, không giữ trạng thái riêng request.
- Dùng **request scope** đúng cách khi framework hoặc output boundary yêu cầu presenter có trạng thái.
- Tránh rò rỉ qua async render, SSR, streaming, locale, logger, cache, đối tượng mutable và tác vụ nền.
- Viết test concurrency có lịch thực thi **quyết định được**, test kiểm tra không lộ dữ liệu, test boundary và test dependency graph.
- Refactor code đang dùng `present()` + `getViewModel()` sang hợp đồng an toàn mà không đổi chính sách nghiệp vụ.

## 1. Bản chất của lỗi: dữ liệu cá nhân và vòng đời đối tượng không khớp

Một hệ thống nhiều người dùng thường có ít nhất ba loại dữ liệu:

| Loại | Ví dụ | Vòng đời được phép |
| --- | --- | --- |
| **Cấu hình dùng chung** | Bảng nhãn đa ngôn ngữ bất biến, formatter không giữ request, mã trạng thái hỗ trợ. | Có thể dùng chung toàn ứng dụng nếu an toàn. |
| **Dữ liệu nghiệp vụ của một request** | Phiếu lương, tên nhân viên, số tiền, quyền actor, tenant ID, kết quả đọc database. | Chỉ request/operation được phép truy cập. |
| **Dữ liệu hiển thị của một request** | View model của phiếu lương, thông báo lỗi, chuỗi tiền đã format, timezone người xem. | Chỉ thuộc luồng render của request tương ứng. |

Rò rỉ xuất hiện khi dữ liệu loại hai hoặc ba bị giữ trong đối tượng thuộc loại một, chẳng hạn presenter singleton:

~~~ts
// Sai: kết quả từng người dùng bị đưa vào trường của singleton.
class UnsafePayslipPresenter {
  private lastViewModel: PayslipViewModel | null = null;

  present(output: GetPayslipResult): void {
    this.lastViewModel = mapToViewModel(output);
  }

  viewModel(): PayslipViewModel | null {
    return this.lastViewModel;
  }
}

// bootstrap khởi tạo một lần:
const sharedPresenter = new UnsafePayslipPresenter();
~~~

Mỗi request gọi `sharedPresenter.present(output)`, rồi lấy `viewModel()`. Hai hành động trông như một cặp, nhưng **không phải thao tác nguyên tử**. Nếu request B gọi `present()` trong lúc A đang đợi thao tác khác, B ghi đè thuộc tính, và A có thể nhận nhầm kết quả của B.

### 1.1. Hậu quả vượt xa lỗi hiển thị

Một phản hồi nhầm chủ sở hữu có thể chứa lương, hóa đơn, lịch sử giao dịch, hồ sơ khách hàng, trạng thái đơn hoặc dữ liệu khác thuộc quyền riêng tư. Đây là **sự cố bảo mật và cách ly tenant**, không chỉ lỗi mỹ thuật.

Tác động còn có thể xuất hiện khi:

- Response A chứa thông báo thành công của B, khiến người dùng tin thao tác của mình đã thành công.
- Trang A hiển thị mã hóa đơn hoặc đường dẫn thao tác của B, từ đó dẫn tới lỗi truy cập tiếp theo.
- SSR ghi nhầm HTML của B vào cache và phân phối lại cho nhiều người.
- Log hoặc metrics chứa email, số tài khoản, token hay view model của request khác.
- Một tác vụ nền dùng presenter chung với HTTP trả thông tin của tác vụ trước.

**Không nên kết luận “use case đã xác thực rồi nên presenter không thể rò rỉ”.** Một output DTO đã qua authorization vẫn có thể bị giao cho sai request sau khi use case trả về.

### 1.2. Tránh hai kết luận cực đoan

Không phải **mọi singleton** đều nguy hiểm: singleton giữ bảng dịch bất biến, một hàm format thuần hoặc client kết nối thread-safe có thể hoàn toàn phù hợp. Điều nguy hiểm là **mutable state gắn với người dùng/request** bị đặt trong shared lifetime.

Ngược lại, tạo một presenter mới cho mỗi request **không tự động an toàn** nếu presenter ghi vào biến module, static field, cache không phân quyền hoặc trả về một object mutable dùng lại cho mọi lần render.

## 2. Lỗi xuất hiện như thế nào khi các thao tác bất đồng bộ xen kẽ?

Xét controller sử dụng presenter chung:

~~~ts
// Mã giả: không dùng làm endpoint thực tế.
async function handlePayslipRequest(
  request: VerifiedRequest,
  response: HttpResponse,
): Promise<void> {
  const output = await getPayslip.execute({
    payslipId: request.params.id,
    actor: request.verifiedActor,
  });

  sharedPresenter.present(output);
  await loadPublicTemplateAssets(); // Nhường quyền cho request khác.
  response.json(sharedPresenter.viewModel());
}
~~~

Các bước có thể xen nhau:

| Thời điểm | Request A (nhân viên A) | Request B (nhân viên B) | `sharedPresenter.lastViewModel` |
| --- | --- | --- | --- |
| t1 | Use case trả lương của A. | — | `null` |
| t2 | Gọi `present(A)`. | — | **A** |
| t3 | `await loadPublicTemplateAssets()`. | — | A |
| t4 | — | Use case trả lương B. | A |
| t5 | — | Gọi `present(B)`. | **B** |
| t6 | Tiếp tục và gọi `viewModel()`. | — | **B** |
| t7 | Response A gửi dữ liệu B. | Response B có thể vẫn đúng. | B |

Không cần hai thread truy cập đồng thời một ô nhớ. Chỉ cần thứ tự **ghi A → ghi B → đọc của A** là đủ. Node.js và các event loop khác cho phép các đoạn xử lý request xen kẽ quanh `await`, callback hoặc các pha render.

### 2.1. Mã tái hiện có kiểm soát

~~~ts
import { strict as assert } from "node:assert";

type Preview = Readonly<{ ownerId: string; netVnd: string }>;

class UnsafePresenter {
  private current: Preview | null = null;

  present(input: Preview): void {
    this.current = input;
  }

  getViewModel(): Preview {
    if (this.current === null) throw new Error("Chưa present");
    return this.current;
  }
}

const presenter = new UnsafePresenter();
let releaseA!: () => void;
const holdA = new Promise<void>((resolve) => {
  releaseA = resolve;
});

const requestA = async (): Promise<Preview> => {
  presenter.present({ ownerId: "A", netVnd: "20000000" });
  await holdA;
  return presenter.getViewModel();
};

const requestB = async (): Promise<Preview> => {
  presenter.present({ ownerId: "B", netVnd: "35000000" });
  return presenter.getViewModel();
};

const pendingA = requestA(); // Đã ghi A, đang chờ.
const resultB = await requestB(); // Ghi B vào cùng field.
releaseA(); // A tiếp tục sau B.
const resultA = await pendingA;

assert.equal(resultB.ownerId, "B");
assert.equal(resultA.ownerId, "B"); // LỘ DỮ LIỆU: A nhận B.
~~~

Ví dụ sử dụng một *deferred promise* để điều khiển chính xác thứ tự, không dùng `sleep(10)` hoặc hi vọng “test chạy đủ nhanh”. Kết quả `A nhận B` không chứng minh mọi request production đều lộ; nó chứng minh **một lịch hợp lệ có thể gây lộ**.

### 2.2. Trường mutable không phải nguồn duy nhất

Những cấu trúc tương tự cũng có vấn đề:

~~~ts
// Mọi request dùng chung một object kết quả.
const sharedResponse = { ownerId: "", amountText: "" };

function present(output: { ownerId: string; amountText: string }) {
  sharedResponse.ownerId = output.ownerId;
  sharedResponse.amountText = output.amountText;
  return sharedResponse; // Cùng một reference.
}
~~~

Ngay cả khi `present(A)` trả về trước khi `present(B)` chạy, nếu A giữ **tham chiếu** tới `sharedResponse` và chỉ serialize sau, nó có thể serialize dữ liệu đã bị B sửa. Không có `await` trong presenter **không đủ** nếu object trả về bị chia sẻ mutable.

## 3. Ranh giới Clean Architecture không tự loại bỏ rủi ro lifetime

Đặt interface ở đúng tầng là cần thiết, nhưng chưa đủ để bảo đảm cách ly request.

~~~mermaid
flowchart TB
  subgraph OUT["Vòng ngoài: interface adapters / infrastructure"]
    HTTP["HTTP Controller"]
    PRES["Payslip Presenter"]
    VIEW["View / JSON"]
    SQL["SQL Payslip Reader"]
    ROOT["Composition Root"]
  end
  subgraph APP["Application"]
    IB["GetPayslipInputBoundary"]
    UC["GetPayslip Interactor"]
    PORT["PayslipReader Port"]
    OUTPUT["GetPayslipResult DTO"]
  end
  subgraph DOMAIN["Domain"]
    PAY["Payslip + Money Rules"]
  end

  HTTP --> IB
  UC -. "implements" .-> IB
  UC --> PAY
  UC --> PORT
  UC --> OUTPUT
  SQL -. "implements" .-> PORT
  PRES --> OUTPUT
  HTTP --> PRES
  PRES --> VIEW
  ROOT --> HTTP
  ROOT --> UC
  ROOT --> SQL
  ROOT --> PRES
~~~

Đây là **đồ thị phụ thuộc/hiện thực** rút gọn cho cách use case trả output DTO. Use case **không import** presenter concrete; presenter thuộc vòng ngoài phụ thuộc kiểu output DTO phía trong. Composition root có thể biết cả hai để lắp ghép. Trong runtime, controller gọi use case rồi gọi presenter.

**Vấn đề an toàn không nằm ở mũi tên giữa use case và presenter**, mà ở **phạm vi sở hữu dữ liệu**:

- `GetPayslipResult` chỉ được sử dụng trong luồng trả lời request đã được cấp quyền.
- Presenter không giữ `GetPayslipResult` hoặc `PayslipViewModel` trong singleton state.
- View model của mỗi lần gọi phải là giá trị **mới và độc lập**, hoặc dữ liệu chia sẻ phải bất biến và không có thông tin riêng.
- Controller chỉ gửi view model được tạo từ **output của chính request đó**.

### 3.1. Tách ba trách nhiệm

| Thành phần | Trách nhiệm bảo mật/chính sách | Không nên làm |
| --- | --- | --- |
| **Input/auth adapter** | Xác thực token/session, tạo actor/tenant đáng tin. | Tin `employeeId` do client tự khai là danh tính. |
| **Use case/domain** | Kiểm tra actor có quyền xem phiếu lương và tính đúng số tiền. | Trả dữ liệu của tenant khác, dựa vào CSS để hạn chế quyền. |
| **Presenter** | Biến đúng output thành view model của **cùng lời gọi**. | Đọc `lastResponse`, giữ dữ liệu riêng trong biến toàn cục. |
| **View/HTTP adapter** | Serialize/render đúng model, headers/cache an toàn. | Dùng view model của request khác hoặc raw HTML không escape. |

Nếu use case không kiểm tra quyền, presenter stateless vẫn có thể hiển thị thông tin không được phép. Nếu use case kiểm tra đúng nhưng presenter chia sẻ state, dữ liệu vẫn có thể đến sai người. **Hai lớp bảo vệ giải quyết hai vấn đề khác nhau**.

## 4. Hợp đồng dữ liệu: input, output và view model không được đồng nhất

Trong ví dụ, một người chỉ được xem phiếu lương của chính mình trong một tenant. Input có thể gồm:

~~~ts
// application/get-payslip-contract.ts
export type VerifiedActor = Readonly<{
  tenantId: string;
  employeeId: string;
}>;

export type GetPayslipInput = Readonly<{
  payslipId: string;
  actor: VerifiedActor;
}>;

export type GetPayslipResult =
  | Readonly<{
      ok: true;
      payslipId: string;
      period: string;          // YYYY-MM
      status: "PAID" | "PENDING";
      grossVnd: string;        // VND nguyên, không âm.
      deductionVnd: string;    // VND nguyên, không âm.
      netVnd: string;          // VND nguyên, không âm.
      paidAtEpochMs: number | null;
    }>
  | Readonly<{
      ok: false;
      code: "INVALID_INPUT" | "NOT_FOUND";
    }>;

export interface GetPayslipInputBoundary {
  execute(input: GetPayslipInput): Promise<GetPayslipResult>;
}
~~~

Output DTO có những sự thật thuộc ứng dụng như số tiền VND, kỳ lương, trạng thái, thời điểm thanh toán. Nó **chưa** chọn nhãn theo ngôn ngữ, biểu tượng, màu sắc hay cấu trúc HTML. Đặc biệt, nó không được chứa:

- `Request`/`Response` của HTTP framework hoặc metadata session/cookie.
- ORM proxy chứa cả bảng nhân sự và quan hệ ngân hàng.
- SDK response chưa được kiểm tra hoặc access token.
- View model của request trước, biến global hoặc reference tới mutable presenter.

View model của kênh web có thể là:

~~~ts
// presentation/payslip-view-model.ts
export type PayslipViewModel =
  | Readonly<{
      kind: "ready";
      reference: string;
      title: string;
      periodText: string;
      grossText: string;
      deductionsText: string;
      netText: string;
      statusText: string;
      statusTone: "neutral" | "success";
      paymentDateText: string | null;
    }>
  | Readonly<{
      kind: "error";
      title: string;
      message: string;
      errorCode: "INVALID_INPUT" | "NOT_FOUND";
    }>;
~~~

Những chuỗi đã định dạng chỉ được tạo cho **kênh trình bày**. Không dùng `netText` làm dữ liệu thanh toán, không dùng `statusTone` làm điều kiện cấp quyền, và không thêm thông tin cá nhân không cần thiết “để frontend tiện dùng”.

### 4.1. Nhãn và ngôn ngữ có thể dùng chung, kết quả riêng thì không

Một bảng text bất biến như:

~~~ts
const labels = Object.freeze({
  "vi-VN": Object.freeze({
    payslip: "Phiếu lương",
    paid: "Đã thanh toán",
    pending: "Chờ thanh toán",
  }),
  "en-US": Object.freeze({
    payslip: "Payslip",
    paid: "Paid",
    pending: "Pending",
  }),
});
~~~

có thể được chia sẻ an toàn vì **không chứa thông tin theo người dùng** và không bị sửa qua request. Nhưng không nên lưu `currentLocale = "vi-VN"` vào một singleton rồi để các request ghi đè. Locale của người A và B là **context riêng của từng lời gọi**, dù danh mục nhãn được dùng chung.

## 5. Domain: bảo vệ dữ liệu tiền và bất biến phiếu lương

Trước khi nghĩ đến presenter, cần bảo đảm dữ liệu được xử lý ở vòng trong có ngữ nghĩa rõ. Một entity `Payslip` chỉ giữ thông tin nghiệp vụ cần thiết; không biết HTTP, template hay presenter.

Các giả định giảng dạy:

1. Mỗi phiếu lương có `id`, `tenantId`, `employeeId`, kỳ `YYYY-MM`.
2. Tổng thu nhập và các khoản khấu trừ là **VND nguyên không âm**; khấu trừ không vượt tổng thu nhập.
3. `netVnd = grossVnd - deductionsVnd` là phép toán miền; presenter không tính lại.
4. `PAID` phải có thời điểm thanh toán hợp lệ, `PENDING` không có.
5. Quy tắc quyền xem trong bài: actor phải có cùng `tenantId` **và** `employeeId` với phiếu lương.
6. Không thực hiện thay đổi bảng lương, trả tiền hay gửi thông báo trong use case đọc này.

~~~ts
// domain/payslip.ts
export type PayslipStatus = "PAID" | "PENDING";

export type PayslipSnapshot = Readonly<{
  id: string;
  tenantId: string;
  employeeId: string;
  period: string;
  grossVnd: bigint;
  deductionVnd: bigint;
  status: PayslipStatus;
  paidAtEpochMs: number | null;
}>;

export class InvalidPayslip extends Error {}

export class Payslip {
  private constructor(private readonly data: PayslipSnapshot) {}

  static restore(data: PayslipSnapshot): Payslip {
    const isNonempty = (v: unknown): v is string =>
      typeof v === "string" && v.trim().length > 0;
    const isEpochMs = (v: unknown): v is number =>
      typeof v === "number" && Number.isSafeInteger(v) &&
      v >= 0 && v <= 8_640_000_000_000_000;

    if (!data ||
        !isNonempty(data.id) ||
        !isNonempty(data.tenantId) ||
        !isNonempty(data.employeeId) ||
        typeof data.period !== "string" ||
        !/^\d{4}-(0[1-9]|1[0-2])$/.test(data.period) ||
        typeof data.grossVnd !== "bigint" ||
        typeof data.deductionVnd !== "bigint" ||
        data.grossVnd < 0n ||
        data.deductionVnd < 0n ||
        data.deductionVnd > data.grossVnd ||
        (data.status !== "PAID" && data.status !== "PENDING") ||
        (data.status === "PAID" && !isEpochMs(data.paidAtEpochMs)) ||
        (data.status === "PENDING" && data.paidAtEpochMs !== null)) {
      throw new InvalidPayslip("Dữ liệu phiếu lương không hợp lệ");
    }

    return new Payslip(Object.freeze({ ...data }));
  }

  get id(): string { return this.data.id; }
  get tenantId(): string { return this.data.tenantId; }
  get employeeId(): string { return this.data.employeeId; }
  get period(): string { return this.data.period; }
  get grossVnd(): bigint { return this.data.grossVnd; }
  get deductionVnd(): bigint { return this.data.deductionVnd; }
  get status(): PayslipStatus { return this.data.status; }
  get paidAtEpochMs(): number | null { return this.data.paidAtEpochMs; }

  get netVnd(): bigint {
    return this.data.grossVnd - this.data.deductionVnd;
  }
}
~~~

`Payslip.netVnd` là **giá trị nghiệp vụ**, không phải chuỗi cho người xem. Trong hệ thống thật có thể có thuế, phụ cấp, khoản khấu trừ phụ thuộc quy tắc làm tròn hoặc tính bảo hiểm; khi đó cần entity/domain service/Value Object thích hợp và kiểm thử luật, **không đẩy phép tính sang presenter**.

### 5.1. Không dùng deep object hoặc proxy ORM làm domain input

Persistence adapter có thể đọc hàng database, map các trường tiền sang `bigint`, kiểm tra trạng thái và tạo `Payslip.restore(snapshot)`. Không truyền nguyên `PrismaModel`, `Sequelize.Model` hoặc lazy-loaded relation qua port. Sự tách biệt này tránh việc presenter giữ một proxy và tự gọi truy vấn sau khi use case đã hoàn thành.

## 6. Use case trả dữ liệu đúng actor và không chia sẻ response

Application định nghĩa output port để đọc phiếu lương:

~~~ts
// application/payslip-ports.ts
import type { Payslip } from "../domain/payslip";

export interface PayslipReader {
  findByIdForTenant(
    payslipId: string,
    tenantId: string,
  ): Promise<Payslip | null>;
}
~~~

Interactor:

~~~ts
// application/get-payslip.ts
import type {
  GetPayslipInput, GetPayslipResult,
  GetPayslipInputBoundary,
} from "./get-payslip-contract";
import type { PayslipReader } from "./payslip-ports";

export class GetPayslip implements GetPayslipInputBoundary {
  constructor(private readonly slips: PayslipReader) {}

  async execute(input: GetPayslipInput): Promise<GetPayslipResult> {
    if (!input ||
        typeof input.payslipId !== "string" ||
        !input.payslipId.trim() ||
        !input.actor ||
        typeof input.actor.tenantId !== "string" ||
        !input.actor.tenantId.trim() ||
        typeof input.actor.employeeId !== "string" ||
        !input.actor.employeeId.trim()) {
      return { ok: false, code: "INVALID_INPUT" };
    }

    const slip = await this.slips.findByIdForTenant(
      input.payslipId,
      input.actor.tenantId,
    );
    if (slip === null ||
        slip.tenantId !== input.actor.tenantId ||
        slip.employeeId !== input.actor.employeeId) {
      // Không tiết lộ ID của phiếu lương thuộc nhân viên/tenant khác.
      return { ok: false, code: "NOT_FOUND" };
    }

    // Tạo một output object mới, chứa đúng các trường được công bố.
    return {
      ok: true,
      payslipId: slip.id,
      period: slip.period,
      status: slip.status,
      grossVnd: slip.grossVnd.toString(),
      deductionVnd: slip.deductionVnd.toString(),
      netVnd: slip.netVnd.toString(),
      paidAtEpochMs: slip.paidAtEpochMs,
    };
  }
}
~~~

Đây là **một read use case không cần mutable instance state**. Trường `slips` trong constructor là dependency dùng chung theo hợp đồng; nó không chứa `currentUser` hoặc `lastResult`. Mỗi lần `execute()` tạo result riêng và dựa vào actor truyền vào cùng request.

**Đặc biệt quan trọng:** `VerifiedActor` là **hợp đồng nguồn gốc**, không phải loại TypeScript tự xác thực. HTTP adapter phải dựng actor từ session/token đã được kiểm tra; không được tin `req.body.employeeId` hay `req.query.tenantId` để cấp quyền. Use case vẫn kiểm tra owner/tenant sau khi đọc, để việc thêm CLI/worker không làm mất chính sách.

### 6.1. Port đọc có lọc tenant nhưng use case vẫn kiểm tra

`findByIdForTenant` có thể dùng `WHERE tenant_id = :tenant AND id = :id` để giảm truy cập chéo tenant. Application tiếp tục xác nhận `slip.tenantId` và `employeeId` nhằm bảo vệ quyền theo business contract. Nếu adapter lỗi mapping và trả record tenant khác, use case vẫn từ chối.

Đây là **phòng vệ nhiều tầng**, không có nghĩa đưa logic chia sẻ presenter vào repository. Đừng thay kiểm tra owner ở application bằng “frontend chỉ hiển thị đúng đường dẫn” hoặc “cache đã lọc sẵn”.

## 7. Presenter stateless: mỗi lần gọi trả một view model mới

Một presenter an toàn ưu tiên hợp đồng:

~~~ts
present(
  output: GetPayslipResult,
  options: PresentationOptions,
): PayslipViewModel
~~~

Nó không có `setCurrentUser()`, `setResult()`, `getLastViewModel()` hay `reset()`. **Cùng input** cho **cùng kết quả** trong cùng môi trường định dạng, không phụ thuộc request khác chạy trước/sau.

### 7.1. Tùy chọn trình bày là tham số, không phải state

~~~ts
// presentation/payslip-presenter.ts
import type {
  GetPayslipResult,
} from "../application/get-payslip-contract";
import type { PayslipViewModel } from "./payslip-view-model";

export type PresentationLocale = "vi-VN" | "en-US";
export type PresentationOptions = Readonly<{
  locale: PresentationLocale;
  timeZone: "Asia/Ho_Chi_Minh" | "UTC";
}>;

const dictionary = Object.freeze({
  "vi-VN": Object.freeze({
    payslip: "Phiếu lương",
    gross: "Tổng thu nhập",
    deduction: "Khấu trừ",
    net: "Thực nhận",
    paid: "Đã thanh toán",
    pending: "Chờ thanh toán",
    paidAt: "Thanh toán lúc",
    missingTitle: "Không tìm thấy phiếu lương",
    missingMessage: "Không có phiếu lương phù hợp để hiển thị.",
    invalidTitle: "Yêu cầu không hợp lệ",
    invalidMessage: "Hãy kiểm tra mã phiếu lương.",
  }),
  "en-US": Object.freeze({
    payslip: "Payslip",
    gross: "Gross pay",
    deduction: "Deductions",
    net: "Net pay",
    paid: "Paid",
    pending: "Pending payment",
    paidAt: "Paid at",
    missingTitle: "Payslip not found",
    missingMessage: "No matching payslip is available.",
    invalidTitle: "Invalid request",
    invalidMessage: "Check the payslip reference.",
  }),
});

function formatVnd(value: string, locale: PresentationLocale): string {
  if (!/^(0|[1-9]\d*)$/.test(value)) {
    throw new TypeError("Số tiền trong application output không hợp lệ");
  }
  return new Intl.NumberFormat(locale, {
    style: "currency",
    currency: "VND",
    maximumFractionDigits: 0,
  }).format(BigInt(value));
}

function formatEpochMs(
  epochMs: number,
  options: PresentationOptions,
): string {
  if (!Number.isSafeInteger(epochMs) ||
      epochMs < 0 || epochMs > 8_640_000_000_000_000) {
    throw new TypeError("Thời điểm trong application output không hợp lệ");
  }
  return new Intl.DateTimeFormat(options.locale, {
    timeZone: options.timeZone,
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(epochMs));
}

export class PayslipPresenter {
  present(
    output: GetPayslipResult,
    options: PresentationOptions,
  ): PayslipViewModel {
    if ((options.locale !== "vi-VN" && options.locale !== "en-US") ||
        (options.timeZone !== "Asia/Ho_Chi_Minh" &&
         options.timeZone !== "UTC")) {
      throw new TypeError("Tùy chọn trình bày không được hỗ trợ");
    }

    const t = dictionary[options.locale];
    if (!output.ok) {
      if (output.code === "NOT_FOUND") {
        return {
          kind: "error",
          title: t.missingTitle,
          message: t.missingMessage,
          errorCode: "NOT_FOUND",
        };
      }
      return {
        kind: "error",
        title: t.invalidTitle,
        message: t.invalidMessage,
        errorCode: "INVALID_INPUT",
      };
    }

    return {
      kind: "ready",
      reference: output.payslipId,
      title: t.payslip + " " + output.period,
      periodText: output.period,
      grossText: formatVnd(output.grossVnd, options.locale),
      deductionsText: formatVnd(output.deductionVnd, options.locale),
      netText: formatVnd(output.netVnd, options.locale),
      statusText: output.status === "PAID" ? t.paid : t.pending,
      statusTone: output.status === "PAID" ? "success" : "neutral",
      paymentDateText: output.paidAtEpochMs === null
        ? null
        : t.paidAt + ": " +
          formatEpochMs(output.paidAtEpochMs, options),
    };
  }
}
~~~

**Điểm an toàn:** Không có field mutable nào trong `PayslipPresenter`. `dictionary` chứa dữ liệu chung nhưng bất biến. Locale/timezone được truyền vào **từng lần gọi**, không lưu thành `this.locale`. Một `PayslipViewModel` mới được tạo cho mỗi result; không trả cùng object bị sửa lại.

### 7.2. View model có nên `Object.freeze`?

Với dữ liệu phẳng chỉ gồm string, number, boolean, null, `Readonly` ở mức type giúp tránh sửa ở code TypeScript. `Object.freeze(viewModel)` có thể bổ sung bảo vệ runtime ở mức **shallow**, nhưng không phải thay thế cho thiết kế không chia sẻ reference mutable. Nếu view model chứa nested objects/arrays, `Object.freeze` ngoài cùng không đóng băng các phần tử bên trong.

Một cách thực dụng: **tạo object mới per request**, giữ dữ liệu là primitive/bất biến, không mutate sau khi tạo. Nếu cần nested data, sao chép có chủ đích và dùng immutable conventions hoặc deep-freeze ở test, cân nhắc hiệu năng.

### 7.3. Presenter có được là singleton không?

**Có**, nếu presenter là **stateless**: không giữ thông tin nhân viên, output DTO, request, locale đang xử lý, renderer instance riêng user hoặc temporary view model trong mutable field. Một singleton stateless có thể tiết kiệm khởi tạo và giúp DI gọn.

Điều không an toàn là giả định **“singleton presenter” đồng nghĩa “singleton response state”**. Dependency có thể có vòng đời rộng, nhưng **dữ liệu per-request phải đi qua tham số và kết quả trả về**, không qua shared fields.

## 8. Controller chỉ render view model thuộc cùng request

Khi use case trả output DTO, input adapter/controller có thể gọi presenter ngay trong phạm vi local của request:

~~~ts
// infrastructure/http/payslip-route.ts (mã minh họa)
import type {
  GetPayslipInputBoundary,
} from "../../application/get-payslip-contract";
import {
  PayslipPresenter,
  type PresentationLocale,
} from "../../presentation/payslip-presenter";

export function registerPayslipRoute(
  router: Router,
  useCase: GetPayslipInputBoundary,
  presenter: PayslipPresenter,
): void {
  router.get(
    "/payslips/:payslipId",
    requireAuthenticatedEmployee,
    async (req, res, next) => {
      try {
        // Giá trị này thuộc riêng callback của request hiện tại.
        const output = await useCase.execute({
          payslipId: req.params.payslipId,
          actor: {
            tenantId: req.auth.tenantId,
            employeeId: req.auth.employeeId,
          },
        });

        const locale: PresentationLocale =
          req.verifiedPreferences?.locale === "en-US"
            ? "en-US" : "vi-VN";

        // Presenter stateless: kết quả nằm trong biến local "vm".
        const vm = presenter.present(output, {
          locale,
          timeZone: "Asia/Ho_Chi_Minh",
        });
        const status = output.ok ? 200 :
          output.code === "NOT_FOUND" ? 404 : 400;

        // Template engine phải tự escape mọi text động.
        res.status(status).render("payslip/detail", { vm });
      } catch (error) {
        next(error);
      }
    },
  );
}
~~~

`Router`, `requireAuthenticatedEmployee`, `req.auth` và `render` là API minh họa thuộc vòng ngoài. Điều then chốt là **`vm` được tạo từ `output` của cùng callback**, không đọc từ `presenter.lastResult` hoặc một global store.

HTTP adapter vẫn cần chính sách cache, response header và error handling thích hợp. Với dữ liệu nhạy cảm như phiếu lương, nên thiết kế phản hồi để **không bị cache công khai hoặc ghi ra log không kiểm soát**; ví dụ HTTP response sử dụng `Cache-Control: no-store` theo chính sách hệ thống. `no-store` không thay cho authorization, nhưng giảm một đường rò rỉ khác.

### 8.1. Không dùng trạng thái request thông qua setter của singleton

Sai:

~~~ts
presenter.setLocale(req.verifiedPreferences.locale);
presenter.setEmployee(req.auth.employeeId);
presenter.present(output);
res.render("payslip", { vm: presenter.getViewModel() });
~~~

Vì các setter ghi vào cùng presenter dùng chung, request khác có thể xen vào và thay locale, actor hoặc kết quả. Ngay cả khi kết quả chưa bị đổi, request A có thể dùng nhãn tiếng Anh của B hoặc timezone không phù hợp.

Đúng hơn:

~~~ts
const vm = presenter.present(output, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
res.render("payslip", { vm });
~~~

Presenter không cần biết actor hoặc tenant để cấp quyền; use case đã làm việc ấy. Nếu view cần một nhãn người xem, **chỉ truyền dữ liệu đã được application cho phép công bố**, không đưa nguyên object xác thực vào presenter.

## 9. Request scope và dependency injection: phạm vi nào an toàn?

Nhiều DI container có các vòng đời phổ biến:

| Vòng đời | Đặc tính | Có thể dùng cho presenter? | Rủi ro |
| --- | --- | --- | --- |
| **Singleton/application-scoped** | Một instance được tái sử dụng cho nhiều request. | **Có**, nếu stateless và dependency không giữ dữ liệu riêng request. | Mutable `currentResult`/`currentActor` lộ chéo request. |
| **Request-scoped** | Một instance mới cho mỗi request HTTP. | Có, khi presenter bắt buộc giữ trạng thái riêng request. | Job/CLI không có HTTP scope; có thể rò nếu object bị xuất vào singleton/cache. |
| **Transient** | Tạo instance mới mỗi lần resolve. | Có, nhưng **không mặc định** tương đương mỗi request. | Instance có thể bị capture trong singleton; overhead/DI khó kiểm soát. |
| **Manually per-operation** | Tạo instance/closure cho mỗi thao tác. | Có, đặc biệt với classic output boundary. | Cần giải phóng reference sau khi xử lý và bảo đảm không tái sử dụng sai. |

Trong ứng dụng web nhỏ, thiết kế **presenter stateless** thường đơn giản và mạnh hơn phụ thuộc hoàn toàn vào request scope. Request scope là giải pháp hợp lệ khi framework yêu cầu output boundary stateful, nhưng phải hiểu cách container resolve và chia sẻ dependency.

### 9.1. Transient không giúp nếu bị capture bởi singleton

~~~ts
// Khởi tạo một "transient" nhưng giữ trong singleton service:
class SharedHandler {
  constructor(private readonly presenter: StatefulPresenter) {}
}
~~~

Nếu `SharedHandler` được tạo đúng một lần, presenter được inject một lần cũng tồn tại lâu cùng handler. Tên cấu hình “transient” không bảo đảm **instance được tạo lại mỗi request**.

### 9.2. Request-scoped nhưng leak qua biến module vẫn sai

~~~ts
let latestVm: PayslipViewModel | null = null;

function renderWithinRequestScope(vm: PayslipViewModel) {
  latestVm = vm; // Đưa thông tin request ra module scope.
}
~~~

Vòng đời của presenter không còn quan trọng nếu code xuất dữ liệu cá nhân vào một biến có vòng đời toàn ứng dụng. Cần kiểm tra **toàn bộ đường đi của dữ liệu và reference**, không chỉ scope decorator.

### 9.3. Tách dependency bất biến và state riêng request

Một formatter locale **stateless** có thể được dùng chung. Context như locale, timezone, permissions và dữ liệu lương phải đi theo **lời gọi**. Nếu dùng một render callback per request, callback có thể capture `res` riêng request, nhưng không lưu callback trong singleton sau khi request kết thúc.

## 10. Classic output boundary: tránh singleton presenter có trạng thái

Một biến thể Clean Architecture để interactor gọi **output boundary interface** do application định nghĩa, còn presenter ở vòng ngoài hiện thực. Nếu dùng kiểu này, cần thiết kế vòng đời rõ.

### 10.1. Hợp đồng output boundary

~~~ts
// application/payslip-output-boundary.ts
import type {
  GetPayslipResult,
} from "./get-payslip-contract";

export interface PayslipOutputBoundary {
  present(output: GetPayslipResult): void | Promise<void>;
}
~~~

**Interactor chỉ import interface** này nếu được cấu hình để gọi `await boundary.present(result)`. Nó không import `HttpPayslipPresenter`. Vấn đề mới nằm ở cách composition root gắn presenter tương ứng **một request**.

### 10.2. Cách không an toàn

~~~ts
// Không nên: một presenter singleton giữ response mutable.
class UnsafeHttpOutputPresenter implements PayslipOutputBoundary {
  private response: HttpResponse | null = null;

  setResponse(res: HttpResponse): void {
    this.response = res;
  }

  present(output: GetPayslipResult): void {
    this.response?.json(mapToViewModel(output));
  }
}
~~~

Request A gọi `setResponse(resA)`, sau đó use case `await` đọc database. Request B gọi `setResponse(resB)`. Khi use case A trả, presenter gửi **dữ liệu của A vào `resB`**. Đây là một biến thể nguy hiểm khác: không chỉ trộn view model, mà **đổi đích của response**.

### 10.3. Cách an toàn: boundary/closure riêng cho từng invocation

~~~ts
// presentation/create-request-payslip-output.ts (mã minh họa)
import type {
  PayslipOutputBoundary,
} from "../application/payslip-output-boundary";
import type {
  GetPayslipResult,
} from "../application/get-payslip-contract";
import type { PayslipViewModel } from "./payslip-view-model";
import {
  PayslipPresenter, type PresentationOptions,
} from "./payslip-presenter";

export function createRequestPayslipOutput(
  presenter: PayslipPresenter,
  options: PresentationOptions,
  deliver: (output: GetPayslipResult, vm: PayslipViewModel) => void,
): PayslipOutputBoundary {
  return {
    present(output) {
      const vm = presenter.present(output, options);
      deliver(output, vm);
    },
  };
}
~~~

Trong đoạn minh họa, `deliver` được tạo **bên trong request scope** để tham chiếu đúng `res`. Interactor/output boundary tạo theo lần gọi, không tái dùng singleton mutable. `present()` xử lý output một lần, không ghi vào shared field.

Một lưu ý về typing: nếu thêm async rendering, callback có thể trả `Promise<void>` và output boundary phải `await` nó đúng hợp đồng. Nếu response bị client ngắt kết nối, cần kiểm tra `AbortSignal`/stream lifecycle ở vòng ngoài, không để singleton presenter giữ các callback quá hạn.

### 10.4. Tránh cài lại toàn bộ interactor nếu không cần

Nếu use case trả output DTO như phần 6–8, cách dễ nhất là **để controller gọi presenter thuần**. Chỉ chọn classic output boundary khi nó có giá trị thiết kế rõ cho hệ thống (ví dụ presenter callback, pipeline output hoặc tương thích kiến trúc hiện tại). Hai cách hợp lệ nếu **Dependency Rule** và **request isolation** được bảo đảm.

## 11. Sơ đồ thời gian: từ lỗi dùng chung sang dữ liệu riêng

~~~mermaid
sequenceDiagram
  participant A as Request A
  participant B as Request B
  participant U as GetPayslip Use Case
  participant P as Stateless Presenter
  participant RA as Response A
  participant RB as Response B
  A->>U: execute(A, verified actor A)
  B->>U: execute(B, verified actor B)
  U-->>B: outputB
  B->>P: present(outputB, optionsB)
  P-->>B: vmB (object mới)
  B->>RB: render(vmB)
  U-->>A: outputA
  A->>P: present(outputA, optionsA)
  P-->>A: vmA (object mới)
  A->>RA: render(vmA)
~~~

Ngay cả khi hai lời gọi xen kẽ, `vmA` và `vmB` nằm trong **hai biến local khác nhau** và là **hai object khác nhau**. Presenter không có `current` để ghi đè. Điều kiện cần đi kèm: presenter không trả về nested reference mutable được dùng lại hoặc cache dữ liệu riêng user không có key/phân quyền.

### 11.1. Tự hỏi về reference, không chỉ về tên biến

Hai biến `vmA` và `vmB` có tên khác nhưng vẫn có thể trỏ vào cùng object:

~~~ts
const vmA = sharedReusableObject;
const vmB = sharedReusableObject;
// vmA === vmB => true.
~~~

Ngược lại, một presenter singleton stateless có thể được nhiều request gọi an toàn:

~~~ts
const vmA = presenter.present(outputA, optionsA);
const vmB = presenter.present(outputB, optionsB);
// vmA !== vmB với các object được tạo riêng.
~~~

**Tính an toàn nằm ở quyền sở hữu và khả năng thay đổi của dữ liệu**, không nằm trong việc nhất thiết có một class mới cho mỗi request.

## 12. Cache và shared helpers: dùng chung đúng thứ, đúng khóa

Một số lỗi presenter khó tìm không nằm ở field `currentViewModel` mà ở **cache** hoặc helper tưởng như vô hại:

~~~ts
// Sai: key cố định khiến request sau lấy phản hồi của request trước.
const cachedPayslip = new Map<string, PayslipViewModel>();

function cacheViewModel(vm: PayslipViewModel): PayslipViewModel {
  cachedPayslip.set("latest", vm);
  return cachedPayslip.get("latest")!;
}
~~~

Ngay cả khi cache chỉ dùng cho một route, mọi người dùng có thể đi qua route đó. Nếu cache chứa kết quả nhạy cảm và khóa không biểu diễn đầy đủ **phạm vi truy cập**, dữ liệu có thể bị phục vụ sai.

### 12.1. Phân loại dữ liệu trước khi cache

| Thứ muốn cache | Có thể dùng chung? | Điều kiện |
| --- | --- | --- |
| Dictionary nhãn i18n bất biến. | Thường có. | Không chứa dữ liệu cá nhân; không bị sửa trong request. |
| Formatter không có mutable user state. | Có thể. | Locale/timezone là tham số hoặc formatter được key chính xác. |
| Compile template tĩnh. | Thường có. | Template không chứa dữ liệu người dùng đã render. |
| HTML SSR đã ghép tên và lương. | **Không cache công khai.** | Nếu thật sự cần cache private, phải có chính sách phân quyền, key và invalidation được chứng minh. |
| `GetPayslipResult` hoặc `PayslipViewModel`. | **Không nên dùng cache global mặc định.** | Chỉ cache khi có yêu cầu rõ, dữ liệu được phân vùng theo actor/tenant/permission, TTL và bảo mật. |
| Dữ liệu danh tính ở `req.auth`. | Không. | Giữ trong request context; không lưu vào singleton. |

Một cache private đúng có thể cần khóa gồm `tenantId`, `actorId`, `resourceId`, ngôn ngữ, phiên bản dữ liệu và **quyền hiện tại**. Nhưng **thêm đủ trường vào key chưa tự bảo đảm an toàn**: quyền có thể bị thu hồi, tài nguyên đổi chủ sở hữu, cache invalidation chậm hoặc dữ liệu quá nhạy cảm để lưu. Với phiếu lương, mặc định **không cache response cá nhân trên shared cache** là lựa chọn đơn giản và an toàn hơn.

### 12.2. HTTP cache là một boundary riêng

Không chỉ cache trong mã ứng dụng: proxy, CDN, browser, service worker và SSR layer đều có cache. Với dữ liệu lương, HTTP adapter nên áp dụng chính sách phù hợp, ví dụ:

~~~ts
// HTTP adapter: ví dụ cấu hình cho phản hồi nhạy cảm.
res.setHeader("Cache-Control", "no-store");
res.setHeader("Vary", "Accept-Language");
~~~

`no-store` hướng dẫn cache không lưu nội dung; cần cân nhắc thêm các header khác theo hạ tầng và yêu cầu tổ chức. `Vary` không tự cô lập dữ liệu theo người dùng và không phải biện pháp thay thế `no-store`. Nếu có CDN hoặc reverse proxy, phải kiểm tra cấu hình thực tế và integration test cho đường phân phối response.

**Không đặt chính sách cache HTTP vào domain**: đây là trách nhiệm adapter/vận hành. Use case vẫn chịu trách nhiệm xem ai được phép đọc; cache không được làm bypass quyền.

### 12.3. Helper giữ `currentLocale` cũng có thể gây lỗi

Sai:

~~~ts
class SharedMoneyFormatter {
  private locale: "vi-VN" | "en-US" = "vi-VN";

  setLocale(locale: "vi-VN" | "en-US") {
    this.locale = locale;
  }

  format(amount: bigint) {
    return new Intl.NumberFormat(this.locale).format(amount);
  }
}
~~~

Nếu formatter là singleton, A gọi `setLocale("vi-VN")` rồi B gọi `setLocale("en-US")` trước khi A format, A dùng locale của B. Không nhất thiết lộ số tiền của B nhưng vẫn **rò ngữ cảnh giữa request**. Sửa thành:

~~~ts
class MoneyFormatter {
  format(
    amount: bigint,
    locale: "vi-VN" | "en-US",
  ): string {
    return new Intl.NumberFormat(locale, {
      style: "currency", currency: "VND",
      maximumFractionDigits: 0,
    }).format(amount);
  }
}
~~~

Một cache formatter theo khóa locale có thể hợp lý **nếu các formatter là đối tượng chỉ đọc khi sử dụng** và không giữ dữ liệu người dùng; không cần giữ “locale hiện tại” trên formatter.

## 13. Những nơi dễ rò rỉ ngoài controller thông thường

### 13.1. Server-side rendering (SSR)

SSR thường chạy nhiều request trong cùng process. Nếu template assembler, state manager hoặc một presenter module có biến:

~~~ts
// Sai: object module-scoped dùng để tích lũy view model SSR.
const serverPageState = { currentPayslip: null as unknown };

export function preparePage(payslip: PayslipViewModel) {
  serverPageState.currentPayslip = payslip;
  return serverPageState;
}
~~~

thì một request có thể render dữ liệu bị request khác ghi đè, hoặc SSR framework có thể serialize state cũ sang HTML hydration. **Module scope không phải request scope.**

Nên dựng **một page context mới cho mỗi render**, không lưu object chứa user data trong module state. Nếu framework có SSR request context, cần xác minh nó thật sự tách biệt request, không chỉ là một singleton wrapper trỏ tới mutable global store.

### 13.2. Async formatter, localization service và callback

Một presenter có thể cần bất đồng bộ để nạp tài nguyên localization:

~~~ts
// Không an toàn nếu "currentOutput" là trường singleton.
async function presentAsync(output: GetPayslipResult) {
  this.currentOutput = output;
  const translations = await loadTranslations();
  return mapWithTranslations(this.currentOutput, translations);
}
~~~

Trong lúc `await loadTranslations()`, một request khác có thể ghi `currentOutput`. Cách đúng là giữ output trong **biến local của invocation** và truyền vào hàm mapping:

~~~ts
async function presentAsync(
  output: GetPayslipResult,
  locale: "vi-VN" | "en-US",
): Promise<PayslipViewModel> {
  const translations = await loadTranslations(locale);
  return mapWithTranslations(output, translations);
}
~~~

Đây là đoạn mã phác thảo; `loadTranslations` và `mapWithTranslations` giả định đã được implement ở tầng presentation. **Tài nguyên bản dịch được cache** có thể được chia sẻ theo locale nếu bất biến; **output của người dùng** vẫn là biến local.

### 13.3. Streaming và Server-Sent Events

Với streaming HTML/SSE, response tồn tại lâu hơn một request HTTP thông thường; nhiều luồng có thể đồng thời phát dữ liệu. Một presenter giữ `this.response = res` rồi ghi chunk sau callback rất dễ gửi sai đích nếu instance được dùng lại.

Nên dùng **stream writer hoặc callback riêng cho từng kết nối**, có lifecycle, cancellation và cleanup rõ. Các event dành cho nhiều người dùng phải được lọc quyền **trước khi gửi**; presenter không được trở thành bộ định tuyến tenant dựa trên một biến `currentTenant` toàn cục.

### 13.4. Background job và sự kiện bất đồng bộ

Worker xử lý nhiều job trong cùng process cũng có nguy cơ giống HTTP. Nếu presenter của email thông báo lưu `lastRecipient`/`lastBody` hoặc template context toàn cục, job B có thể nhận thông báo được xây từ job A. Hợp đồng nên là:

~~~ts
type MessageRenderInput = Readonly<{
  recipientId: string;
  payload: Readonly<{ reference: string; messageCode: string }>;
}>;

function renderNotification(
  input: MessageRenderInput,
): Readonly<{ subject: string; body: string }> {
  return {
    subject: "Thông báo " + input.payload.reference,
    body: "Mã nội dung: " + input.payload.messageCode,
  };
}
~~~

Người nhận và khả năng nhận thông báo phải được use case/notification policy quyết định từ dữ liệu tin cậy. Renderer không tự lấy “người nhận gần nhất” hoặc giữ thông điệp đã gửi trong mutable singleton.

### 13.5. GraphQL resolver, WebSocket và UI server components

Một resolver hoặc WebSocket handler có thể gọi chung presenter nhiều lần trong cùng kết nối hoặc giữa các subscription. Từng **operation/subscription** cần context độc lập; một connection đã xác thực không có nghĩa mọi tài nguyên do nó yêu cầu đều được phép truy cập.

Các framework có thể cung cấp request-scoped context, nhưng không nên coi đó là bảo đảm ngầm cho **mọi biến module, cache và callback**. Kiểm tra kỹ vòng đời và nơi dữ liệu user được capture.

## 14. Ranh giới bảo mật: quyền truy cập, data minimization và lỗi

Presenter stateless là một **biện pháp cách ly**, không phải cỗ máy xác thực. Để tránh lộ dữ liệu, cần giữ nhiều lớp bảo vệ độc lập:

1. **Authentication:** HTTP/CLI/worker có actor đã được xác minh, không nhận quyền từ input do người gọi tự khai.
2. **Authorization:** use case kiểm tra quyền cụ thể theo tenant và tài nguyên; tránh chỉ kiểm tra role ở controller.
3. **Data minimization:** output DTO chỉ gồm dữ liệu caller cần và được phép biết; không chuyển nguyên entity/ORM model.
4. **Request isolation:** kết quả, options, presenter callback và view model có lifetime phù hợp.
5. **Secure rendering:** escape dữ liệu động, không tự tạo raw HTML từ thông tin không đáng tin; không dùng DOM insertion nguy hiểm.
6. **Secure caching/delivery:** response nhạy cảm không bị cache công khai; header và layer CDN/proxy được kiểm tra.
7. **Logging/observability:** chỉ ghi mã lỗi, request ID/correlation ID đã kiểm soát và metadata an toàn; không log toàn bộ phiếu lương.
8. **Error handling:** không trả stack trace, raw SQL, access token hoặc dữ liệu request khác cho client.

### 14.1. Nguyên tắc “không rò thông tin sự tồn tại”

Trong `GetPayslip`, một ID không tồn tại và một phiếu lương thuộc người khác đều trả `NOT_FOUND`. Điều này hạn chế việc đoán ID để khám phá tài nguyên của người khác. Presenter có thể biến `NOT_FOUND` thành một thông báo trung tính.

Việc hai trường hợp trả cùng mã ứng dụng không tự giải quyết mọi kênh rò rỉ (timing, logs, cache, kích thước response), nhưng giúp **tránh công bố sự tồn tại** một cách trực tiếp. Nếu nhân viên quản trị có quyền xem phiếu lương người khác, cần **use case/policy quyền riêng**, không mở đường vòng bằng tham số `showAny=true` trong presenter.

### 14.2. Đừng chuyển context xác thực đầy đủ vào presenter

Sai:

~~~ts
const vm = presenter.present(output, req); // Chuyển cả request.
~~~

Điều này làm presenter phụ thuộc framework và có quyền truy cập cookie, headers, session, tokens và dữ liệu không cần thiết. Hợp đồng đúng:

~~~ts
const vm = presenter.present(output, {
  locale: "vi-VN",
  timeZone: "Asia/Ho_Chi_Minh",
});
~~~

Nếu có một số thông tin hiển thị cần từ actor (ví dụ tên người xem), use case hoặc một application output phù hợp phải **quyết định trường nào được công bố**. Presenter không tự tìm nhân viên qua repository từ `req.auth`.

### 14.3. Không chia sẻ reference tới những object nhạy cảm

Việc chỉ gắn `readonly` ở TypeScript không ngăn một đoạn JavaScript khác mutate object tại runtime. Với kết quả có mảng:

~~~ts
type Rows = readonly { id: string; amountVnd: string }[];

function presentRows(rows: Rows) {
  // Không return một mảng mutable được dùng lại trên nhiều request.
  return rows.map((row) => ({
    reference: row.id,
    amountText: row.amountVnd,
  }));
}
~~~

Khi map sang view model, nên tạo object/mảng mới và chỉ mang những trường được phép hiển thị. Nếu cache có object nested, phải hiểu reference sharing và invalidation; `Object.freeze` nông không bảo vệ toàn bộ cây.

### 14.4. Incident severity không phụ thuộc vào việc UI “chỉ hiện trong một tích tắc”

Một response có dữ liệu người khác có thể bị trình duyệt lưu, extension đọc, log ghi, screenshot chụp hoặc API consumer lưu lại. Sau khi tìm thấy lỗi, cần xem xét xử lý như **sự cố rò rỉ dữ liệu**, có quy trình ứng phó, giới hạn truy cập và đánh giá phạm vi ảnh hưởng theo yêu cầu tổ chức. Không chỉ sửa lại nhãn rồi coi như xong.

## 15. Kiểm thử concurrency có thể tái hiện, không phụ thuộc may rủi

Mục tiêu của test không phải “chạy nhiều request rồi xem có tình cờ lộ không”. Một race condition có thể rất hiếm, nên cần **điều khiển thứ tự** bằng barrier/deferred promise.

### 15.1. Test trình tự xấu để chứng minh lỗi

Đoạn mã ở mục 2.1 thể hiện lịch `present(A) → present(B) → get(A)`. Có thể biến nó thành regression test khi refactor:

~~~ts
// Test mô phỏng shared presenter cũ, kỳ vọng hành vi đúng.
const pendingA = requestA();
const resultB = await requestB();
releaseA();
const resultA = await pendingA;

// Với thiết kế cũ, assertion sau sẽ FAIL (đó chính là bug).
assert.equal(resultA.ownerId, "A");
assert.equal(resultB.ownerId, "B");
~~~

Trong suite thực tế, hãy đặt đoạn này cùng các helper `UnsafePresenter`, `requestA`, `requestB` như mục 2.1 và chạy **trước khi sửa** để nhìn thấy test đỏ. Sau khi chuyển sang presenter stateless, test phải xanh và **không còn dựa vào `getLastViewModel()`**.

### 15.2. Test presenter stateless bằng hai dữ liệu khác nhau

~~~ts
// presentation/payslip-presenter.test.ts
import { strict as assert } from "node:assert";
import { PayslipPresenter } from "./payslip-presenter";
import type {
  GetPayslipResult,
} from "../application/get-payslip-contract";

const makePaid = (
  id: string,
  netVnd: string,
): GetPayslipResult => ({
  ok: true,
  payslipId: id,
  period: "2026-11",
  status: "PAID",
  grossVnd: netVnd,
  deductionVnd: "0",
  netVnd,
  paidAtEpochMs: 1_800_000_000_000,
});

const sharedPresenter = new PayslipPresenter(); // Stateless singleton.
const options = {
  locale: "vi-VN" as const,
  timeZone: "Asia/Ho_Chi_Minh" as const,
};

const vmA = sharedPresenter.present(makePaid("SLIP-A", "20000000"), options);
const vmB = sharedPresenter.present(makePaid("SLIP-B", "35000000"), options);

assert.notStrictEqual(vmA, vmB); // Hai object độc lập.
assert.equal(vmA.kind, "ready");
assert.equal(vmB.kind, "ready");
if (vmA.kind === "ready" && vmB.kind === "ready") {
  assert.equal(vmA.reference, "SLIP-A");
  assert.equal(vmB.reference, "SLIP-B");
  assert.notEqual(vmA.netText, vmB.netText);
  assert.equal(vmA.reference, "SLIP-A"); // B không đổi A.
}
~~~

Đối với presenter hiện tại, `present()` là đồng bộ; test hai lời gọi liên tiếp đã kiểm tra **không dùng object kết quả chung**. Với presenter async, phải bổ sung test xen kẽ `await`. Nếu dữ liệu là nested object, test nên thay đổi/sửa bản B (khi được phép) rồi xác minh A không bị ảnh hưởng.

### 15.3. Test async với barrier và hai request song song

Ví dụ tiếp theo **sử dụng lại** `PayslipPresenter` và helper `makePaid` đã khai báo tại mục 15.2; khi tách thành một tệp test riêng cần import hoặc khai báo các thành phần đó.

~~~ts
// Mô phỏng việc nạp bản dịch bất đồng bộ với thứ tự chủ động.
import { strict as assert } from "node:assert";

let unblockA!: () => void;
const holdA = new Promise<void>((resolve) => {
  unblockA = resolve;
});

const presenter = new PayslipPresenter();
const optionsA = {
  locale: "vi-VN" as const,
  timeZone: "Asia/Ho_Chi_Minh" as const,
};
const optionsB = {
  locale: "en-US" as const,
  timeZone: "UTC" as const,
};

async function renderA() {
  const outputA = makePaid("SLIP-A", "20000000");
  await holdA; // A bị giữ trước bước mapping.
  return presenter.present(outputA, optionsA);
}

async function renderB() {
  const outputB = makePaid("SLIP-B", "35000000");
  return presenter.present(outputB, optionsB);
}

const pending = renderA();
const readyB = await renderB();
unblockA();
const readyA = await pending;

assert.equal(readyA.kind, "ready");
assert.equal(readyB.kind, "ready");
if (readyA.kind === "ready" && readyB.kind === "ready") {
  assert.equal(readyA.reference, "SLIP-A");
  assert.equal(readyB.reference, "SLIP-B");
  assert.notEqual(readyA.netText, readyB.netText);
}
~~~

Đây là test **cách ly theo output và options**. Với presenter thật sự async, nên đặt barrier bên trong dependency (ví dụ translation loader) để tạo lịch `A bắt đầu → B hoàn thành → A tiếp tục` và khẳng định kết quả A không dùng context của B. Không dùng delay ngẫu nhiên hoặc yêu cầu test chạy một triệu lượt để hi vọng gặp race.

### 15.4. Test đối tượng view model không bị tái sử dụng

Đoạn kiểm tra dưới đây tiếp tục dùng các biến `presenter`, `options` và `makePaid` từ các ví dụ test phía trên.

Một invariant hữu ích:

~~~ts
const vm1 = presenter.present(makePaid("SLIP-1", "12345"), options);
const vm2 = presenter.present(makePaid("SLIP-2", "67890"), options);

assert.notStrictEqual(vm1, vm2);
assert.equal(vm1.kind, "ready");
if (vm1.kind === "ready") {
  assert.equal(vm1.reference, "SLIP-1");
}
~~~

Nếu một presenter trả cùng một object mutable nhưng đổi field giữa các lần gọi, test này phát hiện. Tuy nhiên, **không phải mọi thiết kế reuse object bất biến đều sai** (ví dụ một view model lỗi công khai không chứa dữ liệu riêng có thể dùng chung). Với **kết quả nhạy cảm**, ưu tiên một object mới để giảm rủi ro và thuận tiện kiểm chứng.

## 16. Ma trận kiểm thử theo ranh giới

| Hành vi cần chứng minh | Chủ sở hữu | Cách kiểm tra |
| --- | --- | --- |
| Người A không xem được phiếu lương B. | Use case/authorization. | Fake reader trả slip B; kết quả `NOT_FOUND`. |
| Tenant A không thể đọc phiếu thuộc tenant B. | Application + persistence port. | Unit test bảo vệ tenant, integration test lọc dữ liệu tại SQL. |
| Gross, deduction, net đúng phép toán. | Domain `Payslip`. | Unit test số nhỏ/lớn, âm, khấu trừ vượt gross. |
| Presenter không có `lastViewModel`. | Presentation design. | Code review và test không chia sẻ reference. |
| Hai request xen kẽ không trộn output. | Controller/presenter lifecycle. | Deterministic concurrency test với barrier. |
| Locale A không ảnh hưởng locale B. | Presenter + helper formatter. | Test vi-VN và en-US xen kẽ. |
| Presenter không mutate input DTO. | Presenter. | Deep-freeze input ở test, kiểm tra không có side effect. |
| View model không có token, tài khoản hoặc raw DTO. | Output boundary/presenter. | Kiểm tra key allowlist và response serialization. |
| HTTP không lấy actor từ request body. | HTTP auth adapter. | Middleware/route test với actor giả mạo. |
| Dữ liệu lương không bị cache công khai. | HTTP/proxy/CDN. | Integration test headers, cấu hình edge/cache. |
| Presenter output boundary được tạo đúng request. | Composition root/DI. | Integration test concurrency với hai response độc lập. |
| View sử dụng escaping an toàn. | Template/UI adapter. | Security/component test với chuỗi chứa ký tự đặc biệt. |
| Interactor không import presenter, ORM, HTTP. | Architecture boundary. | Static import graph/lint rule. |
| Dữ liệu riêng không bị log toàn bộ. | Observability adapter. | Log redaction test và rà soát trace payload. |
| WebSocket/worker không dùng `lastRecipient`. | Worker/presenter lifecycle. | Test hai message/connection xen kẽ, duplicate delivery. |

### 16.1. Unit test use case bằng fake repository

~~~ts
// application/get-payslip.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Payslip } from "../domain/payslip";
import { GetPayslip } from "./get-payslip";
import type { PayslipReader } from "./payslip-ports";

let reads = 0;
const reader: PayslipReader = {
  async findByIdForTenant() {
    reads += 1;
    return Payslip.restore({
      id: "SLIP-B",
      tenantId: "TENANT-B",
      employeeId: "EMP-B",
      period: "2026-11",
      grossVnd: 30_000_000n,
      deductionVnd: 5_000_000n,
      status: "PAID",
      paidAtEpochMs: 1_800_000_000_000,
    });
  },
};

const useCase = new GetPayslip(reader);
const result = await useCase.execute({
  payslipId: "SLIP-B",
  actor: { tenantId: "TENANT-A", employeeId: "EMP-A" },
});

assert.deepEqual(result, { ok: false, code: "NOT_FOUND" });
assert.equal(reads, 1);
~~~

Fake intentionally trả slip tenant khác để chứng minh use case **không tin hoàn toàn** port. Nhưng nó chưa chứng minh SQL adapter lọc dữ liệu tenant đúng; cần integration test với database thật, hai tenant và hai mã phiếu lương độc lập.

### 16.2. Test HTTP adapter tách biệt từ use case

Cho controller nhận fake `GetPayslipInputBoundary` chỉ kiểm tra `actor.tenantId`, `actor.employeeId` và `payslipId`, rồi trả `NOT_FOUND`. Test controller phải chứng minh:

- Actor được lấy từ middleware đã xác thực; body/query không thể tự thay quyền.
- Request A dùng output A và `resA`, request B dùng output B và `resB` ngay cả khi DB fakes hoàn tất đảo thứ tự.
- `Cache-Control: no-store` hoặc chính sách cache tương ứng được áp dụng.
- Kết quả lỗi được ánh xạ thành status thích hợp mà không rò stack trace.
- Presenter nhận locale/timezone của **cùng request**, không từ global state.

Các kiểm thử trên **không thay thế** unit test tiền lương ở domain và authorization ở use case. Mỗi lớp chịu trách nhiệm chứng minh hợp đồng của mình.

### 16.3. Không chỉ dựa vào test tích hợp tuần tự

Nếu mọi test đều gửi request A, đợi hoàn tất, rồi mới gửi B, singleton mutable có thể trông hoàn toàn đúng. Cần test **overlap** có barrier tại:

1. Sau khi A đã có output nhưng trước khi A render.
2. Trong lúc A đang chờ nạp translation/template.
3. Khi A bắt đầu stream nhưng B đã thay current response.
4. Khi request A bị hủy còn callback async đang giữ reference.

Chỉ có **hai request** với lịch cố định đã đủ phát hiện nhiều lỗi cross-request. Thêm fuzz/stress test có thể bổ trợ, không thay thế test quyết định.

## 17. Cách chẩn đoán khi codebase đã có presenter dùng chung

Một cuộc review có thể bắt đầu bằng sơ đồ **ai sở hữu cái gì**, rồi dùng tìm kiếm mã để khoanh vùng nguy cơ. Các dấu hiệu cần xem:

| Dấu hiệu | Câu hỏi chẩn đoán | Hướng xử lý |
| --- | --- | --- |
| `static currentViewModel` hoặc `module.exports.lastResponse`. | Có chứa thông tin của request trước không? | Loại bỏ state hoặc chuyển vào local variable. |
| `present(input)` trả `void` và `getViewModel()` được gọi sau. | Có cùng instance phục vụ nhiều request không? | Trả view model trực tiếp hoặc request-scoped boundary. |
| `presenter.setUser()/setLocale()/setResponse()`. | Ai reset? Có await giữa set và sử dụng không? | Truyền context qua tham số, không setter chia sẻ. |
| DI đăng ký `singleton` cho presenter stateful. | Lifetime có rộng hơn HTTP request/operation không? | Stateless hoặc tạo instance per operation. |
| `const state = {...}` ngoài handler. | Object có bị ghi lại sau mỗi request không? | Khởi tạo state trong handler. |
| Cache key chỉ có route hoặc resource ID. | Có phân quyền/tenant/locale/version không? | Không cache dữ liệu riêng tư mặc định; thiết kế chính sách riêng. |
| SSR store singleton và `hydrate` từ store chung. | Request B có thể thay state của A trước serialize không? | Request-local store, không global user state. |
| Async callback đọc `this.currentUser`. | Callback chạy sau request khác có thể sửa field không? | Capture dữ liệu bất biến trong closure per invocation. |
| Stream writer được giữ ở field singleton. | Một chunk có thể gửi nhầm client không? | Writer/context riêng connection. |
| Log toàn bộ `output`, `vm` hoặc `req`. | Có chứa tiền lương, token, PII không? | Data minimization và redaction. |

### 17.1. Xem cả dependency graph lẫn object lifetime

Một codebase có thể tuân thủ Dependency Rule ở mức import nhưng vẫn rò rỉ do shared state. Hãy kiểm tra hai đồ thị khác nhau:

- **Source dependency graph:** domain/application có phụ thuộc presentation/framework hay không?
- **Ownership/lifetime graph:** cái gì giữ reference tới output, view model, request và response? Instance đó sống bao lâu? Có bị truy cập từ nhiều operation không?

Sửa import direction không tự sửa lifetime. Thêm request scope không tự sửa business authorization. Cần giải quyết từng ranh giới theo đúng bản chất.

### 17.2. Ưu tiên dấu hiệu “shared mutable + sensitive + async”

Để ưu tiên review, hãy bắt đầu từ nơi đồng thời có:

1. Mutable field hoặc cache dùng chung.
2. Kết quả chứa dữ liệu riêng, nhạy cảm hoặc tenant-specific.
3. `await`, callback, streaming hoặc concurrent work giữa ghi và đọc.

Đó là tập nguy cơ cao cho việc B ghi đè A. Nhưng không loại trừ **synchronous reference aliasing**: một object dùng chung bị mutate rồi mới serialize cũng có thể rò mà không có `await` trong presenter.

### 17.3. Quan sát mà không gây rò dữ liệu mới

Khi cần theo dõi sự cố, nên log **requestId**, mã lỗi và các mã định danh đã được phép/log dưới dạng che giấu hoặc hash theo chính sách. Tránh ghi nguyên phiếu lương hoặc view model trong log để “chứng minh” lỗi. Cần kiểm soát access của log, retention, tracing, error reporting và các hệ thống thứ ba nhận telemetry.

## 18. Quy trình refactor presenter stateful sang thiết kế cách ly request

Một lộ trình an toàn với hệ thống đang hoạt động:

1. **Xác định dữ liệu nhạy cảm** trong output/view model và những người được phép nhận. Đưa yêu cầu authorization thành test.
2. **Vẽ lifetime** của controller, interactor, presenter, cache, renderer và các callback; đánh dấu singleton và static/module scope.
3. **Viết test tái hiện** lịch `A ghi → B ghi → A đọc` bằng barrier. Giữ test đỏ trước khi sửa.
4. **Tách contract output** khỏi HTTP/ORM/SDK; trả application DTO có nghĩa, không bao gồm dữ liệu nhạy cảm thừa.
5. **Đưa policy quyền/tiền/trạng thái về domain/use case** nếu đang nằm trong presenter; tránh trộn refactor với thay đổi quy tắc nghiệp vụ.
6. **Đổi API presenter** từ `present(output): void` + `getViewModel()` sang `present(output, options): ViewModel`.
7. **Loại bỏ mutable field per-request** như `this.current`, `this.actor`, `this.locale`, `this.response`; giữ shared config bất biến nếu cần.
8. **Đảm bảo mỗi lời gọi tạo view model riêng** và không trả reference tới object đang bị dùng lại. Rà nested arrays/objects.
9. **Thu gọn controller**: `const output = await useCase.execute(input)`; `const vm = presenter.present(output, options)`; render `vm` từ biến local.
10. **Nếu bắt buộc classic output boundary stateful**, tạo boundary/closure presenter per request và không capture nó vào singleton.
11. **Kiểm tra SSR, worker, stream, cache và async callbacks** có giữ state cũ hoặc response sai sau refactor không.
12. **Chạy unit + concurrency + integration + architecture tests**, kiểm tra chính xác tiền, quyền, locale và header/cache.
13. **Rà logging, tracing và error handling** để không chuyển dữ liệu nhạy cảm sang một kênh khác.
14. **Xóa API cũ** và các đường render thay thế để tránh một số route tiếp tục dùng `lastViewModel`.

### 18.1. Lập bảng trước và sau

| Trước refactor | Sau refactor | Giá trị |
| --- | --- | --- |
| `presenter.present(A); presenter.getViewModel()` | `const vmA = presenter.present(A, optionsA)` | Không cần trạng thái “hiện tại” dùng chung. |
| `presenter.setResponse(res)` singleton | `render(vm, res)` trong request hoặc per-request closure | Đúng response đích. |
| `presenter.setLocale(locale)` | `present(output, {locale, timeZone})` | Không trộn ngữ cảnh locale. |
| `cachedVm["latest"]` | Không cache dữ liệu nhạy cảm mặc định | Ngăn phân phối dữ liệu người khác. |
| Sửa logic quá hạn/tiền trong presenter | Domain/use case quyết định, presenter chỉ format | Chính sách thống nhất mọi kênh. |
| Test tuần tự A rồi B | Barrier test xen kẽ, kiểm tra A/B | Tái hiện race có kiểm soát. |

### 18.2. Không dùng mutex toàn cục như một lời giải mặc định

Có thể nghĩ đến khóa toàn cục để bảo vệ `present()` và `getViewModel()`. Nhưng nếu khóa bao cả thời gian `await`/render, nó biến mọi request thành hàng đợi, gây tắc nghẽn và có nguy cơ deadlock/reentrancy; không giải quyết trường hợp reference hoặc cache bị chia sẻ ở nơi khác.

**Loại bỏ shared mutable per-request state thường tốt hơn khóa nó lại.** Khóa/synchronization chỉ hợp lý khi thật sự có tài nguyên chia sẻ bắt buộc và được thiết kế/đo lường như một capability riêng.

### 18.3. Đừng chỉ đổi DI scope mà bỏ qua code

Đổi `@Singleton` thành `@RequestScoped` có thể làm giảm rủi ro, nhưng vẫn phải kiểm tra:

- `Presenter.current` có được lưu qua static/module variable không?
- Một object request-scoped có bị cache hoặc giữ reference sau response không?
- CLI, worker và WebSocket có scope tương đương không?
- Có nơi nào bypass DI và tái sử dụng instance khác không?

Mục tiêu cuối cùng là **dữ liệu riêng được sở hữu đúng operation**, không phải chỉ đạt một cấu hình annotation.

## 19. Bài tập thực hành

### Bài tập A — Tái hiện cross-request leak

Một `ReportPresenter` có `lastVm` và hai phương thức `present(report)`, `getVm()`. HTTP handler gọi `present`, sau đó `await renderAssets()` rồi gọi `getVm`.

**Yêu cầu:** viết thứ tự thực thi A/B chứng minh A có thể nhận dữ liệu B.

**Gợi ý:** A gọi `present(A)` → A chờ → B gọi `present(B)` → A tiếp tục và đọc `lastVm=B`. Dùng deferred promise thay vì `sleep` để test có thể tái hiện.

### Bài tập B — Singleton stateless có an toàn không?

`MoneyFormatter` không có field mutable, nhận `format(amount, locale)` và trả chuỗi mới. `PayslipPresenter` cũng chỉ có `present(output, options): ViewModel`, không cache response.

**Yêu cầu:** có cần tạo hai class mới cho mọi request không?

**Gợi ý:** Không bắt buộc. Có thể dùng chung stateless instance nếu input/output không bị chia sẻ mutable và dependency bên trong cũng không giữ user state.

### Bài tập C — Transient bị capture

DI container khai báo `StatefulPresenter` là transient, nhưng inject nó một lần vào singleton `ReportController` trong bootstrap.

**Yêu cầu:** chỉ ra vì sao transient chưa bảo đảm cách ly.

**Gợi ý:** Instance được tạo một lần khi controller singleton được khởi tạo và sống cùng controller. Cần stateless presenter hoặc resolve presenter per request/operation một cách thật sự.

### Bài tập D — Đúng actor, sai response

Use case A kiểm tra quyền chính xác rồi trả phiếu của A. Controller dùng `sharedPresenter.setResponse(resA)`, sau đó chờ database. B gọi `setResponse(resB)`. A hoàn thành và presenter gửi dữ liệu A tới `resB`.

**Yêu cầu:** lỗi thuộc tầng nào và cách giải quyết?

**Gợi ý:** Đây là lỗi response routing/lifetime của presenter/adapter, không phải vì domain tính sai. Dùng request-scoped output boundary hoặc closure tạo riêng theo request; tốt hơn nếu phù hợp thì use case trả DTO, controller render kết quả local.

### Bài tập E — Cache theo ID tài nguyên có đủ không?

Một SSR cache dùng `cache[payslipId] = html`, không xét tenant/actor và chưa có invalidation khi quyền thay đổi.

**Yêu cầu:** vì sao rủi ro dù mỗi phiếu có một ID riêng?

**Gợi ý:** Resource ID không tự chứng minh caller được phép xem; cache có thể bypass use case. Với dữ liệu lương, ưu tiên `no-store`; nếu cần private cache, phải có chính sách quyền, khóa và invalidation đầy đủ, cộng integration tests tại CDN/proxy.

### Bài tập F — Nhãn và context đa ngôn ngữ

Presenter singleton giữ `currentLocale`. A chọn vi-VN, B chọn en-US; kết quả của A sau đó xuất hiện bằng tiếng Anh.

**Yêu cầu:** phân biệt mức độ lỗi và refactor API.

**Gợi ý:** Đây là rò ngữ cảnh qua shared mutable state; chưa chắc lộ dữ liệu riêng của B nhưng vẫn cho thấy isolation sai. Dùng `present(output, { locale, timeZone })`, dictionary bất biến có thể chia sẻ.

### Bài tập G — Deep freeze có chữa được singleton leak?

Một presenter tạo `Object.freeze({ rows: sharedRows })` nhưng `sharedRows` bị một request khác thêm/xóa phần tử.

**Yêu cầu:** giải thích điều gì xảy ra.

**Gợi ý:** `Object.freeze` ở object ngoài là shallow; nested array có thể vẫn mutable. Cần sao chép dữ liệu có chủ đích, quản lý ownership, giữ view model immutable và không chia sẻ collection riêng người dùng.

### Bài tập H — Khi chỉ dùng test tuần tự

Suite hiện có chạy 300 test HTTP lần lượt, tất cả xanh. Trong production, thỉnh thoảng phiếu lương của A bị trả cho B.

**Yêu cầu:** đề xuất test mạnh hơn.

**Gợi ý:** Chạy hai request cùng lúc, dùng barrier để điều khiển callback ở giữa `present` và `render`, kết thúc B trước A, kiểm tra response đích. Bổ sung test singleton/request scopes, SSR caching, stream và logger nếu liên quan.

### Bài tập I — Presenter không được chọn lại chủ sở hữu

Use case trả `GetPayslipResult` đã qua kiểm tra quyền. Presenter nhận thêm `req.query.employeeId` và tự gọi repository lấy thông tin nhân viên để hiển thị “đúng người”.

**Yêu cầu:** xác định hai vấn đề.

**Gợi ý:** Presenter đang mang business workflow/I/O ngoài hợp đồng và tin dữ liệu do client tự khai. Use case/application phải quyết định nội dung được công bố; presenter chỉ map output đúng request.

### Bài tập J — Xử lý sự cố sau khi phát hiện leak

Một thay đổi đã loại bỏ `lastViewModel`, nhưng phản hồi nhầm đã xảy ra trong production. Nhóm định đóng ticket vì code đã sửa.

**Yêu cầu:** cần kiểm tra thêm điều gì?

**Gợi ý:** Đánh giá phạm vi phản hồi bị lộ theo quy trình tổ chức, kiểm tra cache/CDN/log/telemetry có lưu thông tin không, xác nhận regression test concurrency và kiểm soát truy cập, thực hiện quy trình ứng phó sự cố và thông báo thích hợp theo chính sách/pháp luật áp dụng. Không xem việc sửa code là toàn bộ biện pháp khắc phục.

## 20. Checklist review an toàn presenter đa request

- [ ] Presenter không có `currentUser`, `currentResponse`, `lastOutput`, `lastViewModel` hay mutable state tương tự dùng chung.
- [ ] Một lời gọi `present(output, options)` trả view model riêng, không phụ thuộc thứ tự request trước/sau.
- [ ] Các tùy chọn locale/timezone/format được truyền theo invocation, không dùng setter trên singleton.
- [ ] Không trả cùng reference mutable cho các view model chứa dữ liệu nhạy cảm của những request khác nhau.
- [ ] Các mảng và nested object được sao chép/bảo vệ đúng; `Readonly`/`freeze` không bị hiểu nhầm là deep isolation.
- [ ] Singleton chỉ giữ dependency/config/formatter an toàn để chia sẻ; các dependency bên trong không giữ user data.
- [ ] Nếu presenter stateful là bắt buộc, nó có request/operation scope thực sự và không bị capture vào singleton.
- [ ] Classic output boundary không gắn `res` hoặc callback của một request vào presenter dùng chung.
- [ ] Input adapter lấy actor từ nguồn đã xác thực, không từ body/query tự khai.
- [ ] Use case kiểm tra quyền theo actor, tenant và tài nguyên; không ủy quyền cho presenter quyết định.
- [ ] Output DTO chỉ chứa dữ liệu được phép công bố, không có ORM proxy, token hoặc raw SDK response.
- [ ] Presenter không tự tính tiền, quyền, trạng thái, hạn thanh toán hoặc chính sách khác của miền.
- [ ] Controller chỉ render view model tạo từ output của **cùng request**, trong biến local.
- [ ] SSR, template engine, streaming, WebSocket và worker có context/lifecycle tách biệt.
- [ ] Cache/SSR/CDN không phân phối nội dung riêng tư sang người dùng khác; dữ liệu nhạy cảm có chính sách no-store phù hợp.
- [ ] Renderer/template escape dữ liệu động, không chèn raw HTML không kiểm soát.
- [ ] Logger/telemetry/error handler không ghi lộ output phiếu lương, session hay token.
- [ ] Test concurrency có barrier tái hiện lịch A/B, không chỉ test tuần tự hoặc sleep ngẫu nhiên.
- [ ] Có test authorization domain/application và test cache/header/DI lifecycle ở tầng adapter.
- [ ] Architecture test giữ dependency hướng vào trong; domain/application không import presenter framework cụ thể.
- [ ] Khi refactor đã xóa API `setResult/getLastResult` và các đường render cũ.
- [ ] Có quy trình ứng phó sự cố nếu dữ liệu của người dùng khác từng bị phát ra.

## Kết luận

**Rò rỉ dữ liệu giữa các request là lỗi ownership và lifetime, không chỉ là lỗi hiển thị.** Một presenter có thể đặt đúng tầng Interface Adapters và tuân thủ Dependency Rule nhưng vẫn không an toàn nếu dùng singleton với mutable `lastViewModel`, giữ `Response` của request gần nhất, chia sẻ object mutable hoặc cache dữ liệu riêng không được phân quyền.

Thiết kế ưu tiên là **presenter stateless**: mỗi lời gọi nhận **application output DTO** đã được use case kiểm tra quyền và một **presentation context riêng**, rồi trả **view model mới**. Nếu kiến trúc yêu cầu output boundary stateful, hãy tạo boundary và response callback **theo từng request/operation**, kiểm soát lifecycle và không giữ reference lâu hơn cần thiết.

Trong Clean Architecture, **domain** bảo vệ tiền và bất biến, **use case** bảo vệ quyền/tenant và mục tiêu ứng dụng, **presenter** chuyển dữ liệu thành cấu trúc hiển thị, **controller/view** trả dữ liệu đúng người, còn **composition root** quản lý cách lắp ghép và vòng đời. Kết hợp với kiểm thử concurrency có lịch xác định, kiểm soát cache/SSR/logging và data minimization, hệ thống vừa tránh rò rỉ chéo người dùng vừa giữ được khả năng thay framework, database hoặc cách trình bày mà không sửa chính sách nghiệp vụ.
