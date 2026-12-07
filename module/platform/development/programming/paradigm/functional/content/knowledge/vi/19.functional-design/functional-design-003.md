# Trả về danh sách hành động cần thực hiện thay vì thực hiện ngay

Trong nhiều ứng dụng, một quyết định nghiệp vụ dẫn đến nhiều hành động: lưu đơn hàng, phát sự kiện, gửi email, ghi nhật ký hoặc cập nhật một hệ thống bên ngoài. Cách viết trực tiếp thường trộn **ra quyết định** và **thực hiện tác dụng phụ** trong cùng một hàm. Khi đó, muốn biết chương trình *định làm gì* phải chạy cả những lời gọi I/O; việc kiểm thử, xem lại quy tắc hoặc mô phỏng tình huống trở nên khó hơn.

Một cách thiết kế theo phong cách lập trình hàm là **trả về kế hoạch gồm những hành động cần thực hiện dưới dạng dữ liệu**, sau đó để một thành phần riêng **diễn giải và thực thi** kế hoạch ấy. Hàm lập kế hoạch có thể là *pure function*: cùng dữ liệu đầu vào ổn định cho cùng kế hoạch, không tự ghi cơ sở dữ liệu hay gửi thông báo.

Bài thuộc chương **Thiết kế bằng hàm** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ kết nối tư duy pure function, dữ liệu bất biến, hàm bậc cao, hợp thành và suy luận về tác dụng phụ để hiểu cách tách **functional core – imperative shell**. Mục tiêu không phải biến mọi chương trình thành một hệ thống lệnh phức tạp, mà là biết **khi nào việc mô tả hành động trước khi thực hiện tạo ra giá trị thực tế**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **quyết định nghiệp vụ**, **mô tả hành động (command)**, **thực thi hành động** và **sự kiện đã xảy ra (event)**.
2. Thiết kế một hàm thuần túy nhận dữ liệu, chính sách và ngữ cảnh đã chụp, rồi trả về **Plan** hoặc **Rejected**.
3. Biểu diễn danh sách hành động bằng **discriminated union** trong TypeScript và xây dựng **interpreter** xử lý từng loại hành động.
4. Kiểm thử kế hoạch mà không cần mạng, cơ sở dữ liệu, đồng hồ thực hoặc dịch vụ email.
5. Lý giải thứ tự tác dụng phụ, lỗi giữa chừng, retry, idempotency và giới hạn giao dịch khi thực thi nhiều hành động.
6. Biết khi nào nên dùng **dữ liệu mô tả lệnh**, khi nào nên dùng **thunk/Task**, và khi nào lời gọi dịch vụ trực tiếp sẽ đơn giản hơn.

## 1. Vấn đề của việc quyết định và thực hiện trong cùng một hàm

Xét một hàm xử lý đơn hàng theo cách mệnh lệnh:

~~~ts
type OrderInput = Readonly<{
  id: string;
  email: string;
  subtotalCents: bigint;
}>;

type OrderService = Readonly<{
  save: (order: OrderInput) => Promise<void>;
  sendConfirmation: (email: string, orderId: string) => Promise<void>;
}>;

async function placeOrderDirect(
  order: OrderInput,
  service: OrderService,
): Promise<boolean> {
  if (order.id.trim() === "" || order.subtotalCents < 0n) {
    return false;
  }

  await service.save(order);
  await service.sendConfirmation(order.email, order.id);
  return true;
}
~~~

Ví dụ đã truyền service qua tham số, vì thế **phụ thuộc không bị ẩn**. Tuy nhiên, hàm vẫn đồng thời làm hai việc: kiểm tra tính hợp lệ và thực hiện I/O. Muốn kiểm thử một quy tắc đơn giản như “tổng tiền âm thì không lưu” phải cấp một service giả hoặc theo dõi lệnh gọi.

Các câu hỏi sẽ xuất hiện khi hệ thống lớn hơn:

- Làm sao xem trước **những thao tác sẽ chạy** mà không thật sự gửi email?
- Làm sao so sánh hai phiên bản quy tắc bằng những **kế hoạch đầu ra**?
- Nếu **save thành công nhưng gửi email thất bại**, kết quả boolean có nói rõ trạng thái thực tế không?
- Khi có thêm tác vụ ghi audit, phát sự kiện và gửi thông báo, làm sao biết **thứ tự và điều kiện thực thi**?
- Nếu muốn có chế độ **dry-run**, có bắt buộc giả lập toàn bộ service không?

Ta có thể giải quyết một phần các vấn đề ấy bằng cách để phần nghiệp vụ **trả về ý định hành động như dữ liệu**, còn một lớp khác chịu trách nhiệm thực hiện.

## 2. Tư duy hai giai đoạn: lập kế hoạch và thực thi

~~~mermaid
flowchart TD
    A["Dữ liệu + chính sách + snapshot đầu vào"] --> B["Pure planner"]
    B --> C{"Quyết định"}
    C -->|"Bị từ chối"| D["Rejected: lý do"]
    C -->|"Được chấp nhận"| E["Plan: danh sách hành động"]
    E --> F["Interpreter / imperative shell"]
    F --> G["Repository / email / I/O"]
    G --> H["Kết quả thực thi hoặc lỗi"]
~~~

### Giai đoạn 1: lập kế hoạch (planning)

Hàm lập kế hoạch nhận các giá trị đầu vào tường minh, áp dụng quy tắc nghiệp vụ và trả kết quả như:

~~~text
planOrder(input, policy, snapshot)
  -> Rejected(reason)
  hoặc
  -> Planned([
       SaveOrder(...),
       SendConfirmation(...)
     ])
~~~

**Planned không có nghĩa đã lưu đơn hoặc đã gửi email.** Nó chỉ nói rằng theo dữ kiện và chính sách được cung cấp, đây là những hành động mà hệ thống *đề xuất cần thực hiện*.

### Giai đoạn 2: diễn giải (interpretation/execution)

Interpreter nhận kế hoạch, tìm đúng adapter và thực hiện hành động:

~~~text
SaveOrder(order)          -> repository.save(order)
SendConfirmation(message) -> mailer.send(message)
~~~

Đây là **imperative shell**, có thể truy cập I/O, phát sinh lỗi, cần retry và quản lý tài nguyên. Việc tách giai đoạn giúp phần quyết định dễ kiểm tra, nhưng **không làm tác dụng phụ biến mất**.

### Phân biệt các thuật ngữ

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Decision** | Kết luận từ quy tắc và đầu vào | Đơn hợp lệ hoặc từ chối vì tổng tiền âm |
| **Command/Action** | Mô tả việc muốn hệ thống thực hiện | SaveOrder |
| **Plan** | Một hoặc nhiều command cùng thứ tự/quan hệ phụ thuộc | [SaveOrder, SendConfirmation] |
| **Interpreter** | Thành phần hiểu command và gọi adapter thật | repository.save(...) |
| **Event** | Thông tin về điều **đã xảy ra** theo định nghĩa của hệ thống | OrderSaved sau khi lưu thành công |

**Command không phải event.** “Hãy lưu đơn” là một yêu cầu; “Đơn đã được lưu” là một khẳng định về sự kiện đã xảy ra. Không phát OrderSaved chỉ vì planner đã sinh ra SaveOrder.

## 3. Biểu diễn kế hoạch dưới dạng dữ liệu có kiểu

Trong TypeScript, **discriminated union** giúp liệt kê những loại hành động mà ứng dụng cho phép. Mỗi loại mang đúng dữ liệu cần để thực hiện.

~~~ts
type PersistedOrder = Readonly<{
  id: string;
  email: string;
  subtotalCents: bigint;
  createdAtMs: number;
}>;

type Action =
  | Readonly<{
      type: "save-order";
      order: PersistedOrder;
    }>
  | Readonly<{
      type: "send-confirmation";
      orderId: string;
      to: string;
    }>;

type Plan = Readonly<{
  actions: readonly Action[];
}>;
~~~

Một kế hoạch hợp lệ về mặt **kiểu** có thể là:

~~~ts
const samplePlan: Plan = {
  actions: [
    {
      type: "save-order",
      order: {
        id: "ORD-101",
        email: "customer@example.test",
        subtotalCents: 125_000n,
        createdAtMs: 1_900_000_000_000,
      },
    },
    {
      type: "send-confirmation",
      orderId: "ORD-101",
      to: "customer@example.test",
    },
  ],
};
~~~

Ưu điểm của biểu diễn bằng dữ liệu:

- Có thể **xem, so sánh hoặc kiểm thử** trước khi hành động xảy ra.
- Có thể tạo một **interpreter thử nghiệm** chỉ ghi nhận lệnh, thay vì thực hiện I/O.
- Các loại hành động có tên và dữ liệu cần thiết được diễn đạt rõ.
- Có thể phân tích kế hoạch để kiểm tra **thứ tự**, **những quyền cần thiết** hoặc **những hành động bị cấm**.

Điều này không có nghĩa mọi kế hoạch đều an toàn để ghi vào JSON. Ví dụ chứa **bigint** không được JSON.stringify trực tiếp trong JavaScript. Muốn lưu hoặc truyền qua mạng phải có **schema, phiên bản và quy tắc mã hóa riêng**, tránh làm mất độ chính xác; dữ liệu nhạy cảm trong lệnh cũng cần được bảo vệ.

## 4. Viết pure planner cho một đơn hàng

Ta xây dựng một ví dụ hoàn chỉnh: nếu dữ liệu hợp lệ, ứng dụng cần **lưu đơn**, sau đó **gửi email xác nhận**. Với đơn không hợp lệ, không hành động nào được thực hiện.

### 4.1. Đầu vào và chính sách

~~~ts
type CheckoutInput = Readonly<{
  id: string;
  email: string;
  lines: readonly Readonly<{
    sku: string;
    quantity: number;
    unitPriceCents: bigint;
  }>[];
}>;

type CheckoutPolicy = Readonly<{
  maxLineItems: number;
  maxQuantityPerLine: number;
}>;

type PlanningContext = Readonly<{
  nowMs: number;
}>;

type PlanningResult =
  | Readonly<{
      type: "rejected";
      reasons: readonly string[];
    }>
  | Readonly<{
      type: "planned";
      plan: Plan;
    }>;
~~~

Đầu vào chứa những giá trị đủ để planner ra quyết định. **nowMs** đã được lớp ngoài đọc/chụp sẵn, nên planner không phải gọi đồng hồ hệ thống. **id** đã được cung cấp; planner không phải gọi bộ sinh ID có trạng thái hoặc ngẫu nhiên.

Trong ứng dụng thực tế, nhiều trường có thể đến từ các nguồn khác nhau: tồn kho, phiên bản chính sách, quyền thao tác hoặc tình trạng thanh toán. Khi cần những dữ kiện ấy, lớp ngoài phải đọc và truyền **snapshot hoặc dữ liệu đã được xác thực**, thay vì cho planner ngầm gọi cơ sở dữ liệu.

### 4.2. Trả về kết quả và các hành động

~~~ts
function planCheckout(
  input: CheckoutInput,
  policy: CheckoutPolicy,
  context: PlanningContext,
): PlanningResult {
  const reasons: string[] = [];

  if (input.id.trim() === "") {
    reasons.push("Mã đơn hàng không được để trống");
  }
  if (input.email.trim() === "" || !input.email.includes("@")) {
    reasons.push("Email không hợp lệ");
  }
  if (input.lines.length === 0) {
    reasons.push("Đơn hàng phải có ít nhất một dòng");
  }
  if (input.lines.length > policy.maxLineItems) {
    reasons.push("Vượt số dòng hàng cho phép");
  }
  if (
    !Number.isSafeInteger(policy.maxLineItems) ||
    policy.maxLineItems <= 0 ||
    !Number.isSafeInteger(policy.maxQuantityPerLine) ||
    policy.maxQuantityPerLine <= 0
  ) {
    reasons.push("Chính sách số lượng không hợp lệ");
  }
  if (!Number.isFinite(context.nowMs)) {
    reasons.push("Thời điểm tạo đơn không hợp lệ");
  }

  for (const line of input.lines) {
    if (
      line.sku.trim() === "" ||
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      line.quantity > policy.maxQuantityPerLine ||
      line.unitPriceCents < 0n
    ) {
      reasons.push("Có dòng hàng không hợp lệ");
    }
  }

  if (reasons.length > 0) {
    return { type: "rejected", reasons };
  }

  const subtotalCents = input.lines.reduce(
    (sum, line) =>
      sum + BigInt(line.quantity) * line.unitPriceCents,
    0n,
  );

  const order: PersistedOrder = {
    id: input.id,
    email: input.email.trim(),
    subtotalCents,
    createdAtMs: context.nowMs,
  };

  return {
    type: "planned",
    plan: {
      actions: [
        { type: "save-order", order },
        {
          type: "send-confirmation",
          orderId: order.id,
          to: order.email,
        },
      ],
    },
  };
}
~~~

**Hàm planCheckout không gọi repository, không gửi email, không lấy thời gian và không ghi log.** Với các giá trị đầu vào bất biến và cùng nội dung, nó tạo ra kết quả tương đương về giá trị. Danh sách reasons được xây dựng bằng cập nhật biến **cục bộ**, nhưng không thoát ra ngoài trước khi hàm hoàn tất; kiểu kết quả chỉ cho phép đọc danh sách. Việc dùng biến cục bộ không tự biến một hàm thành hàm có tác dụng phụ quan sát được.

Phép kiểm tra email chỉ để minh họa, không phải bộ xác thực email hoàn chỉnh. Một hệ thống đặt hàng thực tế còn cần xác thực tiền tệ, đơn giá, sản phẩm, số lượng, quyền người dùng, tồn kho, tính hợp lệ của ID và các quy tắc chống gian lận.

### 4.3. Xem kết quả mà chưa thực thi

~~~ts
const input: CheckoutInput = {
  id: "ORD-101",
  email: "customer@example.test",
  lines: [
    { sku: "BOOK", quantity: 2, unitPriceCents: 60_000n },
    { sku: "PEN", quantity: 1, unitPriceCents: 5_000n },
  ],
};

const policy: CheckoutPolicy = {
  maxLineItems: 5,
  maxQuantityPerLine: 10,
};

const context: PlanningContext = {
  nowMs: 1_900_000_000_000,
};

const decision = planCheckout(input, policy, context);

if (decision.type === "planned") {
  console.log(decision.plan.actions.map(a => a.type));
  // ["save-order", "send-confirmation"]
}
~~~

Đến thời điểm này **chưa có đơn nào được lưu**, dù kế hoạch có một hành động tên là save-order. Kết quả trả về là **dữ liệu mô tả ý định**, không phải kết quả thực thi.

### 4.4. Nhánh từ chối không tạo hành động

~~~ts
const rejected = planCheckout(
  {
    id: "ORD-BAD",
    email: "wrong-address",
    lines: [],
  },
  policy,
  context,
);

if (rejected.type === "rejected") {
  console.log(rejected.reasons);
  // ["Email không hợp lệ", "Đơn hàng phải có ít nhất một dòng"]
}
~~~

Ở đây **rejected** không chứa một Plan. Người gọi không có lý do chạy interpreter. Kiểu tổng có trường phân biệt làm rõ rằng **được phép lập kế hoạch** và **bị từ chối** là hai trạng thái khác nhau.

## 5. Interpreter: biến dữ liệu hành động thành I/O

Hàm planner có nhiệm vụ **chọn việc cần làm**. Interpreter nhận các action và gọi adapter thật.

### 5.1. Định nghĩa các khả năng cần thiết

~~~ts
type OrderRepository = Readonly<{
  save: (order: PersistedOrder) => Promise<void>;
}>;

type ConfirmationMailer = Readonly<{
  send: (message: Readonly<{
    orderId: string;
    to: string;
  }>) => Promise<void>;
}>;

type ExecutorDependencies = Readonly<{
  orders: OrderRepository;
  mailer: ConfirmationMailer;
}>;
~~~

Các interface mô tả **năng lực**, không chỉ định phải dùng SQL, HTTP hay thư viện email nào. Nơi khởi tạo ứng dụng (**composition root**) cấp các adapter phù hợp. Dịch vụ được truyền tường minh giúp interpreter dễ kiểm thử, nhưng bản thân interpreter vẫn là **hàm có tác dụng phụ**.

### 5.2. Thực thi tuần tự với switch

~~~ts
function assertNever(value: never): never {
  throw new Error("Loại hành động chưa được hỗ trợ: " + String(value));
}

async function executePlan(
  plan: Plan,
  deps: ExecutorDependencies,
): Promise<void> {
  for (const action of plan.actions) {
    switch (action.type) {
      case "save-order":
        await deps.orders.save(action.order);
        break;

      case "send-confirmation":
        await deps.mailer.send({
          orderId: action.orderId,
          to: action.to,
        });
        break;

      default:
        assertNever(action);
    }
  }
}
~~~

Các hành động được thực hiện **theo đúng thứ tự xuất hiện** trong danh sách. Dòng **await** có nghĩa interpreter chờ từng hành động hoàn tất trước khi chuyển sang hành động tiếp theo. Nếu **orders.save** ném lỗi hoặc trả Promise bị từ chối, vòng lặp dừng và **send-confirmation không được chạy**.

Hàm assertNever giúp trình kiểm tra kiểu phát hiện trường hợp bổ sung một loại Action mới nhưng chưa thêm nhánh xử lý tương ứng trong switch, với giả định kiểu union được kiểm tra đầy đủ. Nó không thay thế kiểm tra dữ liệu từ nguồn không đáng tin cậy tại runtime.

### 5.3. Orchestrator nối hai giai đoạn

~~~ts
type HandleResult =
  | Readonly<{
      type: "rejected";
      reasons: readonly string[];
    }>
  | Readonly<{
      type: "executed";
      orderId: string;
    }>;

async function handleCheckout(
  input: CheckoutInput,
  policy: CheckoutPolicy,
  context: PlanningContext,
  deps: ExecutorDependencies,
): Promise<HandleResult> {
  const decision = planCheckout(input, policy, context);

  if (decision.type === "rejected") {
    return decision;
  }

  await executePlan(decision.plan, deps);

  return { type: "executed", orderId: input.id };
}
~~~

Ở ví dụ này, nhánh **executed** chỉ được trả về sau khi cả hai thao tác trong kế hoạch hoàn tất **theo hợp đồng của adapter**. Nếu I/O thất bại, lời gọi handleCheckout bị từ chối qua Promise; nó **không báo thành công giả**.

Trong ứng dụng thực tế, nên xác định kỹ “đã thực thi” nghĩa là gì: adapter mailer có thể chỉ nhận yêu cầu vào hàng đợi, chứ không bảo đảm email đã đến hộp thư người nhận. Đặt tên kết quả theo **đảm bảo thật của hệ thống**, thay vì suy từ việc gọi hàm.

## 6. Kiểm thử ở hai ranh giới khác nhau

Điểm mạnh của việc “trả về hành động” là có thể **kiểm tra quy tắc mà không cần chạy hành động**.

### 6.1. Kiểm thử planner bằng giá trị

~~~ts
function testPlanner(): void {
  const decision = planCheckout(input, policy, context);
  console.assert(decision.type === "planned");

  if (decision.type !== "planned") {
    throw new Error("Kỳ vọng có kế hoạch");
  }

  console.assert(decision.plan.actions.length === 2);
  console.assert(decision.plan.actions[0]?.type === "save-order");
  console.assert(decision.plan.actions[1]?.type === "send-confirmation");

  const first = decision.plan.actions[0];
  if (first?.type === "save-order") {
    console.assert(first.order.subtotalCents === 125_000n);
    console.assert(first.order.createdAtMs === context.nowMs);
  }
}
~~~

Với kiểm thử thuần, ta có thể tạo nhiều bộ dữ liệu vào: đơn trống, số lượng không hợp lệ, email sai, đơn đúng ngưỡng, chính sách khác nhau. Ta không cần khởi động server, kết nối database hoặc gửi email.

### 6.2. Kiểm thử interpreter với fake adapter

~~~ts
async function testInterpreter(): Promise<void> {
  const calls: string[] = [];

  const fakeDeps: ExecutorDependencies = {
    orders: {
      save: async order => {
        calls.push("save:" + order.id);
      },
    },
    mailer: {
      send: async message => {
        calls.push("email:" + message.orderId);
      },
    },
  };

  const decision = planCheckout(input, policy, context);
  if (decision.type !== "planned") {
    throw new Error("Dữ liệu kiểm thử phải hợp lệ");
  }

  await executePlan(decision.plan, fakeDeps);

  console.assert(
    JSON.stringify(calls) ===
    JSON.stringify(["save:ORD-101", "email:ORD-101"]),
  );
}
~~~

Fake adapter ghi lại **những lời gọi sẽ xảy ra ở biên I/O**, cho phép xác minh thứ tự và số lần thực hiện. Đây là kiểm thử về **interpreter**, tách khỏi kiểm thử về **lập kế hoạch**.

### 6.3. Kiểm thử lỗi giữa chừng

~~~ts
async function testStopOnSaveFailure(): Promise<void> {
  let emailCalls = 0;

  const failingDeps: ExecutorDependencies = {
    orders: {
      save: async () => {
        throw new Error("Database unavailable");
      },
    },
    mailer: {
      send: async () => {
        emailCalls += 1;
      },
    },
  };

  const decision = planCheckout(input, policy, context);
  if (decision.type !== "planned") {
    throw new Error("Dữ liệu kiểm thử phải hợp lệ");
  }

  let failed = false;
  try {
    await executePlan(decision.plan, failingDeps);
  } catch {
    failed = true;
  }

  console.assert(failed);
  console.assert(emailCalls === 0);
}
~~~

Kiểm thử này chứng minh **interpreter tuần tự đang dừng ở bước lưu thất bại**, nhưng không chứng minh toàn bộ thao tác có tính nguyên tử. Cần phân biệt hai điều đó khi phân tích lỗi.

### 6.4. Chế độ xem trước (dry-run) thực sự

Vì Plan là dữ liệu, UI hoặc CLI có thể xem **loại lệnh** trước khi thực thi:

~~~ts
function explainPlan(plan: Plan): readonly string[] {
  return plan.actions.map(action => {
    switch (action.type) {
      case "save-order":
        return "Lưu đơn " + action.order.id;
      case "send-confirmation":
        return "Gửi xác nhận cho đơn " + action.orderId;
      default:
        return assertNever(action);
    }
  });
}

if (decision.type === "planned") {
  console.log(explainPlan(decision.plan));
  // ["Lưu đơn ORD-101", "Gửi xác nhận cho đơn ORD-101"]
}
~~~

Hàm explainPlan không chạy I/O. Lưu ý **không in toàn bộ đối tượng action** nếu nó có email, token, địa chỉ, thông tin thanh toán hoặc dữ liệu nhạy cảm. Chế độ dry-run phải có chính sách che dữ liệu và phân quyền phù hợp.

## 7. Danh sách hành động có thứ tự không phải một giao dịch

Một vấn đề quan trọng: kế hoạch gồm hai hành động không có nghĩa hai hành động sẽ **cùng thành công hoặc cùng thất bại**.

~~~text
Plan = [SaveOrder, SendConfirmation]

Trường hợp A:
  SaveOrder thành công
  SendConfirmation thành công
  -> Hoàn tất theo hợp đồng

Trường hợp B:
  SaveOrder thất bại
  -> Dừng trước SendConfirmation

Trường hợp C:
  SaveOrder thành công
  SendConfirmation thất bại
  -> Đơn có thể đã được lưu, nhưng email chưa gửi được
~~~

Trong trường hợp C, chạy lại toàn bộ kế hoạch có thể tạo **lần ghi trùng** hoặc **email trùng**, tùy adapter. Không thể kết luận “thất bại thì mọi việc được hoàn tác” chỉ từ việc có một danh sách action.

### 7.1. Retry và idempotency

**Idempotency** là tính chất thực hiện cùng một hành động nhiều lần mà hiệu quả cuối được thiết kế tương đương với thực hiện một lần, theo quan hệ quan sát của hệ thống.

Ví dụ:

- SaveOrder với orderId có thể là **upsert có kiểm tra phiên bản**, hoặc từ chối tạo trùng ID.
- SendConfirmation có thể dùng **khóa chống gửi trùng** để tránh tạo hai yêu cầu gửi email cho cùng sự kiện nghiệp vụ.
- ChargePayment có thể yêu cầu **idempotency key** do tầng thanh toán quy định; không bao giờ mặc định gọi lại là an toàn.

Một lệnh có cùng ID không tự biến adapter thành idempotent; điều đó phải được **triển khai và kiểm thử ở ranh giới I/O**.

### 7.2. Khi cần ranh giới giao dịch

Nếu có nhiều thay đổi trạng thái trên cùng cơ sở dữ liệu, có thể cần gom chúng trong **một transaction**. Nếu phải thực hiện cả thay đổi database và gửi mạng, một transaction database thường **không thể nguyên tử hóa email ngoài hệ thống**.

Một phương án phù hợp trong nhiều hệ thống là **transactional outbox**:

~~~text
Trong transaction database:
    Lưu đơn
    Ghi bản ghi outbox "Cần gửi xác nhận"
    COMMIT

Sau commit:
    Worker đọc outbox
    Gửi thông báo
    Đánh dấu đã xử lý / thực hiện retry
~~~

Outbox giảm nguy cơ “đơn đã lưu nhưng thông điệp cần gửi bị mất” khi triển khai đúng, nhưng **không mặc nhiên bảo đảm email được gửi đúng một lần**. Người tiêu thụ và thao tác gửi vẫn cần chiến lược idempotency, xử lý lỗi và giám sát.

Một hệ thống dùng outbox có thể để planner trả lệnh **StoreOrderAndOutbox** thay cho hai lệnh SaveOrder và SendConfirmation trực tiếp, rồi interpreter dùng một adapter có transaction. Đây là ví dụ cách **ngữ nghĩa của action phải phản ánh ranh giới đảm bảo thực tế**, không chỉ đẹp về cấu trúc dữ liệu.

### 7.3. Plan có thể lỗi thời

Giả sử planner tính rằng còn đủ hàng tại thời điểm T1, nhưng trước khi interpreter ghi vào database tại T2, một đơn khác đã mua hết hàng. Kế hoạch được tính đúng theo snapshot T1 **không bảo đảm** điều kiện còn đúng lúc thực thi.

Vì vậy, khi có cạnh tranh đồng thời, interpreter hoặc tầng lưu trữ cần:

- Kiểm tra **phiên bản**, điều kiện ghi hoặc ràng buộc transaction.
- Có cơ chế **phát hiện xung đột** và cập nhật quyết định tương ứng.
- Tránh cho phép người dùng tự thay đổi action nhằm bỏ qua kiểm tra quyền hoặc giới hạn nghiệp vụ.

Tách kế hoạch và thực thi giúp quy tắc dễ nhìn hơn, **không thay thế tính nhất quán và kiểm soát đồng thời**.

## 8. Command, event, state transition và audit

Các khái niệm này thường xuất hiện cùng nhau nhưng có vai trò khác nhau:

~~~text
State trước + Input
         |
         v
  Pure decision
         |
         +--> State mới đề xuất
         |
         +--> Commands cần thực hiện
         |
         +--> Events có thể phát sinh sau khi hành động thành công
~~~

### 8.1. Lệnh là ý định, sự kiện là điều đã được xác nhận

Ví dụ:

~~~ts
type Commands =
  | Readonly<{ type: "reserve-stock"; sku: string; quantity: number }>
  | Readonly<{ type: "publish-message"; topic: string; payload: string }>;

type DomainEvent =
  | Readonly<{ type: "stock-reserved"; sku: string; quantity: number }>
  | Readonly<{ type: "message-published"; topic: string }>;
~~~

ReserveStock yêu cầu đặt trước tồn kho. StockReserved chỉ nên đại diện cho một sự kiện được hệ thống xác nhận theo quy tắc đã định. Planner có thể đề xuất ReserveStock, nhưng không được khẳng định tồn kho đã được đặt trước khi adapter thực hiện thành công.

### 8.2. Kế hoạch là một loại dữ liệu có thể kiểm toán

Nếu Plan không chứa bí mật và có định dạng ổn định, hệ thống có thể lưu một bản ghi **quyết định dự kiến** để kiểm tra: với dữ liệu đầu vào phiên bản X, chính sách Y, ứng dụng đã đề xuất thao tác Z. Tuy nhiên, bản ghi ấy **khác với nhật ký thực thi** cho biết thao tác nào đã bắt đầu, thành công hoặc thất bại.

Một hệ thống cần audit nghiêm túc thường lưu **cả quyết định lẫn kết quả từng bước**, có định danh yêu cầu, phiên bản quy tắc và xử lý dữ liệu nhạy cảm đúng chính sách.

### 8.3. Kiểu action càng rõ, quyền thực thi càng dễ kiểm soát

Một union như SaveOrder | SendConfirmation cho phép review chính xác những thao tác có thể xuất hiện. Ngược lại, một action kiểu **run-arbitrary-command** chứa câu lệnh hệ điều hành có thể biến interpreter thành bộ thực thi lệnh nguy hiểm nếu dữ liệu đầu vào không đáng tin cậy.

Do đó, action nên là **các khả năng nghiệp vụ có kiểu hẹp**, đi qua kiểm tra quyền và xác thực dữ liệu tại boundary. Không thực thi máy móc một Plan được gửi từ client chỉ vì nó khớp một kiểu TypeScript; kiểu TypeScript không tự xác thực JSON ở runtime.

## 9. Kế hoạch là dữ liệu hay danh sách hàm?

Có hai cách trì hoãn thao tác dễ bị nhầm:

### 9.1. Command dưới dạng dữ liệu

~~~ts
type LogAction = Readonly<{
  type: "write-log";
  message: string;
}>;

const logPlan: readonly LogAction[] = [
  { type: "write-log", message: "Bắt đầu" },
  { type: "write-log", message: "Hoàn tất" },
];
~~~

Chưa có log nào được ghi. Các lệnh là **dữ liệu thông thường** có thể xem, lọc, đo đếm và kiểm thử mà không cần chạy chúng.

### 9.2. Thunk/Task dưới dạng công việc chưa chạy

~~~ts
type Task<A> = () => Promise<A>;

function createLogTask(
  write: (message: string) => Promise<void>,
  message: string,
): Task<void> {
  return () => write(message);
}
~~~

Tạo Task bằng **createLogTask(write, "Bắt đầu")** chưa gọi write. Nhưng Task giữ một **closure** tham chiếu đến write, và thường không thể lưu hoặc kiểm tra nội dung thao tác như một command thuần dữ liệu. Đây vẫn có thể là lựa chọn tốt khi chỉ cần **trì hoãn và hợp thành công việc**.

| Tiêu chí | Plan dạng command-data | Task dạng hàm |
| --- | --- | --- |
| Mô tả trước khi chạy | Rõ ràng qua trường type và payload | Qua hành vi của closure |
| Kiểm tra dự kiến | Dễ duyệt và kiểm tra dữ liệu | Thường phải gọi qua fake adapter |
| Trì hoãn I/O | Có, cho đến khi interpreter chạy | Có, nếu thân hàm chưa được gọi |
| Lưu/phiên bản hóa | Có thể, nếu thiết kế serializer/schema | Closure nhìn chung không serialize được |
| Thêm loại thao tác | Cần cập nhật action union và interpreter | Có thể truyền một hàm mới |
| Trừu tượng hóa | Cần planner + interpreter | Ít tầng hơn cho công việc đơn giản |

**Monad, Functor hay Applicative không đồng nghĩa với “trả danh sách command”.** Các cấu trúc ấy nói về cách biến đổi và hợp thành phép tính có ngữ cảnh. Một Plan dạng command-data có thể kết hợp cùng các cấu trúc đó, nhưng bản thân việc tạo một mảng action **không tự khiến mảng này trở thành một mô hình hiệu ứng đầy đủ**.

## 10. Hợp thành những kế hoạch nhỏ

Khi các quyết định độc lập có thể tạo ra những danh sách hành động, ta có thể kết hợp chúng.

~~~ts
function concatenatePlans(
  left: Plan,
  right: Plan,
): Plan {
  return {
    actions: [...left.actions, ...right.actions],
  };
}

const savePlan: Plan = {
  actions: [
    {
      type: "save-order",
      order: {
        id: "ORD-200",
        email: "customer@example.test",
        subtotalCents: 50_000n,
        createdAtMs: 1_900_000_000_000,
      },
    },
  ],
};

const emailPlan: Plan = {
  actions: [
    {
      type: "send-confirmation",
      orderId: "ORD-200",
      to: "customer@example.test",
    },
  ],
};

const combined = concatenatePlans(savePlan, emailPlan);
~~~

Nối danh sách có tính **kết hợp** (*associativity*):

~~~text
(A ++ B) ++ C = A ++ (B ++ C)
~~~

Vì vậy, nếu các hành động đã xác định, ta có thể **đổi cách nhóm việc nối kế hoạch** mà không làm thay đổi danh sách cuối cùng theo nội dung và thứ tự. Với mảng rỗng làm đơn vị, phép nối danh sách còn có cấu trúc Monoid.

Tuy nhiên, **tính kết hợp không phải tính giao hoán**:

~~~text
SaveOrder ++ SendConfirmation
    khác
SendConfirmation ++ SaveOrder
~~~

Không được đảo thứ tự các hành động có phụ thuộc. Hơn nữa, danh sách action chứa các bước không đồng nghĩa mọi bước đều **độc lập**; nếu quy trình cần rẽ nhánh dựa trên kết quả thực thi giữa chừng, một **Plan tĩnh** có thể không diễn đạt hết.

### Khi kế hoạch tĩnh không đủ

Ví dụ cần:

1. Gọi một API cấp mã giao dịch.
2. **Dựa vào mã mới nhận**, tạo yêu cầu cho API tiếp theo.

Nếu mã giao dịch chưa có tại thời điểm planner chạy, không thể sinh đầy đủ action thứ hai dưới dạng dữ liệu cụ thể. Có thể chọn:

- Chia quá trình thành **nhiều vòng lập kế hoạch**: thực thi bước một, đưa kết quả vào planner mới, rồi thực thi bước tiếp theo.
- Dùng **hàm nối tiếp phụ thuộc/Task/flatMap** khi rõ ràng hơn.
- Dùng **mô hình workflow/state machine** nếu cần lưu trạng thái, retry và resume dài hạn.

Đừng ép một danh sách action tĩnh mô tả những quyết định **chỉ có thể được đưa ra sau khi I/O trả kết quả**.

## 11. Tính thuần túy, bất biến và giới hạn của snapshot

Một planner thuần túy thường được mô tả bằng:

~~~text
plan : (Input, Policy, Snapshot) -> Decision | Plan
~~~

Nhưng tính thuần túy không chỉ đến từ việc “không gọi I/O” trong thân hàm. Cần xét:

- Đầu vào có bị sửa qua tham chiếu ở nơi khác hay không.
- Hàm có đọc biến global, cache mutable, random hay đồng hồ ẩn hay không.
- Hàm có cập nhật đối tượng được người gọi truyền vào hay không.
- Kết quả có thể được người dùng thay đổi rồi ảnh hưởng đến những lần gọi khác hay không.

Ví dụ:

~~~ts
const mutableLines = [
  { sku: "BOOK", quantity: 2, unitPriceCents: 60_000n },
];

const inputWithMutableLines: CheckoutInput = {
  id: "ORD-X",
  email: "x@example.test",
  lines: mutableLines,
};

const firstPlan = planCheckout(inputWithMutableLines, policy, context);
mutableLines[0]!.quantity = 4;
const secondPlan = planCheckout(inputWithMutableLines, policy, context);

// Hai kết quả có thể khác nhau dù cùng biến inputWithMutableLines.
~~~

**Readonly của TypeScript là ràng buộc ở thời gian biên dịch, không phải deep freeze tại runtime.** Nếu dữ liệu có thể bị chia sẻ và thay đổi, phải xác định chính sách snapshot, sao chép hoặc sở hữu bất biến. Đối với trạng thái từ cơ sở dữ liệu, snapshot còn liên quan đến **phiên bản và cạnh tranh đồng thời** ở tầng lưu trữ.

### Đồng hồ và ID phải đến từ đâu?

Nếu planner tự gọi Date.now() hoặc tạo UUID ngẫu nhiên, cùng dữ kiện đầu vào không còn đủ để tái tạo một kế hoạch tương đương. Một cách đơn giản là lớp ngoài tạo **timestamp** và **ID** rồi truyền vào planner.

Điều đó có thể gây chi phí sinh ID **ngay cả khi kế hoạch bị từ chối**. Nếu cần tránh điều ấy, có thể chia làm hai bước thuần túy: bước một đánh giá điều kiện, bước hai nhận ID được cấp sau khi kết luận hợp lệ. Việc chia nhỏ phải phản ánh đúng yêu cầu sản phẩm; đừng giấu ID generator trong planner rồi gọi nó là pure function.

## 12. Những đánh đổi khi áp dụng thiết kế trả về hành động

### Lợi ích

**Kiểm thử dựa trên dữ liệu.** Nhiều quy tắc nghiệp vụ trở thành so sánh đầu vào/đầu ra; không cần dựng toàn bộ môi trường thực để kiểm tra kế hoạch.

**Dễ xem trước.** UI quản trị, CLI hoặc chế độ dry-run có thể hiển thị những hành động dự kiến trước khi hệ thống chạy.

**Tách chính sách khỏi hạ tầng.** Planner không cần biết adapter là SQL, HTTP, email provider hay fake; interpreter quyết định cách thực thi.

**Dễ kiểm tra quyền và phạm vi hành động.** Union có kiểu cho phép rà soát những thao tác được phép và thực hiện validation ở boundary.

**Có thể tái sử dụng bộ quy tắc.** Cùng planner có thể được sử dụng trong mô phỏng, kiểm thử, preview và hệ thống thật, miễn là đầu vào và chính sách tương đương.

### Chi phí và giới hạn

| Đánh đổi | Nguyên nhân | Cách quản lý |
| --- | --- | --- |
| Thêm lớp trừu tượng | Cần loại Action, Plan và interpreter | Chỉ áp dụng khi preview/test/audit có giá trị |
| Schema phải phát triển | Thêm action mới có thể tác động serializer và interpreter | Phiên bản hóa và kiểm tra exhaustiveness |
| Plan lỗi thời | Trạng thái ngoài thay đổi sau khi lập kế hoạch | Versioning, optimistic locking, kiểm tra tại commit |
| Thất bại giữa chừng | I/O nhiều bước không nguyên tử | Transaction, outbox, retry/idempotency |
| Dữ liệu nhạy cảm | Command payload có thể chứa email/token | Giới hạn dữ liệu, redaction, phân quyền |
| Khó xử lý bước phụ thuộc động | Không biết đầu ra I/O lúc planning | Nhiều vòng planning hoặc workflow/Task |
| Kế hoạch rất lớn | Vật hóa mọi action trước khi chạy | Chia lô, generator, giới hạn và backpressure |
| Hiệu năng/độ trễ | Cấp phát Plan và duyệt lại từng action | Đo với tải thật; giữ giải pháp đơn giản khi phù hợp |

Ví dụ, một tác vụ cần ghi một dòng log duy nhất trong ứng dụng nhỏ có thể chỉ cần một lời gọi dịch vụ tường minh. Bọc nó trong một DSL command với nhiều tầng interpreter có thể làm code khó đọc hơn mà không đem lại lợi ích đủ lớn.

**Thiết kế bằng hàm không có nghĩa cấm mọi tác dụng phụ**. Mục tiêu là cô lập tác dụng phụ ở nơi có thể điều phối, kiểm tra và quan sát; đồng thời để logic quyết định được mô tả bằng hàm và dữ liệu dễ suy luận.

## 13. Quy trình thiết kế thực tế

Khi cân nhắc trả về danh sách hành động, hãy đi qua các bước:

1. **Xác định quyết định cốt lõi**: hàm nghiệp vụ cần đưa ra kết luận gì, dựa trên dữ liệu và chính sách nào?
2. **Chụp đầu vào cần thiết**: trạng thái, thời điểm, phiên bản, ID, quyền đã xác thực và các giá trị phục vụ quyết định.
3. **Định nghĩa kiểu kết quả**: phân biệt **Rejected**, **Planned** và **Executed**. Không gọi planned là success của I/O.
4. **Thiết kế tập lệnh hữu hạn**: mỗi action có tên, payload tối thiểu và ý nghĩa rõ; tránh các lệnh tùy ý quá rộng.
5. **Viết planner thuần túy**: nhận dữ liệu, không gọi dịch vụ, không sửa đầu vào, trả Plan.
6. **Viết interpreter có kiểm soát**: map từng action sang adapter, quy định thứ tự, quyền, validation, lỗi và kết quả thực thi.
7. **Thiết kế đường lỗi**: nếu bước thứ ba thất bại thì hai bước trước đã thay đổi gì? Có cần rollback, retry hay bù trừ?
8. **Kiểm thử cả hai tầng**: so sánh kế hoạch; kiểm tra fake adapter; bổ sung kiểm thử tích hợp cho adapter thật.
9. **Đo chi phí và độ phức tạp**: cân nhắc khả năng preview, audit, replay và độ lớn của danh sách action.

### Checklist rà soát

| Câu hỏi | Nếu chưa trả lời được |
| --- | --- |
| Planner đã nhận đủ dữ liệu để quyết định chưa? | Còn phụ thuộc ẩn |
| Có phân biệt “dự kiến làm” với “đã làm” không? | Dễ báo thành công giả |
| Action có bị giả mạo hoặc đổi từ nguồn ngoài không? | Cần validation và authorization tại boundary |
| Thứ tự action có ý nghĩa nghiệp vụ không? | Cần ràng buộc rõ trong interpreter |
| Nếu một action thất bại, trạng thái còn lại thế nào? | Cần retry/transaction/outbox/bù trừ |
| Plan có dùng snapshot lỗi thời không? | Cần version check hoặc kiểm tra lại |
| Có dữ liệu nhạy cảm trong command hoặc log không? | Cần tối thiểu hóa và che dữ liệu |
| Có thể kiểm thử planner không cần I/O không? | Có thể vẫn trộn logic với thực thi |

## 14. Bài tập thực hành

### Bài 1 — Nhận diện hai giai đoạn

Một hàm đăng ký tài khoản kiểm tra email, ghi người dùng vào database rồi gửi email chào mừng. Hãy chỉ ra bước nào là **quyết định thuần túy**, bước nào là **tác dụng phụ**, và viết một Plan gồm các command tương ứng.

### Bài 2 — Dự đoán kết quả planner

Với **planCheckout** ở mục 4, dự đoán kết quả của ba trường hợp:

1. Đơn hợp lệ, hai dòng hàng, ID và email hợp lệ.
2. Đơn rỗng, email không có dấu @.
3. Đơn có quantity lớn hơn maxQuantityPerLine.

Trong từng trường hợp, interpreter có nên chạy không?

### Bài 3 — Xác minh thứ tự

Viết fake repository và fake mailer cùng ghi vào một mảng calls. Chạy một Plan gồm SaveOrder rồi SendConfirmation. Kỳ vọng mảng calls chứa giá trị gì? Nếu SaveOrder ném lỗi, SendConfirmation có được gọi không?

### Bài 4 — Tình huống lỗi giữa chừng

Đơn hàng đã được lưu thành công nhưng lời gọi gửi email bị timeout. Hãy giải thích tại sao thử lại **toàn bộ** Plan có thể nguy hiểm. Thiết kế một idempotency key hoặc sử dụng outbox để giảm rủi ro gửi trùng và mất thông báo.

### Bài 5 — Snapshot và cạnh tranh đồng thời

Planner dùng tồn kho 10 chiếc tại thời điểm T1 và tạo action ReserveStock(7). Trước thời điểm T2, một tiến trình khác đã giữ 6 chiếc. Tại sao không thể thực thi action mù quáng? Hãy đề xuất điều kiện kiểm tra tại tầng database hoặc phiên bản trạng thái.

### Bài 6 — Command và event

Phân loại các thông điệp:

- SendWelcomeEmail(userId)
- UserRegistered(userId)
- ReserveInventory(sku, quantity)
- InventoryReserved(sku, quantity)

Thông điệp nào nói về **ý định**, thông điệp nào nói về **điều đã xảy ra**? Có được phát event ngay khi planner tạo command không?

### Bài 7 — Hợp thành kế hoạch

Cho ba Plan A, B, C dưới dạng danh sách action. Chứng minh bằng ví dụ rằng (A ++ B) ++ C và A ++ (B ++ C) cho cùng thứ tự hành động. Đảo A ++ B thành B ++ A có luôn đúng không?

### Bài 8 — Lựa chọn kiến trúc

Ba chức năng sau nên sử dụng command-data, Task/closure hay lời gọi service trực tiếp? Giải thích:

1. Một chức năng admin cần dry-run và xem trước 100 thao tác cập nhật.
2. Một hàm đồng bộ chỉ cần format số tiền.
3. Một workflow nhiều bước gọi API, bước sau cần ID vừa nhận từ bước trước.

### Bài 9 — Quyền và an toàn dữ liệu

Ứng dụng nhận một JSON Plan từ client yêu cầu save-order với tổng tiền do client tự đặt. Có an toàn để interpreter thực hiện trực tiếp không? Hãy mô tả ranh giới xác thực, tính lại dữ liệu tin cậy và quyền cần kiểm tra.

### Gợi ý đối chiếu

- **Bài 1:** Validate và tạo quyết định có thể tách thành pure planner; database/email là interpreter. Plan có thể gồm SaveUser rồi SendWelcomeEmail; không gọi cả hai khi dữ liệu bị từ chối.
- **Bài 2:** (1) Planned có SaveOrder và SendConfirmation; (2) Rejected gồm lỗi email và đơn trống; (3) Rejected vì số lượng vượt giới hạn. Chỉ interpreter khi Planned.
- **Bài 3:** calls ghi save trước, email sau. Nếu save bị từ chối, vòng lặp tuần tự dừng trước email.
- **Bài 4:** Đơn có thể đã tồn tại; retry toàn bộ có thể tạo tác dụng phụ lặp. Dùng ID nghiệp vụ bền vững, điều kiện ghi idempotent, outbox và phía gửi/consumer có deduplication thích hợp.
- **Bài 5:** Snapshot T1 đã cũ; tại T2 chỉ còn 4 chiếc. Dùng transaction/conditional update hoặc optimistic locking theo phiên bản tồn kho.
- **Bài 6:** SendWelcomeEmail và ReserveInventory là command; UserRegistered và InventoryReserved là event. Event chỉ được phát theo định nghĩa khi điều kiện thành công đã được xác nhận.
- **Bài 7:** Nối danh sách có tính kết hợp, nhưng không giao hoán nói chung; phải giữ thứ tự những bước phụ thuộc.
- **Bài 8:** (1) Command-data có thể audit và dry-run; (2) pure function thông thường; (3) Task/flatMap hoặc workflow nhiều giai đoạn giúp biểu diễn bước phụ thuộc I/O.
- **Bài 9:** Không an toàn. JSON là dữ liệu không đáng tin cậy; phải xác thực schema/runtime, kiểm tra quyền và tự tính lại dữ liệu nghiệp vụ đáng tin cậy ở phía server, không coi Plan client là quyền thực thi.

## Ghi nhớ

- **Trả về danh sách hành động** nghĩa là biểu diễn **ý định cần thực hiện dưới dạng dữ liệu**, rồi để một interpreter riêng quyết định cách thực thi. **Planned không phải Executed**.
- Hàm planner có thể là **pure function** khi nhận đủ đầu vào tường minh, không thực hiện I/O và không sửa trạng thái quan sát được. Đây là một cách tổ chức **functional core – imperative shell**.
- **Command** yêu cầu hệ thống làm điều gì đó; **event** ghi nhận điều đã xảy ra theo hợp đồng. Không được gọi một ý định là thành công trước khi adapter xác nhận.
- Interpreter chịu trách nhiệm **thứ tự I/O, lỗi, quyền, retry, idempotency và kết quả thực thi**. Một Plan nhiều hành động **không tự tạo giao dịch nguyên tử**.
- Danh sách action có thể hợp thành bằng phép nối mang tính kết hợp, nhưng **không được tùy tiện đổi thứ tự** các bước có phụ thuộc.
- Cách thiết kế này hữu ích cho **kiểm thử, xem trước, audit và mô phỏng**, nhưng có chi phí về kiểu action, interpreter, schema và xử lý tình huống động. Dùng khi lợi ích ấy xứng đáng.

Một thiết kế bằng hàm tốt giúp người đọc trả lời hai câu hỏi riêng biệt: **“Với dữ liệu này, hệ thống quyết định phải làm gì?”** và **“Hệ thống đã thực thi quyết định đó như thế nào, với kết quả gì?”**. Tách được hai câu hỏi là nền tảng để quản lý tác dụng phụ minh bạch mà không làm mất đi sự đơn giản của phần logic thuần túy.
