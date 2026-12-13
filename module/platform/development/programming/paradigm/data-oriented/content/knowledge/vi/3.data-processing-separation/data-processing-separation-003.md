# Tách quyết định nghiệp vụ khỏi đọc ghi và tác dụng phụ

> **Chương:** Tách dữ liệu và xử lý  
> **Module:** DATA_ORIENTED_PROGRAMMING

Khi viết một chức năng, chúng ta thường đặt kiểm tra điều kiện, truy vấn cơ sở dữ liệu, tính toán, ghi kết quả và gọi dịch vụ ngoài vào cùng một hàm. Cách làm này có thể thuận tiện lúc đầu, nhưng về sau dễ khiến một thay đổi nhỏ trong quy tắc nghiệp vụ kéo theo sửa mã truy cập dữ liệu, viết lại bộ kiểm thử hoặc xử lý lỗi mạng phức tạp hơn.

Trong tư duy **Data-Oriented Programming (DOP)**, dữ liệu và hợp đồng dữ liệu được biểu diễn tường minh, trạng thái có thể thay đổi được kiểm soát, còn việc xử lý được tổ chức thành các phép biến đổi rõ ràng. Một ứng dụng trực tiếp của tư duy ấy là **tách phần quyết định nghiệp vụ khỏi phần thực hiện đọc/ghi và các tác dụng phụ**.

Bài học này tập trung vào sự phân tách đó. Các chủ đề về tính cục bộ bộ nhớ, ECS, xử lý theo lô hay SIMD thuộc cùng phạm vi rộng của module; chúng có thể kết hợp với thiết kế đang học, nhưng không thay thế yêu cầu quản lý các tác dụng phụ và đảm bảo đúng đắn nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **quyết định nghiệp vụ**, **I/O** và **tác dụng phụ** ngay trong một luồng xử lý thực tế.
2. Viết hàm quyết định nhận dữ liệu đầu vào và trả kết quả tường minh, không truy cập tài nguyên bên ngoài hoặc thay đổi trạng thái dùng chung.
3. Tổ chức một lớp điều phối mỏng để đọc dữ liệu, gọi hàm quyết định và thực thi những thay đổi được phép.
4. Mô tả rõ các tình huống lưu thất bại, cập nhật đồng thời, gọi dịch vụ ngoài lặp lại và xử lý sự kiện ít nhất một lần.
5. Đánh giá khi nào cách tách này đáng sử dụng, cũng như giới hạn và chi phí thiết kế của nó.

## 2. Ba loại công việc thường bị trộn trong một hàm

Xét tính năng **yêu cầu giao hàng** trong một hệ thống bán hàng. Hệ thống cần kiểm tra đơn đã thanh toán, có hàng hóa và địa chỉ hợp lệ, sau đó ghi nhận yêu cầu giao hàng và gửi thông tin tới đối tác vận chuyển.

Một phiên bản đơn giản có thể được viết như sau:

```typescript
async function requestShipping(orderId: string) {
  const order = await database.findOrder(orderId);

  if (order.paymentStatus !== "paid") {
    throw new Error("Đơn chưa thanh toán");
  }

  const shipment = await carrier.createShipment({
    orderId: order.id,
    address: order.address,
  });

  order.shippingStatus = "requested";
  order.carrierReference = shipment.reference;

  await database.saveOrder(order);
  return shipment;
}
```

*Đoạn trên là mã minh họa một thiết kế có rủi ro, không phải cách triển khai được khuyến nghị.*

Hàm ấy thực hiện đồng thời ba nhóm trách nhiệm:

| Nhóm công việc | Ví dụ trong luồng giao hàng | Tính chất chính |
| --- | --- | --- |
| **Quyết định nghiệp vụ** | “Đơn này có đủ điều kiện yêu cầu giao hàng không?” | Dựa vào quy tắc miền nghiệp vụ và dữ liệu đã biết. |
| **Đọc/ghi (I/O)** | Đọc đơn từ cơ sở dữ liệu, lưu đơn đã thay đổi | Có độ trễ, có thể lỗi, phụ thuộc tài nguyên ngoài tiến trình. |
| **Tác dụng phụ khác** | Gọi hãng vận chuyển, ghi log, gửi email, phát thông báo | Thay đổi một trạng thái có thể quan sát bên ngoài kết quả trả về. |

I/O thường là một dạng tương tác có tác dụng quan sát được; “đọc/ghi và tác dụng phụ” trong tiêu đề giúp nhấn mạnh **cả truy cập dữ liệu lẫn các hiệu ứng bên ngoài khác**. Một thao tác đọc thuần túy về mặt giao thức không sửa dữ liệu, nhưng vẫn phụ thuộc trạng thái ngoài hàm, có thể thất bại và khiến kết quả thay đổi theo thời điểm.

### 2.1. Lỗi tiềm ẩn của thiết kế trộn lẫn

**Nếu đối tác vận chuyển nhận yêu cầu thành công nhưng lưu cơ sở dữ liệu thất bại thì sao?** Hệ thống có thể tạo vận đơn thật trong khi đơn hàng nội bộ vẫn mang trạng thái chưa yêu cầu. Người dùng bấm lại và chương trình gửi thêm yêu cầu, dẫn tới hai vận đơn cho một đơn.

**Nếu hàm chạy đồng thời hai lần thì sao?** Hai lời gọi có thể cùng đọc trạng thái `shippingStatus = "new"` trước khi một trong hai ghi kết quả. Điều kiện kiểm tra ban đầu không ngăn được cả hai cùng gọi nhà vận chuyển.

**Nếu cần kiểm thử một quy tắc mới thì sao?** Muốn biết “đơn đã hoàn tiền có bị từ chối giao hàng hay không”, bài kiểm thử phải chuẩn bị cơ sở dữ liệu giả và mock dịch vụ vận chuyển dù bản thân quy tắc chỉ phụ thuộc vài trường dữ liệu.

**Nếu cần tính lại quyết định từ một bản ghi lịch sử thì sao?** Phần quyết định phụ thuộc vào trạng thái hiện tại của cơ sở dữ liệu và dịch vụ ngoài, nên khó tái hiện chính xác đầu vào đã dẫn đến quyết định cũ.

Điểm chung của các vấn đề là **quyết định “có nên làm” và hành động “thực sự làm” đang dính vào nhau**.

## 3. Ranh giới quan trọng: quyết định, dữ liệu và hiệu ứng

### 3.1. Hàm quyết định là phép biến đổi có đầu vào rõ ràng

Một hàm quyết định lý tưởng có dạng:

```text
decide(currentState, command, policyFacts)
    → Accepted(nextState, intentions)
    hoặc
    → Rejected(reason)
```

Trong đó:

- `currentState` là trạng thái nghiệp vụ tại một thời điểm xác định.
- `command` mô tả điều người dùng hoặc hệ thống **muốn thực hiện**.
- `policyFacts` (nếu cần) là dữ kiện hoặc chính sách đã được lấy từ bên ngoài và truyền tường minh vào hàm.
- `nextState` là trạng thái dự kiến **sau khi** quyết định được chấp nhận.
- `intentions` là các **mô tả hành động cần thực hiện**, chẳng hạn một sự kiện để gửi cho dịch vụ vận chuyển; bản thân chúng vẫn chỉ là dữ liệu.
- `reason` là lý do nghiệp vụ từ chối.

Hàm quyết định **không tự đọc database, không gửi email, không truy cập mạng, không viết log và không sửa object đầu vào**. Với cùng đầu vào, nó đưa ra cùng quyết định.

### 3.2. Tại sao cần truyền thời gian và dữ liệu ngẫu nhiên vào?

Một quy tắc như “cho phép hủy đơn trong 30 phút” không nên gọi `Date.now()` ở giữa quá trình quyết định nếu muốn kết quả tái hiện được. Thay vào đó, lớp điều phối đọc thời gian một lần và truyền giá trị đó vào:

```typescript
type CancellationInput = Readonly<{
  createdAtMs: number;
  nowMs: number;
  hasShipped: boolean;
}>;

function canCancel(input: CancellationInput): boolean {
  const elapsed = input.nowMs - input.createdAtMs;
  return (
    !input.hasShipped &&
    elapsed >= 0 &&
    elapsed <= 30 * 60 * 1000
  );
}
```

Tương tự, nếu nghiệp vụ cần một mã duy nhất hoặc kết quả từ hệ thống tính giá, mã đó hoặc giá trị đó nên được cung cấp qua đầu vào rõ ràng. **Đọc đồng hồ, sinh số ngẫu nhiên, hỏi dịch vụ bên ngoài** là công việc của phần điều phối hoặc các cổng phụ thuộc có thể thay thế.

Lưu ý: dữ liệu thời gian và số tiền phải có **đơn vị và hợp đồng rõ ràng**; việc truyền chúng vào hàm không tự chứng minh chúng chính xác hoặc đáng tin cậy.

### 3.3. Hàm thuần và “ít tác dụng phụ” không hoàn toàn giống nhau

**Hàm thuần (pure function)** không tạo tác dụng phụ có thể quan sát và luôn cho cùng kết quả với cùng đầu vào. Một hàm không gọi mạng nhưng lại sửa mảng truyền vào vẫn không thuần. Ngược lại, một hàm chỉ đọc cấu hình từ biến toàn cục có thể không sửa gì, nhưng kết quả phụ thuộc vào dữ liệu ẩn nên chưa có tính xác định theo tham số.

Các hàm nghiệp vụ không nhất thiết phải thuần tuyệt đối ở toàn bộ hệ thống. Chúng ta cố gắng tạo một **lõi quyết định càng dễ xác định và kiểm thử càng tốt**, bao quanh nó là phần điều phối chịu trách nhiệm về các hiệu ứng thực tế.

## 4. Một ví dụ xuyên suốt: quyết định yêu cầu giao hàng

Ta sẽ xây dựng lại chức năng giao hàng theo hai lớp: **lõi quyết định** và **lớp điều phối I/O**.

Các quy tắc trong ví dụ được **giới hạn có chủ ý**:

1. Chỉ đơn có `paymentStatus = "paid"` mới được yêu cầu giao hàng.
2. Đơn chưa được yêu cầu giao hàng lần nào mới đủ điều kiện.
3. Đơn cần có ít nhất một dòng hàng với số lượng dương và địa chỉ giao hàng hợp lệ theo các trường tối thiểu.
4. Khi yêu cầu được chấp nhận, trạng thái đổi từ `new` sang `requested` và tạo một sự kiện `ShippingRequested`.
5. `requested` nghĩa là đã ghi nhận **ý định gửi yêu cầu**, không có nghĩa hãng vận chuyển đã nhận hoặc đã giao hàng.

Trong hệ thống thật còn có thể phải kiểm tra tồn kho, đơn bị hủy, thanh toán cuối cùng, hạn chế địa lý, chính sách gian lận và nhiều quy tắc khác. Ví dụ chỉ minh họa cách **đặt ranh giới thiết kế**, không định nghĩa quy trình giao hàng hoàn chỉnh.

### 4.1. Mô hình dữ liệu và lệnh nghiệp vụ

```typescript
type PaymentStatus = "pending" | "paid" | "refunded";
type ShippingStatus = "new" | "requested" | "shipped";

type Address = Readonly<{
  recipient: string;
  line1: string;
  city: string;
}>;

type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

type Order = Readonly<{
  id: string;
  version: number;
  paymentStatus: PaymentStatus;
  shippingStatus: ShippingStatus;
  address: Address | null;
  lines: readonly OrderLine[];
}>;

type RequestShipping = Readonly<{
  orderId: string;
  requestId: string;
  requestedAt: string; // ISO 8601, được xác thực ở ranh giới
}>;
```

Có ba quyết định thiết kế đáng chú ý:

- **Hợp đồng được viết rõ:** mỗi trạng thái dùng một nhóm giá trị có giới hạn, thay vì các chuỗi bất kỳ.
- **Dữ liệu đầu vào được xem là chỉ đọc:** `Readonly` và `readonly` giúp phát hiện một số cách sửa dữ liệu tại thời điểm kiểm tra kiểu.
- **Mã yêu cầu và thời gian do bên ngoài cung cấp:** hàm quyết định không phải tự tạo mã hoặc hỏi đồng hồ hệ thống.

`Readonly` trong TypeScript chỉ ràng buộc ở cấp độ kiểu và không tự đóng băng object khi chạy. Dữ liệu JSON từ API/cơ sở dữ liệu vẫn phải được **kiểm tra tại thời gian chạy**, kể cả tính hợp lệ của `requestId`, `requestedAt`, `version` và số lượng sản phẩm.

### 4.2. Kiểu kết quả thể hiện rõ chấp nhận và từ chối

Thay vì trả một boolean rồi buộc nơi gọi đoán lý do thất bại, hàm có thể trả một **discriminated union**:

```typescript
type RejectionReason =
  | "wrong_order"
  | "not_paid"
  | "shipping_already_started"
  | "missing_address"
  | "invalid_lines";

type ShippingRequested = Readonly<{
  type: "ShippingRequested";
  eventId: string;
  orderId: string;
  requestId: string;
  requestedAt: string;
  address: Address;
}>;

type Decision =
  | Readonly<{
      kind: "rejected";
      reason: RejectionReason;
    }>
  | Readonly<{
      kind: "accepted";
      nextOrder: Order;
      events: readonly ShippingRequested[];
    }>;
```

Kết quả được chấp nhận gồm hai phần khác nhau: **trạng thái mới dự kiến** và **các sự kiện dự kiến**. Không có yêu cầu gửi mạng nào diễn ra chỉ vì một object `ShippingRequested` được tạo.

### 4.3. Hàm quyết định không truy cập hệ thống ngoài

```typescript
function decideRequestShipping(
  order: Order,
  command: RequestShipping
): Decision {
  if (order.id !== command.orderId) {
    return { kind: "rejected", reason: "wrong_order" };
  }

  if (order.paymentStatus !== "paid") {
    return { kind: "rejected", reason: "not_paid" };
  }

  if (order.shippingStatus !== "new") {
    return {
      kind: "rejected",
      reason: "shipping_already_started",
    };
  }

  const address = order.address;
  if (
    address === null ||
    address.recipient.trim() === "" ||
    address.line1.trim() === "" ||
    address.city.trim() === ""
  ) {
    return { kind: "rejected", reason: "missing_address" };
  }

  if (
    order.lines.length === 0 ||
    order.lines.some(
      (line) => line.sku.trim() === "" ||
                !Number.isInteger(line.quantity) ||
                line.quantity <= 0
    )
  ) {
    return { kind: "rejected", reason: "invalid_lines" };
  }

  const nextOrder: Order = {
    ...order,
    shippingStatus: "requested",
    version: order.version + 1,
  };

  const event: ShippingRequested = {
    type: "ShippingRequested",
    eventId: "ship:" + command.requestId,
    orderId: order.id,
    requestId: command.requestId,
    requestedAt: command.requestedAt,
    address,
  };

  return {
    kind: "accepted",
    nextOrder,
    events: [event],
  };
}
```

Phần quyết định có các đặc tính:

- Không sử dụng `await`, `fetch`, `Date.now()`, cơ sở dữ liệu hay gateway.
- Không gán `order.shippingStatus = ...` vào đối tượng gốc; trạng thái tiếp theo là một object mới.
- Dùng kiểu kết quả để nơi gọi phân biệt từng trường hợp mà không phải dựa vào thông điệp exception.
- Tạo **mô tả sự kiện** từ đầu vào, cho phép kiểm tra cả trạng thái mới lẫn sự kiện dự kiến.
- Với cùng `order` và `command`, kết quả giữ nguyên. Điều này giả định dữ liệu đầu vào không bị các bên khác sửa đồng thời.

`eventId` trong ví dụ dựa trên `requestId`. Để sử dụng an toàn, ranh giới tiếp nhận phải bảo đảm `requestId` hợp lệ và **duy nhất theo phạm vi đã thống nhất**, đồng thời dùng lại đúng mã đó cho các lần thử lại cùng một yêu cầu. Tính ổn định của chuỗi ID **chưa đủ** để thực thi idempotency; việc chống xử lý lặp cần được bảo đảm thêm ở nơi lưu và bên nhận hiệu ứng.

## 5. Lớp điều phối: đọc trạng thái, xin quyết định, lưu kết quả

Phần điều phối thường được gọi là **application service**, **use-case handler** hoặc lớp vỏ chứa các thao tác mệnh lệnh (*imperative shell*). Nó chịu trách nhiệm kết nối các hệ thống ngoài với lõi quyết định.

### 5.1. Định nghĩa cổng truy cập dữ liệu

```typescript
interface OrderStore {
  load(orderId: string): Promise<Order | null>;

  saveAndEnqueue(
    expectedVersion: number,
    nextOrder: Order,
    events: readonly ShippingRequested[]
  ): Promise<"saved" | "conflict">;
}

type HandleResult =
  | { kind: "accepted"; version: number }
  | { kind: "rejected"; reason: RejectionReason }
  | { kind: "not_found" }
  | { kind: "conflict" };
```

`OrderStore` là **hợp đồng**, không phải một cơ sở dữ liệu cụ thể. Một triển khai có thể dùng PostgreSQL, một hệ quản trị dữ liệu khác hoặc bộ nhớ giả trong kiểm thử. Ở đây, `saveAndEnqueue` phải bảo đảm một điều kiện rất quan trọng: **ghi trạng thái đơn hàng và thêm sự kiện vào outbox trong cùng một giao dịch nguyên tử**, với điều kiện phiên bản đơn hàng hiện tại bằng `expectedVersion`.

Nếu triển khai `saveAndEnqueue` bằng hai thao tác độc lập, hệ thống lại có rủi ro lưu đơn thành công nhưng mất sự kiện hoặc ngược lại. Tên phương thức không tự tạo được tính nguyên tử; đây là một điều khoản bắt buộc của hợp đồng triển khai.

### 5.2. Điều phối một yêu cầu

```typescript
async function handleShippingRequest(
  command: RequestShipping,
  store: OrderStore
): Promise<HandleResult> {
  const order = await store.load(command.orderId);
  if (order === null) {
    return { kind: "not_found" };
  }

  const decision = decideRequestShipping(order, command);

  if (decision.kind === "rejected") {
    return {
      kind: "rejected",
      reason: decision.reason,
    };
  }

  const saved = await store.saveAndEnqueue(
    order.version,
    decision.nextOrder,
    decision.events
  );

  if (saved === "conflict") {
    return { kind: "conflict" };
  }

  return {
    kind: "accepted",
    version: decision.nextOrder.version,
  };
}
```

Hàm điều phối có các trách nhiệm hữu hạn:

1. Đọc dữ liệu hiện tại từ nơi lưu.
2. Gọi hàm quyết định với dữ liệu và command.
3. Trả lời rõ nếu nghiệp vụ từ chối.
4. Khi quyết định được chấp nhận, ghi trạng thái mới cùng sự kiện dự kiến **trong giao dịch có kiểm tra phiên bản**.
5. Trả về kết quả lưu hoặc xung đột, để lớp API quyết định mã HTTP và chính sách thử lại.

Đoạn mã chủ ý không chứa lệnh gọi hãng vận chuyển trực tiếp. Việc gọi đó được thực hiện bởi một thành phần khác đọc sự kiện đã được lưu vào outbox, theo quy tắc đáng tin cậy mô tả ở phần sau.

**Ranh giới đầu vào:** `handleShippingRequest` giả định `command` đã được adapter HTTP hoặc message consumer kiểm tra hợp lệ. Chuyển JSON thành kiểu TypeScript bằng phép ép kiểu không phải là xác thực dữ liệu; việc parse, giới hạn độ dài, xác thực `requestId` và định dạng thời gian cần làm trước khi gọi hàm.

### 5.3. Sơ đồ luồng xử lý

```mermaid
flowchart TD
    A["HTTP hoặc hàng đợi: nhận yêu cầu"] --> B["Parse và kiểm tra hợp đồng đầu vào"]
    B --> C["OrderStore.load (I/O)"]
    C --> D{"Đơn tồn tại?"}
    D -->|Không| R["Trả not_found"]
    D -->|Có| E["decideRequestShipping (quyết định thuần)"]
    E --> F{"Quyết định?"}
    F -->|Rejected| X["Trả reason"]
    F -->|Accepted| G["saveAndEnqueue: ghi đơn + outbox có điều kiện"]
    G --> H{"Giao dịch thành công?"}
    H -->|Không| K["Trả conflict / xử lý theo chính sách"]
    H -->|Có| I["Trả accepted"]
    G -. "Outbox được lưu trong giao dịch" .-> J["Outbox worker"]
    J --> L["Gọi API vận chuyển (I/O)"]
    L --> M["Lưu kết quả / cập nhật trạng thái"]
```

Ranh giới đáng nhớ là giữa **khối “decide”** và các khối truy cập bên ngoài. Việc kiểm thử logic “khi nào được yêu cầu giao” không cần khởi động database hoặc tạo vận đơn thật.

## 6. Tách quyết định giúp xử lý lỗi tốt hơn, nhưng chưa đủ cho hệ phân tán

Phân tách có lợi ở khả năng nhìn rõ và chủ động xử lý từng hiệu ứng. Tuy nhiên, nó **không tự loại bỏ** lỗi mạng, tranh chấp dữ liệu hay việc dịch vụ ngoài nhận yêu cầu nhiều lần.

### 6.1. Khi ghi dữ liệu bị tranh chấp

Giả sử hai yêu cầu cùng đọc đơn ở `version = 12` và cùng nhận quyết định “được phép giao hàng”. Nếu cả hai ghi không điều kiện, cả hai có thể tạo yêu cầu gửi đi.

Một cách bảo vệ là **optimistic concurrency control**:

```text
Lời gọi A đọc đơn version = 12
Lời gọi B đọc đơn version = 12

A decide → nextOrder.version = 13
B decide → nextOrder.version = 13

A: UPDATE ... WHERE id = ? AND version = 12
   → cập nhật được 1 dòng, lưu outbox, COMMIT

B: UPDATE ... WHERE id = ? AND version = 12
   → cập nhật được 0 dòng, ROLLBACK, báo conflict
```

Tất cả thao tác ghi đơn và outbox trong đoạn mô tả phải nằm **trong cùng giao dịch**. Nếu gặp xung đột, ứng dụng có thể đọc lại và chạy lại hàm quyết định, nhưng chỉ sau khi xác định chính sách nghiệp vụ cho việc thử lại. **Không được** tiếp tục gửi hiệu ứng dựa trên quyết định đã được tính từ phiên bản cũ.

Việc tăng `version` ngay trong hàm thuần vẫn an toàn vì đó là **giá trị dự kiến**; quyền chấp nhận giá trị đó thuộc về thao tác ghi có kiểm tra phiên bản.

### 6.2. Khi database thành công nhưng ứng dụng không nhận phản hồi

Có thể giao dịch đã COMMIT, nhưng kết nối mạng ngắt trước khi ứng dụng nhận được kết quả. Người gọi không biết chắc thao tác đã thành công hay chưa và có thể gửi lại cùng command.

Một hệ thống muốn **xử lý thử lại đúng nghĩa** cần lưu khóa idempotency, chẳng hạn `requestId`, cùng trạng thái hoặc kết quả của yêu cầu đã xử lý, với ràng buộc duy nhất phù hợp. Khi nhận lại cùng khóa và cùng nội dung yêu cầu, hệ thống có thể trả kết quả đã lưu, thay vì tạo một yêu cầu giao hàng mới.

Ví dụ handler ở phần 5 chưa triển khai tra cứu kết quả bằng khóa đó: nếu thử lại sau khi lần đầu đã lưu, nó có thể trả `shipping_already_started`. Đây là hành vi kiểm thử được nhưng **chưa phải hợp đồng API idempotent hoàn chỉnh**. Sản phẩm thực tế cần định nghĩa rõ cách phản hồi và cách xử lý trường hợp **cùng khóa nhưng khác payload**.

### 6.3. Transactional outbox giải quyết phần nào?

**Transactional outbox** lưu “ý định phải phát sự kiện” cùng giao dịch cập nhật dữ liệu nghiệp vụ. Sau khi COMMIT, một worker đọc các sự kiện chưa gửi và chuyển đến hệ thống nhận.

Nó bảo vệ khỏi trường hợp:

```text
Lưu đơn thành công
→ ứng dụng bị dừng trước khi gửi thông điệp
→ thông điệp mất hoàn toàn
```

Tuy nhiên, outbox thường tạo bảo đảm giao nhận **ít nhất một lần (at-least-once)**, không phải đúng một lần:

```text
Worker gửi sự kiện thành công
→ worker bị dừng trước khi đánh dấu đã gửi
→ worker chạy lại và gửi sự kiện thêm lần nữa
```

Do đó **bên nhận cần xử lý trùng lặp** bằng khóa ổn định, ví dụ `eventId` hoặc khóa idempotency do hãng vận chuyển chấp nhận. Nếu dịch vụ ngoài không hỗ trợ idempotency, có thể phải xây cơ chế tra cứu trạng thái, đối soát hoặc quy trình khôi phục thủ công để tránh tạo vận đơn trùng.

Không nên gán `shippingStatus = "shipped"` ngay khi sự kiện được thêm vào outbox. Việc hãng vận chuyển xác nhận tiếp nhận, tạo mã vận đơn hoặc giao xong là **những sự kiện nghiệp vụ khác nhau**, nên có trạng thái và quy tắc cập nhật tương ứng.

### 6.4. Không phải mọi hiệu ứng đều có thể hoàn tác

Một lệnh gọi cổng thanh toán có thể chuyển tiền, một email có thể đến người nhận, một webhook có thể kích hoạt hành động ngoài hệ thống. Việc database rollback **không thể đảo ngược** các hiệu ứng đó.

Với một quy trình nhiều bước, hệ thống thường cần trạng thái trung gian, thử lại có kiểm soát, tác vụ bù trừ (*compensating action*) hoặc saga. Mục tiêu của tách quyết định và hiệu ứng là làm cho những rủi ro này **hiện rõ ở lớp điều phối**, để chúng được xử lý theo chính sách cụ thể.

## 7. Kiểm thử lõi quyết định độc lập với I/O

Lợi ích dễ thấy nhất của cách tách này là **kiểm thử quy tắc với dữ liệu cụ thể**. Với hàm `decideRequestShipping`, ta có thể kiểm tra nhiều trường hợp mà không cần mock database hoặc gateway.

### 7.1. Một ca kiểm thử được chấp nhận

```typescript
import { strict as assert } from "node:assert";

const paidOrder: Order = {
  id: "O-42",
  version: 7,
  paymentStatus: "paid",
  shippingStatus: "new",
  address: {
    recipient: "Lan",
    line1: "12 Đường Số 1",
    city: "Đà Nẵng",
  },
  lines: [{ sku: "BOOK-1", quantity: 2 }],
};

const command: RequestShipping = {
  orderId: "O-42",
  requestId: "request-0001",
  requestedAt: "2026-12-01T08:00:00.000Z",
};

const first = decideRequestShipping(paidOrder, command);
const second = decideRequestShipping(paidOrder, command);

assert.deepEqual(first, second); // cùng đầu vào → cùng kết quả
assert.equal(paidOrder.shippingStatus, "new"); // không bị sửa

assert.equal(first.kind, "accepted");
if (first.kind === "accepted") {
  assert.equal(first.nextOrder.shippingStatus, "requested");
  assert.equal(first.nextOrder.version, 8);
  assert.equal(first.events[0].eventId, "ship:request-0001");
}
```

Bài kiểm tra minh họa **tính xác định**, **không sửa dữ liệu đầu vào** và **đúng dữ liệu đầu ra**. Đối với hệ thống thực tế, nên kiểm tra cả trường hợp thiếu địa chỉ, số lượng không hợp lệ, trạng thái hoàn tiền và yêu cầu giao hàng đã tồn tại.

### 7.2. Một ca bị từ chối

```typescript
const unpaidOrder: Order = {
  ...paidOrder,
  paymentStatus: "pending",
};

const result = decideRequestShipping(unpaidOrder, command);

assert.deepEqual(result, {
  kind: "rejected",
  reason: "not_paid",
});
```

Không có vận đơn nào được tạo vì hàm quyết định **không có khả năng** gọi dịch vụ vận chuyển. Đây là một ưu điểm cấu trúc: sự phụ thuộc vào hệ thống ngoài được giữ ở lớp có trách nhiệm tương ứng.

### 7.3. Kiểm thử lớp điều phối khác gì?

Lớp điều phối vẫn cần kiểm thử tích hợp hoặc kiểm thử hợp đồng ở các chỗ quan trọng:

- `load` trả bản ghi đúng hay không khi chưa tồn tại, có lỗi kết nối hoặc có phiên bản cũ.
- `saveAndEnqueue` có thực sự kiểm tra `expectedVersion` và ghi đơn + outbox **nguyên tử** hay không.
- Khi giao dịch thất bại, có đúng là không có sự kiện vận chuyển nào được giao cho worker hay không.
- Khi thông điệp bị gửi trùng, consumer có loại trừ hoặc xử lý trùng theo chính sách hay không.
- Khi ứng dụng khởi động lại, outbox có tiếp tục xử lý các sự kiện còn tồn hay không.

Có thể dùng cổng giả trong unit test của handler để kiểm tra luồng điều phối; tuy nhiên **mock không chứng minh tính nguyên tử và cơ chế khóa của database thật**. Những bảo đảm đó phải được kiểm thử ở mức tích hợp phù hợp.

## 8. Phân biệt lệnh, sự kiện và hiệu ứng

Ba khái niệm có vẻ giống nhau nhưng mang nghĩa khác nhau:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Command (lệnh)** | `RequestShipping` | Một bên **yêu cầu** hệ thống xem xét thực hiện việc gì. Command có thể bị từ chối. |
| **Domain event (sự kiện nghiệp vụ)** | `ShippingRequested` | Ghi nhận một **sự thật nghiệp vụ** đã được hệ thống chấp nhận/ghi nhận. |
| **Side effect (tác dụng phụ)** | Gửi yêu cầu đến hãng vận chuyển | Một **hành động thực tế** làm thay đổi hoặc phụ thuộc vào thế giới bên ngoài hàm. |

Ví dụ của bài học chỉ coi `ShippingRequested` là sự thật **“hệ thống đã chấp nhận yêu cầu và ghi nhận ý định vận chuyển”** sau khi transaction COMMIT. Nó **không** khẳng định đối tác đã tạo vận đơn. Tên và ý nghĩa sự kiện cần được giải thích thống nhất với các hệ thống tiêu thụ.

Một object mô tả “hãy gửi email” hoặc “hãy gửi webhook” chỉ là **dữ liệu** khi còn nằm trong kết quả của hàm thuần. Nó trở thành tác dụng phụ lúc lớp bên ngoài thực sự gọi dịch vụ email hoặc webhook.

Đây là nguyên tắc thiết kế hữu ích: **quyết định tạo ra dữ liệu mô tả việc phải làm; lớp chịu trách nhiệm I/O quyết định cách thực hiện, theo dõi và phục hồi việc đó**.

## 9. Ranh giới thực tế và lựa chọn kiến trúc

### 9.1. Functional core, imperative shell

Một cách tổ chức thường được gọi là **functional core, imperative shell**:

- **Functional core:** các hàm tính toán, đánh giá chính sách, chuyển trạng thái và tạo kết quả dự kiến.
- **Imperative shell:** đọc/ghi, đồng hồ, mạng, log, giao dịch, retry, quan sát và điều phối.

Phân tách này thường kết hợp tốt với **ports and adapters (hexagonal architecture)**: phần lõi phụ thuộc vào các hợp đồng dữ liệu hoặc interface; adapter cung cấp triển khai cụ thể. Tuy nhiên đây là **hai ý tưởng bổ trợ**, không phải hai tên gọi đồng nghĩa. Một hệ thống có ports/adapters vẫn có thể chứa logic nghiệp vụ lẫn tác dụng phụ trong cùng service nếu không tổ chức ranh giới rõ ràng.

### 9.2. Khi nào nên ưu tiên tách quyết định?

Cách thiết kế này đặc biệt hữu ích khi:

- Quy tắc nghiệp vụ nhiều nhánh, thay đổi thường xuyên và phải kiểm thử nhiều trường hợp.
- Một quyết định có thể dẫn tới hiệu ứng ngoài hệ thống như chuyển tiền, gửi thông báo hoặc tạo vận đơn.
- Hệ thống có yêu cầu retry, tính nhất quán, kiểm toán và khả năng tái hiện một quyết định từ dữ liệu đã lưu.
- Cần dùng cùng logic quyết định cho HTTP, tác vụ theo lịch, trình xử lý sự kiện hoặc mô phỏng.
- Muốn thay đổi database hoặc gateway mà không viết lại các quy tắc nghiệp vụ.

Với một ứng dụng nhỏ chỉ đọc một bản ghi rồi hiển thị, tạo nhiều tầng và interface ngay lập tức có thể tăng chi phí đọc mã. Khi đó chỉ cần giữ hàm tính toán riêng và đặt truy cập I/O ở nơi dễ nhận biết. **Độ phức tạp của kiến trúc nên tỷ lệ với độ phức tạp và rủi ro thực tế của chức năng.**

### 9.3. Có cần loại bỏ hoàn toàn việc sửa dữ liệu?

Không. Trong một tác vụ xử lý hàng triệu phần tử, việc cập nhật `TypedArray` tại chỗ trong vùng nhớ do một tác vụ sở hữu có thể hiệu quả hơn việc tạo bản sao cho từng phần tử. Các kỹ thuật **SoA, batch processing, SIMD** có thể được dùng bên trong một bước tính toán được quản lý chặt chẽ.

Ranh giới đáng bảo vệ là **quyền sở hữu và phạm vi của tác dụng phụ**. Một vòng lặp tối ưu hóa có mutation nội bộ vẫn có thể nằm sau một giao diện rõ ràng và không sửa dữ liệu của các thành phần khác ngoài hợp đồng. Khi cùng vùng nhớ được chia sẻ đồng thời, vẫn cần cơ chế đồng bộ hoặc thiết kế truyền quyền sở hữu phù hợp.

### 9.4. Có cần tạo event cho mọi thay đổi nhỏ?

Không. Nếu thay đổi chỉ gói trong một transaction của cùng một database và không cần phát sự kiện, một hàm quyết định trả `nextState` có thể đã đủ. Nếu chức năng cần kích hoạt dịch vụ ngoài hoặc nhiều hệ thống phải phản ứng, mô hình **event/outbox** đáng xem xét.

Không nên chuyển mọi lời gọi hàm thông thường thành hàng đợi hoặc message bus chỉ vì muốn “data-oriented”. Mỗi cơ chế bổ sung đều mang chi phí vận hành, quan sát và xử lý lỗi.

## 10. Các lỗi thiết kế thường gặp

### 10.1. Giấu I/O trong một hàm có tên nghe như tính toán

```typescript
async function calculateShippingPrice(order: Order) {
  const zone = await shippingApi.lookupZone(order.address);
  return zone.price;
}
```

Tên `calculateShippingPrice` gợi ý một phép tính cục bộ, nhưng hàm phụ thuộc API ngoài. Nếu cần quy tắc cước phí dễ tái hiện, có thể tách việc **lấy bảng cước hoặc vùng vận chuyển** thành một bước I/O, sau đó truyền các dữ kiện ấy vào hàm `calculatePrice(orderFacts, tariff)`. Tuy nhiên dữ kiện giá có thể thay đổi theo thời gian và phải gắn với phiên bản/chính sách áp dụng để bảo đảm kết quả lịch sử có ý nghĩa.

### 10.2. Tạo trạng thái mới nhưng lại bỏ qua kết quả

```typescript
const decision = decideRequestShipping(order, command);

// Sai về mặt luồng xử lý: chưa lưu trạng thái và outbox.
// Nếu gọi hãng vận chuyển ngay ở đây, vẫn có nguy cơ tạo trùng.
await carrier.createShipment({ orderId: order.id });
```

Một quyết định được chấp nhận **chưa đồng nghĩa** hiệu ứng đã được thực thi. Phải xác lập bước ghi, đảm bảo tính nhất quán và quản lý rủi ro gọi dịch vụ ngoài.

### 10.3. Nhầm tính xác định với tính đúng đắn

Một hàm luôn trả một kết quả giống nhau cho cùng đầu vào có thể vẫn **sai nghiệp vụ** nếu thiếu dữ kiện, nhận dữ liệu giả hoặc dùng quy tắc lỗi thời. Vì vậy cần kiểm tra hợp đồng đầu vào, dữ kiện chính sách, bài kiểm thử theo tình huống và thời điểm có hiệu lực của quy tắc.

### 10.4. Cho rằng kiểu tĩnh đã xác thực JSON

```typescript
const order = JSON.parse(rawText) as Order;
```

Phép ép `as Order` chỉ nói với trình kiểm tra TypeScript về giả định của người viết. Nó **không kiểm chứng** `paymentStatus`, `version`, `address` hoặc `lines` tại runtime. Adapter phải dùng hàm parse/validate hoặc thư viện schema phù hợp để phát hiện dữ liệu sai.

### 10.5. Dùng transaction database để “bảo vệ” cả API ngoài

Không thể giả định một transaction cơ sở dữ liệu đồng bộ được với hãng vận chuyển, email provider hoặc cổng thanh toán. Việc giữ transaction mở rồi gọi mạng thường làm tăng thời gian khóa và vẫn không tạo atomicity giữa hai hệ thống. Cần chọn kiến trúc outbox, idempotency, đối soát và phục hồi phù hợp với loại tác dụng phụ.

## 11. Quy trình áp dụng cho một chức năng đang tồn tại

Khi refactor một luồng nghiệp vụ trộn lẫn I/O và quyết định, có thể làm theo các bước sau:

1. **Vẽ đường đi dữ liệu hiện tại:** đầu vào đến từ đâu, đọc những bảng nào, kiểm tra điều kiện gì, gọi API nào và ghi gì.
2. **Ghi rõ các bất biến:** ví dụ “một yêu cầu giao hàng hợp lệ chỉ được chấp nhận nếu đơn đã thanh toán”, “không tạo cùng vận đơn hai lần cho một intent”.
3. **Chọn đầu vào cần thiết cho quyết định:** trạng thái hiện tại, command, dữ kiện chính sách, thời gian, các kết quả đã tra cứu.
4. **Tạo kiểu kết quả tường minh:** accepted/rejected, lý do từ chối, trạng thái tiếp theo và các sự kiện hoặc ý định cần lưu.
5. **Đưa quy tắc vào hàm không I/O:** kiểm thử các trường hợp nghiệp vụ, không phụ thuộc tài nguyên ngoài.
6. **Đặt I/O tại lớp điều phối:** đọc trước, kiểm tra quyết định, ghi có transaction và kiểm tra xung đột, sau đó xử lý hiệu ứng ngoài theo cơ chế phù hợp.
7. **Kiểm thử ranh giới thật:** xung đột đồng thời, lỗi trước/sau COMMIT, gửi thông điệp trùng, worker khởi động lại, dữ liệu lỗi thời.
8. **Đo chi phí và quan sát:** số truy vấn, độ trễ đầu cuối, tần suất retry, số sự kiện tồn outbox, tỷ lệ lỗi dịch vụ ngoài và khả năng truy vết.

Không nhất thiết viết lại cả ứng dụng trong một lần. Chọn **một quyết định thường xuyên gây lỗi hoặc khó kiểm thử**, tách nó ra và giữ hợp đồng gọi rõ ràng. Sau đó mới mở rộng khi các ranh giới và chi phí đã được kiểm chứng.

## 12. Bài tập tự thực hành

### Bài tập 1: Phân nhóm trách nhiệm

Cho một hàm thực hiện tuần tự các việc sau: đọc hạn mức khách hàng, lấy tỷ giá hôm nay, kiểm tra số dư, quyết định có cho phép chuyển tiền, ghi giao dịch và gửi SMS.

**Yêu cầu:** Chia các bước thành phần **lấy dữ kiện**, **quyết định**, **thực thi tác dụng phụ**. Chỉ ra dữ kiện nào cần truyền rõ ràng vào hàm quyết định.

**Gợi ý:** Hạn mức, tỷ giá đã chọn và trạng thái tài khoản là các đầu vào của quyết định; lấy các dữ kiện ấy là I/O. Ghi giao dịch và gửi SMS là hiệu ứng. Giao dịch chuyển tiền còn đòi hỏi cơ chế đảm bảo tính nguyên tử, kiểm soát đồng thời và các chính sách an toàn tài chính, không thể chỉ dựa vào kết quả của một hàm thuần.

### Bài tập 2: Thiết kế kết quả của hàm thuần

Viết chữ ký cho hàm `decideCancelOrder(order, command, nowMs)`. Giả sử chỉ được hủy đơn chưa gửi đi, chưa hoàn tiền và trong vòng 30 phút kể từ khi tạo.

**Yêu cầu:** Kết quả phải mô tả rõ lý do từ chối hoặc trạng thái tiếp theo cùng sự kiện `OrderCancelled`; không gọi database, đồng hồ hay dịch vụ vận chuyển trong hàm quyết định.

**Gợi ý:** Truyền `nowMs` từ bên ngoài; kiểm tra dữ liệu thời gian hợp lệ; trả một trong hai nhánh `{ kind: "rejected", reason }` hoặc `{ kind: "accepted", nextOrder, events }`. Cần xác định rõ liệu hủy đơn có phải phát lệnh hoàn tiền hay không theo trạng thái thanh toán và chính sách nghiệp vụ riêng.

### Bài tập 3: Đánh giá tính an toàn khi thử lại

Một worker đọc event `ShippingRequested`, gọi API tạo vận đơn rồi đánh dấu event “đã gửi”. Worker bị dừng **sau khi** API vận chuyển trả thành công nhưng **trước khi** đánh dấu event.

**Yêu cầu:** Dự đoán chuyện gì xảy ra khi worker chạy lại và đề xuất cách giảm rủi ro.

**Gợi ý:** Event có thể được gửi lại, dẫn đến vận đơn trùng nếu bên nhận không có cơ chế idempotency. Cần mã yêu cầu ổn định, hợp đồng xử lý trùng ở bên nhận, lưu kết quả, tra cứu trạng thái hoặc đối soát khi kết quả ngoài hệ thống chưa chắc chắn.

### Bài tập 4: Tìm ranh giới phù hợp

Một ứng dụng nội bộ chỉ có 20 bản ghi cấu hình, một nút bật/tắt và một thao tác ghi duy nhất. Bạn có nên bổ sung message bus, transactional outbox và ba lớp interface ngay lập tức?

**Gợi ý:** Hãy phân tích nhu cầu thực tế: có nhiều nguồn cập nhật đồng thời không, có hiệu ứng ngoài cần thử lại không, và ứng dụng có yêu cầu truy vết cao không. Có thể chỉ cần hàm tính trạng thái mới, một thao tác ghi có kiểm tra và một bài kiểm thử rõ ràng. Sự tường minh của hợp đồng quan trọng hơn số lượng tầng kiến trúc.

## 13. Ghi nhớ

**Quyết định nghiệp vụ** trả lời câu hỏi *“với dữ liệu và quy tắc hiện có, hệ thống nên chấp nhận điều gì và trạng thái dự kiến là gì?”*. **Lớp điều phối** trả lời câu hỏi *“cần lấy dữ liệu nào, lưu thay đổi ra sao, thực hiện hiệu ứng nào và xử lý lỗi thế nào?”*.

Cách tách này giúp logic dễ kiểm thử, dễ tái hiện và không bị chi phối bởi cách kết nối database hay dịch vụ ngoài. Nó cũng làm lộ rõ nơi phải áp dụng transaction, optimistic concurrency, idempotency, outbox và cơ chế phục hồi. Không có hàm thuần nào tự bảo đảm an toàn cho toàn bộ hệ thống phân tán; tính đúng đắn xuất hiện khi **quyết định rõ ràng** đi cùng **thực thi có hợp đồng và cơ chế kiểm soát phù hợp**.

