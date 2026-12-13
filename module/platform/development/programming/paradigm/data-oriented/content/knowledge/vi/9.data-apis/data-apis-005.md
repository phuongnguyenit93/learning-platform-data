# Tách lệnh thay đổi dữ liệu khỏi truy vấn đọc dữ liệu

## Mục tiêu bài học

Trong chương **API dữ liệu** của **Data Oriented Programming**, việc tách *mô hình dữ liệu* khỏi *hàm xử lý* vẫn chưa đủ nếu một API vừa trả thông tin vừa âm thầm làm thay đổi trạng thái. Khi đó, người gọi khó biết liệu thao tác đọc có an toàn để lặp lại, cache, dùng cho báo cáo hoặc chạy song song với các tác vụ khác hay không.

Một thiết kế dễ suy luận nên phân biệt rõ:

- **Command (lệnh):** diễn đạt ý định yêu cầu hệ thống **thay đổi trạng thái**, có thể được chấp nhận hoặc từ chối theo quy tắc nghiệp vụ.
- **Query (truy vấn):** yêu cầu **quan sát trạng thái hoặc kết quả tính toán**, không thay đổi trạng thái nghiệp vụ chỉ vì có người đọc.

Tư duy này thường được gọi là **Command–Query Separation (CQS)**. Khi được áp dụng ở mức kiến trúc với các mô hình đọc/ghi riêng, nó có thể trở thành **Command Query Responsibility Segregation (CQRS)**. Không phải cứ tách hai hàm là phải dùng hai cơ sở dữ liệu, hàng đợi sự kiện hoặc event sourcing.

Sau bài học, bạn có thể:

1. Thiết kế hợp đồng command/query cho một miền dữ liệu cụ thể, thay vì tạo API “làm đủ mọi việc”.
2. Viết lệnh gồm **định danh, ý định, dữ liệu thay đổi và phiên bản kỳ vọng**; kiểm tra lệnh ở ranh giới hệ thống.
3. Viết các hàm chuyển trạng thái trả về **dữ liệu mới**, tách biệt khỏi hàm đọc và biểu diễn kết quả truy vấn.
4. Xử lý các trường hợp đọc snapshot cũ, ghi cạnh tranh, gửi lặp yêu cầu và độ trễ đồng bộ read model.
5. Cân nhắc lợi ích và chi phí khi tách biểu diễn đọc/ghi phục vụ tính cục bộ bộ nhớ, xử lý theo lô, ECS hoặc phép tính số có khả năng vector hóa.

## 1. Ranh giới command và query là hợp đồng về hiệu ứng

Xét chức năng đơn hàng. Người dùng cần mở đơn, tăng số lượng sản phẩm và xác nhận gửi đơn.

| Nhu cầu | Loại thao tác | Hợp đồng cần bảo đảm |
| --- | --- | --- |
| Xem đơn O-501 | Query | Trả dữ liệu quan sát được; không tự thay số lượng hoặc trạng thái đơn |
| Xem tổng tiền | Query | Tính từ phiên bản đơn xác định, không sửa dòng hàng |
| Thay số lượng dòng L-1 thành 4 | Command | Kiểm tra quyền, trạng thái đơn, số lượng, phiên bản trước khi ghi |
| Gửi đơn để xử lý | Command | Chỉ chuyển từ trạng thái hợp lệ; mỗi lần chuyển phải được ghi nhận |
| Xem các đơn đã gửi | Query | Trả danh sách theo tiêu chí lọc và chính sách độ mới được công bố |

Một query không có nghĩa là **toàn bộ hạ tầng tuyệt đối không tạo ra hiệu ứng phụ**: máy chủ vẫn có thể ghi log truy cập, tăng bộ đếm quan sát hoặc tạo cache nội bộ. Điều quan trọng là **truy vấn không được âm thầm thay đổi trạng thái nghiệp vụ mà người dùng đang hỏi đến**. Cũng không nên để phép đếm lượt xem hoặc cập nhật lịch sử truy cập không rõ hợp đồng làm thay đổi kết quả của các truy vấn sau.

Command và query khác với event:

- **Command:** *“Hãy thay số lượng dòng L-1 thành 4.”* Nó biểu thị **ý định**, có thể bị từ chối.
- **Event:** *“Số lượng dòng L-1 đã đổi từ 2 thành 4 ở phiên bản 2.”* Nó mô tả **một sự kiện đã xảy ra** theo một hợp đồng nhất định.
- **Query:** *“Số lượng của dòng L-1 hiện là bao nhiêu?”* Nó hỏi dữ liệu quan sát được.

Không nên gửi event như thể đó là lệnh còn chờ phê duyệt. Tương tự, hàm đọc không nên tự quyết định một chuyển trạng thái mới.

### Một API dễ gây lỗi

```ts
// Không nên trộn truy vấn và thay đổi nghiệp vụ như sau:
type MutableOrder = { status: "draft" | "submitted" };

function getOrderAndMarkSubmitted(order: MutableOrder): MutableOrder {
  order.status = "submitted"; // Tác dụng phụ khó đoán từ tên "get..."
  return order;
}
```

Nếu màn hình chỉ muốn tải dữ liệu để hiển thị nhưng lại gọi hàm này, đơn có thể bị chuyển trạng thái ngoài ý muốn. Mọi thao tác đọc lại, cache miss, retry hoặc tái tải trang đều trở nên nguy hiểm. Đặt tên đúng chỉ là bước đầu; cần **tách quyền ghi khỏi đường đi của truy vấn**.

## 2. Biểu diễn dữ liệu miền nghiệp vụ theo hợp đồng rõ ràng

Ta dùng một đơn hàng nhỏ để theo dõi mọi phép biến đổi. Giá trong ví dụ được ghi bằng **số nguyên VND**, và giá trị đơn là tổng `quantity × unitPriceVnd` của các dòng. Đây là chỉ số giá trị đơn minh họa, chưa tính thuế, chiết khấu, vận chuyển hay hoàn tiền.

```ts
type OrderStatus = "draft" | "submitted" | "cancelled";

type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  version: number;
  lines: readonly OrderLine[];
}>;

const orderV1: Order = {
  id: "O-501",
  customerId: "C-01",
  status: "draft",
  version: 1,
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};
```

**Bất biến nghiệp vụ** của ví dụ:

- `id` và `lineId` là định danh ổn định; các `lineId` của cùng đơn không trùng nhau.
- `quantity` là số nguyên dương an toàn; `unitPriceVnd` là số nguyên không âm an toàn.
- `version` là số nguyên dương tăng khi một lệnh cập nhật được chấp nhận.
- Chỉ đơn ở trạng thái `draft` mới được thay số lượng hoặc gửi.
- Việc thay số lượng giữ nguyên giá đã chốt trên dòng; nó không tra giá mới từ danh mục sản phẩm.
- Tổng tiền và mọi phép nhân/tổng cộng cần nằm trong giới hạn `Number.isSafeInteger` của JavaScript.

Khi nhận dữ liệu từ API/DB, phải **kiểm tra** các điều kiện này. Khai báo `Readonly` chỉ là hợp đồng kiểu của TypeScript, không tự kiểm tra dữ liệu JSON và không khóa object JavaScript ở runtime.

### Hàm xử lý dữ liệu thuần

```ts
function totalVnd(order: Order): number {
  let total = 0;

  for (const line of order.lines) {
    if (
      !Number.isSafeInteger(line.quantity) || line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) || line.unitPriceVnd < 0
    ) {
      throw new Error("Dòng đơn hàng không hợp lệ");
    }

    const lineAmount = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineAmount)) {
      throw new Error("Giá trị dòng vượt giới hạn số nguyên an toàn");
    }

    total += lineAmount;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng đơn vượt giới hạn số nguyên an toàn");
    }
  }

  return total;
}

console.log(totalVnd(orderV1)); // 380000
```

`totalVnd` chỉ tính toán trên đầu vào. Với cùng một `Order` hợp lệ và không bị sửa, nó trả cùng giá trị. Chức năng này có thể được gọi từ query, bộ kiểm tra lệnh hoặc báo cáo mà không cần giữ trạng thái riêng trong object đơn hàng.

## 3. Command diễn đạt ý định, không phải ghi trực tiếp vào object

Một command nên nói rõ **muốn làm gì**, **áp dụng với bản ghi nào** và **đang dựa trên phiên bản nào**. Ta có hai loại lệnh:

```ts
type ChangeLineQuantity = Readonly<{
  type: "ChangeLineQuantity";
  commandId: string;
  orderId: string;
  expectedVersion: number;
  lineId: string;
  quantity: number;
}>;

type SubmitOrder = Readonly<{
  type: "SubmitOrder";
  commandId: string;
  orderId: string;
  expectedVersion: number;
}>;

type OrderCommand = ChangeLineQuantity | SubmitOrder;

const changeCommand: ChangeLineQuantity = {
  type: "ChangeLineQuantity",
  commandId: "REQ-001",
  orderId: "O-501",
  expectedVersion: 1,
  lineId: "L-1",
  quantity: 4,
};
```

Sử dụng **discriminated union** với trường `type` giúp mã xử lý biết chính xác lệnh nào đang được yêu cầu. `commandId` là định danh yêu cầu để phục vụ xử lý retry/idempotency ở hạ tầng; nó không có nghĩa mọi lệnh tự động an toàn nếu được gửi lặp.

`expectedVersion` biểu thị ý định “chỉ chấp nhận lệnh nếu đơn vẫn là phiên bản mà tôi đã đọc”. Nếu lệnh đến sau một cập nhật khác, hệ thống nên báo xung đột và yêu cầu người gọi lấy lại phiên bản mới thay vì ghi đè không kiểm soát.

**Không nên thiết kế lệnh dạng `UpdateOrder(order: Order)` cho phép client gửi toàn bộ object rồi thay thẳng vào bộ nhớ lưu trữ.** Cách đó khó kiểm soát trường nào được phép ghi, dễ làm mất thay đổi đồng thời và vô tình mở quyền sửa các trường như `version`, `customerId` hoặc giá đã chốt.

## 4. Tách quyết định nghiệp vụ khỏi hành động lưu trữ

Một hàm **chuyển trạng thái thuần** nhận snapshot hiện tại và command hợp lệ, rồi trả về snapshot mới. Hàm có thể từ chối lệnh bằng lỗi, nhưng không thay đổi object đầu vào hoặc tự truy cập mạng/cơ sở dữ liệu.

```ts
function nextVersion(current: number): number {
  if (!Number.isSafeInteger(current) || current < 1) {
    throw new Error("Phiên bản hiện tại không hợp lệ");
  }

  const next = current + 1;
  if (!Number.isSafeInteger(next)) {
    throw new Error("Phiên bản vượt giới hạn an toàn");
  }
  return next;
}

function evolveOrder(current: Order, command: OrderCommand): Order {
  if (command.orderId !== current.id) {
    throw new Error("Lệnh không thuộc đơn hàng này");
  }
  if (
    !Number.isSafeInteger(command.expectedVersion) ||
    command.expectedVersion !== current.version
  ) {
    throw new Error("Xung đột phiên bản đơn hàng");
  }

  if (command.type === "ChangeLineQuantity") {
    if (current.status !== "draft") {
      throw new Error("Chỉ được sửa đơn nháp");
    }
    if (
      !Number.isSafeInteger(command.quantity) ||
      command.quantity <= 0
    ) {
      throw new Error("Số lượng phải là số nguyên dương an toàn");
    }

    let found = false;
    const nextLines = current.lines.map((line) => {
      if (line.lineId !== command.lineId) return line;
      found = true;
      return { ...line, quantity: command.quantity };
    });

    if (!found) throw new Error("Không tìm thấy dòng hàng");

    const updated: Order = {
      ...current,
      lines: nextLines,
      version: nextVersion(current.version),
    };
    totalVnd(updated); // Kiểm tra tổng ở phiên bản mới.
    return updated;
  }

  if (command.type === "SubmitOrder") {
    if (current.status !== "draft") {
      throw new Error("Chỉ được gửi đơn nháp");
    }
    if (current.lines.length === 0) {
      throw new Error("Không thể gửi đơn không có dòng hàng");
    }

    totalVnd(current);
    return {
      ...current,
      status: "submitted",
      version: nextVersion(current.version),
    };
  }

  // Nếu sau này thêm loại lệnh, TypeScript có thể yêu cầu xử lý đủ nhánh.
  const neverCommand: never = command;
  throw new Error("Lệnh chưa được hỗ trợ: " + String(neverCommand));
}
```

Hai điều đáng chú ý:

1. Trong nhánh `ChangeLineQuantity`, hàm tạo **mảng dòng mới và object mới cho dòng thay đổi**; các dòng không đổi được dùng lại bằng tham chiếu. Cách chia sẻ cấu trúc này an toàn khi những object được chia sẻ thực sự không bị sửa bởi bất kỳ writer nào khác.
2. Nhánh `SubmitOrder` trả về object đơn mới với `status` và `version` đã thay đổi. Vì nó không chỉnh `lines`, mảng dòng có thể được tái sử dụng nếu hợp đồng bất biến được tuân thủ.

**Phân biệt hai khái niệm:** `evolveOrder` kiểm tra phiên bản trên snapshot được đưa vào, nhưng không bảo đảm giao dịch cập nhật là **nguyên tử** ở cơ sở dữ liệu thật. Để chống lost update ở nhiều tiến trình, phải kiểm tra phiên bản và ghi kết quả trong cùng một thao tác lưu trữ có bảo đảm phù hợp (xem mục 8).

### Luồng chạy thử

```ts
const orderV2 = evolveOrder(orderV1, changeCommand);

console.log(totalVnd(orderV1)); // 380000, không đổi
console.log(totalVnd(orderV2)); // 680000
console.log(orderV1.version);   // 1
console.log(orderV2.version);   // 2

const submitCommand: SubmitOrder = {
  type: "SubmitOrder",
  commandId: "REQ-002",
  orderId: "O-501",
  expectedVersion: 2,
};

const orderV3 = evolveOrder(orderV2, submitCommand);

console.log(orderV3.status);  // "submitted"
console.log(orderV3.version); // 3
console.log(orderV2.status);  // "draft", giữ nguyên
```

Các phiên bản có thể cùng tồn tại để reader đã lấy snapshot cũ hoàn tất công việc. Đối với hành vi hiển thị “mới nhất”, hệ thống cần định nghĩa lúc nào reader phải chuyển sang phiên bản mới.

## 5. Query trả biểu diễn phục vụ việc đọc, không trả quyền ghi

Không phải mọi reader đều cần toàn bộ cấu trúc `Order`. Trang chi tiết cần danh sách dòng, còn danh sách đơn chỉ cần mã đơn, trạng thái và tổng tiền. Ta có thể định nghĩa hai **read DTO** (*Data Transfer Object*):

```ts
type OrderDetail = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  version: number;
  lines: readonly OrderLine[];
  totalVnd: number;
}>;

type OrderSummary = Readonly<{
  id: string;
  status: OrderStatus;
  version: number;
  totalVnd: number;
}>;

function getOrderDetail(order: Order): OrderDetail {
  return {
    id: order.id,
    customerId: order.customerId,
    status: order.status,
    version: order.version,
    // Không trả trực tiếp tham chiếu mảng nguồn cho đối tượng lạ.
    lines: order.lines.map((line) => ({ ...line })),
    totalVnd: totalVnd(order),
  };
}

function getOrderSummary(order: Order): OrderSummary {
  return {
    id: order.id,
    status: order.status,
    version: order.version,
    totalVnd: totalVnd(order),
  };
}

console.log(getOrderSummary(orderV1));
// { id: "O-501", status: "draft", version: 1, totalVnd: 380000 }

console.log(getOrderSummary(orderV3));
// { id: "O-501", status: "submitted", version: 3, totalVnd: 680000 }
```

`getOrderDetail` sao chép mảng và từng object dòng vì ví dụ giả định DTO có thể đi qua một ranh giới mà bên nhận không đáng tin cậy hoặc có thể giữ kiểu mutable ở runtime. Với API JSON, bước tuần tự hóa thường đã tạo một biểu diễn độc lập; khi truyền trực tiếp object trong cùng tiến trình, phải xét bí danh tham chiếu. Nếu các bên đều tuân thủ hợp đồng bất biến, có thể chọn chia sẻ an toàn thay vì sao chép mọi lần đọc.

`Readonly` chỉ giúp kiểm tra kiểu; nó **không** bảo đảm DTO không thể bị sửa ở runtime. Tính bất biến quan sát được đến từ chính sách quyền sở hữu, sao chép đúng cấp, đóng băng phù hợp hoặc ranh giới tuần tự hóa.

Một query nên có những thuộc tính sau:

- **Không thay đổi trạng thái nghiệp vụ** của đơn mà nó đọc.
- **Có đầu ra rõ ràng**: trường nào được trả, có che dữ liệu nhạy cảm không, đơn vị đo và điều kiện lọc là gì.
- **Có chính sách thời điểm**: trả phiên bản mới nhất mà nguồn đang cung cấp hay cho phép read model chậm một khoảng.
- **Có kiểm tra quyền đọc** độc lập với quyền gửi lệnh thay đổi đơn.
- **Không yêu cầu client hiểu mô hình lưu trữ**: query có thể trả DTO thay vì phơi bày `Map`, buffer hoặc các cột SoA nội bộ.

## 6. Kết hợp command và query ở ranh giới ứng dụng

Trong ví dụ học tập một tiến trình, có thể dùng một `Map` riêng làm nơi lưu trạng thái. Hàm đọc gọi phép chiếu; hàm ghi kiểm tra lệnh rồi cập nhật bản ghi trong store.

```ts
const orderStore = new Map<string, Order>([
  [orderV1.id, orderV1],
]);

function queryDetail(orderId: string): OrderDetail {
  const current = orderStore.get(orderId);
  if (!current) throw new Error("Không tìm thấy đơn");
  return getOrderDetail(current);
}

function executeCommand(
  command: OrderCommand
): Readonly<{ orderId: string; version: number }> {
  const current = orderStore.get(command.orderId);
  if (!current) throw new Error("Không tìm thấy đơn");

  const next = evolveOrder(current, command);
  orderStore.set(command.orderId, next);

  return { orderId: next.id, version: next.version };
}

const detailBefore = queryDetail("O-501");
const result = executeCommand(changeCommand);
const detailAfter = queryDetail("O-501");

console.log(detailBefore.totalVnd); // 380000
console.log(result.version);        // 2
console.log(detailAfter.totalVnd);  // 680000
```

Đây là **adapter lưu trữ trong bộ nhớ để minh họa**: `executeCommand` dùng `Map.set` vì store là nơi **được giao quyền ghi**, trong khi `evolveOrder` và các hàm query vẫn tách rời. Sửa nội bộ một `Map` do module sở hữu không mâu thuẫn với chủ đích hạn chế trạng thái biến đổi không kiểm soát.

Ví dụ chưa có persistence, xác thực người dùng, phân quyền, log commandId bền vững hoặc nhiều tiến trình. Đặc biệt, nó **không phải mẫu giao dịch nhiều máy chủ**; không nên copy nguyên xi để xử lý đơn hàng thật khi có cạnh tranh ghi.

Một đường đi dữ liệu có thể mô tả như sau:

```mermaid
flowchart LR
    A["API nhận yêu cầu"] --> B{"Command hay Query?"}
    B -->|Command| C["Kiểm tra dữ liệu và quyền ghi"]
    C --> D["Tính trạng thái mới"]
    D --> E["Ghi có điều kiện vào nguồn có thẩm quyền"]
    B -->|Query| F["Đọc snapshot / read model"]
    F --> G["Chiếu sang DTO"]
    G --> H["Trả dữ liệu cho client"]
    E --> I["Trả kết quả lệnh"]
```

Trong ứng dụng thật, lớp orchestration của command có thể phải thực hiện xác thực, giao dịch, xuất event và kiểm tra idempotency. Phần tính toán miền nghiệp vụ nên vẫn có đầu vào/đầu ra rõ ràng để có thể kiểm thử độc lập.

## 7. Kiểm tra command từ bên ngoài: TypeScript không thay validation

Một request JSON đến từ mạng phải được coi là `unknown`. Ép kiểu `payload as ChangeLineQuantity` chỉ thay đổi cách compiler hiểu mã, không làm dữ liệu an toàn ở runtime.

```ts
function isRecord(value: unknown): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function nonEmptyId(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new Error(field + ": phải là chuỗi");
  }
  const id = value.trim();
  if (!/^[A-Za-z0-9-]{1,60}$/.test(id)) {
    throw new Error(field + ": định danh không hợp lệ");
  }
  return id;
}

function parseChangeQuantity(input: unknown): ChangeLineQuantity {
  if (!isRecord(input) || input.type !== "ChangeLineQuantity") {
    throw new Error("Loại command không hợp lệ");
  }

  if (
    typeof input.expectedVersion !== "number" ||
    !Number.isSafeInteger(input.expectedVersion) ||
    input.expectedVersion < 1
  ) {
    throw new Error("expectedVersion không hợp lệ");
  }

  if (
    typeof input.quantity !== "number" ||
    !Number.isSafeInteger(input.quantity) ||
    input.quantity <= 0
  ) {
    throw new Error("quantity phải là số nguyên dương an toàn");
  }

  return {
    type: "ChangeLineQuantity",
    commandId: nonEmptyId(input.commandId, "commandId"),
    orderId: nonEmptyId(input.orderId, "orderId"),
    expectedVersion: input.expectedVersion,
    lineId: nonEmptyId(input.lineId, "lineId"),
    quantity: input.quantity,
  };
}
```

Hàm này là ví dụ xác thực **hình dạng yêu cầu**. Nó không chứng minh người gọi sở hữu đơn, không kiểm tra quyền tác nghiệp, không kiểm tra đơn có tồn tại, và không thay thế các bất biến được xác minh bởi `evolveOrder` và kho lưu trữ.

Nên xác định riêng:

- **Authentication:** người gọi là ai?
- **Authorization:** người gọi được xem hoặc sửa **đơn hàng cụ thể** này không?
- **Validation:** request có đúng cấu trúc, miền giá trị và dữ liệu nghiệp vụ không?
- **Concurrency control:** trạng thái đơn có còn phù hợp với phiên bản mà người gọi dựa vào không?
- **Persistence:** việc ghi được thực hiện và xác nhận như thế nào?

Đặc biệt, `customerId` hoặc quyền sửa đơn không nên được tin chỉ vì client tự khai trong body request. Phân quyền phải dựa trên danh tính đã xác thực và nguồn có thẩm quyền.

## 8. Ghi cạnh tranh, retry và tính idempotent

### 8.1. Kiểm tra phiên bản phải nguyên tử với thao tác ghi

Giả sử người A và B đều đọc `version = 1`. A gửi lệnh đổi số lượng thành 4; B gửi lệnh đổi thành 5.

Nếu hệ thống chỉ làm “đọc → kiểm tra version → tính toán → ghi” trong các bước không được bảo vệ, hai tiến trình có thể cùng vượt qua bước kiểm tra và ghi đè lẫn nhau. Đây là lỗi **lost update**.

Một cách bảo vệ ở tầng lưu trữ là **optimistic concurrency control**:

```sql
-- Minh họa ý tưởng, không phải toàn bộ schema lưu các dòng đơn.
UPDATE orders
SET version = 2
WHERE id = 'O-501' AND version = 1;

-- Phải xác nhận đúng 1 dòng được cập nhật.
-- Các thay đổi dòng hàng và việc tăng version phải nằm
-- trong cùng giao dịch hoặc thao tác nguyên tử phù hợp.
```

Nếu có 0 dòng được cập nhật, đó có thể là đơn không tồn tại hoặc phiên bản đã đổi; hệ thống cần phân biệt và trả lỗi có ý nghĩa. Thực tế nên dùng tham số truy vấn, kiểm tra quyền và thực hiện các thay đổi liên quan **trong cùng phạm vi giao dịch có bảo đảm**.

`evolveOrder` vẫn có giá trị: nó mô tả chính sách nghiệp vụ và tạo trạng thái kế tiếp từ snapshot. Nhưng **repository** mới là nơi thực thi kiểm tra/ghi có điều kiện ở nguồn dữ liệu có thẩm quyền.

### 8.2. `expectedVersion` khác với `commandId`

Một client có thể gửi lệnh, máy chủ xử lý thành công nhưng kết nối đứt trước khi client nhận phản hồi. Client gửi lại cùng lệnh với `expectedVersion = 1`; lúc này đơn đã ở version 2. Nếu chỉ dùng phiên bản, lần gửi lại sẽ bị báo xung đột, dù lệnh gốc đã thành công.

`commandId` hoặc idempotency key giúp nhận ra **đây là một lần gửi lặp của cùng yêu cầu**. Thiết kế thực tế thường cần:

1. Xác định phạm vi duy nhất của key (ví dụ theo người gọi + endpoint + `commandId`).
2. Lưu fingerprint nội dung và kết quả xử lý của key.
3. Từ chối việc **tái dùng cùng key với payload khác**.
4. Khi nhận lại cùng key và cùng payload, trả kết quả đã ghi nhận thay vì chạy command lần nữa.
5. Ghi kết quả idempotency **cùng giao dịch** với thay đổi nghiệp vụ nếu cần bảo đảm chắc chắn.

Một `Set` trong bộ nhớ có thể minh họa deduplication nhưng không đủ cho triển khai nhiều máy chủ, khởi động lại tiến trình hoặc các yêu cầu đang chạy đồng thời. Hơn nữa, **idempotent theo kết quả nghiệp vụ** không đồng nghĩa với không bao giờ ghi log hay xử lý HTTP lại.

### 8.3. Command không nhất thiết luôn thành công

Một lệnh có thể bị từ chối do hết hạn phiên bản, trạng thái không cho phép, dữ liệu sai hoặc thiếu quyền. Hãy thiết kế các kết quả rõ ràng thay vì “âm thầm bỏ qua”:

| Tình huống | Phản hồi ứng dụng phù hợp |
| --- | --- |
| Dữ liệu request không đúng hợp đồng | Lỗi validation với trường sai |
| Không có quyền sửa đơn | Lỗi phân quyền (theo chính sách che giấu tài nguyên) |
| Đơn không tồn tại | Lỗi not found |
| `expectedVersion` đã cũ | Lỗi conflict; hướng dẫn tải phiên bản mới |
| Đơn đã `submitted` nhưng yêu cầu sửa số lượng | Lỗi vi phạm quy tắc chuyển trạng thái |
| Lệnh được ghi thành công | Trả mã đơn và phiên bản mới, hoặc trạng thái xử lý nếu bất đồng bộ |

Không phải mọi lỗi đều là `500`; nhưng mã HTTP cụ thể cần thống nhất với hợp đồng API công khai của hệ thống.

## 9. Có cần mô hình đọc riêng theo CQRS không?

**CQS** có thể được áp dụng ngay trong một module với cùng bảng dữ liệu. **CQRS ở cấp kiến trúc** có thể mở rộng tới các mô hình/đường đọc và ghi riêng biệt. Chỉ chọn cách tách mạnh hơn khi có nhu cầu:

- Đường ghi cần bảo vệ bất biến nghiệp vụ và kiểm soát cạnh tranh.
- Đường đọc có nhiều kiểu truy vấn, cần index riêng hoặc dữ liệu dẫn xuất.
- Tải đọc lớn hơn tải ghi đáng kể, khiến read model chuyên biệt đáng để duy trì.
- Một số màn hình chấp nhận dữ liệu chậm hơn vài giây để giảm chi phí đọc nguồn.
- Có năng lực theo dõi độ trễ, xử lý sự kiện lặp, khôi phục projection và đối chiếu kết quả.

Ví dụ, sau một command gửi đơn, read model có thể được dựng bất đồng bộ:

```mermaid
flowchart TD
    A["SubmitOrder command"] --> B["Ghi nguồn có thẩm quyền"]
    B --> C["Event / outbox bền vững"]
    C --> D["Projector"]
    D --> E["Bảng hoặc cache OrderSummary"]
    F["GetOrderSummary query"] --> E
```

Điều này tạo ra vấn đề **độ mới của dữ liệu**: command đã thành công ở nguồn, nhưng query đọc từ projection có thể vẫn thấy version cũ. API cần quyết định và công bố cách ứng xử, chẳng hạn:

- Trả `version = 3` sau command, cho phép client chờ tới khi projection đạt ít nhất version 3.
- Cho phép **read-your-writes** bằng cách đọc trực tiếp nguồn khi cần thấy thay đổi vừa thực hiện.
- Chấp nhận **eventual consistency** với giới hạn độ trễ và cách báo dữ liệu đang đồng bộ.
- Trả snapshot cố định cho tác vụ cần tính nhất quán của nhiều trường trong một báo cáo.

**Tách command/query không tự tạo ra eventual consistency.** Nếu cùng một cơ sở dữ liệu và cùng phạm vi giao dịch bảo đảm nhất quán, query sau commit có thể đọc ngay trạng thái mới. Eventual consistency thường xuất hiện khi cố tình tạo projection/cache bất đồng bộ.

Cũng cần nhớ: **CQRS không đồng nghĩa với event sourcing**. Một hệ thống có thể lưu trạng thái hiện tại trong database bình thường, có hoặc không có các sự kiện dùng để đồng bộ read model. Event sourcing là quyết định khác, với chi phí và ràng buộc riêng.

## 10. Gắn hợp đồng command/query với HTTP API

Tư duy này có thể thể hiện qua HTTP/REST mà không biến HTTP verb thành định nghĩa duy nhất của command/query.

| Endpoint minh họa | Ý nghĩa | Quy tắc |
| --- | --- | --- |
| `GET /orders/O-501` | Query lấy chi tiết | Không thay đổi trạng thái nghiệp vụ |
| `GET /orders/O-501/summary` | Query lấy tổng tiền | Không tự sửa đơn; có phiên bản/độ mới rõ ràng |
| `PATCH /orders/O-501/lines/L-1` | Command đặt số lượng | Kiểm tra quyền, `quantity`, phiên bản |
| `POST /orders/O-501/submission` | Command gửi đơn | Kiểm tra chuyển trạng thái, retry, idempotency |

Ví dụ payload của lệnh đổi số lượng:

```json
{
  "type": "ChangeLineQuantity",
  "commandId": "REQ-001",
  "orderId": "O-501",
  "lineId": "L-1",
  "quantity": 4,
  "expectedVersion": 1
}
```

Ví dụ phản hồi sau khi ghi thành công:

```json
{
  "orderId": "O-501",
  "version": 2
}
```

Với HTTP, query dùng `GET` nên tuân thủ ý nghĩa **safe** của phương thức: client và proxy có thể gọi lại hoặc tải trước mà không gây thay đổi nghiệp vụ. `PATCH` và `POST` không mặc nhiên an toàn khi gửi lại; việc đặt số lượng thành một giá trị cố định có thể idempotent ở tầng ý nghĩa, nhưng vẫn cần xử lý xung đột phiên bản và retry.

Có thể dùng header `If-Match` với ETag/version thay cho trường `expectedVersion` trong body nếu thống nhất hợp đồng HTTP phù hợp. Cần quyết định chính sách lỗi (ví dụ `409 Conflict`, `412 Precondition Failed`, `422 Unprocessable Content`), kiểm soát cache, xác thực và phân quyền thay vì cho rằng các ví dụ trên tự đủ cho production.

## 11. Liên hệ với Data Oriented Programming và hiệu năng

Tách lệnh khỏi truy vấn tạo **không gian tối ưu riêng** mà không làm mất hợp đồng nghiệp vụ:

### Đường ghi: rõ bất biến, rõ quyền sở hữu

Một lệnh cập nhật đơn thường thay một vài trường nhưng cần xác minh nhiều điều kiện nghiệp vụ. Biểu diễn theo record `Order`, `OrderLine` và hàm `evolveOrder` giúp dễ đọc, kiểm thử và biết writer nào được sửa dữ liệu.

Chương trình có thể dùng mutable state **ở bên trong kho lưu trữ hoặc vùng làm việc do một tác vụ sở hữu độc quyền**. Điều cần tránh là các reader tùy ý giữ cùng tham chiếu rồi chỉnh trạng thái không qua command.

### Đường đọc: biểu diễn theo mẫu truy cập

Trang chi tiết muốn đầy đủ một đơn, nên một object lồng nhau là hợp lý. Báo cáo quét hàng triệu dòng để tính tổng lại có thể hưởng lợi từ biểu diễn cột:

```ts
type QuantityPriceColumns = Readonly<{
  quantities: Float64Array;
  pricesVnd: Float64Array;
}>;

function sumLineAmounts(columns: QuantityPriceColumns): number {
  if (columns.quantities.length !== columns.pricesVnd.length) {
    throw new Error("Hai cột phải cùng kích thước");
  }

  let total = 0;
  for (let i = 0; i < columns.quantities.length; i++) {
    const amount = columns.quantities[i]! * columns.pricesVnd[i]!;
    if (!Number.isSafeInteger(amount)) {
      throw new Error("Giá trị dòng vượt số nguyên an toàn");
    }
    total += amount;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Tổng vượt số nguyên an toàn");
    }
  }

  return total;
}

const columns: QuantityPriceColumns = {
  quantities: new Float64Array([2, 1]),
  pricesVnd: new Float64Array([150_000, 80_000]),
};
console.log(sumLineAmounts(columns)); // 380000
```

Đây là kiểu **Structure of Arrays (SoA)**, trong đó phần tử cùng chỉ số của hai cột phải thuộc cùng dòng. Cách lưu gần với **Array of Structures (AoS)** thuận tiện hơn cho việc xem đầy đủ từng bản ghi. Để dùng SoA đúng, cần giữ thứ tự các cột, bảo đảm dữ liệu đã qua validation và quyết định cách làm mới projection khi command đổi số lượng.

Các mảng số liên tiếp có thể cải thiện **tính cục bộ bộ nhớ** ở đường đọc quét nhiều lần, thích hợp cho **batch processing**. Một số công cụ và nền tảng có thể khai thác **SIMD** cho phép tính trên nhiều phần tử số; chỉ khai báo `TypedArray` không tự bảo đảm engine dùng SIMD. Chuyển dữ liệu từ AoS sang SoA cũng tốn thời gian và bộ nhớ; phải đo **tổng chi phí dựng projection + số lần đọc + đồng bộ khi ghi**.

Trong **ECS (Entity–Component–System)** của game/mô phỏng, một system có thể nhận command để thay đổi component, còn hệ thống khác xây biểu diễn đọc cho renderer hoặc dashboard. Điểm tương đồng là phân quyền ghi, chỉ rõ các dependency và tổ chức dữ liệu theo mẫu truy cập; không nên ép mô hình đơn hàng sang ECS chỉ vì dùng CQS.

**Tách command/query không đồng nghĩa với tách lưu trữ vật lý.** Với ứng dụng vừa và nhỏ, cùng một database nhưng hai luồng API tách trách nhiệm đã có giá trị. Hãy làm rõ hợp đồng trước, chỉ thêm hạ tầng phức tạp khi phép đo và yêu cầu nhất quán biện minh cho nó.

## 12. Kiểm chứng bằng hành vi thay vì tên hàm

Một API tên `getOrder` chưa chắc là query nếu bên trong nó sửa trạng thái. Ngược lại, một command có thể trả `version` hoặc một snapshot để bên gọi sử dụng tiếp mà không làm mất bản chất của nó.

Bảng kiểm thử:

| Tình huống | Kết quả cần kiểm chứng |
| --- | --- |
| Gọi `getOrderDetail(orderV1)` hai lần | Kết quả cùng giá trị; `orderV1` không thay đổi |
| `ChangeLineQuantity` số lượng `4` ở v1 | Nhận v2, tổng 680.000 VND, v1 vẫn 380.000 VND |
| Gửi đơn v2 hợp lệ | Nhận v3 với `status = submitted` |
| Sửa đơn đã submitted | Bị từ chối, bản ghi không thay đổi |
| Command yêu cầu version 1 khi nguồn đã version 2 | Bị từ chối hoặc trả kết quả cũ khi trùng idempotency key đã ghi |
| `quantity = 0`, âm, thập phân hoặc không phải số | Bị từ chối |
| `lineId` không có trong đơn | Bị từ chối, không tạo cập nhật |
| Client không được phép sửa đơn | Không cập nhật bất kể payload hợp lệ |
| Gửi lại đúng command sau phản hồi mạng bị mất | Không áp dụng thay đổi lần hai |
| Hai writer cố ghi cùng phiên bản | Chỉ một kết quả ghi được chấp nhận theo giao dịch/kiểm soát cạnh tranh |
| Projection đọc đang chậm hơn nguồn | API tuân thủ chính sách độ mới đã công bố |
| AoS và SoA tính từ cùng snapshot | Cùng cho kết quả và không bị lệch cột |

Ví dụ kiểm thử phần miền nghiệp vụ mà không cần cơ sở dữ liệu:

```ts
const before = getOrderSummary(orderV1);
const afterChange = evolveOrder(orderV1, changeCommand);
const after = getOrderSummary(afterChange);

if (before.totalVnd !== 380000) {
  throw new Error("Giá trị ban đầu sai");
}
if (after.totalVnd !== 680000 || after.version !== 2) {
  throw new Error("Giá trị sau command sai");
}
if (getOrderSummary(orderV1).totalVnd !== 380000) {
  throw new Error("Command đã sửa đầu vào");
}

try {
  evolveOrder(afterChange, changeCommand); // expectedVersion = 1 đã cũ
  throw new Error("Phải từ chối phiên bản cũ");
} catch (error) {
  if (!(error instanceof Error) ||
      error.message !== "Xung đột phiên bản đơn hàng") {
    throw error;
  }
}
```

Đây là kiểm thử của hàm thuần, **không** thay thế kiểm thử tích hợp cho giao dịch, idempotency, phân quyền, sự kiện và read model có thể lỗi thời. Cần bổ sung các kiểm thử ở đúng ranh giới nơi những bảo đảm đó được thực thi.

## 13. Bài tập vận dụng

**Bài 1 – Nhận diện command/query.** Phân loại `listOrders`, `getOrderTotal`, `setLineQuantity`, `submitOrder`, `createExportJob` và `markNotificationRead`. Với hai thao tác cuối, giải thích vì sao việc đặt tên có vẻ “đọc” hoặc “xuất” không làm cho chúng trở thành query nếu chúng tạo job hoặc thay trạng thái.

**Bài 2 – Thiết kế hợp đồng command.** Viết lệnh `CancelOrder` có `commandId`, `orderId`, `expectedVersion` và `reason`. Quyết định những trạng thái nào được hủy và viết hàm chuyển trạng thái không sửa đầu vào. Trường hợp yêu cầu hủy lần hai phải được xử lý thế nào?

**Bài 3 – Tránh lost update.** Hai người cùng đọc phiên bản 5 rồi gửi hai lệnh khác nhau. Hãy mô tả vì sao kiểm tra trong bộ nhớ của từng server không đủ, cách dùng conditional update/transaction và phản hồi khi một người thua cạnh tranh.

**Bài 4 – Thiết kế query cho hai màn hình.** Màn hình danh sách chỉ cần `id`, `status`, `totalVnd`; màn hình chi tiết cần cả dòng hàng. Soạn hai DTO và giải thích vì sao không nhất thiết trả toàn bộ dữ liệu gốc cho mọi client.

**Bài 5 – Tính nhất quán của read model.** Sau lệnh gửi đơn trả `version = 3`, query từ cache vẫn trả `version = 2`. Chọn chính sách cho trang xác nhận đơn và một dashboard báo cáo; đề xuất cách báo và theo dõi phiên bản.

**Bài 6 – Bố trí bộ nhớ.** Từ 100.000 dòng hàng, thử biểu diễn AoS và SoA để tính tổng. Đo riêng thời gian chuyển đổi, quét một lần và quét 100 lần; kiểm tra kết quả bằng nhau và giải thích vai trò của quyền sở hữu buffer, dữ liệu biến đổi và SIMD.

## Ghi nhớ

**Command diễn đạt một ý định thay đổi dữ liệu, còn query diễn đạt một nhu cầu đọc dữ liệu.** Tách hai trách nhiệm này giúp API thể hiện rõ ai được ghi, khi nào chuyển trạng thái hợp lệ, phiên bản nào được sử dụng và reader quan sát điều gì. Command có thể áp dụng qua một hàm chuyển trạng thái bất biến và được lưu bằng giao dịch có kiểm soát; query có thể chiếu cùng dữ liệu ra DTO hay read model được tối ưu riêng. CQS không bắt buộc phải dùng hai database, event sourcing hoặc ECS. Hãy bắt đầu từ hợp đồng dễ kiểm chứng, sau đó cân nhắc projection, batch, SoA và SIMD dựa trên mẫu truy cập, yêu cầu nhất quán và số đo thực tế.
