# Mô tả thao tác I/O như dữ liệu trước khi thực thi

Một hàm tính giá đơn hàng có thể chỉ cần dữ liệu đầu vào để trả về số tiền. Nhưng sau khi tính xong, hệ thống còn phải **lưu hóa đơn**, **gửi email**, **ghi nhật ký** hoặc **gọi API thanh toán**. Các thao tác ấy tương tác với thế giới bên ngoài, có thể thất bại, mất thời gian hoặc tạo tác động không thể hoàn tác đơn giản.

Tư duy lập trình hàm không bắt buộc loại bỏ I/O. Một hướng quan trọng là **tách việc quyết định phải làm gì khỏi việc thực sự làm điều đó**: trước tiên biểu diễn ý định dưới dạng dữ liệu hoặc phép tính được trì hoãn, sau đó chuyển ý định ấy cho bộ thực thi ở ranh giới hệ thống.

Bài thuộc chương **Trạng thái và tác dụng phụ** của module **FUNCTIONAL_PROGRAMMING**. Nó kết nối hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và cách suy luận về tác dụng phụ với ứng dụng thực tế: tạo kế hoạch thao tác, kiểm thử mà không chạm dịch vụ ngoài và kiểm soát thời điểm thực thi. Chủ đề không yêu cầu dùng một thư viện Monad cụ thể; quan trọng hơn là **hiểu giới hạn của các cách biểu diễn I/O** và chọn mức trừu tượng vừa đủ.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **mô tả một thao tác** với **thực thi thao tác ấy**.
2. Giải thích vì sao `Promise` đã được tạo không phải lúc nào cũng là một phép tính lười.
3. Biểu diễn yêu cầu I/O bằng một **kiểu dữ liệu lệnh** (*command algebra*) và xây dựng kế hoạch bằng hàm thuần.
4. Viết một **interpreter** chuyển lệnh thành các lời gọi thật tới môi trường I/O.
5. Dùng **dependency injection** và interpreter giả để kiểm thử mà không gọi mạng, ghi file hoặc gửi email.
6. Nhận diện trường hợp một kế hoạch lệnh tĩnh không thể mô tả phụ thuộc vào kết quả của bước I/O trước đó.
7. Phân biệt dạng dữ liệu lệnh, thunk `() => Promise<A>` và cấu trúc hợp thành như `Task`, `ReaderTask` hoặc kiểu lệnh có `bind`.
8. Thiết kế xử lý lỗi, thứ tự thực thi, retry, hủy, bảo mật và giới hạn tài nguyên cho quá trình diễn giải lệnh.

## 2. Tác dụng phụ là gì và tại sao phải tách ranh giới?

Một **hàm thuần** (*pure function*) có kết quả chỉ phụ thuộc đầu vào, và việc gọi nó không tạo ra tác dụng phụ quan sát được. Ví dụ:

```ts
function calculateTotal(
  subtotalVnd: number,
  shippingVnd: number,
): number {
  return subtotalVnd + shippingVnd;
}

const total = calculateTotal(100_000, 20_000);
// 120_000
```

Ngược lại, ví dụ sau gọi một dịch vụ bên ngoài:

```ts
async function createInvoiceUnsafe(
  orderId: string,
  subtotalVnd: number,
  repository: { save: (id: string, total: number) => Promise<void> },
): Promise<number> {
  const total = subtotalVnd + 20_000;
  await repository.save(orderId, total); // Tác dụng phụ.
  return total;
}
```

Trong một hàm, hai mối quan tâm đang trộn với nhau:

- **Quyết định nghiệp vụ:** số tiền là bao nhiêu?
- **Hiệu ứng:** khi nào, ở đâu và bằng cách nào ghi hóa đơn?

Nếu kiểm thử cách tính tiền mà không muốn gọi cơ sở dữ liệu, cần giả lập `repository` hoặc tách hẳn phần tính tiền ra. Sự tách biệt này là cơ sở của mô hình **functional core, imperative shell**:

- **Functional core:** biến dữ liệu đầu vào thành dữ liệu đầu ra hoặc kế hoạch thao tác, không trực tiếp thay đổi thế giới bên ngoài.
- **Imperative shell:** nhận kế hoạch và thực hiện I/O thực sự, quản lý lỗi, tài nguyên, trạng thái và thứ tự.

Điều này **không có nghĩa** mọi chương trình phải tạo một cây lệnh trước khi thực thi. Với ứng dụng nhỏ, việc truyền một cổng I/O qua tham số đã đủ. Dạng mô tả lệnh rõ ràng hữu ích nhất khi cần **quan sát, kiểm thử, biến đổi, ghi nhận hoặc chạy kế hoạch bằng nhiều interpreter khác nhau**.

## 3. Ba mức độ mô tả công việc

Cụm từ “I/O như dữ liệu” có thể chỉ những mô hình khác nhau. Phân biệt chúng giúp tránh nhầm lẫn.

| Cách biểu diễn | Ví dụ | Bản chất | Có thể xem cấu trúc trước khi chạy? |
| --- | --- | --- | --- |
| **Dữ liệu lệnh** | `{ kind: "SendReceipt", ... }` | Một giá trị mô tả ý định | Có, nếu kiểu dữ liệu mang đủ thông tin |
| **Thunk / Task** | `() => sendReceipt(...)` | Một hàm trì hoãn thao tác | Thường không nhìn được nội dung hàm một cách có cấu trúc |
| **Promise đã được tạo** | `sendReceipt(...)` | Giá trị đại diện cho công việc bất đồng bộ đã được gọi | Không; công việc có thể đã bắt đầu |

Một lệnh bất biến chỉ là dữ liệu cho đến khi có interpreter xử lý nó. Một thunk chỉ là một hàm cho đến khi được gọi, **nhưng thân hàm có thể đọc trạng thái mutable hoặc gây tác dụng phụ khi chạy**. Còn Promise thường khởi động công việc ngay lúc hàm tạo Promise được gọi, không phải chờ `await`.

### Ví dụ phân biệt tạo Promise với tạo thunk

```ts
function sendEmail(): Promise<void> {
  console.log("Bắt đầu gửi email");
  return Promise.resolve();
}

// Lời gọi này bắt đầu thực thi thân sendEmail ngay:
const started = sendEmail();

// Lời gọi sau chỉ tạo hàm:
const later = () => sendEmail();

// Đến lúc muốn thực hiện:
void later(); // Lúc này mới gọi sendEmail.
```

`await started` chỉ đợi công việc đã được tạo; nó không phải công tắc “bắt đầu I/O”. Ngược lại, `later` là một **thunk**; thân của nó chỉ thực thi khi `later()` được gọi.

**Lưu ý:** Thunk và Promise là các cơ chế thực thi của JavaScript. Chúng có thể hỗ trợ thiết kế theo phong cách hàm nhưng **không tự là một cấu trúc lệnh có thể kiểm tra, tuần tự hóa hoặc lên lịch**.

## 4. Mô tả thao tác bằng kiểu dữ liệu lệnh

Xét yêu cầu: sau khi nhận đơn hàng hợp lệ, hệ thống phải lưu hóa đơn và gửi xác nhận. Ta có thể diễn đạt các ý định đó bằng một **hợp kiểu có nhãn** (*discriminated union*):

```ts
type Invoice = Readonly<{
  orderId: string;
  amountVnd: number;
}>;

type Command =
  | Readonly<{ kind: "SaveInvoice"; invoice: Invoice }>
  | Readonly<{
      kind: "SendReceipt";
      recipient: string;
      orderId: string;
    }>
  | Readonly<{ kind: "Audit"; message: string }>;
```

Các giá trị sau **chưa lưu file, chưa gọi mạng, chưa gửi email**:

```ts
const commandA: Command = {
  kind: "SaveInvoice",
  invoice: { orderId: "A01", amountVnd: 150_000 },
};

const commandB: Command = {
  kind: "SendReceipt",
  recipient: "customer@example.test",
  orderId: "A01",
};
```

Chúng chỉ mô tả “cần lưu hóa đơn” và “cần gửi biên nhận”. Ở thời điểm này, ta có thể:

- Hiển thị các bước dự kiến để kiểm tra.
- Ghi một bản kế hoạch để quan sát hoặc phê duyệt, nếu không chứa dữ liệu nhạy cảm.
- Chọn interpreter mô phỏng thay vì interpreter thật.
- Đếm số lệnh hoặc kiểm tra có lệnh nào bị thiếu.
- Quy định thứ tự các bước trước khi thực thi.

### Dữ liệu lệnh không phải sự kiện đã xảy ra

`SaveInvoice` là **ý định** cần lưu; nó không chứng minh hóa đơn đã được lưu thành công. Một sự kiện như `InvoiceSaved` thường dùng để mô tả **sự thật đã xảy ra** sau khi thao tác thành công.

Đừng ghi `InvoiceSaved` chỉ vì một kế hoạch có `SaveInvoice`: điều đó khiến log hoặc hệ thống downstream hiểu sai trạng thái thực tế. Tên kiểu dữ liệu phải thể hiện đúng ý nghĩa: **lệnh yêu cầu**, **sự kiện đã hoàn thành**, **kết quả thực thi** là ba loại thông tin khác nhau.

## 5. Lõi thuần: biến đơn hàng thành kế hoạch

Mục tiêu là để quy tắc nghiệp vụ **chỉ tạo giá trị**. Nó không biết cơ sở dữ liệu hoặc nhà cung cấp email đang được dùng.

```ts
type Order = Readonly<{
  id: string;
  customerEmail: string;
  subtotalVnd: number;
}>;

type PlanError =
  | Readonly<{ kind: "INVALID_ID" }>
  | Readonly<{ kind: "INVALID_AMOUNT" }>
  | Readonly<{ kind: "INVALID_EMAIL" }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

type Plan = Readonly<{
  invoice: Invoice;
  commands: readonly Command[];
}>;

function planCheckout(order: Order): Result<Plan, PlanError> {
  if (order.id.trim() === "") {
    return { ok: false, error: { kind: "INVALID_ID" } };
  }

  if (!Number.isSafeInteger(order.subtotalVnd) || order.subtotalVnd < 0) {
    return { ok: false, error: { kind: "INVALID_AMOUNT" } };
  }

  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(order.customerEmail)) {
    return { ok: false, error: { kind: "INVALID_EMAIL" } };
  }

  const invoice: Invoice = {
    orderId: order.id,
    amountVnd: order.subtotalVnd,
  };

  return {
    ok: true,
    value: {
      invoice,
      commands: [
        { kind: "SaveInvoice", invoice },
        { kind: "SendReceipt", recipient: order.customerEmail, orderId: order.id },
        { kind: "Audit", message: "Đã yêu cầu hoàn tất đơn " + order.id },
      ],
    },
  };
}
```

Giá trị `Plan` có thể được kiểm tra trước khi chạy:

```ts
const planned = planCheckout({
  id: "A01",
  customerEmail: "customer@example.test",
  subtotalVnd: 150_000,
});

if (planned.ok === true) {
  console.log(planned.value.commands.map((x) => x.kind));
  // ["SaveInvoice", "SendReceipt", "Audit"]
}
```

Các câu lệnh chỉ xuất hiện như giá trị; không có lời gọi `save` hoặc `send`. Việc validate đầu vào cũng diễn ra trước khi tạo kế hoạch, giúp tách rõ **lỗi dữ liệu** với **lỗi vận hành**.

### Kiểm tra dữ liệu tại ranh giới

Regex email trong ví dụ là minh họa rất đơn giản, **không phải bộ xác thực email toàn diện**. Trong phần mềm thực tế, cần quy định chính sách nghiệp vụ, giới hạn độ dài và các kiểm tra cần thiết trước khi gửi.

Với số tiền, phép tính an toàn còn cần giới hạn miền số, đơn vị tiền, quy tắc làm tròn và kiểm tra tổng không vượt giới hạn. Lõi thuần tạo kế hoạch dựa trên hợp đồng dữ liệu đã công bố; nó không thay thế việc bảo vệ ranh giới với đầu vào không tin cậy.

## 6. Interpreter: chuyển kế hoạch thành thao tác I/O thật

**Interpreter** là thành phần đọc các giá trị lệnh và thực thi chúng bằng dịch vụ thực tế. Ta mô tả các **cổng phụ thuộc** cần thiết:

```ts
type Ports = Readonly<{
  saveInvoice: (invoice: Invoice) => Promise<void>;
  sendReceipt: (recipient: string, orderId: string) => Promise<void>;
  audit: (message: string) => Promise<void>;
}>;

async function executeCommand(
  command: Command,
  ports: Ports,
): Promise<void> {
  switch (command.kind) {
    case "SaveInvoice":
      await ports.saveInvoice(command.invoice);
      return;

    case "SendReceipt":
      await ports.sendReceipt(command.recipient, command.orderId);
      return;

    case "Audit":
      await ports.audit(command.message);
      return;
  }
}
```

Một interpreter chạy tuần tự:

```ts
async function executePlan(
  commands: readonly Command[],
  ports: Ports,
): Promise<void> {
  for (const command of commands) {
    await executeCommand(command, ports);
  }
}
```

Khi đến ranh giới ứng dụng, ta mới quyết định sử dụng `ports` thật hay fake:

```ts
async function checkout(
  order: Order,
  ports: Ports,
): Promise<Result<Invoice, PlanError>> {
  const planned = planCheckout(order);
  if (planned.ok === false) return planned;

  await executePlan(planned.value.commands, ports);
  return { ok: true, value: planned.value.invoice };
}
```

**Giới hạn của ví dụ:** `checkout` trả `Result` cho **lỗi lập kế hoạch**, nhưng không bắt lỗi từ `ports`. Nếu một lệnh thực thi bị từ chối, `executePlan`/`checkout` sẽ trả một **Promise bị từ chối**. Đây là một ranh giới lỗi khác, cần chính sách rõ trong ứng dụng thật; đừng lầm tưởng mọi trường hợp thất bại đã được bao trong `Result`.

### Hai lớp trách nhiệm

| Tầng | Hỏi điều gì? | Có tạo I/O? |
| --- | --- | --- |
| `planCheckout` | Với dữ liệu này, phải thực hiện những việc nào? | Không |
| `executeCommand` | Lệnh loại này được thực hiện qua dịch vụ nào? | Có |
| `executePlan` | Các lệnh được thực hiện theo thứ tự nào? | Có |
| `checkout` | Khi nào lập kế hoạch và khi nào chạy nó? | Có ở giai đoạn thực thi |

Việc phân tầng này mang lại lợi ích ngay cả khi không sử dụng một thư viện hàm hoặc thuật ngữ đại số nào.

## 7. Kiểm thử không thực thi I/O bằng fake interpreter

Một kế hoạch là dữ liệu nên có thể được kiểm tra **mà không tạo tác dụng phụ**:

```ts
const order: Order = {
  id: "A02",
  customerEmail: "person@example.test",
  subtotalVnd: 80_000,
};

const planned = planCheckout(order);

if (planned.ok === false) {
  throw new Error("Dữ liệu thử nghiệm không hợp lệ");
}

const kinds = planned.value.commands.map((command) => command.kind);
console.log(kinds);
// ["SaveInvoice", "SendReceipt", "Audit"]
```

Ta còn có thể kiểm thử phần **diễn giải** bằng cổng giả:

```ts
const calls: string[] = [];

const fakePorts: Ports = {
  saveInvoice: async (invoice) => {
    calls.push("save:" + invoice.orderId);
  },
  sendReceipt: async (_recipient, orderId) => {
    calls.push("email:" + orderId);
  },
  audit: async (message) => {
    calls.push("audit:" + message);
  },
};

await executePlan(planned.value.commands, fakePorts);

console.log(calls);
// [
//   "save:A02",
//   "email:A02",
//   "audit:Đã yêu cầu hoàn tất đơn A02"
// ]
```

**Tách hai dạng kiểm thử:**

- **Lõi thuần:** Kiểm tra thứ tự, nội dung và số lệnh được tạo; không gọi interpreter.
- **Interpreter:** Kiểm tra phép ánh xạ từ lệnh sang cổng phụ thuộc, thứ tự gọi và quy tắc xử lý lỗi; dùng fake thay I/O thật.

Cách thứ hai vẫn thực thi mã `async`, nhưng **không đụng đến hệ thống thật**. Fake ports giúp quan sát dấu vết một cách có kiểm soát.

### Không cần thử nghiệm qua mạng cho mọi quy tắc nghiệp vụ

Việc có thể kiểm tra `planCheckout` trực tiếp giảm số kiểm thử phụ thuộc cơ sở dữ liệu hoặc dịch vụ email. Tuy nhiên, hệ thống vẫn cần **kiểm thử tích hợp** cho interpreter thật: phép ánh xạ đúng chưa chứng minh API bên ngoài hoạt động, định dạng dữ liệu chính xác hoặc giao dịch an toàn.

## 8. Một interpreter mô phỏng hoặc kiểm tra trước

Một lợi ích lớn của **dữ liệu lệnh có cấu trúc** là hỗ trợ interpreter khác nhau:

```ts
function describeCommand(command: Command): string {
  switch (command.kind) {
    case "SaveInvoice":
      return "Lưu hóa đơn cho " + command.invoice.orderId;

    case "SendReceipt":
      return "Gửi biên nhận cho đơn " + command.orderId;

    case "Audit":
      return "Ghi sự kiện kiểm toán";
  }
}

function previewPlan(commands: readonly Command[]): readonly string[] {
  return commands.map(describeCommand);
}
```

`previewPlan` chỉ tạo danh sách mô tả, không thực hiện I/O. Có thể dùng để hiển thị bản xem trước kế hoạch cho người vận hành, hoặc kiểm tra các lệnh được phép xuất hiện trong một quy trình.

**Cảnh báo:** Một chế độ *dry run* chỉ an toàn nếu toàn bộ đường gọi của nó **thật sự không thực thi cổng I/O có tác động**. Đổi tên một hàm thành `dryRun` không có giá trị bảo đảm. Nên tách đường **preview** trên dữ liệu khỏi đường **execute** bằng interface rõ ràng.

### Quan sát và lọc dữ liệu nhạy cảm

Không nên hiển thị toàn bộ email, token, thông tin thanh toán hoặc các tham số bí mật khi preview. Việc lệnh là dữ liệu khiến nó **dễ được ghi log hoặc tuần tự hóa**, và vì thế cũng dễ làm lộ thông tin nếu không có chính sách kiểm soát. Mẫu `describeCommand` ở trên chỉ giữ thông tin tối thiểu để minh họa.

## 9. Thứ tự lệnh và phụ thuộc nghiệp vụ

Trong kế hoạch `SaveInvoice → SendReceipt → Audit`, thứ tự mang ý nghĩa nghiệp vụ: biên nhận chỉ nên gửi **sau khi** hóa đơn đã được lưu thành công.

```mermaid
flowchart LR
  A["Kiểm tra đơn hàng"] --> B["Tạo kế hoạch"]
  B --> C["Lưu hóa đơn"]
  C --> D["Gửi biên nhận"]
  D --> E["Ghi sự kiện"]
```

`executePlan` dùng vòng `for...of` và `await` để thực hiện lệnh **tuần tự**. Nếu dùng:

```ts
await Promise.all(commands.map((command) =>
  executeCommand(command, ports),
));
```

thì nhiều lệnh có thể được khởi động đồng thời, làm mất quan hệ “lưu trước, gửi sau”. Bản thân cấu trúc danh sách lệnh **không buộc** interpreter phải thực hiện theo một chiến lược cố định; thứ tự là một phần **hợp đồng của interpreter và kế hoạch**.

Có thể song song hóa các lệnh độc lập như đọc hai báo cáo riêng biệt, nhưng phải chứng minh sự độc lập đó với cả **dữ liệu** lẫn **tác dụng phụ**. Không nên đổi `executePlan` tuần tự thành `Promise.all` chỉ vì trông nhanh hơn.

### Thực thi tuần tự không đồng nghĩa giao dịch nguyên tử

Giả sử lưu hóa đơn thành công nhưng gửi email thất bại. Interpreter đã hoàn thành lệnh đầu, còn lệnh thứ hai ném lỗi; **lệnh đầu không tự được hoàn tác**.

Vì vậy, kế hoạch nhiều lệnh không tự trở thành **transaction**. Hệ thống cần quy định một trong những cách xử lý:

- Gộp các thao tác có thể giao dịch trong cùng cơ chế giao dịch được hỗ trợ.
- Thiết kế **bước bù** (*compensation*) khi thao tác đã hoàn tất cần đảo ngược theo nghiệp vụ.
- Lưu ý định gửi ra một **outbox** để hệ thống vận chuyển thực hiện sau khi giao dịch dữ liệu chính đã được xác nhận, nếu kiến trúc có yêu cầu đó.
- Thiết kế chính sách retry và cơ chế khử trùng lặp cho các lệnh có thể được thực hiện lại.

Đó là các quyết định vận hành **sau khi có dữ liệu lệnh**, không phải điều được Functor/Monad tự giải quyết.

## 10. Retry, idempotency và lỗi thực thi

Một lệnh được mô tả trước khi chạy có thể được lưu để thực hiện lại sau sự cố. Điều này hữu ích nhưng cũng tạo câu hỏi: **nếu cùng một lệnh được chạy hai lần, kết quả có còn đúng không?**

Ví dụ gửi email hai lần thường tạo hai email; thu tiền hai lần có thể gây hậu quả nghiêm trọng. Tính chất cần kiểm tra là **idempotency**: lặp thao tác cùng một yêu cầu có bảo toàn trạng thái quan sát được mong muốn không?

Cách phổ biến là mang một **mã yêu cầu** ổn định:

```ts
type SendReceiptCommand = Readonly<{
  kind: "SendReceipt";
  recipient: string;
  orderId: string;
  idempotencyKey: string;
}>;

const command: SendReceiptCommand = {
  kind: "SendReceipt",
  recipient: "customer@example.test",
  orderId: "A02",
  idempotencyKey: "receipt:A02:v1",
};
```

Nhưng thêm `idempotencyKey` vào kiểu **chưa làm thao tác trở nên lũy đẳng**. Interpreter và dịch vụ nhận lệnh phải thực sự **lưu hoặc kiểm tra mã đó theo cơ chế đáng tin cậy**. Với mạng không ổn định, có thể xảy ra trường hợp dịch vụ đã thực hiện nhưng bên gọi chưa nhận xác nhận; retry khi đó cần quy ước để tránh nhân đôi tác dụng phụ.

### Ranh giới xử lý lỗi

Một lựa chọn minh họa dùng union lỗi ở lớp thực thi:

```ts
type ExecuteError = Readonly<{
  kind: "IO_FAILURE";
  commandKind: Command["kind"];
  cause: unknown;
}>;

type ExecuteResult =
  | Readonly<{ ok: true }>
  | Readonly<{ ok: false; error: ExecuteError }>;

async function executeSafely(
  command: Command,
  ports: Ports,
): Promise<ExecuteResult> {
  try {
    await executeCommand(command, ports);
    return { ok: true };
  } catch (cause) {
    return {
      ok: false,
      error: {
        kind: "IO_FAILURE",
        commandKind: command.kind,
        cause,
      },
    };
  }
}
```

Mẫu này thể hiện rõ lỗi ở một lệnh, nhưng **không tự phục hồi phần thao tác đã xảy ra**. Khi công bố dữ liệu lỗi ra ngoài, không nên để lộ `cause` có thể chứa thông tin nhạy cảm. Việc bắt **mọi** ngoại lệ cũng có thể che giấu lỗi lập trình; hệ thống thật cần chính sách phân loại lỗi dự kiến và lỗi bất ngờ.

## 11. Khi kết quả bước sau phụ thuộc kết quả I/O bước trước

Danh sách `Command[]` là một **kế hoạch tĩnh**: toàn bộ tham số của mọi lệnh được biết khi lập kế hoạch. Không phải luồng nghiệp vụ nào cũng như vậy.

Ví dụ: phải tạo hồ sơ trong cơ sở dữ liệu trước; dịch vụ trả về một `userId` mới; sau đó gửi lời chào có chứa `userId`. Tại thời điểm lập kế hoạch, chưa biết `userId`.

```text
Tạo người dùng (I/O)
      |
      v
Nhận userId từ dịch vụ
      |
      v
Dựa vào userId để xây thông điệp tiếp theo
      |
      v
Gửi thông điệp (I/O)
```

Một danh sách lệnh tĩnh không thể tự xác định tham số của bước sau, trừ khi:

- Dữ liệu đó được cấp sẵn hoặc có thể suy ra ở bước lập kế hoạch.
- Kế hoạch có **biến tham chiếu/kết quả** và interpreter hiểu cách liên kết chúng.
- Ta biểu diễn chương trình bằng một cấu trúc **có bước phụ thuộc** (ví dụ phép `bind`), hoặc dùng hàm điều phối chạy từng bước và tạo lệnh tiếp theo từ kết quả.

Một cách đơn giản, rõ ràng là để **imperative shell** điều phối, còn phần tính toán nghiệp vụ vẫn thuần:

```ts
type User = Readonly<{ id: string; name: string }>;

type UserPorts = Readonly<{
  createUser: (name: string) => Promise<User>;
  sendWelcome: (userId: string, message: string) => Promise<void>;
}>;

function makeWelcomeMessage(user: User): string {
  return "Xin chào " + user.name + ", mã tài khoản: " + user.id;
}

async function registerAndWelcome(
  name: string,
  ports: UserPorts,
): Promise<User> {
  const user = await ports.createUser(name);
  const message = makeWelcomeMessage(user); // Lõi thuần.
  await ports.sendWelcome(user.id, message);
  return user;
}
```

Ở đây, việc gọi cổng I/O vẫn tường minh tại ranh giới, còn `makeWelcomeMessage` không tạo tác dụng phụ. Không nên ép mọi quy trình phụ thuộc vào kết quả I/O thành `Command[]` tĩnh nếu điều đó làm mô hình rắc rối.

## 12. Task là hàm trì hoãn: một cách mô tả khác

Thay vì dữ liệu dạng `{ kind: ... }`, ta có thể tạo **một hàm chưa chạy**. Với TypeScript:

```ts
type Task<A> = () => Promise<A>;

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B,
): Task<B> {
  return async () => transform(await task());
}

function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> {
  return async () => next(await task())();
}
```

Các hàm này chỉ **tạo hàm**. Chừng nào không gọi Task kết quả, các thân `task` và `next` chưa được chạy thông qua pipeline trên:

```ts
const fetchNumber: Task<number> = async () => 21;
const doubled: Task<number> = mapTask(fetchNumber, (n) => n * 2);

const value = await doubled(); // 42
```

`mapTask` phù hợp khi bước tiếp theo biến kết quả thành một giá trị khác. `flatMapTask` phù hợp khi từ kết quả bước trước cần tạo **một Task mới**, chẳng hạn bước thứ hai phụ thuộc ID vừa đọc được.

### Task không giống cây dữ liệu lệnh

Một Task là một **giá trị hàm**. Nó có thể trì hoãn I/O, nhưng thường không thể xem bên trong để biết “nó sẽ gửi email đến đâu”. Một cây lệnh có cấu trúc thì có thể duyệt, phân tích hoặc ánh xạ sang văn bản, miễn kiểu lệnh mô tả đủ thông tin.

Chọn theo yêu cầu:

| Yêu cầu | Cách thuận lợi hơn |
| --- | --- |
| Cần **preview, kiểm tra, tuần tự hóa** kế hoạch | Dữ liệu lệnh có cấu trúc |
| Cần **trì hoãn** một phép I/O và ghép các bước theo kết quả | Task/thunk hoặc hàm điều phối |
| Cần nhiều bước tĩnh độc lập và dữ liệu đã biết | Danh sách Command + interpreter |
| Cần bước kế tiếp phụ thuộc giá trị I/O trước | Task với `flatMap` hoặc orchestration tường minh |
| Cần đổi cấu hình/phụ thuộc khi chạy | ReaderTask hoặc truyền ports vào Task |

Bất kỳ cấu trúc nào cũng cần quy định lỗi, hủy và tài nguyên. **Trì hoãn một lời gọi không tự đảm bảo lời gọi ấy an toàn khi chạy nhiều lần.**

## 13. ReaderTask: hoãn I/O và chọn phụ thuộc khi chạy

Nếu Task cần kết nối mạng, logger hoặc repository, ta có thể **truyền phụ thuộc lúc chạy**:

```ts
type ReaderTask<R, A> = (environment: R) => Promise<A>;

type Profile = Readonly<{ id: string; displayName: string }>;
type ProfilePorts = Readonly<{
  fetchProfile: (id: string) => Promise<Profile>;
}>;

function loadDisplayName(
  userId: string,
): ReaderTask<ProfilePorts, string> {
  return async (ports) => {
    const profile = await ports.fetchProfile(userId);
    return profile.displayName;
  };
}
```

Khi gọi `loadDisplayName("u1")`, ta mới **xây dựng một phép tính** và chưa gọi `fetchProfile`:

```ts
const job = loadDisplayName("u1"); // Chưa I/O.

const fake: ProfilePorts = {
  fetchProfile: async (id) => ({ id, displayName: "An" }),
};

const name = await job(fake); // "An"; chạy với cổng fake.
```

Điểm chính là **tách thời điểm xây phép tính khỏi thời điểm thực thi**, và cho phép cấp môi trường khác nhau cho cùng một phép tính. Mô hình này gần với ngữ cảnh **Reader** kết hợp **Task**; `R → Promise<A>` là một cách mô tả đơn giản chứ chưa phải hệ thống kiểm soát hiệu ứng đầy đủ.

Một hàm cổng `fetchProfile` có thể không thuần dù đối tượng `ports` được đánh dấu `Readonly`. Trừ khi có thêm bảo đảm từ triển khai, tính thuần ở đây là của **việc xây ReaderTask**, không phải của lần gọi thực thi nó.

## 14. Hợp thành lệnh bằng định luật nhưng không thần thánh hóa Monad

Trong mô hình hàm, `map` biến đổi **kết quả** của một phép tính; `flatMap`/`bind` dùng kết quả bước trước để tạo bước tiếp theo. Những cấu trúc như Task, ReaderTask hoặc một kiểu chương trình mô tả lệnh có thể hỗ trợ hợp thành theo những định luật tương ứng.

Ví dụ:

```ts
function ofTask<A>(value: A): Task<A> {
  return async () => value;
}

const program: Task<string> = flatMapTask(
  ofTask(20),
  (n) => mapTask(ofTask(n + 2), String),
);

// await program() === "22"
```

Ở mức ngữ nghĩa thuần, các thao tác này liên hệ với ba định luật Monad:

1. **Đơn vị trái:** `flatMap(of(a), f)` tương đương `f(a)`.
2. **Đơn vị phải:** `flatMap(m, of)` tương đương `m`.
3. **Kết hợp:** việc đặt ngoặc các phép `flatMap` liên tiếp không làm thay đổi ý nghĩa tính toán.

Những định luật này là công cụ suy luận, **không phải lời hứa tự động rằng tác dụng phụ có thể bị đảo thứ tự hoặc gọi lại tùy ý**. Khi I/O thực sự chạy, log, thời điểm exception, retry và tài nguyên có thể ảnh hưởng tính tương đương quan sát được.

Không cần hiện thực một *Free Monad* hoặc một hệ thống hiệu ứng trừu tượng lớn nếu chỉ có ba thao tác I/O. Một union `Command` và một interpreter tường minh đã đem lại phần lớn lợi ích về kiểm thử và khả năng xem trước. Hãy tăng độ trừu tượng khi có nhu cầu thực tế và đủ bằng chứng rằng sự phức tạp thêm vào là đáng giá.

## 15. Biểu diễn dữ liệu không tự bảo đảm bất biến

Một lệnh trông giống dữ liệu bất biến nhưng có thể chứa tham chiếu đến đối tượng còn thay đổi. Ví dụ:

```ts
type MutableInvoice = { orderId: string; amountVnd: number };

const invoice: MutableInvoice = {
  orderId: "A03",
  amountVnd: 100_000,
};

const command = {
  kind: "SaveInvoice" as const,
  invoice,
};

invoice.amountVnd = 999_999;

// Kế hoạch giờ đang trỏ tới số tiền mới!
console.log(command.invoice.amountVnd); // 999999
```

Nếu mục tiêu là **kế hoạch phản ánh trạng thái tại thời điểm lập kế hoạch**, ta cần tạo **snapshot dữ liệu** hoặc cấu trúc bất biến được bảo đảm đúng cách:

```ts
const originalForSnapshot: MutableInvoice = {
  orderId: "A03",
  amountVnd: 100_000,
};

const snapshot: Invoice = {
  orderId: originalForSnapshot.orderId,
  amountVnd: originalForSnapshot.amountVnd,
};

const stableCommand: Command = {
  kind: "SaveInvoice",
  invoice: snapshot,
};

originalForSnapshot.amountVnd = 999_999;
console.log(stableCommand.invoice.amountVnd); // 100000
```

Trong ví dụ đơn giản, hai trường nguyên thủy đã được sao chép. Với dữ liệu lồng nhau, việc copy nông không đủ; cần thiết kế cấu trúc bất biến, bản sao sâu có quy tắc rõ, hoặc chỉ giữ các ID và định nghĩa khi nào dữ liệu được đọc lại.

**`Readonly<T>` chỉ là ràng buộc kiểu nông trong TypeScript**; nó không đóng băng đối tượng ở runtime và không ngăn tham chiếu khác sửa đối tượng. Khi nói “I/O như dữ liệu”, phải xét cả **tính ổn định của dữ liệu lệnh**.

## 16. Đồng hồ, số ngẫu nhiên và môi trường bên ngoài

Không chỉ HTTP và file mới là nguồn hiệu ứng. Đọc thời gian hiện tại hoặc tạo số ngẫu nhiên cũng khiến kết quả không còn chỉ phụ thuộc vào đầu vào tường minh.

Ví dụ không thuần:

```ts
function makeRequestId(): string {
  return "request-" + Date.now();
}
```

Trong một phép tính thuần, có thể **truyền thời gian hoặc ID đã được tạo tại ranh giới**:

```ts
function buildAuditCommand(
  requestId: string,
  orderId: string,
): Command {
  return {
    kind: "Audit",
    message: "Yêu cầu " + requestId + " cho đơn " + orderId,
  };
}
```

`buildAuditCommand` không cần truy cập đồng hồ. Nếu chương trình cần ID có tính duy nhất hoặc an toàn, hãy dùng một cổng cung cấp ID thích hợp ở ranh giới; điều đó là trách nhiệm của hệ thống thực thi, không phải công thức ghép chuỗi ở ví dụ.

Khi cần thời gian thực thi chứ không phải thời gian lập kế hoạch, lệnh có thể mang **yêu cầu lấy thời gian lúc chạy**, và interpreter sẽ đọc đồng hồ. Điều quan trọng là định nghĩa **thời điểm quan sát** để tránh hai cách thực thi hiểu khác nhau về cùng một kế hoạch.

## 17. Bảo mật và quyền thực thi lệnh

Một lệnh dạng dữ liệu có thể bị tạo từ input không tin cậy. Nếu interpreter thực thi bất cứ thứ gì được gửi đến, nó có thể tạo ra bề mặt tấn công nghiêm trọng. Do đó:

- **Định nghĩa tập lệnh đóng:** kiểu union chỉ hỗ trợ những thao tác được thiết kế và kiểm soát.
- **Xác thực dữ liệu trước khi tạo hoặc thực thi lệnh:** không tin mọi giá trị được đưa vào qua JSON đã có kiểu TypeScript.
- **Kiểm tra quyền tại nơi thực thi:** quyền của người dùng có thể thay đổi giữa lúc tạo kế hoạch và lúc chạy.
- **Giới hạn tài nguyên:** số lệnh, kích thước payload, thời gian và số lần retry phải có ràng buộc.
- **Không tự dựng lệnh shell/SQL từ chuỗi không tin cậy:** dùng API và tham số hóa phù hợp.
- **Tách secrets khỏi kế hoạch có thể tuần tự hóa:** không lưu token, mật khẩu hoặc khóa truy cập ngay trong đối tượng lệnh để tiện ghi log.

Nếu một hệ thống lưu kế hoạch để chạy sau, cũng cần kiểm tra **phiên bản schema**, tính toàn vẹn của dữ liệu, quyền khi chạy và quy tắc hết hạn kế hoạch. Một lệnh hợp lệ tại thời điểm tạo **không mặc nhiên được phép chạy ở mọi thời điểm sau**.

## 18. Tính toán, điều phối và trạng thái: đặt trách nhiệm đúng chỗ

Có thể tóm tắt mô hình này bằng ba tầng:

| Tầng | Nhiệm vụ | Ví dụ |
| --- | --- | --- |
| **Quy tắc thuần** | Tính và kiểm tra dữ liệu, tạo kế hoạch | `planCheckout(order)` |
| **Mô tả hành động** | Mang ý định cùng tham số, chưa thực thi | `{ kind: "SaveInvoice", invoice }` |
| **Diễn giải/điều phối** | Chạy I/O, quản lý lỗi, thứ tự, retry, tài nguyên | `executePlan(commands, ports)` |

Điều này cũng giúp phân biệt **State** với **I/O**:

- **State** có thể được mô hình hóa bằng phép biến đổi `S → (A, S)` thuần: trả một trạng thái mới thay vì sửa trạng thái bên ngoài.
- **I/O** là hành động tương tác với môi trường thực thi: đọc mạng, ghi file, gửi email hoặc thao tác ngoại vi.
- Một phép tính có thể **vừa thay đổi trạng thái thuần vừa tạo mô tả I/O**. Ví dụ, một reducer nhận trạng thái đơn hàng và hành động người dùng, trả về trạng thái mới cùng danh sách lệnh cần thực hiện.

Ví dụ reducer:

```ts
type ScreenState = Readonly<{
  submitted: boolean;
  orderId: string;
}>;

type ScreenAction = Readonly<{ kind: "SUBMIT" }>;

type Transition = Readonly<{
  state: ScreenState;
  commands: readonly Command[];
}>;

function update(
  state: ScreenState,
  action: ScreenAction,
): Transition {
  if (action.kind !== "SUBMIT" || state.submitted) {
    return { state, commands: [] };
  }

  return {
    state: { ...state, submitted: true },
    commands: [{
      kind: "Audit",
      message: "Đã yêu cầu submit đơn " + state.orderId,
    }],
  };
}
```

`update` có thể được kiểm thử thuần; sau đó hệ thống bên ngoài thực thi `commands`. **Không nên hiểu `submitted: true` ở ví dụ là bằng chứng một thao tác mạng đã thành công**: nó chỉ biểu thị đã có yêu cầu submit theo mô hình UI. Nếu cần trạng thái “đã lưu thành công”, phải cập nhật khi interpreter trả về kết quả thành công thực sự.

Đây là cách kết nối tư duy **dữ liệu bất biến**, **cập nhật trạng thái thuần** và **hiệu ứng được điều phối**.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Cho rằng `const p = sendEmail()` chỉ mô tả I/O | Lời gọi có thể đã bắt đầu gửi | Dùng thunk hoặc command để trì hoãn |
| Cho rằng `Readonly<Command>` làm mọi payload bất biến | Tham chiếu lồng nhau vẫn có thể bị sửa | Dùng snapshot hoặc mô hình dữ liệu bất biến |
| Cho rằng danh sách lệnh tự là một giao dịch | Bước trước có thể đã hoàn tất khi bước sau lỗi | Thiết kế transaction/outbox/bù theo nghiệp vụ |
| Gộp lệnh phụ thuộc bằng `Promise.all` | Các thao tác có thể chạy sai thứ tự | Diễn giải tuần tự khi có phụ thuộc |
| Retry lệnh gửi tiền/email mà không có quy tắc chống trùng | Tác dụng phụ nhân đôi | Idempotency key và cơ chế ghi nhận thực sự |
| Chạy `dry run` nhưng vẫn gọi một phần dịch vụ thật | Thay đổi dữ liệu dù người dùng tưởng đang xem trước | Interpreter preview thuần, tách rõ với execute |
| Gắn `Task` hoặc `Monad` vào mọi hàm nhỏ | Mã khó đọc, khó debug hơn | Chỉ dùng abstraction khi giúp hợp thành và kiểm thử |
| Tạo lệnh từ dữ liệu ngoài rồi tin ngay | Nguy cơ thao tác trái quyền hoặc dữ liệu sai | Xác thực và kiểm tra quyền ở ranh giới thực thi |
| Ghi toàn bộ command chứa bí mật vào log | Rò rỉ dữ liệu | Lọc dữ liệu nhạy cảm và giới hạn quyền xem |
| Nhầm lệnh `Save` với sự kiện `Saved` | Hệ thống khác tin tác vụ đã thành công | Phát sự kiện hoàn tất chỉ sau xác nhận thực thi |
| Giữ kế hoạch tĩnh cho bước cần kết quả I/O trước | Không biết tham số bước tiếp theo | Dùng orchestration hoặc cấu trúc bind phụ thuộc |
| Cho rằng mock interpreter chứng minh hệ thống thật chạy đúng | Chưa kiểm tra kết nối và lỗi thực tế | Bổ sung kiểm thử tích hợp interpreter thật |

## 20. Bài tập tự luyện

### Bài tập 1 — Xác định thời điểm chạy

Cho:

```ts
const taskA = sendEmail();
const taskB = () => sendEmail();
```

Dòng nào đã gọi `sendEmail`? Dòng nào chỉ tạo một giá trị mô tả phép tính?

**Đáp án:** `taskA` gọi `sendEmail` ngay khi đánh giá biểu thức, nên I/O có thể bắt đầu. `taskB` mới tạo thunk; lời gọi `sendEmail` bên trong chỉ thực thi khi gọi `taskB()`.

### Bài tập 2 — Kế hoạch lệnh thuần

Viết hàm nhận `orderId` và `amountVnd`, trả một lệnh `SaveInvoice` mà không gọi cổng lưu dữ liệu.

**Đáp án tham khảo:**

```ts
function saveInvoiceCommand(
  orderId: string,
  amountVnd: number,
): Command {
  return {
    kind: "SaveInvoice",
    invoice: { orderId, amountVnd },
  };
}
```

Hàm chỉ tạo đối tượng và không có I/O. Đầu vào phải được xác thực theo hợp đồng của nơi gọi.

### Bài tập 3 — Interpreter giả

Giả sử có `commands = [SaveInvoice, SendReceipt]`. Bạn muốn kiểm thử thứ tự thực hiện mà không gửi email thật. Cách làm phù hợp là gì?

**Đáp án:** Cấp `Ports` fake có các hàm đẩy tên lệnh vào mảng `calls`; gọi `executePlan` với các cổng này; sau đó so sánh `calls` với thứ tự mong muốn. Không truyền cổng email thật trong kiểm thử thuần.

### Bài tập 4 — Vì sao một danh sách lệnh tĩnh là chưa đủ?

Một yêu cầu bắt đầu bằng `CreateUser` trả về ID do cơ sở dữ liệu sinh, rồi phải gửi tin nhắn chứa ID đó. Kế hoạch tĩnh được tạo trước có thể tự điền ID không?

**Đáp án:** Không, nếu ID chỉ xuất hiện sau I/O và kế hoạch không có cơ chế tham chiếu kết quả. Cần interpreter biết cách liên kết giá trị, cấu trúc chương trình hỗ trợ `bind`, hoặc lớp điều phối chạy bước trước rồi tạo bước sau.

### Bài tập 5 — Lỗi một phần

`SaveInvoice` thành công nhưng `SendReceipt` thất bại. Lời gọi `executePlan` tuần tự có tự hoàn tác thao tác lưu không?

**Đáp án:** Không. `await` chỉ đảm bảo thứ tự thực thi; không tạo transaction. Hệ thống phải định nghĩa cơ chế bù, outbox, retry hoặc xử lý thủ công phù hợp.

### Bài tập 6 — Readonly có đủ chưa?

Một lệnh giữ tham chiếu đến đối tượng hóa đơn, sau đó nơi khác sửa số tiền trên đối tượng gốc. Kế hoạch có còn giữ số tiền lúc tạo không?

**Đáp án:** Không chắc; tham chiếu có thể thấy giá trị đã bị sửa. `Readonly` ở cấp kiểu không đóng băng runtime. Nên dùng snapshot và cấu trúc bất biến phù hợp, đặc biệt với dữ liệu lồng nhau.

### Bài tập 7 — Phân biệt Task với Command

Cho `const job = () => fetchProfile("u1")` và `const cmd = { kind: "ReadProfile", id: "u1" }`. Cái nào có thể xem trực tiếp loại thao tác mà không thực thi mã, cái nào là hàm trì hoãn?

**Đáp án:** `cmd` là dữ liệu lệnh có trường `kind` và `id`, nên có thể kiểm tra cấu trúc. `job` là hàm trì hoãn, muốn thực hiện thì gọi; nội dung hàm không phải dữ liệu có cấu trúc để interpreter tùy ý phân tích.

### Bài tập 8 — Retry an toàn

Một lệnh thanh toán có thể đã thành công tại cổng thanh toán nhưng phản hồi bị mất. Có nên retry ngay một lệnh mới, không có mã nhận diện ổn định không?

**Đáp án:** Không. Nguy cơ tính tiền hai lần. Cần hợp đồng idempotency hoặc cơ chế đối soát trạng thái của cổng thanh toán. Chỉ ghi `idempotencyKey` vào dữ liệu lệnh chưa đủ nếu dịch vụ thực thi không dùng nó.

### Bài tập 9 — Chọn cách đơn giản

Một script nhỏ đọc một file và in số dòng; không cần lưu kế hoạch, chạy lại hoặc đổi interpreter. Có nên tạo một bộ `Command` và `Free Monad` tổng quát?

**Gợi ý đáp án:** Thường không. Một hàm có cổng đọc file được tiêm vào hoặc một lớp shell nhỏ đã đủ rõ ràng. Trừu tượng hóa nên giải quyết nhu cầu thực, không phải mục tiêu tự thân.

## 21. Ghi nhớ

**Mô tả thao tác I/O như dữ liệu trước khi thực thi** giúp phân biệt **ý định** với **tác động đã xảy ra**. Lõi thuần tạo kế hoạch, còn interpreter ở ranh giới ứng dụng quyết định khi nào và cách nào gọi dịch vụ thật. Cách tách này hỗ trợ kiểm thử không dùng mạng, tạo bản xem trước và làm rõ trách nhiệm lỗi.

Dữ liệu lệnh có cấu trúc thuận lợi khi cần **quan sát, phân tích hoặc lưu kế hoạch**; Task/thunk phù hợp khi cần **trì hoãn rồi hợp thành các phép tính**, đặc biệt khi bước sau phụ thuộc kết quả bước trước. Nhưng không mô hình nào tự bảo đảm lũy đẳng, transaction, bất biến sâu, bảo mật, hủy hoặc xử lý retry đúng. Hãy giữ phần quyết định nghiệp vụ càng thuần và tường minh càng tốt, đồng thời xem quá trình thực thi I/O là một **ranh giới có hợp đồng riêng** về thứ tự, lỗi, tài nguyên và quyền hạn.
