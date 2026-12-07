# Kết hợp nhiều phép tính độc lập có cùng ngữ cảnh

Khi xây dựng một chức năng, ta thường cần **nhiều giá trị được tính độc lập** nhưng mỗi giá trị lại nằm trong cùng một loại ngữ cảnh: có thể thiếu (`Option`), có thể không hợp lệ (`Validation`), hoặc sẽ có kết quả trong tương lai (`Promise`). Ví dụ, tạo hồ sơ đăng ký đòi hỏi tên, tuổi và email; việc kiểm tra mỗi trường có thể thực hiện mà không cần kết quả kiểm tra của hai trường còn lại. Làm sao ghép chúng thành một hồ sơ **mà vẫn giữ nguyên ý nghĩa của ngữ cảnh**?

**Applicative** cung cấp mô hình cho việc này. Nó cho phép lấy một hàm thuần cần nhiều đối số, đưa hàm vào ngữ cảnh, rồi **áp dụng lần lượt các đối số đã nằm trong cùng ngữ cảnh**. So với chỉ dùng `map`, ta có thể kết hợp nhiều phép tính có ngữ cảnh; so với `flatMap` của Monad, ta diễn đạt rõ rằng cấu trúc phụ thuộc giữa các phép tính không cần được quyết định dựa trên kết quả trước đó.

Bài học thuộc chương **Applicative** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ đi từ mô hình ngôn ngữ đến ví dụ TypeScript: `pure`/`of`, `ap`, `liftA2`, kết hợp `Option`, tích lũy nhiều lỗi kiểm tra bằng `Validation`, và phối hợp các tác vụ bất đồng bộ. Qua đó, ta tiếp tục thực hành tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và cách kiểm soát tác dụng phụ.

## 1. Bài toán: ba phép tính độc lập, một kết quả

Một màn hình đăng ký nhận ba chuỗi: tên, tuổi và email. Mỗi chuỗi cần được chuyển thành một giá trị hợp lệ trước khi tạo hồ sơ.

~~~text
Tên nhập  ------> kiểm tra tên ---------\
                                         \
Tuổi nhập -----> kiểm tra tuổi ----------> tạo Profile
                                         /
Email nhập ----> kiểm tra email --------/

Các nhánh không cần xem kết quả của nhau để biết cách kiểm tra.
~~~

Giả sử kiểu hồ sơ là:

~~~ts
type Profile = Readonly<{
  name: string;
  age: number;
  email: string;
}>;

const createProfile =
  (name: string) =>
  (age: number) =>
  (email: string): Profile => ({
    name,
    age,
    email
  });
~~~

`createProfile` là **hàm thuần được viết dưới dạng curry**: thay vì nhận ba đối số cùng lúc, nó nhận từng đối số và trả về một hàm chờ đối số tiếp theo. Ta có:

~~~text
createProfile:
  string -> (number -> (string -> Profile))

createProfile("Lan"):
  number -> (string -> Profile)

createProfile("Lan")(27):
  string -> Profile
~~~

Việc curry hóa cho phép `map` hoặc `ap` tiến dần từ một hàm nhiều đối số đến kết quả cuối cùng mà không phá vỡ ngữ cảnh.

## 2. “Độc lập” và “cùng ngữ cảnh” có nghĩa gì?

Hai phép tính `fa: F<A>` và `fb: F<B>` **độc lập về cấu trúc** nếu ta có thể xác định cả hai mà không cần lấy giá trị `A` từ `fa` để quyết định **nên thực hiện phép tính `fb` nào**. Hàm tạo kết quả cuối có thể cần cả `A` và `B`; điều đó không làm hai bước lấy giá trị phụ thuộc vào nhau.

**Cùng ngữ cảnh** nghĩa là cùng khuôn kiểu `F<_>`: hai `Option`, hai `Validation`, hai `Promise`, v.v. Kiểu bên trong có thể khác nhau.

| Tình huống | Hai phép tính có độc lập về cấu trúc? | Ngữ cảnh |
| --- | --- | --- |
| Kiểm tra tên và kiểm tra email ở hai ô nhập riêng | Có | `Validation<string>` |
| Đọc cấu hình giá và đọc cấu hình thuế không phụ thuộc nhau | Có | `Promise<number>` |
| Phân tích hai tham số URL có thể thiếu | Có | `Option<A>` và `Option<B>` |
| Lấy `countryId`, sau đó mới biết cần gọi API thành phố nào | Không | Phép gọi thứ hai phụ thuộc giá trị thứ nhất |
| Xác thực mật khẩu, sau đó chọn truy vấn dựa trên quyền của người dùng | Không | Truy vấn thứ hai phụ thuộc kết quả xác thực |

**Độc lập không đồng nghĩa với chạy đồng thời.** Applicative mô tả khả năng kết hợp ở mức cấu trúc tính toán. Một cài đặt có thể đánh giá tuần tự, song song, tức thời hoặc lười tùy ngữ cảnh và runtime. Với `Promise`, việc chạy đồng thời còn phụ thuộc lúc các tác vụ thực sự được khởi tạo.

## 3. Từ Functor `map` đến Applicative `ap`

Một **Functor** có `map` để biến đổi **một** giá trị nằm trong ngữ cảnh:

\[
\operatorname{map}: (A\rightarrow B)\rightarrow F<A>\rightarrow F<B>
\]

Ví dụ có `Option<number>`, ta dùng `map` nhân đôi số nếu số tồn tại. Nhưng nếu hàm cần **hai** đầu vào độc lập, như `(a, b) => a + b`, hai lời gọi `map` riêng lẻ chưa đủ để đưa cả hai giá trị ra một kết quả cùng ngữ cảnh.

Applicative bổ sung hai phép cốt lõi:

- **`pure`/`of`** đưa một giá trị bình thường vào ngữ cảnh `F`.
- **`ap`** áp dụng một **hàm đang nằm trong ngữ cảnh** cho một **giá trị đang nằm trong ngữ cảnh đó**.

Dưới dạng kiểu khái quát:

\[
\operatorname{pure}:A\rightarrow F<A>
\]

\[
\operatorname{ap}:F<(A\rightarrow B)>\rightarrow F<A>\rightarrow F<B>
\]

Viết theo ký hiệu thường dùng trong lập trình hàm:

~~~text
pure(f) <*> fa                  -> F<B>

pure(f) <*> fa <*> fb           -> F<C>
nếu f có dạng A -> B -> C
~~~

Toán tử `<*>` thường được đọc là “áp dụng trong ngữ cảnh”. Với hai đối số, có thể định nghĩa một hàm tiện ích `liftA2`:

\[
\operatorname{liftA2}(f,fa,fb)
=
\operatorname{ap}(\operatorname{map}(f,fa),fb),
\]

khi `f` đã được curry thành `A -> B -> C`. Nếu `f` viết theo kiểu nhận hai đối số, ta curry nó trước.

Đây là **giao diện và những luật ngữ nghĩa**, không chỉ là một cách viết cú pháp. Từng ngữ cảnh quyết định “không có giá trị”, “có lỗi” hoặc “đang chờ” được kết hợp như thế nào.

## 4. Hiện thực một Applicative nhỏ với `Option`

Trước tiên, xét ngữ cảnh có thể thiếu giá trị:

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
  fa: Option<A>,
  f: (value: A) => B
): Option<B> {
  return fa.kind === "some"
    ? some(f(fa.value))
    : none<B>();
}

function apOption<A, B>(
  ff: Option<(value: A) => B>,
  fa: Option<A>
): Option<B> {
  if (ff.kind === "none" || fa.kind === "none") {
    return none<B>();
  }

  return some(ff.value(fa.value));
}
~~~

Trong cài đặt này, `some` đóng vai trò `pure`; `apOption` giữ được kết quả `some` **chỉ khi cả hàm lẫn đối số tồn tại**. Nếu thiếu một bên, kết quả là `none`.

Ta cũng có thể định nghĩa `lift2Option` để ghép một hàm hai đối số:

~~~ts
function lift2Option<A, B, C>(
  f: (a: A, b: B) => C,
  fa: Option<A>,
  fb: Option<B>
): Option<C> {
  const partlyApplied = mapOption(
    fa,
    (a: A) => (b: B) => f(a, b)
  );

  return apOption(partlyApplied, fb);
}

const sumPresent = lift2Option(
  (a: number, b: number) => a + b,
  some(10),
  some(20)
);
// { kind: "some", value: 30 }

const missingSum = lift2Option(
  (a: number, b: number) => a + b,
  some(10),
  none<number>()
);
// { kind: "none" }
~~~

Nhận xét về thiết kế: `mapOption`, `apOption` và `lift2Option` là các hàm bậc cao; trong trường hợp callback thuần, chúng không sửa đầu vào hay trạng thái bên ngoài. `Readonly` ở kiểu TypeScript giúp thể hiện ý định bất biến tại thời điểm kiểm tra kiểu, nhưng **không tự đóng băng sâu** mọi đối tượng trong runtime.

### Ghép ba phép tính độc lập

Các bộ kiểm tra dưới đây trả `Option`; để dễ tập trung vào Applicative, quy tắc kiểm tra email chỉ là minh họa và không thay thế việc kiểm tra email đầy đủ của một hệ thống thực.

~~~ts
function parseName(raw: string): Option<string> {
  const name = raw.trim();
  return name.length > 0 ? some(name) : none<string>();
}

function parseAge(raw: string): Option<number> {
  const text = raw.trim();
  if (!/^(0|[1-9]\d*)$/.test(text)) return none<number>();

  const age = Number(text);
  return Number.isSafeInteger(age) && age > 0
    ? some(age)
    : none<number>();
}

function parseEmail(raw: string): Option<string> {
  const email = raw.trim();
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
    ? some(email)
    : none<string>();
}

const parsedName = parseName(" Lan ");
const parsedAge = parseAge("27");
const parsedEmail = parseEmail("lan@example.com");

const profileOption = apOption(
  apOption(
    mapOption(parsedName, createProfile),
    parsedAge
  ),
  parsedEmail
);

// {
//   kind: "some",
//   value: { name: "Lan", age: 27, email: "lan@example.com" }
// }
~~~

Đọc biểu thức từ trong ra ngoài: `mapOption(parsedName, createProfile)` tạo `Option<(age) => (email) => Profile>`; `apOption(..., parsedAge)` tạo `Option<(email) => Profile>`; lần `apOption` cuối tạo `Option<Profile>`.

Nếu `parsedAge` là `none`, kết quả cũng là `none`, nhưng **việc tạo `parsedEmail` không phụ thuộc vào tuổi**. Ta biết trước cần kiểm tra ba trường nào.

## 5. Vấn đề của `Option`: không biết đã sai ở đâu

Khi một trong ba trường không hợp lệ, `Option` cho kết quả `none`. Điều đó phù hợp với bài toán “có đủ dữ liệu hay không”, nhưng chưa giúp giao diện hiển thị thông báo chi tiết.

~~~ts
const incomplete = apOption(
  apOption(
    mapOption(parseName(""), createProfile),
    parseAge("17")
  ),
  parseEmail("not-an-email")
);

// { kind: "none" }
~~~

Ứng dụng không biết tên rỗng hay email sai định dạng từ kết quả duy nhất này. Nếu muốn trình bày **mọi lỗi kiểm tra độc lập trong một lượt**, cần một ngữ cảnh giữ thông tin lỗi và phép kết hợp có ý nghĩa.

Đây là nơi Applicative cho thấy một lợi ích nổi bật: **kết hợp các kết quả kiểm tra độc lập và tích lũy lỗi**.

## 6. `Validation`: Applicative tích lũy lỗi

Thiết kế một kiểu có hai trạng thái: hợp lệ cùng giá trị, hoặc không hợp lệ cùng danh sách thông báo lỗi.

~~~ts
type Validation<T> =
  | Readonly<{ tag: "valid"; value: T }>
  | Readonly<{ tag: "invalid"; errors: readonly string[] }>;

const valid = <T>(value: T): Validation<T> => ({
  tag: "valid",
  value
});

const invalid = <T>(
  ...errors: string[]
): Validation<T> => ({
  tag: "invalid",
  errors
});

function mapValidation<A, B>(
  input: Validation<A>,
  f: (value: A) => B
): Validation<B> {
  return input.tag === "valid"
    ? valid(f(input.value))
    : invalid<B>(...input.errors);
}

function apValidation<A, B>(
  ff: Validation<(a: A) => B>,
  fa: Validation<A>
): Validation<B> {
  if (ff.tag === "invalid" && fa.tag === "invalid") {
    return invalid<B>(...ff.errors, ...fa.errors);
  }

  if (ff.tag === "invalid") {
    return invalid<B>(...ff.errors);
  }

  if (fa.tag === "invalid") {
    return invalid<B>(...fa.errors);
  }

  return valid(ff.value(fa.value));
}
~~~

Khác `apOption`, `apValidation` ghép danh sách lỗi khi **cả hai bên đều thất bại**. Danh sách lỗi có phép nối kết hợp và phần tử đơn vị là danh sách rỗng. Cách kết hợp lỗi này dựa trên cấu trúc **Semigroup** của các danh sách lỗi không rỗng trong nhánh thất bại, hoặc Monoid của danh sách nói chung.

Một số hàm kiểm tra độc lập:

~~~ts
function validateName(raw: string): Validation<string> {
  const name = raw.trim();
  return name.length > 0
    ? valid(name)
    : invalid<string>("Tên không được để trống");
}

function validateAdultAge(raw: string): Validation<number> {
  const text = raw.trim();
  if (!/^(0|[1-9]\d*)$/.test(text)) {
    return invalid<number>("Tuổi phải là số nguyên hợp lệ");
  }

  const age = Number(text);
  return Number.isSafeInteger(age) && age >= 18
    ? valid(age)
    : invalid<number>("Tuổi phải từ 18 trở lên");
}

function validateEmail(raw: string): Validation<string> {
  const email = raw.trim();
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
    ? valid(email)
    : invalid<string>("Email không hợp lệ");
}
~~~

Ghép ba kết quả theo cùng mẫu đã dùng cho `Option`:

~~~ts
const registration = apValidation(
  apValidation(
    mapValidation(validateName(" "), createProfile),
    validateAdultAge("17")
  ),
  validateEmail("invalid-email")
);

console.log(registration);
// {
//   tag: "invalid",
//   errors: [
//     "Tên không được để trống",
//     "Tuổi phải từ 18 trở lên",
//     "Email không hợp lệ"
//   ]
// }
~~~

**Vì sao tích lũy được cả ba lỗi?** Kết quả kiểm tra tên không quyết định cách kiểm tra tuổi hoặc email. `apValidation` có thể nhận đầy đủ ba kết quả, rồi ghép các lỗi theo thứ tự trái sang phải.

Nếu các trường đều hợp lệ, cùng cấu trúc trả `{ tag: "valid", value: Profile }`. Việc thêm trường thứ tư chủ yếu là thêm validator độc lập và một bước kết hợp tiếp theo; không cần tạo một cây `if` lồng nhau cho từng tổ hợp lỗi.

### Khi có phụ thuộc giữa các bước kiểm tra

Giả sử trường `postalCode` phải được kiểm tra theo **quốc gia đã được phân tích hợp lệ**. Khi đó, phải lấy `country` trước khi quyết định dùng validator mã bưu chính nào. Một bước phụ thuộc giá trị như vậy phù hợp với `flatMap`/`bind`, hoặc với cách chia quy trình thành **các giai đoạn**: giai đoạn đầu tích lũy các lỗi độc lập, giai đoạn sau chỉ thực hiện kiểm tra phụ thuộc khi đã có đầu vào cần thiết.

Không nên cố ép một bước phụ thuộc giá trị thành “độc lập” để tận dụng tích lũy lỗi. Applicative cho biết **cấu trúc phối hợp nào đã được xác định trước**, chứ không thay thế mọi dạng luồng điều khiển.

## 7. So sánh `map`, `ap` và `flatMap`

Ba phép thường xuất hiện cạnh nhau trong tài liệu lập trình hàm:

| Phép | Ý nghĩa | Dạng kiểu khái quát |
| --- | --- | --- |
| `map` của Functor | Biến đổi một kết quả trong ngữ cảnh | `F<A> + (A -> B) -> F<B>` |
| `ap` của Applicative | Áp dụng hàm trong ngữ cảnh lên đối số trong ngữ cảnh | `F<(A -> B)> + F<A> -> F<B>` |
| `flatMap`/`bind` của Monad | Dùng kết quả trước để **chọn phép tính tiếp theo** | `F<A> + (A -> F<B>) -> F<B>` |

Với Applicative, ta có thể viết:

~~~text
validName  : Validation<string>
validAge   : Validation<number>
validEmail : Validation<string>

createProfile : string -> number -> string -> Profile

pure(createProfile) <*> validName <*> validAge <*> validEmail
  : Validation<Profile>
~~~

Với Monad, phép tính tiếp theo có thể được tạo **sau khi** đọc giá trị trước:

~~~ts
// Minh họa phụ thuộc dữ liệu, không phải phần cài đặt Validation ở trên.
type Country = Readonly<{ code: string }>;
type City = Readonly<{ id: string; countryCode: string }>;

declare function loadCountry(): Promise<Country>;
declare function loadCities(countryCode: string): Promise<City[]>;

async function loadCountryAndCities() {
  const country = await loadCountry();
  const cities = await loadCities(country.code);
  return { country, cities };
}
~~~

Không thể xác định đúng đối số `loadCities(country.code)` trước khi nhận `country`. Đây là phụ thuộc dữ liệu thật sự.

**Một Monad hợp luật cũng có thể thực hiện các phép kết hợp kiểu Applicative**, nhưng dùng `flatMap` cho tất cả mọi thao tác sẽ che đi thông tin quan trọng về tính độc lập. Ngoài ra, `Validation` tích lũy mọi lỗi không hoạt động như một `Either` dừng ở lỗi đầu: khi bước sau phụ thuộc vào giá trị mà bước trước không cung cấp, không thể tiếp tục kiểm tra một cách tổng quát chỉ bằng nối lỗi.

## 8. Kết hợp `Promise`: tác vụ bất đồng bộ độc lập

Trong JavaScript, `Promise.all` là một cách quen thuộc để kết hợp nhiều tác vụ bất đồng bộ độc lập. Ví dụ, giá cơ bản và phí vận chuyển được tải từ hai nguồn khác nhau:

~~~ts
async function totalWithShipping(
  loadBasePrice: () => Promise<number>,
  loadShipping: () => Promise<number>
): Promise<number> {
  const pricePromise = loadBasePrice();
  const shippingPromise = loadShipping();

  const [price, shipping] = await Promise.all([
    pricePromise,
    shippingPromise
  ]);

  return price + shipping;
}
~~~

Hàm tính tổng chỉ cần hai giá trị số; việc đọc giá và phí **không phụ thuộc vào kết quả của nhau**. `Promise.all` chờ cả hai hoàn tất thành công, rồi đưa ra một bộ kết quả theo thứ tự đầu vào, bất kể thời điểm hoàn thành. Có thể xây `lift2Promise` để tách phần kết hợp thuần:

~~~ts
async function lift2Promise<A, B, C>(
  f: (a: A, b: B) => C,
  fa: Promise<A>,
  fb: Promise<B>
): Promise<C> {
  const [a, b] = await Promise.all([fa, fb]);
  return f(a, b);
}

const totalPromise = lift2Promise(
  (price: number, shipping: number) => price + shipping,
  Promise.resolve(120_000),
  Promise.resolve(15_000)
);

totalPromise.then(console.log); // 135000
~~~

Cần phân biệt **mô hình kết hợp** với **cơ chế chạy thực tế**:

- `Promise.all` **không tự khởi tạo** tác vụ. Trong ví dụ đầu, các lời gọi `loadBasePrice()` và `loadShipping()` khởi tạo hai tác vụ trước khi chờ chung.
- Hai tác vụ có thể cùng đang chờ I/O; điều đó không bảo đảm hai công việc tính toán CPU nặng chạy song song trên nhiều lõi.
- Nếu một promise bị từ chối, `Promise.all` bị từ chối tương ứng mà **không tự hủy** các tác vụ còn lại. Nếu cần hủy, phải dùng cơ chế mà API cung cấp, chẳng hạn `AbortSignal`.
- Không nên gộp hai thao tác có tác dụng phụ nếu thứ tự thực thi của chúng là một phần hợp đồng nghiệp vụ. `Promise.all` phù hợp khi kết quả độc lập và việc khởi chạy chúng cùng nhau được cho phép.

Trong ví dụ, các hàm tải dữ liệu và lời gọi `console.log` là ranh giới tác dụng phụ; hàm `(price, shipping) => price + shipping` là phần tính toán thuần. Việc dùng Applicative không loại bỏ I/O, nhưng giúp mô tả rõ nơi nhiều kết quả được phối hợp.

## 9. Từ `liftA2` đến `sequence` và `traverse`

Với hai hoặc ba phép tính độc lập, ta có thể ghép trực tiếp bằng `ap`. Nếu có cả một danh sách phép tính cùng ngữ cảnh, ta thường muốn **chuyển một danh sách các ngữ cảnh thành một ngữ cảnh chứa danh sách**:

\[
\operatorname{sequence}: [F<A>]\rightarrow F<[A]>.
\]

Ví dụ `[Option<number>]` thành `Option<number[]>`: tất cả tồn tại thì có danh sách, nếu một phần tử thiếu thì kết quả thiếu.

~~~ts
function sequenceOption<T>(
  items: readonly Option<T>[]
): Option<readonly T[]> {
  const result: T[] = [];

  for (const item of items) {
    if (item.kind === "none") return none<readonly T[]>();
    result.push(item.value);
  }

  return some<readonly T[]>(result);
}

console.log(sequenceOption([some(2), some(4), some(6)]));
// { kind: "some", value: [2, 4, 6] }

console.log(sequenceOption([some(2), none<number>()]));
// { kind: "none" }

console.log(sequenceOption([]));
// { kind: "some", value: [] }
~~~

Đây là cách cài đặt cụ thể của `sequence` cho `Option`, dùng thay đổi trạng thái **cục bộ** để tránh sao chép mảng nhiều lần. Về ý nghĩa, nó tương đương với việc kết hợp lần lượt các `Option` bằng Applicative. Lợi ích là kết quả giữ nguyên thứ tự phần tử; khi đầu vào rỗng, không có gì thất bại nên nhận danh sách rỗng trong `some`.

`traverse` kết hợp bước **ánh xạ từng phần tử sang ngữ cảnh** với `sequence`. Với `Option`, phiên bản dễ hiểu là:

~~~ts
function traverseOption<A, B>(
  items: readonly A[],
  f: (value: A) => Option<B>
): Option<readonly B[]> {
  const values: B[] = [];

  for (const item of items) {
    const checked = f(item);
    if (checked.kind === "none") return none<readonly B[]>();
    values.push(checked.value);
  }

  return some<readonly B[]>(values);
}

const parsedNumbers = traverseOption(
  ["10", "20", "30"],
  parseAge
);
// { kind: "some", value: [10, 20, 30] }
~~~

Ở đây, `traverseOption` dừng sớm khi gặp `none`; điều này phù hợp ngữ nghĩa `Option`. Một `traverseValidation` **tích lũy lỗi** sẽ cần kiểm tra tất cả phần tử và ghép các danh sách lỗi, thay vì dừng ở lỗi đầu.

`sequence` và `traverse` là những mẫu tổng quát hóa tự nhiên của việc kết hợp nhiều phép tính độc lập trong một ngữ cảnh. Chúng không bắt buộc phải được cài đặt dưới dạng các lời gọi `ap` lồng nhau mới mang ý nghĩa Applicative.

## 10. Các định luật cơ bản của Applicative

Một API có tên `pure` và `ap` chưa đủ để bảo đảm Applicative đúng luật. Các phép toán cần thỏa những định luật bảo đảm **việc hợp thành không tự ý thay đổi ý nghĩa**. Trong ký hiệu dưới đây, `<*>` là `ap`, `id(x) = x` và `compose(f)(g)(x) = f(g(x))`.

| Định luật | Biểu thức | Trực giác |
| --- | --- | --- |
| Đồng nhất (*identity*) | `pure(id) <*> v = v` | Áp dụng hàm không làm gì sẽ giữ nguyên ngữ cảnh. |
| Đồng cấu (*homomorphism*) | `pure(f) <*> pure(x) = pure(f(x))` | Phép tính thuần cho cùng kết quả dù đưa vào ngữ cảnh trước hay sau. |
| Hoán vị đối số (*interchange*) | `u <*> pure(y) = pure(f => f(y)) <*> u` | Một giá trị thuần có thể được đưa vào phép áp dụng theo hai cách tương đương. |
| Hợp thành (*composition*) | `pure(compose) <*> u <*> v <*> w = u <*> (v <*> w)` | Việc ghép các hàm có ngữ cảnh nhất quán theo cấu trúc hợp thành. |

Ngoài ra, `map` thường phải tương thích với `pure` và `ap`:

\[
\operatorname{map}(f,fa)
\equiv
\operatorname{ap}(\operatorname{pure}(f),fa).
\]

Các dấu bằng ở đây là **tương đương theo ngữ nghĩa của ngữ cảnh**, không nhất thiết đồng nhất tham chiếu đối tượng. Với `Validation`, việc ghép lỗi dựa trên một phép toán kết hợp; nếu kết hợp lỗi theo cách không kết hợp, kết quả có thể thay đổi khi tổ chức lại biểu thức.

Các luật thường giả định những hàm được truyền vào là **thuần** và giá trị nằm trong miền hợp lệ. Nếu callback tự in log, sửa biến toàn cục hoặc đọc đồng hồ, hai cách viết lại tương đương về giá trị có thể khác về hành vi quan sát được. Luật đại số không phải giấy phép thay đổi tùy ý thứ tự của tác dụng phụ.

## 11. Điểm mạnh và đánh đổi trong thiết kế phần mềm

Ứng dụng của Applicative không chỉ là thay cú pháp lồng `if` thành `ap`. Nó mang lại một cách biểu diễn luồng tính toán:

- **Rõ sự độc lập:** người đọc biết bước kiểm tra hay tải dữ liệu tiếp theo không cần được chọn từ kết quả của bước trước.
- **Tái sử dụng hàm thuần:** `createProfile`, phép cộng giá và các validator không cần biết ngữ cảnh cụ thể.
- **Thay đổi chính sách xử lý lỗi:** cùng hình dạng ghép kết quả, `Option` diễn đạt có/không, `Validation` có thể tích lũy danh sách lỗi.
- **Dễ kết hợp nhiều đầu vào:** từ `ap` và `liftA2` đến `sequence`/`traverse`.
- **Cho phép chiến lược thực thi phù hợp:** một số ngữ cảnh có thể chạy tác vụ độc lập đồng thời; ngữ cảnh khác dùng thứ tự tuần tự hoặc lazy evaluation.

Đổi lại, một API quá tổng quát có thể khiến người mới học khó đọc, đặc biệt với các hàm đã curry và nhiều lớp generic. Nếu chỉ cần cộng hai số thuần, `a + b` rõ ràng hơn một chuỗi combinator. Nếu bước sau phụ thuộc dữ liệu của bước trước, nên dùng phép phối hợp phù hợp với Monad hoặc chia giai đoạn rõ ràng. Khi xử lý bất đồng bộ, cần xét tài nguyên, lỗi, hủy tác vụ và thứ tự tác dụng phụ thay vì chỉ dựa vào chữ “độc lập”.

## 12. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Applicative là cách chạy song song.” | Applicative mô tả kết hợp các phép tính độc lập; chạy song song là quyết định của cài đặt/ngữ cảnh. |
| “`map` đủ để kết hợp mọi số lượng giá trị có ngữ cảnh.” | `map` biến đổi một ngữ cảnh; `ap`/`liftA2` kết hợp nhiều ngữ cảnh. |
| “Có `ap` là tự động hợp luật.” | Cần các định luật identity, homomorphism, interchange và composition. |
| “`Validation` luôn dừng tại lỗi đầu tiên.” | Applicative `Validation` có thể tích lũy lỗi nếu phép `ap` được định nghĩa để kết hợp lỗi. |
| “Kết hợp độc lập nghĩa là kết quả cuối không dùng cả hai giá trị.” | Hàm cuối vẫn có thể cần cả hai; điều độc lập là cách **chọn và tạo các phép tính đầu vào**. |
| “`Promise.all` tự hủy tác vụ còn lại nếu một tác vụ lỗi.” | Không; nó từ chối sớm nhưng không tự hủy các promise khác. |
| “Curry là bắt buộc với mọi API Applicative.” | Không; curry là một cách diễn đạt tiện lợi cho `ap`, còn `liftA2` có thể nhận hàm hai đối số bình thường. |
| “Applicative luôn thay được Monad.” | Không; các phụ thuộc dữ liệu quyết định phép tính tiếp theo cần `flatMap`/`bind`. |

## 13. Bài tập thực hành

**Bài 1 — xác định tính độc lập.** Với một ứng dụng đặt vé, hãy phân loại các cặp sau: (a) kiểm tra định dạng email và số điện thoại; (b) lấy mã chuyến bay rồi dùng mã đó để tải giá; (c) tải tỷ giá và tải phí giao dịch từ hai nguồn độc lập. Cặp nào có thể biểu diễn bằng Applicative ngay?

**Bài 2 — ghép hai `Option`.** Dùng `lift2Option` để kết hợp `some("Lan")` và `some(27)` thành một đối tượng `{ name, age }`. Kết quả sẽ là gì nếu tuổi là `none<number>()`?

**Bài 3 — sửa chính sách lỗi.** Nếu `validateName` và `validateEmail` đều trả `invalid`, vì sao cách ghép bằng `Validation` ở trên giữ được hai thông báo lỗi, trong khi `Option` không giữ thông tin đó?

**Bài 4 — kiểm tra tính phụ thuộc.** Bạn phải kiểm tra ngày hết hạn của một mã ưu đãi theo múi giờ của quốc gia người dùng chọn. Nếu quốc gia phải được tra cứu từ một mã định danh trước, hãy giải thích chỗ nào cần xử lý phụ thuộc dữ liệu và bước nào vẫn có thể kiểm tra độc lập.

**Bài 5 — thử luật identity.** Với `some(5)` và `none<number>()`, hãy thử so sánh theo giá trị `apOption(some(x => x), value)` với `value`. Vì sao dùng `===` để so sánh đối tượng `Option` không phải là cách phù hợp để kiểm tra luật này?

**Bài 6 — quản lý Promise.** Nếu `loadBasePrice()` thành công nhưng `loadShipping()` bị từ chối, `Promise.all` trả kết quả ra sao? Nó có tự hủy việc lấy giá cơ bản không? Nếu hai lời gọi làm thay đổi cùng một bản ghi cơ sở dữ liệu, có nên mặc định chạy đồng thời không?

**Bài 7 — `sequence` và tập rỗng.** Giải thích vì sao `sequenceOption([])` trả `some([])` thay vì `none`. Với một `traverseValidation` tích lũy lỗi, điều gì xảy ra khi có ba phần tử không hợp lệ ở ba vị trí khác nhau?

**Gợi ý đối chiếu:** Bài 1: (a), (c) độc lập; (b) phụ thuộc. Bài 2: `some({name:"Lan",age:27})` hoặc `none`. Bài 3: `apValidation` nối danh sách lỗi của hai đầu vào không hợp lệ. Bài 4: chọn bộ kiểm tra sau khi biết quốc gia là phụ thuộc; các trường khác có thể kiểm tra độc lập trong giai đoạn đầu. Bài 5: so sánh `kind` và `value` theo nội dung. Bài 6: promise tổng bị từ chối, tác vụ khác không tự hủy; cần xem xét hợp đồng I/O. Bài 7: không có phần tử thất bại, nên danh sách thành công rỗng; một `Validation` tích lũy lỗi sẽ kết hợp cả ba lỗi.

---

**Ghi nhớ:** Applicative giải quyết bài toán **kết hợp nhiều phép tính độc lập cùng ngữ cảnh**, bằng cách nâng hàm thuần vào ngữ cảnh rồi áp dụng các đối số có ngữ cảnh qua `ap` hoặc `liftA2`. `Option` thể hiện sự có mặt của tất cả giá trị, `Validation` có thể tích lũy nhiều lỗi, còn `Promise.all` minh họa phối hợp các tác vụ bất đồng bộ độc lập. Điều quan trọng là hiểu **tính độc lập của cấu trúc**, các luật cần bảo toàn và chính sách tác dụng phụ của từng ngữ cảnh.
