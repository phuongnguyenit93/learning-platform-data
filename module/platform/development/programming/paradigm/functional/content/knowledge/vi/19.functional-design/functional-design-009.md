# Quản lý phụ thuộc bằng hàm, đối tượng hoặc môi trường chỉ đọc

Trong một hệ thống thực tế, rất ít chức năng chỉ nhận hai con số rồi trả về tổng. Một quy trình đặt hàng có thể cần **đồng hồ**, **bảng giá**, **thông tin tồn kho**, **nguồn cấu hình**, **hàm sinh mã** và **cổng ghi dữ liệu**. Cách các phụ thuộc ấy đi vào chương trình ảnh hưởng trực tiếp đến khả năng kiểm thử, tái sử dụng, kiểm soát tác dụng phụ và thay đổi kiến trúc.

Trong **Functional Programming (lập trình hàm)**, giải pháp không nhất thiết là đưa mọi thứ vào một lớp đối tượng hoặc từ bỏ việc dùng đối tượng. Ta có thể truyền **hàm** khi chỉ cần một hành vi, gom nhiều khả năng trong **đối tượng phụ thuộc** khi cần hợp đồng rõ ràng, hoặc truyền một **môi trường chỉ đọc** khi nhiều phép tính cần truy cập cùng ngữ cảnh. Quan trọng hơn cả hình thức là làm rõ: *hàm này cần gì để làm việc, ai cung cấp những thứ đó, và tác dụng phụ xảy ra ở đâu?*

Bài thuộc chương **Thiết kế bằng hàm** của module `FUNCTIONAL_PROGRAMMING`. Nội dung kết nối hàm thuần (*pure function*), dữ liệu bất biến, hàm bậc cao, hợp thành, Reader, Monad và những đánh đổi khi áp dụng phong cách hàm vào thiết kế phần mềm.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **phụ thuộc hiện** (*explicit dependency*) và **phụ thuộc ẩn** (*hidden dependency*) trong mã ứng dụng.
2. Truyền một phụ thuộc qua **tham số hàm**, **factory/closure**, **đối tượng chứa các capability**, hoặc **môi trường chỉ đọc**.
3. So sánh các lựa chọn theo độ rõ ràng, khả năng kiểm thử, tính hợp thành, quy mô hệ thống và tác động của mutable state.
4. Dùng mô hình `Reader<R, A>` để diễn đạt phép tính phụ thuộc môi trường, hiểu `map` và `flatMap` trong ngữ cảnh này.
5. Phân tách **functional core** và **imperative shell**, xác định những hàm cần mock/fake và những hàm có thể kiểm thử như toán học.
6. Thiết kế phụ thuộc bất đồng bộ, thời gian, ngẫu nhiên và I/O mà không che giấu lỗi hoặc quản lý sai vòng đời tài nguyên.
7. Biết khi nào **không nên** tạo framework injection phức tạp và khi nào một hợp đồng đối tượng nhỏ hữu ích hơn nhiều đối số.

## 2. Phụ thuộc là gì?

Một hàm phụ thuộc vào thứ gì đó nếu kết quả hoặc hành vi của nó cần thông tin hay khả năng từ thứ đó. Có hai nhóm quan trọng:

- **Phụ thuộc dữ liệu:** giá trị đầu vào, bảng cấu hình, ngôn ngữ, giới hạn nghiệp vụ, thời điểm đã được xác định.
- **Phụ thuộc khả năng/hiệu ứng (*capability*):** đọc database, gửi yêu cầu HTTP, lấy thời gian hiện tại, sinh mã, ghi log, tạo giao dịch.

Ví dụ:

~~~ts
type Order = {
  readonly id: string;
  readonly subtotalInCents: number;
};

function calculateTotal(
  order: Order,
  taxRate: number
): number {
  return Math.round(order.subtotalInCents * (1 + taxRate));
}
~~~

`calculateTotal` nhận dữ liệu cần thiết qua tham số. Với cùng `order` và `taxRate` bất biến, nó trả cùng kết quả, không thực hiện I/O. Dữ liệu đầu vào là **phụ thuộc hiện**.

Ngược lại:

~~~ts
let currentTaxRate = 0.1;

function calculateTotalHidden(order: Order): number {
  return Math.round(
    order.subtotalInCents * (1 + currentTaxRate)
  );
}
~~~

Hàm thứ hai đọc biến bên ngoài có thể thay đổi. Kết quả của `calculateTotalHidden(order)` có thể khác đi giữa hai lần gọi dù `order` không đổi. Chữ ký che giấu một đầu vào quan trọng; khi kiểm thử, ta phải kiểm soát biến toàn cục.

**Tính thuần không được quyết định chỉ bởi có tham số hay không.** Một hàm nhận đối tượng `deps` nhưng gọi `deps.save()` vẫn có tác dụng phụ; một hàm dùng closure trên cấu hình bất biến có thể thuần. Cần xem thực sự **đọc/ghi cái gì** và **có trạng thái thay đổi không**.

## 3. Vì sao nên đưa phụ thuộc ra khỏi trạng thái toàn cục?

Các phụ thuộc ẩn thường xuất hiện dưới dạng:

~~~ts
async function createOrderBad(order: Order): Promise<string> {
  const id = Math.random().toString(36);
  const when = Date.now();

  await fetch("/orders", {
    method: "POST",
    body: JSON.stringify({ ...order, id, when })
  });

  return id;
}
~~~

Ở đây, `Math.random`, `Date.now` và `fetch` là những khả năng đến từ môi trường bên ngoài. Điều đó không tự khiến hàm sai, nhưng gây một số vấn đề:

1. **Khó lặp lại kiểm thử:** mã và thời gian khác nhau mỗi lần.
2. **Khó thay thế hạ tầng:** không thể dùng bộ lưu trữ giả mà không can thiệp cơ chế toàn cục.
3. **Không rõ lỗi và chính sách:** kết quả không cho biết điều gì xảy ra nếu máy chủ trả HTTP 500 (vì `fetch` không tự ném lỗi chỉ vì trạng thái HTTP không thành công).
4. **Khó dùng lại:** cùng quy trình nghiệp vụ bị ràng buộc vào một endpoint và cách gửi dữ liệu cụ thể.
5. **Rủi ro khi chạy đồng thời:** nếu test hoặc request cùng sửa các biến toàn cục, chúng có thể ảnh hưởng lẫn nhau.

Đưa phụ thuộc ra ngoài làm **ranh giới ứng dụng** chịu trách nhiệm cung cấp thời gian, phát sinh mã, giao tiếp mạng hoặc database; logic nghiệp vụ chỉ mô tả cách dùng những khả năng được cung cấp.

~~~text
             Biên ứng dụng
    ┌──────────────────────────┐
    │ Đồng hồ / API / DB / Log │
    └────────────┬─────────────┘
                 │ truyền rõ phụ thuộc
                 ▼
    ┌──────────────────────────┐
    │ Chức năng nghiệp vụ      │
    │ (quyết định + điều phối) │
    └────────────┬─────────────┘
                 │ dữ liệu đầu vào
                 ▼
    ┌──────────────────────────┐
    │ Hàm biến đổi thuần       │
    └──────────────────────────┘
~~~

Đây là tinh thần **dependency injection**: đối tượng hoặc hàm sử dụng không tự ý tạo và sở hữu toàn bộ phụ thuộc. Không nhất thiết phải có framework, container hoặc decorator để thực hiện nguyên tắc ấy.

## 4. Cách 1 — Truyền phụ thuộc bằng tham số hàm

Khi một phép tính chỉ cần **một hành vi nhỏ**, có thể truyền trực tiếp một hàm:

~~~ts
type Clock = () => number;

function isExpired(
  expiresAtMs: number,
  clock: Clock
): boolean {
  return clock() >= expiresAtMs;
}

const realClock: Clock = () => Date.now();
const fixedClock: Clock = () => 1_700_000_000_000;

isExpired(1_699_999_999_999, fixedClock); // true
~~~

Lợi ích:

- Chữ ký cho biết hàm cần khả năng **lấy thời gian**.
- Kiểm thử có thể dùng clock cố định, không ngủ đợi hoặc sửa đồng hồ hệ thống.
- Không cần tạo lớp hay một hệ thống DI chỉ cho một phụ thuộc.

Tuy nhiên, `isExpired` **không thuần nếu clock đọc thời gian thực**. Nó trở thành hàm thuần nếu clock được cố định với kết quả bất biến và không có hiệu ứng quan sát được, nhưng trong nhiều trường hợp tốt hơn là **đưa thời điểm đã lấy làm giá trị dữ liệu**:

~~~ts
function isExpiredPure(
  expiresAtMs: number,
  nowMs: number
): boolean {
  return nowMs >= expiresAtMs;
}

const nowMs = realClock(); // Tác dụng phụ/đọc môi trường ở rìa.
const expired = isExpiredPure(1_699_999_999_999, nowMs);
~~~

Hai phiên bản đều có chỗ dùng: **truyền clock** phù hợp khi một thuật toán cần chủ động lấy thời gian; **truyền timestamp** phù hợp khi muốn lõi nghiệp vụ hoàn toàn thuần.

### Một ví dụ khác: chính sách giá dạng hàm

~~~ts
type DiscountPolicy = (subtotal: number) => number;

const noDiscount: DiscountPolicy = _subtotal => 0;

const tenPercent: DiscountPolicy =
  subtotal => Math.round(subtotal * 0.1);

function totalAfterDiscount(
  subtotal: number,
  discount: DiscountPolicy
): number {
  return subtotal - discount(subtotal);
}

totalAfterDiscount(10_000, tenPercent); // 9_000
~~~

`DiscountPolicy` là một **chiến lược** (*strategy*) được truyền như hàm bậc cao. Khi từng chính sách thuần, `totalAfterDiscount` vẫn dễ suy luận và có thể thay chính sách mà không thay thuật toán chính.

## 5. Cách 2 — Factory và closure để cố định phụ thuộc

Nếu nhiều lần gọi sử dụng **cùng một phụ thuộc**, truyền lại mỗi lần có thể gây rườm rà. Ta có thể tạo một hàm **factory** nhận phụ thuộc một lần, trả về hàm nghiệp vụ:

~~~ts
type ExchangeRate = (currency: string) => number;

function makeConverter(getRate: ExchangeRate) {
  return (amount: number, currency: string): number =>
    amount * getRate(currency);
}

const stableRates: ExchangeRate = currency => {
  if (currency === "USD") return 25_000;
  if (currency === "EUR") return 27_000;
  throw new Error("Không có tỷ giá");
};

const convertToVnd = makeConverter(stableRates);
convertToVnd(2, "USD"); // 50_000
~~~

**Factory** tạo closure nắm giữ `getRate`. Người gọi chỉ truyền `amount` và `currency` ở các lần sử dụng sau. Cách này có thể diễn giải như **partial application** hoặc **currying ở mức API**: tách nhóm đối số cấu hình khỏi nhóm đối số nghiệp vụ.

Tuy vậy, closure không đồng nghĩa bất biến:

~~~ts
let currentRate = 25_000;

const unstableConverter = makeConverter(_currency => currentRate);
unstableConverter(2, "USD"); // 50_000

currentRate = 26_000;
unstableConverter(2, "USD"); // 52_000
~~~

Closure giữ **tham chiếu đến biến hoặc object**, không chụp ảnh giá trị một cách kỳ diệu. Muốn phụ thuộc ổn định, truyền **giá trị bất biến** hoặc bảo đảm hàm phụ thuộc không đọc trạng thái thay đổi.

### Khi nào chọn factory?

Factory phù hợp khi cần khởi tạo một **dịch vụ chuyên biệt** từ một số khả năng, chẳng hạn `makeValidator(policy)`, `makeClockAwareRules(clock)` hay `makeReportGenerator(repository)`. Không nên tạo nhiều tầng factory lồng nhau chỉ để che một phép cộng đơn giản.

## 6. Cách 3 — Đối tượng phụ thuộc (*dependency object*)

Khi một chức năng cần nhiều capability liên quan, một object có thể dễ đọc hơn danh sách tham số dài:

~~~ts
type OrderInput = {
  readonly customerId: string;
  readonly subtotalInCents: number;
};

type StoredOrder = OrderInput & {
  readonly id: string;
  readonly createdAtMs: number;
};

type OrderDeps = {
  readonly now: () => number;
  readonly createId: () => string;
  readonly save: (order: StoredOrder) => Promise<void>;
};

function makeOrderService(deps: OrderDeps) {
  return async (input: OrderInput): Promise<StoredOrder> => {
    const order: StoredOrder = {
      ...input,
      id: deps.createId(),
      createdAtMs: deps.now()
    };

    await deps.save(order);
    return order;
  };
}
~~~

Trong ví dụ:

- `now` cung cấp đồng hồ.
- `createId` cung cấp một khả năng sinh mã.
- `save` là **cổng lưu dữ liệu** (*persistence port*) mà tầng nghiệp vụ chỉ biết qua chữ ký.

Chúng ta có thể dùng cách hiện thực thật hoặc thay bằng giả trong test mà không sửa `makeOrderService`.

~~~ts
const saved: StoredOrder[] = [];

const createOrder = makeOrderService({
  now: () => 1_700_000_000_000,
  createId: () => "ORD-001",
  save: async order => {
    saved.push(order);
  }
});

// Trong unit test bất đồng bộ:
// const result = await createOrder({
//   customerId: "C-01", subtotalInCents: 12_000
// });
// result.id === "ORD-001"
// saved.length === 1
~~~

Object gom **nhiều hàm** vào một hợp đồng. Đây vẫn là **dependency injection bằng hàm**, chỉ khác hình thức đóng gói các phụ thuộc.

### Phân biệt hợp đồng dữ liệu với hợp đồng hiệu ứng

~~~ts
type PriceRules = {
  readonly taxRate: number;
  readonly maxDiscountInCents: number;
};

type PricePorts = {
  readonly loadPrice: (productId: string) => Promise<number>;
  readonly saveQuote: (quote: Quote) => Promise<void>;
};

type Quote = {
  readonly productId: string;
  readonly totalInCents: number;
};
~~~

`PriceRules` gồm **giá trị cấu hình**. `PricePorts` gồm **khả năng có thể phát sinh I/O**. Tách hai loại này sẽ giúp tránh việc một object «cấu hình» ngầm chứa hàm thay đổi cơ sở dữ liệu.

Một số hệ thống ưu tiên các interface theo **capability hẹp** như `Clock`, `InventoryReader`, `OrderWriter`. Thiết kế tốt không cần object khổng lồ chứa mọi dịch vụ của ứng dụng.

## 7. Cách 4 — Môi trường chỉ đọc (*read-only environment*)

Thay vì gom phụ thuộc thành object có thể bị thay đổi tùy ý, ta có thể tạo một **môi trường** `Env` với hợp đồng đọc:

~~~ts
type PricingEnv = Readonly<{
  taxRate: number;
  limitInCents: number;
}>;

type Cart = Readonly<{
  subtotalInCents: number;
  requestedDiscountInCents: number;
}>;

function priceCart(
  cart: Cart,
  env: PricingEnv
): number {
  const discount = Math.min(
    Math.max(cart.requestedDiscountInCents, 0),
    env.limitInCents
  );
  return Math.round(
    (cart.subtotalInCents - discount) * (1 + env.taxRate)
  );
}

const env: PricingEnv = {
  taxRate: 0.08,
  limitInCents: 20_000
};

priceCart(
  { subtotalInCents: 100_000, requestedDiscountInCents: 15_000 },
  env
); // 91_800
~~~

Môi trường chỉ đọc là **một nhóm tham số được đặt tên** và có thể chia sẻ giữa các phép tính. Trong ví dụ này, nếu `cart` và `env` ổn định, `priceCart` là hàm thuần.

### «Readonly» không đồng nghĩa đóng băng runtime

TypeScript `Readonly<T>` chặn gán lại thuộc tính ở các vị trí mà hệ kiểu thấy, nhưng **không đóng băng object khi chạy**, và `Readonly<T>` cũng chỉ áp dụng mức thuộc tính trực tiếp. Một object con hoặc tài nguyên bên trong vẫn có thể thay đổi:

~~~ts
type AppEnv = Readonly<{
  settings: { theme: string };
}>;

const appEnv: AppEnv = {
  settings: { theme: "light" }
};

appEnv.settings.theme = "dark"; // Có thể gán: nested object vẫn mutable.
~~~

Muốn hạn chế sâu hơn, có thể dùng kiểu `DeepReadonly` hoặc cấu trúc dữ liệu bất biến và các biện pháp runtime phù hợp. Ngay cả khi tham chiếu object không đổi, một hàm `env.now()` vẫn có thể cho kết quả khác theo thời gian.

Vì vậy, «môi trường chỉ đọc» nói về **quyền sửa cấu trúc môi trường**, không phải một bảo đảm toàn bộ phép tính đều thuần hoặc mọi dịch vụ đều bất biến.

## 8. Reader: mô hình hàm phụ thuộc môi trường

Một cách nhìn mang tính hàm hơn là coi một phép tính cần môi trường `R` là **một hàm từ môi trường sang kết quả**:

\[
\operatorname{Reader}(R,A) = R\rightarrow A.
\]

Ví dụ:

~~~ts
type Reader<R, A> = (environment: R) => A;

type Env = Readonly<{
  readonly prefix: string;
  readonly locale: string;
}>;

const getPrefix: Reader<Env, string> =
  environment => environment.prefix;

const describeLocale: Reader<Env, string> =
  environment => environment.locale.toUpperCase();

const sampleEnv: Env = {
  prefix: "MSG",
  locale: "vi"
};

getPrefix(sampleEnv);      // "MSG"
describeLocale(sampleEnv); // "VI"
~~~

Reader không tự thêm tính năng mới cho hàm đơn thuần: nó **đặt tên một dạng phép tính**, từ đó có thể định nghĩa những toán tử hợp thành nhất quán. Với môi trường bất biến và hàm thuần, ta có thể suy luận bằng các luật hàm.

### map cho Reader

`mapReader` biến đổi **kết quả** nhưng giữ nguyên nhu cầu môi trường:

~~~ts
function mapReader<R, A, B>(
  source: Reader<R, A>,
  f: (value: A) => B
): Reader<R, B> {
  return env => f(source(env));
}

const localized = mapReader(
  describeLocale,
  locale => "Ngôn ngữ: " + locale
);

localized(sampleEnv); // "Ngôn ngữ: VI"
~~~

Đây là Functor cho Reader. Luật **identity** và **composition** được hiểu theo kết quả của các hàm với cùng mọi môi trường:

\[
\operatorname{mapReader}(\mathrm{id},r) \equiv r
\]

và

\[
\operatorname{mapReader}(g,\operatorname{mapReader}(f,r))
\equiv \operatorname{mapReader}(g\circ f,r).
\]

Hai Reader có thể khác **tham chiếu hàm** trong JavaScript nhưng bằng nhau **theo hành vi** trên cùng môi trường.

## 9. ask, pure và flatMap: hợp thành phụ thuộc môi trường

Reader còn có thể mang cấu trúc Monad:

~~~ts
const askReader = <R>(): Reader<R, R> => env => env;

function pureReader<R, A>(value: A): Reader<R, A> {
  return _environment => value;
}

function flatMapReader<R, A, B>(
  source: Reader<R, A>,
  next: (value: A) => Reader<R, B>
): Reader<R, B> {
  return env => next(source(env))(env);
}
~~~

Ý nghĩa của `flatMapReader`:

1. Chạy `source(env)` để nhận giá trị `a`.
2. Dùng `a` để chọn phép tính tiếp theo `next(a)`, phép tính đó **cũng cần môi trường `R`**.
3. Cung cấp **cùng `env`** cho phép tính tiếp theo.

~~~ts
const greeting: Reader<Env, string> = flatMapReader(
  getPrefix,
  prefix => mapReader(
    describeLocale,
    locale => prefix + " (" + locale + ")"
  )
);

greeting(sampleEnv); // "MSG (VI)"
~~~

Hai phép tính dùng chung một ngữ cảnh, nhưng không cần đọc biến toàn cục. Trong mô hình thuần, ba luật Monad giữ đúng theo **tương đương ngoại diên** của các hàm:

- **Left identity:** `flatMapReader(pureReader(a), f)` tương đương `f(a)`.
- **Right identity:** `flatMapReader(reader, pureReader)` tương đương `reader`.
- **Associativity:** thay cách nhóm chuỗi `flatMapReader` không thay đổi kết quả cho cùng môi trường.

Mô hình Reader rất hữu ích cho **cấu hình bất biến** và những dependency được dùng lại ở nhiều phép tính. Tuy nhiên, với `Reader<R, Promise<A>>`, phép `flatMapReader` ở trên **không tự đợi Promise**; để chuỗi bước bất đồng bộ phụ thuộc nhau cần một bộ kết hợp khác, thường được gọi là `ReaderTask`/`ReaderAsync` trong các thư viện. Không nên gán mọi phép tính có đối số `env` nhãn «thuần» chỉ vì chúng mang kiểu Reader.

## 10. Ba hình thức truyền cùng một phụ thuộc

Giả sử cần lấy giới hạn giảm giá để tính tổng:

~~~ts
type DiscountRule = Readonly<{ maxDiscount: number }>;

function applyCap(amount: number, maximum: number): number {
  return Math.min(Math.max(amount, 0), maximum);
}

// A. Hàm được truyền làm phụ thuộc.
function byFunction(
  amount: number,
  getMaximum: () => number
): number {
  return applyCap(amount, getMaximum());
}

// B. Đối tượng capability.
type DiscountServiceDeps = Readonly<{
  getMaximum: () => number;
}>;

function byObject(
  amount: number,
  deps: DiscountServiceDeps
): number {
  return applyCap(amount, deps.getMaximum());
}

// C. Môi trường dữ liệu chỉ đọc.
function byEnvironment(
  amount: number,
  env: DiscountRule
): number {
  return applyCap(amount, env.maxDiscount);
}

const maximum = 500;
byFunction(900, () => maximum);              // 500
byObject(900, { getMaximum: () => maximum }); // 500
byEnvironment(900, { maxDiscount: maximum }); // 500
~~~

**Ba cách không đối lập nhau về bản chất.** Cùng một ứng dụng có thể truyền `getMaximum` là hàm ở vùng cần khả năng thay đổi, dùng đối tượng ở dịch vụ có nhiều cổng I/O, và sử dụng môi trường giá trị bất biến ở lõi nghiệp vụ.

| Tiêu chí | Truyền hàm trực tiếp | Đối tượng phụ thuộc | Môi trường chỉ đọc |
|---|---|---|---|
| Phạm vi phù hợp | Một hoặc vài khả năng | Nhiều capability có tên | Nhiều giá trị/capability dùng chung |
| Ưu điểm | Ít mã, rõ mục đích | Có giao diện và chỗ mở rộng rõ | Dễ truyền ngữ cảnh qua pipeline |
| Rủi ro | Chữ ký dài nếu nhiều hàm | «God object», ẩn trạng thái trong method | Trở thành «global env» truyền qua mọi tầng |
| Khả năng test | Thay hàm bằng stub | Thay port bằng fake | Cung cấp env test |
| Tính thuần | Phụ thuộc vào hành vi hàm truyền vào | Phụ thuộc vào các method được gọi | Phụ thuộc vào dữ liệu và capability trong env |
| Chi phí | Thấp ở bài toán nhỏ | Rõ ở hệ thống có nhiều port | Hữu ích với cấu hình xuyên nhiều bước |

## 11. Quy tắc thiết kế: phụ thuộc càng hẹp càng tốt

Một antipattern là truyền **toàn bộ `AppContext`** vào mọi hàm:

~~~ts
type HugeContext = {
  readonly database: unknown;
  readonly httpClient: unknown;
  readonly logger: unknown;
  readonly clock: () => number;
  readonly taxRate: number;
  readonly featureFlags: Readonly<Record<string, boolean>>;
};

function calculateTaxBad(
  amount: number,
  context: HugeContext
): number {
  return amount * context.taxRate;
}
~~~

Hàm `calculateTaxBad` chỉ cần một con số nhưng nhận cả khả năng truy cập database và HTTP. Điều đó gây:

- **Coupling không cần thiết:** thay cấu trúc context có thể ảnh hưởng nhiều hàm không liên quan.
- **Capability quá rộng:** callback có thể vô tình đọc/ghi thứ nó không cần.
- **Test rườm rà:** phải tạo object lớn chỉ để cung cấp `taxRate`.
- **Khó biết phụ thuộc thực sự:** chữ ký không thể hiện chính xác nhu cầu của hàm.

Nên thu hẹp:

~~~ts
function calculateTax(
  amount: number,
  taxRate: number
): number {
  return amount * taxRate;
}

type TaxEnv = Readonly<{ taxRate: number }>;

function calculateTaxWithEnv(
  amount: number,
  env: TaxEnv
): number {
  return calculateTax(amount, env.taxRate);
}
~~~

Nếu một loạt hàm thật sự dùng cùng một nhóm cấu hình, `TaxEnv` có ý nghĩa. Nếu chỉ một hàm cần một số, tham số `taxRate` đơn giản hơn.

### Capability-based design

Ngoài chuyện dễ test, đối tượng phụ thuộc hẹp còn hữu ích như cách **chỉ trao quyền cần thiết**. Một hàm chỉ nhận `Clock` không thể gọi `repository.deleteAll()` qua chính đối tượng dependency đó. Dĩ nhiên JavaScript vẫn có các global API, nên hạn chế capability qua chữ ký là **kỷ luật thiết kế**, không phải sandbox bảo mật tuyệt đối.

## 12. Tách dữ liệu khỏi hiệu ứng: functional core, imperative shell

Một chức năng hoàn chỉnh thường được chia thành:

1. **Đọc dữ liệu đầu vào** từ bên ngoài (tác dụng phụ).
2. **Tính toán quyết định** trên dữ liệu đã có (ưu tiên hàm thuần).
3. **Thực hiện hành động** dựa trên quyết định (tác dụng phụ).

~~~ts
type Customer = Readonly<{
  id: string;
  active: boolean;
  purchaseCount: number;
}>;

type Decision =
  | Readonly<{ kind: "approve" }>
  | Readonly<{ kind: "reject"; reason: string }>;

function decideDiscount(customer: Customer): Decision {
  if (!customer.active) {
    return { kind: "reject", reason: "Tài khoản không hoạt động" };
  }
  if (customer.purchaseCount < 3) {
    return { kind: "reject", reason: "Chưa đủ lượt mua" };
  }
  return { kind: "approve" };
}

type DiscountPorts = {
  readonly findCustomer: (id: string) => Promise<Customer | null>;
  readonly recordDecision: (id: string, decision: Decision) => Promise<void>;
};

function makeDiscountWorkflow(ports: DiscountPorts) {
  return async (id: string): Promise<Decision | null> => {
    const customer = await ports.findCustomer(id);
    if (customer === null) return null;

    const decision = decideDiscount(customer);
    await ports.recordDecision(id, decision);
    return decision;
  };
}
~~~

`decideDiscount` là **functional core**: không biết về database. `makeDiscountWorkflow` là **imperative shell** có một hợp đồng rõ với hai cổng I/O. Phân tách này giúp đọc code biết được **điểm nào tương tác thế giới bên ngoài**.

Điểm cần chú ý: `recordDecision` thất bại thì Promise của workflow bị từ chối dù `decideDiscount` đã trả một quyết định đúng. Quyết định nghiệp vụ và khả năng ghi được kết quả là **hai vấn đề riêng**, cần chính sách lỗi thích hợp.

## 13. Ví dụ thực tế: thêm Result để không giấu lỗi

Dùng `null` cho trường hợp không có khách hàng là lựa chọn được phép nếu «không tìm thấy» là kết quả dự kiến. Nhưng nếu repository có thể lỗi, không nên đổi mọi lỗi I/O thành `null` vì sẽ làm mất thông tin:

~~~ts
type Result<A, E> =
  | { readonly tag: "ok"; readonly value: A }
  | { readonly tag: "error"; readonly error: E };

type LookupError =
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Forbidden" };

type CustomerLookup =
  Result<Customer | null, LookupError>;

type CustomerReader = Readonly<{
  findCustomer(id: string): Promise<CustomerLookup>;
}>;

function makeSafeLookup(reader: CustomerReader) {
  return async (id: string):
    Promise<Result<Decision | null, LookupError>> => {
    const result = await reader.findCustomer(id);
    if (result.tag === "error") return result;

    return {
      tag: "ok",
      value: result.value === null
        ? null
        : decideDiscount(result.value)
    };
  };
}
~~~

Ba kết quả được giữ rõ:

- `ok(approve/reject)`: đã đọc được khách hàng và quyết định nghiệp vụ.
- `ok(null)`: truy vấn thành công nhưng không có khách hàng.
- `error(e)`: nguồn dữ liệu không thể đưa ra kết quả đáng tin cậy.

Đối tượng phụ thuộc `reader` chỉ nêu **khả năng cần thiết**. Trong test, ta có thể dùng fake trả mỗi nhánh mà không cần một database thật. Đây là cách các kiểu `Result`/`Option` kết hợp với dependency injection để làm đường lỗi **hiện trong hợp đồng**.

## 14. Bất đồng bộ: Reader thông thường không tự xử lý Promise

Một mẫu có kiểu `Reader<R, Promise<A>>`:

~~~ts
type ReaderAsync<R, A> =
  (env: R) => Promise<A>;

function mapReaderAsync<R, A, B>(
  source: ReaderAsync<R, A>,
  f: (value: A) => B
): ReaderAsync<R, B> {
  return async env => f(await source(env));
}

function flatMapReaderAsync<R, A, B>(
  source: ReaderAsync<R, A>,
  next: (value: A) => ReaderAsync<R, B>
): ReaderAsync<R, B> {
  return async env => next(await source(env))(env);
}
~~~

Hàm `flatMapReaderAsync` **chờ kết quả của bước trước** rồi mới chọn bước tiếp theo; nó khác `flatMapReader` đồng bộ vì có `await`.

~~~ts
type RemoteEnv = Readonly<{
  lookup: (id: string) => Promise<Customer | null>;
}>;

const findCustomerById = (id: string): ReaderAsync<RemoteEnv, Customer | null> =>
  env => env.lookup(id);

const describeCustomer = (id: string): ReaderAsync<RemoteEnv, string> =>
  mapReaderAsync(findCustomerById(id), customer =>
    customer === null ? "Không tìm thấy" : customer.id
  );
~~~

Đây là cách mô hình hóa các tác vụ **được tham số hóa bởi môi trường**. Nó không tự biến I/O thành phép tính thuần; chạy hàm vẫn gọi `lookup`. Khi cần hủy, retry, timeout, quản lý tài nguyên hoặc lỗi có kiểu, phải bổ sung hợp đồng và cơ chế phù hợp thay vì coi `Promise` tự giải quyết mọi vấn đề.

### Tham số hủy cũng là một phụ thuộc

~~~ts
type RequestEnv = Readonly<{
  signal: AbortSignal;
  fetchProfile: (id: string, signal: AbortSignal) => Promise<Customer | null>;
}>;

function getCustomer(id: string): ReaderAsync<RequestEnv, Customer | null> {
  return env => env.fetchProfile(id, env.signal);
}
~~~

`AbortSignal` được truyền rõ đến cổng I/O. Tín hiệu `abort()` chỉ có hiệu lực nếu implementation của `fetchProfile` hỗ trợ ngắt công việc; nó không tự động đóng mọi tài nguyên hoặc hoàn tác các side effect đã xảy ra.

## 15. Phân biệt phụ thuộc cấp ứng dụng và cấp yêu cầu

Một lỗi thiết kế là để môi trường toàn ứng dụng giữ thông tin đáng lẽ thuộc **từng request**, khiến các thao tác đồng thời dùng nhầm ngữ cảnh:

| Cấp độ | Ví dụ | Vòng đời thường thấy |
|---|---|---|
| Cấu hình ứng dụng | Endpoint, giới hạn chung, feature configuration | Được tạo khi khởi động, có chính sách cập nhật |
| Dịch vụ dùng chung | Connection pool, logger, HTTP client | Dài hơn một request; có chủ sở hữu cấp ứng dụng |
| Ngữ cảnh request | Request ID, actor, deadline, AbortSignal | Chỉ dùng cho một yêu cầu |
| Dữ liệu bước tính | Giá trị đơn hàng, subtotal, kết quả đọc | Truyền cho những hàm thực sự cần |

Ví dụ:

~~~ts
type AppServices = Readonly<{
  loadCustomer: (id: string) => Promise<Customer | null>;
}>;

type RequestContext = Readonly<{
  requestId: string;
  actorId: string;
  signal: AbortSignal;
}>;

function makeHandler(services: AppServices) {
  return async (
    id: string,
    request: RequestContext
  ): Promise<Customer | null> => {
    if (request.signal.aborted) {
      throw request.signal.reason ?? new Error("Request bị hủy");
    }
    return services.loadCustomer(id);
  };
}
~~~

Đoạn code tách rõ dịch vụ dài hạn và ngữ cảnh ngắn hạn. Nó **chưa** truyền hủy vào `loadCustomer`, nên chỉ kiểm tra được tín hiệu **trước khi bắt đầu**; muốn hủy lúc đang đọc, cần thay chữ ký cổng thành `loadCustomer(id, signal)` và hiện thực driver có hỗ trợ hủy.

**Môi trường chỉ đọc không có nghĩa không được thay cấu hình bao giờ.** Có thể tạo bản cấu hình mới cho request mới hoặc dùng phiên bản/snapshot xác định. Điều quan trọng là mỗi phép tính có một **hợp đồng rõ về thời điểm và tính nhất quán của dữ liệu môi trường**.

## 16. Quyền sở hữu tài nguyên khi dependency có vòng đời

Đôi khi một object phụ thuộc chứa connection hoặc handle. Khi ấy cần phân biệt:

- **Dependency được mượn:** hàm sử dụng không sở hữu, **không tự đóng**.
- **Dependency được cấp phát trong phạm vi:** hàm điều phối sở hữu và phải đóng khi hoàn tất.
- **Dependency do pool quản lý:** giải phóng thường là **trả lease về pool**, không nhất thiết đóng kết nối vật lý.

~~~ts
type DbSession = {
  find(id: string): Promise<Customer | null>;
  close(): Promise<void>;
};

type SessionFactory = () => Promise<DbSession>;

async function withSession<A>(
  createSession: SessionFactory,
  use: (session: DbSession) => Promise<A>
): Promise<A> {
  const session = await createSession();
  try {
    return await use(session);
  } finally {
    await session.close();
  }
}

function makeCustomerLookup(
  createSession: SessionFactory
) {
  return (id: string) =>
    withSession(createSession, session => session.find(id));
}
~~~

`makeCustomerLookup` nhận **factory** thay vì một session đã mở. Mỗi lời gọi tạo phạm vi sở hữu mới. Điều này tránh tình trạng nhiều request cùng nghĩ rằng chúng có quyền đóng một session dùng chung.

Mẫu trên không xử lý mọi tình huống: nếu `close()` ném lỗi, lỗi cleanup có thể che lỗi đọc; nếu `createSession` cấp phát một phần rồi thất bại, bản thân factory cần dọn phần đó. Nếu trả stream/lazy iterator còn cần session sau khi `withSession` kết thúc, tài nguyên sẽ **đóng quá sớm**. Khi đó cần một API streaming có hợp đồng hủy/đóng riêng.

## 17. Kiểm thử: thay phụ thuộc thay vì thay môi trường toàn cục

Một ưu điểm thực tế của function/object/env injection là có thể tạo dữ liệu test ngay trong phạm vi từng bài kiểm thử.

### Test hàm thuần

~~~ts
const customer: Customer = {
  id: "C-1",
  active: true,
  purchaseCount: 4
};

const decision = decideDiscount(customer);
console.assert(decision.kind === "approve");
~~~

Không cần database, clock, network hay mock.

### Test workflow với fake object

~~~ts
const savedDecisions: {
  readonly id: string;
  readonly decision: Decision;
}[] = [];

const handleDiscount = makeDiscountWorkflow({
  findCustomer: async id => id === "C-1" ? customer : null,
  recordDecision: async (id, item) => {
    savedDecisions.push({ id, decision: item });
  }
});

async function testWorkflow(): Promise<void> {
  const result = await handleDiscount("C-1");
  console.assert(result?.kind === "approve");
  console.assert(savedDecisions.length === 1);
  console.assert(savedDecisions[0].id === "C-1");

  const missing = await handleDiscount("UNKNOWN");
  console.assert(missing === null);
  console.assert(savedDecisions.length === 1);
}
~~~

Test này kiểm cả **giá trị** và **tác dụng phụ được quan sát qua fake**. Mọi thay đổi xảy ra trong mảng test cục bộ, không cần chỉnh môi trường toàn cục.

### Test phụ thuộc thời gian

~~~ts
const expiredAt = 1_700_000_000_000;

console.assert(
  isExpired(expiredAt, () => expiredAt - 1) === false
);
console.assert(
  isExpired(expiredAt, () => expiredAt) === true
);
~~~

Không phải ngủ một khoảng thời gian hoặc thay `Date.now` của toàn tiến trình; kết quả ổn định.

### Test lỗi và hủy

Khi fake trả lỗi hoặc ném ngoại lệ, cần kiểm xem workflow có truyền lỗi đúng hợp đồng không, có gọi save ngoài ý muốn không và có giải phóng tài nguyên khi kết thúc không. Với phụ thuộc bất đồng bộ, kiểm thử nên đợi các Promise để tránh kết luận trước khi tác dụng phụ đã hoàn tất.

## 18. Cấu hình ở composition root

Trong một ứng dụng, nơi **lắp ráp các dependency thật** thường được gọi là *composition root*: điểm khởi tạo các adapter, cấu hình và workflow trước khi tiếp nhận request.

~~~ts
type OrderStorage = Readonly<{
  save: (order: StoredOrder) => Promise<void>;
}>;

function buildOrderApp(
  storage: OrderStorage,
  config: Readonly<{ idPrefix: string }>
) {
  let sequence = 0;

  return makeOrderService({
    now: () => Date.now(),
    createId: () => config.idPrefix + "-" + (++sequence),
    save: order => storage.save(order)
  });
}
~~~

Ở đây, nguồn thời gian và bộ đếm được **lắp ráp ở biên**, không bị tạo ngầm trong code nghiệp vụ. Tuy nhiên:

- `sequence` là trạng thái mutable trong closure và chỉ phù hợp cho một ví dụ đơn giản chạy trong một tiến trình; nó **không phải** cơ chế tạo ID duy nhất an toàn trên nhiều instance, sau restart hoặc dưới yêu cầu đồng thời phức tạp.
- `Date.now` là một phụ thuộc biến động; `makeOrderService` dễ test khi thay clock qua deps, nhưng toàn bộ hệ thống vẫn có tác dụng phụ ở biên.
- Trong hệ thống thật, nên dùng một dịch vụ sinh ID có bảo đảm phù hợp miền nghiệp vụ.

Chính *composition root* quyết định nối **adapter thật** với **hợp đồng thuần hóa của ứng dụng**. Unit test có thể thay bằng fake, còn integration test xác minh adapter có thực sự tuân đúng hợp đồng.

## 19. Những sai lầm thiết kế phổ biến

| Sai lầm | Vì sao có vấn đề | Cách cải thiện |
|---|---|---|
| Gọi biến toàn cục trong mọi hàm | Tạo phụ thuộc ẩn, test khó lặp lại | Truyền giá trị hoặc capability rõ ràng |
| Bắt mọi hàm nhận `AppContext` khổng lồ | Coupling cao và quyền quá rộng | Thu hẹp interface theo nhu cầu |
| Tưởng `Readonly<T>` là bất biến tuyệt đối | Object lồng, function và runtime vẫn có state | Phân biệt readonly kiểu và bất biến thật |
| Dùng closure rồi mặc định nó thuần | Closure có thể đọc/ghi biến mutable | Kiểm soát giá trị bị capture |
| Mock mọi thứ kể cả phép cộng/định dạng | Test rườm rà, che mất logic | Kiểm hàm thuần bằng input/output |
| Trả `null` cho mọi lỗi I/O | Che lỗi thật thành «không có dữ liệu» | Dùng `Result`/kiểu lỗi phân biệt |
| Chỉ truyền service nhưng không nói ai đóng | Dùng sau khi đóng hoặc rò rỉ tài nguyên | Quy định ownership và bracket |
| Dùng Reader đồng bộ cho tác vụ Promise rồi quên `await` | Logic phụ thuộc chạy sai thứ tự | Dùng combinator async thích hợp |
| Tạo nhiều tầng DI/factory không cần thiết | Tăng độ phức tạp hơn giá trị | Ưu tiên tham số đơn giản khi đủ |
| Tạo service locator toàn cục | Phụ thuộc ẩn sau hàm lookup | Inject rõ ở nơi sử dụng |

## 20. Bài tập vận dụng

**Bài 1 — Phụ thuộc ẩn.** Cho `function greeting(name) { return name + Date.now(); }`. Vì sao chữ ký chưa đầy đủ? Hãy đưa thời gian thành dữ liệu đầu vào để hàm thuần.

**Bài 2 — Truyền hàm.** Viết hàm `isWorkingHour(clock: () => number)` với clock trả giờ trong ngày từ 0 đến 23; kiểm tra giờ 9 và 23 bằng fake.

**Bài 3 — Factory.** Viết `makeGreeter(prefix)` trả hàm nhận tên và trả chuỗi. Nếu `prefix` là chuỗi bất biến, kết quả có phụ thuộc trạng thái ngoài không?

**Bài 4 — Đối tượng phụ thuộc.** Một workflow cần đọc sản phẩm và ghi đơn hàng. Thiết kế `ProductReader`, `OrderWriter` với chữ ký tối thiểu, sau đó viết factory workflow nhận hai capability đó.

**Bài 5 — Readonly.** Vì sao `Readonly<{ settings: { mode: string } }>` vẫn cho phép đổi `settings.mode`? Đề xuất một cách biểu diễn kiểu để giảm rủi ro mutation.

**Bài 6 — Reader.** Chứng minh `mapReader(source, id)(env) = source(env)` và `flatMapReader(pureReader(a), f)(env) = f(a)(env)`.

**Bài 7 — Async Reader.** Viết `flatMapReaderAsync` từ một `lookup` trả Promise rồi chỉ ghi một bản ghi nếu tìm được. Điều gì xảy ra nếu quên `await` trước khi quyết định?

**Bài 8 — Lỗi nghiệp vụ.** Phân biệt khách hàng không tồn tại với database không truy cập được. Nên dùng chữ ký `Customer | null`, `Result<Customer | null, E>` hay kiểu khác khi cả hai khả năng đều quan trọng?

**Bài 9 — Ownership.** Một singleton service chia sẻ session database mutable giữa nhiều request và mỗi request tự gọi `close()`. Nêu rủi ro và đề xuất phạm vi sở hữu rõ ràng hơn.

**Bài 10 — Lựa chọn thiết kế.** Với ba tình huống (a) hàm chỉ cần thuế suất, (b) dịch vụ cần ba cổng I/O, (c) chuỗi phép tính cần môi trường cấu hình chung, hãy chọn giữa tham số giá trị, dependency object và Reader; giải thích vì sao.

### Gợi ý đáp án

1. `Date.now()` là input ẩn biến động; dùng `greeting(name: string, nowMs: number)` để kết quả chỉ phụ thuộc tham số.
2. `const isWorkingHour = (clock: () => number) => { const hour = clock(); return hour >= 9 && hour < 18; };`. Fake `() => 9` cho `true`, `() => 23` cho `false`.
3. `const makeGreeter = (prefix: string) => (name: string) => prefix + name;`. Khi các giá trị và phép toán không biến động, hàm trả về thuần.
4. `type ProductReader = { find(id: string): Promise<Product | null> };` và `type OrderWriter = { save(order: Order): Promise<void> };`; workflow dùng `find`, quyết định tạo đơn rồi `save`. Các kiểu `Product/Order` được xác định theo miền bài toán.
5. `Readonly` áp dụng nông; cần định nghĩa `settings: Readonly<{ mode: string }>`, hoặc một kiểu deep-readonly, đồng thời quản lý mutation tại runtime.
6. `mapReader(source, id)(env) = id(source(env)) = source(env)`. `flatMapReader(pureReader(a), f)(env) = f(pureReader(a)(env))(env) = f(a)(env)`.
7. `flatMapReaderAsync(source, a => env => a === null ? Promise.resolve(undefined) : env.save(a))`. Phải đợi `lookup` trả giá trị rồi mới quyết định; bỏ `await` khiến logic xử lý một Promise thay vì bản ghi.
8. Dùng `Result<Customer | null, E>` hoặc `Result<Option<Customer>, E>`, để phân biệt `ok(null)` và `error(e)`.
9. Một request có thể đóng session khi request khác còn dùng. Dùng factory cấp session riêng theo phạm vi/bracket, hoặc pool trả lease với quyền sở hữu rõ.
10. (a) Tham số `taxRate` đơn giản nhất; (b) dependency object với các port có tên; (c) env/Reader thích hợp nếu nhiều phép tính thực sự cần cùng ngữ cảnh. Không bắt buộc ba trường hợp dùng cùng một kỹ thuật.

## 21. Checklist thiết kế phụ thuộc theo phong cách hàm

1. **Hiện hay ẩn?** Những giá trị và capability nào thực sự làm kết quả thay đổi?
2. **Thuần hay hiệu ứng?** Có thể chuyển thời gian/cấu hình thành giá trị dữ liệu và giữ lõi thuần không?
3. **Đủ hẹp chưa?** Hàm có nhận nhiều quyền hơn cần thiết chỉ vì tiện truyền một object lớn không?
4. **Hình thức phù hợp?** Một tham số/hàm là đủ, hay cần object với nhiều cổng, hay Reader cho môi trường xuyên nhiều phép tính?
5. **Bất biến thực sự?** Có mutable state trong closure, nested object hoặc dependency function không?
6. **Phân loại lỗi?** Thiếu dữ liệu và lỗi I/O có được biểu diễn riêng không?
7. **Bất đồng bộ?** Các bước phụ thuộc có được `await` đúng; timeout/cancel có hợp đồng thật không?
8. **Ownership?** Ai tạo và ai đóng connection, listener, transaction hay stream?
9. **Kiểm thử?** Có thể thay capability bằng fake cục bộ và kiểm logic thuần bằng input/output không?
10. **Composition root?** Adapter thật và cấu hình được lắp ráp ở một điểm rõ ràng thay vì phát tán lệnh khởi tạo trong logic nghiệp vụ không?
11. **Chi phí thiết kế?** Abstraction mới có giảm coupling và tăng khả năng kiểm chứng hơn số lớp/factory mà nó tạo ra không?

Quản lý phụ thuộc theo phong cách hàm không có nghĩa **mọi thứ phải là một hàm thuần** hoặc **cấm dùng đối tượng**. Ta nên **truyền những gì phép tính cần**, dùng **hàm** cho hành vi nhỏ, **đối tượng** cho nhóm capability và **môi trường chỉ đọc/Reader** cho ngữ cảnh chung có thể hợp thành. Khi kết hợp với dữ liệu bất biến, kiểu lỗi rõ ràng và quyền sở hữu tài nguyên tường minh, cách tổ chức này giúp giảm trạng thái ẩn, tăng khả năng kiểm thử và cô lập tác dụng phụ mà không phải đánh đổi sự đơn giản của những trường hợp nhỏ.
