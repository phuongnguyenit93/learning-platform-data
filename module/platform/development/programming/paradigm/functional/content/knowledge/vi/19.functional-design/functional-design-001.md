# Lõi hàm, lớp ngoài mệnh lệnh: tách quyết định khỏi thực thi

## Mục tiêu học tập

Một chương trình thực tế phải đọc dữ liệu, truy vấn cơ sở dữ liệu, gọi HTTP, kiểm tra thời gian, ghi log và gửi thông báo. Những thao tác này cần thiết nhưng làm chương trình khó suy luận nếu chúng bị trộn trực tiếp vào logic nghiệp vụ. Mẫu **Functional Core – Imperative Shell** (lõi hàm – lớp ngoài mệnh lệnh) đề xuất một cách phân chia trách nhiệm: **lõi tính toán quyết định điều gì nên xảy ra; lớp ngoài tương tác với thế giới để thực hiện quyết định ấy**.

Đây không phải yêu cầu phải dùng một ngôn ngữ lập trình hàm thuần túy. Có thể áp dụng trong TypeScript/JavaScript, Java, C#, Python hoặc các hệ thống có nhiều phong cách lập trình.

Sau bài học, người học có thể:

- Nhận diện các **đầu vào ẩn** và **tác dụng phụ** làm logic nghiệp vụ khó kiểm thử.
- Phân biệt **quyết định nghiệp vụ thuần** với **đọc dữ liệu và thực hiện hành động**.
- Thiết kế một lõi dùng hàm thuần, dữ liệu bất biến và kiểu dữ liệu rõ ràng.
- Viết một lớp ngoài tiêm phụ thuộc như repository và clock, gọi lõi, rồi thực thi kết quả.
- Diễn đạt lệnh và sự kiện bằng **dữ liệu** thay vì làm I/O ngay tại thời điểm quyết định.
- Kiểm thử quyết định không cần database hay đồng hồ thật, đồng thời kiểm thử việc điều phối bằng fake adapter.
- Hiểu giới hạn của việc tách lớp: giao dịch, retry, idempotency, tính đồng thời, lỗi I/O và khả năng quan sát vẫn cần thiết kế riêng.

## 1. Vấn đề: một hàm ôm cả quyết định lẫn thực thi

Giả sử hệ thống có chức năng **duyệt đơn hàng**. Quy tắc đơn giản:

- Chỉ đơn ở trạng thái `draft` mới được duyệt.
- Không được duyệt khi đã đến hoặc vượt thời điểm hết hạn.
- Khi duyệt, chuyển trạng thái thành `approved` và ghi nhận sự kiện `OrderApproved`.
- Thông báo cho khách hàng được gửi từ sự kiện sau khi quyết định đã lưu thành công.

Một cách triển khai dễ gặp là viết tất cả trong một hàm:

```ts
async function approveOrderMixed(
  id: string,
  repository: OrderRepository,
  mailer: Mailer,
): Promise<void> {
  const order = await repository.findById(id);
  if (!order) throw new Error("Không tìm thấy đơn");

  if (order.status !== "draft") {
    throw new Error("Không thể duyệt đơn");
  }

  if (Date.now() >= order.expiresAtMs) {
    throw new Error("Đơn đã hết hạn");
  }

  const updated = { ...order, status: "approved" as const };
  await repository.save(updated);
  await mailer.sendApproved(order.email, id);
}
```

`OrderRepository` và `Mailer` trong ví dụ chỉ là những cổng I/O minh họa; chúng sẽ được định nghĩa kỹ hơn ở các phần sau.

Hàm trên có một số vấn đề thiết kế:

1. **Quy tắc và môi trường bị trộn:** để kiểm tra một đơn hết hạn, test phải kiểm soát `Date.now()`, repository và mailer.
2. **Hai loại lỗi bị trộn:** “đơn đã hết hạn” là kết quả nghiệp vụ dự kiến; “database không phản hồi” là sự cố hạ tầng.
3. **Không rõ ranh giới giao dịch:** nếu lưu đơn thành công nhưng gửi email thất bại, trạng thái đã thay đổi mà thông báo chưa được gửi.
4. **Nguy cơ cập nhật đồng thời:** hai yêu cầu cùng đọc đơn ở trạng thái `draft` và cùng cố duyệt.
5. **Khó tái sử dụng quyết định:** một tác vụ import, HTTP handler hay quy trình định kỳ đều phải kéo theo I/O để biết một đơn có được duyệt hay không.

Tách lõi và lớp ngoài **không tự động sửa mọi vấn đề trên**, nhưng giúp xác định vị trí cần giải quyết từng vấn đề một cách minh bạch.

## 2. Functional Core và Imperative Shell là gì?

### 2.1. Functional Core: tính toán quyết định

**Functional Core** là tập hàm nhận **dữ liệu đầu vào tường minh** và trả **dữ liệu đầu ra tường minh**, không tự đọc đồng hồ, truy cập mạng, sửa trạng thái dùng chung hay ghi database.

Ví dụ:

```text
decideApproval(order, nowMs)
    → Approved(nextOrder, event)
    hoặc Rejected(reason)
```

Với cùng `order` và `nowMs`, hàm trả kết quả cùng ý nghĩa. Vì thế ta có thể thay lời gọi bằng kết quả đã tính khi lập luận về chương trình, một dạng **referential transparency**.

### 2.2. Imperative Shell: kết nối thế giới bên ngoài

**Imperative Shell** tiếp nhận yêu cầu từ môi trường, đọc trạng thái hiện hành, lấy thời gian, gọi lõi, sau đó lưu hoặc phát hành kết quả:

```text
HTTP/CLI/Scheduler
       ↓
Lớp ngoài: đọc Order + Clock
       ↓
Lõi hàm: decideApproval(order, nowMs)
       ↓
Lớp ngoài: lưu trạng thái và sự kiện
       ↓
Lớp ngoài: trả kết quả / điều phối thông báo
```

Sơ đồ trách nhiệm:

```mermaid
flowchart TD
    Input["HTTP / CLI / Job"] --> Shell["Imperative Shell"]
    Repo["Repository: đọc dữ liệu"] --> Shell
    Clock["Clock: lấy thời điểm"] --> Shell
    Shell -->|"Order + nowMs"| Core["Functional Core: decideApproval"]
    Core -->|"Decision / Event data"| Shell
    Shell -->|"Commit / Outbox"| Store["Database"]
    Store --> Worker["Bộ xử lý thông báo"]
    Worker --> Mail["Email / External API"]
    Shell --> Output["Trả kết quả cho caller"]
```

**Lõi không biết database là PostgreSQL hay SQLite, email được gửi qua dịch vụ nào, hoặc ứng dụng được gọi từ HTTP hay CLI.** Ngược lại, lớp ngoài không nên phải định nghĩa lại các điều kiện duyệt đơn ở nhiều nơi.

### 2.3. Phân biệt hai trách nhiệm

| Câu hỏi | Nơi phù hợp | Ví dụ |
| --- | --- | --- |
| Đơn `draft` đã hết hạn chưa? | Lõi hàm | `nowMs >= expiresAtMs` |
| Có thể chuyển trạng thái nào sang `approved`? | Lõi hàm | Chỉ `draft` chưa hết hạn |
| Thời gian hiện tại được lấy ở đâu? | Lớp ngoài | `clock.nowMs()` |
| Trạng thái đơn mới nhất ở đâu? | Lớp ngoài | `repository.findById(id)` |
| Nên tạo sự kiện nghiệp vụ nào? | Lõi hàm | Mô tả `OrderApproved` |
| Khi nào sự kiện được ghi bền vững? | Lớp ngoài | Ghi cùng giao dịch cập nhật đơn |
| Email thực sự được gửi thế nào? | Lớp ngoài hoặc bộ xử lý I/O | Gọi adapter mail, retry khi cần |

Không nhất thiết phải có **đúng hai thư mục** tên `core` và `shell`. Đó là **ranh giới trách nhiệm**: mã có hiệu ứng gọi mã thuần, còn lõi không tự kéo theo các phụ thuộc hạ tầng.

## 3. Bước 1: mô hình hóa dữ liệu trước khi viết I/O

Lõi cần các kiểu dữ liệu mô tả trạng thái và kết quả. Với ví dụ duyệt đơn:

```ts
type OrderStatus = "draft" | "approved" | "cancelled";

type Order = Readonly<{
  id: string;
  email: string;
  status: OrderStatus;
  expiresAtMs: number;
  version: number;
}>;

type ApprovalRejection =
  | "already-approved"
  | "cancelled"
  | "expired";

type OrderApproved = Readonly<{
  kind: "OrderApproved";
  orderId: string;
  customerEmail: string;
  occurredAtMs: number;
}>;

type ApprovalDecision =
  | Readonly<{
      kind: "approved";
      nextOrder: Order;
      events: readonly OrderApproved[];
    }>
  | Readonly<{
      kind: "rejected";
      reason: ApprovalRejection;
    }>;
```

Các kiểu này thể hiện những khả năng hợp lệ:

- `Order` là **ảnh chụp trạng thái đầu vào**, gồm `version` phục vụ kiểm soát cạnh tranh khi lưu.
- `ApprovalDecision` là một **sum type**: hoặc được duyệt với trạng thái mới và sự kiện dự kiến, hoặc bị từ chối với lý do.
- `OrderApproved` là **mô tả sự kiện bằng dữ liệu**, chưa phải email đã gửi hoặc bản ghi đã tồn tại trong database.

Dùng `Readonly` giúp ngăn việc gán nhầm thuộc tính ở thời điểm kiểm tra kiểu TypeScript; nó **không tự làm object bất biến tại runtime**, nhất là với object lồng và tham chiếu được chia sẻ. Trong lõi, ta chủ động **tạo giá trị mới** thay vì sửa tham số đầu vào.

### 3.1. Lý do từ chối là dữ liệu, không nhất thiết là exception

Nếu người dùng gửi lại yêu cầu duyệt một đơn đã hủy, việc từ chối là kết quả nghiệp vụ có thể dự kiến. Lõi trả:

```text
{ kind: "rejected", reason: "cancelled" }
```

Điều này khác với việc repository không truy cập được hoặc giao dịch lưu thất bại. Hệ thống có thể chuyển lý do từ chối thành HTTP 409, thông báo giao diện hay mã lỗi nghiệp vụ **ở lớp ngoài**, thay vì buộc lõi biết về HTTP status.

## 4. Bước 2: viết quyết định thành hàm thuần

Lõi duyệt đơn chỉ cần `order` và `nowMs`:

```ts
function decideApproval(
  order: Order,
  nowMs: number,
): ApprovalDecision {
  if (order.status === "approved") {
    return { kind: "rejected", reason: "already-approved" };
  }

  if (order.status === "cancelled") {
    return { kind: "rejected", reason: "cancelled" };
  }

  if (nowMs >= order.expiresAtMs) {
    return { kind: "rejected", reason: "expired" };
  }

  const nextOrder: Order = {
    ...order,
    status: "approved",
    version: order.version + 1,
  };

  const event: OrderApproved = {
    kind: "OrderApproved",
    orderId: order.id,
    customerEmail: order.email,
    occurredAtMs: nowMs,
  };

  return {
    kind: "approved",
    nextOrder,
    events: [event],
  };
}
```

**Các tiền điều kiện của ví dụ:** `order.version` là số nguyên an toàn không âm; `nowMs` và `expiresAtMs` là timestamp hữu hạn tính bằng mili giây; một đơn `draft` có dữ liệu hợp lệ. Tầng nhập dữ liệu hoặc constructor miền nghiệp vụ cần kiểm tra các điều kiện này. Nếu không, chẳng hạn `nowMs = NaN`, phép so sánh thời gian không có nghĩa như mong muốn.

Khi gọi `decideApproval`:

- Không có `await` vì không đọc dữ liệu từ ngoài.
- Không có `Date.now()`: thời điểm hiện tại là đối số.
- Không có `repository.save(...)` hay `mailer.send(...)`.
- Không gán `order.status = ...`: trạng thái mới là **object mới**.
- Thay vì gửi mail ngay, hàm trả một **sự kiện dự kiến**.

Với đầu vào như nhau và hợp lệ, đầu ra như nhau; quyết định có thể được kiểm thử hoặc phân tích mà không cần khởi chạy máy chủ.

### 4.1. Minh họa một đầu vào và kết quả

```ts
const draft: Order = {
  id: "ord-100",
  email: "an@example.test",
  status: "draft",
  expiresAtMs: 2_000,
  version: 3,
};

const accepted = decideApproval(draft, 1_500);

// accepted.kind === "approved"
// accepted.nextOrder.status === "approved"
// accepted.nextOrder.version === 4
// accepted.events[0].kind === "OrderApproved"

// draft.status vẫn là "draft".
// draft.version vẫn là 3.
```

Có một điểm quan trọng: **lõi chưa thay đổi database**. `accepted` là một **kế hoạch/giá trị quyết định**, không chứng minh thao tác lưu đã thành công. Người gọi phải thực hiện kế hoạch và xử lý kết quả thực thi.

## 5. Bước 3: tiêm các cổng I/O cho lớp ngoài

Lớp ngoài cần biết cách đọc đơn, lấy giờ và lưu quyết định. Ta định nghĩa các cổng nhỏ theo **năng lực**, không theo tên thư viện hạ tầng:

```ts
type Clock = Readonly<{
  nowMs: () => number;
}>;

type CommitResult = "saved" | "conflict";

type OrderRepository = Readonly<{
  findById: (id: string) => Promise<Order | null>;

  // Hợp đồng: cập nhật Order và ghi tất cả events
  // vào outbox trong cùng một giao dịch nguyên tử.
  // Chỉ thành công nếu version hiện tại = expectedVersion.
  saveWithOutbox: (
    expectedVersion: number,
    nextOrder: Order,
    events: readonly OrderApproved[],
  ) => Promise<CommitResult>;
}>;

type Dependencies = Readonly<{
  clock: Clock;
  repository: OrderRepository;
}>;
```

Chữ ký `saveWithOutbox` đặt ra một **yêu cầu triển khai**, không phải bằng chứng rằng một adapter cụ thể đã đảm bảo giao dịch. Adapter database cần thực sự thực hiện cập nhật có điều kiện theo `id` và `version`, chèn outbox, commit nguyên tử, phân biệt conflict với lỗi I/O. Đó là trách nhiệm của lớp hạ tầng.

### 5.1. Lớp ngoài điều phối use case

```ts
type ApproveOutcome =
  | Readonly<{ kind: "approved"; orderId: string }>
  | Readonly<{ kind: "not-found" }>
  | Readonly<{ kind: "rejected"; reason: ApprovalRejection }>
  | Readonly<{ kind: "conflict" }>;

async function approveOrder(
  id: string,
  deps: Dependencies,
): Promise<ApproveOutcome> {
  const order = await deps.repository.findById(id);

  if (order === null) {
    return { kind: "not-found" };
  }

  // Lấy thời điểm duy nhất cho một lần ra quyết định.
  const nowMs = deps.clock.nowMs();
  const decision = decideApproval(order, nowMs);

  if (decision.kind === "rejected") {
    return decision;
  }

  const committed = await deps.repository.saveWithOutbox(
    order.version,
    decision.nextOrder,
    decision.events,
  );

  if (committed === "conflict") {
    return { kind: "conflict" };
  }

  return { kind: "approved", orderId: id };
}
```

Đây là **hàm không thuần**: nó gọi repository và đồng hồ, nên kết quả còn phụ thuộc vào môi trường. Nhưng nó không lẫn các quy tắc “đơn nào được duyệt”, “đến lúc nào hết hạn” hoặc “sự kiện nào phải tạo” với mã I/O. Những quy tắc ấy đã nằm trong `decideApproval`.

Một HTTP handler có thể gọi `approveOrder` và ánh xạ kết quả ra mã HTTP phù hợp; một CLI có thể hiển thị cùng kết quả theo cách khác. Cả hai dùng chung lõi.

### 5.2. Vì sao Clock nên được tiêm thay vì gọi trực tiếp?

Nếu `approveOrder` gọi `Date.now()`, muốn thử mốc đúng bằng thời điểm hết hạn sẽ phải điều chỉnh môi trường hoặc mock API toàn cục. Với `Clock`:

```ts
const systemClock: Clock = {
  nowMs: () => Date.now(),
};

const fixedClock = (atMs: number): Clock => ({
  nowMs: () => atMs,
});
```

Khi chạy thật, dùng `systemClock`. Khi test, dùng `fixedClock(2_000)` để xác định chính xác kết quả “hết hạn”. Lưu ý: **tiêm Clock không làm `approveOrder` thuần**; nó chỉ làm phụ thuộc có thể điều khiển và quan sát.

## 6. Bước 4: kiểm thử lõi không cần dựng hạ tầng

Hàm thuần có thể được kiểm tra bằng dữ liệu đầu vào và kết quả đầu ra, không cần mạng, database, đồng hồ thật hay email service.

```ts
import assert from "node:assert/strict";

const baseOrder: Order = {
  id: "ord-test",
  email: "test@example.test",
  status: "draft",
  expiresAtMs: 2_000,
  version: 7,
};

const approved = decideApproval(baseOrder, 1_999);

assert.equal(approved.kind, "approved");

if (approved.kind === "approved") {
  assert.equal(approved.nextOrder.status, "approved");
  assert.equal(approved.nextOrder.version, 8);
  assert.deepStrictEqual(approved.events, [{
    kind: "OrderApproved",
    orderId: "ord-test",
    customerEmail: "test@example.test",
    occurredAtMs: 1_999,
  }]);
}

assert.equal(baseOrder.status, "draft");
assert.equal(baseOrder.version, 7);

assert.deepStrictEqual(
  decideApproval(baseOrder, 2_000),
  { kind: "rejected", reason: "expired" },
);

assert.deepStrictEqual(
  decideApproval({ ...baseOrder, status: "cancelled" }, 1_000),
  { kind: "rejected", reason: "cancelled" },
);

assert.deepStrictEqual(
  decideApproval({ ...baseOrder, status: "approved" }, 1_000),
  { kind: "rejected", reason: "already-approved" },
);
```

Các bài kiểm thử cho thấy:

- **Mốc biên**: trước thời điểm hết hạn đúng 1 ms thì còn hiệu lực; bằng hạn thì bị từ chối.
- **Bất biến**: `baseOrder` không bị sửa.
- **Luồng quyết định**: từng trạng thái dẫn đến kết quả dự kiến.
- **Sự kiện là dữ liệu**: có thể so sánh nội dung mà không gửi email thật.

### 6.1. Property-based testing và bất biến nghiệp vụ

Ngoài từng ví dụ, có thể phát biểu các tính chất tổng quát:

- Nếu `order.status !== "draft"`, kết quả không được là `approved`.
- Nếu `order.status === "draft"` và `nowMs >= expiresAtMs`, kết quả là `rejected("expired")`.
- Nếu được duyệt, `nextOrder.id === order.id` và `nextOrder.version === order.version + 1`.
- Nếu được duyệt, có đúng một sự kiện `OrderApproved` với mã đơn tương ứng.
- Với đầu vào như nhau và không có mutation, hàm cho kết quả như nhau.

Các tính chất này có thể được kiểm tra trên nhiều trường hợp sinh tự động; kiểm thử hữu hạn giúp phát hiện phản ví dụ nhưng không thay thế chứng minh cho mọi đầu vào. Việc giới hạn miền dữ liệu hợp lệ (version, timestamp) cần được thể hiện trong generator hoặc constructor.

## 7. Bước 5: kiểm thử lớp ngoài bằng adapter giả

Lớp ngoài vẫn cần kiểm thử **tương tác với phụ thuộc**: có đọc một lần, có bỏ qua lưu khi bị từ chối, có chuyển sự kiện đúng cách, có xử lý conflict không? Thay vì dựng database thật cho từng test đơn vị, ta có thể tạo fake nhỏ.

```ts
async function demoShellTest(): Promise<void> {
  let persisted: Order = { ...baseOrder };
  let savedEvents: OrderApproved[] = [];
  let clockReads = 0;
  let commits = 0;

  const clock: Clock = {
    nowMs: () => {
      clockReads += 1;
      return 1_500;
    },
  };

  const repository: OrderRepository = {
    findById: async (id) =>
      id === persisted.id ? persisted : null,

    saveWithOutbox: async (expectedVersion, next, events) => {
      commits += 1;

      if (persisted.version !== expectedVersion) {
        return "conflict";
      }

      // Mô phỏng cập nhật và lưu event trong bộ nhớ.
      persisted = next;
      savedEvents = [...savedEvents, ...events];
      return "saved";
    },
  };

  const outcome = await approveOrder("ord-test", {
    clock,
    repository,
  });

  assert.deepStrictEqual(outcome, {
    kind: "approved",
    orderId: "ord-test",
  });

  assert.equal(clockReads, 1);
  assert.equal(commits, 1);
  assert.equal(persisted.status, "approved");
  assert.equal(persisted.version, 8);
  assert.equal(savedEvents.length, 1);

  // Gọi lại sau khi trạng thái đã thay đổi:
  // lõi từ chối, lớp ngoài không commit lần nữa.
  const repeated = await approveOrder("ord-test", {
    clock,
    repository,
  });

  assert.deepStrictEqual(repeated, {
    kind: "rejected",
    reason: "already-approved",
  });
  assert.equal(commits, 1);
}
```

Fake này không thực sự sử dụng transaction, isolation hay hệ thống outbox. Nó chỉ kiểm tra **điều phối ứng dụng**. Adapter database cần được kiểm thử tích hợp riêng để chứng minh tính nguyên tử và kiểm soát version dưới truy cập đồng thời.

### 7.1. Kiểm tra nhánh conflict

Trong một bài test riêng, ta có thể tạo repository luôn trả `"conflict"` khi lưu và xác nhận `approveOrder` trả `{ kind: "conflict" }`, không báo thành công. Đây là lỗi **cạnh tranh cập nhật**, khác với lý do từ chối nghiệp vụ `"expired"`.

Có thể thêm phép thử khẳng định khi đơn bị từ chối, `saveWithOutbox` không được gọi. Fake đếm lần gọi hoặc fake ném lỗi nếu bị gọi sai rất hữu ích cho mục đích này.

## 8. Quyết định không phải thực thi: Command, Event và Result

Một nguồn nhầm lẫn là thấy lõi trả một object mang tên sự kiện hoặc lệnh rồi tưởng rằng công việc ngoài thế giới đã xảy ra.

Hãy phân biệt:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Decision / Result** | `{ kind: "rejected", reason: "expired" }` | Kết luận nghiệp vụ từ dữ liệu đầu vào |
| **Proposed next state** | `{ ...order, status: "approved" }` | Trạng thái mong muốn **nếu** lưu thành công |
| **Command / Intent** | `{ kind: "SendApprovalEmail", to: ... }` | Yêu cầu thực hiện một hành động trong tương lai |
| **Domain event** | `{ kind: "OrderApproved", ... }` | Mô tả điều đã được quyết định trong miền nghiệp vụ; cần ghi thành công mới coi là sự kiện đã cam kết |
| **Side effect** | Gửi email, ghi DB, gọi mạng | Thao tác thật có thể thất bại hoặc lặp lại |
| **Execution outcome** | `"saved"`, `"conflict"`, timeout | Điều thực sự xảy ra khi lớp ngoài thực thi |

### 8.1. Lõi có thể trả một kế hoạch hành động

Một phương án thiết kế khác là để lõi trả **danh sách ý định**:

```ts
type EffectIntent =
  | Readonly<{
      kind: "RecordApproval";
      orderId: string;
      expectedVersion: number;
    }>
  | Readonly<{
      kind: "NotifyCustomer";
      orderId: string;
      email: string;
    }>;

type Plan = Readonly<{
  nextOrder: Order;
  intents: readonly EffectIntent[];
}>;
```

Các object này là **dữ liệu**, không gửi email và không ghi database. Lớp ngoài có thể diễn giải (*interpret*) các ý định ấy theo từng môi trường. Nhờ đó, việc kiểm thử có thể so sánh “lõi yêu cầu gì” mà không cần thực hiện chúng.

Tuy nhiên, một kế hoạch gồm hai hành động không đồng nghĩa cả hai sẽ thành công. Nếu thực hiện lần lượt mà không có cơ chế giao dịch/bảo đảm giao nhận, trạng thái bên ngoài có thể bị dở dang. Do đó thiết kế thực tế ở phần trước chọn **lưu trạng thái và outbox nguyên tử**, rồi để một bộ xử lý I/O gửi thông báo về sau.

### 8.2. Sự kiện phải được phân biệt giữa “đề xuất” và “đã cam kết”

Trong `decideApproval`, `OrderApproved` chỉ là **event dự kiến** được tạo từ quyết định. Chỉ sau khi `saveWithOutbox` hoàn tất `"saved"`, event mới được xem là đã lưu. Nếu giao dịch conflict hoặc bị rollback, không được phát thông báo như thể đơn đã duyệt.

Nếu định nghĩa hệ thống khác, có thể dùng tên `ProposedEvent` hoặc `EventToPersist` để làm rõ hợp đồng. Quan trọng không phải tên nào “đúng tuyệt đối”, mà là **phân biệt rõ sự kiện trong phép tính với hiệu ứng đã thực sự xảy ra**.

## 9. Bảo toàn tính đúng đắn khi có hai hành động I/O

Tách lõi giúp mã rõ hơn, nhưng các tác dụng phụ bên ngoài còn những ràng buộc không thể giải quyết chỉ bằng hàm thuần.

### 9.1. Vấn đề lưu DB rồi gửi email

Giả sử lớp ngoài làm:

```ts
await repository.save(updatedOrder);
await mailer.sendApproved(updatedOrder.email, updatedOrder.id);
```

Nếu lệnh thứ nhất thành công và lệnh thứ hai thất bại, đơn đã duyệt nhưng chưa có email. Nếu đảo thứ tự, có nguy cơ email đã gửi nhưng DB chưa lưu. Một lời gọi `try/catch` đơn lẻ không tạo được giao dịch nguyên tử giữa DB và dịch vụ email.

### 9.2. Outbox pattern như một phương án thực tế

Một chiến lược phổ biến:

1. Lõi trả **next state và event dự kiến**.
2. Trong **một giao dịch DB**, lớp ngoài cập nhật Order theo version và ghi event vào bảng outbox.
3. Một bộ xử lý nền lấy các event đã commit rồi gửi email hoặc đẩy message đến hệ thống khác.
4. Khi gửi thành công, bộ xử lý đánh dấu event đã xử lý; khi lỗi, có thể thử lại theo chính sách.

```text
Transaction:
  UPDATE order WHERE id = ... AND version = expectedVersion
  INSERT outbox(orderApprovedEvent)
  COMMIT

Sau commit:
  Outbox consumer → Mail adapter → ghi nhận kết quả xử lý
```

Cách này giúp giữ **tính nguyên tử giữa thay đổi trong DB và việc ghi nhận ý định gửi**. Nó **không bảo đảm email chỉ được gửi đúng một lần**: ví dụ email đã gửi nhưng tiến trình gặp lỗi trước khi đánh dấu outbox hoàn tất, bộ xử lý có thể gửi lại.

Vì vậy cần thêm **idempotency** (xử lý lặp không gây kết quả không mong muốn), khóa sự kiện/định danh duy nhất, theo dõi trạng thái, retry/backoff và cơ chế xử lý lỗi kéo dài tùy yêu cầu hệ thống.

### 9.3. Cạnh tranh cập nhật và optimistic locking

Hai request có thể cùng đọc Order version `3`. Cả hai đều tính ra version `4`, nhưng chỉ một request được phép commit:

```text
Request A đọc version=3 → decide → version=4
Request B đọc version=3 → decide → version=4

A: UPDATE ... WHERE version=3 → success
B: UPDATE ... WHERE version=3 → không có bản ghi phù hợp → conflict
```

Hợp đồng `saveWithOutbox` yêu cầu update có điều kiện và event cùng giao dịch. Nếu conflict, lớp ngoài trả thông báo phù hợp hoặc đọc trạng thái mới rồi tính lại **theo chính sách rõ ràng**. Không đơn giản ghi đè dữ liệu mới hơn.

Bài học kiến trúc: **lõi quyết định đúng trên ảnh chụp dữ liệu được cung cấp**, còn lớp ngoài phải đảm bảo ảnh chụp ấy vẫn thích hợp tại thời điểm cam kết hoặc phát hiện xung đột.

## 10. Lõi hàm làm đơn giản hóa điều gì và không giải quyết điều gì?

### 10.1. Những lợi ích cụ thể

- **Kiểm thử nhanh:** kiểm tra nhiều nhánh logic bằng object và assertion, không khởi động DB.
- **Khả năng lặp lại:** đầu vào tường minh cho phép tái hiện quyết định bằng dữ liệu tương ứng.
- **Tách lỗi nghiệp vụ và lỗi I/O:** dễ xác định ai chịu trách nhiệm xử lý hoặc chuyển đổi loại lỗi.
- **Tái sử dụng logic:** cùng một hàm quyết định dùng được trong API, CLI, scheduler và job xử lý sự kiện.
- **Thay thế hạ tầng:** có thể đổi cơ chế lưu trữ hoặc mail adapter mà không sửa luật duyệt đơn.
- **Dễ suy luận bằng hợp thành hàm:** các phép biến đổi thuần có thể được ghép với `map`, `flatMap`, `fold` hoặc các hàm bậc cao khác khi phù hợp.

### 10.2. Những vấn đề vẫn cần thiết kế riêng

- **Độ mới của dữ liệu:** quyết định dựa trên trạng thái cũ có thể không còn hợp lệ lúc commit.
- **Tính nguyên tử:** nhiều side effect không tự thành một giao dịch.
- **Retry và idempotency:** tác vụ thất bại hoặc bị gửi lại vẫn phải có kết quả hợp lý.
- **Độ tin cậy của nguồn thời gian/ngẫu nhiên:** tiêm phụ thuộc không biến nguồn sai thành nguồn đúng.
- **Khả năng quan sát:** cần log, metric, trace ở lớp ngoài; không nên bỏ khả năng giám sát chỉ vì muốn hàm thuần.
- **Bảo mật:** kiểm tra quyền truy cập, xác thực request và bảo vệ dữ liệu thường ở những ranh giới khác; lõi có thể nhận thông tin đã được xác thực khi nghiệp vụ cần kiểm tra quyền.
- **Hiệu năng và tài nguyên:** dữ liệu bất biến, object trung gian và nhiều tầng trừu tượng có thể có chi phí; tối ưu cần đo đạc.
- **Tính nhất quán liên dịch vụ:** không có mô hình hàm thuần nào tự đảm bảo exactly-once email hoặc distributed transaction.

**Functional Core – Imperative Shell là hướng tổ chức phụ thuộc và trách nhiệm, không phải giấy bảo đảm mọi tính chất vận hành.**

## 11. Liên hệ với pure function, dữ liệu bất biến, Functor và Monad

Mẫu thiết kế này không tách rời các chủ đề nền tảng trong chương trình học lập trình hàm.

### 11.1. Hàm thuần và dữ liệu bất biến

`decideApproval` chỉ dùng dữ liệu đầu vào, trả quyết định mới mà không sửa Order cũ. Điều này làm quan hệ giữa **đầu vào → đầu ra** rõ ràng, thuận lợi cho kiểm thử, replay và kiểm tra các bất biến nghiệp vụ.

Có thể tổ chức nhiều phép kiểm tra nhỏ thành pipeline:

```ts
const isDraft = (order: Order): boolean =>
  order.status === "draft";

const hasNotExpired = (order: Order, nowMs: number): boolean =>
  nowMs < order.expiresAtMs;

const isEligible = (order: Order, nowMs: number): boolean =>
  isDraft(order) && hasNotExpired(order, nowMs);
```

Các helper này cũng thuần. Tuy nhiên, một predicate `boolean` đơn giản không thay thế toàn bộ lý do từ chối; nếu nghiệp vụ cần thông báo chính xác, kiểu `ApprovalDecision` vẫn thích hợp hơn.

### 11.2. Option/Result cho đường thất bại tường minh

Repository có thể trả `Order | null` khi không tìm thấy; lớp ngoài ánh xạ thành `{ kind: "not-found" }`. Lõi dùng `ApprovalDecision` phân biệt `approved/rejected`. Một codebase khác có thể dùng:

```text
findOrder : Id → Promise<Option<Order>>
decide    : Order × Time → Result<ApprovalPlan, DomainError>
commit    : ApprovalPlan → Promise<Result<Committed, InfraError>>
```

Các kiểu nói rõ **giá trị thiếu**, **từ chối nghiệp vụ** và **lỗi hạ tầng** là những khả năng khác nhau. Tránh ép mọi thất bại thành `null` hoặc `Error("something went wrong")` khiến người gọi không thể xử lý đúng.

### 11.3. Functor, Applicative và Monad không tự thực thi I/O

`map` giúp biến đổi giá trị nằm trong một ngữ cảnh; `flatMap` nối các bước phụ thuộc kết quả; Applicative giúp ghép các phép kiểm tra độc lập theo một hợp đồng cụ thể. Những abstraction này hỗ trợ việc **diễn đạt tính toán**, nhưng không tự tách lõi và lớp ngoài nếu callback vẫn trực tiếp ghi DB hoặc gọi mạng.

Ví dụ một pipeline trả `Promise<Result<...>>` có thể rất “functional” về hình thức nhưng vẫn khởi chạy I/O khi tạo Promise. Muốn trì hoãn công việc, có thể dùng hàm factory hoặc mô hình `Task<A> = () => Promise<A>` tại ranh giới thích hợp.

Ngược lại, một lõi hoàn toàn thuần **không bắt buộc** phải dùng Monad. Nếu một hàm `switch` rõ ràng và có kiểu đầu ra đầy đủ là cách tốt nhất để nêu luật nghiệp vụ, đó vẫn là thiết kế theo nguyên tắc lõi hàm.

### 11.4. Eager và lazy là một chiều thiết kế khác

Lõi có thể tính tất cả dữ liệu ngay (*eager*) hoặc tạo một kế hoạch/luồng được diễn giải khi cần (*lazy*). Điều quyết định tính thuần của lõi là **hành vi quan sát được và phụ thuộc vào đầu vào**, không phải thời điểm consumer yêu cầu tính.

Một đối tượng mô tả lệnh gửi email là **dữ liệu thuần** khi được tạo, nhưng trình thông dịch lệnh ở lớp ngoài vẫn thực hiện tác dụng phụ. Ngược lại, hoãn một lời gọi `fetch` bằng thunk chỉ dời thời điểm tác dụng phụ xảy ra chứ không biến I/O thành pure function.

## 12. Chọn ranh giới hợp lý trong dự án thật

Một số cách chia mã đều có thể phù hợp, tùy quy mô:

| Quy mô và đặc điểm | Cách tổ chức gợi ý | Lưu ý |
| --- | --- | --- |
| Hàm nghiệp vụ nhỏ, một vài điều kiện | Pure function + handler gọi I/O | Không cần tạo nhiều interface không dùng |
| API có nhiều nguồn dữ liệu | Core domain functions + application service + adapter | Giữ phụ thuộc từ shell vào core, không ngược lại |
| Workflow có nhiều kết quả hoặc lỗi | Decision/Result có kiểu + executor | Phân biệt trạng thái dự kiến và đã commit |
| Hệ thống xử lý sự kiện, cần tin cậy | Core tạo event/intents + outbox/worker | Cần idempotency, retry và giám sát |
| Nhiều môi trường test/sản xuất | Cổng Clock/Repository/Notifier nhỏ | Không tạo một “God Dependencies” trăm phương thức |

### 12.1. Quy trình refactor từng bước

Nếu đang có một hàm trộn nhiều thứ, có thể làm theo tiến trình an toàn:

1. **Liệt kê đầu vào thực sự:** dữ liệu từ DB, thời gian, cấu hình, phiên bản, feature flag, giá trị ngẫu nhiên.
2. **Liệt kê side effect:** ghi DB, gửi email, tạo file, gọi HTTP, phát sự kiện, ghi log.
3. **Trích phần quyết định:** chuyển các đầu vào thành tham số của một hàm thuần, tạo một kiểu kết quả rõ ràng.
4. **Định nghĩa trách nhiệm thực thi:** lớp ngoài lấy dữ liệu, gọi lõi, lưu kết quả, xử lý lỗi hạ tầng.
5. **Đặt ranh giới giao dịch:** quyết định nào phải được commit nguyên tử? Hành động nào phải làm qua outbox?
6. **Tiêm phụ thuộc khó kiểm soát:** Clock, RNG, repository, gateway; giữ interface nhỏ và có hợp đồng cụ thể.
7. **Viết test cho lõi trước:** ca chuẩn, ca lỗi, mốc biên, bất biến và các luật miền nghiệp vụ.
8. **Viết test cho lớp ngoài và adapter:** số lần gọi, conflict, rollback, retry, idempotency, lỗi I/O.
9. **Đo và điều chỉnh:** chỉ tối ưu hoặc tăng tầng abstraction khi có lý do từ yêu cầu thật.

### 12.2. Dấu hiệu ranh giới bị đặt sai

- Hàm mang tên `calculate...` nhưng tự gọi HTTP hoặc gửi email.
- Test tính toán nghiệp vụ bắt buộc phải khởi động database.
- Cùng quy tắc hết hạn được lặp trong HTTP handler, scheduler và background job.
- Domain object cần import SDK gửi email chỉ để cập nhật trạng thái.
- Hàm thuần nhận `Dependencies` có phương thức `now()` hoặc `random()` rồi gọi chúng; như vậy đầu vào môi trường chưa thật sự được đưa thành **giá trị**.
- Lõi trả một `Promise` bắt đầu thực hiện I/O thay vì một giá trị quyết định hoặc mô tả tác vụ.
- Cứ thấy “event” là lập tức gửi ra ngoài, không quan tâm transaction đã commit hay chưa.
- Lớp ngoài tự viết lại `if` nghiệp vụ thay vì gọi hàm quyết định đã có.

Không phải mọi trường hợp trên đều là lỗi nghiêm trọng, nhưng chúng là tín hiệu cần kiểm tra mức độ tách trách nhiệm.

## 13. Những hiểu nhầm thường gặp

1. **“Functional core là phần không có `if` hay vòng lặp.”** Sai. Hàm thuần vẫn có thể dùng điều kiện, đệ quy và vòng lặp cục bộ; điều quan trọng là không có hiệu ứng quan sát được ngoài kết quả.
2. **“Imperative shell là mã xấu nên phải loại bỏ.”** Sai. Ứng dụng vẫn cần I/O, thời gian, ngẫu nhiên, lưu trữ và giao tiếp với người dùng. Mẫu thiết kế giúp chúng được đặt đúng nơi.
3. **“Tiêm repository làm hàm thuần.”** Sai. Hàm gọi `repository.findById` vẫn quan sát trạng thái ngoài; tiêm phụ thuộc chỉ làm nó dễ kiểm soát hơn.
4. **“Trả event đồng nghĩa đã gửi thông báo.”** Sai. Event trong kết quả của lõi chưa được commit; email chỉ được gửi khi lớp ngoài thực sự thực hiện.
5. **“Bất biến nghĩa là không cần kiểm soát cạnh tranh.”** Sai. Hai bản sao bất biến của cùng trạng thái cũ vẫn có thể đưa ra quyết định xung đột khi ghi.
6. **“Bọc mọi I/O trong `Result` là hết side effect.”** Sai. `Result` biểu diễn thành công/thất bại bằng dữ liệu, còn I/O vẫn xảy ra tại runtime.
7. **“Dùng outbox bảo đảm email chỉ gửi đúng một lần.”** Sai. Outbox thường giúp chống mất ý định gửi sau commit, nhưng bên nhận có thể nhận lặp; cần idempotency hoặc cơ chế phát hiện trùng thích hợp.
8. **“Tất cả logic phải đặt trong một hàm thuần duy nhất.”** Sai. Lõi là tập các phép biến đổi nhỏ có thể hợp thành, miễn đầu vào/đầu ra rõ nghĩa.
9. **“Dùng Functor/Monad mới được coi là thiết kế bằng hàm.”** Sai. Hàm thuần và dữ liệu bất biến là nền tảng; abstraction dùng khi thực sự làm rõ mô hình.
10. **“Phân tách lõi/shell sẽ tự làm hệ thống nhanh hơn.”** Không nhất thiết. Đây là công cụ tăng tính đúng đắn và khả năng bảo trì; chi phí runtime cần được đo riêng.

## 14. Bài tập thực hành

**Bài 1 — Chỉ ra tác dụng phụ.** Với `approveOrderMixed` ở mục 1, hãy đánh dấu những dòng đọc dữ liệu ngoài, đọc đồng hồ, ghi DB và gửi email. Dòng nào là quy tắc nghiệp vụ có thể tách thành một pure function?

**Bài 2 — Quyết định thuần.** Viết `decideApproval(order, nowMs)` sao cho chỉ `draft` chưa hết hạn được duyệt. Giải thích cách kiểm tra đơn ở thời điểm `nowMs = expiresAtMs` mà không cần mock `Date.now()`.

**Bài 3 — Trạng thái bất biến.** Sau khi lõi duyệt một `Order` có `version = 4`, giá trị mới cần có `version` bao nhiêu? Vì sao không sửa trực tiếp `order.status`?

**Bài 4 — Nhánh lỗi.** Giải thích khác nhau giữa `{kind:"rejected", reason:"expired"}`, `{kind:"not-found"}`, `{kind:"conflict"}` và một ngoại lệ do database mất kết nối. Những trường hợp nào có thể ánh xạ thành lỗi HTTP dự kiến?

**Bài 5 — Kiểm thử lớp ngoài.** Tạo một fake Clock trả `1_000` và một fake repository có đơn ở trạng thái `cancelled`. Gọi `approveOrder`; xác nhận rằng `saveWithOutbox` **không được gọi**. Vì sao đây là test điều phối thay vì test lõi?

**Bài 6 — Outbox và retry.** Giả sử DB commit thành công nhưng tiến trình gửi email bị dừng trước khi đánh dấu sự kiện đã xử lý. Nếu bộ xử lý gửi lại email, cần thiết kế gì để tránh tác dụng phụ trùng không mong muốn?

**Bài 7 — Tính đồng thời.** Hai request cùng đọc Order ở version `5` rồi cùng đưa ra quyết định duyệt. Hãy mô tả cách optimistic locking đảm bảo chỉ một cập nhật được commit và request còn lại nhận `conflict`.

**Bài 8 — Phân loại công việc.** Hãy xếp từng thao tác sau vào lõi hoặc lớp ngoài, kèm lý do: tính thuế từ giá trị đã cho; đọc cấu hình từ environment; phân tích chuỗi JSON đã có; gửi thông báo; kiểm tra token hết hạn bằng timestamp được truyền; lấy timestamp từ Clock; quyết định mã lỗi nghiệp vụ; chuyển mã lỗi thành HTTP status.

**Bài 9 — Thiết kế kế hoạch hành động.** Hãy định nghĩa kiểu dữ liệu cho một `EffectIntent` yêu cầu gửi thông báo. Làm sao khẳng định object này chỉ **mô tả** hành động chứ không tự thực hiện I/O?

### Gợi ý đáp án

- **Bài 1:** `findById`, `Date.now`, `save` và `sendApproved` là các điểm tương tác môi trường; điều kiện trạng thái/hết hạn và trạng thái mới có thể chuyển vào lõi.
- **Bài 2:** Truyền `nowMs` là số mili giây; điều kiện hết hạn dùng `nowMs >= expiresAtMs`; không cần đồng hồ thật.
- **Bài 3:** Version mới là `5`; tạo `{ ...order, status:"approved", version:5 }` để không sửa tham số.
- **Bài 4:** `rejected` là từ chối do luật nghiệp vụ, `not-found` là thiếu dữ liệu, `conflict` là cạnh tranh cập nhật; database mất kết nối là lỗi hạ tầng. HTTP mapping phụ thuộc hợp đồng API.
- **Bài 5:** Lõi từ chối đơn hủy; shell không được commit khi đã bị từ chối. Test kiểm tra **có gọi hay không gọi adapter**, không chỉ kết quả hàm quyết định.
- **Bài 6:** Dùng định danh event duy nhất, chính sách retry và cơ chế idempotency/deduplication ở nơi có thể kiểm soát.
- **Bài 7:** Câu lệnh cập nhật `WHERE version = 5` thành công cho request đầu; request sau không tìm thấy version cũ nên nhận `conflict`.
- **Bài 8:** Lõi: tính thuế, parse JSON từ chuỗi đã có (nếu lỗi được biểu diễn đúng), kiểm tra hết hạn từ timestamp, quyết định mã lỗi. Shell: đọc env, gửi thông báo, đọc Clock, ánh xạ lỗi sang HTTP tại ranh giới giao thức.
- **Bài 9:** Ví dụ `{kind:"NotifyCustomer", orderId, email}`; object chỉ là dữ liệu. Việc gửi thật cần một interpreter/adapter riêng.

## Kết luận

**Functional Core – Imperative Shell tách câu hỏi “nên làm gì?” khỏi câu hỏi “làm việc đó bằng cách nào, với hệ thống nào và khi nào?”.** Lõi nhận dữ liệu đã được cung cấp, thực hiện các phép biến đổi thuần và trả quyết định hoặc kế hoạch hành động; lớp ngoài đọc môi trường, điều phối I/O và chịu trách nhiệm thực thi. Nhờ đó, logic nghiệp vụ trở nên dễ kiểm thử, dễ tái sử dụng và dễ suy luận bằng các nguyên tắc lập trình hàm.

Dù vậy, các vấn đề transaction, concurrency, retry, idempotency và lỗi I/O vẫn phải được giải quyết ở ranh giới thực thi. Thiết kế tốt không tìm cách “xóa” tất cả tác dụng phụ khỏi ứng dụng, mà **làm chúng rõ ràng, có vị trí và có hợp đồng**, đồng thời bảo vệ lõi quyết định khỏi những phụ thuộc không cần thiết.
