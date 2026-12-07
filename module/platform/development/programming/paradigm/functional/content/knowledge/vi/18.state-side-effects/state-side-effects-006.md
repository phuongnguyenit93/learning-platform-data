# Kiểu IO và sự khác nhau giữa dựng mô tả với chạy tác vụ

Một hàm thuần (*pure function*) có thể tính toán từ đầu vào rồi trả kết quả mà không đọc hay thay đổi thế giới bên ngoài. Nhưng chương trình thực tế cần đọc file, gọi API, ghi cơ sở dữ liệu, hiển thị thông báo, lấy thời gian hiện tại và tiếp nhận dữ liệu từ người dùng. Những thao tác này có **tác dụng phụ** (*side effects*) hoặc phụ thuộc trạng thái bên ngoài; không thể loại bỏ chúng chỉ bằng cách chuyển mọi câu lệnh thành hàm.

Một ý tưởng quan trọng của lập trình hàm là **phân biệt giá trị mô tả phép tính có hiệu ứng với hành động thực thi phép tính đó**. Ở một số hệ sinh thái, khái niệm được biểu diễn bởi kiểu **`IO<A>`**: một giá trị đại diện cho một tác vụ có thể tương tác với môi trường và cuối cùng tạo ra giá trị kiểu `A`. Nếu xây dựng đúng theo mô hình này, ta có thể **lắp ghép mô tả của chương trình trước**, sau đó để runtime hoặc ranh giới ứng dụng **thực thi** tác vụ ở thời điểm đã chọn.

Bài thuộc chương **Trạng thái và tác dụng phụ** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối việc kiểm soát hiệu ứng với hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành, Functor/Monad và đánh đổi khi dùng *lazy evaluation*. Các ví dụ chính dùng TypeScript; một ví dụ ngắn bằng Haskell giúp phân biệt **mô hình IO trong ngôn ngữ có hệ kiểu hiệu ứng rõ ràng** với **kỹ thuật trì hoãn bằng hàm trong JavaScript**.

Sau bài học, người học có thể:

- Giải thích khác nhau giữa **tạo một mô tả tác vụ** và **thực thi tác vụ**.
- Tự biểu diễn `IO<A>` đơn giản bằng thunk `() => A` và hợp thành bằng `map`/`flatMap`.
- Phân biệt `IO`, Promise đã tạo và `Task = () => Promise<A>` trong JavaScript.
- Xác định đúng ranh giới chạy tác vụ, số lần thực thi, thứ tự hiệu ứng và xử lý thất bại.
- Thiết kế lõi nghiệp vụ thuần, phần phụ trợ có hiệu ứng và cách kiểm thử bằng dependency injection.
- Nhận diện giới hạn: **đặt tác dụng phụ trong một hàm không tự khiến nó biến mất hoặc bảo đảm kiểu IO hoàn toàn an toàn**.

## 1. Phân biệt phép tính thuần với tác vụ có hiệu ứng

Xét hai hàm TypeScript:

```ts
const calculateTotal = (
  unitPrice: number,
  quantity: number
): number => unitPrice * quantity;

const printTotal = (total: number): void => {
  console.log(`Tổng tiền: ${total}`);
};
```

`calculateTotal` chỉ phụ thuộc đối số và không ghi trạng thái bên ngoài; với cùng các giá trị trong ngữ nghĩa số JavaScript, nó trả cùng kết quả. `printTotal` gọi `console.log`, làm thay đổi hành vi quan sát được của môi trường. Ta phân biệt:

| Phần việc | Ví dụ | Điều gì được quan sát? |
| --- | --- | --- |
| Biến đổi thuần | `calculateTotal(100, 3)` | Kết quả `300` |
| Đọc môi trường | `Date.now()`, đọc biến cấu hình ngoài | Kết quả phụ thuộc thời điểm hoặc trạng thái |
| Ghi môi trường | `console.log`, lưu bản ghi | Trạng thái hay luồng I/O bên ngoài thay đổi |
| Gọi dịch vụ | HTTP, DB, filesystem | Có thời gian chờ, ngoại lệ, thất bại, retry |
| Bất đồng bộ | `Promise`, callback, sự kiện | Cách hoàn tất và thời điểm khởi động cần được xác định |

**Hàm thuần** cho phép suy luận bằng thay thế: thay một lời gọi bằng kết quả tương ứng mà không đổi hành vi quan sát được, trong mô hình và các giả định thích hợp. **Hàm có hiệu ứng** có thể cho kết quả khác theo thời gian hoặc tạo ra một tác động ngoài giá trị trả về.

Ví dụ:

```ts
let counter = 0;

const nextCounter = (): number => {
  counter += 1;
  return counter;
};

nextCounter(); // 1
nextCounter(); // 2
```

Chữ ký `() => number` không nói rằng hàm đọc/sửa biến ngoài. Trong TypeScript, **chữ ký hàm thông thường không tự mã hóa mọi hiệu ứng**. Đây là động lực để ta tổ chức tác vụ có hiệu ứng thành **những giá trị và API tách biệt**.

## 2. Hai giai đoạn: dựng mô tả và chạy tác vụ

Hãy tưởng tượng một yêu cầu “ghi câu chào vào log”:

```ts
console.log("Xin chào");
```

Lệnh trên gây hiệu ứng **ngay khi được thực thi**. Nếu thay bằng một **hàm chưa được gọi**:

```ts
const sayHello = (): void => {
  console.log("Xin chào");
};

// Chỉ tạo ra một hàm; chưa in gì.
sayHello(); // Lúc này mới in "Xin chào".
```

`const sayHello = ...` xây dựng **một giá trị mô tả cách thực hiện công việc** (trong mô hình này là closure). `sayHello()` mới **thực thi** nội dung tác vụ.

Ta có thể diễn đạt bằng sơ đồ:

```mermaid
flowchart LR
    A["Định nghĩa tác vụ"] --> B["Giá trị mô tả: IO<A>"]
    B --> C["Ghép thêm map/flatMap"]
    C --> D["Mô tả chương trình hoàn chỉnh"]
    D --> E["Ranh giới chạy: run()"]
    E --> F["Tác dụng phụ thực sự"]
    F --> G["Kết quả A"]
```

**Mô tả không phải kết quả.** Một giá trị `IO<number>` biểu diễn công việc có thể sinh `number` khi chạy; nó **không nhất thiết đang giữ sẵn một số**. Tương tự, `Task<User>` không phải chính `User`: đó là một tác vụ mà khi thực thi có thể tạo `User`.

Tuy nhiên, cần hai phân biệt quan trọng:

1. **Tạo hàm không tự bảo đảm quá trình tạo là thuần.** Nếu gọi một hàm có hiệu ứng để tạo thunk, hiệu ứng vẫn có thể xảy ra ngay ở lúc dựng.
2. **Không phải mọi triển khai `IO` là cây dữ liệu hay bản kế hoạch được tuần tự hóa.** Trong các hệ sinh thái khác nhau, nó có thể là một mô tả trừu tượng, một closure hoặc một giá trị runtime có biểu diễn khác. “Mô tả trước, chạy sau” là mô hình suy luận; hình thức biểu diễn và người thực thi phụ thuộc ngôn ngữ/thư viện.

## 3. Cài đặt `IO<A>` đồng bộ tối giản bằng TypeScript

Để có một ví dụ tự chứa, ta chọn:

```ts
type IO<A> = () => A;
```

Đây là **định nghĩa mang tính sư phạm**: `IO<A>` chỉ là một hàm không tham số, có thể được gọi để tạo `A`. TypeScript không tự cấm hàm tạo IO có hiệu ứng ngay lúc được dựng và cũng không chứng minh nội dung là thuần. Ta dựa vào **quy ước thiết kế**: *khi xây mô tả, chưa chạy thao tác ngoài; hiệu ứng nằm trong hàm được trả về*.

### `pure`: đưa giá trị vào ngữ cảnh IO

```ts
const pureIO = <A>(value: A): IO<A> =>
  () => value;
```

Ví dụ:

```ts
const getNumber = pureIO(42); // IO<number>
// getNumber() sẽ trả 42.
```

`pureIO` tạo một tác vụ không phải thực hiện hiệu ứng bên ngoài để trả giá trị đã cung cấp. Lưu ý: nếu biểu thức tạo **đối số `value`** có hiệu ứng, hiệu ứng ấy xảy ra trước khi gọi `pureIO`:

```ts
const bad = pureIO(console.log("Đã chạy trước"));
// console.log đã chạy; bad chỉ còn là IO<void>.
```

Muốn trì hoãn `console.log` phải viết:

```ts
const good: IO<void> = () => console.log("Chỉ in khi chạy");
```

**Đây là khác biệt quan trọng giữa bọc một *kết quả đã tính* và bọc một *phép tính chưa thực hiện*.**

### `mapIO`: biến đổi kết quả khi tác vụ được chạy

Với `IO<A>` và hàm `A → B`, ta muốn tạo `IO<B>`:

```ts
function mapIO<A, B>(
  source: IO<A>,
  f: (value: A) => B
): IO<B> {
  return () => f(source());
}
```

Nó **không gọi `source` ở thời điểm `mapIO` được gọi**. Việc chạy `source()` và `f(...)` nằm trong thunk mới.

```ts
const readTime: IO<number> = () => Date.now();

const describeTime: IO<string> = mapIO(
  readTime,
  timestamp => `Thời điểm: ${timestamp}`
);

// Mới dựng describeTime; chưa gọi Date.now() qua thunk này.
const label = describeTime(); // Bây giờ mới đọc thời gian.
```

Theo mô hình này, `map` chỉ thay đổi **giá trị kết quả**, không tự đổi ngữ cảnh hay thực hiện công việc ngay.

### `flatMapIO`: nối bước kế tiếp phụ thuộc vào kết quả

Nếu bước thứ hai cũng trả `IO<B>`, dùng `mapIO` sẽ tạo ngữ cảnh lồng `IO<IO<B>>`. Để nối chúng, cần `flatMapIO`:

```ts
function flatMapIO<A, B>(
  source: IO<A>,
  next: (value: A) => IO<B>
): IO<B> {
  return () => {
    const value = source();
    return next(value)();
  };
}
```

Cách đọc:

1. Chỉ khi chạy IO tổng, mới chạy `source()` để có `A`.
2. Dùng `A` chọn tác vụ tiếp theo qua `next(value)`.
3. Chạy IO thứ hai để có `B`.
4. Trả kết quả cuối cùng.

```ts
const readGreeting: IO<string> = () => "Xin chào";

const greetingProgram = flatMapIO(
  readGreeting,
  greeting => () => {
    console.log(greeting);
    return greeting.length;
  }
);

// Chưa log: mới tạo mô tả chương trình.
const length = greetingProgram();
// Lúc này log "Xin chào" và trả 8.
```

Trong ví dụ, số ký tự `length` được tính theo cách đếm của JavaScript cho chuỗi đang dùng. Với Unicode nói chung, `String.length` đếm UTF-16 code units, không phải số ký tự người dùng nhìn thấy; điều đó độc lập với khái niệm IO.

### `run` có phải phương thức bắt buộc?

Không. Trong biểu diễn bằng hàm, **gọi `io()` chính là chạy**. Một thư viện có thể cung cấp `IO.run()`, `unsafeRunSync()`, interpreter hoặc runtime riêng, tùy thiết kế.

```ts
function runIO<A>(program: IO<A>): A {
  return program();
}
```

`runIO` ở đây chỉ là **ranh giới thực thi được đặt tên rõ ràng**. Việc một API tên `run` không khiến tác vụ tự an toàn; nó chỉ làm địa điểm khởi động hiệu ứng dễ thấy hơn.

## 4. Theo dõi chính xác thời điểm tác dụng phụ xuất hiện

Xây một tác vụ đọc dữ liệu giả lập, rồi ánh xạ và ghi log:

```ts
const events: string[] = [];

const readQuantity: IO<number> = () => {
  events.push("read");
  return 3;
};

const calculate: IO<number> = mapIO(
  readQuantity,
  quantity => {
    events.push("map");
    return quantity * 10;
  }
);

const program: IO<void> = flatMapIO(
  calculate,
  total => () => {
    events.push(`print:${total}`);
  }
);

// Sau khi dựng program:
// events = []

runIO(program);
// events = ["read", "map", "print:30"]
```

Dùng mảng `events` ở đây **chỉ để quan sát thứ tự**, nên bản thân các callback minh họa có hiệu ứng. Thứ tự logic của cách cài đặt `flatMapIO` là:

```text
runIO(program)
    └── chạy readQuantity
          └── map kết quả
                └── tạo IO ghi log
                      └── chạy IO ghi log
```

Nếu gọi lại:

```ts
runIO(program);
// events lại thêm "read", "map", "print:30".
```

Với mô hình thunk không nhớ kết quả, **chạy hai lần thường thực hiện tác dụng phụ hai lần**. Điều này đặc biệt quan trọng khi tác vụ ghi dữ liệu, thanh toán, gửi email hoặc cập nhật trạng thái.

**Không được đồng nhất `IO<A>` với cache kết quả `A`.** Nó là mô tả phép tính có thể chạy; có chạy lại hay không, được memoize hay không, phụ thuộc API và chính sách của chương trình.

## 5. `map`/`flatMap` giữ phép tính có ngữ cảnh hợp thành được

`mapIO` và `flatMapIO` minh họa trực giác Functor/Monad, nhưng chúng có kiểu khác nhau:

| Thao tác | Callback | Kiểu kết quả | Ý nghĩa |
| --- | --- | --- | --- |
| `mapIO` | `A → B` | `IO<B>` | Biến đổi kết quả khi tác vụ chạy |
| `flatMapIO` | `A → IO<B>` | `IO<B>` | Chạy phép tính thứ nhất rồi chọn/chạy tác vụ thứ hai |
| `pureIO` | Giá trị `A` | `IO<A>` | Tạo tác vụ trả một giá trị |
| `runIO` | `IO<A>` | `A` | Thực thi tác vụ tại ranh giới |

Ví dụ nối nhiều bước:

```ts
type Order = Readonly<{
  sku: string;
  quantity: number;
}>;

const readSku: IO<string> = () => "PEN-01";
const readCount: IO<number> = () => 4;

const readOrder: IO<Order> = flatMapIO(
  readSku,
  sku => mapIO(
    readCount,
    quantity => ({ sku, quantity })
  )
);

const order = runIO(readOrder);
// { sku: "PEN-01", quantity: 4 }
```

Các bước được xây dựng trước khi chạy; khi chạy, ta lấy SKU trước rồi lấy số lượng. Ví dụ đồng bộ ở đây không có I/O thật nhưng thể hiện hình dạng hợp thành.

### Ba luật Monad trong mô hình này

Ký hiệu `f: A → IO<B>`, `g: B → IO<C>` và `m: IO<A>`. Ta mong muốn:

\[
\operatorname{flatMapIO}(\operatorname{pureIO}(a),f)
\simeq f(a)
\]

\[
\operatorname{flatMapIO}(m,\operatorname{pureIO})
\simeq m
\]

\[
\operatorname{flatMapIO}(\operatorname{flatMapIO}(m,f),g)
\simeq
\operatorname{flatMapIO}\bigl(m,\ a\mapsto\operatorname{flatMapIO}(f(a),g)\bigr)
\]

Các phương trình diễn đạt **đơn vị trái, đơn vị phải và tính kết hợp**. Tuy nhiên, dấu `≃` phải được hiểu theo **ngữ nghĩa quan sát đã chọn**, không phải `===` của hai closure JavaScript.

Khi **mọi thao tác dựng mô tả tuân quy ước không gây hiệu ứng ở thời điểm dựng** và nội dung tác vụ được chạy theo trình tự có thể xác định, ta có thể suy luận về chuỗi hiệu ứng của hai cách nhóm. Nếu `f(a)` tự log ngay khi được gọi để tạo IO, hoặc tùy tiện đọc/ghi trạng thái ngoài lúc dựng, việc tái cấu trúc có thể tạo khác biệt quan sát được. Quy luật Monad không miễn trừ việc kiểm soát các hiệu ứng ngoài mô hình.

## 6. `IO` không biến hành động có hiệu ứng thành hàm thuần theo nghĩa tự động

Hãy so sánh:

```ts
const pureAdd = (a: number, b: number): number => a + b;

const readRandom: IO<number> = () => Math.random();
```

`pureAdd` là phép biến đổi thuần. `readRandom` là **mô tả một phép tính phụ thuộc ngẫu nhiên** trong một hàm. Giá trị trả về mỗi lần `runIO(readRandom)` có thể khác nhau.

Điều được cải thiện không phải “xóa hiệu ứng” mà là **tách lúc lắp ghép khỏi lúc thực thi**:

```ts
const randomLabel: IO<string> = mapIO(
  readRandom,
  n => `Giá trị: ${n}`
);
```

Tạo `randomLabel` không tự gọi `Math.random()` trong cách cài đặt này. Nhưng gọi `randomLabel()` vẫn thực sự đọc ngẫu nhiên.

### Những tình huống phá vỡ ý định trì hoãn

**Sai 1 — hiệu ứng xuất hiện trước khi tạo IO:**

```ts
const now = Date.now();               // Đọc thời gian ngay.
const fixedTime: IO<number> = () => now;
```

`fixedTime` có vẻ là IO nhưng chỉ trả **ảnh chụp giá trị**. Nếu muốn đọc thời gian mỗi lần chạy:

```ts
const currentTime: IO<number> = () => Date.now();
```

**Sai 2 — hàm tạo IO làm việc ngay:**

```ts
function makeBadTask(): IO<number> {
  console.log("Chạy khi tạo!");
  return () => 7;
}

const task = makeBadTask(); // Đã in ngay lúc dựng.
```

**Đúng theo quy ước trì hoãn:**

```ts
function makeDeferredTask(): IO<number> {
  return () => {
    console.log("Chạy khi run!");
    return 7;
  };
}
```

**Sai 3 — nhầm `pure` với cơ chế trì hoãn:**

```ts
const badTask = pureIO(Math.random());
// Đã gọi Math.random(); mỗi lần chạy chỉ trả lại cùng số đã lấy.

const actualRandom: IO<number> = () => Math.random();
```

**Quy tắc:** muốn trì hoãn, cần **trì hoãn chính lời gọi tạo hiệu ứng**, không phải chỉ trì hoãn việc trả một giá trị đã tạo ra bằng hiệu ứng.

## 7. Haskell: `IO a` là giá trị hành động, còn `main` được runtime thực thi

Trong Haskell, hàm thuần và hành động có I/O được phân biệt **tường minh trong kiểu trả về**. Ví dụ:

```haskell
double :: Int -> Int
double n = n * 2

askName :: IO String
askName = getLine

program :: IO ()
program = do
  name <- askName
  putStrLn ("Xin chào, " ++ name)

main :: IO ()
main = program
```

Ý nghĩa:

- `double :: Int -> Int` là hàm thuần theo ngữ nghĩa Haskell thông thường.
- `askName :: IO String` là **một hành động IO** có thể đọc một dòng khi được runtime thực thi.
- `program :: IO ()` biểu diễn chuỗi hành động: đọc tên rồi in câu chào.
- `main` cung cấp hành động đầu vào cho runtime, nơi công việc có hiệu ứng thực sự được thực thi.

Trong Haskell, cách tạo và hợp thành giá trị `IO` có thể **được viết như biểu thức thuần**, còn hiệu ứng nằm trong ý nghĩa của việc chạy hành động. Điều đó **không bắt buộc** `IO` phải được hiện thực bằng một cây cú pháp AST; đây là một kiểu trừu tượng với ngữ nghĩa do ngôn ngữ/runtime định nghĩa.

Lưu ý về thuật ngữ: Haskell mặc định **không nghiêm ngặt** (*non-strict*), nhưng tính lười của đánh giá biểu thức và thứ tự thực thi **hành động IO** là hai câu hỏi khác nhau. Cú pháp `do` cùng phép bind xác định **phụ thuộc/trình tự** của các hành động theo chương trình, không có nghĩa tác dụng phụ được thực hiện trong lúc trình biên dịch hoặc người lập trình chỉ đang khai báo `program`.

### So sánh với TypeScript

| Khía cạnh | Haskell `IO a` | TypeScript `type IO<A> = () => A` |
| --- | --- | --- |
| Phân biệt hiệu ứng trong hệ kiểu | `IO a` được hệ kiểu/ngữ nghĩa ngôn ngữ hỗ trợ | Chỉ là alias cho hàm không tham số |
| Thời điểm chạy | Hành động được runtime thực thi khi chạy chương trình | Người gọi trực tiếp gọi thunk hoặc `runIO` |
| Bảo đảm “dựng không chạy hiệu ứng” | Có nền tảng ngữ nghĩa/kiểu mạnh hơn trong mô hình bình thường | Phụ thuộc kỷ luật người viết; hàm factory vẫn có thể gây hiệu ứng |
| Kiểu kết quả | `IO a` | `IO<A>` |
| Hợp thành | `do`, `(>>=)`, `fmap`, applicative | Hàm `mapIO`, `flatMapIO` tự định nghĩa |
| I/O bất đồng bộ | Mô hình runtime của Haskell | Cần `Task` hoặc một abstraction riêng cho Promise |

**Không nên suy rằng có type alias tên `IO` là TypeScript tự cấm hàm thuần gọi `console.log`.** TypeScript không có bộ kiểm tra hiệu ứng tổng quát tích hợp trong kiểu hàm thông thường.

## 8. Promise đã tạo khác `Task` chưa chạy

Trong JavaScript, `Promise<A>` là một đại diện cho kết quả bất đồng bộ. **Promise không tự đồng nghĩa một mô tả lazy.** Xem:

```ts
console.log("Bắt đầu");

const alreadyStarted = new Promise<number>(resolve => {
  console.log("Executor chạy ngay");
  resolve(10);
});

console.log("Sau khi tạo Promise");

// Thứ tự log:
// Bắt đầu
// Executor chạy ngay
// Sau khi tạo Promise
```

Executor truyền vào `new Promise(...)` chạy **đồng bộ ngay khi Promise được tạo**. Việc gọi `.then(...)` hay `await` sau đó không phải lúc tác vụ mới khởi động.

Ngược lại, ta có thể định nghĩa một **Task bất đồng bộ dạng trì hoãn**:

```ts
type Task<A> = () => Promise<A>;
```

Ví dụ:

```ts
const delayedNumber: Task<number> = () =>
  new Promise(resolve => {
    console.log("Bắt đầu khi gọi Task");
    resolve(10);
  });

// Chưa in gì khi tạo delayedNumber.
const promise = delayedNumber();
// Lúc này mới in "Bắt đầu khi gọi Task".
```

Vậy:

```text
Promise<A>         : đã có một đối tượng biểu diễn kết quả bất đồng bộ
Task<A>            : mô tả cách bắt đầu một tác vụ khi được gọi
Task<A>()          : thực thi để tạo Promise<A>
await Task<A>()    : chờ kết quả của lần chạy đó
```

**Cẩn thận:** một hàm `async` bắt đầu chạy **ngay khi được gọi** cho tới điểm tạm dừng đầu tiên, dù trả Promise. Để trì hoãn, cần giữ lại **hàm chưa gọi**.

```ts
async function fetchNumber(): Promise<number> {
  console.log("Bắt đầu fetchNumber");
  return 10;
}

const eagerPromise = fetchNumber(); // Đã in.
const lazyTask: Task<number> = () => fetchNumber(); // Chưa in.

const result = await lazyTask(); // Bây giờ mới bắt đầu công việc.
```

Tên `lazyTask` chỉ nhằm mô tả hành vi **trì hoãn thời điểm bắt đầu**. Nó không phải **call by need có memoization**: nếu gọi `lazyTask()` nhiều lần, công việc có thể khởi động nhiều lần.

## 9. `mapTask` và `flatMapTask`: dựng luồng bất đồng bộ trước, chạy sau

Tương tự IO đồng bộ:

```ts
const pureTask = <A>(value: A): Task<A> =>
  () => Promise.resolve(value);

function mapTask<A, B>(
  source: Task<A>,
  f: (value: A) => B
): Task<B> {
  return async () => f(await source());
}

function flatMapTask<A, B>(
  source: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await source();
    return next(value)();
  };
}
```

Khi gọi `mapTask(source, f)` hoặc `flatMapTask(source, next)`, phiên bản này **chỉ tạo ra hàm**. Bản thân `source()` và `next(value)()` chỉ chạy khi Task tổng được gọi.

Ví dụ:

```ts
const readId: Task<string> = async () => {
  console.log("Đọc mã định danh");
  return "user-7";
};

const readProfile = (id: string): Task<string> =>
  async () => {
    console.log(`Tải hồ sơ ${id}`);
    return `Hồ sơ ${id}`;
  };

const profileTask = flatMapTask(readId, readProfile);

// Chưa log gì khi dựng profileTask.
const profile = await profileTask();
// Log "Đọc mã định danh"
// Log "Tải hồ sơ user-7"
// profile = "Hồ sơ user-7"
```

Hai bước có **quan hệ phụ thuộc**: phải lấy `id` từ tác vụ thứ nhất trước khi biết tham số cho tác vụ thứ hai. Dùng `flatMap` thể hiện rõ sự phụ thuộc đó.

### Thất bại trong mô hình `Task` này

Nếu `source()` trả Promise bị từ chối (*rejection*), hàm `next` không được gọi trong `flatMapTask` trên, và Task tổng bị từ chối. Nếu `f` ném lỗi trong `mapTask`, Task trả về cũng bị từ chối. Đây là ngữ nghĩa **của Promise/async trong JavaScript**, không phải hệ thống lỗi có kiểu như `Result` tự động.

Ta có thể chọn kiểu `Task<Result<A,E>>` nếu cần biến **những lỗi dự kiến** thành dữ liệu có cấu trúc. Nhưng vẫn phải bắt/chuẩn hóa ngoại lệ tại ranh giới thích hợp để giữ hợp đồng.

## 10. Khi kết hợp tác vụ độc lập: tuần tự hay đồng thời?

Hai tác vụ **không phụ thuộc vào kết quả của nhau** có thể được mô tả trước và kết hợp bằng một phép kiểu Applicative như `map2`/`zip`.

### Ghép tuần tự

```ts
async function runSequential<A, B>(
  first: Task<A>,
  second: Task<B>
): Promise<readonly [A, B]> {
  const a = await first();
  const b = await second();
  return [a, b];
}
```

Ở đây `second()` chỉ bắt đầu sau khi `first()` thành công. Điều này phù hợp nếu cần thứ tự hoặc có ràng buộc tài nguyên.

### Khởi động cả hai trước khi chờ kết quả

```ts
async function runConcurrent<A, B>(
  first: Task<A>,
  second: Task<B>
): Promise<readonly [A, B]> {
  const a = first();
  const b = second();
  return Promise.all([a, b] as const);
}
```

Ở đây `first()` được gọi, rồi `second()` được gọi và hai Promise có thể tiến triển chồng lấn. **Không bảo đảm chạy song song thực sự trên nhiều lõi CPU**. Với I/O có thời gian chờ, chúng có thể giúp tận dụng thời gian chờ của nhau.

Về mặt kiểu, cả hai hàm có kết quả tương tự:

```text
(Task<A>, Task<B>) → Promise<[A, B]>
```

Nhưng **thứ tự khởi động, thời gian, hiệu ứng và cách xử lý thất bại khác nhau**. Applicative là mô hình kết hợp tác vụ; không mặc nhiên yêu cầu một lịch thực thi cụ thể.

**Điều kiện thực tế:**

- Các tác vụ phải thật sự đủ **độc lập** nếu muốn cho phép chồng lấn.
- `Promise.all` bị từ chối khi có một Promise từ chối, nhưng **không tự hủy** những công việc còn lại.
- Nếu một tác vụ ghi dữ liệu hoặc gửi thông báo, việc khởi động đồng thời có thể tạo cạnh tranh tài nguyên hay tranh chấp trạng thái.
- Khi cần thu thập kết quả của mọi tác vụ, có thể cân nhắc `Promise.allSettled` và chính sách diễn giải rõ ràng.
- Với tác vụ cần hủy, thời hạn hoặc retry, phải thiết kế thêm cơ chế tương ứng (ví dụ tín hiệu hủy và giao thức hỗ trợ).

**Không được tự đổi từ tuần tự sang đồng thời chỉ vì hai kiểu đầu ra khớp nhau.** Tương đương về giá trị không bảo đảm tương đương đầy đủ về thời điểm và hiệu ứng.

## 11. Dựng mô tả tác vụ không có nghĩa đã thực hiện giao dịch

Một ứng dụng đặt hàng có hai phần:

1. **Tính toán nghiệp vụ**: kiểm tra số lượng, tính tiền, quyết định có hợp lệ hay không.
2. **Hiệu ứng thực tế**: lưu đơn, giữ tồn kho, phát sự kiện hoặc gửi email.

Có thể thiết kế lõi nghiệp vụ như những hàm thuần, tách khỏi ranh giới I/O:

```ts
type OrderInput = Readonly<{
  sku: string;
  quantity: number;
  unitPriceCents: number;
}>;

type ValidOrder = Readonly<{
  sku: string;
  quantity: number;
  totalCents: number;
}>;

type OrderError = "INVALID_QUANTITY" | "INVALID_PRICE";

type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function validateOrder(
  input: OrderInput
): Result<ValidOrder, OrderError> {
  if (
    !Number.isSafeInteger(input.quantity) ||
    input.quantity <= 0
  ) {
    return { ok: false, error: "INVALID_QUANTITY" };
  }

  if (
    !Number.isSafeInteger(input.unitPriceCents) ||
    input.unitPriceCents < 0
  ) {
    return { ok: false, error: "INVALID_PRICE" };
  }

  const totalCents = input.quantity * input.unitPriceCents;

  if (!Number.isSafeInteger(totalCents)) {
    return { ok: false, error: "INVALID_PRICE" };
  }

  return {
    ok: true,
    value: {
      sku: input.sku,
      quantity: input.quantity,
      totalCents
    }
  };
}
```

Hàm trên chỉ biến đổi dữ liệu và trả kết quả có kiểu, không tạo tác dụng phụ. Trong chương trình thật, cần xác thực thêm mã SKU, quyền truy cập, giới hạn nghiệp vụ và tính hợp lệ dữ liệu từ bên ngoài trước khi tin vào kiểu TypeScript.

Phần ghi đơn được cung cấp qua một **port**:

```ts
type SaveOrder = (order: ValidOrder) => Task<string>;

function makeSaveOrder(
  save: SaveOrder,
  order: ValidOrder
): Task<string> {
  return save(order);
}
```

`SaveOrder` là giao diện trừu tượng: ứng dụng **không biết** adapter cụ thể lưu DB hay gọi dịch vụ. Quan trọng: giao diện này **theo quy ước** yêu cầu `save(order)` chỉ tạo `Task`, không tự thực hiện I/O.

Ví dụ ghép với lõi thuần:

```ts
function planOrder(
  input: OrderInput,
  save: SaveOrder
): Result<Task<string>, OrderError> {
  const checked = validateOrder(input);

  if (!checked.ok) {
    return checked;
  }

  return {
    ok: true,
    value: makeSaveOrder(save, checked.value)
  };
}
```

Hàm `planOrder` trả **một trong hai giá trị**:

```text
Err(OrderError)            -- kiểm tra nghiệp vụ thất bại
Ok(Task<string>)           -- có mô tả tác vụ lưu đơn
```

Đến đây **chưa có cam kết dữ liệu đã được lưu**. Chỉ khi người gọi lấy `Task` trong nhánh `Ok` và chạy nó, việc lưu mới có thể diễn ra.

```ts
const simulatedSave: SaveOrder = order =>
  async () => {
    console.log(`Đang lưu ${order.sku}`);
    return "order-123";
  };

const prepared = planOrder(
  { sku: "PEN-01", quantity: 2, unitPriceCents: 1500 },
  simulatedSave
);

// Chưa in "Đang lưu".
if (prepared.ok) {
  const orderId = await prepared.value();
  // Bây giờ mới in, và orderId = "order-123".
}
```

**Lưu ý quan trọng:** `planOrder` chỉ có thể được xem là hàm dựng kế hoạch thuần nếu việc gọi `save(order)` để tạo Task **cũng không gây hiệu ứng ngay**. TypeScript không chứng minh điều đó; hợp đồng của port và cách cài đặt adapter phải được kiểm tra. Có thể trì hoãn cả việc gọi factory `save` như sau nếu không kiểm soát được điều kiện ấy:

```ts
const deferredSave: Task<string> = () =>
  save(validatedOrder)();
```

Trong đoạn cuối, `validatedOrder` là một giá trị `ValidOrder` giả định đã được xác thực. Khi dùng vào chương trình thật, nó đến từ nhánh `Ok` của `validateOrder`.

## 12. Thực thi tại ranh giới: một cách tổ chức ứng dụng

Mô hình **functional core, imperative shell** giúp tách:

- **Functional core:** các hàm thuần xử lý dữ liệu, quyết định nghiệp vụ, trả `Result` hay dữ liệu bất biến.
- **Imperative shell:** nhận request, gọi I/O, điều phối thời gian và ghi phản hồi.

Một cách tổ chức:

```mermaid
flowchart TD
    A["Input từ UI/API"] --> B["Xác thực tại ranh giới"]
    B --> C["Lõi thuần: tính/kiểm tra"]
    C --> D{"Result?"}
    D -->|Err| E["Chuyển lỗi thành response"]
    D -->|Ok| F["Dựng Task/IO"]
    F --> G["Runtime / application boundary"]
    G --> H["Thực thi I/O"]
    H --> I["Nhận kết quả hoặc lỗi"]
    I --> J["Tạo response và telemetry"]
```

Trong thiết kế này, ta có thể kiểm thử phần lớn nghiệp vụ bằng cách gọi hàm thuần, **không cần mạng hay DB**. Phần tác vụ thật được thay bằng stub trong test.

### Ví dụ adapter có injection

```ts
type Clock = Readonly<{
  now: Task<number>;
}>;

const realClock: Clock = {
  now: () => Promise.resolve(Date.now())
};

const fixedClock: Clock = {
  now: () => Promise.resolve(1730000000000)
};

function makeTimestampedLabel(
  clock: Clock,
  label: string
): Task<string> {
  return mapTask(
    clock.now,
    timestamp => `${label}@${timestamp}`
  );
}

const testTask = makeTimestampedLabel(fixedClock, "order");

// Chưa đọc đồng hồ ở bước dựng.
const label = await testTask();
// "order@1730000000000"
```

Đồng hồ là **phụ thuộc được tiêm vào**, không nằm ẩn trong hàm xử lý nghiệp vụ. Thay `realClock` bằng `fixedClock` giúp bài test có kết quả lặp lại.

Tuy nhiên, `Clock` ở đây dùng kiểu `Task<number>` chỉ mang tính mô phỏng; nếu nghiệp vụ cần thời gian theo múi giờ, đồng bộ, độ chính xác hoặc tính đơn điệu, cần định nghĩa thêm hợp đồng cụ thể. Việc tách phụ thuộc không thay cho thiết kế miền dữ liệu đúng.

## 13. Xử lý lỗi: `Task<Result<A, E>>` và ranh giới ngoại lệ

Có thể xảy ra hai loại thất bại:

1. **Thất bại dự kiến trong miền nghiệp vụ:** đầu vào sai, không đủ tồn kho, chính sách không cho phép.
2. **Thất bại kỹ thuật khi chạy:** timeout, không kết nối được, response lỗi định dạng, ngoại lệ từ thư viện.

Dùng `Result<A,E>` để mô tả lỗi dự kiến; với tác vụ bất đồng bộ, một mô hình thường gặp là:

```ts
type TaskResult<A, E> = Task<Result<A, E>>;
```

Tức là **một hàm chưa chạy, khi chạy trả Promise chứa `Result`** (nếu tác vụ hoàn tất như dự kiến).

```ts
type ReadError = "NOT_FOUND" | "UNAVAILABLE";

type FetchText = (key: string) => Promise<string | null>;

function readTextTask(
  key: string,
  fetchText: FetchText
): TaskResult<string, ReadError> {
  return async () => {
    try {
      const text = await fetchText(key);

      return text === null
        ? { ok: false, error: "NOT_FOUND" }
        : { ok: true, value: text };
    } catch {
      return { ok: false, error: "UNAVAILABLE" };
    }
  };
}
```

Đoạn trên đưa ngoại lệ từ `fetchText` vào mã `"UNAVAILABLE"` vì ví dụ không có tín hiệu phân loại chi tiết hơn. **Không nên khẳng định mọi ngoại lệ là timeout**, cũng không nên đưa stack và bí mật kỹ thuật vào lỗi công khai. Nếu API dùng mã lỗi riêng, có thể phân biệt timeout, permission, rate limit… dựa trên dữ kiện đáng tin.

**Không bảo đảm tính toàn phần tuyệt đối.** Một Task có thể không bao giờ hoàn thành, bị hủy hoặc có lỗi xảy ra ngoài phần đã `try`. `Task<Result<...>>` giúp mô tả **kênh kết quả có kiểu**, không tự cấp timeout, idempotency, retry hoặc bảo đảm không bao giờ reject.

### Khi cần hợp thành các TaskResult

Nên giữ cho hàm biến đổi nghiệp vụ thuần:

```ts
const parseNonEmpty = (
  raw: string
): Result<string, "EMPTY"> =>
  raw.trim().length > 0
    ? { ok: true, value: raw.trim() }
    : { ok: false, error: "EMPTY" };
```

Khi có `TaskResult`, việc nối các bước cần làm rõ **kiểu lỗi có thể mở rộng**, hoặc chuẩn hóa lỗi vào một union. Không nên chuyển mọi lỗi thành chuỗi `"FAILED"` chỉ để ép các kiểu tương thích.

## 14. Chạy lại IO và vấn đề retry, idempotency, giao dịch

Chạy một mô tả IO nhiều lần là quyết định thiết kế có hệ quả:

```ts
let sent = 0;

const sendMessage: IO<void> = () => {
  sent += 1;
};

runIO(sendMessage);
runIO(sendMessage);

// sent === 2
```

Nếu tác vụ thật gửi email, ghi đơn hàng hoặc chuyển tiền, **hai lần chạy có thể tạo hai tác động**. Việc `IO` là “mô tả” không ngụ ý tự động **at-most-once** hoặc **exactly-once**.

### Những câu hỏi cần trả lời

| Câu hỏi | Rủi ro nếu bỏ qua |
| --- | --- |
| Tác vụ chạy bao nhiêu lần? | Tạo đơn/gửi thông báo trùng |
| Retry khi timeout có an toàn không? | Server có thể đã thực hiện dù client không nhận kết quả |
| Có khóa idempotency không? | Không thể nhận diện các lần gọi cùng ý định |
| Tác vụ gồm nhiều bước ghi? | Một phần thành công, phần còn lại thất bại |
| Có cần giao dịch/compensation không? | Trạng thái hệ thống không nhất quán |
| Ai sở hữu quyết định run? | Nhiều tầng cùng khởi động một tác vụ |

**Idempotency** là tính chất nghiệp vụ/giao thức: thực hiện cùng một ý định nhiều lần vẫn có kết quả hiệu ứng mong muốn tương đương một lần. Nó không được tạo ra chỉ bằng kiểu `IO`.

Một cách phổ biến là gắn *idempotency key* hoặc mã yêu cầu ổn định với hành động ghi dữ liệu, rồi xử lý trùng lặp ở phía hệ thống chịu trách nhiệm. Một số nghiệp vụ còn cần giao dịch DB, kiểm tra phiên bản hoặc cơ chế bù trừ. Đây là các quyết định ở **ranh giới hiệu ứng**, không phải phép biến đổi thuần.

### Memoization không phải luôn là đáp án

Cache một lần chạy có thể tránh khởi động lại một số tác vụ, nhưng tạo thêm vấn đề: vòng đời cache, lỗi bị cache hay không, nhiều caller đồng thời, trường hợp hủy, dữ liệu cũ, retry và quyền truy cập. Với việc ghi có hậu quả ngoài hệ thống, **memoize tại tiến trình client không thay thế idempotency ở server**.

## 15. Kiểm thử: chứng minh lúc dựng chưa chạy và lúc chạy có hiệu ứng

Ta có thể dùng stub thuần/dữ liệu quan sát để kiểm tra **thời điểm khởi động**.

```ts
const events: string[] = [];

const makeTestIO = (): IO<number> =>
  () => {
    events.push("executed");
    return 21;
  };

const source = makeTestIO();
const doubled = mapIO(source, n => n * 2);

// Khi mới dựng:
// events = []
if (events.length !== 0) {
  throw new Error("IO chạy quá sớm");
}

const first = runIO(doubled);
// first = 42; events = ["executed"]

const second = runIO(doubled);
// second = 42; events = ["executed", "executed"]
```

Ta cần kiểm tra **không chỉ kết quả** mà còn **số lần và thời điểm** thực hiện:

- Dựng tác vụ có gây log, gọi mạng hay cập nhật trạng thái không?
- Chạy một lần gọi các phụ thuộc bao nhiêu lần?
- `flatMap` có thực hiện bước thứ hai **sau** khi nhận kết quả của bước thứ nhất không?
- Nếu Task thứ nhất thất bại, Task thứ hai có bị gọi sai không?
- Thực thi nhiều lần có được phép không? Nếu không, ai chịu trách nhiệm chống trùng?
- Khi kiểm thử thật, có cần thay Clock, DB, HTTP, Logger bằng các adapter giả không?

### Ví dụ test bất đồng bộ

```ts
const log: string[] = [];

const first: Task<number> = async () => {
  log.push("first");
  return 2;
};

const second = (value: number): Task<number> =>
  async () => {
    log.push(`second:${value}`);
    return value * 3;
  };

const workflow = flatMapTask(first, second);

if (log.length !== 0) {
  throw new Error("Task khởi động trước khi run");
}

const value = await workflow();
// value = 6
// log = ["first", "second:2"]
```

Đây là **kiểm tra hành vi của các hàm mẫu**, không phải chứng minh mọi tác vụ đều trì hoãn đúng. TypeScript không ngăn một factory khác tự gọi `fetch()` khi tạo Task.

## 16. Những ngộ nhận thường gặp

| Nhận định | Đính chính |
| --- | --- |
| “Đưa thao tác vào `IO` là loại bỏ tác dụng phụ.” | Không. IO **mô tả, sắp xếp và kiểm soát thời điểm** tác dụng phụ; khi chạy hiệu ứng vẫn xảy ra. |
| “`IO<A>` chính là một giá trị `A` có sẵn.” | Không. IO mô tả tác vụ có thể trả `A` khi được thực thi. |
| “Trong TypeScript, alias `IO<A> = () => A` được kiểm tra hiệu ứng.” | Không. Nó chỉ mô tả kiểu hàm, không cấm hiệu ứng tại thời điểm tạo. |
| “Tạo Promise xong nhưng chưa `await` thì tác vụ chưa chạy.” | Sai. Nhiều Promise/tác vụ bắt đầu ngay khi được tạo. |
| “`Task<A> = () => Promise<A>` luôn tự memoize.” | Sai. Một Task thông thường có thể khởi động lại mỗi lần gọi. |
| “`mapIO` lập tức chạy tác vụ nguồn.” | Không trong định nghĩa của bài: nó trả một thunk mới và chỉ chạy nguồn khi thunk được gọi. |
| “`flatMap` cho phép tự do đảo thứ tự I/O.” | Không. Nó biểu diễn phụ thuộc; luật kết hợp không cho phép hoán đổi hiệu ứng. |
| “Applicative luôn đồng nghĩa chạy song song.” | Không. Lịch thực thi phụ thuộc ngữ cảnh và implementation. |
| “`Task<Result<A,E>>` không thể thất bại ngoài `Err`.” | Không. Task vẫn có thể treo, bị hủy, reject hoặc ném lỗi chưa xử lý. |
| “Gọi một IO nhiều lần giống đọc lại một kết quả đã cache.” | Không mặc định; có thể thực hiện lại mọi hiệu ứng. |
| “IO là một AST bắt buộc phải có interpreter riêng.” | Không. IO có thể được biểu diễn bằng closure hoặc cơ chế runtime khác. |
| “Bọc logic kiểm tra đơn hàng trong IO làm nó an toàn hơn.” | Nên tách phần kiểm tra thuần ra ngoài, giữ tác vụ I/O ở ranh giới rõ ràng. |

## 17. Bài tập tự kiểm tra và lời giải

### Bài 1. Dự đoán thời điểm xuất hiện log

```ts
const log: IO<void> = () => console.log("HELLO");
const combined = mapIO(log, () => 42);

console.log("READY");
const result = combined();
```

**Đáp án:** In `"READY"` trước, rồi `"HELLO"` khi chạy `combined()`. Giá trị `result` là `42`. Tạo `log` và `combined` **không chạy** `console.log("HELLO")`.

### Bài 2. Phát hiện lỗi “trì hoãn giả”

```ts
const task = pureIO(Date.now());
```

Hỏi: `Date.now()` chạy lúc dựng hay lúc run? Nếu cần đọc thời gian mới mỗi lần run, sửa thế nào?

**Đáp án:** `Date.now()` đã chạy lúc biểu thức đối số được tính, trước khi vào `pureIO`. Sửa thành:

```ts
const task: IO<number> = () => Date.now();
```

### Bài 3. Tại sao `mapIO` chưa đủ khi bước sau cũng là IO?

Cho:

```ts
const readId: IO<number> = () => 7;
const getName = (id: number): IO<string> =>
  () => `user-${id}`;
```

Vì sao `mapIO(readId,getName)` có kiểu khác `flatMapIO(readId,getName)`?

**Đáp án:** `mapIO` trả `IO<IO<string>>`: chạy lớp ngoài sẽ cho một IO khác. `flatMapIO` trả `IO<string>`: khi chạy, nó thực thi luôn IO mà `getName(id)` tạo ra, nên nhận `string` cuối cùng.

### Bài 4. Promise và Task

```ts
const promise = new Promise(resolve => {
  console.log("start");
  resolve(1);
});

const task = () => new Promise(resolve => {
  console.log("task-start");
  resolve(2);
});
```

Log xuất hiện ngay khi định nghĩa hai biến là gì?

**Đáp án:** `"start"` xuất hiện ngay vì executor Promise chạy khi tạo. `"task-start"` **chưa xuất hiện** vì `task` mới là một hàm chưa gọi.

### Bài 5. Số lần thực thi tác vụ

```ts
let counter = 0;

const increment: IO<number> = () => ++counter;

const value = mapIO(increment, x => x * 10);
runIO(value);
runIO(value);
```

Kết quả và `counter` cuối cùng?

**Đáp án:** Lần chạy thứ nhất trả `10`, lần thứ hai trả `20`; `counter === 2`. `mapIO` không memoize nguồn.

### Bài 6. Sắp xếp thứ tự phụ thuộc

Bước 1 đọc `userId`. Bước 2 gọi API lấy đơn hàng của chính `userId` đó. Có thể chạy đồng thời hai bước một cách độc lập không?

**Đáp án:** Không nếu chưa biết `userId`: bước 2 phụ thuộc kết quả bước 1. Một Task dùng `flatMapTask(readUserId, id => loadOrders(id))` diễn đạt đúng thứ tự phụ thuộc. Việc chạy đồng thời chỉ có ý nghĩa cho các tác vụ **đã xác định được đầu vào độc lập**.

### Bài 7. `IO` có phải “không có tác dụng phụ” không?

```ts
const send = (): IO<void> =>
  () => console.log("Gửi thông báo");
```

Có mấy lần tác dụng phụ xảy ra khi gọi `const x = send();` rồi `x(); x();`?

**Đáp án:** Dựng `x` không in; gọi `x()` hai lần in hai lần. Kiểu IO cho phép **chỉ định thời điểm thực thi** nhưng không bảo đảm chỉ thực thi một lần.

### Bài 8. Khi lỗi đã được mô hình hóa bằng `Result`

Một Task đọc dịch vụ bị từ chối vì mạng, trong khi một đơn hàng không đủ tồn kho. Có nên trả cùng mã `"INVALID_INPUT"` cho cả hai không?

**Đáp án:** Không. Lỗi hạ tầng nên được phân loại theo sự cố tích hợp, còn lỗi tồn kho là lỗi nghiệp vụ có thể cần dữ liệu `requested`/`available`. Có thể mô tả kết quả bằng `Task<Result<A, AppError>>`, với `AppError` phân biệt rõ hai nhóm và giới hạn thông tin công khai phù hợp.

### Bài 9. Kiểm thử tính trì hoãn

Hãy viết test để xác nhận `makeSaveOrder` chưa lưu dữ liệu khi dựng Task, chỉ lưu lúc chạy.

**Gợi ý:**

```ts
let saves = 0;

const fakeSave: SaveOrder = _order =>
  async () => {
    saves += 1;
    return "id-1";
  };

const order: ValidOrder = {
  sku: "PEN-01",
  quantity: 1,
  totalCents: 1500
};

const task = makeSaveOrder(fakeSave, order);
// saves === 0

await task();
// saves === 1
```

Khi test, cần giữ quy ước adapter `fakeSave(order)` chỉ dựng Task, không chạy công việc ngay.

## 18. Checklist thiết kế một API IO/Task

Trước khi dùng kiểu IO hoặc Task, hãy hỏi:

1. **Điểm hiệu ứng ở đâu?** Đọc/ghi trạng thái, mạng, file, log, thời gian, ngẫu nhiên hay cập nhật UI?
2. **Dựng mô tả có thuần không?** Có gọi API, ghi log hoặc đọc thời gian ngay khi tạo IO/Task không?
3. **Kiểu kết quả là gì?** `IO<A>`, `Task<A>`, `Task<Result<A,E>>` hay một ngữ cảnh khác?
4. **Ai được quyền chạy?** Có một ranh giới application/runtime rõ ràng hay nhiều nơi cùng gọi tác vụ?
5. **Lịch thực thi thế nào?** Bước nào phụ thuộc dữ liệu, bước nào độc lập, có thể đồng thời hay phải tuần tự?
6. **Thực thi nhiều lần có an toàn không?** Có cần idempotency key, transaction hoặc cơ chế tránh trùng lặp?
7. **Lỗi ở đâu?** Những thất bại dự kiến được mô hình hóa ra sao; exception/rejection được bắt ở tầng nào?
8. **Có timeout/cancel/retry không?** Chúng có cần thiết và phù hợp với tính chất tác vụ không?
9. **Kiểm thử được chưa?** Có thể injection Clock, Logger, DB, HTTP và quan sát rằng dựng tác vụ chưa có hiệu ứng không?
10. **Tối ưu dựa trên gì?** Dùng lazy/IO để rõ ranh giới, không giả định mọi thunk nhanh hơn hay ít tốn bộ nhớ hơn.

**Kết luận:** `IO<A>` giúp ta phân biệt **giá trị mô tả một phép tính có thể gây hiệu ứng** với **hành động thực thi phép tính đó**. Khi dùng đúng, mô tả có thể được hợp thành bằng các hàm bậc cao trước khi tác vụ bắt đầu, giúp lõi nghiệp vụ thuần dễ kiểm thử và ranh giới I/O rõ ràng hơn. Tuy nhiên, IO **không xóa hiệu ứng** và không tự bảo đảm thời điểm, số lần chạy hoặc an toàn giao dịch; những điều đó cần được quyết định rõ qua ngữ nghĩa ngôn ngữ, abstraction và kiến trúc ứng dụng.
