# Áp dụng hàm trong ngữ cảnh và vai trò của ap

Khi lập trình hàm, ta thường biến đổi giá trị bằng cách áp dụng một hàm: `f(x)`. Nhưng nhiều kết quả thực tế không xuất hiện dưới dạng một giá trị `x` đơn thuần. Chúng có thể nằm trong **ngữ cảnh**: một giá trị có thể vắng mặt (`Option<A>`), một phép tính có thể thất bại (`Result<A>`), nhiều phương án (`Array<A>`), hoặc một tác vụ bất đồng bộ (`Task<A>`).

Với một giá trị trong ngữ cảnh, `map` cho phép áp dụng **hàm thông thường** mà giữ cấu trúc ngữ cảnh:

\[
\operatorname{map} : (A\rightarrow B)\rightarrow F<A>\rightarrow F<B>
\]

Nhưng nếu **chính hàm cũng nằm trong ngữ cảnh** thì sao? Ví dụ, ta có `Option<(A \to B)>` và `Option<A>`; hoặc muốn kết hợp hai kết quả kiểm tra độc lập để tạo một hồ sơ hoàn chỉnh. Thao tác trung tâm của **Applicative** giải quyết trường hợp này:

\[
\operatorname{ap} : F<(A\rightarrow B)>\rightarrow F<A>\rightarrow F<B>
\]

Phép `ap` còn thường được ký hiệu `<*>` trong tài liệu Haskell. Cách hiểu gần gũi là **lấy một hàm được bọc trong ngữ cảnh, áp dụng lên một đối số cũng được bọc trong ngữ cảnh, rồi giữ lại cách ngữ cảnh đó xử lý kết quả**.

Bài học thuộc chương **Applicative** của module **FUNCTIONAL_PROGRAMMING**. Sau bài này, bạn có thể phân biệt `map` với `ap`, kết hợp nhiều đầu vào bằng `pure`/`ap`, tự cài đặt Applicative đơn giản cho `Option` và mô hình kiểm tra tích lũy lỗi, giải thích ý nghĩa của `ap` với danh sách hoặc tác vụ, và sử dụng các quy luật Applicative để đánh giá một phép tái cấu trúc.

## 1. “Giá trị trong ngữ cảnh” có nghĩa gì?

Ký hiệu `F<A>` không phải một kiểu dữ liệu cụ thể. Nó nói rằng **có một giá trị kiểu `A` nằm trong cấu trúc `F`**, và cấu trúc đó quyết định cách tiếp cận hoặc kết hợp các giá trị.

| Ngữ cảnh | Ví dụ kiểu | Ý nghĩa của “được bọc” |
| --- | --- | --- |
| Giá trị tùy chọn | `Option<number>` | Có số hoặc không có số |
| Tính toán có thể lỗi | `Result<User>` | Có người dùng hoặc thông tin lỗi |
| Nhiều lựa chọn | `number[]` | Có không, một hoặc nhiều số |
| Phép tính bất đồng bộ | `Task<Product>` | Có công việc sẽ tạo ra sản phẩm khi chạy |

Trong từng trường hợp, **khả năng dùng giá trị** phụ thuộc ngữ cảnh:

- `Option` phải quyết định khi thiếu giá trị thì làm gì.
- `Result` phải quyết định khi có lỗi thì phép biến đổi tiếp theo có chạy không.
- `Array` phải quyết định áp dụng hàm cho từng phần tử theo cách nào.
- `Task` phải quyết định khi nào bắt đầu tính toán, cách chờ kết quả và cách lan truyền lỗi.

Applicative cung cấp một cách nói thống nhất về **việc áp dụng hàm trong các ngữ cảnh như vậy**. Tuy nhiên, từng ngữ cảnh vẫn có cách diễn giải riêng; `ap` trên mảng không làm điều giống hệt `ap` trên `Option`.

### Ba phép toán cần phân biệt

Trong một giao diện Applicative điển hình có:

\[
\begin{aligned}
\operatorname{pure} &: A\rightarrow F<A>\\
\operatorname{map} &: (A\rightarrow B)\rightarrow F<A>\rightarrow F<B>\\
\operatorname{ap} &: F<(A\rightarrow B)>\rightarrow F<A>\rightarrow F<B>
\end{aligned}
\]

`pure` (đôi khi gọi `of`) đưa một giá trị thông thường vào ngữ cảnh, `map` dùng một hàm thông thường để biến đổi giá trị được bọc, còn `ap` áp dụng **hàm đã được bọc** vào **đối số đã được bọc**.

Thao tác `map` có thể được tạo từ `pure` và `ap`:

\[
\operatorname{map}(f,fa)=\operatorname{ap}(\operatorname{pure}(f),fa)
\]

Tùy thư viện, thứ tự tham số có thể khác; ở bài này ta dùng `ap(ff, fa)`, trong đó `ff` là ngữ cảnh chứa hàm và `fa` là ngữ cảnh chứa đối số.

## 2. Bắt đầu với Option: có giá trị hoặc không

Ta biểu diễn `Option<A>` bằng một kiểu có hai trường hợp tường minh:

~~~ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none = <A>(): Option<A> =>
  ({ tag: "none" });

function mapOption<A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> {
  return option.tag === "some"
    ? some(transform(option.value))
    : none<B>();
}

console.assert(mapOption(some(3), (n) => n * 2).tag === "some");
console.assert(mapOption(none<number>(), (n) => n * 2).tag === "none");
~~~

`mapOption` **chỉ chạy callback khi có giá trị**. Nếu không có giá trị, ta giữ trạng thái `none`. Bây giờ, thay vì nhận một hàm thông thường, ta nhận **hàm nằm trong `Option`**:

~~~ts
function apOption<A, B>(
  wrappedFunction: Option<(value: A) => B>,
  wrappedValue: Option<A>
): Option<B> {
  if (wrappedFunction.tag === "none") return none<B>();
  if (wrappedValue.tag === "none") return none<B>();

  return some(wrappedFunction.value(wrappedValue.value));
}

const double: Option<(n: number) => number> =
  some((n) => n * 2);

const present: Option<number> = some(7);
const absent: Option<number> = none<number>();

console.assert(JSON.stringify(apOption(double, present)) ===
  JSON.stringify(some(14)));
console.assert(apOption(double, absent).tag === "none");
console.assert(
  apOption(none<(n: number) => number>(), present).tag === "none"
);
~~~

`apOption` trả về `none` nếu **thiếu hàm** hoặc **thiếu đối số**; chỉ khi cả hai trường hợp đều là `some` thì nó thực hiện lời gọi `f(x)`. Đây chính là điểm mới so với `mapOption`: **cấu trúc bọc chứa cả hàm** cũng ảnh hưởng tới khả năng tạo kết quả.

Đối với `Option`, thao tác `pure` chỉ đơn giản là `some`:

~~~ts
const pureOption = <A>(value: A): Option<A> => some(value);

const mapThroughAp = <A, B>(
  option: Option<A>,
  transform: (value: A) => B
): Option<B> => apOption(pureOption(transform), option);

console.assert(JSON.stringify(mapThroughAp(some(4), (n) => n + 1)) ===
  JSON.stringify(mapOption(some(4), (n) => n + 1)));
~~~

Như vậy, `ap` không chỉ là một cách viết khác của `map`. Nó mở rộng mẫu biến đổi sang trường hợp **hàm cũng có ngữ cảnh**, và cùng `pure` có thể tái tạo hành vi `map`.

## 3. Vì sao các hàm curry khiến ap trở nên hữu ích?

Giả sử muốn tính số tiền hàng từ **đơn giá** và **số lượng**, trong đó cả hai đều có thể vắng mặt:

~~~ts
const unitPriceCents: Option<number> = some(12_000);
const quantity: Option<number> = some(3);

const calculateAmount =
  (price: number) => (count: number): number =>
    price * count;

const amount = apOption(
  apOption(pureOption(calculateAmount), unitPriceCents),
  quantity
);

console.assert(JSON.stringify(amount) ===
  JSON.stringify(some(36_000)));
~~~

Chuyện gì diễn ra ở hai lần `apOption`?

~~~text
pure(calculateAmount)
        │
        ▼
Option<(price) => (count) => total>
        │  ap(unitPriceCents)
        ▼
Option<(count) => total>
        │  ap(quantity)
        ▼
Option<total>
~~~

Một hàm **curry** nhận lần lượt từng tham số: sau lần gọi đầu, kết quả vẫn là một hàm chờ tham số tiếp theo. Nhờ vậy, ta có thể **áp dụng từng đối số trong ngữ cảnh**, từng bước biến `Option<(A) => (B) => C>` thành `Option<(B) => C>` rồi `Option<C>`.

Nếu số lượng không tồn tại:

~~~ts
const missingQuantity: Option<number> = none<number>();

const missingAmount = apOption(
  apOption(pureOption(calculateAmount), unitPriceCents),
  missingQuantity
);

console.assert(missingAmount.tag === "none");
~~~

Quy tắc xử lý thiếu dữ liệu được viết **một lần trong `apOption`**. Công thức nghiệp vụ `calculateAmount` chỉ biết số và phép nhân; nó không phải tự kiểm tra `null` cho từng tham số.

Điều này minh họa một ưu điểm của mô hình hàm: ta có thể **tách quy tắc tạo kết quả** khỏi **quy tắc xử lý ngữ cảnh**.

## 4. Nâng hàm nhiều tham số vào ngữ cảnh: liftA2 và mapN

Viết nhiều lần `ap` có thể dài khi hàm nhận nhiều đối số. Một hàm trợ giúp thông dụng là `liftA2`: nâng hàm hai tham số thông thường thành hàm dùng được với hai đối số trong ngữ cảnh.

\[
\operatorname{liftA2}(f,fa,fb)
= \operatorname{ap}(\operatorname{map}(\lambda a.\lambda b.f(a,b),fa),fb)
\]

Trong `Option`:

~~~ts
function liftOption2<A, B, C>(
  combine: (a: A, b: B) => C,
  first: Option<A>,
  second: Option<B>
): Option<C> {
  const curried = (a: A) => (b: B) => combine(a, b);
  return apOption(mapOption(first, curried), second);
}

const totalPrice = liftOption2(
  (price: number, count: number) => price * count,
  some(12_000),
  some(3)
);

console.assert(JSON.stringify(totalPrice) ===
  JSON.stringify(some(36_000)));
~~~

Với ba đầu vào, ta có thể tạo một hàm curry ba tầng hoặc viết `liftA3` bằng một phép `map` và hai lần `ap`. Các thư viện có thể đặt tên các thao tác tương tự là `map2`, `map3`, `mapN` hay `liftA2`.

Chú ý rằng kiểu hàm sau là **hai dạng khác nhau**:

~~~ts
// Nhận hai tham số cùng lúc:
const sumTwo = (a: number, b: number): number => a + b;

// Nhận a trước rồi trả về một hàm nhận b:
const sumCurried = (a: number) => (b: number): number => a + b;
~~~

`ap` áp dụng **một đối số tại một thời điểm**. Vì thế, khi cần nhiều lần `ap`, phải dùng kiểu hàm curry tương ứng hoặc một hàm trợ giúp chuyển từ hàm nhiều tham số sang chuỗi hàm một tham số.

## 5. ap trên Result: dừng ở lỗi đầu tiên

`Option` chỉ nói “có/không”, không diễn tả **lý do thất bại**. Với `Result<A>`, một phép biến đổi có thể trả giá trị thành công hoặc lỗi:

~~~ts
type Result<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: string }>;

const ok = <A>(value: A): Result<A> =>
  ({ ok: true, value });

const err = <A>(message: string): Result<A> =>
  ({ ok: false, error: message });

function apResult<A, B>(
  functionResult: Result<(value: A) => B>,
  valueResult: Result<A>
): Result<B> {
  if (!functionResult.ok) return functionResult;
  if (!valueResult.ok) return valueResult;
  return ok(functionResult.value(valueResult.value));
}
~~~

Hàm `apResult` trên là phiên bản **fail-fast theo thứ tự đối số**: nếu ngữ cảnh chứa hàm đang có lỗi, trả lỗi đó; nếu hàm hợp lệ nhưng đối số lỗi, trả lỗi của đối số. Nếu cả hai có lỗi, ta chỉ chọn lỗi của `functionResult`.

~~~ts
const buildTitle = (name: string) => (year: number): string =>
  name + " - " + year;

const title = apResult(
  apResult(ok(buildTitle), ok("Functional Programming")),
  ok(2026)
);

const missingName = apResult(
  apResult(ok(buildTitle), err<string>("Thiếu tên")),
  ok(2026)
);

console.assert(JSON.stringify(title) ===
  JSON.stringify(ok("Functional Programming - 2026")));
console.assert(!missingName.ok);
~~~

Trong ví dụ này, việc ghép kết quả là thuần và tường minh: **đầu ra thành công chỉ có khi tất cả đầu vào cần thiết đều thành công**.

Nhưng có một điểm dễ nhầm: do JavaScript đánh giá tham số **trước khi gọi `apResult`**, việc tính `valueResult` có thể đã được thực hiện, dù `functionResult` mang lỗi. “Fail-fast” ở đây nghĩa là **chọn lỗi đầu tiên trong kết quả được truyền vào**, không có nghĩa mọi tác dụng phụ hoặc phép tính tạo kết quả phía sau đều tự động bị ngăn. Muốn kiểm soát thời điểm đánh giá, phải dùng thunk, Task hoặc cơ chế điều phối tương ứng.

## 6. Validation: cùng ý tưởng ap, nhưng tích lũy nhiều lỗi

Khi xử lý biểu mẫu, thường ta muốn **biết mọi lỗi độc lập trong một lần kiểm tra**, thay vì chỉ thấy một lỗi rồi phải gửi lại biểu mẫu nhiều lần. Đây là ví dụ quan trọng cho khả năng **kết hợp kết quả độc lập** của Applicative.

Ta định nghĩa:

~~~ts
type Validation<A> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; errors: readonly string[] }>;

const valid = <A>(value: A): Validation<A> =>
  ({ ok: true, value });

const invalid = <A>(...errors: string[]): Validation<A> =>
  ({ ok: false, errors });

function mapValidation<A, B>(
  input: Validation<A>,
  transform: (value: A) => B
): Validation<B> {
  return input.ok ? valid(transform(input.value)) : input;
}

function apValidation<A, B>(
  fn: Validation<(value: A) => B>,
  value: Validation<A>
): Validation<B> {
  if (!fn.ok && !value.ok) {
    return invalid<B>(...fn.errors, ...value.errors);
  }
  if (!fn.ok) return fn;
  if (!value.ok) return value;
  return valid(fn.value(value.value));
}
~~~

Nếu cả ngữ cảnh chứa hàm lẫn ngữ cảnh chứa đối số có lỗi, ta **nối hai danh sách lỗi**, giữ thứ tự `fn.errors` trước `value.errors`. Khi một trong hai không thành công, không có giá trị hợp lệ để gọi hàm.

Ta có thể mô tả việc tạo hồ sơ người dùng từ hai trường được kiểm tra độc lập:

~~~ts
type Profile = Readonly<{
  displayName: string;
  contactEmail: string;
}>;

function checkName(raw: string): Validation<string> {
  const name = raw.trim();
  return name.length >= 2
    ? valid(name)
    : invalid<string>("Tên phải có ít nhất 2 ký tự");
}

function checkEmail(raw: string): Validation<string> {
  const email = raw.trim();
  return email.includes("@")
    ? valid(email)
    : invalid<string>("Email phải chứa ký tự @");
}

const buildProfile =
  (displayName: string) =>
  (contactEmail: string): Profile =>
    ({ displayName, contactEmail });

function validateProfile(
  nameInput: string,
  emailInput: string
): Validation<Profile> {
  const name = checkName(nameInput);
  const email = checkEmail(emailInput);
  return apValidation(
    apValidation(valid(buildProfile), name),
    email
  );
}

const passed = validateProfile("An Nguyễn", "an@example.org");
const failed = validateProfile("A", "khong-hop-le");

console.assert(passed.ok);
console.assert(!failed.ok);
if (!failed.ok) {
  console.assert(failed.errors.length === 2);
}
~~~

Ở đây kiểm tra email chỉ minh họa cách tạo lỗi độc lập; trong hệ thống thực tế, kiểm tra định dạng, chuẩn hóa và xác minh email cần quy tắc chặt chẽ hơn. Quan trọng hơn, **hai bước kiểm tra không cần kết quả của nhau**. Ta có thể chạy cả hai và gộp lỗi.

### Vì sao danh sách lỗi cần phép kết hợp có luật?

Để gộp số lượng trường tùy ý theo cách nhất quán, phần lỗi phải có một phép kết hợp phù hợp; danh sách lỗi với phép nối danh sách có **tính kết hợp** và phần tử đơn vị là `[]`. Đó là một **Semigroup/Monoid** thường gặp trong thiết kế Applicative cho validation.

Tuy nhiên, `Validation` tích lũy lỗi và `Result` fail-fast có **ngữ nghĩa khác nhau**, dù chúng cùng dùng `ap` và cả hai có thể trả thành công hoặc thất bại. Không nên đổi qua lại hai cách chỉ vì tên kiểu giống nhau.

Ngoài ra, cách tích lũy lỗi ở đây chỉ là **thiết kế ngữ nghĩa của thao tác `apValidation`**. Nếu một bước kiểm tra **ném ngoại lệ**, việc ghép giá trị lỗi bình thường không thể tự bắt và tích lũy ngoại lệ đó; cần có bước chuyển ngoại lệ thành giá trị lỗi rõ ràng.

## 7. ap trên danh sách: tổ hợp các hàm và các giá trị

Với ngữ cảnh `Array`, ta có nhiều hàm và nhiều giá trị. Một cách định nghĩa Applicative quen thuộc cho danh sách là **áp dụng mọi hàm cho mọi giá trị** (*Cartesian product*):

~~~ts
function apList<A, B>(
  functions: readonly ((value: A) => B)[],
  values: readonly A[]
): B[] {
  return functions.flatMap((fn) => values.map(fn));
}

const functions = [
  (n: number) => n + 1,
  (n: number) => n * 10,
];
const values = [2, 3];

const results = apList(functions, values);

console.assert(results.join(",") === "3,4,20,30");
~~~

Ở ví dụ này, `apList` tạo bốn kết quả từ **2 hàm × 2 giá trị**. Thứ tự được chọn trong triển khai là “hàm ngoài, giá trị trong”: dùng hàm thứ nhất với mọi giá trị rồi mới tới hàm thứ hai.

Phép `pure` của Applicative danh sách theo ngữ nghĩa tích Descartes là tạo **danh sách một phần tử**:

~~~ts
const pureList = <A>(value: A): A[] => [value];

const mapThroughApList = <A, B>(
  items: readonly A[],
  fn: (value: A) => B
): B[] => apList(pureList(fn), items);

console.assert(
  mapThroughApList([1, 2, 3], (n) => n * 2).join(",") === "2,4,6"
);
~~~

Một tình huống sử dụng là tạo mọi tổ hợp phương án:

~~~ts
const sizes = ["S", "M"];
const colors = ["đỏ", "xanh"];

const combinations = apList(
  sizes.map((size) => (color: string) => size + "-" + color),
  colors
);

console.assert(combinations.join(",") ===
  "S-đỏ,S-xanh,M-đỏ,M-xanh");
~~~

**Lưu ý:** đây không phải phép “ghép phần tử tương ứng theo vị trí” (*zip*). Có những Applicative mang ngữ nghĩa zip, nhưng để thỏa các luật một cách tổng quát, cách xác định `pure` và độ dài cần được thiết kế khác (chẳng hạn một chuỗi vô hạn lặp lại cùng giá trị). Không thể tự ý đổi `apList` từ tích Descartes sang zip mà cho rằng hai phiên bản tương đương.

Với `m` hàm và `n` giá trị, kết quả có thể có `m \times n` phần tử. Vì vậy, kích thước kết quả dễ tăng nhanh khi liên tiếp dùng `ap` cho nhiều danh sách; nên cân nhắc giới hạn số phương án và tính toán theo nhu cầu.

## 8. Task: ap kết hợp những tác vụ đã được xác định

Một **Task** có thể được biểu diễn ở mức đơn giản là **hàm chưa chạy**, khi gọi sẽ trả Promise:

~~~ts
type Task<A> = () => Promise<A>;

const pureTask = <A>(value: A): Task<A> =>
  () => Promise.resolve(value);

function mapTask<A, B>(
  task: Task<A>,
  transform: (value: A) => B
): Task<B> {
  return async () => transform(await task());
}

function apTask<A, B>(
  fnTask: Task<(value: A) => B>,
  valueTask: Task<A>
): Task<B> {
  return async () => {
    const [fn, value] = await Promise.all([
      fnTask(),
      valueTask(),
    ]);
    return fn(value);
  };
}
~~~

`pureTask` tạo một Task chỉ trả về giá trị đã có. `mapTask` mô tả cách biến đổi kết quả Task, còn `apTask` cần kết quả của **Task chứa hàm** và **Task chứa đối số**.

~~~ts
const events: string[] = [];

const fnTask: Task<(n: number) => string> = async () => {
  events.push("load template");
  return (n) => "Giá: " + n;
};

const amountTask: Task<number> = async () => {
  events.push("load amount");
  return 250;
};

const formattedTask = apTask(fnTask, amountTask);

console.assert(events.length === 0); // Mới mô tả Task.

async function runDemo(): Promise<void> {
  const text = await formattedTask();
  console.assert(text === "Giá: 250");
  console.assert(events.length === 2);
}

void runDemo();
~~~

Định nghĩa này được gọi là **Task kiểu cold**: tạo giá trị `formattedTask` chưa gọi `fnTask` hay `amountTask`; chỉ khi gọi `formattedTask()` các tác vụ con mới bắt đầu. Không được nhầm nó với **Promise đã được tạo**: executor của `new Promise(...)` chạy ngay khi Promise được tạo, còn hàm `async` bắt đầu chạy thân khi được gọi cho tới lần `await` tạm dừng đầu tiên.

### Tại sao có thể chạy hai Task mà không chờ nhau?

Trong `apTask`, hai Task con đều đã được mô tả **trước khi nhận kết quả của nhau**. Vì vậy, ta có thể **bắt đầu cả hai** rồi đợi hai kết quả thông qua `Promise.all`.

~~~text
                      formattedTask()
                             │
                 ┌───────────┴──────────┐
                 ▼                      ▼
              fnTask()              amountTask()
                 │                      │
                 └───────────┬──────────┘
                             ▼
                    nhận hàm và số
                             │
                             ▼
                      áp dụng f(value)
                             │
                             ▼
                         "Giá: 250"
~~~

Đây là **khả năng tổ chức các phép tính độc lập**, không phải một cam kết rằng mọi Applicative đều thực thi song song. Trong JavaScript, `Promise.all` có thể cho phép các thao tác I/O chồng lấn, nhưng các phép tính CPU đồng bộ vẫn chạy trên cùng luồng JavaScript nếu không chuyển sang worker hoặc môi trường song song riêng.

Việc gọi `fnTask()` và `valueTask()` vẫn diễn ra theo thứ tự biểu thức trong mảng đầu vào; thứ tự **hoàn tất** có thể khác. `Promise.all` trả về mảng kết quả theo thứ tự các Promise đầu vào khi tất cả thành công. Nếu một Task bị từ chối, Promise tổng sẽ bị từ chối, nhưng **Task còn lại không tự động bị hủy**.

Những việc này là đặc điểm của **cách diễn giải `apTask` cụ thể**, không phải điều được bảo đảm bởi kiểu toán học của `ap`. Nếu các Task ghi dữ liệu, thay đổi tài nguyên hoặc yêu cầu thứ tự chặt chẽ, cần xác định chính sách thực thi và lỗi trước khi dùng cách chạy đồng thời.

## 9. Applicative và Monad: độc lập với phụ thuộc dữ liệu

Điểm phân biệt có ích trong thực hành là **bước tiếp theo có cần biết giá trị của bước trước để quyết định làm gì hay không?**

Với Applicative, ta có thể xác định **cấu trúc của các phép tính cần thực hiện** trước khi biết kết quả cụ thể. Ví dụ, tải tên và tải email để tạo một thẻ liên hệ:

~~~ts
// Sử dụng Task, mapTask và apTask đã định nghĩa ở trên.
const loadName: Task<string> = async () => "Minh";
const loadEmail: Task<string> = async () => "minh@example.org";

const contactTask = apTask(
  mapTask(loadName, (name) => (email: string) =>
    ({ name, email })
  ),
  loadEmail
);

async function showContact(): Promise<void> {
  const contact = await contactTask();
  console.assert(contact.name === "Minh");
  console.assert(contact.email === "minh@example.org");
}

void showContact();
~~~

Ta biết **cả hai tác vụ** cần thiết trước khi chạy; mỗi tác vụ cung cấp một phần kết quả.

Với Monad, phép `flatMap` cho phép một bước **sinh ra bước tiếp theo dựa trên giá trị vừa nhận**:

~~~ts
function flatMapTask<A, B>(
  task: Task<A>,
  next: (value: A) => Task<B>
): Task<B> {
  return async () => {
    const value = await task();
    return next(value)();
  };
}

type Account = Readonly<{ id: string; region: string }>;

declare function loadAccount(): Promise<Account>;
declare function loadTaxRate(region: string): Promise<number>;

const accountTask: Task<Account> = () => loadAccount();

const rateTask: Task<number> = flatMapTask(
  accountTask,
  (account) => () => loadTaxRate(account.region)
);
~~~

Ở đây chưa thể chọn **vùng cần tra thuế suất** trước khi biết tài khoản thuộc vùng nào. `flatMap` cho phép một phép tính trả về **một Task mới** phụ thuộc dữ liệu đầu ra của Task trước.

| Câu hỏi | Applicative (`ap`) | Monad (`flatMap`) |
| --- | --- | --- |
| Hàm tiếp theo có thể phụ thuộc vào **giá trị** của bước trước để chọn cấu trúc tính toán không? | Không theo riêng giao diện `ap` | Có |
| Có thể mô tả các đầu vào cần kết hợp trước khi thực thi không? | Có | Có thể, nhưng không bắt buộc |
| Có tự động chạy song song không? | Không | Không |
| Có thể mô hình hóa lỗi hoặc thiếu dữ liệu không? | Có, tùy ngữ cảnh | Có, tùy ngữ cảnh |
| Phù hợp điển hình | Kết hợp các kiểm tra hoặc dữ liệu độc lập | Chuỗi truy vấn phụ thuộc kết quả trước |

Mỗi Monad phù hợp thông thường cũng có thể cung cấp Applicative, nhưng **chiến lược chạy hiệu ứng** của `ap` có thể khác theo thư viện. Không nên suy ra rằng “có `flatMap` nghĩa là có thể chạy song song” hoặc rằng `ap` mặc nhiên bảo đảm tính độc lập về tác dụng phụ.

## 10. Các luật Applicative bảo đảm điều gì?

Applicative không chỉ là tên cho một hàm có kiểu `F<(A → B)> → F<A> → F<B>`. Một triển khai đúng còn phải tuân theo các **quy luật về hành vi**. Với ký hiệu `pure` và `<*>`, bốn luật tiêu chuẩn là:

### 10.1. Identity: áp dụng hàm đồng nhất không đổi giá trị

\[
\operatorname{pure}(\operatorname{id})\ <*> \ v = v
\]

Ở đây `id(x)=x`. Quy luật nói rằng đưa hàm đồng nhất vào ngữ cảnh rồi áp dụng lên `v` không được làm thay đổi **ý nghĩa** của `v`.

### 10.2. Homomorphism: hai giá trị thuần kết hợp như phép gọi thông thường

\[
\operatorname{pure}(f)\ <*> \ \operatorname{pure}(x)
= \operatorname{pure}(f(x))
\]

Nếu cả hàm và đối số đều đến từ `pure`, kết quả phải giống với việc tính `f(x)` ở ngoài rồi dùng `pure` bọc lại.

### 10.3. Interchange: giá trị thuần có thể đưa sang phía hàm

\[
u\ <*> \ \operatorname{pure}(y)
= \operatorname{pure}(\lambda f.f(y))\ <*> \ u
\]

Với `u : F<(A \rightarrow B)>`, hai vế đều diễn đạt việc áp dụng **hàm trong `u`** cho giá trị cố định `y`, dù cách nhóm thao tác khác nhau.

### 10.4. Composition: hợp thành ba thành phần nhất quán

\[
\operatorname{pure}(\circ)\ <*> \ u\ <*> \ v\ <*> \ w
= u\ <*> \ (v\ <*> \ w)
\]

Trong đó `(∘)` là **hợp thành hàm**; giả sử `u:F<(B\rightarrow C)>`, `v:F<(A\rightarrow B)>`, và `w:F<A>`. Quy luật phát biểu tính nhất quán khi nhóm các phép áp dụng trong một chuỗi.

Đây là các luật để **suy luận và tái cấu trúc**, không phải công thức bảo đảm hiệu năng. Chúng được hiểu theo **quan hệ tương đương phù hợp với ngữ cảnh**: với `Option` là cùng trạng thái và cùng giá trị bên trong; với một mô hình hiệu ứng, phải xác định cả hiệu ứng nào được phép quan sát.

### Kiểm tra một luật bằng ví dụ Option

~~~ts
const identity = <A>(x: A): A => x;
const input: Option<number> = some(8);

// Luật identity:
console.assert(
  JSON.stringify(apOption(pureOption(identity), input)) ===
  JSON.stringify(input)
);

// Luật homomorphism:
const increment = (n: number): number => n + 1;
console.assert(
  JSON.stringify(apOption(pureOption(increment), pureOption(8))) ===
  JSON.stringify(pureOption(increment(8)))
);
~~~

Kiểm tra vài ví dụ không đủ để **chứng minh** luật đúng với mọi giá trị. Trong dự án thực, có thể sử dụng kiểm thử thuộc tính để sinh nhiều trường hợp hợp lệ: `none`, `some`, hàm đồng nhất, hàm hợp thành, số âm, mảng rỗng hoặc dữ liệu biên.

### Vì sao luật không tự động đúng trong mọi API tên ap?

Ta có thể viết một hàm `ap` cùng kiểu nhưng tùy ý bỏ kết quả, đảo ngược thứ tự hoặc sửa trạng thái chung. TypeScript không chứng minh cho ta tính đúng luật. Những lỗi tinh vi có thể chỉ xuất hiện khi tái cấu trúc hoặc thay đổi chiến lược thực thi.

Đặc biệt, nếu xem **thứ tự ghi log hoặc tác dụng phụ thực tế** là quan sát được, một triển khai `apTask` dùng `Promise.all` có thể cần được phân tích kỹ: các luật ở mức **giá trị cuối cùng** không đủ để khẳng định mọi cách hợp thành hoặc thay đổi nhóm đều giữ nguyên **dấu vết thời gian của hiệu ứng**. Vì vậy, thư viện hiệu ứng phải xác định ngữ nghĩa, phạm vi luật và chiến lược chạy rõ ràng.

## 11. Cách nhận diện một bài toán nên dùng ap

Hãy hình dung chức năng tạo báo giá cần ba đầu vào:

1. `product`: thông tin sản phẩm đã xác thực.
2. `quantity`: số lượng đã xác thực.
3. `shipping`: mức phí vận chuyển đã xác thực.

Nếu cả ba có thể **kiểm tra độc lập**, ta có thể biểu diễn:

\[
\operatorname{pure}(\operatorname{createQuote})
<*>\ \operatorname{validateProduct}
<*>\ \operatorname{validateQuantity}
<*>\ \operatorname{validateShipping}
\]

Trong công thức này, `createQuote` được curry thành hàm nhận từng tham số; các bước `validate...` tạo giá trị trong cùng một ngữ cảnh, chẳng hạn `Validation<T>`.

Điểm chính là **các phép kiểm tra chưa cần nhìn kết quả của nhau để được định nghĩa**. Khi đủ ba đầu vào hợp lệ, ta gọi hàm nghiệp vụ. Nếu có lỗi, chính `Validation` quyết định cách báo lỗi.

Ngược lại, nếu phí vận chuyển **chỉ có thể tính khi biết vùng giao hàng từ kết quả tra địa chỉ**, ta có quan hệ phụ thuộc dữ liệu. Khi đó, bước tra phí theo vùng có thể cần `flatMap` hoặc một hàm điều phối rõ ràng, thay vì cố ép tất cả thành những thao tác độc lập.

### Quy trình quyết định ngắn

- Hãy dùng **`map`** khi đã có `F<A>` và một hàm thuần `A → B`.
- Hãy dùng **`ap`** hoặc **`liftA2`/`mapN`** khi cần ghép những `F<A>`, `F<B>` để gọi một hàm nhận nhiều đầu vào mà cấu trúc phép tính đã xác định trước.
- Hãy dùng **`flatMap`** khi cần kết quả của một bước để **quyết định phép tính tiếp theo**.
- Hãy đưa việc ghi cơ sở dữ liệu, gửi thông báo, đọc đồng hồ hay tạo mã định danh vào một **ranh giới hiệu ứng được quản lý**; phép `ap` không biến những công việc đó thành thuần.

Một ứng dụng có thể dùng cả ba phép toán trên trong những đoạn khác nhau. Không nên xem “Applicative” là lựa chọn đối lập tuyệt đối với “Monad”; chúng giải quyết những mức độ phối hợp tính toán khác nhau.

## 12. Những đánh đổi khi đưa Applicative vào thiết kế phần mềm

| Khía cạnh | Applicative giúp ích thế nào | Cần cân nhắc |
| --- | --- | --- |
| Kết hợp đầu vào | Giữ phần tạo kết quả thuần, tách riêng quy tắc ngữ cảnh | Hàm curry dài có thể khó đọc nếu không có `liftA2`/`mapN` |
| Kiểm tra dữ liệu | Có thể gộp tất cả lỗi độc lập | Không phù hợp trực tiếp khi kiểm tra sau phụ thuộc dữ liệu kiểm tra trước |
| Đọc hiểu luồng | Cấu trúc các phép tính được mô tả tường minh | Kiểu `F<(A → B)>` có thể mới và khó hiểu với người bắt đầu |
| Nhiều lựa chọn | `apList` sinh các tổ hợp có cấu trúc | Tích Descartes làm số kết quả tăng nhanh |
| Bất đồng bộ | Có thể khởi chạy các Task độc lập chồng lấn | Không bảo đảm CPU song song, thứ tự hoàn tất hoặc hủy tự động |
| Tái cấu trúc | Luật hỗ trợ suy luận khi thay cách nhóm/lắp phép tính | Cần kiểm tra tính thuần, lỗi và tương đương quan sát được |

Trong TypeScript, kiểu `F<A>` ở các công thức là **ký hiệu khái niệm**. Ngôn ngữ không có cú pháp Higher-Kinded Types trực tiếp như một số ngôn ngữ chức năng khác; nhiều thư viện sử dụng các kỹ thuật mô phỏng hoặc API chuyên biệt theo từng cấu trúc. Vì vậy, tự viết những hàm nhỏ như `apOption` và `apValidation` giúp hiểu **hành vi trước**, rồi mới chọn thư viện trừu tượng tổng quát khi có nhu cầu thực tế.

Không cần thay mọi lời gọi hàm bằng `pure(...).ap(...).ap(...)`. Nếu các giá trị đã sẵn có và không có ngữ cảnh đặc biệt, gọi hàm bình thường thường rõ nghĩa hơn. Applicative có giá trị khi **ngữ cảnh thực sự cần được xử lý một cách nhất quán**.

## 13. Bài tập thực hành

Các bài sau sử dụng các kiểu và hàm được định nghĩa ở những mục tương ứng. Với mỗi bài, hãy kiểm tra cả **đầu ra thành công**, **trường hợp không có giá trị** và **hành vi hiệu ứng**, nếu có.

### Bài 1 — Phân biệt map với ap

Cho:

~~~ts
const xs: Option<number> = some(5);
const fn: Option<(n: number) => number> =
  some((n) => n * 3);
~~~

Hãy dùng `mapOption` để nhân đôi `xs`, sau đó dùng `apOption` để áp dụng `fn` lên `xs`. Thử thay từng giá trị bằng `none`. Giải thích vì sao `mapOption(xs, fn)` không đúng kiểu: tham số thứ hai của `mapOption` phải là **hàm trần**, trong khi `fn` là **Option chứa hàm**.

### Bài 2 — Hai tham số và hàm curry

Viết hàm `addCents(price, shipping)` nhận hai số nguyên biểu diễn xu và trả tổng. Tạo `Option<number>` cho mỗi giá trị rồi tính tổng bằng **hai lần `apOption`**. Sau đó viết lại bằng `liftOption2`. Hai cách phải cho cùng kết quả với `some(10_000)` và `some(2_000)`: `some(12_000)`.

### Bài 3 — Tích lũy lỗi trong biểu mẫu

Bổ sung kiểm tra `age` vào `validateProfile`. Dùng ba giá trị `Validation` và một hàm curry nhận `displayName`, `contactEmail`, `age` để tạo đối tượng. Đảm bảo đầu vào sai ở cả ba trường cho **ba thông điệp lỗi** trong kết quả. Giải thích vì sao `Result` fail-fast ở mục 5 sẽ chỉ trả một lỗi theo thứ tự đã chọn.

### Bài 4 — Mảng là tổ hợp, không phải zip

Cho ba màu và hai kích thước. Dùng `apList` tạo mọi mã biến thể `"<size>-<color>"`. Dự đoán số lượng kết quả trước khi chạy. Hãy nêu nguyên nhân kết quả không phải là hai hoặc ba phần tử được ghép theo vị trí.

### Bài 5 — Khi nào có thể chạy Task đồng thời?

Giả sử cần `loadName()` và `loadCity()` để dựng thông tin hiển thị. Viết `apTask` kết hợp chúng. Sau đó đổi đề bài: cần `loadCity(userId)` nhưng `userId` chỉ có trong kết quả `loadUser()`. Giải thích vì sao cấu trúc tính toán sau **phụ thuộc dữ liệu** và có thể cần `flatMapTask`.

### Bài 6 — Kiểm tra luật

Với `Option`, tự kiểm tra các luật **identity** và **homomorphism** cho ít nhất ba đầu vào: `none<number>()`, `some(0)` và `some(-3)`. Với `Validation`, thử gộp ba lỗi trong hai cách nhóm khác nhau và xác định vai trò của **tính kết hợp của phép nối danh sách lỗi**. Một vài kiểm thử mẫu chỉ giúp tìm phản ví dụ; hãy nêu rõ vì sao chúng chưa phải một chứng minh hình thức.

### Bài 7 — Phân tích tác dụng phụ bị trì hoãn

Viết hai Task ghi log khi được chạy. Kết hợp bằng `apTask` rồi xác định **thời điểm log đầu tiên xuất hiện**: khi tạo Task kết hợp hay khi gọi nó? Thử gọi Task kết hợp hai lần. Phân biệt **thứ tự bắt đầu** với **thứ tự hoàn tất** và giải thích vì sao `Promise.all` không đảm bảo thao tác ghi vào dịch vụ bên ngoài chỉ xảy ra đúng một lần.

## Ghi nhớ

**`ap` là thao tác áp dụng một hàm nằm trong ngữ cảnh lên một giá trị cũng nằm trong ngữ cảnh.** Khi kết hợp với `pure` và `map`, Applicative cho phép gọi hàm nhiều tham số trên các đầu vào được bọc mà vẫn tôn trọng cách ngữ cảnh xử lý thiếu dữ liệu, lỗi, nhiều lựa chọn hoặc công việc bất đồng bộ.

Với `Option`, `ap` yêu cầu cả hàm lẫn đối số hiện diện; với `Validation`, nó có thể tích lũy lỗi độc lập; với `Array` theo tích Descartes, nó sinh mọi tổ hợp; với `Task`, nó có thể mô tả việc kết hợp các phép tính đã được xác định. **Các luật Applicative** tạo cơ sở suy luận về cách hợp thành, còn **ngữ nghĩa hiệu ứng cụ thể** quyết định thứ tự và thời điểm thực thi. Hãy chọn `map` khi chỉ đổi giá trị, `ap` khi kết hợp các đầu vào độc lập, `flatMap` khi bước sau cần biết kết quả bước trước, và luôn giữ ranh giới tác dụng phụ rõ ràng.
