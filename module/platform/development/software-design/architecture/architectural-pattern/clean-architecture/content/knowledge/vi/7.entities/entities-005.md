# Mô hình hóa trạng thái và chuyển trạng thái bằng hành vi có tên rõ ràng

Trong một hệ thống nghiệp vụ, đối tượng không chỉ là tập hợp các trường dữ liệu. **Một đơn hàng có thể ở trạng thái nháp, được xác nhận, đã thanh toán, đang giao hoặc đã hoàn tất; mỗi trạng thái cho phép những hành động khác nhau.** Nếu ứng dụng thay đổi trạng thái bằng cách gán trực tiếp một chuỗi vào thuộc tính, các quy tắc dễ bị bỏ qua hoặc bị sao chép vào controller, repository và nhiều use case.

Trong **Clean Architecture**, entity là nơi phù hợp để bảo vệ những **bất biến và chuyển trạng thái có ý nghĩa cốt lõi với đối tượng nghiệp vụ**. Thay vì `order.status = "SHIPPED"`, entity công bố hành vi như `order.dispatch(trackingCode)`, trong đó quy định điều kiện trước, kết quả và trạng thái nào được phép chuyển đến. Use case điều phối hành động, adapter lưu trữ trạng thái, còn framework chỉ nhận và trả dữ liệu. Cấu trúc này giữ chính sách nghiệp vụ độc lập với giao diện và cơ sở dữ liệu theo **Dependency Rule**.

Bài học thuộc chương **Entity** và tập trung vào việc biến yêu cầu về vòng đời đối tượng thành một mô hình có thể đọc, kiểm thử và thay đổi an toàn.

Sau bài này, người học có thể:

- Phân biệt trạng thái nghiệp vụ, sự kiện nghiệp vụ, hành vi và thuộc tính kỹ thuật.
- Thiết kế sơ đồ trạng thái, bảng chuyển trạng thái và bất biến cho một entity.
- Đặt tên phương thức theo **ý định nghiệp vụ** và ngăn thay đổi trạng thái tùy tiện.
- Mô hình hóa lỗi chuyển trạng thái, khôi phục dữ liệu từ persistence và xử lý thao tác trùng lặp.
- Xác định trách nhiệm của entity, use case, output port, adapter, composition root và kiểm thử sự đồng thời.

## 1. Trạng thái nghiệp vụ không đơn thuần là một cột trong database

**Trạng thái nghiệp vụ (business state)** cho biết một đối tượng hiện đang ở giai đoạn nào trong vòng đời và điều gì được phép xảy ra tiếp theo. Một giá trị như `PAID` có ý nghĩa vì nó phản ánh một sự thật nghiệp vụ: khoản thanh toán đã được xác nhận theo quy trình đáng tin cậy.

**Chuyển trạng thái (state transition)** là hành động làm đối tượng đi từ một trạng thái hợp lệ sang trạng thái hợp lệ khác, dưới những điều kiện xác định.

**Bất biến (invariant)** là điều kiện phải đúng trong mọi trạng thái hợp lệ của đối tượng, ví dụ:

- Đơn `CONFIRMED` không được rỗng.
- Đơn `PAID` phải có tham chiếu thanh toán đã được xác minh.
- Đơn `SHIPPED` phải có mã vận chuyển và đã có thanh toán hợp lệ.
- Đơn `CANCELED` không được có thanh toán thành công trong mô hình hủy đơn đơn giản của bài.

Các bất biến có thể được mô tả bằng lời, nhưng entity cần biến chúng thành **điều kiện có thể thực thi**. Nếu bất kỳ thành phần nào cũng có quyền gán `status` tùy ý, việc giữ bất biến chỉ dựa vào kỷ luật của từng lập trình viên.

### 1.1. So sánh hai cách thiết kế

**Cách dễ mất quy tắc:**

~~~ts
// Controller A
order.status = "SHIPPED";
await repository.save(order);

// Batch job B
order.status = "CANCELED";
await repository.save(order);
~~~

Không có gì đảm bảo đơn chỉ được giao sau khi thanh toán, hay đơn đã giao không bị hủy. Nếu điều kiện chỉ tồn tại trong controller A, batch job B có thể bỏ qua.

**Cách thể hiện nghiệp vụ:**

~~~ts
order.markPaid(verifiedPaymentReference);
order.dispatch(trackingCode);
// order.cancel() chỉ hợp lệ khi chính sách cho phép.
~~~

Tên phương thức nói rõ **ý định**. Mỗi phương thức kiểm tra điều kiện và bảo vệ đối tượng. Khi chính sách thay đổi, người phát triển biết nên tìm quy tắc ở đâu.

### 1.2. Không phải cờ nào cũng là trạng thái miền

Phân biệt:

| Dữ liệu | Thường là | Vì sao |
| --- | --- | --- |
| `DRAFT`, `CONFIRMED`, `PAID`, `SHIPPED` | Trạng thái nghiệp vụ | Quyết định hành vi nào hợp lệ với đơn hàng. |
| `isExpanded` trong giao diện | Trạng thái UI | Chỉ ảnh hưởng cách màn hình hiển thị. |
| `isLoading` hoặc `retryCount` của HTTP client | Trạng thái kỹ thuật | Thuộc điều khiển request và cơ chế thử lại. |
| `version` dùng optimistic locking | Metadata nhất quán | Hỗ trợ chống cập nhật đồng thời; không phải tên giai đoạn nghiệp vụ. |
| `deliveryEstimate` | Dữ liệu nghiệp vụ | Có thể dùng trong chính sách, nhưng tự nó chưa phải trạng thái vòng đời. |

Đừng tạo thêm state chỉ vì muốn đặt một nhãn lên mọi thuộc tính. Chọn những trạng thái làm **thay đổi các hành động được phép hoặc bảo đảm của đối tượng**.

## 2. Thu thập quy tắc trước khi viết enum

Giả sử cửa hàng trực tuyến đặt ra các yêu cầu **minh họa** (không phải chính sách chung của mọi nền tảng):

1. Đơn mới ở trạng thái `DRAFT`. Có thể thêm sản phẩm với số lượng nguyên dương.
2. Đơn chỉ được xác nhận khi có ít nhất một dòng hàng; sau xác nhận không được thay đổi danh sách hàng.
3. Đơn `CONFIRMED` có thể nhận xác nhận thanh toán đáng tin cậy để thành `PAID`.
4. Chỉ đơn `PAID` mới được giao cho đơn vị vận chuyển, kèm mã theo dõi.
5. Chỉ đơn `SHIPPED` mới được đánh dấu `DELIVERED`.
6. Đơn chưa thanh toán (`DRAFT` hoặc `CONFIRMED`) có thể bị hủy; đơn đã thanh toán không hủy trực tiếp vì cần quy trình hoàn tiền riêng.
7. `DELIVERED` và `CANCELED` là trạng thái kết thúc của vòng đời đơn trong phạm vi ví dụ.

Tách riêng **quy định của nghiệp vụ** khỏi **cách chương trình thực thi**:

- “Chỉ giao đơn đã thanh toán” là chính sách của domain.
- “Lấy kết quả xác thực thanh toán từ webhook có chữ ký hợp lệ” là trách nhiệm của adapter và use case.
- “Lưu thay đổi vào PostgreSQL” là chi tiết adapter.
- “Không ghi đè thay đổi của yêu cầu khác” là cam kết nhất quán cần được use case/port và persistence adapter phối hợp thực hiện.

Mô hình hóa bắt đầu từ các câu hỏi “khi nào được?” và “điều gì phải luôn đúng?”, sau đó mới chọn enum và phương thức.

## 3. Vẽ sơ đồ và bảng chuyển trạng thái

Một sơ đồ trạng thái giúp các bên nghiệp vụ và kỹ thuật nhìn thấy cả đường đi hợp lệ lẫn trạng thái kết thúc:

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> CONFIRMED: confirm()
    DRAFT --> CANCELED: cancel()
    CONFIRMED --> PAID: markPaid(paymentRef)
    CONFIRMED --> CANCELED: cancel()
    PAID --> SHIPPED: dispatch(trackingCode)
    SHIPPED --> DELIVERED: confirmDelivery()
    CANCELED --> [*]
    DELIVERED --> [*]
~~~

Sơ đồ mô tả **đường chuyển hợp lệ**, không ngụ ý một sự kiện bên ngoài được phép gọi trực tiếp vào entity mà không có kiểm tra quyền hoặc xác thực.

### 3.1. Bảng chuyển trạng thái (transition table)

| Trạng thái hiện tại | Hành vi | Điều kiện bắt buộc | Trạng thái kế tiếp | Nếu không thỏa |
| --- | --- | --- | --- | --- |
| `DRAFT` | `addItem(sku, quantity)` | `sku` không rỗng, số lượng nguyên dương, chưa có `sku` trùng theo mô hình ví dụ. | `DRAFT` (thêm dòng) | Lỗi dữ liệu hoặc thao tác không hợp lệ. |
| `DRAFT` | `confirm()` | Có ít nhất một dòng hàng. | `CONFIRMED` | Không xác nhận đơn rỗng. |
| `DRAFT` | `cancel()` | Đơn chưa bị hủy. | `CANCELED` | Không áp dụng ở trạng thái khác. |
| `CONFIRMED` | `markPaid(paymentRef)` | Có tham chiếu thanh toán đã xác minh và không rỗng. | `PAID` | Từ chối xác nhận thanh toán sai ngữ cảnh. |
| `CONFIRMED` | `cancel()` | Chưa thanh toán. | `CANCELED` | Từ chối sau khi đã thanh toán. |
| `PAID` | `dispatch(trackingCode)` | Có mã vận chuyển không rỗng. | `SHIPPED` | Không giao đơn chưa thanh toán. |
| `SHIPPED` | `confirmDelivery()` | Có thông tin giao hàng đã được quy trình xác minh. | `DELIVERED` | Không đánh dấu giao thành công trước khi gửi hàng. |
| `CANCELED` hoặc `DELIVERED` | Các hành vi thay đổi trên | Không có chuyển tiếp trong phạm vi ví dụ. | Không đổi | Lỗi chuyển trạng thái. |

Không nên chỉ kiểm tra `if (status === "DRAFT")` mà bỏ qua các **guard** khác như số lượng, tham chiếu thanh toán hay mã vận chuyển. Một hành vi có thể là chuyển trạng thái thực sự (`confirm`) hoặc là hành vi làm thay đổi dữ liệu mà **không đổi trạng thái** (`addItem`).

### 3.2. Phân biệt trạng thái, hành vi, sự kiện và lệnh

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **State** | `PAID` | Một sự thật hiện tại của entity. |
| **Command / request** | `MarkOrderPaid` | Mong muốn thực hiện một hành động; có thể bị từ chối. |
| **Behavior** | `order.markPaid(ref)` | Hành vi có kiểm tra điều kiện và thay đổi domain state. |
| **Domain event** | `OrderPaid` | Sự thật về điều đã xảy ra sau khi chuyển hợp lệ. |
| **Integration event** | `OrderPaidMessage` gửi qua broker | Dữ liệu/giao thức công bố ra hệ thống khác; cần adapter và cam kết giao tin. |

**Nhận được lệnh không đồng nghĩa sự kiện đã xảy ra.** Entity chỉ chuyển trạng thái khi các điều kiện được đáp ứng. Nếu muốn phát domain event, event nên thể hiện kết quả chuyển trạng thái thành công; việc đưa event ra broker cần cơ chế lưu/phát tin phù hợp.

## 4. Đặt tên hành vi theo ngôn ngữ nghiệp vụ

Một tên phương thức tốt giải thích **ý nghĩa nghiệp vụ và điều mà caller muốn đạt được**:

| Tên mơ hồ / thiên về dữ liệu | Tên diễn đạt ý định | Lợi ích |
| --- | --- | --- |
| `setStatus("CONFIRMED")` | `confirm()` | Nêu rõ hành động, dễ gắn guard “đơn có hàng”. |
| `setStatus("PAID")` | `markPaid(paymentRef)` | Yêu cầu chứng cứ/tham chiếu thanh toán. |
| `setStatus("SHIPPED")` | `dispatch(trackingCode)` | Yêu cầu mã vận chuyển và trạng thái đã trả tiền. |
| `setStatus("DELIVERED")` | `confirmDelivery()` | Diễn đạt giai đoạn hoàn thành giao hàng. |
| `setStatus("CANCELED")` | `cancel()` | Tập trung quy tắc hủy trong một hành vi. |
| `setQuantity(3)` | `changeItemQuantity(sku, 3)` | Có thể kiểm tra trạng thái cho phép sửa và số lượng hợp lệ. |

Một API `changeStatus(next)` cho phép caller chọn trạng thái đích rồi để entity xác nhận ma trận chuyển có thể hữu ích cho một state machine tổng quát. Nhưng với **entity chứa chính sách nghiệp vụ cụ thể**, các phương thức có tên như `confirm`, `dispatch` thường dễ đọc, tìm kiếm và review hơn.

**Tránh các tên chỉ phản ánh cơ sở dữ liệu**, như `updateOrderStatusInDb` hoặc `saveShippedRecord`, trong domain. Entity diễn đạt sự thật của đơn; adapter diễn đạt cách ghi vào database.

### 4.1. Một hành vi phải nói rõ lúc nào nó thất bại

Đặc tả ngắn gọn cho `dispatch(trackingCode)`:

| Thành phần | Hợp đồng |
| --- | --- |
| Precondition | `status === "PAID"`; `trackingCode` là chuỗi không rỗng. |
| Postcondition khi thành công | `status === "SHIPPED"`, lưu mã theo dõi; các trường đơn không liên quan được giữ nguyên. |
| Lỗi dự kiến | `InvalidTransition` khi không phải `PAID`; `DomainRuleViolation` nếu mã theo dõi không hợp lệ. |
| Bảo đảm khi lỗi | Không thay đổi trạng thái hoặc mã theo dõi trong entity. |
| Hành động ngoài phạm vi | Không tự gọi API hãng vận chuyển hoặc ghi database. |

Entity nên **kiểm tra tất cả điều kiện trước khi sửa trạng thái** để tránh trạng thái dở dang nếu một kiểm tra thất bại.

## 5. Hiện thực entity bằng TypeScript

Ví dụ sau ưu tiên tính rõ ràng và nhất quán. Nó không cố mô phỏng toàn bộ yêu cầu thương mại điện tử như hoàn tiền, đổi/trả hàng, nhiều kiện hàng hoặc giao một phần.

### 5.1. Kiểu trạng thái, snapshot và lỗi của miền

~~~ts
// domain/order.ts
export type OrderStatus =
  | "DRAFT"
  | "CONFIRMED"
  | "PAID"
  | "SHIPPED"
  | "DELIVERED"
  | "CANCELED";

export type OrderLine = Readonly<{
  sku: string;
  quantity: number;
}>;

export type OrderSnapshot = Readonly<{
  id: string;
  customerId: string;
  status: OrderStatus;
  lines: readonly OrderLine[];
  paymentReference: string | null;
  trackingCode: string | null;
}>;

export class DomainRuleViolation extends Error {}

export class InvalidTransition extends DomainRuleViolation {
  constructor(from: OrderStatus, action: string) {
    super("Không thể " + action + " khi đơn ở trạng thái " + from);
  }
}
~~~

`DomainRuleViolation` biểu thị lỗi do vi phạm quy tắc miền; `InvalidTransition` là loại cụ thể khi gọi hành vi ở trạng thái không được phép. HTTP controller có thể ánh xạ lỗi thành `409 Conflict` hoặc lỗi phù hợp, nhưng **entity không biết HTTP status**.

### 5.2. Dùng trạng thái private và chỉ cho sửa bằng hành vi

~~~ts
// domain/order.ts (tiếp)
export class Order {
  private constructor(
    public readonly id: string,
    public readonly customerId: string,
    private state: OrderStatus,
    private readonly items: OrderLine[],
    private paymentReference: string | null,
    private trackingCode: string | null,
  ) {}

  static draft(id: string, customerId: string): Order {
    if (!id?.trim() || !customerId?.trim()) {
      throw new DomainRuleViolation("Đơn thiếu mã hoặc khách hàng");
    }
    return new Order(id, customerId, "DRAFT", [], null, null);
  }

  get status(): OrderStatus {
    return this.state;
  }

  // Sao chép để caller không sửa trực tiếp danh sách bên trong entity.
  get lines(): readonly OrderLine[] {
    return this.items.map((line) => ({ ...line }));
  }

  addItem(sku: string, quantity: number): void {
    this.requireState("DRAFT", "thêm sản phẩm");
    if (!sku?.trim() ||
        !Number.isSafeInteger(quantity) || quantity <= 0 ||
        this.items.some((line) => line.sku === sku)) {
      throw new DomainRuleViolation("Dòng hàng không hợp lệ hoặc SKU trùng");
    }
    this.items.push({ sku, quantity });
  }

  confirm(): void {
    this.requireState("DRAFT", "xác nhận");
    if (this.items.length === 0) {
      throw new DomainRuleViolation("Không thể xác nhận đơn rỗng");
    }
    this.state = "CONFIRMED";
  }

  markPaid(verifiedPaymentReference: string): void {
    this.requireState("CONFIRMED", "ghi nhận thanh toán");
    if (!verifiedPaymentReference?.trim()) {
      throw new DomainRuleViolation("Thiếu tham chiếu thanh toán");
    }
    this.paymentReference = verifiedPaymentReference;
    this.state = "PAID";
  }

  dispatch(trackingCode: string): void {
    this.requireState("PAID", "bàn giao vận chuyển");
    if (!trackingCode?.trim()) {
      throw new DomainRuleViolation("Thiếu mã vận chuyển");
    }
    this.trackingCode = trackingCode;
    this.state = "SHIPPED";
  }

  confirmDelivery(): void {
    this.requireState("SHIPPED", "xác nhận giao hàng");
    this.state = "DELIVERED";
  }

  cancel(): void {
    if (this.state !== "DRAFT" && this.state !== "CONFIRMED") {
      throw new InvalidTransition(this.state, "hủy");
    }
    this.state = "CANCELED";
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      customerId: this.customerId,
      status: this.state,
      lines: this.lines,
      paymentReference: this.paymentReference,
      trackingCode: this.trackingCode,
    };
  }

  private requireState(allowed: OrderStatus, action: string): void {
    if (this.state !== allowed) {
      throw new InvalidTransition(this.state, action);
    }
  }
}
~~~

**Các điểm đáng chú ý:**

- `state` là trường `private`. Caller không có phương thức `setStatus` công khai.
- Mỗi hành vi dùng tên có ý nghĩa với chuyên gia nghiệp vụ, **kiểm tra trước rồi thay đổi**.
- `addItem` là hành vi thay đổi dữ liệu **mà không đổi trạng thái**.
- `snapshot()` cung cấp dữ liệu để adapter lưu trữ/hiển thị ở dạng thuần, không lộ tham chiếu mảng có thể sửa trực tiếp. `readonly` của TypeScript chỉ ràng buộc ở thời điểm biên dịch; việc sao chép vẫn cần thiết để tránh aliasing.
- `markPaid` đặt tên tham số là `verifiedPaymentReference` để nhấn mạnh **lời gọi chỉ hợp lệ sau bước xác minh thanh toán**. Bản thân một chuỗi không chứng minh đã thanh toán: use case và adapter phải bảo vệ nguồn dữ liệu.
- `cancel` không cho hủy đơn `PAID` trong **giả định nghiệp vụ của ví dụ**; khi bổ sung hoàn tiền, cần mô hình một quy trình và các trạng thái mới có chủ đích.

### 5.3. Khôi phục trạng thái từ persistence mà vẫn bảo vệ bất biến

Để nạp một entity đã lưu, adapter cần một đường **rehydration**. Không nên dùng các setter công khai gọi lần lượt từ `DRAFT` để “đi lại lịch sử” đến `SHIPPED`: những bước đó có thể đòi dữ liệu lịch sử đã không còn hoặc vô tình phát sinh tác dụng phụ.

Có thể bổ sung vào lớp `Order` một factory khôi phục có kiểm tra snapshot:

~~~ts
// Các phương thức static dưới đây được đặt bên trong class Order ở ví dụ trên.
static restore(snapshot: OrderSnapshot): Order {
  const statuses: readonly OrderStatus[] = [
    "DRAFT", "CONFIRMED", "PAID", "SHIPPED", "DELIVERED", "CANCELED",
  ];
  if (!snapshot ||
      typeof snapshot.id !== "string" || !snapshot.id.trim() ||
      typeof snapshot.customerId !== "string" || !snapshot.customerId.trim() ||
      !statuses.includes(snapshot.status) ||
      !Array.isArray(snapshot.lines)) {
    throw new DomainRuleViolation("Dữ liệu đơn hàng lưu trữ không hợp lệ");
  }

  const lines = snapshot.lines.map((line) => ({ ...line }));
  const skuSet = new Set<string>();
  for (const line of lines) {
    if (!line || typeof line.sku !== "string" || !line.sku.trim() ||
        skuSet.has(line.sku) ||
        !Number.isSafeInteger(line.quantity) || line.quantity <= 0) {
      throw new DomainRuleViolation("Dòng đơn hàng lưu trữ không hợp lệ");
    }
    skuSet.add(line.sku);
  }

  const requiresLines = snapshot.status !== "DRAFT" &&
                        snapshot.status !== "CANCELED";
  const requiresPayment = ["PAID", "SHIPPED", "DELIVERED"]
    .includes(snapshot.status);
  const requiresTracking = ["SHIPPED", "DELIVERED"]
    .includes(snapshot.status);
  const hasPayment = typeof snapshot.paymentReference === "string" &&
                     snapshot.paymentReference.trim().length > 0;
  const hasTracking = typeof snapshot.trackingCode === "string" &&
                      snapshot.trackingCode.trim().length > 0;
  const paymentValid = requiresPayment
    ? hasPayment : snapshot.paymentReference === null;
  const trackingValid = requiresTracking
    ? hasTracking : snapshot.trackingCode === null;

  if ((requiresLines && lines.length === 0) ||
      !paymentValid || !trackingValid) {
    throw new DomainRuleViolation("Snapshot vi phạm bất biến trạng thái");
  }

  return new Order(
    snapshot.id, snapshot.customerId, snapshot.status, lines,
    snapshot.paymentReference, snapshot.trackingCode,
  );
}
~~~

Đây là **đoạn bổ sung vào thân class**, không phải một hàm top-level và không thể đặt nguyên văn bên ngoài `Order`. Nó cho phép adapter tạo đối tượng từ bản ghi đã lưu nhưng vẫn kiểm tra rằng `PAID` có tham chiếu thanh toán, `SHIPPED` có mã vận chuyển và trạng thái có hàng khi cần.

**Lưu ý về ranh giới tin cậy:** kiểm tra cấu trúc snapshot không xác minh một khoản thanh toán với nhà cung cấp. Adapter có trách nhiệm ánh xạ dữ liệu đáng tin cậy; use case xác minh bằng chứng trước khi gọi `markPaid`. Nếu cần bảo đảm dấu vết thanh toán, dùng thêm giao dịch, audit hoặc sự kiện bền vững.

Trong hệ thống dùng ORM có thể cần cơ chế hydrate phù hợp. Điều kiện quan trọng là **không biến setter trạng thái thành API mà mọi use case có thể gọi tự do** chỉ để thuận tiện cho persistence.

## 6. Entity bảo vệ trạng thái, use case điều phối quy trình

Entity biết **đơn đang ở giai đoạn nào** và **bước tiếp theo có hợp lệ không**. Nó không nên biết người dùng đang gọi HTTP endpoint nào, SQL statement ra sao hay framework inject dependency thế nào.

Ví dụ use case xác nhận đơn hàng:

~~~ts
// application/confirm-order.ts
import { Order } from "../domain/order";

export type LoadedOrder = Readonly<{
  order: Order;
  version: number; // Phiên bản persistence, không phải trạng thái nghiệp vụ.
}>;

export interface OrderStore {
  getById(id: string): Promise<LoadedOrder | null>;
  saveIfVersion(order: Order, expectedVersion: number):
    Promise<"SAVED" | "CONFLICT">;
}

export class OrderNotFound extends Error {}
export class StaleOrder extends Error {}

export class ConfirmOrder {
  constructor(private readonly store: OrderStore) {}

  async execute(input: { orderId: string; customerId: string }) {
    if (!input.orderId?.trim() || !input.customerId?.trim()) {
      throw new Error("Thiếu dữ liệu yêu cầu");
    }

    const loaded = await this.store.getById(input.orderId);
    // Không tiết lộ đơn thuộc khách hàng khác.
    if (!loaded || loaded.order.customerId !== input.customerId) {
      throw new OrderNotFound();
    }

    loaded.order.confirm(); // Domain kiểm tra DRAFT và không rỗng.
    const outcome = await this.store.saveIfVersion(
      loaded.order, loaded.version,
    );
    if (outcome === "CONFLICT") throw new StaleOrder();

    return { orderId: loaded.order.id, status: loaded.order.status };
  }
}
~~~

Trong ví dụ, `customerId` **phải được tạo từ danh tính đã xác thực**, không dùng giá trị tự khai trong request. Input adapter thực hiện xác thực, rồi chuyển dữ liệu chuẩn hóa vào use case. Use case chịu trách nhiệm kiểm tra quyền ở cấp đối tượng, đọc phiên bản đang lưu, gọi hành vi entity và yêu cầu persistence **ghi nguyên tử**. Nó không tính lại điều kiện “đơn rỗng có được xác nhận không”.

Một luồng thanh toán có thể diễn ra như sau:

~~~mermaid
sequenceDiagram
  participant Gateway as Payment Adapter
  participant UC as VerifyPayment Use Case
  participant Repo as OrderStore Port
  participant Entity as Order Entity
  Gateway->>UC: Payment notification đã xác minh
  UC->>Repo: getById(orderId)
  Repo-->>UC: Order + version
  UC->>Entity: markPaid(verifiedPaymentRef)
  Entity-->>UC: trạng thái PAID hoặc lỗi miền
  UC->>Repo: saveIfVersion(order, expectedVersion)
  Repo-->>UC: SAVED hoặc CONFLICT
~~~

**Không gọi `markPaid` chỉ vì HTTP client gửi chuỗi `paymentRef`.** Luồng thật cần xác minh chữ ký sự kiện, định danh giao dịch, số tiền, tiền tệ và việc khoản tiền thực sự ứng với đơn; cơ chế này thường liên quan adapter thanh toán, use case và có thể một domain policy bổ sung.

### 6.1. Chọn nơi đặt quy tắc

| Quyết định | Sở hữu chính | Lý do |
| --- | --- | --- |
| Chỉ xác nhận đơn có hàng. | `Order.confirm()` | Bất biến vòng đời của một đơn. |
| Không được giao khi chưa thanh toán. | `Order.dispatch()` | Chuyển trạng thái thuộc entity. |
| Người gọi có phải chủ đơn hoặc nhân viên đủ quyền? | Use case hoặc domain authorization policy. | Cần ngữ cảnh tác nhân và tài nguyên truy cập. |
| Kết quả thanh toán có đáng tin cậy? | Use case + payment adapter/port, có thể kết hợp domain policy. | Cần dữ liệu và bằng chứng từ hệ thống ngoài. |
| Lưu thay đổi đúng phiên bản, không lost update. | Application port yêu cầu; persistence adapter thực hiện. | Cần concurrency control nguyên tử. |
| Biến lỗi chuyển trạng thái thành `409`. | Controller/presenter. | Đây là quy tắc giao thức HTTP. |
| Khởi tạo use case cùng SQL adapter. | Composition root. | Đây là cấu hình và liên kết phụ thuộc. |

Không nên biến entity thành nơi gọi toàn bộ dịch vụ ngoài, nhưng cũng không nên đẩy mọi `if` lên use case làm entity mất trách nhiệm bảo vệ trạng thái.

## 7. Lưu trạng thái đúng cách và kiểm soát cạnh tranh

Chỉ dùng phương thức có tên rõ ràng **chưa đủ** để bảo vệ tính đúng đắn khi nhiều request đồng thời hoạt động. Hai tiến trình có thể cùng đọc `CONFIRMED`, một tiến trình hủy đơn và tiến trình khác thanh toán. Nếu mỗi tiến trình lưu toàn bộ bản ghi mà không kiểm tra, lần lưu sau có thể ghi đè trạng thái trước đó.

### 7.1. Optimistic concurrency qua version

Use case yêu cầu output port `saveIfVersion(order, expectedVersion)`. Adapter có thể thực hiện một phép cập nhật nguyên tử:

~~~sql
UPDATE orders
SET status = :new_status,
    payment_reference = :payment_reference,
    tracking_code = :tracking_code,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

- Nếu **một hàng được cập nhật và giao dịch commit**, adapter trả `SAVED`.
- Nếu **không có hàng khớp**, adapter trả `CONFLICT`; use case có thể yêu cầu tải lại để quyết định bước tiếp theo.
- Nếu **database lỗi**, adapter phát sinh lỗi phụ thuộc có ngữ nghĩa rõ. Không trả `SAVED` khi chưa có cam kết thành công.

Điều kiện bắt buộc: **mọi đường ghi cùng entity phải kiểm tra và tăng version**, bao gồm cả cập nhật trạng thái và dòng hàng. Nếu một batch job bỏ qua quy tắc này, bảo đảm concurrency sẽ mất hiệu lực. Với cập nhật nhiều bảng, cần transaction hoặc cơ chế tương đương bảo đảm snapshot được lưu nhất quán.

### 7.2. Bảo vệ bất biến xuyên nhiều entity

Nếu quy tắc là “không đặt quá số tồn kho”, entity `Order` không thể một mình bảo đảm số tồn khi hai đơn của hai khách cạnh tranh. Có thể cần `Inventory` aggregate hoặc một chính sách miền phù hợp và cơ chế giữ hàng nguyên tử. **Bất biến trong bộ nhớ** khác với **bảo đảm cạnh tranh ở persistence**.

Khi quy tắc trải qua nhiều aggregate hoặc dịch vụ ngoài, use case xác định quy trình và cam kết nhất quán, các port/adapter triển khai transaction, outbox, idempotency, saga hoặc bù trừ khi thích hợp. Không nhồi toàn bộ workflow phân tán vào một entity.

### 7.3. Mất kết nối sau commit và trạng thái không chắc chắn

Nếu database đã commit nhưng network timeout trước khi trả kết quả, client có thể không biết thao tác thành công hay chưa. Với một thao tác không idempotent, **retry mù quáng** có thể tạo tác động trùng lặp.

Hành vi `markPaid` trong ví dụ **từ chối** khi đơn đã `PAID`. Điều này bảo vệ state machine nhưng không có nghĩa toàn bộ luồng xử lý webhook có idempotency. Cần định nghĩa cụ thể cách xử lý sự kiện lặp, ví dụ tra cứu `paymentReference` đã ghi, deduplicate theo ID sự kiện và dùng giao dịch nguyên tử. Nếu event đã được xử lý, use case có thể trả “đã ghi nhận trước đó” mà không gọi lại `markPaid`; nếu nhận bằng chứng khác mâu thuẫn, cần xử lý theo chính sách.

## 8. Kiểm thử trạng thái và chuyển trạng thái

Mô hình có trạng thái cho phép xây dựng các bộ test cụ thể theo bảng chuyển, thay vì chỉ kiểm tra “tạo entity thành công”.

### 8.1. Test hành vi hợp lệ và bất biến

~~~ts
// domain/order.test.ts (minh họa)
import { strict as assert } from "node:assert";
import { Order, DomainRuleViolation, InvalidTransition } from "./order";

const order = Order.draft("order-1", "customer-1");

assert.throws(() => order.confirm(), DomainRuleViolation);
assert.equal(order.status, "DRAFT"); // Lỗi không làm đổi trạng thái

order.addItem("book", 2);
order.confirm();
assert.equal(order.status, "CONFIRMED");
assert.throws(() => order.addItem("pen", 1), InvalidTransition);

order.markPaid("verified-payment-1");
assert.equal(order.status, "PAID");
assert.throws(() => order.cancel(), InvalidTransition);

order.dispatch("tracking-42");
assert.equal(order.status, "SHIPPED");
order.confirmDelivery();
assert.equal(order.status, "DELIVERED");
~~~

Test này kiểm tra một **đường đi hợp lệ** và một số trường hợp bị cấm. Trong kiểm thử chính thức, nên chia thành các case có tên theo quy tắc và dùng bảng chuyển để bao phủ đầy đủ hơn.

### 8.2. Test ma trận từ chối

| Trạng thái ban đầu | Hành vi bị cấm | Kết quả mong đợi |
| --- | --- | --- |
| `DRAFT` | `markPaid(...)` | `InvalidTransition`, giữ `DRAFT`. |
| `DRAFT` | `confirm()` khi không có dòng hàng | `DomainRuleViolation`, giữ `DRAFT`. |
| `CONFIRMED` | `addItem(...)` | `InvalidTransition`, giữ dòng hàng cũ. |
| `CONFIRMED` | `dispatch(...)` | `InvalidTransition`, chưa tạo tracking code. |
| `PAID` | `cancel()` | `InvalidTransition`; cần hoàn tiền theo quy trình khác. |
| `SHIPPED` | `markPaid(...)` | `InvalidTransition`, không ghi lại tham chiếu thanh toán. |
| `DELIVERED` | `dispatch(...)` | `InvalidTransition`, giữ trạng thái kết thúc. |
| `CANCELED` | `confirm()` | `InvalidTransition`, không hồi sinh đơn trái chính sách. |

Với mỗi trường hợp thất bại, cần xác nhận **snapshot trước và sau bằng nhau**, không chỉ kiểm tra exception. Một cách viết:

~~~ts
const draft = Order.draft("order-2", "customer-2");
draft.addItem("book", 1);
const before = draft.snapshot();

assert.throws(() => draft.dispatch("tracking-1"), InvalidTransition);
assert.deepEqual(draft.snapshot(), before);
~~~

### 8.3. Test rehydration và chống sửa dữ liệu qua tham chiếu

~~~ts
const valid = Order.draft("order-3", "customer-3");
valid.addItem("book", 1);
valid.confirm();
const restored = Order.restore(valid.snapshot());
assert.equal(restored.status, "CONFIRMED");

const persisted = valid.snapshot();
assert.throws(
  () => Order.restore({
    ...persisted,
    status: "SHIPPED", // Thiếu paymentReference và trackingCode
  }),
  DomainRuleViolation,
);

const copy = restored.lines;
// Không thể làm thay đổi nội bộ entity bằng cách sửa bản sao.
(copy as { sku: string; quantity: number }[])[0].quantity = 99;
assert.equal(restored.lines[0].quantity, 1);
~~~

Kiểm thử trên giả định `restore` được bổ sung vào class đúng như mục 5.3. Nếu ứng dụng cần kiểm tra tính bất biến sâu hơn (nested objects), phải copy sâu hoặc dùng value object bất biến phù hợp.

### 8.4. Kiểm thử use case và persistence

| Mục tiêu | Test phù hợp | Mức độ |
| --- | --- | --- |
| Entity từ chối chuyển sai và giữ trạng thái cũ. | Test từng method với các state hợp lệ/không hợp lệ. | Unit/domain. |
| Không có đơn hoặc khác chủ sở hữu thì không lưu. | Fake `OrderStore` đếm lần `saveIfVersion`. | Unit/use case. |
| Xác nhận đơn chỉ sau khi điều kiện miền thỏa. | Fake repository, kiểm tra `confirm()` được gọi qua hành vi và output. | Unit/use case. |
| Hai request cùng version không cùng ghi thành công. | Hai cập nhật cạnh tranh trên database thật. | Integration/persistence. |
| Adapter khôi phục snapshot đúng. | Lưu `DRAFT`, `CONFIRMED`, `PAID`, `SHIPPED` rồi đọc lại. | Integration/contract. |
| Không có import từ domain vào framework/ORM. | Kiểm tra module dependency/lint. | Architecture. |
| HTTP chuyển lỗi miền thành lỗi giao thức đúng. | Request/response test. | Adapter. |

Không dùng test fake repository để kết luận transaction hoặc optimistic locking ở database thật đã đúng. Fake chỉ chứng minh **hành vi use case khi port trả kết quả giả định**.

## 9. Những trường hợp mô hình hóa dễ nhầm

### 9.1. Một enum và một setter chưa phải state machine

Việc có `OrderStatus` mà vẫn để mọi caller gán trạng thái không đảm bảo chuyển tiếp đúng. Cần đưa guard vào hành vi, đóng quyền chỉnh sửa trạng thái và kiểm thử cả đường hợp lệ lẫn đường bị cấm.

### 9.2. “Mỗi trạng thái phải là một subclass”

**State pattern** với lớp riêng cho từng trạng thái hữu ích khi hành vi khác biệt lớn, số nhánh phức tạp hoặc việc mở rộng trạng thái diễn ra thường xuyên. Với vòng đời nhỏ và các guard dễ đọc, enum kết hợp hành vi có tên rõ ràng thường đơn giản hơn.

Chọn pattern dựa trên độ phức tạp thực, không phải yêu cầu hình thức. Cả hai cách phải giữ invariant và phụ thuộc đúng chiều.

### 9.3. Kiểm tra hợp lệ chỉ tại controller

Nếu controller kiểm tra “đơn phải có hàng mới được xác nhận” rồi gọi `order.status = "CONFIRMED"`, một CLI hoặc message consumer có thể bỏ qua kiểm tra. Domain cần tự bảo vệ các bất biến cốt lõi; adapter vẫn có thể kiểm tra sớm để trả thông điệp dễ hiểu.

### 9.4. Nhầm trạng thái nghiệp vụ với trạng thái kỹ thuật

`PROCESSING_REQUEST` hay `HTTP_RETRYING` có thể chỉ là trạng thái của ứng dụng/hạ tầng. Nhưng `PAYMENT_PENDING` có thể là trạng thái nghiệp vụ nếu người dùng, chính sách hoàn tiền hoặc quy trình giao hàng phụ thuộc vào nó. Hỏi **“trạng thái này thay đổi hành vi nghiệp vụ nào?”** trước khi đưa vào entity.

### 9.5. Chuyển trạng thái và phát sự kiện không phải cùng một thao tác I/O

Entity có thể ghi nhận domain event sau chuyển trạng thái, nhưng không nên import Kafka, SMTP hay một webhook SDK. Use case/adapter cần bảo đảm lưu entity và phát tin theo yêu cầu, ví dụ transactional outbox. Nếu chỉ thêm `events.push(...)` trong entity, hệ thống chưa bảo đảm message đến được bên nhận.

### 9.6. Chỉ kiểm tra state, không kiểm tra thông tin đi kèm

Đơn `SHIPPED` mà thiếu tracking code, hay đơn `PAID` không có tham chiếu thanh toán, có thể vi phạm invariant. Một state machine hữu ích cần bảo vệ **tổ hợp trạng thái và dữ liệu**, kể cả khi rehydrate từ database.

### 9.7. Cho phép mọi event lặp lại một cách âm thầm

Làm `markPaid` trở thành no-op nếu đơn đã `PAID` có thể che dấu payment reference khác hoặc sự kiện sai. Hãy xác định **idempotency theo ngữ nghĩa**: cùng sự kiện đã xử lý thì trả kết quả nhất quán; sự kiện mâu thuẫn cần xử lý riêng. Quyết định này thường phải được thực thi ở use case/port và kiểm thử concurrency, không chỉ đặt một `if` bỏ qua trong entity.

### 9.8. Nhiều state liên quan nhưng không xác định aggregate boundary

Nếu đơn hàng, thanh toán và vận chuyển nằm ở các hệ thống khác nhau, một entity không thể thay thế transaction xuyên dịch vụ. Hãy xác định cái gì được bảo vệ **trong một aggregate**, phần nào cần eventual consistency, và use case/workflow nào điều phối các sự kiện dài hạn.

## 10. Quy trình thiết kế vòng đời entity từ yêu cầu

Có thể áp dụng theo trình tự:

1. **Chọn entity/aggregate root:** xác định danh tính, vòng đời và dữ liệu cần nhất quán với nhau.
2. **Thu thập yêu cầu bằng động từ:** “tạo”, “xác nhận”, “thanh toán”, “giao”, “hủy”, “hoàn tất”.
3. **Liệt kê trạng thái có ý nghĩa:** chỉ giữ trạng thái ảnh hưởng quyền hoặc hành vi, đặt tên nhất quán.
4. **Vẽ sơ đồ chuyển:** xác định điểm bắt đầu, trạng thái kết thúc và nhánh bị cấm.
5. **Lập bảng chuyển:** trạng thái nguồn, hành vi, guard, trạng thái đích, lỗi và bảo đảm.
6. **Liệt kê invariant:** điều gì phải đúng trong mọi snapshot có thể tồn tại, gồm dữ liệu đi kèm trạng thái.
7. **Thiết kế API hành vi:** không mở setter tự do; kiểm tra trước khi sửa; đặt tên theo ý định nghiệp vụ.
8. **Thiết kế rehydration:** khôi phục từ persistence mà không tái phát tác dụng phụ; kiểm tra snapshot.
9. **Đặt boundary:** use case quyết định quyền và trình tự, port mô tả nhu cầu lưu/đọc, adapter hiện thực giao thức và transaction.
10. **Kiểm thử ma trận:** đường hợp lệ, đường bị cấm, guard biên, trạng thái không đổi khi lỗi, concurrency và idempotency khi cần.

Khi một hành vi cần thêm quy tắc ngoài entity, hãy phân loại lại: điều gì là invariant của đối tượng, điều gì là chính sách của nhiều đối tượng cần domain service, điều gì là quy trình lấy dữ liệu/gọi I/O của use case.

## 11. Bài tập thực hành

### Bài tập A — Hợp đồng mượn sách

Thư viện có trạng thái phiếu mượn `REQUESTED`, `APPROVED`, `BORROWED`, `RETURNED`, `REJECTED`. Nhân viên duyệt yêu cầu; sau khi phát sách, phiếu chuyển thành đang mượn; trả sách chỉ hợp lệ khi đã mượn.

**Yêu cầu:** vẽ sơ đồ, đặt tên phương thức và viết ít nhất ba invariant.

**Gợi ý:** `approve()` từ `REQUESTED` sang `APPROVED`; `reject(reason)` từ `REQUESTED` sang `REJECTED`; `checkOut(copyId)` từ `APPROVED` sang `BORROWED`; `returnCopy(returnedAt)` từ `BORROWED` sang `RETURNED`. Phiếu `BORROWED` phải có `copyId`; phiếu `RETURNED` phải có thời điểm trả hợp lệ. Use case chịu trách nhiệm kiểm tra quyền nhân viên và làm việc với kho sách.

### Bài tập B — Lỗi khi gọi chuyển trạng thái

Đơn đang `SHIPPED` nhận lệnh `cancel()` từ một controller. Controller định sửa trạng thái trực tiếp sang `CANCELED` vì khách có quyền hủy.

**Yêu cầu:** giải thích vì sao cần cả kiểm tra quyền và bất biến trạng thái.

**Gợi ý:** khách có quyền gửi yêu cầu không đồng nghĩa đơn được phép hủy ở mọi trạng thái. Use case kiểm tra quyền truy cập; `Order.cancel()` bảo vệ trạng thái. Nếu đã giao hàng, hệ thống có thể cần use case yêu cầu trả hàng/hoàn tiền riêng, không ghi đè trạng thái.

### Bài tập C — Webhook thanh toán gửi hai lần

Nhà cung cấp thanh toán gửi cùng webhook xác nhận hai lần. Lần đầu chuyển đơn từ `CONFIRMED` sang `PAID`, lần hai gặp `PAID`.

**Yêu cầu:** đề xuất nơi giải quyết việc trùng lặp.

**Gợi ý:** adapter xác minh chữ ký và chuẩn hóa sự kiện; use case/port đối chiếu ID thanh toán đã xử lý và dùng transaction/idempotency phù hợp; entity không tự bỏ qua mọi `markPaid` lặp bất kể payment reference. Integration test xác nhận hai sự kiện cạnh tranh không tạo hai khoản ghi hoặc sự kiện sau xử lý.

### Bài tập D — Trạng thái chờ duyệt và duyệt quá hạn

Khoản vay có trạng thái `PENDING_REVIEW`, `APPROVED`, `REJECTED`, `EXPIRED`. Quy tắc mới yêu cầu duyệt trước một hạn chót.

**Yêu cầu:** quyết định phần nào thuộc entity, use case và clock port.

**Gợi ý:** entity/domain policy có thể bảo vệ “chỉ duyệt khi chưa quá hạn”; use case lấy thời điểm đáng tin cậy từ `Clock` port, xác minh quyền người duyệt và gọi `approve(now)`; clock adapter cung cấp thời gian. Không buộc entity gọi trực tiếp system clock làm unit test phụ thuộc thời điểm hiện tại.

### Bài tập E — Đồng thời giao hàng và hủy đơn

Hai worker cùng đọc đơn ở `CONFIRMED`. Worker A xử lý hủy, worker B xử lý thanh toán rồi tiến tới giao hàng. Cả hai lưu mà không kiểm tra version.

**Yêu cầu:** đề xuất bảo đảm cần có và cách kiểm thử.

**Gợi ý:** application yêu cầu ghi trạng thái có điều kiện, adapter dùng optimistic locking hoặc transaction phù hợp. Hai hành động cạnh tranh không được cùng commit dựa trên cùng trạng thái cũ. Kiểm thử integration cho hai yêu cầu cùng version, sau đó tải lại trạng thái để quyết định quy trình tiếp theo.

## 12. Checklist review thiết kế entity có trạng thái

- [ ] State mô tả vòng đời và hành vi nghiệp vụ, không chỉ là cờ kỹ thuật.
- [ ] Có sơ đồ và bảng chuyển trạng thái với đủ guard và trạng thái kết thúc.
- [ ] Mỗi chuyển trạng thái có phương thức tên theo ý định nghiệp vụ.
- [ ] Entity không cung cấp setter công khai phá vỡ invariant.
- [ ] Hành vi kiểm tra điều kiện trước khi thay đổi; lỗi không để lại state dở dang.
- [ ] Những dữ liệu đi kèm state được kiểm tra đồng thời (thanh toán, tracking, thời hạn...).
- [ ] Snapshot/rehydration không tạo đường tắt thay đổi trạng thái trái chính sách.
- [ ] Use case chịu trách nhiệm quyền, nguồn dữ liệu đáng tin cậy và thứ tự xử lý.
- [ ] Entity/domain không phụ thuộc controller, ORM, framework hoặc SDK bên ngoài.
- [ ] Port ghi dữ liệu diễn đạt yêu cầu concurrency; adapter đáp ứng bằng cơ chế nguyên tử.
- [ ] Trường hợp lặp sự kiện, timeout và retry có ngữ nghĩa được xác định khi nghiệp vụ yêu cầu.
- [ ] Unit test bao phủ đường hợp lệ, đường sai, guard và trạng thái không đổi khi lỗi; integration test bảo vệ concurrency thực.

## Kết luận

Mô hình hóa trạng thái tốt bắt đầu từ **ngôn ngữ của nghiệp vụ**: đối tượng đang ở đâu trong vòng đời, người dùng muốn thực hiện hành động gì, điều kiện nào phải thỏa và sau hành động điều gì phải đúng. Các hành vi như `confirm()`, `markPaid()`, `dispatch()` hoặc `cancel()` làm những quy tắc đó trở nên rõ ràng hơn một setter trạng thái chung.

Trong Clean Architecture, entity sở hữu **bất biến và chuyển trạng thái của chính nó**, use case sở hữu **ngữ cảnh và trình tự hành động**, port/adapter sở hữu **hợp đồng và cơ chế I/O**, còn composition root lắp ghép chúng. Việc phân chia này giúp quy tắc nghiệp vụ được bảo vệ từ mọi kênh gọi, kiểm thử được khi không có framework và thay đổi công nghệ mà không phải viết lại vòng đời của đối tượng.
