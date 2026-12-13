# Phối hợp mô hình hướng đối tượng ở biên với lõi xử lý dữ liệu

## Mục tiêu và bối cảnh

**Data Oriented Programming (DOP)** hướng tới việc biểu diễn dữ liệu theo hợp đồng rõ ràng, giảm các thay đổi trạng thái khó theo dõi và để các phép xử lý hoạt động trên dữ liệu thay vì ẩn trong một đồ thị đối tượng. Tuy nhiên, điều đó **không có nghĩa phải loại bỏ mọi class hoặc từ bỏ thiết kế hướng đối tượng (Object-Oriented Programming – OOP)**.

Trong ứng dụng thực tế, những thành phần giao tiếp với HTTP, cơ sở dữ liệu, SDK, hệ thống file hoặc một dịch vụ bên ngoài thường cần quản lý **vòng đời, kết nối, cấu hình và tài nguyên có trạng thái**. Class và interface có thể biểu đạt các trách nhiệm đó rất tốt. Trái lại, ở **lõi xử lý nghiệp vụ hoặc xử lý khối lượng lớn**, các bản ghi dữ liệu đơn giản và hàm thuần dễ kiểm thử, dễ biến đổi theo lô và có thể chuyển thành những bố trí bộ nhớ chuyên dụng khi cần hiệu năng.

Bài học này tập trung vào cách phối hợp hai hướng tiếp cận, không tranh luận rằng một mô hình luôn vượt trội mô hình kia.

Sau bài học, bạn có thể:

1. Phân biệt **biên tích hợp** (*boundary/adapters*) và **lõi xử lý dữ liệu** (*data-processing core*) theo quyền truy cập tài nguyên và tác dụng phụ.
2. Giữ class/service ở nơi thực sự quản lý trạng thái hạ tầng, đồng thời đưa quy tắc nghiệp vụ về những **hàm nhận và trả dữ liệu tường minh**.
3. Dùng TypeScript xây một luồng **HTTP request → kiểm tra dữ liệu → quyết định nghiệp vụ → ghi có điều kiện → DTO** với đơn hàng.
4. Xác định điểm đặt kiểm tra runtime, kiểm soát phiên bản, idempotency và ranh giới công bố dữ liệu mới.
5. Đổi biểu diễn phục vụ truy vấn hoặc xử lý theo lô mà không làm rò rỉ chi tiết bộ nhớ/SDK vào miền nghiệp vụ.
6. Refactor từng bước từ mã OOP nhiều trạng thái ẩn sang lõi dữ liệu dễ kiểm tra, và đo hiệu quả trước khi tối ưu hơn.

## 1. OOP và DOP trả lời những câu hỏi khác nhau

Một thiết kế OOP thường dùng **đối tượng đóng gói trạng thái và hành vi**. Điều này hữu ích khi muốn một thành phần bảo vệ invariant, quản lý tài nguyên hoặc cung cấp một giao diện lâu dài. Nhưng nếu mọi phép tính bị giấu trong method của hàng nghìn object được cập nhật độc lập, rất khó biết một xử lý thực sự đọc và ghi trường nào, có tác dụng phụ gì và khi nào dữ liệu thay đổi.

Một thiết kế DOP nhấn mạnh:

- **Dữ liệu có hình dạng công khai và hợp đồng kiểm chứng được** (kiểu, đơn vị, trạng thái hợp lệ, quan hệ ID).
- **Hàm xử lý dữ liệu riêng**: đầu vào và đầu ra rõ ràng; những hàm có thể thuần nên thuần.
- **Quyền ghi minh bạch**: chỉ một vài nơi có thẩm quyền thay dữ liệu; reader nhận snapshot hoặc view phù hợp.
- **Biểu diễn phục vụ mẫu truy cập**: record cho thao tác nghiệp vụ, mảng/cột số cho phép quét, index cho tra cứu.
- **Hiệu năng theo số đo**: cache locality, batch, ECS hoặc SIMD chỉ được dùng khi đem lại lợi ích cho workload cụ thể.

| Câu hỏi thiết kế | OOP có thể giúp ích | Tư duy DOP bổ sung điều gì? |
| --- | --- | --- |
| Ai quản lý kết nối DB? | Repository/adapter class, khởi tạo và hủy tài nguyên | Lõi không tự mở DB; phụ thuộc được đưa qua ranh giới |
| Đơn hàng biểu diễn thế nào? | Class với method nghiệp vụ là một lựa chọn | Bản ghi thuần có invariant rõ, dễ chuyển đổi và chiếu |
| Kiểm tra việc xác nhận đơn ở đâu? | Service/domain object | Hàm quyết định thuần có input/output và lỗi tường minh |
| UI đọc gì? | Controller/query service | DTO theo trường người dùng cần, không trả toàn bộ object nội bộ |
| Báo cáo quét triệu dòng? | Có thể gọi method cho từng object | Chiếu sang cột/batch và xử lý theo mẫu truy cập |
| Ai được phép ghi? | Encapsulation ở adapter | Owner và thời điểm công bố phiên bản rõ ràng |

**Class không tự làm chương trình chậm, và hàm thuần không tự làm chương trình nhanh.** Chi phí thực đến từ bố trí dữ liệu, phân bổ bộ nhớ, số lần truy cập, sự thay đổi trạng thái, hiệu ứng phụ và cách runtime thực thi. Mục tiêu là phối hợp những công cụ phù hợp từng trách nhiệm.

## 2. Nhìn ứng dụng như ba vùng có hợp đồng

Một sơ đồ phổ biến:

~~~mermaid
flowchart LR
    A["HTTP / CLI / UI / Queue"] --> B["Biên vào: Controller / Parser"]
    B --> C["Lõi: dữ liệu thuần + hàm quyết định"]
    C --> B
    B --> D["Biên ra: Repository / SDK / Event outbox"]
    D --> B
    B --> E["DTO / HTTP response"]
    C --> F["Phép chiếu để báo cáo, batch, SoA"]
~~~

Đây không nhất thiết là ba tiến trình hay ba microservice. Chúng có thể là **ba module trong cùng ứng dụng**. Vấn đề cốt lõi là **hướng phụ thuộc**:

- Biên vào biến request chưa tin cậy thành lệnh hoặc dữ liệu đã kiểm tra; nó biết HTTP/status code nếu cần.
- Lõi không cần biết request đến từ REST, CLI hay queue. Nó chỉ biết hợp đồng dữ liệu và quy tắc nghiệp vụ.
- Biên ra thực hiện đọc/ghi thật: DB, file, network, cache. Nó có thể triển khai interface/port do ứng dụng định nghĩa.
- Lớp điều phối ở biên ghép các bước, quản lý transaction, quyền truy cập và trả kết quả; **không** giấu nghiệp vụ dưới thao tác I/O.

### Bảng phân trách nhiệm

| Thành phần | Ví dụ | Có thể sở hữu trạng thái mutable không? | Có cần biết về HTTP/DB không? |
| --- | --- | --- | --- |
| Adapter đầu vào | `ConfirmOrderController` | Có, nếu chỉ là cấu hình/phụ thuộc hạ tầng | Có, ở lớp thích hợp |
| Parser/validator | `parseConfirmCommand` | Thường không | Không cần khi xử lý payload đã bóc ra |
| Lõi nghiệp vụ | `confirmOrder`, `orderTotalVnd` | Không sửa input; trả trạng thái mới | Không |
| Repository adapter | `SqlOrderRepository` | Có: pool, transaction, cache nội bộ | Có DB; không cần biết HTTP |
| Query projection | `toOrderSummary` | Không cần; trả DTO mới | Không |
| Batch/report adapter | `buildAmountColumns` | Có thể sở hữu buffer riêng | Biết buffer, không cần biết transport |

Lưu ý: **parser là một phần biên về mặt niềm tin dữ liệu**, nhưng vẫn có thể được viết thành hàm thuần. Việc có dùng class ở một vị trí không quan trọng bằng việc vị trí đó chịu trách nhiệm cho tác dụng phụ nào.

## 3. Trường hợp xuyên suốt: xác nhận đơn hàng

Ta xây một chức năng xác nhận một đơn nháp. Ví dụ dùng đơn `O-701` có hai dòng:

- 2 sản phẩm `P-01`, mỗi sản phẩm `150.000 VND`.
- 1 sản phẩm `P-02`, giá `80.000 VND`.

Giá trị đơn được tính theo quy tắc minh họa:

\[
2 \times 150{,}000 + 1 \times 80{,}000 = 380{,}000\ \text{VND}.
\]

Chưa xét thuế, giảm giá, vận chuyển hoặc thời điểm ghi nhận doanh thu. Không dùng chỉ số này thay cho hợp đồng kế toán thật.

### Mô hình miền là dữ liệu thuần

~~~ts
type OrderStatus = "draft" | "confirmed";

type OrderLine = Readonly<{
  lineId: string;
  sku: string;
  quantity: number;
  unitPriceVnd: number;
}>;

type Order = Readonly<{
  id: string;
  customerId: string;
  version: number;
  status: OrderStatus;
  lines: readonly OrderLine[];
}>;

type ConfirmOrderCommand = Readonly<{
  kind: "ConfirmOrder";
  commandId: string;
  orderId: string;
  expectedVersion: number;
}>;

const orderV1: Order = {
  id: "O-701",
  customerId: "C-07",
  version: 1,
  status: "draft",
  lines: [
    { lineId: "L-1", sku: "P-01", quantity: 2, unitPriceVnd: 150_000 },
    { lineId: "L-2", sku: "P-02", quantity: 1, unitPriceVnd: 80_000 },
  ],
};

const command: ConfirmOrderCommand = {
  kind: "ConfirmOrder",
  commandId: "REQ-701",
  orderId: "O-701",
  expectedVersion: 1,
};
~~~

Những **bất biến** cần bảo vệ:

1. Mỗi dòng có `lineId` hợp lệ và không trùng trong đơn; `quantity` là số nguyên dương an toàn.
2. `unitPriceVnd` là số nguyên không âm an toàn; giá trị từng dòng và tổng đơn không vượt `Number.MAX_SAFE_INTEGER`.
3. `version` là số nguyên dương; mỗi thay đổi được chấp nhận tạo phiên bản lớn hơn theo hợp đồng.
4. Chỉ trạng thái `draft` được chuyển sang `confirmed`; đơn không có dòng không được xác nhận.
5. Lệnh phải áp dụng cho đúng `orderId` và `expectedVersion`; không cho ghi đè âm thầm lên trạng thái mới.
6. Giá của dòng là giá đã được xác định cho đơn theo ví dụ; quyết định xác nhận không tự tra hoặc thay bằng giá danh mục hiện tại.

`Readonly` và `readonly` hỗ trợ kiểm tra kiểu của TypeScript, nhưng không tự đóng băng đối tượng JavaScript ở runtime. Vì vậy repository, parser và các adapter phải bảo đảm không cho writer không có thẩm quyền sửa dữ liệu đã chia sẻ.

## 4. Lõi xử lý dữ liệu: hàm đọc và hàm quyết định thuần

Lõi chỉ biết dữ liệu và invariant. Đầu tiên là hàm tổng giá trị đơn:

~~~ts
function orderTotalVnd(order: Order): number {
  let total = 0;
  const lineIds = new Set<string>();

  for (const line of order.lines) {
    if (lineIds.has(line.lineId) || line.lineId.length === 0) {
      throw new Error("Mã dòng hàng trùng hoặc rỗng");
    }
    lineIds.add(line.lineId);

    if (
      !Number.isSafeInteger(line.quantity) ||
      line.quantity <= 0 ||
      !Number.isSafeInteger(line.unitPriceVnd) ||
      line.unitPriceVnd < 0
    ) {
      throw new Error("Số lượng hoặc đơn giá không hợp lệ");
    }

    const lineTotal = line.quantity * line.unitPriceVnd;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Giá trị dòng vượt phạm vi số nguyên an toàn");
    }

    total += lineTotal;
    if (!Number.isSafeInteger(total)) {
      throw new Error("Giá trị đơn vượt phạm vi số nguyên an toàn");
    }
  }

  return total;
}

console.log(orderTotalVnd(orderV1)); // 380000
~~~

Không mở kết nối, không truy vấn database, không ghi log và không thay đổi `order`. Với cùng dữ liệu đầu vào, hàm cho cùng kết quả hoặc cùng lỗi kiểm tra.

### Quyết định xác nhận không trực tiếp lưu trữ

Ta biểu diễn cả thành công và từ chối bằng dữ liệu:

~~~ts
type ConfirmedEvent = Readonly<{
  type: "OrderConfirmed";
  commandId: string;
  orderId: string;
  orderVersion: number;
  totalVnd: number;
}>;

type ConfirmFailureCode =
  | "WRONG_ORDER"
  | "VERSION_CONFLICT"
  | "INVALID_STATE"
  | "EMPTY_ORDER"
  | "INVALID_VERSION"
  | "INVALID_AMOUNT";

type ConfirmDecision =
  | Readonly<{
      ok: true;
      next: Order;
      event: ConfirmedEvent;
    }>
  | Readonly<{
      ok: false;
      code: ConfirmFailureCode;
    }>;

function confirmOrder(
  current: Order,
  input: ConfirmOrderCommand
): ConfirmDecision {
  if (current.id !== input.orderId) {
    return { ok: false, code: "WRONG_ORDER" };
  }

  if (
    !Number.isSafeInteger(current.version) || current.version <= 0 ||
    !Number.isSafeInteger(input.expectedVersion) ||
    input.expectedVersion <= 0
  ) {
    return { ok: false, code: "INVALID_VERSION" };
  }
  if (current.version !== input.expectedVersion) {
    return { ok: false, code: "VERSION_CONFLICT" };
  }
  if (current.status !== "draft") {
    return { ok: false, code: "INVALID_STATE" };
  }
  if (current.lines.length === 0) {
    return { ok: false, code: "EMPTY_ORDER" };
  }

  let total: number;
  try {
    total = orderTotalVnd(current);
  } catch {
    return { ok: false, code: "INVALID_AMOUNT" };
  }

  const version = current.version + 1;
  if (!Number.isSafeInteger(version)) {
    return { ok: false, code: "INVALID_VERSION" };
  }

  const next: Order = {
    ...current,
    version,
    status: "confirmed",
  };

  return {
    ok: true,
    next,
    event: {
      type: "OrderConfirmed",
      commandId: input.commandId,
      orderId: next.id,
      orderVersion: version,
      totalVnd: total,
    },
  };
}

const decision = confirmOrder(orderV1, command);
if (decision.ok) {
  console.log(decision.next.version); // 2
  console.log(decision.next.status);  // "confirmed"
  console.log(decision.event.totalVnd); // 380000
}
console.log(orderV1.status); // "draft" – đầu vào giữ nguyên
~~~

`ConfirmedEvent` ở đây là **mô tả dữ liệu của sự kiện cần ghi**, không phải một event đã được phát ra thế giới bên ngoài. Chỉ sau khi tầng lưu trữ commit thành công, hệ thống mới có thể coi việc xác nhận đã được ghi nhận. Việc ghi outbox và bản ghi đơn trong cùng giao dịch (nếu cần gửi event ra bên ngoài) thuộc trách nhiệm của adapter hạ tầng.

Hàm `confirmOrder` không thay nguồn và không tự gửi sự kiện, nên có thể kiểm thử mà không cần DB, HTTP hoặc đồng hồ hệ thống. **Không dùng trực tiếp kiểu `Order` từ JSON gửi vào**: lõi giả định đã nhận dữ liệu nguồn đáng tin cậy; adapter có trách nhiệm xác minh ranh giới dữ liệu.

### Tại sao đây vẫn là thiết kế có “hành vi nghiệp vụ”?

Việc tách xử lý khỏi object **không** có nghĩa đẩy mọi quy tắc ra controller. Quy tắc `draft → confirmed` vẫn nằm ở một nơi rõ ràng là `confirmOrder`. Chỉ khác là hàm được gọi với dữ liệu tường minh và trả kết quả như dữ liệu, thay vì sửa một object đang bị nhiều nơi tham chiếu.

## 5. Biên đầu vào: nhận dữ liệu chưa tin cậy rồi chuẩn hóa

Controller không nên tiếp nhận một object có hình dạng tùy ý và truyền ngay vào lõi bằng kiểu ép `as ConfirmOrderCommand`. JSON từ mạng có thể thiếu trường, dùng chuỗi thay số hoặc cố tình thay một trường không được phép sửa.

Hàm parser dưới đây là một phần **biên tích hợp**, được viết thuần để dễ kiểm thử:

~~~ts
function isRecord(
  value: unknown
): value is Record<string, unknown> {
  return (
    value !== null &&
    typeof value === "object" &&
    !Array.isArray(value)
  );
}

function requireId(value: unknown, field: string): string {
  if (typeof value !== "string") {
    throw new Error(field + ": phải là chuỗi");
  }

  // Quy tắc ID của ví dụ: trim biên, giữ nguyên hoa/thường.
  const id = value.trim();
  if (!/^[A-Za-z0-9-]{1,60}$/.test(id)) {
    throw new Error(field + ": định danh không hợp lệ");
  }
  return id;
}

function parseConfirmCommand(value: unknown): ConfirmOrderCommand {
  if (!isRecord(value) || value.kind !== "ConfirmOrder") {
    throw new Error("Loại yêu cầu không được hỗ trợ");
  }

  if (
    typeof value.expectedVersion !== "number" ||
    !Number.isSafeInteger(value.expectedVersion) ||
    value.expectedVersion <= 0
  ) {
    throw new Error("Phiên bản kỳ vọng không hợp lệ");
  }

  return {
    kind: "ConfirmOrder",
    commandId: requireId(value.commandId, "commandId"),
    orderId: requireId(value.orderId, "orderId"),
    expectedVersion: value.expectedVersion,
  };
}
~~~

Ở đây `trim` ID là **quy tắc được bài học giả định**, không phải cách đúng cho mọi hệ thống định danh. Nếu ID có khoảng trắng hợp lệ hoặc phân biệt cách viết, không được tự thay ý nghĩa. Tương tự, parser không tự đặt `expectedVersion = 1` khi trường này bị thiếu.

Một request còn cần **xác thực người gọi và phân quyền thao tác trên đơn cụ thể**. Kiểm tra hình dạng JSON chưa chứng minh người gọi có quyền xác nhận đơn `O-701`.

### Dữ liệu trả về nên tách khỏi object lưu trữ

Một dạng response khi xác nhận thành công:

~~~ts
type ConfirmResponse = Readonly<{
  orderId: string;
  version: number;
  status: "confirmed";
  totalVnd: number;
}>;

function toConfirmResponse(
  next: Order,
  event: ConfirmedEvent
): ConfirmResponse {
  return {
    orderId: next.id,
    version: next.version,
    status: "confirmed",
    totalVnd: event.totalVnd,
  };
}
~~~

DTO (*Data Transfer Object*) phản ánh những trường client cần. Nó không chứa reference đến repository, database connection, Map hoặc buffer nội bộ; không làm lộ cấu trúc lưu trữ và cho phép API tiến hóa độc lập với dữ liệu miền.

## 6. OOP ở biên: Controller và Repository như các adapter

Đây là nơi class có lý do rõ ràng: một controller được cấu hình với một repository, và repository quản lý tài nguyên có vòng đời riêng. Thay vì để lõi khởi tạo repository, ta định nghĩa một **port**:

~~~ts
interface OrderRepository {
  load(orderId: string): Promise<Order | undefined>;

  // Phải có kiểm tra phiên bản và ghi một cách nguyên tử.
  // Nếu sử dụng outbox, next + event phải commit cùng giao dịch.
  saveIfVersion(
    expectedVersion: number,
    next: Order,
    event: ConfirmedEvent
  ): Promise<boolean>;
}

type ErrorHttpStatus = 400 | 404 | 409 | 422;

type ConfirmHttpResult =
  | Readonly<{ status: 200; body: ConfirmResponse }>
  | Readonly<{
      status: ErrorHttpStatus;
      body: Readonly<{ code: string }>;
    }>;

class ConfirmOrderController {
  constructor(private readonly repository: OrderRepository) {}

  async handle(payload: unknown): Promise<ConfirmHttpResult> {
    let command: ConfirmOrderCommand;

    try {
      command = parseConfirmCommand(payload);
    } catch {
      return {
        status: 400,
        body: { code: "INVALID_REQUEST" },
      };
    }

    // Trong thực tế: xác thực và phân quyền theo người gọi.
    const current = await this.repository.load(command.orderId);
    if (!current) {
      return {
        status: 404,
        body: { code: "ORDER_NOT_FOUND" },
      };
    }

    const result = confirmOrder(current, command);
    if (!result.ok) {
      const status: ErrorHttpStatus =
        result.code === "VERSION_CONFLICT" ? 409 : 422;
      return { status, body: { code: result.code } };
    }

    const saved = await this.repository.saveIfVersion(
      current.version,
      result.next,
      result.event
    );

    if (!saved) {
      return {
        status: 409,
        body: { code: "VERSION_CONFLICT" },
      };
    }

    return {
      status: 200,
      body: toConfirmResponse(result.next, result.event),
    };
  }
}
~~~

Hợp đồng trong `OrderRepository` là điều quan trọng hơn class cụ thể nào thực hiện nó:

- `load` phải trả một bản ghi được kiểm tra theo schema miền, không phải một object tùy ý trích từ DB.
- `saveIfVersion` chỉ thành công nếu trạng thái lưu trữ vẫn có phiên bản mong đợi; **kiểm tra và ghi phải nguyên tử**, tránh lost update.
- Nếu có outbox, việc ghi sự kiện và trạng thái phải có bảo đảm nhất quán phù hợp. Hai lệnh ghi tách biệt không tự trở thành một transaction.
- Lỗi kết nối, timeout, retry, transaction rollback và logging thuộc adapter hoặc lớp điều phối, không được ẩn trong hàm `confirmOrder`.
- Một lệnh được nhận hai lần với cùng `commandId` cần chính sách **idempotency** ở ranh giới lưu trữ. `ConfirmOrderController` minh họa hiện tại **chưa triển khai** việc lưu kết quả theo key.

### Adapter thật và adapter kiểm thử

Có thể cung cấp `SqlOrderRepository`, `InMemoryOrderRepository` hoặc adapter tương tác dịch vụ từ xa mà không sửa `confirmOrder`. Ví dụ về adapter trong bộ nhớ **chỉ dành cho demo một tiến trình**:

~~~ts
class InMemoryOrderRepository implements OrderRepository {
  private readonly orders = new Map<string, Order>();
  private readonly pendingEvents: ConfirmedEvent[] = [];

  constructor(seed: readonly Order[]) {
    for (const order of seed) {
      // Đây là test double; dữ liệu seed phải được tin cậy và
      // không bị sửa từ bên ngoài trong thời gian thử nghiệm.
      this.orders.set(order.id, order);
    }
  }

  async load(orderId: string): Promise<Order | undefined> {
    return this.orders.get(orderId);
  }

  async saveIfVersion(
    expectedVersion: number,
    next: Order,
    event: ConfirmedEvent
  ): Promise<boolean> {
    const current = this.orders.get(next.id);

    if (!current || current.version !== expectedVersion) {
      return false;
    }

    // Trong một event loop demo, không có await giữa kiểm tra và ghi.
    // Không phải giao dịch bền vững, đa tiến trình hoặc đa máy chủ.
    this.orders.set(next.id, next);
    this.pendingEvents.push(event);
    return true;
  }

  listEvents(): readonly ConfirmedEvent[] {
    return [...this.pendingEvents];
  }
}

const repository = new InMemoryOrderRepository([orderV1]);
const controller = new ConfirmOrderController(repository);
const reply = await controller.handle({
  kind: "ConfirmOrder",
  commandId: "REQ-701",
  orderId: "O-701",
  expectedVersion: 1,
});

console.log(reply.status); // 200
if (reply.status === 200) {
  console.log(reply.body.totalVnd); // 380000
  console.log(reply.body.version);  // 2
}
~~~

Đoạn `await` cuối nằm ở **top-level** nên phù hợp với môi trường TypeScript/JavaScript hỗ trợ top-level await trong module; nếu chạy trong CommonJS hoặc mục đích giảng dạy, hãy đưa phần demo vào một hàm `async main()`.

Không dùng test double này thay cho giao dịch thật. Nó không có persistence, không xử lý idempotency theo key, không bảo vệ được mọi alias mutable, không tự có authentication/authorization và không hỗ trợ an toàn giữa nhiều tiến trình. Điểm của ví dụ là **interface cho phép thay adapter mà không đổi lõi**.

## 7. Đọc dữ liệu: phép chiếu riêng, không cần gọi method trên từng entity

Một đường đọc có thể trả thông tin tóm tắt khác với cấu trúc miền:

~~~ts
type OrderSummary = Readonly<{
  id: string;
  status: OrderStatus;
  version: number;
  totalVnd: number;
}>;

function toOrderSummary(order: Order): OrderSummary {
  return {
    id: order.id,
    status: order.status,
    version: order.version,
    totalVnd: orderTotalVnd(order),
  };
}

function listSummaries(orders: readonly Order[]): readonly OrderSummary[] {
  return orders.map(toOrderSummary);
}

console.log(toOrderSummary(orderV1));
// { id: "O-701", status: "draft", version: 1, totalVnd: 380000 }
~~~

Hàm `toOrderSummary` không mở database. Một query adapter có thể đọc một hoặc nhiều Order, kiểm tra quyền đọc, rồi gọi hàm này. Nếu hệ thống lưu sẵn read model đã tính, adapter có thể trả projection được cập nhật theo hợp đồng độ mới; không phải lúc nào cũng cần tính tổng từ dòng đơn mỗi request.

**Đừng dùng entity nội bộ như response trực tiếp chỉ vì nó tiện.** Cấu trúc lưu trữ có thể có trường nhạy cảm, quan hệ phức tạp hoặc tham chiếu mutable. DTO giúp giới hạn dữ liệu cung cấp, ổn định hợp đồng và giảm dữ liệu chuyển trên mạng.

### Tách trạng thái đọc và trạng thái ghi không bắt buộc hai database

**Command–Query Separation (CQS)** là tách thao tác đọc với thao tác làm thay đổi dữ liệu. **CQRS** ở cấp kiến trúc có thể chọn những mô hình read/write khác nhau. Lõi dữ liệu thuần phù hợp với cả hai, nhưng **không bắt buộc** event sourcing, message bus hay tách microservice.

Nếu read model được cập nhật bất đồng bộ, query có thể thấy `version = 1` ngay sau command đã commit `version = 2`. Đó là một quyết định về **độ mới dữ liệu** cần được công bố: read-your-writes, đợi projection tới phiên bản tối thiểu, hoặc chấp nhận eventual consistency theo giới hạn xác định.

## 8. Ranh giới giữa hàm thuần và tác dụng phụ

Một cách nhận diện nhanh:

| Việc cần làm | Nên đặt ở đâu? | Vì sao? |
| --- | --- | --- |
| Kiểm tra chuyển `draft → confirmed` | Lõi `confirmOrder` | Có thể quyết định chỉ từ dữ liệu đầu vào |
| Tính tổng giá trị dòng đơn | Lõi `orderTotalVnd` | Thuần, dễ kiểm thử và tái sử dụng |
| Đọc JSON request, kiểm tra kiểu | Biên parser | Dữ liệu chưa tin cậy, phụ thuộc transport |
| Kiểm tra quyền xác nhận đơn | Biên ứng dụng với identity và nguồn quyền | Cần thông tin người gọi và quyền |
| Load/commit đơn hàng | Repository adapter | Có I/O, transaction, lỗi hạ tầng |
| Gửi email thông báo | Adapter tác dụng phụ sau commit | Không nên gửi khi giao dịch chưa thành công |
| Log/trace/metrics | Biên/hạ tầng | Không cần trộn vào quy tắc tính toán |
| Tạo `OrderSummary` | Hàm thuần trong lớp đọc/biến đổi | Chuyển mô hình miền sang hợp đồng đọc |

Với email hoặc event, cần đặc biệt lưu ý **thứ tự commit**: gửi thông báo trước khi transaction thành công có thể tạo thông báo cho một xác nhận bị rollback. Sau commit mà gọi trực tiếp dịch vụ ngoài vẫn có thể lỗi và mất thông báo. Transactional outbox hoặc một cơ chế giao hàng bền vững khác có thể giúp khi yêu cầu cần độ tin cậy cao.

Việc tách lõi thuần không làm biến mất tất cả vấn đề hạ tầng. Nó giúp **đưa những vấn đề đó tới vị trí có thể kiểm soát và kiểm thử riêng**, thay vì để lẫn trong method của đối tượng miền.

## 9. Từ AoS nghiệp vụ sang SoA cho batch/reporting khi cần

Mô hình `Order` gồm các dòng và trạng thái rất thích hợp cho nghiệp vụ xác nhận một đơn. Nhưng báo cáo quét hàng triệu đơn có thể chỉ cần hai giá trị: **tổng tiền** và **cờ đã xác nhận**. Khi đó không nhất thiết mang toàn bộ object domain hoặc gọi method trên từng class.

Ta có thể tạo một phép chiếu thành các cột số, sau đó quét các cột nhiều lần:

~~~ts
type ReportColumns = Readonly<{
  totalVnd: Float64Array;
  confirmed: Uint8Array;
}>;

function toReportColumns(
  orders: readonly Order[]
): ReportColumns {
  const totalVnd = new Float64Array(orders.length);
  const confirmed = new Uint8Array(orders.length);

  for (let i = 0; i < orders.length; i++) {
    const order = orders[i]!;
    totalVnd[i] = orderTotalVnd(order);
    confirmed[i] = order.status === "confirmed" ? 1 : 0;
  }

  return { totalVnd, confirmed };
}

function sumConfirmedColumns(columns: ReportColumns): number {
  if (columns.totalVnd.length !== columns.confirmed.length) {
    throw new Error("Hai cột báo cáo không thẳng hàng");
  }

  let sum = 0;
  for (let i = 0; i < columns.totalVnd.length; i++) {
    if (columns.confirmed[i] !== 1) continue;

    sum += columns.totalVnd[i]!;
    if (!Number.isSafeInteger(sum)) {
      throw new Error("Tổng vượt giới hạn số nguyên an toàn");
    }
  }
  return sum;
}

const confirmedOrderResult = confirmOrder(orderV1, command);
if (confirmedOrderResult.ok) {
  const report = toReportColumns([
    orderV1,
    confirmedOrderResult.next,
  ]);
  console.log(sumConfirmedColumns(report)); // 380000
}
~~~

Ví dụ có hai **phiên bản của cùng một đơn** trong mảng chỉ để minh họa lọc theo trạng thái; báo cáo nghiệp vụ thật **không được cộng trùng nhiều phiên bản của cùng ID**. Một tập dùng để tổng hợp phải xác định rõ snapshot, duy nhất theo đơn, quyền lọc và thời điểm quan sát.

### Trọng tâm là chuyển biểu diễn theo nhu cầu

- `Order[]` là mảng **bản ghi logic (AoS)**, thuận tiện nhìn từng đơn.
- `ReportColumns` là **Structure of Arrays (SoA)** cho hai trường phục vụ phép quét.
- `Float64Array` lưu các số trong buffer liên tiếp. Số nguyên VND nằm trong miền safe integer của JavaScript được biểu diễn chính xác bằng Float64; nhưng cần kiểm tra phép cộng/tràn trong pipeline.
- Cờ `confirmed[i]` và `totalVnd[i]` **phải thuộc cùng đơn**; lọc/sắp xếp lệch một cột là lỗi dữ liệu dù từng giá trị hợp lệ.
- `Readonly<ReportColumns>` không ngăn writer thay đổi phần tử `TypedArray`. Cần quản lý owner và thời điểm công bố projection.
- Chuyển từ object sang cột cần thời gian, bộ nhớ và kiểm tra; nếu chỉ báo cáo một lần, chưa chắc đáng.

**ECS (Entity–Component–System)** dùng một nguyên tắc tương tự ở game/mô phỏng: system xử lý tập component cần thiết, không đi qua toàn bộ hành vi của từng object. **Batch processing** gom cùng phép xử lý trên nhiều phần tử; **SIMD** có thể thao tác trên nhiều phần tử số theo lane nếu runtime/CPU hỗ trợ. Chỉ dùng `TypedArray` hoặc đổi class thành record không tự bảo đảm phát sinh SIMD hay cải thiện cache.

Nên đo **tổng thời gian đọc nguồn → xây projection → quét → cập nhật khi có thay đổi**, không đo riêng vòng lặp quét đã bỏ qua chi phí chuyển đổi.

## 10. Điều gì sẽ hỏng nếu ranh giới bị thiết kế sai?

### Anti-pattern A: domain object có quá nhiều quyền

~~~ts
// Phản ví dụ minh họa, không phải kiến trúc khuyến nghị.
class DangerousOrder {
  constructor(
    public status: "draft" | "confirmed",
    private readonly emailClient: { send(s: string): Promise<void> }
  ) {}

  async confirm(): Promise<void> {
    this.status = "confirmed";
    await this.emailClient.send("Order confirmed");
  }
}
~~~

Ở đây, `confirm` vừa đổi trạng thái trong bộ nhớ vừa gửi email. Nếu email lỗi, trạng thái đã thay đổi nhưng bên gọi có thể nhận lỗi; nếu sau đó ghi DB lỗi, email có thể đã được gửi. Bài toán không nằm ở cú pháp `class` mà là **các hiệu ứng phụ đã trộn với quyết định nghiệp vụ**.

Tách tốt hơn: quyết định tạo trạng thái kế tiếp và mô tả sự kiện; tầng ứng dụng commit có điều kiện; adapter đảm bảo gửi thông báo đáng tin cậy theo chính sách đã chọn.

### Anti-pattern B: lõi phụ thuộc SDK hoặc request HTTP

Nếu hàm tính tiền nhận trực tiếp `Express.Request`, một ORM entity hoặc SDK client, nó phụ thuộc vào đời sống và quy tắc của hạ tầng. Unit test phải giả lập hàng loạt API ngoài thay vì chỉ đưa một `Order`. Thay đổi framework dễ kéo theo thay đổi mã miền. Adapter nên chuyển object ngoài thành dữ liệu đã kiểm tra rồi mới gọi lõi.

### Anti-pattern C: “dữ liệu thuần” nhưng ai cũng được sửa

~~~ts
const shared = {
  quantity: 2,
};
const ui = shared;
const report = shared;

ui.quantity = 5;
console.log(report.quantity); // 5: report thấy thay đổi ngoài ý muốn
~~~

Không dùng class không đồng nghĩa tự động không còn aliasing. Cần phân quyền ghi hoặc tạo snapshot mới ở ranh giới cần thiết. `Readonly` ở TypeScript không khóa tham chiếu mutable ở runtime.

### Anti-pattern D: mọi thứ đều là class hoặc mọi thứ đều là array

Một kết nối DB có vòng đời và cơ chế retry rõ ràng có thể là class phù hợp. Một mảng số để chạy nhiều batch là biểu diễn dữ liệu phù hợp. Bắt dữ liệu số đi qua hàng triệu method call *chỉ vì thích OOP*, hoặc bắt hạ tầng mạng trở thành một dãy hàm không có quản lý tài nguyên *chỉ vì thích DOP*, đều có nguy cơ thêm phức tạp không cần thiết.

## 11. Tính nhất quán, idempotency và quyền sở hữu phiên bản

Một lõi thuần chỉ quyết định đúng trên **snapshot mà nó nhận**. Nó không tự giải quyết việc hai người đồng thời xác nhận cùng đơn.

Giả sử A và B cùng đọc `version = 1` rồi đều gọi `confirmOrder` với phiên bản đó. Cả hai đều có thể tạo một `next` phiên bản 2. Chỉ repository thực hiện kiểm tra/ghi có điều kiện theo transaction hoặc cơ chế nguyên tử thích hợp mới bảo đảm không có hai kết quả ghi cạnh tranh được chấp nhận một cách sai lệch.

Tương tự, lệnh có `commandId` có thể được gửi lại sau khi client mất phản hồi. Nếu chỉ kiểm tra `expectedVersion`, lần gửi lại nhận `VERSION_CONFLICT` dù lệnh lần đầu đã commit thành công. Nếu cần **idempotent API**, tầng ứng dụng phải có kho lưu kết quả theo key và fingerprint của payload, phân biệt “gửi lại cùng lệnh” với “dùng lại key cho lệnh khác”. Kết quả idempotency phải nhất quán với transaction ghi đơn để tránh ghi trùng hoặc trả lời sai.

### Checklist ranh giới

| Bảo đảm | Ai phải thực thi? | Hàm thuần có tự bảo đảm được không? |
| --- | --- | --- |
| Schema request hợp lệ | Parser/biên vào | Không, nếu chỉ được truyền dữ liệu ép kiểu |
| Trạng thái `draft → confirmed` hợp lệ | Lõi nghiệp vụ | Có, trên snapshot đầu vào hợp lệ |
| Người gọi có quyền sửa đơn | Biên ứng dụng và hệ thống quyền | Không, nếu không có identity/nguồn quyền |
| Ghi phiên bản không bị mất cập nhật | Repository/transaction | Không |
| Retry không chạy lệnh lần hai | Idempotency store ở biên | Không |
| Event/email chỉ sau commit đáng tin cậy | Outbox/delivery adapter | Không |
| Query phản ánh phiên bản mong đợi | Read adapter và chính sách độ mới | Không, nếu projection cập nhật trễ |
| Buffer báo cáo không bị sửa lén | Owner/boundary + cơ chế copy/sync | Không, chỉ nhờ `Readonly` |

**Đường ranh giới tốt giúp nhìn thấy nơi cần bảo đảm thay vì che giấu chúng.** Trách nhiệm phải có một chủ sở hữu cụ thể: trong một transaction ở DB, trong bộ điều phối phiên bản hoặc trong một buffer thuộc quyền ghi của một tác vụ.

## 12. Refactor một hệ thống OOP hiện có theo từng bước

Không cần viết lại toàn bộ hệ thống để có lõi xử lý dữ liệu. Một lộ trình giảm rủi ro:

1. **Quan sát hiện trạng:** tìm method đang đọc/ghi nhiều trường, gọi SDK hoặc có tác dụng phụ khó dự đoán. Ghi lại những kết quả nghiệp vụ và quy tắc chuyển trạng thái hiện tại.
2. **Định nghĩa snapshot dữ liệu:** xây một kiểu `Order` hoặc record rõ ràng và hàm chuyển từ ORM entity/class cũ sang snapshot. Kiểm tra giá trị ở ranh giới.
3. **Trích xuất phép tính thuần:** chuyển tính tổng, kiểm tra điều kiện, xây DTO sang các hàm nhận dữ liệu và trả kết quả. Kiểm thử chúng bằng dữ liệu cố định.
4. **Tách quyết định khỏi lưu trữ:** tạo hàm như `confirmOrder` trả `next` và mô tả event; method OOP cũ có thể tạm trở thành adapter gọi hàm này.
5. **Đưa I/O về biên:** DB, email, clock, log và retry chuyển vào controller/service/repository tương ứng, giữ nguyên logic nghiệp vụ.
6. **Kiểm soát cạnh tranh:** xác định phiên bản, transaction, idempotency và độ mới của read model trước khi mở thêm đường ghi.
7. **Đối chiếu với hành vi cũ:** dùng cùng test case, dữ liệu thực đã ẩn danh nếu phù hợp, và theo dõi sai khác không mong muốn.
8. **Chỉ sau đó tối ưu biểu diễn:** với workload xử lý nhiều bản ghi, thử projection cột, index hoặc batch; đo tổng hiệu năng và bộ nhớ.
9. **Loại bỏ dần ràng buộc cũ:** không duy trì hai nơi có thẩm quyền ghi mà thiếu quy tắc chuyển đổi/đồng bộ.

Một adapter chuyển đổi kiểu cũ có thể rất nhỏ:

~~~ts
type LegacyOrderEntity = {
  getId(): string;
  getCustomerId(): string;
  getVersion(): number;
  getStatus(): OrderStatus;
  getLines(): ReadonlyArray<{
    getLineId(): string;
    getSku(): string;
    getQuantity(): number;
    getUnitPriceVnd(): number;
  }>;
};

function fromLegacyEntity(entity: LegacyOrderEntity): Order {
  const value: Order = {
    id: entity.getId(),
    customerId: entity.getCustomerId(),
    version: entity.getVersion(),
    status: entity.getStatus(),
    lines: entity.getLines().map((line) => ({
      lineId: line.getLineId(),
      sku: line.getSku(),
      quantity: line.getQuantity(),
      unitPriceVnd: line.getUnitPriceVnd(),
    })),
  };

  // Dữ liệu đến từ adapter vẫn cần invariant được kiểm tra.
  orderTotalVnd(value);
  if (!Number.isSafeInteger(value.version) || value.version <= 0) {
    throw new Error("Phiên bản không hợp lệ");
  }
  return value;
}
~~~

Đoạn chuyển đổi này minh họa việc **sao chép khỏi object hạ tầng** để ngăn lõi vô tình phụ thuộc method getter/ORM session. Trong sản phẩm thật cần kiểm tra cả ID, trạng thái, quan hệ và các điều kiện mà adapter cũ có thể chưa bảo đảm. Không nên giả định mọi getter đều thuần; có ORM getter có thể kích hoạt lazy-loading/I/O. Hãy nhận diện và thực hiện phép chuyển đổi ở ranh giới có quyền sử dụng chúng.

## 13. Kiểm thử hai cấp: logic thuần và adapter có hiệu ứng

**Cấp 1 – Kiểm thử lõi:** không cần database, HTTP server hoặc mock SDK. Đưa input cố định, so sánh giá trị và xác minh input không đổi.

~~~ts
const confirmResult = confirmOrder(orderV1, command);
if (!confirmResult.ok) {
  throw new Error("Lệnh hợp lệ phải được chấp nhận");
}
if (
  confirmResult.next.status !== "confirmed" ||
  confirmResult.next.version !== 2 ||
  confirmResult.event.totalVnd !== 380000
) {
  throw new Error("Dữ liệu sau xác nhận không đúng");
}
if (orderV1.status !== "draft" || orderV1.version !== 1) {
  throw new Error("Hàm đã sửa trạng thái đầu vào");
}

const retryAgainstNewVersion = confirmOrder(confirmResult.next, command);
if (retryAgainstNewVersion.ok ||
    retryAgainstNewVersion.code !== "VERSION_CONFLICT") {
  throw new Error("Phải phát hiện phiên bản cũ");
}
~~~

Các trường hợp cần kiểm thử thêm: đơn rỗng, dòng số lượng âm, đơn giá không nguyên, số tiền tràn, trạng thái đã confirmed, `orderId` sai, version không hợp lệ và các dòng trùng `lineId`.

**Cấp 2 – Kiểm thử adapter:** dùng test double hoặc hạ tầng thật trong môi trường kiểm thử để xác nhận kiểm tra quyền, giao dịch, xử lý lỗi I/O, phiên bản cạnh tranh, idempotency, sự kiện và cách trả HTTP code. Nếu command xác nhận thành công nhưng DB/outbox không commit cùng nhau, một unit test lõi không thể phát hiện.

### Bảng kiểm thử tối thiểu

| Tình huống | Kỳ vọng |
| --- | --- |
| Xác nhận đơn nháp v1 hợp lệ | Nhận đơn v2, `confirmed` và tổng `380000` |
| Gọi query trước/sau trên snapshot cũ | Không làm thay đổi `orderV1` |
| Trạng thái đã confirmed | Từ chối, không phát event mới |
| Version không trùng | Từ chối hoặc phản hồi kết quả cũ nếu key đã được xử lý |
| Dòng có quantity 0 hoặc tiền âm | Từ chối |
| Hai request cùng ghi v1 | Chỉ một cập nhật được commit theo cơ chế đã chọn |
| Cùng idempotency key, cùng payload | Trả cùng kết quả đã lưu, không xử lý lần hai |
| Cùng key nhưng payload khác | Từ chối trùng key sai mục đích |
| DB rollback | Không coi xác nhận thành công, không phát event ra ngoài trái hợp đồng |
| Query read model chưa bắt kịp | Trả phiên bản/độ mới theo chính sách |
| AoS và SoA từ cùng dữ liệu | Tính đúng và không lệch cột |

## 14. Cân nhắc trước khi chọn cách phối hợp

| Dấu hiệu | Cách tiếp cận đáng thử | Điều cần kiểm chứng |
| --- | --- | --- |
| Domain nhỏ, quy tắc ít | Một module với hàm thuần + adapter đơn giản | Không cần tạo quá nhiều tầng |
| Nhiều SDK/kết nối | Class adapter có vòng đời và DI | Lõi không biết chi tiết SDK |
| Nhiều thay đổi trạng thái khó truy vết | Trạng thái bất biến + command/decision rõ | Có kiểm soát alias và transaction |
| Truy vấn đọc rất khác ghi | DTO/read projection riêng | Có chính sách độ mới và rebuild |
| Quét nhiều dữ liệu trên một số trường | AoS → SoA hoặc batch theo workload | Chi phí chuyển đổi, GC, cache, SIMD thực đo |
| Hệ thống đã có ORM/domain class lớn | Adapter chuyển snapshot và refactor dần | Không làm mất invariant và hành vi cũ |
| Tăng độ phức tạp hơn lợi ích | Giữ thiết kế đơn giản | Tính đúng, độ trễ và khả năng bảo trì |

Không cần một “kiến trúc lý tưởng” cho mọi dự án. Một ứng dụng nhỏ có thể chỉ cần vài hàm thuần và một repository; một hệ thống có nhiều nguồn dữ liệu cần adapter chuyên biệt; một engine mô phỏng lớn có thể cần buffer SoA và ECS. **Bắt đầu từ mẫu đọc/ghi cùng hợp đồng nghiệp vụ**, sau đó chọn mức tách phù hợp.

## 15. Bài tập vận dụng

**Bài 1 – Phân vai trách nhiệm.** Một ứng dụng có `OrderController`, `SqlOrderRepository`, `StripeClient`, `Order`, `calculateTotal`, `confirmOrder` và `EmailSender`. Hãy đặt từng thành phần vào biên vào, lõi hoặc biên ra; xác định những hàm không nên biết mạng và cơ sở dữ liệu.

**Bài 2 – Tách method có tác dụng phụ.** Cho một class `OrderService.confirm()` vừa sửa trạng thái, vừa ghi DB rồi gửi email. Viết lại thành (a) hàm quyết định thuần, (b) repository commit có điều kiện, (c) adapter gửi thông báo. Nêu cách tránh gửi email cho transaction rollback.

**Bài 3 – Bất biến và phiên bản.** Từ đơn `O-701` phiên bản 1, hãy gọi `confirmOrder` để nhận phiên bản 2. Xác minh input giữ nguyên, kết quả có tổng `380000`. Sau đó thử xác nhận lại cùng phiên bản cũ và giải thích lỗi. Vì sao điều này vẫn không thay thế được transaction ở DB?

**Bài 4 – Ranh giới dữ liệu không tin cậy.** Cho các request có `expectedVersion = "1"`, `commandId = ""`, hoặc thêm trường `status = "confirmed"`. Hãy giải thích trường nào bị từ chối, trường nào parser có thể bỏ qua theo hợp đồng, và vì sao caller không được tự gán trạng thái đơn.

**Bài 5 – Refactor ORM.** Một `LegacyOrderEntity` có getter kích hoạt lazy loading và method cập nhật giá. Viết adapter lấy snapshot chỉ đọc, chỉ rõ thời điểm I/O có thể xảy ra và những invariant phải kiểm tra trước khi gọi `orderTotalVnd`.

**Bài 6 – Đường đọc cho báo cáo.** Cho 10.000 đơn, query chỉ cần tổng các đơn confirmed. So sánh `Order[]` với `ReportColumns`. Đo thời gian tạo cột và quét một lần/100 lần; kiểm tra kết quả giống nhau và không tính trùng nhiều phiên bản của cùng ID.

**Bài 7 – Sở hữu bộ nhớ.** Một worker dựng cột `Float64Array`, worker khác đang đọc kết quả. Đề xuất snapshot/copy-on-write hoặc vùng ghi riêng cùng thời điểm công bố; giải thích vì sao `Readonly<ReportColumns>` không đủ bảo vệ buffer.

**Bài 8 – Đánh giá kiến trúc.** Trong một dịch vụ nhỏ chỉ vài trăm đơn/ngày, có nên ngay lập tức tách database đọc/ghi, phát event và chuyển mọi báo cáo sang SoA không? Đưa ra các điều kiện nghiệp vụ, khả năng phục hồi và phép đo cần có trước khi tăng độ phức tạp.

## Ghi nhớ

**Phối hợp OOP ở biên và lõi xử lý dữ liệu không phải thỏa hiệp nửa vời; đó là cách đặt mỗi loại trách nhiệm ở nơi phù hợp.** Class và interface hữu ích khi quản lý kết nối, vòng đời và tích hợp; bản ghi và hàm thuần hữu ích khi mô tả quy tắc xử lý dữ liệu, tạo phiên bản mới và kiểm thử độc lập.

Đường đi nên rõ: **dữ liệu bên ngoài → kiểm tra hợp đồng → lõi quyết định trên snapshot → ghi có điều kiện ở nơi có thẩm quyền → chiếu dữ liệu phục vụ đọc**. Khi bài toán thực sự bị giới hạn bởi mẫu truy cập hoặc bố trí bộ nhớ, có thể bổ sung AoS/SoA, ECS, batch và SIMD ở những đường xử lý phù hợp. Hãy bảo vệ tính đúng và quyền sở hữu trước, rồi đo tổng chi phí để chọn tối ưu hiệu quả.
