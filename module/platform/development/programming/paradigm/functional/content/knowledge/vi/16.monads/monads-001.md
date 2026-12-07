# Bài toán phép tính sau phụ thuộc kết quả của phép tính trước

Trong nhiều chương trình, một bước xử lý chỉ có thể được xác định **sau khi đã biết giá trị do bước trước trả về**. Chẳng hạn, để báo phí vận chuyển, hệ thống phải đọc mã khách hàng, tìm khách hàng, lấy khu vực của người đó, rồi mới biết phải tìm biểu phí của khu vực nào. Nếu mã không hợp lệ, khách hàng không tồn tại hoặc khu vực chưa được hỗ trợ, quy trình không thể đi tiếp như bình thường.

**Monad** giúp diễn đạt loại phụ thuộc ấy bằng phép ghép hàm như `flatMap` (còn gọi là `bind` hoặc `chain`). Nhờ đó, các phép tính vẫn được tổ chức thành những hàm nhỏ, trong khi ngữ cảnh như “có thể thiếu kết quả”, “có thể gặp lỗi” hoặc “bất đồng bộ” được truyền qua các bước có quy tắc.

Bài học thuộc chương **Monad** của module **FUNCTIONAL_PROGRAMMING**, tiếp nối tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và cách kiểm soát tác dụng phụ. Mục tiêu là **nhận diện sự phụ thuộc dữ liệu**, hiểu vì sao `map` và Applicative chưa biểu đạt đầy đủ trường hợp này, viết được chuỗi `flatMap` dễ đọc, và biết khi nào dùng `Option`, `Result` hoặc `Promise`.

## 1. Bài toán cụ thể: tính phí vận chuyển từ mã khách hàng

Giả sử một API nhận chuỗi `customerId`, rồi thực hiện các bước:

1. Phân tích chuỗi thành số nguyên dương.
2. Dùng số đó để tra khách hàng.
3. Đọc `zone` của khách hàng vừa tìm được.
4. Dùng `zone` để tra phí vận chuyển.
5. Trả về một báo giá gồm tên khách hàng, khu vực và phí.

~~~text
Chuỗi customerId
        |
        v
 parseCustomerId(raw)
        |  Some(id) hoặc None
        v
 findCustomer(id)
        |  Some(customer) hoặc None
        v
 feeForZone(customer.zone)
        |  Some(fee) hoặc None
        v
 Tạo ShippingQuote
~~~

Các mũi tên thể hiện **phụ thuộc giá trị**: không thể biết phải gọi `findCustomer` với số nào trước khi phân tích mã; cũng không thể biết khu vực cần tra trước khi đã tìm được khách hàng.

Một bộ dữ liệu mẫu:

~~~ts
type Customer = Readonly<{
  id: number;
  name: string;
  zone: string;
}>;

type ShippingQuote = Readonly<{
  customerId: number;
  customerName: string;
  zone: string;
  feeVnd: number;
}>;

const customers: readonly Customer[] = [
  { id: 101, name: "Lan", zone: "north" },
  { id: 102, name: "Minh", zone: "south" },
  { id: 103, name: "An", zone: "unknown" }
];

const zoneFees: Readonly<Record<string, number>> = {
  north: 25_000,
  south: 35_000
};
~~~

`customers` và `zoneFees` chỉ là dữ liệu cố định dùng để minh họa; phần mềm thật có thể lấy chúng từ cơ sở dữ liệu hay API. Phân biệt hai trường hợp này rất quan trọng khi bàn đến tính thuần và tác dụng phụ.

## 2. Vì sao `map` chưa đủ?

Một hàm thuần thông thường có kiểu `A -> B`. Khi tính toán còn mang ngữ cảnh, chẳng hạn `Option<A>` (có thể có hoặc không có giá trị), Functor cho phép áp dụng một hàm thuần bên trong ngữ cảnh:

\[
\operatorname{map}:(A\to B)\to M<A>\to M<B>.
\]

Nhưng trong bài toán tra cứu, hàm lấy khách hàng không trả trực tiếp `Customer`. Nó trả `Option<Customer>` vì có thể không tìm thấy:

~~~text
findCustomer : number -> Option<Customer>
~~~

Nếu `map` được dùng để gọi `findCustomer` bên trong `Option<number>`, kiểu kết quả sẽ là:

~~~text
map(findCustomer, Option<number>)
    -> Option<Option<Customer>>
~~~

Ta đã nhận được **ngữ cảnh lồng ngữ cảnh**. Khi tiếp tục thêm bước tra phí, các lớp lồng nhau sẽ khiến chương trình rườm rà.

Điều ta cần là một phép có thể gọi hàm `A -> M<B>` dựa trên giá trị bên trong `M<A>`, rồi giữ kết quả cuối trong **một lớp ngữ cảnh**:

\[
\operatorname{flatMap}:M<A>\times(A\to M<B>)\to M<B>.
\]

Đọc theo lời: “Nếu phép tính trước có giá trị `a` thì dùng `a` để **tạo và thực hiện phép tính tiếp theo**; còn trường hợp không có giá trị được xử lý theo quy tắc của ngữ cảnh”.

Phép `flatMap` không đơn thuần là đổi tên cho `map`: nó **cho phép bước sau được lựa chọn dựa trên giá trị trước**, đồng thời loại bỏ một lớp ngữ cảnh dư ra.

## 3. Dựng `Option` và `flatMapOption` từ đầu

Ta biểu diễn sự có mặt hay vắng mặt của một giá trị bằng một kiểu hợp (*discriminated union*) trong TypeScript:

~~~ts
type Option<T> =
  | Readonly<{ kind: "some"; value: T }>
  | Readonly<{ kind: "none" }>;

const some = <T>(value: T): Option<T> => ({
  kind: "some",
  value
});

const none = <T>(): Option<T> => ({
  kind: "none"
});

function mapOption<A, B>(
  input: Option<A>,
  f: (value: A) => B
): Option<B> {
  return input.kind === "some"
    ? some(f(input.value))
    : none<B>();
}

function flatMapOption<A, B>(
  input: Option<A>,
  next: (value: A) => Option<B>
): Option<B> {
  return input.kind === "some"
    ? next(input.value)
    : none<B>();
}
~~~

`flatMapOption` có hai nhánh quan trọng:

- Với `some(a)`, nó gọi `next(a)` và trả **nguyên ngữ cảnh** mà `next` cung cấp.
- Với `none`, nó trả `none` và **không gọi** `next`. Vì thế, những bước sau không phải tự kiểm tra giá trị vắng mặt nhiều lần.

Bản cài đặt sử dụng hàm thuần và tạo dữ liệu `Option` mới; nó không sửa đối tượng đầu vào. `Readonly` biểu thị ý định bất biến trong kiểm tra kiểu TypeScript, nhưng không tự làm đối tượng bị đóng băng tại runtime.

### Viết các bước của bài toán

~~~ts
function parseCustomerId(raw: string): Option<number> {
  const text = raw.trim();
  if (!/^[1-9]\d*$/.test(text)) return none<number>();

  const id = Number(text);
  return Number.isSafeInteger(id)
    ? some(id)
    : none<number>();
}

function findCustomer(id: number): Option<Customer> {
  const customer = customers.find(item => item.id === id);
  return customer === undefined
    ? none<Customer>()
    : some(customer);
}

function feeForZone(zone: string): Option<number> {
  const fee = zoneFees[zone];

  // 0 VND là giá trị hợp lệ; không được xem 0 như "không có".
  return fee === undefined
    ? none<number>()
    : some(fee);
}
~~~

Hàm `findCustomer` phụ thuộc vào dữ liệu mẫu `customers` cố định trong ví dụ. Để một thiết kế thật có tính thuần tại ranh giới rõ ràng hơn, ta có thể truyền bảng dữ liệu bất biến như một tham số hoặc truyền một hàm tra cứu thuần. Nếu thay bằng truy vấn database thì phép tra cứu thuộc ranh giới I/O.

### Hợp thành theo phụ thuộc bằng `flatMap`

~~~ts
function quoteShipping(rawId: string): Option<ShippingQuote> {
  return flatMapOption(parseCustomerId(rawId), id =>
    flatMapOption(findCustomer(id), customer =>
      mapOption(feeForZone(customer.zone), feeVnd => ({
        customerId: customer.id,
        customerName: customer.name,
        zone: customer.zone,
        feeVnd
      }))
    )
  );
}

console.log(quoteShipping("101"));
// {
//   kind: "some",
//   value: {
//     customerId: 101, customerName: "Lan",
//     zone: "north", feeVnd: 25000
//   }
// }

console.log(quoteShipping("999")); // { kind: "none" }
console.log(quoteShipping("103")); // { kind: "none" }
console.log(quoteShipping("abc")); // { kind: "none" }
~~~

Ở biểu thức này, các tham số `id` và `customer` đi từ bước trước sang bước sau, đúng như quan hệ phụ thuộc nghiệp vụ:

- `findCustomer(id)` chỉ được tạo khi phân tích thành công `id`.
- `feeForZone(customer.zone)` chỉ được tạo khi đã tìm được `customer`.
- Hàm cuối tạo `ShippingQuote` thuần từ các giá trị đã có nên `mapOption` là đủ.

**Không phải tất cả bước đều cần `flatMap`.** Chỉ khi callback trả lại ngữ cảnh `Option<...>` mới cần `flatMapOption`. Nếu callback chỉ trả giá trị bình thường, hãy dùng `mapOption`.

## 4. Nhìn rõ khác biệt giữa `map`, `flatMap` và `join`

Với `Option`, có thể định nghĩa phép loại bỏ một lớp ngữ cảnh lồng:

~~~ts
function joinOption<T>(input: Option<Option<T>>): Option<T> {
  return input.kind === "some"
    ? input.value
    : none<T>();
}

const nested = mapOption(
  some(101),
  findCustomer
); // Option<Option<Customer>>

const flattened = joinOption(nested); // Option<Customer>
const chained = flatMapOption(some(101), findCustomer);

console.log(flattened.kind); // "some"
console.log(chained.kind);   // "some"
~~~

Có thể hiểu về mặt đại số:

\[
\operatorname{flatMap}(ma,f)
=
\operatorname{join}(\operatorname{map}(f,ma)).
\]

Ba kiểu thao tác:

| Phép | Hàm nhận vào | Kết quả |
| --- | --- | --- |
| `map` | `A -> B` | `M<B>` |
| `map` với hàm trả ngữ cảnh | `A -> M<B>` | `M<M<B>>` |
| `flatMap` | `A -> M<B>` | `M<B>` |

`join` cho thấy Monad có khả năng làm phẳng ngữ cảnh lồng. Tuy nhiên, “làm phẳng” phải giữ **ngữ nghĩa của ngữ cảnh**, chứ không phải tùy tiện bỏ một lớp dữ liệu. Với `Option`, `none` lan truyền; với `Result`, lỗi được lan truyền; với danh sách, `flatMap` nối các danh sách kết quả theo thứ tự.

## 5. Khi cần biết lý do thất bại: `Result` thay cho `Option`

`Option` phù hợp khi chỉ quan tâm có hay không. Nhưng một API thực tế thường cần phân biệt **mã sai**, **khách hàng không tồn tại** và **khu vực không được hỗ trợ**. Ta dùng `Result<T, E>`:

~~~ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

const success = <T, E>(value: T): Result<T, E> => ({
  ok: true,
  value
});

const failure = <T, E>(error: E): Result<T, E> => ({
  ok: false,
  error
});

function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return input.ok
    ? next(input.value)
    : failure<B, E>(input.error);
}

function mapResult<A, B, E>(
  input: Result<A, E>,
  f: (value: A) => B
): Result<B, E> {
  return input.ok
    ? success<B, E>(f(input.value))
    : failure<B, E>(input.error);
}
~~~

Khi `input` thất bại, `flatMapResult` giữ nguyên `error` mà không chạy bước tiếp. Kiểu lỗi `E` phải tương thích giữa các bước. Để làm điều đó mà không đánh mất thông tin, ta dùng lỗi phân loại:

~~~ts
type QuoteError =
  | Readonly<{ type: "invalid-id"; raw: string }>
  | Readonly<{ type: "not-found"; customerId: number }>
  | Readonly<{ type: "unsupported-zone"; zone: string }>;

function parseIdResult(
  raw: string
): Result<number, QuoteError> {
  const parsed = parseCustomerId(raw);
  return parsed.kind === "some"
    ? success<number, QuoteError>(parsed.value)
    : failure<number, QuoteError>({
        type: "invalid-id", raw
      });
}

function findCustomerResult(
  id: number
): Result<Customer, QuoteError> {
  const customer = findCustomer(id);
  return customer.kind === "some"
    ? success<Customer, QuoteError>(customer.value)
    : failure<Customer, QuoteError>({
        type: "not-found", customerId: id
      });
}

function feeForZoneResult(
  zone: string
): Result<number, QuoteError> {
  const fee = feeForZone(zone);
  return fee.kind === "some"
    ? success<number, QuoteError>(fee.value)
    : failure<number, QuoteError>({
        type: "unsupported-zone", zone
      });
}
~~~

Hợp thành:

~~~ts
function quoteShippingResult(
  rawId: string
): Result<ShippingQuote, QuoteError> {
  return flatMapResult(parseIdResult(rawId), id =>
    flatMapResult(findCustomerResult(id), customer =>
      mapResult(feeForZoneResult(customer.zone), feeVnd => ({
        customerId: customer.id,
        customerName: customer.name,
        zone: customer.zone,
        feeVnd
      }))
    )
  );
}

console.log(quoteShippingResult("not-a-number"));
// { ok: false, error: { type: "invalid-id", raw: "not-a-number" } }

console.log(quoteShippingResult("999"));
// { ok: false, error: { type: "not-found", customerId: 999 } }

console.log(quoteShippingResult("103"));
// { ok: false, error: { type: "unsupported-zone", zone: "unknown" } }
~~~

Cách biểu diễn này có ưu điểm: **mỗi bước biết cách báo lỗi của mình**, còn quy tắc nối chuỗi trong `flatMapResult` quyết định dừng lại và giữ lỗi đầu tiên. Hàm gọi có thể phân nhánh theo `error.type` thay vì đoán nguyên nhân từ một chuỗi thông báo.

### Không tự động gom được mọi lỗi

`flatMapResult` như trên **dừng ở lỗi đầu tiên**, vì bước sau có thể không tồn tại nếu bước trước thất bại. Đây là điều tự nhiên đối với quy trình phụ thuộc. Nếu kiểm tra ba ô biểu mẫu hoàn toàn độc lập và muốn thu thập cả ba lỗi cùng lúc, một **Applicative Validation** với phép kết hợp danh sách lỗi thường phù hợp hơn.

## 6. Applicative và Monad khác nhau ở đâu?

Cả Applicative lẫn Monad đều có thể ghép những giá trị trong ngữ cảnh. Điểm phân biệt nằm ở **cách xác định phép tính tiếp theo**.

~~~text
Applicative: cấu trúc công việc xác định trước

    fa : F<A> ----\
                   +---- combine ---- F<C>
    fb : F<B> ----/

Monad: bước sau do giá trị trước quyết định

    ma : M<A> -> lấy a -> chọn next(a) : M<B> -> M<B>
~~~

Ví dụ độc lập: tải cấu hình phí và tỷ giá từ hai nguồn không liên quan để cộng/chuyển đổi; ta có thể biết cả hai yêu cầu trước khi nhận bất kỳ kết quả nào. Một giao diện Applicative như `liftA2` hoặc `Promise.all` thường làm rõ điều đó.

Ví dụ phụ thuộc: phải tải hồ sơ khách hàng trước, đọc `regionCode` từ hồ sơ rồi **mới biết** API khu vực nào cần gọi. Callback của `flatMap` có quyền nhận `Customer` và trả về phép tính `fetchRegion(customer.regionCode)`.

| Câu hỏi | Applicative | Monad |
| --- | --- | --- |
| Có biết các phép tính đầu vào trước khi có giá trị trước? | Có | Không bắt buộc |
| Phép ghép tiêu biểu | `pure`/`ap`/`liftA2` | `flatMap`/`bind` |
| Hàm kết hợp giá trị | `(A, B) -> C` | `A -> M<B>` |
| Mục tiêu chính | Kết hợp các phép tính độc lập trong ngữ cảnh | Xâu chuỗi các phép tính phụ thuộc giá trị |
| Ví dụ | Kiểm tra email và tên riêng rẽ | Đọc khách hàng rồi tra phí theo khu vực |
| Xử lý lỗi | Có thể tích lũy lỗi với Validation | Thường lan truyền lỗi đầu tiên với Result |

**Monad không đối lập với Applicative.** Một Monad hợp luật thường có thể xây dựng được các phép toán Applicative tương thích. Tuy nhiên, dùng `flatMap` cho mọi thứ có thể che mất sự độc lập vốn có, khiến cơ hội kiểm tra nhiều lỗi hoặc khởi tạo các tác vụ độc lập không được thể hiện rõ.

## 7. Bất đồng bộ: kết quả của lời gọi thứ nhất quyết định lời gọi thứ hai

Tình huống trên đặc biệt quen thuộc trong chương trình có I/O. Giả sử ta phải gọi một API tìm khách hàng, rồi dùng khu vực trong kết quả để gọi API lấy biểu phí.

~~~ts
type RemoteCustomer = Readonly<{
  id: number;
  name: string;
  regionCode: string;
}>;

type RemoteFee = Readonly<{
  regionCode: string;
  feeVnd: number;
}>;

// Được hiện thực ở lớp I/O trong chương trình thực tế.
declare function fetchCustomer(id: number): Promise<RemoteCustomer>;
declare function fetchRegionFee(regionCode: string): Promise<RemoteFee>;

function fetchQuote(
  customerId: number
): Promise<ShippingQuote> {
  return fetchCustomer(customerId).then(customer =>
    fetchRegionFee(customer.regionCode).then(fee => ({
      customerId: customer.id,
      customerName: customer.name,
      zone: fee.regionCode,
      feeVnd: fee.feeVnd
    }))
  );
}
~~~

`Promise.prototype.then` khi callback trả một `Promise<U>` sẽ **đồng hóa** kết quả đó, để lời gọi cuối trả `Promise<U>` thay vì `Promise<Promise<U>>`. Đây là kiểu ghép phụ thuộc gần với `flatMap`.

Viết cùng luồng bằng `async/await`:

~~~ts
async function fetchQuoteWithAwait(
  customerId: number
): Promise<ShippingQuote> {
  const customer = await fetchCustomer(customerId);
  const fee = await fetchRegionFee(customer.regionCode);

  return {
    customerId: customer.id,
    customerName: customer.name,
    zone: fee.regionCode,
    feeVnd: fee.feeVnd
  };
}
~~~

`async/await` thường dễ đọc hơn với nhiều bước tuần tự, nhưng ý tưởng vẫn là **dùng kết quả trước để xây lời gọi sau**. Nếu `fetchCustomer` từ chối, phần thân sau lệnh `await` không tiếp tục bình thường; lời gọi `fetchQuoteWithAwait` trả promise bị từ chối.

### Tại sao không dùng `Promise.all` cho hai bước này?

Không thể tạo `fetchRegionFee(customer.regionCode)` đúng cách trước khi có `customer`. Đoạn mã sau minh họa **sai về thiết kế**:

~~~ts
// Sai: chưa hề có customer.regionCode ở thời điểm lập yêu cầu.
// await Promise.all([
//   fetchCustomer(customerId),
//   fetchRegionFee(unknownRegionCode)
// ]);
~~~

Nếu sau khi lấy khách hàng ta cần tải hai thông tin **độc lập với nhau nhưng đều phụ thuộc cùng khách hàng**, có thể kết hợp cả hai tư duy:

~~~ts
type RemoteTax = Readonly<{ regionCode: string; taxRate: number }>;
declare function fetchRegionTax(regionCode: string): Promise<RemoteTax>;

async function fetchFeeAndTax(customerId: number) {
  const customer = await fetchCustomer(customerId);

  // Cả hai yêu cầu đều được xác định sau khi biết regionCode.
  const [fee, tax] = await Promise.all([
    fetchRegionFee(customer.regionCode),
    fetchRegionTax(customer.regionCode)
  ]);

  return { customer, fee, tax };
}
~~~

**Bước một phụ thuộc** được nối tuần tự; **hai bước bên trong giai đoạn hai độc lập** có thể được phối hợp. Trong `Promise.all`, hai lời gọi tạo promise được thực hiện trước khi chờ kết quả, nhưng không bảo đảm thực thi CPU song song. Nếu một promise bị từ chối, `Promise.all` không tự hủy tác vụ còn lại; phải dùng cơ chế hủy riêng nếu API hỗ trợ.

## 8. Tác dụng phụ nằm ở đâu?

Trong ví dụ `Option` và `Result`, các phép phân tích chuỗi, kiểm tra số và tạo báo giá có thể là **hàm thuần** nếu dữ liệu tra cứu là một snapshot bất biến: cùng đầu vào cho cùng đầu ra, không sửa trạng thái bên ngoài.

Ngược lại, `fetchCustomer` và `fetchRegionFee` thực hiện I/O; dữ liệu có thể thay đổi, mạng có thể thất bại và thời điểm gọi ảnh hưởng kết quả. Monad cho phép **mô tả và phối hợp** các phép tính có ngữ cảnh, chứ không tự biến mọi bước có I/O thành hàm thuần.

Một lựa chọn thiết kế hữu ích là để lớp I/O lấy dữ liệu, rồi truyền những giá trị đã có vào phần nghiệp vụ thuần:

~~~ts
type QuoteInput = Readonly<{
  customer: RemoteCustomer;
  fee: RemoteFee;
}>;

function makeQuote(input: QuoteInput): ShippingQuote {
  return {
    customerId: input.customer.id,
    customerName: input.customer.name,
    zone: input.fee.regionCode,
    feeVnd: input.fee.feeVnd
  };
}

async function fetchAndMakeQuote(
  customerId: number
): Promise<ShippingQuote> {
  const customer = await fetchCustomer(customerId);
  const fee = await fetchRegionFee(customer.regionCode);
  return makeQuote({ customer, fee });
}
~~~

`makeQuote` có thể kiểm thử bằng hai đối tượng tĩnh, không cần mạng. Lớp điều phối sở hữu tác dụng phụ và mối phụ thuộc giữa các yêu cầu.

### Promise có thực sự là một phép tính trì hoãn?

Trong JavaScript, gọi một hàm trả `Promise` thường **khởi động công việc ngay tại thời điểm gọi**. Bản thân `Promise` không bảo đảm tác vụ đang ở trạng thái lười. Nếu muốn biểu diễn một công việc bất đồng bộ **chỉ bắt đầu khi chạy**, có thể dùng hàm không đối số:

~~~ts
type Task<A> = () => Promise<A>;

function flatMapTask<A, B>(
  first: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await first();
    return next(value)();
  };
}

const loadCustomerTask = (id: number): Task<RemoteCustomer> =>
  () => fetchCustomer(id);

const loadFeeTask = (
  customer: RemoteCustomer
): Task<RemoteFee> =>
  () => fetchRegionFee(customer.regionCode);

const loadCustomerAndFee = (
  id: number
): Task<RemoteFee> =>
  flatMapTask(loadCustomerTask(id), loadFeeTask);

// Chưa gọi API khi chỉ tạo Task.
// const fee = await loadCustomerAndFee(101)(); // Bắt đầu khi gọi ().
~~~

Ở đây, `flatMapTask` tạo ra một **mô tả công việc có thể chạy sau**. Việc thực thi vẫn có tác dụng phụ, nhưng thời điểm khởi động rõ ràng hơn. Những lớp `Task` hoàn chỉnh cần thêm chính sách lỗi, hủy tác vụ, chạy lại và quản lý tài nguyên; phiên bản trên chỉ minh họa cơ chế ghép phụ thuộc.

## 9. Ba định luật Monad bảo đảm điều gì?

Một giao diện có tên `flatMap` chưa đủ để trở thành một Monad hợp luật. Thông thường, ta xét hai thao tác:

\[
\operatorname{pure}: A \to M<A>
\]

\[
\operatorname{flatMap}: M<A>\times(A\to M<B>)\to M<B>.
\]

Các luật cơ bản là:

**1. Đơn vị trái (*left identity*):**

\[
\operatorname{flatMap}(\operatorname{pure}(a),f)=f(a).
\]

Nếu đã có giá trị thuần `a`, việc đưa vào ngữ cảnh rồi ghép với `f` có cùng ý nghĩa như gọi `f(a)`.

**2. Đơn vị phải (*right identity*):**

\[
\operatorname{flatMap}(ma,\operatorname{pure})=ma.
\]

Ghép một phép chỉ đưa giá trị trở lại ngữ cảnh không thay đổi ý nghĩa phép tính.

**3. Tính kết hợp (*associativity*):**

\[
\operatorname{flatMap}(\operatorname{flatMap}(ma,f),g)
=
\operatorname{flatMap}
\bigl(ma,a\mapsto\operatorname{flatMap}(f(a),g)\bigr).
\]

Đổi cách nhóm những bước ghép hợp lệ không đổi kết quả theo quan hệ tương đương của ngữ cảnh. Đây **không phải tính giao hoán**: không được đổi tùy ý thứ tự hai phép tính phụ thuộc.

### Ví dụ kiểm tra luật với `Option`

~~~ts
const ofOption = some;

const f = (n: number): Option<number> =>
  n > 0 ? some(n * 2) : none<number>();

const g = (n: number): Option<string> =>
  n % 2 === 0 ? some(String(n)) : none<string>();

const a = 3;
const ma: Option<number> = some(a);

const leftIdentity = flatMapOption(ofOption(a), f);
const fDirect = f(a);

const rightIdentity = flatMapOption(ma, ofOption);

const leftAssoc = flatMapOption(
  flatMapOption(ma, f),
  g
);

const rightAssoc = flatMapOption(
  ma,
  x => flatMapOption(f(x), g)
);

// Các cặp tương ứng cùng nội dung theo ngữ nghĩa Option.
console.log(leftIdentity, fDirect);
console.log(rightIdentity, ma);
console.log(leftAssoc, rightAssoc);
~~~

Luật được hiểu theo **tương đương giá trị và hành vi được mô hình hóa**, không bắt buộc hai đối tượng cùng tham chiếu `===`. Với `Option`, so sánh `kind` và `value` theo giá trị là phù hợp hơn.

Trong chương trình thực, kiểm thử một số ví dụ không thay thế chứng minh luật cho mọi giá trị. Nếu các callback có tác dụng phụ không được mô hình hóa, phép biến đổi dựa trên luật có thể làm thay đổi log, thời gian chạy hoặc trạng thái quan sát được; cần xét kỹ ngữ nghĩa của loại Monad và các hiệu ứng đó.

## 10. `flatMap` không chỉ dành cho lỗi hay Promise

`Array.prototype.flatMap` là một ví dụ gần gũi khác. Một phần tử đầu vào có thể sinh **không, một hoặc nhiều** phần tử đầu ra:

~~~ts
const words = ["fp", "monad"];

const letters = words.flatMap(word => [...word]);

console.log(letters);
// ["f", "p", "m", "o", "n", "a", "d"]
~~~

Ở đây, callback trả một mảng cho mỗi từ. `flatMap` nối các mảng kết quả thành một mảng duy nhất. Nói cách khác, chính giá trị `word` quyết định **danh sách phần tử tiếp theo**.

| Ngữ cảnh | `pure(x)` | `flatMap(mx, f)` có ý nghĩa |
| --- | --- | --- |
| `Option<T>` | `Some(x)` | Có giá trị thì thực hiện `f`, thiếu thì tiếp tục thiếu |
| `Result<T,E>` | `Ok(x)` | Thành công thì thực hiện `f`, lỗi thì giữ lỗi |
| Mảng | `[x]` | Thay từng phần tử bằng một mảng rồi nối kết quả |
| `Promise<T>` | `Promise.resolve(x)` | Chờ giá trị rồi chạy bước trả promise kế tiếp |
| `Task<T>` theo ví dụ | `() => Promise.resolve(x)` | Mô tả một công việc mới, thực hiện bước tiếp khi chạy |

Những ngữ cảnh này có **nghĩa khác nhau**. Không thể suy rằng mọi thứ có `flatMap` đều tự động hợp luật; cần biết `pure`, quan hệ tương đương và cách ghép đã được định nghĩa.

## 11. Những lỗi thiết kế phổ biến

### 11.1. Dùng `map` cho hàm trả ngữ cảnh rồi bỏ qua lớp lồng

Nếu `parseCustomerId` đã trả `Option<number>`, dùng `mapOption(..., findCustomer)` tạo `Option<Option<Customer>>`. Truy cập `customer.name` trực tiếp sẽ không hợp kiểu. Thay bằng `flatMapOption` hoặc `joinOption(mapOption(...))` khi muốn một lớp `Option`.

### 11.2. Dùng giá trị mặc định để giấu lỗi

~~~ts
const customerId = 0; // Không nên dùng 0 thay cho mọi mã bị lỗi.
~~~

Nếu `0` trở thành mã hợp lệ trong tương lai, hoặc hệ thống cần phân biệt mã sai với khách hàng không tìm thấy, cách dùng giá trị mặc định sẽ làm mất thông tin. `Option` hay `Result` giúp biểu diễn chính xác tình huống thiếu dữ liệu hoặc thất bại.

### 11.3. Viết quá nhiều `flatMap` khi bước chỉ biến đổi giá trị

Sau khi đã có `Customer` và phí, việc tạo `ShippingQuote` là phép biến đổi thuần `(Customer, number) -> ShippingQuote`. Dùng `map` ở bước cuối rõ nghĩa hơn việc bọc thêm `some` hoặc `success` không cần thiết trong `flatMap`.

### 11.4. Lẫn lộn phụ thuộc dữ liệu với thứ tự tác dụng phụ

Hai phép gọi API có thể cần thực thi tuần tự vì yêu cầu nghiệp vụ về thứ tự ghi dữ liệu, dù đầu vào của chúng đã biết trước. Ngược lại, hai phép kiểm tra độc lập có thể mô tả bằng Applicative dù runtime vẫn thực hiện tuần tự. **Phụ thuộc dữ liệu** và **ràng buộc thứ tự hiệu ứng** là hai lý do khác nhau để lựa chọn cách phối hợp.

### 11.5. Hứa hẹn tính thuần chỉ vì dùng Monad

`Promise.then`, `flatMapTask` hoặc `flatMapResult` không tự ngăn callback ghi log, thay đổi trạng thái chia sẻ hoặc gọi mạng. Tính thuần là thuộc tính hành vi của phép tính và cách quản lý hiệu ứng; API chỉ hỗ trợ tổ chức mô hình đó.

### 11.6. Để một chuỗi khổng lồ che mất nghiệp vụ

Dù `flatMap` loại bỏ nhiều nhánh kiểm tra, một chuỗi lồng hàng chục bước vẫn khó đọc. Có thể đặt tên cho các bước như `parseId`, `findCustomer`, `loadZone`, `makeQuote`, hoặc dùng `async/await` để diễn đạt một chuỗi bất đồng bộ theo thứ tự. **Một cách tổ chức tốt làm rõ quan hệ phụ thuộc**, không chỉ giảm số dòng code.

## 12. Quy trình chọn phép phối hợp phù hợp

Khi gặp một bài toán nhiều bước, có thể xét lần lượt:

1. **Đánh dấu kiểu của từng bước.** Là `A -> B`, `A -> Option<B>`, `A -> Result<B,E>` hay `A -> Promise<B>`?
2. **Tìm phụ thuộc dữ liệu.** Có cần đọc giá trị `a` để quyết định phép tính `next(a)` tiếp theo không? Nếu có, cần một dạng ghép như `flatMap`.
3. **Chọn ngữ cảnh đúng nghiệp vụ.** Chỉ thiếu giá trị thì `Option`; cần giữ nguyên nhân lỗi thì `Result`; thao tác bất đồng bộ thì `Promise`/`Task`.
4. **Dùng `map` cho phép biến đổi thuần cuối chuỗi.** Nếu callback trả giá trị thường, đừng tạo thêm một lớp ngữ cảnh.
5. **Phân biệt đoạn độc lập với đoạn phụ thuộc.** Các bước độc lập có thể gộp bằng Applicative; những bước phụ thuộc chạy theo kết quả trước.
6. **Kiểm tra hành vi lỗi, rỗng và I/O.** Điều gì xảy ra ở bước thứ hai khi bước một thất bại? Có tác vụ nào đã bắt đầu? Có cần hủy hoặc hoàn nguyên tác dụng phụ không?
7. **Giữ API có tên dễ hiểu và kiểm thử riêng.** Kiểm tra `parseCustomerId`, `findCustomer`, `feeForZone`, rồi kiểm tra toàn chuỗi với các trường hợp thành công và thất bại.

## 13. Bài tập vận dụng

**Bài 1 — phân loại phụ thuộc.** Với một ứng dụng du lịch, hãy phân loại các cặp tác vụ: (a) tải thời tiết và tỷ giá cho hai địa điểm đã biết; (b) tìm mã sân bay từ tên thành phố rồi tải lịch bay theo mã; (c) kiểm tra định dạng email và số điện thoại; (d) lấy `userId` từ phiên đăng nhập rồi đọc giỏ hàng của người đó. Cặp nào có phụ thuộc dữ liệu?

**Bài 2 — tự viết `flatMapOption`.** Dùng `Option<string>` chứa `some("101")`, gọi `parseCustomerId`, rồi gọi `findCustomer`. Kết quả cuối có kiểu gì? Nếu đầu vào là `some("abc")`, callback tra khách hàng có được gọi không?

**Bài 3 — chuyển `map` sang `flatMap`.** Xét `mapOption(some(101), findCustomer)`. Nêu chính xác kiểu kết quả và hai cách biến nó thành `Option<Customer>`.

**Bài 4 — lỗi có cấu trúc.** Chạy `quoteShippingResult` với `"999"`, `"103"` và `"xyz"`. Giải thích vì sao chỉ sử dụng `Option` không thể trả ba lý do thất bại khác nhau nếu không thêm thông tin khác.

**Bài 5 — ghép phụ thuộc và độc lập.** Sau khi tải `RemoteCustomer`, ứng dụng cần tải biểu phí và thuế theo `regionCode`. Hãy thiết kế một bước phụ thuộc để tải khách hàng và một bước độc lập để tải phí/thuế. Mô tả khi nào `Promise.all` là phù hợp.

**Bài 6 — luật Monad.** Với `Option`, hãy viết ba biểu thức minh họa luật đơn vị trái, đơn vị phải và tính kết hợp, sử dụng `some`, `none` và `flatMapOption`. Tại sao dùng `===` với hai đối tượng `Some` khác nhau có thể cho kết luận sai về định luật?

**Bài 7 — nhận diện tác dụng phụ.** Một callback `flatMapTask` gọi API gửi email. Tạo Task, thực thi Task và thực thi lại Task lần thứ hai có ý nghĩa gì? Tại sao điều này khác với việc biến đổi một giá trị `Option` thuần?

**Gợi ý đối chiếu:** Bài 1: (b), (d) phụ thuộc dữ liệu; (a), (c) độc lập. Bài 2: kiểu `Option<Customer>`; `none` ngăn bước tra tiếp. Bài 3: `Option<Option<Customer>>`, xử lý bằng `joinOption` hoặc `flatMapOption`. Bài 4: lỗi lần lượt là `not-found`, `unsupported-zone`, `invalid-id`. Bài 5: `await fetchCustomer` trước, rồi `Promise.all` cho hai phép dựa trên cùng `regionCode`. Bài 6: so sánh theo nội dung/ý nghĩa ngữ cảnh. Bài 7: Task được tạo mà chưa chạy; mỗi lần gọi có thể phát sinh một email mới nên cần chính sách I/O phù hợp.

---

**Ghi nhớ:** Khi phép tính tiếp theo **phụ thuộc vào giá trị của phép tính trước**, ta cần một cách ghép `A -> M<B>` mà không tạo nhiều lớp ngữ cảnh. `flatMap`/`bind` là công cụ cốt lõi của Monad cho việc đó. `Option` lan truyền sự vắng mặt, `Result` giữ lỗi, `Promise` ghép các công việc bất đồng bộ, còn các định luật Monad giúp cách nhóm phép tính nhất quán. Trong thiết kế thực tế, hãy phân biệt các bước độc lập, giữ tác dụng phụ ở ranh giới và dùng `map` cho những phép biến đổi thuần không cần tạo thêm ngữ cảnh.
