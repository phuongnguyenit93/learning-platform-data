# Phân biệt kiểm soát tác dụng phụ với loại bỏ mọi thay đổi trong hệ thống

Một ngộ nhận phổ biến khi bắt đầu học **Functional Programming** là: “Lập trình hàm không cho phép thay đổi dữ liệu, vì vậy một ứng dụng viết theo phong cách hàm không được phép thay đổi gì cả”. Nếu hiểu như thế, ta sẽ không thể xây dựng ứng dụng đặt hàng, gửi email, lưu hồ sơ, xử lý thanh toán hay cập nhật giao diện. Nhưng **mục tiêu của lập trình hàm không phải đóng băng thế giới**. Mục tiêu là làm cho những thay đổi và sự phụ thuộc vào môi trường **có vị trí, thứ tự và hợp đồng rõ ràng**, để phần logic quan trọng vẫn dễ suy luận, kiểm thử và hợp thành.

Bài học thuộc chương **Trạng thái và tác dụng phụ** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ phân biệt ba câu hỏi thường bị trộn vào nhau:

1. **Một giá trị có thể thay đổi không?** Đây là câu hỏi về dữ liệu bất biến và trạng thái có thể sửa.
2. **Một hàm có làm gì ngoài việc trả kết quả không?** Đây là câu hỏi về hàm thuần và tác dụng phụ.
3. **Hệ thống có thể thay đổi thế giới bên ngoài không?** Đây là câu hỏi về tổ chức và thực thi hiệu ứng — không phải yêu cầu cấm mọi thay đổi.

Sau bài này, bạn cần có khả năng:

- Phân biệt **giá trị trạng thái**, **đột biến trạng thái**, **tác dụng phụ** và **thay đổi trạng thái nghiệp vụ**.
- Thiết kế phép chuyển trạng thái thuần có dạng nhận trạng thái cũ và sự kiện, trả trạng thái mới cùng mô tả việc cần làm.
- Giải thích mô hình **functional core, imperative shell** và vì sao không thể bỏ phần tương tác với thế giới thực.
- Đặt đồng hồ, ngẫu nhiên, I/O và các hàm thực hiện hiệu ứng ở ranh giới rõ ràng.
- Nhận diện giới hạn của tính bất biến, kiểm thử đơn vị thuần, xử lý đồng thời, giao dịch và khả năng chạy lại.
- Đánh giá khi nào dùng phong cách hàm, khi nào dùng cập nhật cục bộ hoặc API có hiệu ứng để giữ thiết kế dễ bảo trì.

## 1. Định nghĩa chính xác: trạng thái khác tác dụng phụ

**Trạng thái** (*state*) là thông tin mô tả một hệ thống tại một thời điểm. Ví dụ, một đơn hàng có tổng tiền `150_000n` xu, trạng thái `"pending"` và phiên bản `4`. Trạng thái có thể được biểu diễn bằng một **giá trị thông thường**: đối tượng, bản ghi, danh sách hoặc kiểu dữ liệu đệ quy.

**Thay đổi trạng thái** (*state transition*) là quan hệ giữa trạng thái trước và sau một sự kiện:

\[
S_{\text{old}} \xrightarrow{\text{event}} S_{\text{new}}
\]

**Đột biến** (*mutation*) là hành động thay đổi một vùng dữ liệu đã tồn tại, ví dụ gán `order.status = "paid"` hoặc thêm phần tử trực tiếp vào một mảng. Đột biến có thể chỉ xảy ra ở một biến cục bộ, hoặc ảnh hưởng tới dữ liệu được nhiều nơi cùng giữ tham chiếu.

**Tác dụng phụ** (*side effect*) trong ngữ cảnh thiết kế hàm là hành vi có thể quan sát ở bên ngoài kết quả trả về, chẳng hạn thay đổi trạng thái dùng chung, ghi tệp, gửi mạng, ghi log hoặc thay đổi dữ liệu lưu trữ. **Đọc** đồng hồ, nguồn ngẫu nhiên hoặc trạng thái toàn cục có thể không sửa gì, nhưng tạo **phụ thuộc ẩn** khiến kết quả không chỉ được quyết định bởi tham số; vì vậy cũng liên quan trực tiếp đến tính thuần.

| Tình huống | Có biểu diễn trạng thái? | Có tác dụng phụ quan sát từ bên ngoài? |
| --- | --- | --- |
| Tính giá mới từ giá cũ và tỷ lệ thuế truyền vào | Có dữ liệu đầu vào/đầu ra | Không, nếu hàm thuần |
| Tạo một đối tượng đơn hàng mới với `status: "paid"` | Có trạng thái mới | Không, nếu chỉ trả đối tượng mới |
| Sửa đối tượng đơn hàng mà nơi khác cũng đang giữ | Có đột biến | Có thể có, vì nơi khác thấy thay đổi |
| Gọi API lưu đơn hàng | Có thể cập nhật trạng thái hệ thống | Có |
| Gọi `console.log` trong một hàm tính thuế | Không nhất thiết đổi dữ liệu nghiệp vụ | Có |
| Đọc `Date.now()` để quyết định hết hạn | Không nhất thiết ghi dữ liệu | Có phụ thuộc môi trường, không thuần theo đầu vào tường minh |

Điểm mấu chốt: **“Có trạng thái” không đồng nghĩa “có tác dụng phụ”, và “không sửa biến đầu vào” không đủ để khẳng định hàm thuần.**

## 2. Hệ thống vẫn thay đổi khi phần logic được viết thuần

Giả sử trạng thái đơn hàng ban đầu là:

~~~ts
type SimpleOrder = Readonly<{
  id: string;
  status: "pending" | "paid";
}>;

const before: SimpleOrder = {
  id: "O-42",
  status: "pending",
};

function markPaid(order: SimpleOrder): SimpleOrder {
  return { ...order, status: "paid" };
}

const after = markPaid(before);

console.assert(before.status === "pending");
console.assert(after.status === "paid");
~~~

`markPaid` không thay đổi đối tượng `before`; nó **tạo giá trị biểu diễn trạng thái mới**. Tuy nhiên, sự khác nhau giữa `before` và `after` vẫn diễn tả một **thay đổi nghiệp vụ thực sự**: đơn hàng đã được đánh dấu thanh toán trong kết quả tính toán.

Ta có thể mô tả:

\[
\operatorname{update} : S \times I \rightarrow S
\]

Ở đây `S` là kiểu trạng thái, `I` là dữ liệu đầu vào hoặc sự kiện. Với cùng `S` và `I` ổn định, một hàm thuần trả cùng kết quả và không tác động tới bên ngoài.

Nếu hệ thống cần lưu trạng thái mới, **một lớp khác phải thực hiện việc ghi**. Vì vậy:

~~~text
Trạng thái cũ + dữ liệu mới
            │
            ▼
     Hàm chuyển trạng thái
            │
            ▼
      Trạng thái mới
            │
            ▼
   Lớp điều phối thực hiện lưu
            │
            ▼
     Hệ thống bên ngoài thay đổi
~~~

Chỉ có bước **lưu** mới là hiệu ứng I/O. Phần tính trạng thái mới có thể thuần và được kiểm tra không cần database. Đó là **kiểm soát nơi xảy ra thay đổi**, chứ không phải loại bỏ thay đổi.

## 3. Hàm thuần và tính thay thế được bằng giá trị

Một hàm thường được gọi là **thuần** khi kết quả do các đầu vào xác định và khi gọi nó không tạo tác dụng phụ quan sát được. Ví dụ:

~~~ts
function addFeeCents(
  subtotalCents: bigint,
  feeCents: bigint
): bigint {
  return subtotalCents + feeCents;
}

console.assert(addFeeCents(12_000n, 500n) === 12_500n);
~~~

Hàm này không đọc đồng hồ, biến toàn cục hay kết quả API; nó cũng không ghi dữ liệu ra ngoài. Do vậy, trong một ngữ cảnh sử dụng giá trị thông thường, biểu thức `addFeeCents(12_000n, 500n)` có thể được thay bằng `12_500n` mà không làm đổi ý nghĩa chương trình. Đó là trực giác của **tính trong suốt tham chiếu** (*referential transparency*).

Ngược lại:

~~~ts
let calls = 0;

function addFeeTracked(
  subtotalCents: bigint,
  feeCents: bigint
): bigint {
  calls += 1;
  return subtotalCents + feeCents;
}

addFeeTracked(12_000n, 500n); // calls = 1
addFeeTracked(12_000n, 500n); // calls = 2
~~~

Hai lần gọi trả cùng tiền nhưng chương trình còn quan sát được `calls`. Không thể thay lời gọi bằng hằng số mà giữ nguyên mọi hành vi. Tương tự, một hàm chỉ đọc `Date.now()` có thể không ghi trạng thái, nhưng thời điểm hiện tại là **đầu vào ẩn** khiến phép tính không xác định chỉ từ các tham số đã khai báo.

**Lưu ý về phạm vi:** việc nói một hàm thuần thường giả định đầu vào hợp lệ, dữ liệu không bị người khác sửa giữa quá trình tính, và không có hiệu ứng/ngoại lệ không được mô tả. Với JavaScript/TypeScript, chỉ nhìn thấy từ khóa `const` hoặc kiểu `Readonly<T>` chưa chứng minh những điều kiện này.

## 4. Một phép chuyển trạng thái thuần có thể trả cả kế hoạch hiệu ứng

Trong ứng dụng thực tế, thay đổi trạng thái thường kéo theo việc cần làm: đánh dấu đơn hàng đã thanh toán, gửi biên nhận, tạo sự kiện kiểm toán. Ta có thể tách **quyết định** khỏi **thực thi** bằng một hàm thuần trả về:

\[
\operatorname{decide} :
S \times E \rightarrow
\operatorname{Result}(S' \times \operatorname{Commands}, Error)
\]

Trong đó:

- `S` là trạng thái hiện tại.
- `E` là sự kiện hoặc đầu vào đã xác thực.
- `S'` là trạng thái đề xuất sau xử lý.
- `Commands` là **dữ liệu mô tả những hiệu ứng cần thực hiện**, chưa phải lời gọi I/O.
- `Error` là lý do quy tắc nghiệp vụ không thể áp dụng.

### 4.1. Các kiểu dữ liệu

~~~ts
type OrderStatus = "pending" | "paid";

type Order = Readonly<{
  id: string;
  status: OrderStatus;
  totalCents: bigint;
  version: number;
  paymentId?: string;
}>;

type PaymentCaptured = Readonly<{
  kind: "payment-captured";
  paymentId: string;
  amountCents: bigint;
}>;

type EffectCommand = Readonly<{
  kind: "enqueue-receipt";
  orderId: string;
  paymentId: string;
}>;

type Decision =
  | Readonly<{
      ok: true;
      order: Order;
      commands: readonly EffectCommand[];
    }>
  | Readonly<{
      ok: false;
      error:
        | "INVALID_AMOUNT"
        | "ALREADY_PAID_WITH_ANOTHER_PAYMENT";
    }>;
~~~

Các kiểu thể hiện rõ **điều gì có thể xảy ra**. `PaymentCaptured` là thông tin đầu vào đã biết; `EffectCommand` chỉ mô tả ý định xếp hàng gửi biên nhận. Không có hàm `sendEmail` hay `saveOrder` bên trong các kiểu này.

### 4.2. Quyết định nghiệp vụ mà không chạm I/O

~~~ts
function decideCapturedPayment(
  order: Order,
  event: PaymentCaptured
): Decision {
  if (event.amountCents !== order.totalCents) {
    return { ok: false, error: "INVALID_AMOUNT" };
  }

  if (order.status === "paid") {
    // Sự kiện cùng paymentId đến lại: không tạo việc mới.
    if (order.paymentId === event.paymentId) {
      return { ok: true, order, commands: [] };
    }
    return {
      ok: false,
      error: "ALREADY_PAID_WITH_ANOTHER_PAYMENT",
    };
  }

  return {
    ok: true,
    order: {
      ...order,
      status: "paid",
      paymentId: event.paymentId,
      version: order.version + 1,
    },
    commands: [{
      kind: "enqueue-receipt",
      orderId: order.id,
      paymentId: event.paymentId,
    }],
  };
}

const initial: Order = {
  id: "O-42",
  status: "pending",
  totalCents: 12_500n,
  version: 4,
};

const event: PaymentCaptured = {
  kind: "payment-captured",
  paymentId: "P-9",
  amountCents: 12_500n,
};

const decision = decideCapturedPayment(initial, event);
console.assert(decision.ok);
if (decision.ok) {
  console.assert(initial.status === "pending");
  console.assert(decision.order.status === "paid");
  console.assert(decision.order.version === 5);
  console.assert(decision.commands.length === 1);
}
~~~

Ở đây một **thay đổi trạng thái nghiệp vụ** đã được tính đầy đủ, nhưng chưa có hàng nào được ghi vào database và chưa có email nào được gửi. Khi nhận cùng sự kiện lần nữa trên **trạng thái đã được cập nhật**, hàm trả trạng thái cũ và danh sách lệnh rỗng:

~~~ts
if (decision.ok) {
  const repeated = decideCapturedPayment(decision.order, event);
  console.assert(repeated.ok);
  if (repeated.ok) {
    console.assert(repeated.order.version === 5);
    console.assert(repeated.commands.length === 0);
  }
}
~~~

Điều này giúp diễn đạt quy tắc **không đề xuất gửi biên nhận lần thứ hai** khi nhận trùng cùng `paymentId`. Nhưng đây mới là tính idempotent **ở mức quyết định dựa trên trạng thái đã cập nhật**; bản thân nó chưa bảo đảm hệ thống ngoài thực tế xử lý trùng thông điệp an toàn khi nhiều tiến trình cùng chạy.

### 4.3. Vì sao lệnh gửi biên nhận vẫn là dữ liệu?

Giá trị:

~~~ts
const command: EffectCommand = {
  kind: "enqueue-receipt",
  orderId: "O-42",
  paymentId: "P-9",
};
~~~

chỉ chứa **mô tả việc cần thực hiện**. Nó không gửi email, không ghi log, không mở kết nối. Tạo và kiểm tra một `EffectCommand` có thể thuần như tạo bất kỳ đối tượng bất biến nào.

**Mô tả hiệu ứng không đồng nghĩa thực thi hiệu ứng.** Một lớp điều phối, worker hoặc bộ thông dịch (*interpreter*) phải lấy lệnh này và quyết định khi nào, bằng cách nào, với chính sách lỗi gì để thực thi nó.

## 5. Functional core và imperative shell

Một kiến trúc thường dùng là **functional core, imperative shell**:

- **Functional core** (lõi hàm): nhận những giá trị đã có, tính toán quy tắc và trả kết quả/trạng thái mới/lệnh dự kiến.
- **Imperative shell** (lớp bao mệnh lệnh): giao tiếp với database, mạng, đồng hồ, người dùng và hệ thống thông điệp; kiểm soát thứ tự, lỗi và vòng đời tài nguyên.

~~~mermaid
flowchart TD
    A["HTTP / Event / Scheduler"] --> B["Shell: xác thực và đọc dữ liệu"]
    B --> C["Core: quyết định thuần"]
    C --> D{"Kết quả?"}
    D -- "Lỗi nghiệp vụ" --> E["Shell: trả lỗi có kiểu"]
    D -- "Thành công" --> F["Shell: commit trạng thái và lệnh"]
    F --> G["DB / Outbox / Message broker"]
    G --> H["Worker thực thi lệnh và xử lý retry"]
~~~

Đây là cách **đẩy các hiệu ứng ra ranh giới** để phần quy tắc được dùng lại và kiểm thử độc lập. Nhưng cần tránh hiểu rằng phần shell là “mã không quan trọng”: chính shell phải bảo đảm giao dịch, phân quyền, timeout, retry, hủy, logging và những tính chất vận hành khác.

### 5.1. Lớp điều phối thực sự ghi dữ liệu

Giả sử hệ thống cung cấp các thao tác:

~~~ts
type PersistencePorts = Readonly<{
  loadOrder: (id: string) => Promise<Order | null>;
  commitWithOutbox: (
    expectedVersion: number,
    next: Order,
    commands: readonly EffectCommand[]
  ) => Promise<"committed" | "conflict">;
}>;

type HandlePaymentResult =
  | "committed"
  | "already-handled"
  | "not-found"
  | "invalid-event"
  | "version-conflict";

async function handlePaymentCaptured(
  orderId: string,
  event: PaymentCaptured,
  ports: PersistencePorts
): Promise<HandlePaymentResult> {
  const previous = await ports.loadOrder(orderId);
  if (previous === null) return "not-found";

  const decision = decideCapturedPayment(previous, event);
  if (!decision.ok) return "invalid-event";
  if (decision.order === previous && decision.commands.length === 0) {
    return "already-handled";
  }

  const saved = await ports.commitWithOutbox(
    previous.version,
    decision.order,
    decision.commands
  );
  return saved === "committed"
    ? "committed"
    : "version-conflict";
}
~~~

Đây là phần **không thuần**: `loadOrder` và `commitWithOutbox` tương tác với bên ngoài. Tên `commitWithOutbox` biểu thị một **yêu cầu hợp đồng**: lớp lưu trữ phải cập nhật phiên bản đơn hàng và ghi lệnh vào outbox **trong cùng giao dịch bền vững**, hoặc trả về xung đột phiên bản. TypeScript **không thể tự bảo đảm** điều kiện ấy; triển khai lưu trữ phải thực hiện và được kiểm thử tích hợp.

Việc dùng `expectedVersion` cho phép phát hiện khi hai tiến trình cùng đọc một phiên bản nhưng cùng muốn cập nhật. Nếu commit thất bại vì xung đột, lớp điều phối có thể tải lại, đánh giá lại quyết định và thử theo một chính sách có giới hạn. Nó không được âm thầm ghi đè trạng thái mới hơn.

Việc gửi email có thể do worker đọc outbox thực hiện sau. Khi gửi thất bại, worker có thể retry; muốn tránh email trùng, hệ thống cần **khóa định danh, cơ chế deduplication hoặc tính idempotent ở phía nhận** tùy khả năng hạ tầng. “Ghi cùng giao dịch” giải quyết khoảng trống giữa lưu đơn và lưu **ý định gửi**, không tự cung cấp exactly-once delivery trên mạng.

### 5.2. Ai quyết định lúc nào hiệu ứng xảy ra?

Lõi thuần có thể quyết định **cần** ghi lệnh `enqueue-receipt`. Shell quyết định:

- Kiểm tra phân quyền ở đâu và dữ liệu nào được tin cậy.
- Tải phiên bản trạng thái hiện tại thế nào.
- Thứ tự commit, phát thông điệp và trả phản hồi.
- Nếu I/O thất bại, thực hiện retry, rollback, cảnh báo hoặc bù trừ ra sao.
- Bao lâu sau cần xử lý outbox, làm thế nào phát hiện công việc đã thực hiện.

Sự phân chia này không làm giảm nhu cầu thiết kế vận hành; nó **phân biệt quyết định nghiệp vụ với cơ chế tác động tới thế giới thật**.

## 6. Đưa đồng hồ, ngẫu nhiên và cấu hình thành dữ liệu đầu vào

Một phụ thuộc ẩn điển hình là **thời điểm hiện tại**:

~~~ts
function isExpiredImplicit(expiresAtMs: number): boolean {
  return Date.now() >= expiresAtMs;
}
~~~

Cùng `expiresAtMs`, kết quả có thể khác ở hai lần gọi. Ta có thể đưa thời điểm thành đầu vào tường minh:

~~~ts
function isExpiredAt(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}

console.assert(isExpiredAt(5000, 4999) === false);
console.assert(isExpiredAt(5000, 5000) === true);
~~~

Ở lớp ngoài, ta lấy một **snapshot của thời điểm**:

~~~ts
const nowMs = Date.now(); // Thực hiện tại ranh giới.
const expired = isExpiredAt(5000, nowMs);
~~~

Tương tự, nếu cần chọn biến thể thử nghiệm, lõi có thể nhận một `bucket` đã xác thực trong khoảng `0..99` thay vì tự gọi `Math.random()`. Nếu cần tính thuế hoặc phí, lõi nhận **chính sách đã đọc và xác thực**, thay vì tự đọc biến môi trường hay gọi dịch vụ cấu hình ở mọi hàm.

Việc chuyển phụ thuộc ra tham số giúp kiểm thử dễ tái hiện, nhưng không tự giải quyết tất cả vấn đề: **cấu hình có thể đổi giữa lúc tính và lúc ghi**, đồng hồ giữa các máy có thể không đồng bộ, hoặc một chính sách có thể được cập nhật trong khi đang xử lý. Đó là vấn đề về **phiên bản dữ liệu và tính nhất quán**, không thể giải bằng một hàm thuần riêng lẻ.

### Truyền khả năng I/O khác với truyền giá trị

~~~ts
type Clock = Readonly<{ now: () => number }>;

function expiredUsingClock(
  expiresAtMs: number,
  clock: Clock
): boolean {
  return clock.now() >= expiresAtMs;
}
~~~

`Clock` giúp **đưa dependency ra công khai và dễ mô phỏng** trong kiểm thử, nhưng `expiredUsingClock` vẫn gọi một khả năng đọc môi trường; nếu `clock.now()` trả các giá trị khác nhau, lời gọi không xác định chỉ từ đối số `expiresAtMs`. Muốn phần lõi thật sự là một phép biến đổi giá trị cố định, hãy lấy `nowMs` tại ranh giới rồi **truyền giá trị thời điểm** vào lõi.

Dependency injection cải thiện khả năng thay thế và kiểm thử; nó **không tự chứng minh tính thuần** của hàm sử dụng dependency.

## 7. Bất biến dữ liệu không phải lệnh cấm mọi phép gán

Một biến cục bộ có thể được cập nhật trong khi tính toán mà không tạo hiệu ứng quan sát được từ bên ngoài:

~~~ts
function sumLocal(values: readonly bigint[]): bigint {
  let total = 0n;
  for (const value of values) {
    total += value;
  }
  return total;
}

console.assert(sumLocal([2n, 3n, 5n]) === 10n);
~~~

Ở ví dụ này, `total` chỉ tồn tại trong phạm vi hàm. Không có tham chiếu ra ngoài cho phép nơi khác đọc/ghi `total`; kết quả chỉ phụ thuộc vào mảng số ổn định đầu vào. Vì thế, cách sử dụng biến tạm cục bộ **không làm hàm mất tính thuần** theo hành vi quan sát được.

Ngược lại:

~~~ts
const sharedTotals: bigint[] = [];

function sumWithSharedEffect(values: readonly bigint[]): bigint {
  const total = values.reduce((a, b) => a + b, 0n);
  sharedTotals.push(total); // Thay đổi dữ liệu có thể thấy từ ngoài.
  return total;
}
~~~

Hàm thứ hai có tác dụng phụ vì mọi nơi giữ `sharedTotals` đều có thể quan sát việc thêm phần tử.

### Sao chép nông và tham chiếu dùng chung

~~~ts
type Cart = Readonly<{
  items: readonly Readonly<{ sku: string; quantity: number }>[];
}>;

function appendItem(
  cart: Cart,
  item: Readonly<{ sku: string; quantity: number }>
): Cart {
  return {
    ...cart,
    items: [...cart.items, item],
  };
}
~~~

`appendItem` tạo một đối tượng giỏ hàng mới và một mảng mới, không gọi `push` lên mảng đầu vào. Nhưng **spread chỉ sao chép nông**, các đối tượng phần tử cũ vẫn được chia sẻ tham chiếu. `Readonly<T>` trong TypeScript chủ yếu được kiểm tra ở mức kiểu; nó **không đóng băng đối tượng tại runtime**, và không tự bảo đảm các tham chiếu lồng nhau không bị mã khác sửa.

Khi giá trị cần được giữ ổn định qua nhiều bước, hãy thống nhất **quyền sở hữu dữ liệu**, xác thực dữ liệu đầu vào, tạo snapshot ở điểm cần thiết hoặc dùng cấu trúc bất biến phù hợp. Không nên clone sâu toàn bộ dữ liệu một cách máy móc: chi phí bộ nhớ, sao chép và tính rõ ràng cũng là những yếu tố thiết kế.

## 8. Mô tả hiệu ứng bằng giá trị không giống trì hoãn bằng thunk

Có ít nhất hai cách phổ biến để tách **mô tả** khỏi **thực thi**:

1. Tạo **dữ liệu mô tả lệnh** (`EffectCommand`). Lớp thực thi phải giải mã lệnh.
2. Tạo **một hàm chưa chạy** (thunk hoặc Task), khi gọi mới thực hiện công việc.

Ví dụ Task tối giản:

~~~ts
type Task<A> = () => Promise<A>;

function makeSaveTask(
  order: Order,
  save: (value: Order) => Promise<void>
): Task<void> {
  return () => save(order);
}

const calls: string[] = [];
const fakeSave = async (value: Order): Promise<void> => {
  calls.push("saved " + value.id);
};

const task = makeSaveTask(initial, fakeSave);
console.assert(calls.length === 0);

async function runTaskDemo(): Promise<void> {
  await task();
  console.assert(calls.join(",") === "saved O-42");
}

void runTaskDemo();
~~~

`makeSaveTask` chỉ tạo một hàm giữ `order` và `save`. Gọi `task()` mới thực hiện `save(order)`. Tuy nhiên:

- **Task đã được mô tả không có nghĩa hiệu ứng chắc chắn sẽ chạy**; phải có nơi gọi Task.
- Gọi `task()` nhiều lần có thể ghi nhiều lần, trừ khi API bên dưới có cơ chế chống trùng.
- Task có thể đóng trên các tham chiếu bị sửa ngoài ý muốn; muốn suy luận về dữ liệu ổn định cần quản lý quyền sở hữu.
- Một lời gọi `async` bắt đầu phần thân ngay khi được gọi (cho tới `await` đầu tiên), còn executor của `new Promise(...)` chạy khi Promise được tạo. **Promise không mặc nhiên là mô tả công việc lười.**

Khác với Task, `EffectCommand` là **dữ liệu tuần tự hóa được** nếu các trường của nó là dữ liệu thông thường. Điều đó có thể hữu ích để lưu vào outbox và phục hồi công việc. Nhưng một command không tự biết **cách** thực thi; cần bộ giải mã và hợp đồng cho lỗi.

**Cả hai cách đều nhằm kiểm soát thời điểm và cách thực thi, không xóa bỏ tác dụng phụ.**

## 9. Phân biệt lỗi thuần, ngoại lệ và lỗi I/O

Trong lõi thuần, lỗi nghiệp vụ dự kiến nên được biểu diễn thành một kết quả rõ kiểu khi phù hợp:

~~~ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function requirePositiveAmount(
  amountCents: bigint
): Result<bigint, "NON_POSITIVE_AMOUNT"> {
  return amountCents > 0n
    ? { ok: true, value: amountCents }
    : { ok: false, error: "NON_POSITIVE_AMOUNT" };
}

console.assert(requirePositiveAmount(5n).ok);
console.assert(!requirePositiveAmount(0n).ok);
~~~

Nhưng lớp ngoài có thể gặp lỗi không phải do đầu vào nghiệp vụ: database timeout, mạng bị ngắt, xung đột phiên bản, dịch vụ từ chối yêu cầu hoặc hệ thống hết tài nguyên. Những lỗi này có thể xuất hiện dưới dạng Promise rejection, exception hoặc giá trị lỗi trả về từ API.

Điều quan trọng là **không đánh đồng**:

- `InvalidAmount`: đầu vào không hợp lệ.
- `OrderNotFound`: trạng thái nghiệp vụ không tồn tại.
- `VersionConflict`: trạng thái đã đổi so với snapshot dùng để quyết định.
- `DatabaseUnavailable`: hạ tầng không phục vụ yêu cầu.

Chúng dẫn tới các quyết định khác nhau: yêu cầu người dùng sửa dữ liệu, thông báo không tìm thấy, tải lại và tính lại, hay retry có giới hạn. Nếu chỉ trả `false` cho mọi thất bại, khó biết điều gì đã xảy ra và dễ retry sai loại công việc.

Ngoài ra, một callback trong `map`, `flatMap` hoặc `reduce` **có thể ném ngoại lệ**. Dù các thao tác này thường được dùng trong phong cách hàm, tên phương thức không đảm bảo callback thuần, không ném lỗi hoặc không sửa trạng thái dùng chung.

## 10. Kiểm soát hiệu ứng trong xử lý đồng thời

Khi nhiều thao tác cùng muốn thay đổi một dữ liệu, việc phần quyết định là hàm thuần **không tự giải quyết xung đột**.

Giả sử hai request cùng đọc:

~~~text
Order version = 4, status = pending
         /                       \
        /                         \
  Request A                    Request B
  đọc v4                       đọc v4
  tính trạng thái v5           tính trạng thái v5
        \                         /
         \                       /
     Cả hai cố ghi lên cùng đơn hàng
~~~

Nếu không kiểm tra phiên bản hoặc không có giao dịch phù hợp, hai request có thể tạo **cùng một thay đổi** và phát lệnh gửi biên nhận hai lần. Lõi thuần sẽ cho cùng quyết định với cùng đầu vào; đó là điều tốt cho suy luận, nhưng không phải cơ chế đồng bộ hóa.

Các kỹ thuật thường phải kết hợp:

- **Optimistic concurrency control:** ghi chỉ khi phiên bản hiện tại vẫn bằng `expectedVersion`.
- **Ràng buộc duy nhất:** chặn hai bản ghi cùng `paymentId` hoặc cùng khóa nghiệp vụ khi phù hợp.
- **Giao dịch:** cập nhật các bản ghi liên quan một cách nguyên tử trong phạm vi hệ lưu trữ hỗ trợ.
- **Transactional outbox:** lưu thay đổi trạng thái cùng ý định phát thông điệp, để worker có thể tiếp tục sau lỗi.
- **Idempotency key và deduplication:** nhận biết thao tác đã xử lý khi request được gửi lại.
- **Retry có giới hạn:** chỉ thử lại với điều kiện phù hợp; không mặc nhiên retry mọi loại lỗi.

**Tính bất biến của một đối tượng trong bộ nhớ và tính nhất quán của dữ liệu phân tán là hai vấn đề khác nhau.** Cần thiết kế và kiểm thử ở cả hai mức.

### Idempotent không đồng nghĩa “mạng chỉ gọi đúng một lần”

Một API idempotent có thể được gọi lại nhiều lần nhưng trạng thái cuối cùng có **cùng hiệu quả nghiệp vụ** như gọi một lần, trong phạm vi khóa và chính sách được xác định. Điều này không bảo đảm bên gửi hoặc mạng sẽ chỉ thực hiện một request.

Ví dụ, một worker có thể gửi email rồi mất kết nối trước khi ghi nhận đã gửi; lần retry có thể gửi lại. Nếu yêu cầu mạnh về không trùng, phải dùng tính năng deduplication hoặc idempotency tương ứng ở tầng thực hiện/đích nhận. Câu lệnh `decideCapturedPayment` thuần **không thể tự cung cấp exactly-once delivery**.

## 11. Event sourcing và reducer: tái tạo trạng thái bằng phép gấp

Một cách nhìn phù hợp với tư duy hàm là: **trạng thái được tính từ trạng thái ban đầu và một chuỗi sự kiện**.

\[
S_n =
\operatorname{foldl}(\operatorname{reduce},S_0,[e_1,e_2,\dots,e_n])
\]

Nếu `reduce` thuần và sự kiện có dữ liệu đầy đủ, **replay** cùng một chuỗi sự kiện theo cùng thứ tự có thể tạo cùng trạng thái kết quả.

Ví dụ nhỏ:

~~~ts
type CounterEvent =
  | Readonly<{ kind: "increment"; amount: bigint }>
  | Readonly<{ kind: "reset" }>;

function reduceCounter(
  count: bigint,
  event: CounterEvent
): bigint {
  switch (event.kind) {
    case "increment":
      return count + event.amount;
    case "reset":
      return 0n;
  }
}

const history: readonly CounterEvent[] = [
  { kind: "increment", amount: 3n },
  { kind: "increment", amount: 2n },
  { kind: "reset" },
  { kind: "increment", amount: 7n },
];

const finalCount = history.reduce(reduceCounter, 0n);
console.assert(finalCount === 7n);
~~~

`reduceCounter` chỉ chuyển các giá trị, không ghi hay đọc bên ngoài. Nhưng **lưu trữ lịch sử sự kiện, bảo đảm thứ tự, chống trùng, kiểm soát phiên bản và phát sự kiện** vẫn là các hiệu ứng ở ranh giới.

Không phải mọi hệ thống đều cần event sourcing; đôi khi chỉ cần lưu trạng thái hiện tại cùng phiên bản. Replay cũng đòi hỏi chú ý tới **phiên bản quy tắc nghiệp vụ và dữ liệu tham chiếu**. Nếu reducer âm thầm đọc thuế suất hiện tại hoặc đồng hồ thực, phát lại lịch sử có thể cho kết quả khác; các dữ kiện cần thiết phải được cố định hoặc quản lý theo chính sách phiên bản.

## 12. Tác dụng phụ của ghi log và quan sát hệ thống

Logging, metrics và tracing rất hữu ích trong sản phẩm, nhưng ở mức hàm, chúng là **tương tác với bên ngoài kết quả trả về**:

~~~ts
function calculateDiscountWithLog(
  total: bigint,
  discount: bigint
): bigint {
  console.log("calculating discount");
  return total - discount;
}
~~~

Nếu muốn lõi vẫn thuần, có thể tạo **thông tin chẩn đoán** như dữ liệu và để shell quyết định ghi log:

~~~ts
type Calculation = Readonly<{
  remainingCents: bigint;
  diagnostics: readonly string[];
}>;

function calculateDiscount(
  total: bigint,
  discount: bigint
): Calculation {
  return {
    remainingCents: total - discount,
    diagnostics: ["Discount calculated"],
  };
}

const calculated = calculateDiscount(10_000n, 1_500n);
console.assert(calculated.remainingCents === 8_500n);

// Ở ranh giới I/O:
for (const message of calculated.diagnostics) {
  console.log(message);
}
~~~

Không nhất thiết trả mọi log từ mọi hàm trong sản phẩm. Ví dụ chỉ minh họa **quyết định chẩn đoán và thực thi ghi** có thể tách nhau. Trong hệ thống thật, yêu cầu quan sát có thể cần correlation ID, trace context, mức log, giới hạn dữ liệu nhạy cảm và phân bổ tài nguyên; một số log vận hành nên được ghi trực tiếp ở shell.

### Tại sao “đẩy log ra ngoài” không nên làm máy móc?

Trả về một mảng lớn chứa mọi sự kiện chẩn đoán có thể tốn bộ nhớ hơn ghi streaming; một luồng có thể bị dừng trước khi log được phát; nhiều yêu cầu đồng thời còn cần cơ chế gom và đánh thứ tự. Hãy tách logic nghiệp vụ cần suy luận khỏi chi tiết observability, nhưng **không hy sinh yêu cầu vận hành chỉ để giữ toàn bộ chương trình có vẻ thuần**.

## 13. Thử nghiệm: kiểm tra quyết định thuần và kiểm thử hiệu ứng riêng

Phân tách core/shell giúp có **hai loại kiểm thử với mục đích khác nhau**.

### 13.1. Kiểm thử core bằng giá trị cố định

~~~ts
const pendingOrder: Order = {
  id: "O-100",
  status: "pending",
  totalCents: 9_000n,
  version: 3,
};

const paidEvent: PaymentCaptured = {
  kind: "payment-captured",
  paymentId: "P-100",
  amountCents: 9_000n,
};

const accepted = decideCapturedPayment(pendingOrder, paidEvent);
console.assert(accepted.ok);
if (accepted.ok) {
  console.assert(pendingOrder.status === "pending");
  console.assert(accepted.order.version === 4);
  console.assert(accepted.commands.length === 1);

  const duplicate = decideCapturedPayment(accepted.order, paidEvent);
  console.assert(duplicate.ok);
  if (duplicate.ok) {
    console.assert(duplicate.commands.length === 0);
  }
}

const wrongAmount = decideCapturedPayment(pendingOrder, {
  ...paidEvent,
  amountCents: 8_000n,
});
console.assert(!wrongAmount.ok &&
  wrongAmount.error === "INVALID_AMOUNT");
~~~

Không cần database hoặc email để kiểm thử phần quyết định. Những trường hợp cần thêm: đơn hàng đã thanh toán với `paymentId` khác, số tiền âm, phiên bản ngoài miền cho phép, dữ liệu chứa tham chiếu bị sửa và các ràng buộc nghiệp vụ khác. Hãy xác định đầu vào nào đã được xác thực trước khi vào lõi.

### 13.2. Kiểm thử shell bằng dependency giả

~~~ts
const saved: string[] = [];

const fakePorts: PersistencePorts = {
  loadOrder: async (id) =>
    id === "O-100" ? pendingOrder : null,
  commitWithOutbox: async (expectedVersion, next, commands) => {
    saved.push(
      expectedVersion + ":" + next.version + ":" + commands.length
    );
    return "committed";
  },
};

async function testShell(): Promise<void> {
  const result = await handlePaymentCaptured(
    "O-100",
    paidEvent,
    fakePorts
  );
  console.assert(result === "committed");
  console.assert(saved.join("|") === "3:4:1");
}

void testShell();
~~~

Kiểm thử này xác nhận **lớp điều phối gọi các port với dữ liệu dự kiến**. Nó **không chứng minh** database thật ghi nguyên tử, outbox được đọc đúng, hay email không bị gửi trùng. Những điều đó cần **kiểm thử tích hợp** hoặc kiểm thử hệ thống với hạ tầng thực tế/được mô phỏng đủ mức.

### 13.3. Những thuộc tính đáng kiểm tra

- **Đầu vào cũ không đổi:** quyết định không sửa đối tượng đã được truyền vào.
- **Tính xác định:** cùng trạng thái và cùng sự kiện hợp lệ cho kết quả tương đương.
- **Tính idempotent ở mức quyết định:** sự kiện trùng đã áp dụng không sinh thêm lệnh.
- **Không gửi nếu quyết định lỗi:** shell không thực hiện commit khi core trả lỗi.
- **Xung đột phiên bản không bị ghi đè:** shell trả về hoặc xử lý `version-conflict` theo hợp đồng.
- **Lỗi hạ tầng tách khỏi lỗi nghiệp vụ:** Promise rejection, timeout và mất kết nối được xử lý riêng.
- **Lệnh không bị mất hoặc nhân đôi do giao dịch:** cần kiểm thử triển khai outbox, dedup và retry.

## 14. Tác dụng phụ bị trì hoãn làm thay đổi thứ tự quan sát

Một phép tính được **tạo** và một phép tính được **chạy** là hai thời điểm khác nhau. Nếu đóng gói hiệu ứng trong thunk hoặc Task, việc tạo giá trị không làm hiệu ứng tự chạy:

~~~ts
const events: string[] = [];

const deferred = (): number => {
  events.push("ran");
  return 42;
};

console.assert(events.length === 0);
const answer = deferred();
console.assert(answer === 42);
console.assert(events.join(",") === "ran");
~~~

Đặc tính đó giúp **kiểm soát** hiệu ứng, nhưng cũng đặt ra trách nhiệm: ai chạy Task, chạy bao nhiêu lần, có hủy không và nếu quên chạy thì điều gì xảy ra?

Một pipeline lazy có thể chỉ xử lý **một phần** dữ liệu, nghĩa là callback ghi log hoặc ghi database đặt bên trong có thể không chạy hết. Vì vậy, **không nên cài đặt hành động bắt buộc bằng cách hy vọng một iterator hoặc pipeline sẽ luôn được tiêu thụ tới cuối**.

### Thứ tự không phải chi tiết trang trí

Với các bước I/O, thứ tự có thể là một phần của nghiệp vụ:

~~~text
Xác thực → tính quyết định → commit → phát thông điệp
~~~

Không thể tùy ý đổi thành:

~~~text
Phát thông điệp → commit → xác thực
~~~

vì có thể gửi xác nhận cho một đơn chưa thực sự được lưu. Mặt khác, **commit rồi gửi email trực tiếp** cũng có khoảng trống nếu tiến trình chết giữa hai bước. Đó là lý do mô hình outbox hoặc cơ chế tương đương có thể hữu ích.

Quy luật hợp thành của hàm thuần và luật Monad hỗ trợ **thay đổi cách nhóm phép tính trong phạm vi ngữ nghĩa đã xác định**, nhưng không cấp quyền đổi thứ tự I/O tùy ý. Khi diễn giải hiệu ứng, phải xác định loại tương đương được cam kết: chỉ kết quả cuối, cả lỗi, hay cả thứ tự và số lần hiệu ứng.

## 15. Khi nào nên chọn tính thuần, khi nào chấp nhận cập nhật có kiểm soát?

| Quyết định | Khi có lợi | Đánh đổi và giới hạn |
| --- | --- | --- |
| Tính trạng thái mới bằng hàm thuần | Quy tắc nghiệp vụ phức tạp, cần kiểm thử và phát lại | Có thể cần cấp phát giá trị mới, quản lý dữ liệu bất biến |
| Dùng biến cục bộ và cập nhật nội bộ | Tổng hợp dữ liệu lớn, thuật toán hiệu năng cao | Phải tránh rò tham chiếu và thay đổi đầu vào dùng chung |
| Dùng `Readonly` hoặc cấu trúc bất biến | Giảm thay đổi ngoài ý muốn, dễ suy luận | `Readonly` không tự bảo đảm bất biến runtime/deep |
| Truyền thời gian/chính sách như giá trị | Kết quả tái hiện được, dễ kiểm thử | Cần quản lý snapshot và phiên bản dữ liệu |
| Inject interface I/O | Dễ thay triển khai, kiểm thử shell | Hàm gọi I/O vẫn có hiệu ứng |
| Trả command như dữ liệu | Quyết định thuần, có thể lưu/replay ý định | Cần interpreter, cơ chế ghi bền vững và retry |
| Dùng transaction/outbox | Tăng tính nhất quán giữa thay đổi và phát lệnh | Hạ tầng và vận hành phức tạp hơn |
| Ghi log trực tiếp tại shell | Quan sát vận hành thuận tiện, có context | Log là hiệu ứng; cần kiểm soát dữ liệu nhạy cảm và chi phí |

Không có quy tắc “mọi dòng code phải thuần”. Một chương trình chỉ toàn hàm thuần, không có bước nào thực thi I/O, sẽ không thể giao tiếp với người dùng hoặc lưu kết quả. Ngược lại, nếu toàn bộ logic nghiệp vụ gắn trực tiếp với database và HTTP, việc kiểm thử và suy luận dễ trở nên khó khăn.

**Mục tiêu thực tế là tạo ra những vùng code có hành vi rõ ràng và đặt các hiệu ứng ở nơi có thể quan sát, giám sát và khôi phục.**

## 16. Quy trình thiết kế để kiểm soát thay đổi

Khi thiết kế một chức năng có trạng thái và I/O, có thể thực hiện theo các bước:

1. **Xác định trạng thái và sự kiện**: hệ thống biết điều gì trước khi xử lý, nhận thêm dữ liệu nào, và có thể chuyển sang trạng thái nào?
2. **Viết quy tắc nghiệp vụ dưới dạng phép biến đổi**: nếu phù hợp, nhận trạng thái/sự kiện, trả kết quả lỗi hoặc trạng thái mới cùng mô tả lệnh cần làm.
3. **Chỉ rõ mọi phụ thuộc bên ngoài**: đồng hồ, cấu hình, ngẫu nhiên, database, người dùng hiện tại và trạng thái của hệ khác; chọn giá trị snapshot hay port theo nhu cầu.
4. **Giới hạn nơi thực hiện hiệu ứng**: xác định hàm nào được phép lưu, gửi, ghi log hoặc phát sự kiện; đừng để callback tưởng là phép biến đổi dữ liệu âm thầm ghi I/O.
5. **Quy định thứ tự và tính nhất quán**: hiệu ứng nào phải xảy ra trước; có cần giao dịch, kiểm tra phiên bản, khóa duy nhất, outbox không?
6. **Quy định lỗi và khả năng chạy lại**: lỗi nghiệp vụ khác lỗi hạ tầng thế nào; thao tác nào có thể retry; idempotency key được định nghĩa ra sao?
7. **Kiểm thử theo hai tầng**: core với đầu vào cố định, shell với port giả, sau đó kiểm thử tích hợp cho hạ tầng thật.
8. **Đo chi phí và tinh chỉnh**: tránh clone dữ liệu lớn không cần thiết; dùng cập nhật cục bộ được cô lập khi có lợi, miễn không làm đổi hợp đồng quan sát được.

Không nhất thiết tạo command bus, event sourcing, outbox hay một framework hiệu ứng cho mọi phép cộng hai số. Mức độ trừu tượng và hạ tầng phải **tương xứng với hậu quả khi hiệu ứng bị lặp, mất hoặc thực hiện sai thứ tự**.

## 17. Bài tập thực hành

### Bài 1 — Phân loại trạng thái và tác dụng phụ

Với mỗi đoạn sau, hãy xác định: có đọc phụ thuộc ẩn không, có thay đổi dữ liệu dùng chung không, có tạo tác dụng phụ quan sát được không, và có thể kiểm thử như một phép biến đổi thuần không?

~~~ts
const a = (x: number): number => x + 3;

const b = (x: number): number => x + Date.now();

const c = (items: readonly number[]): number =>
  items.reduce((sum, x) => sum + x, 0);

const log: number[] = [];
const d = (x: number): number => {
  log.push(x);
  return x + 3;
};
~~~

Giải thích vì sao `b` có thể không thay đổi dữ liệu nào nhưng vẫn không thuần, còn `c` có thể thuần dù thực hiện nhiều bước tính toán.

### Bài 2 — Chuyển đổi một hàm sửa trực tiếp

Hàm sau sửa đối tượng đầu vào:

~~~ts
type MutableOrder = {
  id: string;
  status: "pending" | "paid";
};

function payInPlace(order: MutableOrder): void {
  order.status = "paid";
}
~~~

Hãy viết `payImmutable(order): Readonly<MutableOrder>` trả một đối tượng mới. Kiểm tra đối tượng gốc không đổi và kết quả mới có `status === "paid"`. Giải thích vì sao **bản thân việc tạo trạng thái mới** không phải lời gọi database.

### Bài 3 — Lỗi trùng sự kiện thanh toán

Sử dụng `decideCapturedPayment`. Kiểm thử ba trường hợp: thanh toán thành công từ `pending`, nhận trùng `paymentId` trên trạng thái `paid`, và nhận một `paymentId` khác trên trạng thái đã thanh toán. Kiểm tra số lệnh ở từng trường hợp. Hãy nêu ít nhất một lý do vì sao các phép kiểm thử này **chưa đủ** để chứng minh không bao giờ gửi biên nhận trùng khi có nhiều worker.

### Bài 4 — Đưa thời gian vào đầu vào

Một hàm kiểm tra mã giảm giá gọi `Date.now()` bên trong. Viết lại thành `isCouponUsable(coupon, nowMs)`, trong đó `coupon` có `enabled` và `expiresAtMs`. Kiểm tra trường hợp mã bị tắt, còn hạn và **đúng thời điểm hết hạn**. Xác định lớp nào nên cung cấp `nowMs`.

### Bài 5 — Task chạy bao nhiêu lần?

Tạo một Task nhận một hàm `save` giả, tăng bộ đếm mỗi khi được gọi. Kiểm tra bộ đếm sau khi tạo Task, sau lời gọi thứ nhất và sau lời gọi thứ hai. Giải thích vì sao đóng gói thao tác trong Task **không tự làm nó idempotent**.

### Bài 6 — Lên kế hoạch hiệu ứng mà không thực hiện ngay

Viết một hàm thuần nhận một đơn hàng `paid` và trả danh sách `EffectCommand` cần thiết để gửi thông báo; sau đó viết một interpreter đơn giản nhận command và gọi một callback `enqueue`. Dùng mảng giả để ghi dấu vết. Kiểm tra rằng **lúc tạo danh sách command chưa có lần gọi `enqueue` nào**.

### Bài 7 — Trạng thái và tính nhất quán

Hai request cùng đọc phiên bản `10` rồi cùng muốn ghi phiên bản `11`. Hãy vẽ chuỗi sự kiện nếu hệ thống ghi không kiểm tra phiên bản, và nếu dùng `expectedVersion`. Nêu cách xử lý khi thao tác thứ hai nhận xung đột. Giải thích tại sao **hàm reducer thuần** không tự ngăn được lost update.

### Bài 8 — Thiết kế ranh giới cho một hệ thống thực

Ứng dụng đặt hàng cần kiểm tra giá, chọn phí vận chuyển, xác thực mã ưu đãi, ghi đơn, phát thông điệp và gửi email. Hãy chia các công việc thành **lõi biến đổi thuần** và **shell thực thi I/O**. Xác định dữ liệu nào nên được truyền như snapshot, hiệu ứng nào cần giao dịch hoặc outbox, và loại lỗi nào nên trả về như dữ liệu nghiệp vụ thay vì coi là lỗi hệ thống.

## Ghi nhớ

**Kiểm soát tác dụng phụ không phải loại bỏ mọi thay đổi.** Một hàm thuần hoàn toàn có thể tính ra **trạng thái mới**, một quyết định nghiệp vụ hoặc một danh sách lệnh cần thực thi. Sự thay đổi thật của database, giao diện, hệ thống thông điệp hay dịch vụ bên ngoài diễn ra khi **lớp điều phối** thực hiện những hiệu ứng đó.

Trong Functional Programming, **dữ liệu bất biến**, **hàm thuần**, **hợp thành**, **fold/reducer**, **Task** và **mô tả hiệu ứng bằng dữ liệu** đều giúp những phần tính toán quan trọng dễ suy luận hơn. Tuy nhiên, chúng không thay thế thiết kế giao dịch, xử lý đồng thời, idempotency, retry hay quan sát vận hành. Hãy phân biệt rõ **tính trạng thái**, **thực thi thay đổi** và **bảo đảm thay đổi xảy ra đúng cách**: ba trách nhiệm liên quan với nhau nhưng không thể đánh đồng.
