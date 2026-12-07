# Thứ tự tác dụng phụ khi hợp thành các bước

Trong lập trình hàm, hợp thành là cách xây dựng phép tính lớn từ những hàm nhỏ. Khi các hàm đều **thuần** (*pure*), ta có thể suy luận về kết quả dựa trên đầu vào, không cần quan tâm chúng ghi gì ra ngoài. Nhưng nếu một bước gửi yêu cầu mạng, lưu cơ sở dữ liệu, ghi nhật ký hay đọc đồng hồ, **thứ tự thực hiện** sẽ ảnh hưởng đến hành vi của toàn hệ thống.

Bài học thuộc chương **Trạng thái và tác dụng phụ** của module `FUNCTIONAL_PROGRAMMING`. Ta sẽ liên hệ tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao và Monad với một yêu cầu thực tế: diễn đạt được thứ tự các hiệu ứng khi nhiều bước phụ thuộc nhau, đồng thời tránh nhầm lẫn giữa **mô tả một tác vụ** và **thực thi tác vụ**.

Sau bài này, bạn có thể:

- Phân biệt **thứ tự tính giá trị**, **thứ tự bắt đầu tác dụng phụ** và **thứ tự hoàn tất tác dụng phụ**.
- Hiểu vì sao đổi thứ tự hai phép tính thuần thường có thể đơn giản hơn đổi thứ tự hai thao tác I/O.
- Dùng `Task` và `flatMap` để diễn đạt một chuỗi tác vụ bất đồng bộ có thứ tự rõ ràng bằng TypeScript.
- Biết khi nào có thể chạy các tác vụ độc lập bằng `Promise.all` và những điều nó không bảo đảm.
- Nhận ra hệ quả của lỗi, retry, hủy tác vụ, tính idempotent và việc ghi trạng thái dở dang.

## 1. Thứ tự trở nên quan trọng khi có tác dụng phụ

Giả sử một hệ thống xử lý đơn hàng cần:

1. **Giữ hàng** trong kho.
2. **Thu tiền** khi đã giữ hàng thành công.
3. **Lưu biên nhận** từ kết quả của hai bước trước.

Nếu đổi thứ tự thành “thu tiền → giữ hàng” thì khách hàng có thể bị thu tiền ngay cả khi kho đã hết hàng. Nếu lưu biên nhận trước khi giao dịch thanh toán hoàn tất, dữ liệu lưu trữ có thể mô tả một khoản thanh toán chưa từng xảy ra.

Ví dụ này cho thấy chuỗi I/O không chỉ là những phép biến đổi giá trị:

```text
Input(Order)
    │
    ▼
reserveStock(order.sku) ─────→ reservationId
    │ thành công
    ▼
chargePayment(order.amount) ─→ paymentId
    │ thành công
    ▼
saveReceipt(reservationId, paymentId)
    │ thành công
    ▼
Receipt
```

Kết quả `reservationId` của bước đầu quyết định dữ liệu cho bước tiếp theo hoặc cách tạo biên nhận. Đồng thời, các thao tác có thể làm thay đổi trạng thái bên ngoài chương trình. Đây là lý do ta cần **thứ tự phụ thuộc rõ ràng**, thay vì chỉ nhìn vào kiểu đầu vào và đầu ra của từng hàm.

**Tác dụng phụ** (*side effect*) là hành vi quan sát được bên ngoài giá trị trả về thông thường: ghi tệp, thay đổi cơ sở dữ liệu, in console, gửi email, truy cập mạng, hoặc đọc một nguồn biến thiên như thời gian hiện tại. Không phải mọi tác dụng phụ đều sai; điều cần làm là xác định **chúng xảy ra ở đâu, khi nào và với thứ tự nào**.

## 2. Hợp thành hàm thuần và hợp thành thao tác có hiệu ứng

Với hai hàm thuần:

```ts
const increase = (x: number): number => x + 1;
const double = (x: number): number => x * 2;

const calculate = (x: number): number => double(increase(x));

console.log(calculate(3)); // 8
```

`double(increase(3))` áp dụng `increase` trước rồi áp dụng `double` vào kết quả. Vì chúng thuần, ta có thể thay lời gọi bằng các giá trị tương đương để suy luận mà không lo về nhật ký, dữ liệu mạng hay trạng thái bên ngoài.

Thử thêm tác dụng phụ:

```ts
const stepA = (x: number): number => {
  console.log("A");
  return x + 1;
};

const stepB = (x: number): number => {
  console.log("B");
  return x * 2;
};

const first = (x: number): number => stepB(stepA(x));
const second = (x: number): number => stepA(stepB(x));

first(3);  // in "A" rồi "B"; trả 8
second(3); // in "B" rồi "A"; trả 7
```

Trong TypeScript/JavaScript, đối số của hàm được đánh giá trước khi gọi hàm bao ngoài. Vì thế, `stepB(stepA(x))` có tác dụng phụ của `stepA` trước `stepB`. Đó là quy tắc đánh giá cụ thể của ngôn ngữ, không phải một bảo đảm chung rằng có thể tùy ý biến đổi những biểu thức mang hiệu ứng mà vẫn giữ nguyên hành vi.

Cần phân biệt hai câu hỏi:

- **Giá trị có bằng nhau không?** Ví dụ, với phép cộng hai số thuần, đổi thứ tự hai số hạng không làm đổi tổng.
- **Vết tác dụng phụ có bằng nhau không?** Đổi thứ tự hai thao tác ghi log, đặt hàng hoặc gửi tiền thường tạo ra hai vết khác nhau.

Với tác dụng phụ, đôi khi thứ tự là một phần của **hợp đồng nghiệp vụ**. Chỉ được phép đổi vị trí hai bước khi đã chứng minh chúng độc lập và việc hoán đổi không làm thay đổi những điều người dùng hoặc hệ thống bên ngoài quan sát được.

## 3. Ba khái niệm về thứ tự trong tác vụ bất đồng bộ

Trong JavaScript, cần tách rõ ba thời điểm:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Thứ tự **đánh giá** | Biểu thức hoặc lời gọi nào được đánh giá trước? | `loadA()` được gọi trước `loadB()` |
| Thứ tự **bắt đầu hiệu ứng** | Thao tác bên ngoài bắt đầu lúc nào? | Một lời gọi `fetch()` có thể bắt đầu I/O ngay |
| Thứ tự **hoàn tất** | Thao tác nào xử lý xong trước? | `loadB()` có thể hoàn tất trước `loadA()` |

Xét:

```ts
const aPromise = fetch("/api/a");
const bPromise = fetch("/api/b");

const a = await aPromise;
const b = await bPromise;
```

Hai lời gọi `fetch` đã được thực hiện trước khi chờ `aPromise`. Việc viết hai lệnh `await` sau đó không biến hai yêu cầu thành thao tác bắt đầu tuần tự. `bPromise` có thể hoàn tất trước `aPromise`; phần đọc kết quả `a` rồi `b` chỉ diễn ra theo thứ tự các lệnh `await`.

Nếu phải chờ tác vụ thứ nhất **thành công rồi mới bắt đầu** tác vụ thứ hai, ta cần:

```ts
const a = await fetch("/api/a");
const b = await fetch("/api/b");
```

Ở đây lời gọi `fetch("/api/b")` chỉ xảy ra sau khi `await fetch("/api/a")` hoàn tất bình thường. Nếu yêu cầu đầu reject mà không được xử lý, yêu cầu sau sẽ không được khởi động.

> **Điểm cần nhớ:** `await` quyết định chỗ chương trình chờ. Nó không làm một Promise đã được tạo trước đó trở lại trạng thái “chưa bắt đầu”.

## 4. Mô tả công việc bằng `Task` để kiểm soát thời điểm thực thi

Trong lập trình hàm với TypeScript, một cách đơn giản để mô tả tác vụ bất đồng bộ là dùng **hàm không tham số trả Promise**:

```ts
type Task<A> = () => Promise<A>;
```

`Task<A>` đóng gói **công việc sẽ thực hiện khi hàm được gọi**. Việc tạo ra một `Task` đúng cách chưa bắt đầu tác dụng phụ. So sánh:

```ts
// Tạo Promise ngay: request bắt đầu khi biểu thức được đánh giá.
const eagerRequest: Promise<Response> = fetch("/api/orders");

// Chỉ tạo một mô tả công việc; chưa gọi fetch.
const lazyRequest: Task<Response> = () => fetch("/api/orders");

// Lúc này request mới được bắt đầu.
const response = await lazyRequest();
```

Cách biểu diễn bằng thunk không tự động khiến mọi mã thuần. Nếu hàm tạo `Task` đã ghi log ngay trong lúc xây dựng, nó vẫn gây hiệu ứng sớm. Và khi `Task` được chạy, hiệu ứng bên ngoài vẫn thật sự xảy ra. Giá trị của mô hình là **làm rõ ranh giới giữa mô tả và thực thi**.

### `of`: đưa một giá trị vào tác vụ

```ts
const ofTask = <A>(value: A): Task<A> => async () => value;
```

`ofTask(5)` tạo một tác vụ mà khi chạy sẽ trả `5`, không cần I/O.

### `map`: biến đổi kết quả thành công

```ts
const mapTask = <A, B>(
  task: Task<A>,
  f: (value: A) => B,
): Task<B> => async () => f(await task());
```

`mapTask` giữ cách thực thi tác vụ gốc và biến đổi kết quả của nó bằng hàm `f`. Theo phong cách lập trình hàm, `f` nên là hàm thuần. Về mặt kỹ thuật TypeScript không ngăn `f` gây tác dụng phụ, nên cách dùng đòi hỏi kỷ luật thiết kế.

### `flatMap`: nối một tác vụ sau kết quả của tác vụ khác

```ts
const flatMapTask = <A, B>(
  first: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> => async () => {
  const value = await first();
  return next(value)();
};
```

Đây là cơ chế quan trọng nhất của bài:

1. Chạy tác vụ `first` và đợi kết quả.
2. Chỉ khi `first` thành công, dùng giá trị trả về để tạo tác vụ `next`.
3. Chạy `next` và trả kết quả cuối.

Chính thứ tự này giúp xử lý các thao tác **phụ thuộc** nhau. `flatMapTask` tạo ra một `Task<B>` mới, nên trước khi chạy tác vụ tổng, cả hai tác vụ con vẫn chưa thực thi.

Về mặt Monad, `ofTask` cùng `flatMapTask` cho phép hợp thành những tác vụ trong ngữ cảnh bất đồng bộ. Các quy luật Monad được hiểu theo **hành vi quan sát được** khi chạy tác vụ và giả định các hàm tạo tác vụ tuân thủ hợp đồng, thay vì chỉ so sánh sự bằng nhau của hai đối tượng hàm trong bộ nhớ.

## 5. Ví dụ hoàn chỉnh: giữ hàng → thu tiền → lưu biên nhận

Ta xây dựng một quy trình TypeScript tự chứa. Phần tạo dữ liệu nghiệp vụ dùng đối tượng bất biến theo kiểu; các thao tác bên ngoài được đưa vào qua `Ports` để tách khỏi cách hợp thành.

Ví dụ mô phỏng các tác vụ thành công bằng một mảng `events` để quan sát thứ tự. Trong ứng dụng thật, các hàm tương ứng sẽ gọi kho hàng, cổng thanh toán và cơ sở dữ liệu.

```ts
type Task<A> = () => Promise<A>;

const ofTask = <A>(value: A): Task<A> => async () => value;

const mapTask = <A, B>(
  task: Task<A>,
  f: (value: A) => B,
): Task<B> => async () => f(await task());

const flatMapTask = <A, B>(
  first: Task<A>,
  next: (value: A) => Task<B>,
): Task<B> => async () => {
  const value = await first();
  return next(value)();
};

type Order = Readonly<{
  id: string;
  sku: string;
  amount: number;
}>;

type Receipt = Readonly<{
  orderId: string;
  reservationId: string;
  paymentId: string;
}>;

interface Ports {
  reserveStock(sku: string): Promise<string>;
  chargePayment(amount: number): Promise<string>;
  saveReceipt(receipt: Receipt): Promise<void>;
}

// Tạo một Task: chưa gọi bất kỳ phương thức I/O nào.
const processOrder = (order: Order, ports: Ports): Task<Receipt> =>
  flatMapTask(
    () => ports.reserveStock(order.sku),
    (reservationId) =>
      flatMapTask(
        () => ports.chargePayment(order.amount),
        (paymentId) => {
          const receipt: Receipt = {
            orderId: order.id,
            reservationId,
            paymentId,
          };

          return mapTask(
            () => ports.saveReceipt(receipt),
            () => receipt,
          );
        },
      ),
  );

// Adapter giả lập: thay I/O thực bằng một vết quan sát.
const events: string[] = [];
const fakePorts: Ports = {
  reserveStock: async (sku) => {
    events.push("reserve:" + sku);
    return "r-001";
  },
  chargePayment: async (amount) => {
    events.push("charge:" + amount);
    return "p-001";
  },
  saveReceipt: async (receipt) => {
    events.push("save:" + receipt.orderId);
  },
};

const order: Order = {
  id: "o-001",
  sku: "BOOK",
  amount: 120000,
};

const task = processOrder(order, fakePorts);

console.log(events); // []
const receipt = await task();

console.log(events);
// ["reserve:BOOK", "charge:120000", "save:o-001"]
console.log(receipt);
// { orderId: "o-001", reservationId: "r-001", paymentId: "p-001" }
```

Các chi tiết đáng chú ý:

- `processOrder` chỉ **tạo ra** luồng công việc. Trước lệnh `await task()`, mảng `events` còn rỗng.
- Thao tác thu tiền chỉ bắt đầu khi thao tác giữ hàng đã hoàn tất thành công và tạo `reservationId`.
- Biên nhận chỉ được lưu sau khi đã nhận `paymentId`. Hàm tạo `receipt` là phép tính dữ liệu thuần.
- `flatMapTask` diễn đạt quan hệ phụ thuộc bằng giá trị trả về. `mapTask` giúp lấy lại `receipt` sau một tác vụ lưu trữ trả `void`.
- Mảng `events` là trạng thái có thể thay đổi **chỉ trong adapter kiểm thử**. Việc cô lập phần đó giúp dễ kiểm tra hành vi tuần tự mà không cần gọi dịch vụ thật.

Ở ví dụ, cả ba bước thành công và đều có thời gian xử lý gần như tức thì. Với I/O thật, từng bước có thể mất thời gian và có thể thất bại. `flatMapTask` bảo đảm **không khởi chạy bước sau trước khi bước trước hoàn tất thành công**. Nó không tự giải quyết rollback, tính nhất quán hoặc lỗi phát sinh từ hệ thống bên ngoài.

## 6. Thêm bước quan sát bằng `tap`

Đôi khi ta muốn ghi nhật ký sau một tác vụ nhưng giữ nguyên giá trị nghiệp vụ để tiếp tục tính toán. Thay vì viết lại phép hợp thành, ta có thể dùng một hàm bậc cao:

```ts
const tapTask = <A>(
  task: Task<A>,
  observe: (value: A) => Task<void>,
): Task<A> =>
  flatMapTask(
    task,
    (value) => mapTask(observe(value), () => value),
  );
```

`tapTask` chỉ chạy `observe(value)` sau khi `task` thành công, chờ nó hoàn tất, rồi trả lại `value`. Ví dụ:

```ts
const loadPrice: Task<number> = async () => 100;

const tracedPrice = tapTask(
  loadPrice,
  (price) => async () => {
    console.log("Loaded price:", price);
  },
);

const price = await tracedPrice(); // In thông báo; price === 100
```

Khác với `mapTask` dùng một hàm biến đổi giá trị thuần, `tapTask` nêu rõ **ý định quan sát bằng hiệu ứng**. Tuy nhiên, nếu tác vụ ghi log reject, `tracedPrice` cũng reject. Với nhật ký không được phép làm hỏng nghiệp vụ, cần chính sách riêng cho lỗi ghi log thay vì mặc định dùng `tapTask`.

Trong những hệ thống muốn **thu thập thông tin phụ mà chưa thực hiện I/O**, có thể chọn `Writer<W, A>`: mỗi bước trả về giá trị kèm thông tin thuần để kết hợp. Chỉ tại ranh giới ngoài, hệ thống mới quyết định có thực sự ghi những thông tin đó ra ngoài hay không. `Task` phù hợp hơn khi cần mô tả và thực hiện các thao tác bất đồng bộ thực tế.

## 7. Chạy tuần tự khác với chạy đồng thời

Không phải chuỗi tác vụ nào cũng phải nối bằng `flatMap`. Nếu hai công việc **độc lập**, ví dụ đọc thông tin vận chuyển và bảng thuế từ hai dịch vụ khác nhau, có thể thực hiện đồng thời:

```ts
type Shipping = Readonly<{ fee: number }>;
type TaxRate = Readonly<{ rate: number }>;

const readShipping: Task<Shipping> = () => fetchShipping();
const readTaxRate: Task<TaxRate> = () => fetchTaxRate();

const loadInputs: Task<readonly [Shipping, TaxRate]> =
  () => Promise.all([readShipping(), readTaxRate()]);
```

Trong đoạn mã minh họa này, `fetchShipping` và `fetchTaxRate` là các API do ứng dụng cung cấp. Cả hai tác vụ chỉ bắt đầu khi gọi `loadInputs()`. Khi thực thi, `readShipping()` và `readTaxRate()` đều được gọi ngay trong lúc tạo mảng Promise; kết quả của `Promise.all` chỉ hoàn tất thành công khi cả hai hoàn tất thành công.

Sơ đồ so sánh:

```mermaid
flowchart TD
    subgraph SEQ["Tuần tự: có phụ thuộc"]
        A["reserveStock"] --> B["chargePayment"]
        B --> C["saveReceipt"]
    end
    subgraph PAR["Đồng thời: hai phép đọc độc lập"]
        D["Bắt đầu đọc dữ liệu"] --> E["readShipping"]
        D --> F["readTaxRate"]
        E --> G["Đợi cả hai"]
        F --> G
    end
```

Có ba điểm rất dễ nhầm:

1. **Thứ tự phần tử trong kết quả** của `Promise.all` là thứ tự Promise được truyền vào, **không phải** thứ tự hoàn tất. Kết quả `[shipping, taxRate]` vẫn giữ đúng vị trí ngay cả khi đọc thuế xong trước.
2. **`Promise.all` không mặc định hủy các tác vụ còn lại** khi một tác vụ reject. Những tác vụ đã bắt đầu vẫn có thể tiếp tục và gây tác dụng phụ. Muốn hủy phải có cơ chế phối hợp cụ thể, chẳng hạn `AbortSignal` nếu các API hỗ trợ.
3. **Đồng thời không đồng nghĩa với giao dịch nguyên tử.** Nếu hai tác vụ cùng ghi trạng thái bên ngoài, có thể xuất hiện race condition hoặc kết quả dở dang. Phải phân tích quan hệ phụ thuộc và tính nhất quán trước khi chạy song song.

Không dùng `Promise.all([reserveStock(), chargePayment()])` cho quy trình đơn hàng khi thu tiền chỉ hợp lệ sau khi giữ hàng. Việc bắt đầu hai thao tác cùng lúc phá vỡ quy tắc nghiệp vụ ngay cả khi mã cuối cùng vẫn `await` cả hai.

## 8. Lỗi không làm các tác dụng phụ trước đó biến mất

Với `flatMapTask`, nếu tác vụ đầu tiên reject, bước tiếp theo **không được gọi**. Nếu bước thứ hai reject, bước thứ ba không được gọi. Hành vi *dừng chuỗi* này hữu ích, nhưng không có nghĩa là hệ thống được phục hồi trạng thái ban đầu.

Xét tình huống:

```text
reserveStock ── thành công; kho đã giữ một sản phẩm
chargePayment ── thất bại; Promise bị reject
saveReceipt ── không được thực hiện
```

Hàng vẫn có thể đang được giữ vì thao tác thứ nhất đã tạo tác dụng phụ thật. Việc Promise bị reject chỉ thay đổi luồng điều khiển trong chương trình; **không hoàn tác lệnh I/O đã thành công**.

Các cách xử lý phụ thuộc nghiệp vụ và hạ tầng:

| Giải pháp | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Transaction cùng cơ sở dữ liệu | Commit hoặc rollback các thao tác trong một phạm vi giao dịch do DB hỗ trợ | Không tự bao phủ hệ thống thanh toán và dịch vụ ngoài khác |
| Bước bù trừ (*compensation*) | Khi thu tiền thất bại, thử hủy giữ hàng | Bước bù trừ cũng có thể lỗi; cần theo dõi và xử lý tiếp |
| Saga / workflow có trạng thái | Ghi nhận tiến độ, thử lại hoặc bù trừ có quản lý | Cần thiết kế trạng thái trung gian và cơ chế khôi phục |
| Outbox / sự kiện bền vững | Kết hợp cập nhật dữ liệu nội bộ với việc lưu sự kiện để gửi sau | Vẫn phải xử lý trùng lặp, độ trễ và thứ tự giao hàng |

Một quy trình có thể giữ cấu trúc `Task`/`flatMap` nhưng vẫn cần các cơ chế ở bảng trên. **Hợp thành có thứ tự là vấn đề điều khiển luồng; tính nguyên tử và khôi phục là vấn đề nhất quán hệ thống.**

## 9. Retry, tính idempotent và lệnh chạy lại

Với cách biểu diễn `Task` bằng hàm không tham số, mỗi lần gọi hàm có thể **chạy lại tác dụng phụ**:

```ts
const task = processOrder(order, fakePorts);

await task();
await task(); // Có thể giữ hàng, thu tiền và lưu biên nhận thêm lần nữa!
```

Không nên hiểu `Task` như một “kết quả đã ghi nhớ”. Nếu muốn chia sẻ cùng một kết quả đã thực hiện, việc lưu Promise hoặc cache phải được thiết kế rõ ràng, cùng với chính sách hết hạn và lỗi.

Tương tự, nếu nhận timeout sau khi yêu cầu thanh toán được gửi đi, ta **không thể suy ra chắc chắn giao dịch đã thất bại**: phía cổng thanh toán có thể đã xử lý thành công nhưng phản hồi bị mất. Retry mù quáng có thể thu tiền hai lần.

Vì vậy:

- Dùng **idempotency key** ổn định cho các lệnh có nguy cơ lặp, nếu hệ thống đích hỗ trợ.
- Phân biệt lỗi có thể thử lại với lỗi nghiệp vụ không nên thử lại.
- Đặt giới hạn số lần thử, backoff và thời gian chờ có kiểm soát.
- Xác định rõ thao tác nào an toàn khi gọi lại, thao tác nào cần tra cứu trạng thái trước khi thử lại.
- Không giả định rằng việc thử lại cùng một `Task` sẽ không phát sinh tác dụng phụ mới.

**Idempotent** nghĩa là thực hiện lệnh lặp lại theo hợp đồng sẽ giữ cùng **trạng thái hiệu lực** mong muốn, không nhất thiết trả cùng response hay tạo cùng vết log. Không phải mọi yêu cầu HTTP `POST`, gửi email hoặc thanh toán đều mặc nhiên idempotent.

## 10. Thứ tự trong mô hình ngôn ngữ và giới hạn suy luận

Trong lập trình hàm, ta thường quan tâm đến **referential transparency**: thay một biểu thức thuần bằng giá trị của nó không làm đổi hành vi chương trình. Tác dụng phụ làm việc hoán đổi, lặp lại hoặc loại bỏ biểu thức trở nên nguy hiểm hơn.

Một vài ranh giới cần ghi nhớ:

**Hợp thành hàm không tự xác định lịch thực thi cho mọi công cụ.** Các ngôn ngữ nghiêm ngặt như JavaScript đánh giá đối số theo thứ tự được định nghĩa. Ngôn ngữ hoặc cấu trúc có lazy evaluation có thể trì hoãn việc tính biểu thức. Công cụ kiểu `Task` dùng hàm bao để trì hoãn; chỉ phép chạy `task()` mới kích hoạt các hiệu ứng được đặt đúng bên trong.

**Kiểu dữ liệu không cưỡng chế tính thuần.** TypeScript cho phép một hàm khai báo `(x: number) => number` vẫn gọi `console.log`. Các tổ hợp `map`/`flatMap` có ý nghĩa đáng tin cậy hơn khi lõi tính toán thuần, và tác dụng phụ được đặt trong những hàm adapter rõ ràng.

**Thứ tự tác dụng phụ thường không giao hoán.** “Ghi A rồi ghi B” thường khác với “ghi B rồi ghi A”. Ngay cả khi hai thao tác tạo cùng trạng thái cuối, nhật ký, thông báo hoặc người nhận bên ngoài vẫn có thể quan sát thứ tự khác nhau.

**Thứ tự thiết kế có thể không phải thứ tự quan sát từ bên ngoài.** Một dịch vụ có thể nhận lệnh theo thứ tự nhưng xử lý hoặc phát sự kiện bất đồng bộ. Nếu cần bảo đảm thứ tự giao hàng, đánh số thứ tự, khóa theo khóa nghiệp vụ hoặc bộ xử lý tuần tự, phải thiết kế thêm ở phía hệ thống đích.

**Tác dụng phụ luôn nằm ở một ranh giới thực thi.** Thiết kế lõi thuần và lớp vỏ I/O (*functional core, imperative shell*) giúp dễ kiểm thử: lõi xác định *cần làm gì* dựa trên dữ liệu; lớp vỏ xác định *khi nào và bằng cách nào* gọi các thao tác ngoài. `Task` là một công cụ để diễn đạt ranh giới này, không phải cách duy nhất.

## 11. Cách kiểm tra một chuỗi tác vụ

Với một workflow có hiệu ứng, chỉ kiểm tra giá trị cuối thường không đủ. Ta nên kiểm tra cả **vết lời gọi** và những nhánh lỗi quan trọng:

- Khi mọi bước thành công: vết `reserve → charge → save` xuất hiện đúng thứ tự; đầu ra chứa đúng ID lấy từ từng bước.
- Khi giữ hàng lỗi: không có lời gọi thu tiền hoặc lưu biên nhận.
- Khi thu tiền lỗi: không có lời gọi lưu biên nhận; chính sách giải phóng hàng hoặc ghi nhận thất bại được kích hoạt ở tầng phụ trách.
- Khi lưu biên nhận lỗi: không mặc định thu tiền lần nữa; cần xác định cách đối soát và khôi phục.
- Khi gọi lại tác vụ: hành vi lặp phải phù hợp hợp đồng idempotency, không dựa vào giả định `Task` tự ghi nhớ.
- Khi chạy song song: kiểm tra tính độc lập và các trạng thái kết thúc có thể xảy ra theo nhiều thứ tự.

Fake adapter hoặc test double ghi sự kiện vào mảng như `events` trong ví dụ là cách đơn giản để quan sát thứ tự. Tuy nhiên, kiểm tra giả lập không thay thế kiểm thử tích hợp đối với transaction, timeout, hủy hoặc retry của dịch vụ thật.

## 12. Bài tập vận dụng

**Bài 1 — Phân loại chuỗi.** Một ứng dụng cần tải cấu hình người dùng, tải danh sách sản phẩm, sau đó tạo hóa đơn dùng thuế suất trong cấu hình. Hãy chỉ ra hai bước nào có thể tải đồng thời và bước nào bắt buộc đợi dữ liệu. Trình bày dưới dạng `Promise.all` và `flatMapTask` hoặc `await` tuần tự. Nêu rõ giả định về tính độc lập của hai thao tác tải.

**Bài 2 — Tạo vết kiểm tra.** Thay adapter `fakePorts` bằng bản giả lập mà `chargePayment` trả Promise bị reject. Dự đoán nội dung `events` khi chạy `processOrder` và giải thích vì sao `saveReceipt` không xuất hiện. Sau đó phác thảo bước bù trừ `releaseReservation` cần đặt ở đâu.

**Bài 3 — Tránh bắt đầu sớm.** So sánh:

```ts
// A: Cả hai Promise được tạo trước khi await.
const p1 = sendFirst();
const p2 = sendSecond();
await p1;
await p2;

// B: Chỉ gọi bước sau khi bước trước hoàn tất thành công.
await sendFirst();
await sendSecond();
```

Giả sử các hàm bắt đầu I/O khi được gọi. **Đáp án:** A bắt đầu cả hai thao tác trước lần `await` đầu, nên bước thứ hai có thể chạy dù bước thứ nhất về sau reject; B chỉ bắt đầu bước thứ hai nếu bước thứ nhất hoàn tất thành công. Bảo đảm này cũng phụ thuộc việc không có các tác vụ liên quan bị khởi động ở nơi khác.

**Bài 4 — Idempotency.** Thiết kế một yêu cầu thu tiền có khóa idempotency theo `order.id`. Mô tả cách xử lý khi hệ thống gửi lệnh, mất kết nối trước khi nhận phản hồi, rồi thử lại. Giải thích tại sao “gọi lại `processOrder()` từ đầu” chưa đủ để bảo đảm an toàn.

**Câu hỏi tự kiểm tra:** Có thể dùng `Promise.all` cho hai thao tác đọc độc lập và nhận kết quả theo đúng vị trí ban đầu hay không? **Có.** Nhưng nó không bảo đảm thứ tự hoàn tất, không tự hủy tác vụ còn lại khi một tác vụ thất bại, và không tạo transaction cho những tác dụng phụ đã phát sinh.

Hợp thành các bước có tác dụng phụ đòi hỏi xem **thứ tự** như một phần của thiết kế. Bằng cách tách hàm thuần khỏi adapter I/O, mô tả tác vụ có thể trì hoãn thực thi và dùng `flatMap` cho phụ thuộc dữ liệu, ta làm rõ khi nào mỗi hành động được phép bắt đầu. Khi mở rộng sang thực thi đồng thời hoặc hệ thống phân tán, vẫn phải thiết kế riêng việc xử lý lỗi, hủy tác vụ, thử lại và tính nhất quán dữ liệu.
