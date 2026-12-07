# Phục hồi lỗi, cung cấp mặc định và lựa chọn nhánh thay thế

Trong **Functional Programming (lập trình hàm)**, một phép tính có thể không tạo được giá trị như mong đợi: khóa cấu hình bị thiếu, bản ghi không tồn tại, dữ liệu nhập sai định dạng hoặc dịch vụ từ xa gặp lỗi. Một chương trình đáng tin cậy phải quyết định rõ **trường hợp nào có thể tiếp tục bằng giá trị mặc định**, **trường hợp nào cần chạy một nhánh thay thế**, và **trường hợp nào phải giữ nguyên lỗi để người gọi xử lý**.

Bài học thuộc chương **Lỗi và giá trị thiếu** của module `FUNCTIONAL_PROGRAMMING`. Chúng ta sẽ áp dụng hàm thuần, dữ liệu bất biến, hàm bậc cao và hợp thành phép tính để xây dựng những chính sách phục hồi có kiểu, dễ kiểm thử và dự đoán được. Các cấu trúc `Option`/`Maybe`, `Result`/`Either`, `map`, `flatMap` và `orElse` cũng cho thấy cách những ý tưởng Functor và Monad hỗ trợ xử lý nhiều nhánh trong phần mềm thực tế.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt **không có dữ liệu** với **có lỗi**, và phân biệt một giá trị mặc định hợp lệ với giá trị che giấu lỗi.
2. Đọc chữ ký của các phép `getOrElse`, `orElse`, `recover`, `mapError` và biết khi nào cần mỗi phép.
3. Hiểu lựa chọn nhánh **ưu tiên từ trái sang phải**, ý nghĩa của việc chỉ đánh giá nhánh dự phòng khi cần (*lazy fallback*).
4. Viết pipeline dùng `Option` và `Result` mà không làm mất kiểu lỗi hoặc âm thầm bỏ qua những thất bại nghiêm trọng.
5. Thiết kế chuỗi phục hồi bất đồng bộ theo chính sách retry, timeout, hủy và quyền sở hữu tác dụng phụ.
6. Ghi nhận nguồn gốc giá trị dự phòng, kiểm thử các trường hợp biên và nhận diện đánh đổi khi fallback làm thay đổi chất lượng dữ liệu.

## 2. Ba tình huống cần được mô hình hóa khác nhau

Hãy xét một ứng dụng cần đọc ngôn ngữ giao diện và thông tin tài khoản:

| Tình huống | Ví dụ | Cách mô hình hóa thường phù hợp |
|---|---|---|
| **Có giá trị** | Người dùng chọn ngôn ngữ `"vi"` | Giá trị bình thường, hoặc nhánh `some/ok` |
| **Không có giá trị** | Người dùng chưa chọn ngôn ngữ | `Option.none`; có thể dùng mặc định |
| **Lỗi** | Cấu hình bị hỏng, không có quyền truy cập, API lỗi | `Result.error` kèm mã/ngữ cảnh lỗi |

**Không có** không nhất thiết là **sai**. Người dùng chưa chọn ngôn ngữ có thể là trạng thái hợp lệ để áp dụng `"vi"` mặc định. Nhưng «không có quyền truy cập hồ sơ» thường không được biến thành «người dùng chưa có hồ sơ»: làm vậy có thể đánh tráo ý nghĩa nghiệp vụ và bỏ qua việc bảo vệ dữ liệu.

Trong toán học, ta có thể mô hình hóa:

\[
\operatorname{Option}(A)=\operatorname{None}\;|\;\operatorname{Some}(A)
\]

và

\[
\operatorname{Result}(A,E)=\operatorname{Ok}(A)\;|\;\operatorname{Err}(E).
\]

Ở `Option`, khả năng vắng mặt là một phần của **kiểu kết quả**. Ở `Result`, lỗi cũng là **dữ liệu được biểu diễn trong kiểu**. Hai cách này giúp tránh những luồng điều khiển ẩn trong ngoại lệ và tạo điều kiện hợp thành bằng các hàm thuần.

### Vì sao không chỉ trả null?

`null` có thể đủ ở ranh giới đơn giản. Nhưng khi đi qua nhiều bước, một kiểu tổng như `Option` phân biệt rõ nhánh có/không có dữ liệu và cho phép định nghĩa thống nhất `map`, `flatMap`, `getOrElse`. Khi cần lý do thất bại, `Result` giữ được thông tin lỗi mà `null` không mang theo.

**Đừng biến mọi trường hợp bất thường thành `none`.** Chuyển `Result.error` sang `Option.none` là thao tác làm **mất thông tin**, cần có lý do nghiệp vụ rõ.

## 3. Định nghĩa các kiểu dùng xuyên suốt bài

Các ví dụ dưới đây dùng TypeScript với `strictNullChecks` và các kiểu phân biệt nhánh (*discriminated union*).

~~~ts
type Option<A> =
  | { readonly tag: "some"; readonly value: A }
  | { readonly tag: "none" };

type Result<A, E> =
  | { readonly tag: "ok"; readonly value: A }
  | { readonly tag: "error"; readonly error: E };

const some = <A>(value: A): Option<A> =>
  ({ tag: "some", value });

const none = <A = never>(): Option<A> =>
  ({ tag: "none" });

const ok = <A, E = never>(value: A): Result<A, E> =>
  ({ tag: "ok", value });

const err = <E, A = never>(error: E): Result<A, E> =>
  ({ tag: "error", error });
~~~

Ví dụ tạo dữ liệu:

~~~ts
const chosenLocale: Option<string> = some("vi");
const missingLocale: Option<string> = none();

type LoadError = "Unauthorized" | "Unavailable";
const loadedName: Result<string, LoadError> = ok("Lan");
const failedName: Result<string, LoadError> = err("Unavailable");
~~~

Nhờ `tag`, TypeScript thu hẹp kiểu chính xác trong mỗi nhánh. `readonly` giảm nguy cơ sửa object qua tham chiếu có kiểu này trong lúc biên dịch; nó không tự đóng băng object tại runtime. Những hàm dưới đây được thiết kế **không sửa đối số**.

## 4. Cung cấp mặc định cho Option: getOrElse

Khi sự thiếu vắng là hợp lệ và có giá trị thay thế rõ ràng, ta có thể **lấy giá trị hoặc dùng mặc định**:

\[
\operatorname{getOrElse}(\operatorname{Some}(a),d)=a,
\]
\[
\operatorname{getOrElse}(\operatorname{None},d)=d.
\]

~~~ts
function getOrElse<A>(option: Option<A>, defaultValue: A): A {
  return option.tag === "some"
    ? option.value
    : defaultValue;
}

const a = getOrElse(some("en"), "vi"); // "en"
const b = getOrElse(none<string>(), "vi"); // "vi"
~~~

Phép này có chữ ký khái niệm:

\[
\operatorname{getOrElse}:\operatorname{Option}(A)\times A\rightarrow A.
\]

Nó **rời khỏi ngữ cảnh Option** để trả một giá trị `A`. Đây là quyết định nghiệp vụ: từ thời điểm đó, người nhận không thể biết giá trị đến từ người dùng hay từ mặc định nếu ta không lưu thêm thông tin.

### Mặc định phải hợp lệ theo miền dữ liệu

Ví dụ, nếu hệ thống cần tỷ giá ngoại tệ từ dịch vụ bên ngoài, trả `1` khi dịch vụ lỗi có thể tạo giao dịch sai. Ngược lại, mặc định cỡ chữ `16` khi chưa có tùy chọn cá nhân có thể là chính sách hợp lệ.

| Dữ liệu | Giá trị mặc định có thể phù hợp? | Điều kiện |
|---|---|---|
| Ngôn ngữ giao diện | Thường có | `"vi"` là ngôn ngữ được hỗ trợ |
| Số hàng trên trang | Thường có | `20` nằm trong giới hạn quy định |
| Tỷ giá chuyển đổi tiền | Cần rất thận trọng | Không tự biến lỗi truy vấn thành tỷ giá `1` |
| Quyền truy cập | Không nên mặc định thành «được phép» | Ưu tiên từ chối an toàn và báo lỗi đúng loại |

Mặc định tốt là **quy tắc được công khai**, có giá trị thuộc miền cho phép, không che dấu sự cố cần được xử lý.

## 5. Mặc định tính sẵn và mặc định tính khi cần

Trong các ngôn ngữ đánh giá đối số nghiêm ngặt như JavaScript, mọi biểu thức đối số được đánh giá trước khi hàm được gọi:

~~~ts
function expensiveDefault(): string {
  console.log("Đang tính mặc định");
  return "vi";
}

getOrElse(some("en"), expensiveDefault());
// expensiveDefault vẫn chạy dù Option có giá trị "en".
~~~

Nếu việc tạo mặc định tốn kém hoặc có thể thất bại, hãy dùng **hàm trì hoãn** (*thunk*) để tính chỉ khi cần:

~~~ts
function getOrElseLazy<A>(
  option: Option<A>,
  defaultFactory: () => A
): A {
  return option.tag === "some"
    ? option.value
    : defaultFactory();
}

const displayLocale = getOrElseLazy(
  some("en"),
  () => expensiveDefault()
);
// "en"; không gọi expensiveDefault.
~~~

Chữ ký khái niệm:

\[
\operatorname{getOrElseLazy}:\operatorname{Option}(A)\rightarrow
(\mathrm{Unit}\rightarrow A)\rightarrow A.
\]

Hàm `() => A` là **một phép tính được trì hoãn**, không tự động mang nghĩa bất đồng bộ. Với việc thực hiện I/O, có thể cần kiểu `() => Promise<A>` hoặc một mô hình hiệu ứng chuyên dụng.

**Lưu ý:** «Tính khi cần» không bảo đảm hàm mặc định là thuần. Nếu `defaultFactory` đọc thời gian, ghi log hoặc gọi mạng, đó vẫn là tác dụng phụ và cần quản lý tường minh. Tính lười chỉ kiểm soát **thời điểm đánh giá**.

## 6. Lựa chọn nhánh thay thế bằng orElse

`getOrElse` chuyển Option thành một giá trị đơn. Còn `orElse` trả **Option**, giữ lại khả năng vắng mặt sau nhánh dự phòng:

~~~ts
function orElse<A>(
  first: Option<A>,
  alternative: () => Option<A>
): Option<A> {
  return first.tag === "some"
    ? first
    : alternative();
}

const fromProfile: Option<string> = none();
const fromWorkspace: Option<string> = some("fr");
const fromSystem: Option<string> = some("vi");

const chosen = orElse(
  fromProfile,
  () => orElse(fromWorkspace, () => fromSystem)
);
// { tag: "some", value: "fr" }
~~~

Nhánh dự phòng **chỉ chạy nếu nhánh trước là `none`**. Đây là lựa chọn **có ưu tiên** (*left-biased choice*), xét các nguồn từ trái sang phải:

~~~text
Ưu tiên 1: Hồ sơ cá nhân ── some? ──► lấy ngay
             │ none
             ▼
Ưu tiên 2: Không gian làm việc ── some? ──► lấy ngay
             │ none
             ▼
Ưu tiên 3: Cấu hình hệ thống ── some? ──► lấy ngay
             │ none
             ▼
          Không có giá trị
~~~

Đừng nhầm `orElse` với `map` hoặc `flatMap`. `map` biến đổi giá trị bên trong ngữ cảnh, `flatMap` nối bước phụ thuộc khi có giá trị, còn `orElse` lựa chọn **đường thay thế khi không có giá trị**.

### Lựa chọn từ nhiều nguồn

~~~ts
function firstSome<A>(
  sources: readonly (() => Option<A>)[]
): Option<A> {
  for (const source of sources) {
    const candidate = source();
    if (candidate.tag === "some") return candidate;
  }
  return none();
}

const selected = firstSome([
  () => none<string>(),
  () => some("workspace"),
  () => some("system") // Không chạy.
]);
// { tag: "some", value: "workspace" }
~~~

API nhận **factory** để bảo đảm nguồn ưu tiên thấp không bị truy cập khi nguồn ưu tiên cao đã có dữ liệu. Nếu truyền sẵn mảng `Option` được tạo bằng các lời gọi mạng, những lời gọi ấy có thể đã xảy ra trước khi vào `firstSome`.

## 7. Phục hồi lỗi với Result: recover và orElse

Khi có `Result<A, E>`, việc phục hồi cần quyết định **loại lỗi nào được chuyển thành kết quả khác**:

~~~ts
function recover<A, E>(
  result: Result<A, E>,
  onError: (error: E) => A
): A {
  return result.tag === "ok"
    ? result.value
    : onError(result.error);
}

const offline: Result<string, "Unavailable"> =
  err("Unavailable");

const value = recover(offline, error => {
  if (error === "Unavailable") return "Bản lưu cục bộ";
  return "Không có dữ liệu";
});
// "Bản lưu cục bộ"
~~~

`recover` ở trên trả **A**; nghĩa là người gọi không còn biết kết quả vốn là lỗi, trừ khi dùng một kiểu giữ nguồn gốc. Nếu chỉ một số lỗi có thể phục hồi, hãy giữ kiểu `Result` sau xử lý và **truyền tiếp lỗi không được phép phục hồi**:

~~~ts
type ProfileError =
  | { readonly kind: "NotFound" }
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Unauthorized" };

type Profile = {
  readonly name: string;
  readonly mode: "live" | "guest";
};

function recoverNotFound(
  result: Result<Profile, ProfileError>
): Result<Profile, ProfileError> {
  if (result.tag === "ok") return result;

  if (result.error.kind === "NotFound") {
    return ok({ name: "Khách", mode: "guest" });
  }

  // Không tự động bỏ qua Unauthorized hoặc Unavailable.
  return result;
}
~~~

Lỗi `NotFound` trong ví dụ có chính sách chuyển sang hồ sơ khách; lỗi `Unauthorized` không được đổi thành khách, vì đây là tình huống bảo vệ truy cập cần giữ nguyên ý nghĩa.

### Result.orElse trả về Result mới

~~~ts
function orElseResult<A, E, F>(
  first: Result<A, E>,
  alternative: (error: E) => Result<A, F>
): Result<A, F> {
  return first.tag === "ok"
    ? first
    : alternative(first.error);
}

const cached: Result<string, "CacheMiss"> = err("CacheMiss");
const fallback = orElseResult(
  cached,
  _reason => ok<string, "ServiceDown">("Giá trị từ nguồn khác")
);
// { tag: "ok", value: "Giá trị từ nguồn khác" }
~~~

Hàm `orElseResult` cho phép nhánh dự phòng **cũng thất bại**, trả một `Result` để người gọi tiếp tục quyết định. Tuy nhiên, kiểu lỗi mới `F` **thay thế** kiểu lỗi ban đầu `E` nếu nhánh fallback thất bại; muốn giữ cả hai, cần thiết kế lỗi tổng hợp hoặc cấu trúc có lịch sử thử nguồn.

## 8. Chuyển đổi lỗi khác với phục hồi lỗi

`mapError` chỉ đổi **biểu diễn lỗi**, không biến lỗi thành thành công:

~~~ts
function mapError<A, E, F>(
  result: Result<A, E>,
  f: (error: E) => F
): Result<A, F> {
  return result.tag === "error"
    ? err(f(result.error))
    : result;
}

type ApiError = { readonly status: number };
type DomainError =
  | { readonly kind: "Forbidden" }
  | { readonly kind: "ServiceError" };

function classify(error: ApiError): DomainError {
  return error.status === 403
    ? { kind: "Forbidden" }
    : { kind: "ServiceError" };
}

const remote: Result<string, ApiError> =
  err({ status: 403 });

const domainResult = mapError(remote, classify);
// { tag: "error", error: { kind: "Forbidden" } }
~~~

So sánh:

| Phép | Khi có giá trị | Khi vắng mặt/lỗi | Kiểu kết quả |
|---|---|---|---|
| `mapOption(f)` | Đổi giá trị bên trong `some` | Giữ `none` | `Option<B>` |
| `getOrElse(default)` | Lấy giá trị | Dùng mặc định | `A` |
| `orElseOption(fallback)` | Giữ `some` | Thử Option khác | `Option<A>` |
| `mapResult(f)` | Đổi giá trị bên trong `ok` | Giữ lỗi | `Result<B,E>` |
| `mapError(f)` | Giữ thành công | Đổi kiểu lỗi | `Result<A,F>` |
| `recover(onError)` | Lấy giá trị | Biến lỗi thành giá trị | `A` |
| `orElseResult(fallback)` | Giữ thành công | Thử phép tính khác | `Result<A,F>` |

Trong các API thực tế, tên hàm có thể khác: `fold`, `getOrElse`, `unwrapOrElse`, `catchAll`, `orElse`, `recoverWith`. Điều quan trọng là **chữ ký và quy tắc xử lý từng nhánh**. Một API tên `orElse` có thể trả giá trị thường, có thể trả ngữ cảnh, hoặc chỉ xử lý một nhóm lỗi; hãy đọc định nghĩa thay vì suy đoán qua tên.

## 9. Hợp thành giá trị thành công bằng map và flatMap

Phục hồi chỉ là **một phần** của pipeline. Khi bước tiếp theo phụ thuộc vào kết quả trước, ta dùng `flatMap`/`bind` để giữ lỗi trong ngữ cảnh:

~~~ts
function flatMapResult<A, B, E>(
  result: Result<A, E>,
  f: (value: A) => Result<B, E>
): Result<B, E> {
  return result.tag === "ok"
    ? f(result.value)
    : result;
}

type ParseError =
  | { readonly kind: "NotANumber" }
  | { readonly kind: "OutOfRange" };

function parsePercent(raw: string): Result<number, ParseError> {
  if (raw.trim() === "") return err({ kind: "NotANumber" });
  const n = Number(raw);
  if (!Number.isFinite(n)) return err({ kind: "NotANumber" });
  if (n < 0 || n > 100) return err({ kind: "OutOfRange" });
  return ok(n);
}

const valid = flatMapResult(
  parsePercent("25"),
  n => ok<number, ParseError>(n / 100)
); // { tag: "ok", value: 0.25 }
~~~

Nếu `parsePercent` thất bại, callback `n => ...` không chạy, và lỗi được giữ nguyên. `flatMap` không tự phục hồi; nó **truyền thành công sang bước kế tiếp, giữ lỗi cũ khi không thể tiếp tục**.

Về khái niệm:

\[
\operatorname{flatMap}:\operatorname{Result}(A,E)
\rightarrow(A\rightarrow\operatorname{Result}(B,E))
\rightarrow\operatorname{Result}(B,E).
\]

Đó là mô hình kết hợp tính toán thường được gọi là **Monad** cho `Result` với `E` cố định; `map` là phép tương ứng của Functor. `orElseResult` chạy **theo nhánh lỗi**, nghĩa là một hướng hợp thành khác.

### Mặc định trước hay sau kiểm tra?

Giả sử giá trị đầu vào không bắt buộc:

~~~ts
const raw: Option<string> = none();

const rawWithDefault = getOrElse(raw, "25");
const parsed = parsePercent(rawWithDefault);
// { tag: "ok", value: 25 }
~~~

Đây là chính sách hợp lệ nếu thiếu dữ liệu nghĩa là dùng `25`, nhưng **không được tự động thay mọi chuỗi không parse được thành `25`**. «Không nhập» và «nhập sai» là hai trường hợp khác nhau; ứng dụng thường nên báo lỗi cụ thể cho chuỗi sai.

## 10. Toán tử JavaScript: ??, || và ??=

Ở biên dữ liệu thông thường, `??` là cách gọn để cung cấp mặc định khi giá trị là `null` hoặc `undefined`:

~~~ts
const timeoutMs: number | undefined = undefined;
const chosenTimeout = timeoutMs ?? 5000; // 5000

const zeroSetting: number | null = 0;
const emptySetting: string | undefined = "";
const disabledSetting: boolean | undefined = false;

const zero = zeroSetting ?? 5000;        // 0
const empty = emptySetting ?? "mặc định"; // ""
const disabled = disabledSetting ?? true; // false
~~~

Ngược lại, `||` dùng **truthy/falsy** nên có thể thay thế cả `0`, `""` và `false`:

~~~ts
const pageSize = 0;
const withOr = pageSize || 20;   // 20
const withNullish = pageSize ?? 20; // 0
~~~

Trong cấu hình, các giá trị `0` hoặc `false` thường **có ý nghĩa**, nên `??` chính xác hơn nếu chỉ muốn xử lý thiếu dữ liệu.

### Mặc định được đánh giá khi nào?

~~~ts
function loadDefault(): string {
  console.log("load");
  return "vi";
}

const configuredLocale: string | undefined = "en";
const locale = configuredLocale ?? loadDefault();
// "en", không chạy loadDefault.

let preferred: string | null = null;
preferred ??= loadDefault();
// preferred = "vi"; loadDefault chạy một lần.
~~~

`??` và `??=` có tính ngắn mạch: nhánh phải chỉ được đánh giá khi phía trái là `null` hoặc `undefined`. Tuy nhiên, các toán tử này **không phân biệt lý do thiếu** và không biểu diễn kiểu lỗi. Chúng phù hợp với dữ liệu đơn giản; với lỗi nghiệp vụ cần thông tin, sử dụng `Result` hoặc một biểu diễn tương đương.

**Lưu ý thực tế:** một thuộc tính không có trên object và một thuộc tính được đặt tường minh bằng `undefined` có thể được xử lý giống nhau qua `??`, dù đôi khi nghiệp vụ cần phân biệt. Khi cần, kiểm tra sự có mặt của thuộc tính bằng một cơ chế thích hợp trước khi quyết định mặc định.

## 11. Ví dụ nghiệp vụ: chọn cấu hình theo thứ tự ưu tiên

Một hệ thống có ba nguồn cấu hình ngôn ngữ:

1. Tùy chọn của người dùng.
2. Tùy chọn của không gian làm việc.
3. Mặc định toàn hệ thống.

Các nguồn đều trả `Option<string>`; tên nguồn được giữ cùng kết quả để người gọi biết **giá trị đến từ đâu**.

~~~ts
type SourceName = "user" | "workspace" | "system";

type Sourced<A> = {
  readonly value: A;
  readonly source: SourceName;
};

function firstAvailable<A>(
  sources: readonly {
    readonly name: SourceName;
    readonly load: () => Option<A>;
  }[]
): Option<Sourced<A>> {
  for (const source of sources) {
    const item = source.load();
    if (item.tag === "some") {
      return some({ value: item.value, source: source.name });
    }
  }
  return none();
}

const selection = firstAvailable([
  { name: "user", load: () => none<string>() },
  { name: "workspace", load: () => some("en") },
  { name: "system", load: () => some("vi") }
]);

// { tag: "some", value: { value: "en", source: "workspace" } }
~~~

Chương trình trên có **quy tắc ưu tiên được mã hóa rõ ràng**. Nguồn `system` không được gọi khi `workspace` đã có giá trị. Do các hàm `load` trong ví dụ thuần, ta có thể kiểm thử từng nhánh và kết quả mà không cần kết nối ngoài.

### Phân biệt không tìm thấy với lỗi đọc cấu hình

Nếu một nguồn có thể trả lỗi, `Option` thuần túy không đủ để biểu diễn. Ta có thể dùng:

\[
\operatorname{Result}(\operatorname{Option}(A),E).
\]

Nó cho ba khả năng phân biệt: `ok(some(a))`, `ok(none)` và `error(e)`.

~~~ts
type ConfigError =
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Forbidden" };

type ConfigRead = Result<Option<string>, ConfigError>;

function chooseConfig(
  readUser: () => ConfigRead,
  readWorkspace: () => ConfigRead
): ConfigRead {
  const user = readUser();
  if (user.tag === "error") return user;
  if (user.value.tag === "some") return user;

  const workspace = readWorkspace();
  if (workspace.tag === "error") return workspace;
  if (workspace.value.tag === "some") return workspace;

  return ok(some("vi"));
}
~~~

Trong thiết kế này, **chỉ `ok(none)` được phép chuyển sang nguồn kế tiếp**. Một lỗi đọc nguồn hiện tại được giữ lại để tránh che giấu sự cố. Nếu nghiệp vụ cho phép fallback khi `Unavailable`, hãy bổ sung **một nhánh cụ thể** cho lỗi đó; đừng gộp mọi `error` thành `none`.

## 12. Phục hồi theo chính sách: lỗi nào có thể thay thế?

Một quy tắc vận hành có thể là:

- `NotFound`: tạo giá trị mới hoặc dùng mặc định, nếu thiếu dữ liệu là bình thường.
- `Unavailable`: thử cache gần nhất còn hợp lệ, nếu ứng dụng cho phép dữ liệu cũ.
- `InvalidInput`: trả lỗi cho người nhập sửa dữ liệu.
- `Unauthorized` / `Forbidden`: không tự động thay bằng dữ liệu từ nguồn khác có thể vượt quyền.

Lưu ý: đây là **ví dụ chính sách**, không phải một quy luật chung cho mọi hệ thống. Nghĩa của `NotFound` và quyền cho phép fallback phụ thuộc miền nghiệp vụ.

~~~ts
type DataError =
  | { readonly kind: "NotFound" }
  | { readonly kind: "Unavailable" }
  | { readonly kind: "InvalidInput"; readonly field: string }
  | { readonly kind: "Forbidden" };

type DocumentData = {
  readonly id: string;
  readonly content: string;
};

function chooseDocument(
  remote: Result<DocumentData, DataError>,
  readLocal: () => Option<DocumentData>
): Result<DocumentData, DataError> {
  if (remote.tag === "ok") return remote;

  if (remote.error.kind !== "Unavailable") {
    return remote;
  }

  const cached = readLocal();
  return cached.tag === "some"
    ? ok(cached.value)
    : remote;
}
~~~

`chooseDocument` chỉ thử cache cho lỗi `Unavailable`. Nếu cache cũng thiếu, hàm giữ **lỗi gốc**, không tạo thông báo sai rằng «tài liệu không tồn tại». Việc lựa chọn giữa lỗi gốc, lỗi cache hay lỗi tổng hợp cần dựa trên thông tin nào quan trọng nhất cho người gọi.

### Đừng bỏ qua tính hợp lệ của cache

Trong chương trình thật, `readLocal` cần kiểm tra TTL, phiên bản dữ liệu, quyền truy cập và khả năng dùng dữ liệu cũ cho thao tác hiện tại. Dữ liệu dự phòng có thể phù hợp cho **hiển thị đọc**, nhưng không phù hợp cho **giao dịch cần thông tin chính xác tức thời**.

## 13. Phục hồi bất đồng bộ: chỉ chạy nhánh sau khi nhánh trước thất bại

Khi phép tính trả `Promise<Result<A,E>>`, lựa chọn nguồn thay thế cần được thực hiện **theo tuần tự** nếu chính sách ưu tiên yêu cầu vậy.

~~~ts
async function orElseAsync<A, E>(
  first: () => Promise<Result<A, E>>,
  fallback: (error: E) => Promise<Result<A, E>>
): Promise<Result<A, E>> {
  const primary = await first();
  return primary.tag === "ok"
    ? primary
    : fallback(primary.error);
}

type NetworkError = { readonly kind: "Unavailable" };

declare function loadPrimary(): Promise<Result<string, NetworkError>>;
declare function loadBackup(): Promise<Result<string, NetworkError>>;

async function readWithBackup(): Promise<Result<string, NetworkError>> {
  return orElseAsync(
    loadPrimary,
    error => error.kind === "Unavailable"
      ? loadBackup()
      : Promise.resolve(err(error))
  );
}
~~~

`loadBackup` chỉ được gọi nếu `loadPrimary` trả về nhánh lỗi. Điều này khác với:

~~~ts
// Hai lời gọi đều bắt đầu ngay, dù primary có thể thành công.
const both = Promise.all([loadPrimary(), loadBackup()]);
~~~

`Promise.all` phù hợp khi **cần cả hai kết quả** và có chính sách xử lý nhiều thao tác; nó không đại diện cho chiến lược ưu tiên «chỉ gọi backup khi primary thất bại».

### Promise bị reject khác với Result.error

Đoạn `orElseAsync` ở trên xử lý **giá trị `Result.error`**. Nếu `first()` ném lỗi hoặc promise bị reject trước khi trả `Result`, ngoại lệ **không đi vào callback `fallback`**. Có hai lựa chọn:

1. Quy định adapter của nguồn luôn bắt ngoại lệ dự kiến và chuyển thành `Result.error` có kiểu.
2. Dùng `try/catch` ở ranh giới I/O, phân loại lỗi rồi quyết định có thử nguồn khác hay truyền lỗi lên.

~~~ts
type FetchError =
  | { readonly kind: "Unavailable" }
  | { readonly kind: "Unexpected"; readonly cause: unknown };

async function safeFetch(
  fetcher: () => Promise<string>
): Promise<Result<string, FetchError>> {
  try {
    return ok(await fetcher());
  } catch (cause: unknown) {
    return err({ kind: "Unexpected", cause });
  }
}
~~~

Adapter minh họa trên gom tất cả ngoại lệ vào `Unexpected` để người gọi **phân loại tiếp**, không mặc định mọi ngoại lệ đều là lỗi mạng có thể phục hồi. Trong ứng dụng thật, nên nhận diện từng loại lỗi từ giao thức/driver thay vì đoán từ mọi đối tượng được ném.

## 14. Retry, fallback, timeout và cancellation là bốn quyết định khác nhau

| Cơ chế | Ý định | Ví dụ |
|---|---|---|
| **Retry** | Thử lại **cùng nguồn/cùng thao tác** | Gọi lại API sau lỗi tạm thời |
| **Fallback** | Chuyển sang **nguồn hoặc cách xử lý khác** | Dùng cache khi API không sẵn sàng |
| **Timeout** | Giới hạn thời gian chờ theo hợp đồng | Dừng đợi API quá chậm |
| **Cancellation** | Yêu cầu ngừng công việc đang chạy | Người dùng đóng màn hình, không cần kết quả |

Các cơ chế có thể kết hợp nhưng không thay thế nhau. Một pipeline hợp lý có thể là **thử primary một số lần theo giới hạn → nếu vẫn lỗi loại phù hợp thì thử backup → nếu không còn lựa chọn thì trả lỗi**.

Không được giả định retry luôn an toàn. Gửi đơn hàng, thanh toán hoặc gửi email có thể tạo tác dụng phụ dù lần gọi trước báo timeout. Nếu thử lại, phải có cơ chế tránh thực hiện trùng (*idempotency key*, kiểm tra trạng thái, transaction phù hợp).

### Timeout không mặc nhiên dừng I/O

Một `Promise.race` giữa lời gọi mạng và timer có thể làm promise kết quả hoàn tất sớm, nhưng **công việc mạng cũ vẫn có thể tiếp tục** nếu không có cơ chế hủy thực. Với JavaScript, có thể dùng `AbortController`/`AbortSignal` khi API hỗ trợ, và chờ/giải phóng tài nguyên theo hợp đồng của driver.

~~~ts
async function fetchText(
  url: string,
  signal: AbortSignal
): Promise<string> {
  const response = await fetch(url, { signal });
  if (!response.ok) throw new Error("HTTP " + response.status);
  return response.text();
}
~~~

Lời gọi `fetch` nhận tín hiệu hủy, nhưng **không phải mọi tác vụ bất đồng bộ đều hỗ trợ hủy**. Khi có hủy từ người dùng, thường nên giữ trạng thái «đã hủy» và ngừng pipeline, thay vì chạy fallback khiến công việc còn tiếp tục dù người dùng không cần.

### Thứ tự khi kết hợp chính sách

~~~text
                   Yêu cầu dữ liệu
                         │
                         ▼
             Đọc primary (có timeout)
                 /             \
            Thành công          Lỗi
                │                │
                ▼                ▼
             Trả kết quả    Phân loại lỗi
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
               Có thể retry?          Không thể retry
                     │                       │
             Thử lại có giới hạn       Fallback được phép?
                                             │
                                    Có ──────┴────── Không
                                     │               │
                                     ▼               ▼
                                  Đọc backup       Trả lỗi
~~~

Đây chỉ là **sơ đồ chính sách**, không có nghĩa mọi lỗi đều phải retry trước khi fallback. Chính sách phụ thuộc độ trễ, chi phí, mức độ quan trọng của dữ liệu, quyền truy cập và tác dụng phụ.

## 15. Ghi lại nguồn gốc giá trị sau phục hồi

Một API chỉ trả `A` sau fallback có thể khiến nơi sử dụng **không biết chất lượng hoặc nguồn gốc của dữ liệu**. Trong những trường hợp có ý nghĩa, hãy dùng kiểu kết quả có metadata:

~~~ts
type DataSource = "primary" | "cache" | "default";

type Resolved<A> = {
  readonly value: A;
  readonly source: DataSource;
  readonly isStale: boolean;
};

function resolveTheme(
  chosen: Option<string>,
  cached: Option<string>
): Resolved<string> {
  if (chosen.tag === "some") {
    return { value: chosen.value, source: "primary", isStale: false };
  }
  if (cached.tag === "some") {
    return { value: cached.value, source: "cache", isStale: true };
  }
  return { value: "light", source: "default", isStale: false };
}
~~~

Với dữ liệu sản phẩm hoặc tài chính, metadata có thể cần thêm **thời gian cập nhật, phiên bản, nguồn, mức xác thực**. `isStale` không nên được điền tùy tiện; ví dụ này đặt giá trị cố định chỉ để minh họa nhánh, còn ứng dụng thật phải dựa vào metadata của bản lưu.

### Logging là tác dụng phụ, hãy đặt ranh giới rõ

Nếu `resolveTheme` là hàm thuần, ta có thể kiểm thử quyết định phục hồi bằng dữ liệu đầu vào. Lớp điều phối có thể nhận `Resolved` rồi ghi metric hoặc cảnh báo «đã dùng cache».

~~~ts
const resolved = resolveTheme(none(), some("dark"));

if (resolved.source === "cache") {
  console.info("Đang hiển thị dữ liệu dự phòng");
}
~~~

Tách quyết định thuần khỏi ghi log giúp tránh tình trạng **tính lại một biểu thức sinh thêm sự kiện**. Tuy nhiên, thông tin quan trọng như số lần truy vấn primary thất bại cần được đo ở ranh giới thực hiện I/O, nơi ứng dụng biết số lượt thử thực tế.

## 16. Quy luật của phép chọn ưu tiên và giới hạn khi biến đổi

Xét phép chọn ưu tiên trên `Option`:

\[
x \mathbin{\lhd} y =
\begin{cases}
x & \text{nếu }x=\operatorname{Some}(a),\\
y & \text{nếu }x=\operatorname{None}.
\end{cases}
\]

Với các giá trị `Option` thuần, ta có:

- `None` là **đơn vị hai phía**: `None ◁ x = x` và `x ◁ None = x`.
- Phép chọn này **kết hợp**: `(x ◁ y) ◁ z = x ◁ (y ◁ z)`.
- Nó **không giao hoán**: `Some("A") ◁ Some("B")` chọn `"A"`, còn đổi thứ tự sẽ chọn `"B"`.

Do vậy, các nguồn dự phòng có thể được **nhóm** khác nhau nhưng phải giữ nguyên thứ tự ưu tiên. Các luật này gắn với ý nghĩa **chọn Some đầu tiên**, không yêu cầu thực thi mọi factory.

~~~ts
const a: Option<string> = none();
const b: Option<string> = some("B");
const c: Option<string> = some("C");

const left = orElse(orElse(a, () => b), () => c);
const right = orElse(a, () => orElse(b, () => c));
// Cả hai chọn Some("B").
~~~

Với các factory có ghi log, gọi I/O, thay đổi trạng thái hoặc có thể ném lỗi, **chỉ so sánh giá trị trả về chưa đủ** để kết luận mọi phép tái cấu trúc có cùng hành vi. Các luật đại số được phát biểu ở tầng **giá trị thuần**; ranh giới tác dụng phụ phải được mô tả riêng.

### Tương tác với map

Với hàm thuần `f: A -> B` và phép `mapOption`, phép chọn ưu tiên tương thích với biến đổi giá trị:

\[
\operatorname{map}(f,\,x\lhd y)
=\operatorname{map}(f,x)\lhd\operatorname{map}(f,y).
\]

Tính chất này cho phép **chọn nguồn trước rồi định dạng giá trị**, hoặc **định dạng các nguồn đã có rồi chọn**, nếu việc định dạng thuần, kết thúc và không thay đổi điều kiện tồn tại. Trong chương trình có đánh giá nghiêm ngặt, cách thứ hai có thể tốn công tính cho nguồn không được chọn; dùng factory khi muốn giữ tính lười.

## 17. Khi nào không nên phục hồi?

Phục hồi lỗi không có nghĩa **luôn cố trả thành công**. Một số lỗi phải được giữ nguyên hoặc nâng cấp lên lớp điều phối:

- **Không được phép:** Không đổi lỗi phân quyền thành kết quả từ nguồn yếu hơn khi điều đó vượt quyền truy cập.
- **Dữ liệu không hợp lệ:** Không áp mặc định để che đầu vào sai mà người dùng có thể sửa.
- **Vi phạm bất biến nghiệp vụ:** Không dùng giá trị thay thế có thể tạo đơn hàng, số dư hoặc trạng thái không hợp lệ.
- **Thao tác có tác dụng phụ không rõ trạng thái:** Không gửi lại hoặc chuyển sang nguồn khác trước khi biết thao tác trước đã thực hiện hay chưa.
- **Hủy từ người dùng:** Không xem việc hủy là lý do tự động tiếp tục thử một nguồn mới.

Một chính sách tốt xác định **những lỗi phục hồi được**, **nguồn dự phòng được phép** và **người chịu trách nhiệm khi không có nguồn nào thành công**. Khi đó, chữ ký của hàm phản ánh đường đi thông tin thay vì biến mọi thất bại thành một giá trị tưởng như hợp lệ.

## 18. Kiểm thử các nhánh phục hồi

Kiểm thử nên bao phủ cả **kết quả** lẫn **số lần gọi nguồn dự phòng**:

~~~ts
const calls: string[] = [];

const selected = firstSome([
  () => {
    calls.push("primary");
    return none<string>();
  },
  () => {
    calls.push("secondary");
    return some("found");
  },
  () => {
    calls.push("default");
    return some("fallback");
  }
]);

console.assert(selected.tag === "some");
console.assert(
  JSON.stringify(calls) === JSON.stringify([
    "primary",
    "secondary"
  ])
);
~~~

`firstSome` ở mục 6 nhận danh sách **factory**, nên cách thử đúng là truyền từng hàm như trên. Khi cần kiểm tra cả **nguồn gốc giá trị**, sử dụng giao diện `firstAvailable` ở mục 11, vốn nhận các đối tượng có `name` và `load`:

~~~ts
const calls2: string[] = [];
const selected2 = firstAvailable([
  { name: "user", load: () => {
    calls2.push("user");
    return none<string>();
  } },
  { name: "workspace", load: () => {
    calls2.push("workspace");
    return some("found");
  } },
  { name: "system", load: () => {
    calls2.push("system");
    return some("fallback");
  } }
]);
// selected2 = { tag: "some",
//   value: { value: "found", source: "workspace" } }
// calls2 = ["user", "workspace"]; system không chạy.
~~~

Với unit test nghiêm ngặt, cần thống nhất **một chữ ký hàm cho mỗi snippet** và dùng hàm giả (*stub/mock*) để kiểm số lần gọi. Đừng kiểm thử chỉ một đường thành công.

| Kịch bản | Kỳ vọng cần xác minh |
|---|---|
| Primary có giá trị | Không gọi fallback |
| Primary thiếu dữ liệu hợp lệ | Chọn nguồn tiếp theo đúng thứ tự |
| Tất cả nguồn đều thiếu | Trả `none` hoặc mặc định theo hợp đồng |
| Lỗi `Unavailable` được phép fallback | Gọi backup một lần; giữ thông tin nguồn |
| Lỗi `Forbidden` | Không gọi backup trái chính sách |
| Backup cũng lỗi | Trả lỗi nào và có giữ nguyên nhân gốc không |
| Mặc định có chi phí | Không tính mặc định khi không cần |
| Giá trị `0`, `false` hoặc `""` | Không bị nhầm thành thiếu dữ liệu |
| I/O bị hủy | Ngừng chuỗi phục hồi, không kích hoạt nguồn mới |
| Retry sau thao tác có hiệu ứng | Có bảo vệ chống thực hiện trùng |

## 19. Bài tập vận dụng

**Bài 1 — Chọn toán tử.** Cho `pageSize = 0` và giá trị mặc định là `20`. Kết quả của `pageSize || 20` và `pageSize ?? 20` là gì? Cách nào phù hợp khi `0` có ý nghĩa nghiệp vụ?

**Bài 2 — Option và default.** Cho `some("en")` và `none<string>()`. Viết `getOrElse` để dùng mặc định `"vi"`; phân biệt dùng mặc định tính sẵn với dùng factory.

**Bài 3 — Nhánh ưu tiên.** Có nguồn A trả `none`, B trả `some("B")`, C trả `some("C")`. `firstSome([A,B,C])` chọn gì và nguồn C có được gọi không? Vì sao?

**Bài 4 — Không che lỗi.** Hàm đọc hồ sơ trả `Result<Option<Profile>, ProfileError>`. Những trường hợp nào tương ứng với «có dữ liệu», «không tìm thấy nhưng truy vấn thành công», và «lỗi truy vấn»? Trường hợp nào nên thử mặc định?

**Bài 5 — Chuyển lỗi hay phục hồi.** API trả lỗi HTTP 403. Khi nào dùng `mapError` và khi nào dùng `recover`? Tại sao không nên biến 403 thành hồ sơ khách trong mọi ngữ cảnh?

**Bài 6 — Lazy fallback.** Một hàm `loadDefault()` vừa tốn thời gian vừa có thể ghi log. Vì sao `getOrElse(some("en"), loadDefault())` vẫn chạy `loadDefault` trong JavaScript? Hãy viết biến thể chỉ gọi khi thiếu dữ liệu.

**Bài 7 — Kết hợp async.** `loadPrimary()` trả `Promise<Result<A,E>>`. Nếu nó báo `Result.error`, ta muốn gọi `loadBackup()`; nếu nó thành công thì không gọi backup. Viết luồng xử lý và giải thích vì sao `Promise.all` không diễn đạt đúng chính sách.

**Bài 8 — Lỗi kép.** Primary và backup cùng thất bại. Hãy đề xuất kiểu lỗi giữ được nguồn gốc của hai lần thất bại. Đâu là đánh đổi giữa giữ mọi thông tin và chỉ giữ lỗi cuối?

**Bài 9 — Luật đại số.** Với `x = none`, `y = some("B")`, `z = some("C")`, tính `(x ◁ y) ◁ z` và `x ◁ (y ◁ z)`. Phép chọn ưu tiên có giao hoán không?

**Bài 10 — Chính sách cache.** Hệ thống đọc giá sản phẩm để tính tiền. API lỗi `Unavailable` và cache đã quá hạn một ngày. Có nên dùng ngay cache làm giá tính tiền không? Cần thêm những thông tin nào trước khi quyết định?

### Gợi ý đáp án

1. `0 || 20` là `20`; `0 ?? 20` là `0`. Khi chỉ muốn mặc định cho `null`/`undefined`, dùng `??`.
2. `getOrElse(some("en"), "vi")` trả `"en"`, còn `getOrElse(none<string>(), "vi")` trả `"vi"`. Dùng `getOrElseLazy(option, () => createDefault())` khi chỉ muốn tạo mặc định khi cần.
3. Chọn `some("B")`; vì B đã có giá trị nên C không được gọi trong cách triển khai nhận factory và duyệt lần lượt.
4. `ok(some(profile))` là có dữ liệu; `ok(none)` là truy vấn thành công nhưng không có dữ liệu; `error(e)` là truy vấn thất bại. Chỉ nên mặc định ở những trường hợp được chính sách cho phép, thường là `ok(none)`.
5. `mapError` giữ nguyên nhánh lỗi, chỉ đổi 403 thành lỗi miền như `Forbidden`. `recover` tạo giá trị thay thế. Không tự biến 403 thành khách vì có thể che lỗi phân quyền và làm lộ dữ liệu.
6. JavaScript đánh giá đối số trước lời gọi. Dùng `getOrElseLazy(some("en"), () => loadDefault())`.
7. Chờ primary; nếu `ok` trả ngay, nếu `error` thì gọi backup. `Promise.all` khởi động hai nguồn, trái với yêu cầu chỉ truy vấn backup sau thất bại.
8. Có thể dùng `{ kind: "AllSourcesFailed", failures: [{source:"primary", error:e1},{source:"backup",error:e2}] }`. Giữ mọi lỗi tăng khả năng chẩn đoán nhưng cần kiểm soát kích thước, thông tin nhạy cảm và cách hiển thị cho người dùng.
9. Cả hai đều chọn `some("B")` do luật kết hợp. Không giao hoán: `some("A") ◁ some("B")` khác `some("B") ◁ some("A")`.
10. Không nên tự động dùng cache cũ làm giá thanh toán. Cần biết chính sách giá, thời gian hiệu lực, sự đồng ý của người dùng, tính nhất quán với đơn hàng và cách xác nhận giá từ nguồn có thẩm quyền.

## 20. Checklist thiết kế phục hồi lỗi

1. **Phân loại trạng thái:** Thiếu dữ liệu có phải lỗi không? Loại lỗi nào được phép phục hồi?
2. **Chữ ký:** Cần trả `A`, `Option<A>` hay `Result<A,E>`? Có cần lưu thông tin nguồn gốc?
3. **Giá trị mặc định:** Mặc định có hợp lệ, an toàn và được công bố trong nghiệp vụ không?
4. **Tính lười:** Nhánh dự phòng chỉ được tính khi cần hay vô tình khởi động I/O trước?
5. **Thứ tự nguồn:** Có quy tắc ưu tiên rõ ràng, không phụ thuộc thứ tự bất ngờ của tác vụ đồng thời không?
6. **Bảo toàn lỗi:** Fallback thất bại có giữ nguyên nhân gốc hoặc ít nhất một mã lỗi có thể chẩn đoán không?
7. **An toàn và quyền truy cập:** Việc dùng nguồn dự phòng có vượt quyền hoặc dùng dữ liệu quá hạn không?
8. **Retry/cancel:** Có giới hạn thử lại, cách hủy I/O thật, cơ chế tránh thực thi trùng không?
9. **Tác dụng phụ:** Quyết định phục hồi có được tách khỏi ghi log, gọi mạng hoặc cập nhật trạng thái ngoài không?
10. **Kiểm thử:** Có trường hợp `0`, `false`, `""`, tất cả nguồn thiếu, primary thành công, lỗi không phục hồi và hủy giữa chừng không?

Phục hồi lỗi trong lập trình hàm là **một phép lựa chọn có hợp đồng**, không đơn giản là bắt mọi ngoại lệ rồi trả một giá trị bất kỳ. `Option` mô hình hóa **vắng mặt**, `Result` giữ **thông tin lỗi**, `getOrElse` dùng mặc định, `orElse` chọn nhánh thay thế và `mapError` phân loại lỗi mà không che giấu chúng. Khi các quyết định ấy được biểu diễn bằng hàm thuần, kiểu dữ liệu rõ ràng và chính sách ưu tiên có thể kiểm thử, hệ thống sẽ dễ suy luận hơn; còn I/O, retry và hủy vẫn phải được quản lý ở ranh giới thực thi thực tế.
