# Nâng hàm có thể ném ngoại lệ thành hàm trả về kết quả

Trong chương **Lỗi và giá trị thiếu** của **Functional Programming**, ta gặp hai cách biểu diễn một phép tính có thể thất bại. Cách thứ nhất là **ném ngoại lệ** (*throw exception*): đường đi thất bại tách khỏi luồng trả về thông thường. Cách thứ hai là **trả về một giá trị mô tả thành công hoặc thất bại** (*Result/Either*): mọi khả năng được nêu trong kiểu trả về.

Ví dụ, `JSON.parse` có thể ném `SyntaxError` khi văn bản đầu vào không phải JSON hợp lệ. Nếu một hàm trong chương trình muốn xử lý lỗi đó bằng cách hợp thành các hàm thuần khiết, ta có thể **nâng (lift)** lời gọi nguy hiểm vào một ngữ cảnh `Result`. Khi ấy, thay vì phải viết `try/catch` ở nhiều nơi, phần nghiệp vụ có thể truyền một giá trị `Ok` hoặc `Err` qua `map`, `flatMap` và các biểu thức điều kiện rõ ràng.

Bài này giải thích việc nâng hàm ném ngoại lệ thành hàm trả kết quả, đồng thời chỉ ra các ranh giới quan trọng: `Result` không tự bắt ngoại lệ từ mọi callback, lỗi bất đồng bộ cần cơ chế riêng và **ngoại lệ do lỗi lập trình** không phải lúc nào cũng nên được chuyển thành lỗi nghiệp vụ có thể phục hồi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `throw`, `null/undefined`, `Option` và `Result` theo ý nghĩa nghiệp vụ.
2. Định nghĩa `Result<A,E>` dưới dạng kiểu hợp có nhãn trong TypeScript.
3. Viết một **adapter `liftThrowable`** cho hàm đồng bộ có thể ném ngoại lệ và xử lý `catch` theo kiểu `unknown`.
4. Chuyển lỗi kỹ thuật thành kiểu lỗi có ý nghĩa, rồi hợp thành các bước bằng `mapResult` và `flatMapResult`.
5. Viết adapter cho `Promise` có thể bị từ chối mà không nhầm việc tạo tác vụ với thời điểm `await`.
6. Đánh giá khi nào nên giữ ngoại lệ, khi nào dùng `Result` và những giới hạn về hiệu năng, logging, hủy tác vụ và kiểm thử.

## 1. Tại sao ngoại lệ làm khó việc hợp thành hàm?

Xét hàm chuyển chuỗi JSON thành giá trị JavaScript:

```ts
function decodeJsonUnsafe(text: string): unknown {
  return JSON.parse(text) as unknown;
}

const valid = decodeJsonUnsafe('{"id": 42}');
// valid là một đối tượng có thuộc tính id bằng 42.

// decodeJsonUnsafe('{"id":');
// Ném SyntaxError; không trả về giá trị thông thường.
```

Chữ ký `(text: string) => unknown` cho biết kiểu giá trị thành công, **nhưng không cho thấy trong kiểu rằng phép tính có thể ném ngoại lệ**. Trong JavaScript/TypeScript, ngoại lệ đi theo một cơ chế điều khiển riêng: nếu không được bắt, nó thoát ra khỏi hàm hiện tại và có thể tiếp tục đi lên ngăn xếp lời gọi.

Giả sử một bước nhận JSON, một bước kiểm tra cấu trúc người dùng và một bước tính nhãn hiển thị. Khi dùng ngoại lệ tùy ý ở mỗi bước, người gọi phải tự biết **bước nào có thể ném lỗi**, loại lỗi gì, và đặt `try/catch` ở đâu.

Trong phong cách hàm, ta thường muốn mô hình hóa rõ:

```text
Chuỗi JSON
    |
    v
Result<unknown, ParseError>
    |
    v
Result<User, ParseError | ValidationError>
    |
    v
Result<string, ParseError | ValidationError>
```

Thành công và thất bại trở thành **dữ liệu có thể truyền qua các hàm**, thay vì một nhánh điều khiển ẩn. Điều này không xóa bỏ lỗi; nó đưa khả năng thất bại vào **hợp đồng kiểu** của hàm.

## 2. `Result<A,E>`: thành công và thất bại là hai nhánh tường minh

Một biểu diễn đơn giản trong TypeScript:

```ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

function ok<A>(value: A): Result<A, never> {
  return { ok: true, value };
}

function err<E>(error: E): Result<never, E> {
  return { ok: false, error };
}
```

Ở đây:

- `A` là **kiểu giá trị thành công**;
- `E` là **kiểu thông tin lỗi**;
- `ok: true` và `ok: false` là nhãn phân biệt hai nhánh;
- `never` thể hiện nhánh `ok` không chứa lỗi và nhánh `err` không chứa giá trị thành công.

`Result` tương tự `Either<E,A>` trong nhiều thư viện hàm: một nhánh dành cho lỗi, một nhánh dành cho giá trị hợp lệ. Quy ước đặt tên `Ok/Err`, `Left/Right` hoặc trường `kind` khác nhau giữa các thư viện, nhưng ý tưởng là như nhau.

```ts
type ParseError = Readonly<{
  kind: "parse";
  message: string;
}>;

const parsed: Result<number, ParseError> = ok(42);
const failed: Result<number, ParseError> = err({
  kind: "parse",
  message: "Dữ liệu JSON không hợp lệ"
});

function explain(result: Result<number, ParseError>): string {
  if (result.ok) {
    return "Đã đọc số " + result.value;
  }

  return "Lỗi: " + result.error.message;
}
```

Khi kiểm tra `result.ok`, TypeScript có thể thu hẹp kiểu để nhánh thành công truy cập `value`, nhánh thất bại truy cập `error`. Người gọi phải lựa chọn cách xử lý lỗi thay vì mặc định rằng mọi thứ đều thành công.

### 2.1. `Result` khác `Option` như thế nào?

`Option<A>` thường diễn đạt **có hoặc không có giá trị**, còn `Result<A,E>` diễn đạt **thành công hoặc thất bại với lý do cụ thể**:

| Tình huống | Mô hình thường phù hợp | Vì sao? |
|---|---|---|
| Tìm một khóa không tồn tại trong bản đồ dữ liệu, đây là trường hợp bình thường | `Option<A>` | Không nhất thiết có lỗi |
| Parse JSON từ yêu cầu và muốn báo lỗi cú pháp | `Result<A,ParseError>` | Cần biết lý do thất bại |
| Tải dữ liệu có thể lỗi mạng hoặc bị từ chối quyền | `Promise<Result<A,E>>` hoặc API xử lý lỗi tương đương | Cần mô tả kết quả bất đồng bộ và lỗi |
| Một bất biến nội bộ bị phá vỡ do lỗi lập trình | Thường giữ ngoại lệ hoặc cơ chế báo lỗi nghiêm trọng | Không nên tự động coi đó là lỗi nghiệp vụ bình thường |

Không nên ép mọi “không có dữ liệu” thành `Err`. Ngược lại, trả về `null` cho lỗi parse cũng làm mất thông tin lỗi nếu người dùng cần lý do cụ thể.

## 3. Nâng một hàm đồng bộ bằng `liftThrowable`

**Nâng hàm** ở đây nghĩa là chuyển một hàm:

\[
f:A\rightarrow B\quad\text{(có thể ném ngoại lệ)}
\]

thành một hàm:

\[
\operatorname{liftThrowable}(f):A\rightarrow Result<B,E>.
\]

Một adapter tổng quát có thể giữ nguyên danh sách đối số của hàm gốc:

```ts
function liftThrowable<Args extends unknown[], A, E>(
  action: (...args: Args) => A,
  mapError: (cause: unknown) => E
): (...args: Args) => Result<A, E> {
  return (...args: Args) => {
    try {
      return ok(action(...args));
    } catch (cause: unknown) {
      return err(mapError(cause));
    }
  };
}
```

Đọc từ trong ra ngoài:

1. Hàm được truyền vào `action` **vẫn là hàm đồng bộ** có thể ném ngoại lệ.
2. Khi gọi hàm đã nâng, nó thực thi `action(...args)` **bên trong `try`**.
3. Nếu `action` trả giá trị `A`, adapter trả `Ok<A>`.
4. Nếu `action` ném, nhánh `catch` bắt giá trị bất kỳ dưới kiểu `unknown`, gọi `mapError` để chuyển thành lỗi `E`, rồi trả `Err<E>`.

Từ `unknown` rất quan trọng: trong JavaScript có thể `throw new Error(...)`, nhưng cũng có thể `throw "message"` hoặc `throw { code: 1 }`. Không được mặc định mọi thứ bị ném đều có thuộc tính `message`.

### 3.1. Áp dụng cho `JSON.parse`

Ta tạo adapter chỉ lộ ra lỗi an toàn cho người dùng:

```ts
type JsonParseError = Readonly<{
  kind: "invalid_json";
  message: string;
}>;

const parseJson: (
  text: string
) => Result<unknown, JsonParseError> =
  liftThrowable(
    (text: string): unknown => JSON.parse(text) as unknown,
    (_cause: unknown): JsonParseError => ({
      kind: "invalid_json",
      message: "Văn bản không phải JSON hợp lệ"
    })
  );

const good = parseJson('{"name":"Lan","age":20}');
// { ok: true, value: { name: "Lan", age: 20 } }

const bad = parseJson('{"name":');
// {
//   ok: false,
//   error: { kind: "invalid_json", message: "Văn bản không phải JSON hợp lệ" }
// }
```

Lý do trả `Result<unknown,JsonParseError>` thay vì `Result<User,JsonParseError>` là **JSON hợp lệ không có nghĩa dữ liệu có cấu trúc đúng**. `JSON.parse('42')` thành công nhưng kết quả không phải đối tượng người dùng. Validation là một bước riêng.

### 3.2. Không phải mọi ngoại lệ đều nên được chuyển thành cùng một lỗi

Adapter `liftThrowable` ở trên bắt **mọi ngoại lệ đồng bộ** được ném từ `action`. Điều đó hữu ích ở ranh giới thư viện đã biết chính xác loại lỗi. Nhưng nếu `action` có thể ném do lỗi lập trình, việc biến mọi `TypeError` hoặc lỗi bất biến nội bộ thành `"JSON không hợp lệ"` sẽ **che giấu lỗi thực sự**.

Khi biết một loại ngoại lệ cụ thể mới là lỗi có thể phục hồi, ta có thể chỉ bắt loại ấy:

```ts
function parseJsonSelective(
  text: string
): Result<unknown, JsonParseError> {
  try {
    return ok(JSON.parse(text) as unknown);
  } catch (cause: unknown) {
    if (cause instanceof SyntaxError) {
      return err({
        kind: "invalid_json",
        message: "Văn bản không phải JSON hợp lệ"
      });
    }

    // Lỗi không được phân loại là lỗi parse có thể phục hồi.
    throw cause;
  }
}
```

Trong thực tế, cần xét hợp đồng của thư viện đang bọc: một số thư viện dùng các lớp lỗi riêng, mã lỗi hoặc đối tượng lỗi không kế thừa `Error`. Ta phải chọn chính sách trên cơ sở **những kiểu lỗi thật sự có thể xảy ra**, thay vì sử dụng một `catch` quá rộng cho toàn bộ chương trình.

> **Giới hạn của adapter:** `mapError` được gọi bên trong nhánh `catch` và có thể tự ném ngoại lệ. Nếu điều đó xảy ra, wrapper không còn bảo đảm luôn trả `Result`. Vì vậy `mapError` nên là hàm thuần khiết, đơn giản, có thể kiểm thử và không có các phép tính nguy hiểm mới.

## 4. Lỗi có kiểu giúp giao tiếp giữa các tầng

Một lỗi chỉ là chuỗi `"invalid"` có thể đủ cho ví dụ nhỏ nhưng khó quản lý trong hệ thống lớn. Một kiểu lỗi có **mã ổn định** và **ngữ cảnh có cấu trúc** giúp phân biệt lỗi:

```ts
type ValidationError =
  | Readonly<{
      kind: "missing_field";
      field: "name" | "age";
    }>
  | Readonly<{
      kind: "invalid_field";
      field: "name" | "age";
      reason: string;
    }>;

type InputError = JsonParseError | ValidationError;

type User = Readonly<{
  name: string;
  age: number;
}>;
```

Khác với thông báo con người có thể thay đổi theo ngôn ngữ, trường `kind` ổn định giúp người gọi viết mã rẽ nhánh rõ ràng. Trường `field` cho biết vị trí sai. Với sản phẩm thực tế, lỗi còn có thể mang `code`, `requestId` hoặc thông tin hỗ trợ chẩn đoán — nhưng cần **tránh để lọt thông tin nhạy cảm** như token, mật khẩu hoặc nội dung dữ liệu riêng tư vào thông báo trả cho người dùng.

### 4.1. Kiểm tra cấu trúc sau khi parse

Giá trị trả về từ `JSON.parse` phải được đối xử như dữ liệu chưa tin cậy. Ta viết một hàm validation **không ném ngoại lệ cho lỗi dữ liệu dự kiến**:

```ts
function validateUser(value: unknown): Result<User, ValidationError> {
  if (
    typeof value !== "object" ||
    value === null ||
    Array.isArray(value)
  ) {
    return err({
      kind: "invalid_field",
      field: "name",
      reason: "Cần một đối tượng người dùng"
    });
  }

  const record = value as Record<string, unknown>;

  if (!Object.prototype.hasOwnProperty.call(record, "name")) {
    return err({ kind: "missing_field", field: "name" });
  }

  if (
    typeof record.name !== "string" ||
    record.name.trim().length === 0
  ) {
    return err({
      kind: "invalid_field",
      field: "name",
      reason: "Tên phải là chuỗi không rỗng"
    });
  }

  if (!Object.prototype.hasOwnProperty.call(record, "age")) {
    return err({ kind: "missing_field", field: "age" });
  }

  if (
    typeof record.age !== "number" ||
    !Number.isSafeInteger(record.age) ||
    record.age < 0
  ) {
    return err({
      kind: "invalid_field",
      field: "age",
      reason: "Tuổi phải là số nguyên không âm hợp lệ"
    });
  }

  return ok({
    name: record.name.trim(),
    age: record.age
  });
}
```

Hàm trên giả định dữ liệu được tạo từ JSON thông thường, không phải đối tượng mang getter tùy ý. Trong JavaScript, đọc một thuộc tính có getter tự viết cũng có thể ném; nếu đầu vào không phải dữ liệu JSON thuần, cần kiểm soát điều kiện này tại ranh giới. Ngoài ra, đây là ví dụ validation **dừng ở lỗi đầu tiên**, không tự gom toàn bộ lỗi của mọi trường.

## 5. Hợp thành các bước bằng `mapResult` và `flatMapResult`

Sau khi chuyển ngoại lệ dự kiến thành `Result`, ta có thể viết các phép ghép tương tự Functor và Monad:

**`mapResult`** biến đổi giá trị bên nhánh thành công bằng hàm `A → B`:

```ts
function mapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => B
): Result<B, E> {
  return result.ok ? ok(f(result.value)) : result;
}
```

**`flatMapResult`** ghép bước tiếp theo cũng có thể thất bại, tức hàm `A → Result<B,E2>`. Hai loại lỗi có thể khác nhau, nên kiểu trả về chứa hợp `E1 | E2`:

```ts
function flatMapResult<A, B, E1, E2>(
  result: Result<A, E1>,
  f: (value: A) => Result<B, E2>
): Result<B, E1 | E2> {
  return result.ok ? f(result.value) : result;
}
```

Khi `result` là `Err`, hai helper đều **giữ nguyên lỗi** và không gọi hàm biến đổi. Khi `result` là `Ok`, phép tính mới được thực hiện. Đây là cách **dừng theo nhánh lỗi như dữ liệu** (*short-circuit*) mà không phải ném ngoại lệ.

### 5.1. Tạo pipeline parse → validate → trình bày

```ts
function parseUser(text: string): Result<User, InputError> {
  return flatMapResult(parseJson(text), validateUser);
}

function displayUser(text: string): Result<string, InputError> {
  return mapResult(
    parseUser(text),
    user => user.name + " (" + user.age + " tuổi)"
  );
}

const a = displayUser('{"name":"Lan","age":20}');
// { ok: true, value: "Lan (20 tuổi)" }

const b = displayUser('{"name":"Lan","age":"20"}');
// {
//   ok: false,
//   error: { kind: "invalid_field", field: "age", reason: ... }
// }

const c = displayUser('{"name":');
// { ok: false, error: { kind: "invalid_json", message: ... } }
```

Có thể quan sát toàn bộ chuỗi mà không phải thêm `try/catch` ở mỗi tầng:

```text
text
  |
  v
parseJson: Result<unknown, JsonParseError>
  |
  +-- Err -------------------------+
  |                                |
  +-- Ok(value)                    |
        |                          |
        v                          |
    validateUser                   |
        |                          |
        +-- Err -------------------+
        |
        +-- Ok(user)
               |
               v
             format
               |
               v
          Result<string, InputError>
```

### 5.2. `map` và `flatMap` không tự biến callback nguy hiểm thành an toàn

Xét:

```ts
const dangerous = mapResult(
  ok('{"answer":'),
  text => JSON.parse(text) as unknown
);
// Có thể ném SyntaxError tại dòng mapResult trên.
```

Lý do là `mapResult` gọi trực tiếp callback khi có `Ok`. Nó **không bao bọc `f` bằng `try/catch`**. Muốn duy trì hợp đồng mọi lỗi parse dự kiến là `Err`, ta cần dùng **hàm đã nâng**:

```ts
const safe = flatMapResult(
  ok('{"answer":'),
  parseJson
);
// safe.ok === false; không ném SyntaxError cho JSON sai.
```

Một nguyên tắc thiết kế hữu ích: **biến ngoại lệ dự kiến thành `Result` tại ranh giới hẹp, rồi chỉ ghép các hàm phù hợp với hợp đồng đó**. Không cần biến mọi hàm thuần khiết thành một `try/catch` mới.

## 6. Cách xử lý lỗi: trả thông báo, phục hồi hoặc truyền tiếp

`Result` khiến quyết định về lỗi trở nên tường minh. Một phép tính thất bại không buộc phải kết thúc toàn bộ chương trình; người gọi có thể lựa chọn:

| Chính sách | Ví dụ | Hệ quả |
|---|---|---|
| **Truyền tiếp** | Trả nguyên `Err` lên lớp gọi | Giữ lại nguyên nhân |
| **Chuyển loại lỗi** | `SyntaxError` thành `JsonParseError` | Tách chi tiết thư viện khỏi miền nghiệp vụ |
| **Hiển thị** | Biến `InputError` thành thông báo giao diện | Không làm hỏng luồng nghiệp vụ |
| **Phục hồi** | Dùng giá trị mặc định khi thiếu tùy chọn hợp lệ | Phải ghi rõ trường hợp nào được phép phục hồi |
| **Ném lại** | Đẩy lỗi bất thường vượt ra ngoài ranh giới | Không che giấu lỗi lập trình hoặc sự cố hệ thống |

### 6.1. Trả lỗi thành thông báo có thể hiểu

```ts
function describeInputError(error: InputError): string {
  switch (error.kind) {
    case "invalid_json":
      return error.message;
    case "missing_field":
      return "Thiếu trường: " + error.field;
    case "invalid_field":
      return "Sai trường " + error.field + ": " + error.reason;
  }
}

function renderUserResult(
  result: Result<string, InputError>
): string {
  return result.ok
    ? result.value
    : describeInputError(result.error);
}
```

Hàm `describeInputError` có nhánh riêng cho từng mã lỗi. Khi bổ sung loại lỗi mới, bộ kiểm tra kiểu có thể giúp phát hiện những nơi cần cập nhật, đặc biệt khi thêm kỹ thuật kiểm tra đầy đủ nhánh bằng `never`.

### 6.2. Khi nào dùng giá trị mặc định?

Giả sử người dùng không nhập màu giao diện: dùng màu mặc định có thể hợp lý. Nhưng khi người dùng gửi một số tiền sai định dạng, **âm thầm dùng số tiền bằng 0** có thể tạo kết quả nghiệp vụ sai.

Vì vậy cần phân biệt:

- **Thiếu dữ liệu nhưng hợp lệ theo nghiệp vụ:** dùng `Option` hoặc giá trị mặc định đã được quy định.
- **Đầu vào không hợp lệ:** trả `Err` mô tả lý do và yêu cầu sửa.
- **Lỗi hệ thống bất thường:** quyết định rõ nên báo lỗi có cấu trúc, thử lại có kiểm soát hay để lỗi vượt lên ranh giới cao hơn.

`Result` không tự quyết định những chính sách này; nó chỉ làm các lựa chọn trở nên dễ nhìn thấy trong mã.

## 7. Nâng hàm bất đồng bộ: `Promise<Result<A,E>>`

`try/catch` đồng bộ không bắt được một Promise **bị từ chối sau khi hàm đã trả về**, trừ khi ta `await` Promise trong phạm vi `try`. Ví dụ:

```ts
function returnsRejectedPromise(): Promise<number> {
  return Promise.reject(new Error("Không đọc được dữ liệu"));
}

function notEnough(): Result<Promise<number>, string> {
  try {
    return ok(returnsRejectedPromise());
  } catch {
    return err("Không thể tạo Promise");
  }
}

// notEnough() trả về Ok(Promise).
// Promise bên trong vẫn bị từ chối; catch ở trên không bắt rejection đó.
```

Đoạn trên chỉ minh họa sự khác biệt; nếu thực thi, Promise bị từ chối mà không được gắn bộ xử lý thích hợp có thể gây **unhandled rejection**. Không nên sử dụng `notEnough` trong ứng dụng thực.

Với tác vụ bất đồng bộ, ta thường cần:

\[
\boxed{A\rightarrow Promise<Result<B,E>>}
\]

thay vì `A → Result<Promise<B>,E>`. Kết quả `Result` chỉ có thể được biết **sau khi tác vụ hoàn thành hoặc bị từ chối**.

### 7.1. Adapter bất đồng bộ

```ts
function liftAsync<Args extends unknown[], A, E>(
  action: (...args: Args) => Promise<A>,
  mapError: (cause: unknown) => E
): (...args: Args) => Promise<Result<A, E>> {
  return async (...args: Args) => {
    try {
      const value = await action(...args);
      return ok(value);
    } catch (cause: unknown) {
      return err(mapError(cause));
    }
  };
}
```

Tại đây, `await` nằm **bên trong khối `try`**, nên adapter xử lý cả lỗi đồng bộ phát sinh khi gọi `action` và rejection của Promise mà `action` trả về. Adapter không tự hủy tác vụ hay xử lý tác dụng phụ đã xảy ra.

Ví dụ với tác vụ giả lập:

```ts
type LoadError = Readonly<{
  kind: "load_failed";
  message: string;
}>;

async function loadName(id: number): Promise<string> {
  if (id <= 0) {
    throw new Error("ID không hợp lệ");
  }

  return "User-" + id;
}

const safeLoadName = liftAsync(
  loadName,
  (_cause: unknown): LoadError => ({
    kind: "load_failed",
    message: "Không lấy được tên"
  })
);

// await safeLoadName(3)
// { ok: true, value: "User-3" }

// await safeLoadName(-1)
// { ok: false, error: { kind: "load_failed", message: ... } }
```

Trong JavaScript, **gọi một hàm `async` thường bắt đầu chạy phần thân ngay**, ít nhất cho tới điểm `await` đầu tiên; tác vụ mạng có thể khởi động ngay lúc gọi. `liftAsync` trì hoãn việc gọi `action` cho tới khi **hàm đã nâng được gọi**, chứ không trì hoãn tới khi người gọi `await` Promise trả về.

### 7.2. Lỗi HTTP không đồng nghĩa với Promise rejection

Với `fetch` trong môi trường JavaScript, Promise thường **không bị từ chối chỉ vì HTTP trả 404 hoặc 500**. Ta cần kiểm tra `response.ok` riêng:

```ts
type HttpError =
  | Readonly<{ kind: "network"; message: string }>
  | Readonly<{ kind: "http_status"; status: number }>;

async function getText(url: string): Promise<Result<string, HttpError>> {
  let response: Response;

  try {
    response = await fetch(url);
  } catch (_cause: unknown) {
    return err({
      kind: "network",
      message: "Không thể kết nối tới dịch vụ"
    });
  }

  if (!response.ok) {
    return err({
      kind: "http_status",
      status: response.status
    });
  }

  try {
    return ok(await response.text());
  } catch (_cause: unknown) {
    return err({
      kind: "network",
      message: "Không đọc được nội dung phản hồi"
    });
  }
}
```

Đây là adapter minh họa: trong sản phẩm thực cần xác định chính sách timeout, hủy tác vụ, retry, phân loại lỗi đọc response và bảo mật thông tin lỗi. **Không nên mặc định mọi exception đều có thể retry**; một thao tác ghi dữ liệu đã thực hiện một phần có thể gây tác dụng phụ trùng nếu chạy lại.

## 8. Kiểm thử `liftThrowable` và các nhánh lỗi

Một adapter tốt cần được kiểm tra ở cả hai đường đi:

1. Hàm gốc **trả giá trị bình thường**.
2. Hàm gốc **ném ngoại lệ dự kiến**, kể cả ngoại lệ không phải `Error`.

Ví dụ:

```ts
const safeDivide = liftThrowable(
  (a: number, b: number): number => {
    if (b === 0) {
      throw new RangeError("Không thể chia cho 0");
    }
    return a / b;
  },
  (cause: unknown): string =>
    cause instanceof RangeError ? "DIVIDE_BY_ZERO" : "UNKNOWN"
);

const success = safeDivide(8, 2);
// { ok: true, value: 4 }

const failure = safeDivide(8, 0);
// { ok: false, error: "DIVIDE_BY_ZERO" }
```

Với hàm ném giá trị bất kỳ:

```ts
const safeUnexpected = liftThrowable(
  (): number => {
    throw "legacy_error";
  },
  (cause: unknown): string =>
    typeof cause === "string" ? cause : "UNKNOWN"
);

const legacy = safeUnexpected();
// { ok: false, error: "legacy_error" }
```

### 8.1. Các bất biến và tính chất cần kiểm tra

Với `liftThrowable`, ta kỳ vọng:

- Nếu `action(args)` trả `value` bình thường, wrapper trả `Ok(value)`.
- Nếu `action(args)` ném `cause`, wrapper trả `Err(mapError(cause))`, **với điều kiện bản thân `mapError` không ném lỗi**.
- Hàm gốc được gọi **một lần** cho mỗi lần gọi wrapper, không âm thầm chạy lại.
- Với hàm gốc thuần khiết và cách chuyển lỗi thuần khiết, cùng đối số dẫn tới cùng `Result` theo cách so sánh thích hợp.

Để kiểm tra `flatMapResult`, hãy thêm ca `Err` mà callback chứa một bộ đếm hoặc lỗi giả lập; callback **không được gọi** khi đầu vào là `Err`. Nhưng cần phân biệt kiểm thử này với việc chứng minh **tính thuần khiết**: một helper `Result` không thể bảo đảm mọi callback không có tác dụng phụ.

### 8.2. Kết hợp hàm đã nâng với các luật Monad

`Result` thường có phép `flatMap` thỏa ba luật Monad khi dùng với những hàm phù hợp, thuần khiết:

\[
\begin{aligned}
\operatorname{flatMap}(Ok(a),f) &\equiv f(a),\\
\operatorname{flatMap}(m,Ok) &\equiv m,\\
\operatorname{flatMap}(\operatorname{flatMap}(m,f),g)
&\equiv\operatorname{flatMap}(m,a\mapsto \operatorname{flatMap}(f(a),g)).
\end{aligned}
\]

Khi `m` là `Err(e)`, quy tắc `flatMap` giữ nguyên lỗi và bỏ qua các bước tiếp theo. Khi `m` là `Ok(a)`, nó thực hiện hàm được cung cấp. Hai nhánh rõ ràng giúp lập luận về phép hợp thành **không cần tự viết try/catch ở mỗi bước**.

Luật này **không có nghĩa mọi hàm ném ngoại lệ đều tự nhiên trở thành pure function**. Việc nâng một lời gọi nguy hiểm tạo ra **biên xử lý ngoại lệ rõ ràng**; tác dụng phụ và tính xác định của hàm gốc vẫn phải được phân tích riêng.

## 9. Giới hạn và đánh đổi trong thiết kế phần mềm

### 9.1. Lợi ích

- **Kiểu trả về mô tả thất bại:** người gọi có thể nhìn thấy `Result<A,E>` thay vì chỉ thấy `A`.
- **Dễ hợp thành:** `mapResult` và `flatMapResult` truyền lỗi theo luồng dữ liệu.
- **Dễ kiểm thử:** không phải khẳng định rằng ngoại lệ được ném ở mọi tầng; có thể đối chiếu giá trị `Ok/Err`.
- **Ranh giới rõ ràng:** thư viện cũ có thể tiếp tục dùng ngoại lệ trong khi lớp nghiệp vụ mới nhận lỗi có cấu trúc.
- **Dễ giải thích chính sách:** phân biệt lỗi cú pháp, dữ liệu thiếu, sai định dạng và lỗi hệ thống.

### 9.2. Những điều `Result` không tự giải quyết

- **Không bắt lỗi từ callback khác:** `mapResult(ok(x), f)` vẫn ném nếu `f` ném.
- **Không tự bắt Promise rejection:** cần `await` trong `try` hoặc xử lý `catch` trên Promise đúng cách.
- **Không tự tạo rollback:** một thao tác đã ghi dữ liệu hoặc gửi tiền không thể được hoàn tác chỉ bằng trả `Err`.
- **Không tự đảm bảo tính bất biến:** đối tượng trả về có thể chứa tham chiếu đến dữ liệu bị thay đổi ở nơi khác.
- **Không tự cung cấp logging hay giám sát:** nếu lỗi cần ghi lại, hãy đặt logging có kiểm soát ở ranh giới ứng dụng.
- **Không thay thế phân loại lỗi:** một `Err("unknown")` quá chung cũng có thể che giấu nguồn gốc vấn đề.
- **Không miễn chi phí:** kiểu `Result` tạo thêm lớp dữ liệu; trong pipeline lớn cần cân đối độ rõ ràng, cách dựng lỗi và hiệu năng.

### 9.3. Tại sao không bọc toàn bộ chương trình trong một `try/catch`?

Một `try/catch` bao phủ quá rộng có thể biến lỗi chương trình, lỗi mạng, lỗi cấu hình và lỗi người dùng thành cùng một thông điệp `"Thất bại"`. Khi đó người gọi mất khả năng quyết định **thử lại, báo lỗi người dùng, sửa dữ liệu hay báo lỗi vận hành**.

Thực hành phù hợp hơn:

1. Chọn các **ranh giới nguy hiểm đã biết**: parser của thư viện, lời gọi API, thao tác đọc tệp, thư viện cũ.
2. Chỉ chuyển những lỗi mà tầng đang xét có trách nhiệm **hiểu và xử lý**.
3. Sử dụng lỗi có **mã và dữ liệu có cấu trúc**, không để lộ chi tiết nhạy cảm ra giao diện.
4. Giữ phần biến đổi nghiệp vụ **thuần khiết và bất biến** khi khả thi.
5. Với lỗi bất thường hoặc không thể phục hồi, duy trì cơ chế báo lỗi phù hợp; đừng âm thầm chuyển tất cả thành giá trị mặc định.

## 10. Bài tập áp dụng

**Câu 1.** Hàm `JSON.parse` có thể ném ngoại lệ. Hãy giải thích ý nghĩa của việc nâng nó từ `string → unknown` (có thể ném) thành `string → Result<unknown,JsonParseError>`. Vì sao chưa thể trả trực tiếp `Result<User,JsonParseError>`?

**Câu 2.** Với `liftThrowable`, điều gì xảy ra nếu hàm gốc `throw 42`? Tại sao nhánh `catch` nên khai báo `unknown` thay vì `Error`?

**Câu 3.** Với `parseJson` và `validateUser`, hãy viết pipeline trả về `Result<User, InputError>`. Trong trường hợp parse thất bại, `validateUser` có được gọi không?

**Câu 4.** Vì sao `mapResult(ok("{"), JSON.parse)` vẫn có thể ném ngoại lệ, dù `Result` có một nhánh lỗi tường minh?

**Câu 5.** Phân biệt `Result<Promise<A>,E>` và `Promise<Result<A,E>>`. Dạng nào phù hợp hơn để thể hiện một tác vụ bất đồng bộ có thể thất bại sau khi khởi động?

**Câu 6.** Một hàm `fetch` nhận HTTP 404 nhưng Promise vẫn hoàn thành bằng `Response`. Adapter chỉ bắt `Promise rejection` có đủ để trả `Err({kind:"http_status"})` không?

**Câu 7.** Vì sao nên giữ ngoại lệ cho một lỗi bất biến nội bộ nghiêm trọng thay vì luôn biến nó thành `Err({kind:"invalid_input"})`?

**Câu 8.** Một hàm trả `null` khi không tìm thấy sở thích màu sắc của người dùng. Nên dùng `Option` hay `Result`? Điều gì khiến lựa chọn thay đổi?

<details>
<summary>Đáp án gợi ý</summary>

1. Đưa thất bại dự kiến thành dữ liệu ở kiểu trả về; JSON hợp lệ vẫn có thể là `null`, số, chuỗi hoặc đối tượng không thỏa cấu trúc `User`, nên cần validation riêng.
2. `catch` nhận giá trị `42` dưới kiểu `unknown`. JavaScript cho phép ném bất kỳ giá trị nào, không bắt buộc `Error`.
3. `flatMapResult(parseJson(text), validateUser)`. Khi parse là `Err`, `flatMapResult` trả nguyên lỗi mà không gọi `validateUser`.
4. `mapResult` chỉ ánh xạ nhánh `Ok`, không tự có `try/catch` xung quanh callback; cần dùng `flatMapResult(ok(text), parseJson)`.
5. `Result<Promise<A>,E>` chứa Promise trong nhánh thành công và không tự diễn đạt lỗi bị từ chối về sau. `Promise<Result<A,E>>` cho phép phân loại lỗi khi Promise hoàn thành.
6. Chưa đủ; cần kiểm tra `response.ok`/`status` và tự trả lỗi HTTP có kiểu.
7. Vì lỗi lập trình cần được quan sát, sửa và điều tra. Dùng nhãn “đầu vào không hợp lệ” sẽ làm sai nguyên nhân và che giấu sự cố.
8. `Option` thường phù hợp nếu “không có màu tùy chọn” là bình thường. Dùng `Result` nếu truy vấn thất bại do lỗi mạng, quyền truy cập hoặc ràng buộc dữ liệu và cần mang theo nguyên nhân.

</details>

## Ghi nhớ

- **Nâng hàm ném ngoại lệ** nghĩa là đặt lời gọi nguy hiểm trong **ranh giới bắt lỗi có kiểm soát**, rồi biểu diễn kết quả bằng `Ok(value)` hoặc `Err(error)`.
- `Result<A,E>` làm khả năng thất bại **hiển thị trong kiểu dữ liệu**, khác với `throw` và khác với việc thiếu giá trị bình thường trong `Option`.
- `liftThrowable` dành cho **ngoại lệ đồng bộ**; tác vụ bất đồng bộ thường cần adapter `async` có `await` trong `try` và trả `Promise<Result<A,E>>`.
- Sau khi chuyển lỗi thành `Result`, dùng `mapResult` và `flatMapResult` để hợp thành các bước, truyền lỗi mà không tự gọi các callback phía sau khi đã thất bại.
- **Không bắt mọi lỗi một cách mù quáng**: phân biệt lỗi dữ liệu dự kiến với lỗi lập trình, lỗi hệ thống và tác dụng phụ; `Result` không tự đảm bảo rollback, tính thuần khiết hay khả năng phục hồi.
