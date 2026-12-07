# Mô hình Result hoặc Either để trả về thành công hay thất bại

## Mục tiêu học tập

Trong lập trình hàm, một phép tính có thể **trả về giá trị hợp lệ** hoặc **thất bại theo một lý do đã dự kiến**. Ví dụ: chuỗi nhập không phải số nguyên, mã giảm giá hết hạn hoặc đơn hàng vượt giới hạn. Nếu chỉ dùng giá trị `null`, người gọi khó biết vì sao phép tính không thành công; nếu ném ngoại lệ cho mọi tình huống, đường thất bại bị tách khỏi kiểu trả về và dễ bị bỏ sót.

**`Result` hoặc `Either`** mô hình hóa hai khả năng này bằng **kiểu tổng có phân biệt nhánh** (*discriminated union / sum type*). Nhờ vậy, đường thành công và đường lỗi trở thành **giá trị tường minh**, có thể được biến đổi bằng hàm thuần và hợp thành theo các quy luật.

Sau bài này, người học có thể:

- Giải thích khi nào nên dùng `Result`/`Either` thay cho `Option`, `null` hoặc ngoại lệ.
- Định nghĩa và đọc đúng kiểu `Result<A, E>` với nhánh thành công `Ok<A>` và nhánh lỗi `Err<E>`.
- Viết `map`, `flatMap`, `mapError` và `match`; xác định nhánh nào được biến đổi.
- Dùng **kiểu lỗi có cấu trúc** để trả thông tin thất bại, nối nhiều bước kiểm tra và xử lý đầy đủ các nhánh.
- Phân biệt chuỗi phép tính **dừng ở lỗi đầu tiên** với phép **tích lũy nhiều lỗi độc lập**.
- Kết hợp kết quả thuần với I/O bất đồng bộ, xác định rõ ranh giới ngoại lệ, tác dụng phụ và đánh đổi thiết kế.

## 1. Vì sao cần mô hình hóa thất bại bằng dữ liệu?

Xét một chức năng nhận số lượng sản phẩm từ biểu mẫu. Chuỗi nhập có thể rỗng, chứa chữ, nằm ngoài phạm vi cho phép hoặc hợp lệ.

Một cách viết không nêu nguyên nhân:

```ts
function parseQuantityOrNull(raw: string): number | null {
  const n = Number(raw);
  return Number.isInteger(n) && n >= 1 ? n : null;
}

parseQuantityOrNull("3");   // 3
parseQuantityOrNull("abc"); // null
parseQuantityOrNull("");    // null
```

Mã ngắn, nhưng `null` chỉ nói “không có số hợp lệ”; nó không giúp giao diện chỉ ra lỗi **bỏ trống** khác lỗi **không phải số nguyên**. Ngoài ra, `Number("")` trả `0`, nên người viết phải hiểu chi tiết chuyển kiểu để xử lý đúng yêu cầu.

Một cách khác là ném ngoại lệ:

```ts
function parseQuantityOrThrow(raw: string): number {
  const n = Number(raw);
  if (!Number.isInteger(n) || n < 1) {
    throw new Error("Số lượng không hợp lệ");
  }
  return n;
}
```

Ngoại lệ có thể phù hợp cho lỗi bất thường hoặc giao diện thư viện vốn quy định `throw`. Nhưng chữ ký `string → number` **không thể hiện** rằng chuỗi sai là một kết quả được dự kiến; bên gọi cần nhớ tự đặt `try/catch`.

Với `Result`, hợp đồng ghi rõ:

```text
parseQuantity : string → Result<number, InputError>
```

Điều này nói: phép tính hoặc trả số lượng hợp lệ, hoặc trả **một giá trị lỗi thuộc kiểu `InputError`**. Người gọi có thể xử lý cả hai bằng pattern matching, `map` hoặc `flatMap` mà không cần dựa vào luồng ngoại lệ để biểu đạt lỗi nghiệp vụ thông thường.

### 1.1. Ba trường hợp cần phân biệt

| Tình huống | Cách biểu diễn thường phù hợp | Lý do |
| --- | --- | --- |
| Trường biệt danh là tùy chọn, vắng mặt vẫn hợp lệ | `Option<string>` hoặc `string \| undefined` | Thiếu dữ liệu là một trạng thái bình thường, không nhất thiết là lỗi |
| Số lượng bắt buộc phải là số nguyên dương; đầu vào sai | `Result<number, InputError>` | Cần nêu rõ lý do thất bại để sửa dữ liệu |
| Mất kết nối mạng, lỗi bộ nhớ, lỗi lập trình không lường trước | Ngoại lệ hoặc `Result` tại ranh giới xử lý được | Cần quyết định lỗi nào có thể phục hồi và nơi chuyển đổi sang giá trị lỗi |

**Không phải mọi giá trị thiếu đều là lỗi.** Hãy quyết định điều gì được nghiệp vụ xem là thất bại trước khi chọn kiểu biểu diễn.

## 2. Result là một kiểu tổng gồm hai nhánh loại trừ nhau

Ở mức ý tưởng:

```text
Result<A, E> = Ok(A) | Err(E)
```

Trong đó:

- `A` là kiểu của **giá trị thành công**.
- `E` là kiểu của **giá trị lỗi**.
- `Ok(value)` và `Err(error)` là hai biến thể khác nhau; một kết quả cụ thể thuộc **một** nhánh.
- Khi đã biết nhánh, chương trình có thể dùng giá trị tương ứng mà không cần giả định các thuộc tính không tồn tại.

Trong TypeScript, sử dụng discriminated union:

```ts
type Result<A, E> =
  | Readonly<{ tag: "ok"; value: A }>
  | Readonly<{ tag: "err"; error: E }>;

const ok = <A, E = never>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "err", error });

const accepted: Result<number, string> = ok(3);
const rejected: Result<number, string> = err("Số lượng sai");
```

`tag` là **bộ phân biệt** (*discriminant*): khi `tag === "ok"`, TypeScript thu hẹp kiểu về nhánh có `value`; khi `tag === "err"`, ta nhận `error`.

```ts
function displayResult(
  result: Result<number, string>,
): string {
  if (result.tag === "ok") {
    return "Số lượng: " + result.value;
  }

  return "Không hợp lệ: " + result.error;
}

displayResult(accepted); // "Số lượng: 3"
displayResult(rejected); // "Không hợp lệ: Số lượng sai"
```

Trong thiết kế này, không thể vừa có `tag: "ok"` vừa truy cập `error` hợp lệ về mặt kiểu. Nhờ đó, việc xử lý lỗi được thể hiện trong cấu trúc chương trình.

**Ranh giới của bảo đảm:** TypeScript kiểm tra kiểu tại thời điểm biên dịch, nhưng dữ liệu nhận từ JSON/API ở runtime vẫn cần kiểm tra. Ép kiểu tùy tiện bằng `as Result<...>` không xác thực dữ liệu; `Readonly` cũng không tự đóng băng object ở runtime.

### 2.1. Either khác Result ở đâu?

Một biểu diễn phổ biến khác là `Either<L, R>`:

```ts
type Either<L, R> =
  | Readonly<{ tag: "left"; left: L }>
  | Readonly<{ tag: "right"; right: R }>;

function toEither<A, E>(result: Result<A, E>): Either<E, A> {
  return result.tag === "ok"
    ? { tag: "right", right: result.value }
    : { tag: "left", left: result.error };
}
```

Theo **quy ước phổ biến** trong nhiều thư viện FP, `Left<E>` biểu diễn lỗi và `Right<A>` biểu diễn thành công. Tuy nhiên, về mặt tổng quát, `Either<L, R>` chỉ là hai khả năng `Left`/`Right`; ý nghĩa lỗi/thành công phụ thuộc hợp đồng thư viện.

| Tên thường thấy | Nhánh trái/lỗi | Nhánh phải/thành công | Cách đọc |
| --- | --- | --- | --- |
| `Result<A, E>` | `Err<E>` | `Ok<A>` | Kết quả của phép tính có thể thất bại |
| `Either<E, A>` | `Left<E>` | `Right<A>` | Một trong hai khả năng; thường quy ước Right là giá trị thành công |

Khác biệt ở **tên gọi, thứ tự tham số kiểu và API thư viện**; cả hai đều có thể mô hình hóa thất bại một cách tường minh. Không nên giả định mọi thư viện dùng cùng thứ tự `<A, E>` hay `<E, A>`: hãy đọc chữ ký thực tế.

## 3. Các thao tác cơ bản: nhận diện đúng nhánh trước khi biến đổi

Định nghĩa `Result` mới chỉ mô tả dữ liệu. Để sử dụng theo phong cách hàm, ta muốn một số phép biến đổi **tổng quát** không phải viết lại phần kiểm tra `tag` cho mỗi quy tắc nghiệp vụ.

### 3.1. map: biến đổi thành công, giữ nguyên lỗi

```text
map : Result<A, E> × (A → B) → Result<B, E>
```

```ts
function mapResult<A, B, E>(
  input: Result<A, E>,
  transform: (value: A) => B,
): Result<B, E> {
  return input.tag === "ok"
    ? ok<B, E>(transform(input.value))
    : input;
}

const double = (n: number): number => n * 2;

mapResult(ok<number, string>(3), double);
// { tag: "ok", value: 6 }

mapResult(err<string, number>("Sai dữ liệu"), double);
// { tag: "err", error: "Sai dữ liệu" }
```

`mapResult` **không gọi callback** trên `Err`. Đường lỗi được giữ nguyên và kiểu lỗi `E` không đổi. Điều này giúp tách phép tính thuần `A → B` khỏi câu hỏi “phép tính trước đã thành công chưa?”.

### 3.2. mapError: biến đổi lỗi, giữ nguyên thành công

Nếu cần chuyển lỗi từ tầng lưu trữ thành lỗi của tầng nghiệp vụ hoặc biến thông tin lỗi thành thông báo, ta có thể dùng `mapError`:

```text
mapError : Result<A, E> × (E → F) → Result<A, F>
```

```ts
function mapErrorResult<A, E, F>(
  input: Result<A, E>,
  transformError: (error: E) => F,
): Result<A, F> {
  return input.tag === "err"
    ? err<F, A>(transformError(input.error))
    : input;
}

const badQuantity: Result<number, string> =
  err("Số lượng không hợp lệ");

const localized = mapErrorResult(
  badQuantity,
  (message) => ({ code: "INVALID_QUANTITY", message }),
);
// Result<number, { code: string; message: string }>
```

`map` đi theo **nhánh thành công**; `mapError` đi theo **nhánh lỗi**. Chúng giải quyết hai yêu cầu khác nhau và có thể được kết hợp khi cần đổi cả hai kiểu.

### 3.3. match/fold: giải quyết cả hai nhánh thành một kết quả

Ở ranh giới hiển thị, ghi log hoặc tạo HTTP response, ta thường cần **tiêu thụ** kết quả và đưa cả hai khả năng về một kiểu đầu ra chung.

```ts
function matchResult<A, E, R>(
  input: Result<A, E>,
  handlers: Readonly<{
    onOk: (value: A) => R;
    onErr: (error: E) => R;
  }>,
): R {
  return input.tag === "ok"
    ? handlers.onOk(input.value)
    : handlers.onErr(input.error);
}

const message = matchResult(accepted, {
  onOk: (quantity) => "Đã chọn " + quantity + " sản phẩm",
  onErr: (error) => "Lỗi: " + error,
});
// "Đã chọn 3 sản phẩm"
```

`matchResult` là một dạng **fold/catamorphism của kiểu tổng hai nhánh**: người gọi cung cấp cách xử lý từng biến thể, hàm trả ra kết quả theo đúng biến thể hiện có. Mẫu này giảm nguy cơ quên nhánh và giúp đưa xử lý hiển thị ra ngoài phần lõi.

## 4. flatMap: nối các phép tính có thể thất bại

`map` phù hợp khi callback trả một giá trị `B` thông thường. Nếu callback **cũng có thể thất bại** và trả `Result<B, E>`, dùng `map` sẽ tạo kết quả lồng nhau:

```text
parse : String → Result<Int, Error>

map(parse, Ok("42"))
  : Result<Result<Int, Error>, Error>
```

Trong đa số pipeline xử lý thất bại theo chuỗi, ta cần `Result<B, E>`. `flatMap`, còn gọi là `bind` hoặc `chain`, diễn đạt đúng ý tưởng:

```text
flatMap : Result<A, E> × (A → Result<B, E>) → Result<B, E>
```

```ts
function flatMapResult<A, B, E>(
  input: Result<A, E>,
  next: (value: A) => Result<B, E>,
): Result<B, E> {
  return input.tag === "ok"
    ? next(input.value)
    : input;
}
```

Quy tắc đơn giản:

- Nếu đầu vào `Ok(a)`, gọi `next(a)` và **trả trực tiếp** `Result<B, E>` do nó sinh ra.
- Nếu đầu vào `Err(e)`, **không gọi** `next` và giữ nguyên `Err(e)`.

`flatMap` có thể được hiểu là `map` với callback tạo ngữ cảnh, sau đó `flatten` một lớp:

```text
flatMapResult(r, f) = flattenResult(mapResult(r, f))
```

Với kiểu lỗi `E` cố định, định nghĩa `flatten` minh họa:

```ts
function flattenResult<A, E>(
  nested: Result<Result<A, E>, E>,
): Result<A, E> {
  return nested.tag === "ok" ? nested.value : nested;
}
```

Không phải mọi cấu trúc lồng nhau đều có thể làm phẳng tùy ý. `Result<Result<A, ValidationError>, NetworkError>` có **hai kiểu lỗi khác nhau**; nếu muốn gộp thành một `Result`, phải xác định cách đưa lỗi về kiểu chung và giữ đúng ngữ nghĩa.

## 5. Bài toán thực tế: xác thực số lượng rồi tính tiền

Ta xây quy tắc đặt hàng nhận chuỗi số lượng, kiểm tra hợp lệ và tính thành tiền theo **số nguyên đồng Việt Nam**. Quy tắc nghiệp vụ:

- Đầu vào không được trống và phải gồm chữ số.
- Số lượng phải là số nguyên dương **từ 1 đến 100**, nằm trong miền số nguyên an toàn.
- Mỗi dòng giỏ hàng được phép tối đa **10 sản phẩm**.
- Đơn giá mẫu là **12.000 đồng**.

### 5.1. Lỗi có kiểu rõ ràng

Một chuỗi chung như `"Sai dữ liệu"` khó dùng cho giao diện đa ngôn ngữ hoặc phân tích log. Ta tạo kiểu lỗi phân biệt theo mã ổn định:

```ts
type InputError =
  | Readonly<{ kind: "Blank" }>
  | Readonly<{ kind: "NotInteger"; raw: string }>
  | Readonly<{
      kind: "OutOfRange";
      min: number;
      max: number;
      actual: number;
    }>
  | Readonly<{ kind: "CartLimit"; max: number }>;
```

Các nhánh cho biết lỗi **thuộc loại nào** và chứa thông tin cần thiết. Chúng tách biệt với thông điệp hiển thị, vì thông điệp có thể phụ thuộc ngôn ngữ người dùng.

### 5.2. Phân tích chuỗi bằng hàm thuần

```ts
function parseQuantity(raw: string): Result<number, InputError> {
  const text = raw.trim();

  if (text === "") {
    return err<InputError>({ kind: "Blank" });
  }

  if (!/^[0-9]+$/.test(text)) {
    return err<InputError>({ kind: "NotInteger", raw });
  }

  const quantity = Number(text);
  if (
    !Number.isSafeInteger(quantity) ||
    quantity < 1 ||
    quantity > 100
  ) {
    return err<InputError>({
      kind: "OutOfRange",
      min: 1,
      max: 100,
      actual: quantity,
    });
  }

  return ok<number, InputError>(quantity);
}

parseQuantity("3");   // Ok(3)
parseQuantity("  ");  // Err({ kind: "Blank" })
parseQuantity("abc"); // Err({ kind: "NotInteger", raw: "abc" })
parseQuantity("101"); // Err({ kind: "OutOfRange", ... })
```

Đầu vào và quy tắc xác thực được truyền tường minh; không cần đọc cơ sở dữ liệu, thời gian hay biến toàn cục. Với cùng chuỗi đầu vào, hàm cho kết quả như nhau. Đây là một **pure function** dễ kiểm thử.

### 5.3. Nối bước kiểm tra và bước tính thành tiền

```ts
function ensureCartLimit(
  quantity: number,
): Result<number, InputError> {
  return quantity <= 10
    ? ok<number, InputError>(quantity)
    : err<InputError>({ kind: "CartLimit", max: 10 });
}

const unitPriceVnd = 12_000;

const totalPrice = (quantity: number): number =>
  quantity * unitPriceVnd;

function quoteLine(
  input: string,
): Result<number, InputError> {
  const checked = flatMapResult(
    parseQuantity(input),
    ensureCartLimit,
  );

  return mapResult(checked, totalPrice);
}

quoteLine("3");   // Ok(36000)
quoteLine("11");  // Err({ kind: "CartLimit", max: 10 })
quoteLine("abc"); // Err({ kind: "NotInteger", raw: "abc" })
```

Chọn phép biến đổi dựa vào **chữ ký callback**:

| Bước | Kiểu hàm | Phép nối | Lý do |
| --- | --- | --- | --- |
| `parseQuantity` | `string → Result<number, InputError>` | Bắt đầu pipeline | Tạo Result đầu tiên |
| `ensureCartLimit` | `number → Result<number, InputError>` | `flatMapResult` | Bước tiếp theo cũng có thể thất bại |
| `totalPrice` | `number → number` | `mapResult` | Biến đổi số đã hợp lệ, không sinh Result mới |

Nếu bước đầu lỗi, `ensureCartLimit` không chạy; nếu bước kiểm tra giới hạn lỗi, `totalPrice` không chạy. Không cần biến kết quả lỗi thành một số giả như `0` để đi tiếp.

### 5.4. Chỉ định nghĩa thông báo ở ranh giới giao diện

```ts
function formatInputError(error: InputError): string {
  switch (error.kind) {
    case "Blank":
      return "Vui lòng nhập số lượng";
    case "NotInteger":
      return "Số lượng phải là chuỗi chữ số";
    case "OutOfRange":
      return "Số lượng phải nằm trong khoảng " +
        error.min + ".." + error.max;
    case "CartLimit":
      return "Mỗi dòng chỉ được tối đa " + error.max +
        " sản phẩm";
    default: {
      const impossible: never = error;
      return impossible;
    }
  }
}

function displayQuote(raw: string): string {
  return matchResult(quoteLine(raw), {
    onOk: (total) => "Thành tiền: " + total + " đ",
    onErr: formatInputError,
  });
}

displayQuote("3");  // "Thành tiền: 36000 đ"
displayQuote("11"); // "Mỗi dòng chỉ được tối đa 10 sản phẩm"
```

Biến `impossible: never` giúp TypeScript cảnh báo trong những trường hợp kiểm tra kiểu đầy đủ khi thêm một biến thể lỗi mới nhưng quên xử lý nó. Mẫu này chỉ hữu ích khi dữ liệu tại runtime thực sự tuân thủ kiểu đã khai báo.

Quy tắc tính tiền trong ví dụ dùng miền dữ liệu nhỏ để không vượt quá số nguyên an toàn. Trong hệ thống thanh toán thực tế, cần thêm quy định tiền tệ, chính sách làm tròn, kiểm soát tràn và phép cộng chính xác.

## 6. So sánh Result, Option và ngoại lệ

### 6.1. Option: vắng mặt chưa chắc là thất bại

`Option<A>` có hai nhánh `Some<A>` và `None`, nhưng `None` thường **không chứa nguyên nhân**. Nó phù hợp khi vắng mặt là điều được phép, chẳng hạn người dùng không nhập tên đệm hoặc bộ nhớ đệm chưa có dữ liệu.

```ts
type Option<A> =
  | Readonly<{ tag: "some"; value: A }>
  | Readonly<{ tag: "none" }>;

const none: Option<never> = { tag: "none" };
```

Nếu thiếu giá trị được xem là **lỗi nghiệp vụ**, có thể chuyển sang Result tại ranh giới có ý nghĩa:

```ts
function requireValue<A, E>(
  option: Option<A>,
  onMissing: () => E,
): Result<A, E> {
  return option.tag === "some"
    ? ok<A, E>(option.value)
    : err<E, A>(onMissing());
}

const optionalNickname: Option<string> = none;

const requiredNickname = requireValue(
  optionalNickname,
  () => ({ kind: "NicknameRequired" as const }),
);
// Err({ kind: "NicknameRequired" })
```

Sự chuyển đổi này là **quyết định nghiệp vụ**; không nên mặc định `None` luôn đồng nghĩa với lỗi.

### 6.2. Ngoại lệ: sự khác biệt về cách biểu diễn và truyền lỗi

Một ngoại lệ đi qua cơ chế `throw`/`try...catch` của ngôn ngữ; nó có thể bỏ qua nhiều khung lời gọi cho đến khi được bắt. Một `Err(e)` là **giá trị bình thường** do hàm trả về, nên người gọi phải quyết định sẽ kiểm tra, biến đổi, bỏ qua hay truyền tiếp giá trị đó.

| Tiêu chí | `Result<A,E>` | Ngoại lệ |
| --- | --- | --- |
| Lỗi dự kiến xuất hiện trong kiểu trả về | Có, qua `E` | Không đầy đủ với chữ ký `A` thông thường trong TypeScript |
| Cách lan truyền | Trả `Err`, có thể dùng `flatMap` | `throw` đến nơi `catch` thích hợp |
| Dùng trong tính toán thuần | Dễ mô hình hóa như dữ liệu | Ném ngoại lệ là một hiệu ứng cần xét theo ngữ nghĩa thực thi |
| Khi gặp lỗi không phục hồi được | Có thể biểu diễn, nhưng không luôn hợp lý | Thường phù hợp để báo lỗi bất thường và dừng đường chạy hiện tại |
| Kiểm soát người dùng cuối | Dễ ánh xạ mã lỗi thành thông báo cụ thể | Cần bắt ở ranh giới và tránh lộ thông tin nội bộ |

**Không có quy tắc tuyệt đối “không bao giờ throw”.** Một thư viện có thể quy định ngoại lệ cho vi phạm tiền điều kiện, lỗi hệ thống hoặc lỗi lập trình; `Result` thường phát huy giá trị nhất với **thất bại được dự kiến và có thể xử lý**.

## 7. Chuyển ngoại lệ sang Result tại ranh giới rõ ràng

Đọc JSON là ví dụ điển hình: `JSON.parse` có thể ném `SyntaxError`. Nếu giao diện nghiệp vụ muốn xử lý JSON sai như một kết quả thông thường, ta bắt ngoại lệ **tại ranh giới chuyển đổi**:

```ts
type ParseError = Readonly<{ kind: "InvalidJson" }>;

function parseJson(
  text: string,
): Result<unknown, ParseError> {
  try {
    return ok<unknown, ParseError>(JSON.parse(text));
  } catch {
    return err<ParseError>({ kind: "InvalidJson" });
  }
}
```

`Result<unknown, ParseError>` cố ý sử dụng `unknown`: JSON hợp cú pháp **không đảm bảo có cấu trúc dữ liệu đúng nghiệp vụ**. Cần kiểm tra cấu trúc trước khi dùng thuộc tính hoặc chuyển thành kiểu mạnh hơn.

Ví dụ kiểm tra hồ sơ:

```ts
type Profile = Readonly<{ id: string; name: string }>;

type ProfileError =
  | ParseError
  | Readonly<{ kind: "InvalidProfile" }>;

function validateProfile(
  raw: unknown,
): Result<Profile, ProfileError> {
  if (
    typeof raw !== "object" ||
    raw === null ||
    Array.isArray(raw)
  ) {
    return err<ProfileError>({ kind: "InvalidProfile" });
  }

  const record = raw as Record<string, unknown>;
  if (
    typeof record.id !== "string" ||
    typeof record.name !== "string"
  ) {
    return err<ProfileError>({ kind: "InvalidProfile" });
  }

  return ok<Profile, ProfileError>({
    id: record.id,
    name: record.name,
  });
}

function decodeProfile(
  text: string,
): Result<Profile, ProfileError> {
  const parsed = mapErrorResult(
    parseJson(text),
    (error): ProfileError => error,
  );

  return flatMapResult(parsed, validateProfile);
}
```

Pipeline này đi qua hai bước: **phân tích cú pháp** và **xác thực cấu trúc**. Cả hai cùng trả lỗi thuộc `ProfileError`, do đó có thể nối bằng `flatMap`. Việc dùng `mapErrorResult` làm rõ cách **nâng lỗi** từ một loại hẹp sang loại lỗi chung.

## 8. Result với tác vụ bất đồng bộ: hai lớp ý nghĩa

Một lời gọi mạng có thể cho kết quả **sau này** và có thể **thất bại**. Hai chiều này khác nhau:

- `Promise` thể hiện cách nhận kết quả bất đồng bộ và xử lý bất thường của tác vụ.
- `Result` thể hiện nhánh thành công/thất bại được mô hình hóa thành dữ liệu.

Có thể kết hợp:

```text
Promise<Result<Profile, LoadError>>
```

Đọc: “Một tác vụ bất đồng bộ sẽ trả về **Result** khi hoàn tất”. Đây là hai ngữ cảnh khác nhau, không nên tự gộp chúng bằng `flattenResult`.

### 8.1. Ví dụ chuyển lỗi I/O có dự kiến thành giá trị

```ts
type LoadError =
  | Readonly<{ kind: "Network" }>
  | Readonly<{ kind: "HttpStatus"; status: number }>
  | Readonly<{ kind: "InvalidJson" }>
  | Readonly<{ kind: "InvalidPayload" }>;

async function loadProfile(
  id: string,
): Promise<Result<Profile, LoadError>> {
  let response: Response;

  try {
    response = await fetch(
      "/api/profiles/" + encodeURIComponent(id),
    );
  } catch {
    return err<LoadError>({ kind: "Network" });
  }

  if (!response.ok) {
    return err<LoadError>({
      kind: "HttpStatus",
      status: response.status,
    });
  }

  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    return err<LoadError>({ kind: "InvalidJson" });
  }

  if (
    typeof payload !== "object" ||
    payload === null ||
    Array.isArray(payload)
  ) {
    return err<LoadError>({ kind: "InvalidPayload" });
  }

  const record = payload as Record<string, unknown>;
  if (
    typeof record.id !== "string" ||
    typeof record.name !== "string"
  ) {
    return err<LoadError>({ kind: "InvalidPayload" });
  }

  return ok<Profile, LoadError>({
    id: record.id,
    name: record.name,
  });
}

async function loadDisplayName(
  id: string,
): Promise<Result<string, LoadError>> {
  const loaded = await loadProfile(id);
  return mapResult(loaded, (profile) => profile.name.trim());
}
```

Ở đây, hàm xử lý phản hồi mạng chuyển những dạng thất bại đã xác định thành `Err<LoadError>`. Sau khi `await` trả `Result<Profile, LoadError>`, phép `mapResult` chỉ xử lý giá trị thành công, không cần tự viết lại mọi nhánh HTTP/JSON.

**Giới hạn:** Mã minh họa này không cố dự đoán mọi vấn đề môi trường. Những ngoại lệ không nằm trong các vùng `try/catch` có thể tiếp tục làm Promise bị từ chối. Một hệ thống thực tế cần lựa chọn rõ lỗi nào là lỗi dự kiến, chính sách hủy tác vụ, timeout, retry và mức chi tiết lỗi an toàn để công khai.

### 8.2. Result không tự làm I/O trở thành thuần hoặc lazy

Lời gọi `fetch` vẫn là tác dụng phụ đối với thế giới bên ngoài. Việc hàm trả `Result` chỉ thay đổi **cách biểu diễn kết quả**, không loại bỏ hiệu ứng.

Tương tự, `async function loadProfile(...)` bắt đầu chạy khi được gọi; `await` không phải nút kích hoạt công việc đã khởi tạo. Nếu cần **trì hoãn việc bắt đầu**, có thể bọc bằng:

```ts
type TaskResult<A, E> = () => Promise<Result<A, E>>;

const delayedLoad: TaskResult<Profile, LoadError> =
  () => loadProfile("c-01");

// Việc tải dữ liệu bắt đầu khi gọi delayedLoad().
```

Tách phần **tính toán thuần** khỏi phần **điều phối I/O** là một cách tổ chức thường dùng trong FP; `Result` có thể được dùng ở cả hai nơi, nhưng ý nghĩa tác dụng phụ vẫn phải được mô tả riêng.

## 9. Dừng ở lỗi đầu tiên hay tích lũy mọi lỗi?

`flatMapResult` ở các mục trên có cơ chế **short-circuit**: gặp `Err` sẽ không chạy bước tiếp theo. Điều này đúng khi bước sau **phụ thuộc kết quả** của bước trước.

Ví dụ, không thể kiểm tra một số là số nguyên dương nếu bước trước chưa phân tích được chuỗi thành số.

Nhưng trong biểu mẫu đăng ký, việc kiểm tra **email** và **tuổi** có thể độc lập. Người dùng thường muốn nhận cả hai lỗi trong một lần.

### 9.1. Hai mục tiêu khác nhau

| Mục tiêu | Phương pháp phù hợp | Kết quả khi có hai lỗi |
| --- | --- | --- |
| Các phép tính nối tiếp, bước sau cần giá trị bước trước | `Result` với `flatMap` | Dừng ở lỗi đầu tiên gặp trong chuỗi |
| Kiểm tra nhiều trường độc lập | Kiểu `Validation` với Applicative và phép gộp lỗi | Có thể tích lũy nhiều lỗi |
| Cần ghi nhận cả lỗi lẫn cảnh báo | Thiết kế ngữ cảnh có thể giữ nhiều thông tin | Phụ thuộc hợp đồng lỗi/cảnh báo cụ thể |

Ví dụ dạng dữ liệu:

```text
validateEmail("abc")  = Invalid(["Email sai"])
validateAge(15)       = Invalid(["Tuổi chưa đủ"])

combineValidation(...) =
  Invalid(["Email sai", "Tuổi chưa đủ"])
```

Khả năng **tích lũy lỗi** thường gắn với phép `ap` của Validation và một phép kết hợp lỗi có tính kết hợp, như nối danh sách. `Result`/`Either` với `flatMap` dừng sớm vẫn hoàn toàn hợp luật Monad, nhưng không tự tích lũy tất cả lỗi.

**Không nên dùng `flatMap` để diễn tả hai kiểm tra độc lập nếu yêu cầu nghiệp vụ là báo tất cả lỗi.** Ngược lại, không nên chạy kiểm tra bước sau khi dữ liệu đầu vào chưa đủ để kiểm tra đúng.

## 10. Các quy luật đại số làm cho pipeline đáng tin cậy

`Result<A,E>` với `E` cố định có thể tạo một **Functor** qua `map` và một **Monad** qua `ok` (đưa giá trị vào ngữ cảnh) và `flatMap`. Quy luật cho phép suy luận về cách ghép các phép biến đổi.

### 10.1. Luật Functor

```text
Identity:
map(id, r) ≈ r

Composition:
map(g, map(f, r)) ≈ map(x => g(f(x)), r)
```

Với `Ok(a)`, `map` áp dụng các hàm lên `a`; với `Err(e)`, cả hai vế đều giữ `Err(e)`. Quy luật giải thích vì sao ta có thể ghép các phép biến đổi thuần mà không phá cấu trúc thành công/lỗi.

### 10.2. Ba luật Monad

Gọi `pure(a) = Ok(a)`, `r : Result<A,E>`, `f : A → Result<B,E>`, `g : B → Result<C,E>`:

```text
Left identity:
flatMap(pure(a), f) ≈ f(a)

Right identity:
flatMap(r, pure) ≈ r

Associativity:
flatMap(flatMap(r, f), g)
≈ flatMap(r, x => flatMap(f(x), g))
```

Ba luật mô tả:

- **Đồng nhất trái:** bọc giá trị rồi chuyển đến `f` giống gọi `f` trực tiếp.
- **Đồng nhất phải:** nối thêm một bước chỉ bọc lại không thay đổi kết quả.
- **Tính kết hợp:** đổi cách nhóm hai bước phụ thuộc không làm đổi ý nghĩa.

**Luật kết hợp không cho phép đổi thứ tự hai bước.** Nếu `g` phụ thuộc kết quả của `f`, đổi chỗ còn có thể sai cả kiểu lẫn nghiệp vụ.

### 10.3. Tại sao cần nói rõ tác dụng phụ?

Các phương trình trên được hiểu theo ngữ nghĩa của **hàm thuần** và việc tương đương cấu trúc/giá trị. Nếu callback JavaScript ghi log, cập nhật biến ngoài hoặc ném ngoại lệ, cách nhóm và thời điểm gọi có thể ảnh hưởng đến hành vi quan sát được. Việc trả `Result` không tự khiến callback trở thành thuần.

Một kiểm tra luật theo dữ liệu mẫu có thể tìm phản ví dụ, nhưng không thay thế chứng minh trên mọi giá trị hợp lệ. Với `Result`, có thể lập luận riêng hai trường hợp `Ok` và `Err` để chứng minh các luật của hiện thực đơn giản nêu trên.

## 11. Đánh đổi khi thiết kế lỗi có kiểu

Khi sử dụng Result/Either rộng rãi, cần cân nhắc một số điều kiện thực tế.

### 11.1. Chọn phạm vi kiểu lỗi `E`

Nếu `E` quá chung, chẳng hạn `string` cho mọi loại lỗi, người gọi khó phân biệt **loại lỗi** và logic phải so khớp thông điệp. Nếu `E` quá chi tiết và bị lộ xuyên mọi lớp hệ thống, thay đổi implementation có thể phá hợp đồng API.

Thiết kế thường hữu ích:

- **Tầng đầu vào:** lỗi định dạng, giá trị ngoài miền, thiếu trường.
- **Tầng nghiệp vụ:** quy tắc không thỏa, trạng thái không cho phép thao tác.
- **Tầng hạ tầng:** kết nối, timeout, truy vấn, phản hồi không hợp lệ.
- **Ranh giới công khai:** chuyển các lỗi trên thành thông điệp hoặc mã lỗi ổn định, giới hạn thông tin cần lộ.

`mapError` là công cụ để chuyển lỗi giữa các tầng mà vẫn giữ đường thành công. Khi dùng nhiều loại lỗi trong `flatMap`, hãy xác định kiểu lỗi chung, chẳng hạn union có tag, và chuyển đổi rõ ràng thay vì dùng ép kiểu làm mất thông tin.

### 11.2. Khi nào Result làm mã phức tạp hơn?

Không phải phép tính nào cũng cần `Result`. Hàm `double(n)` với đầu vào số hợp lệ, không có tình huống thất bại nghiệp vụ, thường chỉ cần trả `number`. Nếu mọi phép tính đều bọc thành `Result` và lập tức tháo ra, mã có thể dài, khó đọc và tạo thêm cấp trừu tượng không cần thiết.

Cần cân bằng **độ tường minh của lỗi** với **độ đơn giản của API**:

| Tình huống | Gợi ý |
| --- | --- |
| Hàm toán học thuần, đầu vào đã hợp lệ | Trả trực tiếp `A` |
| Tìm khóa tùy chọn trong cấu hình | `Option<A>` hoặc kiểu nullable phù hợp |
| Kiểm tra dữ liệu người dùng | `Result<A, ValidationError>` |
| Các bước nghiệp vụ có thể thất bại nối tiếp | `flatMap` trên Result |
| Kiểm tra nhiều trường độc lập cần báo đủ lỗi | Validation/Applicative tích lũy lỗi |
| Gọi mạng, đọc JSON, cơ sở dữ liệu | Chuyển lỗi dự kiến thành Result ở ranh giới, xác định chính sách ngoại lệ |

### 11.3. Hiệu năng, bất biến và khả năng đọc

`Result` thường tạo object bọc `Ok/Err`; các hàm `map`, `flatMap` cũng thêm lớp gọi hàm. Chi phí này cần được cân nhắc với khối lượng công việc thật, nhưng không nên suy đoán đây là nút thắt nếu chưa đo.

Dữ liệu bất biến giúp việc kiểm thử và tái cấu trúc dựa trên luật đơn giản hơn. Tuy nhiên `Readonly` của TypeScript chỉ kiểm tra ở mức kiểu; nếu object con bị thay đổi qua tham chiếu khác, kết quả trước đó có thể bị ảnh hưởng. Hãy bảo vệ ranh giới dữ liệu khi chia sẻ qua nhiều module.

Nếu một pipeline quá nhiều `flatMap` lồng nhau, có thể tách **hàm nghiệp vụ có tên rõ ràng** và dùng helper chuyên dụng của thư viện để giữ độ dễ đọc. Mục tiêu là biểu diễn đường thành công/thất bại chính xác, không phải tối đa hóa số lần dùng combinator.

## 12. Những hiểu nhầm phổ biến

1. **“Err nghĩa là chương trình đã ném ngoại lệ.”** Sai. `Err` là một **giá trị**; exception là cơ chế điều khiển riêng.
2. **“Result chỉ là số hoặc null viết dài hơn.”** Sai. `E` có thể mang mã lỗi và dữ liệu cần xử lý.
3. **“Either luôn có Left là lỗi trong mọi thư viện.”** Không nhất thiết. `Left/Right` mang hai khả năng; cách diễn giải tùy API.
4. **“mapResult tự xử lý lỗi ném từ callback.”** Sai. Callback ném exception vẫn có thể khiến `mapResult` ném, nếu không có cơ chế bắt tường minh.
5. **“flatMap luôn tích lũy mọi lỗi.”** Sai. `flatMapResult` nêu trên dừng ở lỗi đầu; tích lũy lỗi độc lập cần cấu trúc khác.
6. **“Có Result là hàm đã thuần.”** Sai. Hàm vẫn có thể ghi log, gọi mạng hoặc sửa state bên ngoài.
7. **“Đọc được JSON là đã có đúng Profile.”** Sai. JSON hợp cú pháp còn cần kiểm tra hình dạng và kiểu trường.
8. **“Mọi giá trị null là một thất bại.”** Sai. Thiếu dữ liệu có thể là trạng thái hợp lệ được mô hình bằng `Option`.
9. **“Hai Result có kiểu lỗi khác nhau luôn flatten trực tiếp được.”** Sai. Phải quyết định cách chuyển lỗi và bảo toàn ý nghĩa.
10. **“Sử dụng map/flatMap đảm bảo xử lý lỗi tự động ở mọi tầng.”** Sai. Mỗi ranh giới phải có hợp đồng về lỗi dự kiến, ngoại lệ, retry và thông tin trả ra.

## 13. Bài tập thực hành

**Bài 1 — Nhận diện kiểu.** Viết kiểu của hàm nhận số lượng dưới dạng chuỗi và trả về số nguyên dương hoặc lỗi có lý do. Giải thích tại sao `number | null` không diễn đạt đủ yêu cầu thông báo lỗi.

**Bài 2 — Chọn map hay flatMap.** Cho `r: Result<number, E>`, `format: number → string` và `validate: number → Result<number, E>`. Chọn phép toán để đưa từng hàm vào `r`, đồng thời xác định kiểu kết quả.

**Bài 3 — Phân biệt ba giá trị.** Với `Result<Result<number, string>, string>`, hãy giải thích ý nghĩa có thể có của `Ok(Ok(3))`, `Ok(Err("Sai"))` và `Err("Không tải được")`. Khi nào làm phẳng sẽ mất thông tin mà nghiệp vụ cần?

**Bài 4 — Kiểu lỗi.** Bổ sung nhánh `{ kind: "StockUnavailable"; sku: string }` vào một union lỗi. Viết một hàm chuyển nhánh đó thành thông điệp hiển thị và xem TypeScript giúp phát hiện thiếu case như thế nào.

**Bài 5 — Kiểm tra dữ liệu JSON.** Viết hàm nhận `unknown`, trả `Result<Profile, ProfileError>` chỉ khi có `id` và `name` là chuỗi. Vì sao không nên viết `JSON.parse(raw) as Profile` rồi dùng ngay?

**Bài 6 — Lỗi độc lập.** Biểu mẫu có email và tuổi đều sai. Nếu yêu cầu hiển thị cả hai lỗi, vì sao pipeline `flatMapResult` nối tiếp có thể không phù hợp? Chọn cấu trúc thay thế.

**Bài 7 — Luật Monad.** Viết ba luật bằng `pure`/`flatMap`. Dùng trường hợp `Err("Không hợp lệ")` để kiểm tra luật đồng nhất phải và tính kết hợp.

**Bài 8 — Ranh giới bất đồng bộ.** Thiết kế kiểu cho hàm tải hồ sơ từ API có thể thất bại và chỉ trả khi yêu cầu kết thúc. Phân biệt `Promise<Result<Profile, LoadError>>` với `() => Promise<Result<Profile, LoadError>>`.

### Gợi ý đáp án

- **Bài 1:** `(raw: string) => Result<number, InputError>`. `null` không mang nguyên nhân.
- **Bài 2:** `mapResult(r, format) : Result<string,E>`; `flatMapResult(r, validate) : Result<number,E>`.
- **Bài 3:** Cấp ngoài có thể biểu diễn bước tìm/đọc; cấp trong biểu diễn kiểm tra nghiệp vụ. Nếu cả hai lỗi có ý nghĩa khác nhau, cần bảo toàn bằng kiểu lỗi rõ ràng trước khi gộp.
- **Bài 4:** Mở rộng union và thêm `case "StockUnavailable"`. `never` trong nhánh mặc định có thể giúp bắt trường hợp chưa xử lý khi biên dịch.
- **Bài 5:** Kiểm tra `typeof raw === "object"`, loại `null`/mảng và kiểm tra `id`, `name` là chuỗi; ép kiểu không phải xác thực runtime.
- **Bài 6:** `flatMapResult` short-circuit theo bước; dùng Validation/Applicative với cơ chế tích lũy lỗi.
- **Bài 7:** `flatMap(pure(a),f)≈f(a)`; `flatMap(r,pure)≈r`; `flatMap(flatMap(r,f),g)≈flatMap(r,x=>flatMap(f(x),g))`. Khi `r=Err(e)`, mọi đường đều giữ `Err(e)` mà không gọi các hàm phụ thuộc.
- **Bài 8:** `Promise<Result<...>>` là tác vụ trả kết quả sau này; phiên bản có `() =>` là **factory** trì hoãn việc bắt đầu cho đến khi được gọi.

## Kết luận

**Result/Either biến thất bại có thể dự kiến thành một nhánh dữ liệu tường minh bên cạnh nhánh thành công.** `map` cho phép thay đổi giá trị thành công, `mapError` thay đổi thông tin lỗi, `flatMap` nối các bước có thể thất bại và `match` xử lý đầy đủ hai nhánh ở ranh giới. Sự tường minh này giúp lập trình hàm giữ logic nghiệp vụ thuần, dữ liệu có kiểu và phép hợp thành dễ suy luận. Khi chọn Result, cần xác định rõ thế nào là lỗi nghiệp vụ, thế nào là giá trị thiếu hợp lệ, nơi bắt ngoại lệ và nơi thực hiện tác dụng phụ để API vừa chính xác vừa dễ sử dụng.
