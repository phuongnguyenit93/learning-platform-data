# Tích lũy nhiều lỗi kiểm tra thay vì dừng ở lỗi đầu tiên

Trong module **`FUNCTIONAL_PROGRAMMING`**, ta dùng hàm thuần, dữ liệu bất biến và phép hợp thành để xây dựng chương trình có thể suy luận được. Chương **Applicative** đưa ra một công cụ đặc biệt hữu ích cho việc kiểm tra dữ liệu: **chạy các phép kiểm tra độc lập và thu thập tất cả lỗi**, thay vì chỉ trả về lỗi xuất hiện đầu tiên. Đây cũng là một ví dụ rõ ràng về sự khác biệt giữa cách kết hợp tính toán bằng Applicative và cách nối các bước phụ thuộc nhau bằng Monad.

Sau bài này, bạn có thể:

- Phân biệt kiểm tra *dừng sớm* (*fail-fast*) với kiểm tra *tích lũy lỗi* (*error accumulation*).
- Giải thích vì sao một kiểu `Validation` với phép kết hợp lỗi phù hợp với Applicative.
- Cài đặt `map`, `ap` và `lift3` tối giản để kiểm tra nhiều trường dữ liệu bằng TypeScript.
- Chọn đúng điểm chuyển giữa kiểm tra độc lập và kiểm tra phụ thuộc; nhận biết các giới hạn khi đưa tác dụng phụ vào luồng kiểm tra.

## 1. Vấn đề: một biểu mẫu có thể có nhiều lỗi cùng lúc

Giả sử người dùng gửi biểu mẫu đăng ký:

```json
{
  "name": " ",
  "age": 16,
  "email": "sai-dinh-dang"
}
```

Ta có ba quy tắc độc lập: tên có ít nhất hai ký tự sau khi bỏ khoảng trắng thừa; tuổi là số nguyên từ 18 đến 120; email có định dạng sơ bộ hợp lệ.

Với cách **dừng sớm**, chương trình có thể báo `Tên phải có ít nhất 2 ký tự` rồi kết thúc. Người dùng sửa tên, gửi lại và mới thấy lỗi tuổi; lần tiếp theo mới thấy lỗi email. Cách này thích hợp nếu bước sau thật sự cần kết quả của bước trước, nhưng khá bất tiện khi kiểm tra nhiều trường độc lập.

Với cách **tích lũy**, một lần kiểm tra cho kết quả:

```text
name  → Tên phải có ít nhất 2 ký tự.
age   → Tuổi phải là số nguyên từ 18 đến 120.
email → Email không đúng định dạng.
```

Điều ta muốn có thể biểu diễn như sau:

```mermaid
flowchart TD
    I["Dữ liệu biểu mẫu"] --> N["Kiểm tra tên"]
    I --> A["Kiểm tra tuổi"]
    I --> E["Kiểm tra email"]
    N --> C["Applicative: kết hợp kết quả"]
    A --> C
    E --> C
    C --> V["Valid: bản ghi hoàn chỉnh"]
    C --> X["Invalid: danh sách mọi lỗi"]
```

Các nhánh không cần chờ nhau để biết nên kiểm tra điều gì. Chỉ bước cuối cùng mới quyết định có tạo được bản ghi hợp lệ hay không.

## 2. Mô hình `Validation<E, A>`

Ta mô tả kết quả kiểm tra bằng kiểu tổng (*sum type*):

```text
Validation<E, A> = Valid(A) | Invalid(E)
```

Trong đó:

- `A` là giá trị đã kiểm tra thành công, chẳng hạn `number` hoặc `Registration`.
- `E` mang thông tin lỗi, chẳng hạn danh sách các lỗi gồm tên trường và thông báo.
- `Valid(a)` chứa giá trị dùng được; `Invalid(e)` chứa lỗi và **không** chứa giá trị `A`.

Ví dụ:

```text
validateAge(21)  = Valid(21)
validateAge(16)  = Invalid(["Tuổi phải từ 18 trở lên"])
```

Khi kết hợp hai phép kiểm tra, ta cần xử lý đủ bốn trường hợp:

| Kết quả 1 | Kết quả 2 | Kết quả kết hợp |
| --- | --- | --- |
| `Valid(a)` | `Valid(b)` | `Valid` của giá trị được hợp thành |
| `Invalid(e1)` | `Valid(b)` | `Invalid(e1)` |
| `Valid(a)` | `Invalid(e2)` | `Invalid(e2)` |
| `Invalid(e1)` | `Invalid(e2)` | `Invalid(e1 <> e2)` |

Ký hiệu `<>` có nghĩa là **kết hợp lỗi**. Ví dụ nếu lỗi được biểu diễn bằng danh sách, `e1 <> e2` là phép nối danh sách. Đây là hoạt động quan trọng nhất: **không đánh mất lỗi ở nhánh còn lại khi cả hai nhánh đều thất bại**.

Về mặt đại số, kiểu lỗi cần có phép kết hợp **có tính kết hợp** (*associative*):

```text
(e1 <> e2) <> e3 = e1 <> (e2 <> e3)
```

Một kiểu có phép kết hợp như vậy được gọi là **Semigroup**. Nối danh sách lỗi thỏa mãn điều kiện này. Việc nối **không giao hoán**: `[lỗi tên] <> [lỗi tuổi]` khác thứ tự với `[lỗi tuổi] <> [lỗi tên]`. Vì vậy, thứ tự truyền các phép kiểm tra vào `Applicative` cũng quyết định thứ tự lỗi hiển thị. Nếu dùng danh sách lỗi có thể rỗng, phép nối còn có phần tử đơn vị `[]`, tạo thành **Monoid**.

> **Điểm mấu chốt:** `Applicative` tự nó không bảo đảm tích lũy lỗi. Hành vi này đến từ cách định nghĩa phép áp dụng của **`Validation`** và phép kết hợp `E`. `Either` với cách cài đặt fail-fast thông thường vẫn chỉ giữ một lỗi dù có giao diện Applicative.

## 3. Xây dựng `Validation` thuần với TypeScript

Để thấy cơ chế thay vì phụ thuộc một thư viện, ta tự cài đặt phiên bản nhỏ. Trong ví dụ, `E` được cố định là danh sách lỗi có cấu trúc `Issue`. Kiểu `NonEmptyArray` nhấn mạnh rằng một kết quả `invalid` phải chứa **ít nhất một lỗi**.

```ts
type Field = "name" | "age" | "email";

type Issue = Readonly<{
  field: Field;
  message: string;
}>;

type NonEmptyArray<A> = readonly [A, ...A[]];

type Validation<A> =
  | Readonly<{ tag: "valid"; value: A }>
  | Readonly<{ tag: "invalid"; errors: NonEmptyArray<Issue> }>;

const valid = <A>(value: A): Validation<A> => ({
  tag: "valid",
  value,
});

const invalid = (field: Field, message: string): Validation<never> => ({
  tag: "invalid",
  errors: [{ field, message }],
});

// Functor: biến đổi giá trị thành công, giữ nguyên lỗi.
const map = <A, B>(
  result: Validation<A>,
  f: (value: A) => B,
): Validation<B> =>
  result.tag === "valid" ? valid(f(result.value)) : result;

// Applicative: áp dụng một hàm có bối cảnh Validation
// cho một giá trị cũng có bối cảnh Validation.
const ap = <A, B>(
  resultF: Validation<(value: A) => B>,
  resultA: Validation<A>,
): Validation<B> => {
  if (resultF.tag === "invalid" && resultA.tag === "invalid") {
    return {
      tag: "invalid",
      errors: [...resultF.errors, ...resultA.errors],
    };
  }

  if (resultF.tag === "invalid") return resultF;
  if (resultA.tag === "invalid") return resultA;

  return valid(resultF.value(resultA.value));
};

// Nâng hàm ba đối số dạng curried lên bối cảnh Validation.
const lift3 = <A, B, C, D>(
  f: (a: A) => (b: B) => (c: C) => D,
  a: Validation<A>,
  b: Validation<B>,
  c: Validation<C>,
): Validation<D> => ap(ap(map(a, f), b), c);
```

`map` chỉ biến đổi giá trị khi có `Valid`. `ap` xử lý lỗi từ cả hai đầu vào; nếu cả hai đều `Invalid`, nó nối hai danh sách. Khi cả hai đều `Valid`, `ap` áp dụng hàm cho giá trị. `lift3` dùng `map` và hai lần `ap` để đưa một hàm tạo bản ghi ba tham số vào ngữ cảnh kiểm tra.

Trong một cài đặt tổng quát `Validation<E, A>`, `ap` nhận thêm phép kết hợp `E`, hoặc được tạo từ một cấu hình `Semigroup<E>`. Việc cố định `Issue` ở đây giúp ví dụ dễ chạy và vẫn thể hiện đúng nguyên lý.

## 4. Áp dụng vào biểu mẫu đăng ký

Tiếp tục sử dụng các hàm và kiểu đã khai báo ở phần trước:

```ts
type FormInput = Readonly<{
  name: unknown;
  age: unknown;
  email: unknown;
}>;

type Registration = Readonly<{
  name: string;
  age: number;
  email: string;
}>;

const validateName = (value: unknown): Validation<string> => {
  if (typeof value !== "string" || value.trim().length < 2) {
    return invalid("name", "Tên phải có ít nhất 2 ký tự.");
  }
  return valid(value.trim());
};

const validateAge = (value: unknown): Validation<number> => {
  if (
    typeof value !== "number" ||
    !Number.isInteger(value) ||
    value < 18 ||
    value > 120
  ) {
    return invalid("age", "Tuổi phải là số nguyên từ 18 đến 120.");
  }
  return valid(value);
};

const validateEmail = (value: unknown): Validation<string> => {
  if (
    typeof value !== "string" ||
    !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value.trim())
  ) {
    return invalid("email", "Email không đúng định dạng.");
  }
  return valid(value.trim());
};

// Hàm thuần được curry: nhận từng trường và tạo bản ghi mới.
const makeRegistration =
  (name: string) =>
  (age: number) =>
  (email: string): Registration => ({ name, age, email });

const validateRegistration = (input: FormInput): Validation<Registration> =>
  lift3(
    makeRegistration,
    validateName(input.name),
    validateAge(input.age),
    validateEmail(input.email),
  );

const bad = validateRegistration({
  name: " ",
  age: 16,
  email: "sai-dinh-dang",
});

const good = validateRegistration({
  name: "  Lan  ",
  age: 24,
  email: "lan@example.com",
});

console.log(bad);
console.log(good);
```

Kết quả của `bad` có dạng:

```json
{
  "tag": "invalid",
  "errors": [
    { "field": "name", "message": "Tên phải có ít nhất 2 ký tự." },
    { "field": "age", "message": "Tuổi phải là số nguyên từ 18 đến 120." },
    { "field": "email", "message": "Email không đúng định dạng." }
  ]
}
```

Kết quả của `good` là:

```json
{
  "tag": "valid",
  "value": {
    "name": "Lan",
    "age": 24,
    "email": "lan@example.com"
  }
}
```

Chú ý ba điều:

1. **Mỗi kiểm tra đọc dữ liệu gốc của chính nó.** `validateAge` không cần tên hợp lệ trước khi thực thi; `validateEmail` cũng không cần tuổi hợp lệ.
2. **Không có bản ghi `Registration` khi còn lỗi.** Chỉ khi mọi trường `Valid`, hàm `makeRegistration` mới nhận đủ các giá trị và tạo bản ghi.
3. **Kết quả không sửa đầu vào.** Việc chuẩn hóa `name` và `email` tạo chuỗi mới trong kết quả thành công. Các hàm kiểm tra là hàm thuần, dễ kiểm tra bằng các trường hợp đầu vào/đầu ra.

Trong TypeScript, lời gọi hàm đánh giá các đối số trước khi chạy `lift3`: cả ba hàm `validate...` đều được gọi, sau đó `ap` kết hợp kết quả. Applicative **không đòi hỏi chạy song song**; điều cốt lõi là cấu trúc kết hợp được xác định mà không phải dựa vào giá trị thành công của phép kiểm tra trước.

Biểu thức chính tương đương về ý nghĩa với:

```text
Valid(makeRegistration)
  <*> validateName(input.name)
  <*> validateAge(input.age)
  <*> validateEmail(input.email)
```

Ký hiệu `<*>` thường dùng để chỉ phép áp dụng Applicative; `lift3` chỉ đóng gói cách viết này.

## 5. Vì sao luồng Monad thường dừng ở lỗi đầu tiên?

Trong một luồng `Either`/`Result` kiểu fail-fast, toán tử `flatMap` hay `chain` chỉ chạy bước tiếp theo khi bước hiện tại thành công:

```ts
// Mã minh họa ý tưởng, không dùng chung kiểu Validation ở trên.
const result = chain(validateName(input.name), (name) =>
  chain(validateAge(input.age), (age) =>
    mapEither(validateEmail(input.email), (email) =>
      ({ name, age, email })
    )
  )
);
```

Nếu `validateName` trả lỗi, hai bước nằm trong callback có thể không được thực thi. Điều này xuất phát từ **cấu trúc phụ thuộc**: callback của `chain` được cung cấp giá trị `name` đã thành công và được quyền chọn bước tiếp theo. Với kiểm tra độc lập, ta không cần quyền lựa chọn đó.

| Tiêu chí | Luồng `Either`/`Result` fail-fast | `Validation` tích lũy bằng Applicative |
| --- | --- | --- |
| Khi có hai nhánh lỗi | Thường giữ lỗi đầu tiên | Kết hợp cả hai lỗi |
| Cấu trúc các bước | Bước tiếp theo có thể phụ thuộc kết quả bước trước | Các phép kiểm tra cần có thể xác định độc lập |
| Tình huống phù hợp | Giải mã từng giai đoạn, đọc tài nguyên rồi dùng kết quả | Kiểm tra nhiều trường của biểu mẫu, cấu hình hoặc dữ liệu nhập |
| Giá trị cuối | Chỉ có khi chuỗi bước thành công | Chỉ có khi tất cả nhánh thành công |

**Không nên hiểu rằng mọi Monad đều buộc phải dừng sớm**, hay mọi Applicative đều tích lũy lỗi. Hai hành vi phụ thuộc vào kiểu dữ liệu và cách định nghĩa toán tử. Điều quan trọng là một phép `chain` thông thường có thể làm nhánh sau phụ thuộc giá trị nhánh trước; việc ép `Validation` tích lũy vào cơ chế đó dễ làm mất tính nhất quán giữa hai cách kết hợp.

## 6. Ranh giới của kiểm tra độc lập

Không phải mọi quy tắc đều áp dụng được ngay từ đầu. Xét biểu mẫu đặt hàng có `country` và `postalCode`:

- Kiểm tra `country` có thuộc tập quốc gia được hỗ trợ và `postalCode` có phải chuỗi không: có thể thực hiện độc lập, thu thập lỗi cùng lúc.
- Chọn **quy tắc mã bưu chính theo quốc gia đã được xác thực**: cần giá trị `country` hợp lệ, nên là bước kiểm tra phụ thuộc.

Một thiết kế rõ ràng gồm hai giai đoạn:

```text
Giai đoạn 1 — Applicative
  country hợp lệ? ─┐
  postalCode là chuỗi? ─┴─> Valid(CountryAndCode) | Invalid([các lỗi])

Giai đoạn 2 — Phụ thuộc
  Nếu Valid: kiểm tra postalCode theo country đã xác thực
  Nếu Invalid: trả về các lỗi giai đoạn 1
```

Nếu quy tắc chéo có thể đánh giá an toàn trực tiếp từ dữ liệu gốc, ta cũng có thể viết nó thành một nhánh độc lập để tích lũy cùng các nhánh khác. Tuy nhiên, không nên đưa ra thông báo chồng chéo, ví dụ vừa báo `country không hợp lệ` vừa báo `postalCode sai định dạng của country` khi chưa xác định được country.

## 7. Những sai lầm dễ gặp

**Gọi một loạt kiểm tra rồi chỉ giữ lỗi đầu tiên.** Việc chạy tất cả validator chưa đủ; nếu `ap` viết `if (resultF invalid) return resultF` trước khi xét cả hai lỗi, chương trình vẫn fail-fast. Cần có nhánh kết hợp `Invalid(e1)` với `Invalid(e2)`.

**Nối lỗi dưới dạng chuỗi không có cấu trúc.** Một chuỗi dài khiến giao diện khó gắn lỗi đúng trường, khó dịch ngôn ngữ và khó gộp kết quả. Nên dùng danh sách `Issue` có `field`, `message` (và có thể `code`) rồi định dạng thông báo ở tầng giao diện.

**Đánh đồng tích lũy lỗi với tác dụng phụ.** Các hàm trong ví dụ chỉ trả về dữ liệu. Với validator gọi API, ghi log, thay đổi trạng thái hoặc gửi yêu cầu mạng, việc thực hiện mọi nhánh có thể gây tốn kém hay không mong muốn. Tách phần kiểm tra thuần khỏi thao tác I/O; xác định rõ chính sách chạy đồng thời, giới hạn tài nguyên và thu thập lỗi nếu có bước bất đồng bộ.

**Cho rằng mọi lỗi đều độc lập và nên hiển thị hết.** Các quy tắc có quan hệ phụ thuộc hoặc tạo thông báo trùng lặp nên được phân nhóm theo giai đoạn. Tích lũy nhiều lỗi chỉ hữu ích khi lỗi thật sự có thể hành động được.

**Nhầm kiểm tra định dạng email với xác nhận email tồn tại.** Biểu thức chính quy ở ví dụ chỉ minh họa kiểm tra cú pháp đơn giản; trong sản phẩm thực tế, quy trình xác minh email là một bước riêng.

## 8. Tự vận dụng

Hãy mở rộng mẫu đăng ký với trường `password`, có hai quy tắc **độc lập**: độ dài từ 12 ký tự và phải chứa ít nhất một chữ số. Nếu mật khẩu vi phạm cả hai quy tắc, người dùng nên nhận **hai lỗi**, thay vì chỉ một lỗi.

Có hai cách thiết kế:

1. Viết hai validator trả `Validation` rồi kết hợp chúng bằng Applicative, chỉ trả mật khẩu ban đầu nếu cả hai thành công.
2. Viết một validator thuần tự thu thập cả hai `Issue` vào danh sách không rỗng nếu có lỗi. Sau đó kết hợp kết quả validator này với những trường còn lại bằng Applicative.

Cả hai đều hợp lệ nếu duy trì các bất biến: `Invalid` luôn có ít nhất một lỗi, `Valid` chỉ xuất hiện khi toàn bộ quy tắc cần thiết đạt yêu cầu, và thứ tự lỗi được xác định rõ.

**Câu hỏi kiểm tra:** Nếu tên sai, tuổi sai nhưng email đúng, `lift3` trả về gì? Hàm `makeRegistration` có chạy không? Đáp án: `Invalid` chứa lỗi tên và lỗi tuổi, theo thứ tự truyền vào; `makeRegistration` không được áp dụng để tạo bản ghi vì không có đủ ba giá trị hợp lệ.

Sử dụng `Validation` theo kiểu Applicative giúp biến một loạt kiểm tra độc lập thành một phép hợp thành thuần, rõ kiểu và giữ đủ thông tin lỗi. Khi các quy tắc bắt đầu phụ thuộc vào giá trị đã kiểm tra ở bước trước, hãy biểu diễn sự phụ thuộc đó thành một giai đoạn riêng để luồng xử lý vẫn dễ suy luận.
