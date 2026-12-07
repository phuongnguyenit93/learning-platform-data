# Mô hình hóa quy trình đơn hàng bằng kiểu tổng và chuyển trạng thái

Một đơn hàng không chỉ là một bản ghi có mã số, tổng tiền và một trường trạng thái dạng chuỗi. Nó trải qua các **giai đoạn có quy tắc**: vừa tạo, đã đặt, đã ghi nhận thanh toán, đã giao cho đơn vị vận chuyển, đã giao thành công hoặc đã hủy. Ở mỗi giai đoạn, những hành động hợp lệ, dữ liệu bắt buộc và tác dụng phụ cần thực hiện **khác nhau**.

Nếu lưu tất cả vào một object với nhiều boolean như **isPaid, isShipped, isCancelled**, hệ thống có thể vô tình tạo trạng thái “đã giao hàng nhưng chưa đặt hàng”, “đã hủy nhưng vẫn giao hàng” hoặc “đã thanh toán nhưng không có mã giao dịch”. Những tổ hợp đó rất khó ngăn chặn bằng vài câu lệnh if rải rác.

Bài thực hành này mô hình hóa quy trình bằng **kiểu tổng** (*sum type, tagged union*) và một **hàm chuyển trạng thái thuần túy** (*pure state transition*). Kiểu tổng giúp liệt kê rõ các khả năng của trạng thái; hàm chuyển trạng thái tập trung kiểm tra điều kiện và trả về **trạng thái mới** hoặc **lỗi có kiểu**, thay vì sửa object cũ và lén gọi database hay cổng thanh toán.

Đây là phần thực hành trong chương **Thực hành** của module **FUNCTIONAL_PROGRAMMING**: áp dụng **pure function, bất biến, hàm bậc cao, hợp thành, mô hình hóa dữ liệu và kiểm soát tác dụng phụ** vào một bài toán nghiệp vụ. Ví dụ chính dùng **TypeScript có discriminated union** và **Java 17+ có sealed interface/record**. Một phần cuối giải thích cách áp dụng tư duy tương tự trong Java 8, với những đánh đổi về khả năng kiểm tra tính đầy đủ.

**Ranh giới ví dụ:** đây là mô hình huấn luyện cho **một đơn hàng, một khoản thanh toán, một lần giao hàng**. Hệ thống sản xuất có thể cần tách đơn, thanh toán nhiều lần, hoàn tiền, giao lại, trả hàng, hoàn tất một phần, giữ hàng và các chính sách phức tạp hơn. Những khả năng ấy không được coi là “tự có” trong mô hình này.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **kiểu tổng (sum type)** với **kiểu tích (product type)** và lý giải vì sao kết hợp chúng giúp biểu diễn trạng thái hợp lệ.
2. Liệt kê trạng thái và thiết kế **bảng chuyển trạng thái** cho một quy trình đơn hàng.
3. Tách **Command**, **State**, **Domain Event** và **Transition Result** thành những kiểu có trách nhiệm rõ.
4. Cài đặt một **reducer** nhận trạng thái hiện tại, lệnh và dữ liệu bối cảnh đã chốt, trả trạng thái mới hoặc lỗi mà không I/O.
5. Sử dụng **discriminated union** và **exhaustiveness check** trong TypeScript; sealed interface và record trong Java 17+.
6. Kiểm tra invariant, thời điểm, thứ tự, duplicate và hành động không hợp lệ mà không đợi network hoặc thay đổi đồng hồ hệ thống.
7. Tách **functional core / imperative shell**: core quyết định; shell xác thực nguồn event, ghi dữ liệu, xử lý concurrency, gateway thanh toán và outbox.
8. Phân biệt lỗi chuyển trạng thái nghiệp vụ với lỗi mạng, timeout và transaction conflict.
9. Nhận diện giới hạn của type system: kiểu dữ liệu có thể giảm trạng thái không hợp lệ nhưng không thay validation runtime, xác thực và thiết kế giao dịch.
10. Mở rộng state machine có kiểm soát khi xuất hiện hoàn tiền, giao hàng một phần hoặc luồng hủy nhiều bước.

## 1. Đề bài nghiệp vụ và phạm vi chính xác

Giả sử một cửa hàng có quy trình:

~~~text
Khởi tạo đơn
  -> Đặt hàng
  -> Ghi nhận đã thanh toán
  -> Bàn giao vận chuyển
  -> Giao thành công

Hủy được phép trước khi ghi nhận thanh toán:
  Draft  -> Cancelled
  Placed -> Cancelled
~~~

Chúng ta cố ý **không cho hủy trực tiếp** một đơn đã Paid. Nếu phải trả tiền lại sau thanh toán, đó là **một quy trình hoàn tiền riêng** chứ không thể chỉ gán trạng thái Cancelled và coi việc hoàn tiền đã diễn ra.

### 1.1. Những trạng thái cần phân biệt

| Trạng thái | Ý nghĩa nghiệp vụ | Dữ liệu bổ sung bắt buộc |
| --- | --- | --- |
| **Draft** | Đơn đang được chuẩn bị | Các dòng hàng hợp lệ |
| **Placed** | Đã xác nhận đặt hàng | Thời điểm đặt |
| **Paid** | Đã xác thực sự kiện thanh toán | Mã tham chiếu giao dịch, thời điểm thanh toán, dữ liệu Placed trước đó |
| **Shipped** | Đã bàn giao vận chuyển | Mã theo dõi, thời điểm gửi, dữ liệu Paid trước đó |
| **Delivered** | Đã được xác nhận giao thành công | Thời điểm giao, dữ liệu Shipped trước đó |
| **Cancelled** | Đã hủy trước thanh toán | Lý do, thời điểm hủy, trạng thái trước khi hủy |

**Delivered** và **Cancelled** là trạng thái kết thúc trong phiên bản đơn giản này. Điều đó không có nghĩa đơn đã giao ngoài đời không thể hoàn tiền/trả hàng; chỉ có nghĩa bài toán chưa đưa quy trình sau giao hàng vào cùng một state machine.

### 1.2. Các điều kiện kinh doanh được chốt trong bài

- Một đơn có **orderId không rỗng**, ít nhất một dòng hàng, SKU không rỗng, số lượng nguyên dương và đơn giá không âm.
- Mọi giá dùng **đơn vị tiền nhỏ nhất** của một đồng tiền thống nhất. Phép tính dùng số nguyên đủ rộng và phát hiện overflow.
- **Draft → Placed** khi nhận lệnh đặt hàng.
- **Placed → Paid** chỉ sau khi tầng I/O đã xác minh thông báo giao dịch thanh toán và số tiền tương ứng; core không trực tiếp gọi payment gateway.
- **Paid → Shipped** khi có mã tracking đáng tin cậy.
- **Shipped → Delivered** sau khi nhận xác nhận giao hàng hợp lệ.
- **Draft/Placed → Cancelled** khi có lý do hợp lệ.
- Thời gian của bước tiếp theo không được sớm hơn thời gian của bước liền trước.
- Mỗi chuyển trạng thái thành công tăng **version** đúng một đơn vị.
- Lệnh không hợp lệ hoặc sai trạng thái trả về **Rejected**, không sửa Order trước đó.

Quy tắc trên là **giả định có chủ đích**. Khi áp dụng vào nghiệp vụ thật, product owner phải xác nhận; không được coi chúng là luật phổ quát cho mọi thương mại điện tử.

### 1.3. Sơ đồ state machine

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Placed: PlaceOrder
    Draft --> Cancelled: CancelOrder
    Placed --> Paid: RecordPayment
    Placed --> Cancelled: CancelOrder
    Paid --> Shipped: DispatchOrder
    Shipped --> Delivered: ConfirmDelivery
    Delivered --> [*]
    Cancelled --> [*]
~~~

Hãy đọc sơ đồ như **đặc tả trạng thái**, không như một chương trình thực thi. Nó chưa nói dữ liệu nào được kiểm tra, ai ghi database, yêu cầu nào được gửi tới payment gateway hoặc thế nào để chống cập nhật cạnh tranh. Các chi tiết đó sẽ được thể hiện trong những kiểu và hàm tiếp theo.

## 2. Kiểu tổng và kiểu tích: nền tảng để loại bỏ tổ hợp vô nghĩa

### 2.1. Kiểu tích (product type): “có tất cả các trường”

Một bản ghi gồm mã sản phẩm, số lượng và đơn giá:

~~~typescript
type OrderLine = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;
~~~

Một OrderLine có cả **sku AND quantity AND unitPriceMinor**. Nếu mỗi trường có lần lượt a, b, c khả năng hợp lệ, số tổ hợp lý thuyết của kiểu tích xấp xỉ **a × b × c** (khi xét miền hữu hạn và độc lập).

Điểm quan trọng: product type làm rõ dữ liệu **đồng thời phải hiện diện**; nhưng vẫn phải kiểm tra điều kiện động như quantity > 0 và integer trong miền an toàn.

### 2.2. Kiểu tổng (sum type): “chỉ một trong các biến thể”

~~~typescript
type Stage =
  | Readonly<{ kind: "Draft" }>
  | Readonly<{
      kind: "Placed";
      placedAt: string;
    }>
  | Readonly<{
      kind: "Paid";
      placedAt: string;
      paidAt: string;
      paymentRef: string;
    }>;
~~~

Một Stage có **Draft OR Placed OR Paid**. Dấu **kind** là *discriminant/tag* giúp compiler và người đọc biết biến thể nào đang được xử lý.

Nếu các biến thể chứa lần lượt a, b, c giá trị hợp lệ, số trường hợp của kiểu tổng xấp xỉ **a + b + c**, thay vì nhân chúng như các trường độc lập.

**Kiểu tổng thường gồm các kiểu tích**: mỗi nhánh của Stage có bộ field riêng. Đây là cách kết hợp **OR giữa các trạng thái** với **AND giữa các dữ liệu bắt buộc của một trạng thái**.

### 2.3. Vì sao nhiều boolean nguy hiểm?

~~~typescript
type FragileStatus = {
  isPlaced: boolean;
  isPaid: boolean;
  isShipped: boolean;
  isCancelled: boolean;
};
~~~

Bốn boolean tạo **2^4 = 16** tổ hợp lý thuyết. Nhưng hệ thống chỉ muốn một số ít trạng thái kinh doanh có nghĩa. Những tổ hợp như:

~~~typescript
const impossible: FragileStatus = {
  isPlaced: false,
  isPaid: false,
  isShipped: true,
  isCancelled: true
};
~~~

vẫn có thể được tạo dễ dàng về mặt kiểu. Lúc này mỗi hàm lại phải cố tự kiểm tra “nếu shipped nhưng cancelled thì sao?”. Chuyển thành **một union các biến thể** loại bỏ nhiều tổ hợp vô nghĩa từ cấu trúc dữ liệu.

### 2.4. Trường có điều kiện là dấu hiệu nên xét kiểu tổng

~~~typescript
type FragileOrder = {
  status: string;
  paymentRef?: string;
  trackingId?: string;
  cancellationReason?: string;
};
~~~

Ở đây không có bảo đảm rằng nhánh Paid có paymentRef, hoặc nhánh Shipped có trackingId. Một kiểu tổng có nhánh Paid yêu cầu paymentRef, nhánh Shipped yêu cầu trackingId giúp thu hẹp miền trạng thái.

### 2.5. “Make illegal states unrepresentable” là mục tiêu, không phải phép màu

Một type system có thể cấm tạo nhánh Paid thiếu field paymentRef **trong mã đã được type-check đúng cách**. Nhưng nó không tự kiểm tra:

- Chuỗi paymentRef rỗng hay giả mạo.
- JSON từ mạng có thực sự tuân theo kiểu TypeScript không.
- Thời điểm paidAt có trước placedAt không.
- Một paymentRef đã dùng cho đơn khác chưa.
- Hai request cập nhật cùng version có đè lên nhau không.
- Giao dịch đã được xác nhận bởi nguồn đáng tin cậy chưa.

Vì thế cần **validation runtime**, quy tắc chuyển trạng thái và ranh giới transaction bên cạnh mô hình kiểu dữ liệu.

## 3. Tách State, Command, Event và Result

Một state machine dễ hiểu thường có bốn khái niệm:

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **State** | Hiện tại đơn hàng đang ở đâu? | Placed, Paid |
| **Command** | Ai đó yêu cầu thực hiện điều gì? | RecordPayment, DispatchOrder |
| **Domain Event** | Sau khi chấp nhận, điều gì đã xảy ra? | PaymentRecorded, OrderDispatched |
| **Transition Result** | Lệnh có được chấp nhận? Trạng thái mới là gì? | Applied(next, event) hoặc Rejected(error) |

**Command và Event không giống nhau**. Command có thể bị từ chối; Event dùng để mô tả một sự kiện **đã được xác nhận theo hợp đồng domain**. Không nên phát PaymentRecorded chỉ vì ai đó gửi lệnh “hãy đánh dấu đã trả tiền”.

### 3.1. Chữ ký chuyển trạng thái

~~~text
transition:
  OrderState × Command × Context
    -> Result<TransitionError, (NewOrderState, DomainEvent)>
~~~

Context có thể chứa **thời điểm đã chốt, policy hoặc sự kiện thanh toán đã được xác thực**. Nếu chỉ cần Instant, truyền Instant trực tiếp. Tránh một ApplicationContext khổng lồ có quyền gọi toàn bộ database trong core.

### 3.2. Pure transition nghĩa là gì?

Hàm chuyển trạng thái:

1. **Không sửa** object Order đầu vào.
2. **Không gọi** payment gateway, database, gửi email hoặc lấy clock.
3. Nhận mọi giá trị cần cho quyết định thành **tham số tường minh**.
4. Trả **Applied** với Order mới và dữ liệu Event, hoặc **Rejected** với lý do.
5. Cho cùng đầu vào bất biến, trả kết quả tương đương.

Tạo một **Event object bất biến** không phải là gửi event ra message broker. Phát hành event qua outbox/broker là bước **có tác dụng phụ**, thuộc shell.

### 3.3. Lỗi kinh doanh là dữ liệu

Ví dụ:

~~~text
RecordPayment gửi khi Stage = Draft
  -> Rejected(INVALID_TRANSITION)

DispatchOrder gửi khi Stage = Placed
  -> Rejected(INVALID_TRANSITION)

ConfirmDelivery có timestamp trước shippedAt
  -> Rejected(TIME_ORDER)
~~~

Không phải mọi trường hợp từ chối đều nên ném exception. Một Result type cho phép caller kiểm tra lỗi dự kiến bằng cấu trúc loại trừ rõ ràng; exception còn phù hợp cho lỗi lập trình hoặc invariant bị phá ở ranh giới xây dựng đối tượng.

## 4. Bảng chuyển trạng thái là đặc tả có thể kiểm thử

| Trạng thái hiện tại | Command | Điều kiện bổ sung | Trạng thái mới | Event |
| --- | --- | --- | --- | --- |
| Draft | PlaceOrder | Dữ liệu đơn hợp lệ | Placed | OrderPlaced |
| Draft | CancelOrder | Lý do hợp lệ | Cancelled | OrderCancelled |
| Placed | RecordPayment | Payment đã xác minh, thời gian hợp lệ | Paid | PaymentRecorded |
| Placed | CancelOrder | Chưa ghi nhận thanh toán, thời gian hợp lệ | Cancelled | OrderCancelled |
| Paid | DispatchOrder | Tracking hợp lệ, thời gian hợp lệ | Shipped | OrderDispatched |
| Shipped | ConfirmDelivery | Thời gian hợp lệ | Delivered | OrderDelivered |
| Paid | CancelOrder | Không cho phép trong phạm vi bài | Rejected | Không có |
| Delivered | Bất kỳ Command mới | Terminal trong bài | Rejected | Không có |
| Cancelled | Bất kỳ Command mới | Terminal trong bài | Rejected | Không có |
| Mọi tổ hợp không liệt kê | Command bất kỳ | Không có cạnh hợp lệ | Rejected | Không có |

**Chính bảng trên** là nguồn để lập test: mỗi hàng được chấp nhận cần một test thành công và những trường hợp không có cạnh cần ít nhất một test bị từ chối. Nó cũng chỉ ra một lỗ hổng thường gặp: **nếu nhận một lệnh mới nhưng quên xét trạng thái hiện tại, hệ thống có thể chấp nhận chuyển trạng thái sai**.

### 4.1. Invariant về phiên bản

Với mỗi chuyển trạng thái **thành công**, version của Order mới bằng **version cũ + 1**. Với kết quả Rejected, version và toàn bộ Order cũ **giữ nguyên**.

Version là dữ liệu domain/persistence hữu ích để chống *lost update*, nhưng bản thân phép cộng version trong bộ nhớ **không có khóa concurrency**. Shell phải dùng **optimistic compare-and-swap** hoặc transaction tương đương để tránh hai request cùng ghi dựa trên một bản cũ.

### 4.2. Invariant về thời gian

Giả sử đặt lúc t1, thanh toán lúc t2, gửi hàng lúc t3, giao lúc t4:

\[
t_1 \le t_2 \le t_3 \le t_4
\]

Một pure reducer chỉ cần so sánh các Instant đã truyền; nó không phải hỏi lại đồng hồ khi xử lý mỗi nhánh. Tuy nhiên, hệ thống phải định nghĩa **thời điểm sự kiện có đáng tin cậy hay không**: timestamp từ client không mặc định là mốc xác thực cho thanh toán hoặc giao nhận.

### 4.3. Dữ liệu của các giai đoạn trước

Trong ví dụ, trạng thái Paid sẽ **giữ thông tin Placed**, Shipped giữ thông tin Paid, Delivered giữ Shipped. Đây là cách biểu diễn lịch sử tối thiểu bằng các object bất biến lồng nhau để tránh mất mã thanh toán khi đơn chuyển sang Shipped.

Ở hệ thống thật, có thể tách **current state** khỏi **event log/audit history** để tối ưu dung lượng và truy vấn. Giữ history lồng nhau không phải một yêu cầu bắt buộc của kiểu tổng.

## 5. TypeScript: thiết kế discriminated union cho Order

TypeScript biểu diễn kiểu tổng bằng **union** của các kiểu có một trường literal chung, chẳng hạn kind. Compiler dùng giá trị kind để **thu hẹp kiểu** (*narrowing*), từ đó cho phép truy cập chính xác dữ liệu có ở nhánh tương ứng.

### 5.1. Mô hình Stage theo dữ liệu bắt buộc

~~~typescript
type Draft = Readonly<{ kind: "Draft" }>;

type Placed = Readonly<{
  kind: "Placed";
  placedAtMs: number;
}>;

type Paid = Readonly<{
  kind: "Paid";
  placed: Placed;
  paidAtMs: number;
  paymentRef: string;
}>;

type Shipped = Readonly<{
  kind: "Shipped";
  paid: Paid;
  shippedAtMs: number;
  trackingCode: string;
}>;

type Delivered = Readonly<{
  kind: "Delivered";
  shipped: Shipped;
  deliveredAtMs: number;
}>;

type Cancelled = Readonly<{
  kind: "Cancelled";
  from: Draft | Placed;
  reason: string;
  cancelledAtMs: number;
}>;

type Stage =
  | Draft | Placed | Paid
  | Shipped | Delivered | Cancelled;
~~~

Trong thiết kế này, **Shipped luôn mang theo một Paid**, Paid luôn mang theo Placed. Không thể tạo một giá trị Shipped hợp lệ về kiểu mà thiếu thông tin giao dịch, miễn là không cố tình vượt type checker bằng any/type assertion không an toàn.

### 5.2. Lệnh và sự kiện cũng là kiểu tổng

~~~typescript
type Command =
  | Readonly<{ kind: "PlaceOrder" }>
  | Readonly<{
      kind: "RecordPayment"; paymentRef: string;
    }>
  | Readonly<{
      kind: "DispatchOrder"; trackingCode: string;
    }>
  | Readonly<{ kind: "ConfirmDelivery" }>
  | Readonly<{ kind: "CancelOrder"; reason: string }>;

type EventKind =
  | "OrderPlaced"
  | "PaymentRecorded"
  | "OrderDispatched"
  | "OrderDelivered"
  | "OrderCancelled";

type DomainEvent = Readonly<{
  kind: EventKind;
  orderId: string;
  version: number;
  occurredAtMs: number;
}>;
~~~

Trong ví dụ này, event tối giản mang **loại sự kiện, order ID, version, timestamp**. Ở hệ thống thực, event có thể cần **payment reference, tracking code hoặc payload domain**, và phải được version hóa schema. Nguồn tin cậy xác nhận thanh toán không được suy ra chỉ từ một chuỗi kind.

### 5.3. Kiểu kết quả thành công/thất bại

~~~typescript
type TransitionError = Readonly<{
  code:
    | "INVALID_TRANSITION"
    | "INVALID_INPUT"
    | "TIME_ORDER"
    | "VERSION_OVERFLOW";
  message: string;
}>;

type TransitionResult =
  | Readonly<{
      ok: true;
      next: Order;
      event: DomainEvent;
    }>
  | Readonly<{
      ok: false;
      error: TransitionError;
    }>;
~~~

Khi kết quả có **ok: false**, field next và event **không tồn tại**. Code bên gọi phải xử lý nhánh lỗi thay vì vô tình sử dụng Order mới không hợp lệ.

### 5.4. Order là một kiểu tích chứa Stage kiểu tổng

~~~typescript
type Line = Readonly<{
  sku: string;
  quantity: number;
  unitPriceMinor: number;
}>;

type Order = Readonly<{
  id: string;
  lines: ReadonlyArray<Line>;
  totalMinor: number;
  stage: Stage;
  version: number;
}>;
~~~

**Order** có đủ dữ liệu chung cho mọi đơn; **Stage** quyết định dữ liệu nào có mặt ở từng giai đoạn. Không tạo các field paymentRef, trackingCode, cancellationReason ở cấp Order rồi để chúng luôn optional.

### 5.5. Tạo đơn hợp lệ ngay từ ranh giới

~~~typescript
function createDraft(
  id: string,
  source: ReadonlyArray<Line>
): Order {
  if (!id.trim() || source.length === 0) {
    throw new Error("Thiếu ID hoặc dòng hàng");
  }
  let total = 0;
  const lines = source.map(line => {
    if (!line.sku.trim() ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0 ||
        !Number.isSafeInteger(line.unitPriceMinor) ||
        line.unitPriceMinor < 0) {
      throw new Error("Dòng hàng không hợp lệ");
    }
    const amount = line.quantity * line.unitPriceMinor;
    total += amount;
    if (!Number.isSafeInteger(amount) ||
        !Number.isSafeInteger(total)) {
      throw new Error("Giá trị vượt miền số an toàn");
    }
    return Object.freeze({ ...line });
  });
  return Object.freeze({
    id,
    lines: Object.freeze(lines),
    totalMinor: total,
    version: 0,
    stage: Object.freeze({ kind: "Draft" } as const)
  });
}
~~~

Ở đây TypeScript number chỉ biểu diễn **số nguyên chính xác tới Number.MAX_SAFE_INTEGER**. Nếu ứng dụng xử lý các giá trị lớn hơn hoặc yêu cầu tiền tệ nhiều đơn vị, cần một kiểu Money phù hợp (ví dụ bigint trong một miền sử dụng tương thích) và chính sách số học khác.

Hàm createDraft dùng **mutable accumulator cục bộ** để tính tổng, nhưng không thay đổi source và chỉ trả một object mới. Đó là một implementation có thể **thuần túy quan sát được** với đầu vào đã được sở hữu ổn định. Object.freeze bảo vệ cấu trúc do hàm tự dựng ở runtime; nó không biến mọi object lồng nhau tùy ý thành bất biến sâu.

## 6. TypeScript: cài đặt hàm chuyển trạng thái thuần túy

Đoạn dưới **tiếp tục các khai báo kiểu tại mục 5**, đặt trong cùng module TypeScript. Hàm chỉ nhận **Order, Command và thời điểm đã chốt atMs**. Mọi nhánh thành công trả về **một Order mới** và event mô tả kết quả; mọi nhánh không hợp lệ trả về Rejected mà không sửa input.

### 6.1. Helpers tạo Result

~~~typescript
function reject(
  code: TransitionError["code"],
  message: string
): TransitionResult {
  return {
    ok: false,
    error: Object.freeze({ code, message })
  };
}

function apply(
  order: Order,
  stage: Stage,
  eventKind: EventKind,
  atMs: number
): TransitionResult {
  const nextVersion = order.version + 1;
  if (!Number.isSafeInteger(nextVersion)) {
    return reject("VERSION_OVERFLOW", "Version quá lớn");
  }
  const next = Object.freeze({
    ...order,
    stage: Object.freeze(stage),
    version: nextVersion
  });
  const event = Object.freeze({
    kind: eventKind,
    orderId: order.id,
    version: nextVersion,
    occurredAtMs: atMs
  });
  return { ok: true, next, event };
}
~~~

Helper apply không phát message ra ngoài tiến trình. Nó chỉ **tạo dữ liệu**. Version thay đổi trong một object mới; Order cũ vẫn giữ giá trị ban đầu.

### 6.2. Pure reducer đầy đủ

~~~typescript
function transition(
  order: Order,
  command: Command,
  atMs: number
): TransitionResult {
  if (!Number.isSafeInteger(atMs) || atMs < 0) {
    return reject("INVALID_INPUT", "Timestamp không hợp lệ");
  }

  const stage = order.stage;
  if (stage.kind === "Draft" &&
      command.kind === "PlaceOrder") {
    const next: Placed = {
      kind: "Placed",
      placedAtMs: atMs
    };
    return apply(order, next, "OrderPlaced", atMs);
  }

  if (stage.kind === "Placed" &&
      command.kind === "RecordPayment") {
    if (!command.paymentRef.trim()) {
      return reject("INVALID_INPUT", "Thiếu paymentRef");
    }
    if (atMs < stage.placedAtMs) {
      return reject("TIME_ORDER", "Thanh toán trước đặt hàng");
    }
    const next: Paid = {
      kind: "Paid",
      placed: stage,
      paidAtMs: atMs,
      paymentRef: command.paymentRef
    };
    return apply(order, next, "PaymentRecorded", atMs);
  }

  if (stage.kind === "Paid" &&
      command.kind === "DispatchOrder") {
    if (!command.trackingCode.trim()) {
      return reject("INVALID_INPUT", "Thiếu trackingCode");
    }
    if (atMs < stage.paidAtMs) {
      return reject("TIME_ORDER", "Gửi hàng trước thanh toán");
    }
    const next: Shipped = {
      kind: "Shipped",
      paid: stage,
      shippedAtMs: atMs,
      trackingCode: command.trackingCode
    };
    return apply(order, next, "OrderDispatched", atMs);
  }

  if (stage.kind === "Shipped" &&
      command.kind === "ConfirmDelivery") {
    if (atMs < stage.shippedAtMs) {
      return reject("TIME_ORDER", "Giao trước khi gửi");
    }
    const next: Delivered = {
      kind: "Delivered",
      shipped: stage,
      deliveredAtMs: atMs
    };
    return apply(order, next, "OrderDelivered", atMs);
  }

  if ((stage.kind === "Draft" ||
       stage.kind === "Placed") &&
      command.kind === "CancelOrder") {
    if (!command.reason.trim()) {
      return reject("INVALID_INPUT", "Lý do hủy rỗng");
    }
    if (stage.kind === "Placed" &&
        atMs < stage.placedAtMs) {
      return reject("TIME_ORDER", "Hủy trước khi đặt");
    }
    const next: Cancelled = {
      kind: "Cancelled",
      from: stage,
      reason: command.reason,
      cancelledAtMs: atMs
    };
    return apply(order, next, "OrderCancelled", atMs);
  }

  return reject(
    "INVALID_TRANSITION",
    stage.kind + " không nhận " + command.kind
  );
}
~~~

**Lưu ý về trust boundary:** reducer không tự xác minh paymentRef hay trackingCode với hệ thống bên ngoài. Tầng ứng dụng chỉ được gọi các nhánh **RecordPayment/DispatchOrder** sau khi đã kiểm chứng nguồn thông báo tương ứng. Nếu chuyển lệnh thẳng từ client không đáng tin đến reducer, kiểu tổng **không chống được việc giả mạo thanh toán**.

### 6.3. Thử một luồng thành công

~~~typescript
let order = createDraft("O-42", [
  { sku: "BOOK", quantity: 2, unitPriceMinor: 1500 }
]);

const placed = transition(
  order, { kind: "PlaceOrder" }, 1000
);
if (!placed.ok) throw new Error(placed.error.message);
order = placed.next;

const paid = transition(
  order,
  { kind: "RecordPayment", paymentRef: "PAY-1" },
  2000
);
if (!paid.ok) throw new Error(paid.error.message);
order = paid.next;

const shipped = transition(
  order,
  { kind: "DispatchOrder", trackingCode: "TRK-9" },
  3000
);
if (!shipped.ok) throw new Error(shipped.error.message);
order = shipped.next;

const delivered = transition(
  order, { kind: "ConfirmDelivery" }, 4000
);
if (!delivered.ok) throw new Error(delivered.error.message);

console.log(delivered.next.stage.kind); // Delivered
console.log(delivered.next.version);    // 4
console.log(order.stage.kind);          // Shipped (bản cũ)
~~~

Ở mỗi bước, **biến cục bộ order được gán lại** để trỏ đến một Order mới. Điều này **không sửa những Order trước đó**; bất biến liên quan tới object và dữ liệu có thể quan sát, không phải cấm gán lại biến cục bộ trong code điều phối.

### 6.4. Thử các hành động bị từ chối

~~~typescript
const fresh = createDraft("O-43", [
  { sku: "PEN", quantity: 1, unitPriceMinor: 200 }
]);

const invalid = transition(
  fresh,
  { kind: "DispatchOrder", trackingCode: "T-1" },
  1234
);
console.log(invalid.ok);     // false
console.log(fresh.version);  // 0
console.log(fresh.stage.kind); // Draft
~~~

Không cần rollback trong core vì hàm **không thay đổi trạng thái ban đầu**. Ở shell, nếu một hành động I/O đã xảy ra trước khi chuyển trạng thái bị từ chối, hệ thống vẫn phải có chính sách rollback/compensation riêng.

### 6.5. Exhaustiveness check khi thêm trạng thái

~~~typescript
function assertNever(x: never): never {
  throw new Error("Unhandled variant: " + String(x));
}

function stageLabel(stage: Stage): string {
  switch (stage.kind) {
    case "Draft":     return "Nháp";
    case "Placed":    return "Đã đặt";
    case "Paid":      return "Đã thanh toán";
    case "Shipped":   return "Đang vận chuyển";
    case "Delivered": return "Đã giao";
    case "Cancelled": return "Đã hủy";
    default:          return assertNever(stage);
  }
}
~~~

Nếu bổ sung một nhánh **RefundPending** vào Stage nhưng quên case trong stageLabel, TypeScript ở cấu hình kiểm tra kiểu đúng sẽ phát hiện giá trị không còn là never tại nhánh default. Đây là **kiểm tra tính đầy đủ khi xử lý union**, khác với validation cho dữ liệu JSON không đáng tin từ network.

### 6.6. Hai hạn chế TypeScript cần nói rõ

1. Readonly là chủ yếu một ràng buộc **compile-time**. Ví dụ bổ sung Object.freeze cho object do chúng ta tạo; vẫn phải hiểu **bất biến sâu** và ownership của dữ liệu ở runtime.
2. TypeScript có **structural typing**; dùng any, type assertion sai hoặc JSON.parse không validate có thể tạo object được tuyên bố là Paid nhưng thiếu paymentRef. Ở biên API, cần **decoder/validator runtime** trước khi chuyển dữ liệu vào domain.

## 7. Hướng dẫn tự triển khai từ TypeScript

Nếu làm lại bài không nhìn code, hãy theo thứ tự:

1. Viết **Stage** union, bảo đảm những trường bắt buộc chỉ nằm trong nhánh phù hợp.
2. Viết **Command** union theo ý định hành động.
3. Viết **DomainEvent** tách khỏi Command.
4. Viết **TransitionResult** với Applied/Rejected tường minh.
5. Viết createDraft để bảo vệ invariant của đơn hàng ngay từ đầu.
6. Viết transition theo **bảng chuyển trạng thái** đã chốt, không tự đọc Date.now hoặc Math.random.
7. Kiểm thử chuỗi thành công và từng nhánh bị từ chối.
8. Thêm test bất biến: đơn cũ không đổi, version tăng đúng, timestamp không đi lùi.
9. Sau đó mới viết shell lưu database, gọi payment gateway và phát event.

Thứ tự này làm rõ ranh giới giữa **đặc tả domain**, **cài đặt pure reducer** và **hạ tầng I/O**; tránh xây controller/broker trước rồi để quy tắc trạng thái bị rải rác khắp các handler.

## 8. Java 17+: kiểu tổng với sealed interface và record

Java không có cú pháp union như TypeScript, nhưng từ **Java 17** có thể dùng **sealed interface** để giới hạn các implementation được phép. **record** biểu diễn gọn một kiểu tích với các thành phần dữ liệu và equality theo giá trị. Sự kết hợp này rất phù hợp cho state machine có tập biến thể hữu hạn.

### 8.1. Ví dụ đơn giản nhất

~~~java
sealed interface Stage permits Draft, Placed, Paid { }

record Draft() implements Stage { }
record Placed(java.time.Instant at) implements Stage { }
record Paid(
    Placed previous,
    java.time.Instant at,
    String paymentRef
) implements Stage { }
~~~

Đoạn trên cần đặt các kiểu trong một bố cục file/phạm vi Java hợp lệ. Java compiler biết các nhánh được phép của Stage nhờ **permits**, nhưng để ngăn chuỗi rỗng hoặc paidAt trước placedAt vẫn cần kiểm tra trong constructor hoặc domain transition.

**Lưu ý phiên bản:** record được chuẩn hóa từ Java 16; sealed types được chuẩn hóa từ **Java 17**. Không dùng cú pháp pattern-matching switch preview của các phiên bản trung gian trong chương trình dưới đây; chỉ dùng **instanceof pattern matching** đã có trong Java 17.

### 8.2. Chương trình Java hoàn chỉnh

Lưu nội dung trong một file **OrderWorkflowDemo.java** rồi dùng **JDK 17+** để biên dịch/chạy. Chương trình minh họa **một state machine chạy trong bộ nhớ**; không gửi thanh toán, không ghi database và không phát event ra network.

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class OrderWorkflowDemo {

    // Product type: mỗi dòng cần đủ SKU, quantity và price.
    record Line(String sku, int quantity, long unitPriceMinor) {
        Line {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("SKU rỗng");
            }
            if (quantity <= 0 || unitPriceMinor < 0) {
                throw new IllegalArgumentException(
                    "Quantity/price không hợp lệ"
                );
            }
        }
    }

    record OrderData(String id, List<Line> lines) {
        OrderData {
            if (id == null || id.isBlank()) {
                throw new IllegalArgumentException("ID rỗng");
            }
            lines = List.copyOf(lines); // Snapshot, không null.
            if (lines.isEmpty()) {
                throw new IllegalArgumentException("Đơn rỗng");
            }
            total(lines); // Xác minh không overflow khi tạo.
        }

        static long total(List<Line> values) {
            long sum = 0L;
            for (Line line : values) {
                long amount = Math.multiplyExact(
                    line.quantity(), line.unitPriceMinor()
                );
                sum = Math.addExact(sum, amount);
            }
            return sum;
        }

        long totalMinor() {
            return total(lines);
        }
    }

    // Sum type: chỉ những biến thể sau được làm Stage.
    sealed interface Stage permits
        Draft, Placed, Paid, Shipped, Delivered, Cancelled { }

    record Draft() implements Stage { }

    record Placed(Instant at) implements Stage {
        Placed { Objects.requireNonNull(at); }
    }

    record Paid(
        Placed placed,
        Instant paidAt,
        String paymentRef
    ) implements Stage {
        Paid {
            Objects.requireNonNull(placed);
            Objects.requireNonNull(paidAt);
            requireText(paymentRef, "paymentRef");
            if (paidAt.isBefore(placed.at())) {
                throw new IllegalArgumentException(
                    "Thanh toán trước đặt hàng"
                );
            }
        }
    }

    record Shipped(
        Paid paid,
        Instant shippedAt,
        String trackingCode
    ) implements Stage {
        Shipped {
            Objects.requireNonNull(paid);
            Objects.requireNonNull(shippedAt);
            requireText(trackingCode, "trackingCode");
            if (shippedAt.isBefore(paid.paidAt())) {
                throw new IllegalArgumentException(
                    "Gửi trước thanh toán"
                );
            }
        }
    }

    record Delivered(
        Shipped shipped,
        Instant deliveredAt
    ) implements Stage {
        Delivered {
            Objects.requireNonNull(shipped);
            Objects.requireNonNull(deliveredAt);
            if (deliveredAt.isBefore(shipped.shippedAt())) {
                throw new IllegalArgumentException(
                    "Giao trước khi gửi"
                );
            }
        }
    }

    record Cancelled(
        Stage from,
        Instant cancelledAt,
        String reason
    ) implements Stage {
        Cancelled {
            Objects.requireNonNull(from);
            Objects.requireNonNull(cancelledAt);
            requireText(reason, "reason");
            if (!(from instanceof Draft ||
                  from instanceof Placed)) {
                throw new IllegalArgumentException(
                    "Chỉ hủy Draft hoặc Placed"
                );
            }
            if (from instanceof Placed placed &&
                cancelledAt.isBefore(placed.at())) {
                throw new IllegalArgumentException(
                    "Hủy trước khi đặt"
                );
            }
        }
    }

    // Dữ liệu đơn + state + version, đều là giá trị.
    record Order(OrderData data, Stage stage, long version) {
        Order {
            Objects.requireNonNull(data);
            Objects.requireNonNull(stage);
            if (version < 0) {
                throw new IllegalArgumentException("Version âm");
            }
        }

        static Order createDraft(OrderData data) {
            return new Order(data, new Draft(), 0L);
        }
    }

    // Các ý định hành động tạo thành Command sum type.
    sealed interface Command permits
        PlaceOrder, RecordPayment, DispatchOrder,
        ConfirmDelivery, CancelOrder { }

    record PlaceOrder() implements Command { }
    record RecordPayment(String reference) implements Command { }
    record DispatchOrder(String trackingCode) implements Command { }
    record ConfirmDelivery() implements Command { }
    record CancelOrder(String reason) implements Command { }

    // Những sự kiện đã được chấp nhận, chưa phát ra broker.
    sealed interface Event permits
        OrderPlaced, PaymentRecorded, OrderDispatched,
        OrderDelivered, OrderCancelled { }

    record OrderPlaced(
        String orderId, long version, Instant at
    ) implements Event { }

    record PaymentRecorded(
        String orderId, long version, Instant at,
        String paymentRef
    ) implements Event { }

    record OrderDispatched(
        String orderId, long version, Instant at,
        String trackingCode
    ) implements Event { }

    record OrderDelivered(
        String orderId, long version, Instant at
    ) implements Event { }

    record OrderCancelled(
        String orderId, long version, Instant at,
        String reason
    ) implements Event { }

    // Result sum type: thành công hoặc từ chối.
    sealed interface Outcome permits Applied, Rejected { }

    record Applied(Order next, Event event)
        implements Outcome { }

    record Rejected(String code, String message)
        implements Outcome { }

    static String requireText(String text, String field) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException(field + " rỗng");
        }
        return text;
    }

    // Pure core: không Date.now, không I/O, không mutate.
    static Outcome transition(
        Order current,
        Command command,
        Instant at
    ) {
        Objects.requireNonNull(current);
        Objects.requireNonNull(command);
        Objects.requireNonNull(at);

        if (current.version() == Long.MAX_VALUE) {
            return new Rejected(
                "VERSION_OVERFLOW", "Version đã đạt giới hạn"
            );
        }
        long version = current.version() + 1L;
        String id = current.data().id();
        Stage stage = current.stage();

        if (stage instanceof Draft &&
            command instanceof PlaceOrder) {
            Stage nextStage = new Placed(at);
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderPlaced(id, version, at)
            );
        }

        if (stage instanceof Placed placed &&
            command instanceof RecordPayment payment) {
            if (payment.reference() == null ||
                payment.reference().isBlank()) {
                return new Rejected(
                    "INVALID_INPUT", "Payment reference rỗng"
                );
            }
            if (at.isBefore(placed.at())) {
                return new Rejected(
                    "TIME_ORDER", "Thanh toán trước đặt hàng"
                );
            }
            Stage nextStage = new Paid(
                placed, at, payment.reference()
            );
            return new Applied(
                new Order(current.data(), nextStage, version),
                new PaymentRecorded(
                    id, version, at, payment.reference()
                )
            );
        }

        if (stage instanceof Paid paid &&
            command instanceof DispatchOrder dispatch) {
            if (dispatch.trackingCode() == null ||
                dispatch.trackingCode().isBlank()) {
                return new Rejected(
                    "INVALID_INPUT", "Tracking code rỗng"
                );
            }
            if (at.isBefore(paid.paidAt())) {
                return new Rejected(
                    "TIME_ORDER", "Gửi trước thanh toán"
                );
            }
            Stage nextStage = new Shipped(
                paid, at, dispatch.trackingCode()
            );
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderDispatched(
                    id, version, at, dispatch.trackingCode()
                )
            );
        }

        if (stage instanceof Shipped shipped &&
            command instanceof ConfirmDelivery) {
            if (at.isBefore(shipped.shippedAt())) {
                return new Rejected(
                    "TIME_ORDER", "Giao trước khi gửi"
                );
            }
            Stage nextStage = new Delivered(shipped, at);
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderDelivered(id, version, at)
            );
        }

        if ((stage instanceof Draft ||
             stage instanceof Placed) &&
            command instanceof CancelOrder cancel) {
            if (cancel.reason() == null ||
                cancel.reason().isBlank()) {
                return new Rejected(
                    "INVALID_INPUT", "Lý do hủy rỗng"
                );
            }
            if (stage instanceof Placed placed &&
                at.isBefore(placed.at())) {
                return new Rejected(
                    "TIME_ORDER", "Hủy trước khi đặt"
                );
            }
            Stage nextStage =
                new Cancelled(stage, at, cancel.reason());
            return new Applied(
                new Order(current.data(), nextStage, version),
                new OrderCancelled(
                    id, version, at, cancel.reason()
                )
            );
        }

        return new Rejected(
            "INVALID_TRANSITION",
            stage.getClass().getSimpleName() +
                " không nhận " +
                command.getClass().getSimpleName()
        );
    }

    // Helper cho demo, không gọi tới hệ thống bên ngoài.
    static Order nextOrThrow(Outcome outcome) {
        if (outcome instanceof Applied applied) {
            return applied.next();
        }
        Rejected error = (Rejected) outcome;
        throw new AssertionError(
            error.code() + ": " + error.message()
        );
    }

    public static void main(String[] args) {
        OrderData data = new OrderData(
            "ORD-42",
            List.of(new Line("BOOK", 2, 1500L))
        );
        Order draft = Order.createDraft(data);
        Instant t1 = Instant.parse("2026-12-07T08:00:00Z");
        Instant t2 = Instant.parse("2026-12-07T09:00:00Z");
        Instant t3 = Instant.parse("2026-12-07T10:00:00Z");
        Instant t4 = Instant.parse("2026-12-07T11:00:00Z");

        // Không thể gửi hàng khi đơn còn Draft.
        Outcome invalid = transition(
            draft, new DispatchOrder("TRK-0"), t1
        );
        if (!(invalid instanceof Rejected) ||
            draft.version() != 0L) {
            throw new AssertionError("Sai phép từ chối");
        }

        Order placed = nextOrThrow(
            transition(draft, new PlaceOrder(), t1)
        );
        Order paid = nextOrThrow(
            transition(
                placed, new RecordPayment("PAY-1"), t2
            )
        );
        Order shipped = nextOrThrow(
            transition(
                paid, new DispatchOrder("TRK-1"), t3
            )
        );
        Order delivered = nextOrThrow(
            transition(shipped, new ConfirmDelivery(), t4)
        );

        if (!(delivered.stage() instanceof Delivered) ||
            delivered.version() != 4L ||
            draft.version() != 0L ||
            data.totalMinor() != 3000L) {
            throw new AssertionError("Luồng thành công sai");
        }

        Outcome terminal = transition(
            delivered, new CancelOrder("Đổi ý"), t4
        );
        if (!(terminal instanceof Rejected)) {
            throw new AssertionError("Đã giao không thể hủy");
        }

        Order cancelled = nextOrThrow(
            transition(
                draft, new CancelOrder("Không cần"), t1
            )
        );
        if (!(cancelled.stage() instanceof Cancelled) ||
            cancelled.version() != 1L) {
            throw new AssertionError("Hủy Draft sai");
        }

        System.out.println("PASS: state transitions");
        System.out.println(delivered.stage());
    }
}
~~~

### 8.3. Vì sao kiểu tổng ở Java hữu ích?

- Stage là **sealed interface**, vì vậy Java biết chính xác các subtype được phép trong cùng phạm vi sealed.
- Mỗi subtype có các thành phần bắt buộc: **Paid luôn chứa Placed**, Shipped chứa Paid, Delivered chứa Shipped.
- Record mang **dữ liệu**, constructor có thể bảo vệ invariant và Java sinh equals/hashCode theo các component.
- Command và Event là **hai họ kiểu tổng khác nhau**, tránh lẫn ý định với sự kiện đã xác nhận.
- Outcome dùng **Applied/Rejected** thay vì một Order có thể null hoặc cờ isValid mơ hồ.
- Phép chuyển trạng thái nhận Instant **làm tham số**, không tự lấy đồng hồ.
- Các cấu trúc trả về là **giá trị mới**; Order cũ không bị thay đổi.

### 8.4. Những giới hạn của ví dụ Java

1. Record bảo đảm các trường final theo cấu trúc, nhưng **không tự bảo đảm bất biến sâu**. Trong ví dụ, List.copyOf tạo snapshot và Line cũng là record bất biến.
2. Constructor của Order cho phép tạo một object có Stage và version không nhất quán nếu các caller trong phạm vi truy cập cố tình bỏ qua factory/transition. Trong ứng dụng thật, hạn chế constructor, sử dụng factory/decoder được kiểm soát và kiểm tra invariant khi đọc persistence.
3. Thời gian được kiểm tra ở bước liền trước; điều này không chứng minh timestamp là dữ liệu **đáng tin cậy** từ bên ngoài.
4. Kết quả Rejected chỉ mô tả **lỗi nghiệp vụ dự kiến**. Lỗi dữ liệu constructor, null hoặc overflow khi tạo object có thể ném exception; lớp biên cần chuyển đổi lỗi theo API.
5. Việc dùng **Long cho minor units** thích hợp cho một loại tiền và giới hạn đã định. Domain nhiều currency, tỷ lệ chuyển đổi hoặc rounding phức tạp cần mô hình Money riêng.
6. Các record Event chỉ được **tạo**, chưa lưu bền hoặc phát. Transaction và outbox vẫn thuộc shell.

### 8.5. Java 8 có làm được không?

Có, nhưng không có sealed interface/record chuẩn. Có thể dùng:

- Interface Stage và các **final class** riêng cho Draft, Placed, Paid...
- Constructor private hoặc package-private cùng **factory methods**.
- Một **visitor** với phương thức cho từng subtype để hỗ trợ xử lý đủ các nhánh.
- Một kiểu Result tùy chỉnh (Success/Failure) hoặc thư viện phù hợp.

Khác biệt quan trọng: compiler Java 8 **không biết toàn bộ tập implementation** của một interface mở, nên kiểm tra exhaustiveness khó hơn. Dù dùng Java 8, nguyên tắc **mô hình trạng thái hợp lệ, bất biến và pure transition** không thay đổi.

## 9. Functional core và imperative shell trong quy trình đơn hàng

**State machine trong bộ nhớ không phải là toàn bộ quy trình thanh toán hoặc vận chuyển.** Core tính toán xem một thay đổi có hợp lệ không, còn shell chịu trách nhiệm **đọc/ghi dữ liệu, xác thực nguồn sự kiện, xử lý lỗi tài nguyên và tương tác hệ thống ngoài**.

### 9.1. Sơ đồ kiến trúc

~~~mermaid
flowchart TD
    A["HTTP / message / admin action"] --> B["Authentication + validation"]
    B --> C["Application service / shell"]
    C --> D["Repository đọc Order + version"]
    C --> E["Clock / trusted payment or shipment adapter"]
    D --> F["Pure transition(Order, Command, Time)"]
    E --> F
    F --> G{"Outcome"}
    G -->|"Rejected"| H["Trả lỗi nghiệp vụ, không đổi Order"]
    G -->|"Applied"| I["Persist next + outbox với version guard"]
    I --> J["Commit transaction"]
    J --> K["Outbox relay / broker"]
    K --> L["Consumer có idempotency"]
~~~

Điểm quyết định: **core chỉ tạo Event như dữ liệu**; message broker chỉ thấy event sau khi shell hoàn tất những bước cần thiết. Nếu shell phát message trước khi ghi Order, consumer có thể nhận một sự kiện nhưng không tìm thấy dữ liệu tương ứng.

### 9.2. Lệnh từ người dùng và sự kiện bên ngoài có mức độ tin cậy khác nhau

- **PlaceOrder** có thể đến từ một request đã được xác thực; shell cần kiểm tra chủ sở hữu, tồn kho/capacity và policy đặt hàng.
- **RecordPayment** không được tin chỉ vì client gửi chuỗi paymentRef. Shell cần **xác minh chữ ký webhook hoặc truy vấn cổng thanh toán** theo giao thức, số tiền, currency và quan hệ tới orderId.
- **DispatchOrder** cần dữ liệu từ hệ thống kho/vận chuyển đáng tin cậy; một trackingCode từ input tùy ý không chứng minh kiện hàng đã bàn giao.
- **ConfirmDelivery** cần một xác nhận có nguồn tin cậy, không phải một boolean từ trình duyệt.
- **CancelOrder** có thể yêu cầu kiểm tra chủ sở hữu, quyền hủy và việc giữ tồn kho trước khi thực hiện.

Mô hình kiểu chỉ mô tả **đầu vào có cấu trúc hợp lệ**. Nó không thay authentication, authorization và xác thực giao dịch ngoài hệ thống.

### 9.3. Quy trình service minh họa

~~~text
handle(command, orderId, authenticatedActor):
  verifyPermission(authenticatedActor, orderId, command)
  snapshot = repository.load(orderId)        # Có I/O
  trusted = verifyExternalFactIfNeeded(...)  # Có I/O
  now = clock.instant()                       # Đọc đồng hồ một lần

  outcome = transition(snapshot, trusted, now)
  if outcome is Rejected:
      return businessError(outcome.error)

  transaction:
      update Order
        WHERE id = orderId AND version = snapshot.version
      require exactly one row affected
      insert Outbox(event, eventId, orderId, newVersion)
  commit
  return acceptedOutcome
~~~

Đây là **phác thảo kiến trúc**, không phải SQL/Java hoàn chỉnh. Nếu truy vấn cập nhật version không thành công, shell phải coi là **CONFLICT/RETRYABLE_CONFLICT** tùy policy, không mặc định ghi đè trạng thái mới.

### 9.4. Core có thể phát nhiều sự kiện hoặc command effect

Ví dụ sau khi Placed, hệ thống có thể phải **đề nghị giữ tồn kho** hoặc **bắt đầu yêu cầu thanh toán**, nhưng không nên thực hiện mạng ngay trong reducer. Có thể dùng kết quả:

~~~text
Applied {
  nextOrder,
  domainEvents: [OrderPlaced],
  requestedEffects: [ReserveInventory(orderId)]
}
~~~

Shell quyết định thực thi effect, ghi outbox và xử lý failure. **Một command mô tả hành động cần thử** khác với một event khẳng định hành động đã thành công; không được phát **InventoryReserved** trước khi hệ thống kho xác nhận.

### 9.5. Vì sao không ghi database ngay trong transition?

Nếu transition tự gọi repository.save:

- Test từng cạnh phải dựng database/fake repository.
- Một lần retry có thể gây side effect nhiều lần.
- Khó đảm bảo trạng thái cũ giữ nguyên khi ghi lỗi.
- Không thể suy luận transition từ ba giá trị input cụ thể.
- Nguy cơ bị gọi ở môi trường batch/simulation làm phát lệnh thật.

Tách effect không tự giải quyết vấn đề giao dịch, nhưng **làm lộ rõ nơi phải giải quyết**: application service, transaction boundary và adapter.

## 10. Concurrency: hai lệnh hợp lệ riêng lẻ vẫn có thể xung đột

Giả sử hai yêu cầu đọc cùng Order phiên bản 3 ở trạng thái Placed:

~~~text
             Order v3, Placed
                /         \
      Request A            Request B
      RecordPayment        CancelOrder
          |                    |
     Paid v4                 Cancelled v4
                \         /
          Cả hai muốn ghi cùng Order
~~~

Pure transition có thể đánh giá **cả hai lệnh đều hợp lệ** khi chúng được chạy trên cùng input v3. Nhưng trong database, **không được chấp nhận cả hai trạng thái v4 cùng là trạng thái cuối**.

### 10.1. Optimistic locking

Một cách xử lý là dùng **version column**:

~~~sql
UPDATE orders
SET state_payload = :new_state,
    version = :new_version
WHERE order_id = :order_id
  AND version = :expected_version;
~~~

Nếu **updated rows = 1**, một request đã giữ được quyền cập nhật từ phiên bản mong đợi. Nếu **updated rows = 0**, có thay đổi cạnh tranh hoặc không còn bản ghi; cần tải lại để quyết định **retry, trả conflict hoặc xử lý idempotent**.

Lưu ý: câu lệnh SQL chỉ minh họa cách kiểm soát version. Cần transaction, constraints, xử lý trường hợp row missing, isolation level và schema thực tế. Một hàm pure không tự khóa bản ghi.

### 10.2. Không retry lệnh thanh toán bừa bãi

Với lệnh RecordPayment, nếu lần cập nhật Order bị conflict, shell **không được gọi lại gateway charge** chỉ vì muốn thử cập nhật state lần nữa. Payment có thể đã được thực hiện một lần ở phía gateway.

Nên tách **gửi yêu cầu thu tiền** khỏi **ghi nhận sự kiện đã thu tiền**, dùng payment idempotency key, reference và quy tắc hòa giải trạng thái. Retry state transition có thể an toàn **chỉ khi dữ liệu nền được xác minh và effect đã được kiểm soát**.

### 10.3. Duplicate webhook và idempotency

Webhook payment có thể được gửi lại vì hệ thống ngoài không nhận được acknowledgment, dù handler lần trước đã cập nhật thành công.

~~~text
Webhook PAY-1 lần 1:
  Placed v1 -> Paid v2 (success)

Webhook PAY-1 lần 2:
  Paid v2 + RecordPayment(PAY-1)
  -> reducer từ chối INVALID_TRANSITION
~~~

Ở mức pure reducer, việc từ chối là đúng vì không có cạnh Paid → Paid. Nhưng ở mức **giao thức nhận webhook**, duplicate đã xử lý có thể nên được trả **idempotent acknowledgment** thay vì coi là lỗi phải retry mãi.

Shell có thể lưu **providerEventId/paymentRef + orderId**, kiểm tra trạng thái đã ghi và trả “đã xử lý”, hoặc dùng inbox/deduplication transactionally. Tuyệt đối không diễn giải rejection của reducer là đủ để đạt exactly-once end-to-end.

### 10.4. Version và idempotency phục vụ hai mục tiêu

| Cơ chế | Giải quyết |
| --- | --- |
| **Version / optimistic locking** | Không cho ghi đè khi state đã bị cập nhật bởi lệnh cạnh tranh |
| **Idempotency key / inbox** | Nhận lại cùng một yêu cầu/sự kiện mà không lặp effect |
| **Outbox** | Phối hợp dữ liệu Order và sự kiện cần phát trong cùng giao dịch DB |
| **Unique constraint** | Chống trùng mã giao dịch, eventId hoặc khóa domain |
| **Reconciliation** | Hòa giải trạng thái khi gateway đã có effect nhưng response/commit bị lỗi |

Chúng bổ sung cho nhau; không có cơ chế đơn lẻ nào tự làm mọi hệ thống “chỉ xảy ra đúng một lần”.

### 10.5. Thời điểm và thứ tự giao nhận

Sự kiện giao hàng có thể đến trước sự kiện thanh toán do mạng, queue hoặc retry, dù nghiệp vụ thật sự đã diễn ra đúng thứ tự. Reducer nên **từ chối hoặc trì hoãn** một lệnh không phù hợp với state hiện tại; shell quyết định lưu sự kiện chờ, sắp lại theo version/key hoặc báo lỗi nghiệp vụ.

Không được tự “nhảy” Draft → Delivered chỉ vì nhận thông báo Delivered đầu tiên. Nếu miền cho phép tạo đơn từ dữ liệu lịch sử nhập khẩu, cần một **quy trình import/reconciliation riêng** có kiểm soát, không sửa reducer chung bằng lối tắt.

## 11. Event sourcing khác state machine

Trong bài này, reducer chuyển từ **current state + command** thành **new state + event**. Một ứng dụng có thể lưu current Order trong một bảng và event ở outbox/audit; cách đó **chưa tự động là event sourcing**.

**Event sourcing** lưu chuỗi domain events làm nguồn sự thật để tái tạo state:

~~~text
OrderPlaced
PaymentRecorded
OrderDispatched
OrderDelivered
      |
      v
fold(applyEvent, InitialState, events)
      |
      v
Current Order State
~~~

Nếu chọn event sourcing, thường có **hai hàm khác nhau**:

1. **decide(state, command) → events hoặc rejection**: xác định liệu command được chấp nhận và những event nào sẽ xảy ra.
2. **evolve(state, event) → new state**: áp dụng một event đã được chấp nhận để tái tạo state.

Đừng trộn hai vai trò bằng một hàm bất kỳ: **command có thể bị từ chối**, còn event từ log hợp lệ là sự thật lịch sử cần được diễn giải nhất quán theo version của schema.

### 11.1. Cẩn trọng với tên gọi event

**RecordPayment** là command. **PaymentRecorded** là event được tạo sau khi thông báo thanh toán đã được xác thực và cập nhật domain thành công. Nhưng phát PaymentRecorded ra broker vẫn cần đảm bảo state và outbox đã commit theo thiết kế. Không dùng sự kiện có tên “Paid” để ngầm khẳng định gateway chuyển tiền thành công khi chưa có bằng chứng đáng tin.

### 11.2. Event version và schema evolution

Một event lâu dài có thể được consumer mới đọc sau nhiều năm. Ngoài orderVersion, cần xét:

- **Event schema version**: dạng dữ liệu và quy tắc diễn giải của payload.
- **Domain aggregate version**: thứ tự thay đổi của một Order.
- **Event ID**: nhận diện message và deduplication.
- **Correlation/causation ID**: truy vết yêu cầu/luồng công việc khi phù hợp.

Những loại version này phục vụ **mục tiêu khác nhau**; không dùng một trường duy nhất rồi kỳ vọng nó thay thế mọi loại.

### 11.3. Khi nào không nên chọn event sourcing?

Nếu chỉ cần trạng thái hiện tại và một audit log đơn giản, event sourcing có thể thêm chi phí schema evolution, replay, snapshot, ordering và vận hành. **Kiểu tổng + pure transition không bắt buộc event sourcing**. Hãy chọn theo yêu cầu kiểm toán, khả năng tái tạo, độ phức tạp nghiệp vụ và năng lực vận hành.

## 12. Bảo đảm tính đúng: invariant, lỗi và dữ liệu đến từ ngoài

Một thiết kế có nhiều kiểu tổng vẫn có thể sai nếu không kiểm tra đầu vào và hạ tầng.

### 12.1. Invariant ở ba cấp

| Cấp | Ví dụ | Cơ chế |
| --- | --- | --- |
| **Bản ghi/value object** | Quantity > 0, tracking không rỗng | Constructor/factory/decoder |
| **Chuyển trạng thái** | Paid chỉ từ Placed, thời gian không đi lùi | Pure reducer trả Rejected |
| **Toàn hệ thống** | Payment chưa dùng cho đơn khác, không mất cập nhật | Database unique/index, transaction, gateway verification |

Không thể bảo đảm invariant toàn hệ thống chỉ nhờ một record constructor trong bộ nhớ.

### 12.2. Lỗi dự kiến nên có mã ổn định

~~~text
INVALID_INPUT       - thiếu/không hợp lệ dữ liệu command
INVALID_TRANSITION  - command không được phép ở stage hiện tại
TIME_ORDER          - thời điểm trước sự kiện tiền nhiệm
VERSION_OVERFLOW    - không thể tăng version an toàn
CONFLICT            - shell phát hiện version đã cũ khi ghi DB
UNTRUSTED_FACT      - shell không xác minh được sự kiện payment
INFRASTRUCTURE      - shell bị timeout, database/network lỗi
~~~

Bốn mã đầu thuộc hoặc có thể thuộc pure reducer; ba mã sau thường nằm tại shell. **Lỗi nghiệp vụ** và **lỗi hạ tầng** cần policy HTTP/retry/telemetry khác nhau. Không trả một thông báo duy nhất “Lỗi hệ thống” cho mọi trường hợp.

### 12.3. JSON và dữ liệu lịch sử cần decode

~~~typescript
const raw: unknown = JSON.parse(receivedText);

// Không được coi phép ép kiểu là validation:
// const order = raw as Order;
~~~

Một payload có kind Paid nhưng thiếu paymentRef vẫn có thể đến từ API, database cũ hoặc code không dùng type checker. Hãy có **decoder runtime** kiểm tra field, kiểu dữ liệu, miền số, version và quan hệ giữa các timestamp trước khi đưa vào core.

### 12.4. Tính bất biến phải được duy trì qua alias

Trong Java, List.copyOf tạo danh sách không sửa được và snapshot thành phần, nhưng nếu phần tử là object mutable thì vẫn có thể thay đổi qua alias. Ví dụ dùng record Line chứa String, int, long nên không có nested mutable object trong dữ liệu dòng hàng.

Trong TypeScript, Readonly/ReadonlyArray giúp type-check, Object.freeze ngăn sửa những object được freeze; không tự giải quyết mọi nested object đến từ bên ngoài hoặc alias giữ tại nơi khác.

### 12.5. Các trạng thái terminal có thể cần thêm workflow

Với đơn đã Delivered, người mua có thể yêu cầu ReturnRequested → ReturnApproved → Returned → Refunded. Không nên biến Delivered → Draft hoặc Delivered → Cancelled chỉ để “quay lại bước đầu”, vì những trạng thái đó có ngữ nghĩa lịch sử và tác dụng phụ khác.

Một lựa chọn thiết kế là **state machine lồng nhau hoặc các aggregate riêng**:

~~~text
Order lifecycle: Draft -> Placed -> Paid -> Shipped -> Delivered
Payment lifecycle: Pending -> Authorized -> Captured -> Refunded
Shipment lifecycle: Created -> Dispatched -> Delivered -> Returned
~~~

Các workflow phối hợp qua **event và application service**. Khi cùng một state enum phình to thành hàng chục tổ hợp xuyên nhiều miền, hãy xem lại ranh giới aggregate.

## 13. Kiểm thử state machine bằng bảng cạnh và thuộc tính

Một lợi thế rõ nhất của pure reducer là **không cần chạy payment gateway, message broker hay database** để xác minh logic chuyển trạng thái. Ta truyền vào trạng thái, lệnh và thời điểm cụ thể rồi kiểm tra Outcome.

### 13.1. Test mỗi cạnh thành công

Với sáu trạng thái và năm loại command ở bài này có 30 cặp loại trạng thái/lệnh lý thuyết. Trong phiên bản đơn giản, **sáu cạnh** được chấp nhận:

1. Draft + PlaceOrder → Placed.
2. Draft + CancelOrder → Cancelled.
3. Placed + RecordPayment → Paid.
4. Placed + CancelOrder → Cancelled.
5. Paid + DispatchOrder → Shipped.
6. Shipped + ConfirmDelivery → Delivered.

24 cặp còn lại **không có cạnh chuyển hợp lệ**. Ngoài cặp loại, cần test cả điều kiện dữ liệu: timestamp đi lùi, tracking rỗng, paymentRef rỗng, lý do hủy rỗng và version quá lớn.

### 13.2. Bảng test tối thiểu

| Trường hợp | Input | Kết quả mong đợi |
| --- | --- | --- |
| Đặt đơn lần đầu | Draft + PlaceOrder | Applied, Placed, version +1 |
| Thanh toán chưa đặt | Draft + RecordPayment | Rejected INVALID_TRANSITION |
| Gửi hàng chưa trả tiền | Placed + DispatchOrder | Rejected INVALID_TRANSITION |
| Thanh toán hợp lệ | Placed + paymentRef có giá trị | Applied, Paid |
| Thanh toán với ref rỗng | Placed + paymentRef rỗng | Rejected INVALID_INPUT |
| Thanh toán trước lúc đặt | Placed + at trước placedAt | Rejected TIME_ORDER |
| Gửi hàng hợp lệ | Paid + DispatchOrder | Applied, Shipped |
| Giao trước khi gửi | Shipped + at trước shippedAt | Rejected TIME_ORDER |
| Hủy Draft | Draft + lý do | Applied, Cancelled |
| Hủy Placed | Placed + lý do | Applied, Cancelled |
| Hủy Paid | Paid + CancelOrder | Rejected INVALID_TRANSITION |
| Sửa Delivered | Delivered + Command bất kỳ | Rejected INVALID_TRANSITION |
| Sửa Cancelled | Cancelled + Command bất kỳ | Rejected INVALID_TRANSITION |
| Version đạt giới hạn | Version tối đa + lệnh hợp lệ | Rejected VERSION_OVERFLOW |

### 13.3. Bài test TypeScript không dùng clock

Đoạn dưới sử dụng **các kiểu và hàm TypeScript đã định nghĩa ở mục 5–6**:

~~~typescript
function expect(condition: boolean, label: string): void {
  if (!condition) throw new Error("FAIL: " + label);
}

const initial = createDraft("O-TEST", [
  { sku: "A", quantity: 2, unitPriceMinor: 100 }
]);

const wrong = transition(
  initial,
  { kind: "ConfirmDelivery" },
  1000
);
expect(!wrong.ok, "Draft không được giao");
expect(initial.stage.kind === "Draft", "Không mutate state");
expect(initial.version === 0, "Không tăng version khi lỗi");

const placedResult = transition(
  initial, { kind: "PlaceOrder" }, 1000
);
expect(placedResult.ok, "Đặt đơn thành công");

if (placedResult.ok) {
  const tooEarly = transition(
    placedResult.next,
    { kind: "RecordPayment", paymentRef: "P" },
    999
  );
  expect(!tooEarly.ok, "Không thanh toán trước khi đặt");

  const paid = transition(
    placedResult.next,
    { kind: "RecordPayment", paymentRef: "P" },
    2000
  );
  expect(paid.ok, "Thanh toán thành công");
  if (paid.ok) {
    expect(paid.next.version === 2, "Version phải tăng");
    expect(paid.next.stage.kind === "Paid", "Đúng Stage");
    expect(paid.event.version === 2, "Event khớp version");
  }
}
~~~

Toàn bộ test dùng timestamp số cố định; **không chờ đồng hồ thực hoặc network**. Khi test chạy ở môi trường khác, kết quả logic không bị tác động bởi múi giờ hay tốc độ xử lý.

### 13.4. Test tính bất biến bằng tham chiếu cũ

~~~typescript
const first = createDraft("O-OLD", [
  { sku: "B", quantity: 1, unitPriceMinor: 500 }
]);
const update = transition(
  first, { kind: "PlaceOrder" }, 1000
);
if (update.ok) {
  console.log(first.stage.kind);       // Draft
  console.log(update.next.stage.kind); // Placed
  console.log(first.version);          // 0
  console.log(update.next.version);    // 1
}
~~~

Nếu dùng cách sửa trực tiếp first.stage, các test/consumer đã giữ first có thể quan sát trạng thái thay đổi bất ngờ. **Trả giá trị mới** làm luồng dữ liệu minh bạch và hỗ trợ tái hiện từng phiên bản.

### 13.5. Property-based testing

Ngoài các case cụ thể, kiểm tra các thuộc tính tổng quát:

- **P1 — Bất biến đầu vào:** sau transition, Order cũ vẫn bằng giá trị trước lời gọi.
- **P2 — Version tăng:** nếu Applied, next.version = old.version + 1.
- **P3 — Từ chối không tạo event:** nếu Rejected, không có next hay event.
- **P4 — Bảo toàn dữ liệu chung:** khi chuyển stage, orderId, lines và totalMinor không tự đổi.
- **P5 — Event nhất quán:** event.orderId = next.id, event.version = next.version, thời điểm event = input at.
- **P6 — Terminal:** với bất kỳ Command hợp lệ, Delivered và Cancelled đều bị từ chối trong đặc tả này.
- **P7 — Không lùi thời gian:** Paid.paidAt >= Placed.placedAt, Shipped.shippedAt >= Paid.paidAt, Delivered.deliveredAt >= Shipped.shippedAt.
- **P8 — Determinism:** hai lần gọi transition với các giá trị input tương đương trả Outcome tương đương.

Công cụ property-based testing có thể sinh nhiều command sequence hợp lệ/không hợp lệ, nhưng phải tạo **dữ liệu đúng invariant** và so sánh theo giá trị. Không nên chỉ kiểm tra “không ném exception” rồi coi state machine đúng.

### 13.6. Model-based testing từ bảng chuyển trạng thái

Có thể xây một **reference model** rất nhỏ chỉ chứa tên trạng thái và tập command hợp lệ:

~~~text
Draft     -> {PlaceOrder, CancelOrder}
Placed    -> {RecordPayment, CancelOrder}
Paid      -> {DispatchOrder}
Shipped   -> {ConfirmDelivery}
Delivered -> {}
Cancelled -> {}
~~~

Sau đó sinh các chuỗi command ngẫu nhiên và đối chiếu reducer có chấp nhận đúng danh sách cạnh hay không, cùng các quy tắc về thời gian và dữ liệu. Điều này giúp phát hiện một nhánh handler bị bỏ sót hoặc vô tình cho phép lệnh không có trong đặc tả.

### 13.7. Test shell phải khác test core

Đừng thay thế mọi integration test bằng reducer test. Shell cần kiểm tra:

- Khi **ghi Order + outbox** trong một transaction, hai phần cùng commit hoặc cùng rollback theo thiết kế DB.
- Hai request từ cùng version có **ít nhất một request bị conflict** khi cùng cố cập nhật state.
- Webhook lặp lại không gây charge/shipment/emission side effect lặp.
- Tài khoản không có quyền không được thực thi lệnh, ngay cả khi reducer thấy cạnh hợp lệ.
- Event broker lỗi hoặc chậm được xử lý theo policy retry/backoff, không âm thầm bỏ event.
- Timeout/chết tiến trình giữa gateway và DB có cơ chế **reconciliation**.

Core không thể chứng minh những thuộc tính này vì chúng liên quan tới **hạ tầng và sự kiện từ thế giới ngoài**.

## 14. Hợp thành nhiều lệnh nhưng giữ hiệu ứng tường minh

Ta có thể viết hàm chạy một danh sách lệnh **trên bộ nhớ** để mô phỏng quy trình, viết test hoặc kiểm tra giả thuyết. Cách này gần với **fold/reduce**, vì bắt đầu từ trạng thái ban đầu và tích lũy trạng thái qua từng command.

### 14.1. Tích lũy nhiều kết quả trong một hàm thuần túy

~~~typescript
type Step = Readonly<{
  command: Command;
  atMs: number;
}>;

type WorkflowResult =
  | Readonly<{
      ok: true;
      order: Order;
      events: ReadonlyArray<DomainEvent>;
    }>
  | Readonly<{
      ok: false;
      error: TransitionError;
    }>;

function simulate(
  initial: Order,
  steps: ReadonlyArray<Step>
): WorkflowResult {
  let current = initial;
  const events: DomainEvent[] = [];

  for (const step of steps) {
    const outcome = transition(
      current, step.command, step.atMs
    );
    if (!outcome.ok) {
      return { ok: false, error: outcome.error };
    }
    current = outcome.next;
    events.push(outcome.event);
  }

  return {
    ok: true,
    order: current,
    events: Object.freeze(events)
  };
}
~~~

Biến current và events có **mutation cục bộ** nhưng hàm không sửa Order đầu vào, không gọi network và trả một kết quả mới. Với dữ liệu đầu vào bất biến, simulate có thể được xem là **thuần túy về mặt quan sát**.

### 14.2. Tại sao không dùng mô phỏng này để gửi tiền thật?

~~~typescript
const draft = createDraft("SIM", [
  { sku: "BOOK", quantity: 1, unitPriceMinor: 1000 }
]);

const result = simulate(draft, [
  { command: { kind: "PlaceOrder" }, atMs: 1000 },
  {
    command: { kind: "RecordPayment", paymentRef: "P-1" },
    atMs: 2000
  }
]);

console.log(result.ok); // true
~~~

Kết quả **true chỉ có nghĩa reducer chấp nhận chuỗi chuyển trạng thái** theo đặc tả và dữ liệu mô phỏng. Nó **không chứng minh tiền đã được thu**. Vì vậy simulate thích hợp để học, test và replay logic, không được sử dụng như chứng chỉ thanh toán trong production.

### 14.3. Quan hệ với fold và Monad/Result

Mỗi transition có dạng **State → Result<Error, State × Event>**. Để ghép nhiều transition, ta cần:

1. Nếu bước trước **Rejected**, dừng và giữ lỗi.
2. Nếu bước trước **Applied**, lấy Order mới làm input bước kế tiếp.
3. Tích lũy các Event **như dữ liệu**.

Đây là một phiên bản cụ thể của việc **hợp thành phép tính có thể lỗi**, gợi liên hệ đến **Result/Either monad**. Nhưng không cần tự viết một thư viện Monad tổng quát để giải bài toán nhỏ: một vòng for rõ ràng hoặc hàm reduce có nhánh Result là đủ.

### 14.4. Tính hợp thành không tự cho phép hoán đổi thứ tự

~~~text
PlaceOrder -> RecordPayment  : có thể hợp lệ
RecordPayment -> PlaceOrder  : không hợp lệ với Draft
~~~

Hàm thuần túy có thể dễ tái sử dụng, nhưng **các command nghiệp vụ không giao hoán**. Hoán đổi thứ tự chỉ được phép khi có bằng chứng từ domain. Đừng song song hóa tự động cả danh sách command trên **cùng một Order** nếu kết quả phụ thuộc thứ tự.

## 15. Refactor từ bảng status/boolean sang kiểu tổng

Trong hệ thống đang tồn tại, dữ liệu đơn hàng có thể là bảng:

~~~text
order_id | status | is_paid | is_shipped | tracking_code
O-1      | PAID   | true    | false      | NULL
O-2      | SHIP   | false   | true       | TRK-10
~~~

Hàng O-2 là ví dụ dữ liệu mâu thuẫn. Không thể chỉ tạo class mới rồi mặc định mọi record cũ đều hợp lệ.

### 15.1. Quy trình chuyển đổi an toàn

1. **Thống kê trạng thái hiện tại** và các tổ hợp cột có thể xảy ra.
2. Viết **đặc tả bảng chuyển trạng thái** được chủ nghiệp vụ xác nhận.
3. Định nghĩa các kiểu Stage, Command, Event và Result.
4. Xây **decoder/validator** từ hàng DB cũ sang model mới; ghi nhận trường hợp không biểu diễn được.
5. Chuyển quy tắc nghiệp vụ về **một reducer** có test cạnh đầy đủ.
6. Đưa service hiện tại gọi reducer, lưu Order mới có version guard và outbox.
7. Kiểm thử với dữ liệu thật **đã ẩn danh/được phép**, chạy migration có chiến lược rollback.
8. Chỉ xóa logic/trường cũ sau khi đã xác minh các consumer, API và báo cáo sử dụng dữ liệu mới.

### 15.2. Phải có chính sách đối với dữ liệu cũ bất hợp lệ

Những lựa chọn có thể là **quarantine để sửa thủ công**, **mapping với cảnh báo**, **reconciliation qua hệ thống ngoài**, hoặc **một migration nghiệp vụ được phê duyệt**. Không nên âm thầm coi một đơn có isShipped=true nhưng isPaid=false là Paid chỉ vì code mới cần trạng thái hợp lệ.

### 15.3. Hợp đồng API thay đổi thế nào?

Một API có thể trả trạng thái dạng discriminated union:

~~~json
{
  "orderId": "O-42",
  "version": 2,
  "stage": {
    "kind": "Paid",
    "paymentRef": "PAY-1",
    "paidAt": "2026-12-07T09:00:00Z",
    "placedAt": "2026-12-07T08:00:00Z"
  }
}
~~~

JSON trên minh họa **payload trình bày phẳng**, khác cấu trúc object lồng nhau của ví dụ TypeScript/Java. Cần decoder/mapper chuyển đổi rõ ràng và giữ semantic. Không mặc định JSON.parse tạo được class record hoặc kiểm tra variant.

### 15.4. Không để UI tự sửa status

UI nên gửi **ý định** (PlaceOrder, CancelOrder) qua API đã xác thực thay vì POST nguyên một Order với status tùy ý. Server đọc trạng thái mới nhất, kiểm tra điều kiện/permissions và chuyển trạng thái. UI có thể dùng Stage để **ẩn/hiện nút phù hợp**, nhưng server vẫn phải kiểm tra lại.

### 15.5. Trả lỗi có ý nghĩa cho client

Ví dụ mapping ở shell, tùy quy ước API:

| Lỗi | Cách trình bày API gợi ý |
| --- | --- |
| INVALID_INPUT | 400 hoặc 422 với field error |
| INVALID_TRANSITION | 409 Conflict hoặc lỗi nghiệp vụ phù hợp |
| TIME_ORDER | 422 hoặc 409 tùy nguồn thời điểm |
| VERSION_CONFLICT | 409 Conflict; có thể yêu cầu tải lại |
| UNAUTHORIZED/FORBIDDEN | 401/403 theo ngữ cảnh xác thực |
| INFRASTRUCTURE | 503/500 với logging và retry policy |

Đây là **gợi ý**, không phải một chuẩn mapping bắt buộc. API có thể dùng Problem Details hoặc error envelope thống nhất, nhưng mã lỗi domain cần đủ ổn định để client xử lý.

## 16. Những lỗi thiết kế thường gặp

| Anti-pattern | Vì sao có vấn đề? | Cách sửa |
| --- | --- | --- |
| Dùng nhiều boolean độc lập | Tạo trạng thái mâu thuẫn | Stage kiểu tổng |
| Dùng status string tùy ý | Typo và nhánh không được biết | Literal union/sealed types |
| Field paymentRef optional ở mọi trạng thái | Paid có thể thiếu paymentRef | Đặt field trong nhánh Paid |
| Setter trực tiếp sang Shipped | Bỏ qua điều kiện thanh toán | Pure transition từ Paid |
| Reducer gọi payment gateway | Hiệu ứng khó test/retry | Shell xác minh fact, core quyết định |
| Event = Command | Lẫn yêu cầu với việc đã xảy ra | Kiểu tách biệt |
| Ném exception cho mọi lệnh từ chối | Khó tách lỗi dự kiến | Result/Rejected |
| Khi thất bại vẫn mutate object cũ | Khó rollback/reason | Trả giá trị mới, input bất biến |
| Chỉ check version trong RAM | Lost update khi concurrent writes | DB compare-and-swap/transaction |
| Tự tin vào paymentRef từ client | Giả mạo thanh toán | Trusted payment verification |
| Phát event trước commit | Consumer thấy trạng thái chưa ghi | Outbox hoặc cơ chế phù hợp |
| Retry charge mà không có key | Có thể trừ tiền hai lần | Idempotency + reconciliation |
| Xem Delivered là hết mọi nghiệp vụ | Bỏ sót trả hàng/hoàn tiền | Workflow hoặc aggregate khác |
| Dùng exhaustive type check thay decoder | JSON vẫn có thể sai | Runtime validation |
| Dùng clock bên trong reducer | Test không xác định | Truyền Instant/timestamp tường minh |
| Đổi thứ tự command tùy tiện | Vi phạm trạng thái nghiệp vụ | Bảng cạnh, giữ thứ tự theo order |

### 16.1. Không nhầm lẫn bất biến với append-only database

Order object bất biến trong bộ nhớ vẫn có thể được **ghi đè bằng version mới** trong bảng SQL; đó là chính sách lưu trữ của ứng dụng. Muốn lịch sử append-only cần event log/audit riêng. **Immutable object** và **immutable event store** là hai khái niệm ở những cấp khác nhau.

### 16.2. Không lấy sự dễ chịu của compiler làm bằng chứng domain đúng

Một sealed Stage chỉ nói tập subtype được giới hạn. Nếu Product yêu cầu hủy trong 24 giờ nhưng reducer quên điều kiện, compiler vẫn có thể chấp nhận. **Type system bổ trợ, chứ không thay đặc tả, review và test nghiệp vụ.**

### 16.3. Java 17 và kiểm tra exhaustiveness

Trong chương trình Java 17, chúng ta dùng một chuỗi **if (stage instanceof ...)** có nhánh Rejected chung. Sealed interface giới hạn subtype, nhưng chuỗi if **không được compiler buộc bao phủ hết mọi subtype**. Với **pattern matching switch** đã ổn định từ Java 21, có thể viết các nhánh xử lý sealed hierarchy với khả năng kiểm tra tính đầy đủ tốt hơn. Không dùng cú pháp preview ấy rồi tuyên bố chương trình chạy nguyên vẹn trên Java 17.

## 17. Bài tập thực hành theo mức độ

Các bài tập dưới đây dựa trên **đặc tả sáu trạng thái** của bài. Trừ khi bài yêu cầu mở rộng, giữ nguyên luật **không hủy trực tiếp sau khi đã ghi nhận thanh toán**. Mỗi bài nên được giải bằng cách **viết rõ input, output, invariant và test**, không chỉ sửa một nhánh if cho chạy.

### Bài 1 — Kiểu tích và kiểu tổng

Hãy phân loại **OrderLine(sku, quantity, unitPriceMinor)** và **Stage = Draft | Placed | Paid** là product type hay sum type. Giải thích tại sao Stage có thể là một sum type mà mỗi nhánh chứa một product type.

### Bài 2 — Tổ hợp boolean bất hợp lệ

Một class dùng bốn field isPlaced, isPaid, isShipped, isCancelled kiểu boolean. Có bao nhiêu tổ hợp lý thuyết? Nêu ít nhất bốn tổ hợp vô nghĩa trong quy trình bài học và cách kiểu tổng giúp tránh chúng.

### Bài 3 — Trường nào phải nằm trong nhánh?

Hãy thiết kế TypeScript Stage cho Draft, Placed, Paid, Shipped, Delivered và Cancelled. Chỉ ra các field riêng của Paid, Shipped, Cancelled. Vì sao paymentRef không nên là optional field chung cho mọi trạng thái?

### Bài 4 — Vẽ bảng chuyển trạng thái

Không nhìn bảng mục 4, hãy tự dựng các cạnh cho PlaceOrder, RecordPayment, DispatchOrder, ConfirmDelivery, CancelOrder. Đánh dấu những trạng thái terminal và trạng thái nào cho phép hủy.

### Bài 5 — Invalid transition

Cho Order đang Draft. Gọi RecordPayment("PAY-1") với timestamp hợp lệ. Reducer nên trả gì? Nó có được thay đổi Order hoặc phát PaymentRecorded không?

### Bài 6 — Invariant thời gian

Đơn đặt lúc 10:00, xác nhận thanh toán lúc 09:59. Hãy mô tả outcome và mã lỗi. Nếu cùng thời điểm 10:00 thì điều kiện thời gian có được chấp nhận theo đặc tả bài không?

### Bài 7 — Kiểm soát dữ liệu thanh toán

Người dùng gửi request trực tiếp RecordPayment("P-1") khi đơn Placed. Reducer thuần túy có thể chấp nhận lệnh. Vì sao server **không được coi đó là bằng chứng thanh toán**? Tầng nào phải kiểm chứng và những thuộc tính gì cần đối chiếu?

### Bài 8 — Bảo toàn version

Từ Draft v7, PlaceOrder hợp lệ tạo version bao nhiêu? Nếu gọi DispatchOrder trên Draft v7 và nhận Rejected thì version bao nhiêu? Event có version nào khi chuyển trạng thái thành công?

### Bài 9 — Bảo toàn Order cũ

Viết một test TypeScript thể hiện sau khi chuyển Draft → Placed, object Draft trước đó vẫn còn stage Draft và version ban đầu. Vì sao điều này hữu ích cho debug và test?

### Bài 10 — Từ chối hủy sau thanh toán

Một Order đang Paid và người dùng gửi CancelOrder("Đổi ý"). Theo bài, reducer trả gì? Nếu nghiệp vụ muốn hoàn tiền, vì sao không đơn giản chuyển Paid → Cancelled?

### Bài 11 — Thứ tự lệnh

So sánh hai chuỗi lệnh từ Draft:

1. PlaceOrder → RecordPayment.
2. RecordPayment → PlaceOrder.

Chuỗi nào hợp lệ? Điều này nói gì về tính giao hoán và khả năng xử lý song song trên **cùng một Order**?

### Bài 12 — Lệnh, event và requested effect

Phân biệt PlaceOrder, OrderPlaced và ReserveInventory. Nếu giữ tồn kho thất bại sau khi đặt hàng, event nào không được khẳng định đã xảy ra? Nêu trách nhiệm của shell.

### Bài 13 — Pure reducer

Cho chữ ký transition(Order, Command, Instant). Chỉ ra những thao tác **không được đặt bên trong reducer** nếu muốn giữ purity: gọi Clock, viết database, gửi email, lấy paymentRef từ gateway hay sửa Order input. Đề xuất cách đưa các giá trị cần thiết vào input.

### Bài 14 — Test matrix

Với sáu Stage và năm loại Command, có bao nhiêu cặp loại? Bao nhiêu cạnh hợp lệ trong đặc tả hiện tại? Đề xuất ít nhất năm test biên ngoài kiểm tra tên Stage.

### Bài 15 — TypeScript exhaustiveness

Viết hàm stageLabel(Stage) dùng switch và assertNever. Sau khi thêm biến thể RefundPending nhưng chưa sửa stageLabel, compiler TypeScript giúp phát hiện điều gì? Có tự validate JSON từ API không?

### Bài 16 — Java sealed và record

Trong Java 17, hãy mô tả Stage sealed interface với Draft, Placed và Paid bằng record. Vì sao constructor của Paid vẫn cần kiểm tra paymentRef và thứ tự thời gian? Chuỗi if/instanceof trong Java 17 có tự được kiểm tra exhaustiveness không?

### Bài 17 — Duplicate webhook

Webhook PAY-1 được gửi hai lần vì lần đầu acknowledgment bị mất. Lần đầu Order Placed → Paid. Lần thứ hai reducer trả INVALID_TRANSITION vì đơn đã Paid. Shell nên làm gì để nhận duplicate an toàn và không thu tiền hai lần?

### Bài 18 — Hai request cùng version

Request A RecordPayment và request B CancelOrder cùng đọc Order Placed v3. Cả hai reducer đều trả Applied với version 4. Hãy mô tả cách dùng optimistic locking để tránh lost update và policy khi câu UPDATE ảnh hưởng 0 dòng.

### Bài 19 — Outbox và tính nhất quán

Vì sao phát OrderPlaced ra broker **trước** khi ghi trạng thái Placed có thể nguy hiểm? Mô tả cách sử dụng transactional outbox và việc relay event có thể giao trùng.

### Bài 20 — Tái tạo từ event

Phân biệt state machine đơn giản với event sourcing. Nếu muốn replay log để tái tạo Order, cần hai phép biến đổi **decide** và **evolve** khác nhau như thế nào? Vì sao không thể coi một Command bị từ chối là một Domain Event đã xảy ra?

### Bài 21 — Mở rộng luồng hoàn tiền

Một đơn đã Paid được yêu cầu hoàn tiền. Hãy đề xuất **ít nhất ba trạng thái hoặc sự kiện** cho quy trình hoàn tiền, chỉ ra có nên đưa vào Stage của Order hay một Payment/Refund aggregate riêng, và vì sao.

### Bài 22 — Giao hàng nhiều phần

Một Order có ba dòng hàng và kho chỉ gửi được hai dòng. Điều gì không còn đúng trong mô hình **một Order → một Shipped → một Delivered**? Đề xuất cách mô hình hóa Shipment riêng để tránh trạng thái đơn tổng hợp mâu thuẫn.

### Bài 23 — Dữ liệu từ API không đáng tin

JSON có kind Paid, paidAt, nhưng thiếu paymentRef và có version âm. TypeScript type assertion hoặc deserialize thành record Java có đủ để coi là dữ liệu hợp lệ không? Hãy liệt kê các bước validation cần có.

### Bài 24 — Thiết kế lại workflow hoàn chỉnh

Cho pseudo-code:

~~~text
POST /orders/{id}/pay
  order = database.load(id)
  if order.status == "PLACED":
      gateway.charge(card, order.amount)
      order.status = "PAID"
      database.save(order)
      broker.publish("PaymentRecorded")
  return order
~~~

Hãy phân tích ít nhất **sáu vấn đề** có thể phát sinh khi mạng, database hoặc hai request cùng lúc gặp lỗi. Thiết kế lại theo hướng **typed state, pure transition, payment idempotency, version guard và outbox**, trình bày trình tự chịu trách nhiệm.

## 18. Đáp án gợi ý và tiêu chí tự đánh giá

**Bài 1.** OrderLine là **product type** vì cần đồng thời sku, quantity và unitPriceMinor. Stage là **sum type** vì tại một thời điểm có đúng một biến thể trong Draft/Placed/Paid. Mỗi biến thể có thể là product type: Paid có Placed trước đó, paymentRef và timestamp; Stage là tổng của những product type đó.

**Bài 2.** Bốn boolean có **16** tổ hợp. Ví dụ vô nghĩa: shipped=true và placed=false; paid=true và placed=false; cancelled=true và shipped=true; cancelled=true và paid=true (trong phạm vi bài); shipped=true và paid=false. Kiểu tổng thay những cờ độc lập bằng một nhánh Stage; dữ liệu riêng được đặt vào nhánh thích hợp, ngăn nhiều tổ hợp vô nghĩa ngay ở cấu trúc.

**Bài 3.** Stage nên có union với kind riêng. Paid mang **Placed + paidAt + paymentRef**; Shipped mang **Paid + shippedAt + trackingCode**; Cancelled mang **Draft/Placed trước đó + cancelledAt + reason**. Nếu paymentRef optional chung, một object trạng thái Paid vẫn có thể thiếu nó. Kết hợp tổng/tích giúp compiler yêu cầu field ở đúng nhánh.

**Bài 4.** Các cạnh: Draft→Placed, Draft→Cancelled, Placed→Paid, Placed→Cancelled, Paid→Shipped, Shipped→Delivered. Delivered/Cancelled terminal. Hủy được phép từ Draft hoặc Placed; Paid không hủy trực tiếp. Không có cạnh tắt từ Draft sang Shipped/Delivered.

**Bài 5.** Trả **Rejected(INVALID_TRANSITION)**. Order cũ không thay đổi, không có event PaymentRecorded. Có paymentRef và timestamp hợp lệ không đủ để vượt qua điều kiện **trạng thái hiện tại phải là Placed**.

**Bài 6.** Với Paid.at trước Placed.at, trả **Rejected(TIME_ORDER)**. Nếu timestamp bằng nhau, điều kiện “không sớm hơn” vẫn hợp lệ theo đặc tả. Một hệ thống thật có thể yêu cầu thời gian tăng **nghiêm ngặt**, khi đó cần đổi quy tắc và test.

**Bài 7.** Client có thể tự tạo chuỗi paymentRef. Server cần xác thực webhook chữ ký/gateway identity hoặc tra soát trực tiếp, đối chiếu **orderId, amount, currency, transaction status, paymentRef**, tránh trùng và bảo đảm quyền ghi nhận. Chỉ **application service đáng tin cậy** mới tạo RecordPayment sau xác minh fact; reducer không phải lớp chống giả mạo.

**Bài 8.** Draft v7 qua PlaceOrder hợp lệ tạo Placed **v8**; Event cũng có **version=8**. DispatchOrder từ Draft v7 bị Rejected nên vẫn **v7**, không có Event. Nếu version đã đạt giới hạn kiểu số, trả VERSION_OVERFLOW theo policy.

**Bài 9.** Có thể dùng:

~~~typescript
const draft = createDraft("OLD", [
  { sku: "X", quantity: 1, unitPriceMinor: 500 }
]);
const result = transition(
  draft, { kind: "PlaceOrder" }, 1000
);
if (!result.ok) throw new Error("Không đặt được");

if (draft.stage.kind !== "Draft" ||
    draft.version !== 0 ||
    result.next.stage.kind !== "Placed" ||
    result.next.version !== 1) {
  throw new Error("Bất biến bị phá");
}
~~~

Điều này giúp debug, so sánh trước/sau, test replay và tránh việc nhiều callback giữ cùng reference rồi quan sát state bị sửa ngoài ý muốn.

**Bài 10.** Reducer trả **Rejected(INVALID_TRANSITION)**. Hoàn tiền cần xác định liệu gateway đã capture tiền, có thể refund, có trường hợp hoàn một phần hoặc thất bại không; nên mô hình bằng các **trạng thái/event thanh toán và quy trình đối soát**, không chỉ thay status của Order.

**Bài 11.** Chỉ chuỗi **PlaceOrder → RecordPayment** hợp lệ từ Draft (giả định fact thanh toán đã đáng tin). Chuỗi RecordPayment → PlaceOrder bị từ chối ở bước đầu. Các command trên **cùng một Order không giao hoán**, không được tự song song hóa hoặc đổi thứ tự để tăng throughput.

**Bài 12.** PlaceOrder là **yêu cầu**; OrderPlaced là **sự kiện đã xác nhận đơn được đặt**; ReserveInventory là **yêu cầu thực hiện hiệu ứng giữ hàng**. Nếu kho chưa xác nhận, không được phát InventoryReserved. Shell xử lý request tới kho, chờ kết quả, rollback/compensation hoặc thay đổi trạng thái theo chính sách.

**Bài 13.** Reducer không đọc clock, không query DB, không charge tiền, không gửi event thật và không mutate input. Truyền **Order snapshot, Command đã được xác thực trong bối cảnh phù hợp, Instant đã chốt và policy bất biến nếu cần**. Nó trả Outcome; shell thực thi I/O và quyết định retry/transaction.

**Bài 14.** 6 Stage × 5 Command = **30 cặp loại**; có **6 cạnh hợp lệ**. Test biên: ref rỗng, tracking rỗng, lý do hủy rỗng, timestamp lùi, version overflow, hủy sau Paid, lệnh terminal và bảo toàn Order cũ sau Rejected. Với command payload sai có thể test riêng từng nhánh.

**Bài 15.** Dùng switch theo stage.kind và default gọi assertNever(stage). Nếu thêm RefundPending chưa xử lý, TypeScript báo **Stage còn biến thể chưa thu hẹp thành never** tại default (khi type-check đúng). Compiler không kiểm tra JSON.parse runtime; cần decoder/validator.

**Bài 16.** Java 17:

~~~java
sealed interface Stage permits Draft, Placed, Paid {}
record Draft() implements Stage {}
record Placed(java.time.Instant at) implements Stage {}
record Paid(
    Placed placed,
    java.time.Instant paidAt,
    String paymentRef
) implements Stage {}
~~~

Constructor cần kiểm tra **không null, chuỗi không rỗng và paidAt không trước placed.at**. Dùng sealed giới hạn subtype nhưng chuỗi **if/instanceof** trong Java 17 không được compiler buộc exhaustive; có thể dùng fallback và test, hoặc dùng pattern switch chuẩn ở Java 21+.

**Bài 17.** Shell kiểm tra providerEventId/paymentRef đã được lưu chưa. Nếu đã xử lý cho cùng order và cùng dữ kiện, có thể trả **acknowledgment idempotent**. Không gọi charge lại; ghi **inbox/deduplication** với ràng buộc uniqueness và transaction phù hợp. Reducer từ chối cạnh Paid→Paid không tự tạo exactly-once cho gateway.

**Bài 18.** Cả hai cùng tính trên v3 nhưng DB chỉ chấp nhận một UPDATE có điều kiện **WHERE version=3**. Request thắng chuyển thành v4; request thua nhận **0 dòng cập nhật** và phải đọc state mới, xử lý conflict/đánh giá lại command. Không ghi đè v4 từ một snapshot cũ, không tự retry charge nếu có side effect bên ngoài.

**Bài 19.** Phát event trước khi commit có thể khiến consumer nhìn thấy Order vẫn Draft hoặc một event tương ứng với transaction sau đó rollback. Transactional outbox ghi **Order mới + Outbox record** trong cùng transaction; relay phát sau commit. Relay có thể gửi lại khi ack bị mất, nên consumer vẫn cần **idempotency**.

**Bài 20.** State machine thường quyết định từ current state và command. Event sourcing lưu event log làm nguồn sự thật, dùng **decide(state,command) → events/rejection** và **evolve(state,event) → state** để replay. Command có thể bị từ chối nên không tương đương event đã xảy ra.

**Bài 21.** Một thiết kế Refund có thể có **RefundRequested, RefundApproved, RefundInitiated, RefundCompleted, RefundFailed** (hoặc các Stage RefundPending/Refunded/RefundRejected). Nếu lifecycle payment/refund độc lập và phức tạp, tách **Payment/Refund aggregate** giúp tránh nhân nhiều trạng thái xuyên Order và giữ ranh giới giao dịch rõ. Một đơn có thể Delivered trong khi hoàn tiền đang tiến hành; không nên ép hai sự thật thành một trạng thái duy nhất không đủ nghĩa.

**Bài 22.** Mô hình một Shipped và một Delivered không thể biểu diễn **một số dòng đã gửi, số khác chưa gửi**. Tách Shipment(id, orderId, lines/quantities, tracking, stage) và cập nhật từng shipment. Order có thể có trạng thái tổng hợp Derived/PARTIALLY_FULFILLED dựa trên các shipment, với invariant số lượng đã gửi không vượt số lượng đặt. Cần concurrency control cho việc tạo nhiều shipment.

**Bài 23.** Type assertion không validate runtime; deserialization có thể gọi constructor nhưng chưa đủ nếu mapping bỏ kiểm tra. Cần kiểm tra **JSON shape/type, kind hợp lệ, field bắt buộc theo variant, version không âm, timestamp và thứ tự, currency/amount, liên kết order và identity/trust source**. Nếu dữ liệu không hợp lệ, từ chối/quarantine, không ép Paid mặc định.

**Bài 24.** Những rủi ro gồm: client có thể giả yêu cầu thanh toán; gọi charge hai lần do retry; gateway charge thành công nhưng response mất; gateway charge xong DB save lỗi; race giữa cancel và charge; last-write-wins do không dùng version; publish trước commit; broker publish lỗi làm mất event; không có reconciliation; amount/currency không khớp.

Một hướng thiết kế tốt:

~~~text
1. Authenticate actor và authorize thao tác.
2. Đọc Order, version và amount/currency đáng tin.
3. Tạo payment intent/idempotency key theo Order/version.
4. Gọi gateway với giới hạn retry và reconciliation.
5. Chỉ khi được xác minh thành công, tạo RecordPayment.
6. Pure reducer xét Placed + RecordPayment + trusted at.
7. Trong transaction:
     update Order WHERE version = expected
     insert Outbox(PaymentRecorded, eventId)
     ghi inbox/payment reference nếu cần
8. Commit.
9. Outbox relay gửi event; consumer xử lý idempotent.
10. Nếu conflict/unknown gateway outcome:
      tra soát trạng thái thực tế, không charge lại mù quáng.
~~~

Đặc biệt, bước 3–7 trong hệ thống thật có thể cần một **Payment aggregate riêng** để quản lý intent, trạng thái pending/captured/failed và compensation. Không có một lời gọi database duy nhất nào bảo đảm giao dịch nguyên tử với cổng thanh toán ngoài hệ thống; cần thiết kế cho **partial failures**.

## 19. Checklist hoàn thành bài thực hành

Trước khi coi một state machine đủ tốt để đưa vào ứng dụng, dùng danh sách này để tự đánh giá:

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Đã xác định rõ phạm vi nghiệp vụ chưa? | Có giả định về hủy, thanh toán, giao hàng, hoàn tiền |
| Các trạng thái có loại trừ nhau không? | Một Order tại một thời điểm chỉ có một Stage |
| Dữ liệu riêng của từng trạng thái có bắt buộc không? | Paid có paymentRef, Shipped có tracking, Cancelled có reason |
| Bảng chuyển trạng thái đã được thống nhất chưa? | Mọi cạnh hợp lệ và lệnh không hợp lệ được liệt kê |
| Các command có tách khỏi event không? | Chỉ phát event mô tả việc đã xác nhận |
| Pure reducer có side effect không? | Không gọi clock, DB, HTTP, broker hoặc sửa input |
| Rejected có giữ nguyên state không? | Không sinh next state/event |
| Applied có phiên bản nhất quán không? | New version = old + 1; event khớp version |
| Dữ liệu input có được validate không? | Có kiểm tra field, miền số, timestamp và các giá trị không rỗng |
| Object có bất biến theo cấu trúc không? | List/snapshot và nested values được quản lý |
| Test có bao phủ từng cạnh không? | Có case thành công, sai trạng thái, sai dữ liệu, terminal |
| Đã xử lý cập nhật cạnh tranh chưa? | Có version guard/transaction ở persistence |
| Đã xử lý duplicate command/webhook chưa? | Có idempotency key/inbox và policy acknowledgment |
| Event có thể bị mất sau commit không? | Có outbox/recovery hoặc cơ chế đáng tin được thiết kế |
| Đã xác thực nguồn sự kiện không? | Không tin paymentRef/tracking/timestamp từ client |
| Có đường xử lý partial failures không? | Có retry có kiểm soát và reconciliation/compensation |
| Có kế hoạch mở rộng state machine không? | Trả hàng/hoàn tiền/giao từng phần có ranh giới aggregate |

### 19.1. Quy trình thực hiện một lần nữa

~~~mermaid
flowchart TD
    A["Đặc tả trạng thái và invariant"] --> B["Định nghĩa Stage dạng sum type"]
    B --> C["Định nghĩa Command và Event"]
    C --> D["Transition Result: Applied hoặc Rejected"]
    D --> E["Pure reducer trả trạng thái mới"]
    E --> F["Test cạnh hợp lệ và bất hợp lệ"]
    F --> G["Shell: auth, trusted facts, clock"]
    G --> H["Persist với version guard và outbox"]
    H --> I["Consumer idempotent + observability"]
    I --> J["Theo dõi, bổ sung workflow khi domain đổi"]
~~~

### 19.2. Điều cần nhớ về các khái niệm lập trình hàm

**Pure function:** transition quyết định dựa trên ba input đã biết, không tự đọc thế giới ngoài.

**Immutable data:** Order trước và sau là hai giá trị tách biệt; dữ liệu snapshot tránh alias làm state bị đổi ngoài ý muốn.

**Sum type:** Stage, Command và Result mô tả nhiều khả năng **loại trừ nhau**, với dữ liệu đi kèm đúng nhánh.

**Product type:** OrderLine, Paid, Shipped và các record chứa **nhiều trường bắt buộc đồng thời**.

**Higher-order composition / fold:** có thể chạy một chuỗi reducer để mô phỏng tiến trình, dừng ở Result thất bại và tích lũy Events.

**Side effects:** đọc database, xử lý tiền, ghi outbox và phát event nằm ở shell; việc tạo một Event object là tính toán dữ liệu, không phải phát mạng.

**Laws/invariants:** cùng đầu vào cho kết quả tương đương, chuyển thành công tăng version, chuyển bị từ chối giữ nguyên state và các timestamp không đi lùi.

### 19.3. Tổng kết

**Mô hình hóa quy trình đơn hàng bằng kiểu tổng** bắt đầu từ việc coi trạng thái là một **tập hữu hạn những khả năng có nghĩa**, không phải một chuỗi hoặc các cờ boolean độc lập. Một **hàm chuyển trạng thái thuần túy** biến bảng quy tắc kinh doanh thành code có thể kiểm thử: nhận Order, Command và dữ liệu bối cảnh, trả Applied với Order mới và Event, hoặc Rejected với lý do.

Thiết kế ấy giúp **loại bớt trạng thái vô nghĩa, rõ hành động hợp lệ, dễ kiểm thử và dễ thêm trạng thái có kiểm soát**. Nhưng tính đúng đắn của hệ thống không dừng ở compiler: **xác thực thanh toán, version conflict, idempotency, transaction/outbox, dữ liệu ngoài không đáng tin và lỗi phân tán** vẫn cần thiết kế tại ranh giới thực thi.

Khi giữ đúng sự phân biệt **State — Command — Event — Outcome — Effect**, bạn có thể tận dụng tư duy Functional Programming ngay trong một ứng dụng hướng đối tượng: phần lõi dễ suy luận, còn phần tiếp xúc thế giới thực có trách nhiệm, hợp đồng và phép kiểm thử riêng.
