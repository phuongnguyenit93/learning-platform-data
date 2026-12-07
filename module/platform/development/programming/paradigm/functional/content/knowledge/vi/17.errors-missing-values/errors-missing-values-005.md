# Biến đổi kết quả thành công mà không làm mất lỗi

Khi xử lý dữ liệu, ta thường muốn chuyển kết quả của bước này thành đầu vào của bước khác: đọc số tiền từ chuỗi, tính thuế, định dạng giá rồi hiển thị. Nhưng mỗi bước có thể thất bại. Nếu chương trình chuyển lỗi thành giá trị mặc định hoặc bỏ qua nó để tiếp tục tính toán, dữ liệu sai có thể xuất hiện như một kết quả hợp lệ.

Một nguyên tắc quan trọng của lập trình hàm là: **chỉ biến đổi giá trị khi phép tính thành công; nếu đã thất bại, giữ thông tin lỗi và chuyển nó đến nơi có trách nhiệm xử lý**. Cấu trúc `Result` (thường còn được gọi là `Either` trong các thư viện hàm) giúp diễn đạt nguyên tắc này bằng kiểu dữ liệu và các phép biến đổi có định luật rõ ràng.

Bài học thuộc chương **Lỗi và giá trị thiếu** của module **FUNCTIONAL_PROGRAMMING**. Tư duy xuyên suốt là tách phần tính toán thuần khỏi tác dụng phụ, giữ dữ liệu bất biến khi có thể, dùng hàm bậc cao để hợp thành các bước và hiểu mối liên hệ với `Functor`/`Monad`. Mục đích không phải thay mọi câu lệnh `try/catch` bằng trừu tượng phức tạp, mà là **không đánh mất ý nghĩa thất bại trong quá trình biến đổi**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô hình hóa một phép tính có thể thành công hoặc thất bại bằng `Result<T, E>`.
2. Viết `mapResult` chỉ chạy callback trên nhánh thành công `Ok` và giữ nguyên nhánh lỗi `Err`.
3. Phân biệt `map`, `mapError`, `flatMap` và thao tác xử lý cuối cùng `match`.
4. Hợp thành nhiều bước biến đổi mà không cần tự kiểm tra lỗi lặp lại ở từng bước.
5. Giải thích định luật `identity` và `composition` của phép `map`, cùng giới hạn khi callback có tác dụng phụ.
6. Bảo toàn thông tin lỗi có cấu trúc, nguồn gốc lỗi và phân biệt dữ liệu thiếu với dữ liệu không hợp lệ.
7. Sử dụng `Promise<Result<T, E>>` trong quy trình bất đồng bộ mà không nhầm Promise bị từ chối với `Err`.
8. Chọn đúng giữa **dừng ở lỗi đầu tiên** và **thu thập nhiều lỗi độc lập**; biết khi nào dùng mã tường minh thay vì abstraction tổng quát.

## 2. Vì sao mất lỗi nguy hiểm hơn một giá trị sai?

Giả sử một dịch vụ nhận giá tiền từ biểu mẫu. Đoạn mã sau trả về `0` khi dữ liệu không thể chuyển thành số:

```ts
function parseAmountUnsafe(raw: string): number {
  const value = Number(raw);
  return Number.isFinite(value) ? value : 0;
}

console.log(parseAmountUnsafe("125000")); // 125000
console.log(parseAmountUnsafe("không-phải-số")); // 0
```

Đầu vào `"không-phải-số"` đã trở thành `0`, nhưng `0` có thể là **giá trị hợp lệ** trong nghiệp vụ (giảm giá 100%, hàng tặng hoặc số dư bằng không). Sau khi chuyển đổi, chương trình không còn biết `0` đến từ dữ liệu thật hay lỗi nhập liệu.

Một cách khác là ném ngoại lệ:

```ts
function parseAmountOrThrow(raw: string): number {
  const value = Number(raw);
  if (!Number.isFinite(value)) {
    throw new Error("Số tiền không hợp lệ");
  }
  return value;
}
```

Ngoại lệ có thể phù hợp ở một số ranh giới, nhưng với lỗi nhập liệu **được dự kiến trước**, việc ném làm luồng thất bại nằm ngoài kiểu trả về `number`. Người gọi phải biết thêm hợp đồng ngoại lệ và nhớ bắt lỗi.

`Result` làm hai khả năng hiện diện trong kiểu:

```text
Đầu vào
   |
   v
Phân tích giá trị
   |
   +---- thành công --> Ok(125000) --> biến đổi --> Ok(137500)
   |
   +---- thất bại  --> Err(InvalidAmount) ---------> Err(InvalidAmount)
```

Nhánh thất bại **không đi qua hàm tính thuế**, và không bị thay thế bởi một số mặc định không có căn cứ.

## 3. Định nghĩa `Result<T, E>` trong TypeScript

Một cách cài đặt cơ bản dùng **discriminated union** (hợp kiểu có trường phân biệt):

```ts
type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;

function ok<T>(value: T): Result<T, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Trong đó:

- `T` là kiểu **giá trị thành công**.
- `E` là kiểu **lỗi**, có thể là chuỗi, đối tượng hoặc một hợp kiểu định nghĩa bởi nghiệp vụ.
- `ok: true` / `ok: false` là nhãn phân biệt để TypeScript thu hẹp kiểu an toàn.
- `Readonly` diễn đạt ý định không gán lại các trường qua hệ kiểu; đây **không phải** cơ chế đóng băng sâu đối tượng lúc chạy.
- `never` trong các hàm khởi tạo cho biết nhánh đó không chứa giá trị thuộc phía còn lại. Vì thế `ok(value)` có thể dùng ở nơi cần `Result<T, E>` với kiểu lỗi bất kỳ.

Ví dụ:

```ts
type InputError =
  | Readonly<{ code: "EMPTY" }>
  | Readonly<{ code: "INVALID_NUMBER"; raw: string }>;

const success: Result<number, InputError> = ok(125_000);

const failure: Result<number, InputError> =
  err({ code: "INVALID_NUMBER", raw: "abc" });
```

Thay vì hỏi “giá trị này có thể là `null` hoặc có thể throw không?”, người đọc thấy rõ **hai nhánh có chủ đích** trong chữ ký hàm.

### Cách dùng nhánh phân biệt

```ts
function describe<T, E>(result: Result<T, E>): string {
  if (result.ok === false) {
    return "Có lỗi";
  }

  // TypeScript biết result.value thuộc kiểu T ở đây.
  return "Thành công";
}
```

Kiểm tra `result.ok === false` tránh nhầm `false` của nhánh lỗi với những giá trị `T` có thể là `0`, `false` hoặc chuỗi rỗng.

## 4. `mapResult`: chỉ biến đổi thành công

Đây là thao tác trung tâm của bài:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  if (result.ok === false) {
    return result;
  }

  return ok(transform(result.value));
}
```

Kiểu của `mapResult` có thể đọc thành:

\[
\operatorname{mapResult}:
\operatorname{Result}(A,E)
\times (A\to B)
\longrightarrow
\operatorname{Result}(B,E)
\]

Ta **thay kiểu thành công từ `A` sang `B`**, nhưng **giữ nguyên kiểu lỗi `E`**.

### Kết quả hai nhánh

```ts
const addVat = (amount: number): number =>
  Math.round(amount * 1.1);

const a: Result<number, string> = ok(100_000);
const b: Result<number, string> = err("Đầu vào không hợp lệ");

console.log(mapResult(a, addVat));
// { ok: true, value: 110000 }

console.log(mapResult(b, addVat));
// { ok: false, error: "Đầu vào không hợp lệ" }
```

Đối với `Err`, `mapResult`:

1. Không gọi `transform`.
2. Không thay đổi dữ liệu lỗi.
3. Không tạo ra kết quả thành công giả.
4. Trả về một `Result<B, E>` hợp lệ, dù chưa từng có giá trị `B`.

Ta có thể diễn tả bằng bảng:

| Dữ liệu đầu vào | Callback có chạy? | Kết quả |
| --- | --- | --- |
| `Ok(a)` | Có, với `a` | `Ok(f(a))` |
| `Err(e)` | Không | `Err(e)` |

**Lợi ích thực tế:** Hàm nghiệp vụ `addVat` chỉ cần nhận một số và trả một số. Nó không phải biết `Err` được tổ chức ra sao. `mapResult` chịu trách nhiệm giữ ngữ cảnh thành công/thất bại.

### Ví dụ có dấu vết để kiểm chứng

```ts
let calls = 0;

const double = (n: number): number => {
  calls += 1;
  return n * 2;
};

const failed: Result<number, string> = err("INVALID");
const outcome = mapResult(failed, double);

console.log(outcome); // { ok: false, error: "INVALID" }
console.log(calls);   // 0
```

Lưu ý `double` có tác dụng phụ chỉ để **quan sát callback có được gọi hay không**. Trong mã nghiệp vụ, nên dùng các callback thuần để các phép biến đổi dễ suy luận và tái cấu trúc hơn.

## 5. Ví dụ hoàn chỉnh: parse rồi định dạng số tiền

Ta định nghĩa một lỗi có cấu trúc:

```ts
type AmountError =
  | Readonly<{ kind: "EMPTY_AMOUNT" }>
  | Readonly<{ kind: "INVALID_AMOUNT"; raw: string }>
  | Readonly<{ kind: "NEGATIVE_AMOUNT"; amount: number }>;

function parseAmount(raw: string): Result<number, AmountError> {
  const trimmed = raw.trim();

  if (trimmed === "") {
    return err({ kind: "EMPTY_AMOUNT" });
  }

  const value = Number(trimmed);
  if (!Number.isFinite(value)) {
    return err({ kind: "INVALID_AMOUNT", raw });
  }

  if (value < 0) {
    return err({ kind: "NEGATIVE_AMOUNT", amount: value });
  }

  return ok(value);
}

function formatAmount(amount: number): string {
  return amount.toLocaleString("vi-VN") + " đ";
}
```

`Number` là lựa chọn minh họa. Nếu ứng dụng tiền tệ yêu cầu độ chính xác tuyệt đối, nên quy định đơn vị nhỏ nhất, kiểu số và chính sách làm tròn trước khi tính toán.

Sau đó, định dạng chỉ trên kết quả thành công:

```ts
const valid = mapResult(parseAmount("125000"), formatAmount);
const invalid = mapResult(parseAmount("-5"), formatAmount);

console.log(valid);
// { ok: true, value: "125.000 đ" }

console.log(invalid);
// { ok: false, error: { kind: "NEGATIVE_AMOUNT", amount: -5 } }
```

Dù kiểu thành công chuyển từ `number` sang `string`, thông tin lỗi vẫn là `AmountError`. Nhờ thế, lớp giao diện có thể biết chính xác nên hiển thị lỗi “Thiếu số tiền”, “Không phải số” hay “Số tiền âm”.

### Hợp thành nhiều phép biến đổi chắc chắn thành công

Giả sử đã có một số tiền hợp lệ và muốn tính phí dịch vụ rồi tạo thông điệp:

```ts
const addFee = (amount: number): number => amount + 15_000;
const toLabel = (amount: number): string =>
  "Tổng thanh toán: " + formatAmount(amount);

const first = mapResult(parseAmount("100000"), addFee);
const finalResult = mapResult(first, toLabel);

// Ok("Tổng thanh toán: 115.000 đ")
```

Đây là pipeline **`Result<number, E> → Result<number, E> → Result<string, E>`**. Nếu `parseAmount` thất bại, không bước tính phí hoặc tạo nhãn nào được gọi. Nếu thành công, các bước hoạt động như hàm thông thường.

## 6. Định luật của `map` và lý do chúng quan trọng

`Result` với phép `mapResult` là một ví dụ của **Functor** khi phép biến đổi được hiểu trên những giá trị và ngữ nghĩa phù hợp. Hai định luật cốt lõi:

### 6.1. Identity — không đổi giá trị thì không đổi kết quả

Gọi `id(x) = x`:

\[
\operatorname{mapResult}(r, id) \equiv r
\]

Với `Ok(a)`, callback tạo `a`; với `Err(e)`, callback không chạy và lỗi vẫn là `e`.

```ts
const identity = <T>(value: T): T => value;

const success: Result<number, string> = ok(25);
const failure: Result<number, string> = err("INVALID");

console.log(mapResult(success, identity)); // Ok(25)
console.log(mapResult(failure, identity)); // Err("INVALID")
```

Dấu `≡` là **tương đương theo nội dung Result**, không bắt buộc là cùng tham chiếu đối tượng sau khi map nhánh thành công.

### 6.2. Composition — hai lần map tương đương một lần hợp thành

Cho `f: A → B` và `g: B → C`:

\[
\operatorname{mapResult}(\operatorname{mapResult}(r,f),g)
\equiv
\operatorname{mapResult}(r,g\circ f)
\]

Điều này giúp gộp hoặc tách pipeline khi các callback **thuần**:

```ts
const f = (x: number): number => x + 2;
const g = (x: number): string => String(x * 3);

const input: Result<number, string> = ok(4);

const twoSteps = mapResult(mapResult(input, f), g);
const oneStep = mapResult(input, (x) => g(f(x)));

// Cả hai: Ok("18")
```

Nếu `input` là `Err`, hai phía đều giữ lỗi mà không gọi `f` hay `g`.

### Điểm giới hạn khi callback có tác dụng phụ

Hai cách viết có thể khác **thứ tự I/O, số lần gọi, ngoại lệ hoặc trạng thái quan sát được** nếu `f`/`g` không thuần. Khi chuyển đổi mã bằng định luật Functor, hãy xác định quan hệ tương đương dựa trên **giá trị có cấu trúc và những hiệu ứng được phép quan sát**. Tốt nhất, giữ các hàm biến đổi thuần để phép tái cấu trúc không làm đổi hành vi ngoài dự kiến.

## 7. `mapError`: biến đổi lỗi là việc khác

`mapResult` chỉ biến đổi nhánh thành công. Khi cần chuyển lỗi từ tầng thấp sang lỗi nghiệp vụ hoặc lỗi hiển thị, dùng một thao tác dành riêng cho nhánh lỗi:

```ts
function mapError<A, E, F>(
  result: Result<A, E>,
  transformError: (error: E) => F,
): Result<A, F> {
  if (result.ok === true) {
    return result;
  }

  return err(transformError(result.error));
}
```

Hai phép biến đổi có mục đích khác nhau:

| Hàm | Callback xử lý | Giữ nguyên |
| --- | --- | --- |
| `mapResult` | Giá trị trong `Ok` | `Err` và kiểu lỗi `E` |
| `mapError` | Lỗi trong `Err` | `Ok` và kiểu thành công `A` |

Ví dụ chuyển lỗi kỹ thuật thành thông điệp cho người dùng:

```ts
type ApiError =
  | Readonly<{ code: "NOT_FOUND"; resource: string }>
  | Readonly<{ code: "RATE_LIMIT"; retryAfterSeconds: number }>;

function publicMessage(error: ApiError): string {
  switch (error.code) {
    case "NOT_FOUND":
      return "Không tìm thấy dữ liệu yêu cầu";
    case "RATE_LIMIT":
      return "Thao tác quá nhiều, vui lòng thử lại sau";
  }
}

const lookup: Result<number, ApiError> = err({
  code: "RATE_LIMIT",
  retryAfterSeconds: 60,
});

const displayResult = mapError(lookup, publicMessage);
// Err("Thao tác quá nhiều, vui lòng thử lại sau")
```

Việc đổi lỗi thành thông điệp **có thể làm mất thông tin kỹ thuật** nếu thông điệp thay thế hoàn toàn lỗi gốc. Vì vậy, chỉ chuyển kiểu lỗi ở **ranh giới thật sự cần thay đổi ngôn ngữ lỗi**. Trong lõi nghiệp vụ, giữ cấu trúc lỗi đầy đủ để ghi nhận, phân loại và xử lý đúng nguyên nhân.

### Muốn biến đổi cả hai phía?

Có thể có thao tác `bimap`, nhận hai hàm độc lập:

```ts
function bimapResult<A, B, E, F>(
  result: Result<A, E>,
  onSuccess: (value: A) => B,
  onError: (error: E) => F,
): Result<B, F> {
  return result.ok
    ? ok(onSuccess(result.value))
    : err(onError(result.error));
}
```

Tuy nhiên, nếu chỉ cần thay đổi thành công, `mapResult` **thể hiện ý định rõ hơn**. Không dùng `bimap` chỉ để tránh gọi hai hàm khi không có nhu cầu tác động cả hai phía.

## 8. `flatMap`: khi bước tiếp theo cũng có thể thất bại

`mapResult` phù hợp khi callback có dạng `A → B`. Nếu callback **đã trả về Result** với dạng `A → Result<B, E>`, `mapResult` sẽ tạo **Result lồng nhau**:

```ts
function requirePositive(n: number): Result<number, string> {
  return n > 0 ? ok(n) : err("Phải lớn hơn 0");
}

const value: Result<number, string> = ok(10);

const nested = mapResult(value, requirePositive);
// Result<Result<number, string>, string>
```

Để giữ **một lớp Result**, dùng `flatMapResult` (còn gọi `chain`/`bind` trong một số thư viện):

```ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  if (result.ok === false) {
    return result;
  }

  return next(result.value);
}

const flat = flatMapResult(value, requirePositive);
// Ok(10)
```

So sánh kiểu:

\[
\begin{aligned}
\operatorname{map}:&
\quad (A\to B)\to(Result<A,E>\to Result<B,E>)\\
\operatorname{flatMap}:&
\quad (A\to Result<B,E>)\to(Result<A,E>\to Result<B,E>)
\end{aligned}
\]

**Nguyên tắc thực hành:** Nếu bước kế tiếp chỉ **tính một giá trị**, dùng `map`. Nếu bước kế tiếp có thể **trả về lỗi**, dùng `flatMap` để kết hợp các phép tính có khả năng thất bại.

### Ví dụ nhiều bước có điều kiện

```ts
type ValidationError =
  | Readonly<{ kind: "NOT_INTEGER"; raw: string }>
  | Readonly<{ kind: "OUT_OF_RANGE"; value: number }>;

function parseInteger(raw: string): Result<number, ValidationError> {
  if (!/^-?\d+$/.test(raw.trim())) {
    return err({ kind: "NOT_INTEGER", raw });
  }

  const number = Number(raw);
  if (!Number.isSafeInteger(number)) {
    return err({ kind: "OUT_OF_RANGE", value: number });
  }
  return ok(number);
}

function ensurePositive(n: number): Result<number, ValidationError> {
  return n > 0
    ? ok(n)
    : err({ kind: "OUT_OF_RANGE", value: n });
}

const amount = flatMapResult(parseInteger("15"), ensurePositive);
// Ok(15)

const invalid = flatMapResult(parseInteger("-5"), ensurePositive);
// Err({ kind: "OUT_OF_RANGE", value: -5 })
```

Nếu phân tích số thất bại, kiểm tra số dương **không chạy**. Nếu phân tích thành công nhưng số không dương, `ensurePositive` tạo lỗi mới có ý nghĩa riêng. Không nhánh nào chuyển lỗi thành số tùy tiện.

### Khi kiểu lỗi ở hai bước khác nhau

Thực tế, bước phân tích và bước gọi API có thể trả hai loại lỗi khác nhau. Khi đó, phải **mở rộng kiểu lỗi** hoặc chuyển cả hai lỗi sang một kiểu lỗi chung.

```ts
function flatMapW<A, B, E1, E2>(
  result: Result<A, E1>,
  next: (value: A) => Result<B, E2>,
): Result<B, E1 | E2> {
  return result.ok === false
    ? result
    : next(result.value);
}
```

Chữ `W` thường được dùng trong một số thư viện với nghĩa là *widening*: giữ được cả `E1` và `E2` trong kiểu hợp `E1 | E2`. Thay vì khai báo lỗi là `unknown` rồi mất khả năng phân biệt, hãy dùng một hợp kiểu có nhãn dễ xử lý.

## 9. Không có lỗi mới không có nghĩa là đã phục hồi lỗi cũ

Một tình huống thường gặp: đầu vào đã là `Err`, bước tiếp theo chỉ định dạng, tính phí hoặc tạo báo cáo. `mapResult`/`flatMapResult` có chủ ý **không hồi phục lỗi cũ**. Muốn hồi phục, cần một quyết định nghiệp vụ được diễn đạt rõ.

Ví dụ:

```ts
function recover<A, E>(
  result: Result<A, E>,
  fallback: (error: E) => A,
): A {
  return result.ok === true
    ? result.value
    : fallback(result.error);
}
```

Ở đây, lỗi được **tiêu thụ** để chọn một giá trị thay thế. Đó là một quyết định khác với bảo toàn lỗi. Chỉ dùng fallback nếu nghiệp vụ có lý do chính đáng, ví dụ cấu hình tùy chọn có giá trị mặc định được công bố.

Không nên thay mọi `Err` bằng `Ok(0)` hoặc `Ok([])` chỉ để không phải xử lý lỗi. Cách đó có thể biến “dịch vụ không hoạt động” thành “không có bản ghi”, gây ra kết luận sai hoặc thao tác nguy hiểm.

### Phân biệt lỗi đã được xử lý với lỗi bị che giấu

- **Được xử lý:** Người gọi nhận lỗi có cấu trúc, ghi nhận ở ranh giới phù hợp, hiển thị thông điệp an toàn hoặc có chính sách thử lại.
- **Bị che giấu:** Chương trình bỏ lỗi và tự bịa kết quả hợp lệ, không còn dấu vết hoặc hợp đồng về việc đã thất bại.

Một API có thể cung cấp hàm `getOrElse`, `unwrapOr` hoặc `recover`; tên gọi nên làm rõ rằng lỗi **không còn được trả tiếp**.

## 10. Bảo toàn lỗi có cấu trúc và nguồn gốc

Dùng chuỗi lỗi đơn giản thuận tiện để học, nhưng trong ứng dụng lớn nên cân nhắc **lỗi có nhãn phân biệt**:

```ts
type CheckoutError =
  | Readonly<{ type: "INVALID_INPUT"; field: string; reason: string }>
  | Readonly<{ type: "PRODUCT_NOT_FOUND"; productId: string }>
  | Readonly<{ type: "PAYMENT_DECLINED"; requestId: string }>;

function toPublicMessage(error: CheckoutError): string {
  switch (error.type) {
    case "INVALID_INPUT":
      return "Dữ liệu trường " + error.field + " không hợp lệ";
    case "PRODUCT_NOT_FOUND":
      return "Không tìm thấy sản phẩm";
    case "PAYMENT_DECLINED":
      return "Thanh toán chưa được chấp nhận";
  }
}
```

Ưu điểm:

- **Phân loại được lỗi** thay vì so khớp chuỗi ngôn ngữ tự nhiên.
- **Giữ bối cảnh cần thiết** như tên trường, mã sản phẩm hoặc mã yêu cầu.
- **Kiểm tra nhánh lỗi** bằng `switch` và tính chất hợp kiểu của TypeScript.
- **Tách thông tin nội bộ và thông điệp công khai**, tránh hiển thị stack trace, URL có token hoặc chi tiết nhạy cảm.

Nếu cần gắn thêm bối cảnh khi truyền lỗi qua tầng xử lý, có thể tạo lỗi mới chứa **nguyên nhân có cấu trúc**:

```ts
type StorageError =
  Readonly<{ type: "STORAGE_UNAVAILABLE"; operation: string }>;

type ServiceError = Readonly<{
  type: "SERVICE_FAILED";
  service: string;
  cause: StorageError;
}>;

const lowerLevel: Result<string, StorageError> = err({
  type: "STORAGE_UNAVAILABLE",
  operation: "read",
});

const upperLevel: Result<string, ServiceError> =
  mapError(lowerLevel, (cause): ServiceError => ({
    type: "SERVICE_FAILED",
    service: "catalog",
    cause,
  }));
```

Ở đây, loại lỗi **được chuyển có chủ ý** từ `StorageError` sang `ServiceError`, nhưng `cause` vẫn chứa thông tin gốc. Có thể phân tích đường lỗi khi cần mà không mất bối cảnh. Không nên giữ dữ liệu nhạy cảm trong lỗi được chuyển ra ngoài nếu không có cơ chế kiểm soát.

## 11. Giá trị thiếu và lỗi là hai ý nghĩa khác nhau

Chương **Lỗi và giá trị thiếu** cần phân biệt ít nhất ba trạng thái:

1. **Có giá trị hợp lệ.**
2. **Không có giá trị, điều này được chấp nhận theo nghiệp vụ.**
3. **Có lỗi cần xử lý.**

`Option<T>` thích hợp khi trường hợp **không có** là một nhánh bình thường. `Result<T, E>` thích hợp khi cần diễn đạt **thành công hoặc thất bại có thông tin lỗi**.

```ts
type Option<T> =
  | Readonly<{ kind: "none" }>
  | Readonly<{ kind: "some"; value: T }>;

type Result<T, E> =
  | Readonly<{ ok: true; value: T }>
  | Readonly<{ ok: false; error: E }>;
```

Ví dụ truy vấn hồ sơ:

- Không có biệt danh: có thể là `Option<string>` với `none`.
- Dữ liệu biệt danh đã lưu không hợp lệ theo quy tắc: có thể là `Result<string, ValidationError>` với `Err`.
- Dịch vụ cơ sở dữ liệu không truy cập được: có thể là một `Result` chứa lỗi hạ tầng.
- Tra cứu thành công nhưng không tìm thấy hồ sơ: tùy hợp đồng, có thể là `Result<Option<User>, LookupError>`.

`Result<Option<User>, LookupError>` phân biệt rõ **kết quả truy vấn thành công nhưng không tìm thấy** với **truy vấn thất bại**:

```ts
type LookupError = Readonly<{ code: "DATABASE_UNAVAILABLE" }>;
type User = Readonly<{ id: string; name: string }>;

const notFound: Result<Option<User>, LookupError> =
  ok({ kind: "none" });

const unavailable: Result<Option<User>, LookupError> =
  err({ code: "DATABASE_UNAVAILABLE" });
```

Hai trạng thái này không nên cùng bị chuyển thành `null`.

### Giá trị falsy vẫn có thể là thành công

`0`, `false` và `""` có thể là dữ liệu hợp lệ. Không dùng biểu thức kiểm tra truthy để đoán thành công:

```ts
const result: Result<number, string> = ok(0);

if (result.ok === true) {
  console.log(result.value); // 0, hoàn toàn hợp lệ.
}
```

Sử dụng nhãn `ok`, không dùng `if (result.value)`. Trong hệ thống có dữ liệu tùy chọn, `??` khác `||`: `??` chỉ thay `null`/`undefined`, còn `||` thay mọi giá trị falsy. Tuy nhiên, cả hai toán tử đều **không thay thế** ý nghĩa đầy đủ của `Result` có lỗi.

## 12. Bất đồng bộ: `Promise<Result<T, E>>` không giống `Result<Promise<T>, E>`

Trong ứng dụng web, phép tính có thể gọi API hoặc cơ sở dữ liệu. Một kiểu thường hữu ích là:

\[
Promise<Result<T,E>>
\]

Nghĩa là **sau khi công việc bất đồng bộ hoàn tất**, ta nhận `Ok(T)` hoặc `Err(E)`.

```ts
type FetchError =
  | Readonly<{ kind: "NOT_FOUND" }>
  | Readonly<{ kind: "NETWORK_UNAVAILABLE" }>;

async function fetchScore(
  userId: string,
): Promise<Result<number, FetchError>> {
  // Minh họa: logic được mô phỏng, chưa có I/O mạng thật.
  if (userId === "missing") {
    return err({ kind: "NOT_FOUND" });
  }

  return ok(80);
}

async function loadScoreLabel(
  userId: string,
): Promise<Result<string, FetchError>> {
  const scoreResult = await fetchScore(userId);

  return mapResult(
    scoreResult,
    (score) => "Điểm: " + score,
  );
}
```

Nếu `fetchScore` trả `Err`, `mapResult` chuyển tiếp lỗi. Nếu `Ok`, callback định dạng được gọi.

### Lỗi thường gặp: callback trả về Promise

`mapResult` nhận callback kiểu `A → B`. Nếu `B` là Promise, kết quả của map là **Result chứa Promise**:

```ts
async function getLabelFromServer(
  score: number,
): Promise<string> {
  return "Điểm: " + score;
}

const score: Result<number, string> = ok(80);

const nestedAsync = mapResult(score, getLabelFromServer);
// Result<Promise<string>, string>
// KHÔNG phải Promise<Result<string, string>>
```

Nếu cần `Promise<Result<B, E>>`, có thể dùng hàm riêng:

```ts
async function mapResultAsync<A, B, E>(
  source: Result<A, E>,
  transform: (value: A) => Promise<B>,
): Promise<Result<B, E>> {
  if (source.ok === false) {
    return source;
  }

  return ok(await transform(source.value));
}

const asyncMapped = await mapResultAsync(score, getLabelFromServer);
// Ok("Điểm: 80")
```

Hàm này **không tự bắt ngoại lệ hoặc Promise rejection** từ `transform`. Nếu `transform` thất bại bằng cách throw/reject, Promise ngoài cũng bị từ chối. Đó là **đường lỗi khác** với `Err(E)` của kiểu Result đang trả.

### Không đánh đồng Promise bị từ chối với Err

Cần xác định chính sách:

- Lỗi nghiệp vụ dự kiến: thường có thể chuyển thành `Err(DomainError)`.
- Lỗi hạ tầng có thể dự kiến: tùy kiến trúc, có thể chuyển thành `Err(InfrastructureError)` có cấu trúc.
- Lỗi lập trình bất ngờ: không nên im lặng chuyển thành “không tìm thấy” hoặc giá trị mặc định.
- Hủy tác vụ, timeout và thử lại: cần quy tắc riêng; `Promise` và `Result` không tự thực hiện cơ chế hủy.

Một hàm chuyển ngoại lệ ở **ranh giới có chủ ý**:

```ts
async function fromPromise<A, E>(
  task: () => Promise<A>,
  toError: (cause: unknown) => E,
): Promise<Result<A, E>> {
  try {
    return ok(await task());
  } catch (cause) {
    return err(toError(cause));
  }
}
```

Khi dùng `fromPromise`, người thiết kế phải quyết định **phạm vi bao bắt lỗi**. Hàm trên sẽ chuyển mọi exception/rejection trong `task` theo `toError`; chỉ dùng khi đó thực sự là chính sách của ranh giới. Đừng vô tình gom lỗi lập trình vào cùng một loại lỗi người dùng nhập sai.

## 13. Fail-fast hay tích lũy nhiều lỗi?

`flatMapResult` thường có hành vi **dừng ở lỗi đầu tiên**. Điều này phù hợp khi bước sau phụ thuộc đầu ra của bước trước:

```text
Đọc dữ liệu -> Parse -> Kiểm tra hợp lệ -> Tính tiền
                 |
                 +-- Err: bỏ qua các bước phía sau
```

Nếu parse thất bại, không nên tính tiền từ dữ liệu chưa hợp lệ.

Nhưng khi kiểm tra **nhiều trường độc lập của một biểu mẫu**, người dùng có thể muốn nhìn **tất cả lỗi trong một lần**. Khi ấy, chỉ dùng chuỗi `flatMap` sẽ bỏ qua những kiểm tra phía sau và có thể không phù hợp với trải nghiệm người dùng.

Ví dụ hai bộ kiểm tra độc lập:

```ts
type FieldError = Readonly<{
  field: string;
  message: string;
}>;

function validateName(name: string): Result<string, FieldError> {
  return name.trim() !== ""
    ? ok(name.trim())
    : err({ field: "name", message: "Không được để trống" });
}

function validateAge(raw: string): Result<number, FieldError> {
  const age = Number(raw);

  return Number.isSafeInteger(age) && age >= 18
    ? ok(age)
    : err({ field: "age", message: "Phải từ 18 tuổi" });
}
```

Muốn thu thập **cả hai lỗi**, phải chủ động chạy cả hai phép kiểm tra:

```ts
type Form = Readonly<{ name: string; age: number }>;

function validateForm(
  rawName: string,
  rawAge: string,
): Result<Form, readonly FieldError[]> {
  const name = validateName(rawName);
  const age = validateAge(rawAge);

  const errors: FieldError[] = [];
  if (name.ok === false) errors.push(name.error);
  if (age.ok === false) errors.push(age.error);

  if (errors.length > 0) return err(errors);

  // Cả hai kết quả đã thành công; kiểm tra lại nhánh để
  // TypeScript thu hẹp kiểu mà không cần ép kiểu nguy hiểm.
  if (name.ok === true && age.ok === true) {
    return ok({ name: name.value, age: age.value });
  }

  throw new Error("Trạng thái kiểm tra không nhất quán");
}

const form = validateForm("", "12");
// Err([{ field: "name", ... }, { field: "age", ... }])
```

Đây là **tích lũy lỗi độc lập**, gần với tinh thần của các cấu trúc validation/applicative. Nó khác với `flatMap` fail-fast. Cả hai đều đúng **trong những mục tiêu khác nhau**:

| Bài toán | Cách tiếp cận | Vì sao |
| --- | --- | --- |
| Bước B cần giá trị hợp lệ từ bước A | `flatMapResult` | Không chạy B khi A thất bại |
| Muốn biến đổi kết quả đã hợp lệ | `mapResult` | Không thay nhánh lỗi |
| Muốn chuyển loại lỗi giữa hai tầng | `mapError` | Thể hiện quyết định thay đổi ngôn ngữ lỗi |
| Kiểm tra nhiều trường độc lập và trả toàn bộ lỗi | Bộ gộp validation hoặc kiểm tra riêng rồi thu thập lỗi | Người dùng sửa nhiều lỗi trong một lượt |
| Muốn xử lý lỗi ngay ở biên hiển thị | `match`/`fold` hoặc `switch` | Chuyển Result thành phản hồi cuối cùng |

**Không phải mọi lỗi đều có thể thu thập độc lập.** Nếu kiểm tra B cần dữ liệu đã parse bởi A, chạy B bất chấp A thất bại có thể vô nghĩa hoặc gây lỗi mới.

## 14. Xử lý cuối cùng bằng `match`, không giữ Result mãi mãi

Result hữu ích khi luồng nghiệp vụ cần phân biệt hai nhánh, nhưng ở **ranh giới ứng dụng** ta thường phải tạo phản hồi HTTP, thông báo giao diện hoặc dòng log. Khi đó, xử lý cả hai nhánh một cách rõ ràng:

```ts
function matchResult<A, E, R>(
  result: Result<A, E>,
  onSuccess: (value: A) => R,
  onError: (error: E) => R,
): R {
  return result.ok === true
    ? onSuccess(result.value)
    : onError(result.error);
}
```

Ví dụ:

```ts
type Notice = Readonly<{
  severity: "success" | "error";
  text: string;
}>;

const parsed = parseAmount("-5");

const notice = matchResult(
  parsed,
  (amount): Notice => ({
    severity: "success",
    text: "Số tiền: " + amount,
  }),
  (error): Notice => ({
    severity: "error",
    text: error.kind === "NEGATIVE_AMOUNT"
      ? "Số tiền không thể âm"
      : "Số tiền không hợp lệ",
  }),
);

// { severity: "error", text: "Số tiền không thể âm" }
```

`matchResult` **tiêu thụ Result** để trả một giá trị chung `R`. Điểm đặt nó nên tương ứng nơi ứng dụng **thực sự cần kết quả cuối**. Nếu gọi `matchResult` quá sớm và chuyển mọi lỗi thành một chuỗi, các tầng tiếp theo lại mất khả năng phân loại nguyên nhân.

### Khi `Err` là dữ liệu, không phải điều khiển bằng exception

`Result` không phủ định giá trị của ngoại lệ. Exception vẫn hữu ích cho lỗi bất ngờ hoặc ranh giới API nơi throwing là hợp đồng. Tuy nhiên, lỗi nghiệp vụ được dự kiến như “mã sản phẩm không tồn tại” hay “trường giá tiền không hợp lệ” thường dễ mô tả và kiểm thử bằng `Result` hơn là bằng chuỗi `throw`/`catch` trải rộng.

## 15. Lõi thuần, ranh giới hiệu ứng và thông tin lỗi

Một luồng ứng dụng dễ kiểm soát có thể tách thành:

```mermaid
flowchart TB
  A["Đầu vào từ UI / API"] --> B["Parse + validate -> Result"]
  B --> C{"Ok hay Err?"}
  C -->|"Ok"| D["Biến đổi nghiệp vụ thuần"]
  C -->|"Err"| E["Giữ lỗi có cấu trúc"]
  D --> F["Ok giá trị mới"]
  F --> G["Ranh giới: phản hồi / lưu trữ / hiển thị"]
  E --> G
```

Các bước trong lõi có thể dùng `mapResult`/`flatMapResult` để hợp thành. Tại ranh giới, hệ thống:

- Chọn mã lỗi phù hợp (ví dụ mã HTTP hoặc loại thông báo).
- Ghi nhận lỗi kỹ thuật một cách có kiểm soát.
- Không để lộ bí mật, nội dung token, chuỗi kết nối hoặc stack trace cho người dùng.
- Quy định thử lại, xử lý bù hoặc thông báo cần thao tác thủ công.

Khi một hàm trả `Result` nhưng vẫn âm thầm ghi log, cập nhật cơ sở dữ liệu hay ném ngoại lệ không được mô tả, **Result không tự khiến hàm thành thuần**. Cần nhìn cả giá trị trả về lẫn tác dụng phụ được phép quan sát.

### Kết nối với Functor và Monad

- `mapResult` là thao tác **Functor**: giữ cấu trúc thành công/lỗi và chỉ biến đổi giá trị bên trong nhánh thành công.
- `flatMapResult` là thao tác kết hợp phép tính có thể thất bại, liên hệ với **Monad** cho kiểu `Result<_, E>` khi giữ kiểu lỗi `E` cố định.
- Các quy luật đại số hữu ích vì cho phép diễn đạt **tính tương đương của pipeline thuần**, không vì dùng tên trừu tượng sẽ tự giảm mọi lỗi logic.

Không cần xây hệ thống typeclass phức tạp để hưởng lợi: vài hàm `Result` có kiểu rõ ràng đã giúp xử lý lỗi tốt hơn rất nhiều trong các chương trình nhỏ.

## 16. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Biến lỗi parse thành `0` hoặc chuỗi rỗng | Không phân biệt được dữ liệu hợp lệ và lỗi | Trả `Err` có cấu trúc |
| Dùng `mapResult` với callback trả về `Result` | Có `Result<Result<B,E>,E>` lồng nhau | Dùng `flatMapResult` nếu muốn làm phẳng |
| Thay `Err` bằng `Ok(default)` ở mọi tầng | Che giấu sự cố và làm kết quả có vẻ hợp lệ | Chỉ `recover` ở nơi có chính sách fallback rõ |
| Chuyển mọi lỗi thành `"Có lỗi"` quá sớm | Mất loại lỗi, mã và ngữ cảnh | Giữ lỗi có cấu trúc cho đến ranh giới phù hợp |
| Dùng `try/catch` rộng rồi coi mọi lỗi là nhập sai | Che cả lỗi lập trình và lỗi hạ tầng | Chỉ chuyển lỗi theo chính sách của từng boundary |
| Dùng `result.value` như điều kiện thành công | `0`, `false` và `""` bị hiểu nhầm | Kiểm tra `result.ok` |
| Nghĩ `mapResult` tự bắt exception callback | Exception vẫn có thể thoát ra | Dùng callback thuần; quy định rõ lỗi có thể throw |
| Nghĩ `Promise<Result>` không thể bị reject | Có thể tồn tại thêm đường từ chối Promise | Mô hình hóa và xử lý riêng theo hợp đồng |
| Dùng fail-fast cho kiểm tra độc lập cần nhiều lỗi | Người dùng phải sửa từng lỗi qua nhiều lượt | Dùng validation tích lũy lỗi |
| Áp dụng loại `Error` tùy ý vào mọi ranh giới | Khó phân loại, dễ lộ dữ liệu nhạy cảm | Dùng union có nhãn và thông điệp công khai tách biệt |

## 17. Kiểm thử bảo toàn lỗi và định luật map

Bên cạnh kiểm thử nghiệp vụ, `mapResult` có một số thuộc tính có thể kiểm tra được:

1. **Không gọi callback khi Err:** lỗi đi qua nguyên vẹn.
2. **Map thành công:** với `Ok(a)`, kết quả là `Ok(f(a))`.
3. **Identity:** `mapResult(r, x => x)` tương đương `r`.
4. **Composition:** hai phép map thuần liên tiếp tương đương map với hàm hợp thành.
5. **Kiểu lỗi vẫn giữ:** `Result<A,E>` trở thành `Result<B,E>`, không âm thầm thành `Result<B,string>`.

Ví dụ một phép kiểm thử ngắn:

```ts
function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

const failure: Result<number, string> = err("BAD_INPUT");
let invoked = false;

const mapped = mapResult(failure, (value) => {
  invoked = true;
  return value * 2;
});

assert(!invoked, "Không được gọi callback khi Err");
assert(
  mapped.ok === false && mapped.error === "BAD_INPUT",
  "Phải giữ lỗi gốc",
);

const f = (x: number): number => x + 1;
const g = (x: number): string => String(x * 2);

const original: Result<number, string> = ok(10);
const sequential = mapResult(mapResult(original, f), g);
const combined = mapResult(original, (x) => g(f(x)));

assert(
  JSON.stringify(sequential) === JSON.stringify(combined),
  "Vi phạm định luật composition trong ví dụ",
);
```

`JSON.stringify` ở đây chỉ là cách so sánh đơn giản cho những cấu trúc nhỏ, không có giá trị đặc biệt hoặc tham chiếu vòng. Nó không phù hợp để kết luận hai giá trị bất kỳ trong JavaScript tương đương. Với dự án lớn, nên dùng công cụ kiểm thử thích hợp và *property-based testing* trên miền đầu vào đã định nghĩa.

Một bộ kiểm thử tốt nên có các trường hợp: đầu vào rỗng, `0`, âm, số lớn, chuỗi không hợp lệ, `Err` với nhiều mã, callback khác kiểu kết quả, lỗi bất đồng bộ và thông điệp công khai.

## 18. Bài tập thực hành

### Bài 1 — Nhận diện nhánh được biến đổi

Cho:

```ts
const input: Result<number, string> = err("MISSING");
const output = mapResult(input, (n) => n + 1);
```

`output` là gì? Callback có chạy không?

**Gợi ý đáp án:** `Err("MISSING")`, callback không chạy. Kiểu thành công của kết quả vẫn là `number` nhưng không có giá trị thành công được tạo.

### Bài 2 — Không làm mất lỗi parse

Viết hàm nhận chuỗi số nguyên không âm, trả `Result<number, string>`. Sau đó dùng `mapResult` để đổi số thành thông điệp `"Số lượng: n"`. Đầu vào không hợp lệ phải giữ lỗi.

**Đáp án tham khảo:**

```ts
function parseCount(raw: string): Result<number, string> {
  const trimmed = raw.trim();

  if (!/^\d+$/.test(trimmed)) {
    return err("Số lượng không hợp lệ");
  }

  const n = Number(trimmed);

  return Number.isSafeInteger(n)
    ? ok(n)
    : err("Số lượng vượt giới hạn");
}

function countLabel(raw: string): Result<string, string> {
  return mapResult(
    parseCount(raw),
    (n) => "Số lượng: " + n,
  );
}

console.log(countLabel("5"));   // Ok("Số lượng: 5")
console.log(countLabel("-2"));  // Err("Số lượng không hợp lệ")
```

### Bài 3 — Map hay flatMap?

`findDiscount` nhận mã sản phẩm và trả `Result<number, LookupError>`. Nếu đã có `Result<string, LookupError>` chứa mã sản phẩm, nên dùng `mapResult` hay `flatMapResult` để lấy mức giảm?

**Gợi ý đáp án:** `flatMapResult`. Callback đã trả `Result<number, LookupError>`, nên dùng `map` sẽ tạo cấu trúc lồng không cần thiết.

### Bài 4 — Biến đổi lỗi khác biến đổi thành công

Cho `Result<User, StorageError>`. Muốn biến `User` thành chuỗi hiển thị nhưng vẫn giữ `StorageError` thì dùng hàm nào? Muốn đổi `StorageError` thành `ServiceError` thì dùng hàm nào?

**Gợi ý đáp án:** Dùng `mapResult(result, displayUser)` cho nhánh thành công, `mapError(result, toServiceError)` cho nhánh lỗi. Hai hàm có trách nhiệm khác nhau.

### Bài 5 — Falsy có phải lỗi?

Nếu có `Ok(0)`, `Ok(false)` và `Ok("")`, tại sao không được kiểm tra `if (result.value)` để biết thành công?

**Gợi ý đáp án:** Ba giá trị đều falsy nhưng hợp lệ. Kiểm tra nhánh bằng `result.ok === true`, không dựa vào truthiness của giá trị thành công.

### Bài 6 — Promise và kiểu lồng

Cho `result: Result<number, E>` và `async function fetchText(n: number): Promise<string>`. `mapResult(result, fetchText)` trả kiểu gì, và làm cách nào để nhận `Promise<Result<string,E>>`?

**Gợi ý đáp án:** Trả `Result<Promise<string>, E>`. Có thể dùng `mapResultAsync` (hoặc kết hợp `await` và Result) để nhận `Promise<Result<string,E>>`. Đồng thời phải quy định xử lý rejection của Promise.

### Bài 7 — Fail-fast và tích lũy lỗi

Biểu mẫu gồm ba trường độc lập: họ tên, email, tuổi. Người dùng muốn nhận tất cả lỗi cùng lúc. Có nên ghép ba bộ kiểm tra bằng `flatMapResult` fail-fast không?

**Gợi ý đáp án:** Không, nếu mục tiêu là thu thập lỗi độc lập. Hãy chạy cả ba kiểm tra và gộp danh sách lỗi, hoặc dùng validation/applicative phù hợp. Khi bước B thực sự phụ thuộc A đã hợp lệ, `flatMap` fail-fast vẫn phù hợp.

### Bài 8 — Giữ nguồn gốc lỗi

Một phép đọc dữ liệu thất bại với `StorageError`, nhưng API cần trả `ServiceError`. Đưa ra cách chuyển mà vẫn có thể truy vết nguyên nhân gốc.

**Gợi ý đáp án:** Dùng `mapError` tạo `ServiceError` có trường `cause: StorageError`; khi trả phản hồi ra ngoài, ánh xạ sang thông điệp công khai đã lọc thông tin nhạy cảm.

## 19. Ghi nhớ

**Biến đổi kết quả thành công mà không làm mất lỗi** nghĩa là **callback chỉ chạy trên `Ok`; `Err` đi qua nguyên vẹn cho đến khi một bước xử lý lỗi có chủ ý xuất hiện**. `Result<T,E>` làm hai nhánh rõ ràng trong hệ kiểu; `mapResult` biến đổi `T` nhưng giữ `E`; `mapError` đổi ngôn ngữ lỗi; `flatMapResult` kết hợp các bước có thể thất bại; `matchResult` xử lý kết quả ở ranh giới.

Phần quan trọng không nằm ở việc ghi nhớ tên Functor hay Monad, mà ở khả năng **bảo toàn ý nghĩa thất bại** khi thiết kế pipeline: không đổi lỗi thành `0` hoặc `null` tùy tiện, không mất ngữ cảnh cần thiết, không đánh đồng dữ liệu thiếu với lỗi, và không giả định tác dụng phụ hoặc Promise rejection đã được Result xử lý tự động. Hãy giữ lõi tính toán thuần, dùng kiểu lỗi rõ ràng, rồi xử lý hoặc hiển thị lỗi tại đúng nơi có trách nhiệm.
