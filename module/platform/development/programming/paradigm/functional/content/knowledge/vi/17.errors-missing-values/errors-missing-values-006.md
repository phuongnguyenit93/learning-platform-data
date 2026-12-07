# Dừng ở lỗi đầu tiên hoặc tích lũy mọi lỗi độc lập

Khi nhận dữ liệu từ người dùng, đọc cấu hình hoặc thực hiện một quy trình nghiệp vụ, chương trình thường gặp hai loại câu hỏi:

- **Bước tiếp theo có cần kết quả hợp lệ của bước trước không?** Nếu có, khi bước trước thất bại, việc tiếp tục có thể vô nghĩa hoặc nguy hiểm.
- **Nhiều phép kiểm tra có thể thực hiện độc lập không?** Nếu có, việc dừng ngay ở lỗi đầu tiên khiến người dùng phải sửa và gửi lại dữ liệu nhiều lần.

Hai tình huống ấy dẫn đến hai chiến lược xử lý lỗi quan trọng trong **Functional Programming**:

1. **Fail-fast:** dừng chuỗi xử lý tại lỗi đầu tiên và chuyển lỗi đó tới người gọi.
2. **Error accumulation:** thực hiện những phép kiểm tra độc lập, rồi **tích lũy tất cả lỗi** vào một kết quả có kiểu rõ ràng.

Cả hai đều có thể được viết bằng **hàm thuần**, **dữ liệu bất biến** và **kiểu dữ liệu đại số**. Nhưng chúng có quy tắc kết hợp khác nhau: fail-fast thường dùng `Result`/`Either` cùng `flatMap` (Monad), còn tích lũy lỗi thường dùng `Validation` cùng `ap` (Applicative) và phép gộp lỗi có tính kết hợp.

Bài này thuộc chương **Lỗi và giá trị thiếu**. Mục tiêu không phải tuyên bố chiến lược nào luôn tốt hơn, mà là xác định **phụ thuộc dữ liệu, nhu cầu thông báo lỗi và ranh giới tác dụng phụ** để chọn đúng chiến lược.

Sau bài học, bạn sẽ có thể:

- Phân biệt giá trị vắng mặt, dữ liệu sai, lỗi nghiệp vụ và lỗi hệ thống.
- Viết pipeline `Result` dừng tại lỗi đầu tiên bằng `flatMap`.
- Viết bộ kiểm tra `Validation` tích lũy nhiều lỗi độc lập bằng `ap`.
- Giải thích vì sao danh sách lỗi cần phép gộp có luật, và vì sao **thứ tự thông báo lỗi** vẫn quan trọng.
- Kết hợp hai chiến lược theo từng giai đoạn mà không làm mất thông tin lỗi.
- Nhận diện các bẫy về eager evaluation, ngoại lệ, I/O, bất đồng bộ và kiểm thử.

## 1. Cùng là “lỗi”, nhưng không phải cùng một ý nghĩa

Giả sử ứng dụng nhận dữ liệu đăng ký:

~~~ts
type RawSignup = Readonly<{
  displayName: string;
  email: string;
  ageText: string;
}>;

const input: RawSignup = {
  displayName: "A",
  email: "khong-phai-email",
  ageText: "mười tám",
};
~~~

Ta có thể phát hiện **cả ba trường sai mà không cần kết quả của trường khác**. Đối với giao diện biểu mẫu, trả đủ ba lỗi thường hữu ích hơn chỉ trả “Tên quá ngắn”.

Ngược lại, quy trình đặt hàng có dạng:

~~~text
Chuỗi số lượng
      │
      ▼
Phân tích thành số nguyên
      │  thất bại → báo lỗi và dừng
      ▼
Kiểm tra số lượng tồn kho
      │  thất bại → báo lỗi và dừng
      ▼
Tính tổng tiền và lập báo giá
~~~

Không thể kiểm tra tồn kho theo `quantity` nếu chuỗi số lượng chưa được chuyển thành số nguyên hợp lệ. Trong trường hợp này, **thứ tự và sự phụ thuộc** làm cho fail-fast phù hợp.

| Trường hợp | Cách biểu diễn gợi ý | Ý nghĩa |
| --- | --- | --- |
| Có thể không tồn tại nhưng không phải lỗi | `Option<A>` hoặc `A \| null` | Không tìm thấy hoặc không được cung cấp |
| Một bước nghiệp vụ có thể thất bại | `Result<A, E>` | Thành công hoặc một lỗi cần xử lý |
| Nhiều phép kiểm tra độc lập có thể thất bại | `Validation<A, E>` | Thành công hoặc nhiều lỗi |
| Dịch vụ, mạng hoặc lưu trữ có thể thất bại khi chạy | `Task<Result<A, E>>` hay mô hình hiệu ứng tương đương | Thời điểm thực thi và lỗi I/O cần được quản lý |

Không nên coi **`null`, `None`, lỗi xác thực và ngoại lệ hệ thống** là những cách viết thay thế cho nhau. “Không tìm thấy đơn hàng” có thể là kết quả nghiệp vụ bình thường; “database không kết nối được” là lỗi hạ tầng; “số lượng âm” là dữ liệu không hợp lệ. Những trường hợp này dẫn đến hành động khác nhau.

## 2. Biểu diễn lỗi như dữ liệu có cấu trúc

Trả chuỗi `"Sai đầu vào"` từ mọi nơi làm người gọi khó biết trường nào có vấn đề, có thể hiển thị thông báo nào và có nên thử lại không. Một mô hình lỗi đơn giản hơn là **đặt tên trường và mã lỗi**:

~~~ts
type Issue = Readonly<{
  field: string;
  code: string;
  message: string;
}>;

function issue(
  field: string,
  code: string,
  message: string
): Issue {
  return { field, code, message };
}
~~~

Ví dụ:

~~~ts
const missingName = issue(
  "displayName",
  "TOO_SHORT",
  "Tên phải có ít nhất 2 ký tự"
);

console.assert(missingName.field === "displayName");
console.assert(missingName.code === "TOO_SHORT");
~~~

`field` giúp giao diện gắn lỗi vào trường tương ứng; `code` giúp phân loại và quốc tế hóa; `message` là mô tả phù hợp với người dùng hoặc môi trường hiển thị đã chọn. Trong hệ thống nhiều ngôn ngữ, thông thường có thể dùng **mã lỗi + tham số**, rồi tạo thông điệp ở lớp giao diện, thay vì cố định nội dung tiếng Việt trong lõi nghiệp vụ.

Đây là một **giá trị**: hàm tạo lỗi chỉ nhận dữ liệu và trả đối tượng; nó không tự ghi log, hiển thị toast hay ném ngoại lệ. Phần hiển thị sẽ quyết định làm gì với giá trị lỗi đó.

## 3. Fail-fast bằng Result và flatMap

Một kiểu `Result<A, E>` biểu diễn hai trường hợp: thành công với `A` hoặc thất bại với `E`:

~~~ts
type Result<A, E> =
  | Readonly<{ ok: true; value: A }>
  | Readonly<{ ok: false; error: E }>;

const succeed = <A, E = never>(value: A): Result<A, E> =>
  ({ ok: true, value });

const fail = <A, E>(error: E): Result<A, E> =>
  ({ ok: false, error });

function flatMapResult<A, B, E>(
  current: Result<A, E>,
  next: (value: A) => Result<B, E>
): Result<B, E> {
  return current.ok
    ? next(current.value)
    : current;
}

function mapResult<A, B, E>(
  current: Result<A, E>,
  transform: (value: A) => B
): Result<B, E> {
  return current.ok
    ? succeed<B, E>(transform(current.value))
    : current;
}
~~~

`flatMapResult` nhận một callback **trả `Result`**. Nếu bước hiện tại đã thất bại, nó **không gọi callback** mà chuyển tiếp lỗi. Nếu bước hiện tại thành công, nó đưa giá trị cho bước tiếp theo và trả thẳng `Result` của bước ấy.

`mapResult` khác ở chỗ callback trả một giá trị `B` thông thường; `mapResult` đặt `B` vào trạng thái thành công. Dùng `map` khi chỉ biến đổi kết quả, dùng `flatMap` khi bước tiếp theo **cũng có thể thất bại**.

### Ví dụ: kiểm tra số lượng rồi lập báo giá

Ta dùng `number` cho số lượng nguyên an toàn và `bigint` cho số xu:

~~~ts
function parseQuantity(raw: string): Result<number, Issue> {
  if (!/^[1-9]\d*$/.test(raw)) {
    return fail<number, Issue>(issue(
      "quantity",
      "INVALID_QUANTITY",
      "Số lượng phải là số nguyên dương"
    ));
  }

  const quantity = Number(raw);
  if (!Number.isSafeInteger(quantity)) {
    return fail<number, Issue>(issue(
      "quantity",
      "OUT_OF_RANGE",
      "Số lượng vượt phạm vi số nguyên an toàn"
    ));
  }

  return succeed(quantity);
}

function checkStock(
  quantity: number,
  available: number
): Result<number, Issue> {
  return quantity <= available
    ? succeed(quantity)
    : fail<number, Issue>(issue(
        "quantity",
        "INSUFFICIENT_STOCK",
        "Số lượng vượt lượng hàng hiện có"
      ));
}

function quoteTotalCents(quantity: number): bigint {
  return BigInt(quantity) * 25_000n;
}

function createQuote(
  rawQuantity: string,
  available: number
): Result<bigint, Issue> {
  const parsed = parseQuantity(rawQuantity);
  const checked = flatMapResult(
    parsed,
    (quantity) => checkStock(quantity, available)
  );
  return mapResult(checked, quoteTotalCents);
}

const accepted = createQuote("3", 5);
const malformed = createQuote("abc", 5);
const outOfStock = createQuote("8", 5);

console.assert(accepted.ok && accepted.value === 75_000n);
console.assert(!malformed.ok && malformed.error.code ===
  "INVALID_QUANTITY");
console.assert(!outOfStock.ok && outOfStock.error.code ===
  "INSUFFICIENT_STOCK");
~~~

**Luồng ý nghĩa:**

1. Nếu chuỗi số lượng không hợp lệ, không tồn tại số lượng để kiểm tra tồn kho.
2. Nếu tồn kho không đủ, không cần tính báo giá thành công.
3. Nếu cả hai điều kiện đạt, ta tính số tiền thuần và bọc thành công.

Ví dụ giả định `available` đã là số nguyên không âm được xác thực tại ranh giới. Nếu dữ liệu tồn kho lấy từ cơ sở dữ liệu, phép kiểm tra còn cần chính sách về đồng thời và tính nhất quán; **kết quả kiểm tra thuần không tự bảo đảm hàng vẫn còn khi ghi đơn**.

### Tại sao không dùng giá trị đặc biệt?

Một hàm trả `-1` khi lỗi, `0` khi không có kết quả và số dương khi thành công có thể dẫn tới nhầm lẫn giữa các trường hợp. `Result` buộc người đọc phải phân biệt **nhánh `ok` và nhánh `error`** trước khi dùng kết quả.

## 4. Fail-fast theo giá trị không đồng nghĩa “mọi công việc sau được ngăn chạy”

Điểm cần chính xác với JavaScript/TypeScript: **đối số được đánh giá trước khi lời gọi hàm bắt đầu**. Vì thế, hai cách viết sau không có cùng ý nghĩa điều khiển:

~~~ts
const trace: string[] = [];

function stepTwo(): Result<number, Issue> {
  trace.push("đã chạy bước hai");
  return succeed(2);
}

const previous: Result<number, Issue> =
  fail<number, Issue>(issue("stepOne", "FAILED", "Bước một thất bại"));

const nested = flatMapResult(previous, (_value) => stepTwo());
console.assert(!nested.ok);
console.assert(trace.length === 0); // Callback không được gọi.

// Tạo kết quả bước hai TRƯỚC lời gọi flatMap:
const evaluatedTooEarly = stepTwo();
const ignored = flatMapResult(previous, (_value) => evaluatedTooEarly);

console.assert(!ignored.ok);
console.assert(trace.join(",") === "đã chạy bước hai");
~~~

`flatMapResult` chỉ đảm bảo **không gọi callback** khi `current` thất bại. Nó không thể “quay ngược” những tác dụng phụ đã xảy ra khi xây dựng đối số trước đó.

Điều tương tự đúng khi callback gọi một hàm không thuần: từ góc nhìn hệ thống, pipeline có thể phụ thuộc số lần gọi, thứ tự hoặc trạng thái ngoài. Khi cần một phần tính toán **chắc chắn chưa chạy**, hãy truyền một hàm (*thunk*), một Task hoặc giữ lời gọi bên trong nhánh chỉ chạy sau khi bước trước thành công.

## 5. Tại sao biểu mẫu cần tích lũy lỗi?

Xét ba phép kiểm tra:

- `validateName`: tên có ít nhất hai ký tự sau khi loại khoảng trắng đầu/cuối.
- `validateEmail`: chuỗi có dạng email cơ bản.
- `validateAge`: tuổi là số nguyên trong phạm vi hỗ trợ.

Kết quả của `validateName` không cần biết email, và `validateEmail` không cần biết tuổi. Vì vậy, **không có phụ thuộc dữ liệu** yêu cầu dừng khi tên sai.

~~~text
             Dữ liệu biểu mẫu
               /    |     \
              ▼     ▼      ▼
           Tên      Email   Tuổi
            │        │      │
            └────────┼──────┘
                     ▼
               Gộp các kết quả
                     │
            ┌────────┴────────┐
            ▼                 ▼
       Đủ dữ liệu          Danh sách lỗi
       tạo Profile        có thể gồm 1..n lỗi
~~~

Nếu dùng `Result` và `flatMap` để kiểm tra tuần tự, người dùng thường chỉ nhận **lỗi đầu tiên**. Nếu dùng kiểu `Validation` cùng phép `ap` được định nghĩa để tích lũy lỗi, người dùng có thể thấy **mọi lỗi độc lập trong một lần gửi**.

Đó là một lựa chọn **ngữ nghĩa**, không chỉ là cách hiển thị nhiều thông điệp trong giao diện.

## 6. Validation: kết quả thành công hoặc danh sách lỗi không rỗng

Ta định nghĩa một danh sách lỗi **ít nhất một phần tử**:

~~~ts
type NonEmpty<E> = readonly [E, ...E[]];

type Validation<A, E> =
  | Readonly<{ valid: true; value: A }>
  | Readonly<{ valid: false; errors: NonEmpty<E> }>;

const valid = <A, E = never>(value: A): Validation<A, E> =>
  ({ valid: true, value });

const invalid = <A, E>(
  first: E,
  ...others: E[]
): Validation<A, E> =>
  ({ valid: false, errors: [first, ...others] });
~~~

Tại sao dùng `NonEmpty<E>` thay vì `E[]`? Vì `{ valid: false, errors: [] }` là một trạng thái khó giải thích: **đã thất bại nhưng không nêu bất kỳ lỗi nào**. Kiểu tuple không rỗng giúp ngăn trạng thái đó trong mã được TypeScript kiểm tra đúng. Đây là bảo đảm ở **mức kiểu**; dữ liệu nhận từ bên ngoài vẫn cần xác thực tại runtime, và `readonly` không tự đóng băng sâu đối tượng.

Để gộp hai danh sách lỗi:

~~~ts
function concatErrors<E>(
  left: NonEmpty<E>,
  right: NonEmpty<E>
): NonEmpty<E> {
  return [left[0], ...left.slice(1), ...right];
}
~~~

Do cả hai danh sách đầu vào không rỗng, kết quả cũng không rỗng. Thứ tự được giữ **lỗi bên trái trước, lỗi bên phải sau**.

### map và ap cho Validation

~~~ts
function mapValidation<A, B, E>(
  current: Validation<A, E>,
  transform: (value: A) => B
): Validation<B, E> {
  return current.valid
    ? valid<B, E>(transform(current.value))
    : current;
}

function apValidation<A, B, E>(
  wrappedFunction: Validation<(value: A) => B, E>,
  wrappedValue: Validation<A, E>
): Validation<B, E> {
  if (!wrappedFunction.valid && !wrappedValue.valid) {
    return {
      valid: false,
      errors: concatErrors(
        wrappedFunction.errors,
        wrappedValue.errors
      ),
    };
  }
  if (!wrappedFunction.valid) return wrappedFunction;
  if (!wrappedValue.valid) return wrappedValue;

  return valid<B, E>(
    wrappedFunction.value(wrappedValue.value)
  );
}
~~~

`mapValidation` chỉ biến đổi **giá trị thành công** và giữ nguyên danh sách lỗi nếu thất bại. `apValidation` kết hợp **một hàm đã bọc** với **một đối số đã bọc**:

| Hàm trong ngữ cảnh | Giá trị trong ngữ cảnh | Kết quả |
| --- | --- | --- |
| Valid(f) | Valid(x) | Valid(f(x)) |
| Invalid(errorsF) | Valid(x) | Invalid(errorsF) |
| Valid(f) | Invalid(errorsX) | Invalid(errorsX) |
| Invalid(errorsF) | Invalid(errorsX) | Invalid(errorsF ++ errorsX) |

Ký hiệu `++` nghĩa là **nối danh sách lỗi theo thứ tự**. Khác với `Result` fail-fast, `apValidation` không bỏ lỗi ở đối số thứ hai khi cả hai phía cùng thất bại.

## 7. Kết hợp nhiều phép kiểm tra độc lập bằng ap

Sử dụng `Issue` ở mục 2 và `Validation` ở mục 6, ta xây dựng ba phép kiểm tra độc lập:

~~~ts
function validateName(raw: string): Validation<string, Issue> {
  const name = raw.trim();
  return name.length >= 2
    ? valid(name)
    : invalid<string, Issue>(issue(
        "displayName",
        "TOO_SHORT",
        "Tên phải có ít nhất 2 ký tự"
      ));
}

function validateEmail(raw: string): Validation<string, Issue> {
  const email = raw.trim();
  // Chỉ là ví dụ tối giản, không phải bộ xác thực email hoàn chỉnh.
  const plausible = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
  return plausible
    ? valid(email)
    : invalid<string, Issue>(issue(
        "email",
        "INVALID_EMAIL",
        "Email chưa đúng định dạng hỗ trợ"
      ));
}

function validateAge(raw: string): Validation<number, Issue> {
  if (!/^(0|[1-9]\d*)$/.test(raw)) {
    return invalid<number, Issue>(issue(
      "ageText",
      "INVALID_AGE",
      "Tuổi phải là một số nguyên không âm"
    ));
  }

  const age = Number(raw);
  return Number.isSafeInteger(age) && age >= 18 && age <= 120
    ? valid(age)
    : invalid<number, Issue>(issue(
        "ageText",
        "AGE_OUT_OF_RANGE",
        "Tuổi phải nằm trong khoảng từ 18 đến 120"
      ));
}
~~~

Mỗi hàm chỉ biến đổi một giá trị và không đọc hoặc sửa trạng thái chung. Ta có thể kiểm thử chúng độc lập và chạy theo cùng một quy tắc ở mọi môi trường. Quy tắc email trong ví dụ cố tình đơn giản để tập trung vào **cách tổng hợp lỗi**, không nhằm thay thế xác minh email thực tế.

### Tạo Profile bằng một hàm curry

`ap` áp dụng từng đối số vào một hàm có kiểu curry. Đầu tiên định nghĩa dữ liệu cuối:

~~~ts
type Profile = Readonly<{
  displayName: string;
  email: string;
  age: number;
}>;

const makeProfile =
  (displayName: string) =>
  (email: string) =>
  (age: number): Profile =>
    ({ displayName, email, age });

function validateProfile(
  raw: RawSignup
): Validation<Profile, Issue> {
  const name = validateName(raw.displayName);
  const email = validateEmail(raw.email);
  const age = validateAge(raw.ageText);

  return apValidation(
    apValidation(
      apValidation(valid<typeof makeProfile, Issue>(makeProfile), name),
      email
    ),
    age
  );
}

const acceptedProfile = validateProfile({
  displayName: "Ngọc",
  email: "ngoc@example.org",
  ageText: "25",
});

const rejectedProfile = validateProfile({
  displayName: "A",
  email: "khong-phai-email",
  ageText: "mười tám",
});

console.assert(acceptedProfile.valid);
if (acceptedProfile.valid) {
  console.assert(acceptedProfile.value.age === 25);
}

console.assert(!rejectedProfile.valid);
if (!rejectedProfile.valid) {
  console.assert(rejectedProfile.errors.length === 3);
  console.assert(
    rejectedProfile.errors.map((e) => e.field).join(",") ===
    "displayName,email,ageText"
  );
}
~~~

Ba phép kiểm tra tạo ra ba kết quả `Validation`. `valid(makeProfile)` cung cấp **hàm tạo Profile ở ngữ cảnh thành công**. Mỗi lần `apValidation` tiêu thụ một đối số; nếu có lỗi, nó tích lũy lỗi theo thứ tự tên → email → tuổi.

**Điều cần thấy:** hàm `makeProfile` **không được gọi đến cùng để tạo Profile** khi một trong ba đầu vào không hợp lệ. Nhưng những hàm `validateName`, `validateEmail`, `validateAge` **đều đã chạy** để có đủ lỗi. Đó chính là chính sách phù hợp với các phép kiểm tra độc lập.

### Đừng nhầm “độc lập” với “không liên quan tới nhau”

Hai phép kiểm tra có thể cùng sử dụng một dữ liệu nguồn nhưng vẫn **độc lập về kết quả** nếu mỗi phép kiểm tra chỉ cần dữ liệu gốc. Ví dụ kiểm tra tên không rỗng và kiểm tra tên không vượt quá 100 ký tự có thể thực hiện cùng lúc. Ngược lại, một phép kiểm tra yêu cầu **giá trị đã được phân tích ở bước trước** không độc lập chỉ vì cả hai đều dùng từ “tuổi”.

## 8. Vì sao không dùng flatMap để tích lũy lỗi?

Nếu nối các phép kiểm tra độc lập bằng một `flatMapResult` kiểu fail-fast, khi bước đầu thất bại, bước sau không được gọi. Điều này **đúng** với những công việc phụ thuộc kết quả trước, nhưng có thể **không đúng mục tiêu trải nghiệm** của biểu mẫu:

~~~ts
const first: Result<string, Issue> =
  fail<string, Issue>(issue("displayName", "TOO_SHORT", "Tên quá ngắn"));

const nextStep = (name: string): Result<string, Issue> =>
  succeed(name.toUpperCase());

const result = flatMapResult(first, nextStep);

console.assert(!result.ok);
~~~

Ở đây `nextStep` không được gọi. Nếu người dùng còn sai email và tuổi, pipeline chỉ đưa ra lỗi tên. Có thể viết một hàm thủ công kiểm tra cả ba trường và gom lỗi, nhưng khi đó ta đã tự tạo **ngữ nghĩa tích lũy lỗi**; `Validation`/`ap` cung cấp một mô hình có thể tái sử dụng và suy luận bằng quy luật.

**Kết luận quan trọng:** không phải “Monad xử lý lỗi kém”. `Result` với `flatMap` giải quyết **chuỗi bước có phụ thuộc dữ liệu**. `Validation` với `ap` giải quyết **phối hợp nhiều kết quả độc lập**. Hai yêu cầu khác nhau nên hành vi dừng hoặc tiếp tục cũng khác nhau.

## 9. Kết hợp cả hai chiến lược theo giai đoạn

Trong ứng dụng thực tế, hiếm khi toàn bộ quy trình chỉ thuần độc lập hoặc chỉ phụ thuộc tuần tự. Một mô hình thường gặp là:

~~~mermaid
flowchart TD
  A["Dữ liệu thô"] --> B["Kiểm tra từng trường độc lập"]
  B --> C{"Tất cả hợp lệ?"}
  C -- "Không" --> D["Trả danh sách lỗi"]
  C -- "Có" --> E["Tạo Profile đã chuẩn hóa"]
  E --> F["Kiểm tra quy tắc nghiệp vụ phụ thuộc Profile"]
  F --> G{"Quy tắc hợp lệ?"}
  G -- "Không" --> H["Trả lỗi nghiệp vụ"]
  G -- "Có" --> I["Điều phối lưu dữ liệu"]
~~~

Ví dụ, trước hết ta cần các trường có kiểu đúng; sau đó mới có thể áp dụng quy tắc “chỉ người từ 21 tuổi trở lên được đăng ký một dịch vụ cụ thể”.

Để giữ **toàn bộ lỗi độc lập** khi chuyển sang giai đoạn fail-fast, không nên chỉ lấy lỗi đầu tiên rồi bỏ phần còn lại. Ta chuyển `Validation<A, E>` thành `Result<A, NonEmpty<E>>`:

~~~ts
function validationToResult<A, E>(
  input: Validation<A, E>
): Result<A, NonEmpty<E>> {
  return input.valid
    ? succeed(input.value)
    : fail<A, NonEmpty<E>>(input.errors);
}

function checkAdultPolicy(
  profile: Profile
): Result<Profile, NonEmpty<Issue>> {
  return profile.age >= 21
    ? succeed(profile)
    : fail<Profile, NonEmpty<Issue>>([
        issue(
          "ageText",
          "POLICY_MIN_AGE",
          "Dịch vụ này yêu cầu từ 21 tuổi"
        )
      ]);
}

function validateApplication(
  raw: RawSignup
): Result<Profile, NonEmpty<Issue>> {
  const independent = validationToResult(validateProfile(raw));
  return flatMapResult(independent, checkAdultPolicy);
}

const incomplete = validateApplication({
  displayName: "A",
  email: "sai",
  ageText: "không phải số",
});

const tooYoung = validateApplication({
  displayName: "Ngọc",
  email: "ngoc@example.org",
  ageText: "19",
});

console.assert(!incomplete.ok && incomplete.error.length === 3);
console.assert(!tooYoung.ok &&
  tooYoung.error[0].code === "POLICY_MIN_AGE");
~~~

Điểm thiết kế:

1. **Giai đoạn Validation:** chạy các phép kiểm tra **độc lập**, tích lũy mọi lỗi nhập liệu.
2. **Giai đoạn Result:** chỉ tiếp tục khi đã có `Profile` hợp lệ; các bước nghiệp vụ sau có thể dừng tại lỗi đầu tiên.
3. **Giai đoạn hiệu ứng:** sau khi các quy tắc thuần thành công, lớp điều phối mới thực hiện lưu trữ hoặc gửi thông báo.

Quy tắc “từ 21 tuổi” không được kiểm tra trước khi `ageText` được phân tích thành số. Vì vậy, việc đặt nó sau `validateProfile` không phải ngẫu nhiên mà phản ánh **phụ thuộc dữ liệu**.

### Đánh đổi: Có nên tích lũy cả lỗi nghiệp vụ?

Nếu có ba quy tắc nghiệp vụ **thực sự độc lập và đều có đủ dữ liệu đã chuẩn hóa**, ta cũng có thể dùng một giai đoạn `Validation` nữa để báo nhiều lỗi cùng lúc. Không có quy tắc nào yêu cầu “mọi lỗi nghiệp vụ phải fail-fast”. Ngược lại, nếu quy tắc sau chỉ có ý nghĩa khi quy tắc trước thành công, cần xử lý tuần tự hoặc mô hình phụ thuộc rõ ràng.

**Hãy chọn chiến lược theo mối quan hệ giữa các phép tính**, không theo tên “validation” hoặc “business rule” của chúng.

## 10. Tính kết hợp của phép gộp lỗi và thứ tự hiển thị

`apValidation` ở trên dùng phép **nối danh sách lỗi**. Với ba danh sách `a`, `b`, `c`:

\[
(a \mathbin{+\!\!+} b)\mathbin{+\!\!+} c
=a\mathbin{+\!\!+}(b\mathbin{+\!\!+} c)
\]

Đó là **tính kết hợp** (*associativity*): ta được đổi **cách nhóm** thao tác gộp mà giữ cùng danh sách lỗi.

Ví dụ:

~~~ts
const a = ["Tên quá ngắn"];
const b = ["Email sai định dạng"];
const c = ["Tuổi không hợp lệ"];

const leftGrouped = a.concat(b).concat(c);
const rightGrouped = a.concat(b.concat(c));

console.assert(leftGrouped.join("|") === rightGrouped.join("|"));
~~~

Danh sách rỗng `[]` là **phần tử đơn vị** của phép nối: `[] ++ xs = xs = xs ++ []`. Vì vậy, danh sách với phép nối tạo thành **Monoid**. Riêng kiểu `NonEmpty<E>` không cho phép danh sách rỗng; phép nối hai danh sách không rỗng vẫn **kết hợp** và tạo thành một **Semigroup**.

Đây là nền tảng để `Validation` tích lũy lỗi theo cách có thể hợp thành. Nhưng chú ý:

\[
a \mathbin{+\!\!+} b \ne b \mathbin{+\!\!+} a
\]

cho nhiều danh sách `a` và `b`. Phép nối danh sách **không giao hoán**. Nếu UI muốn lỗi hiển thị đúng thứ tự trường, việc xử lý các kiểm tra đồng thời không được tự ý ghép lỗi theo **thứ tự hoàn thành ngẫu nhiên**.

Một chiến lược ổn định là **đặt thứ tự các kết quả vào đúng vị trí ban đầu, rồi gộp từ trái sang phải**. Với `Promise.all`, mảng kết quả được giữ theo thứ tự Promise đầu vào khi mọi Promise thành công, dù thời điểm hoàn thành có thể khác nhau.

## 11. Kiểm tra nhiều phần tử bằng traverseValidation

Bài toán không chỉ có ba trường cố định. Đôi khi cần kiểm tra một **danh sách bản ghi độc lập**, ví dụ nhiều tên sản phẩm do người dùng nhập.

Một phép `traverse` theo ngữ cảnh Validation có thể biến:

\[
\operatorname{Array<A>}\rightarrow
(A\rightarrow\operatorname{Validation<B,E>})
\rightarrow\operatorname{Validation<Array<B>,E>}
\]

Ý nghĩa là **kiểm tra từng phần tử** rồi gộp kết quả: nếu tất cả hợp lệ, trả mảng giá trị đã chuẩn hóa; nếu có lỗi, trả toàn bộ lỗi được tích lũy.

~~~ts
function traverseValidation<A, B, E>(
  items: readonly A[],
  check: (input: A) => Validation<B, E>
): Validation<readonly B[], E> {
  const append =
    (values: readonly B[]) =>
    (value: B): readonly B[] =>
      [...values, value];

  return items.reduce<Validation<readonly B[], E>>(
    (acc, item) => apValidation(
      mapValidation(acc, append),
      check(item)
    ),
    valid<readonly B[], E>([])
  );
}

const names = traverseValidation(
  ["Linh", "A", "Minh", ""],
  validateName
);

console.assert(!names.valid);
if (!names.valid) {
  console.assert(names.errors.length === 2);
}
~~~

Ở đây `check(item)` vẫn được gọi cho từng phần tử, **kể cả khi `acc` đã có lỗi**. Đó là lựa chọn cần thiết để thu thập mọi lỗi độc lập.

Với mảng rỗng, kết quả là `Valid([])`: không có phần tử nào sai. Với mảng lớn, ví dụ này có thể tốn thời gian sao chép mảng vì `[...values, value]` ở mỗi lần thêm. Trong ứng dụng cần hiệu năng cao, có thể xây dựng một bộ tích lũy cục bộ hiệu quả hơn, hoặc dùng thư viện có traversal được tối ưu; **tính bất biến quan sát được không cấm dùng biến tạm cục bộ**.

### Bổ sung vị trí vào thông tin lỗi

Với mảng bản ghi, chỉ lưu `field = "displayName"` chưa đủ để biết phần tử nào lỗi. Có thể bổ sung `index` hoặc đường dẫn cấu trúc như `"items[3].displayName"` trong đối tượng lỗi. Mục tiêu là giúp người sử dụng xác định được **vị trí và nguyên nhân** mà không dựa vào thứ tự ngầm của các chuỗi thông báo.

## 12. Bất đồng bộ: tích lũy lỗi không đồng nghĩa mọi ngoại lệ được bắt

Giả sử hai thao tác kiểm tra từ dịch vụ ngoài độc lập:

~~~ts
declare function checkUsernameAvailable(
  username: string
): Promise<Validation<string, Issue>>;

declare function checkEmailAvailable(
  email: string
): Promise<Validation<string, Issue>>;

async function checkAvailability(
  username: string,
  email: string
): Promise<Validation<Readonly<{
  username: string;
  email: string;
}>, Issue>> {
  const [nameResult, emailResult] = await Promise.all([
    checkUsernameAvailable(username),
    checkEmailAvailable(email),
  ]);

  const create = (name: string) => (address: string) => ({
    username: name,
    email: address,
  });

  return apValidation(
    apValidation(valid<typeof create, Issue>(create), nameResult),
    emailResult
  );
}
~~~

Hai lời gọi được bắt đầu mà không chờ lần trước hoàn thành. Nếu **cả hai Promise hoàn thành thành công với giá trị `Validation`**, ta có thể tổng hợp lỗi của hai phép kiểm tra.

Nhưng có khác biệt quan trọng:

- `Invalid([issue(...)])` là **kết quả xác thực dự kiến**, nằm trong dữ liệu.
- Một Promise **rejected** vì timeout, mất mạng hoặc lỗi lập trình **không tự trở thành `Invalid`**. `Promise.all` sẽ rejected.
- `Promise.all` **không tự hủy** các tác vụ còn lại khi một Promise rejected.
- `Promise.all` giữ **thứ tự kết quả theo Promise đầu vào**, không theo thứ tự hoàn thành.

Nếu muốn gộp lỗi hạ tầng vào kết quả trả về, cần một **chính sách ánh xạ ngoại lệ sang lỗi có kiểu**, ví dụ bọc tác vụ trong `try/catch` và trả `Result` hoặc `Validation` có mã lỗi rõ ràng. Tuy nhiên, không nên coi mọi ngoại lệ không mong đợi là lỗi nhập liệu rồi hiển thị cho người dùng như thể họ có thể tự sửa.

### Sự thật có thể thay đổi sau khi kiểm tra

Kiểm tra “tên người dùng chưa bị lấy” bằng một yêu cầu HTTP **không bảo đảm** tên vẫn còn trống khi lưu tài khoản. Một yêu cầu khác có thể đăng ký cùng tên giữa hai thời điểm. Vì vậy, cần ràng buộc **duy nhất** ở tầng lưu trữ hoặc một cơ chế giao dịch phù hợp. Validation giúp đưa ra phản hồi tốt, nhưng không thay thế tính nhất quán của hệ thống.

## 13. Đừng để mục tiêu “thu thập mọi lỗi” gây tác dụng phụ không cần thiết

Tích lũy mọi lỗi độc lập **không có nghĩa phải chạy mọi công việc trong toàn hệ thống**. Ta nên phân biệt:

1. **Kiểm tra giá trị thuần**: ví dụ độ dài tên, định dạng, phạm vi số.
2. **Kiểm tra phụ thuộc dịch vụ ngoài**: tra tính khả dụng, chính sách hiện hành, dữ liệu đang đổi.
3. **Hành động có hiệu ứng**: ghi tài khoản, thanh toán, gửi email, phân bổ tồn kho.

Với loại 1, việc chạy tất cả kiểm tra để thu lỗi thường an toàn. Với loại 2, phải xét chi phí, timeout, giới hạn đồng thời và lỗi hạ tầng. Với loại 3, **không được chạy chỉ để “xem tất cả lỗi sẽ ra sao”**: gửi hai lần yêu cầu thanh toán không phải một phép kiểm tra độc lập.

Một tổ chức phổ biến:

~~~text
Dữ liệu ngoài
   │
   ▼
Parse/validate thuần, tích lũy các lỗi độc lập
   │
   ├── Invalid → trả danh sách lỗi cho người dùng
   │
   ▼
Các kiểm tra phụ thuộc kết quả đã chuẩn hóa
   │
   ├── Error → dừng, xử lý lỗi rõ ràng
   │
   ▼
Ghi dữ liệu/điều phối hiệu ứng
   │
   └── thành công hoặc lỗi hạ tầng cần xử lý riêng
~~~

**Không có phép `ap` hay `flatMap` nào tự bảo đảm “chạy đúng một lần”.** Khi cần retry, idempotency, transaction, rollback hoặc quản lý tài nguyên, phải thiết kế ở lớp thích hợp. Các khái niệm Functor, Applicative và Monad giúp ta **mô tả sự phối hợp**, không thay thế yêu cầu vận hành của hệ thống.

## 14. Chọn chiến lược: bảng so sánh

| Câu hỏi thiết kế | Fail-fast với `Result/flatMap` | Tích lũy với `Validation/ap` |
| --- | --- | --- |
| Bước sau cần giá trị của bước trước? | Phù hợp | Không đủ nếu chỉ có `ap` |
| Muốn thấy lỗi đầu tiên trong chuỗi phụ thuộc? | Phù hợp | Có thể làm phức tạp và thiếu ý nghĩa |
| Các trường có thể kiểm tra độc lập? | Có thể dùng, nhưng chỉ giữ một lỗi | Rất phù hợp |
| Có thể lưu nhiều lỗi trong một kết quả? | Có thể nếu kiểu lỗi là danh sách, nhưng `flatMap` vẫn fail-fast | Có, `ap` gộp lỗi từ các nhánh độc lập |
| Có thể đổi thứ tự kiểm tra? | Thường làm đổi lỗi đầu tiên | Thứ tự gộp vẫn có thể đổi thứ tự hiển thị lỗi |
| Bước có thể có I/O? | Cần quản lý hiệu ứng và lỗi | Cần quản lý hiệu ứng và lỗi |
| Cách suy luận chính | Monad, nối các bước phụ thuộc | Applicative, kết hợp các giá trị độc lập |

**Không đồng nhất kiểu với chiến lược.** Một `Result<A, NonEmpty<E>>` vẫn có thể dừng ngay ở lỗi đầu tiên của chuỗi `flatMap`; việc lỗi được chứa trong một mảng không tự làm pipeline trở thành accumulating validation. Tương tự, muốn `Validation` thực sự tích lũy lỗi, `apValidation` phải được định nghĩa đúng quy tắc gộp.

## 15. Kiểm thử kết quả, thứ tự và những điều không xảy ra

Với fail-fast, một ca kiểm thử quan trọng là **bước sau không được gọi**:

~~~ts
const events: string[] = [];

const start: Result<number, Issue> =
  fail<number, Issue>(issue("quantity", "INVALID", "Sai số lượng"));

const stopped = flatMapResult(start, (quantity) => {
  events.push("kiểm tra tồn kho");
  return succeed<number, Issue>(quantity);
});

console.assert(!stopped.ok);
console.assert(events.length === 0);
~~~

Với accumulating validation, cần kiểm tra **một, nhiều hoặc không lỗi**:

~~~ts
const tests: RawSignup[] = [
  { displayName: "Linh", email: "linh@example.org", ageText: "24" },
  { displayName: "", email: "linh@example.org", ageText: "24" },
  { displayName: "A", email: "sai", ageText: "abc" },
];

const outcomes = tests.map(validateProfile);
console.assert(outcomes[0].valid === true);
console.assert(outcomes[1].valid === false);
console.assert(outcomes[2].valid === false);

if (!outcomes[2].valid) {
  console.assert(outcomes[2].errors.length === 3);
}
~~~

Những thuộc tính nên được kiểm tra thêm:

- **Lỗi không biến mất:** nếu hai đầu vào độc lập đều không hợp lệ, danh sách kết quả chứa lỗi của cả hai, đúng thứ tự đã định.
- **Không có Invalid rỗng:** mọi kết quả thất bại có ít nhất một lỗi.
- **Bất biến:** các hàm xác thực không sửa đối tượng dữ liệu đầu vào hoặc danh sách lỗi từ bước trước.
- **Tính kết hợp của gộp lỗi:** gộp theo `(a ++ b) ++ c` hoặc `a ++ (b ++ c)` có cùng danh sách.
- **Dừng đúng lúc:** khi một bước `Result` thất bại, callback của `flatMap` không chạy.
- **Không suy diễn về I/O:** kiểm tra riêng timeout, lỗi mạng, retry, hủy và việc lưu trữ có thể thất bại sau validation.

Kiểm thử thuộc tính (*property-based testing*) có thể sinh nhiều đầu vào và phân hoạch kiểm tra để tìm phản ví dụ cho các luật. Tuy nhiên, kiểm thử vài trường hợp hoặc vài nghìn mẫu **không phải chứng minh hình thức** cho mọi đầu vào.

## 16. Những sai lầm thường gặp

### Sai lầm 1: Xem “dừng đầu tiên” là UX tốt trong mọi hoàn cảnh

Người dùng nhập sai ba trường độc lập nhưng chỉ thấy một lỗi mỗi lần gửi. Điều này có thể làm việc sửa dữ liệu chậm và gây khó chịu. Với kiểm tra thuần, độc lập và có thể chạy rẻ, tích lũy lỗi là lựa chọn hợp lý.

### Sai lầm 2: Cố tích lũy cả lỗi của những bước chưa có đầu vào hợp lệ

Không thể tính tổng tiền dựa trên chuỗi `"ba"` trước khi phân tích số lượng. Cố cho mọi bước chạy sẽ tạo lỗi thứ cấp hoặc phải đưa giá trị giả. Hãy chia thành **giai đoạn kiểm tra độc lập** và **giai đoạn phụ thuộc**.

### Sai lầm 3: Chỉ nhìn vào kiểu `E[]` rồi nghĩ đã tích lũy lỗi

`Result<A, Issue[]>` chỉ nói rằng **một lỗi trả về có thể chứa danh sách**. Nếu `flatMap` vẫn dừng ở kết quả thất bại đầu tiên, các lỗi của phép kiểm tra phía sau **không xuất hiện**.

### Sai lầm 4: Gộp lỗi bằng cách ghi vào mảng toàn cục

~~~ts
const sharedErrors: string[] = [];

function unsafeCheckName(raw: string): boolean {
  if (raw.trim().length < 2) {
    sharedErrors.push("Tên quá ngắn");
    return false;
  }
  return true;
}
~~~

Với cách này, kết quả phụ thuộc các lần gọi trước; kiểm thử phải dọn trạng thái; xử lý đồng thời có thể gây trùng hoặc lẫn lỗi. Thay vào đó, hãy **trả về giá trị Validation** chứa lỗi của lần kiểm tra hiện tại, rồi gộp bằng một hàm thuần.

### Sai lầm 5: Phụ thuộc vào thứ tự hoàn tất bất đồng bộ để hiển thị lỗi

Hai service hoàn thành theo thứ tự bất định có thể làm danh sách lỗi đổi thứ tự qua mỗi lần chạy. Nếu UI yêu cầu thứ tự trường cố định, hãy **gắn vị trí** hoặc giữ thứ tự Promise đầu vào trước khi gộp.

### Sai lầm 6: Bắt mọi ngoại lệ rồi gắn nhãn “dữ liệu sai”

Timeout hoặc lỗi kết nối database không nói rằng email người dùng sai. Hãy **phân loại lỗi miền nghiệp vụ và lỗi vận hành**. Thông tin nhạy cảm từ exception hoặc log nội bộ không nên được đưa nguyên văn ra giao diện.

### Sai lầm 7: Dùng kiểu `readonly` để suy ra runtime bất biến tuyệt đối

`readonly` của TypeScript chủ yếu bảo vệ ở mức type checking. Với dữ liệu lồng nhau hoặc tham chiếu vẫn được giữ bởi mã khác, phải có quy định quyền sở hữu, bản sao phù hợp hoặc bảo vệ runtime nếu cần.

## 17. Bài tập thực hành

Các bài tập sử dụng những kiểu/hàm đã định nghĩa trong bài, trừ khi đề yêu cầu viết lại một phần. Hãy bắt đầu bằng việc **xác định phụ thuộc dữ liệu** trước khi chọn `flatMap` hay `ap`.

### Bài 1 — Dừng đúng ở lỗi đầu tiên

Tạo ba hàm `parseCount(raw)`, `requirePositive(count)` và `requireWithinLimit(count)`, mỗi hàm trả `Result<number, Issue>`. Nối các bước bằng `flatMapResult`. Thử chuỗi `"abc"`, `"-1"` và `"100"` với giới hạn `10`. Dùng mảng ghi dấu vết để chứng minh bước sau không chạy khi bước trước thất bại.

### Bài 2 — Tích lũy lỗi của ba trường

Từ `validateProfile`, thử đầu vào `{ displayName: "", email: "sai", ageText: "abc" }`. Dự đoán số lỗi và thứ tự `field` trước khi chạy. Sau đó đổi thứ tự áp dụng các trường trong hàm tạo Profile và giải thích vì sao danh sách thông báo có thể đổi thứ tự nhưng **tập lỗi** không đổi.

### Bài 3 — Bổ sung quy tắc độc lập cho tên

Yêu cầu tên **không rỗng**, **ít nhất hai ký tự** và **không dài quá 50 ký tự**. Hãy quyết định có cần báo cả ba lỗi đồng thời cho một trường hay chỉ một lỗi đại diện. Thiết kế hàm `validateName` phù hợp và giải thích sự đánh đổi về tính hữu ích của thông báo.

### Bài 4 — Kết hợp các giai đoạn

Đầu vào có email, tuổi và mã vùng. Trước tiên kiểm tra định dạng từng trường và tích lũy lỗi. Khi cả ba hợp lệ, mới kiểm tra quy tắc “vùng đang được hỗ trợ cho nhóm tuổi này”. Viết kiểu kết quả giữ được danh sách lỗi nhập liệu và lỗi nghiệp vụ, không ép lỗi hệ thống thành lỗi nhập liệu.

### Bài 5 — Kiểm tra danh sách độc lập

Dùng `traverseValidation` kiểm tra mảng tên `["An", "", "B", "Minh"]`. Kết quả cần có **hai lỗi**. Bổ sung chỉ số phần tử vào `Issue` hoặc đường dẫn `field` để người dùng biết chính xác hai vị trí sai.

### Bài 6 — Luật gộp lỗi

Cho ba mảng lỗi `a`, `b`, `c`. Kiểm tra bằng TypeScript rằng `(a.concat(b)).concat(c)` giống `a.concat(b.concat(c))`. Sau đó thử đổi `a` và `b`; giải thích vì sao hai danh sách có thể không còn bằng nhau dù chứa cùng các thông điệp.

### Bài 7 — Tách lỗi nghiệp vụ khỏi lỗi hệ thống

Một API kiểm tra tên người dùng có ba tình huống: `available`, `taken` và `timeout`. Hãy đề xuất kiểu trả về phân biệt chúng. Nêu cách UI phản hồi với từng trường hợp, và giải thích vì sao không thể coi timeout là bằng chứng tên đã bị lấy.

### Bài 8 — Thiết kế ranh giới hiệu ứng

Một ứng dụng nhận đơn hàng, kiểm tra ba trường độc lập, kiểm tra tồn kho, rồi lưu đơn. Hãy vẽ sơ đồ phân tách **Validation tích lũy lỗi**, **Result dừng lỗi đầu tiên** và **I/O lưu trữ**. Xác định ở bước nào cần xử lý đồng thời, idempotency hoặc giao dịch để tránh tạo đơn trùng.

## Ghi nhớ

**Fail-fast và error accumulation là hai cách hợp thành lỗi phục vụ hai loại quan hệ dữ liệu.** Với các bước **phụ thuộc kết quả của nhau**, `Result` cùng `flatMap` giúp dừng đúng lúc và chuyển tiếp lỗi. Với các bước **độc lập**, `Validation` cùng `ap` và phép nối lỗi có tính kết hợp giúp trả mọi lỗi trong một lần.

Phần thiết kế quan trọng nhất không nằm ở tên hàm mà ở **hợp đồng dữ liệu**: có đủ đầu vào hợp lệ để thực hiện bước sau chưa, lỗi là dữ liệu nghiệp vụ hay ngoại lệ hạ tầng, danh sách lỗi có cần giữ thứ tự không, và tác dụng phụ xảy ra tại ranh giới nào. Hãy tích lũy lỗi nơi các phép kiểm tra độc lập, dừng nơi có phụ thuộc thật, và chỉ thực hiện I/O khi có chính sách rõ về lỗi, tính nhất quán và việc chạy lại.
